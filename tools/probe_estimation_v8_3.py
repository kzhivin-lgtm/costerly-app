"""Experimental Analyze pipeline over source-only Detection and native Islands."""

import argparse
from base64 import b64decode
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from math import hypot, isfinite
import json
from pathlib import Path

import pymupdf
from use_cases.estimation_progress import report_estimation_stage

from PIL import Image, ImageDraw, ImageFont

from tools.estimation_v83_locator import native_locator, raster_locator
from tools.estimation_native_islands import extract_islands
from tools.estimation_native_opening_marks import edge_pull_on_face, edge_pull_outlines, mark_on_face, thin_strokes
from tools.probe_estimation_v7_4_front_evidence import (
    SYSTEM as TYPED_FRONT,
    DIRECT_LABEL_CHECK,
    bind_front_roles,
    execute_request,
    render_caption_image,
    render_stroke_image,
)
from tools.probe_estimation_v7_4_visual_front import bind_island_faces, image_block, prepare
from tools.probe_estimation_v8_native_blocks import (
    ELEVATION_PROJECTIONS, assemble_native_front_blocks, isolated_callout_outline,
)

AXONOMETRIC = "Axonometric view"
PROJECTIONS = ELEVATION_PROJECTIONS | {
    AXONOMETRIC, "Top view", "Section", "Detail", "Render", "Room plan", "Other"
}
# Only Detection types with a specific, corresponding Estimation projection.
DETECTION_PROJECTION_HINTS = {
    "front_elevation": "Front elevation",
    "rear_elevation": "Rear view",
    "side_elevation": "Side view",
    "left_elevation": "Side view",
    "right_elevation": "Side view",
    "plan_view": "Top view",
    "section": "Section",
    "detail": "Detail",
    "isometric_technical": AXONOMETRIC,
}
ISLAND_MAP = """Classify every supplied drawing crop by projection. Axonometric
shows multiple axes in a pictorial view. A top view shows the object from above.
A front elevation displays the operating faces of a cabinet wing. A rear or
side view may display the exterior, or another working elevation of the same
object. Section requires evidence of a cut. Use one supplied exact projection
per Island. Reuse the frozen Detection membership. Its detection_view_kind is
a source hint for the projection; refine it only where the drawing warrants.
Use Other when a projection cannot be established. Based on all Islands of an object, name the object in up to three
words, describe its arrangement briefly, and list a few construction or finish
characteristics. Keep visible evidence separate from uncertainty. Use
Detection's normalized values only if clearly relevant to the named feature.
Express any physical measurement in millimetres. Keep operating-front counts
for the Front stage and assembly dimensions for Geometry. Separate visible
material cues from unconfirmed substrate or finish.
Return JSON only:
{"views":[{"view_id":"...","projection":"...","content":"..."}],"understanding":{"object_id":{"name":"...",
"description":"...","characteristics":["..."]}}}"""
MAX_FINISH_SURFACES = 24
VISIBLE_FINISH = """
For each object, return finish_surfaces with one row per distinguishable visible panel surface.
Use {"role":"...", "view_id":"...", "bbox_crop_1000":[left,top,right,bottom],
"finish":"wood_grain", "finish_group":"...", "evidence":"short visible cue"}.
Use 0–1000 coordinates relative to the clean crop. Locate the visible surface itself.
Finish is wood_grain, plain, unclear or solid_wood. Use unclear when the finish is unreadable.
Base the finish on the surface's visible grain, colour and drawing notes.
Also return wood_grain as an independent list of confirmed roles, using
{"role":"...", "view_id":"...", "finish_group":"...", "material":"veneered_mdf"}.
If a role's wood grain is clear but the box is hard to draw, retain the role evidence.
Leave a role out of wood_grain when parts with that role show different finishes.
Treat a clear wood-grain pattern on a sheet or panel as veneer and choose veneered MDF
as the estimating substrate when the drawing does not specify a different material.
Do not infer solid wood from grain, colour or a species name. Choose "solid_wood" only
if a drawing note explicitly specifies solid wood for that role. For "solid_wood" also
return "source_ref" from manufacturing_sources.source_text and a verbatim "source_quote" naming the role
and solid material. If a note specifies another material, omit that role here.
Use drawings and annotations to identify the surfaces that remain exposed after
installation. A render, when present, is additional evidence. A common exterior
finish also covers exposed fixed panels and cabinet ends unless a more specific
note specifies a different finish. Do not extend it to panels hidden against a
wall, another cabinet or inside the enclosure. Record only the observed
surfaces here. A physical pair of casework sides can share stock downstream
when one side is exposed, unless a specific finish is given for the other.
Plain colour or hatch in isolation does not establish veneer. Report different
surfaces separately even when they share a role. Use the same finish group for
exterior surfaces covered by the same finish requirement or corroborated decor.
Allowed roles: seat_cover (seat or base cover), drawer_front, door_front, lift_up_front,
fixed_panel, frame_cap, frame_side, frame_backing, vertical_rib, tabletop,
tabletop_underlayer (visible lower plate), carcass_side (visible exterior sides).
Use frame_side for a side closing a decorative frame and carcass_side for a side
closing a storage carcass. Use frame_backing for the panel behind rails or ribs;
fixed_panel means a separate closure. Compare the lower cover to the extension
before naming either surface. Each finish group identifies one decor across views.
If one crop shows the same finish on several roles, report each role separately and give
them the same short finish_group. Use different groups for visibly different finishes.
Check the seat or top cover, operating fronts, outer sides and decorative frame separately
against the visible finish characteristics. In characteristics,
state the visible evidence and whether the material is an assumption or explicitly
specified. Parts Geometry uses one stock thickness for compatible panels where the
drawing leaves it open, while preserving explicit dimensions.
Return at most {limit} surfaces per object. Prefer the clearest view when a surface repeats.
Prioritize distinct finishes and visible surfaces where the material would otherwise be unclear.
""".replace("{limit}", str(MAX_FINISH_SURFACES))
WORKTOP_CUTOUTS = """
In each object's Understanding, also return worktop_cutouts (empty if none).
Record one row per visible appliance opening in a worktop. Use a single
clearest Island per object so alternate views cannot count the same opening
twice. An opening has an enclosed boundary on the worktop surface. Exclude
seams, door edges, colour changes and uncut markings. For each opening use
{\"view_id\":\"...\",\"bbox_px\":[left,top,right,bottom],\"fixture\":\"unknown\",
\"surface\":\"main_worktop\"}, with tight pixel bounds on the clean crop.
Fixture is sink, cooktop or unknown. Use sink or cooktop only when the
drawing identifies it. Surface is main_worktop, contrasting_end or unknown.
Do not infer dimensions or request any area deduction.
"""
REVIEW = """Review only the listed exact native contours. For each, decide
whether it is an operating front, fixed side, open shelf, frame, or space.
Compare plan, clean elevations and axonometric. A tall profile on an elevation
that faces a different wing can be the side of a cabinet with its actual
fronts on the other elevation. Identify the visual sign that supports movement.
On an elevated row, a short wide closed panel can lift up, but a tall front
cannot be identified as lift-up from its location. A stack of horizontal
moving panels can be drawers. Distinguish an open shelf interior from a closed
front and distinguish a vertical door from a side or an end filler. Check
each bounded face for its own edge pull and opening strokes. Paired diagonal
strokes can form a chevron on one leaf or an X over two neighboring leaves.
Keep a narrow dimensioned closure separate from the full-width moving leaf
next to it. Use
unresolved_front when evidence conflicts. Return exactly one decision per
supplied ID and no other contours. Use at most five words of visual evidence
per decision. Identify a worktop separately when visible."""
REVIEW_ROLES = ("hinged_door", "lift_up", "drawer", "mirror", "fixed_surface",
                "fixed_open_shelf", "unresolved_front", "external_context", "opening", "duplicate")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def payload(value):
    return {"type": "text", "text": json.dumps(value, ensure_ascii=False, separators=(",", ":"))}


def provider_request(system, content, *, model="claude-sonnet-4-6", max_tokens=4000):
    return {"model": model, "max_tokens": max_tokens, "thinking": {"type": "disabled"},
            "output_config": {"effort": "medium"}, "system": system,
            "messages": [{"role": "user", "content": content}]}


def provider(output, source_hash, *, resume=False):
    def invoke(stage, request, validate):
        path = output / f"{stage}.json"
        if not (resume and path.exists()):
            execute_request(request, path, bind=validate, source_hash=source_hash)
        else:
            saved = read_json(path)
            if saved["provider_request"] != request or saved["source_request_sha256"] != source_hash:
                raise ValueError(f"{stage}: cannot resume a different request")
        result = read_json(path)
        if resume and "model_readings" in result and result.get("stop_reason") == "end_turn":
            return validate(result["model_readings"])
        if "bound_fronts" not in result:
            raise RuntimeError(f"{stage}: {result.get('error', 'missing provider result')}")
        return result["bound_fronts"]
    return invoke


def island_content(request, views):
    content = request["messages"][0]["content"]
    result = {}
    for vid in views:
        index = next(i for i, block in enumerate(content)
                     if block.get("text", "").startswith(f"{vid}: clean crop"))
        mapped = content[index + 2:index + 4]
        result[vid] = content[index:index + 2]
        if mapped and mapped[0].get("text", "").startswith(f"{vid}: same crop"):
            result[vid].extend(mapped)
    return result


