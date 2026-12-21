"""Source-bound component geometry, one physical component with several surfaces.

An additive Estimation stage, never a Detection regrouping or a free-form BOM.
Source observations, native footprints, dimensions and material requirements
remain distinct. Existing independently measured recipes keep priority.
"""
from base64 import b64decode
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from use_cases.cycle_facts.units import LENGTH_FACTORS
from io import BytesIO
import json
from math import ceil, floor, isfinite
import re

from anthropic import APIError
from PIL import Image

from use_cases.estimation_requirements import source_ledger, MAX_QUOTE
from use_cases.manufacturing_lexicon import normalize_hebrew
from use_cases.estimation_node_contract import node_reference
from use_cases.estimation_object_inventory import source_appearances, source_appearance_boxes

VERSION = "source_component_binding_v5"
MAX_CORRECTIVE_CALLS = 1
MAX_COMPONENTS = 64
MAX_SURFACES = 16
MAX_SHELF_SURFACES = 1
MAX_NOTES = 6
MAX_OBSERVATIONS = 8
ROLES = ("worktop", "fixed_open_shelf", "led_strip_run")
SOURCE_ROLES = {"worktop", "fixed_open_shelf", "lighting"}
SHELF_MOUNTING_TYPES = ("wall", "casework", "unknown")
EDGE_PROJECTIONS = {"Front elevation", "Rear view", "Side view", "Section"}

def candidates(inventory, views):
    result = {}
    for oid, obj in inventory["objects"].items():
        for finding in obj["source_review_findings"]:
            source = finding["source"]
            if finding["role"] not in SOURCE_ROLES or not source.get("view_id") or not source.get("bbox_normalized"):
                continue
            if source["view_id"] not in views:
                raise ValueError("Source component has a foreign view")
            key = sha256(json.dumps([oid, finding["role"], source["view_id"], source["bbox_normalized"]]).encode()).hexdigest()[:20]
            result[key] = {"id":key, "object_id":oid, "role":finding["role"], "source":source}
        for shelf in _leader_shelf_components(oid, obj, views):
            source = shelf["surfaces"][0]["observations"][0]["source"]
            key = shelf["id"]
            result[key] = {"id": key, "object_id": oid, "role": "fixed_open_shelf", "source": source}
        # Native plan footprints are candidates, not yet material/part facts.
        # Explicit worktop/shelf source requirements must support their use.
        for vid, view in views.items():
            if view["object_id"] != oid:
                continue
            from use_cases.estimation_v9_inventory import page_box
            projection=next((v["type"] for sheet in inventory["sheets"] for v in sheet["views"] if v["id"]==vid),None)
            if projection!="Top view":
                continue
            for contour in view.get("candidates", ()):
                key="native:"+vid+":"+contour["id"]
                result[key]={"id":key,"object_id":oid,"role":"native_footprint_candidate",
                    "source":{"view_id":vid,"page":view["page"],"candidate_id":contour["id"],
                              "bbox_normalized":page_box(contour["bbox"],view,size=(view["width"],view["height"]))}}
        if not any(row["object_id"] == oid for row in result.values()):
            continue  # A whole view alone is not a discovered component.
        # All owned linked views are evidence context, never extra quantities.
        # A Top-only discovery must not hide the shelf/worktop elevation.
        for vid, view in views.items():
            if view["object_id"] != oid or "page" not in view or "bbox_normalized" not in view:
                continue
            key = "linked-view:" + vid
            result[key] = {"id": key, "object_id": oid, "role": "linked_view_context",
                           "source": {"view_id": vid, "page": view["page"],
                                      "bbox_normalized": view["bbox_normalized"]}}
    return result


def _leader_shelf_components(oid, obj, views):
    """One physical contour per distinct printed open-shelf target."""
    from use_cases.estimation_v9_inventory import page_box

    shelves = {}
    for row in obj.get("observations", ()):
        if row["kind"] != "printed_callout" or row["role"] != "fixed_open_shelf":
            continue
        source = row["source"]
        vid = source["view_id"]
        view = views.get(vid)
        tips = source.get("tips") or ()
        if not view or not source.get("source_text") or not tips or any(
                len(tip.get("contours") or ()) != 1 for tip in tips):
            continue
        ids = {cid for tip in tips for cid in tip["contours"]}
        if len(ids) != 1:
            continue
        cid, = ids
        contour = next((item for item in view["candidates"] if item["id"] == cid), None)
        if not contour:
            continue
        left, top, right, bottom = contour["bbox"]
        if right - left <= 2 * (bottom - top):
            continue  # An annotation landing on the side of a cabinet proves no shelf surface.
        ident = f"fixed-shelf:{vid}:{cid}"
        physical = {"view_id": vid, "bbox_px": list(contour["bbox"]), "candidate_ids": [cid],
                    "bbox_crop_1000": _normalized_source_box({"bbox_px": list(contour["bbox"])}, view)}
        geometry = {**source, "candidate_id": cid, "projection": view.get("projection"),
                    "bbox_normalized": page_box(contour["bbox"], view, size=(view["width"], view["height"])),
                    "physical_source": physical}
        shelves[ident] = {"id": ident, "object_id": oid, "role": "fixed_open_shelf", "shelf_mounting": "unknown",
                          "surfaces": [{"id": ident, "dimensions": {},
                                        "observations": [{"id": ident, "role": "physical_feature_region", "source": geometry}],
                                        "supporting_observations": [{"id": ident, "role": "fixed_open_shelf", "source": source}]}]}
    return list(shelves.values())


def _with_leader_shelves(accepted, inventory, views):
    """Prefer the leader's target when another reader attached its label to a different face."""
    from use_cases.estimation_v9_inventory import _overlap

    for oid, obj in inventory["objects"].items():
        shelves = _leader_shelf_components(oid, obj, views)
        for shelf in shelves:
            proof = shelf["surfaces"][0]["supporting_observations"][0]["source"]
            literal = normalize_hebrew(proof["source_text"]).casefold()
            candidates = []
            for row in accepted:
                if (row["object_id"], row["role"]) != (oid, "fixed_open_shelf"):
                    continue
                surface, = row["surfaces"]
                for observation in surface.get("supporting_observations", ()):
                    source = observation["source"]
                    box = source.get("bbox_normalized")
                    if source["view_id"] != proof["view_id"] or normalize_hebrew(
                            source.get("source_text") or "").casefold() != literal:
                        continue
                    same_label = source.get("annotation_id") == proof["annotation_id"]
                    if not same_label and box:
                        peers = [other for other in shelves if _overlap(
                            box, other["surfaces"][0]["observations"][0]["source"]["bbox_normalized"]) > 0]
                        same_label = peers == [shelf]
                    if same_label:
                        candidates.append(row)
                        break
            matching = [row for row in accepted if _same_physical_component(row, shelf)]
            if len(matching) == 1:
                matched, = matching
                shelf["shelf_mounting"] = matched.get("shelf_mounting", "unknown")
                shelf["surfaces"][0]["dimensions"] = deepcopy(matched["surfaces"][0]["dimensions"])
                accepted[:] = [row for row in accepted if row not in matching and row not in candidates]
                accepted.append(shelf)
            elif not matching:
                accepted[:] = [row for row in accepted if row not in candidates]
                accepted.append(shelf)


def schema():
    box={"type":"array","items":{"type":"number","minimum":0},"minItems":4,"maxItems":4}
    note={"axis":{"type":"string","enum":["length","width","thickness"]},
          "source_ref":{"type":"string"},"quote":{"type":"string","maxLength":MAX_QUOTE},
          "bbox_px":{"anyOf":[box,{"type":"null"}]},
          "number":{"type":"number","exclusiveMinimum":0},"unit":{"type":"string","enum":["mm","cm","m"]}}
    physical={"view_id":{"type":"string"},"bbox_px":box,
              "candidate_ids":{"type":"array","maxItems":MAX_OBSERVATIONS,"items":{"type":"string"}}}
    plan_fields = {
        "view_id": {"type": "string"},
        "polygon_px": {"type": "array", "minItems": 3, "maxItems": 32,
                       "items": {"type": "array", "minItems": 2, "maxItems": 2,
                                 "items": {"type": "number", "minimum": 0}}},
    }
    plan = {"type": "object", "properties": plan_fields, "required": list(plan_fields), "additionalProperties": False}
    surface={"observation_ids":{"type":"array","minItems":1,"maxItems":MAX_OBSERVATIONS,"items":{"type":"string"}},
             "physical_source":{"type":"object","properties":physical,"required":list(physical),"additionalProperties":False},
             "plan_source": {"anyOf": [plan, {"type": "null"}]},
             "dimension_notes":{"type":"array","maxItems":MAX_NOTES,"items":{"type":"object","properties":note,"required":list(note),"additionalProperties":False}}}
    def component(roles, limit):
        fields = {"object_id": {"type": "string"}, "role": {"type": "string", "enum": roles},
                  "surfaces": {"type": "array", "minItems": 1, "maxItems": limit,
                               "items": {"type": "object", "properties": surface,
                                         "required": list(surface), "additionalProperties": False}}}
        if "fixed_open_shelf" in roles:
            fields["shelf_mounting"] = {"type": "string", "enum": list(SHELF_MOUNTING_TYPES)}
        return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    return {"type":"object","properties":{"components":{"type":"array",
           "items":{"anyOf": [component(["worktop"], MAX_SURFACES),
                                component(["fixed_open_shelf", "led_strip_run"], MAX_SHELF_SURFACES)]}}},
           "required":["components"],"additionalProperties":False}


def _normalized_source_box(source, frame):
    """Convert one declared image frame to the owning view's saved 0–1000 frame."""
    pixels = "bbox_px" in source
    if pixels and ("bbox_crop_1000" in source or not frame):
        return None
    box = source.get("bbox_px" if pixels else "bbox_crop_1000")
    limits = (frame["width"], frame["height"]) if pixels else (1000, 1000)
    if (not isinstance(box, list) or len(box) != 4 or
            any(type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= limits[i % 2]
                for i, value in enumerate(box)) or box[0] >= box[2] or box[1] >= box[3]):
        return None
    if not pixels:
        return box  # Historical model replies use a distinctly named normalized field.
    origin_x, origin_y, right, bottom = frame.get("crop_px", (0, 0, *limits))
    offset, extent = (origin_x, origin_y), (right - origin_x, bottom - origin_y)
    target = frame.get("view_size_px", limits)
    return [1000 * (offset[i % 2] + value * extent[i % 2] / limits[i % 2]) / target[i % 2]
            for i, value in enumerate(box)]


def _traced_plan_outline(source, owner, views):
    if not isinstance(source, dict) or not isinstance(vid := source.get("view_id"), str):
        return None
    view = views.get(vid, {})
    points = source.get("polygon_px")
    if view.get("object_id") != owner or view.get("projection") != "Top view" or not isinstance(points, list):
        return None
    if not 3 <= len(points) <= 32 or any(
        not isinstance(p, list) or len(p) != 2 or any(
            type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= limit
            for value, limit in zip(p, (view["width"], view["height"]))) for p in points
    ):
        return None
    from shapely.geometry import Polygon

    polygon = Polygon(points)
    if not polygon.is_valid or polygon.area < 4:
        return None
    return {"view_id": vid, "polygon_px": points, "geometry_basis": "model_traced_source_contour"}


def _native_edge(physical, views):
    """Bind a flat panel edge to native contours in the same orthographic view."""
    if not physical:
        return None
    view = views.get(physical.get("view_id"), {})
    ids = physical.get("candidate_ids") or ()
    if (view.get("projection") not in EDGE_PROJECTIONS or not isinstance(ids, (list, tuple)) or not ids
            or len(ids) > MAX_OBSERVATIONS or not all(isinstance(key, str) for key in ids)):
        return None
    candidates = {c["id"]: c["bbox"] for c in view.get("candidates", ())}
    if len(ids) != len(set(ids)) or any(key not in candidates for key in ids):
        return None
    boxes = [candidates[key] for key in ids]
    l, t = min(b[0] for b in boxes), min(b[1] for b in boxes)
    r, b = max(b[2] for b in boxes), max(b[3] for b in boxes)
    if not 0 < b - t <= (r - l) / 4 or any(top - t > 2 or b - bottom > 2 for _, top, _, bottom in boxes):
        return None
    x0, y0, x1, y1 = physical["bbox_crop_1000"]
    cx, cy = (l + r) * 500 / view["width"], (t + b) * 500 / view["height"]
    if not (x0 <= cx <= x1 and y0 <= cy <= y1):
        return None
    ordered = sorted(boxes)
    if any(right + 3 < left for (_, _, right, _), (left, _, _, _) in zip(ordered, ordered[1:])):
        return None
    return {"view_id": physical["view_id"], "candidate_ids": list(ids), "height_px": b - t,
            "edge_y": [t * 1000 / view["height"], b * 1000 / view["height"]]}


def _edge_at_dimension_ticks(physical, view, frame):
    top, bottom = frame["vertical_span_px"]
    left, _, right, _ = physical["bbox_crop_1000"]
    left, right = left * view["width"] / 1000, right * view["width"] / 1000
    covered = []
    for candidate in view.get("candidates", ()):
        x0, y0, x1, y1 = candidate["bbox"]
        if left <= (x0 + x1) / 2 <= right and abs(y0 - top) <= 2 and abs(y1 - bottom) <= 2:
            covered.append(candidate)
    if not covered:
        return None
    x0 = min(c["bbox"][0] for c in covered)
    x1 = max(c["bbox"][2] for c in covered)
    if min(right, x1) - max(left, x0) < .7 * (right - left):
        return None
    return _native_edge({**physical, "candidate_ids": [c["id"] for c in covered]},
                        {physical["view_id"]: view})


def _edges_beside_caption(physical, view, caption, detail_frames):
    # A caption can be read in the full view or in a detail. Both have
    # already been converted to the same coordinates at this point.
    center_x = (caption[0] + caption[2]) * view["width"] / 2000
    center_y = (caption[1] + caption[3]) * view["height"] / 2000
    found = {}
    for frame in detail_frames.values():
        if frame["view_id"] != physical["view_id"] or "vertical_span_px" not in frame:
            continue
        left, _, right, _ = frame["crop_px"]
        top, bottom = frame["vertical_span_px"]
        if left <= center_x <= right and top - 2 <= center_y <= bottom + 2:
            edge = _edge_at_dimension_ticks(physical, view, frame)
            if edge:
                found[tuple(edge["candidate_ids"])] = edge
    return list(found.values()) if len(found) == 1 else []


def _edge_thickness_proof(edge, view, anchors, value_mm):
    from use_cases.estimation_geometry_scale import corroborated_scale

    vid = edge["view_id"]
    scale = corroborated_scale(view, {vid: anchors})
    if not scale:
        return None
    estimated = edge["height_px"] * scale[0]
    if abs(estimated - value_mm) > max(2 * scale[0], .08 * value_mm):
        return None
    return {"view_id": vid, "candidate_ids": edge["candidate_ids"], "scale_ref": scale[1]["source_id"],
            "edge_thickness_mm": round(estimated, 3)}


