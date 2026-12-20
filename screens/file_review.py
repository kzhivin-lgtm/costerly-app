from __future__ import annotations

from use_cases.object_names import object_display_name

from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
import html
import json
import re
from pathlib import Path
import time
from typing import Callable

import streamlit as st
import streamlit.components.v1 as components

from observability.runtime import report_runtime_failure
from state.session import set_screen
from state.session import get_company_id
from styles.file_review import apply_file_review_css
from ui.js_guards import (
    install_workflow_header_alignment_guard,
)
from ui.layout import render_post_upload_header
from ui.screen_transition import (
    FILE_REVIEW_MARKER_ID,
)
from use_cases.estimation import build_estimate_id
from use_cases.estimation_progress import set_object_progress
from use_cases.latest_estimate import load_latest_estimate_route_for_run
from use_cases.rfq_processing import (
    FileReviewNameConflict,
    load_file_review_data,
    load_file_review_document_identity_publication,
    load_file_review_naming_publication,
    load_file_review_preview_publication,
    record_file_review_first_render,
    save_file_review_object_name,
    save_file_review_run_metadata,
)
from use_cases.estimation_artifacts import evidence_signed_url
from use_cases.estimation_originals import (
    load_estimation_original,
    stored_original_from_metadata,
)
from db.supabase_client import get_supabase_client
from use_cases.project_suggestions import load_project_suggestions, matching_project, canonical_key, confirmed_partner_name


_RUN_METADATA_LABELS = {
    "project_name": "Project name",
    "partner": "Partner",
    "client": "Client",
}


_SOURCE_RESTORE_EXECUTOR = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="file-review-source",
)


def _escape(value: object) -> str:
    """Return escaped text for compact HTML card rendering."""
    if value is None or value == "":
        return "—"
    return html.escape(str(value))


def _list_html(items: list[str], *, class_name: str) -> str:
    """Render a plain bullet list for review-card text sections."""
    if not items:
        return f'<div class="{class_name}">No major missing information detected.</div>'

    list_items = "".join(f"<li>{_escape(item)}</li>" for item in items)
    return f'<ul class="{class_name}">{list_items}</ul>'


def _metadata_rows_html(run: dict[str, object]) -> str:
    """Render the compact technical metadata rows."""
    rows = [
        ("File name", run.get("file_name")),
        ("Pages detected", run.get("pages_detected")),
        ("Author", run.get("author")),
        ("Document date", run.get("document_date")),
        ("File quality", run.get("file_quality")),
        ("Run ID", run.get("run_id")),
        ("Status", run.get("status")),
    ]

    return "".join(
        '<div class="file-review-meta-row">'
        f'<div class="file-review-meta-key">{_escape(key)}</div>'
        f'<div class="file-review-meta-value">{_escape(value)}</div>'
        '</div>'
        for key, value in rows
    )


def _object_id(item: dict[str, object]) -> str:
    """Return the stable File Review object key used by edits and seed rows."""
    return str(item.get("object_id") or item.get("name") or "object")


def _default_object_edit(item: dict[str, object]) -> dict[str, object]:
    """Build the editable state shape for one detected object."""
    return {
        "name": item.get("name") or "",
        "expected_name": item.get("name") or "",
        "quantity": item.get("quantity") or "1",
        "ignored": False,
    }


def _ensure_object_edit(object_id: str, item: dict[str, object]) -> dict[str, object]:
    """Return mutable edit state for a detected object in the current session."""
    edits = st.session_state.setdefault("file_review_object_edits", {})
    if object_id not in edits:
        edits[object_id] = _default_object_edit(item)
    return edits[object_id]


def _metadata_display_value(field: str, value: object) -> str:
    """Capitalize missing identity only in the editable projection."""
    text = str(value or "unknown").strip() or "unknown"
    return "Unknown" if text.casefold() == "unknown" else text


def _sync_run_metadata_state(run_id: str, run: dict[str, object]) -> None:
    """Keep editable project metadata scoped to one RFQ run."""
    if st.session_state.get("file_review_run_metadata_run_id") == run_id:
        # Streamlit may retain an empty widget acknowledgement while this
        # screen is unmounted. Empty project metadata is never a valid saved
        # value, so restore the durable review snapshot before returning.
        edits = st.session_state.get("file_review_run_metadata")
        if not isinstance(edits, dict):
            edits = {}
            st.session_state.file_review_run_metadata = edits
        for field in _RUN_METADATA_LABELS:
            if not str(edits.get(field) or "").strip():
                edits[field] = str(run.get(field) or "unknown").strip() or "unknown"
        return
    for field in _RUN_METADATA_LABELS:
        st.session_state.pop(f"file_review_run_metadata.{field}", None)
    st.session_state.file_review_run_metadata_run_id = run_id
    st.session_state.file_review_run_metadata = {
        field: str(run.get(field) or "unknown").strip() or "unknown"
        for field in _RUN_METADATA_LABELS
    }
    st.session_state.file_review_metadata_save_error = None


def _suggestions_catalog(run_id):
    company_id = str(get_company_id() or '')
    scope = company_id + ':' + str(run_id)
    cache = st.session_state.setdefault('file_review_suggestion_catalogs', {})
    if scope not in cache:
        try:
            cache[scope] = load_project_suggestions(get_supabase_client(), company_id)
        except Exception as exc:
            report_runtime_failure('file_review.suggestions', exc, rfq_run_id=run_id)
            cache[scope] = {'company_id':company_id, 'organizations':[], 'projects':[], 'unavailable':True}
    return cache[scope]


def _install_metadata_input_runtime():
    source = (Path(__file__).parents[1] / 'ui/file_review_autocomplete.js').read_text()
    with st.container(key='file_review_metadata_runtime'):
        components.html('<script>' + source + '</script>', height=0, width=0)


def _commit_run_metadata(run_id: str, field: str, widget_key: str) -> None:
    """Persist an edit without navigating on a late widget acknowledgement.

    Streamlit can deliver an unmounted field's value with a Project fragment
    refresh. Navigation belongs to the action buttons, not field callbacks.
    """
    edits = st.session_state.setdefault("file_review_run_metadata", {})
    previous_value = str(edits.get(field) or "unknown")
    submitted_value = str(st.session_state.get(widget_key) or "").strip()
    if not submitted_value:
        st.session_state[widget_key] = _metadata_display_value(field, previous_value)
        st.session_state.file_review_metadata_save_error = None
        return

    if submitted_value == _metadata_display_value(field, previous_value):
        st.session_state[widget_key] = submitted_value
        st.session_state.file_review_metadata_save_error = None
        return

    company_id = str(get_company_id() or '')
    catalog = st.session_state.get('file_review_suggestion_catalogs', {}).get(company_id + ':' + str(run_id), {})
    auto_key = f"file_review_autofilled_client.{run_id}"
    if field == 'partner':
        exact = [row for row in catalog.get('organizations', []) if canonical_key(row['name']) == canonical_key(submitted_value)]
        if len(exact) == 1:
            submitted_value = exact[0]['name']
    if field == 'client':
        submitted_value = next((row['name'] for row in catalog.get('clients', [])
                                if canonical_key(row['name']) == canonical_key(submitted_value)), submitted_value)
    values = {field: submitted_value}
    bound_project = None
    if field in {'partner', 'project_name'}:
        identity = {**edits, **values}
        bound_project = matching_project(catalog, partner=identity.get('partner'), project=identity.get('project_name'))
        if bound_project and field == 'project_name':
            values[field] = bound_project['name']
        if not canonical_key(edits.get('client')) or st.session_state.get(auto_key) == edits.get('client'):
            default_client = (bound_project or {}).get('client_name')
            if default_client or st.session_state.get(auto_key):
                values['client'] = default_client or 'unknown'
    try:
        saved = save_file_review_run_metadata(run_id=run_id, values=values)
    except Exception as exc:
        st.session_state[widget_key] = _metadata_display_value(field, previous_value)
        st.session_state.file_review_metadata_save_error = str(exc)
    else:
        edits.update(saved)
        for changed_field, saved_value in saved.items():
            st.session_state[f"file_review_run_metadata.{changed_field}"] = _metadata_display_value(changed_field, saved_value)
        if field == 'client':
            st.session_state.pop(auto_key, None)
        elif 'client' in saved:
            st.session_state[auto_key] = saved['client']
        selections = st.session_state.setdefault('file_review_selected_projects', {})
        if field in {'partner', 'project_name'}:
            selections.pop(str(run_id), None)
            if bound_project:
                selections[str(run_id)] = {'company_id':company_id, 'project_id':bound_project['project_id'],
                    'project_name':edits.get('project_name'), 'partner':edits.get('partner')}
        cache = st.session_state.setdefault("file_review_data_cache", {})
        data = cache.get(run_id)
        if isinstance(data, dict) and isinstance(data.get("run"), dict):
            data["run"].update(saved)
        # Metadata widgets rerun only their fragment. Keep the already prepared
        # Continue snapshot current without reloading/rebuilding the estimate.
        for key in ("objects_estimation_launch_plan", "objects_navigation_ready"):
            prepared = st.session_state.get(key)
            if not isinstance(prepared, dict) or str(prepared.get("run_id") or "") != str(run_id):
                continue
            if key == "objects_estimation_launch_plan":
                prepared.setdefault("metadata_values", {}).update(saved)
            state = prepared.get("screen_state", prepared)
            if isinstance(state, dict) and isinstance(state.get("data"), dict):
                state["data"].update(saved)
                if 'partner' in saved:
                    state["data"]["design_partner"] = saved['partner']
            estimate_id = str(prepared.get("estimate_id") or "")
            cached = st.session_state.get("objects_estimation_data_cache", {}).get(estimate_id)
            if isinstance(cached, dict):
                cached.update(saved)
                if 'partner' in saved:
                    cached["design_partner"] = saved['partner']
            from ui.objects_workflow import invalidate_proposal
            if estimate_id:
                invalidate_proposal(estimate_id)
        st.session_state.file_review_metadata_save_error = None


