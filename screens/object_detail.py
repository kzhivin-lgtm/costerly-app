from __future__ import annotations

from dataclasses import dataclass
import json
import logging
from time import perf_counter
from typing import Callable
import streamlit as st

from config import get_optional_secret
from observability.runtime import report_runtime_failure
from db.repositories import delete_rfq_object_detail_draft, fetch_rfq_object_detail_draft
from db.supabase_client import get_supabase_client
from screens.estimation_labor_v1 import render_labor_v1
from styles.object_detail import apply_object_detail_css
from ui import object_detail_view
from ui.layout import render_screen_header
from ui.object_detail_material_bridge import material_edit_bridge, overlay_status_bridge
from ui.js_guards import (
    install_object_detail_input_guard,
    install_workflow_header_alignment_guard,
)
from use_cases.estimation import (
    apply_object_detail_line_edit,
    apply_object_detail_snapshot,
    approve_object_estimate,
    load_object_detail_data,
    load_object_detail_quantity,
    load_object_detail_material_receipt,
    front_material_preview_receipt,
    save_object_detail_material_edits,
    refresh_objects_estimation_prices,
    project_from_committed_object_receipts,
)
from state.company_auth import company_auth_enabled
from state.session import invalidate_object_detail_cache


_LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class ObjectDetailContext:
    """Current Object Detail route/session identifiers."""
    estimate_id: str
    object_id: str
    run_id: str


def render_object_detail_screen(
    company_id: str,
    *,
    render_header_controls: Callable[[], None] | None = None,
) -> None:
    """Render one object estimate detail screen from persisted estimate data."""
    context = _current_object_detail_context()
    if context is None:
        apply_object_detail_css()
        _render_missing_object_detail_context()
        return

    apply_object_detail_css()
    _consume_pending_object_detail_changes()
    if _approve_after_pending_changes(context):
        st.rerun()

    data = _load_object_detail_or_render_error(context)
    if data is None:
        return

    _render_object_detail(data, context, company_id=company_id, render_header_controls=render_header_controls)
    _install_object_detail_runtime(context)
    _material_editor(context)
    if revision := data.get("overlay_revision"):
        _overlay_links(context, company_id, str(revision), data.get("overlay_source_context"))
    install_workflow_header_alignment_guard("h1.object-detail-title", even_labor_columns=True)


def _current_object_detail_context() -> ObjectDetailContext | None:
    estimate_id = st.session_state.get("current_estimate_id")
    object_id = st.session_state.get("current_object_id")
    if not estimate_id or not object_id:
        return None
    return ObjectDetailContext(
        estimate_id=str(estimate_id),
        object_id=str(object_id),
        run_id=str(st.session_state.get("current_run_id") or ""),
    )


def _render_missing_object_detail_context() -> None:
    st.error("No object estimate selected.")
    _back_to_objects_button()


def _back_to_objects_button() -> None:
    from state.session import set_screen

    st.button(
        "BACK TO PROJECT",
        type="secondary",
        on_click=set_screen,
        args=("objects",),
    )


def _consume_pending_object_detail_changes() -> None:
    _consume_pending_object_detail_snapshot()
    _consume_pending_object_detail_edit()


def _approve_after_pending_changes(context: ObjectDetailContext) -> bool:
    if not st.session_state.pop("object_detail_approve_after_edit", False):
        return False
    _approve_current_object_and_return(
        estimate_id=context.estimate_id,
        object_id=context.object_id,
        recalculate=False,
    )
    return True


