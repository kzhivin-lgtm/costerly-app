"""Read local drawing labels and bind sheet annotations to locked objects."""

from __future__ import annotations

from agents.detection_version import DETECTION_1117
import json
import re
from collections import Counter, defaultdict

if DETECTION_1117:
    MEMBERSHIP_TEXT_LIMIT = 16_000
    ANNOTATION_REVIEW_LIMIT = 24
else:
    from use_cases.manufacturing_lexicon import manufacturing_signal

_KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
_ANNOTATION = re.compile(r"\b(?:annotations?|notes?|specifications?|text(?:[ _-]+(?:blocks?|boxes?|notes?))?)\b", re.I)
_ADMINISTRATIVE = re.compile(r"\b(?:title[ _-]+block|legend|schedule|revision[ _-]+table|cover[ _-]+sheet|sheet[ _-]+index)\b", re.I)
# Short authored view captions carrying an explicit item reference, including RTL drawings.
_MARKED_VIEW = re.compile(
    r"(?=.*(?:\[\s*\d+[A-Za-z]?\s*\]|(?:item|unit|פריט)\s*[-#:]?\s*\d+))"
    r"(?=.*(?:elevation|section|detail|plan|view|חזית|חתך|מבט|תכנית|תוכנית|פרט))", re.I,
)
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
            and fact.get("kind") in {"text", "literal:text", "literal:other"}
            and (fact_box := _box(fact.get("bbox")))
            and _centre_inside(fact_box, box)
            and _overlap_fraction(fact_box, box) >= 0.5
        ]
        if not DETECTION_1117:
            if administrative and any(manufacturing_signal(f["text"]) for f in facts):
                administrative = False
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


def plain_ocr_routing_package(package):
    """Preserve established routing inputs while adding optional OCR evidence."""
    if not package or package.get("profile") != "annotated_page_evidence":
        return package
    evidence = package.get("evidence") or {}
    return {
        **package,
        "evidence": {
            **evidence,
            "literal_items": [item for item in evidence.get("literal_items", ()) if not item.get("source_image_id")],
            "declared_dimension_literals": [
                item for item in evidence.get("declared_dimension_literals", ())
                if item.get("source_kind") != "image_annotation"
            ],
        },
    }


def classify_page_readings(groups, annotations, page_facts):
    """Preserve each source; classify location separately from source identity."""
    by_page = defaultdict(list)
    annotation_by_fact = defaultdict(list)
    for group in groups:
        if group.get("evidence_class") == "object_evidence" and (bbox := _box(group.get("bbox"))):
            by_page[group["page_number"]].append((group["group_id"], bbox))
    for annotation in annotations:
        for fact in annotation["source_facts"]:
            annotation_by_fact[fact["fact_id"]].append(annotation["annotation_id"])
    readings = []
    for fact in page_facts:
        bbox = _box(fact.get("bbox"))
        candidates = [
            gid for gid, view_bbox in by_page[fact["page_number"]]
            if bbox and _centre_inside(bbox, view_bbox)
        ]
        annotation_ids = annotation_by_fact[fact["fact_id"]]
        owner = candidates[0] if len(candidates) == 1 and not annotation_ids else None
        scope = (
            "sheet_annotation" if annotation_ids else "inside_view" if owner
            else "overlaps_views" if candidates else "outside_views" if bbox else "unlocalized"
        )
        if fact.get("coordinate_basis") == "unlocalized":
            # Associate the source image only if it is contained in one view and
            # touches no other view. Its contents still have no glyph location.
            image_box = _box(fact.get("source_image_bbox"))
            scope = "image_context" if image_box else "page_context"
            owner = None
            if image_box:
                overlaps = [
                    (gid, fraction) for gid, view_box in by_page[fact["page_number"]]
                    if (fraction := _overlap_fraction(image_box, view_box)) > 0
                ]
                if len(overlaps) == 1 and overlaps[0][1] == 1:
                    owner = overlaps[0][0]
        readings.append({
            **fact,
            "visual_group_id": owner,
            "location": scope,
            "annotation_ids": annotation_ids,
        })
    return readings


def summarize_page_annotation_receipts(package):
    """Expose page placement and coverage without copying the already saved raw response."""
    page_rows = []
    for page in (package or {}).get("pages", ()):
        images = []
        for image in page.get("images") or ():
            raw = image.get("image_annotation")
            try:
                decoded = json.loads(raw) if isinstance(raw, str) else raw
            except ValueError:
                decoded = None
            items = decoded.get("literal_items") if isinstance(decoded, dict) else None
            count = (
                len(items) if isinstance(items, list)
                else int(bool(decoded.get("text"))) if isinstance(decoded, dict)
                else 0
            )
            state = (
                "missing_annotation" if raw is None else "invalid_annotation" if decoded is None
                else "returned_readings" if count else "empty_annotation"
            )
            images.append({"image_id": image.get("id"), "state": state, "returned_count": count})
        page_rows.append({"page_number": page["page_number"], "images": images})
    delivery = (package or {}).get("ocr_delivery") or {}
    return {
        "profile": (package or {}).get("profile"),
        "missing_pages": delivery.get("missing_pages", []),
        "pages": page_rows,
    }


