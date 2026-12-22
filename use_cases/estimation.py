from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
import json
import hashlib
import logging
from math import ceil, floor, isfinite
import re
from typing import Any

from db.repositories import (
    fetch_company_overhead_settings,
    fetch_company_overhead_monthly,
    fetch_rfq_estimate_pricing_overrides,
    fetch_rfq_estimate_lines,
    fetch_rfq_estimate_lines_for_object,
    fetch_rfq_estimate_material_plan,
    fetch_rfq_object_estimates,
    fetch_rfq_object_confirmation,
    fetch_rfq_object_quantity,
    fetch_rfq_detected_objects,
    fetch_rfq_detected_object_presentation,
    fetch_rfq_run,
    update_rfq_estimate_line,
    update_rfq_detected_object,
    update_rfq_object_estimate_approved,
    update_rfq_object_estimate_quantity,
    update_rfq_object_estimate_progress,
    update_rfq_object_estimate_totals,
    upsert_rfq_estimate_material_norm_override,
    upsert_rfq_estimate_material_purchase_override,
    upsert_rfq_estimate_lines,
    upsert_rfq_estimate_material_plan,
    mark_rfq_estimate_material_plan_stale,
    reset_rfq_object_estimate_approvals,
    upsert_rfq_estimate_shell,
)
from db.supabase_client import get_supabase_client
from db.company_access import assert_estimate_owned, assert_run_owned
from state.company_auth import company_auth_enabled
from state.session import get_company_id
from models.estimation import ObjectEstimateSeed
from use_cases.estimation_glass_parts import GLASS_SET_NAME, GLASS_SET_REQUIREMENT
from use_cases.estimation_mirror_parts import MIRROR_SET_NAME, MIRROR_SET_REQUIREMENT
from use_cases.material_normalization import canonical_material_display_name, material_catalog_display_label
from use_cases.price_source_taxonomy import source_family_for_catalog_family
from use_cases.retry import read_with_retry
from use_cases.detection_previews import saved_presentation_preview_ref
from use_cases.labor_hours import overrides_from_lines, override_lines, validate_hours
from use_cases.estimation_front_panels import FRONT_PART_ROLES as _FRONT_PART_ROLES, front_panel_controls
from use_cases.estimation_labor_v1 import load_object_labor, object_labor_metrics, preparation_pay_metrics, sheet_layout_basis, labor_work_metrics
from use_cases.estimation_parts_check_runtime import load_parts_check
from use_cases.machinery import load_sheet_processing_machinery
from use_cases.overhead_engine import estimate_object_overhead, with_production_capacity
from observability.runtime import LABOR_BUILD_VERSION
from use_cases.part_coating import calculate_part_coating, coating_material_rows
from use_cases.subcontracted_work import COATING_ROUTE, SERVICE_FIELDS, choices_from_lines, choice_lines, split_costs, validate_amount


_FULL_COST_SOURCE = "object_costs_v3_1"


def _full_cost_context(client, obj, plan, settings=None, *, preserve_labor=False, parallel_reads=False):
    from db.repositories import fetch_company_production_labor_rate
    company = str(obj["company_id"])
    if parallel_reads:
        # Last Estimate only: identical canonical inputs, bounded local read join.
        # No state/widget access or writes occurs in these workers. Cost math
        # and persistence still run afterwards on the caller, in existing order.
        with ThreadPoolExecutor(max_workers=4, thread_name_prefix="last-estimate-cost-read") as pool:
            capacity = pool.submit(with_production_capacity, client, company,
                settings if settings is not None else _first_row(fetch_company_overhead_settings(client, company)))
            monthly = pool.submit(fetch_company_overhead_monthly, client, company)
            wage = None if preserve_labor else pool.submit(fetch_company_production_labor_rate, client, company)
            machinery = None if preserve_labor else pool.submit(load_sheet_processing_machinery, client, company)
            parts = None if preserve_labor else pool.submit(load_parts_check, client=client, company_id=company,
                run_id=str(obj["run_id"]), estimate_id=str(obj["estimate_id"]), include_payload=False)
            return {"labor_hourly_rate": wage.result() if wage else None, "settings": capacity.result(), "monthly": _first_row(monthly.result()),
                    "machinery": machinery.result() if machinery else {}, "plan": plan,
                    "parts": parts.result() if parts else {}, "preserve_labor": preserve_labor}
    return {
        "labor_hourly_rate": None if preserve_labor else fetch_company_production_labor_rate(client, company),
        "settings": with_production_capacity(client, company, settings if settings is not None else _first_row(fetch_company_overhead_settings(client, company))),
        "monthly": _first_row(fetch_company_overhead_monthly(client, company)),
        "machinery": {} if preserve_labor else load_sheet_processing_machinery(client, company), "plan": plan,
        "parts": {} if preserve_labor else load_parts_check(client=client, company_id=company,
                                  run_id=str(obj["run_id"]), estimate_id=str(obj["estimate_id"]), include_payload=False),
        "preserve_labor": preserve_labor,
    }


def _full_cost_summary(client, *, estimate_id, obj, lines, material_batch, context, persist=True):
    """Use the same saved inputs and Labor math as Object Detail, once per basis."""
    # The saved plan is the priced configuration. List quantity is the number
    # of copies to sell, not a divisor or a new physical costing instruction.
    quantity = _number((context["plan"].get("object_quantities") or {}).get(
        str(obj["object_id"]), obj.get("quantity")), 1) or 1
    overrides = overrides_from_lines(lines)
    plan = context["plan"]
    line_records = lines.to_dict("records")
    subcontract_choices = choices_from_lines(line_records)
    saved = next((row.get("raw_agent_json") for row in line_records
                  if row.get("source") == _FULL_COST_SOURCE), None)
    coating_machinery = context['machinery']
    if context.get('preserve_labor') and isinstance(saved, dict):
        coating_machinery = {'availability': {'finish_wet_spray_booth':
                            (saved.get('part_coating') or {}).get('booth_availability')}}
    if (_number(overrides.get('part-coating'), 0) > 0
            and not (coating_machinery.get('availability') or {}).get('finish_wet_spray_booth')):
        coating_machinery = {'availability': {'finish_wet_spray_booth': 'in_house'}}
    coating = saved['part_coating'] if context.get('pricing_only') else calculate_part_coating(
        plan, object_id=str(obj['object_id']), source_lines=line_records,
        machinery=coating_machinery, route_choice=subcontract_choices.get(COATING_ROUTE))
    # The purchase table is authoritative, including shared-stock allocation,
    # glass/mirror packages and policy rows. Do not substitute legacy line costs.
    projected = _object_detail_material_rows(plan, lines, str(obj["object_id"]), apply_route=False, coating=coating)
    route_choice = (plan.get("sheet_processing_choices") or {}).get(str(obj["object_id"]))
    state = None
    procurement = None
    availability = context.get("machinery", {}).get("availability") or {}
    external_route = route_choice == "subcontractor" or (route_choice is None and
        availability.get("wood_cnc_router") == "not_in_house" and availability.get("wood_panel_saw") == "not_in_house")
    if external_route and not context.get("preserve_labor"):
        state = load_object_labor(client, identity=(str(obj["company_id"]), str(obj["run_id"]), estimate_id, str(obj["object_id"])),
            plan=plan, parts_result=context["parts"] if "payload" in context["parts"] else None,
            machinery_loader=lambda *_: context["machinery"], wage_loader=lambda *_: context.get("labor_hourly_rate"))
        procurement = (state.get("result") or {}).get("procurement")
    elif external_route:
        prior = next((row.get("raw_agent_json") for row in lines.to_dict("records") if row.get("source") == _FULL_COST_SOURCE), {}) or {}
        procurement = prior.get("sheet_procurement")
    if procurement:
        from use_cases.sheet_processing_route import material_rows
        projected = material_rows(projected, procurement)
    projected, subcontracted = split_costs(projected, subcontract_choices)
    subcontract_total = round(sum(item["amount"] for item in subcontracted.values() if item["amount"] is not None), 2)
    planned = bool(_material_rows_from_plan(plan, object_id=str(obj["object_id"]))
                   or (plan.get("parts_check") or {}).get(str(obj["object_id"])))
    amounts = [row.get("total", row.get("cost")) for row in projected]
    if planned or subcontracted or (plan.get("material_row_exclusions") or {}).get(str(obj["object_id"])):
        material_batch = round(sum(_number(value, 0) for value in amounts), 2)
    material_partial = bool(external_route and (not procurement or procurement.get("layout_partial", False))) or any(
        item["amount"] is None for item in subcontracted.values()
    ) or any(value is None or (isinstance(value, float) and not isfinite(value)) for value in amounts)
    checked = (plan.get("parts_check") or {}).get(str(obj["object_id"])) or {}
    material_partial |= bool(checked.get("unpriced_requirements") or checked.get("has_unresolved_demands"))
    from use_cases.solid_wood import calculate_solid_wood
    solid_basis = None if context.get('preserve_labor') else calculate_solid_wood(plan, object_id=str(obj['object_id']), machinery=context.get('machinery'))
    if context.get("preserve_labor"):
        if not isinstance(saved, dict) or not saved.get("labor_blocks"):
            raise ValueError("The saved labor totals are not available yet.")
        labor_basis = saved["labor_basis_sha256"]
    else:
        labor_basis = hashlib.sha256(json.dumps({
            "version": _FULL_COST_SOURCE, "build": LABOR_BUILD_VERSION,
            "object_id": obj["object_id"], "estimate_id": estimate_id, "company_id": obj["company_id"],
            "quantity": quantity, "overrides": overrides, "labor_hourly_rate": context.get("labor_hourly_rate"), "machinery": context["machinery"], "sheet_processing_choice": route_choice,
            "source": plan.get("parts_check_source"),
            **({'solid_wood_basis': solid_basis['basis_sha256']} if solid_basis['parts'] else {}),
            "sheets": (plan["front_material_source_sheet_basis"] if "front_material_source_sheet_basis" in plan else sheet_layout_basis(plan)), "parts": context["parts"],
        }, sort_keys=True, default=str).encode()).hexdigest()
    cost_settings = {key: value for key, value in context["settings"].items()
                     if key not in {"delivery_minimum", "installation_minimum"}}
    basis = hashlib.sha256(json.dumps({"cost_basis": "priced_configuration_v1", "labor_basis": labor_basis,
        "coating_basis": coating['basis_sha256'], "materials": material_batch, "subcontracted_work": subcontracted,
                                           "materials_partial": material_partial, "settings": cost_settings, "monthly": context["monthly"],
        **({"additional_work_hours_per_item": overrides["additional-work"]} if "additional-work" in overrides else {})
    }, sort_keys=True, default=str).encode()).hexdigest()
    if isinstance(saved, dict) and saved.get("basis_sha256") == basis:
        return saved, False
    if isinstance(saved, dict) and saved.get("labor_basis_sha256") == labor_basis:
        labor = saved["labor"]
        sheet_labor = saved["labor_blocks"]["sheet_processing"]
        assembly_labor = saved["labor_blocks"]["assembly"]
        preparation_labor = saved["labor_blocks"].get("preparation_packing")
        preparation_audit = saved.get("preparation_packing")
        additional_audit = saved.get('additional_assembly')
        solid_audit = saved.get('solid_wood')
        hardware_audit = saved.get('hardware_fitting')
        labor_work = saved.get("labor_work")
        if labor_work is not None and not context.get('pricing_only'):
            from use_cases.estimation_labor_v1 import with_coating_work
            labor_work = with_coating_work(labor_work, coating, quantity=quantity, overrides=overrides,
                                           hourly_rate=saved.get('labor_hourly_rate'))
            labor = labor_work['labor']
    else:
        state = state or load_object_labor(
            client, identity=(str(obj["company_id"]), str(obj["run_id"]), estimate_id, str(obj["object_id"])),
            plan=plan, parts_result=context["parts"] if "payload" in context["parts"] else None,
            machinery_loader=lambda *_: context["machinery"], wage_loader=lambda *_: context.get("labor_hourly_rate"),
        )
        labor_work = labor_work_metrics({**state, 'coating': coating}, quantity=quantity, overrides=overrides)
        sheet_labor, assembly_labor, labor = (labor_work[key] for key in ('sheet-processing', 'assembly-stage', 'labor'))
        preparation_labor = labor_work['preparation-packing']
        preparation_audit = state.get("preparation")
        additional_audit = state.get('additional_assembly')
        solid_audit = state.get('solid_wood')
        from use_cases.block_assembly import partition_block_assembly
        hardware_audit = partition_block_assembly(state['assembly'])[1] if state.get('assembly') else None
    if context.get('pricing_only'):
        from use_cases.overhead_engine import reprice_overhead_materials
        overhead = reprice_overhead_materials(saved['overhead'], material_cost=material_batch + subcontract_total,
            labor_cost=float(labor['total']), partial=material_partial or bool(labor['partial']))
    else:
        overhead = estimate_object_overhead(
            estimate_id=estimate_id, object_id=str(obj["object_id"]), company_id=str(obj["company_id"]),
            settings=context["settings"], overhead_monthly=context["monthly"],
            labor_hours=labor["hours"] if labor else None, labor_cost=labor["total"] if labor else None,
            material_cost=material_batch + subcontract_total, partial=material_partial or bool(labor and labor["partial"]),
        )
    labor_batch = float(labor["total"]) if labor else 0
    overhead_batch = overhead["cost"] if overhead["cost"] is not None else 0
    net = round(material_batch + labor_batch + overhead_batch + subcontract_total, 2)
    vat = round(net * _number(context["settings"].get("vat_percent"), 18) / 100, 2)
    partial = material_partial or not labor or labor["partial"] or overhead["status"] != "ready"
    summary = {"version": _FULL_COST_SOURCE, "build": LABOR_BUILD_VERSION,
               "basis_sha256": basis, "labor_basis_sha256": labor_basis, "quantity": quantity,
               "labor_hourly_rate": ((saved or {}).get("labor_hourly_rate", 50) if context.get("preserve_labor") else context.get("labor_hourly_rate") or 50),
               "materials_batch": material_batch, "summary_materials": projected, "subcontracted_work": subcontracted,
               "sheet_processing_choice": route_choice, "sheet_procurement": procurement, "labor": labor, "overhead": overhead,
               "quantity_basis": "per_priced_configuration",
               "partial": bool(partial), "self_cost_ex_vat": net, "vat_amount": vat,
               "self_cost_total": round(net + vat, 2),
               "labor_blocks": {"sheet_processing": sheet_labor, "assembly": assembly_labor,
                                **({'part_production': labor_work['part-production'], 'solid_wood': labor_work['solid-wood']}
                                   if solid_audit and labor_work else {}),
                                **({"preparation_packing": preparation_labor} if preparation_audit is not None or preparation_labor is not None else {}),
                                **({"part_coating": labor_work['part-coating']} if labor_work and (
                                    'part-coating' in overrides or coating['batches'] or coating['issues']) else {})},
               "part_coating": coating,
               **({'solid_wood': solid_audit} if solid_audit else {}),
               "preparation_packing": preparation_audit,
               "additional_assembly": additional_audit,
               "hardware_fitting": hardware_audit,
               **({"labor_work": labor_work} if labor_work is not None else {}),
               "parts_check_source": plan.get("parts_check_source"),
               "previous_totals": saved.get("previous_totals") if isinstance(saved, dict) else {
                   key: None if isinstance(obj.get(key), float) and not isfinite(obj[key]) else obj.get(key)
                   for key in ("self_cost_ex_vat", "vat_amount", "self_cost_total", "approved")
               }}
    # Existing JSON diagnostics rows keep the full breakdown, not another charge.
    summary = json.loads(json.dumps(summary, default=str))
    if persist:
        upsert_rfq_estimate_lines(client, lines=[{
            "estimate_id": estimate_id, "object_id": str(obj["object_id"]), "company_id": str(obj["company_id"]),
            "line_id": f'{obj["object_id"]}__full_cost_v3_1', "section": "overhead", "source": _FULL_COST_SOURCE,
            "group_name": "Cost calculation", "item_name": "Materials + Labor + Overhead",
            "cost": 0, "sort_order": 99000, "needs_price": False,
            "needs_review": summary["partial"], "raw_agent_json": summary,
        }])
    return summary, True



def _upgrade_live_sheet_costs(client, *, estimate_id, company_id, plan):
    from use_cases.material_engine_adapter import rebalance_saved_sheet_costs
    updated, changed = rebalance_saved_sheet_costs(plan)
    if not changed:
        return False
    apply_material_plan_allocations(client, estimate_id=estimate_id, plan_snapshot=updated,
                                    changed_requirements=changed, preserve_labor=True)
    upsert_rfq_estimate_material_plan(client, estimate_id=estimate_id, company_id=str(company_id), plan_payload=updated)
    plan.clear()
    plan.update(updated)
    return True


def _ensure_full_object_costs(client, *, estimate_id, objects, plan, settings, parallel_reads=False):
    if objects.empty or not plan.get("parts_check_source"):
        return
    eligible = objects[objects["status"].isin(["completed", "review_required"])]
    if eligible.empty:
        return
    obj = {**eligible.iloc[0].to_dict(), "estimate_id": estimate_id}
    context = _full_cost_context(client, obj, plan, settings, **(
        {"parallel_reads": True} if parallel_reads else {}
    ))
    all_lines = fetch_rfq_estimate_lines(client, estimate_id)
    for _, row in eligible.iterrows():
        obj = {**row.to_dict(), "estimate_id": estimate_id}
        lines = all_lines[all_lines["object_id"] == obj["object_id"]] if not all_lines.empty else all_lines
        summary = _recalculate_object_estimate_totals(
            client, estimate_id=estimate_id, object_id=str(obj["object_id"]), object_row=obj,
            settings=settings, lines_df=lines.copy(), plan_snapshot=plan, cost_context=context,
        )
        if summary:
            if 'proposal_input_basis' not in objects.columns:
                objects['proposal_input_basis'] = None
            objects.loc[objects['object_id'] == obj['object_id'], 'proposal_input_basis'] = summary.get('basis_sha256')
            objects.loc[objects["object_id"] == obj["object_id"], "cost_partial"] = int(summary.get("partial", False))
            for field in ("self_cost_ex_vat", "vat_amount", "self_cost_total", "approved"):
                if field in summary:
                    if field != "approved" and field in objects.columns and objects[field].dtype.kind in "iu":
                        # A previously integral estimate can acquire fractional
                        # labor costs. Pandas3 rejects cents in an int64 column.
                        objects[field] = objects[field].astype(float)
                    objects.loc[objects["object_id"] == obj["object_id"], field] = summary[field]
            if summary.get("partial"):
                objects.loc[objects["object_id"] == obj["object_id"], "status"] = "review_required"