def _load_object_detail_or_render_error(context: ObjectDetailContext) -> dict[str, object] | None:
    cache_key = (context.estimate_id, context.object_id)
    cache = st.session_state.setdefault("object_detail_data_cache", {})
    dirty_estimates = st.session_state.setdefault("object_detail_data_cache_dirty", set())
    prefetches = st.session_state.setdefault("object_detail_prefetch_futures", {})
    quantity = None
    # Revalidate once on Review, not on editing/rerenders. The browser quantity
    # RPC cannot invalidate Python snapshots, including completed prefetches.
    if st.session_state.get("object_detail_quantity_check") == cache_key and (
        cache_key in cache or cache_key in prefetches
    ):
        try:
            quantity = load_object_detail_quantity(estimate_id=context.estimate_id, object_id=context.object_id)
        except Exception as exc:
            st.error(f"Could not load Object Detail: {exc}")
            _back_to_objects_button()
            return None
        if cache_key in cache and cache[cache_key].get("quantity") != quantity:
            cache.pop(cache_key)
        candidate = prefetches.get(cache_key)
        if candidate is not None and candidate.done():
            try:
                matches = candidate.result().get("quantity") == quantity
            except Exception:
                matches = False
            if not matches:
                prefetches.pop(cache_key)
    st.session_state.pop("object_detail_quantity_check", None)
    if cache_key in cache and context.estimate_id not in dirty_estimates:
        return cache[cache_key]

    prefetch = prefetches.pop(cache_key, None)
    if prefetch is not None:
        try:
            data = prefetch.result(timeout=15)
        except TimeoutError:
            prefetches[cache_key] = prefetch
            st.session_state.object_detail_quantity_check = cache_key
            st.error("Object is still preparing. Return to Project and try again.")
            _back_to_objects_button()
            return None
        except Exception:
            pass
        else:
            if quantity is None or data.get("quantity") == quantity:
                prepared_labor = data.pop("_prepared_labor", None)
                if prepared_labor is not None:
                    identity, labor = prepared_labor
                    st.session_state.setdefault("labor_v1_comparisons", {})[identity] = labor
                cache[cache_key] = data
                dirty_estimates.discard(context.estimate_id)
                return data
    try:
        with st.container(key="object_detail_loading"), st.spinner("Loading Object Detail…"):
            data = load_object_detail_data(
                estimate_id=context.estimate_id,
                object_id=context.object_id,
            )
        cache[cache_key] = data
        dirty_estimates.discard(context.estimate_id)
        return data
    except Exception as exc:
        st.error(f"Could not load Object Detail: {exc}")
        _back_to_objects_button()
        return None


def _render_object_detail(
    data: dict[str, object],
    context: ObjectDetailContext,
    *,
    company_id: str,
    render_header_controls: Callable[[], None] | None = None,
) -> None:
    if render_header_controls is None:
        st.markdown(object_detail_view.hero_label_html(), unsafe_allow_html=True)
    else:
        render_screen_header(
            lambda: st.markdown(object_detail_view.hero_label_html(), unsafe_allow_html=True),
            render_header_controls,
        )
    st.markdown(
        object_detail_view.detail_header_html(
            data, run_id=context.run_id, estimate_id=context.estimate_id,
            object_id=context.object_id,
        ),
        unsafe_allow_html=True,
    )
    st.markdown(
        object_detail_view.detail_sections_html(data),
        unsafe_allow_html=True,
    )
    material_rows = next((section["rows"] for section in data["sections"] if section["key"] == "material"), [])
    amounts = [row.get("total", row.get("cost")) for row in material_rows]
    services = data.get("subcontracted_work") or {}
    amounts.extend(item["amount"] for item in services.values())
    render_labor_v1(company_id=company_id, run_id=context.run_id, estimate_id=context.estimate_id,
                    object_id=context.object_id, elements=data.get("elements"), overlay_revision=data.get("overlay_revision"),
                    quantity=data.get('cost_quantity', data.get('quantity', 1)), overrides=data.get('labor_hours_overrides'),
                    coating=data.get('part_coating'), services=services, hourly_rate=data.get('labor_hourly_rate'),
                    material_cost=sum(float(value) for value in amounts if value is not None),
                    material_partial=any(value is None for value in amounts))
    st.markdown(
        object_detail_view.detail_summary_html(
            data,
            run_id=context.run_id,
            estimate_id=context.estimate_id,
            object_id=context.object_id,
        ),
        unsafe_allow_html=True,
    )
    if st.session_state.get("object_detail_approval_error"):
        st.error(st.session_state.pop("object_detail_approval_error"))
    with st.container(key="object_detail_navigation_bridges"):
        st.button(
            "Back to Project",
            key="object_detail_back_bridge",
            on_click=_return_to_objects,
        )
        st.button(
            "Approve",
            key="object_detail_approve_bridge",
            on_click=_approve_current_object_and_return,
            kwargs={
                "estimate_id": context.estimate_id,
                "object_id": context.object_id,
                "run_id": context.run_id,
            },
        )


def _return_to_objects() -> None:
    # Successful edits already invalidate Project in their acknowledged Save
    # handler. Navigation alone must not invalidate a still-current snapshot.
    st.session_state.current_object_id = None
    st.session_state.screen = "objects"


