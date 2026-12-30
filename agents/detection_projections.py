"""Bind drawing captions and projection evidence before freezing Membership IDs."""

from collections import Counter, defaultdict
from itertools import combinations
import re

from agents.detection_shared_sources import rectangle
from agents import projection_geometry
from agents.detection_page_fusion import center, inside, valid
from agents.island_checks import FIELD
from agents.island_classification import VIEW_CAPTION
from agents.schemas.detection_visual_map_schema import normalize_detection_view_kind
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
    return (
        box[0] - pad <= (x + r) / 2 <= box[2] + pad
        and box[1] - pad <= (y + b) / 2 <= box[3] + pad
    )


def _caption(rows, box, peers, pattern, lines):
    for row in rows:
        match = pattern.fullmatch(row["text"].strip())
        if not match:
            continue

        def aligned(b):
            x, y, r, t = rectangle(row["bbox"])
            return near(b, row, lines) and (
                b[0] <= (x + r) / 2 <= b[2] or b[1] <= (y + t) / 2 <= b[3]
            )

        if near(box, row, lines) and (
            not peers or (aligned(box) and not any(aligned(p) for p in peers))
        ):
            yield match[1].casefold(), row["fact_id"]


def _section_split(view, views, regions, readings, plans):
    """Only split a mixed crop when two independent boxes and an authored section agree."""
    box = rectangle(view["bbox"])
    parts = [
        (r, rectangle(r["bbox"])) for r in regions if overlap(box, rectangle(r["bbox"]))
    ]
    if len(parts) != 2 or overlap(parts[0][1], parts[1][1]):
        return
    peers = [rectangle(g["bbox"]) for g in views if g is not view]
    for _, b in parts:
        if overlap(box, b) < 0.5 * area(b) or any(
            overlap(p, b) > 0.5 * area(b) for p in peers
        ):
            return
    hits = []
    for (part, b), (front, other) in (parts, parts[::-1]):
        for label, ref in _caption(readings, b, [other, *peers], SECTION, 12):
            for plan in plans:
                pb = rectangle(plan["bbox"])
                calls = [
                    f
                    for f in readings
                    if f["text"].strip().casefold() == label and near(pb, f)
                ]
                if not any(
                    not overlap(rectangle(a["bbox"]), rectangle(z["bbox"]))
                    for a, z in combinations(calls, 2)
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
                if (
                    len(numbers(b, 9) & spans) >= 2
                    and numbers(other, 0) & spans
                    and area(other) > area(b)
                ):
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
            and g["representation_kind"]
            not in {"presentation_render", "isometric_technical"}
        ):
            pages[g["page_number"]].append(g)
    for row in readings:
        if (
            row.get("fact_id")
            and isinstance(row.get("text"), str)
            and rectangle(row.get("bbox"))
        ):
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
                and not any(
                    near(rectangle(v["bbox"]), r, 1) for v in views if v is not g
                )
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
                    regions=[
                        section["candidate_region_id"],
                        front["candidate_region_id"],
                    ],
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
    if hint.get("evidence_only") or hint.get("grade", "strong") != "strong":
        return False
    views = set(hint["views"])
    calls = hint.get("calls", {})
    return (
        len(views) == 3
        and len(calls) == 2
        and calls.keys() < views
        and all(len(row) == 3 and all(row) for row in calls.values())
        and len({row[0] for row in calls.values()}) == 2
        and len({ref for row in calls.values() for ref in row[1:]}) == 4
        and {frozenset((a, b)) for a, b, values in hint.get("dimensions", []) if values}
        == {frozenset(p) for p in combinations(views, 2)}
    )


def _nested_context(groups, rows, ledger):
    """Keep a conflicting technical crop in context if it is inside a known
    document field region and has its own metadata, without geometric support.
    This does not change the underlying island or its role.
    """
    parents = [
        (g["page_number"], valid(g["bbox"]))
        for g in groups
        if g.get("role") == "Document Context"
    ]
    if not parents:
        return set()
    linked = defaultdict(list)
    for r in rows:
        for i in r.get("island_ids", []):
            linked[i].append(r)
    suspects = set()
    for g in groups:
        if g.get("role") != "Product View":
            continue
        b = valid(g["bbox"])
        if not b or not any(
            p == g["page_number"] and parent and overlap(parent, b) >= 0.90 * area(b)
            for p, parent in parents
        ):
            continue
        ident = g["group_id"]
        facts = linked[ident]
        if not _document_fields(facts) or any(
            ledger.get(r["fact_id"], {}).get("span") for r in facts
        ):
            continue
        suspects.add(ident)
    return suspects


