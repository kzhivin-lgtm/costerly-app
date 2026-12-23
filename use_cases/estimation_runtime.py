from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
import json
from decimal import Decimal
import logging
from threading import Event, RLock
from typing import Mapping, NamedTuple

from use_cases.estimation_inventory_versions import INVENTORY_VERSIONS, PHYSICAL_BILL_VERSIONS, CURRENT
from use_cases.labor9 import DOCUMENT_VERSIONS, RECHECK_VERSIONS, REVIEW_VERSIONS, preview_enabled
from use_cases.estimation import start_estimation_for_run
from use_cases.rfq_processing import apply_file_review_edits, save_file_review_run_metadata
from agents.anthropic_adapter import DETECTION_PROMPT_VERSION
from db.repositories import (
    delete_stale_parts_check_material_lines,
    delete_rfq_estimate_material_purchase_overrides,
    fetch_estimation_object_input,
    fetch_latest_ocr_result,
    fetch_rfq_estimate_material_plan,
    fetch_rfq_estimate_material_norm_overrides,
    fetch_rfq_estimate_material_purchase_overrides,
    fetch_rfq_object_estimates,
    fetch_rfq_detected_objects,
    fetch_rfq_run,
    replace_rfq_estimate_lines_for_object,
    update_rfq_detected_object,
    update_rfq_object_estimate_approved,
    update_rfq_object_estimate_quantity,
    update_rfq_object_estimate_totals,
    upsert_rfq_estimate_lines,
    upsert_rfq_estimate_material_norm_overrides,
    upsert_rfq_estimate_material_plan,
    upsert_rfq_estimate_material_purchase_overrides,
)
from db.supabase_client import get_supabase_client
from observability.runtime import report_runtime_failure
from use_cases.estimation_handoff import persist_estimation_inputs
from use_cases.estimation_originals import describe_estimation_original
from use_cases.estimation_parts_check_runtime import VERSION, load_parts_check, run_parts_check_for_estimate
from use_cases.estimation_cb_material_demand import build_cb_material_facts, calculate_cb_materials
from use_cases.estimation_labor_v1 import build_sheet_layout
from use_cases.material_engine_adapter import (
    settle_material_purchases, object_purchase_key, replan_material_norm_snapshot, reprice_material_purchase_snapshot,
)
from use_cases.estimation_material_context import build_estimation_material_context
from use_cases.estimation_assumption_fallbacks import persist_material_assumption_fallbacks
from db.repositories import update_rfq_object_estimate_progress
from use_cases.estimation_progress import (
    begin_estimate_progress, finish_estimate_progress, report_estimation_stage, set_estimate_stage, set_object_progress,
)


_LOG = logging.getLogger(__name__)
_ESTIMATION_EXECUTOR = ThreadPoolExecutor(max_workers=1)
_MATERIAL_PLAN_LOCK = RLock()
_MATERIAL_PLAN_FUTURES: dict[str, Future] = {}


class _MaterialPlanRequest(NamedTuple):
    run_id: str
    company_id: str
    receipts: list[Future]
    purchase_only: bool
    norm_keys: frozenset[str]
    purchase_keys: frozenset[str] | None
    quantity_edits: dict[str, float]
    norm_edits: dict[tuple[str, str], dict]
    purchase_edits: dict[str, float]
    approve_objects: tuple[str, ...]
    front_choice_edits: dict[tuple[str, str], str]
    front_preview: dict | None = None
    sheet_edits: dict | None = None
    unit_price_edits: dict | None = None


_MATERIAL_PLAN_PENDING_REQUESTS: dict[str, _MaterialPlanRequest] = {}
_MATERIAL_PLAN_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="material-plan")


def _material_norm_overrides_by_requirement(rows: object) -> dict[tuple[str, str], dict[str, object]]:
    if rows is None or getattr(rows, "empty", True):
        return {}
    return {
        (str(row.get("object_id") or ""), str(row.get("material_requirement_id") or "")): dict(row)
        for _, row in rows.iterrows()
        if str(row.get("object_id") or "") and str(row.get("material_requirement_id") or "")
    }


def _material_purchase_overrides_by_selection_key(rows: object) -> dict[str, dict[str, object]]:
    if rows is None or getattr(rows, "empty", True):
        return {}
    return {str(row.get("selection_key") or ""): dict(row) for _, row in rows.iterrows() if str(row.get("selection_key") or "")}


def _publish_material_demand_lines(client, *, estimate_id, facts_by_object, replace_object_lines=True):
    for object_id, facts in facts_by_object.items():
        lines = []
        for index, demand in enumerate(facts["materials"], 1):
            quantity = demand.get("quantity")
            lines.append({
                "estimate_id": estimate_id, "object_id": object_id, "company_id": facts["company_id"],
                "line_id": f"{object_id}_material_{index:04d}", "section": "material",
                "group_name": "Supplier services" if demand.get("item_kind") == "operation_service" else "Materials",
                "item_name": demand["source_name"], "catalog_match_query": demand.get("family") or demand.get("operation_code"),
                "unit": demand.get("unit"), "quantity": None if quantity is None else quantity / facts["quantity"],
                "cost": None, "unit_cost": None, "source": "parts_check", "sort_order": index * 10,
                "needs_price": True, "needs_review": False, "quantity_basis": "per_finished_item",
                "raw_agent_json": {"facts": demand},
            })
        if replace_object_lines:
            replace_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=object_id, lines=lines)
        else:
            upsert_rfq_estimate_lines(client, lines=lines)
            delete_stale_parts_check_material_lines(
                client, estimate_id=estimate_id, object_id=object_id,
                last_sort_order=lines[-1]["sort_order"] if lines else 0,
            )


def _calculate_material_plan(*, client, estimate_id, company_id, parts_report, input_rows, review_order,
                             front_panel_choices=None, norm_edits=None, purchase_edits=None, on_stage=None):
    catalog_context = build_estimation_material_context(client, company_id, parts_report=parts_report)
    norms = _material_norm_overrides_by_requirement(fetch_rfq_estimate_material_norm_overrides(client, estimate_id))
    purchases = _material_purchase_overrides_by_selection_key(fetch_rfq_estimate_material_purchase_overrides(client, estimate_id))
    norms.update(norm_edits or {})
    purchases.update({key: {"purchase_quantity": value} for key, value in (purchase_edits or {}).items()})
    report_estimation_stage(on_stage, "material_context_ready")
    is92 = parts_report.get("estimation_version") in DOCUMENT_VERSIONS
    if is92:
        review_order = review_order or list(parts_report["objects"])
    calculation = calculate_cb_materials(
        **({"size_all_sheets":True} if is92 else {}),
        parts_report=parts_report, input_rows=input_rows, catalog_context=catalog_context,
        material_norm_overrides=norms, material_purchase_overrides=purchases, material_review_order=review_order,
        front_panel_choices=front_panel_choices,
    )
    calculation["material_plan"]["object_quantities"] = {
        oid: float(facts["quantity"]) for oid, facts in calculation["facts_by_object"].items()
    }
    if is92:
        plan = calculation["material_plan"]
        plan["calculation_version"] = parts_report["estimation_version"]
        if catalog_context.get("catalog_revision"):
            plan["catalog_revision"] = catalog_context["catalog_revision"]
        if plan["calculation_version"] in REVIEW_VERSIONS:
            plan["incomplete_items"] = [oid for oid,obj in parts_report["objects"].items()
                                        if not obj.get("composition_check",{}).get("complete",True)]
            if plan["calculation_version"] in INVENTORY_VERSIONS:
                plan["review_pending"] = [oid for oid,item in plan["parts_check"].items() if item["issues"]]
                plan["incomplete_items"] = [oid for oid,obj in parts_report["objects"].items()
                    if not obj["parts"] and obj["inventory_issues"] or any(
                        link["status"]=="pending" for link in obj["element_links"].values())]
            else:
                plan["review_pending"] = [oid for oid,obj in parts_report["objects"].items()
                                          if obj.get("labor93_review",{}).get("pending",True)]
        priced = {a["object_id"] for a in plan["object_material_costs"] if a["cost_ex_vat"] is not None}
        plan["uncosted_items"] = sorted(set(calculation["facts_by_object"]) - priced)
        if plan["uncosted_items"] or plan.get("review_pending") or plan.get("incomplete_items"):
            plan["status"] = "needs_review"
    report_estimation_stage(on_stage, "material_plan_ready")
    return calculation