def _run_metadata_snapshot() -> dict[str, str]:
    """Return the current File Review metadata draft for Continue."""
    edits = st.session_state.get("file_review_run_metadata") or {}
    return {
        field: str(
            st.session_state.get(f"file_review_run_metadata.{field}")
            or edits.get(field)
            or ""
        ).strip()
        for field in _RUN_METADATA_LABELS
    }


def _accept_object_name_projection(run_id: str, object_id: str, name: str) -> None:
    """Project the canonical name into this run's working views, never issued data."""
    affected=set()
    current=str(st.session_state.get('current_estimate_id') or '')
    def project(data, estimate_id):
        for row in (data or {}).get('rows') or []:
            if str(row.get('object_key'))==object_id and row.get('name')!=name:
                row['name']=name
                if estimate_id:affected.add(estimate_id)
    cache=st.session_state.get('objects_estimation_data_cache',{})
    for eid,data in cache.items():
        if str(data.get('run_id') or '')==run_id:
            project(data,str(eid))
    for key in ('objects_estimation_launch_plan','objects_navigation_ready'):
        prepared=st.session_state.get(key)
        if not isinstance(prepared,dict) or prepared.get('run_id')!=run_id:continue
        eid=str(prepared.get('estimate_id') or '')
        prepared.get('object_edits',{}).get(object_id,{}).update(name=name,expected_name=name)
        state=prepared.get('screen_state',prepared)
        project(state.get('data') if isinstance(state,dict) else {},eid)
    if str(st.session_state.get('current_run_id') or '')==run_id:
        for row in st.session_state.get('objects_estimation_seed_rows') or []:
            if str(row.get('object_key',row.get('object_id')) or '')==object_id:
                field='object_name' if 'object_name' in row else 'name'
                if row.get(field)!=name:
                    row[field]=name
                    if current:affected.add(current)
    from ui.objects_workflow import invalidate_proposal
    from state.session import invalidate_object_detail_cache
    for eid in affected:
        st.session_state.setdefault('objects_estimation_pricing_dirty',set()).add(eid)
        invalidate_proposal(eid);invalidate_object_detail_cache(eid)


def _commit_object_name(run_id: str, object_id: str, widget_key: str) -> None:
    """Save a name on Enter/blur without changing the active screen."""
    edits = st.session_state.setdefault("file_review_object_edits", {})
    edit = edits.setdefault(object_id, {})
    previous_name = str(edit.get("name") or "")
    expected_name = str(edit.get("expected_name") or previous_name)
    submitted_name = str(st.session_state.get(widget_key) or "").strip()

    # Publishing deferred Naming replaces a widget value after its original
    # browser input has already been rendered. Streamlit can subsequently send
    # that former value as an on_change event. It is an acknowledgement of the
    # automatic replacement, not an edit, and must never restore a placeholder.
    stale_echoes_key = f"file_review_deferred_name_echoes.{run_id}"
    stale_echoes = st.session_state.get(stale_echoes_key)
    stale_echo = stale_echoes.get(object_id) if isinstance(stale_echoes, dict) else None
    if (
        isinstance(stale_echo, dict)
        and submitted_name in {str(stale_echo.get("stale_name") or ""), object_display_name(stale_echo.get("stale_name"))}
        and expected_name == str(stale_echo.get("published_name") or "")
    ):
        published_name = str(stale_echo["published_name"])
        edit["name"] = published_name
        edit["expected_name"] = published_name
        st.session_state[widget_key] = object_display_name(published_name)
        stale_echoes.pop(object_id, None)
        if not stale_echoes:
            st.session_state.pop(stale_echoes_key, None)
        st.session_state.file_review_name_save_error = None
        return
    if isinstance(stale_echoes, dict) and stale_echo is not None:
        # The one protected echo has either been consumed above or the user has
        # supplied a distinct real edit. Do not suppress later user intent.
        stale_echoes.pop(object_id, None)
        if not stale_echoes:
            st.session_state.pop(stale_echoes_key, None)

    # A Streamlit widget can briefly report an empty value while its previous
    # screen is unmounted. Empty is never a valid user edit, so retain the
    # canonical File Review value instead of sending a destructive save.
    if submitted_name == object_display_name(previous_name):
        st.session_state[widget_key] = object_display_name(previous_name)
        st.session_state.file_review_name_save_error = None
        return
    if not submitted_name:
        st.session_state[widget_key] = object_display_name(previous_name)
        st.session_state.file_review_name_save_error = None
        return

    try:
        saved_name = save_file_review_object_name(
            run_id=run_id,
            object_id=object_id,
            object_name=submitted_name,
            expected_name=expected_name,
        )
    except FileReviewNameConflict as exc:
        latest_name = str(exc.current_name or previous_name)
        if latest_name!=previous_name:
            _accept_object_name_projection(run_id,object_id,latest_name)
        edit["name"] = latest_name
        edit["expected_name"] = latest_name
        st.session_state[widget_key] = object_display_name(latest_name)
        cache = st.session_state.setdefault("file_review_data_cache", {})
        data = cache.get(run_id)
        if isinstance(data, dict):
            for item in data.get("objects") or []:
                if _object_id(item) == object_id:
                    item["name"] = latest_name
                    break
        st.session_state.file_review_name_save_error = (
            "Name changed while this card was open. The latest saved name was retained."
        )
    except Exception as exc:
        st.session_state[widget_key] = object_display_name(previous_name)
        st.session_state.file_review_name_save_error = str(exc)
    else:
        if saved_name!=previous_name:
            _accept_object_name_projection(run_id,object_id,saved_name)
        edit["name"] = saved_name
        edit["expected_name"] = saved_name
        cache = st.session_state.setdefault("file_review_data_cache", {})
        data = cache.get(run_id)
        if isinstance(data, dict):
            for item in data.get("objects") or []:
                if _object_id(item) == object_id:
                    item["name"] = saved_name
                    break
        st.session_state[widget_key] = object_display_name(saved_name)
        st.session_state.file_review_name_save_error = None



def _timing_html(timings: dict[str, object] | None) -> str:
    if not timings:
        return ""

    def seconds(key: str) -> str:
        try:
            return f"{float(timings.get(key) or 0):.1f}s"
        except (TypeError, ValueError):
            return "—"

    def total_lap() -> str:
        try:
            actual = round(float(timings.get("total_seconds") or 0))
        except (TypeError, ValueError):
            return "—"
        return f"{actual}s"

    def token_cost() -> str:
        try:
            completed = timings.get("full_cost")
            if completed is not None:
                return f"TC2 {float(completed):.3f}"
            value = float(timings.get("detection_cost", timings.get("token_cost")))
        except (TypeError, ValueError):
            return "TC1 unavailable"
        return f"TC1 {value:.3f}"

    naming_html = ""
    try:
        naming_status = str(timings.get("naming_status") or "")
        if naming_status == "pending":
            naming_html = '<span>Naming <strong>pending</strong></span>'
        elif float(timings.get("naming_seconds") or 0) > 0:
            naming_html = f'<span>Naming <strong>{seconds("naming_seconds")}</strong></span>'
    except (TypeError, ValueError):
        pass

    return (
        '<div class="file-review-timing-row">'
        f'<span>OCR <strong>{seconds("ocr_seconds")}</strong></span>'
        f'<span>Detection <strong>{seconds("detection_seconds")}</strong></span>'
        f'{naming_html}'
        f'<span>Total lap <strong data-costerly-total-lap>{total_lap()}</strong></span>'
        f'<span><strong>{token_cost()}</strong></span>'
        '</div>'
    )


def _merged_timings(
    in_session: object, persisted: object,
) -> dict[str, object] | None:
    """Prefer the live cycle values, but never hide completed async timing."""
    if not isinstance(in_session, dict) and not isinstance(persisted, dict):
        return None
    result = dict(persisted) if isinstance(persisted, dict) else {}
    if isinstance(in_session, dict):
        result.update(in_session)
    try:
        persisted_naming = float((persisted or {}).get("naming_seconds") or 0)
        session_naming = float((in_session or {}).get("naming_seconds") or 0)
        result["naming_seconds"] = max(persisted_naming, session_naming)
    except (AttributeError, TypeError, ValueError):
        pass
    for key in ("token_cost", "detection_cost", "full_cost"):
        try:
            persisted_cost = float((persisted or {}).get(key) or 0)
            session_cost = float((in_session or {}).get(key) or 0)
            result[key] = max(persisted_cost, session_cost) or None
        except (AttributeError, TypeError, ValueError):
            pass
    if (in_session or {}).get("naming_status"):
        result["naming_status"] = (in_session or {})["naming_status"]
    return result


