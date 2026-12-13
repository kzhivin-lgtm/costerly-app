"""Bind drawing captions and projection evidence before freezing Membership IDs."""

from collections import Counter, defaultdict
from itertools import combinations
import re

from agents.detection_shared_sources import rectangle
from agents.detection_view_coverage import area, overlap

TOP = re.compile(r"(?<!\w)(?:מבט\s+על|top\s+view|plan\s+view|вид\s+сверху)(?!\w)", re.I)
SECTION = re.compile(r"(?:section|חתך|разрез)?\s*([^\W_])\s*[-–—]\s*\1", re.I)
FRONT = re.compile(r"(?:חזית|elevation|фасад)\s+([^\W_]{1,4})", re.I)


def near(box, fact, lines=0):
    rect = rectangle(fact.get("bbox"))
    if not rect or not box or fact.get("coordinate_basis") == "unlocalized":
        return False
    x, y, r, b = rect
    pad = lines * min(r - x, b - y)
    return box[0] - pad <= (x + r) / 2 <= box[2] + pad and box[1] - pad <= (y + b) / 2 <= box[3] + pad


def _caption(rows, box, peers, pattern, lines):
    for row in rows:
        match = pattern.fullmatch(row["text"].strip())
        if not match:
            continue

        def aligned(b):
            x, y, r, t = rectangle(row["bbox"])
            return near(b, row, lines) and (b[0] <= (x + r) / 2 <= b[2] or b[1] <= (y + t) / 2 <= b[3])

        if near(box, row, lines) and (not peers or (aligned(box) and not any(aligned(p) for p in peers))):
            yield match[1].casefold(), row["fact_id"]


def _section_split(view, views, regions, readings, plans):
    """Only split a mixed crop when two independent boxes and an authored section agree."""
    box = rectangle(view["bbox"])
    parts = [(r, rectangle(r["bbox"])) for r in regions if overlap(box, rectangle(r["bbox"]))]
    if len(parts) != 2 or overlap(parts[0][1], parts[1][1]):
        return
    peers = [rectangle(g["bbox"]) for g in views if g is not view]
    for _, b in parts:
        if overlap(box, b) < 0.5 * area(b) or any(overlap(p, b) > 0.5 * area(b) for p in peers):
            return
    hits = []
    for (part, b), (front, other) in (parts, parts[::-1]):
        for label, ref in _caption(readings, b, [other, *peers], SECTION, 12):
            for plan in plans:
                pb = rectangle(plan["bbox"])
                calls = [f for f in readings if f["text"].strip().casefold() == label and near(pb, f)]
                if not any(
                    not overlap(rectangle(a["bbox"]), rectangle(z["bbox"])) for a, z in combinations(calls, 2)
                ):
                    continue

                def numbers(region, margin):
                    return {
                        r["text"].strip()
                        for r in readings
                        if r["text"].strip().isdecimal()
                        and len(r["text"].strip()) > 1
                        and near(region, r, margin)
                    }

                spans = numbers(pb, 0)
                if len(numbers(b, 9) & spans) >= 2 and numbers(other, 0) & spans and area(other) > area(b):
                    hits.append((part, front, ref, plan["group_id"]))
    if len({(s["candidate_region_id"], p) for s, _, _, p in hits}) == 1:
        return hits[0]