def _build_and_persist_material_plan(*, client, estimate_id, company_id, parts_report, input_rows,
                                     rebuild=False, review_order=(), calculation=None, protected_approval_objects=None,
                                     on_stage=None):
    """Price the checked document through the shared estimate-wide engine."""
    if calculation is None:
        calculation = _calculate_material_plan(
            client=client, estimate_id=estimate_id, company_id=company_id, parts_report=parts_report,
            input_rows=input_rows, review_order=review_order,
        )
    snapshot = calculation["material_plan"]
    facts_by_object = calculation["facts_by_object"]
    _publish_material_demand_lines(
        client, estimate_id=estimate_id, facts_by_object=facts_by_object, replace_object_lines=not rebuild,
    )
    report_estimation_stage(on_stage, "demand_published")

    from use_cases.estimation import apply_material_plan_allocations

    try:
        snapshot["assumption_job_sync"] = {
            "status": "synced",
            "count": persist_material_assumption_fallbacks(
                client=client, estimate_id=estimate_id, company_id=company_id,
                facts_by_object=facts_by_object, plan_snapshot=snapshot,
            ),
        }
    except Exception as exc:
        snapshot["assumption_job_sync"] = {"status": "failed", "error": type(exc).__name__}
        _LOG.warning("Assumption follow-up failed for estimate %s", estimate_id, exc_info=True)
    report_estimation_stage(on_stage, "assumptions_checked")

    check_document = snapshot.get("calculation_version") in DOCUMENT_VERSIONS and (
        not rebuild or snapshot["calculation_version"] in RECHECK_VERSIONS)
    if check_document and rebuild:
        parts_report = dict(parts_report, sheet_layout=build_sheet_layout(parts_report,snapshot))
    summaries = {}
    apply_material_plan_allocations(client, estimate_id=estimate_id, plan_snapshot=snapshot,
                                    **({"saved_summaries":summaries} if check_document else {}),
                                    **({"protected_approval_objects": protected_approval_objects}
                                       if protected_approval_objects is not None else {}))
    if check_document:
        if snapshot["calculation_version"] in INVENTORY_VERSIONS:
            from use_cases.estimation_settlement import reconcile
        else:
            from use_cases.labor9.labor91.document import reconcile
        if summaries.keys() != facts_by_object.keys() - set(snapshot["uncosted_items"]):
            raise ValueError("Calculation did not save every priced item summary")
        audit = reconcile(parts_report, dict(plan=snapshot,facts=facts_by_object,summaries=summaries))
        snapshot["labor92_check"] = dict(complete=audit["complete"],partial=audit["partial"],
            issues=audit["issues"], inherited_finishes=audit["inherited_finishes"],
            unpriced=sum(len(v.get("unpriced_requirements",())) for v in snapshot["parts_check"].values()))
        if audit["partial"] or snapshot.get("review_pending"):
            snapshot["status"] = "needs_review"
    report_estimation_stage(on_stage, "allocations_published")
    upsert_rfq_estimate_material_plan(
        client, estimate_id=estimate_id, company_id=company_id, plan_payload=snapshot,
        plan_status=snapshot["status"], input_fingerprint=snapshot["input_fingerprint"],
    )
    report_estimation_stage(on_stage, "plan_published")
    return snapshot


def _mark_material_plan_failed(client, *, estimate_id, company_id, reason, preserve_snapshot=False):
    try:
        previous = {}
        if preserve_snapshot:
            rows = fetch_rfq_estimate_material_plan(client, estimate_id)
            if not rows.empty:
                previous = rows.iloc[0].get("plan_payload") or {}
        upsert_rfq_estimate_material_plan(
            client, estimate_id=estimate_id, company_id=company_id,
            plan_payload={**previous, "status": "failed", "reason_codes": [reason], "input_fingerprint": None},
            plan_status="failed",
        )
    except Exception:
        _LOG.exception("Could not publish the material plan failure for estimate %s", estimate_id)


def _mark_edited_calculation(snapshot):
    # A partial edit receipt cannot certify an entire changed estimate.
    if snapshot.get("calculation_version") in RECHECK_VERSIONS and snapshot.get("labor92_check"):
        snapshot["labor92_check"] = dict(snapshot["labor92_check"],scope="original_calculation")


def _recalculate_material_plan_job(*, estimate_id: str, run_id: str, company_id: str,
                                   purchase_only: bool = False, norm_keys: frozenset[str] = frozenset(),
                                   purchase_keys: frozenset[str] | None = None,
                                   quantity_edits: Mapping[str, float] | None = None,
                                   norm_edits: Mapping[tuple[str, str], dict] | None = None,
                                   purchase_edits: Mapping[str, float] | None = None,
                                   approve_objects: tuple[str, ...] = (), front_choice_edits=None, front_preview=None, sheet_edits=None, unit_price_edits=None) -> dict[str, object]:
    client = get_supabase_client()
    if front_choice_edits or sheet_edits:
        snapshot = _recalculate_front_panel_materials(
            client, estimate_id=estimate_id, run_id=run_id, company_id=company_id,
            choices=front_choice_edits or {}, quantity_edits=quantity_edits or {},
            norm_edits=norm_edits or {}, purchase_edits=purchase_edits or {},
            front_preview=front_preview, sheet_edits=sheet_edits,
        )
        if not unit_price_edits:
            return snapshot
        priced = _recalculate_edited_material_lines(client, estimate_id, run_id, company_id, frozenset(), frozenset(), {}, {}, {}, unit_price_edits=unit_price_edits)
        return {**priced,'_object_detail_receipts':{**snapshot.get('_object_detail_receipts',{}),**priced.get('_object_detail_receipts',{})}}
    if purchase_keys is not None:
        return _recalculate_edited_material_lines(
            client, estimate_id, run_id, company_id, norm_keys, purchase_keys, quantity_edits or {},
            norm_edits or {}, purchase_edits or {}, approve_objects=approve_objects, unit_price_edits=unit_price_edits,
        )
    if purchase_only:
        rows = fetch_rfq_estimate_material_plan(client, estimate_id)
        saved = rows.iloc[0].get("plan_payload") if not rows.empty else None
        if saved and saved.get("status") in {"planned", "needs_review"}:
            overrides = _material_purchase_overrides_by_selection_key(
                fetch_rfq_estimate_material_purchase_overrides(client, estimate_id),
            )
            snapshot, changed = reprice_material_purchase_snapshot(saved, overrides)
            if changed:
                from use_cases.estimation import apply_material_plan_allocations

                apply_material_plan_allocations(client, estimate_id=estimate_id, plan_snapshot=snapshot,
                                                changed_requirements=changed)
                _mark_edited_calculation(snapshot)
                snapshot["input_fingerprint"] = None
                upsert_rfq_estimate_material_plan(client, estimate_id=estimate_id, company_id=company_id,
                                                 plan_payload=snapshot, plan_status=snapshot["status"])
            return snapshot
    try:
        return _recalculate_from_parts_check(client, estimate_id=estimate_id, run_id=run_id, company_id=company_id)
    except Exception:
        _mark_material_plan_failed(client, estimate_id=estimate_id, company_id=company_id,
                                   reason="material_plan_technical_failure", preserve_snapshot=True)
        raise