_ASSUMPTION_MATERIAL_DISPLAY_NAMES = {
    "mdf_hdf": "MDF",
    "melamine_faced_particleboard": "LDSP",
    "particleboard": "Particleboard",
    "fibreboard_hardboard": "Hardboard",
    "timber_solid_wood_panel": "Solid wood panel",
    "paint_lacquer_stain": "Paint finish",
    "metal_round_bar_rod_wire": "Furniture leg",
    "purchased_fabricated_component": "Furniture leg",
}
_ASSUMPTION_ROLE_WORDS = frozenset({
    "cabinet", "carcass", "facade", "table", "seat", "worktop", "countertop",
    "drawer", "panel", "backing", "sheet", "leg",
})
_COATING_MATERIAL_FAMILIES = frozenset({
    "wood_coatings", "metal_coatings", "paint_lacquer_stain",
})
_MATERIAL_POLICY_SPECS = (
    ("consumables", "Consumables", "consumables_percent", "materials", 5.0),
    ("paint_consumables", "Paint consumables", "paint_consumables_percent", "coatings", 10.0),
    ("packaging", "Packaging", "packaging_percent", "materials", 1.0),
)


def _assert_screen_estimate_access(
    client: Any, estimate_id: str, *, company_id: str | None = None,
) -> None:
    if company_auth_enabled():
        assert_estimate_owned(client, estimate_id, company_id or get_company_id())


def _material_plan_status(row: Any) -> str:
    if not isinstance(row, dict):
        return "pending"
    return str(row.get("plan_status") or (row.get("plan_payload") or {}).get("status") or "pending")


def _invalidate_and_queue_material_plan(
    client: Any,
    *,
    estimate_id: str,
    company_id: str,
    run_id: str,
    reason_code: str,
    previous_plan: dict[str, Any] | None = None,
) -> Future:
    """Invalidate every object approval, then queue one estimate-wide rebuild."""
    mark_rfq_estimate_material_plan_stale(
        client,
        estimate_id=estimate_id,
        company_id=company_id,
        reason_code=reason_code,
        **({"previous_plan": previous_plan} if previous_plan is not None else {}),
    )
    reset_rfq_object_estimate_approvals(client, estimate_id=estimate_id)
    # Local import avoids the existing runtime -> estimation dependency cycle.
    from use_cases.estimation_runtime import queue_material_plan_recalculation

    return queue_material_plan_recalculation(
        estimate_id=estimate_id,
        run_id=run_id,
        company_id=company_id,
    )


def start_estimation_for_run(
    *,
    run_id: str,
    company_id: str,
    ignored_object_ids: set[str] | None = None,
    estimate_id: str | None = None,
) -> dict[str, Any]:
    """Create pending estimation records for all detected RFQ objects.

    Called when the user leaves File Review for Objects Estimation. This does
    not call Claude yet; it only creates stable DB work items that the future
    Estimation Agent can fill object by object.
    """
    client = get_supabase_client()
    if company_auth_enabled():
        assert_run_owned(client, run_id, company_id)
    run_df = fetch_rfq_run(client, run_id)
    objects_df = fetch_rfq_detected_objects(client, run_id)
    ignored_object_ids = ignored_object_ids or set()

    if run_df.empty:
        raise RuntimeError(f"RFQ run not found in Supabase: {run_id}")

    seeds = [
        ObjectEstimateSeed(
            run_id=run_id,
            company_id=company_id,
            object_id=str(row.get("object_id")),
            object_name=str(row.get("object_name") or "Untitled object"),
            quantity=float(row.get("quantity") or 1),
        )
        for _, row in objects_df.iterrows()
        if str(row.get("object_id")) not in ignored_object_ids
    ]

    estimate_id = estimate_id or build_estimate_id(run_id)
    object_estimates = [
        {
            "estimate_id": estimate_id,
            "run_id": seed.run_id,
            "company_id": seed.company_id,
            "object_id": seed.object_id,
            "object_name": seed.object_name,
            "quantity": seed.quantity,
            "status": "pending",
        }
        for seed in seeds
    ]

    upsert_rfq_estimate_shell(
        client,
        estimate_id=estimate_id,
        run_id=run_id,
        company_id=company_id,
        object_estimates=object_estimates,
    )

    return {
        "estimate_id": estimate_id,
        "run_id": run_id,
        "object_count": len(object_estimates),
        "status": "pending",
    }


def build_estimate_id(run_id: str) -> str:
    estimate_stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    return f"{run_id}_estimate_{estimate_stamp}"


_VISIBLE_PARTS = (
    ("LED", {"led_strip_run"}),
    ("Mirror", {"mirror", "mirror_glass"}),
    ("Glass boxes", {"glass_box", "glass_box_lid", "glass_box_bottom", "glass_box_long_wall", "glass_box_end_wall"}),
)


def _object_visible_materials(plan: dict[str, Any], checked: dict[str, Any], object_id: str) -> str:
    """Summarize one facade material and the visible features of this object."""
    roles = {part.get("component_role") for part in checked.get("parts", ())}
    front_area: dict[str, float] = {}
    front_groups = (plan.get('front_panel_groups') or {}).get(object_id) or ()
    front_requirements = {group['id'] for group in front_groups}
    front_parts = {pid for group in front_groups for pid in group.get('part_ids', ())}
    timber_features = set()
    for line in plan.get("lines") or ():
        allocations = [a for a in line.get("allocations") or () if a.get("object_id") == object_id]
        if not allocations:
            continue
        family, *keys = str(line.get("selection_key") or "").split("|")
        attrs = dict(key.split("=", 1) for key in keys if "=" in key)
        stock_family = family.split(':')[2] if family.startswith('assumption:') and len(family.split(':')) > 2 else family
        if family == "mirror":
            roles.add("mirror")
        if family == "hardware_electrical_component" and str(line.get("display_name") or "").lower().startswith("led strip"):
            roles.add("led_strip_run")
        for allocation in allocations:
            from use_cases.material_engine import allocation_part_id
            part_id = str(allocation_part_id(allocation) or "")
            parts = part_id.rsplit(":", 2)
            role = parts[-2] if len(parts) >= 3 else ''
            if role:
                roles.add(role)
            if stock_family == 'timber_solid_wood_panel':
                thickness = attrs.get('thickness') or (line.get('label_specifications') or {}).get('thickness_mm')
                dimension = f'{_format_number(float(thickness))} mm ' if thickness and _number(thickness, 0) > 0 else ''
                kind = 'worktop' if 'worktop' in role else 'shelf' if 'shelf' in role else 'panel'
                timber_features.add(f'{dimension}solid wood {kind}')
            if (role in _FRONT_PART_ROLES or part_id in front_parts
                    or allocation.get('material_requirement_id') in front_requirements) and family:
                entity = _ASSUMPTION_MATERIAL_DISPLAY_NAMES.get(family) or source_family_for_catalog_family(family)
                if family == "mdf_hdf" and attrs.get("board_type") in {"mdf", "hdf"}:
                    entity = attrs["board_type"]
                label = line.get('display_name') or canonical_material_display_name(entity, {"thickness_mm": attrs.get("thickness")})
                front_area[label] = front_area.get(label, 0) + _number(allocation.get("area_mm2"), 0)
    labels = []
    if front_area:
        labels.append(f"Visible panels: {max(front_area, key=front_area.__getitem__)}")
    elif roles & _FRONT_PART_ROLES:
        labels.append("Visible panels")
    labels.extend(sorted(timber_features))
    labels.extend(label for label, component_roles in _VISIBLE_PARTS if roles & component_roles)
    return " · ".join(labels)


def load_objects_estimation_data(estimate_id: str, *, parallel_reads: bool = False,
                                  company_id: str | None = None) -> dict[str, Any]:
    """Load current object estimate statuses for the Objects Estimation screen."""
    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id, **({"company_id": company_id} if parallel_reads else {}))
    if parallel_reads:
        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="last-estimate-project-read") as pool:
            objects_future = pool.submit(read_with_retry, lambda: fetch_rfq_object_estimates(client, estimate_id))
            overrides_future = pool.submit(read_with_retry, lambda: fetch_rfq_estimate_pricing_overrides(client, estimate_id))
            plan_future = pool.submit(read_with_retry, lambda: fetch_rfq_estimate_material_plan(client, estimate_id))
            objects_df, overrides_df = objects_future.result(), overrides_future.result()
            try:
                material_plan_df = plan_future.result()
            except Exception:
                material_plan_df = None
    else:
        objects_df = read_with_retry(lambda: fetch_rfq_object_estimates(client, estimate_id))
        overrides_df = read_with_retry(lambda: fetch_rfq_estimate_pricing_overrides(client, estimate_id))
        try:
            material_plan_df = read_with_retry(lambda: fetch_rfq_estimate_material_plan(client, estimate_id))
        except Exception:
            material_plan_df = None
    material_plan_row = (
        material_plan_df.iloc[0].to_dict()
        if material_plan_df is not None and not material_plan_df.empty
        else None
    )
    material_plan = dict((material_plan_row or {}).get("plan_payload") or {})
    from use_cases.project_manual_items import manual_rows
    sale_price_overrides = _pricing_overrides_by_object(overrides_df)
    settings: dict[str, Any] = {}
    if not objects_df.empty:
        company_id = str(objects_df.iloc[0].get("company_id") or "")
        if company_id:
            settings = _first_row(fetch_company_overhead_settings(client, company_id))
    from use_cases.project_version_restore import issued_project_pricing, restored_calculation_context, restored_calculation_unchanged
    restored = restored_calculation_context(client, company_id=company_id,
        run_id=str(objects_df.iloc[0].get('run_id') or '') if not objects_df.empty else '')
    if restored:
        settings={**settings, **(restored.get('pricing_settings') or {}),
                  'advance_payment_percent':restored.get('advance_payment_percent')}
    pristine = restored_calculation_unchanged(restored, estimate_id=estimate_id,
        objects=objects_df.to_dict('records'), plan_row=material_plan_row)
    vat_percent = _number(settings.get("vat_percent"), 18)
    markup_percent = _number(settings.get("sale_price_markup_percent"), 30)
    combined = material_plan.get('combined_estimate') or {}
    if not restored and not combined:
        if _upgrade_live_sheet_costs(client, estimate_id=estimate_id, company_id=company_id, plan=material_plan):
            objects_df = fetch_rfq_object_estimates(client, estimate_id)
        _ensure_full_object_costs(client, estimate_id=estimate_id, objects=objects_df,
                                 plan=material_plan, settings=settings,
                                 **({"parallel_reads": True} if parallel_reads else {}))
    delivery_percent = _number(settings.get("delivery_percent"), 3)
    installation_percent = _number(settings.get("installation_percent"), 10)
    arch_enabled = not _number(settings.get("design_bureau_commission_percent"), 0)
    arch_percent = _project_integer_term(overrides_df, "architectural_percent", minimum=0, maximum=100)
    checked_objects = material_plan.get("parts_check") or {}
    rows = []
    for _, item in objects_df.iterrows():
        row = item.to_dict()
        object_id = str(row.get("object_id") or "")
        quantity = _number(row.get("quantity"), 1)
        checked = checked_objects.get(object_id) or {}
        visible_materials = _object_visible_materials(material_plan, checked, object_id)
        status = str(row.get("status") or "pending")
        self_cost = None if object_id in material_plan.get("uncosted_items",()) else row.get("self_cost_ex_vat")
        priced = status in {"completed", "review_required"} and self_cost is not None
        sale_price_unit = _suggested_sale_price(self_cost, markup_percent) if priced else None
        sale_price_overridden = priced and row.get("object_id") in sale_price_overrides
        if sale_price_overridden:
            sale_price_unit = sale_price_overrides[row.get("object_id")]
        rows.append(
            {
                "object_key": row.get("object_id"),
                "proposal_input_basis": row.get("proposal_input_basis"),
                "name": row.get("object_name"),
                "materials": visible_materials,
                "quantity": quantity,
                "self_cost_unit": self_cost if self_cost is not None else status,
                "cost_partial": _number(row.get("cost_partial"), 0) > 0,
                "status": status,
                "progress_percent": row.get("progress_percent"),
                "progress_label": row.get("progress_label"),
                "progress_updated_at": row.get("progress_updated_at"),
                "sale_price_unit": sale_price_unit,
                "sale_price_total": _line_total(sale_price_unit, quantity),
                "sale_price_overridden": sale_price_overridden,
                "suggestion": ("Price from source version" if combined and sale_price_overridden
                               and sale_price_unit == (combined.get("objects") or {}).get(object_id, {}).get("sale_price_unit")
                               else "" if combined else f"suggested: SC + {_format_number(markup_percent)}%"),
                "reviewed": bool(row.get("approved")),
                "details_available": bool(checked or visible_materials or
                                          _material_rows_from_plan(material_plan, object_id=object_id)),
            }
        )

    rows.extend(manual_rows(overrides_df))
    project_costs, summary = _objects_project_pricing(
        rows,
        sale_price_overrides,
        vat_percent=vat_percent,
        delivery_percent=delivery_percent,
        installation_percent=installation_percent,
        delivery_minimum=_number(settings.get("delivery_minimum"), 0),
        installation_minimum=_number(settings.get("installation_minimum"), 0),
        architectural_percent=arch_percent if arch_enabled else 0,
    )
    production_days = production_time_from_overrides(overrides_df)
    advance_percent = _optional_advance_payment(settings)
    if pristine and restored.get("version_id"):
        from pandas import DataFrame

        issued = issued_project_pricing(client, company_id=company_id, version_id=restored["version_id"])
        issued_overrides = DataFrame(issued.get("pricing_overrides") or [])
        issued_rows = {str(row.get("object_key")): row for row in issued.get("rows") or []}
        if (
            isinstance(issued.get("summary"), dict)
            and issued["summary"].get("total") is not None
            and isinstance(issued.get("project_costs"), list)
            and issued_rows.keys() == {str(row.get("object_key")) for row in rows}
            and manual_rows(issued_overrides) == manual_rows(overrides_df)
            and _pricing_overrides_by_object(issued_overrides) == sale_price_overrides
            and production_time_from_overrides(issued_overrides) == production_days
            and _project_integer_term(issued_overrides, "architectural_percent", minimum=0, maximum=100) == arch_percent
        ):
            for row in rows:
                saved = issued_rows[str(row["object_key"])]
                for key in ("sale_price_unit", "sale_price_total"):
                    if key in saved:
                        row[key] = saved[key]
            project_costs, summary = issued["project_costs"], issued["summary"]
            production_days = issued.get("production_time_working_days", production_days)
            arch_percent = issued.get("architectural_percent", arch_percent)
            advance_percent = issued.get("advance_payment_percent", advance_percent)
    run = {}
    project_name = ''
    if (not objects_df.empty and objects_df.iloc[0].get('run_id')
            and all(str(row.get('status')) in {'completed', 'review_required', 'failed'} for row in rows)):
        try:
            run = _first_row(fetch_rfq_run(client, str(objects_df.iloc[0]['run_id'])))
            project_name = str(run.get('project_name') or '')
        except Exception:
            logging.getLogger(__name__).warning('Project name read failed', exc_info=True)
    return {
        "rows": rows,
        "restored_from_version_id": (restored or {}).get('version_id'),
        "project_name": project_name,
        "run_id": str(objects_df.iloc[0].get('run_id') or '') if not objects_df.empty else '',
        "design_partner": run.get('design_partner'),
        "client": run.get('client'),
        "proposal_source": {
            "material_plan_updated_at": (material_plan_row or {}).get('updated_at'),
            **({"combined_project_id": combined["project_id"], "combined_name": combined["name"],
                "combined_version_ids": combined["version_ids"]} if combined else {}),
            "settings": {k: v for k, v in settings.items() if k not in {'updated_at', 'created_at'}},
        },
        "production_time_working_days": production_days,
        "architectural_percent": arch_percent,
        "architectural_percent_enabled": arch_enabled,
        "advance_payment_percent": advance_percent,
        "company_id": str(objects_df.iloc[0].get("company_id") or "") if not objects_df.empty else "",
        "project_costs": project_costs,
        "summary": summary,
        "material_plan": material_plan,
        "material_plan_ready": _material_plan_status(material_plan_row) == "planned",
    }


def refresh_objects_estimation_prices(estimate_id: str, cached: dict[str, Any], *, refresh_inputs: bool = False,
                                     parallel_reads: bool = False, company_id: str | None = None) -> dict[str, Any]:
    """Refresh saved commercial inputs without rebuilding costs or materials."""
    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id, **({"company_id": company_id} if parallel_reads else {}))
    settings = None
    if parallel_reads:
        if company_id and cached.get("company_id") not in (None, "", company_id):
            raise PermissionError("The saved Project belongs to another company")
        with ThreadPoolExecutor(max_workers=5, thread_name_prefix="navigation-price-read") as pool:
            objects_future = pool.submit(fetch_rfq_object_estimates, client, estimate_id)
            overrides_future = pool.submit(fetch_rfq_estimate_pricing_overrides, client, estimate_id)
            settings_future = pool.submit(fetch_company_overhead_settings, client, company_id) if company_id else None
            plan_future = pool.submit(fetch_rfq_estimate_material_plan, client, estimate_id) if refresh_inputs else None
            lines_future = pool.submit(fetch_rfq_estimate_lines, client, estimate_id) if refresh_inputs else None
            objects, saved_overrides = objects_future.result(), overrides_future.result()
            if settings_future is not None:
                settings = _first_row(settings_future.result())
            plan_row = _first_row(plan_future.result()) if plan_future is not None else None
            cost_lines = lines_future.result() if lines_future is not None else None
    else:
        objects = fetch_rfq_object_estimates(client, estimate_id)
        saved_overrides = fetch_rfq_estimate_pricing_overrides(client, estimate_id)
    overrides = _pricing_overrides_by_object(saved_overrides)
    if objects.empty:
        raise ValueError("The saved estimate is unavailable")
    if settings is None:
        settings = _first_row(fetch_company_overhead_settings(client, str(objects.iloc[0]["company_id"])))
    saved = {str(row["object_id"]): row for row in objects.to_dict("records")}
    if not parallel_reads:
        plan_row = _first_row(fetch_rfq_estimate_material_plan(client, estimate_id)) if refresh_inputs else None
    plan = (plan_row or {}).get("plan_payload") or {}
    summaries = {}
    if refresh_inputs:
        # Reuse durable cost receipts; do not run the cost engine again simply
        # to reconstruct the proposal's input identity after an acknowledged edit.
        for line in (cost_lines if parallel_reads else fetch_rfq_estimate_lines(client, estimate_id)).to_dict("records"):
            if line.get("source") == _FULL_COST_SOURCE:
                summaries[str(line["object_id"])] = line.get("raw_agent_json") or {}
    if cached.get('restored_from_version_id'):
        settings={**settings,**((cached.get('proposal_source') or {}).get('settings') or {})}
    rows = []
    for original in cached.get("rows", ()):
        oid = str(original.get("object_key") or "")
        obj = saved.get(oid)
        if obj is None:
            continue
        quantity = _number(obj.get("quantity"), 1)
        active_plan = plan if refresh_inputs else (cached.get("material_plan") or {})
        cost = None if oid in active_plan.get("uncosted_items",()) else obj.get("self_cost_ex_vat")
        price = overrides.get(oid, _suggested_sale_price(cost, _number(settings.get("sale_price_markup_percent"), 30)))
        inputs = {}
        if refresh_inputs:
            checked = (plan.get("parts_check") or {}).get(oid) or {}
            inputs = {"proposal_input_basis": summaries.get(oid, {}).get("basis_sha256"),
                      "cost_partial": bool(summaries.get(oid, {}).get("partial")),
                      "materials": _object_visible_materials(plan, checked, oid)}
        rows.append({**original, **inputs, "quantity": quantity, "self_cost_unit": cost,
                     "name": obj.get('object_name',original.get('name')),
                     "sale_price_unit": price, "sale_price_total": _line_total(price, quantity),
                     "sale_price_overridden": oid in overrides, "reviewed": bool(obj.get("approved")),
                     "status": obj.get("status", original.get("status"))})
    arch_enabled = not _number(settings.get("design_bureau_commission_percent"), 0)
    from use_cases.project_manual_items import manual_rows
    rows.extend(manual_rows(saved_overrides))
    arch_percent = _project_integer_term(saved_overrides, "architectural_percent", minimum=0, maximum=100)
    project, summary = _objects_project_pricing(
        rows, overrides, vat_percent=_number(settings.get("vat_percent"), 18),
        delivery_percent=_number(settings.get("delivery_percent"), 3),
        installation_percent=_number(settings.get("installation_percent"), 10),
        delivery_minimum=_number(settings.get("delivery_minimum"), 0),
        installation_minimum=_number(settings.get("installation_minimum"), 0),
        architectural_percent=arch_percent if arch_enabled else 0)
    source = dict(cached.get('proposal_source') or {})
    source['settings'] = {k: v for k, v in settings.items() if k not in {'updated_at', 'created_at'}}
    if refresh_inputs:
        source['material_plan_updated_at'] = (plan_row or {}).get('updated_at')
    return {**cached, **({'material_plan': plan, 'material_plan_ready': _material_plan_status(plan_row) == 'planned'} if refresh_inputs else {}), "rows": rows, "project_costs": project, "summary": summary,
            "proposal_source": source,
            "advance_payment_percent": _optional_advance_payment(settings),
            "architectural_percent": arch_percent, "architectural_percent_enabled": arch_enabled,
            "production_time_working_days": production_time_from_overrides(saved_overrides)}


