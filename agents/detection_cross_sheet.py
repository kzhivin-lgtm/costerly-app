"""Bounded, deterministic cross-sheet nominations on frozen Membership views."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from decimal import Decimal

from agents.schemas.detection_registry_schema import compile_detection_v5_dimension_graph


def cross_sheet_pairs(inventory, groups):
    pages = {group["group_id"]: group["page_number"] for group in groups}
    values = {row["group_id"]: {Decimal(str(m["value_mm"])) for m in row["occurrences"]
                                if m.get("value_mm") is not None and Decimal(str(m["value_mm"])) > 0}
              for row in inventory if row["group_id"] in pages}
    frequency = Counter(v for dimensions in values.values() for v in dimensions)
    index = defaultdict(lambda: defaultdict(set))
    for view, dimensions in values.items():
        for value in dimensions:
            index[pages[view]][value].add(view)
    keys = {page: sorted(postings) for page, postings in index.items()}
    nominations = {}
    tolerance = Decimal(".98")
    for view, dimensions in values.items():
        rank = []
        for distance in (1, 2):
            hits = defaultdict(set)
            for page in (pages[view] - distance, pages[view] + distance):
                page_keys = keys.get(page, [])
                for value in dimensions:
                    for matched in page_keys[bisect_left(page_keys, value*tolerance):
                                             bisect_right(page_keys, value/tolerance)]:
                        for other in index[page][matched]:
                            hits[other].add((value, matched))
            for other, pairs in hits.items():
                left, right = set(), set()
                rarity = 0
                for a, b in sorted(pairs, key=lambda pair: (abs(pair[0]-pair[1]), pair)):
                    if a not in left and b not in right:
                        left.add(a)
                        right.add(b)
                        rarity += 1 / max(frequency[a], frequency[b])
                if len(left) >= 2:
                    rank.append((distance, -len(left), -rarity, other))
        nominations[view] = [other for _, _, _, other in sorted(rank)[:6]]
    eligible = {tuple(sorted((view, other))) for view, others in nominations.items() for other in others}
    if not eligible:
        return [], 0
    _, audit = compile_detection_v5_dimension_graph(inventory, visual_groups=groups, allowed_pairs=eligible)
    scores = {tuple(sorted((row["group_id_a"], row["group_id_b"]))): row
              for row in audit["dimension_similarity_candidates"]}
    selected = set()
    for view, others in nominations.items():
        rank = []
        for other in others:
            pair = tuple(sorted((view, other)))
            row = scores.get(pair, {})
            if row.get("dimension_similarity_score", 0) >= 25:
                rank.append((abs(pages[view]-pages[other]), -row["dimension_similarity_score"],
                             -len(row["features"]), pair))
        selected.update(pair for _, _, _, pair in sorted(rank)[:2])
    return [{"a": a, "b": b, "score": scores[a,b]["dimension_similarity_score"]}
            for a, b in sorted(selected)], len(eligible)


def add_authored_pairs(pairs, readings, groups, aliases):
    """A unique pair of explicitly item-marked view captions can bridge any page distance."""
    import re
    from agents.detection_view_text import _MARKED_VIEW

    marks = defaultdict(set)
    pages = {group["group_id"]:group["page_number"] for group in groups}
    for fact in readings:
        raw = fact.get("visual_group_id")
        view = aliases.get(raw, raw)
        if view not in pages or fact.get("coordinate_basis") == "unlocalized":
            continue
        text = fact["text"].strip()
        if len(text)>100 or not _MARKED_VIEW.search(text):
            continue
        tokens = re.findall(r"\[\s*(\d+[A-Za-z]?)\s*\]|(?:item|unit|פריט)\s*[-#:]?\s*(\d+[A-Za-z]?)\b", text, re.I)
        if len(tokens)==1:
            marks[(tokens[0][0] or tokens[0][1]).casefold()].add(view)
    by_pair = {(row["a"],row["b"]):dict(row) for row in pairs}
    for mark, candidates in sorted(marks.items()):
        if len(candidates)!=2:
            continue
        a,b = sorted(candidates)
        if pages[a]!=pages[b]:
            by_pair.setdefault((a,b),{"a":a,"b":b,"score":None})["author_mark"]=mark
    return list(by_pair.values())


def printed_item_marks(readings):
    """Find short item identifiers in the same title-block row as a printed item-number label."""
    import re
    from agents.detection_shared_sources import rectangle

    # Match a whole singular field. מספר פריטים is quantity, even next to a code.
    label = re.compile(
        r"^(?:(?:מספר|מס[׳'’.])\s+ה?פריט|item\s*(?:no\.?|number|#)|номер\s+(?:изделия|позиции))\s*[:#]?\s*$",
        re.I,
    )
    token = re.compile(r"[-–־#\s]*(?:[A-Za-zא-ת]{1,3}[-–־])?(\d{1,4}[A-Za-z]?)[-–־\s]*")
    numbers = defaultdict(list)
    labels = []
    for f in readings:
        box = rectangle(f.get("bbox"))
        if not box:
            continue
        text = f["text"].strip()
        if label.fullmatch(text):
            labels.append((f,box))
        elif match := token.fullmatch(text):
            numbers[f["page_number"]].append((match[1].lstrip("0") or "0",f,box))
    result = defaultdict(dict)
    for f,b in labels:
        x,y,r,h = b
        vertical = h-y > r-x
        if vertical:
            x, y, r, h = y, x, h, r
        for value,src,other in numbers[f["page_number"]]:
            ox,oy,orr,oh=other
            if vertical:
                ox, oy, orr, oh = oy, ox, oh, orr
            if (abs((y+h-oy-oh)/2) <= .6*(h-y) and
                    max(x-orr,ox-r,0) <= 3*(r-x) and
                    max(h-y,oh-oy) < 4*min(h-y,oh-oy)):
                result[f["page_number"]].setdefault(value,{"mark":value,"label_ref":f["fact_id"],"value_ref":src["fact_id"]})
    return {page:list(items.values()) for page,items in result.items()}