def _recalculate_edited_material_lines(
    client, estimate_id, run_id, company_id, norm_keys, purchase_keys, quantity_edits, norm_edits, purchase_edits,
    *, approve_objects=(), unit_price_edits=None,
):
    from use_cases.estimation import apply_material_plan_allocations
    price_only = bool(unit_price_edits) and not (norm_keys or purchase_keys or quantity_edits or norm_edits or purchase_edits or approve_objects)
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="material-plan-read") as executor:
        plan_future = executor.submit(fetch_rfq_estimate_material_plan, client, estimate_id)
        objects_future = executor.submit(fetch_rfq_object_estimates, client, estimate_id)
        purchases_future = None if price_only else executor.submit(fetch_rfq_estimate_material_purchase_overrides, client, estimate_id)
        plans = plan_future.result()
        objects = objects_future.result()
        purchases = _material_purchase_overrides_by_selection_key(purchases_future.result()) if purchases_future else {}
    saved = plans.iloc[0].get("plan_payload") if not plans.empty else None
    if not saved or saved.get("status") not in {"planned", "needs_review"}:
        raise ValueError("The saved material plan is not available yet. Try again when it is ready.")

    object_contexts = {str(row["object_id"]): row for row in objects.to_dict("records")}
    quantities = {oid: (saved.get("object_quantities") or {}).get(oid, row["quantity"])
                  for oid, row in object_contexts.items()}
    prior_quantities = saved.get("object_quantities") or quantities
    ratios = {oid: Decimal(str(value)) / Decimal(str(prior_quantities[oid]))
              for oid, value in quantity_edits.items() if value != prior_quantities[oid]}
    quantities.update(quantity_edits)
    fractional_changes = {
        oid: quantities[oid] for oid in ratios
        if Decimal(str(quantities[oid])) % 1 or Decimal(str(prior_quantities[oid])) % 1
    }
    quantity_facts = {}
    if saved.get("calculation_version") in INVENTORY_VERSIONS:
        if saved["calculation_version"] in PHYSICAL_BILL_VERSIONS:
            from use_cases.labor13.demand import whole_order
        else:
            from use_cases.labor12.demand import whole_order
        quantity_facts = {oid:whole_order(saved["parts_check"][oid],quantities[oid],ratios[oid])
                          for oid in ratios.keys()-fractional_changes.keys()}
    if fractional_changes:
        report, input_rows = _saved_material_inputs(
            client, estimate_id, run_id, company_id, quantities, object_ids=fractional_changes.keys(),
        )
        quantity_facts.update(build_cb_material_facts(
            parts_report=report, input_rows=input_rows,
            catalog_context=build_estimation_material_context(client, company_id, parts_report=report),
            object_ids=fractional_changes.keys(),
            **({"front_panel_choices":saved.get("front_panel_choices")} if report.get("estimation_version") in INVENTORY_VERSIONS else {}),
        ))
    changed_stock = set(norm_keys)
    for line in saved["lines"]:
        if any(row["object_id"] in ratios for row in line["allocations"]):
            changed_stock.add(line["selection_key"])
    review_order = list(dict.fromkeys([*(saved.get('material_review_order') or ()), *sorted(object_contexts)]))
    edited_objects = set(ratios) | {oid for oid, _ in norm_edits}
    edited_objects.update(oid for oid in object_contexts if any(
        key.startswith(f'object:{oid}:') for key in purchase_edits))
    edited_objects.update(row['object_id'] for line in saved['lines'] if line['selection_key'] in purchase_edits
                          for row in line['allocations'])
    affected_owners = set(norm_edits) | {
        (row['object_id'], row['material_requirement_id'])
        for line in saved['lines'] for row in line['allocations'] if row['object_id'] in ratios
    }
    clear_purchase_keys = {
        (object_purchase_key(row['object_id'], line['selection_key'])
         if saved.get('material_review_order') is not None else line['selection_key'])
        for line in saved['lines'] for row in line['allocations']
        if (row['object_id'], row['material_requirement_id']) in affected_owners
    } - purchase_keys
    for key in clear_purchase_keys:
        purchases.pop(key, None)
    purchases.update({key: {"purchase_quantity": value} for key, value in purchase_edits.items()})
    snapshot, changed = saved, set()
    if changed_stock:
        owners = {(row["object_id"], row["material_requirement_id"])
                  for line in saved["lines"] if line["selection_key"] in changed_stock
                  for row in line["allocations"]
                  if line["selection_key"] in norm_keys or row["object_id"] in ratios}
        norms = _material_norm_overrides_by_requirement(fetch_rfq_estimate_material_norm_overrides(client, estimate_id))
        norms.update(norm_edits)
        norms = {owner: value for owner, value in norms.items() if owner in owners}
        outcome = replan_material_norm_snapshot(
            saved, norms, quantities, purchases, changed_keys=changed_stock, quantity_ratios=ratios,
            quantity_facts=quantity_facts,
        )
        if outcome is None:
            raise ValueError("The edited quantity cannot be priced with the saved purchase unit.")
        snapshot, changed = outcome
    review_keys = changed_stock | {line['selection_key'] for line in saved['lines'] if any(
        object_purchase_key(row['object_id'], line['selection_key']) in purchase_edits
        or line['selection_key'] in purchase_edits for row in line['allocations'])}
    # A new required amount returns only that scope to automatic purchasing.
    # Keep explicit quantities on unrelated scopes, including shared stock.
    preference_sources = {}
    if norm_edits and saved.get('sheet_purchase_quantities'):
        from copy import deepcopy
        from db.repositories import fetch_rfq_estimate_lines_for_object
        from use_cases.estimation_sheet_materials import material_purchase_controls
        preferences = deepcopy(saved['sheet_purchase_quantities'])
        for oid in {oid for oid, _ in norm_edits}:
            if not preferences.get(oid):
                continue
            source = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=oid).to_dict('records')
            preference_sources[oid] = source
            for group in material_purchase_controls(saved, source, oid):
                if any((oid, req) in norm_edits for req in group['requirement_ids']):
                    preferences[oid].pop(group['id'], None)
        snapshot = {**snapshot, 'sheet_purchase_quantities':preferences}
    if not price_only:
        snapshot = settle_material_purchases(snapshot, object_order=review_order, overrides=purchases,
            changed_keys=review_keys)
    if preference_sources:
        from use_cases.estimation_sheet_materials import rebase_sheet_purchase_preferences
        snapshot = rebase_sheet_purchase_preferences(snapshot, object_ids=set(preference_sources),
            changed_keys=changed_stock, source_lines=preference_sources)
        purchase_edits = {**purchase_edits, **{
            key: value['purchase_quantity'] for key, value in (snapshot.get('review_purchase_overrides') or {}).items()
            if key in clear_purchase_keys}}
    from use_cases.material_engine_adapter import reprice_material_unit_prices
    snapshot, price_owners = reprice_material_unit_prices(snapshot, unit_price_edits, overrides=saved.get('material_unit_price_overrides'))
    source_lines = None
    coating_prices = {key.removeprefix('__coating_material__:') for key in unit_price_edits or {}
                      if key.startswith('__coating_material__:')}
    if coating_prices:
        from db.repositories import fetch_rfq_estimate_lines
        source_lines = fetch_rfq_estimate_lines(client, estimate_id)
        from use_cases.estimation import _FULL_COST_SOURCE
        for row in source_lines.to_dict('records'):
            if row.get('source') != _FULL_COST_SOURCE or str(row.get('object_id')) not in object_contexts:
                continue
            for batch in ((row.get('raw_agent_json') or {}).get('part_coating') or {}).get('batches', ()):
                if batch['finish'] in coating_prices and batch['route'] not in {'not_in_house','subcontractor'}:
                    price_owners.add((str(row['object_id']), '__coating_material__:' + batch['finish']))
    edited_objects.update(oid for oid, _ in price_owners)
    previous_cost = {(row['object_id'], row['material_requirement_id']): row['cost_ex_vat']
                     for row in saved['object_material_costs']}
    changed = {(row['object_id'], row['material_requirement_id']) for row in snapshot['object_material_costs']
               if row['cost_ex_vat'] != previous_cost.get((row['object_id'], row['material_requirement_id']))}
    # A changed norm must be published even if the rounded purchase cost is
    # unchanged (for example, both areas still fit into the same two sheets).
    changed.update(norm_edits)
    changed.update(price_owners)
    changed.update((row["object_id"], row["material_requirement_id"])
                   for line in snapshot["lines"] for row in line["allocations"]
                   if line["selection_key"] in purchase_keys
                   or object_purchase_key(row["object_id"], line["selection_key"]) in purchase_edits)
    if not changed_stock and not changed and not ratios and not purchase_edits and not approve_objects and not unit_price_edits:
        return snapshot
    checked_objects = snapshot.get("parts_check") or {}
    if ratios and checked_objects:
        exact_quantities = {
            (oid, material["requirement_id"]): material["quantity"]
            for oid, facts in quantity_facts.items() for material in facts["materials"]
            if material.get("quantity") is not None
        }
        snapshot = {**snapshot, "parts_check": {
            oid: {**item, **{key:quantity_facts[oid][key] for key in ("net_demand","materials")}}
            if oid in ratios and "net_demand" in item else {**item, "materials": [
                {**material, "quantity": exact_quantities.get(
                    (oid, material["requirement_id"]),
                    float(Decimal(str(material["quantity"])) * ratios[oid]),
                )} if material.get("quantity") is not None else material
                for material in item.get("materials", ())
            ]} if oid in ratios else item
            for oid, item in checked_objects.items()
        }}
    snapshot = {**snapshot, "input_fingerprint": None, "object_quantities": {
        oid: float(quantity) for oid, quantity in quantities.items()
    }}
    if norm_edits:
        upsert_rfq_estimate_material_norm_overrides(client, rows=list(norm_edits.values()))
    if clear_purchase_keys:
        delete_rfq_estimate_material_purchase_overrides(
            client, estimate_id=estimate_id, company_id=company_id, selection_keys=clear_purchase_keys,
        )
    if purchase_edits:
        upsert_rfq_estimate_material_purchase_overrides(
            client, estimate_id=estimate_id, company_id=company_id, quantities=dict(purchase_edits),
        )
    for oid in ratios:
        update_rfq_object_estimate_quantity(
            client, estimate_id=estimate_id, object_id=oid, quantity=quantities[oid],
        )
        update_rfq_detected_object(client, run_id=run_id, object_id=oid, values={"quantity": quantities[oid]})
        object_contexts[oid]["quantity"] = quantities[oid]
    receipts = apply_material_plan_allocations(
        client, estimate_id=estimate_id, plan_snapshot=snapshot, changed_requirements=changed,
        changed_quantity_objects=set(ratios),
        object_contexts=object_contexts,
        protected_approval_objects=set(object_contexts) - edited_objects,
        preserve_labor=not bool(ratios),
        **({'pricing_only':True} if price_only else {}),
        **({'source_lines':source_lines} if source_lines is not None else {}),
    )
    _mark_edited_calculation(snapshot)
    publication = upsert_rfq_estimate_material_plan(
        client, estimate_id=estimate_id, company_id=company_id,
        plan_payload=snapshot, plan_status=snapshot["status"],
    )
    for oid in approve_objects:
        update_rfq_object_estimate_approved(client, estimate_id=estimate_id, object_id=oid, approved=True)
    return {**snapshot, **({'_object_detail_receipts':receipts} if receipts else {}),
            **({'_material_plan_updated_at':publication['updated_at']} if publication and publication.get('updated_at') else {})}


