from __future__ import annotations

from uuid import uuid4

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


_APP_BOOT_ID = uuid4().hex

# A Streamlit widget callback runs before this script body. When a deployment
# replaces the Python process, the first header click can therefore set a new
# destination and then immediately lose it to the stale-session reset below.
# Preserve only destinations that do not depend on a transient workflow ID.
_DEPLOY_SAFE_NAVIGATION_SCREENS = frozenset({"upload", "account", "admin", "projects"})


def get_secret(name: str, default: str) -> str:
    try:
        return str(st.secrets.get(name, default))
    except StreamlitSecretNotFoundError:
        return default


def get_company_id() -> str:
    from state.company_auth import company_auth_enabled

    if company_auth_enabled():
        company_id = st.session_state.get("auth_company_id")
        if not company_id:
            raise PermissionError("Sign in to a company before using Costerly AI.")
        return str(company_id)
    return get_secret("COMPANY_ID", "001")


def init_state() -> None:
    if st.session_state.get("_app_boot_id") not in {None, _APP_BOOT_ID}:
        pending_screen = str(st.session_state.get("screen") or "")
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        if pending_screen in _DEPLOY_SAFE_NAVIGATION_SCREENS:
            st.session_state.screen = pending_screen

    st.session_state._app_boot_id = _APP_BOOT_ID

    if "screen" not in st.session_state:
        st.session_state.screen = "upload"

    if "current_run_id" not in st.session_state:
        st.session_state.current_run_id = None

    if "current_estimate_id" not in st.session_state:
        st.session_state.current_estimate_id = None

    if "current_estimate_run_id" not in st.session_state:
        st.session_state.current_estimate_run_id = None

    if "current_object_id" not in st.session_state:
        st.session_state.current_object_id = None

    if "uploaded_file_name" not in st.session_state:
        st.session_state.uploaded_file_name = None

    if "uploaded_file_bytes" not in st.session_state:
        st.session_state.uploaded_file_bytes = None

    if "rfq_upload_widget_generation" not in st.session_state:
        st.session_state.rfq_upload_widget_generation = 0

    if "processed_file_name" not in st.session_state:
        st.session_state.processed_file_name = None

    if "processing_error" not in st.session_state:
        st.session_state.processing_error = None

    if "current_agent_timings" not in st.session_state:
        st.session_state.current_agent_timings = None

    if "current_naming_future" not in st.session_state:
        st.session_state.current_naming_future = None

    if "current_naming_result" not in st.session_state:
        st.session_state.current_naming_result = None

    if "current_preview_future" not in st.session_state:
        st.session_state.current_preview_future = None

    if "current_document_identity_future" not in st.session_state:
        st.session_state.current_document_identity_future = None

    if "file_review_deferred_work" not in st.session_state:
        st.session_state.file_review_deferred_work = None

    if "last_estimation_error" not in st.session_state:
        st.session_state.last_estimation_error = None

    if "file_review_data_cache" not in st.session_state:
        st.session_state.file_review_data_cache = {}

    if "file_review_saved_ignored_object_ids" not in st.session_state:
        st.session_state.file_review_saved_ignored_object_ids = set()

    if "objects_estimation_data_cache" not in st.session_state:
        st.session_state.objects_estimation_data_cache = {}

    if "objects_estimation_cache_dirty" not in st.session_state:
        st.session_state.objects_estimation_cache_dirty = set()

    if "object_detail_data_cache" not in st.session_state:
        st.session_state.object_detail_data_cache = {}

    if "object_detail_data_cache_dirty" not in st.session_state:
        st.session_state.object_detail_data_cache_dirty = set()

    if "object_detail_prefetch_futures" not in st.session_state:
        st.session_state.object_detail_prefetch_futures = {}

    if "object_detail_prefetch_failed" not in st.session_state:
        st.session_state.object_detail_prefetch_failed = set()