def _optional_advance_payment(settings):
    value = settings.get('advance_payment_percent')
    if value is None or isinstance(value, float) and value != value:
        return None
    if isinstance(value, bool) or not float(value).is_integer() or not 0 <= float(value) <= 100:
        raise ValueError('Invalid advance payment percentage')
    return int(value)


def _suggested_sale_price(self_cost: Any, markup_percent: float = 30) -> float | None:
    """Return the company-configured suggested sale price."""
    if self_cost is None or self_cost == "":
        return None
    if isinstance(self_cost, float) and self_cost != self_cost:
        return None
    return round(_number(self_cost, 0) * (1 + _number(markup_percent, 30) / 100), 2)


def _line_total(unit_price: Any, quantity: Any) -> float | None:
    if unit_price is None or unit_price == "":
        return None
    return round(_number(unit_price, 0) * _number(quantity, 1), 2)


def _pricing_overrides_by_object(overrides_df: Any) -> dict[str, float]:
    if overrides_df is None or overrides_df.empty:
        return {}
    overrides: dict[str, float] = {}
    for _, item in overrides_df.iterrows():
        row = item.to_dict()
        if row.get("field") != "sale_price_unit":
            continue
        object_key = str(row.get("object_key") or "")
        if not object_key:
            continue
        try:
            value = float(row.get("value"))
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Sale price must be a finite non-negative number.") from None
        if not isfinite(value) or value < 0:
            raise ValueError("Sale price must be a finite non-negative number.")
        overrides[object_key] = round(value, 2)
    return overrides


def production_time_from_overrides(overrides_df) -> int | None:
    return _project_integer_term(overrides_df, "production_time_working_days", minimum=1)


def _project_integer_term(overrides_df, field, *, minimum, maximum=float("inf")) -> int | None:
    if overrides_df is None or overrides_df.empty:
        return None
    for row in overrides_df.to_dict('records'):
        if row.get('object_key') == '__project__' and row.get('field') == field:
            value = _number(row.get('value'), float("nan"))
            if isfinite(value) and minimum <= value <= maximum and value == int(value):
                return int(value)
    return None


def project_from_committed_object_receipts(cached, receipts, plan):
    """Update the saved Project from accepted writes, without re-reading inputs."""
    settings = (cached.get('proposal_source') or {}).get('settings')
    timestamp = plan.get('_material_plan_updated_at')
    rows_by_id = {str(row.get('object_key')):row for row in cached.get('rows', ())}
    if (not isinstance(settings, dict) or 'sale_price_markup_percent' not in settings
            or 'vat_percent' not in settings or not timestamp or not receipts
            or not set(receipts) <= rows_by_id.keys()
            or any(not row.get('updated_at') or row.get('self_cost',{}).get('excl_vat') is None for row in receipts.values())):
        return None
    rows = []
    for original in cached['rows']:
        oid = str(original.get('object_key'))
        saved = receipts.get(oid)
        if saved is None:
            rows.append(original)
            continue
        cost = saved['self_cost']['excl_vat']
        quantity = saved.get('quantity', original.get('quantity',1))
        price = original.get('sale_price_unit') if original.get('sale_price_overridden') else _suggested_sale_price(
            cost, _number(settings.get('sale_price_markup_percent'),30))
        rows.append({**original,'quantity':quantity,'self_cost_unit':cost,'sale_price_unit':price,
            'sale_price_total':_line_total(price,quantity),'reviewed':bool(saved.get('approved')),
            'status':saved.get('status') or original.get('status'),'proposal_input_basis':saved.get('proposal_input_basis'),
            'cost_partial':bool(saved['self_cost'].get('partial')),
            'materials':_object_visible_materials(plan,(plan.get('parts_check') or {}).get(oid) or {},oid)})
    overrides = {str(row['object_key']):row.get('sale_price_unit') for row in [*rows,*cached.get('project_costs', ())]
                 if row.get('sale_price_overridden')}
    costs, summary = _objects_project_pricing(rows,overrides,vat_percent=_number(settings.get('vat_percent'),18),
        delivery_percent=_number(settings.get('delivery_percent'),3),installation_percent=_number(settings.get('installation_percent'),10),
        delivery_minimum=_number(settings.get('delivery_minimum'),0),installation_minimum=_number(settings.get('installation_minimum'),0),
        architectural_percent=cached.get('architectural_percent') if cached.get('architectural_percent_enabled') else 0)
    clean = {key:value for key,value in plan.items() if key not in {'_object_detail_receipts','_material_plan_updated_at'}}
    return {**cached,'rows':rows,'project_costs':costs,'summary':summary,'material_plan':clean,
            'material_plan_ready':plan.get('status')=='planned',
            'proposal_source':{**cached['proposal_source'],'material_plan_updated_at':timestamp}}


def _objects_project_pricing(
    rows: list[dict[str, Any]],
    sale_price_overrides: dict[str, float] | None = None,
    *,
    vat_percent: float = 18,
    delivery_percent: float = 3,
    installation_percent: float = 10,
    delivery_minimum: float = 0,
    installation_minimum: float = 0,
    architectural_percent: int | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Calculate project-level suggested costs after all objects are priced."""
    sale_price_overrides = sale_price_overrides or {}
    object_rows = [row for row in rows if row.get("object_key")]
    all_priced = bool(object_rows) and all(
        str(row.get("status") or "").lower() in {"completed", "review_required"}
        and row.get("sale_price_total") is not None
        for row in object_rows
    )
    objects_subtotal = sum(_number(row.get("sale_price_total"), 0) for row in object_rows)

    def suggested(percent, minimum):
        return max(round(objects_subtotal * percent / 100, 2), minimum) if all_priced else None

    def suggestion(service, percent, minimum, auto):
        if service in sale_price_overrides:
            return ""
        if minimum and auto == minimum:
            return f"min {_format_number(minimum)}"
        return f"suggested: {_format_number(percent)}% of objects subtotal"

    delivery_suggested = suggested(delivery_percent, delivery_minimum)
    installation_suggested = suggested(installation_percent, installation_minimum)
    delivery = sale_price_overrides.get("delivery", delivery_suggested)
    installation = sale_price_overrides.get("installation", installation_suggested)
    project_price = (
        round(objects_subtotal + _number(delivery, 0) + _number(installation, 0), 2)
        if all_priced
        else None
    )
    vat = (
        round(_number(project_price, 0) * _number(vat_percent, 18) / 100, 2)
        if all_priced
        else None
    )
    total = round(_number(project_price, 0) + _number(vat, 0), 2) if all_priced else None
    summary = {"project_price": project_price, "vat": vat, "total": total, "vat_percent": vat_percent}
    if architectural_percent and all_priced:
        from use_cases.project_commercial_terms import architectural_quote
        summary.update(architectural_quote(project_price, vat_percent, architectural_percent))

    return (
        [
            {
                "object_key": "delivery",
                "name": "Delivery",
                "materials": "project-level cost",
                "quantity": 1,
                "self_cost_unit": None,
                "sale_price_unit": delivery,
                "sale_price_total": None,
                "sale_price_overridden": "delivery" in sale_price_overrides,
                "percent": delivery_percent,
                "minimum": delivery_minimum,
                "suggestion": suggestion("delivery", delivery_percent, delivery_minimum, delivery_suggested),
                "reviewed": False,
            },
            {
                "object_key": "installation",
                "name": "Installation",
                "materials": "project-level cost",
                "quantity": 1,
                "self_cost_unit": None,
                "sale_price_unit": installation,
                "sale_price_total": None,
                "sale_price_overridden": "installation" in sale_price_overrides,
                "percent": installation_percent,
                "minimum": installation_minimum,
                "suggestion": suggestion("installation", installation_percent, installation_minimum, installation_suggested),
                "reviewed": False,
            },
        ],
        summary,
    )


def load_object_detail_quantity(*, estimate_id: str, object_id: str) -> float:
    """Validate a warm card against one canonical quantity read, without costing."""
    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id)
    return fetch_rfq_object_quantity(client, estimate_id=estimate_id, object_id=object_id)


def _detail_batch_net(snapshot):
    """Expose the existing batch audit for display, preserving stored unit costs."""
    if not isinstance(snapshot, dict) or "materials_batch" not in snapshot:
        return None
    return round(_number(snapshot.get("materials_batch"), 0)
                 + sum(_number(item.get('amount'), 0) for item in (snapshot.get("subcontracted_work") or {}).values())
                 + _number((snapshot.get("labor") or {}).get("total"), 0)
                 + _number((snapshot.get("overhead") or {}).get("cost"), 0), 2)


def _display_cost_projection(snapshot):
    """Display saved supplier fees with work, including older estimates."""
    if "subcontracted_work" in snapshot or "summary_materials" not in snapshot:
        return snapshot
    materials, services = split_costs(snapshot["summary_materials"], {})
    if not services:
        return snapshot
    removed = sum(item["amount"] or 0 for item in services.values())
    return {**snapshot, "summary_materials": materials, "subcontracted_work": services,
            "materials_batch": round(_number(snapshot.get("materials_batch"), 0) - removed, 2)}


def load_object_detail_data(
    *, estimate_id: str, object_id: str, company_id: str | None = None, refresh_costs: bool = True,
) -> dict[str, Any]:
    """Load saved detail; background navigation preparation must remain read-only."""
    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id, company_id=company_id)

    # These three projections are independent.  Object Detail used to make
    # them serially, so first Review paid their combined network latency.
    # They are read-only and use the same request-scoped client already shared
    # safely with the estimation runtime.
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="object-detail-read") as executor:
        objects_future = executor.submit(fetch_rfq_object_estimates, client, estimate_id)
        lines_future = executor.submit(
            fetch_rfq_estimate_lines_for_object,
            client,
            estimate_id=estimate_id,
            object_id=object_id,
        )
        material_plan_future = executor.submit(
            fetch_rfq_estimate_material_plan, client, estimate_id,
        )
        objects_df = objects_future.result()
        from use_cases.sheet_editor_catalog import warm_sheet_editor_catalog
        owners = objects_df[objects_df['object_id'] == object_id]
        catalog_future = warm_sheet_editor_catalog(client, str(owners.iloc[0]['company_id'])) if not owners.empty else None
        lines_df = lines_future.result()
        try:
            material_plan_df = material_plan_future.result()
        except Exception:
            material_plan_df = None
    material_plan_row = (
        material_plan_df.iloc[0].to_dict()
        if material_plan_df is not None and not material_plan_df.empty
        else None
    )
    material_plan = dict((material_plan_row or {}).get("plan_payload") or {})
    plan_status = _material_plan_status(material_plan_row)

    matching = objects_df[objects_df["object_id"] == object_id]
    if matching.empty:
        raise RuntimeError(f"Object estimate not found: {estimate_id}/{object_id}")

    object_row = matching.iloc[0].to_dict()
    object_row["estimate_id"] = estimate_id
    canonical_quantity = _number(object_row.get("quantity"), 1)
    checked = (material_plan.get("parts_check") or {}).get(object_id) or {}
    overlay_source = material_plan.get("parts_check_source") or {}
    combined_source = ((material_plan.get("combined_estimate") or {}).get("objects") or {}).get(object_id) or {}
    overlay_revision = (overlay_source.get("overlay_revision")
                        if overlay_source.get("estimate_id") == estimate_id
                        and overlay_source.get("run_id") == object_row.get("run_id") else None)
    # Both reads happen only on the existing cached detail-load path. Resolve
    # the saved crop alongside settings, with no new poll, rerun or model call.
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="object-detail-presentation") as executor:
        settings_future = executor.submit(
            fetch_company_overhead_settings, client, str(object_row.get("company_id")),
        )
        preview_future = executor.submit(
            _load_object_presentation_preview, client,
            company_id=str(object_row.get("company_id") or ""),
            run_id=str(object_row.get("run_id") or ""), object_id=object_id,
        )
        settings = _first_row(settings_future.result())
        preview_url = preview_future.result()
    from use_cases.project_version_restore import restored_calculation_context
    restored=restored_calculation_context(client,company_id=str(object_row.get('company_id') or ''),run_id=str(object_row.get('run_id') or ''))
    if restored:
        settings={**settings,**(restored.get('pricing_settings') or {})}
        refresh_costs = False
    vat_percent = _number(settings.get("vat_percent"), 18)
    employer_load_percent = _number(settings.get("employer_load_percent"), 25)
    if not refresh_costs:
        saved_cost = next((row.get("raw_agent_json") or {} for row in lines_df.to_dict("records")
                           if row.get("source") == _FULL_COST_SOURCE), {})
        saved_cost = _display_cost_projection(saved_cost)
        object_row.update({key: saved_cost[key] for key in
                           ("version", "partial", "part_coating", "solid_wood") if key in saved_cost})
        if saved_cost.get("subcontracted_work"):
            object_row.update({key: saved_cost[key] for key in ("summary_materials", "materials_batch",
                "subcontracted_work", "sheet_procurement", "labor", "overhead") if key in saved_cost})
    if material_plan.get('combined_estimate'):
        refresh_costs = False
    if refresh_costs and _upgrade_live_sheet_costs(client, estimate_id=estimate_id,
            company_id=object_row.get("company_id"), plan=material_plan):
        objects_df = fetch_rfq_object_estimates(client, estimate_id)
        object_row = {**objects_df[objects_df["object_id"] == object_id].iloc[0].to_dict(), "estimate_id": estimate_id}
        lines_df = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=object_id)
    if refresh_costs and material_plan.get("parts_check_source"):
        updated = _recalculate_object_estimate_totals(
            client, estimate_id=estimate_id, object_id=object_id, object_row=object_row,
            settings=settings, lines_df=lines_df, plan_snapshot=material_plan,
        )
        if updated:
            object_row.update(updated)

    labor_rows = []
    overhead_rows = []

    for _, line in lines_df.iterrows():
        item = line.to_dict()
        if item.get("section") == "labor":
            labor_rows.append(
                {
                    "group": item.get("group_name"),
                    "line_id": item.get("line_id"),
                    "work": item.get("item_name"),
                    "role": item.get("role"),
                    "hours": item.get("hours"),
                    "rate": item.get("rate"),
                    "cost": item.get("cost"),
                    "source": item.get("source"),
                }
            )
        elif item.get("section") == "overhead":
            monthly_cost = item.get("monthly_cost")
            allocation = item.get("allocation_basis")
            monthly_cost_display = (
                f"{_format_number(_number(monthly_cost, 0))}%"
                if str(allocation or "").startswith(f"{_format_number(_number(monthly_cost, 0))}%")
                else None
            )
            overhead_rows.append(
                {
                    "group": item.get("group_name"),
                    "line_id": item.get("line_id"),
                    "item": item.get("item_name"),
                    "monthly_cost": monthly_cost,
                    "monthly_cost_display": monthly_cost_display,
                    "allocation": allocation,
                    "cost": item.get("cost"),
                }
            )

    material_rows = ([dict(row) for row in object_row["summary_materials"]] if "summary_materials" in object_row and
                     (object_row.get("subcontracted_work") or object_row.get("sheet_procurement") is not None) else
                     _object_detail_material_rows(_with_saved_led_catalog_specs(client, material_plan), lines_df, object_id))
    from use_cases.sheet_editor_catalog import attach_sheet_options
    material_rows = attach_sheet_options(material_rows, catalog_future.result() if catalog_future and catalog_future.done() and not catalog_future.exception() else None)

    element_source = _with_saved_element_ownership(
        client, checked, overlay_source, object_row, estimate_id=estimate_id, object_id=object_id,
    )
    material_total = sum(_number(row.get("cost"), 0) for row in material_rows)
    manufacturing_total = sum(
        _number(row.get("cost"), 0)
        for row in labor_rows
        if row.get("source") == "manufacturing_engine"
    )
    labor_base_total = sum(
        _number(row.get("cost"), 0)
        for row in labor_rows
        if row.get("source") != "manufacturing_engine"
    )
    labor_hours_total = sum(
        _number(row.get("hours"), 0)
        for row in labor_rows
        if row.get("source") != "manufacturing_engine"
    )
    employer_load = round(labor_base_total * employer_load_percent / 100, 2)
    labor_total = labor_base_total + employer_load + manufacturing_total
    overhead_total = sum(_number(row.get("cost"), 0) for row in overhead_rows)

    return {
        "object_key": object_id,
        "company_id": str(object_row.get("company_id") or ""),
        "cost_policy": _FULL_COST_SOURCE if object_row.get("version") == _FULL_COST_SOURCE else None,
        "run_id": str(object_row.get("run_id") or ""),
        "estimate_id": estimate_id,
        "name": object_row.get("object_name"),
        "quantity": canonical_quantity,
        "cost_quantity": _number((material_plan.get("object_quantities") or {}).get(object_id), canonical_quantity),
        "approved": bool(object_row.get("approved")),
        "updated_at": object_row.get("object_updated_at") or object_row.get("updated_at"),
        "material_plan_ready": plan_status == "planned",
        "material_plan_status": plan_status,
        "confidence": "—",
        "preview_label": "Object preview",
        "preview_url": preview_url,
        "elements": _element_groups(element_source),
        "overlay_revision": combined_source.get("overlay_revision") or overlay_revision,
        "overlay_source_context": combined_source or None,
        "sections": [
            {
                "key": "material",
                "title": "Materials",
                "metrics": [],
                "columns": ["Material", "Required material", "Purchase unit", "Unit price", "Purchase quantity", "Total"],
                "rows": material_rows,
                "front_panels": front_panel_controls(material_plan, lines_df.to_dict("records"), object_id),
                "additional_catalog": (catalog_future.result().get("_additional_options") if catalog_future and catalog_future.done() and not catalog_future.exception() else None),
            },
        ],
        "labor_hours_overrides": overrides_from_lines(lines_df),
        "part_coating": object_row.get('part_coating'),
        "subcontracted_work": object_row.get("subcontracted_work", {}),
        "self_cost": {
            "title": f"{object_row.get('object_name') or 'Object'} self cost (SC)",
            "vat_percent": vat_percent,
            "excl_vat": object_row.get("self_cost_ex_vat"),
            "batch_excl_vat": _detail_batch_net(object_row),
            "vat": object_row.get("vat_amount"),
            "total": object_row.get("self_cost_total"),
            "partial": bool(object_row.get("partial")),
        },
    }


def load_object_detail_material_receipt(
    *, estimate_id: str, object_id: str,
) -> dict[str, Any]:
    """Project a committed save into the editor's rows and totals."""
    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id)
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="material-receipt") as executor:
        object_future = executor.submit(_object_material_context, client, estimate_id=estimate_id, object_id=object_id)
        lines_future = executor.submit(fetch_rfq_estimate_lines_for_object, client, estimate_id=estimate_id,
                                       object_id=object_id)
        plan_future = executor.submit(fetch_rfq_estimate_material_plan, client, estimate_id)
        obj, lines = object_future.result(), lines_future.result()
        saved_plan = _with_saved_led_catalog_specs(client, _first_row(plan_future.result()).get("plan_payload") or {})
    return _project_detail_receipt(obj, lines, saved_plan)


