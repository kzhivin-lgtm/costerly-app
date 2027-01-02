"""Choose bounded rereads from observed geometry. All returned regions are hypotheses."""

import re
from collections import defaultdict
from itertools import pairwise

from agents.ocr_adapter import _annotation_dict
from agents.detection_view_text import _box


def _regular_run(points):
    """Check a regularly stepped line or a repeated Cartesian grid of numeric labels."""
    total = len(points)
    points = sorted(set(points))
    xs = {x for x, _ in points}
    ys = {y for _, y in points}
    if min(len(xs), len(ys)) >= 4 and len(points) == len(xs) * len(ys) and total > len(points):
        return True
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in pairwise(points)]
    return any(steps[i] == steps[i + 1] == steps[i + 2] for i in range(len(steps) - 2))


def repeated_regions(page):
    candidates = []
    for image in page.get("images", []):
        parent = _box(image)
        if not parent:
            continue
        groups = defaultdict(list)
        annotation = _annotation_dict(image.get("image_annotation")) or {}
        for item in annotation.get("literal_items", []):
            if not isinstance(item, dict) or not any(c.isnumeric() for c in str(item.get("text", ""))):
                continue
            box = item.get("bbox_px") or item.get("bbox_1000") or {}
            if isinstance(box, dict) and all(type(box.get(k)) is int for k in ("x1", "y1")):
                groups[str(item.get("text", ""))].append((box["x1"], box["y1"]))
        for text, points in sorted(groups.items(), key=lambda pair: -len(pair[1])):
            if text and len(points) >= 8 and _regular_run(points):
                candidates.append(
                    {
                        "reason": "regular_dimension_sequence",
                        "text": text,
                        "count": len(points),
                        "bbox": parent,
                        "image_id": image.get("id"),
                    }
                )
                break
    return candidates


def reading_index(p, evidence, pc):
    return {
        r["reading_id"]: r
        for rows in (
            evidence.get("text_blocks", ()),
            evidence.get("literal_items", ()),
            evidence.get("numeric_labels", ()),
            pc.get("google", ()),
            pc.get("groups", ()),
        )
        for r in rows
        if r.get("page_number", p) == p and r.get("reading_id")
    }


def mark_context(refs, views):
    """Locate uncertain item codes and nearby captions in either writing direction."""
    from agents.detection_page_fusion import valid, measurement
    from agents.ocr_conflicts import containing, technical

    # Codes can be numeric with a missing prefix or suffix. A lone decimal,
    # a dimension chain or a letter without a number is not a mark trigger.
    broken = re.compile(r"(?:\d+\s*[-‐‑–/]\s*[\[\]()?]|[\[\]()?]\s*[-‐‑–/]\s*\d+|0\d+[-‐‑–/]\d*)")
    marks, damaged = [], {}
    for rid, row in refs.items():
        text = row.get("text", "").strip()
        if not (box := valid(row.get("bbox"))) or not any(c.isdigit() for c in text):
            continue
        gap = broken.fullmatch(text)
        if not gap and (measurement(text) or not technical(text)):
            continue
        if not containing(box, views):
            continue
        marks.append(box)
        if gap:
            damaged[rid] = box

    def adjacent(b):
        for l, t, r, bottom in marks:
            dx = max(0, b[0] - r, l - b[2])
            dy = max(0, b[1] - bottom, t - b[3])
            # Use the short edge as scale for both vertical and horizontal codes.
            scale = min(r - l, bottom - t)
            if min(dx, dy) <= scale and max(dx, dy) <= 3 * scale:
                return True
        return False

    return damaged, adjacent


