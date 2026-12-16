from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import PackageNotFoundError, version as package_version
import platform
import time
from typing import Callable

_SCRIPT_STARTED_AT = time.perf_counter()

import streamlit as st

from config import get_optional_secret
from observability.runtime import (
    LABOR_BUILD_VERSION,
    configure_runtime_sink,
    emit_completed_action,
    new_runtime_trace,
    report_runtime_failure,
)
from state.session import init_state, get_company_id
from ui.screen_transition import screen_transition_marker_html
from ui.layout import render_invalid_invitation
from state.company_auth import (
    REGISTRATION_ERROR,
    company_auth_enabled,
    current_company_access,
    invalidate_company_access,
    invitation_from_url,
    render_account_control,
    render_company_account,
    render_company_setup,
    render_login_or_signup,
    render_password_reset,
    render_terms_acceptance,
    sync_browser_auth_session,
)
from state.legal_consent import (
    complete_pending_registration,
    legal_consent_enabled,
    pending_registration_for_user,
)
from db.company_access import assert_estimate_owned, assert_run_owned
from use_cases.retry import read_with_retry
from db.supabase_client import get_supabase_client
from db.workflow_routes import (
    ensure_workflow_route_token,
    resolve_workflow_route_token,
    workflow_route_key,
)
from styles.base import apply_base_css
from ui.js_guards import (
    clear_upload_processing_shell,
    retire_legacy_post_upload_transition_guard,
    scroll_parent_to_top,
    signal_app_ready_to_embed,
)
from ui.app_header import render_app_header
from ui.public_entry import redirect_core_entry
from use_cases.latest_estimate import (
    load_latest_estimate_route_for_run,
    load_latest_file_review_route,
)
from use_cases.platform_admin import (
    load_platform_access,
    record_authenticated_session_in_background,
    take_prefetched_header_access,
)


def _installed_version(distribution: str) -> str:
    try:
        return package_version(distribution)
    except PackageNotFoundError:
        return "unknown"


def _timed_call(callback, /, *args, **kwargs):
    """Return a synchronous call result together with its elapsed milliseconds."""
    started_at = time.perf_counter()
    result = callback(*args, **kwargs)
    return result, (time.perf_counter() - started_at) * 1000


def _header_client(trace):
    """Create the client used by the authenticated header and record its cost."""
    with trace.span("server.header_client_create"):
        return get_supabase_client()


_RUNTIME_VERSIONS = {
    "python_version": platform.python_version(),
    "streamlit_version": st.__version__,
    "supabase_version": _installed_version("supabase"),
}


