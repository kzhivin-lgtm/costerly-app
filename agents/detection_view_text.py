"""Read local drawing labels and bind sheet annotations to locked objects."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

from agents.mistral_ocr_delivery import MistralOCRStage
from agents.ocr_contract import OCR_PROFILE_VIEW

VIEW_OCR_ATTEMPT_SECONDS = 12
VIEW_OCR_REQUEST_LIMIT = 24
VIEW_OCR_WORKERS = 6
VIEW_OCR_CROP_SIDE = 2000
MEMBERSHIP_TEXT_LIMIT = 16_000
ANNOTATION_REVIEW_LIMIT = 24

_KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
_ANNOTATION = re.compile(r"\b(?:annotations?|notes?|specifications?|text(?:[ _-]+(?:blocks?|boxes?|notes?))?)\b", re.I)
_ADMINISTRATIVE = re.compile(r"\b(?:title[ _-]+block|legend|schedule|revision[ _-]+table|cover[ _-]+sheet|sheet[ _-]+index)\b", re.I)
_DOCUMENT_WIDE = re.compile(
    r"\b(?:all (?:items|units|objects|cabinets|furniture)|each (?:item|unit|object|cabinet))\b"
    r"|(?:לכל|כל)\s+(?:הפריטים|הארונות|הרהיטים)", re.I,
)


def _box(item):
    box = item or {}
    if not all(type(box.get(key)) in (int, float) for key in _KEYS):
        return None
    left, top, right, bottom = (box[key] for key in _KEYS)
    return (left, top, right, bottom) if right > left and bottom > top else None


def _centre_inside(inner, outer):
    return (
        outer[0] <= (inner[0] + inner[2]) / 2 <= outer[2]
        and outer[1] <= (inner[1] + inner[3]) / 2 <= outer[3]
    )


def _overlap_fraction(box, other):
    width = max(0, min(box[2], other[2]) - max(box[0], other[0]))
    height = max(0, min(box[3], other[3]) - max(box[1], other[1]))
    return width * height / ((box[2] - box[0]) * (box[3] - box[1]))


def annotation_regions(groups, page_facts):
    """Keep a region and its original OCR rows, including regions without OCR."""
    rows = []
    for group in groups:
        if group.get("evidence_class") != "document_context":
            continue
        kind = str(group.get("representation_kind") or "")
        description = str(group.get("visual_description") or "")
        box = _box(group.get("bbox"))
        administrative = bool(_ADMINISTRATIVE.search(kind) or (
            not _ANNOTATION.search(kind) and _ADMINISTRATIVE.search(description)
        ))
        if not box or not (administrative or _ANNOTATION.search(kind + " " + description)):
            continue
        facts = [
            fact for fact in page_facts
            if fact["page_number"] == group["page_number"]
            and fact.get("kind") == "text"
            and (fact_box := _box(fact.get("bbox")))
            and _centre_inside(fact_box, box)
            and _overlap_fraction(fact_box, box) >= 0.5
        ]
        rows.append({
            "annotation_id": group["group_id"],
            "page_number": group["page_number"],
            "bbox": group["bbox"],
            "description": description,
            "administrative": administrative,
            "source_facts": facts,
        })
    return [*rows, *_uncovered_text_regions(groups, rows, page_facts)]


def _neighboring_text_lines(box, earlier):
    gap = box[1] - earlier[3]
    height = max(box[3] - box[1], earlier[3] - earlier[1])
    overlap = min(box[2], earlier[2]) - max(box[0], earlier[0])
    width = min(box[2] - box[0], earlier[2] - earlier[0])
    return gap <= 2 * height and overlap >= .25 * width


def _uncovered_text_regions(groups, annotations, page_facts):
    """Recover stand-alone OCR notes when Discovery did not give them a box."""
    covered = defaultdict(list)
    for group in groups:
        if group["evidence_class"] == "object_evidence" and (box := _box(group.get("bbox"))):
            covered[group["page_number"]].append(box)
    for annotation in annotations:
        covered[annotation["page_number"]].append(_box(annotation["bbox"]))
    candidates = defaultdict(list)
    for fact in page_facts:
        page = fact["page_number"]
        box = _box(fact.get("bbox"))
        if (
            box and fact.get("kind") == "text" and fact.get("source") in {"mistral_ocr", "text", "paragraph"}
            and len(re.findall(r"[^\W\d_]+", fact["text"])) >= 3
            and not any(_centre_inside(box, other) for other in covered[page])
        ):
            candidates[page].append((box, fact))
    rows = []
    for page, facts in sorted(candidates.items()):
        clusters = []
        for box, fact in sorted(facts, key=lambda item: (item[0][1], item[0][0])):
            previous = next((
                cluster for cluster in reversed(clusters)
                if _neighboring_text_lines(box, cluster[-1][0])
            ), None)
            if previous is None:
                clusters.append([(box, fact)])
            else:
                previous.append((box, fact))
        for cluster in clusters:
            boxes, sources = zip(*cluster, strict=True)
            bbox = (
                min(box[0] for box in boxes), min(box[1] for box in boxes),
                max(box[2] for box in boxes), max(box[3] for box in boxes),
            )
            rows.append({
                "annotation_id": f'ocr-note-{sources[0]["fact_id"]}',
                "page_number": page,
                "bbox": dict(zip(_KEYS, bbox, strict=True)),
                "description": "Standalone OCR text",
                "administrative": False,
                "source_facts": list(sources),
            })
    return rows


def views_requiring_ocr(groups, annotations, ocr_package, page_facts):
    """Use reliable page text if available, and revisit OCR's opaque graphics."""
    missing_annotations = {
        row["annotation_id"] for row in annotations
        if not row["administrative"] and not row["source_facts"]
    }
    pages = {page["page_number"]: page for page in (ocr_package or {}).get("pages", ())}
    facts_by_page = defaultdict(list)
    for fact in page_facts:
        facts_by_page[fact["page_number"]].append(fact)
    queued = defaultdict(list)
    for group in groups:
        box = _box(group.get("core_bbox")) or _box(group.get("bbox"))
        if not box:
            continue
        is_annotation = group["group_id"] in missing_annotations
        if not is_annotation and group.get("evidence_class") != "object_evidence":
            continue
        if not is_annotation and group.get("representation_kind") in {
            "presentation_render", "render", "photo", "photograph",
        }:
            continue
        page_number = group["page_number"]
        images = pages.get(page_number, {}).get("images") or []
        opaque = any((image_box := _box(image)) and _overlap_fraction(box, image_box) >= .2 for image in images)
        local_text = any(
            (fact_box := _box(fact.get("bbox"))) and _centre_inside(fact_box, box)
            and any(char.isalpha() for char in fact["text"])
            for fact in facts_by_page[page_number]
        )
        local_dimension = any(
            (fact_box := _box(fact.get("bbox"))) and _centre_inside(fact_box, box)
            and (fact.get("kind") == "literal:dimension" or re.fullmatch(r"\s*\d+[.,]?\d*\s*", fact["text"]))
            for fact in facts_by_page[page_number]
        )
        if is_annotation or opaque or not (local_text and local_dimension):
            # The existing technical-crop builder also handles annotation geometry.
            queued[page_number].append({**group, "evidence_class": "object_evidence"})
    return [
        items[index] for index in range(max(map(len, queued.values()), default=0))
        for _, items in sorted(queued.items()) if index < len(items)
    ]


