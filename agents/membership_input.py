"""Membership 8.1. Build a single input from the 6.x inventory and 7.10 worklist."""

import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from agents.membership_context import format_document_context
from agents.membership_delivery import prepare_delivery
from agents.membership_inventory import inventory_line
from agents.membership_ocr import format_island_ocr, index_readings

ROOT = Path(__file__).parent


@lru_cache(maxsize=1)
def contract():
    return (
        (ROOT / "prompts/membership.md").read_text(encoding="utf-8"),
        json.loads((ROOT / "schemas/membership.json").read_text(encoding="utf-8")),
    )


def parse_answer(text):
    """Reject duplicate JSON keys before they can hide an earlier verdict or disposition."""

    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise json.JSONDecodeError("Duplicate Membership field", text, 0)
        return obj

    return json.loads(text, object_pairs_hook=unique)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def worklist(queue):
    pairs = {queue.pairs[pair]["token"]: pair for pair in queue.local}
    pairs.update((token, (row["a"], row["b"])) for token, row in queue.cross.items())
    if len(pairs) != len(queue.pairs) or set(pairs.values()) != set(queue.pairs):
        raise ValueError("Membership queue must preserve every issued pair exactly once")
    return pairs


def fingerprint_lines(inventory, weights, unit, rows, ledger):
    """Keep the SF ledger and original coordinates in Python. Expose citable occurrence IDs."""
    by_id = {r["fact_id"]: r for r in rows}
    yield ("DIMENSIONAL FINGERPRINT. Document unit " + unit + ". [mm,document count,weight]")
    yield compact([[x["mm"], x["count"], round(x["weight"], 6)] for x in weights["values"]])
    yield (
        "By island [outline px,horizontal span px,measurements]. Each measurement is "
        "[occurrence ID,mm,optional axis and limits in page PDF points]. "
        "Compare ratios and corresponding axes after rotation or scale changes. Use the occurrence or island ID as source. "
        "Exact source numbers may be represented by their normalized measurement alone. Position and source mappings stay with Python. Dnnn is local to this island. Cite the full <group_id>-Dnnn outside the row."
    )
    for view in inventory:
        values = []
        seen = set()
        for item in view["occurrences"]:
            if item.get("value_mm") is None:
                continue
            oid = item["occurrence_id"]
            suffix = oid.removeprefix(view["group_id"] + "-")
            if suffix == oid or not re.fullmatch(r"D\d+", suffix) or suffix in seen:
                raise ValueError("Invalid scoped Membership occurrence ID")
            seen.add(suffix)
            value = [suffix, item["value_mm"]]
            axes = {
                by_id[f]["dimension_axis"]
                for f in item["source_fact_ids"]
                if f in by_id and by_id[f].get("dimension_axis")
            }
            spans = set()
            for ref in item["source_fact_ids"]:
                span = ledger.get(ref, {}).get("span")
                if span:
                    axis = span["axis"]
                    lo, hi = sorted((span["start"][axis], span["end"][axis]))
                    spans.add(("xy"[axis], round(lo, 1), round(hi, 1)))
            if len(spans) == 1:
                value.extend(next(iter(spans)))
            elif not spans and len(axes) == 1:
                value.append(next(iter(axes)))
            values.append(value)
        yield (
            view["group_id"]
            + " "
            + compact(
                [
                    view.get("pixel_outline_px"),
                    view.get("pixel_horizontal_span_px"),
                    values,
                ]
            )
        )


