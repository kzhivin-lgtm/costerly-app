"""Translate model page confirmations into the existing, strict Discovery island index."""
from collections import defaultdict


def compile_page_receipts(payload, pages):
    expected = set(pages)
    inventory = defaultdict(list)
    groups = payload.get("visual_groups")
    if not isinstance(groups, list):
        return payload, []  # The inventory validator owns structural errors.
    for group in groups:
        if not isinstance(group, dict) or type(group.get("page_number")) is not int:
            return payload, []
        page, gid = group["page_number"], group.get("group_id")
        if page not in expected or not isinstance(gid, str) or not gid:
            return payload, []
        inventory[page].append(gid)
    claims = payload.get("page_coverage")
    if isinstance(claims, dict):
        rows = [{"page_number": p, "visual_group_ids": claims[str(p)]}
                for p in pages if str(p) in claims]
        keys = {str(p) for p in pages}
        extras = [str(k) for k in claims if k not in keys]
    elif isinstance(claims, list):
        rows, extras = claims, []
    else:
        rows, extras = [], []
    by_page = defaultdict(list)
    for row in rows:
        page = row.get("page_number") if isinstance(row, dict) else None
        if type(page) is int and page in expected:
            by_page[page].append(row.get("visual_group_ids"))
        else:
            extras.append(str(page))
    issues = [{"reason": "unexpected_coverage_page", "returned": extras[:12]}] if extras else []
    confirmed = []
    for page in pages:
        ids = inventory[page]
        values = by_page[page]
        if not values:
            continue  # Existing omitted-page receipt and bounded reread.
        reason = None
        if len(values) != 1:
            reason = "duplicate_page_receipt"
        else:
            value = values[0]
            if type(value) is int:
                if value != len(ids):
                    reason = "island_count_mismatch"
            elif isinstance(value, list) and all(isinstance(i, str) for i in value):
                # Historical ID lists: a duplicate of an existing member is
                # redundant. A foreign or missing member needs visual confirmation.
                if set(value) != set(ids):
                    reason = "island_reference_mismatch"
            else:
                reason = "invalid_page_receipt"
        if reason:
            item = {"page": page, "reason": reason, "inventory_count": len(ids)}
            if len(values) == 1 and type(values[0]) is int:
                item["reported_count"] = values[0]
            elif len(values) == 1 and isinstance(values[0], list):
                references = [ref for ref in values[0] if isinstance(ref, str)]
                item["foreign_references"] = sorted(set(references) - set(ids))[:12]
                item["unconfirmed_ids"] = sorted(set(ids) - set(references))[:12]
            issues.append(item)
        else:
            confirmed.append({"page_number": page, "visual_group_ids": ids})
    return {**payload, "page_coverage": confirmed}, issues


def preserves_page_views(original, recovered, page):
    """Require distinct corroborating footprints when replacing an unconfirmed page."""
    from agents.detection_shared_sources import rectangle
    from agents.detection_view_coverage import area, overlap

    def boxes(rows):
        return [rectangle(row.get("core_bbox") or row.get("bbox")) for row in rows
                if row["page_number"] == page]
    previous, current = boxes(original), boxes(recovered)
    if not previous:
        return True
    if len(previous) > len(current) or None in previous or None in current:
        return False
    # Reject ambiguous best matches; two previous views cannot use the same successor.
    used = set()
    for old in previous:
        scores = []
        for index, new in enumerate(current):
            intersection = overlap(old, new)
            iou = intersection / (area(old) + area(new) - intersection)
            if iou >= .5:
                scores.append((iou, index))
        scores.sort(reverse=True)
        if (not scores or scores[0][1] in used
                or (len(scores) > 1 and scores[0][0] == scores[1][0])):
            return False
        used.add(scores[0][1])
    return True
