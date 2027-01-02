"""Build one request from the complete 6.x source catalog and the ordered 7.10 queue."""

import hashlib
import json
import re
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass

from agents import membership_input as mi
from agents.membership_delivery import compact_readings, printed_items
from agents.membership_inventory import is_membership_view

from .contract import OBSERVATION_HEADER, OCR_DIMENSION_RULE, PLAN_RULE, build, provider_schema
from .output import Compiler


def enc(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(data):
    return hashlib.sha256(
        data if isinstance(data, bytes) else data.encode()
    ).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def alias(uid):
    match = re.fullmatch(r"sheet-([1-9]\d*)-view-([1-9]\d*)", uid)
    require(match, "unrecognized island ID")
    return ".".join(match.groups())


def scope_ids(data, forward):
    def change(key):
        """Rewrite a registered ID only. OCR values and printed marks stay literal."""
        return forward[key]

    def occurrence(key):
        uid, sep, n = key.rpartition("-D")
        require(sep and n.isdigit(), "invalid occurrence suffix")
        return change(uid) + sep + n

    for row in data["rows"]:
        for field in ("island_ids", "annotation_ids"):
            row[field] = [change(x) for x in row[field]]
        if row.get("leader_hint"):
            row["leader_hint"] = change(row["leader_hint"])
    for note in data["notes"]:
        note["annotation_id"] = change(note["annotation_id"])
    for item in data["inventory"]:
        item["group_id"] = change(item["group_id"])
        for o in item["occurrences"]:
            o["occurrence_id"] = occurrence(o["occurrence_id"])
    for g in data["catalog"].values():
        for field in ("group_id", "detail_parent", "heading_scope"):
            if g.get(field) and not (field == "heading_scope" and g[field] == "page"):
                v = g[field]
                g[field] = [change(u) for u in v] if isinstance(v, list) else change(v)
    context = data["context"]
    for page in context["pages"]:
        for field in ("context", "islands"):
            page[field] = [change(u) for u in page[field]]
        if mark := page.get("stamp_match"):
            mark["islands"] = [change(u) for u in mark["islands"]]
    context["templates"] = {change(u): v for u, v in context["templates"].items()}
    return occurrence


@dataclass(frozen=True)
class Packet:
    index: dict
    aliases: dict
    compiler: Compiler
    prompt: str
    schema: dict
    text: str
    pairs: dict
    audit: dict

    def allowance(self, initial, limit):
        # Reserve the same envelope for both inputs, including decisions and unqueued sources.
        estimate = 2048 + 96 * len(self.pairs) + 108 * len(self.aliases)
        return min(limit, max(initial, ((estimate + 31) // 32) * 32))


def prepare(
    *,
    variant,
    image_audit,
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
    queue,
    observations,
    all_islands=False,
):
    """Build only the requested evidence variant, then bind its exact response domain."""
    original_rows = rows
    shown_fact_ids = shown
    require(variant in ("A", "C"), "Unknown Membership variant")
    roster = catalog
    pairs = mi.worklist(queue)
    require(
        len(set(map(frozenset, pairs.values()))) == len(pairs), "duplicate candidates"
    )
    forward = {u: alias(u) for u in roster}
    for u, row in roster.items():
        require(forward[u].split(".")[0] == str(row["page_number"]), "wrong ID page")
    independent = [
        n["annotation_id"] for n in notes if n["annotation_id"] not in roster
    ]
    for n, uid in enumerate(independent, 1):
        forward[uid] = f"N{n:03d}"
    require(len(independent) == len(set(independent)), "duplicate note ID")
    require(len(set(forward.values())) == len(forward), "ID collision")
    inverse = {k: v for v, k in forward.items()}
    islands = [forward[u] for u in roster]
    short_pairs = {t: [forward[a], forward[b]] for t, (a, b) in pairs.items()}
    index = dict(
        islands=islands, notes=[forward[n] for n in independent], pairs=short_pairs
    )
    require(
        [(t, tuple(inverse[u] for u in uv)) for t, uv in short_pairs.items()]
        == list(pairs.items()),
        "endpoints",
    )
    raw = deepcopy(
        {
            "catalog": catalog,
            "rows": rows,
            "inventory": inventory,
            "notes": notes,
            "context": context,
        }
    )
    cat, rows, inv, notes, context = [
        raw[k] for k in ("catalog", "rows", "inventory", "notes", "context")
    ]
    require(
        set(observations.rows) == set(observations.details) == set(pairs.values()),
        "observations do not match queue",
    )
    unit = graph["effective_document_dimension_unit"]
    pages = {u: g["page_number"] for u, g in cat.items()}
    ends = {u for uv in pairs.values() for u in uv}
    protect = (
        ends
        | {u for u, g in cat.items() if is_membership_view(g)}
        | {g.get("detail_parent") for g in cat.values()}
    )
    _, titles, omit = compact_readings(
        cat, pages, protect, notes, mi.index_readings(rows), inv, unit, context
    )
    before = [(r["fact_id"], r["text"]) for r in rows]
    occurrence = scope_ids(raw, forward)
    require(before == [(r["fact_id"], r["text"]) for r in rows], "changed a literal")
    shown = set()
    ocr = mi.format_island_ocr(
        rows, notes, shown, indexed=mi.index_readings(rows), omit=omit,
        dimension_rule=OCR_DIMENSION_RULE,
    )
    require(
        shown.isdisjoint(omit) and shown | omit == {r["fact_id"] for r in rows},
        "OCR coverage",
    )
    title_fields = {
        p: {forward[u]: v for u, v in table.items()} for p, table in titles.items()
    }
    doc = mi.format_document_context(
        context, titles=title_fields, items=printed_items(observations, marks),
        plan_rule=PLAN_RULE,
    )
    if adjacent:
        doc += "\nAdjacent captions, verify scope " + enc(
            {forward[u]: v["text"] for u, v in adjacent.items()}
        )
    fingerprint = list(
        mi.fingerprint_lines(
            inv,
            graph["document_dimension_weights"],
            unit,
            rows,
            ledger,
            island_refs_only=True,
        )
    )
    mm = {
        f"{v['group_id']}-{reading[0]}": reading[1]
        for line, v in zip(fingerprint[3:], inv, strict=True)
        for reading in json.loads(line.split(" ", 1)[1])[2]
    }
    full_mm = {
        o["occurrence_id"]: o["value_mm"]
        for view in inventory
        for o in view["occurrences"]
        if o.get("value_mm") is not None
    }
    require(
        {
            inverse[k.rsplit("-D", 1)[0]] + "-D" + k.rsplit("-D", 1)[1]: v
            for k, v in mm.items()
        }
        == full_mm,
        "fingerprint round trip",
    )
    admin = {v["annotation_id"] for v in notes if v.get("administrative")}
    lines = [
        ocr,
        doc,
        *fingerprint,
        f"ISLAND INVENTORY. {len(cat)} islands. Bounds in overview pixels if present, otherwise page pixels.",
    ]
    for view in cat.values():
        p = view["page_number"]
        frame = frames[p]["fusion_dimensions"]
        dims = frame["width"], frame["height"]
        box = [
            view["bbox"][k]
            for k in ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
        ]
        if p in overview_maps:
            transform = overview_maps[p]
            box, dims = transform.box(box), transform.target
        lines.append(
            mi.inventory_line(view, box, dims)
            + ("|administrative" if view["group_id"] in admin else "")
        )
    lines += [
        "Independent note IDs: " + enc(index["notes"]),
        "CANDIDATE PAIR QUEUE. [key,A,B].",
    ]
    lines.extend(enc([t, *uv]) for t, uv in short_pairs.items())
    common = "\n".join(lines)
    supplement = {}
    for t, edge in pairs.items() if variant == "C" else ():
        r = observations.rows[edge]
        facts = {}
        if r["docs"]:
            require(
                all({d["source"], d["target"]} == set(edge) for d in r["docs"]),
                "documentary endpoints",
            )
            facts["D"] = [
                list(z)
                for z in dict.fromkeys(
                    (forward[d["source"]], forward[d["target"]], d["label"])
                    for d in r["docs"]
                )
            ]
        if r["dims"]:
            facts["M"] = [
                [[occurrence(x) for x in side] for side in z["ids"]] for z in r["dims"]
            ]
            for match in facts["M"]:
                for uid, side in zip(short_pairs[t], match, strict=True):
                    require(
                        all(k in mm and k.startswith(uid + "-D") for k in side),
                        "measurement endpoint",
                    )
        if observations.details[edge]:
            facts["G"] = observations.details[edge]
        if r["struct"]:
            facts["S"] = [[kind, forward[uid]] for kind, uid in r["struct"]]
        if facts:
            supplement[t] = facts
    extra = f"\n{OBSERVATION_HEADER}\n"
    extra += "\n".join(enc([t, f]) for t, f in supplement.items())
    if not supplement:
        extra = ""
    crop_frames = {}
    for record in image_audit:
        crop_frames[forward[record["group_id"]]] = [
            record["page_crop_bbox"][key]
            for key in ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
        ]
    context_records = {u: [] for u in inverse}
    for r in rows:
        if r["fact_id"] in shown:
            for u in set(r["island_ids"] + r["annotation_ids"]):
                context_records[u].append((r["text"], r["fact_id"]))
    addresses = {
        "frames": crop_frames,
        "readings": context_records,
        "inverse": inverse,
        "labels": {
            forward[k]: (v["representation_kind"], v["role"]) for k, v in roster.items()
        },
    }
    report = {
        "islands": len(islands),
        "ocr_records": len(shown),
        "independent_notes": len(independent),
        "measurements": len(mm),
        "Q": len(queue.local),
        "X": len(queue.cross),
        "islands_in_queue": len(ends),
        "off_queue": len(islands) - len(ends),
        "crops": len(crop_frames),
        "all_islands": all_islands,
        "overview_pages": sorted(
            {g["page_number"] for g in roster.values() if all_islands or is_membership_view(g)}
        ),
        "summarized_ids": [],
        "notes_in_inventory": len(notes) - len(independent),
        "observation_pairs": len(supplement),
        "observations": dict(Counter(k for v in supplement.values() for k in v)),
        "variant": variant,
        "source_ids": inverse,
        "evidence_sha256": digest(common + extra),
        "base_sha256": digest(common),
    }
    require(
        set(crop_frames) == set(islands) and len(crop_frames) == len(image_audit),
        "missing crop frame",
    )
    # Retain the literal lookup path from request positions to the original facts.
    for original, sent in zip(original_rows, rows, strict=True):
        original["ocr_position"] = sent["ocr_position"]
    shown_fact_ids.update(shown)
    prompt, schema, _ = build(index)
    return Packet(
        index,
        forward,
        Compiler(index, schema, addresses),
        prompt,
        provider_schema(schema),
        common + extra,
        pairs,
        report,
    )
