"""Optional explicit view and printed item references. No item ownership decisions."""

import re
from collections import Counter, defaultdict

from agents.detection_page_fusion import center, valid
from agents.detection_projections import FRONT, TOP, near
from agents.membership_ocr import MARKED_VIEW

PLAN = re.compile(r"^(?:plan|план|תכנית|תוכנית)\b", re.I)
INDEX = re.compile(r"\s*\[\s*(\d+[a-z]?)\s*\]\s*$", re.I)
LETTER = re.compile(r"[^\W\d_]", re.I)


def uniq(values):
    return next(iter(values)) if len(values) == 1 else None


def paired_marks(printed):
    by = defaultdict(set)
    keys = {}
    for p, items in printed.items():
        ids = {r["mark"].casefold() for r in items}
        keys[int(p)] = ids
        for code in ids:
            by[code].add(int(p))
    return {
        tuple(sorted(pages)): code
        for code, pages in by.items()
        if len(pages) == 2 and all(len(keys[p]) == 1 for p in pages)
    }


def aligned(row, box):
    # The long axis of an elevation caption lies along the corresponding view edge.
    x, y, r, b = valid(row["bbox"])
    i = int(b - y > r - x)
    mid = center((x, y, r, b))[i]
    return box[i] <= mid <= box[i + 2] and near(box, row, 6)


def layout(boxes, rows, glyphs, expected):
    # Retain the 7.6 full-caption vocabulary and proximity window.
    by_label = defaultdict(set)
    refs = defaultdict(set)
    calls = defaultdict(lambda: defaultdict(set))
    plans = set()
    conflict = False
    for row in rows:
        if row.get("coordinate_basis") == "unlocalized" or not valid(row.get("bbox")):
            continue
        raw = row["text"].strip()
        sid = row["fact_id"]
        index = INDEX.search(raw)
        text = INDEX.sub("", raw)
        caption = FRONT.fullmatch(text)
        if caption or PLAN.search(text) or TOP.fullmatch(text):
            if index and (index[1].casefold().lstrip("0") or "0") != expected:
                conflict = True
            if caption:
                key = caption[1].casefold()
                for u, box in boxes.items():
                    if aligned(row, box):
                        by_label[key].add(u)
                        refs[key, u].add(sid)
            else:
                plans.update(u for u, b in boxes.items() if aligned(row, b))
        elif sid in glyphs or LETTER.fullmatch(raw):
            if row.get("dimension_chain"):
                continue
            uid = uniq({u for u, box in boxes.items() if near(box, row)})
            if uid:
                calls[uid][raw.casefold()].add(sid)
    if conflict:
        return None
    # A wide crop can cover its neighbour. A caption with just one placement
    # fixes that view before we consider another caption in the overlap.
    fixed = {}
    pending = {key: set(us) for key, us in by_label.items()}
    while pending:
        singles = {key: uniq(us) for key, us in pending.items() if len(us) == 1}
        if not singles:
            break
        counts = Counter(singles.values())
        for key, u in singles.items():
            if counts[u] == 1:
                fixed[key] = (u, sorted(refs[key, u]))
            del pending[key]
        for rest in pending.values():
            rest.difference_update(counts)
    return plans, calls, fixed, set(by_label)


def matches(left, right, glyphs):
    plans, calls, local, all_local = left
    targets = right[2]
    for u, letters in calls.items():
        possible = {t for t in letters.keys() & targets.keys() if t not in all_local}
        graphic = {t for t in possible if set(letters[t]) & glyphs}
        anchored = u in plans or any(
            local[t][0] != u for t in letters.keys() & local.keys()
        )
        if not graphic and (not anchored or len(possible) < 2):
            continue
        for t in sorted(possible):
            if t not in graphic and (
                not anchored or len(possible) < 2 or not LETTER.fullmatch(t)
            ):
                continue
            v, refs = targets[t]
            yield (
                tuple(sorted((u, v))),
                dict(
                    label=t,
                    source=u,
                    target=v,
                    call_refs=sorted(letters[t]),
                    caption_refs=refs,
                ),
            )


def marked_views(readings, pages):
    """A unique pair of explicitly item-marked view captions can bridge any page distance."""

    marks = defaultdict(lambda: defaultdict(set))
    for fact in readings:
        view = fact.get("visual_group_id")
        if view not in pages or fact.get("coordinate_basis") == "unlocalized":
            continue
        text = fact["text"].strip()
        if len(text) > 100 or not MARKED_VIEW.match(text):
            continue
        tokens = re.findall(
            r"\[\s*(\d+[A-Za-z]?)\s*\]|(?:item|unit|פריט)\s*[-#:]?\s*(\d+[A-Za-z]?)\b",
            text,
            re.I,
        )
        if len(tokens) == 1:
            marks[(tokens[0][0] or tokens[0][1]).casefold()][view].add(fact["fact_id"])

    for mark, candidates in sorted(marks.items()):
        if len(candidates) == 2:
            a, b = sorted(candidates)
            if pages[a] != pages[b]:
                yield (a, b), mark, candidates[a] | candidates[b]


def projection_links(groups, readings, printed, markers):
    pairs = paired_marks(printed)
    if not pairs:
        return {}
    boxes = defaultdict(dict)
    for g in groups:
        box = valid(g.get("core_bbox") or g.get("bbox"))
        if box:
            boxes[g["page_number"]][g["group_id"]] = box
    active = {p for pq in pairs for p in pq}
    grouped = defaultdict(list)
    for row in readings:
        if row["page_number"] in active:
            grouped[row["page_number"]].append(row)
    pages = {}
    suggestions = defaultdict(list)
    glyphs = set(markers)
    for (p, q), code in sorted(pairs.items()):
        if not boxes[p] or not boxes[q]:
            continue
        for t in [p, q]:
            if t not in pages:
                pages[t] = layout(boxes[t], grouped[t], glyphs, code)
        if not (pages[p] and pages[q]):
            continue
        for i, j in ((p, q), (q, p)):
            for edge, record in matches(pages[i], pages[j], glyphs):
                suggestions[edge].append(dict(number=code, **record))
    # Each callout must have one identified source and one identified target.
    count = Counter(
        (r["target"], r["label"]) for rs in suggestions.values() for r in rs
    )
    return {
        e: rs[0]
        for e, rs in suggestions.items()
        if len(rs) == 1 and count[rs[0]["target"], rs[0]["label"]] == 1
    }
