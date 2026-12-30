"""7.1. Preserve linked labels and separate printed dimensions from contextual numbers."""

import math
import re
from collections import defaultdict

from agents.detection_page_fusion import center, inside, valid
from agents.dimension_geometry import levels
from agents.dimension_normalization import coverage
from agents.island_checks import FIELD
from agents.island_classification import VIEW_CAPTION
from agents.island_inventory import area, intersection
from agents.membership_inventory import is_membership_view
from agents.schemas.detection_registry_schema import requires_technical_attachment


def stamp_corrections(islands, lines, groups, facts, anch):
    # Scope: only challenge drawing labels. No new class, ID, product or crop.
    by = defaultdict(dict)
    for f in facts:
        b = valid(f.get("bbox"))
        if b:
            for i in f["island_ids"]:
                by[i][(b, f["text"])] = f

    def fields(gid):
        return {term.casefold() for b, t in by[gid] for term in FIELD.findall(t)}

    parents = [
        (i, v)
        for i, v in islands.items()
        if v["t"] == "title_block" and len(fields(i)) >= 2
    ]
    logs = {}
    for g in groups:
        if g.get("role") != "Product View" and g["representation_kind"] != "section":
            continue
        gid = g["group_id"]
        v = islands[gid]
        text = " ".join(t for b, t in by[gid])
        letters = sum(c.isalpha() for c in text)
        digits = sum(c.isdigit() for c in text)
        # Text dominance opens a check, never vetoes a drawing on its own.
        if letters <= digits:
            continue
        x, y, r, b = v["bbox"]
        support = [
            i
            for i, u in parents
            if u["p"] == v["p"]
            and intersection(v["bbox"], u["bbox"]) >= 0.90 * area(v["bbox"])
        ]
        rails = [set(), set()]
        for j in v.get("vector_indices", []):
            if not 0 <= j < len(lines):
                continue
            line = lines[j]
            p, q = line["start"], line["end"]
            if abs(p["x"] - q["x"]) >= 0.15 * (r - x) and y <= p["y"] <= b:
                rails[0].add(round(p["y"]))
            if abs(p["y"] - q["y"]) >= 0.15 * (b - y) and x <= p["x"] <= r:
                rails[1].add(round(p["x"]))
        # A confirmed larger stamp is required for automatic changes.
        own = [f for f in by[gid].values() if len(f["island_ids"]) == 1]
        projection = any(VIEW_CAPTION.search(t) for _, t in by[gid]) or any(
            anch.get(f["fact_id"]) and f.get("ocr_kind") == "dimensions" for f in own
        )
        stamp = bool(
            support
            and len(fields(gid)) >= 2
            and min(map(len, rails)) >= 2
            and not projection
        )
        row = {
            "letters": letters,
            "digits": digits,
            "fields": len(fields(gid)),
            "grid": list(map(len, rails)),
            "parent": support,
            "projection": projection,
            "old": [v["t"], v["role"]],
            "changed": stamp,
        }
        if stamp:
            logs[gid] = row
    return logs


def apply_stamp_corrections(changes, payload, report):
    """Change only the type and its derived role. Preserve the original decision audit."""
    if not changes:
        return
    from agents.island_inventory import role

    report.setdefault("classification", {})["nested_title_blocks"] = changes
    indexed = report["islands"]
    by_key = {r["group_id"]: r for r in payload["classifications"]}
    for g in payload["visual_groups"]:
        key = g["group_id"]
        if key not in changes:
            continue
        v = indexed[key]
        v["t"] = g["representation_kind"] = "title_block"
        v["role"] = g["role"] = role(v)
        by_key[key].update(
            role=v["role"], classification_reason=v["role"] + " / title_block"
        )
        for sheet in report.get("sheets", ()):
            if sheet.get("p") != v["p"]:
                continue
            for item in sheet.get("islands", ()):
                if (
                    item.get("bbox") == v["bbox"]
                    and item.get("core_bbox") == v["core_bbox"]
                    and item.get("t") == changes[key]["old"][0]
                ):
                    item["t"] = "title_block"


def compatible_anchors(packs, anchors, parsed):
    # Extra bare extension intersections can be construction geometry.
    # Use the existing per-region scale vote. Never infer a new printed value.
    from agents.detection_dimensions import _scale

    clean = anchors.copy()
    for v in packs:
        estimates = set()
        unmarked = set()
        rows = []
        for f in v["source_facts"]:
            sid = f["fact_id"]
            pair = parsed.get(sid)
            if not pair or not anchors.get(sid):
                continue
            value = float(pair[0])
            if not value or not math.isfinite(value):
                continue
            kind, span = anchors[sid]
            if pair[1]:
                # A local unit does not participate in fitting the default scale.
                continue
            length = math.dist(span.start, span.end)
            (unmarked if kind == "extension" else estimates).add(
                (length / value, value)
            )
            rows.append((sid, value, kind, length))
        scale = _scale(estimates) or _scale(estimates | unmarked)
        for sid, value, kind, length in rows:
            if (kind == "extension" and not scale) or (
                scale and abs(length - scale * value) > max(1.0, 0.018 * scale * value)
            ):
                clean[sid] = None
    return clean