def _install_object_detail_runtime(context: ObjectDetailContext) -> None:
    install_object_detail_input_guard(
        run_id=context.run_id,
        estimate_id=context.estimate_id,
        object_id=context.object_id,
        supabase_url=get_optional_secret("SUPABASE_URL"),
        supabase_anon_key=get_optional_secret("SUPABASE_ANON_KEY"),
        supabase_access_token=(
            st.session_state.get("auth_access_token") if company_auth_enabled() else None
        ),
    )


@st.fragment
def _overlay_links(context: ObjectDetailContext, company_id: str, revision: str, source=None) -> None:
    """Update only preview link state. The element and material DOM stays mounted."""
    from use_cases.estimation_overlay_runtime import submit_overlay_status

    if _current_object_detail_context() != context:
        return
    key = (company_id, context.run_id, context.estimate_id, context.object_id, revision)
    state = st.session_state.get("object_detail_overlay_state")
    if not state or state["key"] != key or (
            state["urls"] is not None and perf_counter() - state["signed_at"] >= 3300):
        state = {"key": key, "future": None, "urls": None, "signed_at": 0}
        st.session_state.object_detail_overlay_state = state

    if state["future"] is not None and state["future"].done():
        try:
            state["urls"] = state["future"].result()
        except Exception:
            _LOG.exception("Could not load overlays for %s", context.estimate_id)
        state.update(future=None, signed_at=perf_counter())

    poll = overlay_status_bridge(revision=revision, objectId=context.object_id, urls=state["urls"],
                                 key=f"object_detail_overlay:{context.estimate_id}:{context.object_id}:{revision}",
                                 default=0)
    elapsed = perf_counter() - state["signed_at"]
    if poll and state["urls"] is None and state["future"] is None and elapsed >= 1:
        source = source or {}
        state["future"] = submit_overlay_status(company_id=company_id, run_id=source.get("run_id", context.run_id),
                                               estimate_id=source.get("estimate_id", context.estimate_id), revision=revision,
                                               object_id=source.get("object_id", context.object_id))