st.set_page_config(
    page_title="costerly.ai",
    page_icon="🧾",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _workflow_route_token(
    *,
    company_id: str,
    scope: str,
    run_id: str,
    estimate_id: str | None = None,
    object_id: str | None = None,
) -> str:
    """Return a cached route token, allocating it once per Python session."""
    route_key = workflow_route_key(
        scope=scope,
        run_id=run_id,
        estimate_id=estimate_id,
        object_id=object_id,
    )
    cached = st.session_state.setdefault("workflow_route_tokens", {}).get(route_key)
    if cached:
        return str(cached)
    token = ensure_workflow_route_token(
        get_supabase_client(),
        company_id=company_id,
        scope=scope,
        run_id=run_id,
        estimate_id=estimate_id,
        object_id=object_id,
    )
    st.session_state.workflow_route_tokens[route_key] = token
    return token


def _remember_workflow_route_token(
    *,
    route_token: str,
    scope: str,
    run_id: str,
    estimate_id: str | None = None,
    object_id: str | None = None,
) -> None:
    route_key = workflow_route_key(
        scope=scope,
        run_id=run_id,
        estimate_id=estimate_id,
        object_id=object_id,
    )
    st.session_state.setdefault("workflow_route_tokens", {})[route_key] = route_token


def _is_prepared_estimate_pending(
    *, estimate_id: object, run_id: object, company_id: object,
) -> bool:
    """Allow only this session's just-accepted estimate through its shell gap."""
    pending = st.session_state.get("prepared_estimate_access")
    return bool(
        isinstance(pending, dict)
        and str(pending.get("estimate_id") or "") == str(estimate_id or "")
        and str(pending.get("run_id") or "") == str(run_id or "")
        and str(pending.get("company_id") or "") == str(company_id or "")
    )


def _workflow_access_cache_key(
    *,
    company_id: str,
    run_id: object,
    estimate_id: object = None,
) -> tuple[str, str, str]:
    """Return the session-only ownership receipt for an already checked route.

    A normal File Review -> Objects transition stays in one authenticated
    Streamlit session. Re-reading the same ownership rows before the target
    screen writes its first element leaves the prior screen visibly stale.
    This receipt is deliberately narrow: it is scoped to company, run and
    estimate, and direct/restored URLs still perform their normal validation.
    """
    return (
        str(company_id),
        str(run_id or ""),
        str(estimate_id or ""),
    )


def _remember_validated_workflow_access(
    *,
    company_id: str,
    run_id: object,
    estimate_id: object = None,
) -> None:
    if not run_id:
        return
    st.session_state.setdefault("validated_workflow_access", set()).add(
        _workflow_access_cache_key(
            company_id=company_id,
            run_id=run_id,
            estimate_id=estimate_id,
        )
    )


def _has_validated_workflow_access(
    *,
    company_id: str,
    run_id: object,
    estimate_id: object = None,
) -> bool:
    if not run_id:
        return False
    receipts = st.session_state.get("validated_workflow_access", set())
    return _workflow_access_cache_key(
        company_id=company_id,
        run_id=run_id,
        estimate_id=estimate_id,
    ) in receipts


def _browser_route(screen: str, *, company_id: str | None = None) -> dict[str, str]:
    """Return the safe, durable browser route for the rendered screen."""
    if screen == "account":
        return {"screen": "account"}

    if screen == "admin":
        return {"screen": "admin"}

    if screen == "projects":
        return {"screen": "projects"}

    if screen == "file_review":
        run_id = str(st.session_state.get("current_run_id") or "")
        estimate_id = str(st.session_state.get("current_estimate_id") or "")
        if not run_id:
            return {"screen": "upload"}
        if company_id:
            try:
                return {
                    "screen": screen,
                    "route_token": _workflow_route_token(
                        company_id=company_id,
                        scope="run",
                        run_id=run_id,
                    ),
                }
            except Exception:
                # Deployment order is intentionally safe: legacy durable URLs
                # continue to work until the route-token migration is present.
                pass
        route = {"screen": screen, "run_id": run_id}
        if estimate_id:
            route["estimate_id"] = estimate_id
        return route

    if screen in {"objects", "object_detail"}:
        run_id = str(st.session_state.get("current_run_id") or "")
        estimate_id = str(st.session_state.get("current_estimate_id") or "")
        if not run_id or not estimate_id:
            return {"screen": "upload"}
        if screen == "objects" and _is_prepared_estimate_pending(
            estimate_id=estimate_id,
            run_id=run_id,
            company_id=company_id,
        ):
            # The durable shell is being created by the destination worker.
            # Publishing its estimate id now would turn a normal URL rerun into
            # an ownership failure before that worker reaches Supabase.
            return {"screen": "objects", "run_id": run_id}
        object_id = str(st.session_state.get("current_object_id") or "")
        if company_id:
            try:
                if screen == "objects":
                    scope = "estimate"
                    token_kwargs = {}
                elif object_id:
                    scope = "object"
                    token_kwargs = {"object_id": object_id}
                else:
                    return {"screen": "objects", "run_id": run_id, "estimate_id": estimate_id}
                return {
                    "screen": screen,
                    "route_token": _workflow_route_token(
                        company_id=company_id,
                        scope=scope,
                        run_id=run_id,
                        estimate_id=estimate_id,
                        **token_kwargs,
                    ),
                }
            except Exception:
                # See the File Review compatibility fallback above.
                pass
        route = {"screen": screen, "run_id": run_id, "estimate_id": estimate_id}
        if screen == "object_detail":
            if not object_id:
                return {"screen": "objects", "run_id": run_id, "estimate_id": estimate_id}
            route["object_id"] = object_id
        return route

    if screen == "login" and st.session_state.get("signup_confirmation"):
        return {"screen": "login", "signup_attempt": st.session_state.signup_confirmation.attempt}

    # Processing cannot survive a destroyed Python session yet. Auth,
    # registration, and company setup are derived from verified auth/invite state.
    return {"screen": "upload"}


def _signal_ready(trace, screen: str, *, company_id: str | None = None) -> None:
    if screen == "account" and st.session_state.get("profile_ready_run_id") == trace.run_id:
        return
    trace.set_screen(screen)
    trace.annotate(server_build_version=trace.build_version)
    trace.event("server.app_ready_component_enqueued")
    # Keep a stable, invisible source-screen marker in the Streamlit DOM.  It
    # is consumed by browser timing instrumentation only and has no CSS role.
    st.markdown(
        screen_transition_marker_html(screen, build_version=trace.build_version, render_id=trace.run_id),
        unsafe_allow_html=True,
    )
    signal_app_ready_to_embed(
        screen,
        trace_id=trace.trace_id,
        run_id=trace.run_id,
        metrics={**trace.summary(), **({"rfq_processing_failed": True}
                 if screen == "file_review" and st.session_state.get("processing_error") else {})},
        route=_browser_route(screen, company_id=company_id),
        reset_scroll=bool(st.session_state.pop("_reset_scroll_on_ready", False)),
    )
    trace.event("server.run_complete")


def _complete_verified_registration(user_id: str) -> bool:
    client = get_supabase_client()
    if pending_registration_for_user(client, user_id) is None:
        return False
    complete_pending_registration(client, user_id)
    invalidate_company_access()
    st.session_state.pop("pending_verification_email", None)
    st.session_state.pop("auth_confirmation_complete", None)
    st.session_state.pop("auth_confirmation_error", None)
    if "auth_flow" in st.query_params:
        del st.query_params["auth_flow"]
    return True


def _render_screen(
    screen: str,
    company_id: str,
    *,
    access=None,
    platform_access=None,
    trace=None,
    render_header_controls: Callable[[], None] | None = None,
) -> None:
    if screen == "upload":
        from screens.upload import render_upload_screen

        render_upload_screen(company_id, trace=trace)
    elif screen == "processing":
        from screens.processing import render_processing_screen

        render_processing_screen(company_id, trace=trace)
    elif screen == "file_review":
        from screens.file_review import render_file_review_screen

        render_file_review_screen(company_id, render_header_controls=render_header_controls)
    elif screen == "objects":
        from screens.objects import render_objects_screen

        render_objects_screen(company_id, render_header_controls=render_header_controls)
    elif screen == "object_detail":
        from screens.object_detail import render_object_detail_screen

        render_object_detail_screen(company_id, render_header_controls=render_header_controls)
    elif screen == "projects":
        from screens.projects import render_projects_screen

        render_projects_screen(company_id, render_header_controls=render_header_controls)
    elif screen == "account":
        if access is None or access.company_id != company_id:
            raise PermissionError("Company access changed. Please sign in again.")
        def profile_ready(profile_trace):
            _signal_ready(profile_trace, "account", company_id=company_id)
            st.session_state.profile_ready_run_id = profile_trace.run_id

        render_company_account(
            access,
            platform_access=platform_access,
            trace=trace,
            render_header_controls=render_header_controls,
            render_ready=profile_ready,
        )
    elif screen == "admin":
        if access is None or platform_access is None:
            raise PermissionError("Platform Admin access is required.")
        from screens.platform_admin import render_platform_admin_screen

        render_platform_admin_screen(
            access,
            platform_access,
            render_header_controls=render_header_controls,
        )
    else:
        st.session_state.screen = "upload"
        st.rerun()


def _offer_access_retry(exc, trace):
    from use_cases.retry import is_transient_error
    if not is_transient_error(exc):
        raise exc
    st.warning("Your project is temporarily unavailable. Reopen it to try again.")
    st.button("Reopen project", key="retry_workflow_access")
    _signal_ready(trace, "company_access_retry")


def _show_invalid_invitation(trace, invitation) -> bool:
    if invitation is not None or "invite" not in st.query_params:
        return False
    trace.set_screen("invitation_error")
    render_invalid_invitation()
    _signal_ready(trace, "invitation_error")
    return True


def main() -> None:
    if redirect_core_entry():
        return
    run_started_epoch_ms = round(time.time() * 1000, 3)
    init_started_at = time.perf_counter()
    init_state()
    st.session_state._runtime_run_sequence = (
        int(st.session_state.get("_runtime_run_sequence") or 0) + 1
    )
    configure_runtime_sink(
        get_optional_secret("SUPABASE_URL"),
        get_optional_secret("SUPABASE_SERVICE_ROLE_KEY"),
    )
    trace = new_runtime_trace(
        session_state=st.session_state,
        requested_trace_id=st.query_params.get("obs_trace"),
        screen=str(st.session_state.get("screen") or "upload"),
        started_at=_SCRIPT_STARTED_AT,
        build_version=LABOR_BUILD_VERSION,
    )
    trace.annotate(
        run_sequence=st.session_state._runtime_run_sequence,
        server_run_started_epoch_ms=run_started_epoch_ms,
        python_imports_ms=round((init_started_at - _SCRIPT_STARTED_AT) * 1000, 3),
        **_RUNTIME_VERSIONS,
    )
    # The wrapper uses this receipt for observability only. It must never
    # replace the live iframe when the receipt is late or absent: Streamlit
    # remains the single owner of the route transition.
    new_estimate_callback_timing = st.session_state.pop(
        "_new_estimate_callback_timing", None
    )
    if isinstance(new_estimate_callback_timing, dict):
        callback_completed_epoch_ms = float(
            new_estimate_callback_timing.get("callback_completed_epoch_ms") or 0
        )
        callback_to_run_ms = (
            max(0.0, run_started_epoch_ms - callback_completed_epoch_ms)
            if callback_completed_epoch_ms > 0
            else None
        )
        reset_session_ms = float(
            new_estimate_callback_timing.get("reset_session_ms") or 0
        )
        callback_total_ms = float(
            new_estimate_callback_timing.get("callback_total_ms") or 0
        )
        trace.annotate(
            new_estimate_callback_received=True,
            new_estimate_callback_to_run_ms=callback_to_run_ms,
            new_estimate_reset_session_ms=reset_session_ms,
            new_estimate_callback_total_ms=callback_total_ms,
        )
        trace.event(
            "server.new_estimate_callback_consumed",
            duration_ms=callback_total_ms,
            metadata={
                "callback_to_run_ms": callback_to_run_ms,
                "reset_session_ms": reset_session_ms,
            },
        )
    emit_completed_action(st.session_state, trace)
    trace.event(
        "server.run_start",
        duration_ms=(time.perf_counter() - init_started_at) * 1000,
        metadata={"phase": "init_state"},
    )
    with trace.span("server.base_css"):
        apply_base_css()
    # A tab that survived the retired V5.6 snapshot-shell implementation can
    # otherwise keep its capture listener after deployment and paint a partial
    # old screen over this live Streamlit render.
    retire_legacy_post_upload_transition_guard()

    auth_enabled = company_auth_enabled()
    access = None
    platform_access = None
    if auth_enabled:
        startup_probe = str(st.query_params.get("startup_probe") or "")
        recovery_requested = str(st.query_params.get("auth_flow") or "") == "recovery"
        confirmation_requested = (
            str(st.query_params.get("auth_flow") or "") == "confirmation"
        )
        if startup_probe == "anonymous":
            trace.annotate(
                auth_outcome="anonymous_probe",
                fast_resume="bypassed_for_probe",
            )
            with trace.span("server.app_header_render"):
                render_app_header()
            trace.set_screen("login")
            with trace.span("server.login_render"):
                render_login_or_signup(None)
            _signal_ready(trace, "login")
            return
        trace.event("server.auth.browser_session_sync_started")
        try:
            with trace.span("server.auth.browser_session_sync"):
                browser_session_ready = sync_browser_auth_session(
                    trace_id=trace.trace_id,
                    run_id=trace.run_id,
                    run_sequence=st.session_state._runtime_run_sequence,
                    server_elapsed_before_component_ms=trace.summary()["server_elapsed_ms"],
                    recovery_requested=recovery_requested,
                    confirmation_requested=confirmation_requested,
                )
        except Exception as exc:
            trace.event(
                "server.auth.browser_session_sync_failed",
                status="error",
                metadata={"error_type": type(exc).__name__},
            )
            clear_upload_processing_shell()
            st.error("Your browser session could not be restored. Reload the page and try again.")
            _signal_ready(trace, "auth_session_error")
            return
        trace.event(
            "server.auth.browser_session_sync_result",
            metadata={
                "ready": browser_session_ready,
                "outcome": str(
                    st.session_state.get("_browser_auth_sync_outcome") or "unknown"
                ),
                "fast_resume": str(
                    st.session_state.get("_fast_resume_outcome") or "unknown"
                ),
            },
        )
        trace.annotate(
            auth_outcome=str(
                st.session_state.get("_browser_auth_sync_outcome") or "unknown"
            ),
            fast_resume=str(
                st.session_state.get("_fast_resume_outcome") or "unknown"
            ),
        )
        if not browser_session_ready:
            trace.event("server.auth.browser_session_wait", status="unknown")
            st.stop()
        try:
            with trace.span("server.auth.access_lookup"):
                access = current_company_access(trace=trace)
                invitation = invitation_from_url()
        except Exception as exc:
            trace.event(
                "server.auth.access_error",
                status="error",
                metadata={"error_type": type(exc).__name__},
            )
            st.error(REGISTRATION_ERROR if "invite" in st.query_params else f"Company access is unavailable: {exc}")
            _signal_ready(trace, "company_access_error")
            return
        if st.session_state.get("auth_recovery_mode"):
            with trace.span("server.app_header_render"):
                render_app_header()
            trace.set_screen("password_recovery")
            with trace.span("server.password_recovery_render"):
                render_password_reset()
            _signal_ready(trace, "password_recovery")
            return
        if access is None:
            # A session can expire after the browser has painted upload progress.
            clear_upload_processing_shell()
            if _show_invalid_invitation(trace, invitation):
                return
            with trace.span("server.app_header_render"):
                render_app_header()
            trace.set_screen("login")
            with trace.span("server.login_render"):
                render_login_or_signup(invitation)
            _signal_ready(trace, "login")
            return
        if legal_consent_enabled() and access.company_id is None:
            try:
                if _complete_verified_registration(access.user_id):
                    st.rerun()
            except Exception:
                st.error(REGISTRATION_ERROR)
                _signal_ready(trace, "company_setup_error")
                return
        if access.company_id is None:
            with trace.span("server.app_header_render"):
                render_app_header()
            trace.set_screen("company_setup")
            with trace.span("server.company_setup_render"):
                render_company_setup(access, invitation)
            _signal_ready(trace, "company_setup")
            return
        st.session_state.auth_company_id = access.company_id
        st.session_state.auth_user_id = access.user_id
        st.session_state.auth_access_token = access.access_token
        requested_screen = st.query_params.get("screen")
        if requested_screen == "account":
            st.session_state.screen = "account"
            for route_key in ("screen", "profile_tab"):
                if route_key in st.query_params:
                    del st.query_params[route_key]
        post_sign_in_terms_check = st.session_state.pop(
            "_post_sign_in_terms_check", None
        )
        if legal_consent_enabled() and isinstance(post_sign_in_terms_check, dict):
            # Legal releases, documents and acceptance history are read exactly
            # once, by the successful password Sign in path. An authenticated
            # resume must never re-read them, regardless of the screen or tool.
            if post_sign_in_terms_check.get("user_id") != access.user_id:
                st.error("Legal documents are temporarily unavailable")
                _signal_ready(trace, "legal_documents_error")
                return
            if post_sign_in_terms_check.get("error"):
                st.error("Legal documents are temporarily unavailable")
                _signal_ready(trace, "legal_documents_error")
                return
            needs_terms = bool(post_sign_in_terms_check.get("needs_terms"))
            trace.event("server.legal_terms_gate_sign_in_result")
            if needs_terms:
                with trace.span("server.app_header_render"):
                    render_app_header()
                trace.set_screen("terms_acceptance")
                with trace.span("server.terms_acceptance_render"):
                    render_terms_acceptance(access)
                _signal_ready(trace, "terms_acceptance")
                return
        elif legal_consent_enabled():
            trace.event("server.legal_terms_gate_resume_skip")
        platform_user_id = str(access.user_id)
        platform_cached = (
            st.session_state.get("_platform_access_user_id") == platform_user_id
        )
        latest_route = None
        latest_route_cache_key = f"_latest_estimate_route:{access.company_id}"
        return_file_review_run_id = str(
            st.session_state.get("return_file_review_run_id") or ""
        ).strip()
        current_run_id = st.session_state.get("current_run_id")
        current_estimate_id = st.session_state.get("current_estimate_id")
        if return_file_review_run_id:
            latest_route = {
                "run_id": return_file_review_run_id,
                "estimate_id": "",
            }
        elif current_run_id and current_estimate_id:
            latest_route = {
                "run_id": str(current_run_id),
                "estimate_id": str(current_estimate_id),
            }
            st.session_state[latest_route_cache_key] = latest_route
        elif latest_route_cache_key in st.session_state:
            latest_route = st.session_state.get(latest_route_cache_key)
        prefetched_header = take_prefetched_header_access(
            user_id=platform_user_id,
            company_id=str(access.company_id),
        )
        if prefetched_header is not None and requested_screen != "admin":
            platform_access, latest_route = prefetched_header
            st.session_state._platform_access_user_id = platform_user_id
            st.session_state._platform_access = platform_access
            st.session_state[latest_route_cache_key] = latest_route
            platform_cached = True
            trace.event("server.header_prefetch_hit")
        if platform_cached:
            platform_access = st.session_state.get("_platform_access")
            if latest_route is None and latest_route_cache_key not in st.session_state:
                try:
                    with trace.span("server.latest_estimate_query"):
                        latest_route = load_latest_file_review_route(
                            _header_client(trace), str(access.company_id)
                        )
                except Exception:
                    latest_route = None
                st.session_state[latest_route_cache_key] = latest_route
        else:
            client = _header_client(trace)
            with ThreadPoolExecutor(max_workers=2) as executor:
                platform_future = executor.submit(
                    _timed_call, load_platform_access, client, platform_user_id
                )
                latest_future = (
                    executor.submit(
                        _timed_call,
                        load_latest_file_review_route,
                        client,
                        str(access.company_id),
                    )
                    if latest_route is None and latest_route_cache_key not in st.session_state
                    else None
                )
                try:
                    with trace.span("server.platform_access_wait"):
                        platform_access, platform_query_ms = platform_future.result()
                except Exception as exc:
                    trace.event(
                        "server.platform_access_unavailable",
                        status="error",
                        metadata={"error_type": type(exc).__name__},
                    )
                    platform_access = None
                else:
                    trace.event(
                        "server.platform_access_query",
                        duration_ms=platform_query_ms,
                    )
                    st.session_state._platform_access_user_id = platform_user_id
                    st.session_state._platform_access = platform_access
                if latest_future is not None:
                    try:
                        with trace.span("server.latest_estimate_wait"):
                            latest_route, latest_estimate_query_ms = latest_future.result()
                    except Exception:
                        latest_route = None
                    else:
                        trace.event(
                            "server.latest_estimate_query",
                            duration_ms=latest_estimate_query_ms,
                        )
                    st.session_state[latest_route_cache_key] = latest_route
        if requested_screen == "admin":
            if platform_access is None:
                st.query_params.clear()
                st.session_state.screen = "upload"
                st.error("Platform Admin access is required.")
                _signal_ready(trace, "platform_access_error")
                return
            st.session_state.screen = "admin"
            if "screen" in st.query_params:
                del st.query_params["screen"]
        if requested_screen == "projects":
            st.session_state.screen = "projects"
            if "screen" in st.query_params:
                del st.query_params["screen"]
        activity_key = f"{access.company_id}:{trace.session_id}"
        if st.session_state.get("_product_session_key") != activity_key:
            record_authenticated_session_in_background(
                get_supabase_client(),
                company_id=str(access.company_id),
                user_id=str(access.user_id),
                session_id=trace.session_id,
            )
            st.session_state._product_session_key = activity_key
        active_product_screen = str(st.query_params.get("screen") or st.session_state.get("screen") or "upload")
        if active_product_screen == "upload":
            with trace.span("server.app_header_render"):
                render_app_header()
        contextual_header_screens = {
            "account",
            "file_review",
            "objects",
            "object_detail",
            "projects",
            "admin",
        }

        def render_header_controls() -> None:
            with trace.span("server.account_controls_render"):
                render_account_control(
                    access,
                    platform_access=platform_access,
                    latest_route=latest_route,
                )

        if active_product_screen not in contextual_header_screens:
            render_header_controls()
    else:
        requested_screen = str(st.query_params.get("screen") or "")
        current_screen = requested_screen or str(st.session_state.get("screen") or "upload")
        if current_screen == "upload":
            with trace.span("server.app_header_render"):
                render_app_header()

    with trace.span("server.company_id_resolve"):
        company_id = get_company_id()

    requested_screen = st.query_params.get("screen")
    if requested_screen in {"objects", "object_detail", "file_review"}:
        st.session_state.screen = requested_screen
        requested_run_id = st.query_params.get("run_id")
        requested_estimate_id = st.query_params.get("estimate_id")
        requested_object_id = st.query_params.get("object_id")
        requested_route_token = str(st.query_params.get("route_token") or "")
        if requested_route_token:
            expected_scope = {
                "file_review": "run",
                "objects": "estimate",
                "object_detail": "object",
            }[str(requested_screen)]
            try:
                resolved_route = read_with_retry(lambda: resolve_workflow_route_token(
                    get_supabase_client(),
                    route_token=requested_route_token,
                    company_id=company_id,
                    expected_scope=expected_scope,
                ))
            except (PermissionError, ValueError):
                st.query_params.clear()
                st.session_state.screen = "upload"
                st.error("This workflow link is not available to your company.")
                _signal_ready(trace, "company_access_error")
                return
            except Exception as exc:
                _offer_access_retry(exc, trace)
                return
            requested_run_id = resolved_route["run_id"]
            requested_estimate_id = resolved_route.get("estimate_id")
            requested_object_id = resolved_route.get("object_id")
            _remember_workflow_route_token(
                route_token=requested_route_token,
                scope=expected_scope,
                run_id=requested_run_id,
                estimate_id=requested_estimate_id,
                object_id=requested_object_id,
            )
        if auth_enabled:
            try:
                client = get_supabase_client()
                if requested_run_id:
                    read_with_retry(lambda: assert_run_owned(client, requested_run_id, company_id))
                if requested_estimate_id:
                    read_with_retry(lambda: assert_estimate_owned(client, requested_estimate_id, company_id))
            except PermissionError:
                st.query_params.clear()
                st.error("This RFQ or estimate is not available to your company.")
                _signal_ready(trace, "company_access_error")
                return
            except Exception as exc:
                _offer_access_retry(exc, trace)
                return
            else:
                _remember_validated_workflow_access(
                    company_id=company_id,
                    run_id=requested_run_id,
                )
                if requested_estimate_id:
                    _remember_validated_workflow_access(
                        company_id=company_id,
                        run_id=requested_run_id,
                        estimate_id=requested_estimate_id,
                    )
        if requested_screen == "objects" and requested_run_id and not requested_estimate_id:
            # Objects initially publishes only the run while the worker saves
            # its estimate shell. Reload should recover that estimate by run.
            try:
                route = load_latest_estimate_route_for_run(
                    client if auth_enabled else get_supabase_client(),
                    company_id,
                    requested_run_id,
                )
            except Exception as exc:
                report_runtime_failure(
                    "objects.restore_saved_estimate", exc, trace=trace, rfq_run_id=requested_run_id,
                )
                route = None
            if route:
                requested_estimate_id = route["estimate_id"]
                _remember_validated_workflow_access(
                    company_id=company_id,
                    run_id=requested_run_id,
                    estimate_id=requested_estimate_id,
                )
            else:
                st.session_state.screen = "file_review"
                st.session_state.current_estimate_id = None
                st.session_state.current_estimate_run_id = None
            st.session_state.current_object_id = None

        object_detail_edit_line = st.query_params.get("od_edit_line")
        object_detail_edit_field = st.query_params.get("od_edit_field")
        object_detail_edit_value = st.query_params.get("od_edit_value")
        object_detail_approve_after = st.query_params.get("od_approve_after")
        object_detail_snapshot = st.query_params.get("od_snapshot")
        if requested_run_id:
            st.session_state.current_run_id = requested_run_id
            if requested_screen == "file_review":
                # A real document restore has already passed route ownership.
                # Reuse the existing single-use restore receipt, never cached
                # data or an early-ready substitute for the restored route.
                st.session_state.file_review_navigation_ready = {
                    "company_id": company_id, "run_id": requested_run_id,
                    "restore_reads": True,
                }
        if requested_estimate_id:
            st.session_state.current_estimate_id = requested_estimate_id
            if requested_run_id:
                st.session_state.current_estimate_run_id = requested_run_id
        if requested_object_id:
            st.session_state.current_object_id = requested_object_id
        if (
            requested_screen == "object_detail"
            and requested_estimate_id
            and requested_object_id
            and object_detail_snapshot
        ):
            st.session_state.object_detail_pending_snapshot = {
                "estimate_id": requested_estimate_id,
                "object_id": requested_object_id,
                "snapshot": object_detail_snapshot,
            }
            if object_detail_approve_after == "1":
                st.session_state.object_detail_approve_after_edit = True
        elif (
            requested_screen == "object_detail"
            and requested_estimate_id
            and requested_object_id
            and object_detail_edit_line
            and object_detail_edit_field
            and object_detail_edit_value is not None
        ):
            st.session_state.object_detail_pending_edit = {
                "estimate_id": requested_estimate_id,
                "object_id": requested_object_id,
                "line_id": object_detail_edit_line,
                "field": object_detail_edit_field,
                "value": object_detail_edit_value,
            }
            if object_detail_approve_after == "1":
                st.session_state.object_detail_approve_after_edit = True
        st.query_params.clear()

    screen = st.session_state.screen
    if auth_enabled:
        try:
            client = get_supabase_client()
            run_id = st.session_state.get("current_run_id")
            estimate_id = st.session_state.get("current_estimate_id")
            run_receipt_exists = _has_validated_workflow_access(
                company_id=company_id,
                run_id=run_id,
            )
            estimate_receipt_exists = _has_validated_workflow_access(
                company_id=company_id,
                run_id=run_id,
                estimate_id=estimate_id,
            )
            if (
                screen in {"file_review", "objects", "object_detail"}
                and run_id
                and not run_receipt_exists
            ):
                read_with_retry(lambda: assert_run_owned(client, str(run_id), company_id))
                _remember_validated_workflow_access(
                    company_id=company_id,
                    run_id=run_id,
                )
            if (
                screen in {"objects", "object_detail"}
                and estimate_id
                and not estimate_receipt_exists
                and not _is_prepared_estimate_pending(
                    estimate_id=estimate_id,
                    run_id=run_id,
                    company_id=company_id,
                )
            ):
                read_with_retry(lambda: assert_estimate_owned(client, str(estimate_id), company_id))
                _remember_validated_workflow_access(
                    company_id=company_id,
                    run_id=run_id,
                    estimate_id=estimate_id,
                )
        except PermissionError:
            st.session_state.current_run_id = None
            st.session_state.current_estimate_id = None
            st.session_state.current_object_id = None
            st.session_state.screen = "upload"
            st.error("The selected RFQ or estimate is not available to your company.")
            _signal_ready(trace, "company_access_error")
            return
        except Exception as exc:
            _offer_access_retry(exc, trace)
            return
        if screen == "admin" and platform_access is None:
            st.session_state.screen = "upload"
            st.error("Platform Admin access is required.")
            _signal_ready(trace, "platform_access_error")
            return
    last_screen_for_scroll = st.session_state.get("_last_screen_for_scroll")
    if last_screen_for_scroll != screen:
        is_initial_upload_render = last_screen_for_scroll is None and screen == "upload"
        if not is_initial_upload_render:
            scroll_parent_to_top()
            st.session_state._reset_scroll_on_ready = True
        st.session_state._last_screen_for_scroll = screen

    trace.set_screen(screen)
    with trace.span("server.screen_render", route=screen):
        _render_screen(
            screen,
            company_id,
            access=access,
            platform_access=platform_access,
            trace=trace,
            render_header_controls=(
                render_header_controls
                if auth_enabled
                and screen in {"account", "file_review", "objects", "object_detail", "projects", "admin"}
                else None
            ),
        )

    _signal_ready(trace, screen, company_id=company_id)


if __name__ == "__main__":
    main()