LETTER = r"[^\W\d_]"
DASH = r"\s*[-‐‑–−]\s*"
MARK = re.compile(rf"({LETTER}+){DASH}(\d+)")
SCALE = re.compile(r"(\d+)\s*:\s*(\d+)")
CAP = re.compile(rf"({LETTER}+)\s+(\d+)")
CUT = re.compile(rf"(?:{LETTER}+\s+)?(\d+){DASH}({LETTER})")
REPEATED = re.compile(rf"({LETTER}){DASH}\1\b", re.IGNORECASE)
NOTE = re.compile(r"([^\d\s][^\d\n]{1,22}?)\s+(\d+)")


def tidy(text):
    return text.strip(" \t\n|[]()").casefold()


def service(facts, anchors):
    """Use the full overlapping line to interpret bare numeric sub-tokens.
    An OCR line may be at a different baseline from a PDF label. Only allow
    a shifted section marker if a repeated letter corroborates the glyph.
    """
    by_page = defaultdict(list)
    captions = defaultdict(set)
    cuts = defaultdict(list)
    notes = defaultdict(list)
    digits = []
    for f in facts:
        b = valid(f.get("bbox"))
        if not b:
            continue
        t = tidy(f["text"])
        p = f["page_number"]
        if t.isdecimal():
            digits.append((f, b, t))
            continue
        if not t or "\n" in t:
            continue
        if m := REPEATED.search(t):
            cuts[p, m[1]].append(b)
        if not any(a.isdigit() for a in t):
            continue
        if m := SCALE.fullmatch(t):
            # A dropped colon can also yield the concatenated digits.
            for n in {m[1], m[2], m[1] + m[2]}:
                by_page[p, n].append((f, b, "scale"))
        elif (m := MARK.fullmatch(t)) and len(m[1]) >= 2:
            by_page[p, m[2]].append((f, b, "mark"))
        elif m := CUT.fullmatch(t):
            if VIEW_CAPTION.search(t):
                by_page[p, m[1]].append((f, b, "section"))
            else:
                by_page[p, m[1]].append((f, b, "section?", m[2]))
        elif (m := CAP.fullmatch(t)) and VIEW_CAPTION.search(m[1]):
            captions[p].add(m[1])
            by_page[p, m[2]].append((f, b, "caption"))
        elif (m := NOTE.fullmatch(t)) and f.get("ocr_kind") == "materials_technical":
            notes[p, m[2]].append((f, b, m[1]))
    for (p, n), lines in notes.items():
        for f, b, word in lines:
            # A one-glyph omission is credible only with a matching local
            # caption vocabulary. An ordinary note needs a second source.
            if len(word) >= 3 and any(
                word == known[:i] + known[i + 1 :]
                for known in captions[p]
                for i in range(len(known))
            ):
                by_page[p, n].append((f, b, "caption_ocr"))
            elif len(word) >= 3 and any(
                o["source"] != f["source"] and coverage(b, q) >= 0.75
                for o, q, _ in lines
            ):
                by_page[p, n].append((f, b, "note"))
    blocked = {}
    for f, b, n in digits:
        p = f["page_number"]
        sid = f["fact_id"]
        if not n.strip("0"):
            # An all-zero token cannot describe a positive span. Keep datum
            # information at source. Report separately from service labels.
            blocked[sid] = {"reason": "zero", "proof": []}
            continue
        for row, q, kind, *rest in by_page[p, n]:
            if not inside(center(b), q) or coverage(b, q) < 0.5:
                continue
            if kind == "section?":
                h = q[3] - q[1]
                if not any(
                    a[0] <= center(q)[0] <= a[2]
                    and abs(center(a)[1] - center(q)[1]) <= h
                    for a in cuts[p, rest[0]]
                ):
                    continue
                kind = "section"
            if kind in ("note", "caption_ocr") and (
                anchors.get(sid) or row["source"] != f["source"]
            ):
                continue
            blocked[sid] = {"reason": kind, "proof": [row["fact_id"]]}
            if kind == "note":
                blocked[sid]["proof"] += [
                    o["fact_id"]
                    for o, a, _ in notes[p, n]
                    if o["source"] != row["source"] and coverage(a, q) >= 0.75
                ]
            break
    return blocked