def classify_islands(invoke, views, images, detection, *, include_worktop_cutouts=False, inputs=()):
    by_object = {}
    for vid, view in views.items():
        by_object.setdefault(view["object_id"], []).append(vid)
    context = {"objects": by_object, "projections": sorted(PROJECTIONS),
               "detection": {k: v for k, v in detection.items() if k != "cycle_facts"}}
    hints = {
        (obj["object_id"], island["island_id"]): DETECTION_PROJECTION_HINTS.get(island.get("detection_view_kind"))
        for obj in detection.get("objects", ()) for island in obj.get("islands", ())
    }
    from use_cases.estimation_requirements import source_ledger, context_for_sources, bind_understanding, requirement_prompt
    ledger = source_ledger(inputs, by_object)
    source_aliases = {obj["object_id"]: obj.get("source_fact_mapping", {}) for obj in detection.get("objects", ())}
    context["manufacturing_sources"] = context_for_sources(ledger)
    notes = {oid: {ref: text.splitlines() for ref, text in blocks.items()} for oid, blocks in ledger.items()}
    from use_cases.estimation_cb_geometry_parts import (
        SOLID_WOOD, VENEERED_MDF, VISIBLE_GRAIN_ROLES, is_explicit_solid_wood_note,
    )
    content = [payload(context)]
    for vid in images:
        content.extend(images[vid][:2])

    def bind(raw):
        from tools.estimation_understanding_contract import canonical_projection, unpack_views
        raw = unpack_views(raw, views, PROJECTIONS)
        supplied_projections = raw["islands"]
        supplied_understanding = raw["understanding"]
        if (not isinstance(supplied_projections, dict) or not isinstance(supplied_understanding, dict)
                or supplied_projections.keys() - views.keys() or supplied_understanding.keys() - by_object.keys()):
            raise ValueError("Island Map contains invalid or foreign object or view identities")
        projections = {}
        issues = {}
        for vid, view in views.items():
            try:
                projections[vid] = canonical_projection(supplied_projections.get(vid), PROJECTIONS)
            except (ValueError, TypeError):
                projections[vid] = hints.get((view["object_id"], vid)) or "Other"
            if projections[vid] == "Other":
                issues.setdefault(view["object_id"], []).append({
                    "reason": "projection_unresolved", "view_id": vid,
                })
        for oid in by_object:
            if not isinstance(supplied_understanding.get(oid), dict):
                supplied_understanding[oid] = {"name": "", "description": "", "characteristics": []}
                issues.setdefault(oid, []).append({"reason": "object_understanding_unresolved"})
        raw["islands"] = projections
        if issues:
            raw["understanding_issues"] = issues
        bind_understanding(supplied_understanding, ledger, source_aliases=source_aliases)
        if include_worktop_cutouts:
            for oid, understanding in raw["understanding"].items():
                if "finish_surfaces" in understanding:
                    supplied = understanding["finish_surfaces"]
                    understanding["finish_surfaces"] = bind_finish_surfaces(
                        supplied, {vid: views[vid] for vid in by_object[oid]},
                        VISIBLE_GRAIN_ROLES, notes.get(oid, {}),
                        is_explicit_solid_wood_note,
                    )
                    understanding["finish_surface_audit"] = {
                        "supplied": len(supplied), "accepted": len(understanding["finish_surfaces"]),
                        "limit": MAX_FINISH_SURFACES,
                    }
                if "wood_grain" not in understanding:
                    continue
                cues = understanding["wood_grain"]
                accepted = []
                for cue in cues if isinstance(cues, list) else ():
                    if (not isinstance(cue, dict) or not isinstance(cue.get("role"), str)
                            or cue["role"] not in VISIBLE_GRAIN_ROLES or cue.get("view_id") not in by_object[oid]
                            or not isinstance(cue.get("finish_group", ""), str)
                            or cue.get("material", VENEERED_MDF) not in (VENEERED_MDF, SOLID_WOOD)):
                        continue
                    bound = {key: cue[key] for key in ("role", "view_id", "finish_group", "material") if key in cue}
                    if cue.get("material") == SOLID_WOOD:
                        ref, quote = cue.get("source_ref"), cue.get("source_quote")
                        if (not isinstance(ref, str) or not isinstance(quote, str) or not is_explicit_solid_wood_note(quote)
                                or quote.strip() not in notes.get(oid, {}).get(ref, ())):
                            continue
                        bound["solid_wood_note"] = {"ref": ref, "text": quote.strip()}
                    accepted.append(bound)
                understanding["wood_grain"] = accepted
        return raw

    system = ISLAND_MAP + WORKTOP_CUTOUTS + VISIBLE_FINISH if include_worktop_cutouts else ISLAND_MAP
    if include_worktop_cutouts:
        from tools.estimation_horizontal_instructions import horizontal_instructions
        system += horizontal_instructions()
        system += """
For wall_hung_casework return the outer front bounds of each clearly wall-suspended
cabinet or continuous run in the matching elevation crop, [left,top,right,bottom]
on 0..1000. Include upper kitchen units and floating drawer cabinets. A clear gap
above the counter or floor with no legs or support, or an explicit mounting note,
must identify that body. Use linked views to check support. Give the specific cue
in evidence. Exclude shelves, rods, detached detail views, supported or stacked
units and uncertain supports. Missing floor in a cropped image alone proves nothing.
Check the complete render for a visible strip of empty space below the cabinet
down to the floor. If no feet, supporting panels or lower cabinet carry that body,
match its drawer/door grid to the front elevation and return the ELEVATION box.
The elevation alone may omit the surrounding room. Ignore adjacent bathroom mirrors
and other contextual fixtures outside the named niche.
Return [] if none. Never repeat a cabinet per door or drawer.
"""
    from tools.estimation_view_roles import CONTENT_PROMPT
    system += CONTENT_PROMPT
    system += requirement_prompt(include_schema=False)
    max_tokens = min(5000 + 3000 * len(by_object), 24000) if include_worktop_cutouts else 5000
    from agents.anthropic_adapter import strip_schema_for_claude
    from tools.estimation_understanding_contract import response_schema
    request = provider_request(system, content, max_tokens=max_tokens)
    request["output_config"]["format"] = {"type":"json_schema", "schema":strip_schema_for_claude(
        response_schema(views, by_object, PROJECTIONS, VISIBLE_GRAIN_ROLES, MAX_FINISH_SURFACES,
                        finishes=include_worktop_cutouts, view_content=True))}
    return invoke("island-map", request, bind)


def bind_finish_surfaces(rows, views, roles, notes, solid_wood_note):
    if not isinstance(rows, list) or len(rows) > MAX_FINISH_SURFACES:
        raise ValueError(f"Understanding must return at most {MAX_FINISH_SURFACES} finish surfaces per object")
    accepted = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        view_id, role, finish, box = (row.get(field) for field in ("view_id", "role", "finish", "bbox_crop_1000"))
        if (not isinstance(view_id, str) or view_id not in views or not isinstance(role, str) or role not in roles
                or finish not in ("wood_grain", "plain", "unclear", "solid_wood")
                or not isinstance(box, list) or len(box) != 4
                or not all(type(v) in (int, float) and isfinite(v) and 0 <= v <= 1000 for v in box)
                or box[0] >= box[2] or box[1] >= box[3]):
            continue
        group, evidence = row.get("finish_group", ""), row.get("evidence")
        if not isinstance(group, str) or not isinstance(evidence, str) or not evidence.strip():
            continue
        bound = {"view_id": view_id, "role": role, "finish": finish, "bbox_crop_1000": box,
                 "evidence": evidence, "finish_group": group}
        view = views[view_id]
        if view.get("width") and view.get("height"):
            candidates = [candidate["id"] for candidate in view.get("candidates", ())
                          if _finish_surface_matches(box, candidate["bbox"], view["width"], view["height"])]
            if len(candidates) == 1:
                bound["contour_ref"] = f"{view_id}:{candidates[0]}"
        if finish == "solid_wood":
            ref, quote = row.get("source_ref"), row.get("source_quote")
            if (not isinstance(ref, str) or not isinstance(quote, str) or not solid_wood_note(quote)
                    or quote.strip() not in notes.get(ref, ())):
                continue
            bound["solid_wood_note"] = {"ref": ref, "text": quote.strip()}
        accepted.append(bound)
    return accepted


def _finish_surface_matches(box, candidate, width, height):
    x0, y0, x1, y1 = box
    l, t, r, b = (1000 * value / axis for value, axis in zip(candidate, (width, height, width, height), strict=True))
    intersection = max(0, min(r, x1) - max(l, x0)) * max(0, min(b, y1) - max(t, y0))
    union = (r - l) * (b - t) + (x1 - x0) * (y1 - y0) - intersection
    return union > 0 and intersection / union >= .65