def _project_detail_receipt(obj, lines, plan, cost_snapshot=None):
    """Project an acknowledged write result without a second database read."""
    object_id = str(obj["object_id"])
    cost_snapshot = _display_cost_projection(cost_snapshot or next((
        row.get("raw_agent_json") or {} for row in lines.to_dict("records")
        if row.get("source") == _FULL_COST_SOURCE), {}))
    from use_cases.sheet_editor_catalog import attach_sheet_options, warm_sheet_editor_catalog
    catalog_future=warm_sheet_editor_catalog(get_supabase_client(), str(obj["company_id"]))
    rows = attach_sheet_options(([dict(row) for row in cost_snapshot["summary_materials"]] if "summary_materials" in cost_snapshot and
                                 (cost_snapshot.get("subcontracted_work") or cost_snapshot.get("sheet_procurement") is not None) else
                                 _object_detail_material_rows(plan, lines, object_id, coating=cost_snapshot.get('part_coating'))),
        catalog_future.result() if catalog_future and catalog_future.done() and not catalog_future.exception() else None)
    return {
        "sections": [{"key": "material", "rows": rows,
                      "front_panels": front_panel_controls(plan, lines.to_dict("records"), object_id),
                      "additional_catalog": (catalog_future.result().get("_additional_options") if catalog_future and catalog_future.done() and not catalog_future.exception() else None)}],
        "quantity": _number(obj.get("quantity"), 1),
        "approved": bool(obj.get("approved")),
        "updated_at": obj.get("updated_at"),
        "cost_quantity": _number((plan.get("object_quantities") or {}).get(object_id), _number(obj.get("quantity"), 1)),
        "labor": cost_snapshot.get("labor"), "overhead": cost_snapshot.get("overhead"),
        "labor_hourly_rate": cost_snapshot.get("labor_hourly_rate", 50) if cost_snapshot else None,
        "part_coating": cost_snapshot.get('part_coating'),
        "subcontracted_work": cost_snapshot.get("subcontracted_work", {}),
        'solid_wood': cost_snapshot.get('solid_wood'),
        "labor_hours_overrides": overrides_from_lines(lines),
        "labor_block_hours": {**{key: value["hours"] for key, value in cost_snapshot.get("labor_blocks", {}).items() if value},
                              **{key: value["hours"] for key, value in cost_snapshot.get("labor_work", {}).items() if value}},
        "cost_policy": _FULL_COST_SOURCE if cost_snapshot.get("version") == _FULL_COST_SOURCE else None,
        "self_cost": {"excl_vat": cost_snapshot.get("self_cost_ex_vat", obj.get("self_cost_ex_vat")),
                      "vat": cost_snapshot.get("vat_amount", obj.get("vat_amount")),
                      "total": cost_snapshot.get("self_cost_total", obj.get("self_cost_total")),
                      "batch_excl_vat": _detail_batch_net(cost_snapshot),
                      **({"partial": bool(cost_snapshot.get("partial"))} if cost_snapshot else {})},
    }


def _object_detail_material_rows(plan: dict[str, Any], lines: Any, object_id: str, *, apply_route=True, coating=None) -> list[dict[str, Any]]:
    rows = _material_rows_from_plan(plan, object_id=object_id)
    from use_cases.estimation_sheet_materials import sheet_rows
    rows = sheet_rows(plan, rows, lines.to_dict('records'), object_id)
    checked = (plan.get("parts_check") or {}).get(object_id) or {}
    if rows or checked:
        missing = set(checked.get("unpriced_requirements") or ())
        if GLASS_SET_REQUIREMENT in missing and (glass := checked.get("finished_glass_set")):
            rows.append(_finished_part_purchase_row(
                package=glass, family="glass",
                pieces_per_set=glass["piece_count"], sets=ceil(_number((plan.get("object_quantities") or {}).get(object_id), 1)),
                set_price=None, total=None,
            ))
            missing.remove(GLASS_SET_REQUIREMENT)
        for requirement, package in (checked.get("finished_mirror_sets") or {}).items():
            if requirement in missing:
                rows.append(_finished_part_purchase_row(
                    package=package, family="mirror", pieces_per_set=package["piece_count"],
                    sets=ceil(_number((plan.get("object_quantities") or {}).get(object_id), 1)),
                    set_price=None, total=None,
                ))
                missing.remove(requirement)
        unresolved_rows = [{
            "item": material_catalog_display_label(
                material["source_name"], family=material.get("family") or "",
                specifications=material.get("specification"),
            ),
            "material_family": material.get("family") or "",
            "required_material_value": material["quantity"],
            "required_material_unit": {"m2": "m²"}.get(material["unit"], material["unit"]), "total": None,
            "requirement_ids": [material["requirement_id"]],
            "material_specification": material.get("specification") or {},
            "material_role": material.get("material_role") or "",
            "part_sources": material.get("part_sources") or [],
        } for material in checked.get("materials", ()) if material["requirement_id"] in missing]
        from use_cases.estimation_requirements import aggregate_unpriced_rows
        rows.extend(aggregate_unpriced_rows(unresolved_rows))
        rows.extend(_material_policy_rows_from_lines(lines))
    else:
        for item in lines.to_dict("records"):
            if item.get("section") != "material":
                continue
            raw = item.get("raw_agent_json")
            raw = raw if isinstance(raw, dict) else {}
            rows.append({
                "group": item.get("group_name"), "line_id": item.get("line_id"), "item": material_catalog_display_label(item.get("item_name")),
                "unit": item.get("unit"), "unit_cost": item.get("unit_cost"), "qty": item.get("quantity"),
                "cost": item.get("cost"), "price_source": raw.get("price_source"),
                "material_plan_allocation": raw.get("material_plan_allocation"),
                **{key: raw[key] for key in ("material_family", "category_code", "entity_role_code", "production_department_code") if raw.get(key)},
                "locked": item.get("source") == "pricing_policy", "policy_percent": raw.get("percent"),
            })
    if coating is None:
        coating = calculate_part_coating(plan, object_id=object_id, source_lines=lines.to_dict('records'))
    recipe_rows = coating_material_rows(coating)
    from use_cases.material_engine_adapter import coating_material_price_line, material_price_identity
    for row in recipe_rows:
        if row.get('coating_service') or row.get('purchase_unit_cost') is None:
            continue
        key = '__coating_material__:' + row['coating_finish']
        row['unit_price_line_id'] = '__material_price__:' + key
        identity = material_price_identity(coating_material_price_line(key))
        prices = plan.get('material_unit_price_overrides') or {}
        row['unit_price_is_manual'] = identity in prices
        if identity in prices:
            row['purchase_unit_cost'] = prices[identity]
            row['total'] = round(float(prices[identity]) * float(row['purchase_quantity_value']), 2)
    if recipe_rows:
        # Existing percent policies still cover existing materials. Coating's
        # flat abrasives allowance is separate from its LKM material charge.
        rows.extend(recipe_rows)
        from use_cases.estimation_sheet_materials import purchase_row_scopes
        rows = purchase_row_scopes(plan, rows, object_id)
        primary = sum(_number(row.get('total'), 0) for row in rows
                      if not row.get('locked') and not row.get('coating_service'))
        legacy_coatings = sum(_number(row.get('total'), 0) for row in rows
                              if row.get('is_coating') and not row.get('coating_recipe'))
        rows = [row for row in rows if not (row.get('locked') and row.get('policy_basis') == 'coatings'
                                          and not legacy_coatings)]
        for row in rows:
            if row.get('locked') and row.get('policy_basis') in {'materials', 'coatings'}:
                base = legacy_coatings if row['policy_basis'] == 'coatings' else primary
                row['total'] = round(base * _number(row.get('policy_percent'), 0) / 100, 2)
    from use_cases.estimation_sheet_materials import purchase_row_scopes
    rows = sorted(purchase_row_scopes(plan, rows, object_id), key=_material_display_order)
    if apply_route:
        saved = next((row.get("raw_agent_json") for row in lines.to_dict("records")
                      if row.get("source") == _FULL_COST_SOURCE), {}) or {}
        if saved.get("sheet_processing_choice") == (plan.get("sheet_processing_choices") or {}).get(object_id):
            from use_cases.sheet_processing_route import material_rows
            rows = material_rows(rows, saved.get("sheet_procurement"))
    return rows


def _runner_set_size(line: dict[str, Any]) -> int:
    if line.get("purchase_kind") != "piece" or _number(line.get("package_quantity"), 1) != 2:
        return 1
    selection = str(line.get("selection_key") or "")
    name = str(line.get("display_name") or "").casefold()
    return 2 if "hardware_drawer_slide" in selection or ("assumption:" in selection and "slide" in name) else 1


def _preview_stock_cuts(allocations, object_id):
    cuts = {}
    for row in allocations:
        count, length = row.get("quantity"), row.get("length_mm")
        if not count or not length:
            continue
        key = row["object_id"], row["material_requirement_id"], row["demand_id"], length
        cuts[key] = cuts.get(key, 0) + count
    return [{"length_mm": key[-1], "quantity": count, "local": key[0] == object_id}
            for key, count in cuts.items()]


def _with_saved_led_catalog_specs(client: Any, plan: dict[str, Any]) -> dict[str, Any]:
    """Recover the catalog rating and voltage for previously saved LED stock."""
    price_ids = {}
    for line in plan.get("lines") or ():
        specs = {**(line.get("purchasable_dimensions") or {}), **(line.get("label_specifications") or {})}
        if specs.get("voltage_v") and specs.get("rated_w_per_m"):
            continue
        name = str(line.get("display_name") or "")
        if line.get("purchase_kind") != "linear_stock" or not name.lower().startswith("led strip"):
            continue
        candidate = str(line.get("candidate_id") or "")
        match = re.match(r"^israel-reference:[^:]+:([0-9a-f-]{36}):", candidate)
        if match:
            price_ids[candidate] = match[1]
    if not price_ids:
        return plan
    try:
        rows = (client.table("market_material_model_prices").select("model_price_id,model_metadata")
                .in_("model_price_id", sorted(set(price_ids.values()))).execute().data or [])
    except Exception:
        return plan
    metadata = {row["model_price_id"]: row.get("model_metadata") or {} for row in rows}
    lines = []
    for line in plan["lines"]:
        price_id = price_ids.get(line.get("candidate_id"))
        specs = metadata.get(price_id, {})
        if specs:
            dimensions = {**{k: specs[k] for k in ("voltage_v", "rated_w_per_m") if specs.get(k)},
                          **(line.get("purchasable_dimensions") or {})}
            line = {**line, "purchasable_dimensions": dimensions}
        lines.append(line)
    return {**plan, "lines": lines}


def _plan_material_display_label(line: dict[str, Any], *, family: str, name: object) -> str:
    key_specs = dict(segment.split("=", 1) for segment in str(line.get("selection_key") or "").split("|")[1:]
                     if "=" in segment)
    label_specs = line.get("label_specifications") or {}
    label = material_catalog_display_label(
        name, family=family, purchase_kind=str(line.get("purchase_kind") or ""),
        specifications={**key_specs, **(line.get("purchasable_dimensions") or {}),
                        **label_specs},
    )
    finish = label_specs.get("edge_finish") if family == "edge_banding" else None
    return f"{label} · {finish}" if finish else label


def _material_rows_from_plan(plan_snapshot: dict[str, Any], *, object_id: str) -> list[dict[str, Any]]:
    """Project nesting is internal; render the selected material and physical demand."""
    checked = (plan_snapshot.get("parts_check") or {}).get(object_id) or {}
    assumption_by_requirement = {
        str(row.get("material_requirement_id") or ""): row
        for row in plan_snapshot.get("assumption_fallbacks") or []
        if isinstance(row, dict) and str(row.get("object_id") or "") in {"", object_id}
    }
    allocated_costs = {str(row["material_requirement_id"]): _number(row.get("cost_ex_vat"), 0)
                       for row in plan_snapshot.get("object_material_costs", ()) if row.get("object_id") == object_id}
    rows = []
    for line in plan_snapshot.get("lines") or []:
        if not isinstance(line, dict):
            continue
        allocations = [
            allocation for allocation in line.get("allocations") or []
            if isinstance(allocation, dict) and str(allocation.get("object_id") or "") == object_id
        ]
        if not allocations:
            continue
        specs = line.get("label_specifications") or {}
        family = "mirror" if "mirror_pieces_per_set" in specs else "glass"
        if (pieces := specs.get(f"{family}_pieces_per_set")) is not None:
            purchase = (line.get("object_purchases") or {}).get(object_id) or line
            package = ((checked.get("finished_mirror_sets") or {}).get(MIRROR_SET_REQUIREMENT)
                       if family == "mirror" else checked.get("finished_glass_set"))
            finished_row = _finished_part_purchase_row(
                package=package or {}, family=family,
                pieces_per_set=pieces, sets=purchase.get("quantity", line["purchase_quantity"]),
                set_price=line["price_per_purchase_unit"], total=purchase.get("total", line["total_cost"]),
            )
            finished_row["purchase_quantity_line_id"] = "__material_purchase__:" + line["selection_key"]
            finished_row['unit_price_line_id'] = '__material_price__:' + line['selection_key']
            finished_row['unit_price_is_manual'] = bool(line.get('unit_price_is_manual'))
            rows.append(finished_row)
            continue
        purchase_kind = str(line.get("purchase_kind") or "")
        required_value, required_unit = _required_material_volume(allocations, purchase_kind=purchase_kind)
        if required_value <= 0:
            continue
        authority = {"company": "C", "israel_reference": "I"}.get(
            str(line.get("authority") or ""), "A"
        )
        requirement_ids = {
            str(allocation.get("material_requirement_id") or "") for allocation in allocations
        }
        selection_key = str(line.get("selection_key") or "")
        fallback = None
        if authority == "A":
            fallback = next((item for req in sorted(requirement_ids)
                             if (item := assumption_by_requirement.get(req))
                             and (item.get("selection_key") == selection_key
                                  or (len(requirement_ids) == 1 and not item.get("selection_key")))), None)
        family = (fallback or {}).get("material_family") or selection_key.split("|", 1)[0]
        purchase = (line.get("object_purchases") or {}).get(object_id)
        prior_allocations = purchase.get("prior_allocations", []) if purchase else []
        prior_required, _ = _required_material_volume(prior_allocations, purchase_kind=purchase_kind)
        set_size = _runner_set_size(line)
        if set_size > 1:
            required_value /= set_size
            prior_required /= set_size
            required_unit = "set"
        purchase_unit = _purchase_unit_display(line)
        if purchase_kind == "piece" and ((fallback or {}).get("unit") == "set"
                                         or specs.get("model_series") == "floating shelf mounting kit"):
            purchase_unit = required_unit = "set"
        dimensions = line.get("purchasable_dimensions") or {}
        length = _number(dimensions.get("length_mm"), 0)
        width = _number(dimensions.get("width_mm"), 0)
        item = (_assumption_material_display_name(fallback)
                if isinstance(fallback, dict) else line.get("display_name"))
        from use_cases.material_engine_adapter import SHEET_COST_ALLOCATION_POLICY
        sheet_pool = None
        if line.get("cost_allocation_policy") == SHEET_COST_ALLOCATION_POLICY:
            areas = line.get("cost_allocation_areas") or {}
            sheet_pool = {
                "other_required": sum(value for owner, value in areas.items() if owner != object_id) / 1_000_000,
                "other_quantity": sum(value["quantity"] for owner, value in (line.get("object_purchases") or {}).items() if owner != object_id),
            }
        rows.append({
            **({"sheet_cost_pool": sheet_pool} if sheet_pool is not None else {}),
            "item": _plan_material_display_label(line, family=family, name=item),
            "material_reference_name": item,
            "price_source": authority,
            "required_material_value": required_value, "required_material_unit": required_unit,
            "required_material_line_id": (
                f"__material_requirement__:{next(iter(requirement_ids))}" if len(requirement_ids) == 1
                else f"__material_selection__:{selection_key}" if selection_key else ""
            ),
            "purchase_unit": purchase_unit,
            "purchase_quantity_value": _number(purchase["quantity"] if purchase else line.get("purchase_quantity"), 0),
            "purchase_quantity_unit": purchase_unit.split(" ", 1)[0],
            "purchase_quantity_line_id": f"__material_purchase__:{line.get('selection_key')}",
            "purchase_kind": purchase_kind,
            "purchase_is_manual": bool(purchase["manual"] if purchase else line.get("purchase_quantity_is_manual")),
            "prior_required": prior_required,
            "prior_purchase_quantity": purchase["prior_purchase_quantity"] if purchase else 0,
            **({
                "stock_cuts": _preview_stock_cuts([*prior_allocations, *allocations], object_id),
                "stock_kerf_mm": _number(line.get("kerf_mm"), 0),
            } if purchase_kind == "linear_stock" else {}),
            "purchase_unit_cost": line.get("price_per_purchase_unit"),
            "unit_price_line_id": "__material_price__:" + selection_key,
            "unit_price_is_manual": bool(line.get("unit_price_is_manual")),
            "stock_coverage": (
                length * width / 1_000_000 / 1.10 if purchase_kind == "sheet" else
                length / 1_000 if purchase_kind == "linear_stock" else
                (_number(line.get("package_quantity"), 1) or 1) / set_size
            ),
            "is_coating": family in _COATING_MATERIAL_FAMILIES,
            **({"material_family": family} if family else {}),
            "total": (purchase["total"] if purchase else
                      round(sum(allocated_costs.get(req, 0) for req in requirement_ids), 2)
                      if plan_snapshot.get("parts_check") else _number(line.get("total_cost"), 0)),
        })
    return rows