@st.fragment
def _material_editor(context: ObjectDetailContext) -> None:
    """Handle explicit saves without replacing the Object Detail DOM."""
    if _current_object_detail_context() != context:
        return
    key = (context.estimate_id, context.object_id)
    results = st.session_state.get("object_detail_material_edit_results")
    if results is None:
        results = {}
        st.session_state.object_detail_material_edit_results = results
    # The component returns the last submitted draft. Present the previous
    # receipt first, then acknowledge a new draft through a second render.
    request = material_edit_bridge(result=results.get(key), key="object_detail_material_edit", default=None)
    if not isinstance(request, dict) or request.get("scope") != list(key) or not isinstance(request.get("id"), str):
        return
    request_id = request["id"]
    if request_id == (results.get(key) or {}).get("id"):
        return
    preview = request.get("preview") is True
    result = {"id": request_id, "scope": list(key), "preview": preview}
    started = perf_counter()
    phase = "validation"
    try:
        edits = request.get("edits")
        if not isinstance(edits, list):
            raise ValueError("No material changes to save.")
        cached = st.session_state.get('object_detail_front_preview') or {}
        front_preview = cached.get('plan') if cached.get('scope') == key and request.get('isolated') is not True else None
        future = save_object_detail_material_edits(
            estimate_id=context.estimate_id, object_id=context.object_id,
            edits=edits, **({"preview": True} if preview else {}),
            **({'front_preview': front_preview} if front_preview is not None
               and any(edit.get('field') in {'front_material', 'sheet_material', 'material_excluded', 'additional_material'} for edit in edits) else {}),
        )
        submitted = perf_counter()
        phase = "pricing"
        plan = future.result()
        published = perf_counter()
        if isinstance(plan, dict) and plan.get('_additional_editor_options'):
            result['additional_catalog'] = plan['_additional_editor_options']
            results[key] = result
            st.rerun(scope='fragment')
            return
        if isinstance(plan, dict) and plan.get('_sheet_editor_options'):
            result['sheet_options'] = plan['_sheet_editor_options']
            results[key] = result
            st.rerun(scope='fragment')
            return
        if preview:
            st.session_state.object_detail_front_preview = {'scope': key, 'plan': plan}
            data = front_material_preview_receipt(estimate_id=context.estimate_id, object_id=context.object_id, plan=plan)
        else:
            phase = "receipt"
            data = (plan.get("_object_detail_receipts") or {}).get(context.object_id) if isinstance(plan, dict) else None
            if data is None:
                data = load_object_detail_material_receipt(estimate_id=context.estimate_id, object_id=context.object_id)
            st.session_state.pop('object_detail_front_preview', None)
            st.session_state.setdefault("approved_object_keys", set()).discard(context.object_id)
            _reconcile_saved_details(context.estimate_id, context.object_id, plan if isinstance(plan, dict) else {}, data,
                refresh_labor=any(edit.get("field") in {"object_quantity", "front_material", "sheet_material", "sheet_processing_route"} for edit in edits))
        result.update(
            **({"approved": False} if not preview else {}),
            rows=object_detail_view.material_preview_rows(data),
            self_cost=data["self_cost"],
            cost_quantity=data.get("cost_quantity", data.get("quantity", 1)),
            quantity=data["quantity"],
            labor_hours_overrides=data.get("labor_hours_overrides", {}),
            labor_block_hours=data.get("labor_block_hours", {}),
            part_coating=data.get('part_coating'),
            solid_wood=data.get('solid_wood'),
            reference_lists=[],
            labor=data.get("labor"),
            subcontracted_work=data.get("subcontracted_work", {}),
            additional_catalog=next((s.get("additional_catalog") for s in data.get("sections", ()) if s.get("key")=="material"),None),
            cost_policy=data.get("cost_policy"),
        )
        if any(edit.get("field") == "sheet_processing_route" for edit in edits):
            from screens.estimation_labor_v1 import _route_content_html, _panel_saw_row_html
            from use_cases.estimation_labor_v1 import labor_work_metrics
            state = next((value for identity, value in st.session_state.get("labor_v1_comparisons", {}).items()
                          if identity[2:] == (context.estimate_id, context.object_id)), None)
            if state and state.get("status") == "ready":
                work = labor_work_metrics(
                    state, quantity=data.get("cost_quantity", data.get("quantity", 1)), overrides=data.get("labor_hours_overrides"),
                )
                result["sheet_processing_html"] = _route_content_html(state["result"], work=work,
                    service=result["subcontracted_work"].get("sheet-processing"))
                result["panel_saw_html"] = _panel_saw_row_html(state['result'], work['sheet-processing'])
                result["sheet_processing_route"] = state["result"].get("selected_route")
        audit = data.get("part_coating")
        if audit is not None:
            from screens.estimation_labor_v1 import _coating_row, coating_controls_html
            from use_cases.estimation_labor_v1 import labor_pay_metrics
            service = result["subcontracted_work"].get("part-coating")
            result["coating_controls_html"] = coating_controls_html(audit, service)
            coating_rate = data.get('labor_hourly_rate') or 100
            result["coating_route_html"] = _coating_row(audit, labor_pay_metrics(
                result["labor_block_hours"].get("part-coating"), hourly_rate=coating_rate),
                service=service, hourly_rate=coating_rate)
        if (data.get("overhead") or {}).get("status") == "ready":
            result["overhead_html"] = object_detail_view.overhead_section_html({
                **data["overhead"], "run_id": context.run_id, "estimate_id": context.estimate_id,
                "object_id": context.object_id,
            })
        if any(edit.get("field") in {"front_material", "sheet_material", "material_excluded", "additional_material", "sheet_processing_route", "part_coating_route"} or str(edit.get("lineId", "")).startswith(("__sheet_scope__:", "__purchase_scope__:")) for edit in edits):
            section = data["sections"][0]
            result["material_rows_html"] = object_detail_view.material_rows_html(section["rows"])
            result["front_panels"] = section.get("front_panels", [])
        result["timing"] = {
            "validation": round((submitted - started) * 1000),
            "pricing": round((published - submitted) * 1000),
            "receipt": round((perf_counter() - published) * 1000),
        }
    except ValueError as exc:
        report_runtime_failure("object_detail.save." + phase, exc, estimate_id=context.estimate_id,
                               object_id=context.object_id, rfq_run_id=context.run_id)
        result["error"] = str(exc)
        result["error_phase"] = phase
    except Exception as exc:
        _LOG.exception("Could not save material edits for estimate %s at %s", context.estimate_id, phase)
        report_runtime_failure("object_detail.save." + phase, exc, estimate_id=context.estimate_id,
                               object_id=context.object_id, rfq_run_id=context.run_id)
        result["error"] = "Save failed. Your changes are retained."
        result["error_phase"] = phase
    results[key] = result
    st.rerun(scope="fragment")


