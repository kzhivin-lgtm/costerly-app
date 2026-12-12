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


def sheet_inventory_schema(schema, pages):
    """Each sheet owns its views. The provider never generates a join key or count."""
    fields = schema["properties"]
    group = fields["visual_groups"]["items"]["properties"]
    classification = fields["classifications"]["items"]["properties"]
    card_fields = {k: v for k, v in group.items() if k not in {"group_id", "page_number"}}
    card_fields.update({k: v for k, v in classification.items() if k != "group_id"})
    required_card = [k for k in fields["visual_groups"]["items"]["required"]
                     if k not in {"group_id", "page_number"}]
    required_card.extend(k for k in fields["classifications"]["items"]["required"] if k != "group_id")
    card = {"type": "object", "additionalProperties": False,
            "properties": card_fields, "required": required_card}
    sheet = {"type": "object", "additionalProperties": False, "required": ["page_number", "views"],
             "properties": {"page_number": {"type": "integer", "enum": list(pages)},
                            "views": {"type": "array", "items": card}}}
    retained = {k:v for k,v in fields.items() if k not in {"visual_groups","classifications","page_coverage"}}
    return {**schema, "required": ["sheets", *retained],
            "properties": {"sheets": {"type":"array","items":sheet}, **retained}}


def decode_sheet_inventory(payload, pages):
    """Convert provider rows into the established registry shape before any consumer sees them."""
    import json
    by_page = defaultdict(list)
    issues = []
    sheets = payload["sheets"]
    for row in sheets if isinstance(sheets, list) else []:
        number = row.get("page_number") if isinstance(row, dict) else None
        if type(number) is not int or number not in pages:
            issues.append({"reason":"unexpected_sheet", "returned":str(number)[:64]})
            continue
        by_page[number].append(row.get("views"))

    groups, classes, coverage = [], [], []
    for page in pages:
        rows = by_page[page]
        if not rows:
            continue
        # Repeated identical receipts carry no extra evidence. Conflicting rows need a reread.
        if not isinstance(rows[0], list):
            issues.append({"page":page, "reason":"invalid_sheet"})
            continue
        conflicting = any(other != rows[0] for other in rows[1:])
        if conflicting:
            issues.append({"page":page, "reason":"ambiguous_sheet_rows", "alternatives":rows[1:]})
        cards = rows[0]
        valid_cards = [c for c in cards if isinstance(c, dict)
                       and c.get("evidence_class") in ("object_evidence", "document_context")
                       and isinstance(c.get("classification_reason"), str)]
        complete = len(valid_cards) == len(cards)
        if not complete:
            issues.append({"page":page, "reason":"invalid_sheet_card", "invalid_count":len(cards)-len(valid_cards)})
        # Independent of sheet order, batching, and provider array order.
        keys = ("top_left_y","top_left_x","bottom_right_y","bottom_right_x")
        def order(card):
            box = card.get("core_bbox") or card.get("bbox") or {}
            return (tuple(box.get(k,0) if type(box.get(k)) is int else 0 for k in keys)
                    if isinstance(box,dict) else (0,0,0,0), json.dumps(card,sort_keys=True))
        ids = []
        for ordinal,card in enumerate(sorted(valid_cards,key=order),1):
            gid = f"sheet-{page}-view-{ordinal}"
            ids.append(gid)
            groups.append({**{k:v for k,v in card.items() if k not in {"evidence_class","classification_reason"}},
                           "page_number":page,"group_id":gid})
            classes.append({"group_id":gid, "evidence_class":card["evidence_class"],
                            "classification_reason":card["classification_reason"]})
        if complete and not conflicting:
            coverage.append({"page_number":page,"visual_group_ids":ids})
    return {**{k:v for k,v in payload.items() if k!="sheets"},
            "visual_groups":groups,"classifications":classes,"page_coverage":coverage}, issues


def scoped_candidate_exceptions(rows, issued):
    """Only confirmed exceptions may remove a source candidate from later consideration."""
    by_id = defaultdict(set)
    invalid = []
    if not isinstance(rows, list):
        return [], [{"reason": "invalid_candidate_exception_list"}]
    for row in rows:
        key = row.get("candidate_region_id") if isinstance(row, dict) else None
        reason = row.get("reason") if isinstance(row, dict) else None
        if (not isinstance(key, str) or key not in issued or not isinstance(reason, str)
                or not reason.strip() or set(row) != {"candidate_region_id", "reason"}):
            invalid.append({"reason": "invalid_candidate_exception", "returned": str(key)[:120]})
            continue
        by_id[key].add(reason.strip())
    valid = []
    for key, reasons in by_id.items():
        if len(reasons) == 1:
            valid.append({"candidate_region_id": key, "reason": next(iter(reasons))})
        else:
            invalid.append({"reason": "conflicting_candidate_exceptions", "candidate_region_id": key})
    return valid, invalid


def isolate_geometry(payload, issues, expected_pages):
    """Keep original independent views and withdraw receipts with unresolved technical geometry."""
    rejected = {issue["group_id"] for issue in issues}
    if not rejected or any(issue["page_number"] not in expected_pages for issue in issues):
        return None
    classes = {row["group_id"]: row for row in payload["classifications"]}
    kept, withheld, disputed = [], [], set()
    for group in payload["visual_groups"]:
        gid = group["group_id"]
        if gid not in rejected:
            kept.append(group)
            continue
        category = classes[gid]
        withheld.append({**group, **category})
        if (category["evidence_class"] != "document_context"
                or group.get("representation_kind") not in {"title_block", "title_page", "cover_page"}):
            disputed.add(group["page_number"])
    if not any(classes[g["group_id"]]["evidence_class"] == "object_evidence"
               and g["representation_kind"] != "presentation_render" for g in kept):
        return None
    coverage = []
    for row in payload["page_coverage"]:
        if row["page_number"] not in disputed:
            ids = [gid for gid in row["visual_group_ids"] if gid not in rejected]
            coverage.append({**row, "visual_group_ids": ids})
    cleaned = {**payload, "visual_groups": kept, "page_coverage": coverage,
               "classifications": [row for gid, row in classes.items() if gid not in rejected]}
    return cleaned, disputed, withheld


def review_pages(usage):
    gaps = usage.get("discovery_coverage_gaps", {}) if isinstance(usage,dict) else {}
    return sorted({p for p in gaps.get("review_pages", []) if type(p) is int and p > 0})