def _finished_part_purchase_row(*, package, family, pieces_per_set, sets, set_price, total):
    parts = package.get("parts") or ()
    name = MIRROR_SET_NAME if family == "mirror" else GLASS_SET_NAME
    if family == "glass" and parts and all(part.get("tempered") is True for part in parts):
        name = "Tempered glass set"
    thicknesses = [part.get("thickness_mm") for part in parts]
    if thicknesses and all(type(mm) in (int, float) and isfinite(mm) and mm > 0 for mm in thicknesses):
        name += " · " + " / ".join(_format_number(mm) for mm in sorted(set(thicknesses))) + " mm"
    if family == "mirror" and total is None:
        name += " · quote required"
    return {
        "item": name, "material_family": family,
        "price_source": {"company": "C", "israel_reference": "I"}.get(package.get("authority"), "A") if total is not None else None,
        "pieces_per_set": pieces_per_set,
        "required_material_value": pieces_per_set * sets if pieces_per_set is not None else None,
        "required_material_unit": "piece", "purchase_unit": "set", "purchase_quantity_value": sets,
        "purchase_unit_cost": set_price, "unit_price_display": "Variable", "total": total,
    }


def _material_display_order(row: dict[str, Any]) -> int:
    """Order Object Detail rows by what they represent, retaining order within each group."""
    if row.get("locked"):
        return 5
    name = str(row.get("item") or "").casefold()
    family = str(row.get("material_family") or "")
    unit = str(row.get("purchase_unit") or row.get("unit") or "").casefold()
    if re.search(r"\bled\b|светодиод", name):
        return 4
    if family in {"glass", "mirror"} or re.search(r"\b(?:glass|mirror)\b|стекло|зеркал", name):
        return 1
    if unit.startswith("sheet") or row.get("required_material_unit") == "m²" or unit in {"m²", "m2"}:
        return 0
    if family.startswith("hardware_") or unit in {"piece", "pcs", "set", "pair"}:
        return 3
    return 2


def _material_policy_rows_from_lines(lines_df: Any) -> list[dict[str, Any]]:
    """Render locked Profile formulas after the physical Material Plan rows."""
    rows = []
    for _, item in lines_df.iterrows():
        line = item.to_dict()
        if str(line.get("section") or "") != "material" or str(line.get("source") or "") != "pricing_policy":
            continue
        raw = line.get("raw_agent_json") or {}
        if not isinstance(raw, dict):
            raw = {}
        rows.append({
            "item": str(line.get("item_name") or "Formula"),
            "locked": True,
            "policy_percent": _number(raw.get("percent"), 0),
            "policy_basis": str(raw.get("basis") or "materials"),
            "total": _number(line.get("cost"), 0),
        })
    return rows


def _assumption_material_display_name(fallback: dict[str, Any]) -> str:
    source_name = " ".join(str(fallback.get("source_name") or "").split()).strip()
    words = {word.strip(" ,./-_").casefold() for word in source_name.split()}
    family = str(fallback.get("material_family") or "")
    name = (
        source_name if source_name and not (words & _ASSUMPTION_ROLE_WORDS)
        else _ASSUMPTION_MATERIAL_DISPLAY_NAMES.get(family, "Material")
    )
    specification = fallback.get("specification") or {}
    thickness = _number(specification.get("thickness_mm"), 0) if isinstance(specification, dict) else 0
    return f"{name} {_format_number(thickness)} mm" if thickness > 0 else name


def _required_material_volume(
    allocations: list[dict[str, Any]], *, purchase_kind: str,
) -> tuple[float, str]:
    if purchase_kind in {"sheet", "area_direct"}:
        area_mm2 = sum(
            _number(allocation.get("area_mm2"), 0)
            or (
                _number(allocation.get("length_mm"), 0)
                * _number(allocation.get("width_mm"), 0)
                * _number(allocation.get("quantity"), 1)
            )
            for allocation in allocations
        )
        return area_mm2 / 1_000_000, "m²"
    if purchase_kind in {"linear_stock", "linear_cut"}:
        length_mm = sum(
            _number(allocation.get("length_mm"), 0) * _number(allocation.get("quantity"), 1)
            for allocation in allocations
        )
        return length_mm / 1_000, "m"
    if purchase_kind == "volume_direct":
        volume_mm3 = sum(_number(allocation.get("volume_mm3"), 0) for allocation in allocations)
        return volume_mm3 / 1_000_000_000, "m³"
    return sum(_number(allocation.get("quantity"), 0) for allocation in allocations), "piece"


def _material_policy_base_totals(lines_df: Any) -> tuple[float, float]:
    """Return the Profile formula bases, excluding the formula rows themselves."""
    primary_material_total = 0.0
    coating_material_total = 0.0
    for _, item in lines_df.iterrows():
        row = item.to_dict()
        if str(row.get("section") or "") != "material" or str(row.get("source") or "") == "pricing_policy":
            continue
        cost = _number(row.get("cost"), 0)
        primary_material_total += cost
        raw = row.get("raw_agent_json") or {}
        facts = raw.get("facts") if isinstance(raw, dict) else {}
        family = str((facts or {}).get("family") or "") if isinstance(facts, dict) else ""
        if family in _COATING_MATERIAL_FAMILIES:
            coating_material_total += cost
    return round(primary_material_total, 2), round(coating_material_total, 2)


def _material_policy_lines(
    *, estimate_id: str, object_id: str, company_id: str, settings: dict[str, Any],
    primary_material_total: float, coating_material_total: float,
) -> list[dict[str, Any]]:
    """Build the three Profile-owned, non-editable material allowances."""
    lines = []
    for offset, (policy_key, label, setting_key, basis, default_percent) in enumerate(_MATERIAL_POLICY_SPECS):
        percent = _number(settings.get(setting_key), default_percent)
        base = coating_material_total if basis == "coatings" else primary_material_total
        amount = round(max(base, 0) * percent / 100, 2)
        basis_label = "coating material cost" if basis == "coatings" else "primary material cost"
        lines.append({
            "estimate_id": estimate_id,
            "object_id": object_id,
            "company_id": company_id,
            "line_id": f"{object_id}_material_policy_{policy_key}",
            "section": "material",
            "group_name": "Materials",
            "item_name": label,
            "catalog_match_query": None,
            "unit": "formula",
            "unit_cost": None,
            "quantity": None,
            "cost": amount,
            "source": "pricing_policy",
            "sort_order": 900 + offset * 10,
            "needs_price": False,
            "needs_review": False,
            "confidence": 100,
            "quantity_basis": "formula",
            "notes": f"{_format_number(percent)}% of {basis_label}",
            "raw_agent_json": {
                "policy": f"{policy_key}_percent_of_{basis}",
                "percent": percent,
                "basis": basis,
                "base_material_cost": base,
                "locked": True,
            },
        })
    return lines


def _purchase_unit_display(line: dict[str, Any]) -> str:
    purchase_kind = str(line.get("purchase_kind") or "")
    specs = line.get("label_specifications") or {}
    if any(key in specs for key in ("glass_pieces_per_set", "mirror_pieces_per_set")):
        return "set"
    dimensions = line.get("purchasable_dimensions") or {}
    selection = str(line.get("selection_key") or "")
    if selection.split("|", 1)[0] == "edge_banding":
        if purchase_kind == "linear_cut":
            return "m"
        if purchase_kind == "linear_stock":
            length = _number(dimensions.get("length_mm"), 0)
            return f"roll {_format_number(length / 1_000)} m" if length > 0 else "roll"
    if purchase_kind == "sheet":
        length = _number(dimensions.get("length_mm"), 0) if isinstance(dimensions, dict) else 0
        width = _number(dimensions.get("width_mm"), 0) if isinstance(dimensions, dict) else 0
        if length > 0 and width > 0:
            return f"sheet {_format_number(length)} × {_format_number(width)} mm"
        return "sheet"
    if purchase_kind == "linear_stock":
        length = _number(dimensions.get("length_mm"), 0) if isinstance(dimensions, dict) else 0
        name = str(line.get("display_name") or "").casefold()
        unit = "roll" if "led strip" in name else "bar" if (
            "led_profile_kit" in selection or ("led" in name and "profile" in name)
        ) else "stock"
        return f"{unit} {_format_number(length)} mm" if length > 0 else "stock length"
    if purchase_kind in {"piece", "direct"}:
        count = _number(line.get("package_quantity"), 1)
        if _runner_set_size(line) > 1:
            return "set"
        return f"pack of {_format_number(count)}" if count > 1 else "piece"
    return _purchase_unit_label(purchase_kind)


def _with_saved_element_ownership(client, checked, source, object_row, *, estimate_id, object_id):
    """Use the immutable Parts result to enrich the flat snapshots saved before 9.38."""
    parts = checked.get("parts") or []
    run_id = object_row.get("run_id")
    company_id = object_row.get("company_id")
    if (not parts or all("block_id" in row for row in parts)
            or not run_id or not company_id or source.get("run_id") != run_id
            or source.get("estimate_id") != estimate_id or not source.get("source_audit_sha256")):
        return checked

    from use_cases.estimation_parts_check_runtime import load_parts_check

    try:
        saved = load_parts_check(client=client, company_id=str(company_id), run_id=str(run_id),
                                 estimate_id=estimate_id)
        if saved["status"] != "ready":
            return checked
        report = json.loads(saved["payload"])
        if report.get("source_audit_sha256") != source.get("source_audit_sha256"):
            return checked
        obj = report["objects"][object_id]
        original = obj["parts"]
        if len(original) != len(parts):
            return checked
        for row, detail in zip(parts, original, strict=True):
            if row.get("component_role") != detail["role"]:
                return checked
            if detail.get("quantity") is not None and row.get("quantity") != detail["quantity"]:
                return checked
            if any(value.get("mm") is not None and row.get(f"{axis}_mm") != value["mm"]
                   for axis, value in detail["dimensions"].items() if axis in ("length", "width", "thickness")
                   and axis not in row.get("estimated_dimensions", {})):
                return checked
    except Exception:
        logging.getLogger(__name__).warning("Could not read archived element ownership for estimate %s", estimate_id,
                                            exc_info=True)
        return checked
    return {**checked, "blocks": obj.get("blocks", []),
            "parts": [{**row, "block_id": detail.get("block_id"),
                       "scope_quantity": detail.get("scope_quantity", 1),
                       "colour_temperature_k": detail.get("colour_temperature_k")}
                      for row, detail in zip(parts, original, strict=True)]}


def _finished_part_elements(parts):
    return [{**row, "size": " × ".join(_format_number(value) if value else "—" for value in (
        row["length_mm"], row["width_mm"],
    )) + " mm"} for row in parts]


def _element_groups(facts_payload):
    mirrors = facts_payload.get("finished_mirror_sets") or {}
    parts = [row for row in facts_payload.get("parts") or () if isinstance(row, dict)
             and not row.get("finished_glass") and not (mirrors and row.get("component_role") == "mirror_glass")]
    groups = []
    if glass := facts_payload.get("finished_glass_set"):
        groups.append({"label": "Glass details per set", "priced": True, "rows": _finished_part_elements(glass["parts"])})
    if mirrors:
        groups.append({"label": "Mirror details per item", "priced": True, "rows": _finished_part_elements([
            {**part, "label": f"Mirror · {part['block_id']}" if part.get("block_id") else "Mirror"}
            for package in mirrors.values() for part in package["parts"]
        ])})
    if not all("block_id" in row for row in parts):
        rows = _element_rows_from_bom({"parts": parts})
        return [*groups, {"label": "", "rows": rows}] if rows else groups

    blocks = {block["id"]: block for block in facts_payload.get("blocks", ()) if block.get("id")}
    scoped = {block_id: [] for block_id in blocks}
    common = []
    for row in parts:
        if block_id := row["block_id"]:
            scoped.setdefault(block_id, []).append(row)
        else:
            common.append(row)
    for block_id, rows in scoped.items():
        block = blocks.get(block_id, {})
        name = block.get("name") or _element_block_name(block.get("basis"), rows)
        groups.append({"label": f"{block_id} · {name}" if name else block_id,
                       "rows": _element_rows_from_bom({"parts": rows})})
    if common:
        groups.append({"label": "Common parts", "rows": _element_rows_from_bom({"parts": common})})
    return groups


def _element_block_name(basis, rows):
    names = {"matched_framed_panel": "Framed panel", "independently_supported_extension": "Supported tabletop",
             "mirror_upright": "Mirror upright", "tall_stack_candidate": "Tall cabinet"}
    if basis in names:
        return names[basis]
    roles = {row.get("component_role") for row in rows}
    if "drawer_front" in roles:
        return "Cabinet with drawers and doors" if "door_front" in roles else "Drawer cabinet"
    if "lift_up_front" in roles:
        return "Lift-up cabinet"
    if "door_front" in roles or "carcass_side" in roles:
        return "Cabinet"
    return ""


def _element_rows_from_bom(facts_payload: dict[str, Any]) -> list[dict[str, Any]]:
    labels = {
        "carcass_side": "Side panel", "carcass_top_bottom": "Top / bottom panel",
        "carcass_back": "Back panel", "facade": "Front panel", "drawer_front": "Drawer front",
        "drawer_bottom": "Drawer bottom", "drawer_side": "Drawer side", "drawer_back": "Drawer back",
        "top": "Top panel", "leg": "Leg", "led_strip_run": "LED strip run", "mirror_glass": "Mirror",
    }
    axes = ("length", "width", "thickness")
    grouped: dict[tuple[object, ...], dict[str, Any]] = {}
    for index, part in enumerate(facts_payload.get("parts") or []):
        if not isinstance(part, dict):
            continue
        role = str(part.get("component_role") or "")
        label = labels.get(role, role.replace("_", " ").capitalize() or "Element")
        if temperature := part.get("colour_temperature_k"):
            label = f"{label} {_format_number(temperature)} K"
        dimensions = tuple(_number(part.get(f"{axis}_mm"), 0) or None for axis in axes)
        count = _number(part.get("quantity"), 0) * _number(part.get("scope_quantity"), 1)
        # A missing panel dimension is not evidence of an identical cut.
        length, width, thickness = dimensions
        is_mirror = role == "mirror_glass"
        estimates = part.get("estimated_dimensions") or {}
        incomplete = (
            length is None and (width is not None or thickness is not None)
            or width is None and thickness is not None
            or width is not None and thickness is None and "thickness_mm" in part
        )
        key = (role, *dimensions, part.get("colour_temperature_k"), part.get("element_id"),
               index if incomplete or count <= 0 else None)
        if key not in grouped:
            size_dims = dimensions[:2] if is_mirror else dimensions
            last = max((i for i, value in enumerate(size_dims) if value is not None), default=-1)
            size = " × ".join(_format_number(value) if value is not None else "—" for value in size_dims[:last + 1])
            grouped[key] = {"label": label, "quantity": 0, "size": f"{size} mm" if size else "",
                            "estimated": False}
        row = grouped[key]
        if is_mirror:
            row["thickness_mm"] = thickness
            row["thickness_estimated"] = row.get("thickness_estimated", False) or "thickness" in estimates
            row["processing"] = "Processing not specified"
            row["estimated"] |= "length" in estimates or "width" in estimates
        else:
            row["estimated"] |= bool(estimates)
        row["quantity"] = row["quantity"] + count if count > 0 else None
    for row in grouped.values():
        if row.pop("estimated") and row["size"]:
            row["size"] = f"≈ {row['size']}"
    return list(grouped.values())


def _load_object_presentation_preview(
    client: Any, *, company_id: str, run_id: str, object_id: str,
) -> str | None:
    """Inherit Detection's saved crop; calculation pages are never a fallback."""
    if not all((company_id, run_id, object_id)):
        return None
    try:
        item = fetch_rfq_detected_object_presentation(
            client, company_id=company_id, run_id=run_id, object_id=object_id,
        )
        ref = saved_presentation_preview_ref(item)
        prefix = f"storage://rfq-estimation-evidence/{company_id}/{run_id}/{object_id}/"
        if not ref or not ref.startswith(prefix) or ".." in ref.removeprefix(prefix).split("/"):
            return None
        return _estimation_preview_url(client, ref, company_id=company_id)
    except Exception:
        logging.getLogger(__name__).warning(
            "Could not load saved object presentation for %s/%s", run_id, object_id,
            exc_info=True,
        )
        return None


def _estimation_preview_url(
    client: Any,
    storage_ref: str,
    *,
    company_id: str,
) -> str | None:
    prefix = "storage://rfq-estimation-evidence/"
    if not storage_ref.startswith(prefix):
        return None
    object_path = storage_ref.removeprefix(prefix)
    if not company_id or not object_path.startswith(f"{company_id}/"):
        return None
    try:
        response = client.storage.from_("rfq-estimation-evidence").create_signed_url(
            object_path,
            3600,
        )
    except Exception:
        return None
    if isinstance(response, dict):
        return response.get("signedURL") or response.get("signed_url")
    return getattr(response, "signedURL", None) or getattr(response, "signed_url", None)


def approve_object_estimate(
    *, estimate_id: str, object_id: str, recalculate: bool = False,
    expected_updated_at: str | None = None,
) -> dict[str, Any]:
    """Confirm the persisted result; purchasing/costing belongs to initial/Save."""
    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id)
    obj = fetch_rfq_object_confirmation(client, estimate_id=estimate_id, object_id=object_id)
    if obj.get('status') not in {'completed', 'review_required'}:
        raise ValueError('The object is not ready to approve.')
    if obj.get('approved'):
        return {'costs_changed': False, 'approved': True, 'object': obj}
    if expected_updated_at and obj.get('updated_at') != expected_updated_at:
        raise ValueError('The object changed. Reopen its current saved result before approving.')
    saved = update_rfq_object_estimate_approved(client, estimate_id=estimate_id, object_id=object_id,
        approved=True, expected_status=obj['status'],
        **({'expected_updated_at': obj['updated_at']} if obj.get('updated_at') else {}))
    if not saved:
        raise RuntimeError('Confirmation was not acknowledged. Please retry.')
    return {'costs_changed': False, 'approved': True, 'object': {**obj, **saved}}


def _object_material_context(client: Any, *, estimate_id: str, object_id: str) -> dict[str, Any]:
    objects_df = fetch_rfq_object_estimates(client, estimate_id)
    matching = objects_df[objects_df["object_id"] == object_id]
    if matching.empty:
        raise PermissionError("Object is not part of this estimate.")
    return matching.iloc[0].to_dict()


def _material_requirement_id(line: dict[str, Any]) -> str:
    raw = line.get("raw_agent_json") or {}
    if not isinstance(raw, dict):
        return ""
    facts = raw.get("facts") or {}
    return str(facts.get("requirement_id") or "") if isinstance(facts, dict) else ""


def _material_total_cost(*, unit_cost: float, quantity_per_item: float, object_quantity: float) -> float:
    return round(unit_cost * quantity_per_item * max(object_quantity, 1), 2)