def reread_regions(page, evidence, views, *, vectors=()):
    """One decision per printed occurrence, including gaps on a partial OCR page."""
    from agents.detection_page_fusion import valid, same, center, inside, union, reading_key, measurement
    from agents.ocr_conflicts import (
        administrative, comparable_alternatives, complete_readings, conflict_kind,
        containing, provider, support, value_key,
    )

    p = page["page_number"]
    pc = next((x for x in evidence.get("page_comparison", ()) if x["page_number"] == p), {})
    refs = reading_index(p, evidence, pc)
    views = [v for v in views if v["page_number"] == p]
    known = [valid(m.get("bbox")) for m in pc.get("marks", ())]
    confirmed = {
        v for m in pc.get("marks", ()) for k in ("support", "drawing_support") for v in m.get(k, ())
    }
    for ref in tuple(confirmed):
        confirmed.update(refs.get(ref, {}).get("members", ()))
    result = []
    audit = pc["reread_screen"] = []

    def add(reason, box, ids=(), category=None):
        if not box or any(same(box, mark) for mark in known if mark):
            return
        if administrative(box, views):
            audit.append(dict(reason="administrative", bbox=box, refs=list(ids)))
            return
        existing = next((c for c in result if same(c["bbox"], box)), None)
        if existing:
            existing["refs"] = sorted(set(existing["refs"]).union(ids))
            existing["bbox"] = union([existing["bbox"], box])
            return
        region = dict(reason=reason, bbox=box, refs=list(ids))
        if category:
            region["conflict_kind"] = category
        result.append(region)

    from agents import detection_version

    plans = []
    if detection_version.STAGED_MEMBERSHIP:
        from agents.ocr_conflicts import kind
        plans = [v for v in views if kind(v) == "floor_plan"]
        damaged, adjacent = mark_context(refs, views)
        for rid, box in damaged.items():
            if rid not in confirmed:
                add("damaged_mark", box, [rid], "item_mark")
    for group in pc.get("unresolved", ()):
        if confirmed.intersection(group):
            continue
        rows = complete_readings([refs[i] for i in group if i in refs and valid(refs[i].get("bbox"))])
        if not rows or any(same(valid(rows[0]["bbox"]), k) for k in known if k):
            continue
        direction = group in pc.get("direction_conflicts", ())
        if not all(same(valid(rows[0]["bbox"]), valid(r["bbox"])) and
                   comparable_alternatives(rows[0], r) for r in rows):
            continue
        b = union([valid(r["bbox"]) for r in rows])
        owners = containing(b, views)
        if not owners:
            continue
        if administrative(b, owners):
            audit.append(dict(reason="administrative", bbox=b, refs=list(group)))
            continue
        if direction:
            add("direction", b, group, "dimension")
            continue
        if len(rows) < 2:
            continue
        match = support(rows)
        if match in {"06", "09", "60", "90"} and not any(provider(r) == "native" for r in rows):
            add("direction", b, group, "dimension")
            continue
        if match is not None and any(provider(r) == "native" and
                measurement(r["text"]) and value_key(r["text"]) != match for r in rows):
            # Keep native vs optical dimension conflicts for geometric review.
            match = None
        if match is not None or len({value_key(r["text"]) for r in rows}) < 2:
            if match is None and measurement(rows[0]["text"]):
                # Agreement between two synthetic joins is not an independent observation.
                continue
            audit.append(dict(reason="agreement" if match is not None else "equivalent",
                              bbox=b, refs=list(group), winners=[r["reading_id"] for r in rows
                              if match is None or value_key(r["text"]) == match]))
            continue
        category = conflict_kind(rows, owners, refs.values(), vectors)
        if detection_version.STAGED_MEMBERSHIP:
            words = any(any(c.isalpha() for c in r["text"]) for r in rows)
            # Check disputed plan references, comments and schedule text even
            # when no item code was successfully recognized in their vicinity.
            plan_text = plans and words and any(
                v in plans or kind(v) in {"text_notes", "legend", "specification_table", "heading"}
                for v in owners
            )
            if (adjacent(b) and (not category or words)) or (plan_text and category != "dimension"):
                category = "item_mark"
        if category:
            add("conflicting_readings", b, group, category)
        else:
            audit.append(dict(reason="ordinary_text", bbox=b, refs=list(group)))
    for row in evidence.get("ocr_anomalies", ()):
        if row.get("page_number") == p and not row.get("confirmed"):
            add(row["reason"], valid(row.get("bbox")))
    for row in evidence.get("missing_readings", ()):
        if row["page_number"] == p:
            add("visible_unreadable", valid(row.get("bbox")))
    for repeat in repeated_regions(page):
        matching = {valid(m["bbox"]) for m in pc.get("marks", ()) if m.get("method") == "agreement"
                    and reading_key(m["text"]) == reading_key(repeat["text"])
                    and valid(m.get("bbox")) and inside(center(valid(m["bbox"])), repeat["bbox"])}
        if len(matching) < repeat["count"]:
            add(repeat["reason"], repeat["bbox"])
    # A parent image scopes recovery only. It is never a label rectangle.
    for row in evidence.get("literal_items", ()):
        if (row.get("page_number") != p or row.get("source") != "mistral_ocr"
                or "source_bbox_px" not in row or valid(row.get("bbox")) or not row.get("reading_id")):
            continue
        if (parent := valid(row.get("source_image_bbox"))) and not administrative(parent, views):
            result.append(dict(reason="unlocated_label", bbox=parent, refs=[row["reading_id"]]))
    return result