def _review_card_metadata_html(run: dict[str, object]) -> str:
    """Build the static metadata portion below the live timing placeholder."""
    return (
        '<details class="file-review-meta-details">'
        '<summary class="file-review-meta-summary">'
        '<span class="file-review-meta-title">Metadata</span>'
        '</summary>'
        '<div class="file-review-meta-table">'
        f'{_metadata_rows_html(run)}'
        '</div>'
        '</details>'
    )


def _publish_persisted_document_identity(
    run_id: str,
    result: dict[str, object],
) -> bool:
    """Apply durable identity fields before this fragment renders its widgets."""
    status = str(result.get("status") or "pending")
    if status == "pending":
        return False

    _mark_deferred_work_complete(run_id, "document_identity")
    if status != "succeeded":
        st.session_state[f"file_review_document_identity_terminal.{run_id}"] = str(
            result.get("error") or "Document identity did not complete."
        )
        return True

    metadata = result.get("metadata")
    if not isinstance(metadata, dict):
        return True
    cache = st.session_state.setdefault("file_review_data_cache", {})
    data = cache.get(run_id)
    if not isinstance(data, dict) or not isinstance(data.get("run"), dict):
        return True
    run = data["run"]
    edits = st.session_state.setdefault("file_review_run_metadata", {})
    for field in _RUN_METADATA_LABELS:
        value = str(metadata.get(field) or "unknown").strip() or "unknown"
        run[field] = value
        edits[field] = value
        # This runs before the corresponding text_input is created inside this
        # fragment, so Streamlit accepts the replacement without a full rerun.
        st.session_state[f"file_review_run_metadata.{field}"] = _metadata_display_value(field, value)
    return True


def _sync_durable_document_identity_once(run_id: str) -> None:
    """Cover restored File Review sessions without a perpetual metadata read."""
    synced_key = f"file_review_document_identity_cache_synced.{run_id}"
    if st.session_state.get(synced_key):
        return
    result = _deferred_publication(run_id, "document_identity", load_file_review_document_identity_publication)
    if str(result.get("status") or "pending") == "pending":
        return
    _publish_persisted_document_identity(run_id, result)
    _mark_deferred_work_complete(run_id, "document_identity")
    st.session_state[synced_key] = True


def _awaiting_label(run_id: str, task: str, value: str) -> bool:
    work = st.session_state.get("file_review_deferred_work") or {}
    if work.get("run_id") != run_id or not work.get(task):
        return False
    if task == "document_identity":
        return value.strip().casefold() in ("", "unknown")
    return bool(re.fullmatch(r"Object\s+\d+", value.strip(), re.I))


def _render_file_review_metadata_inputs(
    run_id: str, *, refresh_identity: bool = True,
) -> None:
    """Render editable metadata and publish title-block results in place."""
    if refresh_identity:
        work = st.session_state.get("file_review_deferred_work")
        if isinstance(work, dict) and work.get("run_id") == run_id and work.get("document_identity"):
            published = _publish_persisted_document_identity(
                run_id,
                _deferred_publication(run_id, "document_identity", load_file_review_document_identity_publication),
            )
            if published:
                _mark_deferred_work_complete(run_id, "document_identity")
        else:
            _sync_durable_document_identity_once(run_id)

    data = st.session_state.setdefault("file_review_data_cache", {}).get(run_id)
    run = data.get("run") if isinstance(data, dict) else None
    if not isinstance(run, dict):
        return
    _sync_run_metadata_state(run_id, run)
    edits = st.session_state.file_review_run_metadata
    partner_attempt = f"file_review_partner_reconciled.{run_id}"
    if canonical_key(edits.get("partner")) and not st.session_state.get(partner_attempt):
        catalog = _suggestions_catalog(run_id)
        if not catalog.get("unavailable"):
            original = edits["partner"]
            suggested = confirmed_partner_name(catalog, original)
            st.session_state[partner_attempt] = True
            if suggested != original:
                widget_key = "file_review_run_metadata.partner"
                st.session_state[widget_key] = suggested
                _commit_run_metadata(run_id, "partner", widget_key)
    if not canonical_key(edits.get('client')):
        catalog = _suggestions_catalog(run_id)
        project = matching_project(catalog, partner=edits.get('partner'), project=edits.get('project_name'))
        default_client = (project or {}).get('client_name')
        attempt = (edits.get('partner'), edits.get('project_name'), default_client)
        attempt_key = f"file_review_client_prefill_attempt.{run_id}"
        if default_client and st.session_state.get(attempt_key) != attempt:
            st.session_state[attempt_key] = attempt
            widget_key = "file_review_run_metadata.client"
            st.session_state[widget_key] = default_client
            _commit_run_metadata(run_id, 'client', widget_key)
            if edits.get('client') == default_client:
                st.session_state[f"file_review_autofilled_client.{run_id}"] = default_client
    for field, label in _RUN_METADATA_LABELS.items():
        with st.container(
            key=f"file_review_metadata_row_{field}",
            horizontal=True, gap=16, vertical_alignment="center",
        ):
            with st.container(width=192):
                pending = _awaiting_label(run_id, "document_identity", str(edits.get(field) or ""))
                waiting = ' data-working="true"' if pending else ''
                st.html(f'<div class="file-review-label"{waiting}>{_escape(label)}:</div>')
            widget_key = f"file_review_run_metadata.{field}"
            canonical_value = _metadata_display_value(
                field, st.session_state.file_review_run_metadata.get(field),
            )
            # Retain canonical rehydration for late empty acknowledgements.
            # Unknown is display-only, never a newly created counterparty.
            if widget_key not in st.session_state or not str(
                st.session_state.get(widget_key) or ""
            ).strip() or (
                canonical_value == "Unknown" and st.session_state.get(widget_key) == "unknown"
            ):
                st.session_state[widget_key] = canonical_value
            st.text_input(
                label, key=widget_key, max_chars=240, autocomplete="off",
                on_change=_commit_run_metadata,
                args=(run_id, field, widget_key),
                label_visibility="collapsed",
            )


def _render_review_card(
    *,
    run_id: str,
    timings: dict[str, object] | None,
    refresh_identity: bool = True,
) -> None:
    """Render editable project metadata inside the established summary card."""
    catalog = _suggestions_catalog(run_id)
    payload = {key: value for key, value in catalog.items() if key != 'clients'}
    payload.update(run_id=str(run_id),
                   partner=(st.session_state.get('file_review_run_metadata') or {}).get('partner'))
    with st.container(border=True):
        st.markdown(
            '<span class="file-review-summary-card-marker" '
            f'data-file-review-run-id="{html.escape(run_id)}" '
            f'data-file-review-suggestions="{html.escape(json.dumps(payload, ensure_ascii=False), quote=True)}" '
            'aria-hidden="true"></span>',
            unsafe_allow_html=True,
        )
        _render_file_review_metadata_inputs(
            run_id,
            refresh_identity=refresh_identity,
        )
        if catalog.get('unavailable'):
            st.error('Could not load Partner/Project suggestions. You can enter a name manually or reload to try again.')
        data = st.session_state.file_review_data_cache[run_id]
        with st.container(key="file_review_summary_footer", gap=12):
            st.html(_review_card_metadata_html(data["run"]))
            timing_slot = st.empty()
            timing_slot.html(_timing_html(timings))
            st.session_state[f"file_review_timing_slot.{run_id}"] = timing_slot


def _refresh_live_timing_row(run_id: str) -> None:
    """Replace one timing placeholder from the existing deferred-work fragment.

    The placeholder is created in the summary card outside the fragment. An
    ``st.empty`` slot replaces its single child on every fragment refresh, so
    the row stays in the card without accumulating elements or rerunning the
    whole page.
    """
    timing_slot = st.session_state.get(f"file_review_timing_slot.{run_id}")
    if timing_slot is None:
        return
    data = st.session_state.setdefault("file_review_data_cache", {}).get(run_id)
    persisted = data.get("timings") if isinstance(data, dict) else None
    timing_slot.html(
        _timing_html(_merged_timings(st.session_state.get("current_agent_timings"), persisted)),
    )


def _mark_objects_launch_plan_stale() -> None:
    """Force the next File Review render to prepare the edited destination."""
    st.session_state.objects_estimation_launch_plan = None


def _toggle_object_ignored(object_id: str) -> None:
    """Apply Ignore before the next readiness bundle is built."""
    edits = st.session_state.setdefault("file_review_object_edits", {})
    edit = edits.setdefault(object_id, {})
    edit["ignored"] = not bool(edit.get("ignored"))
    _mark_objects_launch_plan_stale()


