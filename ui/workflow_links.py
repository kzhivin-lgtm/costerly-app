"""Public, read-only workflow destinations. Native actions still use their bridges."""
from __future__ import annotations

import re
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit

from config import get_optional_secret
from use_cases.invite_links import public_app_url

_SCREENS = {"upload", "login", "file_review", "objects", "object_detail", "projects", "account", "admin"}
_PREFIX = {"file_review": "r", "objects": "e", "object_detail": "o"}


def _public_base_url() -> str:
    return public_app_url(get_optional_secret("COSTERLY_PUBLIC_URL"))


def public_workflow_url(screen: str, *, route_token: str = "", run_id: str = "",
                        estimate_id: str = "", object_id: str = "") -> str:
    if screen not in _SCREENS:
        raise ValueError("Unknown workflow screen")
    base = urlsplit(_public_base_url())
    params = dict(parse_qsl(base.query))
    path = base.path or "/"
    if screen in _PREFIX and route_token and re.fullmatch(r"[A-Za-z0-9_-]{10,32}", str(route_token)):
        path = path.rstrip("/") + "/" + _PREFIX[screen] + "/" + str(route_token)
    else:
        params["screen"] = screen
        for key, value in (("run_id", run_id), ("estimate_id", estimate_id), ("object_id", object_id)):
            if value:
                params[key] = str(value)
    return urlunsplit((base.scheme, base.netloc, path, urlencode(params), ""))


def public_entry_url(source_url: str) -> str:
    """Restore a legacy Core destination without copying mutation parameters."""
    query = parse_qs(urlsplit(source_url).query)
    value = lambda key: query.get(key, [""])[0]
    if value("auth_flow") in {"recovery", "confirmation"}:
        base = urlsplit(_public_base_url())
        path = base.path.rstrip("/") + ("/recover" if value("auth_flow") == "recovery" else "/confirm")
        return urlunsplit((base.scheme, base.netloc, path, base.query, ""))
    if re.fullmatch(r"[A-Za-z0-9_-]{43}", value("invite")):
        base = urlsplit(_public_base_url())
        return urlunsplit((base.scheme, base.netloc, base.path or "/", urlencode({"invite": value("invite")}), ""))
    screen = value("screen") if value("screen") in _SCREENS else "upload"
    return public_workflow_url(screen, **{key: value(key) for key in ("route_token", "run_id", "estimate_id", "object_id")})
