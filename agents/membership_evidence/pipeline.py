"""Calculate the four independent witnesses and assemble one provisional graph per worklist."""

from collections import defaultdict
from dataclasses import dataclass

from . import (
    assembly,
    axes,
    documentary,
    limits,
    measurements,
    registration,
    structure,
    visual,
)
from .structure import edge


@dataclass
class Evidence:
    rows: dict
    outside: dict
    graph: dict
    ownership: dict
    details: dict
    tasks: dict
    native: bool = False
    timings: dict | None = None
    doc: dict | None = None
    readings: tuple | list = ()
    item_fields: dict | None = None


def dimension_pairs(doc, pages):
    native = pages.native
    inventory = measurements.prepare(doc, pages.pixels, native)
    projection = measurements.projection(doc, inventory, native)
    repairs = registration.projection_repair(doc["groups"], inventory, doc["pairs"], projection)
    chains = {u: list(measurements.partitions(v)) for u, v in inventory["q"].items()}
    index = axes.DocumentAxes(inventory)
    rows = []
    for e in doc["pairs"]:
        direct = registration.match(doc, e, inventory, projection, repairs, native)
        hits = registration.confirmed(doc, e, inventory, projection, chains, direct)
        row = dict(a=e["a"], b=e["b"], scope=e["scope"], registered=hits)
        extra, _ = axes.extra(row, inventory)
        row["specific"] = hits or ([] if index.repeated(row, extra, inventory) else extra)
        rows.append(row)
    rest = limits.propose(doc, rows, pages, inventory, projection, chains)
    pairs = {}
    for e in rows:
        key = e["a"], e["b"]
        pairs[key] = e["specific"] + limits.select(e, rest.get(key, []))
    scales = {k: visual.scale(v) for k, v in inventory["x"].items()}
    for k, v in inventory["q"].items():
        if not scales.get(k):
            scales[k] = visual.scale(v)
    return pairs, projection, scales


def observe_tile(tile, box, paths, mode):
    if not tile.size:
        # A crop clipped to the page boundary has no observable contacts.
        return (
            [],
            dict(clean=[], marks=[[], []]),
            [[], []],
            dict(st=[[], []], contacts=[[], []]),
        )
    raw, cleaned, rails = visual.observe(tile, box, paths)
    return (
        raw,
        cleaned,
        visual.prepare_segments({"box": box}, rails, mode),
        structure.features(tile, box, paths if mode == "on" else ()),
    )


def resemblance(g, h, left, right, scale, projection):
    raw, f, s, _ = left
    other, k, t, _ = right
    candidates = visual.compare(g, h, raw, other, scale, projection)
    cleaned = visual.compare(g, h, f["clean"], k["clean"], scale, projection)
    accepted = visual.decisions(cleaned, g, h, f, k)
    fit, seg = visual.incremental(g, h, candidates, f, k, s, t)
    return [
        method
        for method, ok in (
            ("outline", accepted["edges"]),
            ("bilateral profile", accepted["corroborated"]),
            ("returns", accepted["extra"]),
            ("fitted interior", fit),
            ("segmented rail", seg),
        )
        if ok
    ]


def evaluate(doc, source, readings, pages, *, observations_only=False):
    """Use only issued Q / X pairs. Extra references constrain source ownership, never seed links."""
    groups = doc["groups"]
    tech = set(doc["technical"])
    roles = {g["group_id"]: g["role"] for g in source["groups"]}
    tri = [set(t) for t in doc["tri"]] if pages.native else []
    found, documentary_data = documentary.infer(
        source,
        readings,
        "vector" if pages.native else "bitmap",
        pages.geometry,
        pages.detail,
        pages.patches,
    )
    dims, pr, scales = dimension_pairs(doc, pages)
    queue = list(dims)
    ids = {u for p in queue for u in p}
    features = {u: pages.features(groups[u]) for u in sorted(ids, key=lambda u: (groups[u]["p"], u))}
    links = defaultdict(set)
    for (a, b), items in dims.items():
        if (
            groups[a]["p"] == groups[b]["p"]
            and len({str(t["z"][0]) for t in items if t["why"] == "registered"}) >= 2
        ):
            links[a].add(b)
            links[b].add(a)
    calls = structure.pointer_lookup(
        doc, dict(proofs=[dict(pair=p, evidence=q) for p, q in found.items()]), readings
    )
    regions = {u: features[u][3] for u in ids}
    _, witnesses = structure.study(
        (queue, groups, regions, pages.rules, links, calls),
        lambda u: pages.tile(groups[u]),
        pages.gray,
    )
    rows = {}
    details = {}
    for e, w in zip(doc["pairs"], witnesses, strict=True):
        a, b = e["a"], e["b"]
        p = edge(a, b)
        if (w["u"], w["v"]) != p or p in rows:
            raise ValueError("Membership evidence requires one unique observation per pair")
        g, h = groups[a], groups[b]
        matches = resemblance(
            g,
            h,
            features[a],
            features[b],
            (scales.get(a), scales.get(b)),
            pr[0].get((a, b)) or pr[1].get((a, b)),
        )
        proof = [(x["method"], x["w"]) for x in w["proofs"] if x["C2"]] + [
            (x["method"], x["w"]) for x in w["extras"]
        ]
        values = [assembly.measurement(t) for t in dims[a, b]]
        if a != p[0]:
            values = [dict(v, z=v["z"][::-1], s=v["s"][::-1], ids=v["ids"][::-1]) for v in values]
        rows[p] = dict(
            scope=e["scope"],
            docs=found.get(p, []),
            dims=values,
            visual=bool(matches),
            struct=proof,
            partition=structure.barrier(g, h, pages.rules),
        )
        details[p] = matches
    outside = {p: v for p, v in found.items() if p not in rows}
    if observations_only:
        # Detection 16 uses observations directly. Keep the old graph for offline 15.x controls.
        return Evidence(rows, outside, {}, {}, details, {}, doc=doc, readings=readings,
                        item_fields=documentary_data["item_fields"])
    ocr = defaultdict(set)
    for t in readings:
        for u in t.get("island_ids") or ():
            if u in groups and t["page_number"] == groups[u]["p"]:
                ocr[u].add(str(t["text"]).strip())
    base = assembly.multiview(tech, roles, rows, tri, outside)
    assigned, _ = assembly.allocate(tech, assembly.parts(tech, base["seeds"]), base["queue"], base["islands"])
    view = assembly.Source(pages, groups, readings)
    view.tokens = ocr
    view.rules = pages.rules
    graph = assembly.assemble_guarded(
        (tech, rows, tri, outside, groups, doc["q"], ocr, pages.native, base), view
    )
    graph["status"] = assembly.preserved(tech, base, graph, dict(assigned=assigned))
    return Evidence(
        rows,
        outside,
        graph,
        assigned,
        details,
        base["islands"],
        doc=doc,
        readings=readings,
        item_fields=documentary_data["item_fields"],
    )