def _purchase_unit_label(purchase_kind: object) -> str:
    return {
        "sheet": "sheet",
        "area_direct": "m²",
        "linear_stock": "stock length",
        "linear_cut": "cut length",
        "piece": "piece",
        "direct": "purchase unit",
        "volume_direct": "m³",
    }.get(str(purchase_kind or ""), "purchase unit")


def _project_material_purchase_rows(plan_snapshot: dict[str, Any], *, include_metadata: bool = False) -> list[dict[str, Any]]:
    """Return actual estimate-wide purchases, never per-object consumption norms."""
    from use_cases.material_engine_adapter import SAVED_PURCHASE_ALLOCATION_POLICY
    result = []
    for line in plan_snapshot.get("lines") or []:
        if not isinstance(line, dict):
            continue
        quantity = _number(line.get("purchase_quantity"), 0)
        cost = _number(line.get("total_cost"), 0)
        purchases = line.get("object_purchases") or {}
        settled = line.get('purchase_allocation_policy') == SAVED_PURCHASE_ALLOCATION_POLICY
        legacy_complete = not plan_snapshot.get('purchase_allocation_policy') and purchases.keys() <= set(
            plan_snapshot.get('material_review_order') or ())
        if purchases and (settled or legacy_complete):
            quantity = sum(row["quantity"] for row in purchases.values())
            cost = sum(row["total"] for row in purchases.values())
        if quantity <= 0:
            continue
        kind = str(line.get("purchase_kind") or "")
        quantity_text = f"{quantity:.0f}" if kind in {"sheet", "piece", "linear_stock"} else f"{quantity:.1f}"
        result.append({
            "item": _plan_material_display_label(
                line, family=str(line.get("selection_key") or "").split("|", 1)[0], name=line.get("display_name"),
            ),
            "purchase": f"{quantity_text} {_purchase_unit_display(line)}",
            "unit_price": _number(line.get("price_per_purchase_unit"), 0),
            "total_cost": cost,
            **({"purchase_quantity_value": quantity,
                "purchase_unit": _purchase_unit_display(line).split(" ", 1)[0],
                "object_ids": sorted({str(a.get("object_id")) for a in line.get("allocations") or []}),
                "candidate_id": line.get("candidate_id"),
                "catalog_candidate_ids": (line.get("label_specifications") or {}).get("catalog_candidate_ids", []),
                "supplier_name": line.get("supplier_name"),
                "material_id": line.get("material_id"),
            } if include_metadata else {}),
            "price_source": {"company": "C", "israel_reference": "I"}.get(
                str(line.get("authority") or ""), "A"
            ),
        })
    return result


def _material_norms_from_plan(
    plan_snapshot: dict[str, Any], *, selection_key: str | None = None,
) -> dict[tuple[str, str], tuple[str, float]]:
    """Return internal allocation weights, never rendered purchase quantities."""
    result: dict[tuple[str, str], tuple[str, float]] = {}
    for line in plan_snapshot.get("lines") or []:
        if not isinstance(line, dict):
            continue
        if selection_key is not None and line.get("selection_key") != selection_key:
            continue
        purchase_kind = str(line.get("purchase_kind") or "")
        if purchase_kind in {"sheet", "area_direct"}:
            unit, divisor, dimension = "m²", 1_000_000.0, "area"
        elif purchase_kind in {"linear_stock", "linear_cut"}:
            unit, divisor, dimension = "m", 1_000.0, "length"
        elif purchase_kind in {"piece", "direct"}:
            unit, divisor, dimension = "piece", 1.0, "quantity"
        elif purchase_kind == "volume_direct":
            unit, divisor, dimension = "m³", 1_000_000_000.0, "volume"
        else:
            continue
        for allocation in line.get("allocations") or []:
            if not isinstance(allocation, dict):
                continue
            object_id = str(allocation.get("object_id") or "")
            requirement_id = str(allocation.get("material_requirement_id") or "")
            if not object_id or not requirement_id:
                continue
            if dimension == "area":
                amount = _number(allocation.get("area_mm2"), 0) / divisor
                if amount <= 0:
                    amount = (
                        _number(allocation.get("length_mm"), 0)
                        * _number(allocation.get("width_mm"), 0)
                        * _number(allocation.get("quantity"), 1)
                        / divisor
                    )
            elif dimension == "length":
                amount = _number(allocation.get("length_mm"), 0) / divisor
                amount *= _number(allocation.get("quantity"), 1)
            elif dimension == "volume":
                amount = _number(allocation.get("volume_mm3"), 0) / divisor
            else:
                amount = _number(allocation.get("quantity"), 0)
            if amount <= 0:
                continue
            key = (object_id, requirement_id)
            existing = result.get(key)
            # One pricing key must map to one purchase form.  If a malformed
            # plan violates that invariant, do not publish an arbitrary unit.
            if existing and existing[0] != unit:
                result.pop(key, None)
                continue
            result[key] = (unit, (existing[1] if existing else 0.0) + amount)
    return result


def save_object_detail_material_edits(
    *, estimate_id: str, object_id: str, edits: list[dict[str, Any]], preview: bool = False, front_preview=None,
) -> Future:
    """Validate and save a material draft, then queue one pricing update."""
    if not edits or len(edits) > 500:
        raise ValueError("Select between 1 and 500 material changes.")
    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id)
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="material-edit-read") as executor:
        object_future = executor.submit(_object_material_context, client, estimate_id=estimate_id, object_id=object_id)
        plan_future = executor.submit(fetch_rfq_estimate_material_plan, client, estimate_id)
        obj = object_future.result()
        plan_record = _first_row(plan_future.result())
        plan = plan_record.get("plan_payload") or {}
    original_prices = {line['selection_key']:line for line in plan.get('lines', ())
                       if any(row.get('object_id') == object_id for row in line.get('allocations', ()))}
    from use_cases.estimation_front_panels import front_plan_revision
    requested_fronts = {edit.get('lineId', '').removeprefix('__front_panels__:'): edit.get('value')
                        for edit in edits if edit.get('field') == 'front_material'}
    requested_sheets = any(edit.get('field') in {'sheet_material', 'material_excluded', 'additional_material'}
                           or str(edit.get('lineId', '')).startswith('__additional_material__:')
                           for edit in edits if isinstance(edit, dict))
    if (requested_sheets and isinstance(front_preview, dict)
            and front_preview.get('_front_preview_base') == front_plan_revision(plan)):
        plan = front_preview

    if (requested_fronts and isinstance(front_preview, dict) and front_preview.get('_front_preview_base') == front_plan_revision(plan)
            and (front_preview.get('front_material_patch') or {}).get('object_id') == object_id
            and (preview or all((front_preview.get('front_panel_choices') or {}).get(object_id, {}).get(group) == choice
                    for group, choice in requested_fronts.items()))):
        plan = front_preview
    elif not requested_sheets:
        front_preview = None
    company_id = str(obj["company_id"])
    sheet_fields = {'sheet_material', 'material_excluded', 'sheet_options', 'additional_material', 'additional_options'}
    has_sheets = any(edit.get('field') in sheet_fields or str(edit.get('lineId', '')).startswith(('__sheet_scope__:', '__purchase_scope__:'))
                     for edit in edits if isinstance(edit, dict))
    sheet_choices = {}
    sheet_groups = {}
    if has_sheets:
        from use_cases.estimation_sheet_materials import material_purchase_controls
        source_lines = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=object_id).to_dict('records')
        sheet_groups = {group['id']: group for group in material_purchase_controls(plan, source_lines, object_id)}
    if len(edits) == 1 and edits[0].get('field') == 'additional_options' and preview:
        from use_cases.estimation_runtime import preview_additional_options
        return preview_additional_options(client, company_id)
    if len(edits) == 1 and edits[0].get('field') == 'sheet_options' and preview:
        group_id = str(edits[0].get('lineId', '')).removeprefix('__sheet_scope__:')
        if group_id not in sheet_groups or sheet_groups[group_id].get('purchase_only'):
            raise ValueError('This sheet material is no longer available')
        from use_cases.estimation_runtime import preview_sheet_options
        return preview_sheet_options(client, company_id, sheet_groups[group_id])
    owned = {
        line["selection_key"]: line for line in plan.get("lines", ())
        if line.get("selection_key") and any(a.get("object_id") == object_id for a in line.get("allocations", ()))
    }
    if any(str(edit.get('lineId','')).startswith('__material_price__:__coating_material__:') for edit in edits):
        source = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=object_id)
        audit = next(((row.get('raw_agent_json') or {}).get('part_coating') for row in source.to_dict('records')
                      if row.get('source') == _FULL_COST_SOURCE), None)
        for row in _object_detail_material_rows(plan, source, object_id, coating=None if plan is front_preview else audit):
            key = str(row.get('unit_price_line_id','')).removeprefix('__material_price__:')
            if key.startswith('__coating_material__:'):
                owned[key] = {'price_per_purchase_unit':row['purchase_unit_cost']}
    purchases, norm_rows, labor_hours, front_choices = {}, {}, {}, {}
    unit_price_edits = {}
    subcontract_choices = {}
    auto_purchase = set()
    original_quantity = _number(obj.get("quantity"), 1) or 1
    current_quantity = original_quantity
    object_quantity = None
    for edit in edits:
        if isinstance(edit, dict) and edit.get("field") == "object_quantity" and edit.get("lineId") == "__object__":
            object_quantity = _number(edit.get("value"), 0)
            if not isfinite(object_quantity) or not 0 < object_quantity <= 1_000_000 or object_quantity != round(object_quantity, 3):
                raise ValueError("Enter a positive object quantity with up to three decimal places.")
    if object_quantity == current_quantity:
        object_quantity = None
    if object_quantity is not None:
        current_quantity = object_quantity
    for edit in edits:
        if not isinstance(edit, dict):
            raise ValueError("Invalid material edit.")
        field = edit.get("field")
        line_id = str(edit.get("lineId") or "")
        if field == "object_quantity" and line_id == "__object__":
            continue
        if field == "unit_price" and line_id.startswith("__material_price__:"):
            key = line_id.removeprefix("__material_price__:")
            amount = _number(edit.get("value"), -1)
            line = owned.get(key) or original_prices.get(key)
            if preview or line is None or not isfinite(amount) or not 0 <= amount < 1e10 or amount != int(amount):
                raise ValueError("Enter a valid unit price for this purchase line")
            if amount != floor(_number(line.get('price_per_purchase_unit'), -1) + .5):
                from use_cases.material_engine_adapter import material_price_identity
                target = key if key in owned else '__saved_price_offer__:' + material_price_identity(line)
                unit_price_edits[target] = amount
            continue
        if field == "labor_hours":
            from use_cases.labor_hours import BLOCKS
            if line_id not in BLOCKS:
                raise ValueError("This labor block is no longer available.")
            labor_hours[line_id] = validate_hours(edit.get("value"))
            continue
        if field in {"subcontractor_total", "subcontractor_unit_price"}:
            if preview or line_id not in SERVICE_FIELDS:
                raise ValueError("This subcontracted operation is no longer available.")
            amount = validate_amount(edit.get("value"))
            if amount != int(amount):
                raise ValueError('Enter a whole amount without VAT')
            if field == 'subcontractor_unit_price':
                if line_id != 'part-coating':
                    raise ValueError('This subcontractor unit price is unavailable')
                records = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=object_id).to_dict('records')
                saved_cost = next((row.get('raw_agent_json') or {} for row in records if row.get('source') == _FULL_COST_SOURCE), {})
                area = _number((saved_cost.get('part_coating') or {}).get('area_m2'), 0)
                if area <= 0:
                    raise ValueError('A saved coating area is required to edit this unit price')
                amount = validate_amount(round(float(amount) * area, 2))
            subcontract_choices[line_id] = amount
            continue
        if field == "part_coating_route":
            from use_cases.sheet_processing_route import validate_route
            if preview or line_id != COATING_ROUTE:
                raise ValueError("Invalid coating route change.")
            route = validate_route(edit.get("value"))
            if route == "in_house":
                machinery = load_sheet_processing_machinery(client, company_id)
                current = calculate_part_coating(plan, object_id=object_id, machinery=machinery)
                if current.get("booth_availability") != "in_house" and any(
                        batch["finish"] != "oil" for batch in current["batches"]):
                    raise ValueError("In-house spray coating is unavailable. Check Machinery settings.")
            subcontract_choices[COATING_ROUTE] = route
            continue
        if field == "sheet_processing_route":
            from use_cases.sheet_processing_route import validate_route
            if preview or line_id != "__sheet_processing_route__":
                raise ValueError("Invalid sheet processing route change")
            route = validate_route(edit.get("value"))
            if route == "in_house":
                availability = load_sheet_processing_machinery(client, company_id).get("availability") or {}
                if availability.get("wood_cnc_router") == "not_in_house" and availability.get("wood_panel_saw") == "not_in_house":
                    raise ValueError("In-house sheet processing is unavailable. Check Machinery settings.")
            sheet_choices[(object_id, "__processing_route__")] = {"route": route}
            continue
        if field == "front_material" and line_id.startswith("__front_panels__:"):
            from use_cases.estimation_front_panels import validate_front_choices

            source_lines = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=object_id)
            groups = front_panel_controls(plan, source_lines.to_dict("records"), object_id)
            group_id = line_id.removeprefix("__front_panels__:")
            choice = str(edit.get("value") or "")
            validate_front_choices(groups, {group_id: choice})
            front_choices[(object_id, group_id)] = choice
            continue
        if field in {'additional_material', 'required_material'} and line_id.startswith('__additional_material__:'):
            from use_cases.estimation_additions import addition_id
            req = addition_id(line_id.split(':', 1)[1])
            if field == 'additional_material':
                payload = edit.get('value')
                if not isinstance(payload, dict): raise ValueError('Select a material and quantity')
            else:
                existing = (sheet_choices.get((object_id, req)) or {}).get('additional_material') or (
                    (plan.get('additional_materials') or {}).get(object_id, {}).get(req))
                if not existing: raise ValueError('This additional material is no longer available')
                payload = {'choice_id': existing['choice_id'], 'quantity': edit.get('value')}
            sheet_choices.setdefault((object_id, req), {})['additional_material'] = payload
            continue
        if line_id.startswith(('__sheet_scope__:', '__purchase_scope__:')):
            group_id = line_id.split(':', 1)[1]
            group = sheet_groups.get(group_id)
            if group is None:
                raise ValueError('This sheet material is no longer available')
            if group.get('row_only') and field != 'material_excluded':
                raise ValueError('This purchase can only be excluded or restored')
            if field == 'required_material' and group.get('purchase_only'):
                quantity = _number(edit.get('value'), -1)
                stock = owned.get(group['selection_key'])
                if not stock: raise ValueError('This material is no longer available')
                decimals = 0 if stock.get('purchase_kind') in {'piece','pack'} else 1
                if not isfinite(quantity) or not 0 < quantity <= 1000000 or quantity != round(quantity,decimals):
                    raise ValueError('Enter a positive material quantity with up to one decimal place' if decimals else 'Enter a positive whole material quantity')
                shares = [(req, *_required_material_volume([a for a in stock['allocations']
                    if a['object_id'] == object_id and a['material_requirement_id'] == req], purchase_kind=stock['purchase_kind']))
                    for req in group['requirement_ids']]
                total = sum(amount for req,amount,unit in shares)
                if not total: raise ValueError('This material cannot be recalculated')
                for req,amount,unit in shares:
                    norm_rows[req]={'estimate_id':estimate_id,'object_id':object_id,'company_id':company_id,
                        'material_requirement_id':req,'quantity_per_item':quantity*amount/total/current_quantity,
                        'unit':{'m²':'m2','m³':'m3','piece':'ea'}.get(unit,unit),'source_line_id':None}
                auto_purchase.add(group['selection_key'])
                continue
            if field == 'sheet_material':
                sheet_choices.setdefault((object_id, group_id), {})['choice'] = str(edit.get('value') or '')
                continue
            if field == 'material_excluded':
                if not isinstance(edit.get('value'), bool):
                    raise ValueError('Select whether this purchase is included')
                sheet_choices.setdefault((object_id, group_id), {})['excluded'] = edit['value']
                continue
            if field == 'purchase_quantity':
                amount = _number(edit.get('value'), -1)
                if not isfinite(amount) or not 0 <= amount <= 1_000_000 or (owned.get(group['selection_key'], {}).get('purchase_kind') in {'sheet','piece','linear_stock'} and amount != int(amount)):
                    raise ValueError('Enter a whole number of purchase units')
                from use_cases.estimation_sheet_materials import sheet_rows
                from use_cases.material_engine_adapter import object_purchase_key
                projected = sheet_rows(plan, _material_rows_from_plan(plan, object_id=object_id), source_lines, object_id)
                current = next(row for row in projected if (row.get('sheet_scope') or row.get('purchase_scope') or {}).get('id') == group_id)
                key = object_purchase_key(object_id, group['selection_key']) if plan.get('material_review_order') is not None else group['selection_key']
                purchases[key] = purchases.get(key, current['sheet_parent_quantity']) + amount - current['sheet_scope_quantity']
                sheet_choices.setdefault((object_id, group_id), {})['purchase_quantity'] = amount
                continue
        if not plan.get("parts_check_source"):
            raise ValueError("A saved material plan is required to edit materials.")
        amount = _number(edit.get("value"), -1)
        if not isfinite(amount) or amount < 0.0001 or amount >= 10_000_000_000 or amount != round(amount, 1):
            raise ValueError("Enter a positive quantity with one decimal place.")
        if field == "purchase_quantity" and line_id.startswith("__material_purchase__:"):
            key = line_id.removeprefix("__material_purchase__:")
            if key not in owned:
                raise ValueError("This purchase line is no longer available.")
            if owned[key].get("purchase_kind") in {"sheet", "linear_stock", "piece"} and amount != int(amount):
                raise ValueError("Enter a whole number of purchase units.")
            if plan.get("material_review_order") is not None:
                from use_cases.material_engine_adapter import object_purchase_key

                key = object_purchase_key(object_id, key)
            purchases[key] = amount
            continue
        if field != "required_material":
            raise ValueError("This field cannot be recalculated.")
        if line_id.startswith('__sheet_scope__:'):
            group = sheet_groups[line_id.removeprefix('__sheet_scope__:')]
            wanted = set(group['requirement_ids'])
            norms = {key: val for key, val in _material_norms_from_plan(plan).items()
                     if key[0] == object_id and key[1] in wanted}
            if group.get('mixed'):
                from use_cases.estimation_sheet_materials import _scope_allocation
                scoped = {**plan, 'lines': [{**line, 'allocations': [a for a in line['allocations']
                          if _scope_allocation(a, group, object_id)]} for line in plan['lines']]}
                total = sum(qty for unit, qty in _material_norms_from_plan(scoped).values())
                if total > 0:
                    norms = {(object_id, group['front_requirement_id']): ('m²', total)}
                    if object_quantity is not None or abs(amount - total) >= 1e-8:
                        sheet_choices.setdefault((object_id, group['id']), {})['isolate_norm'] = True
            affected_keys = {group['selection_key']}
        elif line_id.startswith("__material_selection__:"):
            key = line_id.removeprefix("__material_selection__:")
            norms = _material_norms_from_plan(plan, selection_key=key) if key in owned else {}
            affected_keys = {key} if key in owned else set()
        elif line_id.startswith("__material_requirement__:"):
            requirement_id = line_id.removeprefix("__material_requirement__:")
            norms = {key: val for key, val in _material_norms_from_plan(plan).items() if key[1] == requirement_id}
            affected_keys = {key for key, line in owned.items() if any(
                allocation.get("object_id") == object_id and allocation.get("material_requirement_id") == requirement_id
                for allocation in line["allocations"]
            )}
        else:
            norms = {}
            affected_keys = set()
        requirements = {key[1]: val for key, val in norms.items() if key[0] == object_id}
        if not requirements or len({unit for unit, _ in requirements.values()}) != 1:
            raise ValueError("This material row has no editable requirement.")
        # Saved material norms are in physical runner counts; the editor uses two-piece sets.
        set_sizes = {_runner_set_size(owned[key]) for key in affected_keys}
        if set_sizes == {2}:
            amount *= 2
        total = sum(quantity for _, quantity in requirements.values())
        if object_quantity is None and abs(amount - total) < 1e-8:
            continue
        auto_purchase.update(affected_keys)
        pricing_quantity = object_quantity if object_quantity is not None else _number(
            (plan.get("object_quantities") or {}).get(object_id), current_quantity)
        per_item = amount / pricing_quantity
        ordered = sorted(requirements.items(), key=lambda item: item[1][1])
        shares = [(key, unit, round(per_item * quantity / total, 4))
                  for key, (unit, quantity) in ordered[:-1]]
        last_key, (last_unit, _) = ordered[-1]
        shares.append((last_key, last_unit, round(per_item - sum(q for _, _, q in shares), 4)))
        if any(quantity <= 0 for _, _, quantity in shares):
            raise ValueError("The required quantity is too small for this material row.")
        for requirement_id, unit, quantity in shares:
            norm_rows[requirement_id] = {"estimate_id": estimate_id, "object_id": object_id,
                "material_requirement_id": requirement_id, "company_id": company_id,
                "quantity_per_item": quantity, "unit": unit, "source_line_id": None}

    labor_quantity = object_quantity if object_quantity is not None else _number(
        (plan.get("object_quantities") or {}).get(object_id), current_quantity)
    labor_edits = override_lines(labor_hours, estimate_id=estimate_id, object_id=object_id,
                                 company_id=company_id, quantity=labor_quantity)
    labor_edits.extend(choice_lines(subcontract_choices, estimate_id=estimate_id,
                                    object_id=object_id, company_id=company_id))
    if preview:
        if (not front_choices and not sheet_choices) or norm_rows or purchases or object_quantity is not None or labor_hours:
            raise ValueError("Only front panel material choices can be previewed.")
        from use_cases.estimation_runtime import preview_front_panel_materials

        return preview_front_panel_materials(
            estimate_id=estimate_id, run_id=str(obj["run_id"]), company_id=company_id, choices=front_choices,
            **({'front_preview': front_preview} if front_preview is not None else {}),
            **({'sheet_edits': sheet_choices} if sheet_choices else {}),
        )
    if not norm_rows and not purchases and object_quantity is None and not front_choices and not sheet_choices and not unit_price_edits:
        upsert_rfq_estimate_lines(client, lines=labor_edits)
        if labor_edits:
            summary = _recalculate_object_estimate_totals(client, estimate_id=estimate_id, object_id=object_id,
                                                object_row=obj, plan_snapshot=plan, approved=False, include_receipt=True)
            if summary and summary.get('_object_detail_receipt'):
                plan = {**plan,'_object_detail_receipts':{object_id:summary['_object_detail_receipt']},
                        '_material_plan_updated_at':plan_record.get('updated_at')}
        receipt = Future()
        receipt.set_result(plan)
        return receipt
    if plan.get("status") not in {"planned", "needs_review"} or not plan.get("parts_check_source"):
        raise ValueError("The saved material plan is not available yet. Try again when it is ready.")
    if object_quantity is not None and company_auth_enabled():
        assert_run_owned(client, str(obj["run_id"]), company_id)
    upsert_rfq_estimate_lines(client, lines=labor_edits)
    from use_cases.estimation_runtime import queue_material_plan_recalculation

    return queue_material_plan_recalculation(
        estimate_id=estimate_id, company_id=company_id, run_id=str(obj["run_id"]),
        norm_keys=frozenset(auto_purchase),
        purchase_keys=frozenset(purchases),
        quantity_edits={object_id: object_quantity} if object_quantity is not None else None,
        norm_edits={(object_id, key): row for key, row in norm_rows.items()},
        purchase_edits=purchases,
        unit_price_edits=unit_price_edits,
        front_choice_edits=front_choices,
        sheet_edits=sheet_choices,
        **({'front_preview': front_preview} if front_preview is not None else {}),
    )