def _render_object_card(item: dict[str, object]) -> None:
    """Render one detected object card with real editable Streamlit controls."""
    object_id = _object_id(item)
    edit_key = f"file_review_object_edits.{object_id}"
    edit = _ensure_object_edit(object_id, item)

    with st.container(border=True):
        st.markdown(
            '<span class="file-review-object-card-marker" aria-hidden="true" '
            'style="display:none!important;width:0;height:0;overflow:hidden;">&#8203;</span>',
            unsafe_allow_html=True,
        )
        row = st.container(
            key=f"file_review_object_row_{object_id}",
            horizontal=True, gap=16, vertical_alignment="center",
        )
        card_preview = row.container(width=145)
        card_main = row.container(key=f"file_review_object_main_{object_id}", gap=16)
        preview_ref = item.get("preview_ref")
        preview_html = '<div class="file-review-preview-placeholder"><span></span></div>'
        if isinstance(preview_ref, str):
            preview_url = evidence_signed_url(
                client=get_supabase_client(), storage_ref=preview_ref,
                company_id=get_company_id(),
            )
            if preview_url:
                preview_html = (
                    '<div class="file-review-preview-box">'
                    f'<img src="{html.escape(preview_url, quote=True)}" alt="Object preview">'
                    '</div>'
                )
        elif item.get("preview_pending"):
            preview_html = (
                '<div class="file-review-preview-placeholder" aria-label="Preview is preparing">'
                '<span class="file-review-preview-spinner"></span>'
                '</div>'
            )
        pending = _awaiting_label(
            str(st.session_state.get("current_run_id") or ""), "naming", str(edit.get("name") or ""),
        )
        waiting = ' data-working="true"' if pending else ''
        card_preview.html(f'<div class="file-review-preview-slot"{waiting}>{preview_html}</div>')

        name_slot = card_main

        name_widget_key = f"{edit_key}.name"
        canonical_name = str(edit.get("name") or "")
        current_widget_name = str(st.session_state.get(name_widget_key) or "")
        if name_widget_key not in st.session_state or (
            canonical_name and not current_widget_name.strip()
        ):
            st.session_state[name_widget_key] = object_display_name(canonical_name)
        name_slot.text_input(
            "Object name",
            key=name_widget_key,
            # The canonical draft outlives this mounted screen. Native session
            # persistence also rehydrates its frontend on return, rather than
            # remounting an empty default while the Python value is retained.
            persist_state="session",
            on_change=_commit_object_name,
            args=(
                str(st.session_state.get("current_run_id") or ""),
                object_id,
                name_widget_key,
            ),
            label_visibility="collapsed",
        )
        with name_slot.container(horizontal=True, gap=16, vertical_alignment="bottom"):
            with st.container(width=96, gap=8):
                quantity_label_class = " file-review-top-label-warning" if item.get("review_required") else ""
                st.html(
                    '<div class="file-review-top-label file-review-top-label-center'
                    f'{quantity_label_class}">QTY</div>',
                )
                edit["quantity"] = st.text_input(
                    "QTY", value=str(edit.get("quantity") or "1"),
                    key=f"{edit_key}.quantity",
                    on_change=_mark_objects_launch_plan_stale,
                    label_visibility="collapsed",
                )
            st.button(
                "IGNORE", key=f"{edit_key}.ignore", width=144, type="secondary",
                on_click=_toggle_object_ignored, args=(object_id,),
            )
            st.button(
                "ADD DETAILS", key=f"{edit_key}.details", width=144,
                type="secondary", disabled=True,
            )

        if edit.get("ignored"):
            st.markdown(
                '<div class="file-review-native-ignored">THIS OBJECT WILL BE SKIPPED DURING ESTIMATION</div>',
                unsafe_allow_html=True,
            )

def _sync_object_edit_state(run_id: str, objects: list[dict[str, object]]) -> None:
    """Keep File Review edits scoped to the current RFQ run."""
    if st.session_state.get("file_review_object_edits_run_id") != run_id:
        st.session_state.file_review_object_edits = {}
        st.session_state.file_review_object_edits_run_id = run_id
        st.session_state.file_review_saved_ignored_object_ids = set()
        st.session_state.file_review_initial_object_names = {}

    edits = st.session_state.setdefault("file_review_object_edits", {})
    initial_names = st.session_state.setdefault("file_review_initial_object_names", {})
    active_object_ids = {_object_id(item) for item in objects}

    for object_id in list(edits.keys()):
        if object_id not in active_object_ids:
            del edits[object_id]
            initial_names.pop(object_id, None)

    for item in objects:
        object_id = _object_id(item)
        initial_names.setdefault(object_id, str(item.get("name") or ""))
        edit = edits.get(object_id)
        if not isinstance(edit, dict):
            continue
        if not str(edit.get("name") or "").strip():
            recovered_name = str(
                edit.get("expected_name") or item.get("name") or ""
            ).strip()
            if recovered_name:
                edit["name"] = recovered_name
                edit["expected_name"] = recovered_name
        if not str(edit.get("quantity") or "").strip():
            edit["quantity"] = str(item.get("quantity") or "1")


def _load_file_review_screen_data(run_id: str) -> dict[str, object]:
    """Load File Review data from session cache first, then Supabase."""
    cache = st.session_state.setdefault("file_review_data_cache", {})
    if run_id not in cache:
        cache[run_id] = load_file_review_data(run_id)
    return cache[run_id]


def _publish_persisted_naming(
    run_id: str, result: dict[str, object], *, allow_refresh: bool = False,
) -> bool:
    """Apply one durable Naming publication without reloading File Review."""
    status = str(result.get("status") or "pending")
    if status == "pending":
        return False

    published_key = f"file_review_naming_published.{run_id}"
    if st.session_state.get(published_key) and not allow_refresh:
        return False
    st.session_state[published_key] = True

    timings = st.session_state.get("current_agent_timings")
    if isinstance(timings, dict):
        timings["naming_seconds"] = float(result.get("naming_seconds") or 0)
        timings["naming_status"] = status

    if status != "succeeded":
        st.session_state[f"file_review_naming_terminal.{run_id}"] = str(
            result.get("error") or "Naming did not complete."
        )
        return True

    names = result.get("names") or {}
    if not isinstance(names, dict):
        return True
    edits = st.session_state.get("file_review_object_edits") or {}
    manual_pending = {oid for oid, edit in edits.items()
                      if isinstance(edit, dict) and "expected_name" in edit
                      and str(edit.get("name") or "") != str(edit.get("expected_name") or "")}
    for object_id, new_name in names.items():
        if new_name and object_id not in manual_pending:
            _accept_object_name_projection(run_id, str(object_id), str(new_name))
    cache = st.session_state.setdefault("file_review_data_cache", {})
    data = cache.get(run_id)
    if isinstance(data, dict):
        edits = st.session_state.setdefault("file_review_object_edits", {})
        initial_names = st.session_state.setdefault("file_review_initial_object_names", {})
        stale_echoes = st.session_state.setdefault(
            f"file_review_deferred_name_echoes.{run_id}",
            {},
        )
        for item in data.get("objects") or []:
            object_id = _object_id(item)
            new_name = str(names.get(object_id) or "")
            if not new_name:
                continue
            initial_name = str(initial_names.get(object_id) or item.get("name") or "")
            edit = edits.get(object_id)
            if isinstance(edit, dict) and str(edit.get("name") or "") == initial_name:
                edit["name"] = new_name
                edit["expected_name"] = new_name
                widget_key = f"file_review_object_edits.{object_id}.name"
                if st.session_state.get(widget_key) in {initial_name,object_display_name(initial_name)}:
                    stale_echoes[object_id] = {
                        "stale_name": initial_name,
                        "published_name": new_name,
                    }
                    st.session_state[widget_key] = object_display_name(new_name)
            item["name"] = new_name

    if isinstance(timings, dict):
        naming_cost = result.get("token_cost")
        if naming_cost is not None:
            try:
                timings["full_cost"] = round(
                    float(timings.get("detection_cost", timings.get("token_cost")) or 0)
                    + float(naming_cost),
                    6,
                )
            except (TypeError, ValueError):
                pass
    return True


def _deferred_publication(run_id: str, kind: str, loader: Callable) -> dict[str, object]:
    """Do not query storage for a result our own worker has not finished yet.

    Terminal reads remain canonical, preserving concurrent manual names and CAS.
    Restored/foreign runs retain the durable path. The existing fragment owns
    refresh frequency; this adds no poll or worker.
    """
    work = st.session_state.get("file_review_deferred_work")
    future = st.session_state.get(f"current_{kind}_future")
    if (isinstance(work, dict) and work.get("run_id") == run_id
            and work.get(kind) and isinstance(future, Future) and not future.done()):
        return {"status": "pending"}
    return loader(run_id)


def _sync_durable_naming_once(run_id: str) -> None:
    """Refresh a restored review cache from the durable naming result once.

    Processing already publishes Naming asynchronously. This small read covers
    an existing session cache after a server-side correction or a restored
    review, without introducing a recurring database poll.
    """
    synced_key = f"file_review_naming_cache_synced.{run_id}"
    if st.session_state.get(synced_key):
        return
    result = _deferred_publication(run_id, "naming", load_file_review_naming_publication)
    if str(result.get("status") or "pending") == "pending":
        return
    _publish_persisted_naming(run_id, result, allow_refresh=True)
    _mark_deferred_work_complete(run_id, "naming")
    st.session_state[synced_key] = True


