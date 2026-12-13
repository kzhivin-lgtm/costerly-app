"""Create an editable, deterministic calculation from immutable project versions."""

from copy import deepcopy
from datetime import UTC, datetime
from hashlib import sha256
import json
import re
from uuid import UUID, NAMESPACE_URL, uuid5

from db.repositories import insert_agent_usage_event
from db.supabase_client import get_supabase_client
from use_cases.detection_previews import saved_presentation_preview_ref
from use_cases.estimation_parts_check_runtime import _read_report_payload, _store_report, load_parts_check
from use_cases.material_engine_adapter import replan_material_norm_snapshot, settle_material_purchases
from use_cases.project_version_restore import _copy_preview


def _object_refs(value, ids):
    """Translate ownership fields and scoped IDs while retaining original evidence references."""
    if isinstance(value, list):
        return [_object_refs(item, ids) for item in value]
    if isinstance(value, dict):
        return {ids.get(key, key): _object_refs(item, ids) for key, item in value.items()}
    if isinstance(value, str):
        if value in ids:
            return ids[value]
        if value.startswith(("storage://", "https://")):
            return value
        for old, new in ids.items():
            if value.startswith(old + "_"):
                return new + value[len(old):]
        if ":" in value:
            return ":".join(ids.get(part, part) for part in value.split(":"))
    return value


def _offer_key(line):
    return json.dumps([line.get(field) for field in (
        "candidate_id", "currency", "purchase_kind", "purchasable_dimensions",
        "package_quantity", "kerf_mm", "price_per_purchase_unit",
    )], sort_keys=True)


def merge_material_plans(plans):
    """Pool compatible frozen supply offers and re-plan only pooled stock lines."""
    merged = {**plans[0], "lines": [], "reason_codes": [], "input_fingerprint": None}
    lists = ("object_material_costs", "unresolved_requirement_ids", "assumption_fallbacks", "material_review_order")
    maps = ("parts_check", "object_quantities", "edge_runs_by_object", "front_panel_groups", "front_panel_choices",
            "sheet_processing_choices", "material_row_exclusions", "material_unit_price_overrides", "review_purchase_overrides")
    merged.update({key: [] for key in lists})
    merged.update({key: {} for key in maps})
    grouped = {}
    changed = set()
    conflicts = set()
    for plan in plans:
        for key in lists + ("reason_codes",):
            merged[key].extend(plan.get(key) or ())
        for key in maps:
            merged[key].update(plan.get(key) or {})
        for source in plan["lines"]:
            line = deepcopy(source)
            key = line["selection_key"]
            prior = grouped.get(key)
            if prior and (_offer_key(prior) != _offer_key(line)
                          or any(row.get("purchase_quantity_is_manual") for row in (prior, line))
                          or any((row.get("object_purchases") or {}).get(oid, {}).get("manual")
                                 for row in (prior, line) for oid in (row.get("object_purchases") or {}))):
                signature = json.dumps([_offer_key(line), sorted({row["object_id"] for row in line["allocations"]})])
                key = key + "|offer=" + sha256(signature.encode()).hexdigest()[:12]
                line["selection_key"] = key
                conflicts.add(key)
                prior = grouped.get(key)
            if prior:
                prior["allocations"].extend(line["allocations"])
                prior["purchase_quantity"] += line["purchase_quantity"]
                prior["total_cost"] += line["total_cost"]
                prior.pop("object_purchases", None)
                changed.add(key)
            else:
                grouped[key] = line
    merged["lines"] = list(grouped.values())
    merged["reason_codes"] = sorted(set(merged["reason_codes"]) | ({"combined_purchase_offer_conflict"} if conflicts else set()))
    merged["status"] = "needs_review" if conflicts or any(p["status"] != "planned" for p in plans) else "planned"
    if changed:
        result = replan_material_norm_snapshot(merged, {}, merged["object_quantities"], {}, changed_keys=changed)
        if result is None:
            raise ValueError("These versions have incompatible saved material quantities")
        merged, _ = result
        merged = settle_material_purchases(merged, changed_keys=changed)
    return merged


def _source_report(client, company, version):
    source = version["snapshot"]["calculation"]["material_plan"]["plan_payload"]["parts_check_source"]
    run, estimate = source["run_id"], source["estimate_id"]
    events = (client.table("agent_usage_events").select("raw_usage").eq("company_id", company)
              .eq("run_id", run).eq("operation", "estimation_v9_parts_check").eq("status", "succeeded")
              .eq("raw_usage->>estimate_id", estimate).lte("created_at", version["approved_at"])
              .order("created_at", desc=True).limit(1).execute().data or [])
    if events:
        payload = _read_report_payload(client, company_id=company, run_id=run, estimate_id=estimate,
                                       digest=events[0]["raw_usage"]["report_sha256"])
    else:
        result = load_parts_check(client=client, company_id=company, run_id=run, estimate_id=estimate)
        payload = result.get("payload")
    if not payload:
        raise ValueError("A selected version has no saved Parts Check")
    report = json.loads(payload)
    if (set(report["input_ids"]) != set(source["input_ids"])
            or report.get("source_audit_sha256") != source.get("source_audit_sha256")):
        raise ValueError("The saved Parts Check and material plan point to different inputs")
    return report


