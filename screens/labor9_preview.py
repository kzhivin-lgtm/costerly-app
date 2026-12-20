"""Staging-only preview for staff and the designated company owner."""
import base64


import streamlit as st

from state.session import get_company_id
from use_cases.labor9 import pilot_owner, preview_enabled

_STATE = "_labor91_preview"


def _allowed(company_id, run_id):
    ss = st.session_state
    access = ss.get("_platform_access")
    user = ss.get("auth_user_id")
    if not (preview_enabled() and user and company_id == get_company_id() and run_id
            and run_id == ss.get("current_run_id") == ss.get("file_review_object_edits_run_id")):
        return False
    if pilot_owner(user, company_id):
        from state.company_auth import current_company_access
        owner = current_company_access()
        return bool(owner and owner.user_id == user and owner.company_id == company_id and owner.role == "owner")
    return (user == ss.get("_platform_access_user_id") and user == getattr(access, "user_id", None)
            and access.role == "platform_admin")


@st.fragment
def _panel(company_id, run_id, objects, file_name):
    if not _allowed(company_id, run_id):
        st.session_state.pop(_STATE, None)
        return
    from screens.file_review import _object_edits_snapshot, _source_bytes_cache_key
    ss = st.session_state
    edits = _object_edits_snapshot()
    choices = {str(row["object_id"]): {**row, **edits.get(str(row["object_id"]), {})}
               for row in objects if row.get("object_id") and not edits.get(str(row["object_id"]), {}).get("ignored")}
    if not choices:
        ss.pop(_STATE, None)
        st.caption("Select an active File Review object first.")
        return
    key = f"labor91.{company_id}.{run_id}"
    item = st.selectbox("Object", list(choices), key=key,
                        format_func=lambda k: f"{k} · {choices[k].get('name') or 'Unnamed'}")
    from use_cases.labor9 import preview_session as session
    blob = ss.get(_source_bytes_cache_key(run_id)) or ss.get("uploaded_file_bytes")
    if not isinstance(blob, bytes) or not blob:
        ss.pop(_STATE, None)
        st.caption("Waiting for File Review to restore the original PDF.")
        return
    state = session.activate(ss.get(_STATE), ss["auth_user_id"], company_id, run_id,
                             file_name, blob, choices)
    ss[_STATE] = state
    scope = session.selection(*state["key"], item, choices[item])
    if state["pending"] and state["pending"]["scope"] != scope:
        state["pending"] = None
    if not scope:
        st.warning("Enter a positive whole quantity in File Review.")
        return
    st.caption("Preview one item from the current Detection. No model call or estimate changes.")
    if st.button("Prepare evidence", key=key + ".prepare"):
        state["pending"] = None
        with st.spinner("Checking the selected views…"):
            try:
                from db.supabase_client import get_supabase_client
                from use_cases.labor9.preview import prepare
                prepared = prepare(get_supabase_client(), scope, blob)
                if ss.get(_STATE) is not state or not _allowed(company_id, run_id):
                    return
                session.prepare(state, prepared)
            except Exception as exc:
                st.error(f"Cannot prepare this object ({type(exc).__name__}). Check the PDF and Detection evidence.")
                return
    current = state["pending"] or state["cards"].get(item)
    if not current:
        return
    pack = current["pack"]
    meta = current["meta"]
    views = {m["view"]: m for m in pack["media"]}
    st.write(f"Quantity {scope['quantity']} · {len(views)} views · {len(pack['evidence']['readings'])} readings "
             f"· preparation {current['seconds']:.2f} s")
    if meta["outside"] or meta["review"]:
        st.warning(f"{len(meta['outside'])} unassigned measurements. Review flags: {', '.join(meta['review']) or 'none'}.")
    view = st.selectbox("Evidence view", list(views), key=key + "." + item,
                        format_func=lambda v: f"{v} · page {views[v]['page']}")
    st.image(base64.b64decode(views[view]["png"]), width="stretch")
    st.json(pack["evidence"], expanded=False)


def render_preview(company_id, run_id, data):
    if not _allowed(company_id, run_id):
        st.session_state.pop(_STATE, None)
    elif str(data["run"].get("file_name") or "").lower().endswith(".pdf"):
        with st.expander("Evidence"):
            _panel(company_id, run_id, data["objects"], data["run"]["file_name"])