def _saved_material_inputs(client, estimate_id, run_id, company_id, quantities, *, object_ids=None):
    saved = load_parts_check(client=client, company_id=company_id, run_id=run_id, estimate_id=estimate_id)
    if saved["status"] != "ready" or not saved.get("input_ids"):
        raise RuntimeError("The estimate has no published Parts Check with immutable input references")
    report = json.loads(saved["payload"])
    input_rows = []
    for input_id in saved["input_ids"]:
        row = fetch_estimation_object_input(client, input_id=input_id)
        if not row or row.get("company_id") != company_id or row.get("run_id") != run_id:
            raise ValueError("Parts Check input does not belong to this estimate")
        payload = row["input_payload"]
        obj = payload["object"]
        if object_ids is not None and obj["object_id"] not in object_ids:
            continue
        quantity = quantities[obj["object_id"]]
        input_rows.append({**row, "input_payload": {**payload, "object": {**obj, "quantity": float(quantity)}}})
    return report, input_rows


def _recalculate_from_parts_check(client, *, estimate_id, run_id, company_id):
    objects = fetch_rfq_object_estimates(client, estimate_id)
    quantities = {str(row["object_id"]): row["quantity"] for _, row in objects.iterrows()}
    report, input_rows = _saved_material_inputs(client, estimate_id, run_id, company_id, quantities)
    plans = fetch_rfq_estimate_material_plan(client, estimate_id)
    previous = plans.iloc[0].get("plan_payload", {}) if not plans.empty else {}
    calculation = _calculate_material_plan(
        client=client, estimate_id=estimate_id, company_id=company_id, parts_report=report, input_rows=input_rows,
        review_order=previous.get("material_review_order", ()),
        front_panel_choices=previous.get("front_panel_choices", {}),
    )
    if previous.get("sheet_processing_choices"):
        calculation["material_plan"]["sheet_processing_choices"] = {
            oid: route for oid, route in previous["sheet_processing_choices"].items() if oid in quantities}
    return _build_and_persist_material_plan(
        client=client, estimate_id=estimate_id, company_id=company_id, parts_report=report, input_rows=input_rows,
        rebuild=True, calculation=calculation,
        review_order=tuple(str(row["object_id"]) for _, row in
                           (objects.sort_values("updated_at") if "updated_at" in objects else objects).iterrows()
                           if row.get("approved")),
    )