def front_material_preview_receipt(*, estimate_id, object_id, plan):
    """Project a draft purchase plan and full self cost without database writes."""
    client = get_supabase_client()
    obj = {**_object_material_context(client, estimate_id=estimate_id, object_id=object_id), "estimate_id": estimate_id}
    lines = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=object_id).copy()
    if plan.get('_front_preview_publications'):
        import pandas as pd
        updates = {row['line_id']: row for row in plan['_front_preview_publications'] if row['object_id'] == object_id}
        lines = pd.DataFrame([row for row in lines.to_dict('records') if row.get('line_id') not in updates] + list(updates.values()))
    rows = _object_detail_material_rows(plan, lines, object_id)
    primary = sum(_number(row.get("total"), 0) for row in rows if not row.get("locked"))
    coatings = sum(_number(row.get("total"), 0) for row in rows if row.get("is_coating") and not row.get('coating_recipe'))
    for row in rows:
        if row.get("locked") and row.get('policy_basis') != 'coating_area':
            row["total"] = round((coatings if row.get("policy_basis") == "coatings" else primary)
                                 * _number(row.get("policy_percent"), 0) / 100, 2)
            lines.loc[(lines["source"] == "pricing_policy") & (lines["item_name"] == row["item"]), "cost"] = row["total"]
    context = _full_cost_context(client, obj, plan, preserve_labor=not bool(plan.get('_sheet_technology_changed')))
    summary, _ = _full_cost_summary(client, estimate_id=estimate_id, obj=obj, lines=lines,
                                   material_batch=primary, context=context, persist=False)
    rows = [dict(row) for row in summary.get("summary_materials", rows)]
    return {
        "sections": [{"key": "material", "rows": rows,
                      "front_panels": front_panel_controls(plan, lines.to_dict("records"), object_id)}],
        "quantity": _number(obj.get("quantity"), 1), "cost_policy": _FULL_COST_SOURCE,
        "cost_quantity": _number((plan.get("object_quantities") or {}).get(object_id), _number(obj.get("quantity"), 1)),
        "self_cost": {"excl_vat": summary["self_cost_ex_vat"], "vat": summary["vat_amount"],
                      "batch_excl_vat": _detail_batch_net(summary),
                      "total": summary["self_cost_total"], "partial": summary["partial"]},
        "labor": summary.get("labor"), "overhead": summary.get("overhead"),
        "labor_hourly_rate": summary.get('labor_hourly_rate',50),
        "part_coating": summary.get('part_coating'),
        "subcontracted_work": summary.get("subcontracted_work", {}),
        'solid_wood': summary.get('solid_wood'),
        "labor_hours_overrides": overrides_from_lines(lines),
        "labor_block_hours": {**{key: value["hours"] for key, value in summary["labor_blocks"].items() if value},
                              **{key: value["hours"] for key, value in summary.get("labor_work", {}).items() if value}},
    }


def _saved_pricing_context(obj, lines, plan):
    """Reuse this object's accepted costing inputs for a price-only write."""
    records = lines.to_dict('records')
    saved = next((row.get('raw_agent_json') for row in records if row.get('source') == _FULL_COST_SOURCE), None)
    if not isinstance(saved, dict) or not saved.get('labor') or not saved.get('labor_blocks') or not isinstance(saved.get('part_coating'), dict):
        return None
    overhead = saved.get('overhead') or {}
    if (overhead.get('status') != 'ready' or _number(overhead.get('capacity_hours'), 0) <= 0
            or any(str(overhead.get(key)) != str(obj.get(key)) for key in ('company_id','object_id','estimate_id'))):
        return None
    settings = {'vat_percent':overhead['vat_percent'], 'production_monthly_hours':overhead['capacity_hours'],
                'capacity_source':overhead.get('capacity_source')}
    monthly = {}
    for row in overhead['lines']:
        raw = row.get('raw_agent_json') or {}
        column = raw.get('source_column')
        if not column:
            return None
        if 'percent' in raw:
            settings[column] = raw['percent']
        else:
            monthly[column] = row['monthly_cost']
            if raw.get('production_capacity_audit') is not None:
                settings['production_capacity_audit'] = raw['production_capacity_audit']
    for policy, _label, setting, basis, _default in _MATERIAL_POLICY_SPECS:
        record = next((row for row in records if row.get('source') == 'pricing_policy'
                       and (row.get('raw_agent_json') or {}).get('policy') == f'{policy}_percent_of_{basis}'), None)
        if record is None:
            return None
        settings[setting] = record['raw_agent_json']['percent']
    return {'settings':settings,'monthly':monthly,'plan':plan,'parts':{},'machinery':{},
            'preserve_labor':True,'pricing_only':True,'labor_hourly_rate':saved.get('labor_hourly_rate',50)}


def apply_material_plan_allocations(
    client: Any,
    *,
    estimate_id: str,
    plan_snapshot: dict[str, Any],
    changed_requirements: set[tuple[str, str]] | None = None,
    changed_quantity_objects: set[str] | None = None,
    object_contexts: dict[str, dict[str, Any]] | None = None,
    protected_approval_objects: set[str] | None = None,
    preserve_labor: bool = False,
    pricing_only: bool = False,
    source_lines: Any = None,
    saved_summaries: dict | None = None,
) -> dict[str, dict[str, Any]]:
    """Project rounded purchase costs back into the owning Object Detail rows."""
    # A partial plan is still authoritative for the requirements it actually
    # resolved. Do not hide priced Company/Israel materials merely because a
    # different requirement remains review-required.
    if str(plan_snapshot.get("status") or "") not in {"planned", "needs_review"}:
        return {}
    receipts = {}
    allocation_costs = {
        (str(row.get("object_id") or ""), str(row.get("material_requirement_id") or "")): _number(
            row.get("cost_ex_vat"), 0
        )
        for row in plan_snapshot.get("object_material_costs") or []
        if isinstance(row, dict)
    }
    material_norms = _material_norms_from_plan(plan_snapshot)
    resolved_names = {
        (str(allocation.get("object_id") or ""), str(allocation.get("material_requirement_id") or "")):
        str(line.get("display_name") or "")
        for line in plan_snapshot.get("lines") or []
        if isinstance(line, dict)
        for allocation in line.get("allocations") or []
        if isinstance(allocation, dict) and str(line.get("display_name") or "")
    }
    resolved_authorities = {
        (str(allocation.get("object_id") or ""), str(allocation.get("material_requirement_id") or "")):
        str(line.get("authority") or "")
        for line in plan_snapshot.get("lines") or []
        if isinstance(line, dict)
        for allocation in line.get("allocations") or []
        if isinstance(allocation, dict)
    }
    purchase_context = {
        (str(allocation.get("object_id") or ""), str(allocation.get("material_requirement_id") or "")): {
            "purchase_kind": str(line.get("purchase_kind") or ""),
            "purchase_quantity": _number(line.get("purchase_quantity"), 0),
            "purchase_unit": _purchase_unit_display(line),
            "price_per_purchase_unit": _number(line.get("price_per_purchase_unit"), 0),
            "purchase_total_cost": _number(line.get("total_cost"), 0),
        }
        for line in plan_snapshot.get("lines") or []
        if isinstance(line, dict)
        for allocation in line.get("allocations") or []
        if isinstance(allocation, dict)
    }
    assumption_fallbacks = {
        (str(row.get("object_id") or ""), str(row.get("material_requirement_id") or "")): row
        for row in plan_snapshot.get("assumption_fallbacks") or []
        if isinstance(row, dict)
    }
    checked_objects = plan_snapshot.get("parts_check") or {}
    changed_purchase_objects = {oid for oid, req in changed_requirements or () if req.startswith(('__purchase_row__:', 'additional-material-', '__coating_material__:'))}
    if not changed_purchase_objects and not allocation_costs and not assumption_fallbacks and not checked_objects and not changed_quantity_objects:
        return {}
    lines_df = source_lines if source_lines is not None else fetch_rfq_estimate_lines(client, estimate_id)
    published_materials = {}
    def publish_material(line_id, values):
        published_materials[line_id] = values
        update_rfq_estimate_line(client, estimate_id=estimate_id, line_id=line_id, values=values)
    affected_object_ids: set[str] = set()
    for _, item in lines_df.iterrows():
        line = item.to_dict()
        if str(line.get("section") or "") != "material":
            continue
        object_id = str(line.get("object_id") or "")
        requirement_id = _material_requirement_id(line)
        if changed_requirements is not None and (object_id, requirement_id) not in changed_requirements:
            continue
        assumption = assumption_fallbacks.get((object_id, requirement_id))
        allocated_cost = allocation_costs.get((object_id, requirement_id))
        norm = material_norms.get((object_id, requirement_id))
        if allocated_cost is None or norm is None:
            continue
        _unit, total_required_quantity = norm
        if total_required_quantity <= 0:
            continue
        context = purchase_context.get((object_id, requirement_id))
        if context is None:
            continue
        raw_agent_json = {
            **(line.get("raw_agent_json") if isinstance(line.get("raw_agent_json"), dict) else {}),
            "material_plan_allocation": {**context, "allocated_cost": round(allocated_cost, 2)},
        }
        if assumption is not None:
            rationale = (assumption.get("assumption_price") or {}).get("rationale") or []
            publish_material(
                line_id=str(line.get("line_id") or ""),
                values={
                    "item_name": str(assumption["source_name"]),
                    "unit": "project allocation",
                    "quantity": None,
                    "unit_cost": None,
                    "cost": round(allocated_cost, 2),
                    "needs_price": False,
                    "needs_review": False,
                    "notes": " ".join(str(item) for item in rationale),
                    "raw_agent_json": {**raw_agent_json, "price_source": "A"},
                    "updated_at": datetime.now(UTC).isoformat(),
                },
            )
            affected_object_ids.add(object_id)
            continue
        publish_material(
            line_id=str(line.get("line_id") or ""),
            values={
                "unit_cost": None,
                "unit": "project allocation",
                "quantity": None,
                "cost": round(allocated_cost, 2),
                "needs_price": False,
                "notes": "Allocated from the estimate-wide Material Plan",
                "raw_agent_json": {
                    **raw_agent_json,
                    "price_source": {"company": "C", "israel_reference": "I"}.get(
                        resolved_authorities.get((object_id, requirement_id)), "A"
                    ),
                },
                "updated_at": datetime.now(UTC).isoformat(),
                **({"item_name": resolved_names[(object_id, requirement_id)]}
                   if resolved_names.get((object_id, requirement_id)) else {}),
            },
        )
        affected_object_ids.add(object_id)
    target_objects = affected_object_ids | (changed_quantity_objects or set()) | changed_purchase_objects
    if changed_requirements is None:
        target_objects.update(checked_objects)
    elif changed_quantity_objects:
        # Compatible timber batches share setups. A changed member updates all
        # solid owners through this existing allocation path, with no polling.
        from use_cases.solid_wood import collect_parts
        target_objects.update(p['object_id'] for p in collect_parts(plan_snapshot))
    full_context = None
    for object_id in target_objects:
        checked = checked_objects.get(object_id) or {}
        review_required = bool(checked.get("issues") or checked.get("has_estimated_costs")
                               or checked.get("unpriced_requirements") or checked.get("has_unresolved_demands"))
        has_priced_materials = any(oid == object_id for oid, _ in allocation_costs)
        if checked and object_id not in affected_object_ids and not has_priced_materials:
            update_rfq_object_estimate_totals(
                client, estimate_id=estimate_id, object_id=object_id,
                self_cost_ex_vat=None, vat_amount=None, self_cost_total=None,
            )
            update_rfq_object_estimate_progress(
                client, estimate_id=estimate_id, object_id=object_id,
                status="review_required", progress_percent=100, progress_label="material_plan_needs_review",
            )
            continue
        if pricing_only:
            import pandas as pd
            object_rows = pd.DataFrame([{**row, **published_materials.get(row.get('line_id'), {})}
                for row in lines_df.to_dict('records') if str(row.get('object_id')) == object_id])
        else:
            object_rows = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=object_id)
        object_context = (object_contexts or {}).get(object_id)
        if object_context is None:
            object_context = _object_material_context(client, estimate_id=estimate_id, object_id=object_id)
        reused_context = _saved_pricing_context({**object_context,'object_id':object_id,'estimate_id':estimate_id},
                                               object_rows, plan_snapshot) if pricing_only else None
        settings = reused_context['settings'] if reused_context else full_context['settings'] if full_context else _first_row(
            fetch_company_overhead_settings(client, str(object_context.get('company_id') or '')))
        primary_material_total, coating_material_total = _material_policy_base_totals(object_rows)
        policy_lines = _material_policy_lines(
            estimate_id=estimate_id,
            object_id=object_id,
            company_id=str(object_context.get("company_id") or ""),
            settings=settings,
            primary_material_total=primary_material_total,
            coating_material_total=coating_material_total,
        )
        changed_policy_lines = policy_lines
        if changed_requirements is not None:
            existing = {row["line_id"]: row for row in object_rows.to_dict("records")
                        if row.get("source") == "pricing_policy"}
            changed_policy_lines = [
                row for row in policy_lines if row["line_id"] not in existing
                or row["cost"] != existing[row["line_id"]].get("cost")
                or row["raw_agent_json"] != existing[row["line_id"]].get("raw_agent_json")
            ]
        if changed_policy_lines:
            upsert_rfq_estimate_lines(client, lines=changed_policy_lines)
        # Use the same newly published policy values for both costing and its receipt.
        if policy_lines:
            import pandas as pd
            policy_ids = {row["line_id"] for row in policy_lines}
            object_rows = pd.DataFrame([row for row in object_rows.to_dict("records")
                                        if row.get("line_id") not in policy_ids] + policy_lines)
        if plan_snapshot.get("parts_check_source") and full_context is None and reused_context is None:
            full_context = _full_cost_context(
                client, {**object_context, "estimate_id": estimate_id}, plan_snapshot, settings,
                **({"preserve_labor": True} if preserve_labor else {}),
            )
        object_cost_context = reused_context or full_context
        cost_summary = _recalculate_object_estimate_totals(
            client,
            estimate_id=estimate_id,
            object_id=object_id,
            **({"plan_snapshot": plan_snapshot, "cost_context": object_cost_context} if object_cost_context is not None else {}),
            **({"object_row": object_context, "settings": settings, "lines_df": object_rows,
                "published_policy_lines": policy_lines,
                "approved": None if object_id in (protected_approval_objects or ()) else False}
               if changed_requirements is not None or pricing_only else {}),
        )
        status = "review_required" if review_required or (cost_summary and cost_summary.get("partial")) else "completed"
        update_rfq_object_estimate_progress(
            client,
            estimate_id=estimate_id,
            object_id=object_id,
            status=status,
            progress_percent=100,
            progress_label="material_plan_needs_review" if review_required else "materials_costed",
        )

        if cost_summary:
            if saved_summaries is not None:
                saved_summaries[object_id] = cost_summary
            receipts[object_id] = _project_detail_receipt(
                {**object_context, "object_id": object_id}, object_rows, plan_snapshot, cost_summary)
            receipts[object_id]["self_cost"]["vat_percent"] = _number(settings.get("vat_percent"), 18)
            receipts[object_id]['approved'] = cost_summary.get('approved', bool(object_context.get('approved')))
            receipts[object_id]['proposal_input_basis'] = cost_summary.get('basis_sha256')
            receipts[object_id]['updated_at'] = cost_summary.get('object_updated_at')
            receipts[object_id]['status'] = status
    return receipts


