"""Bind explicit whole-object measurements before deriving any part sizes."""
import re

from use_cases.cycle_facts.registry import text_measurements, dimension_strength
from use_cases.estimation_casework_notes import envelope_notes
from use_cases.estimation_node_contract import CASEWORK_BASES

_LOCAL = re.compile(
    r"секци|част[иь]|ниш[аиуы]|полк|полок|проём|проем|двер|фасад|короб[ак]|цокол|панел|"
    r"\b(?:section|bay|opening|shelf|shelves|doors?|panels?|plinth|niche|cutout|drawer|module)\b|"
    r"מדף|מדפים|דלת|נישה|מגירה|פתח|יחידת צד|≈|~|\b(?:approx|about|около)", re.I)
_MAIN = re.compile(r"основн\w+ (?:част|секци)|main (?:section|body)|חלק ראשי", re.I)
_RETURN = re.compile(r"боков\w+ секци|торцев\w+ секци|side section|return section|יחידת צד", re.I)


def read_envelope(requirements):
    """Ignore localized dimensions even if labelled as a carcass role."""
    # Scope local qualifiers to individual statements while keeping source IDs.
    # A caption ending in a colon also owns the following dimension list.
    statements = []
    for req in requirements:
        if req.get("kind") != "dimension":
            continue
        local_heading = False
        for line in re.split(r"[;\n]", req.get("quote") or ""):
            line = line.strip()
            if not line:
                continue
            if line.endswith(":"):
                local_heading = bool(_LOCAL.search(line))
                continue
            if not local_heading:
                statements.append({**req, "quote": line})
    requirements = statements
    values, local = {}, {}
    for req in requirements:
        if (req.get("polarity") != "required" or req.get("kind") != "dimension"
                or not req.get("source_ref") or req.get("scope") == "unresolved"
                or not set(req.get("roles", ())) & {"carcass_side", "carcass_top", "carcass_bottom", "carcass_back"}):
            continue
        quote = req["quote"]
        for reading in text_measurements(quote):
            axis, mm = reading["property"], reading.get("value_mm")
            if not mm or axis not in {"width", "height", "depth"}:
                continue
            if _LOCAL.search(quote):
                if axis == "width" and _MAIN.search(quote):
                    local.setdefault("main", set()).add(mm)
                if axis == "depth" and _RETURN.search(quote):
                    local.setdefault("return", set()).add(mm)
                continue
            values.setdefault(axis, {}).setdefault(mm, []).append(req)
    result, conflicts = {}, {}
    for axis, candidates in values.items():
        if len(candidates) != 1:
            conflicts[axis] = sorted(candidates)
            continue
        mm, rows = next(iter(candidates.items()))
        result[axis] = dict(mm=mm, basis="source_note_dimension", source_quote=rows[0]["quote"],
                            refs=list(dict.fromkeys(r["source_ref"] for r in rows)),
                            requirement_ids=list(dict.fromkeys(r["id"] for r in rows if r.get("id"))))
    for axis, note in envelope_notes([r for r in requirements if r.get("kind") == "dimension"
                                     and not _LOCAL.search(r.get("quote", ""))]).items():
        if axis not in conflicts:
            result.setdefault(axis, note)
    composition = {}
    if all(len(local.get(k, ())) == 1 for k in ("main", "return")):
        widths = {key: next(iter(items)) for key, items in local.items()}
        if sum(widths.values()) == result.get("width", {}).get("mm"):
            composition = widths
    return dict(axes=result, conflicts=conflicts, width_components=composition)


def apply_envelopes(analyze, geometry):
    for oid, obj in analyze["objects"].items():
        blocks = [b for b in obj["planner"]["blocks"] if b["basis"] in CASEWORK_BASES]
        if not blocks:
            continue
        info = analyze.get("understanding", {}).get(oid, {})
        record = read_envelope(info.get("source_requirements", ()))
        if not (record["axes"] or record["conflicts"]):
            continue
        obj["envelope_audit"] = record
        # Several projections are not evidence that every node spans the body.
        # Bind a composite front only if the printed return closes the width
        # chain and exactly one multi-position elevation can own that span.
        owners = blocks
        if len(blocks) > 1:
            owners = [b for b in blocks if record["width_components"]
                      and len(b.get("positions", ())) > 1 and any(
                          analyze.get("islands", {}).get(a["view_id"]) == "Front elevation"
                          for a in b.get("appearances", ()))]
        if len(owners) != 1:
            continue
        owner = owners[0]["id"]
        record["block_id"] = owner
        block = next(b for b in geometry["objects"][oid]["blocks"] if b["block_id"] == owner)
        sizes = block["measurements"]
        for axis, note in record["axes"].items():
            prior = sizes.get(axis, {})
            if dimension_strength(prior) >= 3 or prior.get("method") == "printed_dimension" and prior.get("value_mm"):
                if abs(prior["value_mm"] - note["mm"]) > .01:
                    record["conflicts"][axis] = [prior["value_mm"], note["mm"]]
                continue
            sizes[axis] = dict(value_mm=note["mm"], method=note["basis"], dimension_proof=note,
                               sources=[{"source_id": ref} for ref in note["refs"]])
        if record["conflicts"]:
            block["envelope_conflicts"] = record["conflicts"]