def recover_label(label, rows, siblings):
    """A repeated request to the same OCR provider is not corroboration."""
    from agents.detection_page_fusion import valid, same, reading_key

    key = reading_key(label["text"])
    if sum(other.get("page_number") == label.get("page_number")
           and other.get("source_image_id") == label.get("source_image_id")
           and reading_key(other["text"]) == key for other in siblings) != 1:
        return False
    matches = [r for r in rows if r["source"] == "google_crop" and reading_key(r["text"]) == key]
    if not matches or not all(same(valid(r["bbox"]), valid(matches[0]["bbox"])) for r in matches):
        return False
    label.update(bbox=matches[0]["bbox"], coordinate_basis="corroborated_crop_pixels")
    return True


def filter_crop(rows, region, comparison):
    """Keep only the requested location. A neighbouring word cannot restart a resolved number."""
    from agents.detection_page_fusion import valid, same, inside, center
    from agents.detection_observations import screen

    screen(rows, source="mistral_crop")
    target = region["bbox"]
    marks = [valid(m.get("bbox")) for m in comparison.get("marks", ())]
    out = []
    for row in rows:
        b = valid(row.get("bbox"))
        if not row["text"] or not b or not (inside(center(b), target) or same(target, b)):
            continue
        if region.get("reason") in {"conflicting_readings", "direction"} and not same(b, target):
            continue
        if any(inside(center(b), m) or same(b, m) for m in marks if m):
            continue
        out.append(row)
    return out


def crop_window(region, page_dimensions, raster_size):
    """Convert provider page space to original raster, retain adjacent leaders and captions."""
    w, h = raster_size
    pw, ph = page_dimensions.get("width"), page_dimensions.get("height")
    if not pw or not ph:
        return None
    l, t, r, b = region
    l, r = l * w / pw, r * w / pw
    t, b = t * h / ph, b * h / ph
    dx, dy = max(0.045 * w, 0.08 * (r - l)), max(0.045 * h, 0.08 * (b - t))
    bounds = (max(0, int(l - dx)), max(0, int(t - dy)), min(w, int(r + dx + 1)), min(h, int(b + dy + 1)))
    return bounds if bounds[0] < bounds[2] and bounds[1] < bounds[3] else None


def reconcile_crop(page, region, rows, *, primary=()):
    """The provider identity is invariant across page and crop requests."""
    from agents.detection_page_fusion import valid, same, measurement
    from agents.ocr_conflicts import complete_readings, provider, support, technical, value_key

    eligible = []
    complete = complete_readings(rows)
    for row in complete:
        b = valid(row.get("bbox"))
        if not b:
            continue
        near = [r for r in complete if same(b, valid(r.get("bbox")))]
        key = value_key(row["text"])
        if region.get("conflict_kind") or measurement(row["text"]) or technical(row["text"]):
            # A new crop replaces the earlier vote of its own provider.
            providers = {provider(r) for r in near}
            votes = near + [r for r in primary if provider(r) not in providers
                            and same(b, valid(r.get("bbox")))]
            if region.get("conflict_kind") == "item_mark":
                # The numeric recognizer cannot corroborate a mixed-script code.
                votes = [v for v in votes if provider(v) != "rapid"]
                if measurement(row["text"]) and any(any(c.isalpha() for c in v["text"]) for v in primary):
                    continue
            if support(votes) != key:
                continue
            if region.get("reason") == "direction" and key in {"06", "09", "60", "90"}:
                continue
        elif any(value_key(r["text"]) != key for r in near):
            continue
        eligible.append(row)
    won = bool(eligible) and all(any(same(valid(r["bbox"]), valid(w["bbox"]))
                                    for w in eligible) for r in complete)
    return eligible, dict(
        page_number=page,
        region=region,
        observations=rows,
        accepted=[i for i, r in enumerate(rows) if r in eligible],
        status="confirmed" if won else "disputed",
    )


