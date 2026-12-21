"""Produce and publish Parts Check from the immutable File Review handoff."""

from contextlib import contextmanager
from copy import deepcopy
from datetime import UTC, datetime
from hashlib import sha256
import json
import logging
from math import fsum, isfinite
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import RLock
from time import perf_counter
from uuid import uuid4

from db.repositories import insert_agent_usage_event, insert_agent_usage_events
from observability.runtime import report_runtime_failure
from use_cases.labor9 import DOCUMENT_VERSIONS, PILOT_VERSION
from use_cases.estimation_diagnostics import transport_reason
from use_cases.estimation_artifacts import _upload_immutable_artifact, download_evidence_artifact
from use_cases.estimation_detection_context_v7 import build_context
from use_cases.estimation_originals import ORIGINALS_BUCKET

VERSION = "estimation-v3.3-source-requirements-parts-check"
OPERATION = "estimation_v9_parts_check"
_LOCK = RLock()
_RUNNING = set()
_LOG = logging.getLogger(__name__)


STANDARD_LIMIT_SECONDS = 120
UNDERSTANDING_LIMIT_SECONDS = 180


class PartsCheckRequestError(RuntimeError):
    def __init__(self, stage, reason, *, usage_unavailable=False):
        self.stage = stage
        self.reason = reason
        self.usage_unavailable = usage_unavailable
        super().__init__(f"{stage}: {reason}")


def _reports(client, company_id, run_id, estimate_id):
    return (client.table("agent_usage_events").select("status,raw_usage,prompt_version")
            .eq("company_id", company_id).eq("run_id", run_id).eq("operation", OPERATION)
            .eq("raw_usage->>estimate_id", estimate_id).order("created_at", desc=True).limit(1).execute().data or [])


def _source_event(client, company_id, run_id, *, before=None):
    query = (client.table("agent_usage_events").select("id,company_id,run_id,raw_usage")
            .eq("company_id", company_id).eq("run_id", run_id).eq("status", "succeeded")
            .eq("operation", "rfq_detection_visual_registry"))
    if before:
        query=query.lte('created_at',before)
    rows=query.order("created_at", desc=True).limit(12).execute().data or []
    for row in rows:
        audit = row.get("raw_usage") or {}
        if isinstance(audit, dict) and audit.get("view_evidence_packages"):
            return row
    if before is None:
        from use_cases.project_version_restore import restored_calculation_context
        context=restored_calculation_context(client,company_id=company_id,run_id=run_id)
        if context and context.get('source_evidence_run_id')!=run_id:
            source=_source_event(client,company_id,context['source_evidence_run_id'],before=context['source_evidence_approved_at'])
            return {**source,'run_id':run_id,'restored_evidence_run_id':context['source_evidence_run_id']}
    raise ValueError("Published Detection evidence is unavailable")