def _recalculate_front_panel_materials(client, *, estimate_id, run_id, company_id, choices,
                                      quantity_edits, norm_edits, purchase_edits, preview=False, front_preview=None, sheet_edits=None):
    """Price an explicit front choice before publishing a new saved snapshot."""
    plans = fetch_rfq_estimate_material_plan(client, estimate_id)
    if plans.empty:
        raise ValueError("The saved material plan is not available yet.")
    from copy import deepcopy
    from use_cases.estimation_front_panels import front_panel_controls, front_plan_revision, FRONT_MATERIALS, front_material_base
    from use_cases.estimation_front_material_patch import patch_front_material_plan, front_group_material
    from use_cases.estimation_material_context import build_front_material_context
    from db.repositories import fetch_rfq_estimate_lines_for_object
    from use_cases.estimation import apply_material_plan_allocations

    previous = plans.iloc[0]["plan_payload"]
    route_edits = {owner: edit["route"] for (owner, key), edit in (sheet_edits or {}).items() if key == "__processing_route__"}
    sheet_edits = {key: value for key, value in (sheet_edits or {}).items() if key[1] != "__processing_route__"}
    revision = front_plan_revision(previous)
    reusable = isinstance(front_preview, dict) and front_preview.get('_front_preview_base') == revision
    snapshot = deepcopy(front_preview) if reusable else deepcopy(previous) if sheet_edits or route_edits else previous
    objects = fetch_rfq_object_estimates(client, estimate_id)
    quantities = {str(row["object_id"]): quantity_edits.get(str(row["object_id"]),
                  (previous.get("object_quantities") or {}).get(str(row["object_id"]), row["quantity"]))
                  for _, row in objects.iterrows()}
    if route_edits:
        from use_cases.sheet_processing_route import validate_route
        if not route_edits.keys() <= quantities.keys():
            raise ValueError("This object is no longer available")
        snapshot["sheet_processing_choices"] = {**previous.get("sheet_processing_choices", {}),
                                                **{oid: validate_route(route) for oid, route in route_edits.items()}}
    contexts = {}
    publications = snapshot.pop('_front_preview_publications', []) if reusable else []
    affected = {tuple(owner) for owner in snapshot.pop('_front_preview_owners', [])} if reusable else set()
    edited_objects = {oid for oid, _ in choices} | {oid for oid, _ in (sheet_edits or {})} | set(route_edits)
    technology_changed = False
    editor_catalog = None
    for oid in ({oid for oid, _ in choices} | {oid for oid, _ in (sheet_edits or {})}):
        lines = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=oid).to_dict("records")
        from use_cases.estimation_sheet_materials import sheet_panel_controls, group_material, choice_parts, validate_choice
        groups = sheet_panel_controls(snapshot, lines, oid) if sheet_edits else front_panel_controls(snapshot, lines, oid)
        grouped = {group["id"]: group for group in groups}
        selected = {group: choice for (owner, group), choice in choices.items() if owner == oid}
        selected.update({group: edit['choice'] for (owner, group), edit in (sheet_edits or {}).items()
                         if owner == oid and 'choice' in edit})
        if sheet_edits:
            def identity(group, choice):
                base, thickness = choice_parts(choice)
                return base, float(thickness if thickness is not None else group['thickness_mm'])
            persisted = {group['id']: group for group in sheet_panel_controls(previous, lines, oid)}
            technology_changed |= any(identity(persisted[key], value) != identity(persisted[key],
                persisted[key].get('choice') or persisted[key]['source_choice']) for key, value in selected.items())
            selected = {key: value for key, value in selected.items() if identity(grouped[key], value) !=
                identity(grouped[key], grouped[key].get('choice') or grouped[key]['source_choice'])}
        for group_id, choice in selected.items():
            group = grouped[group_id]
            if choice == group.get("choice"):
                continue
            effective = group.get('source_choice') if choice == 'source' else choice
            if not sheet_edits and front_material_base(effective) == front_material_base(group.get('choice') or group.get('source_choice')):
                continue
            base = choice_parts(choice)[0] if sheet_edits else choice
            family = group["family"] if base in {"source", group.get("source_choice")} else FRONT_MATERIALS[base][1]
            if not group.get("part_sources"):
                group["part_sources"] = [source for line in lines
                    for source in (line.get("raw_agent_json") or {}).get("facts", {}).get("part_sources", ())
                    if source["part_id"] in group["part_ids"]]
            material, _ = (group_material if sheet_edits else front_group_material)(group, choice, object_quantity=quantities[oid])
            if sheet_edits:
                family = material["family"]
            defaults_only = "thickness_mm" not in material["specification"] and "thickness" not in material["specification"]
            if sheet_edits:
                from use_cases.sheet_editor_catalog import load_sheet_editor_catalog, family_context
                if editor_catalog is None:
                    editor_catalog = load_sheet_editor_catalog(client, company_id, fresh=not reusable)
                if editor_catalog:
                    contexts[family] = family_context(editor_catalog, family)
            if family not in contexts or (contexts[family].get("front_defaults_only") and not defaults_only):
                contexts[family] = build_front_material_context(client, company_id, family, defaults_only=defaults_only)
            if sheet_edits:
                validate_choice(group, choice, contexts, rules=editor_catalog["rules"] if editor_catalog else None)
        snapshot, changed_materials, owners = patch_front_material_plan(
            snapshot, object_id=oid, source_lines=lines, choices=selected, contexts=contexts,
            edge_context=lambda: build_front_material_context(client, company_id, "edge_banding"),
            norm_group_ids={group for (owner, group), edit in (sheet_edits or {}).items()
                            if owner == oid and edit.get('isolate_norm')},
            **({"sheet_groups": groups} if sheet_edits else {}),
        )
        affected.update(owners)
        existing = {row.get("raw_agent_json", {}).get("facts", {}).get("requirement_id"): row
                    for row in lines if isinstance(row.get("raw_agent_json"), dict)}
        order = max((row.get("sort_order") or 0 for row in lines if row.get("section") == "material"), default=0)
        for index, (requirement, material) in enumerate(changed_materials.items(), 1):
            old = existing.get(requirement, {})
            publications.append({
                "estimate_id": estimate_id, "object_id": oid, "company_id": company_id,
                "line_id": old.get("line_id") or f"{oid}__front_{requirement}",
                "section": "material", "group_name": "Materials", "item_name": material["source_name"],
                "catalog_match_query": material["family"], "unit": "project allocation", "quantity": None,
                "unit_cost": None, "cost": old.get("cost"), "source": "parts_check",
                "sort_order": old.get("sort_order") or order + index * 10,
                "needs_price": False, "needs_review": False, "quantity_basis": "per_finished_item",
                "raw_agent_json": {**old.get("raw_agent_json", {}), "facts": material},
            })
    extra_edits = {(owner, req): edit['additional_material'] for (owner, req), edit in (sheet_edits or {}).items()
                   if 'additional_material' in edit}
    if extra_edits:
        from use_cases.estimation_additions import patch_additions
        from use_cases.sheet_editor_catalog import load_sheet_editor_catalog
        if editor_catalog is None: editor_catalog = load_sheet_editor_catalog(client, company_id, fresh=not reusable)
        for oid in {owner for owner, req in extra_edits}:
            snapshot, owners = patch_additions(snapshot, {req: value for (owner, req), value in extra_edits.items() if owner == oid},
                object_id=oid, object_quantity=quantities[oid], catalog=editor_catalog)
            affected.update(owners)
            for req in (req for owner, req in extra_edits if owner == oid):
                material = snapshot['additional_materials'][oid][req]['material']
                publications.append({'estimate_id':estimate_id,'object_id':oid,'company_id':company_id,
                    'line_id':oid+'__'+req,'section':'material','group_name':'Materials','item_name':material['source_name'],
                    'source':'additional_material','cost':0,'sort_order':80000,'needs_price':False,'needs_review':False,
                    'raw_agent_json':{'facts':material}})
    if sheet_edits:
        from use_cases.estimation_sheet_materials import material_purchase_controls
        for oid in edited_objects:
            local_lines = fetch_rfq_estimate_lines_for_object(client, estimate_id=estimate_id, object_id=oid).to_dict('records')
            groups = material_purchase_controls(snapshot, local_lines, oid)
            by_id = {group['id']: group for group in groups}
            for (owner, group_id), edit in sheet_edits.items():
                if owner != oid:
                    continue
                group = by_id[group_id]
                if 'excluded' in edit:
                    settings = snapshot.setdefault('material_row_exclusions' if group.get('row_only') else 'sheet_purchase_exclusions', {}).setdefault(oid, {})
                    if edit['excluded'] and group_id not in settings:
                        import pandas as pd
                        from use_cases.estimation import _object_detail_material_rows
                        displayed = next((row for row in _object_detail_material_rows(snapshot,pd.DataFrame(local_lines),oid)
                            if (row.get('sheet_scope') or row.get('purchase_scope') or {}).get('id') == group_id), {})
                        settings[group_id] = {'part_ids': group['part_ids'],
                            'requirement_ids': group['requirement_ids'],
                            'display_purchase_quantity': displayed.get('purchase_quantity_value', 0),
                            'display_total': displayed.get('total', 0)}
                    elif not edit['excluded']:
                        settings.pop(group_id, None)
                if 'purchase_quantity' in edit:
                    snapshot.setdefault('sheet_purchase_quantities', {}).setdefault(oid, {})[group_id] = edit['purchase_quantity']
                for requirement in group['requirement_ids'] or ['__purchase_row__:'+group_id]:
                    affected.add((oid, requirement))
            # Keep scope identity while its selected catalog basket changes.
            for group in groups:
                if group.get('row_only'):
                    continue
                ids = {oid + ':' + part for part in group['part_ids']}
                stock = next((line for line in snapshot['lines'] if any(
                    a['object_id'] == oid and (a.get('demand_id') in ids or
                    a['material_requirement_id'] in group['requirement_ids']) for a in line['allocations'])), None)
                if stock:
                    group['selection_key'] = stock['selection_key']
            snapshot.setdefault('sheet_panel_groups', {})[oid] = [g for g in groups if not g.get('purchase_only')]
        sheet_stock = {line['selection_key'] for line in snapshot['lines'] if any(
            (a['object_id'], a['material_requirement_id']) in affected for a in line['allocations'])}
        snapshot = settle_material_purchases(snapshot, changed_keys=sheet_stock)
        for line in snapshot['lines']:
            if line['selection_key'] in sheet_stock and line.get('object_purchases'):
                line['purchase_quantity'] = sum(p['quantity'] for p in line['object_purchases'].values())
                line['total_cost'] = sum(p['total'] for p in line['object_purchases'].values())
        snapshot['_sheet_technology_changed'] = technology_changed or bool(snapshot.get('_sheet_technology_changed'))
    publications = list({row['line_id']: row for row in publications}.values())
    # Numeric edits in the same explicit Save keep their existing incremental
    # path. They do not trigger a Parts or catalog rebuild either.
    ratios = {oid: Decimal(str(value)) / Decimal(str(previous.get("object_quantities", {}).get(oid, value)))
              for oid, value in quantity_edits.items()}
    numeric_keys = {line["selection_key"] for line in snapshot["lines"] if any(
        a["object_id"] in ratios or (a["object_id"], a["material_requirement_id"]) in norm_edits
        for a in line["allocations"])}
    if numeric_keys:
        outcome = replan_material_norm_snapshot(snapshot, norm_edits, quantities, {},
                                                changed_keys=numeric_keys, quantity_ratios=ratios)
        if outcome is None:
            raise ValueError("The saved material geometry is not available for this edit.")
        snapshot, changed = outcome
        affected.update(changed)
        snapshot = settle_material_purchases(snapshot, object_order=snapshot.get("material_review_order", ()),
                                             changed_keys=numeric_keys)
    if purchase_edits:
        if sheet_edits and snapshot.get('material_review_order') is not None:
            scoped = {}
            stock_keys = {line['selection_key'] for line in snapshot['lines']}
            for key, value in purchase_edits.items():
                if key in stock_keys:
                    for oid in edited_objects:
                        scoped[object_purchase_key(oid, key)] = value
                else:
                    scoped[key] = value
            purchase_edits = scoped
        if snapshot.get('material_review_order') is not None:
            costs_before = {(row['object_id'], row['material_requirement_id']): row['cost_ex_vat']
                            for row in snapshot['object_material_costs']}
            keys = {line['selection_key'] for line in snapshot['lines'] if any(
                object_purchase_key(row['object_id'], line['selection_key']) in purchase_edits
                for row in line['allocations'])}
            overrides = {**snapshot.get('review_purchase_overrides', {}),
                         **{key: {'purchase_quantity': value} for key, value in purchase_edits.items()}}
            snapshot = settle_material_purchases(snapshot, object_order=snapshot['material_review_order'],
                                                 overrides=overrides, changed_keys=keys)
            changed = {(row['object_id'], row['material_requirement_id']) for row in snapshot['object_material_costs']
                       if row['cost_ex_vat'] != costs_before.get((row['object_id'], row['material_requirement_id']))}
        else:
            snapshot, changed = reprice_material_purchase_snapshot(
                snapshot, {key: {"purchase_quantity": value} for key, value in purchase_edits.items()})
        affected.update(changed)
    if sheet_edits and technology_changed:
        from use_cases.estimation_sheet_materials import rebase_sheet_purchase_preferences
        snapshot = rebase_sheet_purchase_preferences(snapshot, object_ids=edited_objects,
            changed_keys=sheet_stock, source_lines={oid: fetch_rfq_estimate_lines_for_object(
                client, estimate_id=estimate_id, object_id=oid).to_dict('records') for oid in edited_objects})
        for line in snapshot['lines']:
            if line['selection_key'] in sheet_stock and line.get('object_purchases'):
                line['purchase_quantity'] = sum(p['quantity'] for p in line['object_purchases'].values())
                line['total_cost'] = sum(p['total'] for p in line['object_purchases'].values())
    if snapshot is not previous:
        snapshot["object_quantities"] = {oid: float(value) for oid, value in quantities.items()}
    from use_cases.material_engine_adapter import reprice_material_unit_prices
    snapshot, price_owners = reprice_material_unit_prices(snapshot, overrides=previous.get('material_unit_price_overrides'))
    affected.update(price_owners)
    prior_costs = {(row["object_id"], row["material_requirement_id"]): row["cost_ex_vat"]
                   for row in previous.get("object_material_costs", ())}
    affected.update((row["object_id"], row["material_requirement_id"])
                    for row in snapshot.get("object_material_costs", ())
                    if row["cost_ex_vat"] != prior_costs.get((row["object_id"], row["material_requirement_id"])))
    if preview:
        if snapshot is previous:
            snapshot = deepcopy(snapshot)
        snapshot['_front_preview_base'] = revision
        snapshot['_front_preview_publications'] = publications
        snapshot['_front_preview_owners'] = [list(owner) for owner in affected]
        return snapshot
    snapshot.pop('_front_preview_base', None)
    if publications:
        upsert_rfq_estimate_lines(client, lines=publications)
    if norm_edits:
        upsert_rfq_estimate_material_norm_overrides(client, rows=list(norm_edits.values()))
    if purchase_edits:
        upsert_rfq_estimate_material_purchase_overrides(client, estimate_id=estimate_id, company_id=company_id,
                                                       quantities=purchase_edits)
    for oid, quantity in quantity_edits.items():
        update_rfq_object_estimate_quantity(client, estimate_id=estimate_id, object_id=oid, quantity=quantity)
        update_rfq_detected_object(client, run_id=run_id, object_id=oid, values={"quantity": quantity})
    receipts = {}
    if affected or route_edits:
        receipts = apply_material_plan_allocations(client, estimate_id=estimate_id, plan_snapshot=snapshot,
                                        changed_requirements=affected, changed_quantity_objects=set(quantity_edits) | set(route_edits),
                                        preserve_labor=not bool(route_edits) and not bool(quantity_edits) and not bool(snapshot.get('_sheet_technology_changed')),
                                        protected_approval_objects=set(quantities) - edited_objects - set(quantity_edits))
        _mark_edited_calculation(snapshot)
        try:
            publication = upsert_rfq_estimate_material_plan(client, estimate_id=estimate_id, company_id=company_id,
                                             plan_payload=snapshot, plan_status=snapshot["status"])
        except Exception:
            # Route-only edits did not change purchases. Restore the derived
            # costs of the still-authoritative prior plan if its write failed.
            if route_edits and not choices and not sheet_edits and not quantity_edits and not norm_edits and not purchase_edits:
                try:
                    apply_material_plan_allocations(client, estimate_id=estimate_id, plan_snapshot=previous,
                        changed_requirements=set(), changed_quantity_objects=set(route_edits), preserve_labor=False,
                        protected_approval_objects=set(quantities) - set(route_edits))
                except Exception:
                    _LOG.exception("Could not reconcile the prior sheet route after a failed plan publication")
            raise
    # Receipts are returned only after the plan write; they are not persisted in the plan.
    return {**snapshot, **({'_object_detail_receipts':receipts} if receipts else {}),
            **({'_material_plan_updated_at':publication['updated_at']} if receipts and publication and publication.get('updated_at') else {})}


