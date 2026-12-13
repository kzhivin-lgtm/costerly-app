"""Reject administrative export notices only from automatic identity/name candidates.

Keep original OCR and drawing evidence intact. A vendor name alone is not a
notice: genuine project and company names can contain those same words.
"""
from __future__ import annotations

import html
import re
import unicodedata
from collections.abc import Iterable


_VENDOR = re.compile(
    r"\b(?:solid\s*works|auto\s*desk|auto\s*cad|revit|inventor|fusion\s*360|"
    r"sketch\s*up|archi\s*cad|vector\s*works|brics\s*cad|draft\s*sight|"
    r"rhino(?:ceros)?|onshape|pdf\s*xchange|foxit|nitro\s*pdf)\b"
)
_LICENSE = re.compile(
    r"\b(?:educational|education|student|instructional|evaluation|trial|demo|"
    r"unregistered|academic|non\s*commercial|not\s+for\s+(?:commercial|production)|"
    r"учебн\w*|образовательн\w*|студенческ\w*|некоммерческ\w*)\b"
)
_NOTICE = re.compile(
    r"\b(?:for\s+instructional\s+use\s+only|for\s+evaluation\s+(?:use\s+)?only|"
    r"(?:not|forbid\w*)\s+for\s+commercial\s+use|for\s+non\s*commercial\s+use\s+only|"
    r"all\s+rights\s+reserved|click\s+to\s+buy\s+now|"
    r"reproduction\s+(?:is\s+)?(?:prohibited|forbidden)|"
    r"только\s+для\s+учебн\w*\s+цел\w*)\b"
)
_EXPORT_STAMP = re.compile(r"\bgs\s*(?:publisher|educational|student)\s*version\b")
_COPYRIGHT = re.compile(r"©\s*(?:\d{4}|\w)|\(\s*c\s*\)\s*\d{4}|\bcopyright\s+(?:©\s*)?\d{4}", re.I)
_DRAWING_ADMIN = re.compile(
    r"^(?:(?:формат(?:\s+листа)?|paper\s+(?:size|format)|sheet\s+(?:size|format)|format)"
    r"\s*[:=]?\s*(?:(?:iso|din)\s*)?[aаbбcс][0-6]"
    r"|(?:масштаб|scale)\s*[:=]?\s*(?:\d+(?:[.,]\d+)?\s*:\s*\d+(?:[.,]\d+)?|n\s*t\s*s)"
    r"|(?:копировал|проверил|утвердил|разработал|copied(?:\s+by)?|checked(?:\s+by)?|"
    r"approved(?:\s+by)?|drawn\s+by)\s*:?)\s*[.]?$",
    re.I,
)
_EXPORT_NOTICE = re.compile(r"\b(?:created|produced|exported|printed|generated|rendered|saved|made)\s+(?:by|with|using|in)\b")
_PLACEHOLDER = re.compile(r"(?:unknown|untitled|(?:object|item)\s*\d*)", re.I)


def is_software_brand_name(value: object) -> bool:
    """Identify only a standalone vendor label for bounded nearby-notice checks."""
    text = re.sub(r"[^\w]+", " ", str(value or "").casefold()).strip()
    return bool(_VENDOR.fullmatch(text))


def is_document_boilerplate(value: object, *, context: object = "") -> bool:
    """Recognize notice phrases, not bare software brands or arbitrary watermarks."""
    raw = unicodedata.normalize("NFKC", html.unescape(str(value or "")))
    text = re.sub(r"[^\w]+", " ", re.sub(r"<[^>]+>", " ", raw).casefold()).strip()
    nearby = re.sub(r"[^\w]+", " ", str(context or "").casefold())
    return bool(
        _DRAWING_ADMIN.fullmatch(" ".join(raw.split()))
        or _NOTICE.search(text)
        or _EXPORT_STAMP.search(text)
        or _COPYRIGHT.search(raw)
        or (_VENDOR.search(text) and (_LICENSE.search(text) or _EXPORT_NOTICE.search(text)))
        or (_VENDOR.fullmatch(text) and (_LICENSE.search(nearby) or _NOTICE.search(nearby)))
    )


def short_site_address(value: object) -> str:
    """Only shorten an already attributed site, leaving its verbatim evidence intact."""
    text = " ".join(str(value or "").split())
    if not text or text.casefold() == "unknown":
        return ""
    # Keep an ambiguous location whole. Stop only at a labelled sub-address.
    street = re.split(
        r"(?:,\s*|\s+)(?:кв(?:артира)?|корп(?:ус)?|строение|этаж|подъезд|"
        r"apt|apartment|suite|unit|floor|flat|דירה|קומה|כניסה)\.?\s*#?\s*(?=\d)",
        text, maxsplit=1, flags=re.I,
    )[0]
    parts = [s.strip() for s in street.split(",") if s.strip()]
    for i, piece in enumerate(parts):
        house = re.fullmatch(r"(?:д(?:ом)?\.?\s*|house\s+|מספר\s+)(\d+[\w/-]*)", piece, re.I)
        if i and house:
            return f"{parts[i-1]} {house[1]}"
    if len(parts) > 1:
        numbered = [s for s in parts if re.search(r"\d", s) and re.search(r"[^\W\d_]{2,}", s)]
        if len(numbered) == 1:
            return numbered[0]
    return street or text


def site_project_name(project, address):
    """A separately verified site has priority over the generated object list."""
    short = short_site_address(address.get("value"))
    if not short:
        return project
    name = str(project.get("value") or "unknown").strip()
    if name.casefold() == "unknown" or project.get("source_label") in {
        "ADDRESS_AS_PROJECT_FALLBACK", "CANONICAL_OBJECT_NAMES_FALLBACK",
    }:
        return {**address, "value": short, "source_label": "ADDRESS_AS_PROJECT_FALLBACK"}
    full = str(address["value"]).strip()
    if name.casefold() == full.casefold():
        return {**project, "value": short}
    if name.casefold().endswith(" · " + full.casefold()):
        name = name[:-(len(full)+3)]
    if short.casefold() not in {part.strip().casefold() for part in name.split(" · ")}:
        name += " · " + short
    return {**project, "value": name}


def project_name_from_objects(names: Iterable[object]) -> str:
    """Use one canonical name, or at most two short names plus an extra-kind count."""
    candidates = [" ".join(str(value or "").split()) for value in names]
    candidates = [
        value for value in candidates
        if value and not _PLACEHOLDER.fullmatch(value) and not is_document_boilerplate(value)
        and not is_software_brand_name(value)
    ]
    if not candidates:
        return "unknown"
    if len(candidates) == 1:
        return candidates[0][:160].rstrip()
    distinct: list[str] = []
    seen: set[str] = set()
    for value in candidates:
        # Author item codes distinguish objects, not project categories.
        category = re.sub(r"^[A-Za-z]{0,4}\d+[A-Za-z]?\s+", "", value)
        short = " ".join(category.split()[:3])
        if short.casefold() not in seen:
            distinct.append(short)
            seen.add(short.casefold())
    suffix = f" +{len(distinct)-2}" if len(distinct) > 2 else ""
    return ", ".join(distinct[:2])[:72-len(suffix)].rstrip(" ,") + suffix
