from __future__ import annotations

from observability import model_calls
import json
import base64
import html
import re
import time
from pathlib import Path
from typing import Any

from agents.ocr_contract import is_unlocated_image_reading
from agents.document_boilerplate import is_document_boilerplate, is_software_brand_name

from agents.anthropic_adapter import (
    DEFAULT_CLAUDE_DETECTION_MODEL,
    create_claude_message,
    extract_text_from_claude_response,
    get_anthropic_client,
    strip_schema_for_claude,
)


NAMING_LAB_VERSION = "naming_lab_v19_confirmed_index_once"
NAMING_PROMPT_PATH = Path(__file__).parent / "prompts" / "naming_agent_prompt.md"
_NAMING_MIN_OUTPUT_TOKENS = 2_048
_NAMING_MAX_OUTPUT_TOKENS = 12_288
_NAMING_OUTPUT_TOKENS_PER_OBJECT = 256


class NamingResponseError(RuntimeError):
    def __init__(self, error: Exception, *, model: str, attempts: list[dict[str, Any]]):
        super().__init__(str(error))
        self.model = model
        self.attempts = attempts

NAMING_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["names"],
    "properties": {
        "names": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "object_id", "name_en", "name_original", "name_basis",
                    "category_evidence",
                ],
                "properties": {
                    "object_id": {"type": "string"},
                    "name_en": {"type": "string"},
                    "name_original": {"type": "string"},
                    "name_basis": {"type": "string"},
                    "category_evidence": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["kind", "cue", "page_number", "visual_group_id"],
                        "properties": {
                            "kind": {
                                "type": "string",
                                "enum": ["literal_object_label", "visual_direct_cue", "none"],
                            },
                            "cue": {"type": "string"},
                            "page_number": {"type": "integer", "minimum": 0},
                            "visual_group_id": {"type": "string"},
                        },
                    },
                },
            },
        }
    },
}


def load_naming_prompt() -> str:
    return NAMING_PROMPT_PATH.read_text(encoding="utf-8").strip()


def extract_object_index(object_name: Any) -> str:
    name = str(object_name or "").strip()
    # Transport labels identify a Registry position, never a source-authored
    # object code. Reject the complete placeholder before looking for a code
    # within a longer provisional display name as well.
    if re.fullmatch(r"(?:object|item|unknown)\s*\d+(?:\s*[—-]\s*.*)?", name, re.IGNORECASE):
        return ""
    # Keep a literal RTL prefix when a previously named object is reopened.
    authored = re.match(r"^([א-תء-ي]{1,4}[-–־]\d{1,4})(?=\s|$)", name)
    if authored and not _SOURCE_IDENTIFIER_RE.search(name):
        return authored[1]
    if " — " in name:
        candidate = name.split(" — ", 1)[0].strip()
        if _is_source_identifier(candidate):
            return candidate
    if _is_source_identifier(name):
        return name
    # Registry transport is source-derived, but a model can occasionally add
    # a descriptive word around one literal code, for example "Kitchen N56".
    # Retain that one unambiguous code rather than dropping it in Naming. Do
    # not guess when a label contains multiple possible identifiers.
    candidates = {match.group(0).strip() for match in _SOURCE_IDENTIFIER_RE.finditer(name)}
    return next(iter(candidates)) if len(candidates) == 1 else ""


_SOURCE_IDENTIFIER_RE = re.compile(
    r"(?<![A-Za-zА-Яа-яЁё0-9])(?:"
    r"[A-Za-zА-Яа-яЁё]{1,4}\s*[- ]?\s*\d+[A-Za-zА-Яа-яЁё0-9]*(?:[-./][A-Za-zА-Яа-яЁё0-9]+){0,3}"
    r"|\d{1,3}[A-ZА-ЯЁ][A-ZА-ЯЁ0-9]*(?:[-./][A-Za-zА-Яа-яЁё0-9]+){0,3}"
    r"|\d{1,3}(?:[-./]\d*[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё0-9]*)+"
    r")(?![A-Za-zА-Яа-яЁё0-9])"
)


def _is_source_identifier(value: Any) -> bool:
    candidate = str(value or "").strip()
    if re.fullmatch(r"(?:object|item|unknown)\s*\d+", candidate.casefold()):
        return False
    return bool(_SOURCE_IDENTIFIER_RE.fullmatch(candidate))


def _page_numbers(value: Any) -> set[int]:
    return {
        int(item)
        for item in re.findall(r"\d+", str(value or ""))
        if int(item) > 0
    }