def bind_wall_hung_casework(plan, views, oid, regions):
    """Map wall-supported runs to their existing physical blocks, once per block."""
    from use_cases.estimation_node_contract import CASEWORK_BASES

    if not isinstance(regions, list):
        return
    supported = {bid for item in plan.get("object_parts", ()) if item.get("role") == "plinth"
                 for bid in item.get("attached_block_ids", ())}
    for region in regions:
        if not isinstance(region, dict):
            continue
        vid, box, evidence = (region.get(k) for k in ("view_id", "bbox_crop_1000", "evidence"))
        if (not isinstance(vid, str) or views.get(vid, {}).get("object_id") != oid
                or not isinstance(evidence, str) or not evidence.strip()
                or not isinstance(box, list) or len(box) != 4
                or not all(type(v) in (int, float) and isfinite(v) and 0 <= v <= 1000 for v in box)
                or box[0] >= box[2] or box[1] >= box[3]):
            continue
        view = views[vid]
        for block in plan["blocks"]:
            if (block["basis"] not in CASEWORK_BASES or block["basis"] == "mirror_upright"
                    or block["id"] in supported or block.get("supported_top") or block.get("wall_mount")):
                continue
            appearances = block.get("appearances", ())
            if isinstance(appearances, dict):
                from tools.probe_cb_block_boundaries import envelope
                ids = set(appearances.get(vid, ()))
                bounds = [c["bbox"] for c in view.get("candidates", ()) if c["id"] in ids]
                if not ids or len(bounds) != len(ids):
                    continue
                appearances = [{"view_id": vid, "bbox": envelope(bounds)}]
            for appearance in appearances:
                if appearance.get("view_id") != vid or not appearance.get("bbox"):
                    continue
                # A run may span multiple cabinets. Clip it to this block's
                # horizontal extent, retaining the vertical overlap test.
                x0, _, x1, _ = appearance["bbox"]
                clipped = [max(box[0], 1000*x0/view["width"]), box[1],
                           min(box[2], 1000*x1/view["width"]), box[3]]
                if clipped[0] < clipped[2] and _finish_surface_matches(
                        clipped, appearance["bbox"], view["width"], view["height"]):
                    block["wall_mount"] = {"view_id": vid, "bbox_crop_1000": box, "evidence": evidence}
                    break


