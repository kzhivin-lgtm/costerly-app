"""Compute the four criteria once and expose the proof behind each issued comparison."""

from collections import Counter
from contextlib import nullcontext
from time import perf_counter

import pymupdf

from . import inputs, pipeline
from .pages import Pages


def compute(
    *,
    catalog,
    technical,
    queue,
    graph,
    inventory,
    dimensions,
    readings,
    projections,
    frames,
    images,
    originals,
    strokes,
    content,
    observations_only=False,
):
    start = perf_counter()
    native = bool(
        strokes or dimensions.projection_marks or any(x.get("span") for x in dimensions.ledger.values())
    )
    with (
        pymupdf.open(stream=content, filetype="pdf") if b"%PDF-" in content[:1024] else nullcontext()
    ) as pdf:
        pages = Pages(
            frames, images, originals, strokes, native, pdf, getattr(dimensions, "projection_sources", None)
        )
        try:
            scales = dimensions.page_scales | pages.pdf_scales
            doc, source = inputs.build(
                catalog, technical, queue, graph, inventory, dimensions, readings, projections, scales
            )
            pages.prepare(doc, readings, pdf)
            prepared = perf_counter()
            result = pipeline.evaluate(doc, source, readings, pages, observations_only=observations_only)
            result.timings = dict(
                extraction_s=round(prepared - start, 3), evaluation_s=round(perf_counter() - prepared, 3)
            )
            result.native = native
            return result
        finally:
            pages.close()


def support_proposals(result):
    """Use the same directed claims for delivery and for an explicit confirmation."""
    support = {(a, b): reason for a, b, reason in result.graph.get("sources", ())}
    for u, claim in result.ownership.items():
        for v in claim["direct"]:
            support.setdefault((u, v), "one established owner")
    return support


def observations(result, pairs, *, routing=None):
    """Bind all observations to Python-issued IDs. Do not duplicate OCR, measurements or images."""
    if set(pairs.values()) != set(result.rows) or len(pairs) != len(result.rows):
        raise ValueError("Membership evidence does not match the issued queue")
    graph = result.graph
    support = routing.support if routing else support_proposals(result)
    waiting = routing.waiting if routing else None
    links = set(graph["links"])
    review = {(a, b): q for a, b, q in graph["review"]}
    localized = {(a, b): v["reason"] for a, b, v in graph["localization"]}
    corroboration = {(a, b): (why, views) for a, b, why, views in graph.get("corroboration", ())}
    relation = {(a, b): rel for a, b, rel in graph["status"]}
    records = {}
    for token, p in pairs.items():
        if waiting is not None and token not in waiting:
            continue
        r = result.rows[p]
        out = {}
        if r["docs"]:
            out["document"] = [[z["method"], z["source"], z["target"], z["label"]] for z in r["docs"]]
        if r["dims"]:
            out["registered"] = [[x["why"], *x["ids"]] for x in r["dims"]]
        if result.details[p]:
            out["shape"] = result.details[p]
        if r["struct"]:
            out["joint"] = r["struct"]
        if r["partition"]:
            out["partition"] = True
        if p in links:
            if p in corroboration:
                why, views = corroboration[p]
                out["provisional"] = localized.get(p) or ", ".join(why)
                out["witness_ids"] = views
            else:
                out["provisional"] = localized.get(p, "technical link")
        elif relation[p] in ("technical group", "same single owner", "source to existing group"):
            out["context"] = relation[p]
        for directed in (p, p[::-1]):
            if directed in support:
                out.setdefault("support", []).append([*directed, support[directed]])
        if p in review:
            out["check"] = review[p]
        if p in graph["opposed_profiles"]:
            out["opposed_profiles"] = True
        if p in graph["held_before_group"]:
            out["lookalike"] = True
        if p in graph["common_layout"]:
            out["common_layout"] = True
        records[token] = out
    return records


def receipt(result, pairs):
    """Keep raw proof references private and separate from provider decisions."""
    observations_by_id = {}
    counts = Counter()
    for token, p in pairs.items():
        r = result.rows[p]
        observations_by_id[token] = dict(
            documentary=r["docs"],
            dimensional=r["dims"],
            visual=result.details[p],
            structural=r["struct"],
            partition=r["partition"],
        )
        counts.update(k for k in ("docs", "dims", "visual", "struct") if r[k])
    return dict(
        native=result.native,
        timings=result.timings,
        counts=dict(counts),
        by_pair=observations_by_id,
        context=[dict(pair=p, evidence=t) for p, t in sorted(result.outside.items())],
        provisional=result.graph,
        ownership=result.ownership,
    )