def _ocr_items(ocr_result: dict[str, Any]) -> list[dict[str, Any]]:
    evidence = ocr_result.get("evidence")
    if not isinstance(evidence, dict):
        return []
    items: list[dict[str, Any]] = []
    for key in ("text_blocks", "literal_items"):
        for item in evidence.get(key) or []:
            if isinstance(item, dict) and str(item.get("text") or "").strip():
                items.append(item)
    return items


def _bbox_contains_centre(region: dict[str, Any], bbox: object) -> bool:
    """Keep OCR local when Detection has a locked object View bbox."""
    if not isinstance(bbox, dict):
        return False
    keys = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
    try:
        left, top, right, bottom = (float(bbox[key]) for key in keys)
        region_left, region_top, region_right, region_bottom = (
            float(region[key]) for key in keys
        )
    except (KeyError, TypeError, ValueError):
        return False
    if right <= left or bottom <= top or region_right <= region_left or region_bottom <= region_top:
        return False
    centre_x, centre_y = (left + right) / 2, (top + bottom) / 2
    return region_left <= centre_x <= region_right and region_top <= centre_y <= region_bottom


def _object_regions_by_page(detected_object: dict[str, Any]) -> dict[int, list[dict[str, Any]]]:
    regions_by_page: dict[int, list[dict[str, Any]]] = {}
    for ref in detected_object.get("evidence_page_refs") or []:
        if not isinstance(ref, dict):
            continue
        try:
            page_number = int(ref.get("page_number"))
        except (TypeError, ValueError):
            continue
        regions = [region for region in ref.get("regions") or [] if isinstance(region, dict)]
        if page_number > 0 and regions:
            regions_by_page[page_number] = regions
    return regions_by_page


def relevant_ocr_snippets(
    detected_object: dict[str, Any],
    ocr_result: dict[str, Any],
    *,
    max_items: int = 6,
    max_chars: int = 1000,
) -> list[str]:
    object_index = detected_object.get("_printed_index") or extract_object_index(detected_object.get("object_name"))
    pages = _page_numbers(detected_object.get("evidence_pages"))
    regions_by_page = _object_regions_by_page(detected_object)
    exact: list[str] = []
    local: list[str] = []
    page_fallback: list[str] = []

    for item in _ocr_items(ocr_result):
        text = " ".join(str(item.get("text") or "").split())
        try:
            page = int(item.get("page_number"))
        except (TypeError, ValueError):
            continue
        item_bbox = None if is_unlocated_image_reading(item) else item.get("bbox")
        is_local = any(
            _bbox_contains_centre(region, item_bbox)
            for region in regions_by_page.get(page, [])
        )
        if regions_by_page and not is_local:
            continue
        if object_index and object_index.casefold() in text.casefold():
            exact.append(text)
        elif regions_by_page and is_local:
            local.append(text)
        elif not object_index and page in pages:
            page_fallback.append(text)

    selected = exact or local or page_fallback
    unique: list[str] = []
    seen: set[str] = set()
    char_count = 0
    for text in selected:
        key = text.casefold()
        if key in seen:
            continue
        remaining = max_chars - char_count
        if remaining <= 0:
            break
        text = text[:remaining].rstrip()
        if not text:
            break
        seen.add(key)
        unique.append(text)
        char_count += len(text)
        if len(unique) >= max_items:
            break
    return unique


def build_locked_naming_input(
    detected_objects: list[dict[str, Any]],
    ocr_result: dict[str, Any],
) -> list[dict[str, Any]]:
    locked: list[dict[str, Any]] = []
    for item in detected_objects:
        evidence_regions = []
        for ref in item.get("evidence_page_refs") or []:
            if not isinstance(ref, dict) or not str(ref.get("page_number") or "").isdigit():
                continue
            evidence_regions.append({
                "page_number": int(ref["page_number"]),
                "regions": [dict(region) for region in ref.get("regions") or [] if isinstance(region, dict)],
            })
        locked.append({
            "object_id": str(item.get("object_id") or ""),
            "object_index": item.get("_printed_index") or extract_object_index(item.get("object_name")),
            "current_name": str(item.get("object_name") or ""),
            # The OCR code can exist only in this private Naming copy. The
            # compare-and-set write must protect the neutral File Review label.
            "persisted_name": str(
                item.get("_persisted_object_name") or item.get("object_name") or ""
            ),
            "evidence_pages": [ref["page_number"] for ref in evidence_regions],
            # These are retrieval pointers for the supplied full pages.  They
            # make the multimodal naming pass object-specific without passing
            # the UI-only presentation crop.
            "evidence_regions": evidence_regions,
            "ocr_snippets": relevant_ocr_snippets(item, ocr_result),
        })
    return locked