def format_supplemental_membership(page_readings, annotations, *, aliases=None, shown_fact_ids=None, compact=False):
    aliases = aliases or {}
    shown = shown_fact_ids if shown_fact_ids is not None else set()
    if DETECTION_1117:
        remaining = MEMBERSHIP_TEXT_LIMIT
    else:
        lookup = {r["fact_id"]: r for r in page_readings}
    result = []

    if DETECTION_1117:
        def append(line, fact_id=None):
            nonlocal remaining
            width = len(line) + 1
            if width > remaining:
                return False
            result.append(line)
            remaining -= width
            if fact_id is not None:
                shown.add(fact_id)
            return True

        # Reserve a small part of the existing budget for marked captions across the document.
        # Keep their actual positions even if another handoff already showed the text.
        caption_budget = 2400
    else:
        def quote(fact):
            if fact.get("repeated_from"):
                if compact:
                    return "@" + fact["repeated_from"]
                return "same text as [" + fact["repeated_from"] + "]"
            return json.dumps(" ".join(fact["text"].split()), ensure_ascii=False)

        if compact and any(row.get("repeated_from") for row in page_readings):
            result.append("Repeated annotations use @SF links to identical text on another page. Never cite the link as independent evidence.")
        marked_header = False
    for fact in page_readings:
        text = " ".join(fact["text"].split())
        box = _box(fact.get("bbox"))
        if DETECTION_1117:
            if not box or len(text) > 100 or not _MARKED_VIEW.search(text):
                continue
            if caption_budget == 2400:
                append("MARKED VIEW CAPTIONS (page pixels). Trace a plan mark or section arrow to the caption "
                       "and depicted part before grouping. Account for captions outside a crop and shared plans.")
            line = f'P{fact["page_number"]} [{fact["fact_id"]}] {box} {json.dumps(text, ensure_ascii=False)}'
            if len(line) > caption_budget:
                break
            append(line, fact["fact_id"])
            caption_budget -= len(line)
        else:
            if not box or not _MARKED_VIEW.search(text):
                continue
            if not marked_header:
                marked_header = True
                result.append("MARKED VIEW CAPTIONS (page pixels). Trace a plan mark or section arrow to the caption "
                              "and depicted part before grouping. Account for captions outside a crop and shared plans.")
            result.append(f'P{fact["page_number"]} [{fact["fact_id"]}] {box} {quote(fact)}')
            shown.add(fact["fact_id"])
    if annotations:
        if DETECTION_1117:
            append("SHEET ANNOTATIONS (context and ownership only):")
        else:
            result.append("SHEET ANNOTATIONS (context and ownership only):")
    if DETECTION_1117:
        for annotation in annotations[:ANNOTATION_REVIEW_LIMIT]:
            if not append(f'{annotation["annotation_id"]} P{annotation["page_number"]} {_box(annotation["bbox"])}'):
                break
            for item in annotation["source_facts"]:
                source_id = item["fact_id"]
                if source_id in shown:
                    continue
                quoted = json.dumps(" ".join(item["text"].split())[:160], ensure_ascii=False)
                if not append(f'  [{source_id}] {quoted}', source_id):
                    break
        pending = [fact for fact in page_readings if not fact["annotation_ids"] and fact["fact_id"] not in shown]
    else:
        for annotation in annotations:
            result.append(f'{annotation["annotation_id"]} P{annotation["page_number"]} {_box(annotation["bbox"])}')
            for item in annotation["source_facts"]:
                key = item["fact_id"]
                if key in lookup and key not in shown:
                    result.append(f'  [{key}] {quote(lookup[key])}')
                    shown.add(key)
        pending = [fact for fact in page_readings if fact["fact_id"] not in shown]
    if pending:
        if DETECTION_1117:
            append("PAGE OCR (literal readings inside and outside Views):")
        else:
            result.append("PAGE OCR (literal readings inside and outside Views):")
    if not DETECTION_1117:
        previous = None
    for fact in pending:
        if DETECTION_1117:
            text = json.dumps(" ".join(fact["text"].split())[:160], ensure_ascii=False)
        view_id = fact["visual_group_id"]
        scope = aliases.get(view_id, view_id) if view_id else f'P{fact["page_number"]}'
        source_id = fact["fact_id"]
        if fact.get("coordinate_basis") == "unlocalized":
            scope += f' image={fact.get("source_image_id") or "?"} (context only; text position unknown)'
        if DETECTION_1117:
            if not append(f'{scope} [{source_id}] {fact["kind"]} {text}', source_id):
                result.append("Additional readings are retained in the source record.")
                break
        else:
            if compact:
                header = (scope, fact["kind"])
                if header != previous:
                    result.append(f'{scope} {fact["kind"]}')
                result[-1] += f' {source_id}={quote(fact)}'
                previous = header
            else:
                result.append(f'{scope} [{source_id}] {fact["kind"]} {quote(fact)}')
            shown.add(source_id)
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