def _sync_last_estimate_publications(run_id: str, company_id: str) -> None:
    """Read independent restore publications together, then publish on this thread.

    One accepted Last Estimate or owned document restore owns this read join. No worker
    touches session state or widgets; both reads retain their ownership checks.
    Processing and prepared Back keep their existing read paths.
    """
    reads = {}
    for kind, loader, prefix in (
        ("naming", load_file_review_naming_publication, "file_review_naming_cache_synced"),
        ("document_identity", load_file_review_document_identity_publication,
         "file_review_document_identity_cache_synced"),
    ):
        future = st.session_state.get(f"current_{kind}_future")
        work = st.session_state.get("file_review_deferred_work") or {}
        local_pending = (work.get("run_id") == run_id and work.get(kind)
                         and isinstance(future, Future) and not future.done())
        if not st.session_state.get(f"{prefix}.{run_id}") and not local_pending:
            reads[kind] = (loader, prefix)
    if not reads:
        return
    client = get_supabase_client()
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="last-estimate-publication") as pool:
        pending = {kind: pool.submit(loader, run_id, client=client, company_id=company_id)
                   for kind, (loader, _prefix) in reads.items()}
        results = {kind: future.result() for kind, future in pending.items()}
    for kind, result in results.items():
        if str(result.get("status") or "pending") == "pending":
            continue
        if kind == "naming":
            _publish_persisted_naming(run_id, result, allow_refresh=True)
        else:
            _publish_persisted_document_identity(run_id, result)
        _mark_deferred_work_complete(run_id, kind)
        st.session_state[f"{reads[kind][1]}.{run_id}"] = True


def _collect_completed_previews() -> dict[str, object] | None:
    future = st.session_state.get("current_preview_future")
    if not isinstance(future, Future) or not future.done():
        return None
    try:
        result = dict(future.result() or {})
        timings = st.session_state.get("current_agent_timings")
        if isinstance(timings, dict):
            timings["preview_seconds"] = float(result.get("duration_seconds") or 0)
    except Exception as exc:
        result = {"status": "failed", "error": type(exc).__name__}
    st.session_state.current_preview_future = None
    return result


def _mark_deferred_work_complete(run_id: str, work_type: str) -> None:
    work = st.session_state.get("file_review_deferred_work")
    if isinstance(work, dict) and work.get("run_id") == run_id:
        work[work_type] = False


def _has_deferred_work(run_id: str) -> bool:
    work = st.session_state.get("file_review_deferred_work")
    return bool(
        isinstance(work, dict)
        and work.get("run_id") == run_id
        and (work.get("naming") or work.get("preview"))
    )


def _publish_persisted_preview(run_id: str, result: dict[str, object]) -> bool:
    """Publish one durable Preview result and stop its File Review poll."""
    status = str(result.get("status") or "pending")
    if status == "pending":
        return False

    published_key = f"file_review_preview_published.{run_id}"
    if st.session_state.get(published_key):
        _mark_deferred_work_complete(run_id, "preview")
        return False
    st.session_state[published_key] = True
    _mark_deferred_work_complete(run_id, "preview")

    timings = st.session_state.get("current_agent_timings")
    if isinstance(timings, dict):
        timings["preview_seconds"] = float(result.get("preview_seconds") or result.get("duration_seconds") or 0)

    cache = st.session_state.setdefault("file_review_data_cache", {})
    cache.pop(run_id, None)
    if status != "succeeded":
        st.session_state[f"file_review_preview_terminal.{run_id}"] = status
    return True


def _publish_deferred_file_review_work(run_id: str) -> None:
    """Persist terminal Naming and Preview work without rerunning the app."""
    work = st.session_state.get("file_review_deferred_work") or {}
    if work.get("run_id") != run_id:
        return
    if work.get("naming"):
        naming_result = _deferred_publication(run_id, "naming", load_file_review_naming_publication)
        if _publish_persisted_naming(run_id, naming_result):
            _mark_deferred_work_complete(run_id, "naming")
    if work.get("preview"):
        local_preview_result = _collect_completed_previews()
        preview_result = local_preview_result or _deferred_publication(run_id, "preview", load_file_review_preview_publication)
        _publish_persisted_preview(run_id, preview_result)
    # The enclosing fragment renders from the session cache on its next poll.
    # Do not issue an app rerun here: that briefly unmounts the global
    # navigation rail while Streamlit reconciles File Review.


def _render_file_review_dynamic_content(
    run_id: str, *, refresh_deferred_work: bool = True,
) -> None:
    """Render object cards from the stable File Review snapshot."""
    # Naming updates a keyed text input. It must complete before this fragment
    # creates that input, otherwise Streamlit rejects the session-state write.
    # Preview publication also invalidates the cached object snapshot, so load
    # the cards only after either terminal artifact is published.
    if refresh_deferred_work and _has_deferred_work(run_id):
        _publish_deferred_file_review_work(run_id)
    _refresh_live_timing_row(run_id)

    try:
        data = _load_file_review_screen_data(run_id)
    except Exception as exc:
        st.error(f"Could not refresh File Review data: {exc}")
        return

    preview_terminal_status = st.session_state.get(f"file_review_preview_terminal.{run_id}")
    if preview_terminal_status:
        for item in data.get("objects") or []:
            if isinstance(item, dict) and not item.get("preview_ref"):
                item["preview_pending"] = False

    _sync_object_edit_state(run_id, data["objects"])

    name_save_error = st.session_state.get("file_review_name_save_error")
    if name_save_error:
        st.error(f"Could not save object name: {name_save_error}")
    naming_terminal_error = st.session_state.get(f"file_review_naming_terminal.{run_id}")
    if naming_terminal_error:
        st.error(f"Naming did not complete: {naming_terminal_error}")
    metadata_save_error = st.session_state.get("file_review_metadata_save_error")
    if metadata_save_error:
        st.error(f"Could not save project details: {metadata_save_error}")

    handoff = st.session_state.get("file_review_handoff_timing") or {}
    token = handoff.get("processing_token") if handoff.get("run_id") == run_id else None
    st.markdown(
        (
            f'<h1 class="file-review-detected-title" data-review-ready="{html.escape(str(run_id))}" '
            f'data-processing-run-token="{html.escape(str(token or ""))}">'
            f'Detected Objects: {len(data["objects"])}'
            "</h1>"
        ),
        unsafe_allow_html=True,
    )
    for item in data["objects"]:
        _render_object_card(item)
    _render_missing_object_search()


@st.fragment(run_every=2.0)
def _poll_file_review_deferred_work(run_id: str) -> None:
    """Poll off-screen only while work is pending, then make one full refresh.

    The visible widgets stay outside the polling fragment. This prevents the
    former two-second remount of metadata, object cards and timing rows.
    """
    # A fragment timer can outlive a click by one Streamlit event turn. It
    # must never request a File Review rerun after its user has entered
    # Objects, otherwise the two routes race and expose partial old DOM.
    if st.session_state.get("screen") != "file_review":
        return

    source_future = st.session_state.get(_source_restore_future_key(run_id))
    if isinstance(source_future, Future) and source_future.done():
        # The primary button lives outside this fragment. One full rerun turns
        # a completed private-source read into an enabled, fully prepared
        # Continue action without remounting widgets every polling interval.
        st.rerun(scope="app")

    work = st.session_state.get("file_review_deferred_work")
    if not isinstance(work, dict) or work.get("run_id") != run_id:
        return

    terminal = False
    if work.get("naming"):
        terminal = (
            str(_deferred_publication(run_id, "naming", load_file_review_naming_publication).get("status") or "pending")
            != "pending"
        )
    if not terminal and work.get("document_identity"):
        terminal = (
            str(_deferred_publication(run_id, "document_identity", load_file_review_document_identity_publication).get("status") or "pending")
            != "pending"
        )
    if not terminal and work.get("preview"):
        terminal = (
            str(_deferred_publication(run_id, "preview", load_file_review_preview_publication).get("status") or "pending")
            != "pending"
        )
    if terminal:
        st.rerun(scope="app")


def _file_review_edits_changed(
    objects: list[dict[str, object]],
    object_edits: dict[str, dict[str, object]],
) -> bool:
    """Return whether File Review edits differ from the loaded object snapshot."""
    objects_by_id = {_object_id(item): item for item in objects}

    for object_id, edit in object_edits.items():
        item = objects_by_id.get(str(object_id))
        if item is None:
            return True

        original_name = str(item.get("name") or "").strip()
        original_quantity = str(item.get("quantity") or "1").strip()
        edited_name = str(edit.get("name") or "").strip()
        edited_quantity = str(edit.get("quantity") or "1").strip()

        if edited_name != original_name:
            return True
        if edited_quantity != original_quantity:
            return True
        saved_ignored_ids = st.session_state.get("file_review_saved_ignored_object_ids", set())
        if bool(edit.get("ignored")) != (str(object_id) in saved_ignored_ids):
            return True

    return False


def _objects_estimation_seed_rows(
    objects: list[dict[str, object]],
    object_edits: dict[str, dict[str, object]],
    ignored_object_ids: set[str],
    *, markup_percent: float | None = 30,
) -> list[dict[str, object]]:
    """Build the immediate Objects screen rows from the reviewed object snapshot."""
    rows = []
    for item in objects:
        object_id = _object_id(item)
        if object_id in ignored_object_ids:
            continue

        edit = object_edits.get(object_id, {})
        rows.append(
            {
                "object_key": object_id,
                "name": str(edit.get("name") or item.get("name") or "Untitled object"),
                "materials": "",
                "quantity": str(edit.get("quantity") or item.get("quantity") or "1"),
                "self_cost_unit": "pending",
                "status": "pending",
                "progress_percent": 0,
                "progress_updated_at": None,
                "sale_price_unit": None,
                "sale_price_total": None,
                "suggestion": f"suggested: SC + {markup_percent:g}%" if markup_percent is not None else "",
                "reviewed": False,
            }
        )

    return rows


