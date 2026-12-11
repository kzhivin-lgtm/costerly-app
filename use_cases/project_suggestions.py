"""Company-owned Partner/Project choices; matching never creates an entity."""
from __future__ import annotations

import re


def canonical_key(value):
    text = re.sub(r"\s+", " ", str(value or "")).strip().casefold()
    return "" if text in {"", "unknown", "none", "null", "-", "—"} else text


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
