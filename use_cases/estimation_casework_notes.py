"""Object-scoped, explicit measurements from Calculation source quotes."""
from functools import lru_cache
import re

from use_cases.manufacturing_lexicon import reference

_NUMBER = r"\d{1,5}(?:[.,]\d{1,3})?"
_UNIT = r'(см|мм|mm|cm|ס"מ|מ"מ)(?!\w)'


@lru_cache(maxsize=1)
def _axes():
    labels = {word.casefold(): term["id"].split(".")[1] for term in reference()["terms"] if term.get("axis_labels")
              for word in [*term["axis_labels"], term["english"], *term["hebrew"], *term["calculation_aliases"]]}
    label = "|".join(map(re.escape, sorted(labels, key=len, reverse=True)))
    pair = rf"({label})\s*[:=]?\s*({_NUMBER})"
    return labels, re.compile(r"(?<!\w)" + r"\s*[x×х]\s*".join([pair]*3) + r"\s*" + _UNIT, re.I)


def _mm(number, unit):
    return round(float(number.replace(",", ".")) * (10 if unit.lower() in {"cm", "см", 'ס"מ'} else 1))


def envelope_notes(requirements, *, known=None):
    """Use an explicit W/H/D triple in a mixed caption only as a fallback for this cabinet."""
    labels, pattern = _axes()
    dimensions, captions = {}, {}
    for req in requirements:
        if (req.get("polarity") != "required" or not req.get("source_ref")
                or not set(req.get("roles", ())) & {"carcass_side", "carcass_top", "carcass_bottom"}):
            continue
        explicit = req.get("kind") == "dimension"
        if not explicit and (req.get("scope") == "unresolved" or req.get("kind") == "exclusion"):
            continue
        candidates = dimensions if explicit else captions
        for match in pattern.finditer(req["quote"]):
            axes = {labels[match[i].casefold()]: _mm(match[i+1], match[7]) for i in (1, 3, 5)}
            if len(axes) != 3 or not all(0 < mm <= 30000 for mm in axes.values()):
                continue
            candidates[tuple(sorted(axes.items()))] = {
                key: dict(mm=value, basis="source_note_dimension", refs=[req["source_ref"]],
                          source_quote=match[0], source_offset=match.start())
                for key, value in axes.items()}
    # A mixed quote must neither replace an explicit triple nor break a tie between conflicting ones.
    candidates = dimensions or captions
    if len(candidates) != 1:
        return {}
    result = next(iter(candidates.values()))
    if not dimensions and known and any(known.get(k) and known[k] != d["mm"] for k, d in result.items()):
        return {}
    return result


_LOCAL = re.compile(
    r"секци|част[иь]|ниш[аиуы]|полк|полок|проём|проем|двер|фасад|короб[ак]|цокол|панел|"
    r"\b(?:section|bay|opening|shelf|shelves|doors?|panels?|plinth|niche|cutout|drawer|module)\b|"
    r"מדף|מדפים|דלת|נישה|מגירה|פתח|יחידת צד|≈|~|\b(?:approx|about|около)", re.I)
_MAIN = re.compile(r"основн\w+ (?:част|секци)|main (?:section|body)|חלק ראשי", re.I)
_RETURN = re.compile(r"боков\w+ секци|торцев\w+ секци|side section|return section|יחידת צד", re.I)


def read_envelope(requirements):
    """Ignore localized dimensions even if labelled as a carcass role."""
    from use_cases.cycle_facts.registry import text_measurements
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
        # Join thousands only within a labelled length, retaining the literal for audit.
        normalized = re.sub(r"(?<![\d.,])(\d{1,3})[ \u00a0\u202f]+(\d{3})(?=\s*(?:mm|мм|cm|см|מ[״\x22]?מ|ס[״\x22]?מ)\b)",r"\1\2",quote,flags=re.I)
        for reading in text_measurements(normalized):
            axis, mm = reading["property"], reading.get("value_mm")
            if not mm or axis not in {"width", "height", "depth"}:
                continue
            if _LOCAL.search(quote):
                if axis == "width" and _MAIN.search(quote):
                    local.setdefault("main", set()).add(mm)
                if axis == "depth" and _RETURN.search(quote):
                    local.setdefault("return", set()).add(mm)
                if axis == "width" and _RETURN.search(quote):
                    local.setdefault("return_span", set()).add(mm)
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
        widths = {key: next(iter(local[key])) for key in ("main","return")}
        if sum(widths.values()) == result.get("width", {}).get("mm"):
            composition = widths
    span = local.get("return_span", set())
    return dict(axes=result, conflicts=conflicts, width_components=composition,
                return_span=next(iter(span)) if composition and len(span)==1 else None)