def ensure_unique_object_ids(detected_objects: list[dict[str, Any]]) -> dict[str, str]:
    """Assign position-locked transport IDs without changing objects or labels."""
    published_ids = {}
    for position, item in enumerate(detected_objects, start=1):
        object_id = f"object-{position:03d}"
        published_ids[item.get("object_id", "")] = object_id
        item["object_id"] = object_id
    return published_ids


def ensure_provisional_object_names(detected_objects: list[dict[str, Any]]) -> None:
    """Give unlabelled Registry rows a stable, visible name before Naming.

    This is a UI transport label only. It neither infers a category nor changes
    a source-authored identifier, quantity, evidence, or object boundary.
    """
    provisional = re.compile(
        r"(?:object|item)\s*\d+|unknown|unlabelled|untitled",
        re.IGNORECASE,
    )
    for position, item in enumerate(detected_objects, start=1):
        current = " ".join(str(item.get("object_name") or "").split())
        if not current or provisional.fullmatch(current):
            item["object_name"] = f"Object {position:02d}"


def _plain_ocr_text(value: Any) -> str:
    text = html.unescape(str(value or ""))
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(?:tr|p|div)\s*>", "\n", text)
    text = re.sub(r"(?i)</(?:td|th)\s*>", " | ", text)
    return re.sub(r"<[^>]+>", " ", text)


def source_drawing_indices_by_page(ocr_result: dict[str, Any]) -> dict[int, str]:
    """Read Fusion-owned literal drawing sheet codes by page.

    The compact OCR fallback retains compatibility with packages created before
    V6.22. Explicit page-title facts establish the author's code family and
    can corroborate a repeated, printed sheet-mark position on other pages.
    """
    result: dict[int, str] = {}
    for field in ocr_result.get("page_title_fields") or []:
        if not isinstance(field, dict):
            continue
        if field.get("field_type") != "drawing_sheet_code":
            continue
        if field.get("status") not in {"verified", "single_source"}:
            continue
        try:
            page_number = int(field.get("page_number"))
        except (TypeError, ValueError):
            continue
        value = str(field.get("value") or "").strip()
        if page_number > 0 and _is_source_identifier(value):
            result[page_number] = value
    for item in _ocr_items(ocr_result):
        try:
            page_number = int(item.get("page_number"))
        except (TypeError, ValueError):
            continue
        text = _plain_ocr_text(item.get("text"))
        match = re.search(r"(?:drawing\s+name|name\s+of\s+(?:the\s+)?drawing)", text, re.I)
        if not match:
            continue
        candidates = [
            candidate.group(0).strip()
            for candidate in _SOURCE_IDENTIFIER_RE.finditer(text[match.end():match.end() + 500])
        ]
        if candidates and page_number not in result:
            result[page_number] = candidates[0]
    return _fill_repeated_sheet_marks(ocr_result, result)


def _source_identifier_family(identifier: str) -> str:
    """Return the author-code prefix used to reject isolated title-block noise."""
    match = re.match(r"\s*([A-Za-zА-Яа-яЁё]+)", identifier)
    return match.group(1).casefold() if match else ""


def _dominant_source_identifier_family(candidates: dict[int, str]) -> str | None:
    """Return a repeated majority family, otherwise retain all source codes."""
    families: dict[str, int] = {}
    for candidate in candidates.values():
        family = _source_identifier_family(candidate)
        if family:
            families[family] = families.get(family, 0) + 1
    if not families:
        return None
    family, count = max(families.items(), key=lambda item: (item[1], item[0]))
    total = sum(families.values())
    return family if count >= 2 and count * 2 > total else None