def _consume_pending_object_detail_edit() -> bool:
    pending = st.session_state.pop("object_detail_pending_edit", None)
    if not pending:
        return False
    estimate_id = str(pending.get("estimate_id") or "")
    object_id = str(pending.get("object_id") or "")
    apply_object_detail_line_edit(
        estimate_id=estimate_id,
        object_id=object_id,
        line_id=str(pending.get("line_id") or ""),
        field=str(pending.get("field") or ""),
        value=str(pending.get("value") or ""),
    )
    invalidate_object_detail_cache(estimate_id)
    _mark_objects_estimation_dirty(estimate_id)
    return True


def _consume_pending_object_detail_snapshot() -> bool:
    pending = st.session_state.pop("object_detail_pending_snapshot", None)
    if not pending:
        return False
    estimate_id = str(pending.get("estimate_id") or "")
    object_id = str(pending.get("object_id") or "")
    try:
        edits = json.loads(str(pending.get("snapshot") or "[]"))
    except json.JSONDecodeError:
        edits = []
    apply_object_detail_snapshot(
        estimate_id=estimate_id,
        object_id=object_id,
        run_id=str(st.session_state.get("current_run_id") or ""),
        edits=edits if isinstance(edits, list) else [],
    )
    invalidate_object_detail_cache(estimate_id)
    _mark_objects_estimation_dirty(estimate_id)
    return bool(edits)


def _merge_detail_receipt(base: dict, receipt: dict, *, approved: bool) -> dict:
    incoming = {section["key"]: section for section in receipt.get("sections", [])}
    sections = [{**section, **incoming.pop(section["key"], {})} for section in base.get("sections", [])]
    sections.extend(incoming.values())
    return {**base, **receipt, "approved": approved, "sections": sections,
            "self_cost": {**base.get("self_cost", {}), **receipt.get("self_cost", {})}}


def _reconcile_saved_details(estimate_id: str, object_id: str, plan: dict, receipt: dict, *, refresh_labor: bool = False) -> None:
    """Prepare only committed dependencies during Save, before Changes saved."""
    from screens.estimation_labor_v1 import _calculate, _load_overhead_context

    cache = st.session_state.setdefault("object_detail_data_cache", {})
    receipts = {**(plan.get("_object_detail_receipts") or {}), object_id: receipt}
    comparisons = st.session_state.setdefault("labor_v1_comparisons", {})
    pricing_was_dirty = (estimate_id in st.session_state.get('objects_estimation_cache_dirty',set())
                         or estimate_id in st.session_state.get('objects_estimation_pricing_dirty',set()))
    # A post-write view/read failure must leave Project reconcilable, never
    # expose an old Done row as though the edited configuration were confirmed.
    st.session_state.setdefault("objects_estimation_cache_dirty", set()).add(estimate_id)
    project = st.session_state.get("objects_estimation_data_cache", {}).get(estimate_id)
    if project:
        st.session_state.objects_estimation_data_cache[estimate_id] = {**project, "rows": [
            {**row, "reviewed": bool(receipts[str(row.get("object_key"))].get("approved", False))}
            if str(row.get("object_key")) in receipts else row for row in project.get("rows", ())]}
    for oid, saved in receipts.items():
        key = (estimate_id, oid)
        base = cache.get(key)
        if base:
            cache[key] = _merge_detail_receipt(base, saved, approved=bool(saved.get("approved", False)))
        # A pre-Save in-flight snapshot must never overwrite the committed one.
        st.session_state.setdefault("object_detail_prefetch_futures", {}).pop(key, None)
        st.session_state.setdefault("object_detail_prefetch_failed", set()).discard(key)
        identities = [identity for identity in comparisons if identity[2:] == key]
        for identity in identities if refresh_labor else ():
            previous = comparisons.pop(identity)
            client = get_supabase_client()
            current = _calculate(client, identity=identity, parallel_reads=True, plan=plan)
            current["overhead_context"] = (previous["overhead_context"] if "overhead_context" in previous
                else _load_overhead_context(client, identity[0], parallel_reads=True))
            comparisons[identity] = current
    st.session_state.setdefault("object_detail_data_cache_dirty", set()).discard(estimate_id)
    project = st.session_state.get("objects_estimation_data_cache", {}).get(estimate_id)
    if project:
        refreshed = project_from_committed_object_receipts(project, receipts, plan) if not pricing_was_dirty else None
        if refreshed is None:
            # Older/incomplete receipts retain the existing canonical recovery.
            refreshed = refresh_objects_estimation_prices(estimate_id, project, refresh_inputs=True,
                parallel_reads=True, company_id=project.get("company_id"))
        st.session_state.objects_estimation_data_cache[estimate_id] = refreshed
        st.session_state.setdefault("objects_estimation_cache_dirty", set()).discard(estimate_id)
        st.session_state.setdefault("objects_estimation_pricing_dirty", set()).discard(estimate_id)
    else:
        st.session_state.setdefault("objects_estimation_cache_dirty", set()).add(estimate_id)