def text_sources(other, rows, ledger):
    """A supplemental comparison needs evidence beyond a stamp or numbers inside prose.
    Keep every source in the document ledger, including explicitly specified dimensions."""
    linked = defaultdict(list)
    byid = {}
    for r in rows:
        byid[r["fact_id"]] = r
        for gid in r.get("island_ids", ()):
            if gid in other:
                linked[gid].append(r)
    rejected = {}
    for i, v in other.items():
        facts = linked[i]
        ids = [s for o in v["occurrences"] for s in o["source_fact_ids"]]
        if any(
            ledger.get(s, {}).get("span") or byid[s].get("dimension_chain") for s in ids
        ):
            continue
        if _document_fields(facts):
            rejected[i] = "document_fields"
            continue
        prose = []
        for f in facts:
            t = f["text"]
            b = valid(f.get("bbox"))
            if not b or not any(c.isdigit() for c in t):
                continue
            if sum(c.isalpha() for c in t) <= sum(c.isdigit() for c in t):
                continue
            prose.append((b, re.sub(r"(?<=\d)\s+(?=\d)", "", t), f["fact_id"]))
        if not prose:
            continue

        def embedded(s):
            digits = "".join(c for c in byid[s]["text"] if c.isdigit())
            if not digits:
                return False
            mid = center(valid(byid[s]["bbox"]))
            return any(
                s != fid
                and inside(mid, b)
                and re.search(r"(?<!\d)" + digits + r"(?!\d)", txt)
                for b, txt, fid in prose
            )

        if all(embedded(s) for s in ids):
            rejected[i] = "prose"
    return rejected


def callouts(views, top, groups, rows, marks):
    """Use the same captions and proximity window. Require a unique graphic witness."""
    plans = rectangle(groups[top]["bbox"])
    result = {}
    for uid in views:
        if uid == top:
            continue
        found = defaultdict(set)
        for label, ref in _caption(rows, rectangle(groups[uid]["bbox"]), [], FRONT, 6):
            for fact in rows:
                sid = fact["fact_id"]
                if (
                    sid in marks
                    and fact["text"].strip().casefold() == label
                    and near(plans, fact)
                ):
                    found[label].add((ref, sid))
        if len(found) == 1:
            label, nexts = next(iter(found.items()))
            if len(nexts) == 1:
                ref, sid = next(iter(nexts))
                result[uid] = [label, ref, sid]
    if len({v[0] for v in result.values()}) != len(result):
        return {}
    return result


def labelled(h, idx, rows):
    # Caption text can distinguish two weak, already compatible layouts.
    # It cannot authorise a strong result.
    def hits(t):
        b = valid(idx[t]["bbox"])
        seen = {}
        for uid in h["views"]:
            if uid == t:
                continue
            votes = set()
            for label, ref in _caption(rows, valid(idx[uid]["bbox"]), [], FRONT, 6):
                for r in rows:
                    if r["text"].strip().casefold() == label and near(b, r):
                        votes.add((label, ref))
            if len(votes) != 1:
                return False
            seen[uid] = next(iter(votes))
        return (
            len(seen) == 2
            and len({v[0] for v in seen.values()}) == 2
            and len({v[1] for v in seen.values()}) == 2
        )

    return sum(hits(i) for i in h["views"]) == 1


def _resolve_competitors(hints, idx, rows):
    live = defaultdict(list)
    ranks = {}
    for h in hints:
        uid = tuple(h["views"])
        rank = (
            3
            if h["grade"] == "strong"
            else (1 + int(labelled(h, idx, rows)) if h["grade"] == "candidate" else 0)
        )
        ranks[uid] = rank
        for g in uid:
            live[g].append(uid)
    winners = set()
    for g, items in live.items():
        best = max(ranks[i] for i in items)
        at_best = [i for i in items if ranks[i] == best]
        if len(at_best) == 1:
            winners.add((g, at_best[0]))
    return [
        h for h in hints if all((g, tuple(h["views"])) in winners for g in h["views"])
    ]


def _document_fields(rows):
    if any(VIEW_CAPTION.search(r["text"]) for r in rows):
        return False
    fields = {t.casefold() for r in rows for t in FIELD.findall(r["text"])}
    if len(fields) < 2:
        return False
    text = " ".join(r["text"] for r in rows)
    return sum(c.isalpha() for c in text) > sum(c.isdigit() for c in text)