def _combine_draft(client, company, project, versions, run, estimate):
    now = datetime.now(UTC).isoformat()
    source_names, source_ids, object_sources, plans, sheet_map = [], [], {}, [], {}
    detected, objects, lines, inputs, prices, norms, purchases = ([] for _ in range(7))
    reports = {}
    header = versions[0]["snapshot"]["file_review"]["run"]
    for version in versions:
        snapshot = version["snapshot"]
        calc = snapshot["calculation"]
        source = snapshot["document"]["source"]
        saved_plan = calc["material_plan"]["plan_payload"]
        combined_source = saved_plan.get("combined_estimate") or {}
        name = combined_source.get("name") or source["file_name"]
        source_names.append(name)
        source_ids.append(version["version_id"])
        parts = _source_report(client, company, version)
        source_map = {item["object_id"]: f"object-{len(objects)+index:03d}"
                      for index, item in enumerate(calc["objects"], 1)}
        saved_rows = {item["object_key"]: item for item in snapshot["rows"]}
        evidence = {item["object_id"]: item for item in snapshot["file_review"]["objects"]}
        part_ids = parts["input_ids"]
        source_inputs = (client.table("rfq_estimation_object_inputs").select("*").eq("company_id", company)
                         .eq("run_id", version["run_id"]).in_("input_id", part_ids).execute().data or [])
        by_object = {item["object_id"]: item for item in source_inputs}
        if not source_map.keys() <= by_object.keys():
            raise ValueError("A selected object's saved inputs are unavailable")
        plans.append(_object_refs(saved_plan, source_map))
        for old_oid, oid in source_map.items():
            obj = next(item for item in calc["objects"] if item["object_id"] == old_oid)
            evidence_row = deepcopy(evidence[old_oid])
            evidence_row.pop("id", None)
            evidence_row.update(object_id=oid, object_name=obj["object_name"], quantity=obj["quantity"],
                                object_index=len(objects)+1)
            preview = (snapshot["document"].get("previews") or {}).get(old_oid) or saved_presentation_preview_ref(evidence_row)
            if preview:
                prefix = f"storage://rfq-estimation-evidence/{company}/{version['run_id']}/{old_oid}/"
                if not preview.startswith(prefix) or ".." in preview.split("/"):
                    raise ValueError("Invalid saved preview owner")
                target = f"{company}/{run}/{oid}/{preview.rsplit('/',1)[-1]}"
                _copy_preview(client, preview.removeprefix("storage://rfq-estimation-evidence/"), target)
                for page in evidence_row.get("evidence_page_refs") or []:
                    if page.get("preview_ref"):
                        page["preview_ref"] = "storage://rfq-estimation-evidence/" + target
            detected.append(evidence_row)
            objects.append({**obj, "object_id": oid, "approved": False, "updated_at": now})
            saved_price = saved_rows[old_oid].get("sale_price_unit")
            if saved_price is None:
                raise ValueError("A selected version has no saved sale price")
            prices.append({"object_key": oid, "field": "sale_price_unit", "value": saved_price,
                           "created_at": now, "updated_at": now})
            invoice = by_object[old_oid]
            payload = invoice["input_payload"]
            inputs.append({**invoice, "input_id": str(uuid5(NAMESPACE_URL, run+"/"+invoice["input_id"])),
                           "object_id": oid, "run_id": run, "object_input_revision": 1,
                           "input_payload": {**payload, "run_id": run,
                                             "object": {**payload["object"], "object_id": oid}}})
            reports[oid] = _object_refs(parts["objects"][old_oid], source_map)
            original = (combined_source.get("objects") or {}).get(old_oid)
            if original is None:
                original = {"version_id": version["version_id"], "source_file_id": version["source_file_id"],
                            "name": name, "run_id": version["run_id"], "estimate_id": version["estimate_id"],
                            "object_id": old_oid, "original": source, "overlay_revision": parts.get("overlay_revision")}
            object_sources[oid] = {**original, "sale_price_unit": saved_price}
            sheet_map[oid] = (parts.get("source_sheets_by_object") or {}).get(old_oid, parts.get("sheets") or [])
        line_ids = {**source_map, version["estimate_id"]: estimate}
        for line in calc["lines"]:
            if line["object_id"] in source_map:
                lines.append(_object_refs(line, line_ids))
        norms.extend(_object_refs(calc.get("norm_overrides") or [], source_map))
        purchases.extend(_object_refs(calc.get("purchase_overrides") or [], source_map))

    plan = merge_material_plans(plans)
    input_ids = [item["input_id"] for item in inputs]
    audit = sha256(json.dumps(source_ids).encode()).hexdigest()
    parts_source = {"run_id": run, "estimate_id": estimate, "input_ids": input_ids,
                    "source_audit_sha256": audit, "overlay_revision": None}
    from use_cases.estimation import _FULL_COST_SOURCE

    for line in lines:
        if line.get("source") == _FULL_COST_SOURCE:
            line["raw_agent_json"]["parts_check_source"] = parts_source
    combined = {"project_id": project["project_id"], "version_ids": source_ids,
                "name": " + ".join(source_names), "objects": object_sources}
    plan.update(parts_check_source=parts_source, combined_estimate=combined)
    report = {**parts_source, "stage": "parts_check", "objects": reports, "sheets": [],
              "source_sheets_by_object": sheet_map, "source_inventory_verified": True, "scope": "combined_project"}
    digest = _store_report(client, report=report, company_id=company, run_id=run, estimate_id=estimate)
    return {"run": {**header, "project_name": project["name"], "file_name": combined["name"],
                    "client": project.get("client_name") or "unknown"},
            "estimate": {**versions[0]["snapshot"]["calculation"]["estimate"], "created_at": now, "updated_at": now},
            "objects": objects, "detected": detected, "lines": lines, "inputs": inputs, "prices": prices,
            "norms": norms, "purchases": purchases,
            "material_plan": {"plan_payload": plan, "plan_status": plan["status"], "input_fingerprint": None, "updated_at": now},
            "report": {**parts_source, "report_sha256": digest, "part_rows": sum(len(o["parts"]) for o in reports.values())}}