def preview_additional_options(client, company_id):
    def prepare():
        from use_cases.sheet_editor_catalog import load_sheet_editor_catalog
        from use_cases.estimation_additions import additional_catalog
        return {'_additional_editor_options': additional_catalog(load_sheet_editor_catalog(client, company_id))}
    return _MATERIAL_PLAN_EXECUTOR.submit(prepare)


def preview_sheet_options(client, company_id, group):
    def read():
        from use_cases.estimation_sheet_materials import available_choices, FRONT_MATERIALS
        from use_cases.estimation_material_context import build_front_material_context
        from use_cases.sheet_editor_catalog import load_sheet_editor_catalog, family_context
        catalog = load_sheet_editor_catalog(client, company_id)
        families = {group['family'], *(row[1] for row in FRONT_MATERIALS.values())}
        contexts = {family: family_context(catalog, family) if catalog else
                    build_front_material_context(client, company_id, family) for family in families}
        return {'_sheet_editor_options': {'id': group['id'], 'choices': available_choices(group, contexts, rules=catalog['rules'] if catalog else None),
            'choice': group.get('choice') or group.get('source_choice'), 'thickness_mm': group.get('thickness_mm')}}
    return _MATERIAL_PLAN_EXECUTOR.submit(read)


def preview_front_panel_materials(**kwargs):
    """Run one read-only material preview on the existing bounded executor."""
    return _MATERIAL_PLAN_EXECUTOR.submit(
        _recalculate_front_panel_materials, get_supabase_client(), preview=True,
        quantity_edits={}, norm_edits={}, purchase_edits={}, **kwargs,
    )


def _submit_pending_material_plan_recalculation(estimate_id: str) -> Future | None:
    """Submit the latest coalesced request. Caller holds the plan lock."""
    request = _MATERIAL_PLAN_PENDING_REQUESTS.pop(estimate_id, None)
    if request is None:
        return None
    future = _MATERIAL_PLAN_EXECUTOR.submit(
        _recalculate_material_plan_job,
        estimate_id=estimate_id,
        run_id=request.run_id,
        company_id=request.company_id,
        purchase_only=request.purchase_only,
        norm_keys=request.norm_keys,
        purchase_keys=request.purchase_keys,
        quantity_edits=request.quantity_edits,
        norm_edits=request.norm_edits,
        purchase_edits=request.purchase_edits,
        approve_objects=request.approve_objects,
        front_choice_edits=request.front_choice_edits,
        **({'front_preview': request.front_preview} if request.front_preview is not None else {}),
        **({'sheet_edits': request.sheet_edits} if request.sheet_edits else {}),
        **({'unit_price_edits': request.unit_price_edits} if request.unit_price_edits else {}),
    )
    _MATERIAL_PLAN_FUTURES[estimate_id] = future

    def schedule_latest_if_changed(completed: Future) -> None:
        with _MATERIAL_PLAN_LOCK:
            if _submit_pending_material_plan_recalculation(estimate_id) is None:
                _MATERIAL_PLAN_FUTURES.pop(estimate_id, None)
        cancelled = completed.cancelled()
        error = completed.exception() if not cancelled else None
        if isinstance(error, Exception):
            report_runtime_failure("material_plan.recalculation", error, rfq_run_id=request.run_id, estimate_id=estimate_id)
        for receipt in request.receipts:
            if cancelled:
                receipt.cancel()
            elif error is not None:
                receipt.set_exception(error)
            else:
                receipt.set_result(completed.result())

    future.add_done_callback(schedule_latest_if_changed)
    return future