def reset_new_estimate_session(*, clear_upload_widget: bool) -> None:
    """Remove every estimate-scoped session value before a new upload cycle.

    A new estimate is a new run even when its bytes and filename match a
    previous upload. Background work for the old run may finish independently,
    but it must no longer have a session-visible destination.
    """
    none_fields = (
        "return_file_review_run_id",
        "current_run_id",
        "current_estimate_id",
        "current_estimate_run_id",
        "current_object_id",
        "current_ocr_package",
        "current_agent_timings",
        "current_naming_future",
        "current_naming_result",
        "current_preview_future",
        "current_document_identity_future",
        "file_review_deferred_work",
        "processed_file_name",
        "processing_error",
        "estimation_batch_future",
        "objects_estimation_launch_plan",
        "objects_estimation_launch_request",
        "objects_navigation_ready",
        "file_review_navigation_ready",
        "file_review_empty_estimate",
        "prepared_estimate_access",
        "last_estimation_result",
        "last_estimation_error",
        "file_review_object_edits_run_id",
        "file_review_run_metadata_run_id",
        "file_review_name_save_error",
        "file_review_metadata_save_error",
        "objects_live_poll_estimate_id",
        "final_approval_error",
        "object_detail_approval_error",
        "object_detail_pending_edit",
        "object_detail_pending_snapshot",
        "object_detail_approve_after_edit",
    )
    # File Review is immutable enough for the lifetime of this browser session.
    # Keep only the review that the user has just left: `Last Estimate` then
    # returns immediately instead of fetching the same completed run again.
    previous_run_id = str(st.session_state.get("current_run_id") or "").strip()
    # Paid preview results and unconsumed requests never follow Last Estimate.
    st.session_state.pop("_labor91_preview", None)
    previous_review_cache = st.session_state.get("file_review_data_cache")
    retained_file_review_cache = (
        {previous_run_id: previous_review_cache[previous_run_id]}
        if previous_run_id
        and isinstance(previous_review_cache, dict)
        and previous_run_id in previous_review_cache
        else {}
    )
    previous_estimate_id = str(st.session_state.get("current_estimate_id") or "")
    project = st.session_state.get("objects_estimation_data_cache", {}).get(previous_estimate_id)
    worker = st.session_state.get("estimation_batch_future")
    retained_project_cache = (
        {previous_estimate_id: project}
        if project and str(project.get("run_id") or "") == previous_run_id
        and previous_estimate_id not in st.session_state.get("objects_estimation_cache_dirty", set())
        and not (worker is not None and not worker.done())
        and all(row.get("status") in {"completed", "review_required", "failed"} for row in project.get("rows", []))
        else {}
    )
    retained_object_ids = {
        str(item.get("object_id") or "")
        for item in (
            retained_file_review_cache.get(previous_run_id, {}).get("objects", [])
            if previous_run_id else []
        )
        if isinstance(item, dict) and str(item.get("object_id") or "")
    }

    for key in none_fields:
        st.session_state[key] = None

    for key in (
        "objects_estimation_seed_rows",
        "file_review_object_edits",
        "file_review_initial_object_names",
        "file_review_ignored_object_ids",
        "file_review_saved_ignored_object_ids",
        "file_review_run_metadata",
        "approved_object_keys",
        "workflow_route_tokens",
        "validated_workflow_access",
        "proposal_pdf_urls_by_estimate",
        "proposal_summary_urls_by_estimate",
        "file_review_suggestion_catalogs",
        "file_review_selected_projects",
        "objects_set_price_basis",
        "proposal_basis_by_estimate",
        "objects_confirmed_proposal_data",
        "proposal_first_download",
        "object_detail_material_edit_results",
    ):
        st.session_state.pop(key, None)

    st.session_state.uploaded_file_name = None
    st.session_state.uploaded_file_bytes = None
    st.session_state.file_review_data_cache = retained_file_review_cache
    st.session_state.objects_estimation_data_cache = retained_project_cache
    st.session_state.objects_estimation_pricing_dirty = set(retained_project_cache)
    st.session_state.objects_estimation_cache_dirty = set()
    st.session_state.object_detail_data_cache = {}
    st.session_state.object_detail_data_cache_dirty = set()
    st.session_state.object_detail_prefetch_futures = {}
    st.session_state.object_detail_prefetch_failed = set()

    for key in list(st.session_state):
        if str(key).startswith((
            "file_review_naming_published.",
            "file_review_naming_cache_synced.",
            "file_review_naming_terminal.",
            "file_review_deferred_name_echoes.",
            "file_review_preview_published.",
            "file_review_preview_terminal.",
            "file_review_source_bytes.",
            "file_review_source_restore_future.",
            "file_review_source_restore_error.",
        )):
            st.session_state.pop(key, None)
    # The File Review payload may be retained for an immediate Last Estimate,
    # but Streamlit widget values are not part of that immutable snapshot.  A
    # prior empty placeholder can otherwise fire after deferred Naming became
    # durable and race its canonical value.  The restored screen hydrates the
    # compact Naming publication before it creates these fresh widgets.
    for object_id in retained_object_ids:
        st.session_state.pop(f"file_review_object_edits.{object_id}.name", None)
    if clear_upload_widget:
        # A native file input does not reliably emit a new Streamlit value when
        # the same PDF is selected again. A new widget identity makes every
        # New Estimate or retry an actual upload cycle rather than a client-only
        # Processing shell.
        st.session_state.rfq_upload_widget_generation = (
            int(st.session_state.get("rfq_upload_widget_generation", 0)) + 1
        )
        st.session_state.pop("rfq_upload_input", None)


def set_screen(screen: str) -> None:
    """Change the active screen from a widget callback before the next render."""
    st.session_state.screen = screen


def invalidate_object_detail_cache(estimate_id: str) -> None:
    """Discard read-only Object Detail snapshots after estimate data changes."""
    estimate_key = str(estimate_id or "")
    if not estimate_key:
        return
    st.session_state.setdefault("object_detail_data_cache_dirty", set()).add(estimate_key)
    comparisons = st.session_state.get("labor_v1_comparisons", {})
    for key in list(comparisons):
        if key[2] == estimate_key:
            comparisons.pop(key, None)
    cache = st.session_state.setdefault("object_detail_data_cache", {})
    for key in list(cache):
        if isinstance(key, tuple) and key and key[0] == estimate_key:
            cache.pop(key, None)
    futures = st.session_state.setdefault("object_detail_prefetch_futures", {})
    for key in list(futures):
        if isinstance(key, tuple) and key and key[0] == estimate_key:
            # A running read is harmless, but its snapshot is no longer valid.
            futures.pop(key, None)
    failed_prefetches = st.session_state.setdefault("object_detail_prefetch_failed", set())
    failed_prefetches.difference_update(
        key for key in list(failed_prefetches)
        if isinstance(key, tuple) and key and key[0] == estimate_key
    )


def go_to(screen: str) -> None:
    """Change screens from non-widget control flow and rerun immediately."""
    set_screen(screen)
    st.rerun()