def select_labels(groups, facts, parsed, anchors, markers, package_builder):
    tech = [
        g
        for g in groups
        if is_membership_view(g)
        and not requires_technical_attachment(g["representation_kind"])
    ]
    pv = {g["group_id"] for g in tech}
    packs = package_builder(
        visual_groups=tech,
        source_facts=facts,
        group_bboxes={g["group_id"]: g["bbox"] for g in tech},
        group_core_bboxes={
            g["group_id"]: g.get("core_bbox") or g["bbox"] for g in tech
        },
    )
    # Sections can corroborate another view but cannot create an item.
    occupied = {i for p in packs for i in p["source_fact_ids"]}
    sections = {
        g["group_id"]: g
        for g in groups
        if g["representation_kind"] == "section"
        and g.get("role") == "Supporting Evidence"
    }
    direct = defaultdict(list)
    for f in facts:
        ids = f["island_ids"]
        if len(ids) != 1 or ids[0] not in sections or f["fact_id"] in occupied:
            continue
        box = valid(f.get("bbox"))
        if box and inside(center(box), valid(sections[ids[0]]["bbox"])):
            direct[ids[0]].append(f)
    packs.extend(
        {"visual_group_id": gid, "bbox": g["bbox"], "source_facts": direct[gid]}
        for gid, g in sections.items()
    )
    clean = compatible_anchors(packs, anchors, parsed)
    blocked = service(facts, clean)
    for sid, reason in levels(facts, markers, clean).items():
        blocked.setdefault(sid, reason)
    for p in packs:
        p["source_facts"] = [
            r
            for r in p["source_facts"]
            if r["fact_id"] in parsed and r["fact_id"] not in blocked
        ]
    return packs, pv, clean, blocked


def document_fields(rows):
    if any(VIEW_CAPTION.search(r["text"]) for r in rows):
        return False
    fields = {t.casefold() for r in rows for t in FIELD.findall(r["text"])}
    if len(fields) < 2:
        return False
    text = " ".join(r["text"] for r in rows)
    return sum(c.isalpha() for c in text) > sum(c.isdigit() for c in text)


def _guarded_axes(row, source, other, anchor, sizes, pages):
    """One outlying label is insufficient. Reject mixed or nested drawing cores."""

    def separate(a, b):
        return any(a[i + 2] < b[i] or b[i + 2] < a[i] for i in (0, 1))

    box = valid(row.get("bbox"))
    a, b = valid(source.get("core_bbox")), valid(other.get("core_bbox"))
    outer = valid(other.get("bbox"))
    if not all((a, b, outer, box)) or not inside(center(box), outer):
        return None
    if not separate(a, b) or not separate(a, outer):
        return None

    def distance(pt, rect):
        return sum(max(0, rect[i] - pt[i], pt[i] - rect[i + 2]) ** 2 for i in (0, 1))

    def closer(pt):
        return distance(pt, b) < distance(pt, a)

    mid = center(box)
    axes = [i for i in (0, 1) if b[i] <= mid[i] <= b[i + 2]]
    if (
        len(axes) != 1
        or not closer(mid)
        or not all(closer((x, y)) for x in box[::2] for y in box[1::2])
    ):
        return None
    if anchor:
        p = row["page_number"]
        seg = anchor[1]
        page = pages[p]
        w, h = sizes[p]
        if seg.axis != axes[0] or not all(
            closer((x * w / page.width, y * h / page.height))
            for x, y in (seg.start, seg.end)
        ):
            return None
    return axes[0]


def resolve_overlap(
    packs, groups, primary, facts, parsed, anchors, clean, sizes, pages
):
    """Narrow only the numeric working copy. Keep 6.3 links and eligibility intact."""
    by_id = {g["group_id"]: g for g in groups}
    proposals = defaultdict(dict)
    for pack in packs:
        src = pack["visual_group_id"]
        if src not in primary:
            continue
        for row in pack["source_facts"]:
            ids = row["island_ids"]
            if row.get("ocr_kind") != "dimensions" or len(ids) != 2 or src not in ids:
                continue
            dst = ids[0] if ids[1] == src else ids[1]
            other = by_id.get(dst)
            if (
                not other
                or dst in primary
                or other["representation_kind"]
                in {
                    "title_block",
                    "specification_table",
                    "legend",
                    "text_notes",
                    "cover",
                    "sheet_index",
                    "heading",
                    "material_sample",
                    "photograph",
                    "render",
                }
            ):
                continue
            sid = row["fact_id"]
            axis = _guarded_axes(row, by_id[src], other, anchors.get(sid), sizes, pages)
            if axis is not None:
                proposals[src, dst][sid] = (axis, row)
    moved = {}
    additions = defaultdict(list)
    for (_, dst), items in proposals.items():
        if {axis for axis, _ in items.values()} != {0, 1} or len(
            {parsed[sid][0] for sid in items}
        ) < 2:
            continue
        if document_fields([r for r in facts if dst in r["island_ids"]]):
            continue
        for sid, (_, row) in items.items():
            moved[sid] = dst
            additions[dst].append(row)
    if not moved:
        return facts, clean
    for pack in packs:
        pack["source_facts"] = [
            r for r in pack["source_facts"] if r["fact_id"] not in moved
        ]
        pack["source_facts"].extend(additions.get(pack["visual_group_id"], ()))
    scoped = [
        dict(r, island_ids=[moved[r["fact_id"]]]) if r["fact_id"] in moved else r
        for r in facts
    ]
    return scoped, compatible_anchors(packs, anchors, parsed)
