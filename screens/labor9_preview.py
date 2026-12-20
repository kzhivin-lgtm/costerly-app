"""Staging-only preview for staff and the designated company owner."""
import base64
from decimal import Decimal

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


def _output(result, media, key, combined):
    cost = result["cost"]
    price = "unknown" if cost is None else f"{Decimal(str(cost)) * 100:.3f}¢"
    st.write(f"Processing {result['seconds']:.2f} s · Understanding API cost {price}")
    if not result["recorded"]:
        st.warning("Usage was not recorded. A provider charge is possible.")
    if result["error"]:
        st.error(result["error"])
        return
    stages = combined.get("stages", result["stages"])
    packet, understanding = stages["packet"], stages["understanding"]
    product = packet["product"]
    front, blocks = stages["front"], stages["blocks"]
    st.subheader(product["name"])
    st.text(product["description"])
    st.write(f"Project AI · {understanding['project_type']['type']} (selected evidence only)")
    routes = understanding["routing"]
    st.write(("Card router · " if combined else "Router · ") +
             (", ".join(routes["scenarios"]) or "No local scenario"))
    unresolved = len(combined.get("assumptions", []))
    active = {k: a for k, a in packet["assumptions"].items()
              if blocks["assumed_scope"].get(k, {}).get("status") != "linked"}
    st.write(f"{understanding['readiness']} · {len(front['placements'])} fields · "
             f"{len(blocks['blocks'])} blocks · {len(active)+unresolved} assumptions")
    if combined:
        st.caption(combined["summary"])
    st.caption("Preview only. Outlines and service openings are unsuitable for cutting.")
    layer = st.radio("Overlay", ["Front", "Interior", "Blocks"], horizontal=True, key=key + ".layer")
    from use_cases.labor9.overlay import draw
    png, legend = draw(media, stages, layer)
    st.image(png, width="stretch")
    if legend:
        from html import escape
        st.html(" &nbsp; ".join(f'<span style="color:{color}">●</span> {escape(name)}'
                                 for name, color in legend.items()))
        st.caption("Dashed marks indicate provisional boundaries or roles.")
    else:
        st.caption("No contours on this layer for the selected view.")
    detail = st.selectbox("Inspect", ["Assumptions", "Understanding", "Router", "Front", "Blocks"],
                          key=key + ".detail")
    data = {"Assumptions": dict(item=active, front=front["assumption_updates"],
                                blocks=blocks["assumption_updates"], pending=understanding["pending"]),
            "Understanding": dict(product=product, elements=packet["elements"], views=packet["views"],
                                  dimensions=packet["dimensions"], readings=packet["readings"],
                                  requirements=understanding["source_requirements"],
                                  service_access=understanding["service_access"]),
            "Router": routes, "Front": front, "Blocks": blocks}
    if combined:
        data["Assumptions"]["linked_views"] = combined["assumptions"]
    st.json(data[detail], expanded=False)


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
    st.caption("One object per request. Matching uses completed previews from this Detection only. No estimate changes.")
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
    before = st.empty()
    if "body" in current:
        with before.container():
            st.image(base64.b64decode(views[view]["png"]), width="stretch")
            st.json(pack["evidence"], expanded=False)
            count = sum(m["type"] == "image" for m in current["body"]["messages"][0]["content"])
            st.caption(f"{count} images including zooms · one paid Anthropic request · only usage is saved.")
            launch = st.button("Run Understanding", key=key + "." + current["signature"])
        if launch:
            before.empty()
            from db.supabase_client import get_supabase_client
            from use_cases.labor9.preview import run_once
            with st.spinner("Running Understanding, Router, Front and Blocks…"):
                try:
                    result = run_once(get_supabase_client(), scope, blob, current)
                    if ss.get(_STATE) is not state or not _allowed(company_id, run_id):
                        return
                    session.finish(state, current, result)
                except Exception as exc:
                    if ss.get(_STATE) is state:
                        ss.pop(_STATE, None)
                    st.error(f"Preview unavailable ({type(exc).__name__}). Prepare evidence again.")
                    return
    if "result" in current:
        result = current["result"]
        combined = {} if result["error"] else session.snapshot(state).get(item, {})
        _output(result, views[view], key, combined)
    elif "body" not in current:
        st.warning("Request consumed. Check usage before preparing another request.")


def _start_document(company_id, run_id, user, estimate_id):
    from screens.file_review import _continue_to_objects_estimation

    ss = st.session_state
    plan = ss.get("objects_estimation_launch_plan") or {}
    if (not _allowed(company_id,run_id) or ss.get("auth_user_id") != user
            or plan.get("estimate_id") != estimate_id or plan.get("reuse_existing_estimate")
            or not plan.get("seed_rows") or not plan.get("file_bytes")
            or ss.get("objects_estimation_launch_request") or ss.get("estimation_batch_future")):
        return
    order = tuple(row["object_key"] for row in plan["seed_rows"])
    _continue_to_objects_estimation(company_id=company_id,run_id=run_id,labor92=(user,order))


def render_preview(company_id, run_id, data):
    if not _allowed(company_id, run_id):
        st.session_state.pop(_STATE, None)
    else:
        plan = st.session_state.get("objects_estimation_launch_plan") or {}
        if (plan.get("run_id") == run_id and plan.get("company_id") == company_id
                and not plan.get("reuse_existing_estimate") and plan.get("seed_rows")
                and plan.get("file_bytes") and str(plan.get("file_name")).lower().endswith(".pdf")):
            with st.expander("Labor 9.2 · Staging"):
                st.caption(f'{len(plan["seed_rows"])} items · One paid Understanding request per item. '
                           'The estimate is saved automatically.')
                st.button("Calculate and save with Labor 9.2", key=f"labor92.{company_id}.{run_id}",
                          on_click=_start_document, args=(company_id,run_id,st.session_state["auth_user_id"],
                                                        plan["estimate_id"]))
        with st.expander("Labor 9.1 · Staging preview"):
            _panel(company_id, run_id, data["objects"], str(data["run"].get("file_name") or ""))
