"""Map the frozen catalog, OCR ledger, Fingerprint and projection queue to one evidence frame."""

from collections import defaultdict

from agents.detection_page_fusion import valid
from agents.detection_projections import supported_triangle
from agents.projection_geometry import alignment

from .structure import edge


def measurements(inventory, groups, ledger, rows, scales):
    """Project PDF spans to the same pixel coordinates as the issued islands."""
    readings = {t["fact_id"]: t for t in rows}
    result = {}
    for v in inventory:
        u = v["group_id"]
        if u not in groups:
            continue
        p = groups[u]["p"]
        factors = scales.get(p)
        result[u] = items = []
        for o in v["occurrences"]:
            if not o.get("value_mm") or float(o["value_mm"]) <= 0:
                continue
            ids = o["source_fact_ids"]
            boxes = []
            spans = set()
            for ref in ids:
                t = readings.get(ref)
                if t and t["page_number"] == p and (b := valid(t.get("bbox"))):
                    boxes.append(list(b))
                m = ledger.get(ref, {}).get("span")
                if not m or not factors:
                    continue
                axis = m["axis"]
                start, end = m["start"], m["end"]
                lo, hi = sorted((start[axis], end[axis]))
                pos = (start[1 - axis] + end[1 - axis]) / 2
                spans.add(
                    (
                        axis,
                        round(lo / factors[axis], 2),
                        round(hi / factors[axis], 2),
                        round(pos / factors[1 - axis], 2),
                    )
                )
            items.append(
                dict(
                    z=o["value_mm"],
                    id=o["occurrence_id"],
                    slot=o.get("ambiguity_key") or o["occurrence_id"],
                    s=ids,
                    b=boxes[0] if boxes else None,
                    raw=o["original_text"],
                    vec=sorted(spans),
                )
            )
    return result


def geometry(items):
    axes = defaultdict(set)
    runs = set()
    lines = []
    for o in items:
        for a, l, h, t in o["vec"]:
            axes[o["z"]].add(a)
            lines.append((a, l, h, t, o["z"]))
    for a, _, h, t, z in lines:
        for b, x1, _, t2, w in lines:
            if a == b and abs(t - t2) < 1 and abs(h - x1) < 1:
                runs.add((a, *sorted((z, w))))
    return axes, runs


def build(catalog, technical, queue, graph, inventory, dimensions, readings, projections, scales):
    groups = {
        u: dict(p=g["page_number"], box=list(valid(g.get("core_bbox")) or valid(g["bbox"])))
        for u, g in catalog.items()
    }
    q = sorted(queue.local)
    x = sorted(edge(t["a"], t["b"]) for t in queue.cross.values())
    local = {
        edge(t["group_id_a"], t["group_id_b"]): t.get("dimension_chain_match")
        for t in graph["dimension_similarity_candidates"]
    }
    if set(local) != set(q) or not set(technical) <= groups.keys():
        raise ValueError("Candidate queue and Membership sources disagree")
    items = measurements(inventory, groups, dimensions.ledger, readings, scales)
    fixed = []
    strong = []
    tri = []
    layout = {}
    for t in projections:
        tri.append(t["views"])
        if not supported_triangle(t):
            continue
        (top,) = set(t["views"]) - set(t["calls"])
        for target, (label, caption, call) in t["calls"].items():
            if edge(top, target) in local:
                fixed.append([top, target, label, caption, call])
        for u in t["views"]:
            if u not in layout:
                layout[u] = geometry(items.get(u, ()))
        mapping = alignment(t, top, layout)
        if mapping["confirmed"] == 3:
            strong.extend([[*e["views"], *e["axes"]] for e in mapping["edges"]])
    source = dict(
        groups=list(catalog.values()),
        q=q,
        x=x,
        technical=technical,
        strong=fixed,
        markers=dimensions.projection_marks,
    )
    pairs = [
        dict(a=a, b=b, scope=sc, chain=local.get((a, b)))
        for sc, seq in (("q", q), ("x", x))
        for a, b in seq
    ]
    return dict(
        doc="", groups=groups, q=items, x=items, technical=technical, pairs=pairs, strong=strong, tri=tri
    ), source
