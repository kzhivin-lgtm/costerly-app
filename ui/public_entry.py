"""Return legacy non-embedded Core entry points to the public browser shell."""
from __future__ import annotations

import json
from urllib.parse import urlsplit, urlunsplit, urlencode

import streamlit as st
import streamlit.components.v1 as components
from ui.workflow_links import public_entry_url


def _is_core_host() -> bool:
    try:
        return urlsplit(st.context.url).hostname == "core.costerly.ai"
    except Exception:
        return False


def redirect_core_entry() -> bool:
    # The frontend-provided embedded setting survives st.query_params.clear().
    # Local tools and embedded production sessions retain their existing path.
    if not _is_core_host() or st.context.is_embedded is not False:
        return False
    source = urlsplit(st.context.url)
    # st.context.url deliberately excludes query parameters. Read the live
    # route before main() clears it, without forwarding mutation commands.
    source_url = urlunsplit((source.scheme, source.netloc, source.path, urlencode(st.query_params.to_dict()), ""))
    destination = public_entry_url(source_url)
    safe_url = json.dumps(destination).replace("<", "\\u003c")
    st.markdown('<style>.stApp,.stAppViewContainer{background:#f1efef!important}'
                '[data-testid="stSkeleton"],header{display:none!important}'
                '.costerly-public-entry{position:fixed;inset:0;z-index:2147483000;'
                'display:grid;place-items:center;background:#f1efef;color:#392c47;'
                'font:400 24px ui-monospace,monospace}</style>'
                '<div class="costerly-public-entry" role="status">Loading…</div>', unsafe_allow_html=True)
    script = """(() => {
      const target = new URL(__DESTINATION__);
      if (location.hash) target.hash = location.hash;
      if (window === window.top) { location.replace(target.href); return; }
      window.parent.postMessage({type:'costerly:public-entry',path:target.pathname+target.search+target.hash}, '*');
    })();""".replace("__DESTINATION__", safe_url)
    encoded = json.dumps(script).replace("<", "\\u003c")
    components.html('<script>const s=window.parent.document.createElement("script");'
                    's.textContent='+encoded+';window.parent.document.head.appendChild(s);s.remove();</script>', height=0, width=0)
    return True
