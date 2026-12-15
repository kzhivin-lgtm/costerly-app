"""Read visible Front components and review each original PDF sheet for Estimation 9."""

from concurrent.futures import ThreadPoolExecutor
from math import isfinite

import pymupdf

from use_cases.estimation_v9_inventory import COMPONENT_ROLES, page_box
from use_cases.estimation_door_hardware import DOOR_OPENING_ROLES

FRONT_ROLES = (COMPONENT_ROLES - {"hinged_door", "lift_up", "drawer", "support_leg", "pull_out_shelf"}
               | DOOR_OPENING_ROLES | {"material_callout", "wardrobe_rail", "floor_casework", "separate_support"})
SCOPES = {"standalone", "block_member", "unclear"}
SCHEMA = """Return JSON only:
{"findings":[{"role":"one supplied role","scope":"standalone | block_member | unclear",
"bbox":[left,top,right,bottom],"evidence":"short observed reason","source_text":null,"callout_bbox":null}]}
Scale the image width and height separately to 1000. Each coordinate must be
between 0 and 1000. Use bbox null when a target cannot be localized.
Boxes must surround the physical target, not the text of a callout.
For lighting with a legible printed callout, copy its text verbatim into
source_text, including the number as printed. Keep distinct targets separate.
Use callout_bbox for the text position in the same coordinate frame.
Use source_text null when the callout is absent, illegible or cannot be tied to the target.
Use coat_hook for clothing or garment hooks, including cabinet-interior fittings.
They may be shown individually, in repeated groups, as schematic symbols, or
identified by a note. Their drawn symbol need not have one particular shape.
A hanging rail, cable hook or an unlabeled circle alone does not prove coat hooks.
For any repeated supplied role, report separate instances OR one physical group,
never both. quantity is an observed positive integer or null. quantity_basis is
visible_count, printed_count, or unresolved. Preserve the literal quantity note.
Do not multiply a group again for repeated projections. A named feature without
an exact count/location still survives with quantity null and bbox null if needed.
Use one tight group box if the group is located but its instances are not separate.
Use standalone only when the drawing shows a distinct element outside
an assembly or one continuous feature shared by assemblies. A mirror or
light within the physical Block is a block member. If scope is uncertain, use
unclear. Report only visible or expressly called-out
physical features; do not invent quantities, hidden instances or construction.
Use an empty findings list when there is no supported physical feature."""

FRONT = """Use floor_casework for a complete base or tall cabinet resting on the floor.
Use separate_support for visible feet, open legs, a separate support or explicit absence
of a plinth. Locate the body in the elevation, without counting it as a part.
Do not infer floor contact from a cropped view. Inspect the contextual view for gaps.
For garment rods prefer an open interior or labelled rod. Circles, knobs, pulls,
hinges and rows of dots on closed doors are not rods.
Use wardrobe_rail for clothes hanging rods. Count each physical rod including separate
upper and lower rods in a bay. Do not count its hangers, mounting brackets or repeats in other views.
Look at this Island for visible mirrors, lighting, plinths, worktops,
glazing, shelves, closures and other physical items in the supplied roles.
Use glass_box for a distinct glass display or storage box. Use glazed_zone
for glass panels or an annotated glazed area with open construction.
Keep mirrors and lighting attached to the physical assembly. Identify the plinth
from its position at the base of the furniture and its relation to the lower
outline across the linked views. A plinth normally continues along the exposed
base edge and may wrap onto exposed returns. It can be inset or project slightly
beyond the body. Treat a large extension as a separate feature unless the drawing
explicitly shows it as the same plinth. Look for continuation where the base is
interrupted in one view. Keep a real break when the source shows one, and leave
unseen dimensions and segments unresolved. Use standalone for the continuous
plinth and group its visible segments as one object-level kit. Distinguish separate worktops only
when the drawing shows a real break in the run.
Read printed callouts where they are legible and follow their leaders.
Use material_callout for a printed material or finish specification whose
leader points to a specific panel or part. Transcribe the complete note,
including any second line, finish, and thickness, without supplying a
missing value. Include the indexed annotation_id where available. Keep
general material schedules separate; they are not part-specific callouts.
For a fully visible individual hinged door, use door_without_handle if the
opening edge is clear and there is no external or integrated pull. Use
door_with_pull if a handle, finger pull, recessed grip, or pull profile is
visible. Draw the box around the whole leaf. Skip unreadable or occluded
leaves. Keep one finding per leaf and skip drawers and lift-up flaps.
An apparent feature can be part of a block. Retain the evidence without
inventing hidden components. Ignore geometry clipped from adjacent Islands."""
INVENTORY = """Independently read this full original sheet for physical elements
in the supplied roles. Inspect all views, cross-sections and notes, including
details outside major views. Pay attention to small parts and named features
such as shelves, mirrors, glass boxes, glazing, lighting, bases and closures.
Use glass_box for a distinct glass display or storage box. Keep distinct
physical targets separate. Exclude dimensions, borders and construction lines.
A box must mark one appearance within one drawing view. When the same
physical feature repeats across projections, use the clearest single appearance.
A note with no locatable target should be reported with bbox null and scope unclear."""