def wardrobe_tier_labels(block, views, body):
    """Map a marginal label's centre from its linked elevation into front coordinates."""
    frames = {block["appearances"][0]["view_id"]: body}
    layout = block.get("interior_layout")
    if layout:
        frames[layout["view_id"]] = layout["bbox_px"]
    for row in block.get("wardrobe_labels", ()):
        vid = row["view_id"]
        if vid not in frames or vid not in views:
            continue
        left, top, right, bottom = frames[vid]
        box = row["normalized_bbox"]
        x = (box["top_left_x"] + box["bottom_right_x"]) * views[vid]["width"] / 2
        y = (box["top_left_y"] + box["bottom_right_y"]) * views[vid]["height"] / 2
        if bottom <= top or right <= left or min(abs(x-left), abs(x-right)) > .15 * (right-left):
            continue
        if not re.fullmatch(rf"\s*{_NUMBER}\s*(?:{_UNIT})?\s*", row["original_text"], re.I):
            continue
        yield (body[1] + (y-top) * (body[3]-body[1]) / (bottom-top),
               row["value_mm"], ["measurement:" + row["id"], *row["source_refs"]])


def door_tiers(requirements, height, tiers, width_mm, pixel_width, *, labels=()):
    """Check labelled heights against one uniform raster elevation and its independent width scale."""
    if not height or not width_mm or not pixel_width or len(tiers) < 2:
        return {}
    matches = {}
    for top, bottom in tiers:
        expected = (bottom-top) * width_mm / pixel_width
        choices = {}
        for row in requirements:
            if row.get("kind") != "dimension" or row.get("polarity") != "required" or not row.get("source_ref"):
                continue
            token = re.fullmatch(rf"\s*({_NUMBER})\s*(?:{_UNIT})?\s*", row["quote"], re.I)
            if not token or not re.search(r"height|высот|גובה", row.get("value") or "", re.I):
                continue
            mm = _mm(token[1], token[2] or "mm")
            if abs(mm-expected) <= .035 * expected:
                choices[mm] = [row["source_ref"]]
        if not choices:
            for y, mm, refs in labels:
                if top <= y <= bottom and abs(mm-expected) <= .035 * expected:
                    choices.setdefault(mm, refs)
        if len(choices) != 1:
            return {}
        mm, refs = choices.popitem()
        matches[(top, bottom)] = dict(mm=mm, basis="source_note_dimension", refs=refs)
    return matches if 0 <= height - sum(m["mm"] for m in matches.values()) <= 150 else {}


def rail_count(findings, requirements, *, closed_views=()):
    counts, refs, named = {}, [], []
    for item in findings:
        if item.get("role") != "wardrobe_rail":
            continue
        source = item["source"]
        vid = source["view_id"]
        if vid in closed_views and source.get("quantity_basis") != "printed_count":
            continue
        if source.get("localization_issue") or re.search(
                r"\b(?:circles?|dots?|knobs?|handles?|pulls?|кружк\w*|точк\w*)\b", source.get("evidence",""), re.I):
            continue
        if source.get("quantity") and source.get("quantity_basis") in {"visible_count", "printed_count"}:
            counts[vid] = counts.get(vid, 0) + source["quantity"]
            refs.append(vid)
    for row in requirements:
        if row.get("polarity") != "required" or "hardware.wardrobe_rail" not in row.get("concepts", ()):
            continue
        if re.search(r"\b(?:без|no|without|existing|существующ\w*|ללא)\b", row["quote"], re.I):
            continue
        qty = re.search(r"\b([1-9]\d?|две|two)\s+(?:штанг\w*|wardrobe rails|clothes rails|מוטות)\b", row["quote"], re.I)
        if qty:
            named.append(int(qty[1]) if qty[1].isdigit() else 2)
        elif row.get("quantity"):
            named.append(row["quantity"])
        refs.append(row["source_ref"])
    if not refs:
        return None
    # The same rail can be visible in both an elevation and a render.
    return max([1, *counts.values(), *named]), sorted(set(refs)), bool(counts or named)