def _to_source_bbox(box, crop, frame, width, height):
    bounds = _box(box)
    if not bounds or not all(
        0 <= point <= limit for point, limit in zip(bounds, (width, height, width, height), strict=True)
    ):
        return {}
    left, top, right, bottom = (crop["crop_bbox"][key] for key in _KEYS)
    scaled = {
        key: round((offset + pixel * span / size) / scale)
        for key, offset, pixel, span, size, scale in zip(
            _KEYS, (left, top) * 2, bounds, (right - left, bottom - top) * 2,
            (width, height) * 2, (frame["scale_x"], frame["scale_y"]) * 2, strict=True,
        )
    }
    return scaled if _box(scaled) else {}


def _response_items(package, crop, frame, view_bbox, page_facts):
    dimensions = package["pages"][0].get("dimensions") or crop["crop_dimensions"]
    width = dimensions.get("width") or crop["crop_dimensions"]["width"]
    height = dimensions.get("height") or crop["crop_dimensions"]["height"]
    # OCR normalization has already projected each nested image annotation
    # into its crop page. Map those OCR page pixels back to the drawing.
    annotation_items = package["evidence"].get("literal_items") or []
    native_blocks = [
        item for item in package["evidence"]["text_blocks"]
        if item.get("block_type") not in {"table", "header", "footer"}
    ]
    results = []
    existing = defaultdict(list)
    for fact in page_facts:
        existing[" ".join(fact["text"].split()).casefold()].append(_box(fact.get("bbox")))
    owner_box = _box(view_bbox)
    readings = [*annotation_items, *native_blocks]
    for item in readings:
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        bbox = (
            {} if item.get("coordinate_basis") == "source_image_bbox_legacy"
            else _to_source_bbox(item.get("bbox"), crop, frame, width, height)
        )
        bounds = _box(bbox)
        key = " ".join(text.split()).casefold()
        if any(
            (not bounds and not known)
            or (bounds and known and (_centre_inside(bounds, known) or _centre_inside(known, bounds)))
            for known in existing[key]
        ):
            continue
        existing[key].append(bounds)
        category = item.get("category") or (
            "dimension" if re.fullmatch(r"[-+]?\d+[.,]?\d*(?:\s*(?:mm|cm|m|[″′]|מ״מ|ס״מ))?", text, re.I)
            else "text"
        )
        results.append({
            "page_number": crop["page_number"],
            "visual_group_id": crop["group_id"],
            "text": text,
            "category": "dimension" if category == "dimension" else "text",
            "bbox": bbox,
            "source": "mistral_view_ocr",
            "coordinate_basis": "drawing_page_pixels" if bbox else "view_only",
            "location_in_crop": (
                "inside_view" if _centre_inside(bounds, owner_box) else "crop_margin"
            ) if bounds and owner_box else "unlocalized",
        })
    return results


