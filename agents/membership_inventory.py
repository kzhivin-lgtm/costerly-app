"""Membership 6.1. Keep the island identity separate from eligibility for a technical group."""

import re

ROLES = frozenset({"Product View", "Supporting Evidence", "Document Context"})
_ISSUED = re.compile(r"sheet-([1-9][0-9]*)-view-([1-9][0-9]*)")


def island_order(key, page):
    """A filtered selection keeps its original page and may have gaps in the sequence."""
    match = _ISSUED.fullmatch(key) if isinstance(key, str) else None
    if match and int(match[1]) == page:
        return page, int(match[2])
    return None


def is_membership_view(group):
    """Current technical / attachment crop scope. References never start an item."""
    if "role" not in group:
        return group.get("evidence_class") == "object_evidence"
    return group["role"] == "Product View" or (
        group["role"] == "Supporting Evidence"
        and group["representation_kind"] in {"render", "photograph"}
        and "reference" not in group.get("mods", ())
    )


def island_metadata(key, view, indexed):
    fields = {"role": view["role"]}
    if view.get("mods"):
        fields["mods"] = list(view["mods"])
    parent = view.get("detail_parent")
    if ("detail" in view.get("mods", ()) and isinstance(parent, str)
            and parent != key and parent in indexed):
        fields["detail_parent"] = parent
    if view["t"] == "heading" and view.get("heading_scope"):
        scope = view["heading_scope"]
        if scope == "page":
            fields["heading_scope"] = scope
        elif isinstance(scope, list):
            targets = [gid for gid in scope if gid in indexed and gid != key
                       and indexed[gid]["p"] == view["p"]]
            if targets:
                fields["heading_scope"] = targets
    return fields


def validate_inventory(groups, indexed):
    """Check the join against the frozen Discovery result, including cached proposals."""
    from agents.detection_page_fusion import rectangle

    if len(groups) != len(indexed) or {g["group_id"] for g in groups} != indexed.keys():
        raise ValueError("Membership needs every issued island exactly once")
    for group in groups:
        key = group["group_id"]
        view = indexed[key]
        expected = island_metadata(key, view, indexed)
        if (not island_order(key, view["p"])
                or group["page_number"] != view["p"]
                or group["representation_kind"] != view["t"]
                or group["bbox"] != rectangle(view["bbox"])
                or group["core_bbox"] != rectangle(view["core_bbox"])
                or any(group.get(k) != expected.get(k)
                       for k in ("role", "mods", "detail_parent", "heading_scope"))):
            raise ValueError(f"Membership island differs from Discovery: {key}")


def inventory_line(row, bounds, size):
    """The overview uses page pixels in its own frame. Both original boxes stay in Python."""
    parts = [row["group_id"], f'P{row["page_number"]}', f'Type={row["representation_kind"]}',
             f'Role={row["role"]}']
    if row.get("mods"):
        parts.append("mods=" + ",".join(row["mods"]))
    if row.get("detail_parent"):
        parts.append("detail_parent=" + row["detail_parent"])
    if row.get("heading_scope"):
        scope = row["heading_scope"]
        parts.append("heading_scope=" + (scope if isinstance(scope, str) else ",".join(scope)))
    parts.append(f"BBox={bounds} in {size[0]}x{size[1]}")
    return "|".join(parts)