def _note_dimensions(notes, oid, ids, observed, ledger, anchors, *, native_edge=None, views=None, detail_frames=None,
                     physical=None, unavailable_edges=frozenset()):
    if not isinstance(notes,list) or len(notes)>MAX_NOTES:
        raise ValueError("Source dimension note limit exceeded")
    sizes,rejected={},[]
    candidates=defaultdict(list)
    for note in notes:
        if not isinstance(note,dict):
            rejected.append({"reason":"invalid_dimension_note","supplied":note});continue
        axis,ref,quote,value,unit=(note.get(k) for k in ("axis","source_ref","quote","number","unit"))
        valid=(axis in {"length","width","thickness","height","depth"} and isinstance(ref,str)
               and isinstance(quote,str) and 0<len(quote)<=MAX_QUOTE
               and type(value) in (int,float) and isfinite(value) and value>0
               and unit in {"mm","cm","m"})
        frame_id=ref.removeprefix("image:") if valid and ref.startswith("image:") else None
        detail=(detail_frames or {}).get(frame_id)
        vid=detail["view_id"] if detail else frame_id
        source_views={row["source"]["view_id"] for row in observed.values() if row["object_id"]==oid}
        box=_normalized_source_box(note, detail or (views or {}).get(vid)) if vid in source_views else None
        image=bool(valid and box)
        existing=(valid and ref in ledger[oid] and quote in ledger[oid][ref])
        from use_cases.cycle_facts.references import resolve_measurement_reference
        from use_cases.cycle_facts.units import same_measurement_text
        anchor = resolve_measurement_reference(ref, quote, value*LENGTH_FACTORS[unit], oid, anchors) if valid else None
        if anchor and (anchor.get("property") or "unknown") not in {"unknown", axis, "depth" if axis == "width" else axis}:
            rejected.append({"reason":"dimension_property_does_not_measure_axis","supplied":deepcopy(note)});continue
        bound_anchor=(anchor and anchor["object_id"]==oid and anchor["view_id"] in source_views
                      and same_measurement_text(quote,anchor["label"]) and value*LENGTH_FACTORS[unit]==anchor["value_mm"])
        if bound_anchor and axis=="width" and physical and (anchor.get("property") or "unknown") == "unknown":
            # A real number in another projection is not yet this surface's depth.
            own_view=(views or {}).get(physical.get("view_id"),{})
            region=_normalized_source_box(physical,own_view) if own_view else None
            plan_axis = ("x" if region and region[2]-region[0]<region[3]-region[1] else "y")
            span = region[0::2] if region and plan_axis=="x" else region[1::2] if region else []
            proven = (anchor.get("view_id")==physical.get("view_id") and own_view.get("projection")=="Top view"
                      and anchor.get("axis")==plan_axis and len(anchor.get("bounds",()))==2
                      and all(abs(a-b)<=max(5,.03*(span[1]-span[0])) for a,b in zip(anchor["bounds"],span)))
            if not proven:
                rejected.append({"reason":"surface_depth_owner_or_physical_axis_unproven","supplied":deepcopy(note)});continue
        if not (image or existing or bound_anchor):
            rejected.append({"reason":"unbound_component_dimension_note","supplied":deepcopy(note)});continue
        from use_cases.cycle_facts.units import dimension_digits
        text = re.sub(r"(?<=\d)(?=[א-תa-zа-я])", " ", dimension_digits(quote).casefold())
        units={"mm":r"(?<!\w)(?:mm|мм|ממ)(?!\w)","cm":r"(?<!\w)(?:cm|см|סמ)(?!\w)",
               "m":r"(?<!\w)(?:m|м|מ|metres?|meters?|מטר|מטרים)(?!\w)"}
        numbers=[float(n.replace(',','.')) for n in re.findall(r"\d+(?:[.,]\d+)?",text)]
        unit_anchors=[a for a in anchors.values() if a.get("object_id")==oid and a.get("view_id")==vid
                      and a.get("unit_basis") in {"mm","cm","m"} and a.get("binding") != "unbound" and a.get("value_mm",0)>0]
        calibrated_unit=(image and len({a["source_id"] for a in unit_anchors})>=2
                         and {a["unit_basis"] for a in unit_anchors}=={unit})
        factors=LENGTH_FACTORS
        printed_units=[u for u,pattern in units.items() if re.search(pattern,text)]
        # The model may provide either the printed pair (46, cm) or its exact
        # normalization (460, mm). Both must prove the SAME physical length
        # from the quote. A bare number still requires same-view unit evidence.
        source_pairs=[]
        for source_unit,pattern in units.items():
            source_pairs.extend((float(m.group(1).replace(',', '.')),source_unit)
                for m in re.finditer(r"(?<![\d.])(\d+(?:[.,]\d+)?)\s*"+pattern,text))
        bare_number=bool(re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*",quote))
        if not source_pairs and not printed_units and image and bare_number and len({a["source_id"] for a in unit_anchors})>=2 and len({a["unit_basis"] for a in unit_anchors})==1:
            source_pairs=[(n,unit_anchors[0]["unit_basis"]) for n in numbers]
        physical_mm=value*factors[unit]
        proofs=[(n,u) for n,u in source_pairs if abs(n*factors[u]-physical_mm)<.01]
        if existing and len(source_pairs) > 1 and proofs:
            from use_cases.cycle_facts.registry import text_measurements
            # A number present elsewhere in a composite note cannot be moved
            # to another axis simply because its source ID is valid.
            props = {row["property"] for row in text_measurements(quote) if row.get("value_mm") == physical_mm}
            if axis == "length" and "width" in props:
                props.add("length")
            if axis == "width" and "depth" in props:
                props.add("width")
            if props and axis not in props:
                rejected.append({"reason":"dimension_property_does_not_measure_axis","supplied":deepcopy(note)})
                continue
        if not bound_anchor and not proofs:
            rejected.append({"reason":"printed_number_or_explicit_unit_missing","supplied":deepcopy(note)});continue
        explicit_unit=bool(printed_units)
        calibrated_unit=bool(image and not printed_units and proofs)
        normalized_quote=(proofs[0] if proofs and proofs[0]!=(value,unit) else None)
        edge_proof = None
        if image and axis == "thickness" and not re.search(r"עובי|thick|толщ", quote, re.I):
            plain_measurement = bare_number or any(
                re.fullmatch(r"\d+(?:[.,]\d+)?\s*" + pattern, text) for pattern in units.values())
            if plain_measurement and physical and physical["view_id"] == vid:
                edges = [native_edge] if native_edge else []
                edges.extend(_edges_beside_caption(physical, views[vid], box, detail_frames or {}))
                for edge in edges:
                    if _edge_ids(edge) & unavailable_edges:
                        continue
                    top, bottom = edge["edge_y"]
                    gap = max(top - box[3], box[1] - bottom, 0)
                    if gap <= max(bottom - top, box[3] - box[1]):
                        edge_proof = _edge_thickness_proof(edge, views[vid], unit_anchors, physical_mm)
                    if edge_proof:
                        break
            if not edge_proof:
                rejected.append({"reason": "thickness_label_missing_or_edge_unverified", "supplied": deepcopy(note)})
                continue
        if bound_anchor and axis == "thickness":
            if native_edge and native_edge["view_id"] == anchor["view_id"] and anchor.get("axis") == "y":
                span = anchor["bounds"]
                edge_span = native_edge["edge_y"]
                tolerance = 2000 / views[native_edge["view_id"]]["height"]
                if all(abs(a - b) <= tolerance for a, b in zip(span, edge_span)):
                    edge_proof = _edge_thickness_proof(native_edge, views[native_edge["view_id"]],
                        [a for a in anchors.values() if a["view_id"] == native_edge["view_id"]], physical_mm)
            if not edge_proof:
                rejected.append({"reason": "thickness_anchor_does_not_measure_the_owned_edge", "supplied": deepcopy(note)})
                continue
        mm=value*LENGTH_FACTORS[unit]
        if image:
            ref="image-literal:"+vid+":"+sha256(json.dumps([box,quote],ensure_ascii=False).encode()).hexdigest()[:20]
        reading={"mm":mm,"basis":"source_note_dimension","refs":[ref],"source_quote":quote,
                     **({"literal_source":{"view_id":vid,"bbox_crop_1000":box,"recognition":"model_image_transcription",
                        **({"frame_id":frame_id,"bbox_px":note["bbox_px"]} if "bbox_px" in note else {})}} if image else {}),
                     **({"unit_basis":"source_view_dimension_consensus","unit_source_refs":[a["source_id"] for a in unit_anchors]}
                        if calibrated_unit and not explicit_unit else {}),
                     **({"normalized_dimension_anchor":deepcopy(anchor)} if bound_anchor else {}),
                     **({"native_edge_thickness_proof": edge_proof} if edge_proof else {}),
                     **({"printed_measurement":{"number":normalized_quote[0],"unit":normalized_quote[1]},
                         "normalization":"exact_source_unit_conversion"} if normalized_quote else {})}
        candidates[axis].append(reading)
    for axis, readings in candidates.items():
        values = sorted(row["mm"] for row in readings)
        if values[-1] - values[0] > .01:
            rejected.append({"reason": "conflicting_dimensions_for_physical_surface", "axis": axis,
                             "candidates": readings})
            continue
        sizes[axis] = {**readings[0], "refs": list(dict.fromkeys(ref for row in readings for ref in row["refs"]))}
    return sizes,rejected


def _owned_worktop_length(sizes, physical, views, anchors, oid):
    """A nearby labeled span at the worktop can disambiguate a cabinet dimension below it."""
    current = sizes.get("length", {})
    witness = current.get("normalized_dimension_anchor", {})
    frame = views.get(physical["view_id"])
    if (not current.get("mm") or witness.get("binding") != "unbound" or not witness.get("normalized_bbox")
            or not frame or frame.get("projection") != "Front elevation"):
        return None
    x0, y0, x1, y1 = [value / 1000 for value in physical["bbox_crop_1000"]]
    span, rise = x1 - x0, y1 - y0

    def location(row):
        box = row.get("normalized_bbox")
        if (not box or row.get("object_id") != oid or row.get("view_id") != physical["view_id"]
                or row.get("property") != "unknown" or row.get("binding") != "unbound"):
            return None
        x = (box["top_left_x"] + box["bottom_right_x"]) / 2
        y = (box["top_left_y"] + box["bottom_right_y"]) / 2
        if not x0 + .23 * span <= x <= x1 - .23 * span:
            return None
        return max(y0 - y, y - y1, 0)

    current_gap = location(witness)
    if current_gap is None or current_gap <= 2 * rise:
        return None
    choices = [(gap, row) for row in anchors.values() if (gap := location(row)) is not None
               and gap <= 2 * rise and .75 * current["mm"] <= row["value_mm"] <= 1.25 * current["mm"]]
    if not choices:
        return None
    minimum = min(gap for gap, _ in choices)
    local = [row for gap, row in choices if gap - minimum <= .25 * rise]
    if len({row["value_mm"] for row in local}) != 1:
        return None
    row = min(local, key=lambda row: row["source_id"])
    return {"mm": row["value_mm"], "basis": "source_note_dimension",
            "refs": list(dict.fromkeys(ref for r in local for ref in r["source_refs"])),
            "source_quote": row["label"], "normalized_dimension_anchor": deepcopy(row),
            "position_corroboration": "dimension adjacent to its own worktop elevation",
            "superseded_contextual_reading": current}


def _edge_ids(edge):
    return {f"edge:{edge['view_id']}:{key}" for key in edge["candidate_ids"]}


def _surface_regions(component):
    return [o["source"] for s in component["surfaces"] for o in s["observations"]
            if o["role"] == "physical_feature_region"]


def _overlapping_regions(first, second):
    for a in _surface_regions(first):
        for b in _surface_regions(second):
            if a["view_id"] != b["view_id"]:
                continue
            x, y = a["bbox_normalized"], b["bbox_normalized"]
            overlap = max(0, min(x[2], y[2]) - max(x[0], y[0])) * max(0, min(x[3], y[3]) - max(x[1], y[1]))
            area = min((x[2] - x[0]) * (x[3] - x[1]), (y[2] - y[0]) * (y[3] - y[1]))
            if overlap > .8 * area:
                return True
    return False


def _panel_at_elevation_level(surface, view, endpoint, edge_index):
    anchor = surface["dimensions"].get("length", {}).get("normalized_dimension_anchor", {})
    vid = view["view_id"]
    if anchor.get("view_id") != vid or anchor.get("axis") != "x" or not anchor.get("bounds"):
        return None
    left, right = (x * view["width"] / 1000 for x in anchor["bounds"])
    tolerance = max(3, .025 * (right - left))
    candidates = [row for row in view.get("candidates", ())
                  for x0, y0, x1, y1 in (row["bbox"],)
                  if left - tolerance <= x0 < x1 <= right + tolerance
                  and abs(row["bbox"][edge_index] - endpoint) <= 2
                  and 0 < y1 - y0 <= .25 * (x1 - x0)]
    if not candidates or len(candidates) > MAX_OBSERVATIONS:
        return None
    boxes = [row["bbox"] for row in candidates]
    bounds = [min(box[0] for box in boxes), min(box[1] for box in boxes),
              max(box[2] for box in boxes), max(box[3] for box in boxes)]
    if abs(bounds[0] - left) > tolerance or abs(bounds[2] - right) > tolerance:
        return None
    physical = {"view_id": vid, "bbox_px": bounds, "candidate_ids": sorted(row["id"] for row in candidates)}
    normalized = _normalized_source_box(physical, view)
    if normalized and _native_edge({**physical, "bbox_crop_1000": normalized}, {vid: view}):
        return physical
    return None


def _separate_stacked_worktop(raw, top, shelf, views, anchors):
    """Repair an overlapping crop only with two different dimensioned elevation edges."""
    shelf_surfaces = shelf["surfaces"]
    if len(shelf_surfaces) != 1 or len(top["surfaces"]) != len(raw["surfaces"]):
        return None
    components = (top, shelf)
    if any(not all(any(o["role"] == c["role"] and o["source"].get("source_text")
                       for o in s.get("supporting_observations", ())) for s in c["surfaces"])
           for c in components):
        return None
    regions = _surface_regions(shelf)
    if len(regions) != 1:
        return None
    vid = regions[0]["view_id"]
    view = views.get(vid, {})
    edge = _native_edge(regions[0].get("physical_source"), views)
    if not edge or any(region["view_id"] != vid for region in _surface_regions(top)):
        return None
    repairs = {}
    for anchor in anchors.values():
        if (anchor.get("object_id") != top["object_id"] or anchor.get("view_id") != vid
                or anchor.get("axis") != "y" or not anchor.get("bounds")):
            continue
        upper, lower = anchor["bounds"]
        tolerance = 2000 / view["height"]
        if abs(upper - edge["edge_y"][1]) <= tolerance and lower > edge["edge_y"][1] + tolerance:
            endpoint, index = lower, 1
        elif abs(lower - edge["edge_y"][0]) <= tolerance and upper < edge["edge_y"][0] - tolerance:
            endpoint, index = upper, 3
        else:
            continue
        planes = [_panel_at_elevation_level(surface, view, endpoint * view["height"] / 1000, index)
                  for surface in top["surfaces"]]
        if all(planes) and all(
                set(a["candidate_ids"]).isdisjoint(b["candidate_ids"])
                for i, a in enumerate(planes) for b in planes[i + 1:]):
            repairs[tuple(tuple(p["candidate_ids"]) for p in planes)] = (planes, anchor["source_id"])
    if len(repairs) != 1:
        return None
    planes, witness = next(iter(repairs.values()))
    return {**raw, "surfaces": [{**s, "physical_source": plane}
                               for s, plane in zip(raw["surfaces"], planes, strict=True)]}, witness


def _bind_strict(raw,observed,ledger,anchors=None,views=None,detail_frames=None):
    if not isinstance(raw,dict) or not isinstance(raw.get("components"),list):
        raise ValueError("Source component contract limit exceeded")
    result,used,rejected=[],set(),[]
    for group in raw["components"]:
        if not isinstance(group,dict):
            raise ValueError("Invalid source component")
        oid,role,surfaces=(group.get(k) for k in ("object_id","role","surfaces"))
        if role not in ROLES or not isinstance(oid,str) or oid not in ledger:
            raise ValueError("Invalid source component identity")
        limit = MAX_SURFACES if role == "worktop" else MAX_SHELF_SURFACES
        if not isinstance(surfaces,list) or not 1<=len(surfaces)<=limit:
            raise ValueError("Source component surface limit exceeded for " + role)
        bound=[]
        group_used=set()
        for surface in surfaces:
            ids=surface.get("observation_ids") if isinstance(surface,dict) else None
            if not isinstance(ids,list) or not 1<=len(ids)<=MAX_OBSERVATIONS or any(not isinstance(i,str) for i in ids) or len(ids)!=len(set(ids)):
                rejected.append({"reason":"invalid_surface_identity","supplied":deepcopy(surface)});continue
            if any(i not in observed or observed[i]["object_id"]!=oid for i in ids):
                raise ValueError("Source observation reused or assigned to a foreign object")
            physical=surface.get("physical_source")
            if physical is None and any(observed[i]["role"] == "linked_view_context" for i in ids):
                raise ValueError("A linked view is supporting context, not a physical part")
            context=[deepcopy(observed[i]) for i in ids]
            physical_observations=context
            owned_ids=ids
            if physical is not None:
                vid=physical.get("view_id") if isinstance(physical,dict) else None
                view=(views or {}).get(vid) if isinstance(vid,str) else None
                b=_normalized_source_box(physical, view) if view else None
                if not view or view.get("object_id")!=oid or b is None:
                    raise ValueError("Physical component region has a foreign or invalid source frame")
                physical={**physical,"bbox_crop_1000":b}
                frame=view["bbox_normalized"];l,t,r,bottom=frame
                region=[l+(r-l)*b[0]/1000,t+(bottom-t)*b[1]/1000,l+(r-l)*b[2]/1000,t+(bottom-t)*b[3]/1000]
                physical_id="physical:"+vid+":"+sha256(json.dumps(b).encode()).hexdigest()[:20]
                physical_observations=[{"id":physical_id,"object_id":oid,"role":"physical_feature_region",
                    "source":{"view_id":vid,"page":view["page"],"bbox_normalized":region,
                              "projection":view.get("projection"), "physical_source":deepcopy(physical)}}]
                owned_ids=[physical_id]
                if physical_id in used or physical_id in group_used:
                    raise ValueError("Physical component region reused")
            elif any(i in used or (i in group_used and observed[i]["role"]=="native_footprint_candidate") for i in ids):
                raise ValueError("Source observation reused or assigned to a foreign object")
            if any((role=="led_strip_run") != (observed[i]["role"]=="lighting") for i in ids):
                raise ValueError("Component type conflicts with physical evidence")
            native_edge = _native_edge(physical, views or {})
            unavailable_edges = used | group_used
            sizes,issues=_note_dimensions(surface.get("dimension_notes"),oid,ids,observed,ledger,anchors or {},
                                          native_edge=native_edge,views=views,detail_frames=detail_frames,
                                          physical=physical,unavailable_edges=unavailable_edges)
            if role == "worktop" and physical is not None:
                if length := _owned_worktop_length(sizes, physical, views or {}, anchors or {}, oid):
                    sizes["length"] = length
            if native_edge:
                group_used.update(_edge_ids(native_edge) - unavailable_edges)
            verified_edge = sizes.get("thickness", {}).get("native_edge_thickness_proof")
            if verified_edge:
                group_used.update(_edge_ids(verified_edge))
            bound.append({"id":"surface-"+sha256(json.dumps(sorted(owned_ids)).encode()).hexdigest()[:20],
                          "observations":physical_observations,"dimensions":sizes,
                          **({"supporting_observations":context} if physical is not None else {})})
            rejected.extend({**issue, "surface_id": bound[-1]["id"]}
                            if issue["reason"] == "conflicting_dimensions_for_physical_surface" else issue
                            for issue in issues)
            if role == "worktop":
                conflicts = {issue["axis"]: issue["candidates"] for issue in issues
                             if issue["reason"] == "conflicting_dimensions_for_physical_surface"}
                if conflicts:
                    bound[-1]["dimension_conflicts"] = conflicts
            if role != "led_strip_run":
                if outline := _traced_plan_outline(surface.get("plan_source"), oid, views or {}):
                    bound[-1]["plan_outline"] = outline
            group_used.update(owned_ids)
        used.update(group_used)
        if bound:
            native=[(s,o["source"]) for s in bound for o in s["observations"] if o["role"]=="native_footprint_candidate"]
            for i,(a,first) in enumerate(native):
                for b,second in native[i+1:]:
                    if a is b or first["view_id"]!=second["view_id"]:
                        continue
                    x,y=first["bbox_normalized"],second["bbox_normalized"]
                    if min(x[2],y[2])-max(x[0],y[0])>1e-6 and min(x[3],y[3])-max(x[1],y[1])>1e-6:
                        raise ValueError("Physical surfaces overlap in their native plan")
            ident="source-component-"+sha256(json.dumps(sorted(s["id"] for s in bound)).encode()).hexdigest()[:20]
            result.append({"id":ident,"object_id":oid,"role":role,"surfaces":bound,
                           **({"shelf_mounting": group["shelf_mounting"]}
                              if role == "fixed_open_shelf" and group.get("shelf_mounting") in SHELF_MOUNTING_TYPES else {})})
    return {"version":VERSION,"components":result,"audit":{"limit":None,"request_component_target":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
            "observations":len(observed),"represented":len(used),"unassigned_observation_ids":sorted(set(observed)-used),"rejected":rejected}}


def bind(raw,observed,ledger,anchors=None,views=None, *, parts=None, detail_frames=None):
    """A rejected extra component cannot erase independently valid siblings.

    Validate each component strictly, then reject BOTH owners of a shared physical
    observation. The result is independent of model row order and never prices
    the same source surface twice.
    """
    if not isinstance(raw,dict) or not isinstance(raw.get("components"),list):
        raise ValueError("Source component contract limit exceeded")
    valid,rejected=[],[]
    supplied = []
    groups = []
    for group in raw["components"]:
        surfaces = group.get("surfaces") if isinstance(group, dict) else None
        if (isinstance(surfaces, list) and group.get("role") == "fixed_open_shelf"
                and group.get("shelf_mounting") == "casework" and 1 < len(surfaces) <= MAX_SURFACES
                and all(isinstance(surface, dict) and isinstance(surface.get("physical_source"), dict)
                        and isinstance(surface["physical_source"].get("view_id"), str)
                        and any(c.get("source") == "raster_cell" for c in (views or {}).get(
                            surface["physical_source"]["view_id"], {}).get("candidates", ()))
                        for surface in surfaces)):
            groups.extend({**group, "surfaces": [surface]} for surface in surfaces)
        else:
            groups.append(group)
    for group in groups:
        owner = group.get("object_id") if isinstance(group, dict) else None
        try:
            result=_bind_strict({"components":[group]},observed,ledger,anchors,views,detail_frames)
            valid.extend(result["components"])
            supplied.extend([group] * len(result["components"]))
            rejected.extend({**issue, "object_id": owner} for issue in result["audit"]["rejected"])
        except ValueError as exc:
            rejected.append({"reason":str(exc),"supplied":deepcopy(group),"object_id":owner})
    for i, worktop in enumerate(valid):
        if worktop["role"] != "worktop":
            continue
        shelves = [c for c in valid if (c["object_id"], c["role"]) == (worktop["object_id"], "fixed_open_shelf")
                   and _overlapping_regions(worktop, c)]
        if len(shelves) != 1:
            continue
        repair = _separate_stacked_worktop(supplied[i], worktop, shelves[0], views or {}, anchors or {})
        if repair:
            raw_worktop, witness = repair
            try:
                result = _bind_strict({"components": [raw_worktop]}, observed, ledger, anchors, views, detail_frames)
            except ValueError:
                continue
            if result["components"]:
                valid[i] = {**result["components"][0], "separate_elevation_levels": witness}
                rejected.extend({**issue, "object_id": worktop["object_id"]} for issue in result["audit"]["rejected"])
    ids=[{o["id"] for surface in group["surfaces"] for o in surface["observations"]} for group in valid]
    conflicting={i for i,first in enumerate(ids) for j,second in enumerate(ids) if i!=j and first&second}
    # Closely overlapping primary regions cannot prove two different sheet
    # components. Stacked features should use their distinct elevation regions;
    # a shared Top view belongs in supporting context.
    for i,first in enumerate(valid):
        for j,second in enumerate(valid[i+1:],i+1):
            if first["object_id"] == second["object_id"] and _same_elevation_shelf_observation(first, second):
                conflicting.update((i,j))
            if (first["object_id"] == second["object_id"]
                    and {first["role"], second["role"]} <= {"worktop", "fixed_open_shelf"}
                    and _overlapping_regions(first, second)):
                conflicting.update((i,j))
    accepted=[]
    for i,group in enumerate(valid):
        if i in conflicting:
            rejected.append({"reason":"ambiguous_physical_component_ownership","supplied":group})
        else:accepted.append(group)
    retained_existing=[]
    for group in list(accepted):
        if group["role"] != "fixed_open_shelf":
            continue
        # Supplementary review has provisional roles. Explicit moving-shelf
        # evidence cannot become a new fixed board; leave it to typed Front.
        from use_cases.manufacturing_lexicon import lookup
        shelf_evidence = [o["source"] for surface in group["surfaces"] for o in surface.get("supporting_observations", surface["observations"])
                          if o["role"] not in {"linked_view_context", "native_footprint_candidate"}
                          and (o["source"].get("source_text") or o["source"].get("evidence"))]
        counts = {r.get("quantity") for r in shelf_evidence
                  if type(r.get("quantity")) is int and r["quantity"] > 0}
        if len(counts) > 1:
            accepted.remove(group)
            rejected.append({"reason": "conflicting_shelf_counts", "object_id": group["object_id"], "supplied": group})
            continue
        if counts and min(counts) > 1:
            # Several projections may repeat a group count. Consume the count
            # once, never once per surface, bay, or supporting observation.
            evidence_ids = {o["id"] for s in group["surfaces"] for o in s.get("supporting_observations", s["observations"])
                            if o["role"] == "fixed_open_shelf" and o["source"].get("quantity") in counts
                            and o["source"].get("quantity_basis") in {"visible_count", "explicit_count", "printed_count"}}
            if evidence_ids and not any(o["id"] in evidence_ids for peer in valid if peer is not group
                                       for s in peer["surfaces"] for o in s.get("supporting_observations", s["observations"])):
                group["quantity"] = min(counts)
                group["quantity_refs"] = sorted(evidence_ids)
        if counts and min(counts) > 1 and not group.get("quantity"):
            accepted.remove(group)
            rejected.append({"reason": "shelf_group_requires_distinct_physical_planes", "supplied": group})
            continue
        descriptions = [" ".join(str(row.get(key) or "") for key in ("source_text", "evidence"))
                        for row in shelf_evidence]
        def explicit_moving(text):
            return ("part.pullout_shelf" in {row["id"] for row in lookup(text)}
                    and not re.search(r"\b(?:not|without|fixed)\b|לא\s|без\s", text, re.I))
        moving = [explicit_moving(text) for text in descriptions]
        if moving and (all(moving) or (group.get("quantity") and any(moving))):
            accepted.remove(group)
            rejected.append({"reason":"moving_shelf_evidence_cannot_create_fixed_shelf", "supplied":group})
            continue
        matches=[]
        for scope in [*(parts or {}).get("objects", {}).get(group["object_id"], {}).get("blocks", ())]:
            for existing in scope["parts"]:
                if existing["role"] != "pull_out_shelf" or not existing.get("instance_ref"):
                    continue
                vid,_,cid=existing["instance_ref"].partition(":")
                view=(views or {}).get(vid)
                native=next((c["bbox"] for c in (view or {}).get("candidates", ()) if c["id"]==cid),None)
                if not native:
                    continue
                from use_cases.estimation_v9_inventory import page_box
                target=page_box(native,view,size=(view["width"],view["height"]))
                for surface in group["surfaces"]:
                    for observation in surface["observations"]:
                        source=observation["source"]
                        if source["view_id"] != vid:
                            continue
                        box=source["bbox_normalized"]
                        overlap=max(0,min(box[2],target[2])-max(box[0],target[0]))*max(0,min(box[3],target[3])-max(box[1],target[1]))
                        area=(target[2]-target[0])*(target[3]-target[1])
                        if area>0 and overlap/area>.8:
                            matches.append({"instance_ref":existing["instance_ref"],"owner_id":scope.get("block_id",scope.get("id"))})
        if matches:
            accepted.remove(group)
            retained_existing.append({"component_id":group["id"],"object_id":group["object_id"],
                "role":"pull_out_shelf","parts":matches,
                "sources":[o["source"] for surface in group["surfaces"]
                           for o in surface.get("supporting_observations", ()) if o["role"] != "linked_view_context"]})
    used={o["id"] for group in accepted for surface in group["surfaces"]
          for o in surface.get("supporting_observations",surface["observations"])}
    evidence_ids = {key for key, value in observed.items() if value["role"] != "linked_view_context"}
    return {"version":VERSION,"components":accepted,"audit":{"limit":None,"request_component_target":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
        "shelf_surface_limit": MAX_SHELF_SURFACES, "retained_existing_parts": retained_existing,
        "observations":len(evidence_ids),"represented":len(used & evidence_ids),
        "linked_context_views": len(observed) - len(evidence_ids),
        "unassigned_observation_ids":sorted(evidence_ids-used),
        "rejected":rejected,"status":"partial" if rejected or evidence_ids-used else "bound"}}


def _same_elevation_shelf_observation(first, second):
    """A corrective frame is not an extra shelf of the same source observation.

    Distinct shelf planes in one elevation have distinct regions. Shared whole
    view context alone never proves identity, and Top overlap alone never merges
    shelves at different heights.
    """
    if first["role"] != "fixed_open_shelf" or second["role"] != "fixed_open_shelf":
        return False
    def support(group):
        return {o["id"] for surface in group["surfaces"]
                for o in surface.get("supporting_observations", ())
                if o["role"] != "linked_view_context"}
    if not support(first) & support(second):
        return False
    elevations = {"Front elevation", "Rear view", "Side view", "Section"}
    for a in (o["source"] for surface in first["surfaces"] for o in surface["observations"]):
        for b in (o["source"] for surface in second["surfaces"] for o in surface["observations"]):
            if a["view_id"] != b["view_id"] or a.get("projection") not in elevations:
                continue
            x,y=a["bbox_normalized"],b["bbox_normalized"]
            if min(x[2],y[2]) > max(x[0],y[0]) and min(x[3],y[3]) > max(x[1],y[1]):
                return True
    return False


def _same_physical_component(first, second):
    """Small crop adjustments do not create a new material owner during repair."""
    if (first["object_id"],first["role"]) != (second["object_id"],second["role"]):return False
    if _same_elevation_shelf_observation(first, second):
        return True
    a=[o for surface in first["surfaces"] for o in surface["observations"]]
    b=[o for surface in second["surfaces"] for o in surface["observations"]]
    if {o["id"] for o in a}&{o["id"] for o in b}:return True
    for x in a:
        for y in b:
            if x["source"]["view_id"] != y["source"]["view_id"]:continue
            u,v=x["source"]["bbox_normalized"],y["source"]["bbox_normalized"]
            overlap=max(0,min(u[2],v[2])-max(u[0],v[0]))*max(0,min(u[3],v[3])-max(u[1],v[1]))
            area=min((u[2]-u[0])*(u[3]-u[1]),(v[2]-v[0])*(v[3]-v[1]))
            if area>0 and overlap/area>.8:return True
    return False


def _dimension_detail_frames(views, images, anchors, view_ids):
    """Show small captions on native vertical dimension tracks at a readable scale."""
    from tools.probe_estimation_v7_4_visual_front import image_block

    frames, content = {}, {}
    for vid in view_ids:
        view, blocks = views[vid], images.get(vid, ())
        if view["projection"] not in EDGE_PROJECTIONS or len(blocks) < 2:
            continue
        width, height = view["width"], view["height"]
        tracks = {}
        for anchor in anchors.values():
            if anchor["view_id"] == vid and anchor["axis"] == "y" and anchor.get("across") is not None:
                top, bottom = (point * height / 1000 for point in anchor["bounds"])
                if bottom > top:
                    x = anchor["across"] * width / 1000
                    track_x = next((track for track in tracks if abs(track - x) <= 2), x)
                    tracks.setdefault(track_x, []).append((top, bottom, anchor["value_mm"] / (bottom - top)))
        if not tracks:
            continue
        groups = []
        for x in sorted(tracks):
            if not groups or x - groups[-1][-1] > 56:
                groups.append([])
            groups[-1].append(x)
        with Image.open(BytesIO(b64decode(blocks[1]["source"]["data"]))) as clean:
            if clean.size != (width, height):
                continue
            nearby_gaps = []
            for x, spans in tracks.items():
                spans.sort()
                for (_, bottom, scale), (top, _, next_scale) in zip(spans, spans[1:]):
                    gap = (top - bottom) * scale
                    if 8 <= gap <= 65 and abs(scale - next_scale) <= .08 * scale:
                        nearby_gaps.append((x, bottom, top))
                # A short stock dimension can also be the first or last span
                # of a chain. Use a native panel face to locate its outer tick.
                first_top, _, top_scale = spans[0]
                _, last_bottom, bottom_scale = max(spans, key=lambda span: span[1])
                for panel in view.get("candidates", ()):
                    left, top, right, bottom = panel["bbox"]
                    height_px = bottom - top
                    if (not 0 < height_px <= (right - left) / 4 or left <= x <= right):
                        continue
                    if abs(bottom - first_top) <= 2 and 8 <= height_px * top_scale <= 65:
                        nearby_gaps.append((x, top, bottom))
                    if abs(top - last_bottom) <= 2 and 8 <= height_px * bottom_scale <= 65:
                        nearby_gaps.append((x, top, bottom))
            crops = []
            for x, top, bottom in nearby_gaps:
                if any(abs(old_top - top) <= 2 and abs(old_bottom - bottom) <= 2
                       for *_, (old_top, old_bottom) in crops):
                    continue
                related_tracks = [other_x for other_x, start, end in nearby_gaps
                                  if abs(x - other_x) <= 56 and abs(start - top) <= 2 and abs(end - bottom) <= 2]
                crops.append((min(related_tracks) - 35, top - 9, max(related_tracks) + 12,
                              bottom + 9, (top, bottom)))
                if len(crops) == 4:
                    break
            if not crops:
                groups.sort(key=lambda group: -sum(len(tracks[x]) for x in group))
                for group in groups[:2]:
                    spans = [span for x in group for span in tracks[x]]
                    crops.append((group[0] - 48, min(s[0] for s in spans) - 48,
                                  group[-1] + 48, max(s[1] for s in spans) + 48, None))
            for index, (x0, y0, x1, y1, span) in enumerate(crops, 1):
                crop = (max(0, floor(x0)), max(0, floor(y0)), min(width, ceil(x1)), min(height, ceil(y1)))
                if crop[0] >= crop[2] or crop[1] >= crop[3]:
                    continue  # A bound dimension can lie outside the rendered view.
                detail = clean.crop(crop)
                factor = min(4 if span else 2, 1100 / max(detail.size))
                if factor > 1:
                    detail = detail.resize(tuple(round(side * factor) for side in detail.size), Image.Resampling.LANCZOS)
                data = BytesIO()
                detail.save(data, format="PNG")
                frame_id = f"{vid}-dimension-{index:02d}"
                frames[frame_id] = {"view_id": vid, "width": detail.width, "height": detail.height,
                                    "crop_px": crop, "view_size_px": clean.size,
                                    **({"vertical_span_px": span} if span else {})}
                content.setdefault(vid, []).extend([{"type": "text", "text": f"{frame_id}: enlarged dimension track from {vid}, "
                                f"width {detail.width}, height {detail.height} pixels. Caption evidence only."
                                + (" Read the numeral between the two close ticks." if span else "")},
                                image_block(data.getvalue())])
    return frames, content




def component_provider_schema(raw_schema):
    """Share identical grammar nodes without dropping a single issued choice.

    Repeating the source menu in both slab branches and critical notes can exceed
    the provider's compiled grammar limit even for a one-page document. Local
    $defs retain the exact same JSON Schema contract and strict inventories.
    """
    from agents.anthropic_adapter import strip_schema_for_claude
    result = strip_schema_for_claude(raw_schema)
    branches = result["properties"]["components"]["items"]["anyOf"]
    surface = branches[0]["properties"]["surfaces"]["items"]
    if any(branch["properties"]["surfaces"]["items"] != surface for branch in branches[1:]):
        raise ValueError("Component surface contracts must agree before sharing their grammar")
    note = surface["properties"]["dimension_notes"]["items"]["properties"]
    menu = note["source_ref"]
    note["source_ref"] = {"$ref": "#/$defs/issued_source_ref"}
    result["$defs"] = {"issued_source_ref": menu, "source_surface": surface}
    for branch in branches:
        branch["properties"]["surfaces"]["items"] = {"$ref": "#/$defs/source_surface"}
    if "critical_dimensions" in result["properties"]:
        result["properties"]["critical_dimensions"]["items"]["properties"]["dimension_notes"]["items"]["properties"]["source_ref"] = {
            "$ref": "#/$defs/issued_source_ref"}
    return result


def bind_critical_dimensions(rows, nodes, observed, ledger, anchors, views, detail_frames, *, geometry=None, projection_claims=None, issued_nodes=None, row_issues=None):
    """Bind corrective body readings without relaxing source/value/owner checks.

    Source identity/value/axis stay strict. For several bodies, assigning a
    retained note to one issued node is a contextual construction estimate,
    not a newly proved physical source binding. Native geometry cross-checks it.
    """
    if not isinstance(rows, list):
        raise ValueError("Invalid critical dimension readings")
    from tools.estimation_node_geometry import projection_source, projection_identity

    # Historical input may contain separate IDs. Model responses can only
    # select from the same menu used by the request schema.
    menu = issued_nodes if issued_nodes is not None else {
        node_reference(oid, bid): (oid, bid) for oid, bid in nodes
    }
    grouped = {}
    duplicates = set()
    for row in rows:
        key = None
        if isinstance(row, dict):
            ref = row.get("node_ref")
            if isinstance(ref, str):
                key = menu.get(ref)
                if key and any(field in row and row[field] != expected
                               for field, expected in zip(("object_id", "block_id"), key)):
                    key = None
            elif issued_nodes is None and "node_ref" not in row:
                oid, bid = row.get("object_id"), row.get("block_id")
                if isinstance(oid, str) and isinstance(bid, str):
                    key = (oid, bid)
        error = None
        if key not in nodes:
            error = "Critical dimension has a foreign node"
        elif key in grouped:
            duplicates.add(key)
            error = "Duplicate critical dimension owner"
        else:
            notes = row.get("dimension_notes")
            if not isinstance(notes, list) or len(notes) > MAX_NOTES or any(
                not isinstance(note, dict) or note.get("axis") not in nodes[key]["missing_axes"] for note in notes
            ):
                error = "Critical dimension changed a known or foreign axis"
            elif not isinstance(row.get("projection_bindings", []), list):
                error = "Invalid critical projection bindings"
        if error:
            if row_issues is None:
                raise ValueError(error)
            issue = {"code": "critical_dimension_row_rejected", "reason": error}
            if key in nodes:
                issue.update(object_id=key[0], block_id=key[1])
            row_issues.append(issue)
            continue
        grouped[key] = row

    claims = {}
    for key, row in grouped.items():
        if key in duplicates:
            continue
        for projection in row.get("projection_bindings", []):
            try:
                vid, _, _, box = projection_source(projection, views, object_id=key[0])
            except ValueError:
                continue
            claims.setdefault(projection_identity(vid, box), set()).add(key)
    claimed = dict(projection_claims or {})
    for identity, owners in claims.items():
        if identity in claimed:
            owners.add(claimed[identity])
        claimed[identity] = next(iter(owners)) if len(owners) == 1 else None

    accepted = []
    for key, row in grouped.items():
        if key in duplicates:
            continue
        oid, bid = key
        notes = row["dimension_notes"]
        try:
            sizes, rejected = _note_dimensions(notes, oid, [], observed, ledger, anchors,
                                               views=views, detail_frames=detail_frames)
        except ValueError as exc:
            if row_issues is None:
                raise
            row_issues.append({"code": "critical_dimension_row_rejected", "reason": str(exc),
                               "object_id": oid, "block_id": bid})
            continue
        from use_cases.cycle_facts.registry import _PROPERTIES
        from use_cases.cycle_facts.units import normalize_measurement_text
        source_bound_axes={}
        for axis in sorted(list(sizes),key=lambda a:(a!="width",a!="height",a)):
            size=sizes[axis]
            anchor_property = size.get("normalized_dimension_anchor", {}).get("property")
            properties = {p.lastgroup for p in _PROPERTIES.finditer(normalize_measurement_text(size.get("source_quote", "")))}
            if anchor_property == axis or axis in properties:
                source_bound_axes[axis]=size["mm"]
                continue
            from tools.estimation_node_geometry import source_axis_binding
            proof=(source_axis_binding(size,axis,row.get("projection_bindings",[]),
                {**nodes[key],"source_bound_axes":source_bound_axes},views,
                geometry["objects"][oid]["printed_dimensions"], object_id=oid, block_id=bid,
                claimed=claimed) if geometry is not None else None)
            if proof:
                size["axis_binding"]=proof
                source_bound_axes[axis]=size["mm"]
            else:
                rejected.append({"reason":"critical_dimension_owner_axis_unresolved","axis":axis,"dimension":sizes.pop(axis),
                    "detail":"Source value retained; dimension endpoints do not yet prove this node's physical axis."})
        if geometry is not None:
            from tools.estimation_node_geometry import bind_node_projections
            projected, issues = bind_node_projections(row.get("projection_bindings", []), {**nodes[key],"source_bound_axes":source_bound_axes}, views,
                geometry["objects"][oid]["printed_dimensions"], object_id=oid, block_id=bid, claimed=claimed)
            rejected.extend(issues)
            for axis, size in projected.items():
                if axis not in sizes:
                    sizes[axis] = size
                elif abs(sizes[axis]["mm"]-size["mm"]) > max(5,.03*size["mm"]):
                    rejected.append({"reason":"source_note_conflicts_with_node_projection", "axis":axis})
        for axis, size in sizes.items():
            size["owner"] = {"object_id": oid, "block_id": bid, "axis": axis}
            if nodes[key]["object_casework_count"] != 1:
                size.update(basis="construction_assumption", policy="critical_geometry_v1",
                    reason="Existing normalized source dimension assigned to this node from linked-view context; physical assignment is preliminary.")
        accepted.append({"object_id": oid, "block_id": bid, "dimensions": sizes, "rejected": rejected})
        if projection_claims is not None:
            for size in sizes.values():
                binding = size.get("projection_binding") or size.get("axis_binding")
                if binding and binding.get("bbox_px"):
                    identity = projection_identity(binding["view_id"], binding["bbox_px"])
                    projection_claims[identity] = key
    return accepted


def resolve(invoke,input_rows,analyze,inventory,views,images,geometry,request,payload, *, parts=None, source_measurements=(), critical_nodes=()):
    views = {vid: {**view, "projection": analyze.get("islands", {}).get(vid)} for vid,view in views.items()}
    ledger=source_ledger(input_rows,inventory["objects"])
    required={oid:u.get("source_requirements",[]) for oid,u in analyze.get("understanding",{}).items()}
    active={oid for oid,rows in required.items() if any(r.get("polarity")=="required" and r.get("scope")!="unresolved"
            and r["kind"] in {"material","operation","dimension"} and set(r["roles"]) & {"tabletop","shared_worktop","fixed_open_shelf","led_strip_run"} for r in rows)}
    required_roles={oid:sorted({"worktop" if role in {"tabletop","shared_worktop"} else role
        for r in rows if r.get("polarity")=="required" and r.get("scope")!="unresolved"
        for role in r.get("roles",()) if role in {"tabletop","shared_worktop","fixed_open_shelf"}})
        for oid,rows in required.items() if oid in active}
    all_observations = candidates(inventory, views)
    for row in all_observations.values():
        if row["role"] in {"worktop", "fixed_open_shelf"}:
            oid = row["object_id"]
            aliases = {"tabletop", "shared_worktop"} if row["role"] == "worktop" else {"fixed_open_shelf"}
            scoped = [r for r in required.get(oid, ()) if set(r.get("roles", ())) & aliases]
            if scoped and not any(r.get("polarity") == "required" and r.get("scope") != "unresolved" for r in scoped):
                continue  # Excluded, alternative or unresolved text cannot authorize fabrication.
            active.add(oid)
            # Page-review roles are discovery candidates, not mandatory parts.
            # Only explicit scoped source requirements mandate a physical role.
    critical_nodes = {(r["object_id"], r["block_id"]): r for r in critical_nodes}
    active.update(oid for oid, _ in critical_nodes)
    # Reuse the same linked images and bounded corrective pass for critical body
    # dimensions, including cabinets with no separately discovered slab.
    for vid, view in views.items():
        if any(oid == view["object_id"] for oid, _ in critical_nodes) and view.get("bbox_normalized"):
            all_observations.setdefault("linked-view:" + vid, {
                "id": "linked-view:" + vid, "object_id": view["object_id"], "role": "linked_view_context",
                "source": {"view_id": vid, "page": view["page"], "bbox_normalized": view["bbox_normalized"]}})
    observed={i:r for i,r in all_observations.items() if r["object_id"] in active}
    if not observed:
        audit={"limit":None,"request_component_target":MAX_COMPONENTS,"observations":0,"represented":0,"unassigned_observation_ids":[]}
        if any(required_roles.values()):
            audit.update(required_roles_by_object=required_roles,status="source_observations_unavailable")
        return {"version":VERSION,"components":[],"audit":audit}
    anchors={r["source_id"]:{**r,"object_id":oid} for oid,obj in geometry["objects"].items()
             for rows in obj["printed_dimensions"].values() for r in rows}
    from use_cases.cycle_facts.registry import measurement_anchors
    normalized = measurement_anchors(source_measurements)
    for anchor in normalized.values():
        tick_matches = [anchors[ref] for ref in anchor.get("aliases", ()) if ref in anchors
                      and anchors[ref].get("notation") == "raster_ticks"
                      and all(anchors[ref].get(key) == anchor.get(key) for key in ("object_id", "view_id", "value_mm"))]
        if len(tick_matches) == 1 and not anchor.get("bounds"):
            anchor.update({key: tick_matches[0][key] for key in ("axis", "bounds", "across")})
    anchors.update(normalized)
    view_ids = sorted({row["source"]["view_id"] for row in observed.values()})
    detail_frames, detail_content = _dimension_detail_frames(views, images, {k: a for k, a in anchors.items() if a.get("binding") != "unbound" and not a.get("evidence_extension")}, view_ids)
    full_frames = {vid: {"view_id": vid, "width": views[vid]["width"], "height": views[vid]["height"]}
                   for vid in view_ids if views[vid].get("width") and views[vid].get("height")}
    elevations = {
        vid: [{"id": contour["id"], "bbox_px": contour["bbox"]}
            for contour in view.get("candidates", ())
            if 0 < contour["bbox"][3] - contour["bbox"][1] <= (contour["bbox"][2] - contour["bbox"][0]) / 4]
        for vid, view in views.items() if view["object_id"] in active and view["projection"] in EDGE_PROJECTIONS
    }
    system = """Bind supplied manufacturing observations to physical components of each locked object.
Choose references verbatim from the response schema. Each object_id identifies one commercial object.
Read all linked views. Count each physical component once. Separate surfaces of one continuous worktop
when their depth changes, keeping them under the same component. Distinguish stacked panels by
their elevation and support. A shared plan outline supplies context and cannot multiply material.
Treat page-review roles as candidates. Keep cabinet top/bottom, appliances, walls, annotations and
adjacent parts out of the worktop and shelf inventory unless the source shows a distinct supplied part.
For a counted set of identical shelves return ONE fixed_open_shelf component with ONE
representative physical surface and the observation carrying the count. Do not repeat its
members. Distinct sizes, materials or independently observed boards remain separate. Use shelf_mounting casework for a shelf carried by cabinets,
wall for independent installation, and unknown when the support is unresolved.
For non-shelf roles use unknown. A shelf against a wall is not necessarily supported by it.

Use [left, top, right, bottom] in pixels of the exact named image. physical_source must enclose the
material in its original view. candidate_ids identify edges inside that region. Use plan_source
only for the actual closed footprint in its own Top view, including curved and hidden edges where
supported. Keep overlapping outlines of vertically stacked components distinct in their elevation.

dimension_notes must use a supplied source_ref and literal quote. For an image reading choose its
issued image reference and tightly crop the text in that image's pixels. Use null bbox_px for ledger
and anchor references. The number/unit may be printed or exactly converted. For a bare image numeral
use only the unit established by at least two anchors of that same view. A normalized anchor can
supply a bare number directly. Its endpoints and physical owner still need to agree. For slabs,
length is longitudinal, width is depth, thickness is between material faces. Inspect short dimension
tracks and enlarged details even if length and width are known. Exclude gaps and stacked contours.
Leave unresolved source dimensions open. Do not supply estimates, quantities inferred from context
views, prices or unrelated changes.
"""
    from tools.estimation_horizontal_instructions import horizontal_instructions

    physical_roles = {role for roles in required_roles.values() for role in roles} | {
        row["role"] for row in observed.values() if row["role"] in {"worktop", "fixed_open_shelf"}}
    system += horizontal_instructions(worktop="worktop" in physical_roles, shelf="fixed_open_shelf" in physical_roles)
    existing_horizontal = {oid: [{"role": p["role"], "owner": scope.get("block_id", scope.get("id")),
        "dimensions": p.get("dimensions", {}), "instance_ref": p.get("instance_ref")}
        for scope in [*obj.get("blocks", ()), *obj.get("shared_parts", ())]
        for p in scope["parts"] if p["role"] in {"carcass_top", "carcass_bottom", "cabinet_shelf", "fixed_open_shelf", "pull_out_shelf", "shared_worktop"}]
        for oid,obj in (parts or {}).get("objects", {}).items() if oid in active}
    raw_attempts=[]
    critical_readings = {}
    projection_claims = {}
    def call(stage, extra_context, validator, *, scope):
        scoped_views = [vid for vid in view_ids if views[vid]["object_id"] in scope]
        scoped_observations = {key: row for key, row in observed.items() if row["object_id"] in scope}
        scoped_anchors = {key: row for key, row in anchors.items() if row["object_id"] in scope}
        scoped_nodes = {node_reference(oid, bid): (oid, bid)
                        for oid, bid in critical_nodes if oid in scope}
        context = {
            "source_text": {oid: ledger[oid] for oid in scope},
            "source_requirements": {oid: rows for oid, rows in required.items() if oid in scope},
            "observations": scoped_observations,
            "critical_geometry_nodes": [{**critical_nodes[key], "node_ref": ref} for ref, key in scoped_nodes.items()],
            "normalized_dimension_anchors": {
                "dimension:" + key: {field: val for field, val in row.items()
                                     if field not in {"source_id", "aliases", "source_aliases"}}
                for key, row in scoped_anchors.items()
            },
            "projections": {vid: analyze["islands"][vid] for vid in scoped_views},
            "image_frames": {key: frame for key, frame in {**full_frames, **detail_frames}.items()
                             if frame["view_id"] in scoped_views},
            "elevation_panel_candidates": {vid: panels for vid, panels in elevations.items()
                                           if views[vid]["object_id"] in scope},
            "existing_horizontal_parts": {oid: rows for oid, rows in existing_horizontal.items() if oid in scope},
            **extra_context,
        }
        content = [payload(context)]
        for vid in scoped_views:
            content.extend(images[vid][:4] if elevations.get(vid) else images[vid][:2])
        for vid in scoped_views:
            content.extend(detail_content.get(vid, ()))
        response_schema=schema()
        refs = {key for oid in scope for key in ledger[oid]}
        refs.update(context["normalized_dimension_anchors"])
        refs.update("image:" + key for key in context["image_frames"])
        refs.update("image:" + vid for vid in scoped_views)
        candidate_ids = sorted({c["id"] for vid in scoped_views for c in views[vid].get("candidates", ())})
        for branch in response_schema["properties"]["components"]["items"]["anyOf"]:
            fields = branch["properties"]
            fields["object_id"]["enum"] = sorted(scope)
            fields["role"]["enum"] = [r for r in fields["role"]["enum"]
                                      if r != "led_strip_run" or any(o["role"] == "lighting" for o in scoped_observations.values())]
            surface = fields["surfaces"]["items"]["properties"]
            surface["observation_ids"]["items"]["enum"] = sorted(scoped_observations)
            surface["physical_source"]["properties"]["view_id"]["enum"] = scoped_views
            surface["dimension_notes"]["items"]["properties"]["source_ref"]["enum"] = sorted(refs)
            candidate_menu = surface["physical_source"]["properties"]["candidate_ids"]
            if candidate_ids:
                candidate_menu["items"]["enum"] = candidate_ids
            else:
                surface["physical_source"]["properties"]["candidate_ids"] = {"type": "null"}
            plan_views = [vid for vid in scoped_views if views[vid].get("projection") == "Top view"]
            if plan_views:
                surface["plan_source"]["anyOf"][0]["properties"]["view_id"]["enum"] = plan_views
            else:
                surface["plan_source"] = {"type": "null"}
        if scoped_nodes:
            note_schema = deepcopy(response_schema["properties"]["components"]["items"]["anyOf"][0]
                                   ["properties"]["surfaces"]["items"]["properties"]["dimension_notes"])
            note_schema["items"]["properties"]["axis"]["enum"] = ["width", "height", "depth"]
            node_fields = {"node_ref": {"type":"string", "enum":sorted(scoped_nodes)}, "dimension_notes":note_schema}
            projection_fields = {
                "view_id": {"type":"string", "enum":scoped_views},
                "contour_ids": {"type":"array", "items":{"type":"string", "enum":candidate_ids}},
                "bbox_px": {"anyOf":[{"type":"array", "items":{"type":"number"}, "minItems":4,"maxItems":4}, {"type":"null"}]},
                "horizontal_axis": {"type":"string", "enum":["width","depth"]}}
            if not candidate_ids:
                projection_fields["contour_ids"] = {"type":"array", "maxItems":0, "items":{"type":"string"}}
            node_fields["projection_bindings"] = {"type":"array", "items":{"type":"object", "properties":projection_fields,
                "required":list(projection_fields), "additionalProperties":False}}
            response_schema["properties"]["critical_dimensions"] = {"type": "array", "items": {
                "type": "object", "properties": node_fields, "required": list(node_fields), "additionalProperties": False}}
            response_schema["required"].append("critical_dimensions")
        from tools.estimation_casework_geometry import critical_geometry_instructions

        instructions = system
        if scoped_nodes:
            instructions += "\n" + critical_geometry_instructions()
        params=request(instructions,content,max_tokens=9000)
        params["output_config"]["format"]={"type":"json_schema","schema":component_provider_schema(response_schema)}
        def validate(raw):
            raw_attempts.append(deepcopy(raw))
            value = validator(raw)
            if scoped_nodes:
                supplied = bind_critical_dimensions(
                    raw.get("critical_dimensions", []), critical_nodes, observed, ledger, anchors, views, detail_frames,
                    geometry=geometry, projection_claims=projection_claims, issued_nodes=scoped_nodes,
                    row_issues=value["audit"].setdefault("rejected", []))
                for row in supplied:
                    key = (row["object_id"], row["block_id"])
                    prior = critical_readings.get(key, {**row, "dimensions": {}})
                    from use_cases.cycle_facts.registry import select_dimension
                    dimensions = deepcopy(prior["dimensions"])
                    conflicts = []
                    for axis, dim in row["dimensions"].items():
                        dimensions[axis], issue = select_dimension(dimensions.get(axis), dim)
                        if issue:
                            conflicts.append({**issue, "axis":axis})
                    critical_readings[key] = {**prior, "dimensions": dimensions,
                        "rejected": [*prior.get("rejected", []), *row.get("rejected", []), *conflicts]}
                value["critical_dimensions"] = deepcopy(list(critical_readings.values()))
            return value
        return invoke(stage,params,validate)
    detail_view_ids = {frame["view_id"] for frame in detail_frames.values()}

    def issues(result):
        verified_surfaces = set()
        for component in result["components"]:
            surfaces = component["surfaces"]
            if (component["role"] != "worktop" or len(surfaces) != 1
                    or not surfaces[0].get("dimension_conflicts", {}).get("width")):
                continue
            oid = component["object_id"]
            sizes = [_measure_surface(surfaces[0], oid, analyze, views, geometry)]
            if profile := _linked_worktop_profile(surfaces, oid, views, geometry, analyze, sizes):
                component["verified_plan_outline"] = profile
                verified_surfaces.add((oid, surfaces[0]["id"]))
        rows = [row for row in result["audit"].get("rejected", ())
                if not (row.get("reason") == "conflicting_dimensions_for_physical_surface" and row.get("axis") == "width"
                        and (row.get("object_id"), row.get("surface_id")) in verified_surfaces)]
        rows.extend({**issue,"object_id":reading["object_id"],"block_id":reading["block_id"]}
                    for reading in result.get("critical_dimensions", ()) for issue in reading.get("rejected", ())
                    if issue.get("reason") != "estimate_refined_by_stronger_evidence")
        present={(c["object_id"],c["role"]) for c in result["components"]}
        rows.extend({"reason":"required_physical_component_missing","object_id":oid,"role":role}
                    for oid,roles in required_roles.items() for role in roles if (oid,role) not in present)
        for c in result["components"]:
            for surface in c["surfaces"]:
                sizes=_measure_surface(surface,c["object_id"],analyze,views,geometry)
                axes=("length",) if c["role"]=="led_strip_run" else ("length","width")
                if ((c["object_id"], surface["id"]) not in verified_surfaces
                        and any(not sizes.get(axis,{}).get("mm") for axis in axes)):
                    rows.append({"reason":"component_dimensions_unresolved","object_id":c["object_id"],
                                 "role":c["role"],"surface_id":surface["id"]})
        accepted = {(r["object_id"], r["block_id"]): r["dimensions"]
                    for r in result.get("critical_dimensions", ())}
        rows.extend({"reason": "critical_node_dimension_unresolved", "object_id": oid, "block_id": bid, "axis": axis}
                    for (oid, bid), node in critical_nodes.items() for axis in node["missing_axes"]
                    if axis not in accepted.get((oid, bid), {}))
        return rows
    def bind_components(raw):
        return bind(raw,observed,ledger,anchors,views,parts=parts,detail_frames=detail_frames)

    try:
        result=call("manufacturing-source-components", {}, bind_components, scope=active)
        initial_raw=raw_attempts[-1]
    except (ValueError,RuntimeError,TimeoutError,APIError) as exc:
        result={"version":VERSION,"components":[],"audit":{"limit":None,"request_component_target":MAX_COMPONENTS,"surface_limit":MAX_SURFACES,
            "observations":len(observed),"represented":0,"unassigned_observation_ids":sorted(observed),
            "status":"binding_failed","error":str(exc),"rejected":[{"reason":str(exc)}]}}
        initial_raw=raw_attempts[-1] if raw_attempts else {"components":[]}
    # Missing thickness alone is not a contradiction. Keep a missing initial
    # measurement separate from a request to prove a settled reading again.
    initial_issues=issues(result)
    calls=0
    # Do not ask for a second proof of a single ambiguous label. An
    # identified physical item with no size, or a supplier requirement
    # missing from the inventory, still requires first-pass completion.
    targets = [issue for issue in initial_issues if issue.get("reason") not in {
        "critical_node_dimension_unresolved", "critical_dimension_owner_axis_unresolved"}]
    if targets:
        # Protect each physical component, including several shelves with the
        # same role. Role alone is not a physical identity.
        owners = {issue.get("object_id") for issue in targets}
        correction_scope = owners if owners <= active and owners else active
        accepted_ids={c["id"] for c in result["components"]}
        verified_plan_ids = {c["id"] for c in result["components"] if c.get("verified_plan_outline")}
        original_groups=initial_raw.get("components",()) if isinstance(initial_raw,dict) else ()
        def identity(raw_group):
            item=bind_components({"components":[raw_group]})
            return item["components"][0] if len(item["components"])==1 else None
        originals=[(deepcopy(c),identity(c)) for c in original_groups]
        preserved=[]
        for c,bound in originals:
            if not bound or bound["id"] not in accepted_ids:
                continue
            if bound["id"] in verified_plan_ids:
                preserved.append(c)
                continue
            check=bind_components({"components":[c]})
            invalid_notes=[issue.get("supplied") for issue in check["audit"]["rejected"]]
            source_notes=[note for surface in c["surfaces"] for note in surface["dimension_notes"]]
            if any(note not in source_notes for note in invalid_notes):
                continue
            cleaned=deepcopy(c)
            for surface in cleaned["surfaces"]:
                surface["dimension_notes"]=[note for note in surface["dimension_notes"] if note not in invalid_notes]
            clean_bound=identity(cleaned)
            if clean_bound and all(all(_measure_surface(surface,bound["object_id"],analyze,views,geometry).get(axis,{}).get("mm")
                    for axis in (("length",) if bound["role"]=="led_strip_run" else ("length","width")))
                    for surface in clean_bound["surfaces"]):
                preserved.append(cleaned)
        protected={component["id"]: component for component in map(identity,preserved)}
        def repaired(raw):
            if not isinstance(raw,dict) or not isinstance(raw.get("components"),list):
                raise ValueError("Source component correction contract is invalid")
            replacement=[];replacement_bound=[];correction_rejections=[]
            thickness_additions={}
            for c in raw["components"]:
                if not isinstance(c,dict) or c.get("object_id") not in correction_scope:
                    correction_rejections.append(dict(code="correction_component_rejected",
                        reason="Component correction has a foreign object"))
                    continue
                if c in preserved:continue
                bound=identity(c)
                if bound and bound["id"] in protected and bound["role"] == protected[bound["id"]]["role"]:
                    original = {s["id"]: s["dimensions"] for s in protected[bound["id"]]["surfaces"]}
                    for surface in bound["surfaces"]:
                        dims = surface["dimensions"]
                        prior = original[surface["id"]]
                        if ("thickness" not in prior and "thickness" in dims
                                and all(axis not in dims or dims[axis]["mm"] == dim["mm"]
                                        for axis, dim in prior.items())):
                            thickness_additions[surface["id"]] = dims["thickness"]
                    continue
                if bound and any(_same_physical_component(bound,p) for p in protected.values()):
                    correction_rejections.append(dict(code="correction_component_rejected", object_id=bound["object_id"],
                        role=bound["role"], reason="Component correction changed an independently measured component"))
                    continue
                replacement.append(deepcopy(c))
                if bound:replacement_bound.append(bound)
            replacement.extend(c for c,bound in originals if bound and bound["id"] in accepted_ids
                and bound["id"] not in protected
                and not any(_same_physical_component(bound,new) for new in replacement_bound))
            corrected=bind_components({"components":[*preserved,*replacement]})
            if correction_rejections:
                corrected["audit"]["rejected"].extend(correction_rejections)
                corrected["audit"]["correction_error"] = correction_rejections[0]["reason"]
            for component in corrected["components"]:
                if component["id"] in protected:
                    for surface in component["surfaces"]:
                        if surface["id"] in thickness_additions:
                            surface["dimensions"]["thickness"] = thickness_additions[surface["id"]]
            # A retry may resolve missing evidence, but must preserve each
            # already bound physical owner and its known geometry.
            verified = corrected["components"]
            groups = sorted({(c["object_id"], c["role"]) for c in result["components"]})
            for role_key in groups:
                original_group = [c for c in result["components"] if (c["object_id"], c["role"]) == role_key]
                claimed = set()
                try:
                    for original in original_group:
                        peers = [c for c in verified if (c["object_id"], c["role"]) == role_key]
                        original_count = sum(
                            (c["object_id"], c["role"]) == role_key for c in result["components"]
                        )
                        matches = [c for c in peers if _same_physical_component(original, c)]
                        if len(peers) != original_count or len(matches) != 1 or matches[0]["id"] in claimed:
                            raise ValueError("Component correction changed an established physical inventory")
                        match = matches[0]
                        claimed.add(match["id"])
                        if (len(match["surfaces"]) != len(original["surfaces"])
                                or match.get("shelf_mounting") != original.get("shelf_mounting")):
                            raise ValueError("Component correction changed established surfaces or mounting")
                        remaining_surfaces = list(match["surfaces"])
                        for before in original["surfaces"]:
                            candidates = [
                                after for after in remaining_surfaces if _same_physical_component(
                                    {**original, "surfaces": [before]}, {**match, "surfaces": [after]},
                                )
                            ]
                            if len(candidates) != 1:
                                raise ValueError("Component correction did not preserve an established surface")
                            after = candidates[0]
                            remaining_surfaces.remove(after)
                            oid = original["object_id"]
                            known = _measure_surface(before, oid, analyze, views, geometry)
                            proposed = _measure_surface(after, oid, analyze, views, geometry)
                            from use_cases.cycle_facts.registry import can_refine_dimension
                            if any(not can_refine_dimension(value, proposed.get(axis, {}))
                                   for axis, value in known.items() if value.get("mm")):
                                raise ValueError("Component correction changed an established dimension")
                except ValueError as exc:
                    # A worktop's surfaces remain one unit. Other physical groups
                    # retain their independently validated improvements.
                    verified[:] = [c for c in verified if (c["object_id"], c["role"]) != role_key]
                    verified.extend(deepcopy(original_group))
                    corrected["audit"].setdefault("rejected", []).append({
                        "reason": str(exc), "object_id": role_key[0], "role": role_key[1],
                        "code": "correction_group_rejected"})
                    corrected["audit"]["correction_error"] = str(exc)
            return corrected
        correction={
            "previous_components":{"components":[c for c, bound in originals if isinstance(c, dict)
                                                   and c.get("object_id") in correction_scope
                                                   and (not bound or bound["id"] not in protected)]},
            "validation_issues": [
                {**issue, "node_ref": node_reference(issue["object_id"], issue["block_id"])}
                if (issue.get("object_id"), issue.get("block_id")) in critical_nodes else issue
                for issue in initial_issues if issue.get("object_id") in correction_scope or issue in targets
            ],
            "protected_components":[c for c in preserved if c["object_id"] in correction_scope],"corrective_call_limit":MAX_CORRECTIVE_CALLS,
            "instruction": (
                "Recheck the supplied validation issues against their linked views. "
                "Return changed or missing evidence only. To append thickness to a protected surface, "
                "copy its original view_id, bbox_px and existing length/depth notes exactly. "
                "Select IDs verbatim from this request's schema. Keep established physical owners.")}
        calls=MAX_CORRECTIVE_CALLS
        try:
            result=call("manufacturing-source-components-correction",correction,repaired,scope=correction_scope)
        except (ValueError,RuntimeError,TimeoutError,APIError) as exc:
            result["audit"]["correction_error"]=str(exc)
    source_shelves = _native_internal_shelves(inventory, observed, views, geometry, anchors, ledger)
    if source_shelves:
        components = result["components"]
        from use_cases.cycle_facts.registry import select_dimension

        for shelf in source_shelves:
            matched = [row for row in components if _same_physical_component(row, shelf)]
            if len(matched) != 1 or sum(_same_physical_component(matched[0], other)
                                        for other in source_shelves) != 1:
                continue
            dimensions = shelf["surfaces"][0]["dimensions"]
            for axis, reading in matched[0]["surfaces"][0]["dimensions"].items():
                dimensions[axis], _ = select_dimension(dimensions.get(axis), reading)
        components[:] = [row for row in components
                         if not any(_same_physical_component(row, shelf) for shelf in source_shelves)] + source_shelves
        result["audit"]["native_interior_shelf_ids"] = [row["id"] for row in source_shelves]
    _with_leader_shelves(result["components"], inventory, views)
    remaining=issues(result)
    result["audit"].update(required_roles_by_object=required_roles,initial_issues=initial_issues,
        remaining_issues=remaining,max_corrective_calls=MAX_CORRECTIVE_CALLS,corrective_calls=calls,
        correction_attempted=bool(calls),status="partial" if remaining else "bound")
    return result



def _measure_surface(surface,oid,analyze,views,geometry):
    from use_cases.estimation_cb_geometry_parts import dimension
    from use_cases.estimation_geometry_scale import corroborated_scale
    sizes=deepcopy(surface["dimensions"])
    observations=sorted(surface["observations"],key=lambda o:o["role"]!="native_footprint_candidate")
    for observation in observations:
        source=observation["source"];vid=source["view_id"];view=views[vid]
        projection=analyze["islands"][vid]
        calibration=corroborated_scale(view,geometry["objects"][oid]["printed_dimensions"])
        if not calibration or projection not in EDGE_PROJECTIONS | {"Top view"}:continue
        scale,anchor=calibration;l,t,r,b=view["bbox_normalized"];a,c,d,e=source["bbox_normalized"]
        width=(d-a)/(r-l)*view["width"]*scale;depth=(e-c)/(b-t)*view["height"]*scale
        refs=[anchor["source_id"],surface["id"]]
        if projection in {"Front elevation","Rear view","Top view"} and "length" not in sizes and width>0:
            sizes["length"]={**dimension(round(width/5)*5,"scaled_projection",refs),"reason":"Calibrated observed extent, preliminary construction geometry."}
        if projection=="Top view" and "width" not in sizes and depth>0:
            sizes["width"]={**dimension(round(depth/5)*5,"scaled_projection",refs),"reason":"Calibrated native footprint depth, preliminary."}
        if "thickness" not in sizes and projection in EDGE_PROJECTIONS:
            anchors = geometry["objects"][oid]["printed_dimensions"].get(vid, ())
            if len({anchor["source_id"] for anchor in anchors}) < 2:
                continue
            projected_view = {**view, "projection": projection}
            edge = _native_edge(source.get("physical_source"), {vid: projected_view})
            if edge:
                measured = round(edge["height_px"] * scale, 1)
                sizes["thickness"] = {
                    **dimension(measured, "scaled_projection", refs),
                    "reason": "Measured between both faces of the native panel in a calibrated elevation.",
                    "native_edge_thickness_proof": edge,
                }
    return sizes


def _verified_plan_outline(surface, oid, sizes, views, geometry, *, fit_source_dimensions=False):
    from tools.estimation_worktop_geometry import measured_plan_surface
    from use_cases.estimation_geometry_scale import corroborated_scale

    options = [surface["plan_outline"]] if surface.get("plan_outline") else []
    for observation in (*surface["observations"], *surface.get("supporting_observations", ())):
        if observation["role"] != "native_footprint_candidate":
            continue
        source = observation["source"]
        vid = source["view_id"]
        candidate = next((c for c in views[vid].get("candidates", ()) if c["id"] == source["candidate_id"]), None)
        if candidate and candidate.get("polygon"):
            options.append({"view_id": vid, "polygon_px": candidate["polygon"],
                            "geometry_basis": "model_traced_source_contour"})
    known = sorted(sizes.get(k, {}).get("mm") or 0 for k in ("length", "width"))
    if not all(known):
        return None
    for outline in options:
        view = views[outline["view_id"]]
        calibration = corroborated_scale(view, geometry["objects"][oid]["printed_dimensions"])
        if not calibration:
            continue
        scale, anchor = calibration
        extents = [max(axis) - min(axis) for axis in zip(*outline["polygon_px"])]
        axes = sorted(range(2), key=extents.__getitem__)
        if all(abs(extents[axis] * scale - size) <= max(12, .08 * size)
               for axis, size in zip(axes, known, strict=True)):
            points = outline["polygon_px"]
            origin = tuple(min(axis) for axis in zip(*points))
            scales = [scale, scale]
            if fit_source_dimensions and all(sizes[key].get("basis") in {"printed_dimension", "source_note_dimension"}
                                             for key in ("length", "width")):
                for axis, size in zip(axes, known, strict=True):
                    scales[axis] = size / extents[axis]
            return {**outline, **measured_plan_surface(points, scales, origin),
                    "scale_ref": anchor["source_id"]}
    return None


def _linked_worktop_profile(surfaces, oid, views, geometry, analyze, sizes):
    """Bind different depths to a continuous plan with independently identified supports."""
    from tools.estimation_casework_geometry import axis_pixels
    from tools.estimation_worktop_geometry import stepped_plan_surface

    projections = analyze["islands"]
    physicals = [row["source"].get("physical_source") for surface in surfaces for row in surface["observations"]]
    physicals = [row for row in physicals if row and projections.get(row["view_id"]) == "Front elevation"]
    if len(physicals) != len(surfaces) or not all("bbox_px" in p for p in physicals):
        return None
    if len({p["view_id"] for p in physicals}) != 1:
        return None
    if len(surfaces) == 1:
        readings = surfaces[0].get("dimension_conflicts", {}).get("width", ())
        length_reading = sizes[0].get("length", {})
        length = length_reading.get("mm")
        depth_by_span = {}
    else:
        readings = [dimensions.get("width", {}) for dimensions in sizes]
        lengths = [dimensions.get("length", {}).get("mm") for dimensions in sizes]
        if not all(lengths):
            return None
        length = sum(lengths)
        depth_by_span = {reading.get("mm"): (physical["bbox_px"][0], physical["bbox_px"][2])
                         for reading, physical in zip(readings, physicals, strict=True)}
    depths = {row["mm"]: row for row in readings if row.get("mm") and row.get("normalized_dimension_anchor")}
    if len(depths) < 2 or len(depths) != len({row.get("mm") for row in readings}):
        return None
    front = physicals[0]["view_id"]
    boxes = [p["bbox_px"] for p in physicals]
    left, top, right, bottom = (min(b[0] for b in boxes), min(b[1] for b in boxes),
                                max(b[2] for b in boxes), max(b[3] for b in boxes))
    blocks = {row["id"]: row for row in analyze.get("objects", {}).get(oid, {}).get("planner", {}).get("blocks", ())}
    printed = geometry["objects"][oid]["printed_dimensions"]
    zones = {}
    for block in geometry["objects"][oid]["blocks"]:
        bid = block["block_id"]
        if bid not in blocks:
            continue
        boxes = source_appearance_boxes(blocks[bid], views, object_id=oid)
        supported = [(l, r) for row in boxes for l, t, r, _ in (row["bbox"],)
                     if row["view_id"] == front and min(right, r) - max(left, l) >= .8 * (r - l)
                     and abs(t - bottom) <= bottom - top]
        if not supported:
            continue
        depth = block["measurements"].get("depth", {})
        projection = depth.get("projection_binding") or {}
        vid, mm = depth.get("view_id"), depth.get("value_mm")
        view = views.get(vid, {})
        axis = depth.get("axis")
        if (not mm or view.get("object_id") != oid or projections.get(vid) != "Top view"
                or projection.get("elevation_view_id") != front or axis not in {"x", "y"}):
            return None
        matches = [reading for value, reading in depths.items() if abs(mm - value) <= max(20, .045 * mm)]
        faces = [row for row in view.get("candidates", ()) if row["id"] in depth.get("contour_ids", ())
                 and row.get("polygon")]
        if len(matches) != 1 or len(faces) != 1 or (vid, faces[0]["id"]) in zones:
            return None
        if depth_by_span:
            lo, hi = depth_by_span[matches[0]["mm"]]
            if any(min(hi, r) - max(lo, l) < .8 * (r - l) for l, r in supported):
                return None
        zones[vid, faces[0]["id"]] = {"depth_axis": "xy".index(axis), "block_id": bid, "candidate": faces[0],
                                     "depth": matches[0], "support_span": (min(l for l, _ in supported),
                                                                           max(r for _, r in supported))}
    view_ids = {vid for vid, _ in zones}
    if len(view_ids) != 1 or {row["depth"]["mm"] for row in zones.values()} != depths.keys():
        return None
    # Distinct printed spans may cover the supports and meet at their joins,
    # giving a stronger overall length than the scale of a diagrammatic plan.
    tolerance = .045 * (right - left)
    spans = {}
    for row in printed.get(front, ()):
        if row["axis"] != "x":
            continue
        lo, hi = axis_pixels(views[front], row)
        if lo >= left - tolerance and hi <= right + tolerance:
            spans[lo, hi, row["value_mm"]] = row
    whole_spans = {key for key in spans if abs(key[0] - left) <= tolerance and abs(key[1] - right) <= tolerance}
    frontage = []
    for zone in zones.values():
        l, r = zone["support_span"]
        choices = [(lo, hi, row) for (lo, hi, mm), row in spans.items()
                   if (lo, hi, mm) not in whole_spans and min(r, hi) - max(l, lo) >= .95 * (r - l)]
        if len(choices) != 1:
            break
        frontage.extend(choices)
    frontage.sort(key=lambda item: item[:2])
    complete = (len(frontage) == len(zones) and abs(frontage[0][0] - left) <= tolerance
                and abs(frontage[-1][1] - right) <= tolerance
                and all(abs(a[1] - b[0]) <= 2 for a, b in zip(frontage, frontage[1:])))
    frontage_anchors = [row for _, _, row in frontage] if complete else []
    profile = stepped_plan_surface(views[view_ids.pop()], list(zones.values()), printed, frontage_anchors)
    if not profile:
        return None
    whole_span_lengths = {mm for _, _, mm in whole_spans}
    if frontage_anchors:
        measured_length = sum(row["value_mm"] for row in frontage_anchors)
        if any(abs(measured_length - mm) > max(2, .01 * mm) for mm in whole_span_lengths):
            return None
    if len(surfaces) == 1:
        anchor = length_reading.get("normalized_dimension_anchor", {})
        if any(anchor.get("source_id") == row["source_id"] for row in frontage_anchors):
            # A witnessed segment remains a direct measurement of that segment.
            profile["partial_length_reading"] = length_reading
            length = None
    if length:
        whole_span_lengths.add(length)
    if any(abs(profile["length_mm"] / mm - 1) > .08 for mm in whole_span_lengths):
        return None
    if frontage_anchors:
        profile["frontage_measurements"] = frontage_anchors
    return profile


def _nonrectangular_outline(outline):
    points = outline["polygon_mm"]
    spans = [max(axis) - min(axis) for axis in zip(*points)]
    return spans[0] * spans[1] / 1_000_000 - outline["area_m2"] > .000001


_DRESSER = re.compile(
    r"\b(?:dresser|chest of drawers|drawer chest|комод\w*|שידת מגירות)\b", re.I)


def _dresser_case_top(component, obj, understanding, dimensions):
    """A front view of the existing cabinet top is not a separate supplied slab."""
    from use_cases.estimation_cb_geometry_parts import is_kitchen_name

    if (len(obj["blocks"]) != 1 or len(component["surfaces"]) != 1
            or understanding.get("worktop_cutouts") or component.get("verified_plan_outline")):
        return False
    block, = obj["blocks"]
    roles = {part["role"] for part in block["parts"]}
    if "carcass_top" not in roles:
        return False
    requirements = [r for r in understanding.get("source_requirements", ())
                    if r.get("polarity") == "required" and r.get("scope") != "unresolved"]
    if any({"tabletop", "shared_worktop", "worktop"} & set(r.get("roles", ())) for r in requirements):
        return False
    identity = " ".join([understanding.get("name") or "", understanding.get("description") or "",
                         *(r.get("quote") or "" for r in requirements)])
    from tools.probe_estimation_v8_native_blocks import is_wardrobe_name
    wardrobe = is_wardrobe_name(understanding.get("name") or "") and "door_front" in roles
    dresser = _DRESSER.search(identity) and "drawer_front" in roles
    if is_kitchen_name(identity) or "מטבח" in identity or not (wardrobe or dresser):
        return False
    surface, = component["surfaces"]
    # Retain a separate footprint, callout, independent thickness/depth or different span.
    if (surface.get("plan_source") or any(dimensions.get(k, {}).get("mm") for k in ("width", "thickness"))
            or any(o["role"] != "linked_view_context" for o in surface.get("supporting_observations", ()))):
        return False
    length = dimensions.get("length", {}).get("mm")
    if length and length != block.get("envelope", {}).get("width", {}).get("mm"):
        return False
    # The model may reuse a drawer edge as the alleged slab. Keep independent contours.
    faces = {"door_front", "drawer_front"} if wardrobe else {"drawer_front"}
    front_refs = {part.get("instance_ref") for part in block["parts"] if part["role"] in faces}
    observations = surface.get("observations", ())
    for observation in observations:
        source = observation["source"]
        if (observation["role"] != "physical_feature_region" or source.get("projection") != "Front elevation"
                or source.get("source_text") or source.get("annotation_id") or source.get("callout_bbox_normalized")):
            return False
        for candidate in source.get("physical_source", {}).get("candidate_ids", ()):
            if f'{source["view_id"]}:{candidate}' not in front_refs:
                return False
    return bool(observations)


def _uses_existing_tabletop(component, scopes, views):
    # Independently compiled tabletops already own specific native contours.
    # A sourced worktop may use those contours as context but cannot create
    # a second material quantity for the same physical plane.
    existing = {ref for scope in scopes for row in scope["parts"] if row["role"] == "tabletop"
                for dim in row["dimensions"].values() for ref in dim.get("refs", ())}
    if not existing:
        return False
    for surface in component["surfaces"]:
        matched = False
        for observation in surface["observations"]:
            source = observation["source"]
            vid = source["view_id"]
            physical = source.get("physical_source")
            if not physical:
                matched |= f'{vid}:{source.get("candidate_id")}' in existing
                continue
            view = views[vid]
            l, t, r, b = physical["bbox_crop_1000"]
            for candidate in view.get("candidates", ()):
                if f'{vid}:{candidate["id"]}' not in existing:
                    continue
                x0, y0, x1, y1 = candidate["bbox"]
                matched |= (l <= (x0 + x1) * 500 / view["width"] <= r
                            and t <= (y0 + y1) * 500 / view["height"] <= b)
        if not matched:
            return False
    return True


_INTERIOR_SHELF = re.compile(r"\b(?:מדף פנים|מדף פנימי|מדפים פנימיים|(?:internal|interior|inside) shelf|"
                             r"внутренн\w* полк\w*)\b", re.I)


def _explicitly_internal_shelf(surface):
    return any(_INTERIOR_SHELF.search(normalize_hebrew(row["source"].get("source_text") or ""))
               for row in (*surface["observations"], *surface.get("supporting_observations", ())))


def _interior_shelf_views(components):
    views = set()
    for component in components:
        if component["role"] != "fixed_open_shelf":
            continue
        for surface in component["surfaces"]:
            for observation in (*surface["observations"], *surface.get("supporting_observations", ())):
                source = observation["source"]
                if _INTERIOR_SHELF.search(normalize_hebrew(source.get("source_text") or "")):
                    views.add((component["object_id"], source["view_id"]))
    return views


def _caption_shelf_edge(source, view, printed):
    """Use a literal interior label beside a distinct board within a dimensioned bay."""
    from collections import defaultdict
    from tools.estimation_casework_geometry import axis_pixels

    frame = view["bbox_normalized"]
    if not (box := source.get("callout_bbox_normalized")):
        return None
    cx = (sum(box[::2]) / 2 - frame[0]) / (frame[2] - frame[0]) * view["width"]
    top, bottom = [(y - frame[1]) / (frame[3] - frame[1]) * view["height"] for y in box[1::2]]
    tolerance = max(3, .18 * (bottom - top))
    choices = {}
    for anchor in printed:
        if anchor["axis"] != "x":
            continue
        left, right = axis_pixels(view, anchor)
        if not left < cx < right:
            continue
        width = right - left
        edge_rows = defaultdict(list)
        for contour in view["candidates"]:
            x0, y0, x1, y1 = contour["bbox"]
            if (left - 3 <= x0 < x1 <= right + 3 and 0 < y1 - y0 <= (x1 - x0) / 4
                    and top - tolerance <= y0 <= bottom + tolerance):
                edge_rows[round(y0 / 2)].append(contour)
        for edges in edge_rows.values():
            boxes = [edge["bbox"] for edge in edges]
            bounds = [min(b[0] for b in boxes), min(b[1] for b in boxes),
                      max(b[2] for b in boxes), max(b[3] for b in boxes)]
            if max(abs(bounds[0] - left), abs(bounds[2] - right)) > max(3, .025 * width):
                continue
            ids = sorted(edge["id"] for edge in edges)
            physical = {"view_id": view["view_id"], "bbox_px": bounds, "candidate_ids": ids}
            if _native_edge({**physical, "bbox_crop_1000": _normalized_source_box(physical, view)},
                            {view["view_id"]: view}):
                choices[tuple(ids), anchor["value_mm"]] = (physical, anchor)
    return next(iter(choices.values())) if len(choices) == 1 else None


def _native_internal_shelves(inventory, observed, views, geometry, anchors, ledger):
    """Avoid losing separately labelled boards when the response grouped the shelves."""
    raw = []
    seen = set()
    sources = dict(observed)
    findings = [row for obj in inventory["objects"].values() for row in obj.get("source_review_findings", ())]
    findings.extend(inventory.get("unassigned_source_findings", ()))
    for row in findings:
        source = row["source"]
        if row["role"] != "fixed_open_shelf" or row.get("scope") in {"standalone", "unclear"}:
            continue
        if not _INTERIOR_SHELF.search(normalize_hebrew(source.get("source_text") or "")):
            continue
        view = views.get(source.get("view_id"), {})
        if (view.get("projection") not in EDGE_PROJECTIONS or "bbox_normalized" not in view
                or (oid := view["object_id"]) not in ledger):
            continue
        found = _caption_shelf_edge(source, view, geometry["objects"][oid]["printed_dimensions"].get(view["view_id"], ()))
        if not found:
            continue
        physical, anchor = found
        identity = (oid, physical["view_id"], tuple(physical["candidate_ids"]))
        if identity in seen:
            continue
        seen.add(identity)
        ident = next((key for key, item in observed.items()
                      if item["object_id"] == oid and item["source"] == source), None)
        if ident is None:
            ident = "caption-shelf-" + sha256(json.dumps(identity).encode()).hexdigest()[:20]
            sources[ident] = {"id": ident, "object_id": oid, "role": row["role"], "source": source}
        raw.append({"object_id": oid, "role": row["role"], "shelf_mounting": "casework", "surfaces": [{
            "observation_ids": [ident], "physical_source": physical, "plan_source": None,
            "dimension_notes": [{"axis": "length", "source_ref": "dimension:" + anchor["source_id"],
                                "quote": anchor["label"], "number": anchor["value_mm"], "unit": "mm", "bbox_px": None}],
        }]})
    return bind({"components": raw}, sources, ledger, anchors, views)["components"] if raw else []


def _inside_cabinet_shelf(component, obj, analyze, views, geometry, interior_views, explicitly_internal):
    from use_cases.estimation_cb_geometry_parts import derived, dimension, direct_span
    from use_cases.estimation_geometry_scale import corroborated_scale

    oid = component["object_id"]
    cabinets = [scope for scope in obj["blocks"] if any(part["role"] == "carcass_side" for part in scope["parts"])]
    if len(cabinets) != 1 or len(component["surfaces"]) != 1:
        return None
    cabinet, = cabinets
    plans = analyze.get("objects", {}).get(oid, {}).get("planner", {}).get("blocks", ())
    plan = next((block for block in plans if block["id"] == cabinet["block_id"]), {})
    fronts = {appearance["view_id"] for appearance in source_appearances(plan)}
    if not fronts and not explicitly_internal:
        return None
    surface, = component["surfaces"]
    if not explicitly_internal and component.get("shelf_mounting") != "casework":
        return None
    edges = []
    in_interior_view = False
    for observation in surface["observations"]:
        source = observation["source"]
        vid = source["view_id"]
        if (oid, vid) not in interior_views or vid in fronts:
            continue
        in_interior_view = True
        projected_view = {**views[vid], "projection": analyze["islands"][vid]}
        if edge := _native_edge(source.get("physical_source"), {vid: projected_view}):
            edges.append(edge)
    if not (explicitly_internal or in_interior_view):
        return None
    length = dimension(None, "unresolved", [surface["id"]])
    if len(edges) == 1:
        edge, = edges
        view = views[edge["view_id"]]
        printed = geometry["objects"][oid]["printed_dimensions"]
        boxes = [row["bbox"] for row in view["candidates"] if row["id"] in edge["candidate_ids"]]
        bounds = (min(box[0] for box in boxes), max(box[2] for box in boxes))
        if measured := direct_span(view, printed, "x", bounds, edge["candidate_ids"]):
            length = measured
        elif calibration := corroborated_scale(view, printed):
            scale, anchor = calibration
            length = dimension(round((bounds[1] - bounds[0]) * scale / 5) * 5, "scaled_projection",
                               [surface["id"], anchor["source_id"]])
    panels = {row["role"]: row["dimensions"] for row in cabinet["parts"]}
    top = panels.get("carcass_top", {}).get("width")
    bottom = panels.get("carcass_bottom", {}).get("width")
    backing = panels.get("carcass_back", {}).get("thickness")
    depth = dimension(None, "unresolved", [surface["id"]])
    if top and bottom and backing and top["mm"] == bottom["mm"]:
        depth = derived("construction_assumption", [top, bottom, backing], lambda t, _, b: t - b,
                        reason="Use the matched cabinet depth inside the backing.")
    return cabinet, length, depth



def _leader_shelf_size(component, surface, views, analyze, geometry):
    """Use a co-oriented cabinet run as a preliminary bound for its full-width shelf."""
    from tools.estimation_casework_geometry import _face_direction
    from use_cases.estimation_cb_geometry_parts import derived, geometry_dimension

    oid = component["object_id"]
    source = surface["observations"][0]["source"]
    vid = source["view_id"]
    view = views[vid]
    if analyze["islands"].get(vid) != "Axonometric view":
        return {}
    by_id = {row["id"]: row for row in view["candidates"]}
    shelf = by_id.get(source.get("candidate_id"))
    if not shelf or (slope := _face_direction(shelf)) is None:
        return {}
    obj = analyze["objects"][oid]
    readings = {row["block_id"]: row["measurements"] for row in geometry["objects"][oid]["blocks"]}
    matches = []
    for block in obj["planner"]["blocks"]:
        width, depth = (readings[block["id"]].get(axis, {}) for axis in ("width", "depth"))
        if not width.get("value_mm") or not depth.get("value_mm"):
            continue
        ids = set(block.get("appearances", {}).get(vid, ())) if isinstance(block["appearances"], dict) else set()
        fronts = [by_id[face["candidate_id"]] for face in obj["front"]["faces"]
                  if face["view_id"] == vid and face["candidate_id"] in ids
                  and face["role"] in {"drawer", "hinged_door", "lift_up"}]
        if not fronts:
            continue
        left, right = min(face["bbox"][0] for face in fronts), max(face["bbox"][2] for face in fronts)
        if (max(abs(shelf["bbox"][0] - left), abs(shelf["bbox"][2] - right)) <= .10 * (right - left)
                and any((direction := _face_direction(face)) is not None and abs(slope - direction) <= .07
                        for face in fronts)):
            matches.append((width, depth))
    if len(matches) != 1:
        return {}
    width, depth = matches[0]
    return {axis: derived("construction_assumption", [geometry_dimension(reading)], lambda mm: mm,
                         reason="Estimate the leader-bound full-width open shelf from its co-oriented cabinet run.")
            for axis, reading in (("length", width), ("width", depth))}


def finalize_surface_dimensions(component, measured, geometry, analyze, views, thickness):
    """One accepted preliminary slab geometry, shared by Parts and procurement."""
    from tools.estimation_casework_geometry import CRITICAL_GEOMETRY_POLICY
    from use_cases.estimation_cb_geometry_parts import dimension

    oid = component["object_id"]
    for surface, sizes in zip(component["surfaces"], measured, strict=True):
        if not sizes.get("thickness", {}).get("mm"):
            sizes["thickness"] = deepcopy(thickness)
        # A missing plan axis may use the uniquely overlapping owning cabinet,
        # never the depth of an unrelated surface elsewhere in the same object.
        owners = []
        if (component["role"] == "worktop" or component.get("shelf_mounting")=="casework") and any(
                not sizes.get(axis, {}).get("mm") for axis in ("length", "width")):
            blocks = analyze.get("objects", {}).get(oid, {}).get("planner", {}).get("blocks", ())
            appearances = {block["id"]: source_appearance_boxes(block, views, object_id=oid)
                           for block in blocks}
            readings = {block["block_id"]: block["measurements"]
                        for block in geometry.get("objects", {}).get(oid, {}).get("blocks", ())}
            for observation in surface["observations"]:
                source = observation["source"]
                vid = source["view_id"]
                l, _, r, _ = source["bbox_normalized"]
                for bid, records in appearances.items():
                    for appearance in records:
                        if appearance["view_id"] != vid:
                            continue
                        view = views[vid]
                        x0, _, x1, _ = view["bbox_normalized"]
                        a, _, b, _ = appearance["bbox"]
                        a, b = (x0 + (x1 - x0) * x / view["width"] for x in (a, b))
                        covered = max(0, min(r, b) - max(l, a))
                        if r <= l or covered < .8 * (r - l):
                            continue
                        if bid in readings:
                            owners.append((bid, readings[bid]))
        for axis, default in (("length", 1200), ("width", 600 if component["role"] == "worktop" else 250)):
            if sizes.get(axis, {}).get("mm"):
                continue
            owner_axis = "width" if axis == "length" else "depth"
            options = {bid: values for bid, values in owners if values.get(owner_axis, {}).get("value_mm")}
            value = next(iter(options.values()))[owner_axis]["value_mm"] if len(options) == 1 else default
            if len(options) == 1 and axis == "width":
                value += 20  # Preliminary worktop overhang beyond its owning body.
            prior = deepcopy(sizes.get(axis, dimension(None, "unresolved", [surface["id"]])))
            sizes[axis] = {**dimension(value, "construction_assumption", [surface["id"]]),
                           "policy": CRITICAL_GEOMETRY_POLICY,
                           "owner": {"object_id": oid, "component_id": component["id"], "surface_id": surface["id"], "axis": axis},
                           "reason": ("Estimated from the uniquely owning cabinet envelope." if len(options) == 1 else
                                      "Preliminary slab norm after linked-view and source-note review; no uniquely bound source axis."),
                           "unresolved_source": prior}


def _casework_supports_shelf(component, analyze, views):
    oid = component["object_id"]
    blocks = analyze.get("objects", {}).get(oid, {}).get("planner", {}).get("blocks", ())
    for region in _surface_regions(component):
        vid = region["view_id"]
        if any(d["view_id"] == vid for block in blocks for d in block.get("interior_drawers", ())):
            # The planner already proved this is the linked wardrobe interior.
            return True
        view = {**views[vid], "projection": analyze["islands"].get(vid)}
        physical = region.get("physical_source")
        edge = _native_edge(physical, {vid: view})
        if not edge:
            continue
        left, _, right, _ = physical["bbox_crop_1000"]
        left, right = left * view["width"] / 1000, right * view["width"] / 1000
        bottom = edge["edge_y"][1] * view["height"] / 1000
        if any(row["view_id"] == vid and abs(t - bottom) <= 2
               and min(r, right) - max(l, left) >= .8 * (right - left)
               for block in blocks for row in source_appearance_boxes(block, views, object_id=oid)
               for l, t, r, _ in (row["bbox"],)):
            return True
    return False


def _overlaps_operating_shelf_bay(component, planned, geometry):
    """Keep a broad fixed-shelf reading pending inside a proved moving-shelf bay."""
    if component["role"] != "fixed_open_shelf" or component.get("shelf_mounting") == "wall":
        return False
    surface, = component["surfaces"]
    if _explicitly_internal_shelf(surface) or any(
            re.search(r"\b(?:open|fixed|stationary) shelf\b|открыт\w* полк\w*|מדף פתוח",
                      normalize_hebrew(obs["source"].get("source_text") or ""), re.I)
            for obs in surface.get("supporting_observations", ()) if obs["role"] == "fixed_open_shelf"):
        return False
    from use_cases.estimation_cb_parts_coverage import planner_owners

    owners = planner_owners(planned.get("planner", {"blocks": []}))
    operating_bays = {owner for face in planned.get("front", {}).get("faces", ())
                      if face["role"] == "pull_out_shelf"
                      for owner in owners.get(f'{face["view_id"]}:{face["candidate_id"]}', ())}
    if not operating_bays:
        return False
    for observation in surface["observations"]:
        source = observation["source"]
        box = source.get("physical_source", {}).get("bbox_crop_1000")
        if not box:
            continue
        vid = source["view_id"]
        for block in geometry.get("blocks", ()):
            if block["block_id"] not in operating_bays:
                continue
            known = block["measurements"]
            width, height = known.get("width", {}), known.get("height", {})
            if (width.get("method") == "printed_dimension"
                    and width.get("view_id") == height.get("view_id") == vid
                    and width.get("axis") == "x" and height.get("axis") == "y"
                    and width.get("bounds_1000") and height.get("bounds_1000")):
                left, right = width["bounds_1000"]
                top, bottom = height["bounds_1000"]
                if left - 10 <= box[0] < box[2] <= right + 10 and top - 10 <= box[1] < box[3] <= bottom + 10:
                    return True
    return False


def compile_components(parts,inventory,analyze,views,geometry,binding):
    from use_cases.estimation_cb_geometry_parts import dimension, is_explicit_solid_wood_note, part, stock
    from use_cases.estimation_requirements import DIRECT_THICKNESS_BASES
    from use_cases.solid_wood import DEFAULT_BUTCHER_BLOCK_THICKNESS_MM, purchased_solid_panel
    for retained in binding["audit"].get("retained_existing_parts", ()):
        owners=list(dict.fromkeys(p["owner_id"] for p in retained["parts"]))
        for finding in inventory["objects"][retained["object_id"]]["source_review_findings"]:
            if finding["source"] in retained["sources"]:
                finding.update(status="assigned",candidate_owner_ids=owners,
                    disposition="existing_typed_shelf_preserved",evidence_role="supporting_context")
    interior_views = _interior_shelf_views(binding["components"])
    for component in binding["components"]:
        oid,role,ident=component["object_id"],component["role"],component["id"]
        obj=parts["objects"][oid];scopes=[*obj["blocks"],*obj["shared_parts"]]
        if role == "fixed_open_shelf" and len(component["surfaces"]) == 1 and _overlaps_operating_shelf_bay(
                component, analyze.get("objects", {}).get(oid, {}), geometry.get("objects", {}).get(oid, {})):
            binding["audit"].setdefault("unresolved_fixed_shelf_candidates", []).append({
                "object_id": oid, "component_id": ident, "reason": "fixed_shelf_in_owned_moving_shelf_bay",
                "observations": deepcopy(component["surfaces"][0].get("supporting_observations", ())),
            })
            continue
        if any(p.get("instance_ref")==ident for s in scopes for p in s["parts"]):continue
        explicitly_internal = role == "fixed_open_shelf" and any(
            _explicitly_internal_shelf(surface) for surface in component["surfaces"])
        internal = (_inside_cabinet_shelf(component, obj, analyze, views, geometry, interior_views, explicitly_internal)
                    if role == "fixed_open_shelf" and interior_views else None)
        target=None
        if role=="worktop":
            if _uses_existing_tabletop(component, scopes, views):
                continue
            worktops=[s for s in obj["shared_parts"] if s.get("role")=="worktop"]
            represented=[p for s in worktops for p in s["parts"] if p["role"]=="shared_worktop" and (
                (p.get("worktop_outline",{}).get("area_basis")=="gross_plan_outline" and p["worktop_outline"].get("surfaces"))
                or all(v.get("mm") is not None for v in p["dimensions"].values()))]
            if represented:continue
            if len(worktops)==1:target=worktops[0]
        measured=[_measure_surface(s,oid,analyze,views,geometry) for s in component["surfaces"]]
        if role == "fixed_open_shelf" and component["id"].startswith("fixed-shelf:"):
            surface, = component["surfaces"]
            for axis, estimate in _leader_shelf_size(component, surface, views, analyze, geometry).items():
                supplied = measured[0].get(axis) or {}
                anchor = supplied.get("normalized_dimension_anchor")
                if anchor and anchor["source_id"] not in estimate["refs"]:
                    binding["audit"].setdefault("rejected", []).append({
                        "reason": "shelf_dimension_belongs_to_a_different_span",
                        "object_id": oid, "component_id": ident, "axis": axis,
                        "source_id": anchor["source_id"],
                    })
                    measured[0][axis] = estimate
                elif not supplied.get("mm"):
                    measured[0][axis] = estimate
        plan_outlines = [_verified_plan_outline(s, oid, dims, views, geometry,
                                               fit_source_dimensions=role == "fixed_open_shelf")
                         for s, dims in zip(component["surfaces"], measured)]
        if role == "worktop" and len(measured) == 1 and not plan_outlines[0]:
            profile = component.get("verified_plan_outline") or _linked_worktop_profile(
                component["surfaces"], oid, views, geometry, analyze, measured)
            if profile:
                from use_cases.estimation_cb_geometry_parts import dimension

                plan_outlines[0] = profile
                for axis in ("length", "width"):
                    previous = measured[0].get(axis, {})
                    if (not previous.get("mm") or previous.get("basis") == "scaled_projection"
                            or (axis == "length" and profile.get("partial_length_reading"))):
                        measured[0][axis] = {
                            **dimension(profile[f"{axis}_mm"], "scaled_projection", profile["source_refs"]),
                            "reason": "Approximate outer extent of the linked continuous plan.",
                        }
        if (role == "worktop" and target is None and not any(plan_outlines)
                and _dresser_case_top(component, obj, analyze.get("understanding", {}).get(oid, {}), measured[0])):
            binding["audit"].setdefault("dresser_case_tops", []).append({
                "object_id": oid, "component_id": ident, "block_id": obj["blocks"][0]["block_id"],
                "reason": "existing_carcass_top",
            })
            continue
        sources=[o["source"] for s in component["surfaces"] for o in s["observations"]]
        stock_requirements=[r for r in analyze.get("understanding",{}).get(oid,{}).get("source_requirements",())
                   if r.get("polarity")=="required" and r.get("scope")!="unresolved" and r["kind"]=="material"
                   and (role=="worktop" and set(r["roles"]) & {"tabletop","shared_worktop"} or role in r["roles"])]
        stock_concepts={concept for r in stock_requirements for concept in r.get("concepts",())}
        purchased_panel = "material.butcher_block" in stock_concepts or any(
            is_explicit_solid_wood_note(text) and purchased_solid_panel(text)
            for req in stock_requirements for text in (req.get("quote", ""), req.get("value", ""))
        )
        provisional = (DEFAULT_BUTCHER_BLOCK_THICKNESS_MM if purchased_panel else
                       30 if role == "worktop" or "material.solid_wood" in stock_concepts else 17)
        thicknesses=[s["thickness"] for s in measured if "thickness" in s]
        thickness=deepcopy(thicknesses[0]) if thicknesses and len({t["mm"] for t in thicknesses})==1 else {**stock(provisional),"policy":VERSION}
        if role in {"worktop", "fixed_open_shelf"} and not (explicitly_internal or internal):
            finalize_surface_dimensions(component, measured, geometry, analyze, views, thickness)
        if role=="worktop":
            resolved=all(all(d.get(k,{}).get("mm") for k in ("length","width")) for d in measured)
            length=dimension(sum(d["length"]["mm"] for d in measured) if resolved else None,"construction_assumption",[ident])
            width=dimension(max(d["width"]["mm"] for d in measured) if resolved else None,"construction_assumption",[ident])
            row=part("shared_worktop",material="source-specified worktop stock",length=length,width=width,thickness=thickness)
            if resolved:
                surfaces=[]
                for s,d,outline in zip(component["surfaces"],measured,plan_outlines):
                    l,w=d["length"]["mm"],d["width"]["mm"]
                    surfaces.append({"id":s["id"],"material_role":"main_worktop","area_m2":round(l*w/1_000_000,6),
                        "polygon_mm":[[0,0],[l,0],[l,w],[0,w]],"coordinate_frame":"surface_local_mm",
                        "dimensions":d,"observations":deepcopy(s["observations"]), **(outline or {})})
                if component.get("separate_elevation_levels") and len(surfaces) > 1 and not any(plan_outlines):
                    profile = _linked_worktop_profile(component["surfaces"], oid, views, geometry, analyze, measured)
                    if profile:
                        surfaces = [{**surfaces[0], **profile, "dimensions": row["dimensions"],
                                     "observations": [o for s in surfaces for o in s["observations"]]}]
                row["worktop_outline"]={"area_basis":"gross_plan_outline","geometry_basis":VERSION,
                    "source_refs":[ident],"surfaces":surfaces,"kitchen_worktop":False}
                if any(s.get("polygon_px") and _nonrectangular_outline(s) for s in surfaces):
                    row["has_freeform_contours"] = True
        else:
            if len(measured) != MAX_SHELF_SURFACES:
                raise ValueError("Accepted shelf/light cannot be transferred: one physical surface is required")
            sizes=measured[0]
            if internal:
                cabinet, length, depth = internal
                if thickness["basis"] not in DIRECT_THICKNESS_BASES:
                    side_stock = next(p["dimensions"]["thickness"] for p in cabinet["parts"] if p["role"] == "carcass_side")
                    thickness = {**side_stock, "reason": "Use the owning cabinet's stock for an unspecified internal shelf."}
                from use_cases.cycle_facts.registry import select_dimension

                choices = {"length": length, "width": depth}
                proofs = dict(component["surfaces"][0]["dimensions"])
                cabinet_depth = next((b["measurements"].get("depth", {})
                                      for b in geometry["objects"][oid]["blocks"]
                                      if b["block_id"] == cabinet["block_id"]), {})
                if proofs.get("width", {}).get("source_quote") and any(
                        source.get("label") == proofs["width"]["source_quote"]
                        for source in cabinet_depth.get("sources", ())):
                    proofs.pop("width")  # An overall cabinet depth does not measure a shelf.
                    sizes.pop("width", None)
                sizes = {axis: select_dimension(surface_proof, fallback)[0]
                         if (surface_proof := proofs.get(axis))
                         else fallback if fallback.get("mm") else sizes.get(axis, fallback)
                         for axis, fallback in choices.items()}
                sizes["thickness"] = thickness
                role = "cabinet_shelf"
            elif explicitly_internal:
                role = "cabinet_shelf"
                sizes = {axis: sizes.get(axis, dimension(None, "unresolved", [ident]))
                         for axis in ("length", "width")}
                sizes["thickness"] = thickness
            elif role=="led_strip_run":sizes={k:v for k,v in sizes.items() if k=="length"}
            else:
                for k in ("length","width"):sizes.setdefault(k,dimension(None,"unresolved",[ident]))
                sizes["thickness"]=thickness
            material = {"led_strip_run": "LED strip standard output", "cabinet_shelf": "carcass sheet stock"}
            row=part(role,material=material.get(role, "visible shelf panel stock"),**sizes)
            if role == "fixed_open_shelf" and plan_outlines[0]:
                row["shelf_outline"] = {"outer": plan_outlines[0]}
                if _nonrectangular_outline(plan_outlines[0]):
                    row["has_freeform_contours"] = True
        row.update(instance_ref=ident,inventory_item_id=target["id"] if target else ident,count_refs=[ident],
                   quantity_basis="one distinct source-observed component",source_component_binding=deepcopy(component),construction_policy=VERSION)
        if role == "fixed_open_shelf" and component.get("quantity"):
            row.update(quantity=component["quantity"], count_refs=component["quantity_refs"],
                       quantity_basis="one counted set of identical source shelves")
        if role == "fixed_open_shelf" and component.get("shelf_mounting") in SHELF_MOUNTING_TYPES:
            mounting = component["shelf_mounting"]
            row["shelf_mounting"] = ("unknown" if mounting == "casework" and
                                     not _casework_supports_shelf(component, analyze, views) else mounting)
        if internal:
            cabinet, _, _ = internal
            scope_id = cabinet["block_id"]
            row["block_id"] = scope_id
            cabinet["parts"].append(row)
            item = next(item for item in inventory["objects"][oid]["items"] if item["id"] == scope_id)
            item["children"].append({"id": ident, "kind": "element", "role": role,
                                     "quantity": row["quantity"], "source_refs": deepcopy(sources), "children": []})
        elif target is not None:
            scope_id=target["id"]
            removed=[p for p in target["parts"] if p["role"]=="shared_worktop"]
            cutouts = {c["id"]: deepcopy(c) for p in removed for c in p.get("worktop_cutouts", ())}
            if cutouts:
                row["worktop_cutouts"] = list(cutouts.values())
            if any(p.get("kitchen_worktop") for p in removed):
                row["kitchen_worktop"] = True
                if row.get("worktop_outline"):
                    row["worktop_outline"]["kitchen_worktop"] = True
            target["superseded_source_placeholders"]=deepcopy(removed)
            target["parts"]=[p for p in target["parts"] if p not in removed]+[row]
        else:
            scope_id=ident
            scope={"id":ident,"role":"lighting" if role=="led_strip_run" else role,"parts":[row],
                   "review":["Source-observed component, with separately bound surface geometry."]}
            obj["shared_parts"].append(scope)
            inventory["objects"][oid]["items"].append({"id":ident,"kind":"element","role":scope["role"],
                "quantity":row["quantity"],"source_refs":deepcopy(sources),"children":[]})
        context_sources=[o["source"] for surface in component["surfaces"] for o in surface.get("supporting_observations",())]
        for observation in inventory["objects"][oid].get("observations", ()):
            if observation["kind"] == "printed_callout" and observation["source"] in context_sources:
                observation.update(status="assigned", candidate_owner_ids=[scope_id],
                                   ownership_basis="leader_target_transferred_to_parts")
        if ident in binding["audit"].get("native_interior_shelf_ids", ()):
            pending = inventory.get("unassigned_source_findings", [])
            located = [finding for finding in pending if finding["source"] in context_sources]
            pending[:] = [finding for finding in pending if finding not in located]
            inventory["objects"][oid]["source_review_findings"].extend(located)
        for finding in inventory["objects"][oid]["source_review_findings"]:
            if finding["source"] in sources or finding["source"] in context_sources:
                owners=list(dict.fromkeys([*(finding.get("candidate_owner_ids") or ()),scope_id]))
                finding.update(status="assigned",candidate_owner_ids=owners,disposition=VERSION,
                               evidence_role="supporting_context" if finding["source"] in context_sources else "physical_owner")
    # A recognized shelf remains a physical unresolved component even if its
    # ownership cannot be proved after the bounded correction. Never erase it
    # from Parts merely because the cabinet recipe itself is priceable.
    for oid,roles in binding["audit"].get("required_roles_by_object",{}).items():
        if "fixed_open_shelf" not in roles:continue
        obj=parts["objects"][oid]
        if any(p["role"] == "fixed_open_shelf" or (p["role"] == "cabinet_shelf" and p.get("source_component_binding"))
               for scope in [*obj["blocks"],*obj["shared_parts"]] for p in scope["parts"]):
            continue
        ident="source-component-pending-"+sha256((oid+":fixed_open_shelf").encode()).hexdigest()[:20]
        unknown=dimension(None,"unresolved",[ident])
        row=part("fixed_open_shelf",material="visible shelf panel stock",length=deepcopy(unknown),width=deepcopy(unknown),thickness=deepcopy(unknown))
        row.update(quantity=None,quantity_pending=True,instance_ref=ident,inventory_item_id=ident,
                   quantity_basis="recognized source feature; physical ownership unresolved",construction_policy=VERSION)
        obj["shared_parts"].append({"id":ident,"role":"fixed_open_shelf","parts":[row],
            "review":["Recognized wall shelf requires physical ownership and dimensions."]})
        inventory["objects"][oid]["items"].append({"id":ident,"kind":"element","role":"fixed_open_shelf",
            "quantity":None,"source_refs":[],"children":[]})
    for obj in parts["objects"].values():obj["source_component_audit"]=deepcopy(binding["audit"])