def _fill_repeated_sheet_marks(ocr_result: dict[str, Any], codes: dict[int, str]) -> dict[int, str]:
    """Use literal margin marks at an established author-mark position."""
    family = _dominant_source_identifier_family(codes)
    if family is None:
        return codes
    from agents.ocr_adapter import ocr_page_dimensions
    frames = ocr_page_dimensions(ocr_result)
    observations = []
    for row in _ocr_items(ocr_result):
        value = str(row.get("text") or "").strip()
        if not _is_source_identifier(value) or _source_identifier_family(value) != family:
            continue
        try:
            page = int(row["page_number"])
            frame, box = frames[page], row["bbox"]
            x = (float(box["top_left_x"]) + float(box["bottom_right_x"])) / (2 * frame[0])
            y = (float(box["top_left_y"]) + float(box["bottom_right_y"])) / (2 * frame[1])
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
        if 0.78 <= y <= 1 and (0 <= x <= 0.3 or 0.7 <= x <= 1):
            observations.append((page, value, x, y))
    authored = [(page, x, y) for page, value, x, y in observations
                if value.casefold() == codes.get(page, "").casefold()]
    inferred: dict[int, set[str]] = {}
    for page, value, x, y in observations:
        if _source_identifier_family(codes.get(page, "")) == family:
            continue
        nearby = {peer for peer, peer_x, peer_y in authored
                  if peer != page and abs(peer_x - x) <= 0.055 and abs(peer_y - y) <= 0.035}
        if len(nearby) >= 2:
            inferred.setdefault(page, set()).add(value)
    return {**codes, **{page: next(iter(values)) for page, values in inferred.items() if len(values) == 1}}


def _shx_item_codes(pdf_bytes, registry, marks, facts):
    """Complete an OCR fragment only from the CAD annotation over that very field."""
    from unicodedata import bidirectional

    from agents.detection_shared_sources import rectangle
    from agents.detection_view_coverage import area, overlap

    pending = {}
    for rows in marks.values():
        for row in rows:
            fact = facts.get(row["value_ref"], {})
            fragment = re.fullmatch(r"(\d+)([-–־])", str(fact.get("text", "")).strip())
            box = rectangle(fact.get("bbox"))
            if fragment and box and fact.get("coordinate_basis") != "unlocalized":
                pending.setdefault(fact["page_number"], []).append((row["value_ref"], box, fragment.groups()))
    if not pending or not pdf_bytes:
        return {}

    import pymupdf
    candidates = {}
    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            for frame in registry.get("v5_9_coordinate_frame_audit") or []:
                number = frame.get("page_number")
                size = frame.get("fusion_dimensions") or {}
                if number not in pending or not 1 <= number <= len(doc) or not (size.get("width") and size.get("height")):
                    continue
                page = doc[number - 1]
                scale = pymupdf.Matrix(size["width"] / page.rect.width, size["height"] / page.rect.height)
                for annot in page.annots(types=(pymupdf.PDF_ANNOT_SQUARE,)):
                    info = annot.info
                    if info.get("title") != "AutoCAD SHX Text":
                        continue
                    code = re.fullmatch(r"([^\W\d_]{1,4})([-–־])(\d+)", info.get("content", "").strip())
                    if not code or not all(bidirectional(ch) in {"R", "AL"} for ch in code[1]):
                        continue
                    bounds = tuple(annot.rect * page.rotation_matrix * scale)
                    for ref, box, (digits, separator) in pending[number]:
                        # Some RTL CAD exports reverse the digits in SHX metadata.
                        # The painted digits and separator must agree with the same cell.
                        if (overlap(bounds, box) >= .8 * area(box) and area(bounds) <= 4 * area(box)
                                and separator == code[2] and digits in (code[3], code[3][::-1])):
                            candidates.setdefault(ref, set()).add(code[1] + separator + digits)
    except (RuntimeError, ValueError, OSError, pymupdf.mupdf.FzErrorBase):
        # Optional annotation data must not prevent naming a damaged PDF.
        return {}
    return {ref: next(iter(values)) for ref, values in candidates.items() if len(values) == 1}