def source_request(request, system, content, *, roles, max_tokens, view_ids=None):
    """Use the project's Anthropic structured response format."""
    finding = {
        "role": {"type": "string", "enum": sorted(roles)},
        "scope": {"type": "string", "enum": sorted(SCOPES)},
        "bbox": {"anyOf": [{"type": "array", "items": {"type": "number"}}, {"type": "null"}]},
        "callout_bbox": {"anyOf": [{"type": "array", "items": {"type": "number"}}, {"type": "null"}]},
        "evidence": {"type": "string"},
        "source_text": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "quantity": {"anyOf":[{"type":"integer","minimum":1},{"type":"null"}]},
        "quantity_basis": {"type":"string","enum":["visible_count","printed_count","unresolved"]},
    }
    fields = {}
    if view_ids:
        view_id = {"type": "string", "enum": sorted(view_ids)}
        finding["view_id"] = view_id
        finding["annotation_id"] = {"anyOf": [{"type": "string"}, {"type": "null"}]}
        fields["reviewed_view_ids"] = {"type": "array", "items": view_id}
    fields["findings"] = {"type": "array", "items": {
        "type": "object", "properties": finding, "required": list(finding), "additionalProperties": False,
    }}
    schema = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    params = request(system, content, max_tokens=max_tokens)
    from agents.anthropic_adapter import strip_schema_for_claude
    params["output_config"]["format"] = {"type": "json_schema", "schema": strip_schema_for_claude(schema)}
    return params


def _normalized_box(box, view):
    if (isinstance(box, list) and len(box) == 4
            and all(type(n) in (int, float) and isfinite(n) and 0 <= n <= 1000 for n in box)
            and box[0] < box[2] and box[1] < box[3]):
        return page_box(box, view, size=(1000, 1000)) if view else [n / 1000 for n in box]
    return None


def bind_findings(raw, *, page, roles, stage, view=None):
    if not isinstance(raw, dict) or not isinstance(raw.get("findings"), list):
        raise ValueError("Expected a source findings list")
    findings = []
    for row in raw["findings"]:
        if (not isinstance(row, dict) or row.get("role") not in roles or row.get("scope") not in SCOPES
                or not isinstance(row.get("evidence"), str) or not row["evidence"].strip()):
            raise ValueError("Invalid source finding")
        box = row.get("bbox")
        box_normalized = _normalized_box(box, view)
        source = {"page": page, "evidence": row["evidence"].strip()}
        quantity = row.get("quantity")
        if quantity is not None and (type(quantity) is not int or quantity <= 0):
            raise ValueError("Invalid observed physical quantity")
        basis = row.get("quantity_basis", "unresolved")
        if basis not in {"visible_count","printed_count","unresolved"} or (quantity is not None and basis == "unresolved"):
            raise ValueError("Physical count requires its observation basis")
        if "quantity" in row:
            source.update(quantity=quantity, quantity_basis=basis)
        if "source_text" in row:
            literal = row["source_text"]
            if literal is not None and not isinstance(literal, str):
                raise ValueError("Invalid source callout transcription")
            source["source_text"] = literal.strip() or None if literal is not None else None
        if box is not None and box_normalized is None:
            source["localization_issue"] = "invalid_source_target_coordinates"
        if "callout_bbox" in row:
            source["callout_bbox_normalized"] = _normalized_box(row["callout_bbox"], view)
        source["bbox_normalized"] = box_normalized
        if view:
            source["view_id"] = view["view_id"]
        findings.append({"stage": stage, "role": row["role"], "scope": row["scope"], "source": source})
    return findings