def read_view_text(*, groups, annotations, page_facts, ocr_package, page_images, frames, crop_builder):
    queued = views_requiring_ocr(groups, annotations, ocr_package, page_facts)
    crops, crop_audit = crop_builder(
        page_images=page_images, visual_groups=queued[:VIEW_OCR_REQUEST_LIMIT], coordinate_frames=frames,
        max_side=VIEW_OCR_CROP_SIDE,
    ) if queued else ([], [])
    audit = {
        "candidate_count": len(queued),
        "request_limit": VIEW_OCR_REQUEST_LIMIT,
        "deadline_seconds": VIEW_OCR_ATTEMPT_SECONDS,
        "status_by_region": {
            group["group_id"]: "deferred_request_limit" for group in queued[VIEW_OCR_REQUEST_LIMIT:]
        },
    }
    status = audit["status_by_region"]
    status.update({item["group_id"]: "crop_unavailable" for item in crop_audit if "reason" in item and "group_id" in item})
    if not crops:
        return [], audit
    try:
        with MistralOCRStage(len(crops), VIEW_OCR_WORKERS, single_attempt_seconds=VIEW_OCR_ATTEMPT_SECONDS) as delivery:
            for index, crop in enumerate(crops):
                delivery.submit(index, "drawing-view.jpg", crop["bytes"], OCR_PROFILE_VIEW)
            packages = delivery.collect(allow_partial=True)
    except (RuntimeError, OSError) as exc:
        status.update({crop["group_id"]: type(exc).__name__ for crop in crops})
        return [], audit
    audit["delivery"] = delivery.delivery
    by_group = {item["group_id"]: item for item in crop_audit if "crop_bbox" in item}
    geometry = {group["group_id"]: group["bbox"] for group in queued}
    facts_by_page = defaultdict(list)
    for fact in page_facts:
        facts_by_page[fact["page_number"]].append(fact)
    status.update({crop["group_id"]: "ocr_unavailable" for crop in crops})
    records = []
    for index, package in packages:
        crop = crops[index]
        view_id, page = crop["group_id"], crop["page_number"]
        try:
            readings = _response_items(
                package, by_group[view_id], frames[page], geometry[view_id], facts_by_page[page],
            )
        except (AttributeError, KeyError, TypeError, ValueError, ZeroDivisionError):
            status[view_id] = "invalid_coordinate_frame_or_response"
            continue
        records.extend(readings)
        status[view_id] = {
            "status": "read" if readings else "no_new_readings",
            "readings": len(readings),
            "provider_usage": package.get("usage", {}),
        }
    return records, audit


def attach_view_text_ids(readings, annotations, preceding_fact_count):
    annotations_by_id = {item["annotation_id"]: item for item in annotations}
    for index, reading in enumerate(readings, preceding_fact_count + 1):
        reading["fact_id"] = f"SF{index:05d}"
        reading["kind"] = f'literal:{reading["category"]}'
        if annotation := annotations_by_id.get(reading["visual_group_id"]):
            reading["annotation"] = True
            annotation["source_facts"].append(reading)