def _published_indices(objects, registry, pdf_bytes=None):
    """Resolve product numbers from owned views, never from a shared plan alone."""
    from collections import defaultdict
    from agents.detection_group_evidence import verified_fields, grounded_captions
    text = registry.get("drawing_text") or {}
    readings = text.get("page_readings", [])
    facts = {r["fact_id"]: r for r in readings}
    marks = (registry.get("cross_sheet_review") or {}).get("printed_item_marks", {})
    fields = verified_fields(readings, marks)
    complete = _shx_item_codes(pdf_bytes, registry, marks, facts)
    pages = {v["visual_group_id"]: v["page_number"] for v in registry.get("view_evidence_packages", [])}
    labels = grounded_captions(text.get("exterior_captions", {}), readings, fields, pages)
    items = defaultdict(set)
    owners = defaultdict(set)
    claimed = defaultdict(set)
    for obj in objects:
        for ref in obj.get("evidence_page_refs") or []:
            for view in ref.get("source_view_ids", []):
                if view in pages:
                    items[obj["object_id"]].add(view)
                    owners[pages[view]].add(obj["object_id"])
    for oid, views in items.items():
        for v in views:
            page = pages[v]
            rows = marks.get(page, marks.get(str(page), []))
            for row in rows:
                mark = row["mark"]
                if v in labels:
                    if labels[v][1] != mark:
                        continue
                elif len(rows) != 1 or len(owners[page]) != 1:
                    continue
                literal = facts.get(row["value_ref"], {}).get("text", "").strip()
                if (page, mark) in fields:
                    # Normalized mark numbers are for matching only. Never publish
                    # the numeric remainder of an incomplete author identifier.
                    if literal.endswith(("-", "–", "־")):
                        literal = complete.get(row["value_ref"], "")
                elif not (len(rows) == 1 and len(owners[page]) == 1 and
                          re.fullmatch(r"(?:[^\W\d_]{1,4}[-–־]|#)0*" + re.escape(mark), literal, re.I)
                          and all(facts.get(row[k], {}).get("page_number") == page
                                  and facts[row[k]].get("bbox") for k in ("label_ref", "value_ref"))):
                    continue
                if literal:
                    claimed[oid].add(literal)
    return {oid:next(iter(values)) for oid, values in claimed.items() if len(values) == 1}


def _corroborated_sheet_codes(ocr, registry, by_page, family):
    """Recover a missed title code only if two independent readings support it in the same cell."""
    if not family:
        return
    from agents.detection_shared_sources import inside
    readings = (registry.get("drawing_text") or {}).get("page_readings", [])
    for field in ocr.get("page_title_fields", []):
        page = field.get("page_number")
        if field.get("field_type") != "drawing_sheet_code" or not field.get("bbox"):
            continue
        if _source_identifier_family(by_page.get(page, "")) == family:
            continue
        local = [r for r in readings if r.get("page_number") == page and inside(r.get("bbox"), field["bbox"])
                 and r.get("coordinate_basis") != "unlocalized"]
        codes = {r["text"].strip() for r in local if _is_source_identifier(r["text"])
                 and _source_identifier_family(r["text"]) == family
                 and any(other.get("source") and other["source"] != r.get("source")
                         and re.search(r"(?<!\w)" + re.escape(r["text"].strip()) + r"(?!\w)", other["text"], re.I)
                         for other in local)}
        if len(codes) == 1:
            by_page[page] = codes.pop()


def assign_ocr_drawing_indices(
    detected_objects: list[dict[str, Any]],
    ocr_result: dict[str, Any],
    *, registry=None, pdf_bytes=None,
) -> None:
    """Attach the published product mark first, with the existing drawing code as fallback."""
    by_page = source_drawing_indices_by_page(ocr_result)
    dominant_family = _dominant_source_identifier_family(by_page)
    authored = _published_indices(detected_objects, registry, pdf_bytes) if registry else {}
    if registry:
        _corroborated_sheet_codes(ocr_result, registry, by_page, dominant_family)
    for item in detected_objects:
        if not re.fullmatch(r"Object\s+\d+", str(item.get("object_name") or ""), re.I):
            continue
        if index := authored.get(item.get("object_id")):
            item["_printed_index"] = index
            item["object_name"] = index
            continue
        candidates: set[str] = set()
        for ref in item.get("evidence_page_refs") or []:
            if not isinstance(ref, dict):
                continue
            try:
                page_number = int(ref.get("page_number"))
            except (TypeError, ValueError):
                continue
            if (
                page_number in by_page
                and (
                    dominant_family is None
                    or _source_identifier_family(by_page[page_number]) == dominant_family
                )
            ):
                candidates.add(by_page[page_number])
        if len(candidates) == 1:
            item["object_name"] = candidates.pop()


def _word_count(value: Any) -> int:
    return len(re.findall(r"[^\W_]+(?:[-’'][^\W_]+)*", str(value or ""), re.UNICODE))


def _is_transport_placeholder(value: Any) -> bool:
    normalized = " ".join(str(value or "").casefold().split())
    return bool(re.fullmatch(r"(?:object|item|unknown)(?: \d+)?", normalized))


