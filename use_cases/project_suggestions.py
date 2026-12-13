"""Company-owned Partner/Project choices; matching never creates an entity."""
from __future__ import annotations

import re
import unicodedata


def canonical_key(value):
    text = re.sub(r"\s+", " ", str(value or "")).strip().casefold()
    return "" if text in {"", "unknown", "none", "null", "-", "—"} else text


def _name_tokens(name):
    text = unicodedata.normalize("NFKC", canonical_key(name))
    return re.findall(r"[^\W_]+", text, flags=re.UNICODE)


def _single_edit(left, right):
    if len(left) > len(right):
        left, right = right, left
    if len(right) - len(left) > 1:
        return False
    index = next((i for i, c in enumerate(left) if c != right[i]), len(left))
    if len(left) != len(right):
        return left[index:] == right[index + 1:]
    return (left[index + 1:] == right[index + 1:]
            or (left[index:index + 2] == right[index:index + 2][::-1]
                and left[index + 2:] == right[index + 2:]))


def confirmed_partner_name(catalog, name):
    """Only reconcile an OCR suggestion to a unique company-owned partner."""
    wanted = _name_tokens(name)
    if not wanted:
        return name
    exact, near = [], []
    for row in catalog.get("organizations", ()):
        candidate = _name_tokens(row["name"])
        if wanted == candidate:
            exact.append(row["name"])
        elif len(wanted) == len(candidate) and len(wanted) > 1:
            pairs = list(zip(wanted, candidate))
            differences = [(a, b) for a, b in pairs if a != b]
            if (len(differences) == 1 and any(a == b and len(a) >= 3 for a, b in pairs)
                    and min(map(len, differences[0])) >= 4 and _single_edit(*differences[0])):
                near.append(row["name"])
    matches = exact or near
    return matches[0] if len(matches) == 1 else name


def load_project_suggestions(client, company_id):
    result = {}
    for table, key, columns in (
        ("organizations", "organization_id", "organization_id,name,is_partner,is_client"),
        ("project_history_projects", "project_id", "project_id,name,partner_organization_id,client_name,status"),
    ):
        rows, offset = [], 0
        while True:
            query = client.table(table).select(columns).eq("company_id", str(company_id))
            if table == "organizations":
                query = query.or_("is_partner.eq.true,is_client.eq.true")
            page = query.order(key).range(offset, offset + 999).execute().data or []
            rows.extend(page)
            if len(page) < 1000:
                break
            offset += len(page)
        result[table] = [row for row in rows if canonical_key(row.get("name"))]
    organizations = result["organizations"]
    result["organizations"] = [row for row in organizations if row.get("is_partner")]
    result["clients"] = [row for row in organizations if row.get("is_client")]
    result["projects"] = result.pop("project_history_projects")
    return {"company_id": str(company_id), **result}


def matching_project(catalog, *, partner, project):
    """Resolve only a unique canonical match after an explicit choice/commit."""
    partners = [row for row in catalog.get("organizations", [])
                if canonical_key(row["name"]) == canonical_key(partner)] if canonical_key(partner) else []
    if canonical_key(partner) and len(partners) != 1:
        return None
    parent = str(partners[0]["organization_id"]) if partners else ""
    matches = [row for row in catalog.get("projects", [])
               if canonical_key(row["name"]) == canonical_key(project)
               and str(row.get("partner_organization_id") or "") == parent]
    return matches[0] if len(matches) == 1 else None


def selected_project_id(selection, *, company_id, project_name, partner):
    if not isinstance(selection, dict) or str(selection.get("company_id")) != str(company_id):
        return None
    if canonical_key(selection.get("project_name")) != canonical_key(project_name):
        return None
    if canonical_key(selection.get("partner")) != canonical_key(partner):
        return None
    return selection.get("project_id")