def format_supplemental_membership(view_facts, annotations, *, aliases=None):
    aliases = aliases or {}
    lines = []
    for fact in view_facts:
        if fact.get("annotation"):
            continue
        text = json.dumps(" ".join(fact["text"].split())[:160], ensure_ascii=False)
        view = aliases.get(fact["visual_group_id"], fact["visual_group_id"])
        lines.append(f'{view} [{fact["fact_id"]}] {fact["category"]} {text}')
    annotation_lines = []
    for annotation in annotations[:ANNOTATION_REVIEW_LIMIT]:
        text = " ".join(fact["text"] for fact in annotation["source_facts"]) or annotation["description"]
        annotation_lines.append(
            f'{annotation["annotation_id"]} P{annotation["page_number"]} '
            f'{_box(annotation["bbox"])} {json.dumps(" ".join(text.split())[:480], ensure_ascii=False)}'
        )
    result = []
    if annotation_lines:
        result.extend(["SHEET ANNOTATIONS (context and ownership only):", *annotation_lines])
    remaining = max(0, MEMBERSHIP_TEXT_LIMIT - sum(len(line) + 1 for line in result))
    if lines:
        result.append("VIEW OCR (literal readings; each ID belongs to its named View):")
        for line in lines:
            if len(line) + 1 > remaining:
                result.append("Additional readings are retained in the source record.")
                break
            result.append(line)
            remaining -= len(line) + 1
    return "\n".join(result)


def annotation_review_schema(annotation_ids):
    return {"type": "array", "items": {
        "type": "object",
        "properties": {
            "annotation_id": {"type": "string", "enum": annotation_ids},
            "view_ids": {"type": "array", "items": {"type": "string"}},
            "disposition": {"type": "string", "enum": ["applies", "unrelated", "ambiguous"]},
            "reason": {"type": "string"},
        },
        "required": ["annotation_id", "view_ids", "disposition", "reason"],
        "additionalProperties": False,
    }}


ANNOTATION_MEMBERSHIP_INSTRUCTION = """Sheet annotations carry fabrication
context, never merge proof. Return one annotation_assignments row per listed
annotation. For view_ids name the same-page Views whose objects the note
applies to. Use an explicit object label, a leader or a clear layout relation.
For a single object on the sheet, attach fabrication notes to it by default.
A shared note can name multiple objects when the note establishes that scope.
Set disposition to applies with the target Views, unrelated with an empty
list for an administrative or demonstrably unrelated note, or ambiguous
with an empty list when multiple objects plausibly compete. State the
physical or textual reason in one short sentence."""


def bind_sheet_annotations(annotations, proposals, registry, views):
    """Attach to the final object partition; membership itself is immutable."""
    view_objects = {
        view_id: item["object_id"]
        for item in registry["objects"] for view_id in item["visual_group_ids"]
    }
    pages_by_view = {view["group_id"]: view["page_number"] for view in views}
    page_objects = defaultdict(set)
    for view, object_id in view_objects.items():
        if view in pages_by_view:
            page_objects[pages_by_view[view]].add(object_id)
    proposed_by_id = {
        row["annotation_id"]: row for row in proposals
        if isinstance(row, dict) and isinstance(row.get("annotation_id"), str)
        and isinstance(row.get("view_ids"), list) and all(isinstance(view, str) for view in row["view_ids"])
        and isinstance(row.get("reason"), str) and row["reason"].strip()
    }
    counts = Counter(row.get("annotation_id") for row in proposals if isinstance(row, dict)
                     and isinstance(row.get("annotation_id"), str))
    bindings = []
    for annotation in annotations:
        annotation_id = annotation["annotation_id"]
        page = annotation["page_number"]
        candidates = page_objects[page]
        text = " ".join(fact["text"] for fact in annotation["source_facts"])
        proposal = proposed_by_id.get(annotation_id) if counts[annotation_id] == 1 else None
        targets = set()
        if annotation["administrative"]:
            reason = "administrative_sheet_context"
        elif not candidates:
            reason = "no_object_on_sheet"
        elif proposal and proposal.get("disposition") == "unrelated" and not proposal["view_ids"]:
            reason = "review_excluded: " + proposal["reason"].strip()[:240]
        elif len(candidates) == 1:
            targets, reason = candidates, "only_object_on_sheet"
        elif _DOCUMENT_WIDE.search(text):
            targets, reason = candidates, "annotation_explicitly_shared"
        elif (
            proposal and proposal.get("disposition") == "applies" and proposal["view_ids"]
            and all(view in view_objects and pages_by_view.get(view) == page for view in proposal["view_ids"])
        ):
            targets = {view_objects[view] for view in proposal["view_ids"]}
            reason = "review_link: " + proposal["reason"].strip()[:240]
        else:
            reason = "multiple_objects_without_supported_scope"
        bindings.append({**annotation, "object_ids": sorted(targets), "reason": reason})
    return bindings