def _bind_visual_cues_to_source_crops(
    result: dict[str, Any],
    object_source_crops_by_id: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    """Bind a visual Naming cue to its already locked source crop.

    Naming receives one source-derived crop per object. When a model cites a
    visual cue on that crop's page, the runtime supplies the exact locked group
    id. A visual cue on another page stays unbound and validation rejects it.
    """
    for item in result.get("names") or []:
        if not isinstance(item, dict):
            continue
        evidence = item.get("category_evidence")
        if not isinstance(evidence, dict) or evidence.get("kind") != "visual_direct_cue":
            continue
        crop = (object_source_crops_by_id or {}).get(str(item.get("object_id") or ""))
        if not isinstance(crop, dict):
            continue
        group_id = str(crop.get("group_id") or "").strip()
        try:
            crop_page = int(crop.get("page_number") or 0)
            evidence_page = int(evidence.get("page_number") or 0)
        except (TypeError, ValueError):
            continue
        if group_id and crop_page > 0 and crop_page == evidence_page:
            evidence["visual_group_id"] = group_id
    return result


def isolate_naming_rows(locked_objects, result):
    """Only accept a unique proposal for a published ID. Never match by position."""
    expected = [item["object_id"] for item in locked_objects]
    if len(set(expected)) != len(expected) or not all(expected):
        raise ValueError("Naming requires unique, nonempty published IDs")
    rows = result.get("names")
    if not isinstance(rows, list):
        raise ValueError("Naming result must contain a names array")
    buckets = {oid: [] for oid in expected}
    issues = []
    for position, row in enumerate(rows):
        oid = row.get("object_id") if isinstance(row, dict) else None
        if not isinstance(oid, str) or oid not in buckets:
            issues.append({"row": position, "reason": "unissued_id"})
        else:
            buckets[oid].append(row)
    ordered = []
    for oid, matches in buckets.items():
        if len(matches) == 1:
            ordered.append(matches[0])
        else:
            issues.append({"object_id": oid, "reason": "duplicate_id" if matches else "missing_id"})
            # Existing validation keeps the current user-facing name for an empty category.
            ordered.append({"object_id": oid, "name_en": "", "name_original": ""})
    result["names"] = ordered
    return issues


def validate_locked_name_mapping(
    locked_objects: list[dict[str, Any]],
    result: dict[str, Any],
) -> dict[str, Any]:
    expected_ids = [str(item.get("object_id") or "") for item in locked_objects]
    names = result.get("names")
    if not isinstance(names, list):
        raise ValueError("Naming result must contain a names array")
    actual_ids = [str(item.get("object_id") or "") for item in names if isinstance(item, dict)]
    if (len(actual_ids) != len(names) or any(not isinstance(item.get("object_id"), str) for item in names)
            or len(set(actual_ids)) != len(names)
            or len(names) != len(expected_ids) or set(actual_ids) != set(expected_ids)):
        raise ValueError(
            f"Naming object_id sequence changed: expected {expected_ids}, got {actual_ids}"
        )

    by_id = {item["object_id"]:item for item in names}
    names = result["names"] = [by_id[oid] for oid in expected_ids]
    locked_by_id = {item["object_id"]:item for item in locked_objects}
    kitchen_cues = {
        "sink", "faucet_mixer_tap", "dishwasher", "refrigerator_freezer",
        "built_in_oven", "microwave", "cooktop", "range_hood", "other",
    }
    violations: list[dict[str, Any]] = []
    for item in names:
        index = locked_by_id[item["object_id"]].get("object_index")
        category = _without_repeated_index(item.get("name_en"), index)
        name_en_words = _word_count(category)
        original_words = _word_count(item.get("name_original"))
        if name_en_words < 1 or name_en_words > 3:
            violations.append(
                {"object_id": item["object_id"], "field": "name_en", "words": name_en_words}
            )
        elif _is_transport_placeholder(category):
            violations.append(
                {"object_id": item["object_id"], "field": "name_en", "reason": "transport_placeholder"}
            )
        if is_document_boilerplate(category) or is_software_brand_name(category):
            violations.append({
                "object_id": item["object_id"], "field": "name_en", "reason": "document_boilerplate",
            })
        if original_words > 4:
            violations.append(
                {
                    "object_id": item["object_id"],
                    "field": "name_original",
                    "words": original_words,
                }
            )
        elif original_words:
            violations.append(
                {
                    "object_id": item["object_id"],
                    "field": "name_original",
                    "words": original_words,
                }
            )
        name = category.casefold()
        category_evidence = item.get("category_evidence")
        if name in {"kitchen", "stair railing"}:
            if not isinstance(category_evidence, dict):
                violations.append({
                    "object_id": item["object_id"],
                    "field": "category_evidence",
                    "reason": "strong_category_requires_evidence",
                })
                continue
            kind = str(category_evidence.get("kind") or "")
            cue = str(category_evidence.get("cue") or "")
            visual_group_id = str(category_evidence.get("visual_group_id") or "").strip()
            try:
                page_number = int(category_evidence.get("page_number") or 0)
            except (TypeError, ValueError):
                page_number = 0
            object_pages = set(locked_by_id.get(str(item["object_id"]), {}).get("evidence_pages") or [])
            if kind not in {"literal_object_label", "visual_direct_cue"} or page_number not in object_pages:
                violations.append({
                    "object_id": item["object_id"],
                    "field": "category_evidence",
                    "reason": "category_evidence_not_object_local",
                })
            elif kind == "visual_direct_cue" and not visual_group_id:
                violations.append({
                    "object_id": item["object_id"],
                    "field": "category_evidence",
                    "reason": "visual_cue_requires_source_group",
                })
            elif name == "kitchen" and cue not in kitchen_cues:
                violations.append({
                    "object_id": item["object_id"],
                    "field": "category_evidence",
                    "reason": "kitchen_cue_not_allowed",
                })
    return {"accepted": not violations, "violations": violations}


def _without_repeated_index(name: Any, index: Any) -> str:
    name = " ".join(str(name or "").split())
    index = " ".join(str(index or "").split())
    if not index:
        return name
    prefix = re.compile(rf"^{re.escape(index)}(?=$|[\s:·,]|[–—]|\s+-)\s*[:·,–—]?\s*", re.IGNORECASE)
    while match := prefix.match(name):
        name = name[match.end():].strip()
    return name


def compose_name_preview(
    locked_objects: list[dict[str, Any]],
    result: dict[str, Any],
) -> list[dict[str, str]]:
    locked_by_id = {str(item.get("object_id") or ""): item for item in locked_objects}
    previews: list[dict[str, str]] = []
    for item in result["names"]:
        object_id = str(item["object_id"])
        object_index = str(locked_by_id[object_id].get("object_index") or "").strip()
        name_en = _without_repeated_index(item.get("name_en"), object_index)
        base = " ".join(part for part in (object_index, name_en) if part)
        previews.append({"object_id": object_id, "display_name": base})
    return previews


def build_naming_decision_audit(
    locked_objects: list[dict[str, Any]],
    result: dict[str, Any],
) -> list[dict[str, Any]]:
    """Return short, inspectable Naming grounds beside the final names.

    The source code and evidence pages come from the locked Detection input,
    while the model supplies only a concise category-selection basis.  It is
    audit data, never input to object-boundary or Estimation decisions.
    """
    locked_by_id = {
        str(item.get("object_id") or ""): item
        for item in locked_objects
        if isinstance(item, dict)
    }
    decisions: list[dict[str, Any]] = []
    for item in result.get("names") or []:
        if not isinstance(item, dict):
            continue
        object_id = str(item.get("object_id") or "")
        locked = locked_by_id.get(object_id, {})
        decisions.append({
            "object_id": object_id,
            "source_identifier": str(locked.get("object_index") or ""),
            "evidence_pages": list(locked.get("evidence_pages") or []),
            "selected_name": str(item.get("name_en") or ""),
            "name_basis": str(item.get("name_basis") or ""),
            "category_evidence": dict(item.get("category_evidence") or {}),
        })
    return decisions


def apply_name_mapping(
    detected_objects: list[dict[str, Any]],
    locked_objects: list[dict[str, Any]],
    result: dict[str, Any],
) -> None:
    """Apply valid names and preserve placeholders for isolated invalid rows."""
    validation = validate_locked_name_mapping(locked_objects, result)
    invalid_ids = {
        str(item.get("object_id") or "")
        for item in validation["violations"]
    }
    previews = compose_name_preview(locked_objects, result)
    names_by_id = {item["object_id"]: item["display_name"] for item in previews}
    current_names = {
        str(item.get("object_id") or ""): str(item.get("current_name") or "")
        for item in locked_objects
    }
    for detected_object in detected_objects:
        object_id = str(detected_object.get("object_id") or "")
        detected_object["object_name"] = (
            current_names[object_id]
            if object_id in invalid_ids
            else names_by_id[object_id]
        )


@model_calls.operation("naming")
def run_naming_lab_call(
    locked_objects: list[dict[str, Any]],
    visual_pages_by_number: dict[int, bytes] | None = None,
    object_source_crops_by_id: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    model = DEFAULT_CLAUDE_DETECTION_MODEL
    client = get_anthropic_client()
    started = time.perf_counter()
    model_locked_objects = [
        {key: value for key, value in item.items() if key != "persisted_name"}
        for item in locked_objects
    ]
    content = [
        {
            "type": "text",
            "text": (
                "Name only these already locked objects. Treat an object index or a model/name "
                "as incomplete until you identify its product category from the Detection context "
                "and local OCR. Source pages are labelled by physical page number. "
                "Return only schema JSON:\n"
                + json.dumps(model_locked_objects, ensure_ascii=False, separators=(",", ":"))
            ),
        }
    ]
    for object_id, crop in sorted((object_source_crops_by_id or {}).items()):
        if not isinstance(crop, dict) or not isinstance(crop.get("bytes"), bytes):
            continue
        content.extend([
            {
                "type": "text",
                "text": json.dumps({
                    "object_source_crop": {
                        "object_id": object_id,
                        "page_number": crop.get("page_number"),
                        "visual_group_id": crop.get("group_id"),
                        "representation_kind": crop.get("representation_kind"),
                    },
                    "crop_contract": (
                        "This is a source-derived magnifier of one already-owned Registry View. "
                        "Use it only to name that locked object. It cannot change boundaries."
                    ),
                }),
            },
            {
                "type": "image",
                "source": {
                    "type": "base64", "media_type": "image/jpeg",
                    "data": base64.b64encode(crop["bytes"]).decode("ascii"),
                },
            },
        ])
    for page_number, page_bytes in sorted((visual_pages_by_number or {}).items()):
        content.extend([
            {
                "type": "text",
                "text": json.dumps({
                    "annotated_source_evidence_page": page_number,
                    "overlay_contract": (
                        "Each outlined label is a locked object_id. The overlay identifies "
                        "already-owned Views and is not a request to change object boundaries."
                    ),
                }),
            },
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(page_bytes).decode("ascii")}},
        ])
    max_tokens = min(
        _NAMING_MAX_OUTPUT_TOKENS,
        max(_NAMING_MIN_OUTPUT_TOKENS, len(locked_objects) * _NAMING_OUTPUT_TOKENS_PER_OBJECT),
    )
    request = {
        "model": model,
        "temperature": 0,
        "system": load_naming_prompt(),
        "messages": [{"role": "user", "content": content}],
        "output_config": {
            "format": {
                "type": "json_schema",
                "schema": strip_schema_for_claude(NAMING_RESULT_SCHEMA),
            }
        },
    }
    attempts: list[dict[str, Any]] = []

    def send(output_budget: int):
        model_calls.bind(attempt=len(attempts) + 1)
        response = create_claude_message(client, max_tokens=output_budget, **request)
        usage = getattr(response, "usage", None)
        attempts.append({
            "stop_reason": getattr(response, "stop_reason", None),
            "max_tokens": output_budget,
            "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
            "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
        })
        return response

    response = send(max_tokens)
    try:
        result = json.loads(extract_text_from_claude_response(response))
    except (json.JSONDecodeError, RuntimeError) as initial_error:
        model_calls.event("naming_rejected", error=True, **model_calls.failure(initial_error))
        if attempts[-1]["stop_reason"] != "max_tokens" or max_tokens >= _NAMING_MAX_OUTPUT_TOKENS:
            raise NamingResponseError(initial_error, model=model, attempts=attempts) from initial_error
        try:
            response = send(min(_NAMING_MAX_OUTPUT_TOKENS, max_tokens * 2))
            result = json.loads(extract_text_from_claude_response(response))
        except (json.JSONDecodeError, RuntimeError) as retry_error:
            raise NamingResponseError(retry_error, model=model, attempts=attempts) from retry_error
    duration_seconds = round(time.perf_counter() - started, 3)
    issues = isolate_naming_rows(locked_objects, result)
    result = _bind_visual_cues_to_source_crops(result, object_source_crops_by_id)
    validation = validate_locked_name_mapping(locked_objects, result)
    if issues:
        validation["id_issues"] = issues
        validation["accepted"] = False
    return {
        "lab_version": NAMING_LAB_VERSION,
        "model": str(getattr(response, "model", None) or model),
        "duration_seconds": duration_seconds,
        "input_tokens": sum(attempt["input_tokens"] for attempt in attempts),
        "output_tokens": sum(attempt["output_tokens"] for attempt in attempts),
        "provider_attempts": attempts,
        "validation": validation,
        "names": result["names"],
        "naming_decision_audit": build_naming_decision_audit(locked_objects, result),
        "preview": compose_name_preview(locked_objects, result),
    }