def _render_missing_object_search() -> None:
    """Use the same native disabled secondary control as Add details."""
    with st.container(border=True, key="file_review_missing_card"):
        with st.container(horizontal=True, gap=16, vertical_alignment="center"):
            st.html('<div class="file-review-missing-title">Missing objects:</div>', width="content")
            st.button("SEARCH AGAIN", key="file_review_search_again", width=144, type="secondary", disabled=True)


def _render_file_review_header_only(render_header_controls: Callable[[], None] | None = None) -> None:
    """Render File Review header when full review data is unavailable."""
    render_post_upload_header(
        "File Review",
        marker_id=FILE_REVIEW_MARKER_ID,
        render_header_controls=render_header_controls,
    )


def _back_to_upload_button(*, clear_processing_error: bool = False) -> None:
    """Render the shared Back to Upload action for non-review states."""
    from state.session import reset_new_estimate_session, set_screen

    def return_to_upload() -> None:
        if clear_processing_error:
            reset_new_estimate_session(clear_upload_widget=True)
        set_screen("upload")

    st.button("Back to Upload", key="file_review_back_to_upload", type="secondary", on_click=return_to_upload)


def _back_to_upload_from_review() -> None:
    """Leave Upload with a route back to this exact File Review run."""
    run_id = str(st.session_state.get("current_run_id") or "").strip()
    if run_id:
        st.session_state.return_file_review_run_id = run_id
    set_screen("upload")


def _render_processing_error(
    message: object,
    render_header_controls: Callable[[], None] | None = None,
) -> None:
    """Render the File Review fallback when RFQ processing failed."""
    _render_file_review_header_only(render_header_controls)
    st.markdown(
        '<span class="file-review-processing-error-marker" aria-hidden="true"></span>',
        unsafe_allow_html=True,
    )
    st.error(f"RFQ processing failed: {message}")
    _back_to_upload_button(clear_processing_error=True)


def _render_load_error(
    message: object,
    render_header_controls: Callable[[], None] | None = None,
) -> None:
    """Render the File Review fallback when persisted RFQ data cannot load."""
    _render_file_review_header_only(render_header_controls)
    st.error(f"Could not load RFQ run from Supabase: {message}")


def _render_missing_run_state(render_header_controls: Callable[[], None] | None = None) -> None:
    """Render the File Review fallback when there is no processed RFQ run."""
    _render_file_review_header_only(render_header_controls)
    st.warning("No processed RFQ run found. Upload a file to start.")
    _back_to_upload_button()


def _record_first_file_review_render(run_id: str, company_id: str) -> None:
    """Queue one handoff marker, never waiting for diagnostics on the UI path."""
    timing = st.session_state.get("file_review_handoff_timing")
    if not isinstance(timing, dict) or timing.get("run_id") != run_id:
        return
    recorded_key = f"file_review_first_render_recorded.{run_id}"
    if st.session_state.get(recorded_key):
        return
    try:
        started_at = float(timing.get("started_at"))
    except (TypeError, ValueError):
        return
    elapsed = max(0.0, time.perf_counter() - started_at)
    st.session_state[recorded_key] = True
    timings = st.session_state.get("current_agent_timings")
    if isinstance(timings, dict):
        timings["processing_to_file_review_first_render_seconds"] = round(elapsed, 3)
    record_file_review_first_render(
        company_id=company_id,
        run_id=run_id,
        file_name=str(st.session_state.get("processed_file_name") or ""),
        processing_to_render_seconds=elapsed,
    )


def _consume_prepared_file_review_navigation(
    *, company_id: str, run_id: str,
) -> dict[str, object] | None:
    """Consume the in-session Objects back-navigation snapshot once.

    Returning without edits must not read the same File Review source again.
    This receipt is only honored for the exact company and run that created it;
    refresh and direct URLs still take the normal ownership and data path.
    """
    prepared = st.session_state.get("file_review_navigation_ready")
    if not isinstance(prepared, dict):
        return None
    if (
        str(prepared.get("company_id") or "") != str(company_id)
        or str(prepared.get("run_id") or "") != str(run_id)
    ):
        return None
    st.session_state.pop("file_review_navigation_ready", None)
    data = prepared.get("data")
    if not isinstance(data, dict):
        return None
    st.session_state.setdefault("file_review_data_cache", {})[run_id] = data
    return data


def render_file_review_screen(
    company_id: str,
    *,
    render_header_controls: Callable[[], None] | None = None,
) -> None:
    """Render File Review from the persisted detection result when available."""
    apply_file_review_css()

    processing_error = st.session_state.get("processing_error")
    if processing_error:
        _render_processing_error(processing_error, render_header_controls)
        return

    run_id = st.session_state.get("current_run_id")
    if not run_id:
        _render_missing_run_state(render_header_controls)
        return

    navigation = st.session_state.get("file_review_navigation_ready") or {}
    if not isinstance(navigation, dict):
        navigation = {}
    restore_reads = bool(
        (navigation.get("last_estimate") or navigation.get("restore_reads"))
        and str(navigation.get("company_id") or "") == str(company_id)
        and str(navigation.get("run_id") or "") == str(run_id)
    )
    prepared_data = _consume_prepared_file_review_navigation(
        company_id=company_id,
        run_id=str(run_id),
    )
    if prepared_data is not None:
        data = prepared_data
    else:
        try:
            data = _load_file_review_screen_data(run_id)
        except Exception as exc:
            _render_load_error(exc, render_header_controls)
            return

    if data["run"].get("detection_coverage_warning"):
        _render_file_review_header_only(render_header_controls)
        st.error("Detection could not verify every page of the PDF. Upload the PDF again")
        _back_to_upload_button()
        return

    _record_first_file_review_render(str(run_id), company_id)
    _sync_run_metadata_state(run_id, data["run"])
    # A retained File Review cache can predate deferred Naming.  Hydrate its
    # narrow, durable name snapshot before object edits and widgets are
    # initialized, so a stale blank browser value cannot compete with the
    # canonical saved name on a later Last Estimate restore.
    if restore_reads:
        _sync_last_estimate_publications(str(run_id), company_id)
    elif prepared_data is None:
        _sync_durable_naming_once(run_id)
    _sync_object_edit_state(run_id, data["objects"])
    saved_estimate_checked = _restore_saved_objects_route(
        company_id=company_id, run_id=str(run_id), objects=data["objects"],
    )
    with st.container():
        st.markdown(
            '<span class="file-review-title-card-shell-marker" aria-hidden="true"></span>',
            unsafe_allow_html=True,
        )
        render_post_upload_header(
            "File Review",
            marker_id=FILE_REVIEW_MARKER_ID,
            render_header_controls=render_header_controls,
        )
        _render_review_card(
            run_id=run_id,
            timings=_merged_timings(st.session_state.get("current_agent_timings"), data.get("timings")),
            refresh_identity=prepared_data is None,
        )
    install_workflow_header_alignment_guard()
    _install_metadata_input_runtime()

    _render_file_review_dynamic_content(
        run_id,
        refresh_deferred_work=prepared_data is None,
    )
    launch_plan = _prepare_objects_launch_plan(
        company_id=company_id,
        run_id=str(run_id),
        objects=data["objects"],
        source=data.get("source"),
        **({"calculation_source_ready": False} if data.get("calculation_source_ready") is False else {}),
        **({"parallel_reads": True} if restore_reads else {}),
    ) if saved_estimate_checked else None

    with st.container(key="file_review_actions"):
        col_back, col_next = st.columns(2, gap="small")

    col_back.button(
        "Back to Upload",
        type="secondary",
        use_container_width=True,
        on_click=_back_to_upload_from_review,
    )

    col_next.button(
        "CONTINUE TO PROJECT",
        type="primary",
        use_container_width=True,
        on_click=_continue_to_objects_estimation,
        kwargs={
            "company_id": company_id,
            "run_id": run_id,
        },
        disabled=launch_plan is None,
    )
    if launch_plan is None:
        source_error = st.session_state.get(_source_restore_error_key(str(run_id)))
        readiness_error = st.session_state.get(
            f"objects_estimation_readiness_error.{run_id}"
        )
        if readiness_error or source_error:
            st.markdown('<span data-costerly-file-review-blocked hidden></span>', unsafe_allow_html=True)
        st.caption(
            str(readiness_error or source_error)
            if readiness_error or source_error
            else "Project is restoring its source file. Please wait a moment."
        )

    from use_cases.labor9 import preview_enabled
    if preview_enabled():
        from screens.labor9_preview import render_preview
        render_preview(company_id, str(run_id), data)

    # This fragment can issue a full rerun when deferred work becomes terminal.
    # Keep it after the two terminal actions so that an interrupted File Review
    # render cannot leave a completed new run without any way to continue.
    _poll_file_review_deferred_work(run_id)



def _object_edits_snapshot() -> dict[str, dict[str, object]]:
    """Copy current File Review edits so async estimation cannot see later mutations."""
    object_edits = st.session_state.get("file_review_object_edits", {})
    return {str(object_id): dict(edit) for object_id, edit in object_edits.items()}


def _ignored_object_ids(object_edits: dict[str, dict[str, object]]) -> set[str]:
    """Return object ids intentionally skipped by the user on File Review."""
    return {str(object_id) for object_id, edit in object_edits.items() if edit.get("ignored")}


