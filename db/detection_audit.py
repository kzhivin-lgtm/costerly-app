"""Build usage ledger rows and recover single-event writes after a lost acknowledgement."""
import logging
import re
import time
from functools import partial
from uuid import uuid4

import httpx
from postgrest.types import ReturnMethod

from agents.detection_page_receipts import review_pages
from use_cases.estimation_originals import persist_estimation_original
from use_cases.usage_archive import read_archive, write_archive


logger = logging.getLogger(__name__)
_RETRY_CODES = {"408", "429", "500", "502", "503", "504", "520", "521", "522", "523", "524",
                "40001", "40P01", "57014",
                "PGRST000", "PGRST001", "PGRST002", "PGRST003"}


class DetectionAuditSaveError(RuntimeError):
    def __init__(self, event, cause, code, attempts, *, stage="audit_write"):
        super().__init__(f"Detection audit could not be saved; File Review was not shown. "
                         f"Storage error: {code or type(cause).__name__}.")
        self.run_id = event.get("run_id")
        self.diagnostics = {"stage": f"rfq_processing.{stage}", "error_type": type(cause).__name__,
                            "error_code": code or "unavailable", "write_attempts": attempts}


def _storage_code(error):
    status = getattr(getattr(error, "response", None), "status_code", None)
    code = str(getattr(error, "code", None) or status or getattr(error, "status_code", None) or "")
    return code if re.fullmatch(r"[0-9A-Z]{5}|PGRST[0-9]{3}|[1-5][0-9]{2}", code) else ""


def usage_row(event):
    row = dict(event)
    duration = row.pop("duration_seconds", None)
    if duration is not None:
        row["raw_usage"] = {**(row.get("raw_usage") or {}), "duration_seconds": duration}
    if row.get("operation") == "rfq_detection_visual_registry" and isinstance(row.get("raw_usage"), dict):
        raw = row["raw_usage"]
        row["raw_usage"] = {**raw, "file_review_has_views": bool(raw.get("view_evidence_packages"))}
    return row


def _store_archive(receipt, **kwargs):
    # The existing content-addressed store verifies a lost upload acknowledgement by digest.
    for attempt in (1, 2):
        receipt["attempts"] = attempt
        try:
            return persist_estimation_original(**kwargs)
        except Exception as exc:
            # A download after an unacknowledged upload can also return 404.
            if attempt == 2 or not (isinstance(exc, (httpx.TransportError, TimeoutError, ConnectionError))
                                    or _storage_code(exc) in _RETRY_CODES | {"404"}):
                raise


def prepare_usage_row(client, event):
    row = usage_row(event)
    if row.get("operation") != "rfq_detection_visual_registry":
        return row
    raw = row.get("raw_usage")
    receipt = {}
    try:
        ref = write_archive(client, row, receipt, kind="registry",
                            file_name="detection_registry.json.gz", store=partial(_store_archive, receipt))
    except Exception as exc:
        stage = "audit_" + receipt.get("stage", "encode")
        raise DetectionAuditSaveError(event, exc, _storage_code(exc), receipt.get("attempts", 0),
                                      stage=stage) from exc
    # Keep only fields used by File Review, billing and run diagnosis. Never send
    # the drawing, evidence or provider response back through the SQL API.
    summary = {key: raw[key] for key in (
        "duration_seconds", "file_review_has_views", "cost_category", "input_tokens", "output_tokens",
        "membership_contract", "validation_stage", "attempt_label",
    ) if key in raw}
    summary.update(registry_archive=ref, raw_bytes=receipt["raw_bytes"],
                   encode_seconds=receipt["encode_seconds"], storage_seconds=receipt["storage_seconds"],
                   discovery_coverage_gaps={"review_pages": review_pages(raw)})
    if coverage := raw.get("membership_coverage"):
        summary["membership_coverage"] = {
            key: coverage[key] for key in ("issued_pairs", "answered_pairs", "issued_islands",
                                           "pending_islands", "complete") if key in coverage
        }
        summary["membership_coverage"].update(
            status_count=len(coverage.get("statuses", {})), error_count=len(coverage.get("errors", []))
        )
    row["raw_usage"] = summary
    return row


def restore_registry_usage(client, raw, *, company_id, run_id):
    return read_archive(client, raw, company_id=company_id, run_id=run_id, kind="registry")


def persist_usage_event(client, event):
    row = prepare_usage_row(client, event)
    row["id"] = str(uuid4())
    table = client.table("agent_usage_events")
    for attempt in range(1, 4):
        try:
            table.upsert(row, on_conflict="id", ignore_duplicates=True, returning=ReturnMethod.minimal).execute()
            return row["id"]
        except Exception as exc:
            code = _storage_code(exc)
            transient = isinstance(exc, httpx.TransportError) or code in _RETRY_CODES or code.startswith("08")
            if transient and attempt < 3:
                logger.warning("Usage event write retry run=%s attempt=%d cause=%s",
                               event.get("run_id"), attempt, code or type(exc).__name__)
                time.sleep(0.25 * attempt)
                continue
            if transient:
                # The server may have committed before the connection failed.
                try:
                    query = table.select("id").eq("id", row["id"])
                    for key in ("run_id", "company_id"):
                        if row.get(key) is not None:
                            query = query.eq(key, row[key])
                    saved = query.execute()
                    if saved.data == [{"id": row["id"]}]:
                        return row["id"]
                except Exception as read_error:
                    logger.warning("Usage event acknowledgement check failed run=%s cause=%s",
                                   event.get("run_id"), _storage_code(read_error) or type(read_error).__name__)
            if event.get("operation") == "rfq_detection_visual_registry":
                error = DetectionAuditSaveError(event, exc, code, attempt)
                ref = row["raw_usage"]["registry_archive"]
                error.diagnostics.update(event_id=row["id"], archive_sha256=ref["content_sha256"],
                                         archive_bytes=ref["size_bytes"])
                logger.error("Registry receipt unavailable run=%s event=%s archive_sha256=%s archive_bytes=%s",
                             event.get("run_id"), row["id"], ref["content_sha256"], ref["size_bytes"])
                raise error from exc
            raise
