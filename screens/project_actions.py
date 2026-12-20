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
    if plan.get("labor92_replay"):
        plan = dict(plan, labor92_replay=user_id)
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


def _include_saved_item(state, estimate_id, row):
    """The active worker paints the review seed until its final database read."""
    if (state.get("objects_estimation_future_id") != estimate_id
            or not isinstance(state.get("estimation_batch_future"), Future)):
        return
    rows = state.get("objects_estimation_seed_rows")
    if not rows:
        return
    updated = list(rows)
    for index, item in enumerate(rows):
        if item["object_key"] == row["object_key"]:
            updated[index] = row
            break
    else:
        updated.append(row)
    state["objects_estimation_seed_rows"] = updated


def _group_integer(value):
    return f"{int(value):,}".replace(",", "\u202f")


def _whole_number(value, label, limit):
    if "\u202f" in value:
        plain = value.replace("\u202f", "")
        if plain.isascii() and plain.isdecimal() and len(plain) <= limit and _group_integer(plain) == value:
            value = plain
    if not value.isascii() or not value.isdecimal() or len(value) > limit:
        raise ValueError(f"{label} must be a whole number of up to {limit} digits.")
    return int(value)


def show_manual_item(company_id, run_id, estimate_id, original=None):
    original = original or {}
    key = original.get("object_key") or "manual-" + uuid4().hex
    prefix = f"manual_{estimate_id}_{uuid4().hex}"
    unit = original.get("sale_price_unit")
    # Never silently round a previously saved fractional price.
    initial_price = "" if unit is None else (_group_integer(unit) if float(unit).is_integer() else str(unit))

    @st.dialog("Edit Object" if original else "Add Object")
    def editor():
        with st.container(key="project_object_editor"), st.form(prefix, border=False, enter_to_submit=False):
            name = st.text_input("Object Name", value=original.get("name", ""), label_visibility="collapsed",
                                 placeholder="Object Name", key=prefix + "_name")
            materials = st.text_input("Materials (Optional)", value=original.get("materials", ""),
                                      label_visibility="collapsed", placeholder="Materials (Optional)",
                                      key=prefix + "_materials")
            left, right = st.columns([1, 2])
            qty = left.text_input("Quantity", value=_group_integer(original.get("quantity", 1)), key=prefix + "_qty")
            price = right.text_input("Sale Price Per Unit", value=initial_price, key=prefix + "_unit")
            total = "—"
            try:
                count = _whole_number(qty, "Quantity", 5)
                if count:
                    total = _group_integer(count * _whole_number(price, "Sale Price Per Unit", 9))
            except ValueError:
                pass  # Validate incomplete fields only on submission.
            st.html(f'<div class="project-object-total">Sale Price Total <output>{total}</output></div>')
            cancel, submit = st.columns(2)
            if cancel.form_submit_button("Cancel", key=prefix + "_cancel", width="stretch"):
                st.rerun()
            pending = submit.empty()
            confirmed = submit.form_submit_button("SAVE" if original else "ADD OBJECT", key=prefix + "_save",
                                                   type="primary", width="stretch")
        error = st.empty()
        if confirmed:
            try:
                if not current(company_id, run_id, estimate_id):
                    raise PermissionError("The active estimate has changed.")
                quantity = _whole_number(qty, "Quantity", 5)
                amount = _whole_number(price, "Sale Price Per Unit", 9)
                label = "SAVING" if original else "ADDING"
                pending.html(f'<button class="costerly-workflow-button project-object-busy" '
                             f'aria-busy="true" disabled>{label}</button>')
                row = save_item(get_supabase_client(), company_id=company_id, run_id=run_id, estimate_id=estimate_id,
                                key=key, name=name, materials=materials, quantity=quantity, price=amount)
            except (ValueError, PermissionError) as exc:
                pending.empty()
                error.error(str(exc))
            except Exception as exc:
                pending.empty()
                from observability.runtime import report_runtime_failure
                report_runtime_failure("project.manual_item", exc, rfq_run_id=run_id, estimate_id=estimate_id)
                error.error("Could not confirm the saved item. Please retry.")
            else:
                _include_saved_item(st.session_state, estimate_id, row)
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
    if st.button("Add Object", key="project_item_add"):
        show_manual_item(company_id, run_id, estimate_id)
    for row in data.get("rows", []):
        if row.get("manual_item") and st.button("Edit Object", key="project_item_" + row["object_key"]):
            # The active worker can still have the pre-edit quantity in its seed.
            if (st.session_state.get("objects_estimation_future_id") == estimate_id
                    and isinstance(st.session_state.get("estimation_batch_future"), Future)):
                try:
                    from use_cases.project_recalculation import project_estimate
                    client = get_supabase_client()
                    project_estimate(client, company_id, run_id, estimate_id)
                    saved, = (client.table("rfq_estimate_pricing_overrides").select("manual_item")
                              .eq("estimate_id", estimate_id).eq("object_key", row["object_key"])
                              .eq("field", "sale_price_unit").execute().data)
                    row = dict(row, quantity=saved["manual_item"]["quantity"])
                    _include_saved_item(st.session_state, estimate_id, row)
                except Exception as exc:
                    from observability.runtime import report_runtime_failure
                    report_runtime_failure("project.manual_read", exc, rfq_run_id=run_id, estimate_id=estimate_id)
                    st.error("Could not load the saved object. Please retry.")
                    return
            show_manual_item(company_id, run_id, estimate_id, row)