def niche_dimensions(requirements):
    widths, heights, captions, quantities = {}, {}, {}, set()
    # Some readers emit one dimension caption and separate role fragments of that same quote.
    fragments = {}
    for item in requirements:
        if item.get("source_ref") and item.get("polarity") == "required" and item.get("quote"):
            fragments.setdefault(item["source_ref"], []).append(item)
    niche = r"\b(?:ниша|niche|נישה)\b"
    for req in requirements:
        if req.get("polarity") != "required" or not req.get("source_ref"):
            continue
        quote, roles = req["quote"], set(req.get("roles", ()))
        if "cabinet_shelf" in roles and req.get("quantity"):
            quantities.add(req["quantity"])
        if re.search(niche, quote, re.I) and re.search(r"полками|полки|shelves|מדפים", quote, re.I):
            caption_roles = {role for item in fragments[req["source_ref"]] if item["quote"] in quote
                             for role in item.get("roles", ())}
            if not {"door_front", "cabinet_shelf"} <= caption_roles:
                continue
            triples = list(re.finditer(r"(?<![\w.,])" + r"\s*[xх×]\s*".join([f"({_NUMBER})"]*3)
                                       + r"\s*" + _UNIT, quote, re.I))
            if len(triples) == 1:
                m = triples[0]
                # Multiple requirements can quote one caption for different roles.
                # Keep distinct quotes and independent sources ambiguous.
                captions[req["source_ref"], quote] = [_mm(m[i], m[4]) for i in (1, 2, 3)]
        match = re.fullmatch(rf"\s*({_NUMBER})\s*{_UNIT}\s*", quote, re.I)
        if req.get("kind") != "dimension" or not match:
            continue
        mm = _mm(*match.groups())
        # The numeric quote and the three-value caption must agree. A generic
        # carrier role (e.g. side) can describe either edge of the opening.
        label = req.get("value") or ""
        w = bool(re.search(r"\b(?:width|ширина|רוחב)\b", label, re.I))
        h = bool(re.search(r"\b(?:height|высота|גובה)\b", label, re.I))
        if w and h:
            continue
        niche_axis = roles == {"fixed_panel"} and re.search(niche, label, re.I)
        if (w or h) and not niche_axis and not roles.intersection({"carcass_side", "carcass_top", "carcass_bottom", "door_front"}):
            continue
        if w or (not h and roles and roles <= {"carcass_top", "carcass_bottom"}):
            widths[mm] = req["source_ref"]
        elif h or roles == {"carcass_side"}:
            heights[mm] = req["source_ref"]
    if len(captions) != 1 or len(widths) != 1 or len(heights) != 1 or len(quantities) > 1:
        return None
    ((caption, _), values), = captions.items()
    width, height = next(iter(widths)), next(iter(heights))
    for axis in (width, height):
        if axis not in values:
            return None
        values.remove(axis)
    depth, = values
    if not (100 <= depth <= 800 and 150 <= width <= 1000 and 250 <= height <= 3000):
        return None
    return width, height, depth, [caption, widths[width], heights[height]], next(iter(quantities), None)


def _exclude_context_mirror(obj, inventory, oid, requirements):
    if any(re.search(r"mirror|зеркал|מראה", str(row.get("quote", "")), re.I) for row in requirements):
        return
    items = inventory.get("objects", {}).get(oid, {}).get("items", [])
    for scope in list(obj["shared_parts"]):
        if scope["role"] != "mirror" or any(p.get("quantity") for p in scope["parts"]):
            continue
        item = next((i for i in items if i["id"] == scope["id"]), None)
        refs = (item or {}).get("source_refs", [])
        if refs and all(not ref.get("source_text") and re.search(
                r"partial|clipped|edge of|background|context", ref.get("evidence",""), re.I) for ref in refs):
            obj.setdefault("context_only", []).append({"role":"mirror", "sources":refs})
            obj["shared_parts"].remove(scope)
            items.remove(item)


