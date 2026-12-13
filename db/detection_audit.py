"""Persist the complete registry once, including when a write acknowledgement is lost."""
import logging
import re
import time
from uuid import uuid4

import httpx
from postgrest.types import ReturnMethod


logger = logging.getLogger(__name__)
_RETRY_CODES = {"408", "429", "500", "502", "503", "504", "40001", "40P01", "57014",
                "PGRST000", "PGRST001", "PGRST002", "PGRST003"}


class DetectionAuditSaveError(RuntimeError):
    def __init__(self, event, cause, code, attempts):
        super().__init__(f"Detection audit could not be saved; File Review was not shown. "
                         f"Storage error: {code or type(cause).__name__}.")
        self.run_id = event.get("run_id")
        self.diagnostics = {"stage": "rfq_processing.audit_write", "error_type": type(cause).__name__,
                            "error_code": code or "unavailable", "write_attempts": attempts}


def _storage_code(error):
    status = getattr(getattr(error, "response", None), "status_code", None)
    code = str(getattr(error, "code", None) or status or "")
    return code if re.fullmatch(r"[0-9A-Z]{5}|PGRST[0-9]{3}|[1-5][0-9]{2}", code) else ""


def persist_detection_audit(client, event):
    row = dict(event)
    if not row.get("id"):
        row["id"] = str(uuid4())
    duration = row.pop("duration_seconds", None)
    if duration is not None:
        row["raw_usage"] = {**(row.get("raw_usage") or {}), "duration_seconds": duration}
    table = client.table("agent_usage_events")
    for attempt in range(1, 4):
        try:
            table.upsert(row, on_conflict="id", ignore_duplicates=True, returning=ReturnMethod.minimal).execute()
            return
        except Exception as exc:
            code = _storage_code(exc)
            transient = isinstance(exc, httpx.TransportError) or code in _RETRY_CODES or code.startswith("08")
            if transient and attempt < 3:
                logger.warning("Registry audit write retry run=%s attempt=%d cause=%s",
                               event.get("run_id"), attempt, code or type(exc).__name__)
                time.sleep(0.25 * attempt)
                continue
            if transient:
                # The server may have committed before the connection failed.
                try:
                    saved = (table.select("id").eq("id", row["id"])
                             .eq("run_id", row["run_id"]).eq("company_id", row["company_id"]).execute())
                    if saved.data == [{"id": row["id"]}]:
                        return
                except Exception as read_error:
                    logger.warning("Registry audit acknowledgement check failed run=%s cause=%s",
                                   event.get("run_id"), _storage_code(read_error) or type(read_error).__name__)
            raise DetectionAuditSaveError(event, exc, code, attempt) from exc