def _current_estimate_matches_run(run_id: str) -> bool:
    """Return whether the current estimate belongs to this RFQ run.

    Older sessions may have an estimate id that encodes the run id but missed
    `current_estimate_run_id`; normalize that session state here.
    """
    current_estimate_id = st.session_state.get("current_estimate_id")
    current_estimate_run_id = st.session_state.get("current_estimate_run_id")

    if current_estimate_id and current_estimate_run_id == run_id:
        return True

    if (
        current_estimate_id
        and current_estimate_run_id != run_id
        and str(current_estimate_id).startswith(f"{run_id}_estimate_")
    ):
        st.session_state.current_estimate_run_id = run_id
        return True

    return False


def _restore_saved_objects_route(
    *, company_id: str, run_id: str, objects: list[dict[str, object]],
) -> bool:
    """Resolve the saved estimate before deciding whether Continue can launch."""
    lookup_key = (company_id, run_id)
    if (
        _current_estimate_matches_run(run_id)
        or st.session_state.get("file_review_empty_estimate") == lookup_key
    ):
        return True
    try:
        route = load_latest_estimate_route_for_run(get_supabase_client(), company_id, run_id)
    except Exception as exc:
        report_runtime_failure("file_review.restore_saved_estimate", exc, rfq_run_id=run_id)
        st.session_state.objects_estimation_launch_plan = None
        st.session_state[f"objects_estimation_readiness_error.{run_id}"] = (
            "The saved estimate is temporarily unavailable. Reload this page to try again."
        )
        return False

    if route is None:
        st.session_state.file_review_empty_estimate = lookup_key
        return True

    st.session_state.current_estimate_id = route["estimate_id"]
    st.session_state.current_estimate_run_id = run_id
    saved_objects = set(route["object_ids"])
    if saved_objects:
        ignored = {_object_id(item) for item in objects} - saved_objects
        st.session_state.file_review_saved_ignored_object_ids = ignored
        for item in objects:
            object_id = _object_id(item)
            _ensure_object_edit(object_id, item)["ignored"] = object_id in ignored
    return True


def _current_estimate_is_reusable(run_id: str) -> bool:
    """Return whether this File Review still owns the same estimate.

    A live worker is part of the same estimate, not a reason to create another
    one.  In particular, a Back to File Review -> Continue round trip must
    resume the active estimate ID and its worker rather than enqueueing a
    duplicate calculation.
    """
    return _current_estimate_matches_run(run_id)


def _matching_estimation_launch_is_pending(
    *,
    company_id: str,
    run_id: str,
    estimate_id: str,
) -> bool:
    """Return whether Objects has an unconsumed launch for this exact estimate.

    The request exists for the short callback-to-first-render gap.  Keeping it
    intact matters if a user returns before Objects dispatches the worker.
    """
    request = st.session_state.get("objects_estimation_launch_request")
    return bool(
        isinstance(request, dict)
        and str(request.get("company_id") or "") == str(company_id)
        and str(request.get("run_id") or "") == str(run_id)
        and str(request.get("estimate_id") or "") == str(estimate_id)
    )


def _prepare_objects_estimation_seed(
    *,
    objects: list[dict[str, object]],
    object_edits: dict[str, dict[str, object]],
    ignored_object_ids: set[str],
    company_id: str | None = None,
) -> None:
    """Store immediate Project rows used before Supabase catches up."""
    st.session_state.file_review_ignored_object_ids = ignored_object_ids
    markup_percent = None
    if company_id:
        from db.repositories import fetch_company_overhead_settings
        import logging
        try:
            settings = fetch_company_overhead_settings(get_supabase_client(), company_id)
            markup_percent = float(settings.iloc[0].get('sale_price_markup_percent', 30)) if not settings.empty else 30
        except Exception:
            # Keep the first Project frame truthful if settings cannot be read.
            # The existing Project read will supply the current value on receipt.
            logging.getLogger(__name__).exception('Could not prepare Project pricing settings')
    st.session_state.objects_estimation_seed_rows = _objects_estimation_seed_rows(
        objects,
        object_edits,
        ignored_object_ids,
        markup_percent=markup_percent,
    )


def _sync_object_edits_from_widget_values(objects: list[dict[str, object]]) -> None:
    """Capture the latest browser widget values before a navigation callback.

    Streamlit invokes a button callback before the regular render body.  A
    quantity field changed immediately before Continue therefore lives in its
    widget key first, not necessarily in ``file_review_object_edits``.  The
    launch plan must take that accepted browser value, rather than the previous
    render's value.
    """
    edits = st.session_state.setdefault("file_review_object_edits", {})
    for item in objects:
        object_id = _object_id(item)
        edit = edits.setdefault(object_id, _default_object_edit(item))
        edit_key = f"file_review_object_edits.{object_id}"
        name_key = f"{edit_key}.name"
        quantity_key = f"{edit_key}.quantity"
        if name_key in st.session_state:
            widget_name = str(st.session_state.get(name_key) or "").strip()
            if widget_name and widget_name != object_display_name(edit.get("name")):
                edit["name"] = widget_name
        if quantity_key in st.session_state:
            edit["quantity"] = str(st.session_state.get(quantity_key) or "").strip()


def _source_bytes_cache_key(run_id: str) -> str:
    return f"file_review_source_bytes.{run_id}"


def _source_restore_future_key(run_id: str) -> str:
    return f"file_review_source_restore_future.{run_id}"


def _source_restore_error_key(run_id: str) -> str:
    return f"file_review_source_restore_error.{run_id}"


def _restore_file_review_source_bytes(
    *, company_id: str, source: dict[str, object],
) -> bytes:
    """Read and verify a private RFQ source outside the Streamlit render path."""
    stored = stored_original_from_metadata(source)
    if stored is None:
        raise ValueError("The RFQ source record is incomplete.")
    return load_estimation_original(
        client=get_supabase_client(), company_id=company_id, stored=stored,
    )


def _source_bytes_for_objects_plan(
    *, company_id: str,
    run_id: str,
    source: object,
) -> tuple[str, bytes] | None:
    """Return current source bytes or start one non-blocking durable restore."""
    file_name = str(st.session_state.get("uploaded_file_name") or "")
    file_bytes = st.session_state.get("uploaded_file_bytes")
    if file_name and isinstance(file_bytes, bytes):
        return file_name, file_bytes

    cached_bytes = st.session_state.get(_source_bytes_cache_key(run_id))
    run_data = st.session_state.get("file_review_data_cache", {}).get(run_id, {})
    run_name = str((run_data.get("run") or {}).get("file_name") or "")
    if run_name and isinstance(cached_bytes, bytes):
        return run_name, cached_bytes

    if not isinstance(source, dict):
        st.session_state[_source_restore_error_key(run_id)] = (
            "This historical RFQ has no durable source link. Upload it again to estimate it."
        )
        return None

    future_key = _source_restore_future_key(run_id)
    future = st.session_state.get(future_key)
    if isinstance(future, Future):
        if not future.done():
            return None
        try:
            restored = future.result()
        except Exception as exc:
            st.session_state[_source_restore_error_key(run_id)] = str(exc)
            return None
        finally:
            st.session_state.pop(future_key, None)
        st.session_state[_source_bytes_cache_key(run_id)] = restored
        st.session_state.pop(_source_restore_error_key(run_id), None)
        if run_name:
            return run_name, restored
        st.session_state[_source_restore_error_key(run_id)] = "The RFQ file name is unavailable."
        return None

    st.session_state[future_key] = _SOURCE_RESTORE_EXECUTOR.submit(
        _restore_file_review_source_bytes,
        company_id=company_id,
        source=dict(source),
    )
    return None