def read_front_components(invoke, views, images, request, payload, *, captions=None, image_block=None):
    """Read the original Island crops, independently of physical ownership."""
    # One request for the Islands keeps the additional Front pass bounded.
    content = [payload({"allowed_roles": sorted(FRONT_ROLES), "islands": [
        {"view_id": view["view_id"], "object_id": view["object_id"], "page": view["page"]}
        for view in views.values()
    ]})]
    for vid in views:
        content.extend(images[vid][:2])
        if vid in (captions or {}):
            content.extend([{"type": "text", "text": f"{vid}: indexed closeups of printed callouts."},
                            image_block(captions[vid][0])])
    system = FRONT + "\n" + SCHEMA + """
For this request, include a view_id on every finding and use its own image
coordinates. Review every supplied Island and return reviewed_view_ids
listing every view examined, including empty views. On an indexed closeup,
copy the printed caption into source_text and its exact A ID into annotation_id
when you recognize a supplied role. This applies in particular to every LED
callout, including multiple callouts of the same temperature. Use null for
annotation_id unless you can read the matching indexed caption."""

    def bind(raw):
        if not isinstance(raw, dict) or not isinstance(raw.get("reviewed_view_ids"), list):
            raise ValueError("Front component response must record its reviewed Islands")
        reviewed = raw["reviewed_view_ids"]
        if set(reviewed) != views.keys() or len(reviewed) != len(views):
            raise ValueError("Front component response did not cover every Island")
        grouped = {vid: [] for vid in views}
        if not isinstance(raw.get("findings"), list):
            raise ValueError("Front component response must include findings")
        for row in raw["findings"]:
            if not isinstance(row, dict) or row.get("view_id") not in grouped:
                raise ValueError("Front component response contains an unknown Island")
            grouped[row["view_id"]].append(row)
        findings = []
        for vid, rows in grouped.items():
            bound = bind_findings({"findings": rows}, page=views[vid]["page"], roles=FRONT_ROLES,
                                  stage="front", view=views[vid])
            if vid in (captions or {}):
                _, leaders = captions[vid]
                for row, finding in zip(rows, bound, strict=True):
                    ident = row.get("annotation_id")
                    if (finding["role"] in ({"lighting", "material_callout", "fixed_panel"} | DOOR_OPENING_ROLES)
                            and isinstance(ident, str) and ident in leaders
                            and finding["source"].get("source_text")):
                        finding["source"].update(annotation_id=ident, tips=leaders[ident]["tips"])
            findings.extend(bound)
        return findings

    if not views:
        return []
    params = source_request(request, system, content, roles=FRONT_ROLES, max_tokens=7500, view_ids=views)
    return invoke("v9-front-components", params, bind)