def _prepare_approved_return(estimate_id: str, object_id: str, approval: dict) -> None:
    """Reconcile an acknowledged confirmation without pricing or preparation."""
    cache = st.session_state.setdefault("object_detail_data_cache", {})
    key = (estimate_id, object_id)
    canonical = approval.get("object") or {}
    st.session_state.setdefault("object_detail_prefetch_futures", {}).pop(key, None)
    st.session_state.pop("object_detail_approval_error", None)
    if key in cache:
        cache[key] = {**cache[key], "approved": True,
                      **({"updated_at": canonical["updated_at"]} if canonical.get("updated_at") else {})}
    project = st.session_state.get("objects_estimation_data_cache", {}).get(estimate_id)
    if project:
        st.session_state.objects_estimation_data_cache[estimate_id] = {**project, "rows": [
            {**row, "reviewed": True} if str(row.get("object_key")) == object_id else row
            for row in project.get("rows", ())]}


def _approve_current_object_and_return(
    *, estimate_id: str, object_id: str, run_id: str | None = None,
    object_key: str | None = None, recalculate: bool = False,
) -> None:
    started = perf_counter()
    phases = {}
    try:
        user_id = str(st.session_state.get("auth_user_id") or "")
        client = get_supabase_client() if user_id else None
        edits = fetch_rfq_object_detail_draft(client, user_id=user_id,
                    estimate_id=estimate_id, object_id=object_id) if user_id else []
        phases["draft_ms"] = (perf_counter() - started) * 1000
        if edits:
            # Restored legacy drafts still use their existing delta Save path.
            # Never confirm or discard the draft before that save completes.
            saved = apply_object_detail_snapshot(
                estimate_id=estimate_id, object_id=object_id,
                run_id=str(run_id or st.session_state.get("current_run_id") or ""),
                edits=edits, approve=False)
            if not saved:
                st.session_state.object_detail_approval_error = (
                    "Saving the updated material quantities. Approve once the totals are ready.")
                return
            receipt = load_object_detail_material_receipt(estimate_id=estimate_id, object_id=object_id)
            _reconcile_saved_details(estimate_id, object_id, {}, receipt)
            delete_rfq_object_detail_draft(client, user_id=user_id,
                                          estimate_id=estimate_id, object_id=object_id)
        cached = st.session_state.get("object_detail_data_cache", {}).get((estimate_id, object_id), {})
        if cached.get("approved") and not recalculate:
            approval = {"costs_changed": False, "approved": True}
        else:
            approval = approve_object_estimate(estimate_id=estimate_id, object_id=object_id,
                **({"expected_updated_at": cached["updated_at"]} if cached.get("updated_at") else {}))
        phases["write_ms"] = (perf_counter() - started) * 1000 - phases["draft_ms"]
    except Exception as exc:
        _LOG.exception("Could not approve object %s in estimate %s", object_id, estimate_id)
        report_runtime_failure("object_detail.approve", exc, estimate_id=estimate_id, object_id=object_id)
        st.session_state.object_detail_approval_error = (str(exc) if isinstance(exc, ValueError)
            else "Could not approve the object. Please try again.")
        return
    prepared = perf_counter()
    try:
        _prepare_approved_return(estimate_id, object_id, approval if isinstance(approval, dict) else {})
    except Exception as exc:
        # The approval write succeeded. Keep canonical refresh/retry semantics.
        _LOG.exception("Approval saved; could not prepare Project for %s", estimate_id)
        report_runtime_failure("object_detail.approve_return", exc, estimate_id=estimate_id, object_id=object_id)
        _mark_objects_estimation_dirty(estimate_id)
    phases["return_prepare_ms"] = (perf_counter() - prepared) * 1000
    st.session_state["_runtime_completed_action"] = {
        "action": "approve_object", "status": "ok", "phase_durations_ms": phases,
        "duration_ms": (perf_counter() - started) * 1000}
    st.session_state.setdefault("approved_object_keys", set()).add(object_key or object_id)
    st.session_state.screen = "objects"


def _mark_objects_estimation_dirty(estimate_id: str) -> None:
    if not estimate_id:
        return
    invalidate_object_detail_cache(estimate_id)
    st.session_state.setdefault("objects_estimation_cache_dirty", set()).add(estimate_id)
