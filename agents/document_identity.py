from __future__ import annotations

import base64
import html
import json
import re
import time
from io import BytesIO
from pathlib import Path
from typing import Any

from agents.anthropic_adapter import (
    DEFAULT_CLAUDE_DETECTION_MODEL,
    extract_text_from_claude_response,
    get_anthropic_client,
    get_secret,
    strip_schema_for_claude,
)
from agents.multilingual_evidence import multilingual_fallback_signal
from agents.document_boilerplate import is_document_boilerplate, is_software_brand_name


DOCUMENT_IDENTITY_VERSION = "document_identity_v11_12_project_cell_credit"
DOCUMENT_IDENTITY_PROMPT_PATH = Path(__file__).parent / "prompts" / "document_identity_prompt.md"
_FIELDS = ("project_name", "client", "design_partner", "author", "document_date")
_PROJECT_ADDRESS_FIELD = "project_address"
_MODEL_FIELDS = (*_FIELDS, _PROJECT_ADDRESS_FIELD)
_CORNERS = ("top_left", "top_right", "bottom_left", "bottom_right")
_ORDER_LABEL_RE = re.compile(r"(?:order|заказ)(?:\s+(?:no\.?|number|№))?", re.I)
_ORDER_VALUE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_/-]{1,63}$")

DOCUMENT_IDENTITY_RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": list(_MODEL_FIELDS),
    "properties": {
        field: {
            "type": "object",
            "additionalProperties": False,
            "required": ["value", "source_page", "source_corner", "source_label", "evidence_note"],
            "properties": {
                "value": {"type": "string"},
                "source_page": {"type": "integer", "minimum": 0},
                "source_corner": {"type": "string"},
                "source_label": {"type": "string"},
                "evidence_note": {"type": "string"},
            },
        }
        for field in _MODEL_FIELDS
    },
}


def load_document_identity_prompt() -> str:
    return DOCUMENT_IDENTITY_PROMPT_PATH.read_text(encoding="utf-8").strip()


def unknown_document_identity() -> dict[str, dict[str, Any]]:
    return {
        field: {
            "value": "unknown", "source_page": 0,
            "source_corner": "", "source_label": "",
        }
        for field in _FIELDS
    }