def _retire_scope(obj, inventory_object, scope, item, *, block_id=None):
    """Keep the evidence and its disposition, without an orphaned or duplicate cost scope."""
    inventory_object["items"].remove(item)
    obj["shared_parts"].remove(scope)
    for row in inventory_object.get("source_review_findings", ()):
        if row.get("candidate_owner_ids") == [item["id"]]:
            row["candidate_owner_ids"] = [block_id] if block_id else []
            row["disposition"] = "matched_existing" if block_id else "context_only"
    if not block_id:
        obj.setdefault("context_only", []).append(dict(role=item["role"], sources=item["source_refs"]))


def _merge_plinth_kit(obj, inventory_object, plan):
    """A single inferred plinth kit may repeat a measured run on the same floor cabinet."""
    block, = obj["blocks"]
    if len(plan.get("blocks", ())) != 1:
        return
    owner, = plan["blocks"]
    if (not owner.get("floor_casework") or owner.get("wall_mount")
            or owner.get("id") != block.get("block_id")):
        return
    runs = [p for p in block["parts"] if p["role"] == "plinth_visible_run"]
    scopes = [s for s in obj.get("shared_parts", ()) if s["role"] == "plinth"]
    if len(runs) != 1 or len(scopes) != 1 or not all(
            runs[0]["dimensions"].get(k, {}).get("mm") for k in ("length", "width", "thickness")):
        return
    scope, = scopes
    item = next((i for i in inventory_object.get("items", ()) if i["id"] == scope["id"]), None)
    if (not item or item["role"] != "plinth" or item.get("quantity") != 1 or item.get("children")
            or (not owner.get("wardrobe") and not item.get("attached_block_ids"))
            or set(item.get("attached_block_ids", ())) - {owner["id"]} or len(scope["parts"]) != 1):
        return
    kit, = scope["parts"]
    if (kit["role"] != "plinth_kit" or kit.get("quantity") != 1 or kit.get("material_note")
            or kit["dimensions"]["length"].get("mm") or kit["dimensions"]["thickness"].get("mm")
            or kit["dimensions"]["width"]["basis"] != "construction_assumption"):
        return
    linked = {a["view_id"] for a in owner["appearances"]}
    if owner.get("interior_layout"):
        linked.add(owner["interior_layout"]["view_id"])
    refs = item.get("source_refs", ())
    if not refs or any(r.get("view_id") not in linked or r.get("source_text") or r.get("candidate_id")
                       or r.get("callout_bbox_normalized") or r.get("quantity_basis") != "visible_count"
                       or r.get("quantity") != 1 for r in refs):
        return
    runs[0]["plinth_observations"] = refs
    _retire_scope(obj, inventory_object, scope, item, block_id=owner["id"])


_SHOWER = re.compile(r"\b(?:shower (?:glass|screen|enclosure|partition|door)|душев\w* (?:перегород\w*|кабин\w*)|מקלחון)\b", re.I)


def _exclude_shower_context(obj, inventory_object, requirements):
    """Only an unmeasured, unrelated shower screen, independently identified twice, is context."""
    if any(re.search(r"glass|glaz|стек[ло]|стёкл|зеркал|mirror|זכוכית|מראה", r["quote"], re.I)
           for r in requirements):
        return
    for scope in list(obj["shared_parts"]):
        if scope["role"] != "glazed_zone" or len(scope["parts"]) != 1:
            continue
        panel, = scope["parts"]
        review = panel.get("construction_review", {})
        if (panel["role"] != "glass_panel" or review.get("form") != "panel" or panel.get("material_note")
                or not _SHOWER.search(review.get("evidence", ""))
                or any(panel["dimensions"].get(axis, {}).get("mm") for axis in ("length", "width"))):
            continue
        item = next((i for i in inventory_object.get("items", ()) if i["id"] == scope["id"]), None)
        if (not item or item["role"] != "glazed_zone" or item.get("attached_block_ids")
                or item.get("children") or item.get("quantity") != 1 or panel.get("quantity") != 1):
            continue
        refs = item.get("source_refs", ())
        if refs and all(r.get("view_id") in review.get("view_ids", ()) and not r.get("source_text")
                        and not r.get("candidate_id") and not r.get("callout_bbox_normalized")
                        and r.get("quantity_basis") == "visible_count" and r.get("quantity") == 1
                        and _SHOWER.search(r.get("evidence") or "")
                        for r in refs):
            _retire_scope(obj, inventory_object, scope, item)


