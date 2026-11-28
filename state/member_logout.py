"""One-shot logout of this Streamlit runtime's sessions after access removal.

Uses the already connected Streamlit sessions, no polling or authorization reads.
Keep the pinned Streamlit adapter isolated here and exercise it with real clients.
"""
from __future__ import annotations

from threading import Lock

from streamlit import runtime
from streamlit.runtime.scriptrunner import get_script_run_ctx


_LOCK = Lock()
_REVOKED_SESSIONS: set[str] = set()


def session_was_removed() -> bool:
    ctx = get_script_run_ctx(suppress_warning=True)
    if ctx is None:
        return False
    with _LOCK:
        return ctx.session_id in _REVOKED_SESSIONS


def consume_removed_session() -> bool:
    ctx = get_script_run_ctx(suppress_warning=True)
    if ctx is None:
        return False
    with _LOCK:
        if ctx.session_id not in _REVOKED_SESSIONS:
            return False
        _REVOKED_SESSIONS.remove(ctx.session_id)
        return True


def kick_out_member_sessions(*, user_id: str, company_id: str) -> None:
    """Called only after the server has accepted removal of this membership."""
    if not runtime.exists():
        return
    instance = runtime.get_instance()

    def dispatch() -> None:
        # The session manager belongs to Streamlit's event-loop thread. A full
        # rerun with no widget changes stops an active runner and renders Login
        # through the existing auth clear/browser-storage path.
        sessions = instance._session_mgr.list_sessions()
        with _LOCK:
            _REVOKED_SESSIONS.intersection_update(info.session.id for info in sessions)
        for info in sessions:
            state = info.session.session_state
            try:
                matches = (
                    str(state["auth_user_id"]) == str(user_id)
                    and str(state["auth_company_id"]) == str(company_id)
                )
            except KeyError:
                matches = False
            if matches:
                with _LOCK:
                    _REVOKED_SESSIONS.add(info.session.id)
                if info.client is not None:
                    info.session.request_rerun(None)

    instance._get_async_objs().eventloop.call_soon_threadsafe(dispatch)