def write_finish_overlays(understanding, images, output):
    by_view = {}
    for obj in understanding.values():
        for surface in obj.get("finish_surfaces", ()):
            by_view.setdefault(surface["view_id"], []).append(surface)
    if not by_view:
        return
    folder = output / "finish-overlays"
    folder.mkdir(exist_ok=True)
    colours = {"wood_grain": "#8051b1", "plain": "#167083", "unclear": "#ae5d16", "solid_wood": "#65792d"}
    legend = {}
    for view_id, surfaces in by_view.items():
        crop = Image.open(BytesIO(b64decode(images[view_id][1]["source"]["data"]))).convert("RGB")
        draw = ImageDraw.Draw(crop)
        for index, surface in enumerate(surfaces, 1):
            coords = tuple(round(value * (crop.width if axis % 2 == 0 else crop.height) / 1000)
                           for axis, value in enumerate(surface["bbox_crop_1000"]))
            colour = colours[surface["finish"]]
            draw.rectangle(coords, outline=colour, width=max(2, crop.width // 350))
            draw.text((coords[0] + 3, coords[1] + 3), str(index), fill="white", stroke_width=2, stroke_fill=colour)
        crop.save(folder / f"{view_id}.png")
        legend[view_id] = [{"label": index, **surface} for index, surface in enumerate(surfaces, 1)]
    (folder / "legend.json").write_text(json.dumps(legend, ensure_ascii=False, indent=2) + "\n")


def bind_source_front(raw, frames):
    """Normalize an explicit origin-and-size pixel box without changing native bindings."""
    records = []
    for row in raw["faces"]:
        box = row.get("bbox_px")
        if isinstance(box, dict):
            if set(box) == {"x", "y", "w", "h"} and all(type(v) in (int, float) for v in box.values()):
                x, y, width, height = (box[key] for key in ("x", "y", "w", "h"))
                box = [x, y, x + width, y + height]
            else:
                box = None
        records.append({**row, "bbox_px": box})
    return bind_island_faces({**raw, "faces": records}, frames)


def run_initial(geometry, key, source, output, *, resume=False, request_provider=None, component_pdf=None):
    audit_path = geometry / "estimation-offline-all-islands-evidence.json"
    views = {row["view_id"]: row for row in read_json(audit_path)["documents"][key]}
    request, frames, source_hash = prepare(geometry, key, source_review=True)
    images = island_content(request, views)
    invoke = request_provider or provider(output, source_hash, resume=resume)
    with ThreadPoolExecutor(max_workers=3) as pool:
        map_call = pool.submit(classify_islands, invoke, views, images, source["detection_context"],
                               include_worktop_cutouts=component_pdf is not None, inputs=source.get("inputs", ()))
        front_objects = {view["object_id"] for view in views.values()} - {
            view["object_id"] for view in views.values() if view["arrows"] and oblique_evidence(view)
        }
        front_call = (pool.submit(invoke, "front", request, lambda raw: bind_source_front(raw, frames))
                      if front_objects else None)
        component_call = None
        page_review_calls = []
        if component_pdf is not None:
            from tools.estimation_v9_source_review import read_front_components, submit_original_sheet_reviews

            captions = {}
            with pymupdf.open(component_pdf) as pdf:
                for vid, view in views.items():
                    leaders = {ident: leader for ident, leader in leader_packet(view).items()
                               if len(leader["tips"]) >= 2 or any(
                                   all(abs(a - b) > 3 for a, b in zip(leader["root_px"], tip["xy_px"]))
                                   for tip in leader["tips"])}
                    if leaders and (caption := render_caption_image(pdf[view["page"] - 1], view, leaders)):
                        captions[vid] = caption, leaders
            component_call = pool.submit(read_front_components, invoke, views, images, provider_request, payload,
                                         captions=captions, image_block=image_block)
            with pymupdf.open(component_pdf) as pdf:
                page_review_calls = submit_original_sheet_reviews(
                    pdf, invoke, provider_request, payload, image_block, executor=pool,
                )
        try:
            island_map = map_call.result()
        except Exception:
            for future in page_review_calls:
                future.cancel()
            raise
        try:
            front = front_call.result()["faces"] if front_call else []
        except (RuntimeError, ValueError):
            front = []
            issues = island_map.setdefault("understanding_issues", {})
            for oid in sorted(front_objects):
                issues.setdefault(oid, []).append({"reason": "front_proposal_unavailable"})
        observations, review = None, None
        if component_call:
            try:
                observations = component_call.result()
                review = {"status": "reviewed", "finding_count": len(observations)}
            except (RuntimeError, ValueError) as exc:
                observations = []
                review = {"status": "review_failed", "error": str(exc)}
        page_reviews = [future.result() for future in page_review_calls]
    return views, frames, images, invoke, island_map, front, source_hash, observations, review, page_reviews


EXPLICIT_FRONT = """Read the actual printed callouts and their leaders on this
furniture drawing. List only physically indicated drawers, pull-out shelves
and mirrors. Follow each relevant callout to all its own arrow tips. The
supplied leader candidates are neutral and may include unrelated labels.
Identify which contour actually belongs to the named item. A mirror may also
be identified from a direct printed label inside the face. Exclude any item
if you cannot connect it to its specific printed label. Use the clean image
and its matching C IDs. Return independent exact contour IDs and no count.
Return JSON only:
{"faces":[{"view_id":"the supplied view ID","candidate_id":"Cxx","bbox_px":null,
"role":"drawer | pull_out_shelf | mirror","evidence":"printed label and arrow or direct label"}]}"""


def structural_front(views, projections, front, detection, *, frame_pairs, supported_tops=None):
    """Keep repeated frame cells and a supported extension's side profile out of Front."""
    from tools.probe_cb_block_boundaries import (
        box_area, drawer_frame, encloses, supported_extensions,
    )
    from tools.probe_estimation_v8_grounded_front import linked_support_faces

    fixed = {(appearance["view_id"], cid) for pair in frame_pairs for appearance in pair
             for cid in (*appearance["opening_contours"], appearance["frame"])}

    banks = {vid: frame for vid, view in views.items() if (frame := drawer_frame(view, front))}
    drawer_objects = {views[vid]["object_id"] for vid in banks}
    for obj in detection["objects"]:
        own = {vid: view for vid, view in views.items() if view["object_id"] == obj["object_id"]}
        extensions = (supported_tops or {}).get(obj["object_id"])
        legs = linked_support_faces(own, projections, obj["accepted_observations"],
                                    extensions=extensions, frame_pairs=frame_pairs)
        if not legs:
            continue
        leg_view = legs[0]["view_id"]
        opposite = {b["view_id"] if a["view_id"] == leg_view else a["view_id"]
                    for a, b in frame_pairs if leg_view in (a["view_id"], b["view_id"])}
        if not (opposite & banks.keys()):
            continue
        under = min(row["bbox_px"][1] for row in legs)
        floor = max(row["bbox_px"][3] for row in legs)
        leg_ids = {row["candidate_id"] for row in legs}
        for candidate in own[leg_view]["candidates"]:
            x0, y0, x1, y1 = candidate["bbox"]
            if (candidate["id"] not in leg_ids and y0 >= under - .1 * (floor - under)
                    and y1 <= floor + 2 and y1 - y0 >= .5 * (floor - under)
                    and any(min(abs(x0 - row["bbox_px"][2]), abs(x1 - row["bbox_px"][0])) <= 2
                            for row in legs)):
                fixed.add((leg_view, candidate["id"]))

    fronts_by_view = {}
    operating = {"hinged_door", "drawer", "lift_up", "pull_out_shelf"}
    for vid, view in views.items():
        if projections[vid] not in ELEVATION_PROJECTIONS:
            continue
        operating_ids = {row["candidate_id"] for row in front if row["view_id"] == vid and row["role"] in operating}
        fronts = [row for row in view["candidates"] if row["id"] in operating_ids and (vid, row["id"]) not in fixed]
        fronts_by_view[vid] = fronts
        fixed.update((vid, row["id"]) for row in view["candidates"]
                     if row["area"] <= .55 * box_area(row["bbox"]) and
                     sum(encloses(row["bbox"], candidate["bbox"]) for candidate in fronts) >= 2)
    native_front_objects = {views[vid]["object_id"] for vid, rows in fronts_by_view.items() if len(rows) >= 2}
    for vid, view in views.items():
        if projections[vid] != "Side view" or view["object_id"] not in drawer_objects:
            continue
        for ext in supported_extensions(view):
            side = next(row for row in view["candidates"] if row["id"] == ext["attached_side"])["bbox"]
            fixed.update((vid, row["id"]) for row in view["candidates"]
                         if abs(row["bbox"][2] - side[2]) <= 2 and abs(row["bbox"][1] - side[3]) <= 2
                         and row["bbox"][0] >= side[0] - 2)
    retained, audit = [], []
    for row in front:
        key = (row["view_id"], row["candidate_id"])
        if key in fixed and row["role"] != "support_leg":
            audit.append({**row, "reason": "native matched frame bay or side projection of the drawer assembly"})
        elif (projections[row["view_id"]] == AXONOMETRIC
              and views[row["view_id"]]["object_id"] in native_front_objects):
            audit.append({**row, "comparison_only": True, "reason": "pictorial appearance only; use native operating faces on linked elevations"})
        else:
            retained.append(row)
    return retained, audit


def frame_opening_evidence(pdf, views, projections, component_observations):
    from tools.probe_cb_block_boundaries import framed_panel_appearances
    from use_cases.estimation_v9_inventory import _overlap, page_box

    protected = set()
    for vid, view in views.items():
        if (projections[vid] not in ELEVATION_PROJECTIONS | {"Detail"}
                or not framed_panel_appearances(view)):
            continue
        _, strokes = thin_strokes(pdf[view["page"] - 1], view)
        protected.update((vid, row["id"]) for row in view["candidates"] if mark_on_face(row, strokes))
        protected.update((vid, cid) for mark in view.get("x_marks", ()) for cid in mark["leaf_candidates"])
        for finding in component_observations or ():
            source = finding["source"]
            if source["view_id"] != vid or not source.get("bbox_normalized"):
                continue
            if finding["role"] in {"door_with_pull", "door_without_handle"}:
                matches = [row["id"] for row in view["candidates"] if _overlap(
                    source["bbox_normalized"], page_box(row["bbox"], view, size=(view["width"], view["height"]))) >= .65]
                if len(matches) == 1 and (finding["role"] == "door_with_pull" or any(
                        set(tip["contours"]) == set(matches) for tip in source.get("tips", ()))):
                    protected.add((vid, matches[0]))
    return protected


def corroborate_supported_tops(pdf, views, projections, front, detection):
    from tools.estimation_block_geometry import source_printed_spans
    from tools.probe_cb_block_boundaries import drawer_frame, supported_extensions, supported_top_witnesses

    result = {}
    for obj in detection["objects"]:
        oid = obj["object_id"]
        own = {vid: view for vid, view in views.items() if view["object_id"] == oid}
        local = {vid: projections[vid] for vid in own}
        direct = supported_top_witnesses(own, local, front, obj["accepted_observations"], {})
        if direct:
            if len(direct) == 1:
                result[oid] = direct
            continue
        if (not any(local[vid] == "Side view" and supported_extensions(view) for vid, view in own.items())
                or not any(local[vid] in ELEVATION_PROJECTIONS and drawer_frame(view, front)
                           for vid, view in own.items())
                or not any(kind == "Top view" for kind in local.values())):
            continue
        measurable = {vid: view for vid, view in own.items()
                      if local[vid] in ELEVATION_PROJECTIONS | {"Top view"}}
        printed = source_printed_spans(pdf, measurable, obj)
        matches = supported_top_witnesses(own, local, front, obj["accepted_observations"], printed)
        if matches:
            result[oid] = matches
    return result


def stack_and_profiles(views, projections, detection, front):
    """Anchor competing orthographic profiles to a plan-matched column."""
    from tools.probe_cb_block_boundaries import (
        ORTHOGRAPHIC_PLAN_LINK_TYPES, axis_overlap, front_positions, plan_span_matches, rectangular,
    )

    protected, corrections = set(), []
    rows = {(row["view_id"], row["candidate_id"]): row for row in front}
    for obj in detection["objects"]:
        for relation in obj["accepted_observations"]:
            if relation["evidence_type"] not in ORTHOGRAPHIC_PLAN_LINK_TYPES:
                continue
            first, second = relation["group_id_a"], relation["group_id_b"]
            for plan, elevation in ((first, second), (second, first)):
                if projections.get(plan) != "Top view" or projections.get(elevation) not in ELEVATION_PROJECTIONS:
                    continue
                if not views[plan]["candidates"]:
                    continue
                source = views[elevation]["candidates"]
                panel_rows = [row for row in source if rectangular(row) and
                              .20 <= (row["bbox"][3] - row["bbox"][1]) / (row["bbox"][2] - row["bbox"][0]) <= 2.6]
                for position in front_positions(panel_rows):
                    x0, y0, x1, y1 = position["bbox"]
                    members = [r["id"] for r in position["faces"]]
                    if (len(members) < 3 or y1 - y0 < 2.5 * (x1 - x0)
                            or not plan_span_matches(position["bbox"], views[elevation], views[plan])
                            or sum(rows.get((elevation, ident), {}).get("role") == "drawer" for ident in members) < 2):
                        continue
                    protected.update((elevation, ident) for ident in members)
                    for panel in position["faces"]:
                        ident = panel["id"]
                        role = rows.get((elevation, ident), {}).get("role")
                        left, top, right, bottom = panel["bbox"]
                        if role == "unresolved_front" and bottom - top >= .95 * (right - left):
                            corrections.append({
                                "view_id": elevation, "candidate_id": ident, "role": "hinged_door",
                                "evidence": "operating panel in a plan-matched column; hinged is inferred from its "
                                            "closed tall face and alignment with adjacent cabinet fronts",
                                "role_basis": "inferred hinge type; no opening hardware mark",
                            })
                    for vid, view in views.items():
                        if (view["object_id"] != obj["object_id"] or vid == elevation
                                or projections[vid] not in ELEVATION_PROJECTIONS):
                            continue
                        profiles = sorted((r for r in view["candidates"]
                                           if r["bbox"][3] - r["bbox"][1] >= .85 * (y1 - y0) * view["height"] / views[elevation]["height"]
                                           and r["bbox"][3] - r["bbox"][1] >= 4 * (r["bbox"][2] - r["bbox"][0])),
                                          key=lambda r: r["bbox"][0])
                        for a, b in zip(profiles, profiles[1:]):
                            ab, bb = a["bbox"], b["bbox"]
                            if abs(ab[2] - bb[0]) > 3 or axis_overlap(ab, bb, 1) < .97:
                                continue
                            wide, narrow = sorted((a, b), key=lambda r: r["bbox"][0] - r["bbox"][2])
                            if wide["bbox"][2] - wide["bbox"][0] < 1.5 * (narrow["bbox"][2] - narrow["bbox"][0]):
                                continue
                            corrections.extend([
                                {"view_id": vid, "candidate_id": wide["id"], "role": "fixed_surface",
                                 "evidence": "wide matching-height secondary profile of a plan-linked primary stack"},
                                {"view_id": vid, "candidate_id": narrow["id"], "role": "unresolved_front",
                                 "evidence": "narrow adjacent profile with no separate opening evidence"},
                            ])
    return protected, corrections


def review_elevations(invoke, views, frames, images, projections, front, protected, corrections, *,
                      audit, panel_tiles=None, native_motion=None, fixed_sources=None):
    from tools.probe_estimation_v8_grounded_front import validate_elevation_motion

    native_motion = native_motion or {}
    fixed_sources = fixed_sources or {}
    candidates, content, direct = [], [], []
    covered = {(row["view_id"], row["candidate_id"]) for row in corrections} | protected
    for vid in views:
        if projections[vid] in ELEVATION_PROJECTIONS:
            faces = [row for row in front if row["view_id"] == vid and row["candidate_id"]
                     and row["role"] in {"hinged_door", "unresolved_front", "lift_up"}
                     and (vid, row["candidate_id"]) not in covered]
            for face in faces:
                key = vid, face["candidate_id"]
                fixed = fixed_sources.get(key)
                native = native_motion.get(key)
                # No second vote on an uncontradicted reading. Missing marks
                # are not evidence that a physical leaf is fixed.
                if fixed and (native or face["role"] in {"hinged_door", "lift_up"}):
                    candidates.append(face)
                elif fixed or native:
                    decision = validate_elevation_motion(face, {}, native, fixed)
                    if decision:
                        direct.append({"view_id": vid, "candidate_id": key[1], **decision})
    if not candidates:
        return direct + corrections, []
    keys = {(face["view_id"], face["candidate_id"]) for face in candidates}
    by_id = {f"{vid}:{cid}": (vid, cid) for vid, cid in sorted(keys)}
    candidate_views = {vid for vid, _ in keys}
    object_ids = {views[vid]["object_id"] for vid in candidate_views}
    for vid, view in views.items():
        if view["object_id"] in object_ids:
            content.extend(images[vid] if vid in candidate_views else images[vid][:2])
    from tools.probe_estimation_v7_4_visual_front import image_block

    for (vid, cid), tile in (panel_tiles or {}).items():
        if (vid, cid) in keys:
            content.extend([{"type": "text", "text": f"{vid}:{cid}: exact contour interior. "
                             "Inspect this panel's own handle and opening strokes here."}, image_block(tile)])
    content.append(payload({"review_candidates": [
        {"id": f'{face["view_id"]}:{face["candidate_id"]}', "bbox_px": face["bbox_px"],
         "front_role": face["role"],
         "fixed_note": fixed_sources[(face["view_id"], face["candidate_id"])].get("source_text"),
         "owned_native_evidence": native_motion.get((face["view_id"], face["candidate_id"]))}
        for face in candidates
    ]}))

    evidence_kinds = ("own_pull", "own_opening_mark", "open_leaf", "local_opening_note", "local_fixed_note",
                      "fixed_attachment", "shared_mark", "undetermined")
    decision = {"id": {"type": "string", "enum": list(by_id)},
                "role": {"type": "string", "enum": list(REVIEW_ROLES)},
                "opening_evidence": {"type": "string", "enum": list(evidence_kinds)},
                "evidence": {"type": "string"}}
    fields = {"review": {"type": "array", "items": {
        "type": "object", "properties": decision, "required": list(decision), "additionalProperties": False}},
        "worktop_view_id": {"anyOf": [{"type": "string", "enum": sorted(
            vid for vid, view in views.items() if view["object_id"] in object_ids)}, {"type": "null"}]}}
    params = provider_request(REVIEW + "\nfixed_surface means a physical furniture panel with no opening motion. It remains manufactured. "
                              "Use external_context for a room wall, gypsum or other building fabric; opening for a void; "
                              "duplicate only for an already identified appearance of the same physical feature. "
                              "A diagonal annotation or missing hinge is not a reason to discard a furniture panel. "
                              "An X crossing a seam is shared_mark unless another cue localizes operation to this leaf. "
                              "A label of cabinet section or depth does not prove motion or fixed construction. "
                              "Use own_pull only for a separate opening fitting within this contour. "
                              "Use own_opening_mark only for a complete symbol attributable to this leaf. "
                              "Use local_opening_note or local_fixed_note only when its text establishes the state "
                              "and its placement or leader binds it to this contour. Use unresolved_front with "
                              "shared_mark or undetermined if a physical face lacks local motion or fixed evidence.",
                              content, max_tokens=min(8000, max(700, 85 * len(by_id) + 150)))
    params["output_config"]["format"] = {"type": "json_schema", "schema": {
        "type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}}

    def bind(raw):
        if not isinstance(raw.get("review"), list):
            raise ValueError("Front role review must return a list")
        rows = [row for row in raw["review"] if isinstance(row, dict) and isinstance(row.get("id"), str)]
        counts = Counter(row["id"] for row in rows)
        accepted = []
        for row in rows:
            ident = row["id"]
            if (ident in by_id and counts[ident] == 1 and row.get("role") in REVIEW_ROLES
                    and isinstance(row.get("evidence"), str) and row["evidence"].strip()):
                view_id, candidate_id = by_id[ident]
                claim = row.get("opening_evidence")
                accepted.append({"view_id": view_id, "candidate_id": candidate_id,
                                 "role": row["role"], "evidence": row["evidence"],
                                 "opening_evidence": claim if claim in evidence_kinds else None})
        vid = raw.get("worktop_view_id")
        return accepted, vid if isinstance(vid, str) and vid in frames and views[vid]["object_id"] in object_ids else None

    failure = None
    try:
        reviewed, vid = invoke("front-role-review", params, bind)
    except (RuntimeError, ValueError) as exc:
        failure = getattr(exc, "reason", type(exc).__name__)
        reviewed, vid = [], None
    features = ([{"role": "worktop", "id": "worktop", "view_id": vid,
                  "quantity": 1, "status": "recognized, full outline unresolved"}] if vid else [])
    by_key = {(row["view_id"], row["candidate_id"]): row for row in reviewed}
    decisions = []
    for face in candidates:
        key = face["view_id"], face["candidate_id"]
        proposed = by_key.get(key)
        trace = dict(view_id=key[0], candidate_id=key[1], conflict="opening_vs_fixed_note",
                     original_role=face["role"], proposed_role=(proposed or {}).get("role"))
        if not proposed:
            # A missing or malformed response has no authority to change a face.
            audit.append(dict(trace, reason="front_role_review_pending", retained_role=face["role"],
                              error=failure or "missing_or_invalid_decision"))
            continue
        decision = validate_elevation_motion(face, proposed, native_motion.get(key), fixed_sources[key])
        pending = decision["role"] == "unresolved_front"
        audit.append(dict(trace, reason="front_role_review_pending" if pending else "front_role_review_resolved",
                          retained_role=decision["role"], motion_basis=decision["motion_basis"]))
        decisions.append({"view_id": key[0], "candidate_id": key[1], **decision})
    return direct + decisions + corrections, features


def leader_packet(view):
    return {f"A{i:02}": {"root_px": list(map(round, row["root"])), "tips": [
        {"xy_px": list(map(round, tip["xy"])), "root_px": list(row["root"]), "contours": tip["hits"],
         **({"binding_basis": tip["binding_basis"], "contact_contours": tip["contact_hits"],
             "interior_contours": tip["interior_hits"]} if "binding_basis" in tip else {})}
        for tip in row["tips"]
    ]} for i, row in enumerate(view["arrows"], 1)}


def typed_map(view, clean, leaders):
    with Image.open(BytesIO(clean)) as source:
        image = source.convert("RGB")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=15)
    used = set()
    for face in sorted(view["candidates"], key=lambda row: row["area"]):
        left, top, right, bottom = face["bbox"]
        x, y = round((left + right) / 2), round((top + bottom) / 2)
        if right - left < 13 or bottom - top < 10 or (x // 14, y // 13) in used:
            continue
        used.add((x // 14, y // 13))
        polygon = [tuple(point) for point in face["polygon"]]
        draw.line(polygon + polygon[:1], fill="#7ab5c4", width=1)
        draw.text((x, y), face["id"], anchor="mm", font=font, fill="#163847",
                  stroke_width=2, stroke_fill="white")
    for ident, group in leaders.items():
        root = tuple(group["root_px"])
        for tip in group["tips"]:
            end = tuple(tip["xy_px"])
            draw.line((root, end), fill="#9084be", width=1)
            draw.ellipse((end[0] - 2, end[1] - 2, end[0] + 2, end[1] + 2), outline="#7349a1")
        draw.text(root, ident, font=font, fill="#48267a", stroke_width=2, stroke_fill="white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return image_block(buffer.getvalue())


def read_marked(invoke, view, page, images, marks, *, component_observations=None):
    from use_cases.estimation_cb_parts_coverage import retained_component_callouts

    vid = view["view_id"]
    leaders = leader_packet(view)
    strokes = {row["candidate_id"]: {"side": row["apex_side_on_view"], "rays_px": row["rays_px"]}
               for row in marks}
    clean = images[vid][1]
    mapped = typed_map(view, b64decode(clean["source"]["data"]), leaders)
    contours = {row["id"]: row["bbox"] for row in view["candidates"]}
    # Keep contact proofs for deterministic ownership and the saved audit. The
    # visual reader needs only the original concise geometric packet.
    model_leaders = {aid: {"root_px": group["root_px"], "tips": [
        {"xy_px": tip["xy_px"], "contours": tip["contours"]} for tip in group["tips"]]}
        for aid, group in leaders.items()}
    context = {"view_id": vid, "leader_groups": model_leaders, "side_stroke_pairs": strokes}
    content = [{"type": "text", "text": "Clean source view."}, clean,
               {"type": "text", "text": "Same view with geometry IDs."}, mapped, payload(context)]
    if captions := render_caption_image(page, view, leaders):
        content.extend([
            {"type": "text", "text": "Indexed source-caption crops. Read the printed label beside each A ID here."},
            image_block(captions),
        ])
    content.extend([
        {"type": "text", "text": "Use these isolated native contours and stroke pairs for stroke_readings. Each tile is one C contour."},
        image_block(render_stroke_image(view, strokes)),
    ])
    content.append({"type": "text", "text": DIRECT_LABEL_CHECK})

    def bind(raw):
        if {r["id"] for r in raw["leader_readings"]} != leaders.keys():
            raise ValueError("marked Front missed a leader reading")
        bound = bind_front_roles(raw, leaders=leaders, contours=contours, stroke_ids=strokes)
        return {"readings": raw, "items": bound["items"], "issues": bound["issues"],
                "marks": marks, "leaders": leaders}

    request = provider_request(TYPED_FRONT, content, model="claude-haiku-5-5", max_tokens=2500)
    result = invoke(f"marked-{vid}", request, bind)
    from tools.estimation_direct_label_review import reconcile_direct_labels, render_panel_tiles

    result = reconcile_direct_labels(invoke, request, result, bind, view_id=vid,
                                     findings=component_observations, panel_tiles=render_panel_tiles(page, view))
    features = retained_component_callouts(vid, result["readings"], leaders)
    for annotation in result["readings"]["leader_readings"]:
        if annotation["role"] != "cover" or not annotation["source_text"]:
            continue
        aid = annotation["id"]
        tips = leaders[aid]["tips"]
        if len(tips) == 1 and (outline := isolated_callout_outline(page, view, tips[0]["xy_px"])):
            features.append({**outline, "id": f"closure-{aid}", "annotation": aid,
                             "view_id": vid, "role": "window_closure"})
    return result, features


def read_labelled(invoke, view, frame, images, *, captions=None, panel_tiles=(), findings=None):
    """Read callout meaning once; use the existing geometric target binder."""
    vid = view["view_id"]
    leaders = leader_packet(view)
    clean = images[vid][1]
    mapped = typed_map(view, b64decode(clean["source"]["data"]), leaders)
    contours = {row["id"]:row["bbox"] for row in view["candidates"]}
    context = {"view_id":vid, "leader_groups":leaders, "side_stroke_pairs":{}}
    content = [{"type":"text", "text":"Clean source view."}, clean,
               {"type":"text", "text":"Same source with physical contour and annotation IDs."}, mapped, payload(context)]
    if captions:
        content.extend([{"type":"text", "text":"Indexed original caption crops. Read each A ID at its own origin."}, image_block(captions)])
    content.append({"type":"text", "text":DIRECT_LABEL_CHECK})
    def bind(raw):
        if {r["id"] for r in raw["leader_readings"]} != leaders.keys():
            raise ValueError("labelled Front missed a source annotation")
        bound = bind_front_roles(raw, leaders=leaders, contours=contours, stroke_ids={})
        return {"readings":raw, "items":bound["items"], "issues":bound["issues"], "leaders":leaders}
    request = provider_request(TYPED_FRONT, content, max_tokens=2500)
    result = invoke(f"labelled-{vid}", request, bind)
    from tools.estimation_direct_label_review import reconcile_direct_labels
    result = reconcile_direct_labels(invoke, request, result, bind, view_id=vid,
                                     findings=findings, panel_tiles=panel_tiles)
    result["faces"] = [{"view_id":vid, **row,
                        "evidence":"source annotation IDs: " + ", ".join(row["source_ids"])}
                       for row in result["items"] if row["role"] in {"drawer", "pull_out_shelf", "mirror"}]
    return result

def oblique_evidence(view):
    total, oblique = 0, 0
    for face in view["candidates"]:
        polygon = face["polygon"]
        for a, b in zip(polygon, polygon[1:] + polygon[:1]):
            dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
            length = hypot(dx, dy)
            if length <= 30:
                continue
            total += length
            if dx >= 15 and .025 <= dy / dx <= 2:
                oblique += length
    return total > 0 and oblique >= .28 * total


def source_routes(pdf, views, projections):
    by_object = {}
    for vid, view in views.items():
        by_object.setdefault(view["object_id"], []).append(view)
    routes = {}
    for oid, islands in by_object.items():
        options = []
        for view in islands:
            vid = view["view_id"]
            if not view["arrows"] or not (projections[vid] == AXONOMETRIC or oblique_evidence(view)):
                continue
            _, strokes = thin_strokes(pdf[view["page"] - 1], view)
            marks = [mark for candidate in view["candidates"] if (mark := mark_on_face(candidate, strokes))]
            unique_leaders = sum(any(len(tip["hits"]) == 1 for tip in group["tips"]) for group in view["arrows"])
            if marks or unique_leaders >= 2:
                options.append((len(marks), unique_leaders, vid, marks))
        if options:
            _, _, vid, marks = max(options)
            routes[oid] = (vid, marks)
    return routes


def find_front_and_blocks(pdf, views, frames, images, invoke, island_map, front, detection,
                          *, component_observations=None):
    from tools.probe_cb_block_boundaries import matched_frame_pairs
    from tools.estimation_direct_label_review import render_panel_tiles

    from tools.estimation_view_roles import planning_views

    projections = planning_views(views, island_map, front, detection)
    routes = source_routes(pdf, views, projections)
    for vid, _ in routes.values():
        if oblique_evidence(views[vid]):
            projections[vid] = AXONOMETRIC
            island_map["islands"][vid] = AXONOMETRIC
    frame_pairs = matched_frame_pairs(views, projections,
                                      frame_opening_evidence(pdf, views, projections, component_observations))
    supported_tops = corroborate_supported_tops(pdf, views, projections, front, detection)
    front, audit = structural_front(views, projections, front, detection, frame_pairs=frame_pairs,
                                   supported_tops=supported_tops)
    protected, corrections = stack_and_profiles(views, projections, detection, front)
    present = {(row["view_id"], row["candidate_id"]) for row in front}
    for row in corrections:
        key = row["view_id"], row["candidate_id"]
        if row["role"] == "unresolved_front" and key not in present:
            view = views[row["view_id"]]
            contour = next(candidate for candidate in view["candidates"] if candidate["id"] == row["candidate_id"])
            front.append({**row, "bbox_px": contour["bbox"]})
            present.add(key)
    marked, labelled = {}, {}
    features, review = [], []
    panel_tiles, native_motion, fixed_sources = {}, {}, {}
    for vid, view in views.items():
        if projections[vid] not in ELEVATION_PROJECTIONS:
            continue
        candidates = {row["candidate_id"] for row in front if row["view_id"] == vid
                      and row["role"] in {"hinged_door", "lift_up", "unresolved_front"}
                      and (vid, row["candidate_id"]) not in protected}
        local = [contour for contour in view["candidates"] if contour["id"] in candidates]
        if local:
            page = pdf[view["page"] - 1]
            outlines = edge_pull_outlines(page, view)
            _, strokes = thin_strokes(page, view)
            from use_cases.estimation_v9_inventory import _overlap, page_box

            for contour in local:
                cid = contour["id"]
                if proof := edge_pull_on_face(contour, outlines):
                    native_motion[vid, cid] = proof
                elif mark := mark_on_face(contour, strokes):
                    native_motion[vid, cid] = {"kind": "owned_native_opening_mark", "stroke_ids": mark["source_strokes"]}
                box = page_box(contour["bbox"], view, size=(view["width"], view["height"]))
                fixed = [f["source"] for f in (component_observations or ()) if f["role"] == "fixed_panel"
                         and f["source"].get("view_id") == vid and f["source"].get("bbox_normalized")
                         and f["source"].get("source_text") and f["source"].get("annotation_id")
                         and any(tip.get("contours") == [cid] for tip in f["source"].get("tips", ()))
                         and _overlap(box, f["source"]["bbox_normalized"]) >= .75]
                if len(fixed) == 1:
                    fixed_sources[vid, cid] = fixed[0]
        if local and len(local) + len(panel_tiles) <= 24:
            try:
                tiles = render_panel_tiles(pdf[view["page"] - 1], {**view, "candidates": local})
            except ValueError:
                continue
            panel_tiles.update({(vid, tile["id"]): tile["png"] for tile in tiles})
    with ThreadPoolExecutor(max_workers=3) as pool:
        reviews = pool.submit(review_elevations, invoke, views, frames, images, projections, front,
                              protected, corrections, audit=audit, panel_tiles=panel_tiles,
                              native_motion=native_motion, fixed_sources=fixed_sources)
        calls = {}
        for vid, marks in routes.values():
            view = views[vid]
            if marks:
                # PyMuPDF page extraction is kept on the caller thread.
                marked[vid], additions = read_marked(invoke, view, pdf[view["page"] - 1], images, marks,
                                                     component_observations=component_observations)
                features.extend(additions)
            else:
                # Native PDF access stays on the caller thread; the existing
                # bounded model calls retain their per-view parallelism.
                page = pdf[view["page"]-1]
                captions = render_caption_image(page, view, leader_packet(view))
                tiles = render_panel_tiles(page, view)
                calls[vid] = pool.submit(read_labelled, invoke, view, frames[vid], images,
                                        captions=captions, panel_tiles=tiles, findings=component_observations)
        labelled_reviews = {}
        for vid, future in calls.items():
            source = future.result()
            rows = source["faces"]
            labelled_reviews[vid] = source
            if rows:
                labelled[vid] = rows
            # Marked and labelled readings retain the same annotation contract.
            from use_cases.estimation_cb_parts_coverage import retained_component_callouts
            features.extend(retained_component_callouts(vid, source["readings"], source["leaders"]))
            for annotation in source["readings"]["leader_readings"]:
                if annotation["role"] != "cover" or not annotation.get("source_text"):
                    continue
                tips = source["leaders"][annotation["id"]]["tips"]
                if len(tips) == 1 and (outline := isolated_callout_outline(
                        pdf[views[vid]["page"]-1], views[vid], tips[0]["xy_px"])):
                    features.append({**outline, "id": "closure-"+annotation["id"], "annotation":annotation["id"],
                                     "view_id":vid, "role":"window_closure"})

        review, additions = reviews.result()
        features.extend(additions)
    objects = assemble_native_front_blocks(
        views=views, projections=projections, detection=detection, faces=front, review=review,
        marked_sources=marked, labelled_sources=labelled, object_features=features,
        component_observations=component_observations, frame_pairs=frame_pairs, supported_tops=supported_tops,
        understanding={oid: dict(data, view_content=island_map["view_content"])
                       for oid, data in island_map.get("understanding", {}).items()},
    )
    for oid, obj in objects.items():
        front_result = obj["front"]
        front_result["direct_label_reviews"] = {
            vid: source["direct_label_review"] for vid, source in {**marked, **labelled_reviews}.items()
            if views[vid]["object_id"] == oid and "direct_label_review" in source}
        front_result["audit"].extend(issue for vid, source in {**marked, **labelled_reviews}.items()
                                     if views[vid]["object_id"] == oid for issue in source["issues"]
                                     if issue.get("reason") == "front_role_review_pending")
        if component_observations is not None:
            front_result["typed_leaders"] = {vid: source["readings"]["leader_readings"]
                                              for vid, source in {**marked, **labelled_reviews}.items() if views[vid]["object_id"] == oid}
        front_result["audit"].extend(row for row in audit if views[row["view_id"]]["object_id"] == oid)
        inference = {(row["view_id"], row["candidate_id"]): row["role_basis"]
                     for row in corrections if row.get("role_basis")}
        for face in front_result["faces"]:
            key = face["view_id"], face["candidate_id"]
            if key in inference:
                face["role_basis"] = inference[key]
        counts = Counter(row["role"] for row in front_result["faces"])
        supports = Counter(row["view_id"] for row in front_result["faces"] if row["role"] == "support_leg")
        if supports:
            counts["support_leg"] = max(supports.values())
        front_result["instance_counts"] = dict(counts)
        front_result["support_appearance_counts_by_view"] = dict(supports)
        if not obj["planner"]["blocks"]:
            obj["planner"]["coverage_status"] = "unresolved_no_source_grounded_blocks"
    return objects


def main(*, version="8.3"):
    v9 = version == "9"
    parser = argparse.ArgumentParser(description=f"Experimental Estimation {version}")
    parser.add_argument("--geometry", type=Path, help="Reuse a verified source-only native geometry packet")
    parser.add_argument("--key", required=True, help="Document key in the source geometry packet")
    parser.add_argument("--source", type=Path, required=True, help="Saved Detection input context")
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--block-geometry", action="store_true",
                        help="Resolve orthographic dimensions after Analyze locks Blocks")
    parser.add_argument(*(["--parts", "--cb-parts"] if v9 else ["--cb-parts"]), dest="cb_parts", action="store_true",
                        help="Compile a preliminary cut list from Block Geometry and native evidence")
    if v9:
        parser.add_argument("--parts-profile", type=Path, help="Reviewed construction and source references")
        parser.add_argument("--saved-dimension-inventory", type=Path,
                            help="Replay local OCR from a saved Block Geometry report for the same source")
    parser.add_argument("--material-context", type=Path,
                        help="Calculate the CB Parts using a saved tenant catalog context")
    parser.add_argument("--dimension-reader", type=Path, help="Local OCR executable for missing dimension evidence")
    parser.add_argument("--dimension-unit", choices=("mm", "cm"), help="Assumed unit for local dimension OCR")
    args = parser.parse_args()
    if args.cb_parts and not args.block_geometry:
        parser.error("--cb-parts requires --block-geometry")
    if v9 and args.parts_profile and not args.cb_parts:
        parser.error("--parts-profile requires --parts")
    saved_dimensions = args.saved_dimension_inventory if v9 else None
    if saved_dimensions and (args.dimension_reader or not args.block_geometry):
        parser.error("--saved-dimension-inventory requires --block-geometry and replaces the local OCR call")
    if args.material_context and not args.cb_parts:
        parser.error("--material-context requires --cb-parts")
    if bool(args.dimension_reader) != bool(args.dimension_unit) or (args.dimension_reader and not args.block_geometry):
        parser.error("Local dimension OCR requires --block-geometry, --dimension-reader and --dimension-unit")
    source = read_json(args.source)
    if args.material_context and not source.get("inputs"):
        parser.error("Material calculation requires saved immutable object inputs")
    result = run_pipeline(args, source, version=version)
    for oid, obj in result["objects"].items():
        print(oid, obj["front"]["instance_counts"], len(obj["planner"]["blocks"]))


def _write_inventory_check(output, inventory, page_reviews):
    (output / "inventory-check.json").write_text(
        json.dumps({"stage": "Inventory Check", "source_audit_sha256": inventory["source_audit_sha256"],
                    "status": inventory["source_coverage"], "sheets": page_reviews,
                    "objects": {oid: [row for row in obj["source_review_findings"]
                                      if row["kind"] == "inventory_check"]
                                for oid, obj in inventory["objects"].items()},
                    "unassigned_findings": [row for row in inventory["unassigned_source_findings"]
                                            if row["stage"] == "inventory_check"]},
                   ensure_ascii=False, indent=2) + "\n")


def run_pipeline(args, source, *, version, request_provider=None, on_stage=None):
    v9 = version == "9"
    saved_dimensions = args.saved_dimension_inventory if v9 else None
    if v9:
        from use_cases.estimation_shelf_recovery import recover_fixed_shelves
        from use_cases.estimation_v9_inventory import (
            add_inventory_geometry, apply_source_findings, bind_native_components, check_inventory, check_parts,
            include_standalone_parts_scopes, refresh_source_coverage,
        )

    args.output.mkdir(parents=True, exist_ok=args.resume)
    detection = source.get("detection_context", source)
    geometry = args.geometry or args.output / "geometry"
    if args.geometry is None and not (args.resume and geometry.is_dir()):
        extract_islands(args.pdf, detection, geometry, args.key, allow_raster=v9)
    packet = read_json(geometry / "estimation-offline-all-islands-evidence.json")
    if packet["source_sha256"][args.key] != sha256(args.pdf.read_bytes()).hexdigest():
        raise ValueError("Geometry packet belongs to a different PDF")
    report_estimation_stage(on_stage, "geometry_ready")
    (views, frames, images, invoke, island_map, front, source_hash,
     component_observations, front_review, page_reviews) = run_initial(
        geometry, args.key, {"detection_context": detection, "inputs": source.get("inputs", ())},
        args.output, resume=args.resume,
        request_provider=request_provider, component_pdf=args.pdf if v9 else None)
    report_estimation_stage(on_stage, "understanding_ready")
    with pymupdf.open(args.pdf) as pdf:
        page_count = len(pdf)
        objects = find_front_and_blocks(pdf, views, frames, images, invoke, island_map, front, detection,
                                       component_observations=component_observations)
    native_locator(objects, views, images, frames, invoke, provider_request, payload)
    raster_locator(objects, views, island_map["islands"], images, invoke, provider_request, payload)
    if v9:
        for oid, obj in objects.items():
            regions = island_map["understanding"][oid].get("wall_hung_casework")
            if regions:
                bind_wall_hung_casework(obj["planner"], views, oid, regions)
            from use_cases.cycle_facts.raster_casework import prepare_support
            prepare_support(obj, views, island_map["islands"], geometry, args.key)
    report_estimation_stage(on_stage, "locators_ready")
    result = {**island_map, "version": version, "objects": objects, "source_audit_sha256": source_hash}
    if v9:
        write_finish_overlays(result["understanding"], images, args.output)
    from use_cases.estimation_object_inventory import build_object_inventory, reconcile_object_inventory

    inventory = build_object_inventory(result, views.values(), page_count=page_count)
    if v9:
        bind_native_components(inventory, result)
        inventory["front_component_review"] = front_review
        front_findings = [finding for obj in objects.values() for finding in obj["front"]["components"]
                          if finding["role"] not in {"wardrobe_rail", "floor_casework", "separate_support"}]
        apply_source_findings(inventory, views.values(), front_findings)
        (args.output / "object-inventory-draft.json").write_text(
            json.dumps(inventory, ensure_ascii=False, indent=2) + "\n")
        inventory = check_inventory(inventory, views.values(), page_reviews)
        if not args.parts_profile:
            from use_cases.estimation_native_casework import recover_named_coat_hooks

            with pymupdf.open(args.pdf) as pdf:
                recover_named_coat_hooks(inventory, views, pdf)
        _write_inventory_check(args.output, inventory, page_reviews)
    (args.output / "object-inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n")
    report_estimation_stage(on_stage, "inventory_ready")
    (args.output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    if args.block_geometry:
        from tools.estimation_block_geometry import AUDIT_FILE, run_block_geometry

        measurements = run_block_geometry(
            args.pdf, geometry / AUDIT_FILE, detection, result, args.key,
            dimension_reader=args.dimension_reader, dimension_unit=args.dimension_unit,
            saved_dimension_inventory=read_json(saved_dimensions) if saved_dimensions else None,
        )
        if v9:
            from tools.estimation_worktop_geometry import bind_worktop_cutouts, worktop_geometry

            for oid, measurements_for_object in measurements["objects"].items():
                owners = result["objects"][oid]["planner"].get("object_parts", ())
                if sum(owner["role"] == "worktop" and not owner.get("envelope_block_id") for owner in owners) != 1:
                    continue
                object_views = {vid: view for vid, view in views.items() if view["object_id"] == oid}
                understanding = result["understanding"].get(oid, {})
                footprint = worktop_geometry(
                    measurements_for_object["blocks"], object_views, measurements_for_object["printed_dimensions"],
                    understanding, result["islands"],
                )
                if footprint:
                    measurements_for_object["worktop_outline"] = footprint
                cutouts = bind_worktop_cutouts(understanding.get("worktop_cutouts"), object_views, result["islands"])
                if cutouts:
                    measurements_for_object["worktop_cutouts"] = cutouts
            if not args.parts_profile:
                from use_cases.estimation_lighting_ownership import resolve_lighting_ownership

                resolve_lighting_ownership(inventory, result, measurements, views)
                refresh_source_coverage(inventory)
                (args.output / "object-inventory.json").write_text(
                    json.dumps(inventory, ensure_ascii=False, indent=2) + "\n")
                _write_inventory_check(args.output, inventory, page_reviews)
            add_inventory_geometry(measurements, inventory)
            if not args.parts_profile:
                from use_cases.estimation_envelope import apply_envelopes
                apply_envelopes(result, measurements)
        (args.output / "block-geometry.json").write_text(json.dumps(measurements, ensure_ascii=False, indent=2) + "\n")
        report_estimation_stage(on_stage, "block_geometry_ready")
        if args.cb_parts:
            from tools.estimation_geometry_parts import run_geometry_parts
            from use_cases.estimation_cb_geometry_parts import apply_sheet_layups
            from use_cases.estimation_cb_parts_coverage import audit_cb_parts_coverage

            stock_notes = None
            if v9 and not args.parts_profile:
                from use_cases.estimation_display_parts import _stock_notes

                stock_notes = _stock_notes(source.get("inputs", ()), {obj["object_id"]: obj for obj in detection["objects"]})
                stock_notes = {oid: {role: note for role, note in notes.items() if note["mm"] is not None}
                               for oid, notes in stock_notes.items()}
            parts = run_geometry_parts(geometry / AUDIT_FILE, result, measurements, args.key, stock_notes=stock_notes)
            if v9:
                if not args.parts_profile:
                    from tools.estimation_document_components import resolve, compile_components
                    from use_cases.cycle_facts.registry import object_measurements
                    from tools.estimation_casework_geometry import critical_geometry_requests, finalize_critical_geometry
                    critical_nodes = critical_geometry_requests(result, measurements)
                    source_measurements = [record for obj in detection["objects"]
                                           for record in object_measurements(detection.get('cycle_facts', {}), obj)]
                    component_binding = resolve(invoke, source.get("inputs", ()), result, inventory,
                                                views, images, measurements, provider_request, payload, parts=parts,
                                                critical_nodes=critical_nodes,
                                                source_measurements=source_measurements)
                    changed = finalize_critical_geometry(result, measurements, source_measurements=source_measurements,
                        resolved=component_binding.get("critical_dimensions", ()))
                    if changed:
                        updated = run_geometry_parts(geometry / AUDIT_FILE, result, measurements, args.key, stock_notes=stock_notes)
                        for oid in {oid for oid, _ in changed}:
                            changed_ids = {bid for owner, bid in changed if owner == oid}
                            replacements = {b["block_id"]: b for b in updated["objects"][oid]["blocks"]}
                            parts["objects"][oid]["blocks"] = [replacements[b["block_id"]] if b["block_id"] in changed_ids else b
                                                                  for b in parts["objects"][oid]["blocks"]]
                            parts["objects"][oid]["shared_parts"] = updated["objects"][oid]["shared_parts"]
                    (args.output / "block-geometry.json").write_text(json.dumps(measurements, ensure_ascii=False, indent=2) + "\n")
                    compile_components(parts, inventory, result, views, measurements, component_binding)
                    (args.output / "manufacturing-source-components-bound.json").write_text(
                        json.dumps(component_binding, ensure_ascii=False, indent=2) + "\n")
                include_standalone_parts_scopes(parts, inventory)
                if args.parts_profile:
                    from use_cases.estimation_display_parts import apply_reviewed_display_parts

                    apply_reviewed_display_parts(parts, inventory, result, measurements, read_json(args.parts_profile))
                else:
                    from tools.estimation_casework_part_geometry import _rectangle_sizes
                    from tools.estimation_glazing_geometry import glazing_return_evidence, reconcile_glazing_construction
                    from tools.estimation_v9_source_review import review_glazing_construction
                    from use_cases.estimation_display_parts import (
                        add_source_casework_parts, add_source_display_glass_parts, source_glazing_targets,
                    )
                    from use_cases.estimation_door_hardware import add_push_latches
                    from use_cases.estimation_native_casework import recover_interior_casework, recover_raster_shelves

                    with pymupdf.open(args.pdf) as pdf:
                        add_source_casework_parts(parts, inventory, result, measurements,
                                                  input_rows=source.get("inputs", ()), detection=detection,
                                                  views=views, pdf=pdf)
                        recover_interior_casework(parts, inventory, views, pdf)
                    recover_raster_shelves(parts, inventory, result, views)
                    glazing_targets = source_glazing_targets(inventory, result)
                    for target in glazing_targets.values():
                        if target["bbox_px"] or ":" not in target["instance_ref"]:
                            continue
                        vid = target["view_id"]
                        view = views[vid]
                        if result["islands"][vid] not in ("Top view", "Front elevation", "Side view", "Section"):
                            continue
                        cid = target["instance_ref"].removeprefix(f"{vid}:")
                        contour = next((row for row in view["candidates"] if row["id"] == cid), None)
                        if contour:
                            printed = measurements["objects"][target["object_id"]]["printed_dimensions"]
                            target["dimensions"] = dict(zip(("length", "width"),
                                                            _rectangle_sizes(view, contour, printed), strict=True))
                    glazing, glazing_geometry = {}, {}
                    if glazing_targets:
                        with pymupdf.open(args.pdf) as pdf:
                            glazing_geometry = glazing_return_evidence(pdf, views, result["islands"], glazing_targets)
                            try:
                                glazing = review_glazing_construction(
                                    glazing_targets, views, result["islands"], pdf, invoke, provider_request,
                                    payload, image_block, geometry=glazing_geometry)
                            except (RuntimeError, ValueError) as exc:
                                glazing = {key: {"form": "unresolved", "error": str(exc)} for key in glazing_targets}
                        glazing = reconcile_glazing_construction(glazing_targets, glazing, glazing_geometry)
                        for key, observation in glazing.items():
                            obj = parts["objects"][glazing_targets[key]["object_id"]]
                            obj.setdefault("glazing_review", {})[key] = observation
                        add_source_display_glass_parts(parts, inventory, result, targets=glazing_targets, reviewed=glazing)
                    from use_cases.estimation_requirements import apply_source_requirements
                    from use_cases.estimation_casework_notes import add_casework_fittings
                    add_casework_fittings(parts, result, inventory)
                    apply_source_requirements(parts, result)
                    add_push_latches(parts, result, views, source.get("inputs", ()))
                    apply_sheet_layups(parts)
            parts_filename = "parts.json" if v9 else "cb-parts.json"
            if v9 and not args.parts_profile:
                from use_cases.estimation_cb_geometry_parts import finalize_part_dimensions
                finalize_part_dimensions(parts)
            inventory_with_parts = reconcile_object_inventory(inventory, parts)
            if v9:
                coverage = check_parts(result, inventory_with_parts, parts)
                if not args.parts_profile and (repairs := recover_fixed_shelves(
                        coverage, inventory, parts, result, views,
                        lambda vid: b64decode(images[vid][1]["source"]["data"]))):
                    finalize_part_dimensions(parts)
                    inventory_with_parts = reconcile_object_inventory(inventory, parts)
                    coverage = check_parts(result, inventory_with_parts, parts)
                    coverage["automatic_repairs"] = repairs
                    (args.output / "object-inventory.json").write_text(
                        json.dumps(inventory, ensure_ascii=False, indent=2) + "\n")
                for oid, obj in parts["objects"].items():
                    obj["inventory_review_items"] = coverage["objects"][oid]["inventory_issues"]
                    if coverage["source_coverage"] != "reviewed":
                        obj["inventory_review_items"] = [*obj["inventory_review_items"],
                            {"reason": coverage["source_coverage"]}]
            else:
                coverage = audit_cb_parts_coverage(result, parts)
            (args.output / "object-inventory-parts.json").write_text(
                json.dumps(inventory_with_parts, ensure_ascii=False, indent=2) + "\n")
            check_filename = "parts-check.json" if v9 else "cb-parts-coverage.json"
            if v9 and detection.get("cycle_facts"):
                from use_cases.cycle_facts.registry import record_calculation
                coverage["cycle_facts"] = record_calculation(detection["cycle_facts"], parts)
                (args.output / "cycle-facts.json").write_text(json.dumps(coverage["cycle_facts"], ensure_ascii=False, indent=2) + "\n")
            (args.output / parts_filename).write_text(json.dumps(parts, ensure_ascii=False, indent=2) + "\n")
            (args.output / check_filename).write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + "\n")
            report_estimation_stage(on_stage, "parts_ready")
            if args.material_context:
                from use_cases.estimation_cb_material_demand import calculate_cb_materials

                materials = calculate_cb_materials(parts_report=coverage if v9 else parts, input_rows=source["inputs"],
                                                   catalog_context=read_json(args.material_context))
                (args.output / "cb-materials.json").write_text(json.dumps(materials, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    main()