def _triangles(spans, *, allow_competitor):
    """Every side needs its own measurement. A supplemental hypothesis may
    be tested without one common distractor, never a different one per edge."""
    owners = defaultdict(set)
    for uid, values in spans.items():
        for value in values:
            owners[value].add(uid)
    adjacent = defaultdict(set)
    for group in owners.values():
        if len(group) == 2 or (allow_competitor and len(group) == 3):
            for i, j in combinations(group, 2):
                adjacent[i].add(j)
                adjacent[j].add(i)
    for a in sorted(adjacent):
        for b in sorted(v for v in adjacent[a] if v > a):
            for c in sorted(v for v in adjacent[a] & adjacent[b] if v > b):
                tri = (a, b, c)
                dimensions = []
                possible = None
                for i, j, k in ((a, b, c), (b, c, a), (a, c, b)):
                    shared = (spans[i] & spans[j]) - spans[k]
                    if not shared:
                        break
                    dimensions.append([i, j, sorted(shared, key=float)[-3:]])
                    if allow_competitor and not any(
                        len(owners[v]) == 2 for v in shared
                    ):
                        third = {
                            uid
                            for v in shared
                            if len(owners[v]) == 3
                            for uid in owners[v]
                        } - set(tri)
                        possible = third if possible is None else possible & third
                        if not possible:
                            break
                else:
                    yield tri, dimensions


def _compare(tri, dimensions, index, inventory, rows, boxes, ledger, marks, scale):
    page = index[tri[0]]["page_number"]
    hint = dict(views=list(tri), page=page, dimensions=dimensions)
    spans = {i: projection_geometry.lengths(inventory[i], ledger) for i in tri}
    supported = []
    tentative = False
    # Type affects order only. Two plausible plans are a conflict, not two proofs.
    for top in sorted(
        tri,
        key=lambda i: (
            normalize_detection_view_kind(index[i]["representation_kind"])
            != "plan_view"
        ),
    ):
        calls = callouts(tri, top, index, rows, marks)
        fit = projection_geometry.alignment(hint, top, spans)
        paired = fit["run_count"] == 2
        if fit["confirmed"] >= 2 and paired:
            tentative = True
        if (
            fit["confirmed"] == 3
            and supported_triangle(dict(hint, calls=calls))
            and (
                paired
                or projection_geometry.registered(fit, index, inventory, ledger, scale)
            )
        ):
            supported.append(calls)
    if len(supported) == 1:
        return dict(hint, grade="strong", calls=supported[0])
    if not supported and (
        tentative or projection_geometry.layout(tri, index, inventory, boxes)
    ):
        return dict(hint, grade="candidate", calls={})
    return dict(hint, grade="review", calls={})


def comparison_sets(inventory, groups, readings, *, dimensions=None, item_marks=None):
    """Preserve primary comparisons. Supplemental islands can only supply evidence."""
    from agents.detection_cross_sheet import printed_item_marks

    if item_marks is None:
        item_marks = printed_item_marks(readings)
    items = {v["group_id"]: v for v in inventory}
    main = set(items)
    extra = {}
    ledger = {}
    marks = {}
    scales = {}
    if dimensions is not None:
        ledger.update(dimensions.ledger)
        marks = dimensions.projection_marks
        scales = dimensions.page_scales
        for v in dimensions.views:
            if (
                v["group_id"] not in main
                and len({o["value_mm"] for o in v["occurrences"]}) >= 2
            ):
                extra[v["group_id"]] = v
        known = {v["group_id"] for v in dimensions.views}
        for uid, (v, binding) in dimensions.supplemental.items():
            if uid not in known:
                extra[uid] = v
                ledger.update(binding)
        for uid in text_sources(extra, readings, ledger):
            del extra[uid]
    items.update(extra)
    if len(items) < 3:
        return []
    ignored = _nested_context(groups, readings, ledger)
    index = {g["group_id"]: g for g in groups if g["group_id"] not in ignored}
    pages = defaultdict(dict)
    for i, v in items.items():
        if i in index:
            pages[index[i]["page_number"]][i] = {
                str(o["value_mm"]) for o in v["occurrences"] if o.get("value_mm")
            }
    facts = defaultdict(list)
    boxes = {}
    for r in readings:
        if r.get("bbox") and r.get("coordinate_basis") != "unlocalized":
            facts[r["page_number"]].append(r)
            boxes[r["fact_id"]] = valid(r["bbox"])
    result = []
    for page, spans in sorted(pages.items()):
        if len(spans) < 3 or len(item_marks.get(page, ())) > 1:
            continue
        rows = facts[page]
        args = (index, items, rows, boxes, ledger, marks, scales.get(page))
        primary = {i: v for i, v in spans.items() if i in main}
        options = list(_triangles(primary, allow_competitor=False))
        degree = Counter(i for tri, _ in options for i in tri)
        locked = set()
        for tri, sides in options:
            if all(degree[i] == 1 for i in tri):
                result.append(_compare(tri, sides, *args))
                locked.update(tri)
        if not spans.keys() & extra.keys():
            continue
        alternatives = []
        for tri, sides in _triangles(spans, allow_competitor=True):
            if set(tri) <= main or locked.intersection(tri):
                continue
            hint = _compare(tri, sides, *args)
            hint["evidence_only"] = sorted(set(tri) - main)
            alternatives.append(hint)
        result.extend(_resolve_competitors(alternatives, index, rows))
    return result