def _request_provider(company_id, run_id, estimate_id, file_name, usage_events, *, version=VERSION,
                      diagnostics=None):
    from anthropic import APIError
    from agents.anthropic_adapter import build_agent_usage_event, extract_text_from_claude_response, get_anthropic_client
    from agents.estimation_v4_1_material_facts_agent import _create_message_with_hard_timeout, _json_object

    source = get_anthropic_client()
    standard = source.with_options(timeout=STANDARD_LIMIT_SECONDS, max_retries=0)
    understanding = (source.with_options(timeout=UNDERSTANDING_LIMIT_SECONDS, max_retries=0)
                     if version == PILOT_VERSION else None)

    def invoke(stage, request, validate):
        extended = understanding is not None and stage.startswith("labor93_understanding:")
        client, limit = ((understanding, UNDERSTANDING_LIMIT_SECONDS) if extended
                         else (standard, STANDARD_LIMIT_SECONDS))
        start = perf_counter()
        if diagnostics:
            diagnostics.request_started(stage, limit, request["model"])
        try:
            result = send(client, limit, stage, request, validate)
        except Exception as exc:
            reason = exc.reason if isinstance(exc, PartsCheckRequestError) else type(exc).__name__
            if isinstance(exc, PartsCheckRequestError):
                exc.limit_seconds = limit
                exc.elapsed_seconds = round(perf_counter()-start,3)
            if diagnostics:
                diagnostics.request_finished(stage, reason)
            raise
        if diagnostics:
            diagnostics.request_finished(stage)
        return result

    def send(anthropic, limit, stage, request, validate):
        started = datetime.now(UTC).isoformat()
        try:
            response = _create_message_with_hard_timeout(anthropic, timeout_seconds=limit, **request)
        except (APIError, RuntimeError) as exc:
            reason = transport_reason(exc) if version == PILOT_VERSION else type(exc).__name__
            raise PartsCheckRequestError(stage, reason, usage_unavailable=True) from exc
        if diagnostics:
            diagnostics.response_received(stage, response.stop_reason)
        event = build_agent_usage_event(
            agent_name="estimation", operation="estimation_v9_parts_check_request",
            company_id=company_id, run_id=run_id, file_name=file_name, object_id=None, object_name=None,
            model=request["model"], prompt_version=version, response=response, started_at=started,
            finished_at=datetime.now(UTC).isoformat(),
            request_diagnostics={"estimate_id": estimate_id, "stage": stage, "stop_reason": response.stop_reason},
        )
        if getattr(response, "usage", None) is None:
            event["total_cost_usd"] = None
        usage_events.append(event)
        # Diagnostic evidence only. Keep request, validation and pricing unchanged.
        try:
            from agents.anthropic_adapter import _prepare_claude_request

            effective_request = _prepare_claude_request(deepcopy(request))
            event["raw_usage"]["request_fingerprint"] = sha256(json.dumps(
                effective_request, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False,
            ).encode()).hexdigest()
            event["raw_usage"]["provider_request_id"] = str(getattr(response, "_request_id", "") or "")
            event["raw_usage"]["provider_response"] = response.model_dump(mode="json")
        except Exception as trace_error:
            event["raw_usage"]["diagnostic_error"] = type(trace_error).__name__
        try:
            if response.stop_reason != "end_turn":
                raise PartsCheckRequestError(stage, "incomplete_response")
            return validate(_json_object(extract_text_from_claude_response(response)))
        except (KeyError, TypeError, ValueError) as exc:
            event["raw_usage"]["validation_error"] = type(exc).__name__
            event["raw_usage"]["validation_reason"] = str(exc)[:2000]
            event["raw_usage"]["validation_stage"] = stage
            raise PartsCheckRequestError(stage, "invalid_response") from exc

    return invoke


def _request_cost_usd(usage_events, *, usage_unavailable):
    if usage_unavailable:
        return None
    costs = []
    for event in usage_events:
        value = event.get("total_cost_usd")
        if isinstance(value, bool):
            return None
        try:
            cost = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if not isfinite(cost) or cost < 0:
            return None
        costs.append(cost)
    return fsum(costs)


def load_estimation_cycle_cost(*, client, company_id, run_id, estimate_id, reports=None):
    """Recover the cost of the displayed estimate from persisted usage."""
    if reports is None:
        reports = _reports(client, company_id, run_id, estimate_id)
    if not reports or reports[0]["status"] != "succeeded":
        return None
    raw = reports[0].get("raw_usage") or {}
    if raw.get("usage_unavailable"):
        return None
    amount = raw.get("request_cost_usd")
    if amount is not None:
        return _request_cost_usd([{"total_cost_usd": amount}], usage_unavailable=False)
    events = (
        client.table("agent_usage_events").select("total_cost_usd")
        .eq("company_id", company_id).eq("run_id", run_id)
        .eq("operation", "estimation_v9_parts_check_request")
        .eq("raw_usage->>estimate_id", estimate_id).execute().data or []
    )
    return _request_cost_usd(events, usage_unavailable=False) if events else None


def saved_cycle_metrics(*, client, company_id, run_id, estimate_id):
    """Use the same company-scoped receipt as the cost. Never load provider responses."""
    reports = _reports(client, company_id, run_id, estimate_id)
    cost = load_estimation_cycle_cost(client=client, company_id=company_id, run_id=run_id,
                                      estimate_id=estimate_id, reports=reports)
    raw = (reports[0].get("raw_usage") or {}) if reports else {}
    trace = raw.get("diagnostics")
    if trace:
        # The receipt closes before downstream price allocation and cannot time the whole job.
        trace = dict(trace, finished=True, stage=None)
    elif raw.get("request_stage"):
        from use_cases.estimation_diagnostics import REQUESTS
        name = REQUESTS.get(raw["request_stage"].partition(":")[0], "Model")
        trace = dict(finished=True, phases={name: dict(error=raw.get("request_error") or "unknown")})
    return cost, trace


def _artifact_prefix(company_id, run_id, estimate_id):
    if not all(re.fullmatch(r"[A-Za-z0-9_-]+", part) for part in (company_id, run_id, estimate_id)):
        raise ValueError("Invalid Parts Check identity")
    return f"{company_id}/{run_id}/parts-check/{estimate_id}/"