def pair_lines(queue, scores, pairs, evidence):
    yield (
        "CANDIDATE PAIR QUEUE. Each row is [pair ID,A,B,task,7.5 score,matched "
        "[A mm,B mm,repeat count],other evidence]. Compare every row including zero and null scores. "
        "Q is local and X is cross-sheet. For directed support A supports B means B is the owner. "
        "Local observations use document [method,source,target,label], registered [method,A occurrence IDs,"
        "B occurrence IDs], shape and joint [method,witness ID]. Verify provisional technical links and "
        "support [source,owner,reason] against the drawings. VERIFY IDENTITY tests provisional. "
        "VERIFY SUPPORT tests the directed support. COMPARE has no proposed answer. "
        "Context is indirect. Check lookalikes, "
        "partitions and competing owners. Missing observations are neutral. Decide every pair independently."
    )
    for token, pair in pairs.items():
        row = queue.pairs[pair]
        scored = scores.get(pair, {})
        if token.startswith("Q") and not scored:
            raise ValueError("Missing local pair measurements for " + token)
        values = [
            [v["left_mm"], v["right_mm"], v["matched_occurrences"]] for v in scored.get("features", ())
        ]
        if scored and scored["group_id_a"] != pair[0]:
            values = [[b, a, n] for a, b, n in values]
        extra = {key: row[key] for key in ("author_mark", "plan", "elevation", "witness_ids") if key in row}
        if token.startswith("X"):
            extra["reasons"] = row["reasons"]
        if chain := scored.get("dimension_chain_match"):
            extra["chain"] = {
                k: chain[k]
                for k in ("axis", "chain_view", "total_view", "total_mm", "values_mm")
                if k in chain
            }
        for key in ("pixel_outline", "pixel_horizontal_span"):
            if key in scored:
                extra[key] = scored[key]["match"]
        observed = evidence[token]
        task = "COMPARE"
        if "provisional" in observed:
            task = "VERIFY IDENTITY"
        elif "support" in observed:
            task = "VERIFY SUPPORT"
        if "witness_ids" in observed and "witness_ids" in extra:
            observed = dict(
                observed,
                witness_ids=sorted(set(observed["witness_ids"]) | set(extra["witness_ids"])),
            )
        extra.update(observed)
        yield compact(
            [
                token,
                *pair,
                task,
                scored.get("dimension_similarity_score", row.get("score")),
                values,
                extra,
            ]
        )