def prepare_projections(payload, readings, candidates, frames):
    """Mutate Discovery only before any aliases, crops, graph or ownership IDs are issued."""
    pages, facts, regions = defaultdict(list), defaultdict(list), defaultdict(list)
    classes = {r["group_id"]: r["evidence_class"] for r in payload["classifications"]}
    audit = []
    for g in payload["visual_groups"]:
        if (
            classes.get(g["group_id"]) == "object_evidence"
            and rectangle(g.get("bbox"))
            and g["representation_kind"] not in {"presentation_render", "isometric_technical"}
        ):
            pages[g["page_number"]].append(g)
    for row in readings:
        if row.get("fact_id") and isinstance(row.get("text"), str) and rectangle(row.get("bbox")):
            facts[row["page_number"]].append(row)
    for r in candidates:
        b = rectangle(r.get("bbox"))
        dim = frames.get(r["page_number"], {}).get("fusion_dimensions", {})
        if (
            r.get("basis") == "mistral_graphic_region"
            and b
            and b[2] <= dim.get("width", 0)
            and b[3] <= dim.get("height", 0)
        ):
            regions[r["page_number"]].append(r)
    for page, views in pages.items():
        plans = []
        for g in views:
            box = rectangle(g["bbox"])
            explicit = [
                r
                for r in facts[page]
                if TOP.fullmatch(re.split(r"\s+[-–:]\s+", r["text"].strip())[-1])
                and len(r["text"]) <= 48
                and near(box, r, 1)
                and not any(near(rectangle(v["bbox"]), r, 1) for v in views if v is not g)
            ]
            if not explicit or g["representation_kind"] not in {
                "plan",
                "plan_view",
                "section",
                "technical_drawing",
                "elevation",
            }:
                continue
            plans.append(g)
            previous = g["representation_kind"]
            if previous != "plan_view":
                audit.append(
                    dict(
                        action="authored_plan",
                        view=g["group_id"],
                        previous=previous,
                        fact=explicit[0]["fact_id"],
                        page=page,
                    )
                )
                g.update(
                    representation_kind="plan_view",
                    visual_description="Top view identified by the drawing caption.",
                    location_hint="Plan at the issued rectangle",
                )
        if not plans:
            continue
        for view in views:
            if view in plans or view["representation_kind"] not in {
                "elevation",
                "front_elevation",
                "technical_drawing",
            }:
                continue
            match = _section_split(view, views, regions[page], facts[page], plans)
            if not match:
                continue
            section, front, ref, plan = match
            new_id = view["group_id"] + "-section"
            if new_id in classes:
                continue
            audit.append(
                dict(
                    action="separate_section",
                    view=view["group_id"],
                    section=new_id,
                    plan=plan,
                    caption=ref,
                    previous_bbox=view["bbox"],
                    page=page,
                    regions=[section["candidate_region_id"], front["candidate_region_id"]],
                )
            )
            view.update(
                location_hint="Elevation beside separate section",
                bbox=dict(front["bbox"]),
                core_bbox=dict(front["bbox"]),
            )
            payload["visual_groups"].append(
                dict(
                    group_id=new_id,
                    page_number=page,
                    bbox=dict(section["bbox"]),
                    core_bbox=dict(section["bbox"]),
                    representation_kind="section",
                    location_hint="Separate section",
                    visual_description="Section with a matching cut marker in the plan.",
                )
            )
            payload["classifications"].append(
                dict(
                    group_id=new_id,
                    evidence_class="object_evidence",
                    classification_reason="Separate drawing region with corresponding section caption.",
                )
            )
            classes[new_id] = "object_evidence"
    return audit


def supported_triangle(hint):
    """Three complementary axes and two distinct caption-to-plan references."""
    views = set(hint["views"])
    calls = hint.get("calls", {})
    return (len(views) == 3 and len(calls) == 2 and calls.keys() < views
            and all(len(row) == 3 and all(row) for row in calls.values())
            and len({row[0] for row in calls.values()}) == 2
            and len({ref for row in calls.values() for ref in row[1:]}) == 4
            and {frozenset((a, b)) for a, b, values in hint.get("dimensions", []) if values}
            == {frozenset(p) for p in combinations(views, 2)})


def comparison_sets(inventory, groups, readings):
    """Hints, never merge edges. Use page-local dimension postings, skip competing triangles."""
    page = {g["group_id"]: g["page_number"] for g in groups}
    spans = {
        i["group_id"]: {str(o["value_mm"]) for o in i["occurrences"] if o.get("value_mm")}
        for i in inventory
        if i["group_id"] in page
    }
    index, adjacent = defaultdict(set), defaultdict(set)
    for v, values in spans.items():
        for val in values:
            index[page[v], val].add(v)
    for owners in index.values():
        if len(owners) == 2:
            a, b = owners
            adjacent[a].add(b)
            adjacent[b].add(a)
    options = []
    for a in sorted(adjacent):
        for b in sorted(t for t in adjacent[a] if t > a):
            for c in sorted(t for t in adjacent[a] & adjacent[b] if t > b):
                tri = (a, b, c)
                sides = [
                    (i, j, sorted((spans[i] & spans[j]) - spans[k], key=float))
                    for i, j, k in ((a, b, c), (b, c, a), (a, c, b))
                ]
                if all(values for _, _, values in sides):
                    options.append((tri, sides))
    degree = Counter(x for tri, _ in options for x in tri)
    hints = []
    by_page = defaultdict(list)
    for f in readings:
        if f.get("bbox") and f.get("coordinate_basis") != "unlocalized":
            by_page[f["page_number"]].append(f)
    by_id = {g["group_id"]: g for g in groups}
    for tri, sides in options:
        if any(degree[x] > 1 for x in tri):
            continue
        plans = [v for v in tri if by_id[v]["representation_kind"] == "plan_view"]
        if len(plans) != 1:
            continue
        pb = rectangle(by_id[plans[0]]["bbox"])
        rows = by_page[page[tri[0]]]
        labels = {}
        for v in tri:
            if v == plans[0]:
                continue
            matches = {}
            for label, ref in _caption(rows, rectangle(by_id[v]["bbox"]), [], FRONT, 6):
                call = next((f for f in rows if f["text"].strip().casefold() == label and near(pb, f)), None)
                if call:
                    matches[label] = [label, ref, call["fact_id"]]
            if len(matches) == 1:
                labels[v] = next(iter(matches.values()))
        if len({v[0] for v in labels.values()}) != len(labels):
            labels.clear()
        hints.append(
            dict(
                views=list(tri),
                page=page[tri[0]],
                calls=labels,
                dimensions=[[i, j, vals[-3:]] for i, j, vals in sides],
            )
        )
    return hints