def _read_report_payload(client, *, company_id, run_id, estimate_id, digest):
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid Parts Check artifact hash")
    path = _artifact_prefix(company_id, run_id, estimate_id) + f"{digest}.json"
    payload = download_evidence_artifact(client=client, storage_ref=f"storage://{ORIGINALS_BUCKET}/{path}",
                                         bucket=ORIGINALS_BUCKET)
    if sha256(payload).hexdigest() != digest:
        raise ValueError("Parts Check artifact changed after publication")
    return payload


@contextmanager
def _running_report(key, *, exclusive=False):
    with _LOCK:
        if exclusive and key in _RUNNING:
            raise RuntimeError("This estimate is already being calculated")
        _RUNNING.add(key)
    try:
        yield
    finally:
        with _LOCK:
            _RUNNING.discard(key)


def _write_source_pdf(path, file_name, file_bytes):
    extension = Path(file_name).suffix.lower()
    if extension == ".pdf":
        path.write_bytes(file_bytes)
    elif extension in {".png", ".jpg", ".jpeg"}:
        import pymupdf

        with pymupdf.open(stream=file_bytes, filetype=extension[1:]) as image:
            path.write_bytes(image.convert_to_pdf())
    else:
        raise ValueError("Unsupported Estimation document format")


def run_parts_check_for_estimate(*, client, estimate_id, run_id, company_id, file_name, file_bytes, inputs, ocr_package,
                                 prepare_sheet_layout=None, record_cost=None, on_stage=None, labor92_user=None, diagnostics=None):
    """Return the saved report to the same estimate worker that will price it."""
    key = (company_id, run_id, estimate_id)
    with _running_report(key, exclusive=bool(labor92_user)):
        return _run(client=client, estimate_id=estimate_id, run_id=run_id, company_id=company_id,
                    file_name=file_name, file_bytes=file_bytes, inputs=inputs, ocr_package=ocr_package,
                    prepare_sheet_layout=prepare_sheet_layout, record_cost=record_cost, on_stage=on_stage, labor92_user=labor92_user, diagnostics=diagnostics)


def _store_report(client, *, report, company_id, run_id, estimate_id):
    payload = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    digest = sha256(payload).hexdigest()
    path = _artifact_prefix(company_id, run_id, estimate_id) + f"{digest}.json"
    _upload_immutable_artifact(client=client, path=path, payload=payload, content_type="application/json",
                               bucket=ORIGINALS_BUCKET)
    return digest