def prepare(
    *,
    catalog,
    frames,
    overview_maps,
    rows,
    notes,
    shown,
    context,
    marks,
    adjacent,
    inventory,
    ledger,
    graph,
    projections,
    queue,
    remote,
    references,
    provisional,
):
    """Render each evidence section once. Never parse the rendered text back into the catalog."""
    from agents.membership_routing import route

    pairs = worklist(queue)
    routing = route(pairs, catalog, inventory, provisional)
    waiting = routing.waiting
    open_pairs = {t: p for t, p in pairs.items() if t in waiting}
    scores = {
        tuple(sorted((s["group_id_a"], s["group_id_b"]))): s
        for s in graph["dimension_similarity_candidates"]
    }
    scores.update(remote)
    # Keep the two finite worklists adjacent, after the bulk evidence, with one row per ID.
    administrative = {n["annotation_id"] for n in notes if n.get("administrative")}
    independent = [n["annotation_id"] for n in notes if n["annotation_id"] not in catalog]
    from agents.membership_evidence import observations

    evidence = observations(provisional, pairs, routing=routing)
    indexed = index_readings(rows)
    if len({row["fact_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate Membership OCR ID")
    plan, titles, items, omit = prepare_delivery(
        cat=catalog,
        notes=notes,
        indexed=indexed,
        inventory=inventory,
        unit=graph["effective_document_dimension_unit"],
        context=context,
        ev=provisional,
        routing=routing,
        open_pairs=open_pairs,
        observations=evidence,
        queue=queue,
        overview=overview_maps,
        references=references,
        projections=projections,
        adjacent=adjacent,
        marks=marks,
    )
    routing.delivery = plan
    islands = [
        f"ISLAND INVENTORY. {len(catalog)} islands. SOLO {len(plan.solo)}, SOURCE {len(plan.sources)}. "
        "Bounds in overview pixels if present, otherwise page pixels."
    ]
    for view in catalog.values():
        page = view["page_number"]
        size = frames[page]["fusion_dimensions"]
        dims = size["width"], size["height"]
        box = [view["bbox"][k] for k in ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")]
        if page in overview_maps:
            box, dims = overview_maps[page].box(box), overview_maps[page].target
        flag = "|administrative" if view["group_id"] in administrative else ""
        state = plan.task(view["group_id"])
        islands.append(inventory_line(view, box, dims) + flag + "|" + state)
    lines = []
    ocr = format_island_ocr(rows, notes, shown, indexed=indexed, omit=omit)
    if shown | omit != {row["fact_id"] for row in rows}:
        raise ValueError("Incomplete Membership OCR ledger")
    positions = defaultdict(set)
    for row in rows:
        if row["fact_id"] in shown:
            pos = row["ocr_position"]
            positions[row["page_number"], pos["scope"], row["ocr_kind"]].add(pos["index"])
    lines.append(ocr)
    lines.append(format_document_context(context, titles=titles, items=items))
    if adjacent:
        lines.append(
            "Adjacent captions, verify scope " + compact({k: v["text"] for k, v in adjacent.items()})
        )
    visible = [v for v in inventory if v["group_id"] in plan.full]
    lines.extend(
        fingerprint_lines(
            visible,
            graph["document_dimension_weights"],
            graph["effective_document_dimension_unit"],
            rows,
            ledger,
        )
    )
    projections = [z for z in projections if plan.full.intersection(z["views"])]
    if projections:
        lines.append("Projection observations. Evidence-only views cannot establish an item.")
        for hint in projections:
            body = {
                k: v
                for k, v in hint.items()
                if k in ("page", "grade", "views", "dimensions", "evidence_only")
            }
            if hint.get("calls"):
                body["calls"] = {uid: call[0] for uid, call in hint["calls"].items()}
            lines.append(compact(body))
    references = [
        z
        for z in references
        if set(z[:2]) <= plan.full and not (z[2] == "aligned" and plan.context.intersection(z[:2]))
    ]
    if references:
        lines.append("Context or support only, no new pair decisions " + compact(references))
    if routing.members:
        from agents.membership_evidence.assembly import parts

        groups = parts({u for p in routing.local for u in p}, routing.local)
        lines.append(
            "FIXED technical items, each list is one item. No re-evaluation "
            + compact(sorted(sorted(g) for g in set(groups.values())))
        )
        if routing.sources:
            lines.append("FIXED assignments [source,owner anchor] " + compact(sorted(routing.sources)))
    if routing.members - plan.full:
        lines.append(
            "FIXED views without a crop are summarized above. Use the page overview and printed identifiers for scope. Flag unresolved conflicts for review."
        )
    lines.extend(islands)
    lines.append("Non-island note IDs for assignment, exclusion or review: " + compact(independent))
    lines.append(f"OPEN comparisons for pair_decisions: {len(open_pairs)}.")
    lines.extend(pair_lines(queue, scores, open_pairs, evidence))
    text = "\n".join(lines)
    return (
        text,
        routing,
        dict(
            islands=len(catalog),
            local_decisions=routing.receipt(),
            open_pairs=len(waiting),
            open_islands=len(plan.solo) + len(plan.sources),
            solo=len(plan.solo),
            sources=len(plan.sources),
            context_ids=sorted(plan.context),
            summarized_ids=sorted(catalog.keys() - plan.full),
            fingerprint_rows=len(visible),
            measurements=sum(o.get("value_mm") is not None for v in visible for o in v["occurrences"]),
            ocr_inventory=len(rows),
            ocr_records=len(shown),
            ocr_scopes=len(positions),
            ocr_positions=sum(map(len, positions.values())),
            ocr_chars=len(ocr),
            annotations=len(notes),
            q=len(queue.local),
            x=len(queue.cross),
            context_chars=len(text),
        ),
    )


def check_delivery(content, crops, overviews, catalog):
    issued = [c["group_id"] for c in crops]
    pages = [p["page_number"] for p in overviews]
    if (
        len(issued) != len(catalog)
        or set(issued) != set(catalog)
        or len(set(pages)) != len(pages)
        or len(content) != 2 * (len(issued) + len(pages)) + 1
        or any(x["type"] != "image" for x in content[1::2])
        or len({x["text"] for x in content[:-1:2]}) != len(issued) + len(pages)
    ):
        raise ValueError("Missing or repeated Membership image")