def queue_material_plan_recalculation(
    *, estimate_id: str, run_id: str, company_id: str, purchase_only: bool = False,
    norm_keys: frozenset[str] = frozenset(), purchase_keys: frozenset[str] | None = None,
    quantity_edits: Mapping[str, float] | None = None,
    norm_edits: Mapping[tuple[str, str], dict] | None = None,
    purchase_edits: Mapping[str, float] | None = None,
    approve_objects: tuple[str, ...] = (), front_choice_edits=None, front_preview=None, sheet_edits=None, unit_price_edits=None,
) -> Future:
    """Coalesce edits for one estimate without dropping a changed stock line."""
    with _MATERIAL_PLAN_LOCK:
        receipt = Future()
        pending = _MATERIAL_PLAN_PENDING_REQUESTS.get(estimate_id)
        edited_quantities = dict(quantity_edits or {})
        edited_norms = dict(norm_edits or {})
        edited_purchases = dict(purchase_edits or {})
        edited_fronts = dict(front_choice_edits or {})
        edited_sheets = dict(sheet_edits or {})
        edited_prices = dict(unit_price_edits or {})
        receipts = [receipt]
        if pending:
            edited_prices = {**(pending.unit_price_edits or {}), **edited_prices}
            front_preview = front_preview if front_preview is not None else pending.front_preview
            receipts = [*pending.receipts, receipt]
            edited_quantities = {**pending.quantity_edits, **edited_quantities}
            edited_norms = {**pending.norm_edits, **edited_norms}
            edited_fronts = {**pending.front_choice_edits, **edited_fronts}
            prior_sheets = dict(pending.sheet_edits or {})
            for key, edit in edited_sheets.items():
                prior_sheets[key] = {**prior_sheets.get(key, {}), **edit}
            edited_sheets = prior_sheets
            cleared = norm_keys - (purchase_keys or frozenset())
            edited_purchases = {**{key: value for key, value in pending.purchase_edits.items() if key not in cleared},
                                **edited_purchases}
            approve_objects = tuple(dict.fromkeys((*pending.approve_objects, *approve_objects)))
            norm_keys |= pending.norm_keys
            if purchase_keys is not None or pending.purchase_keys is not None:
                purchase_keys = (purchase_keys or frozenset()) | ((pending.purchase_keys or frozenset()) - cleared)
            purchase_only = purchase_only and pending.purchase_only
        _MATERIAL_PLAN_PENDING_REQUESTS[estimate_id] = _MaterialPlanRequest(
            run_id, company_id, receipts, purchase_only, norm_keys, purchase_keys, edited_quantities,
            edited_norms, edited_purchases, approve_objects, edited_fronts, front_preview, edited_sheets, edited_prices,
        )
        if estimate_id not in _MATERIAL_PLAN_FUTURES:
            _submit_pending_material_plan_recalculation(estimate_id)
        return receipt


def _set_object_progress(
    client: object,
    *,
    estimate_id: str,
    object_id: str,
    percent: int,
    label: str,
) -> None:
    """Write one object state for both the instant UI and Supabase polling."""
    set_object_progress(
        estimate_id=estimate_id,
        object_id=object_id,
        percent=percent,
        status="running",
    )
    update_rfq_object_estimate_progress(
        client,
        estimate_id=estimate_id,
        object_id=object_id,
        status="running",
        progress_percent=percent,
        progress_label=label,
    )


def _set_object_technical_failure(
    client: object,
    *,
    estimate_id: str,
    object_id: str,
    label: str,
) -> None:
    """End a technical failure instead of leaving a running percentage behind."""
    set_object_progress(
        estimate_id=estimate_id,
        object_id=object_id,
        percent=100,
        status="failed",
    )
    update_rfq_object_estimate_progress(
        client,
        estimate_id=estimate_id,
        object_id=object_id,
        status="failed",
        progress_percent=100,
        progress_label=label,
    )


def _mark_handoff_failure(
    *,
    client: object,
    estimate_id: str,
    objects: list[Mapping[str, object]],
    ignored_object_ids: set[str],
) -> None:
    """End every known estimate row if immutable evidence handoff fails.

    A handoff happens before an Estimation input exists, so it has no input ID
    for the normal per-input failure trace. It still has reviewed object IDs.
    Those rows must become terminal failures rather than lingering at the
    optimistic geometry progress cap after the worker has exited.
    """
    for item in objects:
        object_id = str(item.get("object_id") or "")
        if not object_id or object_id in ignored_object_ids:
            continue
        try:
            _set_object_technical_failure(
                client,
                estimate_id=estimate_id,
                object_id=object_id,
                label="estimation_handoff_failed",
            )
        except Exception:
            # Preserve the original handoff error. The local progress state is
            # written before the durable update, so this session can still
            # leave the misleading running state.
            continue


def submit_estimation_job(
    *,
    estimate_id: str,
    run_id: str,
    company_id: str,
    file_name: str,
    file_bytes: bytes,
    object_edits: dict[str, dict[str, object]],
    edits_changed: bool,
    ignored_object_ids: set[str],
    create_shell: bool,
) -> Future:
    """Create the access-controlled shell, then queue the expensive agent work."""
    if edits_changed:
        ignored_object_ids = apply_file_review_edits(
            run_id=run_id,
            company_id=company_id,
            object_edits={
                str(object_id): dict(edit)
                for object_id, edit in object_edits.items()
            },
        )

    shell = None
    if create_shell:
        shell = start_estimation_for_run(
            run_id=run_id,
            company_id=company_id,
            ignored_object_ids=ignored_object_ids,
            estimate_id=estimate_id,
        )

    return _ESTIMATION_EXECUTOR.submit(
        _run_estimation_job,
        estimate_id=estimate_id,
        run_id=run_id,
        company_id=company_id,
        file_name=file_name,
        file_bytes=file_bytes,
        ignored_object_ids=ignored_object_ids,
        shell=shell,
    )


def submit_recalculation(*, estimate_id, company_id, run_id, file_name, file_bytes, saved_inputs, saved_ocr, labor92_user=None):
    return _ESTIMATION_EXECUTOR.submit(
        calculate_saved_inputs, client=get_supabase_client(), estimate_id=estimate_id, company_id=company_id,
        run_id=run_id, file_name=file_name, file_bytes=file_bytes, saved_inputs=saved_inputs,
        **({"labor92_user":labor92_user} if labor92_user else {}),
        saved_ocr=saved_ocr, shell={"estimate_id": estimate_id, "run_id": run_id,
                                    "object_count": len(saved_inputs), "status": "pending"})


def submit_prepared_estimation_job(
    *,
    estimate_id: str,
    run_id: str,
    company_id: str,
    file_name: str,
    file_bytes: bytes,
    object_edits: Mapping[str, Mapping[str, object]],
    metadata_values: Mapping[str, str],
    edits_changed: bool,
    ignored_object_ids: set[str],
    create_shell: bool,
    labor92=None,
) -> Future:
    """Queue the existing durable launch after Objects has painted its seed rows.

    The caller has already captured immutable File Review input.  Keeping all
    writes inside the worker is deliberate: a Streamlit button callback can
    switch to the seeded Objects screen without waiting on Supabase, while the
    same persistence and Estimation work still begins only after explicit user
    intent.
    """
    shell_ready = Event()
    if not create_shell:
        shell_ready.set()
    future = _ESTIMATION_EXECUTOR.submit(
        _persist_prepared_launch_and_run,
        estimate_id=estimate_id,
        run_id=run_id,
        company_id=company_id,
        file_name=file_name,
        file_bytes=file_bytes,
        object_edits={
            str(object_id): dict(edit)
            for object_id, edit in object_edits.items()
        },
        metadata_values={str(field): str(value) for field, value in metadata_values.items()},
        edits_changed=edits_changed,
        ignored_object_ids=set(ignored_object_ids),
        create_shell=create_shell,
        **({"labor92":labor92} if labor92 else {}),
        shell_ready=shell_ready,
    )
    future.estimate_shell_ready = shell_ready

    def record_failure(completed: Future) -> None:
        if not completed.cancelled() and isinstance(error := completed.exception(), Exception):
            report_runtime_failure("estimation.worker", error, rfq_run_id=run_id, estimate_id=estimate_id)

    future.add_done_callback(record_failure)
    return future


def _persist_prepared_launch_and_run(
    *,
    estimate_id: str,
    run_id: str,
    company_id: str,
    file_name: str,
    file_bytes: bytes,
    object_edits: dict[str, dict[str, object]],
    metadata_values: dict[str, str],
    edits_changed: bool,
    ignored_object_ids: set[str],
    create_shell: bool,
    shell_ready: Event | None = None,
    labor92=None,
) -> dict[str, object]:
    """Persist an accepted launch snapshot, then run Estimation."""
    if labor92:
        from use_cases.labor9 import authorize
        user, order = labor92
        if not create_shell or not order or len(set(order)) != len(order) or not file_name.lower().endswith(".pdf"):
            raise ValueError("Labor 9 requires a new PDF estimate with a unique roster")
        authorize(get_supabase_client(),dict(user=user,company=company_id,run=run_id,item=order[0]))
    save_file_review_run_metadata(
        run_id=run_id,
        values=metadata_values,
        company_id=company_id,
    )
    if edits_changed:
        ignored_object_ids = apply_file_review_edits(
            run_id=run_id,
            company_id=company_id,
            object_edits=object_edits,
        )

    shell = None
    if create_shell:
        shell = start_estimation_for_run(
            run_id=run_id,
            company_id=company_id,
            ignored_object_ids=ignored_object_ids,
            estimate_id=estimate_id,
        )

    if shell_ready is not None:
        shell_ready.set()

    return _run_estimation_job(
        estimate_id=estimate_id,
        run_id=run_id,
        company_id=company_id,
        file_name=file_name,
        file_bytes=file_bytes,
        ignored_object_ids=ignored_object_ids,
        shell=shell,
        **({"labor92":labor92} if labor92 else {}),
    )