def _run(*, client, estimate_id, run_id, company_id, file_name, file_bytes, inputs, ocr_package,
         prepare_sheet_layout=None, record_cost=None, on_stage=None, labor92_user=None, diagnostics=None):
    version = VERSION
    if labor92_user:
        from use_cases.labor9.runtime92 import VERSION as version
        from use_cases.labor9.preview import authorize
        authorize(client,dict(user=labor92_user,company=company_id,run=run_id,item=estimate_id))
    usage_events = []
    usage_unavailable = False
    status = "failed"
    started = datetime.now(UTC).isoformat()
    input_ids = sorted(row["input_id"] for row in inputs)
    original_sha256 = sha256(file_bytes).hexdigest()
    details = {"estimate_id": estimate_id, "input_ids": input_ids, "source_pdf_sha256": original_sha256}
    stage = "load_detection"
    report = None
    directory = None
    try:
        prior = _reports(client, company_id, run_id, estimate_id)
        if (prior and prior[0]["status"] == "succeeded" and prior[0]["raw_usage"].get("input_ids") == input_ids
                and prior[0]["raw_usage"].get("source_pdf_sha256") == original_sha256):
            cached = json.loads(_read_report_payload(
                client, company_id=company_id, run_id=run_id, estimate_id=estimate_id,
                digest=prior[0]["raw_usage"].get("report_sha256"),
            ))
            if (cached.get("estimation_version") in DOCUMENT_VERSIONS) != bool(labor92_user):
                stage = "version_conflict"
                raise ValueError("Estimate already belongs to another calculation version")
            if record_cost is not None:
                record_cost(0.0)
            return cached
        if diagnostics:
            diagnostics.checkpoint("Load evidence")
        detection = _source_event(client, company_id, run_id)
        registry = None
        references = [row["input_payload"].get("evidence", {}).get("cycle_facts_ref") for row in inputs]
        if any(references):
            stage = "load_cycle_facts"
            if not all(references) or any(ref != references[0] for ref in references):
                raise ValueError("Estimation inputs disagree on their cycle facts snapshot")
            from use_cases.cycle_facts.storage import load_registry
            evidence_run = references[0]["run_id"]
            if evidence_run != run_id and detection.get("restored_evidence_run_id") != evidence_run:
                raise ValueError("Cycle facts belong to another processing run")
            registry = load_registry(client=client, reference=references[0], company_id=company_id,
                                     run_id=evidence_run, source_sha256=original_sha256)
            if evidence_run != run_id:
                registry = {**registry, "run_id": run_id, "restored_from_run": evidence_run}
        details["detection_event_id"] = detection["id"]
        stage = "run_parts_check"
        directory = TemporaryDirectory(prefix="costerly-parts-check-")
        folder = Path(directory.name)
        pdf = folder / "source.pdf"
        _write_source_pdf(pdf, file_name, file_bytes)
        if labor92_user:
            from use_cases.labor9.runtime92 import build_report
            report = build_report(output=folder / "output", pdf=pdf, registry=registry, inputs=inputs, company=company_id,
                                  diagnostics=diagnostics,
                                  run=run_id, user=labor92_user, event_id=detection["id"], on_stage=on_stage,
                                  invoke=_request_provider(company_id, run_id, estimate_id, file_name,
                                                           usage_events, version=version, diagnostics=diagnostics))
        else:
            from tools.probe_estimation_v9 import run_parts_check
            context = build_context(inputs=inputs, event=detection, ocr_package=ocr_package,
                                    include_measurements=True, published_partition=True,
                                    **({"registry_snapshot": registry} if registry is not None else {}))
            report = run_parts_check(pdf=pdf, detection_context=context, output=folder / "output",
                                     inputs=inputs, on_stage=on_stage, request_provider=_request_provider(
                                         company_id, run_id, estimate_id, file_name, usage_events,
                                         **({"diagnostics": diagnostics} if diagnostics else {})))
        if labor92_user:
            usage_unavailable = any(o["labor93_review"].get("cost_unknown") for o in report["objects"].values())
            details["estimation_version"] = version
            details["review_groups"] = report["review_groups"]
            details["usage_unavailable"] = usage_unavailable
        expected_objects = {row["input_payload"]["object"]["object_id"] for row in inputs}
        if report["stage"] != "Parts Check" or set(report["objects"]) != expected_objects:
            raise ValueError("Parts Check must report every accepted File Review object")
        report.update(estimation_version=version, run_id=run_id, estimate_id=estimate_id,
                      source_pdf_sha256=original_sha256, detection_event_id=detection["id"], input_ids=input_ids)
        if (folder / "output" / "result.json").exists():
            report["overlay_revision"] = uuid4().hex
        if prepare_sheet_layout is not None:
            try:
                report["sheet_layout"] = prepare_sheet_layout(report)
            except Exception as exc:
                if labor92_user:
                    raise
                report_runtime_failure("parts_check.sheet_layout", exc, rfq_run_id=run_id, estimate_id=estimate_id)
                _LOG.exception("Could not prepare the CNC layout for estimate %s", estimate_id)
        stage = "publish_parts_check"
        if diagnostics:
            diagnostics.checkpoint("Save Parts")
        if (facts := report.get("cycle_facts")) is not None:
            from use_cases.cycle_facts.registry import validate_scope
            validate_scope(facts, company_id=company_id, run_id=run_id, source_sha256=original_sha256)
        # Persist the enriched revision atomically with the existing report.
        # An extra upload after model work must not become a new retry boundary.
        digest = _store_report(client, report=report, company_id=company_id, run_id=run_id, estimate_id=estimate_id)
        details.update(report_sha256=digest, source_coverage=report["source_coverage"],
                       part_rows=sum(len(obj["parts"]) for obj in report["objects"].values()))
        status = "succeeded"
        if "overlay_revision" in report:
            try:
                from use_cases.estimation_overlay_runtime import queue_overlay_pdfs

                queue_overlay_pdfs(directory, company_id=company_id, run_id=run_id, estimate_id=estimate_id,
                                   revision=report["overlay_revision"], file_name=file_name)
                directory = None
            except Exception:
                _LOG.exception("Could not queue Estimation overlays for %s", estimate_id)
    except Exception as exc:
        if stage == "version_conflict":
            # A refused request must not shadow an existing successful receipt.
            raise
        report_runtime_failure(f"parts_check.{stage}", exc, rfq_run_id=run_id, estimate_id=estimate_id,
                               **({"trace": diagnostics.runtime} if diagnostics else {}))
        details.update(failure_stage=stage, error_type=type(exc).__name__)
        if isinstance(exc, PartsCheckRequestError):
            usage_unavailable = exc.usage_unavailable
            details.update(request_stage=exc.stage, request_error=exc.reason,
                           request_limit_seconds=getattr(exc, "limit_seconds", None),
                           request_elapsed_seconds=getattr(exc, "elapsed_seconds", None))
        _LOG.warning("Parts Check %s failed for run %s: %s", stage, run_id, exc if isinstance(
            exc, PartsCheckRequestError) else type(exc).__name__)
    finally:
        if directory is not None:
            directory.cleanup()
    cost_usd = _request_cost_usd(usage_events, usage_unavailable=usage_unavailable)
    if record_cost is not None:
        record_cost(cost_usd)
    details["request_cost_usd"] = cost_usd
    if diagnostics:
        details["diagnostics"] = diagnostics.snapshot()
        if status != "succeeded":
            details["diagnostics"]["error"] = details.get("error_type", "failed")
    # The status makes the report discoverable. Publish it independently of model metrics.
    insert_agent_usage_event(client, {
        "company_id": company_id, "run_id": run_id, "file_name": file_name, "agent_name": "estimation",
        "operation": OPERATION, "model": "deterministic", "prompt_version": version, "status": status,
        "input_tokens": 0, "output_tokens": 0,
        "started_at": started, "finished_at": datetime.now(UTC).isoformat(), "raw_usage": details,
    })
    try:
        insert_agent_usage_events(client, usage_events)
    except Exception as exc:
        report_runtime_failure("parts_check.usage_persistence", exc, rfq_run_id=run_id, estimate_id=estimate_id)
        _LOG.warning("Parts Check usage persistence failed for run %s: %s", run_id, type(exc).__name__)
    return report if status == "succeeded" else None


