"""Staff-only QA preview. No work or external requests on File Review entry."""
import base64
from decimal import Decimal

import streamlit as st

from state.session import get_company_id
from use_cases.labor9 import preview_enabled

_STATE = "_labor91_preview"


def _allowed(company_id, run_id):
    ss = st.session_state
    access = ss.get("_platform_access")
    user = ss.get("auth_user_id")
    return (preview_enabled() and user and user == ss.get("_platform_access_user_id")
            and user == getattr(access, "user_id", None) and access.role == "platform_admin"
            and company_id == get_company_id() and run_id == ss.get("current_run_id")
            and run_id == ss.get("file_review_object_edits_run_id"))


def _output(result, media, key):
    cost = result["cost"]
    price = "unknown" if cost is None else f"{Decimal(str(cost)) * 100:.3f}¢"
    st.write(f"Processing {result['seconds']:.2f} s · Understanding API cost {price}")
    if not result["recorded"]:
        st.warning("Usage was not recorded. A provider charge is possible.")
    if result["error"]:
        st.error(result["error"])
        return
    stages = result["stages"]
    packet, understanding = stages["packet"], stages["understanding"]
    product = packet["product"]
    front, blocks = stages["front"], stages["blocks"]
    st.subheader(product["name"])
    st.text(product["description"])
    st.write(f"Project AI · {understanding['project_type']['type']} (selected evidence only)")
    routes = understanding["routing"]
    st.write("Router · " + (", ".join(routes["scenarios"]) or "No scenario"))
    st.write(f"{understanding['readiness']} · {len(front['placements'])} fields · "
             f"{len(blocks['blocks'])} blocks · {len(packet['assumptions'])} assumptions")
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
    data = {"Assumptions": dict(item=packet["assumptions"], front=front["assumption_updates"],
                                blocks=blocks["assumption_updates"], pending=understanding["pending"]),
            "Understanding": dict(product=product, elements=packet["elements"], views=packet["views"],
                                  dimensions=packet["dimensions"], readings=packet["readings"],
                                  requirements=understanding["source_requirements"],
                                  service_access=understanding["service_access"]),
            "Router": routes, "Front": front, "Blocks": blocks}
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
    row = choices[item]
    scope = dict(company=company_id, run=run_id, user=ss["auth_user_id"], item=item,
                 name=str(row.get("name") or "").strip(), file=file_name)
    try:
        quantity = Decimal(str(row.get("quantity")))
        if not quantity.is_finite() or quantity <= 0 or quantity != quantity.to_integral_value():
            raise ValueError
        scope["quantity"] = int(quantity)
    except (ValueError, ArithmeticError):
        ss.pop(_STATE, None)
        st.warning("Enter a positive whole quantity in File Review.")
        return

    blob = ss.get(_source_bytes_cache_key(run_id)) or ss.get("uploaded_file_bytes")
    if not isinstance(blob, bytes) or not blob:
        ss.pop(_STATE, None)
        st.caption("Waiting for File Review to restore the original PDF.")
        return
    if ss.get(_STATE, {}).get("scope") != scope:
        ss.pop(_STATE, None)
    st.caption("One object only. Stops after Blocks. No estimate changes.")
    if st.button("Prepare evidence", key=key + ".prepare"):
        ss.pop(_STATE, None)
        with st.spinner("Checking the selected views…"):
            try:
                from db.supabase_client import get_supabase_client
                from use_cases.labor9.preview import prepare
                ss[_STATE] = prepare(get_supabase_client(), scope, blob)
            except Exception as exc:
                st.error(f"Cannot prepare this object ({type(exc).__name__}). Check the PDF and Detection evidence.")
                return
    current = ss.get(_STATE)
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
                    current["result"] = run_once(get_supabase_client(), scope, blob, current)
                except Exception as exc:
                    ss.pop(_STATE, None)
                    st.error(f"Preview unavailable ({type(exc).__name__}). Prepare evidence again.")
                    return
    if "result" in current:
        _output(current["result"], views[view], key)
    elif "body" not in current:
        st.warning("Request consumed. Check usage before preparing another request.")


def render_preview(company_id, run_id, data):
    if _allowed(company_id, run_id):
        with st.expander("Labor 9.1 · Staging preview"):
            _panel(company_id, run_id, data["objects"], str(data["run"].get("file_name") or ""))