def _run_estimation_job(
    *,
    estimate_id: str,
    run_id: str,
    company_id: str,
    file_name: str,
    file_bytes: bytes,
    ignored_object_ids: set[str],
    shell: dict[str, object] | None,
    labor92=None,
) -> dict[str, object]:
    """Build the checked parts and price them from the immutable File Review handoff."""
    created_inputs: list[dict[str, object]] = []
    client = get_supabase_client()
    object_rows_data: list[dict[str, object]] = []
    try:
        run_rows = fetch_rfq_run(client, run_id)
        object_rows = fetch_rfq_detected_objects(client, run_id)
        object_rows_data = [row.to_dict() for _, row in object_rows.iterrows()]
        ocr = fetch_latest_ocr_result(client, run_id)
        if not ocr:
            from use_cases.project_version_restore import restored_calculation_context
            context=restored_calculation_context(client,company_id=company_id,run_id=run_id)
            if context:
                ocr=fetch_latest_ocr_result(client,context['source_evidence_run_id'],company_id=company_id,
                                            before=context['source_evidence_approved_at'])
        if not run_rows.empty and ocr and ocr.get("ocr_event_id"):
            handoff = persist_estimation_inputs(
                client=client,
                run=run_rows.iloc[0].to_dict(),
                objects=object_rows_data,
                ignored_object_ids=ignored_object_ids,
                file_name=file_name,
                file_bytes=file_bytes,
                ocr_event_id=str(ocr["ocr_event_id"]),
                ocr_package=ocr["ocr_result"],
                original=describe_estimation_original(
                    company_id=company_id, file_name=file_name, file_bytes=file_bytes
                ),
                versions={"detection": DETECTION_PROMPT_VERSION},
            )
            created_inputs = handoff["created_inputs"]
        if labor92:
            order = labor92[1]
            indexed = {row["input_payload"]["object"]["object_id"]:row for row in created_inputs}
            if len(created_inputs) != len(order) or set(indexed) != set(order):
                raise ValueError("Labor 9 requires every accepted File Review item")
            created_inputs = [indexed[oid] for oid in order]
    except Exception as exc:
        report_runtime_failure("estimation.handoff", exc, rfq_run_id=run_id, estimate_id=estimate_id)
        _mark_handoff_failure(
            client=client,
            estimate_id=estimate_id,
            objects=object_rows_data,
            ignored_object_ids=ignored_object_ids,
        )
        raise RuntimeError(f"Estimation handoff failed: {exc}") from exc

    return calculate_saved_inputs(client=client, estimate_id=estimate_id, run_id=run_id,
                                  company_id=company_id, file_name=file_name, file_bytes=file_bytes,
                                  saved_inputs=created_inputs, saved_ocr=ocr["ocr_result"] if created_inputs else None,
                                  shell=shell, **({"labor92_user":labor92[0]} if labor92 else {}))


def calculate_saved_inputs(*, client, estimate_id, run_id, company_id, file_name, file_bytes,
                           saved_inputs, saved_ocr, shell, labor92_user=None):
    """Start at the same Parts Check boundary for first calculations and explicit reruns."""
    version = VERSION
    if labor92_user:
        version = CURRENT
    created_inputs = saved_inputs
    if created_inputs:
        object_ids = [row["input_payload"]["object"]["object_id"] for row in created_inputs]
        prepared_calculation = None
        cost_usd = None

        def record_parts_cost(amount):
            nonlocal cost_usd
            cost_usd = amount

        def prepare_sheet_layout(parts):
            nonlocal prepared_calculation
            prepared_calculation = _calculate_material_plan(
                client=client, estimate_id=estimate_id, company_id=company_id, parts_report=parts,
                input_rows=created_inputs, review_order=(), on_stage=on_stage,
            )
            layout = build_sheet_layout(parts, prepared_calculation["material_plan"])
            on_stage("materials_ready")
            return layout

        from use_cases.estimation_diagnostics import CalculationTrace
        diagnostics = CalculationTrace(estimate_id, run_id, company_id) if preview_enabled() else None
        diagnostic_args = {"diagnostics": diagnostics} if diagnostics else {}
        stage = "parts_check"
        progress_token = None
        try:
            progress_token = begin_estimate_progress(estimate_id, object_ids, **diagnostic_args)

            def on_stage(completed_stage):
                if diagnostics:
                    diagnostics.checkpoint(completed_stage)
                set_estimate_stage(estimate_id, progress_token, completed_stage)

            for object_id in object_ids:
                _set_object_progress(client, estimate_id=estimate_id, object_id=object_id,
                                     percent=5, label="building_parts_check")

            report = run_parts_check_for_estimate(
                client=client, estimate_id=estimate_id, run_id=run_id, company_id=company_id,
                file_name=file_name, file_bytes=file_bytes, inputs=created_inputs, ocr_package=saved_ocr,
                prepare_sheet_layout=prepare_sheet_layout, record_cost=record_parts_cost,
                **({"labor92_user":labor92_user} if labor92_user else {}),
                on_stage=on_stage, **diagnostic_args,
            )
            if report is None:
                raise RuntimeError("Parts Check did not produce a checked report")
            stage = "material_plan"
            if diagnostics:
                diagnostics.checkpoint("Pricing")
            for object_id in object_ids:
                _set_object_progress(client, estimate_id=estimate_id, object_id=object_id,
                                     percent=90, label="building_project_material_plan")
            snapshot = _build_and_persist_material_plan(
                client=client, estimate_id=estimate_id, company_id=company_id,
                parts_report=report, input_rows=created_inputs, calculation=prepared_calculation,
                on_stage=on_stage,
            )
        except Exception as exc:
            if diagnostics:
                diagnostics.finish(type(exc).__name__)
            report_runtime_failure(f"estimation.{stage}", exc, rfq_run_id=run_id, estimate_id=estimate_id,
                                   **({"trace": diagnostics.runtime} if diagnostics else {}))
            _LOG.exception("Estimation failed at %s for estimate %s", stage, estimate_id)
            _mark_material_plan_failed(client, estimate_id=estimate_id, company_id=company_id,
                                       reason=f"{stage}_technical_failure")
            for object_id in object_ids:
                update_rfq_object_estimate_totals(
                    client, estimate_id=estimate_id, object_id=object_id,
                    self_cost_ex_vat=None, vat_amount=None, self_cost_total=None,
                )
                _set_object_technical_failure(client, estimate_id=estimate_id, object_id=object_id,
                                              label=f"{stage}_technical_failure")
            return {
                "estimate_id": estimate_id, "run_id": run_id, "shell": shell,
                "estimation": {"status": "completed_with_failures", "estimated_objects": 0,
                               "failed_objects": {row["input_id"]: f"{stage}_technical_failure" for row in created_inputs}},
                "estimation_version": version,
                "cost_usd": cost_usd,
                **({"diagnostics":diagnostics.snapshot()} if diagnostics else {}),
            }
        finally:
            if progress_token is not None:
                finish_estimate_progress(estimate_id, progress_token)
        if diagnostics:
            diagnostics.finish()
        return {
            **({"diagnostics":diagnostics.snapshot()} if diagnostics else {}),
            "estimate_id": estimate_id, "run_id": run_id, "shell": shell,
            "estimation": {"status": "completed" if snapshot["status"] == "planned" else "review_required",
                           "estimated_objects": len(created_inputs), "failed_objects": {}},
            "estimation_version": version,
            "cost_usd": cost_usd,
        }
    if shell and int(shell.get("object_count") or 0) == 0:
        return {
            "estimate_id": estimate_id,
            "run_id": run_id,
            "shell": shell,
            "estimation": {
                "status": "no_objects",
                "estimated_objects": 0,
                "failed_objects": {},
            },
            "estimation_version": version,
            "cost_usd": 0.0,
        }
    raise RuntimeError("Estimation input handoff produced no estimable objects.")