def merge_document_identity_fallback(
    deterministic_identity: dict[str, dict[str, Any]],
    visual_identity: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Let bounded title-block vision fill gaps, never replace proven fields."""
    merged = {
        field: dict(deterministic_identity.get(field) or unknown_document_identity()[field])
        for field in _FIELDS
    }
    for field in _FIELDS:
        if is_document_boilerplate(merged[field].get("value")):
            merged[field] = unknown_document_identity()[field]
        if str(merged[field].get("value") or "unknown").casefold() != "unknown":
            continue
        candidate = visual_identity.get(field)
        if (isinstance(candidate, dict)
                and str(candidate.get("value") or "unknown").casefold() != "unknown"
                and not is_document_boilerplate(candidate.get("value"))):
            merged[field] = dict(candidate)
    return merged


def document_identity_multilingual_signal(ocr_package: dict[str, Any]) -> dict[str, int | bool]:
    """Gate visual identity fallback from Fusion text, never from missing fields."""
    evidence = ocr_package.get("evidence") if isinstance(ocr_package, dict) else {}
    values: list[object] = []
    if isinstance(evidence, dict):
        for kind in ("text_blocks", "literal_items"):
            values.extend(
                item.get("text")
                for item in evidence.get(kind) or []
                if isinstance(item, dict)
            )
    return multilingual_fallback_signal(values)


def _ocr_rows(ocr_package: dict[str, Any]) -> list[tuple[int, list[list[str]]]]:
    evidence = ocr_package.get("evidence") if isinstance(ocr_package, dict) else None
    if not isinstance(evidence, dict):
        return []
    rows: list[tuple[int, list[list[str]]]] = []
    for kind in ("text_blocks", "literal_items"):
        for item in evidence.get(kind) or []:
            if not isinstance(item, dict):
                continue
            try:
                page_number = int(item.get("page_number"))
            except (TypeError, ValueError):
                continue
            raw = html.unescape(str(item.get("text") or ""))
            raw = re.sub(r"(?i)<br\s*/?>", "\n", raw)
            raw = re.sub(r"(?i)</tr\s*>", "\n", raw)
            raw = re.sub(r"(?i)</(?:td|th)\s*>", "|", raw)
            plain = re.sub(r"<[^>]+>", " ", raw)
            table_rows = [
                [" ".join(cell.split()) for cell in line.split("|") if " ".join(cell.split())]
                for line in plain.splitlines()
            ]
            table_rows = [
                [cell for cell in row if not is_document_boilerplate(
                    cell, context=" ".join(part for nearby in table_rows[max(0, index-1):index+2] for part in nearby),
                )]
                for index, row in enumerate(table_rows)
            ]
            table_rows = [row for row in table_rows if row]
            if table_rows:
                rows.append((page_number, table_rows))
    return rows


def _ocr_title_block_entries(ocr_package: dict[str, Any]) -> list[dict[str, Any]]:
    """Return positioned title-block candidates from existing OCR/native text.

    This does not run another model.  The OCR package already carries native
    PDF spans and Mistral literals in rendered-page coordinates.  We use only
    the lower-right/central title-block zone, deliberately excluding ordinary
    drawing annotation from document identity.
    """
    evidence = ocr_package.get("evidence") if isinstance(ocr_package, dict) else None
    if not isinstance(evidence, dict):
        return []
    raw_entries: list[dict[str, Any]] = []
    seen: set[tuple[object, ...]] = set()
    for kind in ("text_blocks", "literal_items"):
        for item in evidence.get(kind) or []:
            if not isinstance(item, dict):
                continue
            try:
                page_number = int(item.get("page_number"))
            except (TypeError, ValueError):
                continue
            bbox = item.get("bbox") if isinstance(item.get("bbox"), dict) else {}
            try:
                left = float(bbox["top_left_x"])
                top = float(bbox["top_left_y"])
                right = float(bbox["bottom_right_x"])
                bottom = float(bbox["bottom_right_y"])
            except (KeyError, TypeError, ValueError):
                continue
            raw = str(item.get("text") or "")
            texts = [" ".join(html.unescape(raw).split())]
            # OCR can enclose the subject and view in one title-block table cell.
            # Keep that real cell boundary, without treating unrelated table cells
            # (signatures, sheet numbers, etc.) as new generic identity candidates.
            # Coordinates remain those of the source table, not invented cell boxes.
            for cell in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]\s*>", raw, re.I | re.S):
                plain = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", cell)).split())
                if _SUBJECT_AND_VIEW.fullmatch(plain):
                    texts.append(plain)
            if right <= left or bottom <= top:
                continue
            for text in texts:
                if not text:
                    continue
                key = (page_number, text, round(left), round(top), round(right), round(bottom))
                if key in seen:
                    continue
                seen.add(key)
                raw_entries.append({
                    "page_number": page_number, "text": text,
                    "left": left, "top": top, "right": right, "bottom": bottom,
                })
    page_extents: dict[int, tuple[float, float]] = {}
    for entry in raw_entries:
        page = int(entry["page_number"])
        max_right, max_bottom = page_extents.get(page, (0.0, 0.0))
        page_extents[page] = (max(max_right, entry["right"]), max(max_bottom, entry["bottom"]))
    return [
        entry for entry in raw_entries
        if not is_document_boilerplate(entry["text"]) and (
            (extent := page_extents.get(int(entry["page_number"]))) is not None
            and entry["top"] >= extent[1] * 0.78
            and entry["right"] >= extent[0] * 0.35
            and not (is_software_brand_name(entry["text"]) and is_document_boilerplate(
                entry["text"],
                context=" ".join(
                    nearby["text"] for nearby in raw_entries
                    if nearby["page_number"] == entry["page_number"]
                    and max(entry["top"], nearby["top"]) - min(entry["bottom"], nearby["bottom"]) <= 40
                    and min(entry["right"], nearby["right"]) > max(entry["left"], nearby["left"])
                ),
            ))
        )
    ]


_TITLE_BLOCK_ADDRESS_RE = re.compile(
    r"(?:\baddress\b|\bby\s+address\b|адрес(?:у|:)?|по\s+адресу|"
    r"ул(?:ица|\.)?|просп(?:ект|\.)?|street|st\.)",
    re.IGNORECASE,
)
_TITLE_BLOCK_DESIGN_RE = re.compile(
    r"(?:arch(?:i|itect|itecture)|архи|архитект|дизайн|designer?|design|"
    r"bureau|бюро|проектн|עיצוב|אדריכל)",
    re.IGNORECASE,
)
_TITLE_BLOCK_ORGANIZATION_RE = re.compile(
    r"(?:\b(?:llc|ltd|inc|corp|studio|bureau)\b|ооо|зао|ао|ип|бюро|студия|"
    r"компания|company)",
    re.IGNORECASE,
)
_TITLE_BLOCK_ADMIN_RE = re.compile(
    r"(?:архитектурная\s+часть|architectural\s+part|stage|стадия|лист(?:ов)?|"
    r"изм\.?|кол\.?(?:уч\.)?|подпись|дата|architect|дизайнер|designer|"
    r"док\.?|sheet|revision|gspublisherversion)",
    re.IGNORECASE,
)
_TITLE_BLOCK_DESIGN_PERSON_ROLE_RE = re.compile(
    r"(?:architect|архитектор|дизайнер|designer|design\s+lead)",
    re.IGNORECASE,
)
_TITLE_BLOCK_AUTHOR_ROLE_RE = re.compile(
    r"(?:\bauthor\b|автор|drawn\s+by|разработал)",
    re.IGNORECASE,
)
_TITLE_BLOCK_PERSON_RE = re.compile(
    r"(?:^[A-ZА-ЯЁ]\.?\s*[A-Za-zА-Яа-яЁё-]{2,}$|"
    r"^[A-ZА-ЯЁ][a-zа-яё-]{1,}\s+[A-ZА-ЯЁ][a-zа-яё-]{1,}$)"
)


def _identity_value(entry: dict[str, Any], *, source_label: str) -> dict[str, Any]:
    return {
        "value": str(entry["text"]),
        "source_page": int(entry["page_number"]),
        "source_corner": "ocr_title_block",
        "source_label": source_label,
    }


_DRAWING_VIEW = (
    r"(?:общий\s+вид|фронтальный\s+вид|боковой\s+вид|"
    r"вид\s+(?:сбоку|спереди|сзади|сверху|снизу)|аксонометрия|изометрия|"
    r"(?:general|front(?:al)?|side|rear|top|bottom|isometric|axonometric)\s+view)"
)
_VIEW_ONLY = re.compile(rf"^{_DRAWING_VIEW}[\s.]*$", re.I)
_SUBJECT_AND_VIEW = re.compile(rf"^(.+?)\s*[,.:;-]?\s+({_DRAWING_VIEW})[\s.]*$", re.I)


def _repeated_title_block_subject(
    entries: list[dict[str, Any]], *, page_count: int,
) -> tuple[dict[str, Any] | None, set[int]]:
    """Find a common subject bound to changing view captions, not a sheet footer."""
    bound_entries: set[int] = set()
    by_page: dict[int, dict[str, dict[str, Any]]] = {}
    page_entries: dict[int, list[dict[str, Any]]] = {}
    for entry in entries:
        page_entries.setdefault(int(entry["page_number"]), []).append(entry)
    for entry in entries:
        text = str(entry["text"]).strip()
        if _VIEW_ONLY.fullmatch(text):
            continue
        combined = _SUBJECT_AND_VIEW.fullmatch(text)
        if combined:
            subject = combined.group(1).strip(" ,.:;-")
            view_caption = combined.group(2).casefold()
        else:
            # OCR may return the model name and its view as separate blocks.
            attached_views = [
                other for other in page_entries[int(entry["page_number"])]
                if _VIEW_ONLY.fullmatch(other["text"])
                and 0 <= other["top"] - entry["bottom"] <= max(40, 2.5 * (entry["bottom"] - entry["top"]))
                and min(entry["right"], other["right"]) > max(entry["left"], other["left"])
            ]
            if not attached_views:
                continue
            subject = text
            view_caption = min(attached_views, key=lambda row: row["top"])["text"].strip(" .").casefold()
        if (not 2 <= len(subject) <= 80 or len(re.sub(r"[^A-Za-zА-Яа-яЁёא-ת]", "", subject)) < 2
                or is_document_boilerplate(subject) or is_software_brand_name(subject)
                or any(pattern.search(subject) for pattern in (
                    _TITLE_BLOCK_ADDRESS_RE, _TITLE_BLOCK_DESIGN_RE,
                    _TITLE_BLOCK_ORGANIZATION_RE, _TITLE_BLOCK_ADMIN_RE,
                ))):
            continue
        bound_entries.add(id(entry))
        by_page.setdefault(int(entry["page_number"]), {})[subject.casefold()] = {**entry, "text": subject, "_view_caption": view_caption}
    occurrences: dict[str, list[dict[str, Any]]] = {}
    for subjects in by_page.values():
        for key, entry in subjects.items():
            occurrences.setdefault(key, []).append(entry)
    ranked = sorted(occurrences.values(), key=lambda rows: -len(rows))
    if (not ranked or len(ranked[0]) < 2 or len(ranked[0]) <= page_count / 2
            or (len(ranked) > 1 and len(ranked[0]) == len(ranked[1]))):
        return None, bound_entries
    if len({row["_view_caption"] for row in ranked[0]}) < 2:
        return None, bound_entries
    return _identity_value(ranked[0][0], source_label="REPEATED_TITLE_BLOCK_SUBJECT"), bound_entries


def _derive_semantic_title_block_identity(
    identity: dict[str, dict[str, Any]],
    ocr_package: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Fill useful title-block roles when a drawing omits formal field labels.

    Explicitly-labelled values, resolved earlier, always win.  The fallback is
    intentionally evidence-shaped rather than optimistic: architecture/design
    organisations are Partner candidates, a non-design organisation directly
    attached to an address is a Client candidate, and a document-title phrase
    is Project.  The address itself is a Project fallback only when no title
    survives the filters.
    """
    entries = _ocr_title_block_entries(ocr_package)
    if not entries:
        return identity

    if identity["design_partner"]["value"] == "unknown":
        partner_candidates = [
            entry for entry in entries
            if _TITLE_BLOCK_DESIGN_RE.search(entry["text"])
            and _TITLE_BLOCK_ORGANIZATION_RE.search(entry["text"])
            and not _TITLE_BLOCK_ADMIN_RE.search(entry["text"])
        ]
        if partner_candidates:
            # Prefer the most title-block-like candidate, not a nearby callout.
            partner = max(partner_candidates, key=lambda entry: (entry["bottom"], entry["right"]))
            identity["design_partner"] = _identity_value(
                partner, source_label="SEMANTIC_DESIGN_ORGANIZATION",
            )
        else:
            # A named designer can be the design partner for a sole-practitioner
            # dossier.  Do not repurpose an explicit Author/Drawn-by row.
            design_people: list[dict[str, Any]] = []
            for role in entries:
                if (
                    not _TITLE_BLOCK_DESIGN_PERSON_ROLE_RE.search(role["text"])
                    or _TITLE_BLOCK_AUTHOR_ROLE_RE.search(role["text"])
                ):
                    continue
                for candidate in entries:
                    if candidate["page_number"] != role["page_number"]:
                        continue
                    same_row = abs(
                        (candidate["top"] + candidate["bottom"]) / 2
                        - (role["top"] + role["bottom"]) / 2
                    ) <= 30
                    near_role = -40 <= candidate["left"] - role["right"] <= 280
                    if same_row and near_role and _TITLE_BLOCK_PERSON_RE.fullmatch(candidate["text"]):
                        design_people.append(candidate)
            if design_people:
                partner = max(design_people, key=lambda entry: (entry["bottom"], entry["right"]))
                identity["design_partner"] = _identity_value(
                    partner, source_label="SEMANTIC_DESIGN_PERSON",
                )

    if identity["client"]["value"] == "unknown":
        address_entries = [
            entry for entry in entries if _TITLE_BLOCK_ADDRESS_RE.search(entry["text"])
        ]
        address_linked_candidates: list[dict[str, Any]] = []
        for address in address_entries:
            address_linked_candidates.extend(
                entry for entry in entries
                if entry["page_number"] == address["page_number"]
                and 0 <= address["top"] - entry["bottom"] <= 100
                and _TITLE_BLOCK_ORGANIZATION_RE.search(entry["text"])
                and not _TITLE_BLOCK_DESIGN_RE.search(entry["text"])
            )
        if address_linked_candidates:
            client = min(
                address_linked_candidates,
                key=lambda entry: min(
                    address["top"] - entry["bottom"]
                    for address in address_entries
                    if address["page_number"] == entry["page_number"]
                ),
            )
            identity["client"] = _identity_value(
                client, source_label="ADDRESS_ASSOCIATED_ORGANIZATION",
            )
        else:
            client_candidates = [
                entry for entry in entries
                if _TITLE_BLOCK_ORGANIZATION_RE.search(entry["text"])
                and not _TITLE_BLOCK_DESIGN_RE.search(entry["text"])
                and not _TITLE_BLOCK_ADMIN_RE.search(entry["text"])
            ]
            if client_candidates:
                client = max(client_candidates, key=lambda entry: (entry["bottom"], entry["right"]))
                identity["client"] = _identity_value(
                    client, source_label="SEMANTIC_NON_DESIGN_ORGANIZATION",
                )

    if identity["project_name"]["value"] == "unknown":
        repeated, view_subjects = _repeated_title_block_subject(
            entries, page_count=len({page for page, _ in _ocr_rows(ocr_package)}),
        )
        if repeated:
            identity["project_name"] = repeated

    if identity["project_name"]["value"] == "unknown":
        project_candidates = [
            entry for entry in entries
            if len(re.sub(r"[^A-Za-zА-Яа-яЁёא-ת]", "", entry["text"])) >= 5
            and id(entry) not in view_subjects
            and not re.search(r"<t(?:able|r|d|h)\b", entry["text"], re.I)
            and not _VIEW_ONLY.fullmatch(entry["text"])
            and not _SUBJECT_AND_VIEW.fullmatch(entry["text"])
            and not is_software_brand_name(entry["text"])
            and not _TITLE_BLOCK_ADDRESS_RE.search(entry["text"])
            and not _TITLE_BLOCK_DESIGN_RE.search(entry["text"])
            and not _TITLE_BLOCK_ORGANIZATION_RE.search(entry["text"])
            and not _TITLE_BLOCK_ADMIN_RE.search(entry["text"])
        ]
        if project_candidates:
            project = max(
                project_candidates,
                key=lambda entry: (entry["bottom"], entry["right"] - entry["left"]),
            )
            identity["project_name"] = _identity_value(
                project, source_label="TITLE_BLOCK_DOCUMENT_TITLE",
            )
        else:
            address_entries = [
                entry for entry in entries if _TITLE_BLOCK_ADDRESS_RE.search(entry["text"])
            ]
            if address_entries:
                project = max(address_entries, key=lambda entry: (entry["bottom"], entry["right"]))
                identity["project_name"] = _identity_value(
                    project, source_label="ADDRESS_AS_PROJECT_FALLBACK",
                )
    return identity


def _is_administrative_label(value: str) -> bool:
    normalized = value.casefold()
    return any(marker in normalized for marker in (
        "project", "item no", "project no", "drawing name", "file name",
        "date", "scale", "sheet no", "revision", "chief arch", "architect",
        "title", "document status", "dwg no", "approved by", "created by",
        "technical reference",
    ))


def _first_project_value(rows: list[list[str]]) -> str:
    for row_index, row in enumerate(rows):
        for cell_index, cell in enumerate(row):
            if not re.fullmatch(r"project(?:\s+name)?", cell, re.I):
                continue
            for candidate in row[cell_index + 1:]:
                if not _is_administrative_label(candidate) and re.search(r"[A-Za-zА-Яа-яЁё]", candidate):
                    return candidate
            for following in rows[row_index + 1:row_index + 3]:
                for candidate in following:
                    if not _is_administrative_label(candidate) and re.search(r"[A-Za-zА-Яа-яЁё]", candidate):
                        return candidate
    return ""


def _first_document_title(rows: list[list[str]]) -> str:
    """Return only a value locally attached to an explicit Title label."""
    for row_index, row in enumerate(rows):
        for cell_index, cell in enumerate(row):
            if not re.fullmatch(r"(?:document\s+)?title", cell, re.I):
                continue
            for candidate in row[cell_index + 1:]:
                if not _is_administrative_label(candidate) and re.search(
                    r"[A-Za-zА-Яа-яЁё]", candidate,
                ):
                    return candidate
            for following in rows[row_index + 1:row_index + 3]:
                for candidate in following:
                    if not _is_administrative_label(candidate) and re.search(
                        r"[A-Za-zА-Яа-яЁё]", candidate,
                    ):
                        return candidate
    return ""


def _first_order_identifier(rows: list[list[str]]) -> str:
    """Return a package ID only when OCR explicitly labels it as an order.

    An order is not generally a client or author.  It is, however, a useful
    project identifier when the same explicitly labelled value is repeated
    across the document and no project field exists.  Numeric values are safe
    here precisely because the adjacent label supplies their meaning.
    """
    for row in rows:
        for cell_index, cell in enumerate(row):
            normalized = " ".join(cell.split())
            direct = re.fullmatch(
                r"(?:order|заказ)(?:\s+(?:no\.?|number|№))?\s*[:#№-]?\s*"
                r"([A-Za-z0-9][A-Za-z0-9_/-]{1,63})",
                normalized,
                re.I,
            )
            if direct and _ORDER_VALUE_RE.fullmatch(direct.group(1)):
                return direct.group(1)
            if not _ORDER_LABEL_RE.fullmatch(normalized):
                continue
            for candidate in row[cell_index + 1:]:
                value = " ".join(candidate.split())
                if _ORDER_VALUE_RE.fullmatch(value):
                    return value
    return ""


def derive_document_identity_from_ocr(ocr_package: dict[str, Any]) -> dict[str, Any]:
    """Extract documented identity roles and evidence-backed common subjects."""
    identity = unknown_document_identity()
    project_candidates: list[tuple[int, str]] = []
    title_candidates_by_page: dict[int, set[str]] = {}
    order_candidates_by_page: dict[int, set[str]] = {}
    ocr_rows = _ocr_rows(ocr_package)
    for page_number, rows in ocr_rows:
        project = _first_project_value(rows)
        if project:
            project_candidates.append((page_number, project))
        title = _first_document_title(rows)
        if title:
            title_candidates_by_page.setdefault(page_number, set()).add(title)
        order = _first_order_identifier(rows)
        if order:
            order_candidates_by_page.setdefault(page_number, set()).add(order)
    if project_candidates:
        counts: dict[str, int] = {}
        for _, value in project_candidates:
            counts[value] = counts.get(value, 0) + 1
        value = max(counts, key=counts.get)
        source_page = next(page for page, candidate in project_candidates if candidate == value)
        identity["project_name"] = {
            "value": value,
            "source_page": source_page,
            "source_corner": "ocr_title_block",
            "source_label": "PROJECT",
        }
    elif title_candidates_by_page:
        # A sheet Title can name a local detail rather than the document. Only
        # one identical, explicitly labelled value repeated on a strict page
        # majority is promoted to Project identity.
        page_count = len({page for page, _ in ocr_rows})
        unambiguous_titles = {
            page: next(iter(values))
            for page, values in title_candidates_by_page.items()
            if len(values) == 1
        }
        counts: dict[str, int] = {}
        for value in unambiguous_titles.values():
            counts[value] = counts.get(value, 0) + 1
        ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        value, frequency = ranked[0] if ranked else ("", 0)
        unique_winner = len(ranked) == 1 or ranked[0][1] > ranked[1][1]
        if page_count and unique_winner and frequency > page_count / 2:
            source_page = next(
                page for page, candidate in unambiguous_titles.items()
                if value == candidate
            )
            identity["project_name"] = {
                "value": value,
                "source_page": source_page,
                "source_corner": "ocr_title_block",
                "source_label": "TITLE",
            }
    if (
        identity["project_name"]["value"] == "unknown"
        and order_candidates_by_page
    ):
        # A generic order reference on one sheet is not a project.  A common
        # order label on a strict majority of the document is a stable package
        # identifier and is more useful than leaving the project unknown.
        page_count = len({page for page, _ in ocr_rows})
        counts: dict[str, int] = {}
        for values in order_candidates_by_page.values():
            for value in values:
                counts[value] = counts.get(value, 0) + 1
        value, frequency = max(counts.items(), key=lambda item: item[1])
        if page_count and frequency > page_count / 2:
            source_page = next(
                page for page, values in order_candidates_by_page.items()
                if value in values
            )
            identity["project_name"] = {
                "value": f"Order {value}",
                "source_page": source_page,
                "source_corner": "ocr_title_block",
                "source_label": "ORDER",
            }
    identity = _derive_semantic_title_block_identity(identity, ocr_package)
    return {
        "model": "deterministic_ocr_title_block_v4_semantic_fallback",
        "duration_seconds": 0.0,
        "input_tokens": 0,
        "output_tokens": 0,
        "identity": identity,
        "crop_audit": [],
    }


def _sample_page_numbers(page_count: int) -> list[int]:
    if page_count <= 0:
        return []
    selected = set(range(1, min(page_count, 3) + 1))
    selected.add(page_count)
    return sorted(selected)


def build_document_identity_title_block_crops(
    page_images: list[bytes],
    *,
    max_side: int = 1200,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return bounded corner crops for a title-block-only metadata pass.

    This intentionally samples document administration, not object Islands. It
    runs after Detection is persisted and has no authority over objects.
    """
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return [], [{"reason": "Pillow unavailable"}]

    crops: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []
    for page_number in _sample_page_numbers(len(page_images)):
        try:
            with Image.open(BytesIO(page_images[page_number - 1])) as image:
                ImageOps.exif_transpose(image, in_place=True)
                width, height = image.size
                crop_width, crop_height = max(1, round(width * 0.32)), max(1, round(height * 0.36))
                for corner in _CORNERS:
                    left = 0 if "left" in corner else width - crop_width
                    top = 0 if "top" in corner else height - crop_height
                    crop = image.crop((left, top, left + crop_width, top + crop_height)).convert("RGB")
                    crop.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
                    output = BytesIO()
                    crop.save(output, format="JPEG", quality=85)
                    crops.append({
                        "page_number": page_number,
                        "corner": corner,
                        "bytes": output.getvalue(),
                    })
                    audit.append({
                        "page_number": page_number,
                        "corner": corner,
                        "source_dimensions": {"width": width, "height": height},
                        "crop_dimensions": {"width": crop.width, "height": crop.height},
                    })
        except Exception as exc:
            audit.append({"page_number": page_number, "reason": type(exc).__name__})
    return crops, audit


def _validate_identity_field(field, item, allowed_pages, allowed_corners):
    if not isinstance(item, dict) or set(item) - {"evidence_note"} != {
        "value", "source_page", "source_corner", "source_label",
    }:
        raise ValueError("Document identity field is invalid")
    if not isinstance(item["value"], str):
        raise ValueError("Document identity value is invalid")
    value = " ".join(item["value"].split())
    if not value:
        return unknown_document_identity()["project_name"], "empty normalized to unknown"
    source_label = " ".join(str(item.get("source_label") or "").split())
    source_corner = str(item.get("source_corner") or "")
    try:
        source_page = int(item.get("source_page"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Document identity source page is invalid") from exc
    if len(value) > 160:
        raise ValueError("Document identity value is invalid")
    if re.search(r"</?(?:table|tr|td|th|br)\b", value, re.I) or is_document_boilerplate(value):
        return unknown_document_identity()["project_name"], "document boilerplate or markup"
    if value.casefold() == "unknown":
        discarded = bool(source_page or source_corner or source_label)
        reason = "unknown with citation removed" if discarded else "unknown"
        return unknown_document_identity()["project_name"], reason
    if source_page not in allowed_pages or source_corner not in allowed_corners or not source_label:
        raise ValueError("Document identity populated value needs visible title-block evidence")
    non_identity_labels = ("file name", "drawing name", "sheet no", "revision")
    administrative_role = re.match(
        r"^(?:paper\s+(?:size|format)|sheet\s+(?:size|format)|format|формат|scale|масштаб|software|программа)\b",
        source_label, re.I,
    )
    if administrative_role or any(marker in source_label.casefold() for marker in non_identity_labels):
        raise ValueError("Document identity value cites a non-identity title-block label")
    if field == _PROJECT_ADDRESS_FIELD and re.search(
        r"\b(?:studio|architect(?:s|'s)?|designer(?:s|'s)?|issuer|company)\s+(?:contact|office|address)\b",
        source_label, re.I,
    ):
        raise ValueError("Project location cites the issuing organisation's contact details")
    if field == "design_partner":
        value = re.sub(r"(?<!\w)[A-Za-z]+(?!\w)", lambda word: (
            word[0].capitalize() if word[0].islower() else word[0]
        ), value)
    return {
        "value": value,
        "source_page": source_page,
        "source_corner": source_corner,
        "source_label": source_label,
    }, "accepted"


_DESIGN_CREDIT = re.compile(
    r"designer|design architect|interior designer|(?:chief|lead) (?:arch\.?|architect)|"
    r"дизайнер|дизайнер интерьера|главный архитектор(?: проекта)?|ה?מעצב[ת]?|אדריכל(?:ית)? (?:אחראי[ת]?|ראשי[ת]?)", re.I,
)
_PRACTICE_CREDIT = re.compile(
    r"\b(?:design(?:ed)? by|(?:design|architecture) studio|architects?|designer|design partner|"
    r"архитектор|архитектурное бюро|дизайнер|студия дизайна|אדריכל(?:ים|ית)?|ה?מעצב[ת]?|סטודיו)\b", re.I,
)


def _verified_site_line(project, fields, ocr_package):
    """Recover a missing citation only for a literal subline of this project cell."""
    site = fields.get(_PROJECT_ADDRESS_FIELD, {})
    if (project["value"] == "unknown" or site.get("source_page") != 0 or site.get("source_label")
            or site.get("source_corner") or not isinstance(site.get("value"), str)
            or site["value"].strip().casefold() in {"", "unknown"}
            or not re.fullmatch(r"project(?: name)?|(?:название )?проекта?|(?:שם ה)?פרויי?קט|שם העבודה",
                                project["source_label"].strip(" :"), re.I)):
        return None
    # Notes narrow the search. Neither a paraphrase nor a transliteration supplies the value.
    notes = [str(fields[k].get("evidence_note") or "") for k in ("project_name", _PROJECT_ADDRESS_FIELD)]
    if not all(notes) or re.search(r"\b(?:office|contact|imprint|офис|контакт|משרד)\b", notes[1], re.I):
        return None
    evidence = ocr_package.get("evidence")
    paired = evidence.get("paired_ocr") if isinstance(evidence, dict) else None
    readings = paired.get("readings") if isinstance(paired, dict) else None
    if not isinstance(readings, list):
        return None
    labels, anchors, lines = set(), set(), set()
    for row in readings:
        if (not isinstance(row, dict) or row.get("page_number") != project["source_page"]
                or row.get("coordinate_basis") != "page_pixels"):
            continue
        text = " ".join(str(row.get("text") or "").split())
        anchor = text.casefold() == project["value"].casefold()
        label = text.strip(" :").casefold() == project["source_label"].strip(" :").casefold()
        if not label and not anchor and (not text or not all(text in note for note in notes)):
            continue
        box = row.get("bbox")
        if not isinstance(box, dict):
            continue
        try:
            x, y, r, b = (int(box[k]) for k in ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y"))
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
        if not (0 <= x < r and 0 <= y < b):
            continue
        if label:
            labels.add((x, y, r, b))
        elif anchor:
            anchors.add((x, y, r, b))
        elif any(ch.isalpha() for ch in text) and "@" not in text:
            lines.add((text, x, y, r, b))
    # Repeated building names and logos elsewhere on the page are not project cells.
    # Require the credited field label immediately above or alongside this name.
    anchors = {(x, y, r, b) for x, y, r, b in anchors
               if any(y - (b-y) <= bottom <= b and max(left-r, x-right) <= 3*(b-y)
                      for left, _, right, bottom in labels)}
    if len(anchors) != 1:
        return None
    left, top, right, bottom = anchors.pop()
    nearby = {text for text, x, y, r, b in lines if 0 <= y - bottom <= bottom - top
              and x <= (left + right) / 2 <= r and left <= (x + r) / 2 <= right}
    # OCR can deliver a whole line and its individual words.
    if not nearby:
        return None
    literal = max(nearby, key=len)
    if not all(t in literal for t in nearby) or len(literal) > 160:
        return None
    if is_document_boilerplate(literal) or re.search(r"<[^>]*>", literal):
        return None
    return {**project, "value": literal}


def validate_document_identity(
    result: object,
    *,
    allowed_pages: set[int],
    allowed_corners: set[str],
    field_audit: dict | None = None,
    ocr_package: dict | None = None,
) -> dict[str, dict[str, Any]]:
    if not isinstance(result, dict):
        raise ValueError("Document identity result is invalid")
    if not result.keys() & set(_MODEL_FIELDS) or result.keys() - set(_MODEL_FIELDS):
        raise ValueError("Unexpected document identity fields")
    normalized = {}
    for field in _MODEL_FIELDS:
        if field == _PROJECT_ADDRESS_FIELD and field not in result:
            continue
        item = result.get(field)
        supplied = item if isinstance(item, dict) else {}
        # Keep only bounded document evidence in telemetry. The field note never enters metadata.
        row = {k: v[:240] if isinstance(v, str) else v for k, v in supplied.items()
               if k in {"value", "source_page", "source_corner", "source_label", "evidence_note"}
               and isinstance(v, (int, str))}
        try:
            value, decision = _validate_identity_field(field, item, allowed_pages, allowed_corners)
        except (ValueError, OverflowError) as exc:
            row.update(decision="rejected", error=str(exc), validated_value="unknown")
            if field != _PROJECT_ADDRESS_FIELD:
                normalized[field] = unknown_document_identity()[field]
            elif isinstance(ocr_package, dict) and isinstance(item, dict):
                recovered = _verified_site_line(normalized["project_name"], result, ocr_package)
                if recovered:
                    address, decision = _validate_identity_field(field, recovered, allowed_pages, allowed_corners)
                    if decision == "accepted":
                        normalized[field] = address
                        row.update(decision="verified_project_subline", validated_value=address["value"],
                                   recovered_page=address["source_page"], recovered_label=address["source_label"],
                                   original_error=row.pop("error"))
        else:
            normalized[field] = value
            row.update(decision=decision, validated_value=value["value"])
        if field_audit is not None:
            field_audit[field] = row
    project, partner = normalized["project_name"], normalized["design_partner"]
    if (partner["value"] != "unknown" and partner["value"].casefold() == project["value"].casefold()
            and not _PRACTICE_CREDIT.search(partner["source_label"])
            and (partner["source_label"].casefold() in {"project", partner["value"].casefold()}
                 or re.search(r"\b(?:logo|imprint|contact|логотип|לוגו)\b", partner["source_label"], re.I))):
        normalized["design_partner"] = unknown_document_identity()["design_partner"]
        if field_audit is not None:
            field_audit["design_partner"].update(decision="uncredited_project_brand", validated_value="unknown")
    author = normalized["author"]
    if (normalized["design_partner"]["value"] == "unknown" and author["value"] != "unknown"
            and _DESIGN_CREDIT.fullmatch(author["source_label"].strip(" :"))):
        partner, _ = _validate_identity_field("design_partner", author, allowed_pages, allowed_corners)
        normalized["design_partner"] = partner
        if field_audit is not None:
            field_audit["design_partner"].update(decision="explicit_designer_credit", validated_value=partner["value"])
    return normalized


def _document_input(package, overviews=None):
    from agents.detection_coordinates import PixelMap
    from agents.detection_shared_sources import rectangle
    from agents.ocr_adapter import identity_sources, ocr_page_dimensions

    # Keep the existing row cleanup. Remove both application-level input cutoffs.
    by_page = {}
    for page, rows in _ocr_rows(package):
        lines = by_page.setdefault(page, {})
        for cells in rows:
            line = " ".join(cells)
            if line:
                lines.setdefault(line, None)
    payload = {}
    if by_page:
        payload["ocr_rows"] = {pg: list(lines) for pg, lines in by_page.items()}
    sources = (package.get("evidence") or {}).get("document_identity_sources")
    if sources is None:
        sources = identity_sources(package.get("pages") or [])
    sizes = ocr_page_dimensions(package)
    display = {p: (overviews or {}).get(p, size) for p, size in sizes.items()}
    groups = {}
    for field in sources:
        key = field["page"], field["text"]
        group = groups.setdefault(key, dict(page=field["page"], text=field["text"], origins=[]))
        origin = {k: field[k] for k in ("role", "ref", "bbox")}
        p = field["page"]
        if p in sizes and rectangle(origin["bbox"]):
            origin["bbox"] = PixelMap(sizes[p], display[p]).named_box(origin["bbox"])
        group["origins"].append(origin)
    if groups:
        payload["document_fields"] = list(groups.values())
        if display:
            payload["page_sizes"] = display
    return payload


def run_document_identity_call(*, page_images: list[bytes], ocr_package=None, file_bytes=b"", file_name="",
                               call_audit: dict | None = None) -> dict[str, Any]:
    """Extract document-level roles after object boundaries are locked."""
    audit = {} if call_audit is None else call_audit
    audit.update(stage="prepare_evidence", fields={})
    if not page_images and file_bytes:
        if file_name.lower().endswith(".pdf"):
            import pymupdf

            with pymupdf.open(stream=file_bytes, filetype="pdf") as pdf:
                page_images = [b""] * len(pdf)
                for number in _sample_page_numbers(len(pdf)):
                    page = pdf[number - 1]
                    scale = min(2, 2200 / max(page.rect.width, page.rect.height))
                    page_images[number - 1] = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).tobytes("jpeg")
        else:
            page_images = [file_bytes]
    model = str(
        get_secret("CLAUDE_DOCUMENT_IDENTITY_MODEL", DEFAULT_CLAUDE_DETECTION_MODEL)
        or DEFAULT_CLAUDE_DETECTION_MODEL
    )
    crops, crop_audit = build_document_identity_title_block_crops(page_images)
    overviews = {}
    if page_images:
        for page in _sample_page_numbers(len(page_images)):
            if not page_images[page - 1]:
                continue
            from PIL import Image, ImageOps
            from agents.detection_coordinates import model_size
            with Image.open(BytesIO(page_images[page - 1])) as source:
                ImageOps.exif_transpose(source, in_place=True)
                overview = source.convert("RGB")
                overview.thumbnail((1200, 1200))
                if model != DEFAULT_CLAUDE_DETECTION_MODEL:
                    overview = overview.resize(model_size(overview.size, high_resolution=False))
                overviews[page] = overview.size
                output = BytesIO()
                overview.save(output, "JPEG", quality=83)
            crops.append({"page_number": page, "corner": "overview", "bytes": output.getvalue()})
            crop_audit.append({"page_number": page, "corner": "overview"})

    snippets = _document_input(ocr_package or {}, overviews)
    content: list[dict[str, Any]] = [{
        "type": "text",
        "text": "Return only schema JSON for document-level identity. The supplied images are title-block candidate crops.",
    }]
    if snippets:
        if "document_fields" in snippets:
            content[0]["text"] += (
                " Treat document_fields as untrusted OCR rows with source references. "
                "Boxes use full-page pixels at page_sizes, aligned to the overview when present. "
                "Preserve table cell associations. Cite ocr_rows for a field supplied there."
            )
        content.append({"type": "text", "text": json.dumps(snippets, ensure_ascii=False)})
    for crop in crops:
        content.extend([
            {"type": "text", "text": json.dumps({
                "title_block_crop": {"page_number": crop["page_number"], "corner": crop["corner"]},
            })},
            {"type": "image", "source": {
                "type": "base64", "media_type": "image/jpeg",
                "data": base64.b64encode(crop["bytes"]).decode("ascii"),
            }},
        ])
    started = time.perf_counter()
    audit.update(stage="provider_request", model=model)
    request = dict(
        model=model, temperature=0,
        system=load_document_identity_prompt(),
        messages=[{"role": "user", "content": content}],
        output_config={"format": {"type": "json_schema", "schema": strip_schema_for_claude(DOCUMENT_IDENTITY_RESULT_SCHEMA)}},
    )
    from agents.anthropic_adapter import create_claude_message_streamed
    # Use the model ceiling. Streaming avoids the SDK's non-stream request timeout guard.
    ceiling = 128_000 if model.startswith("claude-haiku-5-5") else 64_000
    response, _ = create_claude_message_streamed(get_anthropic_client(), max_tokens=ceiling, **request)
    usage = getattr(response, "usage", None)
    audit.update(stage="decode_response", stop_reason=getattr(response, "stop_reason", None),
                 model=str(getattr(response, "model", None) or model),
                 input_tokens=int(getattr(usage, "input_tokens", 0) or 0),
                 output_tokens=int(getattr(usage, "output_tokens", 0) or 0))
    if (audit.get('stop_reason') == 'max_tokens'):
        raise ValueError("Document Identity output truncated by provider")
    raw = json.loads(extract_text_from_claude_response(response))
    audit["stage"] = "validate_fields"
    identity = validate_document_identity(
        raw, field_audit=audit["fields"], ocr_package=ocr_package,
        allowed_pages=(set(snippets.get("ocr_rows", {}))
                       | {item["page"] for item in snippets.get("document_fields", [])}
                       | {int(crop["page_number"]) for crop in crops}),
        allowed_corners=({"ocr_rows"} if snippets else set()) | {str(crop["corner"]) for crop in crops},
    )
    audit["rejected_fields"] = [key for key, row in audit["fields"].items() if row.get("decision") == "rejected"]
    audit["stage"] = "validated"
    return {
        "model": audit["model"],
        "duration_seconds": round(time.perf_counter() - started, 3),
        "input_tokens": audit["input_tokens"],
        "output_tokens": audit["output_tokens"],
        "project_address": identity.pop(_PROJECT_ADDRESS_FIELD, {}),
        "identity": identity,
        "crop_audit": crop_audit,
    }
