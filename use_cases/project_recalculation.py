"""An explicit admin rerun consumes the saved File Review inputs, never Detection."""
from __future__ import annotations

from db.company_access import assert_run_owned
from use_cases.labor9 import DOCUMENT_VERSIONS
from use_cases.estimation_originals import StoredOriginal, load_estimation_original
from use_cases.estimation_parts_check_runtime import _reports, _source_event
from use_cases.platform_admin import require_platform_access
from use_cases.project_version_restore import restored_parts_check


def project_estimate(client, company_id, run_id, estimate_id):
    rows = (client.table("rfq_estimates")
            .select("estimate_id,objects:rfq_object_estimates(object_id,object_name,quantity,status)")
            .eq("company_id", company_id).eq("run_id", run_id).eq("estimate_id", estimate_id)
            .limit(1).execute().data or [])
    if not rows or not rows[0].get("objects"):
        raise PermissionError("This estimate is unavailable.")
    return rows[0]["objects"]


def load_recalculation(client, *, user_id, company_id, run_id, estimate_id):
    """Verify the exact source before reserving a new estimate or spending tokens."""
    require_platform_access(client, user_id)
    assert_run_owned(client, run_id, company_id)
    objects = project_estimate(client, company_id, run_id, estimate_id)
    return _read_reviewed_inputs(client, company_id, run_id, estimate_id, objects)


def _read_reviewed_inputs(client, company_id, run_id, estimate_id, objects):
    if run_id.startswith("run_combined_"):
        raise ValueError("Open the individual source file to recalculate it.")
    if any(row["status"] not in {"failed", "review_required", "completed"} for row in objects):
        raise ValueError("Wait for the current calculation to finish.")
    events = _reports(client, company_id, run_id, estimate_id)
    report = (events[0]["raw_usage"] if events else restored_parts_check(
        client=client, company_id=company_id, run_id=run_id, estimate_id=estimate_id,
        include_payload=False)) or {}
    ids = report.get("input_ids") or []
    if not ids or len(ids) != len(objects) or len(set(ids)) != len(ids):
        raise ValueError("The saved File Review inputs are incomplete.")
    inputs = (client.table("rfq_estimation_object_inputs").select("*")
              .eq("company_id", company_id).eq("run_id", run_id)
              .in_("input_id", ids).order("object_id").execute().data or [])
    if ({row["input_id"] for row in inputs} != set(ids)
            or {row["object_id"] for row in inputs} != {o["object_id"] for o in objects}):
        raise ValueError("The saved objects do not match this estimate.")
    first = inputs[0]
    original = StoredOriginal(first["original_file_ref"], first["original_content_sha256"],
                              first["original_mime_type"], first["original_size_bytes"])
    if report.get("source_pdf_sha256", original.content_sha256) != original.content_sha256:
        raise ValueError("This estimate refers to a different file.")
    for row in inputs:
        payload = row["input_payload"]
        if (payload["run_id"] != run_id or payload["company_id"] != company_id
                or payload["object"]["object_id"] != row["object_id"]
                or any(row[k] != first[k] for k in (
                    "original_file_ref", "original_content_sha256", "original_size_bytes",
                    "original_mime_type", "ocr_event_id"))):
            raise ValueError("The saved inputs do not belong to one file.")
    evidence = _source_event(client, company_id, run_id)
    if report.get("detection_event_id", evidence["id"]) != evidence["id"]:
        raise ValueError("The drawing evidence has changed since this estimate.")
    source_run = evidence.get("restored_evidence_run_id") or run_id
    ocr = (client.table("agent_usage_events").select("raw_usage")
           .eq("company_id", company_id).eq("run_id", source_run)
           .eq("id", first["ocr_event_id"]).eq("operation", "document_ocr")
           .limit(1).execute().data or [])
    from use_cases.ocr_archive import restore_usage
    package = restore_usage(client, ocr[0]["raw_usage"], company_id=company_id,
                            run_id=source_run).get("ocr_result") if ocr else None
    if not package:
        raise ValueError("The saved drawing evidence is incomplete.")
    runs = (client.table("rfq_runs").select("file_name").eq("company_id", company_id)
            .eq("run_id", run_id).limit(1).execute().data or [])
    if not runs or not runs[0].get("file_name"):
        raise ValueError("The original file is unavailable.")
    payload = load_estimation_original(client=client, company_id=company_id, stored=original)
    from use_cases.labor9 import preview_enabled
    version = report.get("estimation_version") or (events[0].get("prompt_version") if events else None)
    pilot = preview_enabled() and version in DOCUMENT_VERSIONS
    return dict(**({"labor92_replay":True} if pilot else {}), file_name=runs[0]["file_name"], file_bytes=payload, saved_inputs=inputs,
                saved_ocr=package, company_id=company_id, run_id=run_id)


def reserve_recalculation(client, *, source_id, user_id, plan, request_id):
    """The database accepts at most one fresh shell per confirmed action."""
    require_platform_access(client, user_id)
    new_id = f"{plan['run_id']}_estimate_{request_id}"
    rows = [dict(object_id=r["object_id"], object_name=r["input_payload"]["object"]["object_name"],
                 quantity=r["input_payload"]["object"]["quantity"]) for r in plan["saved_inputs"]]
    result = client.rpc("start_project_recalculation_v87", {
        "p_company_id": plan["company_id"], "p_run_id": plan["run_id"],
        "p_source": source_id, "p_target": new_id, "p_objects": rows,
    }).execute().data
    if result != new_id:
        raise RuntimeError("Could not start the new calculation.")
    return new_id, rows