def resolved_measurements(facts, evidence):
    """Do not use a disputed measurement automatically. Preserve the raw evidence and stable IDs."""
    from agents.detection_page_fusion import same, valid, reading_key, measurement

    from agents.ocr_conflicts import value_key

    blocked = defaultdict(list)
    rejected = defaultdict(list)
    technical = defaultdict(list)
    for vote in evidence.get("reread_decisions", ()):
        category = vote.get("region", {}).get("conflict_kind")
        if category in {"technical", "material"} or (category == "item_mark" and (
            vote["accepted"] or vote["region"]["reason"] == "conflicting_readings"
        )):
            technical[vote["page_number"]].append(vote)
        if vote.get("method") == "dimension_chain":
            for i, row in enumerate(vote["observations"]):
                if i not in vote["accepted"] and (b := valid(row.get("bbox"))):
                    if vote.get("basis") == "pdf_intervals" and any(
                        value_key(vote["observations"][j]["text"]) == value_key(row["text"])
                        and same(b, valid(vote["observations"][j].get("bbox"))) for j in vote["accepted"]
                    ):
                        continue
                    rejected[vote["page_number"], value_key(row["text"])].append(b)
    confirmed = defaultdict(list)
    for pc in evidence.get("page_comparison", ()):
        page = pc["page_number"]
        pending = {ref for group in pc.get("unresolved", ()) for ref in group}
        refs = reading_index(page, evidence, pc)
        for entry in pc.get("reread_screen", ()):
            if entry["reason"] not in {"agreement", "equivalent"}:
                continue
            pending.difference_update(entry["winners"])
            for ref in set(entry["refs"]) - set(entry["winners"]):
                if ref in refs and (b := valid(refs[ref].get("bbox"))):
                    rejected[page, value_key(refs[ref]["text"])].append(b)
        for vote in technical[page]:
            winners = {value_key(vote["observations"][i]["text"]) for i in vote["accepted"]}
            for ref in vote["region"]["refs"]:
                if ref in refs and (b := valid(refs[ref].get("bbox"))):
                    key = value_key(refs[ref]["text"])
                    if key not in winners:
                        rejected[page, key].append(b)
        for mark in pc.get("marks", ()):
            pending.update(mark.get("alternatives", ()))
            # Older receipts list duplicate lines among the rejected IDs.
            # An accepted occurrence survives even if a copy has the same key.
            if measurement(mark.get("text")) and (pos := valid(mark.get("bbox"))):
                confirmed[(page, reading_key(mark["text"]))].append(pos)
        if not pending:
            continue
        for rows in (
            pc.get("groups", ()),
            pc.get("google", ()),
            (d["observation"] for d in pc.get("selection", {}).get("discarded", ())),
            evidence.get("literal_items", ()),
            evidence.get("text_blocks", ()),
            evidence.get("numeric_labels", ()),
        ):
            for r in rows:
                if (
                    r.get("reading_id") in pending
                    and r.get("page_number", page) == page
                    and measurement(r.get("text"))
                ):
                    box = valid(r.get("bbox"))
                    if box:
                        blocked[(page, reading_key(r["text"]))].append(box)
    for vote in evidence.get("reread_decisions", ()):
        for i in vote["accepted"]:
            row = vote["observations"][i]
            confirmed[(vote["page_number"], reading_key(row["text"]))].append(valid(row.get("bbox")))
    result = []
    for fact in facts:
        if rejected and fact.get("text") and any(
            same(valid(fact.get("bbox")), b)
            for b in rejected.get((fact.get("page_number"), value_key(fact["text"])), ())
        ):
            continue
        if measurement(fact.get("text")):
            key = fact["page_number"], reading_key(fact["text"])
            box = valid(fact.get("bbox"))
            if any(same(box, b) for b in blocked.get(key, ())) and not any(
                same(box, b) for b in confirmed.get(key, ())
            ):
                continue
        result.append(fact)
    return result