def submit_original_sheet_reviews(document, invoke, request, payload, image_block, *, executor):
    """Queue independent page reviews without adding another provider pool."""
    def review(number, content):
        def bind(raw):
            return bind_findings(raw, page=number, roles=COMPONENT_ROLES, stage="inventory_check")

        try:
            params = source_request(request, INVENTORY + "\n" + SCHEMA, content,
                                    roles=COMPONENT_ROLES, max_tokens=3500)
            findings = invoke(f"v9-inventory-page-{number:03d}", params, bind)
        except (RuntimeError, ValueError) as exc:
            return {"page": number, "status": "review_failed", "error": str(exc), "findings": []}
        return {"page": number, "status": "reviewed", "findings": findings}

    futures = []
    for number, page in enumerate(document, 1):
        scale = min(3, 2200 / max(page.rect.width, page.rect.height))
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
        content = [payload({"page": number, "allowed_roles": sorted(COMPONENT_ROLES)}),
                   image_block(pixmap.tobytes("png"))]
        futures.append(executor.submit(review, number, content))
    return futures


def review_original_sheets(document, invoke, request, payload, image_block):
    """Run an independent pass on full pages. A failed page stays explicitly open."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = submit_original_sheet_reviews(document, invoke, request, payload, image_block, executor=pool)
        return [future.result() for future in futures]


def review_glazing_construction(targets, views, projections, pdf, invoke, request, payload, image_block, *, geometry=None):
    """Read pane assembly where the inventory already identifies a physical slot."""
    from agents.anthropic_adapter import strip_schema_for_claude
    from use_cases.estimation_display_parts import GLASS_BOX_PLANES

    if not targets:
        return {}
    object_ids = {target["object_id"] for target in targets.values()}
    owned_views = {vid: view for vid, view in views.items() if view["object_id"] in object_ids}
    slots = []
    for ident, target in targets.items():
        frame = views[target["view_id"]]
        box = target["bbox_px"]
        if box:
            box = [round(pixel / frame["width" if i % 2 == 0 else "height"] * 1000)
                   for i, pixel in enumerate(box)]
        elif box := target["bbox_normalized"]:
            origin = frame["bbox_normalized"]
            box = [round((point - origin[i % 2]) * 1000 / (origin[i % 2 + 2] - origin[i % 2]))
                   for i, point in enumerate(box)]
        slots.append({"target_id": ident, "view_id": target["view_id"], "object_id": target["object_id"],
                      "locator": f"G{len(slots) + 1}", "target_bbox_1000": box,
                      "locator_marks": "supporting shelf" if target["bbox_px"] else "glazing",
                      "native_raised_glazing_return": (geometry or {}).get(ident),
                      "caption": next((s["source_text"] for s in target["sources"] if s.get("source_text")), None)})
    fields = {
        "target_id": {"type": "string", "enum": list(targets)},
        "form": {"type": "string", "enum": ["box", "panel", "unresolved"]},
        "planes": {"type": "array", "items": {"type": "string", "enum": list(GLASS_BOX_PLANES)}},
        "view_ids": {"type": "array", "items": {"type": "string", "enum": list(owned_views)}},
        "evidence": {"type": "string"},
    }
    schema = {"type": "object", "required": ["glazing"], "additionalProperties": False,
              "properties": {"glazing": {"type": "array", "items": {
                  "type": "object", "required": list(fields), "additionalProperties": False, "properties": fields}}}}
    system = """Reconstruct the geometry of the glazing at each labeled target. First
    match the target's bay across the oblique, elevation and plan or section
    projections. Read visible edges of the glazing in those views. A numbered
    mark on a support points to the assembly directly ABOVE the support. The
    annotated support is not the glass region. Do not use blue color as a
    material key: architects may draw hidden carcass edges in blue. Before
    proposing a single front panel, look for depth: a glass edge along either
    side in an oblique view or an inset contour closing around the bay in plan.
    A front elevation flattens both constructions. Report panel only with
    positive evidence of one plane. Read how each listed glazing target is assembled using its local
    crop and other views of the same object. Each target box locates the support or
    the glazing. Do not count the support as another pane. A single glass sheet,
    including a glass shelf or door, is panel. Neighbouring shelves do not make a
    box. Use box for a bounded enclosure of separate glass planes. A thin
    perimeter inside the support footprint plus walls rising in another view can
    establish a rim or box. A colored region or a glazing label alone establishes
    neither box nor plane count. List the physically supported glass planes of
    this one box, orientation relative to the box. A wood shelf can provide its
    floor and an open top is common. Include a separate glass top or bottom only
    if it is shown by its own surface or a callout. Lines at the rim or lighting
    over the opening are insufficient. Complementary views may establish paired
    sides from a closed perimeter even when one wall is occluded. Mark unresolved
    when you cannot decide. Use planes [] for panel or unresolved. Cite the views
    and visual evidence. Treat consistent repeated construction the same way,
    accounting for visibly different targets. Native raised-glazing-return
    evidence means two planes rise above that support, connected by a corner.
    Use it to check an open enclosure. Inspect for a separate floor or cover
    before adding one. A box has four, five or six glass planes. A glass shelf
    is a separate single plane. Output each supplied target once."""
    content = [payload({"targets": slots, "views": [{"view_id": vid, "object_id": view["object_id"],
                                                     "sheet": view["page"]} for vid, view in owned_views.items()]})]
    from io import BytesIO
    from PIL import Image, ImageDraw

    for vid, view in owned_views.items():
        page = pdf[view["page"] - 1]
        rect = page.rect
        clip = pymupdf.Rect(*(n * (rect.width if i % 2 == 0 else rect.height)
                             for i, n in enumerate(view["bbox_normalized"])))
        scale = 1850 / max(clip.width, clip.height)
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=clip, alpha=False)
        projection = projections.get(vid, "drawing view")
        local = [slot for slot in slots if slot["view_id"] == vid and slot["target_bbox_1000"]]
        content.extend([{"type": "text", "text": f"{vid}, sheet {view['page']}, {projection}. Original drawing crop."},
                        image_block(pixmap.tobytes("png"))])
        if not local:
            continue
        picture = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        painter = ImageDraw.Draw(picture)
        for slot in local:
            left, top, right, bottom = [round(n / 1000 * size) for n, size in
                                         zip(slot["target_bbox_1000"], (pixmap.width, pixmap.height) * 2, strict=True)]
            painter.rectangle((left, top, right, bottom), outline="#db1699", width=2)
            painter.text((left + 4, max(top, 2) + 2), slot["locator"], fill="#db1699",
                         stroke_width=2, stroke_fill="white", font_size=20)
        buffer = BytesIO()
        picture.save(buffer, format="PNG")
        content.extend([{"type": "text", "text": f"{vid}, position guide for the listed targets."},
                        image_block(buffer.getvalue())])
    params = request(system, content, max_tokens=5000)
    params["output_config"]["format"] = {"type": "json_schema", "schema": strip_schema_for_claude(schema)}

    def bind(raw):
        results = {}
        rows = raw.get("glazing") if isinstance(raw, dict) else None
        if not isinstance(rows, list):
            raise ValueError("Expected one glazing review per target")
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Invalid glazing review row")
            ident, form, planes, refs, proof = (row.get(key) for key in fields)
            if (not isinstance(ident, str) or ident not in targets or ident in results
                    or form not in ("box", "panel", "unresolved")):
                raise ValueError("Unknown or repeated glazing target")
            if (not isinstance(planes, list) or any(not isinstance(plane, str) or plane not in GLASS_BOX_PLANES for plane in planes)
                    or len(planes) != len(set(planes)) or (form == "box" and len(planes) < 4)
                    or (form != "box" and planes)):
                raise ValueError("Glazing planes do not match the physical form")
            if (not isinstance(refs, list) or not refs or
                    any(not isinstance(vid, str) or vid not in owned_views
                        or owned_views[vid]["object_id"] != targets[ident]["object_id"] for vid in refs)
                    or not isinstance(proof, str) or not proof.strip()):
                raise ValueError("Glazing review requires evidence in owned views")
            results[ident] = {"form": form, "planes": planes, "view_ids": refs, "evidence": proof}
        if results.keys() != targets.keys():
            raise ValueError("Glazing review omitted physical targets")
        return results

    return invoke("v9-glazing-construction", params, bind)
