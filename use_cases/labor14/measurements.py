"""File Review -> numbered drawings -> local dimensions. All PDF work stays on the caller thread."""
import logging
from collections import defaultdict
from pathlib import Path

import pymupdf

from agents.detection_dimension_chains import native_dimension_span_reader
from tools.estimation_annotation_geometry import annotation_geometry
from use_cases.estimation_source_evidence import coords, local_box, orientation
from .intervals import EPS, bind, chains, inside, readings, strokes
from .regions import areas, merge, numbered, same

PLANES = {"front": "wh", "rear": "wh", "side": "dh", "plan": "wd", "rotated_plan": "dw"}
LOG = logging.getLogger(__name__)


def extent(records, ids, axis):
    """One contiguous projection in one view. Ignore no part of a mixed or disconnected set."""
    if not ids or any(key not in records for key in ids):
        return None
    if any(axis not in records[key]["axes"] for key in ids):
        return None
    runs = merge(records[key]["bounds"][axis::2] for key in ids)
    return runs[0] if len(runs) == 1 else None


def matches(graph, ids, axis):
    span = extent(graph["records"], ids, axis)
    if span:
        for lo, hi, mm, keys in graph["intervals"][axis]:
            if same(span, (lo, hi)):
                yield mm, keys


def groups(graph):
    """Relate a measured parent to its contiguous chain of drawn subregions."""
    records = graph["records"]
    for key, parent in records.items():
        for i in parent["axes"]:
            j = 1-i
            t, b = parent["bounds"][j::2]
            for _, chain in matches(graph, [key], i):
                if len(chain) < 2:
                    continue
                intervals = {keys[0]: (lo, hi) for lo, hi, _, keys in graph["intervals"][i] if len(keys) == 1}
                children = []
                for source in chain:
                    candidates = []
                    for kid, rec in records.items():
                        bounds = rec["bounds"]
                        if i not in rec["axes"] or not same(bounds[i::2], intervals[source]):
                            continue
                        overlap = min(b, bounds[j+2])-max(t, bounds[j])
                        if overlap > EPS:
                            candidates.append((overlap, kid))
                    if not candidates:
                        break
                    children.append(max(candidates)[1])
                if len(children) == len(chain):
                    yield [key, "xy"[i ^ (graph["rotation"]//90 % 2)], children]
                    break


def view_graph(geo, ink, frame, labels, angle, first):
    lines, ticks = ink
    lines = [(i, a, b) for i, a, b in lines if inside(a, frame) and inside(b, frame)]
    ticks = [t for t in ticks if inside(t, frame)]
    if not lines or not any(labels):
        return None
    rows, values = bind(geo, labels, frame, lines, ticks)
    if not rows:
        return None
    intervals = [[], []]
    for key, span in rows.items():
        i = span.axis
        intervals[i].append((span.start[i], span.end[i], values[key], [key]))
    paths = list(chains(rows, lines))
    for path in paths:
        i = rows[path[0]].axis
        for start, key in enumerate(path):
            total = values[key]
            for stop in range(start+1, len(path)):
                last = path[stop]
                total += values[last]
                intervals[i].append((rows[key].start[i], rows[last].end[i], total, path[start:stop+1]))
    records, table = {}, []
    graph = dict(records=records, intervals=intervals, table=table, rotation=angle,
                 chains=paths, readings=values, frame=frame)
    for bounds, kind, axes in areas(lines, rows.values(), frame):
        local = local_box(bounds, frame, angle)
        if not local:
            continue
        key = first + len(records)
        records[key] = dict(bounds=bounds, axes=axes, kind=kind)
        available = []
        for upright in (0, 1):
            axis = upright ^ (angle//90 % 2)
            options = {mm for mm, _ in matches(graph, [key], axis)}
            available.append(next(iter(options)) if len(options) == 1 else None)
        # Only mark extents that can actually supply a dimension. Keep the original
        # crop, contours and OCR intact, including unmeasured objects in the room.
        if not any(available):
            del records[key]
            continue
        table.append([key, *local, kind, *available])
    graph["groups"] = list(groups(graph))
    return graph if records else None


def pdf_box(graph, box):
    for _ in range((-graph["rotation"]//90) % 4):
        box = [1000-box[3], box[0], 1000-box[1], box[2]]
    x, y, r, b = graph["frame"]
    return [a + delta*n/1000 for a, delta, n in zip([x, y]*2, [r-x, b-y]*2, box)]


def callouts(vectors, graph, view, labels):
    """A drawn arrow owns its caption even when the text lies outside its destination."""
    text = [dict(id=uid, bbox=pdf_box(graph, box), text=literal)
            for uid, vid, box, literal in labels if vid == view and box]
    if not text:
        return []
    lines = [v for v in vectors if inside(v[0], graph["frame"]) and inside(v[1], graph["frame"])]
    arrows, _ = annotation_geometry(lines, text_regions=text, tolerance=EPS)
    result = []
    for arrow in arrows:
        note = arrow["caption"]
        if not note or arrow["terminal_type"] != "arrow":
            continue
        targets = [k for k, record in graph["records"].items() if record["kind"] == "r"
                   and inside(arrow["tip"], record["bounds"])]
        if len(targets) == 1:
            result.append([note["id"], note["text"], targets[0]])
    return result


def prepare_drawings(pdf, registry, packs):
    if not registry.get("measurements"):
        return
    source = Path(pdf).read_bytes()
    spans = native_dimension_span_reader(source)
    facts = {x["id"]: x for x in registry["observations"]}
    views = {v["visual_group_id"]: v for v in registry["views"]}
    sizes = {p["page_number"]: p["fusion_dimensions"] for p in registry["coordinate_frames"]}
    pages = defaultdict(list)
    for fact in facts.values():
        pages[fact["page_number"]].append(fact)
    ink = {}
    with pymupdf.open(stream=source, filetype="pdf") as doc:
        for pack in packs.values():
            frames = dict(pack["frames"])
            images = {x["view"]: x["png"] for x in pack["media"]}
            for vid, pg, png in pack["references"]:
                frames[vid] = dict(frame=coords(views[vid]["bbox"]), page=pg, rotate=orientation(pages[pg]),
                                   source_size=[sizes[pg]["width"], sizes[pg]["height"]])
                images[vid] = png
            graphs, copies = {}, {}
            first = 1
            for vid, f in frames.items():
                pg = f["page"]
                geo = spans(pg)
                if not geo or not geo.spans:
                    continue
                try:
                    if pg not in ink:
                        ink[pg] = strokes(doc[pg-1])
                    w, h = f["source_size"]
                    frame = [x*s for x, s in zip(f["frame"], [geo.width/w, geo.height/h]*2)]
                    labels = readings(registry, pack, geo, f, vid, facts)
                    graph = view_graph(geo, ink[pg][:2], frame, labels, f["rotate"], first)
                    if graph:
                        graph["arrows"] = callouts(ink[pg][2], graph, vid, pack["evidence"]["labels"])
                        copies[vid] = numbered(images[vid], graph["table"])
                        graphs[vid] = graph
                        first += len(graph["records"])
                except (ArithmeticError, OSError, RuntimeError, ValueError) as exc:
                    LOG.warning("Unmarked source retained for %s (%s)", vid, type(exc).__name__)
            if graphs:
                pack.update(drawings=graphs, numbered=copies)


def direction(graph, plane, axis):
    axes = PLANES.get(plane, "")
    if axis in axes:
        return axes.index(axis) ^ (graph["rotation"]//90 % 2)


def footprint_depths(planes, drawings):
    """Join matching dimension strings across views. A single repeated width cannot locate a bay."""
    plans, fronts = [], []
    for view, graph in drawings.items():
        plane = planes.get(view)
        index = direction(graph, plane, "w")
        if index is None:
            continue
        horizontal = {keys[0] for _, _, _, keys in graph["intervals"][index] if len(keys) == 1}
        for chain in graph["chains"]:
            if not horizontal.issuperset(chain):
                continue
            lengths = [graph["readings"][k] for k in chain]
            if plane in ("plan", "rotated_plan"):
                plans.append((view, graph, index, chain, lengths))
            elif plane in ("front", "rear"):
                fronts.append((chain, lengths))
    by_width = defaultdict(list)
    for view, graph, index, chain, lengths in plans:
        # Adjacent equal values alone are ambiguous if the pattern appears in several runs.
        for front, dims in fronts:
            for start in range(len(dims)-len(lengths)+1):
                if dims[start:start+len(lengths)] != lengths:
                    continue
                mapping = dict(zip(chain, front[start:]))
                for key, region in graph["records"].items():
                    if region["kind"] == "g":
                        continue
                    for _, widths in matches(graph, [key], index):
                        if not mapping.keys() >= set(widths):
                            continue
                        for depth, sources in matches(graph, [key], 1-index):
                            for w in widths:
                                by_width[mapping[w]].append(dict(view=view, regions=[key], mm=depth,
                                                                readings=sources, via=mapping[w]))
    return by_width


def _separate_plan_widths(graph, view, index, bodies, hits):
    """Split a measured *overall* string only at a drawn gap between separate shells."""
    if len(bodies) < 2:
        return
    cross = 1 - index
    for gap in graph["records"].values():
        if gap.get("kind") != "g":
            continue
        lo, hi = gap["bounds"][index::2]
        top, bottom = gap["bounds"][cross::2]
        aligned = [(ref, box[index], box[index+2]) for ref, box in bodies.items()
                   if min(bottom, box[cross+2]) - max(top, box[cross]) > EPS]
        if len(aligned) != 2:
            continue
        (left, a, b), (right, c, d) = sorted(aligned, key=lambda p: p[1])
        if b > lo + EPS or c < hi - EPS:
            continue
        # The dimension strings can stop on either side of the opening.
        parts = []
        for span in ((a, lo), (lo, hi), (hi, d)):
            choices = [(mm, keys) for x, y, mm, keys in graph["intervals"][index] if same(span, (x, y))]
            if len({mm for mm, _ in choices}) != 1:
                break
            parts.append(min(choices, key=lambda p: len(p[1])))
        if len(parts) == 3 and any(h["mm"] == sum(mm for mm, _ in parts)
                                   for ref in (left, right) for h in hits.get((ref, "w"), ())):
            for ref, (mm, keys) in ((left, parts[0]), (right, parts[2])):
                hits[ref, "w"] = [dict(view=view, regions=[], readings=keys, mm=mm)]


def assigned_extents(model, drawings):
    """Only combine contiguous projections in their own view. Unmarked members retain normal sizing."""
    hits = defaultdict(list)
    planes = {v["view"]: v["plane"] for v in model.get("projections", [])}
    owners = {k: view for view, g in drawings.items() for k in g["records"]}
    for row in (*model.get("members", []), *model.get("placements", [])):
        ids = row.get("regions", [])
        if not ids or any(key not in owners for key in ids):
            continue
        by_view = defaultdict(list)
        for key in dict.fromkeys(ids):
            by_view[owners[key]].append(key)
        for view, regions in by_view.items():
            graph = drawings[view]
            for i, axis in enumerate(PLANES.get(planes.get(view), "")):
                index = i ^ (graph["rotation"]//90 % 2)
                # A projected interval can describe just one axis. It must not
                # invalidate an orthogonal dimension on the actual footprint.
                active = [r for r in regions if index in graph["records"][r]["axes"]]
                options = list(matches(graph, active, index))
                if options and len({mm for mm, _ in options}) == 1:
                    mm, keys = min(options, key=lambda x: len(x[1]))
                    hits[row["ref"], axis].append(dict(view=view, regions=active, mm=mm, readings=keys))
    # A plan location can cover several bands. Use the drawing's two actual
    # endpoints, never a pixel-to-mm estimate of the appearance box.
    shells = {b["ref"] for b in model.get("members", ()) if b.get("kind") == "case"}
    plans = defaultdict(dict)
    for mark in model.get("appearances", []):
        view, ref, box = mark["view"], mark["ref"], mark["box"]
        graph = drawings.get(view)
        if not graph or len(box) != 4:
            continue
        bounds = pdf_box(graph, box)
        if ref in shells and planes.get(view) in {"plan", "rotated_plan"}:
            plans[view][ref] = bounds
        for axis in PLANES.get(planes.get(view), ""):
            if hits.get((ref, axis)):
                continue
            index = direction(graph, planes[view], axis)
            for lo, hi, mm, keys in graph["intervals"][index]:
                if same(bounds[index::2], [lo, hi]):
                    hits[ref, axis].append(dict(view=view, regions=[], mm=mm, readings=keys))
    for view, bodies in plans.items():
        graph = drawings[view]
        _separate_plan_widths(graph, view, direction(graph, planes[view], "w"), bodies, hits)
    return hits