def update_object_quantity(
    *,
    estimate_id: str,
    run_id: str,
    object_id: str,
    quantity: float,
    queue_recalculation: bool = True,
) -> float:
    """Persist one canonical item quantity and keep the estimate mirror aligned."""
    normalized = round(float(quantity), 3)
    if normalized <= 0 or normalized > 1_000_000:
        raise ValueError("Quantity must be greater than zero.")

    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id)
    if company_auth_enabled():
        assert_run_owned(client, run_id, get_company_id())

    objects_df = fetch_rfq_object_estimates(client, estimate_id)
    matching = objects_df[
        (objects_df["object_id"] == object_id)
        & (objects_df["run_id"] == run_id)
    ]
    if matching.empty:
        raise PermissionError("Object is not part of this estimate.")

    update_rfq_object_estimate_quantity(
        client,
        estimate_id=estimate_id,
        object_id=object_id,
        quantity=normalized,
        approved=False,
    )
    update_rfq_detected_object(
        client,
        run_id=run_id,
        object_id=object_id,
        values={"quantity": normalized},
    )
    company_id = str(matching.iloc[0].get("company_id") or "")
    if company_id and queue_recalculation:
        _invalidate_and_queue_material_plan(
            client,
            estimate_id=estimate_id,
            company_id=company_id,
            run_id=run_id,
            reason_code="object_quantity_changed",
        )
    return normalized


def apply_object_detail_line_edit(
    *,
    estimate_id: str,
    object_id: str,
    line_id: str,
    field: str,
    value: str,
) -> None:
    """Persist one Object Detail edit and recalculate object totals."""
    field = str(field or "")
    if field not in {
        "unit_cost",
        "quantity",
        "hours",
        "rate",
        "monthly_cost",
        "allocation_basis",
    }:
        return

    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id)
    lines_df = fetch_rfq_estimate_lines_for_object(
        client,
        estimate_id=estimate_id,
        object_id=object_id,
    )
    matching = lines_df[lines_df["line_id"] == line_id]
    if matching.empty:
        return

    line = matching.iloc[0].to_dict()
    section = str(line.get("section") or "")
    if str(line.get("source") or "") == "pricing_policy":
        return
    requirement_id = _material_requirement_id(line) if section == "material" and field == "quantity" else ""
    if section == "material" and field == "quantity" and not requirement_id:
        raise ValueError("Material requirement cannot be edited without a stable requirement id.")
    object_row = _object_material_context(client, estimate_id=estimate_id, object_id=object_id)
    object_quantity = _number(object_row.get("quantity"), 1)
    updates: dict[str, Any] = {"updated_at": datetime.now(UTC).isoformat()}
    material_norm_changed = False

    if field == "allocation_basis":
        if section != "overhead":
            return
        updates["allocation_basis"] = str(value or "").strip()
    else:
        numeric_value = _number_from_edit(value)
        updates[field] = numeric_value

        if section == "material" and field in {"unit_cost", "quantity"}:
            if field == "quantity" and numeric_value <= 0:
                raise ValueError("Material norm per item must be greater than zero.")
            unit_cost = numeric_value if field == "unit_cost" else _number(line.get("unit_cost"), 0)
            quantity = numeric_value if field == "quantity" else _number(line.get("quantity"), 0)
            updates["cost"] = _material_total_cost(
                unit_cost=unit_cost,
                quantity_per_item=quantity,
                object_quantity=object_quantity,
            )
            material_norm_changed = field == "quantity"
        elif section == "labor" and field in {"hours", "rate"}:
            hours = numeric_value if field == "hours" else _number(line.get("hours"), 0)
            rate = numeric_value if field == "rate" else _number(line.get("rate"), 0)
            updates["cost"] = round(hours * rate, 2)
        elif section == "overhead" and field == "monthly_cost":
            old_monthly = _number(line.get("monthly_cost"), 0)
            old_cost = _number(line.get("cost"), 0)
            ratio = old_cost / old_monthly if old_monthly else 0
            updates["cost"] = round(numeric_value * ratio, 2)
        else:
            return

    update_rfq_estimate_line(
        client,
        estimate_id=estimate_id,
        line_id=line_id,
        values=updates,
    )
    if material_norm_changed:
        upsert_rfq_estimate_material_norm_override(
            client,
            estimate_id=estimate_id,
            object_id=object_id,
            material_requirement_id=requirement_id,
            company_id=str(object_row.get("company_id") or ""),
            quantity_per_item=numeric_value,
            unit=str(line.get("unit") or ""),
            source_line_id=line_id,
        )
        _invalidate_and_queue_material_plan(
            client,
            estimate_id=estimate_id,
            company_id=str(object_row.get("company_id") or ""),
            run_id=str(object_row.get("run_id") or ""),
            reason_code="material_norm_changed",
        )
    _recalculate_object_estimate_totals(
        client,
        estimate_id=estimate_id,
        object_id=object_id,
    )


def apply_object_detail_snapshot(
    *,
    estimate_id: str,
    object_id: str,
    run_id: str | None = None,
    edits: list[Any],
    approve: bool = False,
) -> bool:
    """Persist the current Object Detail table snapshot and recalculate once."""
    allowed_fields = {
        "unit_cost",
        "quantity",
        "hours",
        "rate",
        "monthly_cost",
        "allocation_basis",
    }
    edits_by_line: dict[str, dict[str, Any]] = {}
    required_material_edits: dict[str, Any] = {}
    purchase_quantity_edits: dict[str, Any] = {}
    object_quantity: Any = None
    for edit in edits:
        if not isinstance(edit, dict):
            continue
        line_id = str(edit.get("line_id") or "")
        field = str(edit.get("field") or "")
        if line_id == "__object__" and field == "object_quantity":
            object_quantity = edit.get("value")
            continue
        if line_id.startswith("__material_requirement__:") and field == "required_material":
            required_material_edits[line_id.removeprefix("__material_requirement__:")] = edit.get("value"); continue
        if line_id.startswith("__material_purchase__:") and field == "purchase_quantity":
            purchase_quantity_edits[line_id.removeprefix("__material_purchase__:")] = edit.get("value"); continue
        if not line_id or field not in allowed_fields:
            continue
        edits_by_line.setdefault(line_id, {})[field] = edit.get("value")

    if not edits_by_line and not required_material_edits and not purchase_quantity_edits and object_quantity is None:
        return True

    if object_quantity is not None:
        update_object_quantity(
            estimate_id=estimate_id,
            run_id=str(run_id or ""),
            object_id=object_id,
            quantity=_number_from_edit(object_quantity),
        )
    if not edits_by_line and not required_material_edits and not purchase_quantity_edits:
        return False if object_quantity is not None else True

    client = get_supabase_client()
    _assert_screen_estimate_access(client, estimate_id)
    lines_df = fetch_rfq_estimate_lines_for_object(
        client,
        estimate_id=estimate_id,
        object_id=object_id,
    )
    if lines_df.empty:
        return False

    object_row = _object_material_context(client, estimate_id=estimate_id, object_id=object_id)
    current_object_quantity = _number(object_row.get("quantity"), 1)
    material_norm_overrides: list[tuple[str, float, str, str]] = []

    for _, item in lines_df.iterrows():
        line = item.to_dict()
        line_id = str(line.get("line_id") or "")
        line_edits = edits_by_line.get(line_id)
        if not line_edits:
            continue

        section = str(line.get("section") or "")
        if str(line.get("source") or "") == "pricing_policy":
            continue
        updates: dict[str, Any] = {"updated_at": datetime.now(UTC).isoformat()}
        next_values = dict(line)

        if "allocation_basis" in line_edits and section == "overhead":
            value = str(line_edits["allocation_basis"] or "").strip()
            updates["allocation_basis"] = value
            next_values["allocation_basis"] = value

        for field, value in line_edits.items():
            if field == "allocation_basis":
                continue
            if field not in _editable_numeric_fields_for_section(section):
                continue
            numeric_value = _number_from_edit(value)
            updates[field] = numeric_value
            next_values[field] = numeric_value

        if section == "material" and {"unit_cost", "quantity"} & updates.keys():
            quantity_per_item = _number(next_values.get("quantity"), 0)
            if "quantity" in updates:
                if quantity_per_item <= 0:
                    raise ValueError("Material norm per item must be greater than zero.")
                requirement_id = _material_requirement_id(line)
                if not requirement_id:
                    raise ValueError("Material requirement cannot be edited without a stable requirement id.")
                material_norm_overrides.append((
                    requirement_id,
                    quantity_per_item,
                    str(line.get("unit") or ""),
                    line_id,
                ))
            updates["cost"] = _material_total_cost(
                unit_cost=_number(next_values.get("unit_cost"), 0),
                quantity_per_item=quantity_per_item,
                object_quantity=current_object_quantity,
            )
        elif section == "labor" and {"hours", "rate"} & updates.keys():
            updates["cost"] = round(
                _number(next_values.get("hours"), 0)
                * _number(next_values.get("rate"), 0),
                2,
            )
        elif section == "overhead" and "monthly_cost" in updates:
            old_monthly = _number(line.get("monthly_cost"), 0)
            old_cost = _number(line.get("cost"), 0)
            ratio = old_cost / old_monthly if old_monthly else 0
            updates["cost"] = round(_number(next_values.get("monthly_cost"), 0) * ratio, 2)

        if len(updates) == 1:
            continue
        update_rfq_estimate_line(
            client,
            estimate_id=estimate_id,
            line_id=line_id,
            values=updates,
        )

    if required_material_edits:
        current_plan = _first_row(fetch_rfq_estimate_material_plan(client, estimate_id))
        material_norms = _material_norms_from_plan(current_plan.get("plan_payload") if isinstance(current_plan.get("plan_payload"), dict) else {})
        source_line_ids = {_material_requirement_id(item.to_dict()): str(item.to_dict().get("line_id") or "") for _, item in lines_df.iterrows() if _material_requirement_id(item.to_dict())}
        for requirement_id, value in required_material_edits.items():
            current = material_norms.get((object_id, requirement_id))
            if current is None: raise ValueError("Material requirement cannot be edited without a current physical unit.")
            unit, _ = current; total_required = _number_from_edit(value)
            if total_required <= 0: raise ValueError("Required material must be greater than zero.")
            material_norm_overrides.append((requirement_id, total_required / current_object_quantity, unit, source_line_ids.get(requirement_id, "")))

    for requirement_id, quantity_per_item, unit, source_line_id in material_norm_overrides:
        upsert_rfq_estimate_material_norm_override(
            client,
            estimate_id=estimate_id,
            object_id=object_id,
            material_requirement_id=requirement_id,
            company_id=str(object_row.get("company_id") or ""),
            quantity_per_item=quantity_per_item,
            unit=unit,
            source_line_id=source_line_id,
        )

    for selection_key, value in purchase_quantity_edits.items():
        purchase_quantity = _number_from_edit(value)
        if not selection_key or purchase_quantity <= 0: raise ValueError("Purchase quantity must be greater than zero.")
        upsert_rfq_estimate_material_purchase_override(client, estimate_id=estimate_id, selection_key=selection_key, company_id=str(object_row.get("company_id") or ""), purchase_quantity=purchase_quantity)

    material_input_changed = bool(material_norm_overrides) or bool(purchase_quantity_edits) or object_quantity is not None
    if material_input_changed:
        _invalidate_and_queue_material_plan(
            client,
            estimate_id=estimate_id,
            company_id=str(object_row.get("company_id") or ""),
            run_id=str(object_row.get("run_id") or run_id or ""),
            reason_code="material_norm_changed" if material_norm_overrides else "purchase_quantity_changed" if purchase_quantity_edits else "object_quantity_changed",
        )

    _recalculate_object_estimate_totals(
        client,
        estimate_id=estimate_id,
        object_id=object_id,
        approved=True if approve and not material_input_changed else None,
    )
    return not material_input_changed


def _editable_numeric_fields_for_section(section: str) -> set[str]:
    if section == "material":
        return {"unit_cost", "quantity"}
    if section == "labor":
        return {"hours", "rate"}
    if section == "overhead":
        return {"monthly_cost"}
    return set()


def _number_from_edit(value: Any) -> float:
    cleaned = (
        str(value or "")
        .replace("₪", "")
        .replace("%", "")
        .replace(",", "")
        .replace("\u202f", "")
        .strip()
    )
    return max(0, _number(cleaned, 0))


def _recalculate_object_estimate_totals(
    client: Any,
    *,
    estimate_id: str,
    object_id: str,
    approved: bool | None = None,
    object_row: dict[str, Any] | None = None,
    settings: dict[str, Any] | None = None,
    lines_df: Any = None,
    published_policy_lines: list[dict[str, Any]] | None = None,
    plan_snapshot: dict[str, Any] | None = None,
    cost_context: dict[str, Any] | None = None,
    include_receipt: bool = False,
) -> dict[str, Any] | None:
    if object_id in (plan_snapshot or {}).get("uncosted_items", ()):
        return None
    if object_row is None:
        objects_df = fetch_rfq_object_estimates(client, estimate_id)
        matching = objects_df[objects_df["object_id"] == object_id]
        if matching.empty:
            return
        object_row = matching.iloc[0].to_dict()
    if settings is None:
        settings = _first_row(fetch_company_overhead_settings(client, str(object_row.get("company_id"))))
    vat_percent = _number(settings.get("vat_percent"), 18)
    employer_load_percent = _number(settings.get("employer_load_percent"), 25)

    if lines_df is None:
        lines_df = fetch_rfq_estimate_lines_for_object(
            client, estimate_id=estimate_id, object_id=object_id,
        )
    if published_policy_lines is None:
        primary_material_total, coating_material_total = _material_policy_base_totals(lines_df)
        for _, item in lines_df.iterrows():
            row = item.to_dict()
            if row.get("section") != "material" or row.get("source") != "pricing_policy":
                continue
            raw_agent_json = row.get("raw_agent_json") or {}
            percent = _number(raw_agent_json.get("percent") if isinstance(raw_agent_json, dict) else None, 0)
            basis = raw_agent_json.get("basis") if isinstance(raw_agent_json, dict) else None
            base = coating_material_total if basis == "coatings" else primary_material_total
            amount = round(base * percent / 100, 2)
            update_rfq_estimate_line(
                client, estimate_id=estimate_id, line_id=str(row.get("line_id") or ""),
                values={"cost": amount, "updated_at": datetime.now(UTC).isoformat()},
            )
            lines_df.loc[lines_df["line_id"] == row.get("line_id"), "cost"] = amount
    material_total = sum(row["cost"] for row in published_policy_lines or ())
    labor_base_total = 0.0
    manufacturing_total = 0.0
    overhead_total = 0.0
    checked_material_plan = False
    for _, line in lines_df.iterrows():
        row = line.to_dict()
        section = str(row.get("section") or "")
        cost = _number(row.get("cost"), 0)
        if section == "material":
            if published_policy_lines is not None and row.get("source") == "pricing_policy":
                continue
            material_total += cost
            checked_material_plan |= row.get("source") == "parts_check"
        elif section == "labor":
            if row.get("source") == "manufacturing_engine":
                manufacturing_total += cost
            else:
                labor_base_total += cost
        elif section == "overhead":
            overhead_total += cost

    if plan_snapshot is None and object_row.get("run_id"):
        plan_snapshot = _first_row(fetch_rfq_estimate_material_plan(client, estimate_id)).get("plan_payload") or {}
    if plan_snapshot and plan_snapshot.get("parts_check_source"):
        obj = {**object_row, "object_id": object_id, "estimate_id": estimate_id}
        context = cost_context or _full_cost_context(client, obj, plan_snapshot, settings)
        summary, changed = _full_cost_summary(
            client, estimate_id=estimate_id, obj=obj, lines=lines_df,
            material_batch=material_total if checked_material_plan else material_total * (_number(obj.get("quantity"), 1) or 1),
            context=context,
        )
        fields = {key: summary[key] for key in ("self_cost_ex_vat", "vat_amount", "self_cost_total")}
        cost_changed = any(_number(object_row.get(key), -1) != value for key, value in fields.items())
        effective_approval = approved if approved is not None else False if cost_changed else None
        if changed or cost_changed or effective_approval is not None:
            written = update_rfq_object_estimate_totals(client, estimate_id=estimate_id, object_id=object_id,
                                               **fields, approved=effective_approval)
            version = (written or {}).get('updated_at') if isinstance(written, dict) else None
        else:
            version = object_row.get('updated_at')
        result = {**summary, 'object_updated_at': version,
                  **({'approved': effective_approval} if effective_approval is not None else {})}
        if include_receipt:
            receipt = _project_detail_receipt({**obj,'updated_at':version,
                'approved':effective_approval if effective_approval is not None else obj.get('approved')},lines_df,plan_snapshot,summary)
            receipt.update(updated_at=version,proposal_input_basis=summary.get('basis_sha256'),status=obj.get('status'))
            result['_object_detail_receipt'] = receipt
        return result
    if checked_material_plan:
        material_total /= _number(object_row.get("quantity"), 1) or 1
    employer_load = round(labor_base_total * employer_load_percent / 100, 2)
    self_cost_ex_vat = round(
        material_total + labor_base_total + employer_load + manufacturing_total + overhead_total,
        2,
    )
    vat_amount = round(self_cost_ex_vat * vat_percent / 100, 2)
    update_rfq_object_estimate_totals(
        client,
        estimate_id=estimate_id,
        object_id=object_id,
        self_cost_ex_vat=self_cost_ex_vat,
        vat_amount=vat_amount,
        self_cost_total=round(self_cost_ex_vat + vat_amount, 2),
        approved=approved,
    )


def _first_row(df: Any) -> dict[str, Any]:
    if df.empty:
        return {}
    return df.iloc[0].to_dict()


def _number(value: Any, default: float) -> float:
    try:
        if value is None or value == "":
            return default
        if isinstance(value, float) and value != value:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _format_number(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return f"{value:.1f}".rstrip("0").rstrip(".")
