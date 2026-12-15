"""Explicit, estimate-scoped Project actions. No work is scheduled on page load."""
from concurrent.futures import Future
from time import perf_counter
from uuid import uuid4

import streamlit as st

from db.supabase_client import get_supabase_client
from state.session import get_company_id
from ui.objects_workflow import invalidate_proposal
from use_cases.project_manual_items import save_item
from use_cases.project_recalculation import load_recalculation, reserve_recalculation


def current(company_id, run_id, estimate_id):
    state = st.session_state
    return bool(estimate_id and run_id and company_id == get_company_id()
                and run_id == state.get("current_run_id") and estimate_id == state.get("current_estimate_id")
                and state.get("screen") == "objects")


def queue_recalculation():
    state = st.session_state
    state["project_recalculate_request"] = (state.get("current_run_id"), state.get("current_estimate_id"))


def _start_recalculation(company_id, run_id, estimate_id, request_id):
    from screens.file_review import _objects_estimation_seed_rows, _mark_estimation_batch_started
    from screens.objects import prepared_objects_data_from_seed_rows
    state = st.session_state
    if not current(company_id, run_id, estimate_id):
        raise PermissionError("The active estimate has changed.")
    access = state.get("_platform_access")
    user_id = state.get("_platform_access_user_id")
    if not user_id or state.get("auth_user_id") != user_id or getattr(access, "user_id", None) != user_id:
        raise PermissionError("Admin access is required.")
    if isinstance(state.get("estimation_batch_future"), Future) or state.get("objects_estimation_launch_request"):
        raise ValueError("Wait for the current calculation to finish.")
    client = get_supabase_client()
    plan = load_recalculation(client, user_id=user_id, company_id=company_id, run_id=run_id, estimate_id=estimate_id)
    new_id, inputs = reserve_recalculation(client, source_id=estimate_id, user_id=user_id,
                                          plan=plan, request_id=request_id)
    seeds = _objects_estimation_seed_rows(
        [dict(row, name=row["object_name"]) for row in inputs], {}, set(), markup_percent=None)
    state.update(current_estimate_id=new_id, current_estimate_run_id=run_id, current_object_id=None,
                 approved_object_keys=set(), objects_estimation_seed_rows=seeds,
                 last_estimation_result=None, last_estimation_error=None, final_approval_error=None,
                 prepared_estimate_access=None, objects_estimation_launch_plan=None)
    _mark_estimation_batch_started(new_id)
    state.objects_navigation_ready = dict(company_id=company_id, run_id=run_id, estimate_id=new_id,
        data=prepared_objects_data_from_seed_rows(seeds), data_error=None, cache_warning=None)
    state.objects_estimation_launch_request = dict(plan, estimate_id=new_id, cycle_started_at=perf_counter())
    state.pop("_latest_estimate_route:" + company_id, None)


def show_recalculation(company_id, run_id, estimate_id):
    request_id = uuid4().hex

    @st.dialog("Recalculate this estimate?")
    def confirm():
        st.write("Use the saved File Review and skip Detection. Calculation charges apply.")
        st.write("Manual items and price edits stay in the original estimate. The new estimate starts without them.")
        cancel, submit = st.columns(2)
        if cancel.button("Cancel", key="recalc_cancel", width="stretch"):
            st.rerun()
        if submit.button("Recalculate", key="recalc_confirm", type="primary", width="stretch"):
            try:
                with st.spinner("Checking saved inputs…"):
                    _start_recalculation(company_id, run_id, estimate_id, request_id)
            except (ValueError, PermissionError) as exc:
                st.error(str(exc))
            except Exception as exc:
                from observability.runtime import report_runtime_failure
                report_runtime_failure("project.recalculate", exc, rfq_run_id=run_id, estimate_id=estimate_id)
                st.error("Could not start this calculation. Check the saved file and try again.")
            else:
                st.rerun()
    confirm()


def show_manual_item(company_id, run_id, estimate_id, original=None):
    original = original or {}
    key = original.get("object_key") or "manual-" + uuid4().hex
    prefix = f"manual_{estimate_id}_{uuid4().hex}"

    @st.dialog("Edit item" if original else "Add item")
    def editor():
        name = st.text_input("Item name", value=original.get("name", ""), max_chars=120,
                             placeholder="Kitchen Shelf", key=prefix + "_name")
        materials = st.text_input("Materials (optional)", value=original.get("materials", ""), max_chars=500,
                                  placeholder="Lacquered plywood", key=prefix + "_materials")
        left, right = st.columns([1, 2])
        quantity = left.number_input("Quantity", min_value=1, max_value=99999,
                                     value=int(original.get("quantity", 1)), key=prefix + "_qty")
        price = right.number_input("Sale price per unit, ₪", min_value=0.0, max_value=999999999.0,
                                   value=original.get("sale_price_unit"), step=0.01, format="%.2f", key=prefix + "_unit")
        total = "—"
        if price is not None:
            total = f"₪{price * quantity:,.2f}"
        st.markdown(f"**Sale price total** &nbsp; {total}")
        cancel, submit = st.columns(2)
        if cancel.button("Cancel", key=prefix + "_cancel", width="stretch"):
            st.rerun()
        if submit.button("SAVE" if original else "ADD ITEM", key=prefix + "_save", type="primary", width="stretch"):
            try:
                if not current(company_id, run_id, estimate_id):
                    raise PermissionError("The active estimate has changed.")
                with st.spinner("Saving item…"):
                    save_item(get_supabase_client(), company_id=company_id, run_id=run_id, estimate_id=estimate_id,
                              key=key, name=name, materials=materials, quantity=quantity, price=price)
            except (ValueError, PermissionError) as exc:
                st.error(str(exc))
            except Exception as exc:
                from observability.runtime import report_runtime_failure
                report_runtime_failure("project.manual_item", exc, rfq_run_id=run_id, estimate_id=estimate_id)
                st.error("Could not confirm the saved item. Please retry.")
            else:
                invalidate_proposal(estimate_id)
                st.session_state.setdefault("objects_estimation_pricing_dirty", set()).add(estimate_id)
                st.session_state.pop("objects_navigation_ready", None)
                st.session_state.final_approval_error = None
                st.rerun()
    editor()


def render_project_actions(company_id, run_id, estimate_id, data):
    if not run_id or not estimate_id:
        return
    if st.session_state.pop("project_recalculate_request", None) == (run_id, estimate_id):
        show_recalculation(company_id, run_id, estimate_id)
    if st.button("Add item", key="project_item_add"):
        show_manual_item(company_id, run_id, estimate_id)
    for row in data.get("rows", []):
        if row.get("manual_item") and st.button("Edit item", key="project_item_" + row["object_key"]):
            show_manual_item(company_id, run_id, estimate_id, row)