def _prepare_objects_launch_plan(
    *,
    company_id: str,
    run_id: str,
    objects: list[dict[str, object]],
    source: object = None,
    parallel_reads: bool = False,
    calculation_source_ready: bool | None = None,
) -> dict[str, object] | None:
    """Create the complete Objects readiness bundle used by the next screen.

    This is preparation, not Estimation.  New estimates prepare reviewed seed
    rows and source bytes. Reopened completed estimates resolve their durable
    rows and route tokens here. In both cases the callback only swaps a
    ready-made state and never does an additional read or plan build.
    """
    _sync_object_edits_from_widget_values(objects)
    object_edits = _object_edits_snapshot()
    ignored_object_ids = _ignored_object_ids(object_edits)
    edits_changed = _file_review_edits_changed(objects, object_edits)
    reuse_existing_estimate = bool(
        not edits_changed and _current_estimate_is_reusable(run_id)
    )
    estimate_id = (
        str(st.session_state.get("current_estimate_id"))
        if reuse_existing_estimate
        else build_estimate_id(run_id)
    )

    if reuse_existing_estimate:
        # A completed estimate needs no RFQ bytes.  A still-running estimate
        # also stays on this read-free path: use its existing seed rows while
        # its worker persists the durable shell in the background.
        from screens.objects import prepare_objects_navigation_state

        active_future = st.session_state.get("estimation_batch_future")
        active_worker = isinstance(active_future, Future)
        resume_seed_rows = [
            dict(row)
            for row in (st.session_state.get("objects_estimation_seed_rows") or [])
        ]
        launch_pending = _matching_estimation_launch_is_pending(
            company_id=company_id,
            run_id=run_id,
            estimate_id=estimate_id,
        )
        prepare_kwargs: dict[str, object] = {
            "company_id": company_id,
            "run_id": run_id,
            "estimate_id": estimate_id,
        }
        if parallel_reads:
            prepare_kwargs["parallel_reads"] = True
        if active_worker or launch_pending:
            # There is no durable shell during a worker/request handoff.  The
            # reviewed rows are the complete first paint in that short window.
            prepare_kwargs["seed_rows"] = resume_seed_rows
        screen_state = prepare_objects_navigation_state(**prepare_kwargs)
        if screen_state is None:
            st.session_state.objects_estimation_launch_plan = None
            st.session_state[f"objects_estimation_readiness_error.{run_id}"] = (
                "Project is refreshing its saved result. Please wait a moment."
            )
            return None
        file_name = None
        file_bytes = None
        seed_rows = resume_seed_rows if (active_worker or launch_pending) else []
    else:
        if calculation_source_ready is False:
            st.session_state.objects_estimation_launch_plan = None
            st.session_state[f"objects_estimation_readiness_error.{run_id}"] = (
                "The drawing evidence for estimation is incomplete. Go back to Upload and retry."
            )
            return None
        source_payload = _source_bytes_for_objects_plan(
            company_id=company_id,
            run_id=run_id,
            source=source,
        )
        if source_payload is None:
            st.session_state.objects_estimation_launch_plan = None
            return None
        file_name, file_bytes = source_payload
        _prepare_objects_estimation_seed(
            objects=objects,
            object_edits=object_edits,
            ignored_object_ids=ignored_object_ids,
            company_id=company_id,
        )
        seed_rows = [
            dict(row)
            for row in st.session_state.objects_estimation_seed_rows
        ]
        from screens.objects import prepare_objects_navigation_state

        screen_state = prepare_objects_navigation_state(
            company_id=company_id,
            run_id=run_id,
            estimate_id=estimate_id,
            seed_rows=seed_rows,
        )

    plan = {
        "company_id": company_id,
        "run_id": run_id,
        "estimate_id": estimate_id,
        "reuse_existing_estimate": reuse_existing_estimate,
        "file_name": str(file_name or ""),
        "file_bytes": file_bytes,
        "metadata_values": _run_metadata_snapshot(),
        "object_edits": object_edits,
        "ignored_object_ids": ignored_object_ids,
        "edits_changed": edits_changed,
        "seed_rows": seed_rows,
        "screen_state": screen_state,
    }
    st.session_state.objects_estimation_launch_plan = plan
    st.session_state.pop(f"objects_estimation_readiness_error.{run_id}", None)
    return plan


def _mark_objects_estimation_cache_dirty(estimate_id: object) -> None:
    if estimate_id:
        st.session_state.setdefault("objects_estimation_cache_dirty", set()).add(str(estimate_id))


def _capture_continue_names(plan: dict[str, object], run_id: str) -> dict[str, object]:
    """Capture the accepted widget values into the ready bundle, with no IO.

    Blur and Continue may arrive together, before the name callback commits.
    The existing new-estimate worker persists this snapshot before input creation;
    saved estimates queue a name-only write through the existing RFQ executor.
    """
    edits = st.session_state.setdefault("file_review_object_edits", {})
    captured = {oid: dict(edit) for oid, edit in (plan.get("object_edits") or {}).items()}
    pending = {}
    echoes = st.session_state.get(f"file_review_deferred_name_echoes.{run_id}") or {}
    for oid, old in captured.items():
        edit = edits.get(oid) or old
        expected = str(edit.get("expected_name", old.get("expected_name", old.get("name", ""))) or "")
        name = str(edit.get("name") or old.get("name") or "")
        value = str(st.session_state.get(f"file_review_object_edits.{oid}.name") or "").strip()
        echo = echoes.get(oid) or {}
        stale = value in {str(echo.get("stale_name") or ""), object_display_name(echo.get("stale_name"))} and expected == echo.get("published_name")
        if value and not stale and value != object_display_name(name):
            name = value
        if name and name != expected:
            captured[oid].update(name=name, expected_name=expected)
            edits.setdefault(oid, {}).update(name=name, expected_name=expected)
            pending[oid] = {"name": name, "expected_name": expected}
            _accept_object_name_projection(run_id, oid, name)
            for row in plan.get("seed_rows") or []:
                if str(row.get("object_key", row.get("object_id")) or "") == oid:
                    row["name"] = name
    if pending:
        plan["object_edits"] = captured
        plan["edits_changed"] = True
        if plan.get("reuse_existing_estimate"):
            st.session_state.objects_manual_name_request = {
                "company_id": plan["company_id"], "run_id": run_id,
                "estimate_id": plan["estimate_id"], "object_edits": pending,
            }
    return plan


def _continue_to_objects_estimation(
    *,
    company_id: str,
    run_id: str,
) -> None:
    """Swap to the already-prepared Objects state without rebuilding it."""
    action_started_at = time.perf_counter()
    phase_durations_ms: dict[str, float] = {}
    action_status = "ok"
    action_error_code: str | None = None

    def record_action() -> None:
        payload: dict[str, object] = {
            "action": "continue_to_objects",
            "status": action_status,
            "duration_ms": (time.perf_counter() - action_started_at) * 1000,
            "phase_durations_ms": phase_durations_ms,
        }
        if action_error_code:
            payload["error_code"] = action_error_code
        st.session_state._runtime_completed_action = payload

    plan = st.session_state.get("objects_estimation_launch_plan")
    if (
        not isinstance(plan, dict)
        or str(plan.get("company_id") or "") != str(company_id)
        or str(plan.get("run_id") or "") != str(run_id)
        or not isinstance(plan.get("screen_state"), dict)
    ):
        st.session_state.last_estimation_error = (
            "Project is still preparing its reviewed source. Please wait a moment."
        )
        action_status = "error"
        action_error_code = "launch_plan_unavailable"
        record_action()
        return

    plan = _capture_continue_names(plan, run_id)

    # Reopening an unchanged durable estimate remains a read path.  A newly
    # accepted snapshot, or one with File Review edits, receives a fresh shell
    # after Objects has painted its prepared seed rows.
    reuse_existing_estimate = bool(plan.get("reuse_existing_estimate"))
    estimate_id = str(plan.get("estimate_id") or "")
    if not estimate_id:
        st.session_state.last_estimation_error = "Project has no prepared estimate ID."
        action_status = "error"
        action_error_code = "prepared_estimate_id_missing"
        record_action()
        return
    st.session_state.current_estimate_id = estimate_id
    st.session_state.current_estimate_run_id = run_id
    st.session_state.current_object_id = None
    if reuse_existing_estimate:
        active_worker = isinstance(st.session_state.get("estimation_batch_future"), Future)
        launch_pending = _matching_estimation_launch_is_pending(
            company_id=company_id,
            run_id=run_id,
            estimate_id=estimate_id,
        )
        # Do not erase a request the first Objects render has not dispatched
        # yet.  Conversely, discard only a stale request for another estimate.
        if not launch_pending:
            st.session_state.objects_estimation_launch_request = None
        # `app.py` needs this receipt until the active worker creates its
        # durable estimate shell.  Clearing it on Back caused the ownership
        # error and left the same calculation stranded mid-progress.
        if not active_worker and not launch_pending:
            st.session_state.prepared_estimate_access = None
    else:
        st.session_state.approved_object_keys = set()
        st.session_state.last_estimation_result = None
        st.session_state.last_estimation_error = None
        from screens.labor9_preview import _allowed
        labor92 = None
        if (plan.get("seed_rows") and plan.get("file_bytes")
                and str(plan.get("file_name")).lower().endswith(".pdf")
                and _allowed(company_id, run_id)):
            labor92 = (st.session_state["auth_user_id"], tuple(row["object_key"] for row in plan["seed_rows"]))
        _mark_estimation_batch_started(estimate_id)
        st.session_state.objects_estimation_launch_request = {
            **plan,
            "estimate_id": estimate_id,
            "create_shell": True,
            **({"labor92":labor92} if labor92 else {}),
            "cycle_started_at": action_started_at,
        }
        # `app.py` may validate screen ownership before Objects gets its first
        # render. This record is session-local and exists only until the
        # background worker creates the durable estimate shell.
        st.session_state.prepared_estimate_access = {
            "estimate_id": estimate_id,
            "run_id": run_id,
            "company_id": company_id,
        }
    st.session_state.objects_navigation_ready = {
        "company_id": company_id,
        "run_id": run_id,
        "estimate_id": estimate_id,
        **dict(plan["screen_state"]),
    }
    st.session_state.objects_estimation_launch_plan = None
    _mark_objects_estimation_cache_dirty(estimate_id)

    st.session_state.screen = "objects"
    record_action()


def _mark_estimation_batch_started(estimate_id: str) -> None:
    """Seed the first visible row so the next screen does not flash all pending."""
    seed_rows = st.session_state.get("objects_estimation_seed_rows")
    if not seed_rows:
        return

    first_row = seed_rows[0]
    object_id = str(first_row.get("object_key") or "")
    if not object_id:
        return

    now = datetime.now(UTC).isoformat()
    first_row["status"] = "running"
    first_row["self_cost_unit"] = "1%"
    first_row["progress_percent"] = 1
    first_row["progress_updated_at"] = now
    set_object_progress(
        estimate_id=estimate_id,
        object_id=object_id,
        percent=1,
        status="running",
    )