def add_casework_fittings(parts, analyze, inventory):
    from use_cases.estimation_cb_geometry_parts import part

    for oid, obj in parts["objects"].items():
        requirements = analyze.get("understanding", {}).get(oid, {}).get("source_requirements", ())
        blocks = obj["blocks"]
        if len(blocks) == 1 and "envelope" in blocks[0]:
            analyzed = analyze["objects"][oid]
            _merge_plinth_kit(obj, inventory.get("objects", {}).get(oid, {}), analyzed.get("planner", {}))
            closed = {view["view_id"] for b in analyzed.get("planner", {}).get("blocks", ())
                      if b.get("wardrobe") and b.get("interior_drawers") for view in b["appearances"]}
            rails = rail_count(analyzed["front"].get("components", ()), requirements, closed_views=closed)
            if rails and not any(p["role"] == "wardrobe_rail" for p in blocks[0]["parts"]):
                qty, refs, counted = rails
                blocks[0]["parts"].append({**part("wardrobe_rail", qty, material="Wardrobe rail"),
                                           "unit": "piece", "count_refs": refs,
                                           "quantity_basis": "source_count" if counted else "construction_assumption"})
        if blocks:
            continue
        dims = niche_dimensions(requirements)
        if not dims:
            continue
        _exclude_context_mirror(obj, inventory, oid, requirements)
        _exclude_shower_context(obj, inventory.get("objects", {}).get(oid, {}), requirements)
        shelves = [scope for scope in obj["shared_parts"] if scope["role"] == "fixed_open_shelf"]
        if len(shelves) > 1 or any(p["role"] not in {"fixed_open_shelf"} for scope in obj["shared_parts"]
                                   for p in scope["parts"]):
            continue
        width, height, depth, refs, count = dims
        if shelves:
            scope, = shelves
            if len(scope["parts"]) > 1:
                continue
            previous = next(iter(scope["parts"]), {})
            if (previous.get("quantity") or 0) > 1:
                count = previous["quantity"]
        else:
            ident = next(r.get("id") or refs[0] for r in requirements if r.get("source_ref") == refs[0])
            scope = dict(id=ident, role="fixed_panel", parts=[], review=[])
            obj["shared_parts"].append(scope)
            inventory["objects"][oid]["items"].append(dict(id=ident, role="fixed_panel", kind="element",
                quantity=1, children=[], source_refs=[{"source_ref": refs[0]}]))
        rows, notes = niche_parts(width, height, depth, refs, count)
        scope["parts"] = rows
        scope["review"].extend(notes)


def niche_shelf_count(height, count):
    return count or max(2, round((height-200) / (200+17)))


def niche_parts(width, height, depth, refs, count):
    """Shared preliminary shelf, support, leaf and hinge recipe."""
    from use_cases.estimation_cb_geometry_parts import dimension, part, stock
    from use_cases.estimation_structural_bom import _hinges_per_facade

    notes = []
    def measured(value):
        return dimension(value, "source_note_dimension", refs)
    def assumed(value, reason):
        return {**dimension(value, "construction_assumption", refs), "reason": reason}
    thickness = stock(17)
    # The remaining dimension follows only after both opening axes have independent witnesses.
    support = assumed(depth, "Assume two full-depth hinge and shelf supports inside the opening.")
    qty = niche_shelf_count(height, count)
    rows = [
        {**part("cabinet_shelf", qty, material="internal shelf panel", thickness=thickness,
                length=assumed(width-34, "Allow two 17 mm supports."), width=measured(depth)),
         "shelf_mounting": "casework", "count_refs": refs,
         "quantity_basis": "source_count" if count else "construction_assumption"},
        part("fixed_panel", 2, material="side support panel", length=measured(height), width=support, thickness=thickness),
        {**part("door_front", material="visible facade stock", length=measured(width),
                width=measured(height), thickness=thickness), "instance_ref": refs[0]},
        {**part("hinge", _hinges_per_facade(height), material="hinge hardware"),
         "unit": "piece", "instance_ref": refs[0]}]
    notes.append("Assumed two side supports, overlay door and standard hinges. Verify clearances.")
    if not count:
        notes.append("Shelf count estimated using approximately 200 mm clear spacing.")
    return rows, notes