def save_parts_sheet_layout(*, client, company_id, run_id, estimate_id, report, layout):
    """Publish an additive revision of the saved Parts report without new recognition."""
    rows = _reports(client, company_id, run_id, estimate_id)
    if not rows or rows[0]["status"] != "succeeded":
        raise ValueError("Parts Check is not ready for a layout revision")
    details = rows[0]["raw_usage"]
    current = json.loads(_read_report_payload(
        client, company_id=company_id, run_id=run_id, estimate_id=estimate_id,
        digest=details["report_sha256"],
    ))
    if current.get("sheet_layout") == layout:
        return
    if {k: v for k, v in current.items() if k != "sheet_layout"} != {
        k: v for k, v in report.items() if k != "sheet_layout"
    }:
        raise ValueError("Parts Check changed while preparing the layout")
    digest = _store_report(client, report={**current, "sheet_layout": layout},
                           company_id=company_id, run_id=run_id, estimate_id=estimate_id)
    timestamp = datetime.now(UTC).isoformat()
    insert_agent_usage_event(client, {
        "company_id": company_id, "run_id": run_id, "file_name": "",
        "agent_name": "estimation", "operation": OPERATION, "model": "deterministic",
        "prompt_version": VERSION, "status": "succeeded", "input_tokens": 0, "output_tokens": 0,
        "started_at": timestamp, "finished_at": timestamp,
        "raw_usage": {**details, "report_sha256": digest},
    })


def load_parts_check(*, client, company_id, run_id, estimate_id, include_payload=True):
    """Load only a report attached to this tenant's exact estimate and upload."""
    estimates = (client.table("rfq_estimates").select("estimate_id").eq("company_id", company_id)
                 .eq("run_id", run_id).eq("estimate_id", estimate_id).limit(1).execute().data or [])
    if not estimates:
        return {"status": "unavailable"}
    with _LOCK:
        if (company_id, run_id, estimate_id) in _RUNNING:
            return {"status": "running"}
    rows = _reports(client, company_id, run_id, estimate_id)
    if not rows:
        from use_cases.project_version_restore import restored_parts_check
        restored=restored_parts_check(client=client,company_id=company_id,run_id=run_id,
                                      estimate_id=estimate_id,include_payload=include_payload)
        return restored or {"status": "unavailable"}
    event = rows[0]
    if event["status"] != "succeeded":
        return {"status": "failed", "stage": event["raw_usage"].get("failure_stage")}
    details = event["raw_usage"]
    if not include_payload:
        return {"status": "ready", "report_sha256": details["report_sha256"],
                "part_rows": details["part_rows"], "input_ids": details.get("input_ids", ())}
    payload = _read_report_payload(client, company_id=company_id, run_id=run_id, estimate_id=estimate_id,
                                   digest=details["report_sha256"])
    return {"status": "ready", "payload": payload, "part_rows": details["part_rows"],
            "input_ids": details.get("input_ids", ())}