def combine_project_versions(*, company_id, version_ids, request_id):
    version_ids = [str(UUID(str(value))) for value in version_ids]
    if not 2 <= len(version_ids) <= 100 or len(set(version_ids)) != len(version_ids) or not re.fullmatch(r"[0-9a-f]{32}",str(request_id)):
        raise ValueError("Choose two or more versions of different files")
    client = get_supabase_client()
    rows = (client.table("project_history_visible").select("version_id,project_id,source_file_id,file_ids,run_id,estimate_id,approved_at,snapshot")
            .eq("company_id", company_id)
            .in_("version_id", version_ids).execute().data or [])
    by_id = {row["version_id"]: row for row in rows}
    projects = {row["project_id"] for row in rows}
    files = [file_id for row in rows for file_id in row["file_ids"]]
    if len(by_id) != len(version_ids) or len(projects) != 1 or len(files) != len(set(files)) or any(not row["file_ids"] for row in rows):
        raise ValueError("Choose one version per file within the same project")
    project_id, = projects
    project, = (client.table("project_history_projects").select("project_id,name,client_name").eq("company_id", company_id)
                .eq("project_id", project_id).limit(1).execute().data or [])
    run = "run_combined_" + request_id
    estimate = run + "_estimate"
    existing = (client.table("agent_usage_events").select("status").eq("company_id",company_id).eq("run_id",run)
                .eq("operation","project_combination_costs").eq("status","succeeded").limit(1).execute().data or [])
    if existing:
        existing_plan = (client.table("rfq_estimate_material_plans").select("plan_payload")
                         .eq("company_id",company_id).eq("estimate_id",estimate).limit(1).execute().data or [])
        if not existing_plan or existing_plan[0]["plan_payload"]["combined_estimate"]["version_ids"] != version_ids:
            raise ValueError("This combination request has different source versions")
        return {"run_id": run, "estimate_id": estimate, "project_id": project_id}
    duplicate = (client.table("project_history_visible").select("version_id")
                 .eq("company_id", company_id).eq("project_id", project_id)
                 .eq("file_ids", "{" + ",".join(sorted(files)) + "}").limit(1).execute().data or [])
    if duplicate:
        raise ValueError("These files have already been combined")
    draft = _combine_draft(client,company_id,project,[by_id[vid] for vid in version_ids],run,estimate)
    result = client.rpc("create_combined_project_estimate_v5", {"p_company_id": company_id, "p_project_id": project_id,
        "p_versions": version_ids, "p_request": request_id, "p_draft": draft}).execute().data
    if not isinstance(result,dict) or result.get("estimate_id") != estimate:
        raise RuntimeError("The combined calculation could not be created")
    from use_cases.estimation import apply_material_plan_allocations
    import pandas as pd
    lines = [{**line, "estimate_id": estimate} for line in draft["lines"]]
    contexts = {row["object_id"]: {**row, "run_id": run, "estimate_id": estimate} for row in draft["objects"]}
    apply_material_plan_allocations(client, estimate_id=estimate, plan_snapshot=draft["material_plan"]["plan_payload"],
                                    preserve_labor=True, pricing_only=True, source_lines=pd.DataFrame(lines),
                                    object_contexts=contexts)
    insert_agent_usage_event(client, {"company_id": company_id,"run_id": run,"status":"succeeded",
        "agent_name":"orchestration","operation":"project_combination_costs","model":"deterministic",
        "prompt_version":"all-projects-v1","total_cost_usd":0,"raw_usage":{"estimate_id":estimate}})
    return {**result, "project_id": project_id}
