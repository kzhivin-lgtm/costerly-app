from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
import csv
import ipaddress
import json
import logging
import re
import socket
import time
from pathlib import Path
from threading import Event
from typing import Any, Mapping, Sequence
from urllib.parse import quote, urljoin, urlsplit
from uuid import uuid4

import httpx
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

from agents.price_source_agent import run_price_source_agent
from agents.schemas.price_source_schema import (
    CANONICAL_UNIT_CODES,
    PRICE_SOURCE_CATEGORIES,
)
from db.company_access import assert_company_owner
from db.repositories import insert_agent_usage_event
from db.supabase_client import get_supabase_client
from use_cases.price_source_ocr import (
    OCR_IMAGE_SUFFIXES,
    open_price_source_image,
    prepare_price_source_text_layer,
)
from use_cases.material_identity_status import material_identity_status, pricing_policy_by_family_code
from use_cases.catalog_aliases import (
    PriceSourceAliasContext,
    load_price_source_alias_context,
    normalize_measurement_unit,
)
from use_cases.material_normalization import canonical_material_display_name, material_catalog_display_label
from use_cases.material_supply_format import apply_price_source_purchasable_dimensions
from use_cases.price_source_reference_linking import resolve_price_source_reference_links
from use_cases.price_source_taxonomy import (
    apply_material_taxonomy,
    apply_operation_taxonomy,
    catalog_taxonomy_for_family,
    job_operation_for_text,
    source_family_for_catalog_family,
    source_row_text,
)


PRICE_SOURCE_BUCKET = "company-price-sources"
MAX_SOURCE_BYTES = 50 * 1024 * 1024
MAX_PRICE_SOURCE_BATCH_FILES = 6
WORDPRESS_ACCEPTED_RETRY_DELAYS_SECONDS = (1, 2, 3)
SUPPLIER_PAGE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
    "Accept-Language": "he-IL,he;q=0.9,en;q=0.8",
}
LEGACY_EXTREME_RATIO = 3.0
LEGACY_CONFIDENCE_PENALTY = 15.0
# Israeli VAT became 18% on 2025-01-01. A source-proved rate always wins;
# this is only the statutory fallback for an incomplete invoice page.
ISRAEL_VAT_RATE_BEFORE_2025 = 0.17
ISRAEL_VAT_RATE_CURRENT = 0.18
ISRAEL_VAT_RATE_CHANGE_DATE = date(2025, 1, 1)
SUPPORTED_SUFFIXES = {".pdf", ".xls", ".xlsx", ".csv", *OCR_IMAGE_SUFFIXES}
CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".heic": "image/heic",
    ".heif": "image/heif",
}

PRICE_SOURCE_DEPARTMENTS = (
    "Wood", "Metal", "Glass & Plastics", "Stone", "Coating", "Hardware",
)
PRICE_CATALOG_DEPARTMENTS = {
    "Wood Sheets": "Wood",
    "Solid Wood": "Wood",
    "Wood Supplies": "Wood",
    "Hardware": "Hardware",
    "Glass": "Glass & Plastics",
    "Plastics & Composites": "Glass & Plastics",
    "Stone": "Stone",
    "Metal Sheets": "Metal",
    "Metal Profiles": "Metal",
    "Metal Supplies": "Metal",
    "Metal": "Metal",
    "Paints & Coatings": "Coating",
    "Coating Supplies": "Coating",
    "Other": "Wood",
}
LEGACY_PRICE_SOURCE_CATEGORIES = {
    "Sheet Materials": "Wood Sheets",
    "Edgebanding": "Wood Supplies",
    "Adhesives and Consumables": "Wood Supplies",
    "Finishes and Coatings": "Paints & Coatings",
    "Abrasives and Sanding": "Coating Supplies",
}
PRICE_CATALOG_DEPARTMENT_ORDER = {
    "Wood": 0, "Metal": 1, "Glass & Plastics": 2, "Stone": 3,
    "Coating": 4, "Hardware": 5,
}
_CONSUMABLE_MARKERS = (
    # Small fixings and installation consumables. They remain source evidence
    # but are intentionally not company price-list materials.
    "screw", "screws", "bolt", "nuts", "nut", "washer", "fastener", "fastening kit",
    "dowel", "dowels", "lamello", "biscuit", "anchor", "rivet", "cable tie",
    "mounting plate", "connector plate", "fixing plate", "hinge plate", "mounting bracket",
    "bracket", "clip", "plastic insert", "plastic foot", "plastic leg", "shelf pin",
    "glue", "adhesive", "sandpaper", "abrasive", "sanding disc", "sanding belt",
    # Tools and measurement equipment are never material-price candidates.
    "glass cutter", "glass cutting knife", "pliers", "screwdriver", "ruler", "tape measure",
    "drill bit", "cutter blade", "utility knife",
    # Cables, ropes and suspension fixings are installation consumables here,
    # not structural Metal stock.
    "wire rope", "suspension cable", "cable suspension", "hanging cable", "hanging kit", "cable hanger",
    "בורג", "אום", "אומים", "שייבה", "דיבל", "למלו", "דבק", "עוגן", "ניט",
    "פלטת חיבור", "פלטת הרכבה", "פלטה לציר", "תושבת", "קליפ", "פין מדף",
    "רגלית פלסטיק", "רגל פלסטיק", "תותב פלסטיק", "נייר לטש", "נייר שיוף", "שוחק",
    "סכין חותך זכוכית", "חותך זכוכית", "פלייר", "מברג", "סרגל", "סרט מדידה",
    "מקדח", "להב", "כבל תליה", "חוט תליה", "וו תליה", "מתלה כבל",
)
_CATALOG_HARDWARE_MARKERS = (
    # These are durable or visible furniture components. Their package count
    # must never turn them into consumables.
    "hinge", "drawer slide", "drawer runner", "drawer rail", "undermount", "runner",
    "handle", "knob", "gas lift", "gas strut", "lift mechanism", "door closure",
    "furniture leg", "plinth leg", "adjustable leg", "leveling foot",
    "ציר", "מסילה", "מגירה", "ידית", "כפתור", "בוכנת גז", "קפיץ גז",
    "מנגנון קלפה", "מנגנון הרמה", "סוגר דלת", "רגלית", "רגל מתכווננת",
)
_HARDWARE_EXCLUSION_OVERRIDES = (
    "mounting plate", "connector plate", "fixing plate", "hinge plate", "mounting bracket",
    "bracket", "clip", "plastic insert", "plastic foot", "plastic leg", "shelf pin",
    "פלטת חיבור", "פלטת הרכבה", "פלטה לציר", "תושבת", "קליפ", "פין מדף",
    "רגלית פלסטיק", "רגל פלסטיק", "תותב פלסטיק",
)
_MINIMUM_CATALOG_UNIT_PRICE_EX_VAT = 2.0
_GLASS_MARKERS = ("glass", "זכוכית")
_IDENTITY_DESCRIPTOR_MARKERS = {
    "construction": (
        ("perforated", ("perforated", "perforation", "מחורר", "מבוקע")),
    ),
    "finish": (
        ("glossy", ("high gloss", "glossy", "gloss", "מבריק")),
        ("matte", ("matte", "matt", "מט")),
        ("rough", ("rough", "textured", "texture", "מחוספס", "טקסטור")),
        ("sanded", ("sanded", "sanding", "שיוף", "משויף")),
        ("polished", ("polished", "polish", "מלוטש")),
        ("mirror", ("mirror", "mirrored", "מראה")),
    ),
}


class PriceSourceError(ValueError):
    pass


class PriceSourceProcessingCancelled(PriceSourceError):
    """A user cancelled a background extraction before it could persist."""


def _link_price_source_references(
    client: Any,
    *,
    company_id: str,
    source_id: str,
):
    """Run the additive Israel Reference bridge without invalidating import."""
    try:
        return resolve_price_source_reference_links(
            client, company_id=company_id, source_id=source_id,
        )
    except Exception:
        logger.exception("Price Source to Israel Reference linking failed")
        return None


def normalize_price_source_rows(
    result: dict[str, Any],
    *,
    pricing_policies: Mapping[str, Mapping[str, Any]] | None = None,
    alias_context: PriceSourceAliasContext | None = None,
) -> dict[str, Any]:
    """Apply one deterministic material contract after every ingestion route.

    PDF/OCR, images, CSV and spreadsheets all converge here after commercial
    extraction. The pricing policy is a Family's fact contract: it does not
    invent missing values, but records which literal facts the taxonomy must
    seek before the resolver assesses the canonical path.
    """
    for row in result.get("rows") or []:
        if not isinstance(row, dict):
            continue
        resolved_unit = normalize_measurement_unit(
            row.get("raw_unit"), alias_context=alias_context,
        )
        if resolved_unit:
            row["raw_unit"] = resolved_unit
        # An explicit paid-work phrase is more specific than the material
        # dictionary. It must reach Material Jobs before a word such as "edge
        # band" can classify it as a Wood Supplies product.
        apply_operation_taxonomy(row, alias_context=alias_context)
        if row.get("item_kind") != "material":
            continue
        apply_material_taxonomy(row, alias_context=alias_context)
        family_code = str(row.get("material_family") or "").strip()
        catalog_taxonomy = catalog_taxonomy_for_family(family_code) or {}
        catalog_family_code = str(catalog_taxonomy.get("family_code") or family_code)
        policy = (pricing_policies or {}).get(catalog_family_code) or {}
        # Processing-only context. It makes the family-first contract explicit
        # without persisting derived guesses in source evidence.
        row["_pricing_key_attribute_codes"] = tuple(
            str(code) for code in policy.get("pricing_key_attribute_codes") or ()
        )
        text = " ".join(
            str(row.get(key) or "")
            for key in ("raw_description", "normalized_name", "material_family")
        ).casefold()
        source_text = source_row_text(row)
        attributes = row.get("identity_attributes") or {}
        # Only normalise descriptors which are literally present in the source.
        # This makes equivalent OCR/translations share an identity without making
        # a brand or trade name prove a material family or category.
        for attribute, descriptors in _IDENTITY_DESCRIPTOR_MARKERS.items():
            for canonical, markers in descriptors:
                if any(marker in source_text for marker in markers):
                    if attribute == "construction" and attributes.get(attribute):
                        # Construction is composable: Twin/Combi and
                        # perforated describe different facts and must not
                        # erase one another during normalisation.
                        attributes[attribute] = " ".join(sorted({
                            *str(attributes[attribute]).split(), canonical,
                        }))
                    else:
                        attributes[attribute] = canonical
                    if canonical == "perforated":
                        row["normalized_name"] = re.sub(
                            r"\b(?:cut to size|split)\b", "perforated",
                            str(row.get("normalized_name") or ""), flags=re.IGNORECASE,
                        )
                    break
        row["identity_attributes"] = attributes
        # The local normalizer can add a literal construction marker after the
        # taxonomy has formed its display name. Reapply the same deterministic
        # taxonomy so the persisted Wood Sheets name carries that proven fact.
        # This has no supplier inputs and is idempotent for every other row.
        apply_material_taxonomy(row, alias_context=alias_context)
        has_sheet_evidence = (
            row.get("material_type") == "Wood Sheets"
            or "sheet" in text
            or "לוח" in text
            or (
                float(attributes.get("thickness_mm") or 0) > 0
                and max(
                    float(attributes.get("width_mm") or 0),
                    float(attributes.get("length_mm") or 0),
                ) >= 1000
            )
        )
        if row.get("material_type") == "Glass" and not any(
            marker in source_text for marker in _GLASS_MARKERS
        ):
            # The extractor must positively prove glass. A trade name, a size,
            # or a generic sheet is not such proof. Keep the row editable,
            # rather than inventing a wrong catalogue category.
            row["material_type"] = "Other"
            row["material_family"] = "other"
            if "glass" in str(row.get("normalized_name") or "").casefold():
                row["normalized_name"] = (
                    "Unclassified sheet material"
                    if has_sheet_evidence
                    else "Unclassified material"
                )
        if row.get("material_type") != "Wood Sheets":
            continue
        # The taxonomy has already rendered the one canonical material name.
        # Do not apply a sheet-only text rewrite here: every department must
        # use the same entity/attributes display component.
        # A full wood sheet quoted as a piece, panel or board is still the same
        # purchasable sheet. Cut parts are represented by supplier Material Jobs,
        # not by a second material unit.
        source_unit = (
            normalize_measurement_unit(row.get("raw_unit"), alias_context=alias_context)
            or str(row.get("raw_unit") or "").strip().casefold()
        )
        if source_unit in {"piece", "sheet"}:
            row["raw_unit"] = "sheet"
            row["purchase_unit"] = "sheet"
            row["calculation_unit"] = "sheet"
            row["conversion_factor"] = 1
            raw_price = row.get("raw_price")
            if isinstance(raw_price, (int, float)):
                row["normalized_price"] = raw_price
    return result


def normalize_price_source_sheet_rows(
    result: dict[str, Any], *, alias_context: PriceSourceAliasContext | None = None,
) -> dict[str, Any]:
    """Normalize spreadsheet rows with the shared catalog as an enrichment."""
    return normalize_price_source_rows(result, alias_context=alias_context)


def active_material_family_supply_formats(client) -> dict[str, list[dict[str, Any]]]:
    """Read the active Global purchasable-format registry for one source cycle."""
    try:
        rows = (
            client.table("reference_material_family_supply_formats")
            .select(
                "family_id,purchasable_dimensions,is_default,active,"
                "reference_material_families!inner(family_code)"
            )
            .eq("active", True)
            .execute()
        ).data or []
    except Exception:
        logger.exception("Material family supply-format registry could not be loaded")
        return {}
    formats: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        family = row.get("reference_material_families") or {}
        code = str(family.get("family_code") or "").strip()
        if code:
            formats.setdefault(code, []).append(dict(row))
    return formats


def apply_vat_basis_to_unknown_rows(
    result: dict[str, Any], *, vat_mode: str, reason_code: str,
) -> bool:
    """Apply a confirmed or policy VAT basis to only rows lacking one."""
    document_mode = str(result.get("vat_mode") or "unknown")
    if document_mode in {"included", "excluded"}:
        vat_mode = document_mode
    if vat_mode not in {"included", "excluded"}:
        return False
    if document_mode == "unknown":
        result["vat_mode"] = vat_mode
    changed = False
    for row in result.get("rows") or []:
        if not isinstance(row, dict) or row.get("raw_vat_mode") != "unknown":
            continue
        changed = True
        row["raw_vat_mode"] = vat_mode
        reasons = set(row.get("reason_codes") or [])
        reasons = {
            reason for reason in reasons
            if not _is_transient_identity_reason(reason, "vat")
        }
        reasons.add(reason_code)
        row["reason_codes"] = sorted(reasons)
        if row.get("status") == "unresolved" and not (
            reasons - {reason_code, "below_auto_activation_threshold"}
        ):
            row["status"] = "ready"
    return changed


def apply_known_supplier_vat_basis(
    result: dict[str, Any], *, vat_mode: str,
) -> str:
    """Reuse one established supplier VAT basis for a document with no VAT evidence.

    This intentionally runs only after canonical supplier resolution.  A current
    document that explicitly states its VAT basis always wins, and conflicting
    supplier history is not guessed.
    """
    return (
        "inferred_supplier_history"
        if apply_vat_basis_to_unknown_rows(
            result,
            vat_mode=vat_mode,
            reason_code="vat_inferred_from_supplier_history",
        )
        else "explicit" if str(result.get("vat_mode") or "unknown") in {"included", "excluded"}
        else "unknown"
    )


def supplier_legal_identifier_vat_basis(
    text: str, *, supplier_hp: str,
) -> str:
    """Recognise an Israeli seller legal identifier that carries VAT liability."""
    if not re.fullmatch(r"[1-9]\d{8}", re.sub(r"\D", "", supplier_hp or "")):
        return "unknown"
    # Only the seller header participates.  The buyer block can contain its own
    # nine-digit identifier and must never provide a seller tax classification.
    seller_header = re.split(r"לכבוד|bill\s*to|customer", text or "", maxsplit=1, flags=re.I)[0]
    marker = re.compile(
        r"(?:ע\s*\.?\s*מ\s*\.?|עוסק\s+מורשה|ח\s*\.?\s*פ\s*\.?|"
        r"חברה\s+בע[\"׳']?מ|h\s*\.?\s*p\s*\.?)",
        flags=re.I | re.UNICODE,
    )
    return "excluded" if marker.search(seller_header) else "unknown"


def apply_supplier_vat_default(result: dict[str, Any]) -> str:
    """Product policy: an uploaded supplier source defaults to VAT-excluded.

    OCR can fail to classify an otherwise valid supplier invoice as
    ``source_origin == unknown``. That uncertainty must not defeat the VAT
    default: the source has already entered the supplier-price workflow. Only
    an explicit internal estimate is outside this policy.
    """
    if str(result.get("source_origin") or "").strip() == "company_internal":
        return "unknown"
    return (
        "inferred_supplier_default"
        if apply_vat_basis_to_unknown_rows(
            result,
            vat_mode="excluded",
            reason_code="vat_inferred_supplier_default",
        )
        else "explicit"
    )


def price_source_vat_rate(
    *,
    document_date: object = None,
    document_subtotal: object = None,
    document_vat_amount: object = None,
    document_total: object = None,
) -> tuple[float, str]:
    """Return the VAT rate and provenance for a supplier price source.

    A consistent subtotal and total are the strongest document evidence.  OCR
    can misread an isolated VAT amount, so it must not override their implied
    rate. A partial invoice page has no totals, so supplier prices use the
    statutory rate for its document date, falling back to the current rate
    only if the date is unavailable.
    """
    try:
        subtotal = float(document_subtotal or 0)
        vat_amount = float(document_vat_amount or 0)
        total = float(document_total or 0)
    except (TypeError, ValueError):
        subtotal = vat_amount = total = 0

    parsed_date = None
    if isinstance(document_date, datetime):
        parsed_date = document_date.date()
    elif isinstance(document_date, date):
        parsed_date = document_date
    elif str(document_date or "").strip():
        try:
            parsed_date = datetime.fromisoformat(
                str(document_date).strip().replace("Z", "+00:00")
            ).date()
        except ValueError:
            pass
    if parsed_date is not None:
        statutory_rate = (
            ISRAEL_VAT_RATE_BEFORE_2025
            if parsed_date < ISRAEL_VAT_RATE_CHANGE_DATE
            else ISRAEL_VAT_RATE_CURRENT
        )
        statutory_origin = "document_date"
    else:
        statutory_rate = ISRAEL_VAT_RATE_CURRENT
        statutory_origin = "current_default"

    def statutory_rate_if_reconciled(implied_rate: float) -> float | None:
        """Snap invoice rounding noise to a supported statutory rate."""
        # Document totals are independently rounded to cents.  They can prove
        # statutory VAT, but must never persist a made-up 16.94% or 17.01%.
        nearest = min(
            (ISRAEL_VAT_RATE_BEFORE_2025, ISRAEL_VAT_RATE_CURRENT),
            key=lambda rate: abs(implied_rate - rate),
        )
        return nearest if abs(implied_rate - nearest) <= 0.005 else None

    # Total and subtotal form an independent arithmetic pair.  Accept it only
    # when it reconciles to the statutory VAT for the document date, so a
    # partial document's unrelated overall total cannot invent a rate.
    if subtotal > 0 and total > subtotal:
        implied_rate = (total - subtotal) / subtotal
        reconciled_rate = statutory_rate_if_reconciled(implied_rate)
        if reconciled_rate is not None:
            return reconciled_rate, "document_total_reconciled"

    if subtotal > 0 and vat_amount > 0:
        implied_rate = vat_amount / subtotal
        reconciled_rate = statutory_rate_if_reconciled(implied_rate)
        if reconciled_rate is not None:
            return reconciled_rate, "document_totals"
    return statutory_rate, statutory_origin


def known_supplier_vat_basis(client, *, company_id: str, supplier_id: str) -> str:
    """Return a single document-confirmed VAT basis for one supplier."""
    sources = (
        client.table("company_price_sources")
        .select("vat_mode,processing_summary")
        .eq("company_id", company_id)
        .eq("supplier_id", supplier_id)
        .neq("status", "archived")
        .execute()
    ).data or []
    modes = {
        str(source.get("vat_mode") or "")
        for source in sources
        if str((source.get("processing_summary") or {}).get("vat_basis") or "")
        in {"explicit", "confirmed_supplier_history"}
        and str(source.get("vat_mode") or "") in {"included", "excluded"}
    }
    return next(iter(modes)) if len(modes) == 1 else "unknown"


def confirm_supplier_vat_history(
    client,
    *,
    company_id: str,
    supplier_id: str,
    confirmation_source_id: str,
    vat_mode: str,
) -> int:
    """Promote prior defaulted supplier sources after explicit VAT evidence.

    A default keeps a first partial invoice usable. It is not proof. When a
    later invoice from the same canonical supplier explicitly carries VAT,
    preserve the old prices but upgrade their provenance to confirmed.
    """
    if vat_mode not in {"included", "excluded"}:
        return 0
    sources = (
        client.table("company_price_sources")
        .select("source_id,vat_mode,processing_summary")
        .eq("company_id", company_id)
        .eq("supplier_id", supplier_id)
        .neq("status", "archived")
        .execute()
    ).data or []
    confirmed = 0
    inferred_bases = {
        "inferred_supplier_default",
        "inferred_supplier_history",
        "inferred_supplier_legal_identifier",
    }
    for source in sources:
        source_id = str(source.get("source_id") or "")
        summary = dict(source.get("processing_summary") or {})
        if (
            not source_id
            or source_id == confirmation_source_id
            or str(source.get("vat_mode") or "") != vat_mode
            or str(summary.get("vat_basis") or "") not in inferred_bases
        ):
            continue
        summary.update({
            "vat_basis": "confirmed_supplier_history",
            "vat_confirmation_source_id": confirmation_source_id,
        })
        client.table("company_price_sources").update(
            {"processing_summary": summary}
        ).eq("company_id", company_id).eq("source_id", source_id).execute()
        rows = (
            client.table("company_price_source_rows")
            .select("row_id,reason_codes,raw_vat_included")
            .eq("company_id", company_id)
            .eq("source_id", source_id)
            .execute()
        ).data or []
        for row in rows:
            expected_vat_included = vat_mode == "included"
            if row.get("raw_vat_included") != expected_vat_included:
                continue
            reasons = set(row.get("reason_codes") or [])
            if not any(reason.startswith("vat_inferred_") for reason in reasons):
                continue
            reasons = {
                reason for reason in reasons
                if not reason.startswith("vat_inferred_")
            }
            reasons.add("vat_confirmed_by_supplier_document")
            client.table("company_price_source_rows").update(
                {"reason_codes": sorted(reasons)}
            ).eq("company_id", company_id).eq("row_id", row["row_id"]).execute()
        confirmed += 1
    return confirmed


_SUPPLIER_IDENTITY_BLOCKING_REASONS = {
    "arithmetic_mismatch",
    "ambiguous_material",
    "ambiguous_unit",
    "document_total_mismatch",
    "line_total_inconsistent",
    "material_type_other",
    "material_type_unresolved",
    "missing_unit",
    "operation_type_unresolved",
    "package_conversion_unresolved",
    "source_table_price_not_verified",
    "unit_price_mismatch",
    "unknown_material_family",
    "unsupported_material",
}
_VAT_UNKNOWN_REASON_CODES = {
    "missing_vat_mode",
    "unknown_vat",
    "unknown_vat_mode",
    "vat_basis_unknown",
}
_SUPPLIER_UNKNOWN_REASON_CODES = {
    "missing_supplier",
    "supplier_identification_missing",
    "supplier_unidentified",
    "unknown_supplier",
}


def _is_transient_identity_reason(reason: object, subject: str) -> bool:
    """Identify agent wording for a missing VAT or supplier identity fact.

    These are provisional OCR-agent observations. Once the server supplies a
    canonical fact, wording such as ``missing_supplier_evidence`` must not keep
    an otherwise valid price in Review. Genuine commercial blockers are kept in
    ``_SUPPLIER_IDENTITY_BLOCKING_REASONS`` and never pass through here.
    """
    code = str(reason or "").strip().casefold()
    known = (
        _VAT_UNKNOWN_REASON_CODES if subject == "vat"
        else _SUPPLIER_UNKNOWN_REASON_CODES if subject == "supplier"
        else set()
    )
    if code in known:
        return True
    tokens = {token for token in code.split("_") if token}
    return subject in tokens and bool(tokens & {"missing", "unknown", "unidentified"})


def resolve_rows_after_supplier_identity(result: dict[str, Any]) -> int:
    """Re-evaluate unresolved rows after server canonicalisation.

    The agent sees only OCR evidence and can legitimately leave a row
    unresolved before a canonical supplier and VAT basis exist. The persistence
    layer establishes those facts afterwards. Every unresolved row must then be
    checked against actual price blockers, not only the rows carrying a
    particular agent spelling for "supplier unknown".
    """
    resolved = 0
    for row in result.get("rows") or []:
        if not isinstance(row, dict):
            continue
        reasons = set(row.get("reason_codes") or [])
        if row.get("raw_vat_mode") in {"included", "excluded"}:
            reasons = {
                reason for reason in reasons
                if not _is_transient_identity_reason(reason, "vat")
            }
        reasons = {
            reason for reason in reasons
            if not _is_transient_identity_reason(reason, "supplier")
        }
        row["reason_codes"] = sorted(reasons)
        if row.get("status") != "unresolved":
            continue
        has_pricing_basis = (
            row.get("item_kind") in {"material", "operation_service"}
            and float(row.get("raw_price") or 0) > 0
            and float(row.get("normalized_price") or 0) > 0
            and str(row.get("raw_currency") or result.get("currency") or "").strip()
            and row.get("raw_vat_mode") in {"included", "excluded"}
            and row.get("purchase_unit") not in {"", "unknown", "other"}
            and row.get("calculation_unit") not in {"", "unknown", "other"}
            and float(row.get("conversion_factor") or 0) > 0
            and str(row.get("normalized_name") or "").strip()
            and str(row.get("material_type") or "").strip().casefold()
            not in {"other", "unclassified"}
        )
        if has_pricing_basis and not (reasons & _SUPPLIER_IDENTITY_BLOCKING_REASONS):
            row["status"] = "ready"
            resolved += 1
    return resolved


def material_structural_key(row: Mapping[str, Any]) -> tuple[str, str, str, str, str, str, str, str, str]:
    """Return the deterministic private-material identity.

    The key deliberately ignores prose, SKU, colour and décor. A supplier can
    write the same sheet in many ways, but thickness, dimensions, a proven
    brand and construction remain catalog distinctions. Plywood variants remain
    separate company rows even though Twin, Combi and Okoume share the same
    generic raw-plywood reference link for estimation.
    """
    attributes = row.get("identity_attributes") or {}

    def number(field: str) -> str:
        try:
            value = float(attributes.get(field) or 0)
        except (TypeError, ValueError):
            return ""
        return str(int(value)) if value > 0 and value.is_integer() else (str(value) if value > 0 else "")

    family_tokens = _normalized_name(str(row.get("material_family") or "")).split()
    return (
        " ".join(sorted(family_tokens)),
        number("thickness_mm"),
        number("width_mm"),
        number("length_mm"),
        number("diameter_mm"),
        _normalized_name(str(attributes.get("brand") or "")),
        _normalized_name(str(attributes.get("species") or "")),
        _normalized_name(str(attributes.get("plywood_variant") or "")),
        _normalized_name(str(attributes.get("construction") or "")),
    )


def _is_hardware_material(row: Mapping[str, Any]) -> bool:
    return canonical_price_source_category(
        str(row.get("material_type") or row.get("category") or "")
    ) == "Hardware"


def company_offer_price_scope(row: Mapping[str, Any]) -> str:
    """Return the resolver scope of a Company Catalog offer.

    Hardware has package pricing.  Every other Price Source material remains
    a material-only candidate unless a later approved source contract adds a
    narrower scope.  This is deterministic metadata, never an Agent choice.
    """
    family = str(row.get("material_family") or "").strip()
    if family.startswith("hardware_") or _is_hardware_material(row):
        return "retail_package"
    return "material_only"


def _hardware_name_tokens(row: Mapping[str, Any]) -> set[str]:
    """Return comparable product words, never line quantity or SKU."""
    text = _normalized_name(
        str(
            row.get("normalized_name")
            or row.get("canonical_name")
            or row.get("raw_description")
            or row.get("source_description_key")
            or ""
        )
    )
    ignored = {
        "hardware", "material", "materials", "item", "items", "piece", "pieces",
        "unit", "units", "set", "pack", "mm", "cm",
    }
    return {
        token for token in text.split()
        if token not in ignored and not token.isdecimal() and len(token) > 1
    }


def _hardware_names_overlap(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    return bool(_hardware_name_tokens(left) & _hardware_name_tokens(right))


def _hardware_rows_match_same_supplier(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    """Conservative Hardware identity inside one supplier lane.

    Quantity is intentionally absent. It is an invoice-line fact, never item
    identity. A printed SKU is strong evidence, but conflicting SKU values are
    a hard boundary. When neither side has SKU, equal price and meaningful
    product-name overlap are required.
    """
    left_sku = _normalized_name(str(left.get("raw_sku") or left.get("supplier_sku") or ""))
    right_sku = _normalized_name(str(right.get("raw_sku") or right.get("supplier_sku") or ""))
    if left_sku or right_sku:
        return bool(left_sku and left_sku == right_sku and _hardware_names_overlap(left, right))
    return bool(
        _decimal_equal(left.get("raw_price") or left.get("source_price"), right.get("raw_price") or right.get("source_price"), "0.0001")
        and _hardware_names_overlap(left, right)
    )


def material_catalog_key(row: Mapping[str, Any]) -> tuple[object, ...]:
    """Return catalog identity, adding supplier SKU for Hardware only."""
    category = canonical_price_source_category(
        str(row.get("material_type") or row.get("category") or "")
    )
    structural = material_structural_key(row)
    if category != "Hardware":
        return (category, structural)
    sku = _normalized_name(str(row.get("raw_sku") or row.get("supplier_sku") or ""))
    if sku:
        return (category, structural, f"sku:{sku}")
    tokens = " ".join(sorted(_hardware_name_tokens(row)))
    return (category, structural, f"name:{tokens}")


def material_catalog_key_from_material(material: Mapping[str, Any]) -> tuple[object, ...]:
    """Build the same key for persisted company material records."""
    specifications = material.get("specifications") or {}
    return material_catalog_key(
        {
            "category": material.get("category"),
            "canonical_name": material.get("canonical_name") or material.get("normalized_name"),
            "source_description_key": specifications.get("source_description_key"),
            "supplier_sku": specifications.get("source_sku"),
            "material_family": specifications.get("material_family") or "",
            "identity_attributes": specifications,
        }
    )


def material_persisted_normalized_name(row: Mapping[str, Any]) -> str:
    """Encode the full private identity for the database unique constraint.

    ``company_material_items`` is unique by company, category and
    ``normalized_name``. Hardware identity also includes its supplier SKU (or
    an evidence-backed name discriminator), so persisting the structural tuple
    alone would make distinct Hardware rows collide in that unique constraint.
    """
    key = material_catalog_key(row)
    persisted_key: object = key[1:] if _is_hardware_material(row) else key[1]
    return json.dumps(persisted_key, ensure_ascii=False, separators=(",", ":"))


def material_source_description_key(row: Mapping[str, Any]) -> str:
    """Return stable source wording for same-supplier repeat matching."""
    return _normalized_name(str(row.get("raw_description") or ""))


def persisted_price_source_result_status(
    result_status: str,
    *,
    company_material_id: str | None,
    reference_operation_id: str | None,
) -> tuple[str, tuple[str, ...]]:
    """Translate transient extraction state into the database contract.

    ``ready`` is an in-memory state meaning that the agent supplied enough
    evidence. The table intentionally stores only the catalog outcomes. A
    ready row without a prepared target must stay reviewable, never make the
    complete source import fail on a database check constraint.
    """
    if result_status != "ready":
        return result_status, ()
    if company_material_id or reference_operation_id:
        return "new", ()
    return "unresolved", ("catalog_target_unavailable",)


def discard_price_source_consumables(result: dict[str, Any]) -> int:
    """Discard known small consumables before any private row or offer is stored.

    This is deliberately entity-based, not price-based. A low-cost hinge is
    still a fitting worth pricing, while a mounting plate, screw or tool is
    not. An explicit pack of at least ten items only resolves otherwise-generic
    Hardware in favour of exclusion, and never overrides a durable component.
    """
    retained: list[dict[str, Any]] = []
    discarded = 0
    for row in result.get("rows") or []:
        text = " ".join(str(row.get(key) or "") for key in ("raw_description", "normalized_name", "material_family")).casefold()
        has_consumable_marker = any(marker in text for marker in _CONSUMABLE_MARKERS)
        has_catalog_hardware_marker = any(marker in text for marker in _CATALOG_HARDWARE_MARKERS)
        has_hardware_exclusion_override = any(
            marker in text for marker in _HARDWARE_EXCLUSION_OVERRIDES
        )
        # Invoice wording freely moves “plastic” before or after the leg/foot
        # noun. Treat the co-occurrence as one low-value furniture component,
        # while an aluminium or steel furniture leg remains durable Hardware.
        has_plastic_leg_or_foot = (
            ("plastic" in text and ("leg" in text or "foot" in text))
            or ("פלסטיק" in text and ("רגל" in text or "רגלית" in text))
        )
        try:
            package_quantity = float(row.get("raw_package_quantity") or 0)
        except (TypeError, ValueError):
            package_quantity = 0
        is_generic_bulk_hardware_pack = (
            str(row.get("material_type") or "") == "Hardware"
            and package_quantity >= 10
            and not has_catalog_hardware_marker
        )
        if (
            row.get("item_kind") == "material"
            and (
                has_hardware_exclusion_override
                or has_plastic_leg_or_foot
                or (
                    not has_catalog_hardware_marker
                    and (has_consumable_marker or is_generic_bulk_hardware_pack)
                )
            )
        ):
            discarded += 1
            continue
        retained.append(row)
    result["rows"] = retained
    return discarded


def discard_price_source_low_value_rows(
    result: dict[str, Any],
    *,
    vat_rate: float,
) -> int:
    """Keep supplier evidence but omit immaterial low-value catalog rows.

    This is intentionally a temporary catalog boundary, separate from the
    durable consumables taxonomy above. The floor is evaluated on the printed
    source price for one purchase unit, excluding VAT. It never excludes an
    operation-service row.
    """
    retained: list[dict[str, Any]] = []
    discarded = 0
    for row in result.get("rows") or []:
        if row.get("item_kind") != "material":
            retained.append(row)
            continue
        try:
            source_price = float(row.get("raw_price") or 0)
        except (TypeError, ValueError):
            source_price = 0
        vat_included = row.get("raw_vat_mode") == "included"
        net_source_price = (
            source_price / (1 + vat_rate)
            if vat_included and vat_rate > 0
            else source_price
        )
        if 0 < net_source_price < _MINIMUM_CATALOG_UNIT_PRICE_EX_VAT:
            discarded += 1
            continue
        retained.append(row)
    result["rows"] = retained
    return discarded


def discard_price_source_non_candidates(result: dict[str, Any]) -> int:
    """Do not persist rows that cannot ever be a price candidate.

    A source file remains available for audit, but a row without a meaningful
    name or a positive price must not become Review noise or a hidden entity.
    """
    retained: list[dict[str, Any]] = []
    discarded = 0
    for row in result.get("rows") or []:
        name = str(row.get("normalized_name") or row.get("raw_description") or "").strip()
        try:
            price = float(row.get("raw_price") or 0)
        except (TypeError, ValueError):
            price = 0
        if not name or price <= 0:
            discarded += 1
            continue
        retained.append(row)
    result["rows"] = retained
    return discarded


def price_source_service_operation_code(
    row: Mapping[str, Any],
    *,
    alias_context: PriceSourceAliasContext,
) -> str | None:
    """Map an extracted supplier service to an existing reference operation."""
    text = " ".join(str(row.get(key) or "") for key in ("raw_description", "normalized_name", "material_family")).casefold()
    return job_operation_for_text(text, alias_context=alias_context)


def prepare_price_source_operation_rows(
    result: dict[str, Any],
    *,
    alias_context: PriceSourceAliasContext,
) -> dict[int, str]:
    """Retain only safely normalised supplier services for operation-offer storage."""
    mapped: dict[int, str] = {}
    for row in result.get("rows") or []:
        if row.get("item_kind") != "operation_service":
            continue
        code = price_source_service_operation_code(row, alias_context=alias_context)
        if code:
            # The canonical operation itself supplies the department and the
            # supplier-defined billing basis. An invoice's missing reusable
            # estimation unit must not push a known cut, edge-band, metal or
            # coating service into Review.
            if float(row.get("raw_price") or 0) > 0 and row.get("raw_vat_mode") != "unknown":
                row["status"] = "ready"
                row["reason_codes"] = sorted(
                    set(row.get("reason_codes") or [])
                    - {"missing_unit", "operation_service_unit_unclear", "package_conversion_unresolved", "normalized_price_unresolved"}
                )
                mapped[int(row["source_row_number"])] = code
            continue
        if row.get("status") != "excluded":
            row["status"] = "unresolved"
            row["reason_codes"] = sorted(set(row.get("reason_codes") or []) | {"operation_type_unresolved"})
    return mapped


def reconcile_price_source_operation_catalog(
    result: dict[str, Any],
    operation_code_by_row_number: Mapping[int, str],
    available_operation_codes: Sequence[str],
) -> dict[int, str]:
    """Keep a source import usable if its operation taxonomy and registry drift.

    Reference operations are catalog-owned data. A supplier source must never
    create one implicitly. If a mapped code is absent, retain the source row as
    actionable Review evidence instead of aborting the entire upload.
    """
    available_codes = {str(code) for code in available_operation_codes}
    rows_by_number = {
        int(row["source_row_number"]): row
        for row in result.get("rows") or []
        if row.get("source_row_number") is not None
    }
    reconciled: dict[int, str] = {}
    for row_number, operation_code in operation_code_by_row_number.items():
        if operation_code in available_codes:
            reconciled[row_number] = operation_code
            continue
        row = rows_by_number.get(row_number)
        if row and row.get("status") != "excluded":
            row["status"] = "unresolved"
            row["reason_codes"] = sorted(
                set(row.get("reason_codes") or []) | {"reference_operation_missing"}
            )
    return reconciled


def supplier_service_pricing_basis(
    raw_unit: object,
    *,
    operation_code: str | None = None,
) -> str:
    """Return a billing basis only when the source unit actually proves one."""
    # A combined cut-and-edge order is normally a supplier-defined detail.
    # "piece" in the invoice does not prove a reusable per-piece rate.
    if operation_code == "supplier_cut_and_edge_banding":
        return "supplier_defined"
    unit = _normalized_name(str(raw_unit or ""))
    if unit in {"m", "meter", "metre", "linear m", "linear meter"}:
        return "linear_meter"
    if unit in {"m2", "sqm", "square meter", "square metre"}:
        return "square_meter"
    if unit in {"sheet", "panel", "board"}:
        return "sheet"
    if unit in {"hour", "hr"}:
        return "hour"
    if unit in {"job", "order"}:
        return "job"
    if unit in {"piece", "pc", "unit", "each"}:
        return "piece"
    return "supplier_defined"


def supplier_merge_key(name: object) -> str:
    """Compare supplier cores, ignoring legal wrappers and punctuation."""
    text = str(name or "").casefold()
    text = re.sub(r"[\s\-‐‑‒–—―'\".,/()\\]+", " ", text)
    for token in ("בעמ", "בע מ", "חברה", "חברה בעמ", "ltd", "limited", "llc", "inc", "corp", "co", "ооо", "ooo"):
        text = re.sub(rf"\b{re.escape(token)}\b", " ", text)
    # OCR produces many remaining variants of the Israeli legal suffix, for
    # example בעיים and בעימו. It never identifies the commercial supplier.
    text = re.sub(r"\bבע[\w]{0,4}\b", " ", text, flags=re.UNICODE)
    return re.sub(r"[^\w]+", "", text, flags=re.UNICODE)


def clean_supplier_name(name: object) -> str:
    """Keep the first readable supplier spelling, without legal OCR noise."""
    text = str(name or "").strip()
    text = re.sub(r"(?:\s|[,.\-])*בע[\w]{0,4}\s*$", "", text, flags=re.IGNORECASE | re.UNICODE)
    text = re.sub(r"(?:\s|[,.\-])*(?:ltd|limited|llc|inc|corp|co|ooo|ооо)\.?\s*$", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip() or str(name or "").strip()


def supplier_merge_max_distance(core_length: int) -> int:
    """Allow proportionate OCR variance, but keep short names conservative.

    A supplier name on an invoice is OCR evidence, not a legal identifier.  A
    nine digit HP is decisive when it exists; without it we deliberately favour
    one established supplier over making a second private supplier for a small
    OCR variation.  Very short names remain strict because one wrong letter is
    material there.
    """
    if core_length <= 5:
        return 1
    return max(1, round(core_length * 0.55))


def company_identity_blacklist(profile: Mapping[str, Any] | None) -> dict[str, object]:
    """Return the company's own invoice identity, never a supplier candidate."""
    profile = profile or {}
    names = {
        supplier_merge_key(profile.get(field))
        for field in ("company_name", "legal_name", "legal_name_hebrew")
    }
    registration = re.sub(r"\D", "", str(profile.get("company_registration_number") or ""))
    return {
        "names": sorted(name for name in names if name),
        "hp": registration if re.fullmatch(r"[1-9]\d{8}", registration) else "",
    }


def supplier_is_company_identity(
    supplier_name: object,
    supplier_hp: object,
    *,
    company_identity: Mapping[str, object] | None,
) -> bool:
    """Reject an invoice buyer before it can create a supplier lane.

    This is intentionally exact after legal-form normalisation.  A fuzzy match
    would risk rejecting a real supplier with a similar commercial name.
    """
    identity = company_identity or {}
    own_hp = re.sub(r"\D", "", str(identity.get("hp") or ""))
    observed_hp = re.sub(r"\D", "", str(supplier_hp or ""))
    if len(own_hp) == 9 and observed_hp == own_hp:
        return True
    own_names = {str(name) for name in (identity.get("names") or []) if str(name)}
    return bool(own_names and supplier_merge_key(supplier_name) in own_names)


def remove_company_identity_from_supplier_result(
    result: dict[str, Any],
    *,
    company_identity: Mapping[str, object] | None,
) -> bool:
    """Clear a false buyer identity while keeping the invoice evidence intact."""
    if not supplier_is_company_identity(
        result.get("supplier_name"), result.get("supplier_hp"), company_identity=company_identity,
    ):
        return False
    result["supplier_name"] = ""
    result["supplier_hp"] = ""
    result["_supplier_company_identity_rejected"] = True
    return True


def _is_valid_israeli_registration_number(value: str) -> bool:
    """Return whether a nine-digit Israeli ID passes its Mod-10 check digit."""
    digits = re.sub(r"\D", "", str(value or ""))
    if not re.fullmatch(r"[1-9]\d{8}", digits):
        return False
    total = 0
    for index, digit in enumerate(digits):
        product = int(digit) * (1 if index % 2 == 0 else 2)
        total += product if product < 10 else product - 9
    return total % 10 == 0


def issuer_identity_from_source_text(text: str) -> dict[str, str]:
    """Read only unambiguous issuer identity printed before the buyer block.

    Israeli invoices use several labels for one nine-digit supplier identifier:
    ח.פ. (company), ע.מ. (authorised dealer), and ע.פ. (exempt dealer).  The
    buyer marker ``לכבוד`` is a hard boundary, so a number after it is never
    treated as issuer evidence.
    """
    header = re.split(r"לכבוד\s*:??", str(text or ""), maxsplit=1, flags=re.UNICODE)[0]
    identifier_label = (
        # Do not read the ``ע\"מ`` suffix inside a seller name as the
        # separate ``ע.מ.`` registration label.
        r"(?<![\u0590-\u05FF])(?:[חפ]\s*[.׳\"״]?\s*[פח]\s*[.׳\"״]?|"
        r"(?:ע\s*[.׳\"״]?\s*[מפ]|[מפ]\s*[.׳\"״]?\s*ע)\s*[.׳\"״]?|"
        r"h\s*\.??\s*p\s*\.??)"
    )
    # Prefer the conventional label-then-number form.  It is common for a
    # phone/fax number to appear immediately before a genuine ``ע.מ.`` label;
    # a single mixed-order regexp would then incorrectly bind that phone to the
    # label and never reach the real identifier after it.
    supplier_hp = ""
    for identifier_match in re.finditer(
        rf"{identifier_label}\s*[:#-]?\s*(?P<number>\d(?:[\s-]?\d){{8}})",
        header,
        flags=re.IGNORECASE | re.UNICODE,
    ):
        candidate = re.sub(r"\D", "", identifier_match.group("number"))
        if re.fullmatch(r"[1-9]\d{8}", candidate):
            supplier_hp = candidate
            break
    # OCR visual-order output can reverse the Hebrew label and number, for
    # example ``514539998 פ.ח``.  Consider this only after ordinary header
    # forms, so a preceding phone number cannot steal the label.
    if not supplier_hp:
        for identifier_match in re.finditer(
            rf"(?P<number>\d(?:[\s-]?\d){{8}})\s*[:#-]?\s*{identifier_label}",
            header,
            flags=re.IGNORECASE | re.UNICODE,
        ):
            candidate = re.sub(r"\D", "", identifier_match.group("number"))
            if re.fullmatch(r"[1-9]\d{8}", candidate):
                supplier_hp = candidate
                break
    # A number does not need a printed legal-form label to be a seller ID.
    # Some suppliers print only the nine-digit registration number in their
    # header.  Accept that form only when there is exactly one plausible
    # Israeli ID candidate before the buyer block: it must pass the standard
    # check-digit rule, must not begin with zero (telephone numbering), and
    # cannot sit beside a phone/fax marker.  Multiple unlabelled candidates
    # remain ambiguous rather than silently becoming a supplier key.
    if not supplier_hp:
        unlabelled_candidates: list[str] = []
        for number_match in re.finditer(r"(?<!\d)(?P<number>\d(?:[\s-]?\d){8})(?!\d)", header):
            candidate = re.sub(r"\D", "", number_match.group("number"))
            prefix = header[max(0, number_match.start() - 20):number_match.start()]
            if (
                re.fullmatch(r"[1-9]\d{8}", candidate)
                and _is_valid_israeli_registration_number(candidate)
                and not re.search(r"(?:טל(?:פון)?|פקס|phone|fax)\s*[:.]?\s*$", prefix, flags=re.IGNORECASE)
            ):
                unlabelled_candidates.append(candidate)
        if len(set(unlabelled_candidates)) == 1:
            supplier_hp = unlabelled_candidates[0]
    supplier_name = ""
    legal_name_patterns = (
        r"^\s*([^\n]{2,100}?)\s+בע\s*[\"״׳']?מ\s*\.?\s*$",
        r"^\s*([A-Za-z][A-Za-z0-9 &'.,\-]{1,100}?)\s+(?:ltd\.?|limited)\s*$",
    )
    for legal_name_pattern in legal_name_patterns:
        legal_name_match = re.search(
            legal_name_pattern,
            header,
            flags=re.MULTILINE | re.IGNORECASE | re.UNICODE,
        )
        if legal_name_match:
            supplier_name = legal_name_match.group(1).strip()
            break
    return {
        "supplier_hp": supplier_hp,
        "supplier_name": supplier_name,
    }


def repair_supplier_from_issuer_evidence(
    result: dict[str, Any],
    *,
    issuer_identity: Mapping[str, str],
    company_identity: Mapping[str, object] | None,
) -> bool:
    """Replace a buyer chosen by OCR with explicit issuer header evidence."""
    issuer_hp = str(issuer_identity.get("supplier_hp") or "")
    issuer_name = str(issuer_identity.get("supplier_name") or "")
    model_selected_company = supplier_is_company_identity(
        result.get("supplier_name"), result.get("supplier_hp"), company_identity=company_identity,
    )
    changed = False
    if issuer_hp and (not str(result.get("supplier_hp") or "") or model_selected_company):
        result["supplier_hp"] = issuer_hp
        changed = True
    if issuer_name and (
        not str(result.get("supplier_name") or "")
        or model_selected_company
        or supplier_merge_key(result.get("supplier_name")) != supplier_merge_key(issuer_name)
    ):
        result["supplier_name"] = issuer_name
        changed = True
    if changed:
        result["_supplier_issuer_evidence_repaired"] = True
    return changed


def _damerau_levenshtein(left: str, right: str) -> int:
    previous = list(range(len(right) + 1))
    previous_previous: list[int] | None = None
    for index, left_char in enumerate(left, start=1):
        current = [index]
        for right_index, right_char in enumerate(right, start=1):
            replace = previous[right_index - 1] + (left_char != right_char)
            insert = current[right_index - 1] + 1
            delete = previous[right_index] + 1
            transpose = (
                previous_previous[right_index - 2] + 1
                if previous_previous is not None and right_index > 1
                and left_char == right[right_index - 2]
                and left[index - 2] == right_char
                else replace + 1
            )
            current.append(min(replace, insert, delete, transpose))
        previous_previous, previous = previous, current
    return previous[-1]


def _supplier_name_script(value: str) -> str:
    """Return the script family used by a normalized supplier name."""
    if re.search(r"[\u0590-\u05FF]", value):
        return "hebrew"
    if re.search(r"[a-z]", value, flags=re.I):
        return "latin"
    return "other"


def _issuer_header_name_matches(left: str, right: str) -> bool:
    """Allow only small same-script OCR errors in a legal issuer header."""
    if left == right:
        return True
    if not left or not right or _supplier_name_script(left) != _supplier_name_script(right):
        return False
    longest = max(len(left), len(right))
    # One transcription error is normal in a short name, two in a longer
    # legal name. A wider proportional threshold can merge distinct companies.
    max_distance = 1 if longest <= 10 else 2
    return _damerau_levenshtein(left, right) <= max_distance


def match_existing_supplier(
    supplier_name: str,
    candidates: Sequence[Mapping[str, Any]],
    *,
    supplier_hp: str = "",
    issuer_evidence_name: str = "",
    aliases_by_supplier_id: Mapping[str, Sequence[str]] | None = None,
) -> Mapping[str, Any] | None:
    """Return the canonical supplier for a safe OCR-level match.

    If an incoming name is equally close to aliases already accumulated for one
    supplier, production callers provide ``created_at``.  The first stored
    supplier is the product's canonical spelling, so it wins that tie.  Test
    and import callers without a creation timestamp retain the conservative
    ambiguous-match behaviour.
    """
    normalized_hp = re.sub(r"[^a-z0-9]", "", str(supplier_hp or "").casefold())
    if re.fullmatch(r"[1-9]\d{8}", normalized_hp):
        hp_matches = [
            candidate for candidate in candidates
            if re.sub(r"[^a-z0-9]", "", str(candidate.get("supplier_hp") or "").casefold())
            == normalized_hp
        ]
        if hp_matches:
            return min(
                hp_matches,
                key=lambda candidate: (str(candidate.get("created_at") or "~"), str(candidate.get("supplier_id") or "")),
            )
    incoming = supplier_merge_key(supplier_name)
    if not incoming:
        return None
    # A legal name taken directly from the issuer letterhead is stronger than
    # an OCR/model name similarity. Permit only one or two same-script OCR
    # errors, never broad transliteration or shared-name matching. This keeps
    # a typo from creating a duplicate while separating "YAAD PIRZUL 1984"
    # from "א.ש. פירוזל" when an ID is blurred or omitted.
    def candidate_names(candidate: Mapping[str, Any]) -> list[str]:
        supplier_id = str(candidate.get("supplier_id") or "")
        aliases = (aliases_by_supplier_id or {}).get(supplier_id, ())
        return [
            str(value)
            for value in (candidate.get("supplier_name"), candidate.get("normalized_name"), *aliases)
            if str(value or "").strip()
        ]

    if issuer_evidence_name and incoming == supplier_merge_key(issuer_evidence_name):
        header_matches = [
            candidate for candidate in candidates
            if any(
                _issuer_header_name_matches(incoming, supplier_merge_key(name))
                for name in candidate_names(candidate)
            )
        ]
        return min(
            header_matches,
            key=lambda candidate: (str(candidate.get("created_at") or "~"), str(candidate.get("supplier_id") or "")),
        ) if len(header_matches) == 1 else None
    scored = []
    for candidate in candidates:
        cores = [supplier_merge_key(name) for name in candidate_names(candidate)]
        cores = [core for core in cores if core]
        if not cores:
            continue
        distance = min(_damerau_levenshtein(incoming, core) for core in cores)
        closest_core = min(cores, key=lambda core: _damerau_levenshtein(incoming, core))
        if distance <= supplier_merge_max_distance(max(len(incoming), len(closest_core))):
            scored.append((distance, candidate))
    if not scored:
        return None
    scored.sort(key=lambda item: item[0])
    # In production every supplier row is timestamped.  Once all safe matches
    # have timestamps, the first accepted spelling is canonical, even when a
    # later OCR variant is a few edits closer to this particular invoice.
    dated = [candidate for _, candidate in scored if candidate.get("created_at")]
    if len(dated) == len(scored):
        dated.sort(key=lambda candidate: (str(candidate["created_at"]), str(candidate.get("supplier_id") or "")))
        return dated[0]
    best_distance = scored[0][0]
    best = [candidate for distance, candidate in scored if distance == best_distance]
    return best[0] if len(best) == 1 else None


def _supplier_aliases_by_id(client, company_id: str) -> dict[str, list[str]]:
    """Return every private historic spelling retained for supplier matching."""
    try:
        aliases = (
            client.table("company_supplier_aliases")
            .select("supplier_id,alias_name")
            .eq("company_id", company_id)
            .execute()
        ).data or []
    except Exception:
        # The table is additive. A partially migrated development database must
        # retain canonical-name and HP matching instead of rejecting ingestion.
        logger.exception("Supplier alias lookup failed")
        return {}
    grouped: dict[str, list[str]] = {}
    for alias in aliases:
        supplier_id = str(alias.get("supplier_id") or "")
        alias_name = str(alias.get("alias_name") or "").strip()
        if supplier_id and alias_name:
            grouped.setdefault(supplier_id, []).append(alias_name)
    return grouped


@dataclass(frozen=True)
class CombinedPriceSource:
    name: str
    data: bytes

    def getvalue(self) -> bytes:
        return self.data


@dataclass(frozen=True)
class PriceSourceProcessResult:
    source_id: str
    summary: dict[str, object]


logger = logging.getLogger(__name__)


def validate_price_source_upload_selection(files: list) -> None:
    """Allow up to six independently processed supported source files."""
    selected = [item for item in files if item is not None]
    suffixes = [Path(str(item.name)).suffix.lower() for item in selected]
    if len(selected) > MAX_PRICE_SOURCE_BATCH_FILES:
        raise PriceSourceError(
            f"Select no more than {MAX_PRICE_SOURCE_BATCH_FILES} files at a time"
        )
    if any(suffix not in SUPPORTED_SUFFIXES for suffix in suffixes):
        raise PriceSourceError(
            "Use PDF, XLS, XLSX, CSV, JPEG, PNG, TIFF, HEIC or HEIF files"
        )


def accepted_price_source_uploads(files: list) -> list:
    """Return only files that can enter the extraction queue."""
    return [
        item
        for item in files
        if item is not None
        and Path(str(getattr(item, "name", ""))).suffix.lower() in SUPPORTED_SUFFIXES
    ]


def invalid_price_source_uploads(files: list) -> list:
    """Return selected files rejected before any extraction job is submitted."""
    return [
        item
        for item in files
        if item is not None
        and Path(str(getattr(item, "name", ""))).suffix.lower() not in SUPPORTED_SUFFIXES
    ]


def render_price_source_pdf_preview(
    file_bytes: bytes,
    *,
    max_width: int = 240,
    max_height: int = 140,
) -> bytes | None:
    """Render a small first-page PNG without affecting source acceptance."""
    if not file_bytes:
        return None
    try:
        import pymupdf

        document = pymupdf.open(stream=file_bytes, filetype="pdf")
        try:
            if document.needs_pass or document.page_count < 1:
                return None
            page = document[0]
            width = max(float(page.rect.width), 1.0)
            height = max(float(page.rect.height), 1.0)
            scale = max(0.1, min(2.0, max_width / width, max_height / height))
            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(scale, scale),
                colorspace=pymupdf.csRGB,
                alpha=False,
            )
            return pixmap.tobytes("png")
        finally:
            document.close()
    except Exception:
        logger.info("Price source PDF preview unavailable", exc_info=True)
        return None


def _price_source_preview_font(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ):
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _render_price_source_table_preview(rows: list[list[object]]) -> bytes | None:
    if not rows:
        return None
    width, height = 240, 140
    visible_rows = rows[:7]
    column_count = min(max((len(row) for row in visible_rows), default=0), 6)
    if column_count < 1:
        return None
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = _price_source_preview_font(10)
    row_height = height / len(visible_rows)
    column_width = width / column_count
    for row_index, row in enumerate(visible_rows):
        top = round(row_index * row_height)
        bottom = round((row_index + 1) * row_height)
        fill = "#F1EBFA" if row_index == 0 else ("#FFFFFF" if row_index % 2 else "#FAF8FC")
        draw.rectangle((0, top, width, bottom), fill=fill)
        for column_index in range(column_count):
            left = round(column_index * column_width)
            right = round((column_index + 1) * column_width)
            draw.rectangle((left, top, right, bottom), outline="#DED8E5", width=1)
            value = (
                ""
                if column_index >= len(row) or row[column_index] is None
                else str(row[column_index])
            )
            value = value.replace("\n", " ").strip()
            max_chars = max(3, int(column_width / 6.2) - 1)
            if len(value) > max_chars:
                value = value[: max_chars - 1] + "…"
            draw.text((left + 3, top + 3), value, font=font, fill="#302A36")
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    image.close()
    return output.getvalue()


def render_price_source_preview(
    file_name: str,
    file_bytes: bytes,
    *,
    max_width: int = 240,
    max_height: int = 140,
) -> bytes | None:
    """Render a bounded preview for every accepted Price Source format."""
    suffix = Path(str(file_name)).suffix.lower()
    if not file_bytes:
        return None
    if suffix == ".pdf":
        return render_price_source_pdf_preview(
            file_bytes,
            max_width=max_width,
            max_height=max_height,
        )
    if suffix in OCR_IMAGE_SUFFIXES:
        try:
            image = open_price_source_image(file_bytes)
            try:
                image.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
                output = BytesIO()
                image.save(output, format="PNG", optimize=True)
                return output.getvalue()
            finally:
                image.close()
        except (UnidentifiedImageError, OSError):
            logger.info("Price source image preview unavailable", exc_info=True)
            return None
    if suffix in {".xls", ".xlsx"}:
        try:
            frames = _read_spreadsheet_frames(file_name, file_bytes, nrows=7)
            frame = next(iter(frames.values()), pd.DataFrame())
            rows = frame.fillna("").iloc[:, :6].values.tolist()
            return _render_price_source_table_preview(rows)
        except Exception:
            logger.info("Price source spreadsheet preview unavailable", exc_info=True)
            return None
    if suffix == ".csv":
        try:
            text = file_bytes.decode("utf-8-sig", errors="replace")
            rows = [row[:6] for _, row in zip(range(7), csv.reader(text.splitlines()))]
            return _render_price_source_table_preview(rows)
        except Exception:
            logger.info("Price source CSV preview unavailable", exc_info=True)
            return None
    return None


def combine_price_source_files(files: list) -> object | None:
    """Freeze one upload or combine ordered image pages into one PDF."""
    selected = accepted_price_source_uploads(files)
    if not selected:
        return None
    if len(selected) == 1:
        item = selected[0]
        return CombinedPriceSource(name=str(item.name), data=item.getvalue())
    validate_price_source_upload_selection(selected)
    if sum(len(item.getvalue()) for item in selected) > MAX_SOURCE_BYTES:
        raise PriceSourceError("The combined price source must be 50 MB or smaller")
    pages: list[Image.Image] = []
    try:
        for item in selected:
            pages.append(open_price_source_image(item.getvalue()))
        output = BytesIO()
        pages[0].save(output, format="PDF", save_all=True, append_images=pages[1:])
    except (UnidentifiedImageError, OSError) as exc:
        raise PriceSourceError("One of the selected photos could not be read") from exc
    finally:
        for page in pages:
            page.close()
    return CombinedPriceSource(
        name=f"photo-document-{len(selected)}-pages.pdf",
        data=output.getvalue(),
    )


def split_price_source_uploads(files: list) -> list[CombinedPriceSource]:
    """Freeze every selected upload as an independent extraction input.

    Photos are intentionally *not* assembled into a PDF here.  A photo can be
    one page of an invoice, but it can just as easily be an unrelated invoice
    dropped into the same selection.  Each one must therefore retain its own
    OCR and arithmetic verification.  ``process_price_source`` later joins
    pages only after it has established the same canonical supplier and
    invoice number.
    """
    selected = accepted_price_source_uploads(files)
    validate_price_source_upload_selection(selected)
    return [
        CombinedPriceSource(name=str(item.name), data=item.getvalue())
        for item in selected
    ]


def _emit_duration(trace, name: str, started_at: float, **metadata: object) -> None:
    if trace is not None:
        trace.event(
            name,
            duration_ms=(time.perf_counter() - started_at) * 1000,
            metadata=metadata,
        )


def _emit_marker(trace, name: str, **metadata: object) -> None:
    if trace is not None:
        trace.event(name, metadata=metadata)


class _VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._ignored = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"}:
            self._ignored += 1
        if tag.lower() in {"p", "div", "tr", "li", "br", "h1", "h2", "h3", "td", "th"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"} and self._ignored:
            self._ignored -= 1
        if tag.lower() in {"p", "div", "tr", "li", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._ignored:
            self.parts.append(data)

    def text(self) -> str:
        return re.sub(r"[ \t]+", " ", "".join(self.parts)).strip()


def _visible_text_from_html(value: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(value)
    return parser.text()


def _same_host_wordpress_json_alternate(
    page_url: str,
    link_header: str,
) -> str | None:
    page_host = (urlsplit(page_url).hostname or "").casefold()
    for part in str(link_header or "").split(","):
        match = re.match(r'\s*<([^>]+)>\s*;(.*)$', part)
        if not match:
            continue
        attributes = match.group(2).casefold()
        candidate = urljoin(page_url, match.group(1).strip())
        if (
            'rel="alternate"' in attributes
            and 'type="application/json"' in attributes
            and (urlsplit(candidate).hostname or "").casefold() == page_host
        ):
            return _validate_public_url(candidate)
    return None


def _same_host_wordpress_slug_endpoint(page_url: str) -> str | None:
    parsed = urlsplit(page_url)
    slug = parsed.path.strip("/").split("/")[-1]
    if not slug or not parsed.hostname:
        return None
    candidate = (
        f"{parsed.scheme}://{parsed.netloc}/wp-json/wp/v2/pages"
        f"?slug={quote(slug, safe='')}&_fields=content,link"
    )
    return _validate_public_url(candidate)


def _same_host_wordpress_query_route_endpoint(page_url: str) -> str | None:
    """Use WordPress' query route when the pretty REST path is intercepted."""
    parsed = urlsplit(page_url)
    slug = parsed.path.strip("/").split("/")[-1]
    if not slug or not parsed.hostname:
        return None
    candidate = (
        f"{parsed.scheme}://{parsed.netloc}/?rest_route=/wp/v2/pages"
        f"&slug={quote(slug, safe='')}&_fields=content,link"
    )
    return _validate_public_url(candidate)


def _wordpress_rendered_html(payload: Any) -> str:
    if isinstance(payload, list) and payload:
        payload = payload[0]
    if not isinstance(payload, dict):
        return ""
    content = payload.get("content") or {}
    return str(content.get("rendered") or "") if isinstance(content, dict) else ""


def _normalized_name(value: str) -> str:
    return re.sub(r"[^\w]+", " ", value.casefold(), flags=re.UNICODE).strip()


def _normalized_unit(value: str) -> str:
    """Compare persisted canonical unit codes, not incoming unit aliases.

    Incoming wording is resolved once through ``reference_measurement_unit_aliases``
    during ingestion.  This helper deliberately performs no synonym mapping.
    """
    return str(value or "").strip().casefold()


def _decimal_equal(left: object, right: object, places: str) -> bool:
    try:
        quantum = Decimal(places)
        return Decimal(str(left)).quantize(quantum) == Decimal(str(right)).quantize(quantum)
    except (InvalidOperation, TypeError, ValueError):
        return False


def price_offer_matches_row(
    offer: dict,
    row: dict,
    *,
    default_currency: str = "",
) -> bool:
    """Compare persisted price-affecting values at their database precision."""
    currency = str(row.get("raw_currency") or default_currency or "").strip().upper()
    vat_included = (
        True
        if row.get("raw_vat_mode") == "included"
        else False if row.get("raw_vat_mode") == "excluded" else None
    )
    return all(
        (
            _decimal_equal(offer.get("source_price"), row.get("raw_price"), "0.0001"),
            _normalized_unit(str(offer.get("source_unit") or ""))
            == _normalized_unit(str(row.get("raw_unit") or "")),
            _normalized_unit(str(offer.get("purchase_unit") or ""))
            == _normalized_unit(str(row.get("purchase_unit") or "")),
            _normalized_unit(str(offer.get("calculation_unit") or ""))
            == _normalized_unit(str(row.get("calculation_unit") or "")),
            _decimal_equal(
                offer.get("conversion_factor"), row.get("conversion_factor"), "0.00000001"
            ),
            _decimal_equal(
                offer.get("normalized_price"), row.get("normalized_price"), "0.0001"
            ),
            str(offer.get("currency") or "").strip().upper() == currency,
            offer.get("vat_included") is vat_included,
        )
    )


def supplier_operation_offer_matches_row(
    offer: Mapping[str, Any],
    row: Mapping[str, Any],
    *,
    pricing_basis: str,
    default_currency: str = "",
) -> bool:
    """Compare one supplier job without treating its raw wording as identity.

    ``supplier_defined`` proves a supplier's finished-detail price, not a
    reusable rate per unit. A printed ``piece`` and an omitted unit therefore
    describe the same offer. Measured bases still require equal units.
    """
    vat_included = (
        True if row.get("raw_vat_mode") == "included"
        else False if row.get("raw_vat_mode") == "excluded" else None
    )
    unit_matches = (
        True
        if pricing_basis == "supplier_defined"
        else _normalized_unit(str(offer.get("source_unit_label") or ""))
        == _normalized_unit(str(row.get("raw_unit") or ""))
    )
    return all(
        (
            _decimal_equal(offer.get("source_price"), row.get("raw_price"), "0.0001"),
            str(offer.get("pricing_basis") or "") == pricing_basis,
            unit_matches,
            str(offer.get("currency") or "").strip().upper()
            == str(row.get("raw_currency") or default_currency or "").strip().upper(),
            offer.get("vat_included") is vat_included,
        )
    )


def supplier_operation_offer_catalog_key(offer: Mapping[str, Any]) -> tuple[str, str, str, str, str, str, str]:
    """Return the user-facing identity of one supplier Material Job offer."""
    basis = str(offer.get("pricing_basis") or "")
    try:
        price = Decimal(str(offer.get("source_price") or "0")).quantize(Decimal("0.0001"))
    except (InvalidOperation, ValueError):
        price = Decimal("0")
    source_unit = "" if basis == "supplier_defined" else _normalized_unit(
        str(offer.get("source_unit_label") or "")
    )
    return (
        str(offer.get("operation_id") or ""),
        str(offer.get("supplier_id") or ""),
        basis,
        str(price),
        str(offer.get("currency") or "").strip().upper(),
        str(offer.get("vat_included")),
        source_unit,
    )


def material_offer_matches_extracted_row(
    offer: Mapping[str, Any],
    material: Mapping[str, Any],
    row: Mapping[str, Any],
    *,
    default_currency: str = "",
) -> bool:
    """Recognise a repeat material despite invoice-only wording differences.

    This is deliberately narrower than an open-ended fuzzy material merge. It
    needs the same supplier-lane price, source unit, VAT basis, material family
    and every available structural size. Extra invoice words such as colour,
    line quantity or "split" cannot make a second company material.
    """
    is_hardware = _is_hardware_material(material) or _is_hardware_material(row)
    if not is_hardware and not _decimal_equal(
        offer.get("source_price"), row.get("raw_price"), "0.0001"
    ):
        return False
    if offer.get("calculation_unit"):
        offer_unit = _normalized_unit(str(offer.get("calculation_unit") or ""))
        row_unit = _normalized_unit(str(row.get("calculation_unit") or ""))
    elif offer.get("purchase_unit"):
        offer_unit = _normalized_unit(str(offer.get("purchase_unit") or ""))
        row_unit = _normalized_unit(str(row.get("purchase_unit") or ""))
    else:
        offer_unit = _normalized_unit(str(offer.get("source_unit") or ""))
        row_unit = _normalized_unit(str(row.get("raw_unit") or ""))
    if offer_unit != row_unit:
        return False
    currency = str(row.get("raw_currency") or default_currency or "").strip().upper()
    if str(offer.get("currency") or "").strip().upper() != currency:
        return False
    vat_included = (
        True if row.get("raw_vat_mode") == "included"
        else False if row.get("raw_vat_mode") == "excluded" else None
    )
    if offer.get("vat_included") is not vat_included:
        return False

    if is_hardware:
        specifications = material.get("specifications") or {}
        material_evidence = {
            "canonical_name": material.get("canonical_name") or material.get("normalized_name"),
            "source_description_key": specifications.get("source_description_key"),
            "supplier_sku": offer.get("supplier_sku") or specifications.get("source_sku"),
        }
        return _hardware_rows_match_same_supplier(material_evidence, row)

    specifications = material.get("specifications") or {}
    material_row = {
        "material_family": material.get("material_family") or specifications.get("material_family") or "",
        "identity_attributes": specifications,
    }
    if not material_row["identity_attributes"]:
        # Read-only compatibility for catalog rows created before structural
        # specifications existed. New rows never take this wording path.
        family = _normalized_name(str(row.get("material_family") or ""))
        material_name = _normalized_name(
            str(material.get("canonical_name") or material.get("normalized_name") or "")
        )
        if not family or family not in material_name:
            return False
        evidence = row.get("identity_attributes") or {}
        material_numbers = {int(value) for value in re.findall(r"\d+(?:\.0+)?", material_name)}
        for field in ("thickness_mm", "width_mm", "length_mm", "diameter_mm"):
            try:
                value = float(evidence.get(field) or 0)
            except (TypeError, ValueError):
                return False
            if value > 0 and int(value) not in material_numbers:
                return False
        return True
    # Pre-existing materials may lack a persisted family.  Their canonical name
    # remains a fallback only for that legacy case.
    if not material_row["material_family"]:
        material_row["material_family"] = str(material.get("canonical_name") or material.get("normalized_name") or "").split(" ")[0]
    material_row.update(
        {
            "material_type": material.get("category") or row.get("material_type") or "",
            "raw_price": offer.get("source_price"),
            "raw_sku": offer.get("supplier_sku") or specifications.get("source_sku") or "",
        }
    )
    # Delegate to the one same-supplier identity contract. It protects family,
    # thickness, species and construction, while treating OCR-only secondary
    # sheet dimensions as supporting evidence rather than a merge veto. Unit,
    # currency, VAT and price were already proved above.
    return price_rows_match_same_supplier_material(material_row, row)


def material_offer_proves_unknown_family(
    offer: Mapping[str, Any],
    material: Mapping[str, Any],
    row: Mapping[str, Any],
    *,
    default_currency: str = "",
) -> str:
    """Return a known family only when a same-lane offer proves it.

    A brand name is not enough to invent plywood, MDF, or another family.  It
    is enough to inherit a prior family when the supplier SKU, price, unit,
    VAT and structural attributes all point to one existing private offer.
    """
    family = str((material.get("specifications") or {}).get("material_family") or "").strip()
    if not family:
        return ""
    candidate = dict(row)
    candidate["material_family"] = family
    return family if material_offer_matches_extracted_row(
        offer, material, candidate, default_currency=default_currency,
    ) else ""


def material_offer_matches_same_supplier_description(
    offer: Mapping[str, Any],
    material: Mapping[str, Any],
    row: Mapping[str, Any],
    *,
    default_currency: str = "",
) -> bool:
    """Match a repeated source line despite a changed AI family label."""
    specifications = material.get("specifications") or {}
    if specifications.get("source_description_key") != material_source_description_key(row):
        return False
    if not _decimal_equal(offer.get("source_price"), row.get("raw_price"), "0.0001"):
        return False
    offer_unit = _normalized_unit(str(
        offer.get("calculation_unit")
        or offer.get("purchase_unit")
        or offer.get("source_unit")
        or ""
    ))
    row_unit = _normalized_unit(str(
        row.get("calculation_unit") or row.get("purchase_unit") or row.get("raw_unit") or ""
    ))
    if offer_unit != row_unit:
        return False
    currency = str(row.get("raw_currency") or default_currency or "").strip().upper()
    if str(offer.get("currency") or "").strip().upper() != currency:
        return False
    vat_included = (
        True if row.get("raw_vat_mode") == "included"
        else False if row.get("raw_vat_mode") == "excluded" else None
    )
    if offer.get("vat_included") is not vat_included:
        return False
    row_attributes = row.get("identity_attributes") or {}
    for field in ("thickness_mm", "width_mm", "length_mm", "diameter_mm"):
        try:
            material_value = float(specifications.get(field) or 0)
            row_value = float(row_attributes.get(field) or 0)
        except (TypeError, ValueError):
            return False
        if material_value > 0 and row_value > 0 and material_value != row_value:
            return False
    return True


def _identity_number(attributes: Mapping[str, Any], field: str) -> str:
    try:
        value = float(attributes.get(field) or 0)
    except (TypeError, ValueError):
        return ""
    return str(int(value)) if value > 0 and value.is_integer() else (str(value) if value > 0 else "")


def _material_family_tokens(value: object) -> set[str]:
    return {token for token in _normalized_name(str(value or "")).split() if token}


def _compatible_material_family(left: object, right: object) -> bool:
    """Accept a generic and a more specific spelling of the same family."""
    left_tokens = _material_family_tokens(left)
    right_tokens = _material_family_tokens(right)
    if not left_tokens or not right_tokens:
        return False
    return left_tokens <= right_tokens or right_tokens <= left_tokens


def _same_material_construction(
    left_attributes: Mapping[str, Any],
    right_attributes: Mapping[str, Any],
) -> bool:
    """Compare construction, treating perforation as a conditional detail."""
    left = _material_construction_identity(left_attributes)
    right = _material_construction_identity(right_attributes)
    return left == right


def _material_construction_identity(attributes: Mapping[str, Any]) -> str:
    """Return construction markers that define a purchasable material.

    Perforation may appear or disappear between invoice line spellings while
    the supplier price, thickness and sheet family remain identical. This helper
    only compares the remaining construction markers. The caller separately
    requires the same price when perforation differs.
    """
    tokens = _normalized_name(str(attributes.get("construction") or "")).split()
    return " ".join(token for token in tokens if token != "perforated")


def _compatible_optional_identity_attribute(
    left_attributes: Mapping[str, Any],
    right_attributes: Mapping[str, Any],
    field: str,
) -> bool:
    """A proved difference is a boundary, an absent attribute is not."""
    left = _normalized_name(str(left_attributes.get(field) or ""))
    right = _normalized_name(str(right_attributes.get(field) or ""))
    return not left or not right or left == right


def _positive_identity_dimension(attributes: Mapping[str, Any], field: str) -> int:
    try:
        value = float(attributes.get(field) or 0)
    except (TypeError, ValueError):
        return 0
    return int(round(value)) if value > 0 else 0


def _compatible_physical_dimensions(
    left_attributes: Mapping[str, Any],
    right_attributes: Mapping[str, Any],
) -> bool:
    """Treat absent geometry as unknown, never as evidence of a mismatch."""
    left_sides = sorted(
        value for value in (
            _positive_identity_dimension(left_attributes, "length_mm"),
            _positive_identity_dimension(left_attributes, "width_mm"),
        ) if value
    )
    right_sides = sorted(
        value for value in (
            _positive_identity_dimension(right_attributes, "length_mm"),
            _positive_identity_dimension(right_attributes, "width_mm"),
        ) if value
    )
    if len(left_sides) == 2 and len(right_sides) == 2:
        # Two fully known sheets must be the same physical format. Sharing
        # only their short side, for example 2440 x 1220 and 3100 x 1220,
        # is not sufficient evidence to collapse them.
        if left_sides != right_sides:
            return False
    elif left_sides and right_sides and not set(left_sides).intersection(right_sides):
        # A single proven side can match one side of a complete format. This
        # keeps an incomplete invoice line eligible to merge, but prevents a
        # proven conflicting side from doing so.
        return False
    for field in ("depth_mm", "diameter_mm"):
        left = _positive_identity_dimension(left_attributes, field)
        right = _positive_identity_dimension(right_attributes, field)
        if left and right and left != right:
            return False
    return True


def price_rows_match_same_supplier_material(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    """Decide whether two rows describe one material for one supplier.

    Invoice prose is not a product key.  The relevant hierarchy is: same
    supplier lane and same price,
    then category, material family, a proven primary measurement such as
    thickness, and construction. Quantity, decor and incidental
    wording never participate. Absent geometry is unknown, but two proven
    incompatible dimensions are a physical-material boundary.
    """
    if canonical_price_source_category(str(left.get("material_type") or "")) != canonical_price_source_category(
        str(right.get("material_type") or "")
    ):
        return False
    if _is_hardware_material(left) or _is_hardware_material(right):
        # A repeated SKU with a changed price still refers to the same
        # Hardware material across sources, but one source must not collapse
        # two differently priced invoice lines into a single offer.
        return bool(
            _decimal_equal(left.get("raw_price"), right.get("raw_price"), "0.0001")
            and _hardware_rows_match_same_supplier(left, right)
        )
    if not _decimal_equal(left.get("raw_price"), right.get("raw_price"), "0.0001"):
        return False
    left_attributes = left.get("identity_attributes") or {}
    right_attributes = right.get("identity_attributes") or {}
    left_thickness = _identity_number(left_attributes, "thickness_mm")
    right_thickness = _identity_number(right_attributes, "thickness_mm")
    if not left_thickness or left_thickness != right_thickness:
        return False
    if not _compatible_material_family(left.get("material_family"), right.get("material_family")):
        return False
    if not _compatible_physical_dimensions(left_attributes, right_attributes):
        return False
    # A perforation difference may collapse only at the equal price already
    # required above. Supplier SKU is evidence kept with the source, not a
    # material identity rule for this non-hardware path.
    left_is_perforated = "perforated" in _normalized_name(
        str(left_attributes.get("construction") or "")
    ).split()
    right_is_perforated = "perforated" in _normalized_name(
        str(right_attributes.get("construction") or "")
    ).split()
    if (
        left_is_perforated != right_is_perforated
        and not _decimal_equal(left.get("raw_price"), right.get("raw_price"), "0.0001")
    ):
        return False
    if not _same_material_construction(left_attributes, right_attributes):
        return False
    if not _compatible_optional_identity_attribute(left_attributes, right_attributes, "species"):
        return False
    # An omitted brand is uncertainty. Two different source-proved brands are
    # an explicit identity boundary, even when supplier, SKU and price align.
    if not _compatible_optional_identity_attribute(left_attributes, right_attributes, "brand"):
        return False
    return True


def material_offer_matches_same_supplier_material(
    offer: Mapping[str, Any],
    material: Mapping[str, Any],
    row: Mapping[str, Any],
    *,
    default_currency: str = "",
) -> bool:
    """Recognise a same-supplier material despite different decor or SKU."""
    specifications = material.get("specifications") or {}
    is_hardware = _is_hardware_material(material) or _is_hardware_material(row)
    if is_hardware:
        offer_unit = _normalized_unit(str(
            offer.get("calculation_unit")
            or offer.get("purchase_unit")
            or offer.get("source_unit")
            or ""
        ))
        row_unit = _normalized_unit(str(
            row.get("calculation_unit") or row.get("purchase_unit") or row.get("raw_unit") or ""
        ))
        currency = str(row.get("raw_currency") or default_currency or "").strip().upper()
        vat_included = (
            True if row.get("raw_vat_mode") == "included"
            else False if row.get("raw_vat_mode") == "excluded" else None
        )
        if (
            offer_unit != row_unit
            or str(offer.get("currency") or "").strip().upper() != currency
            or offer.get("vat_included") is not vat_included
        ):
            return False
        material_evidence = {
            "canonical_name": material.get("canonical_name") or material.get("normalized_name"),
            "source_description_key": specifications.get("source_description_key"),
            "supplier_sku": offer.get("supplier_sku") or specifications.get("source_sku"),
        }
        return _hardware_rows_match_same_supplier(material_evidence, row)
    offer_unit = _normalized_unit(str(
        offer.get("calculation_unit")
        or offer.get("purchase_unit")
        or offer.get("source_unit")
        or ""
    ))
    row_unit = _normalized_unit(str(
        row.get("calculation_unit") or row.get("purchase_unit") or row.get("raw_unit") or ""
    ))
    currency = str(row.get("raw_currency") or default_currency or "").strip().upper()
    vat_included = (
        True if row.get("raw_vat_mode") == "included"
        else False if row.get("raw_vat_mode") == "excluded" else None
    )
    if (
        offer_unit != row_unit
        or str(offer.get("currency") or "").strip().upper() != currency
        or offer.get("vat_included") is not vat_included
    ):
        return False
    material_row = {
        "material_type": material.get("category") or "",
        "material_family": specifications.get("material_family") or "",
        "raw_price": offer.get("source_price"),
        "raw_sku": offer.get("supplier_sku") or specifications.get("source_sku") or "",
        "identity_attributes": specifications,
    }
    return price_rows_match_same_supplier_material(material_row, row)


def price_offer_lane_key(
    *,
    supplier_id: object,
    source_summary: dict | None,
    source_id: object,
) -> str:
    """Return the isolated identity lane used to version one material offer."""
    supplier_key = str(supplier_id or "").strip()
    if supplier_key:
        return f"supplier:{supplier_key}"

    summary = source_summary or {}
    family_key = str(summary.get("source_family_sha256") or "").strip()
    fallback_key = family_key or str(source_id or "").strip() or "unidentified"
    if summary.get("source_origin") == "company_internal":
        return f"internal:{fallback_key}"
    return f"supplier-unknown:{fallback_key}"


def price_source_supplier_name(result: dict) -> str:
    """Keep company-owned calculations out of the supplier registry."""
    if result.get("source_origin") == "company_internal":
        return ""
    return str(result.get("supplier_name") or "").strip()


def normalize_invoice_number(value: object) -> str:
    """Compare invoice numbers across OCR punctuation and layout noise."""
    return re.sub(r"[^0-9a-z]+", "", str(value or "").casefold())


_INVOICE_NUMBER_LABEL = (
    r"(?:חשבונית\s*(?:מס\s*[-–]?\s*קבלה|מס)?|חשבון\s*מס|"
    r"tax\s*invoice(?:\s*(?:no|number|#))?|invoice(?:\s*(?:no|number|#))?)"
)
_INVOICE_NUMBER_VALUE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/\-]{2,31}$")
_NON_IDENTIFYING_INVOICE_VALUES = frozenset({"tax", "invoice", "receipt", "taxinvoice"})


def _is_strong_invoice_number(value: object) -> bool:
    """Return whether a value can safely identify one supplier invoice."""
    candidate = str(value or "").strip()
    normalized = normalize_invoice_number(candidate)
    return bool(
        _INVOICE_NUMBER_VALUE.fullmatch(candidate)
        and any(character.isdigit() for character in normalized)
        and normalized not in _NON_IDENTIFYING_INVOICE_VALUES
    )


def invoice_number_from_source_text(text: object) -> str:
    """Read a strong printed invoice number without mistaking a title for one."""
    # OCR evidence is Markdown. A printed number can sit immediately above an
    # OCR heading such as ``## חשבונית מס - קבלה``. Heading punctuation is not
    # document evidence and must not break the label-bound identifier match.
    source_text = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", str(text or ""))
    value_pattern = r"(?P<number>[A-Za-z0-9][A-Za-z0-9._/\-]{2,31})"

    # Spreadsheet text preserves cells with pipes. Prefer a value in the cell
    # immediately following an explicit invoice-number label over any prose or
    # document title elsewhere in the sheet.
    for line in source_text.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        for index, cell in enumerate(cells[:-1]):
            if not re.fullmatch(_INVOICE_NUMBER_LABEL, cell, flags=re.IGNORECASE | re.UNICODE):
                continue
            candidate = cells[index + 1]
            if _is_strong_invoice_number(candidate):
                return candidate

    # Keep the label and candidate on one printed line. This prevents a bare
    # `Tax invoice` title from consuming the first word of the next row.
    forward_pattern = re.compile(
        rf"{_INVOICE_NUMBER_LABEL}\s*(?:מס[׳'\"״.]*)?\s*[:#.\-]?\s*{value_pattern}",
        flags=re.IGNORECASE | re.UNICODE,
    )
    for line in source_text.splitlines():
        match = forward_pattern.search(line)
        if match and _is_strong_invoice_number(match.group("number")):
            return str(match.group("number"))

    # Some OCR layouts print the identifier immediately above its heading.
    reverse_pattern = re.compile(
        rf"{value_pattern}\s*(?:[:#.\-]|\n\s*)\s*{_INVOICE_NUMBER_LABEL}",
        flags=re.IGNORECASE | re.UNICODE,
    )
    match = reverse_pattern.search(source_text)
    if match and _is_strong_invoice_number(match.group("number")):
        return str(match.group("number"))
    return ""


def find_invoice_source(
    client,
    *,
    company_id: str,
    supplier_id: str | None,
    document_number: object,
) -> dict | None:
    """Return the one aggregate source for a supplier invoice, if identifiable."""
    normalized_number = normalize_invoice_number(document_number)
    # Aggregation is irreversible at the source level. An uncertain label such
    # as `Tax` must create its own source rather than join a different invoice.
    if not supplier_id or not normalized_number or not _is_strong_invoice_number(document_number):
        return None
    candidates = (
        client.table("company_price_sources")
        .select("source_id,processing_summary,created_at")
        .eq("company_id", company_id)
        .eq("supplier_id", supplier_id)
        .neq("status", "archived")
        .execute().data or []
    )
    matches = [
        candidate for candidate in candidates
        if normalize_invoice_number((candidate.get("processing_summary") or {}).get("document_number"))
        == normalized_number
    ]
    return min(matches, key=lambda item: str(item.get("created_at") or "")) if matches else None


def price_source_extraction_diagnostics(
    result: Mapping[str, Any],
    *,
    text_layer_strategy: str,
    text_layer_characters: int,
    ocr_pages: int,
) -> dict[str, object]:
    """Return compact, source-safe evidence for a single extraction attempt."""
    rows = list(result.get("rows") or [])
    return {
        "text_layer_strategy": text_layer_strategy,
        "text_layer_characters": max(0, int(text_layer_characters)),
        "ocr_pages": max(0, int(ocr_pages)),
        "agent_row_count": len(rows),
        "agent_ready_row_count": sum(row.get("status") == "ready" for row in rows),
        "agent_unresolved_row_count": sum(row.get("status") == "unresolved" for row in rows),
        "agent_excluded_row_count": sum(row.get("status") == "excluded" for row in rows),
        "document_type": str(result.get("document_type") or ""),
        "source_origin": str(result.get("source_origin") or ""),
    }


def apply_legacy_price_benchmark(result: dict, legacy_materials: list[dict]) -> dict:
    """Use exact legacy identity/unit matches only as a negative confidence signal."""
    benchmark: dict[tuple[str, str], float] = {}
    for material in legacy_materials:
        name = _normalized_name(str(material.get("material_name") or ""))
        unit = _normalized_unit(str(material.get("price_unit") or ""))
        price = material.get("price")
        if name and unit and isinstance(price, (int, float)) and price > 0:
            benchmark[(name, unit)] = float(price)

    for row in result.get("rows") or []:
        if row.get("status") != "ready":
            continue
        key = (
            _normalized_name(str(row.get("normalized_name") or "")),
            _normalized_unit(str(row.get("calculation_unit") or "")),
        )
        old_price = benchmark.get(key)
        new_price = float(row.get("normalized_price") or 0)
        if not old_price or new_price <= 0:
            continue
        ratio = new_price / old_price
        if ratio > LEGACY_EXTREME_RATIO or ratio < 1 / LEGACY_EXTREME_RATIO:
            row["confidence"] = max(0.0, float(row["confidence"]) - LEGACY_CONFIDENCE_PENALTY)
            row["reason_codes"] = sorted(
                set((row.get("reason_codes") or []) + ["extreme_legacy_price_difference"])
            )
    return result


def canonical_price_source_category(category: str) -> str:
    normalized = category.strip() or "Other"
    return LEGACY_PRICE_SOURCE_CATEGORIES.get(normalized, normalized)


def price_source_material_types(result: dict) -> list[str]:
    return sorted(
        {
            canonical_price_source_category(str(row.get("material_type") or "Other"))
            for row in result.get("rows") or []
            if row.get("status") != "excluded"
        },
        key=str.casefold,
    )


def guard_price_source_department(result: dict, department: str) -> dict:
    """Compatibility no-op after removing source-level department selection.

    Rows are classified individually. An unknown category is a valid catalog
    value, not grounds for Review merely because a source was opened in a
    different department.
    """
    return result


def price_source_semantic_fingerprint(result: dict) -> str:
    """Identify the same commercial document across files, scans, or photos."""
    document_number = _normalized_name(str(result.get("document_number") or ""))
    basis: dict[str, object] = {
        "source_origin": str(result.get("source_origin") or "unknown"),
        "supplier": _normalized_name(str(result.get("supplier_name") or "")),
        "document_number": document_number,
        "document_date": str(result.get("document_date") or ""),
    }
    if not document_number:
        basis.update(
            {
                "document_type": str(result.get("document_type") or ""),
                "currency": str(result.get("currency") or ""),
                "document_total": float(result.get("document_total") or 0),
            }
        )
        basis["rows"] = [
            {
                "description": _normalized_name(str(row.get("raw_description") or "")),
                "sku": _normalized_name(str(row.get("raw_sku") or "")),
                "price": float(row.get("raw_price") or 0),
                "quantity": float(row.get("raw_quantity") or 0),
                "line_total": float(row.get("raw_line_total") or 0),
            }
            for row in result.get("rows") or []
            if row.get("status") != "excluded"
        ]
    encoded = json.dumps(basis, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(encoded.encode("utf-8")).hexdigest()


def price_source_template_fingerprint(file_name: str, data: bytes) -> str | None:
    """Identify a recurring spreadsheet layout while ignoring row values."""
    suffix = Path(file_name).suffix.lower()
    if suffix == ".csv":
        rows = list(csv.reader(data.decode("utf-8-sig", errors="replace").splitlines()))
        if not rows:
            return None
        basis = {
            "format": "csv",
            "columns": len(rows[0]),
            "headers": [_normalized_name(cell) for cell in rows[0]],
        }
    elif suffix == ".xlsx":
        try:
            from openpyxl import load_workbook

            workbook = load_workbook(BytesIO(data), read_only=False, data_only=False)
        except Exception:
            return None
        try:
            sheets: list[dict[str, object]] = []
            cell_reference = re.compile(r"(?<![A-Z0-9_])(\$?[A-Z]{1,3})\$?\d+")
            for sheet in workbook.worksheets:
                row_shapes: list[tuple] = []
                for row in sheet.iter_rows(
                    min_row=1,
                    max_row=min(sheet.max_row, 250),
                    min_col=1,
                    max_col=min(sheet.max_column, 80),
                ):
                    cells: list[tuple] = []
                    for cell in row:
                        value = cell.value
                        if value is None:
                            continue
                        if cell.data_type == "f":
                            kind = "formula"
                            anchor = cell_reference.sub(r"\1#", str(value))
                        elif isinstance(value, bool):
                            kind = "bool"
                            anchor = ""
                        elif isinstance(value, (int, float, Decimal)):
                            kind = "number"
                            anchor = ""
                        elif getattr(cell, "is_date", False):
                            kind = "date"
                            anchor = ""
                        else:
                            kind = "text"
                            anchor = (
                                _normalized_name(str(value))[:80]
                                if cell.row <= 3 or bool(cell.font and cell.font.bold)
                                else ""
                            )
                        style = (
                            bool(cell.font and cell.font.bold),
                            str(cell.number_format or ""),
                            str(cell.alignment.horizontal or ""),
                            str(cell.fill.fill_type or ""),
                        )
                        cells.append((cell.column, kind, anchor, style))
                    shape = tuple(cells)
                    if shape and (not row_shapes or row_shapes[-1] != shape):
                        row_shapes.append(shape)
                sheets.append(
                    {
                        "title": _normalized_name(sheet.title),
                        "state": sheet.sheet_state,
                        "merged": sorted(str(item) for item in sheet.merged_cells.ranges),
                        "row_shapes": row_shapes,
                    }
                )
            basis = {"format": "xlsx", "sheets": sheets}
        finally:
            workbook.close()
    elif suffix == ".xls":
        try:
            sheets = _read_spreadsheet_frames(file_name, data)
        except Exception:
            return None
        basis = {
            "format": "xls",
            "sheets": [
                {
                    "name": str(sheet_name),
                    "columns": int(frame.shape[1]),
                    "headers": [
                        _normalized_name(str(cell))
                        for cell in next(
                            (
                                row for row in frame.fillna("").values.tolist()
                                if any(str(cell).strip() for cell in row)
                            ),
                            [],
                        )
                    ],
                }
                for sheet_name, frame in sheets.items()
            ],
        }
    else:
        return None
    encoded = json.dumps(basis, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(encoded.encode("utf-8")).hexdigest()


def price_source_family_identity(
    result: dict,
    *,
    source_name: str,
    source_kind: str,
    template_sha256: str | None = None,
) -> tuple[str, str]:
    """Return a stable internal identity for successive revisions of one source."""
    if source_kind == "url":
        parsed = urlsplit(source_name)
        origin = f"{(parsed.hostname or '').casefold()}{parsed.path.rstrip('/').casefold()}"
    elif template_sha256:
        origin = f"template:{template_sha256}"
    else:
        origin = _normalized_name(Path(source_name).name)
    basis: dict[str, str] = {
        "source_origin": _normalized_name(str(result.get("source_origin") or "unknown")),
        "supplier": _normalized_name(str(result.get("supplier_name") or "")),
        "source_kind": source_kind,
        "origin": origin,
    }
    if not template_sha256:
        basis["document_type"] = _normalized_name(
            str(result.get("document_type") or "")
        )
    if origin.startswith("photo document"):
        basis["document_number"] = _normalized_name(
            str(result.get("document_number") or "")
        )
        basis["document_date"] = str(result.get("document_date") or "")
    encoded = json.dumps(basis, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    fingerprint = sha256(encoded.encode("utf-8")).hexdigest()
    return fingerprint, f"PSF-{fingerprint[:12].upper()}"


def _find_previous_source_revision(
    client,
    company_id: str,
    *,
    family_sha256: str,
    semantic_sha256: str,
) -> tuple[dict | None, int]:
    sources = (
        client.table("company_price_sources")
        .select("source_id,processing_summary,created_at")
        .eq("company_id", company_id)
        .neq("status", "archived")
        .order("created_at", desc=True)
        .execute()
    ).data or []
    family_matches = [
        source
        for source in sources
        if isinstance(source.get("processing_summary"), dict)
        and source["processing_summary"].get("source_family_sha256") == family_sha256
    ]
    if family_matches:
        revision = max(
            int((source.get("processing_summary") or {}).get("source_revision") or 1)
            for source in family_matches
        ) + 1
        return family_matches[0], revision
    semantic_match = next(
        (
            source
            for source in sources
            if isinstance(source.get("processing_summary"), dict)
            and source["processing_summary"].get("semantic_sha256") == semantic_sha256
        ),
        None,
    )
    return semantic_match, 2 if semantic_match else 1


def _unchanged_duplicate_summary(source: dict) -> dict[str, object]:
    previous = dict(source.get("processing_summary") or {})
    total = int(previous.get("total") or 0)
    ready = int(previous.get("ready") or 0)
    summary = {
        "total": total,
        "ready": ready,
        "new": 0,
        "updated": 0,
        "unchanged": ready,
        "unresolved": int(previous.get("unresolved") or 0),
        "excluded": int(previous.get("excluded") or 0),
        "exact_duplicate": True,
        "agent_duration_seconds": 0.0,
        "token_cost": 0.0,
    }
    for key in (
        "source_family_sha256",
        "source_family_code",
        "template_sha256",
        "source_revision",
        "previous_source_id",
    ):
        if previous.get(key) is not None:
            summary[key] = previous[key]
    return summary


def _validate_department(department: str) -> str:
    normalized = department.strip()
    if normalized and normalized not in PRICE_SOURCE_DEPARTMENTS:
        raise PriceSourceError("Choose a department.")
    return normalized


def _validate_public_url(url: str) -> str:
    candidate = url.strip()
    parsed = urlsplit(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise PriceSourceError("Enter a public HTTP or HTTPS URL.")
    if parsed.username or parsed.password or parsed.port not in {None, 80, 443}:
        raise PriceSourceError("The URL must not contain credentials or a custom port.")
    try:
        addresses = {
            item[4][0]
            for item in socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
        }
    except OSError as exc:
        raise PriceSourceError("The supplier page could not be resolved.") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise PriceSourceError("Only public supplier pages can be imported.")
    return candidate


def fetch_public_page(url: str, *, client: httpx.Client | None = None) -> tuple[str, bytes, str]:
    current = _validate_public_url(url)
    http = client or httpx.Client(timeout=20, headers=SUPPLIER_PAGE_HEADERS)
    owns_client = client is None
    try:
        for _ in range(4):
            response = http.get(current, follow_redirects=False)
            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("location")
                if not location:
                    raise PriceSourceError("The supplier page returned an invalid redirect.")
                current = _validate_public_url(urljoin(current, location))
                continue
            for delay_seconds in WORDPRESS_ACCEPTED_RETRY_DELAYS_SECONDS:
                if response.status_code != 202:
                    break
                # Some WordPress/CDN origins acknowledge a page request before
                # the rendered page is available. Retry this bounded state before
                # falling back to a REST endpoint.
                time.sleep(delay_seconds)
                response = http.get(current, follow_redirects=False)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
            if content_type not in {"text/html", "text/plain"}:
                raise PriceSourceError("The URL must point to a readable supplier webpage.")
            content = response.content
            if len(content) > MAX_SOURCE_BYTES:
                raise PriceSourceError("The supplier page is too large to process.")
            visible_text = _visible_text_from_html(response.text)
            primary_diagnostic = f"status_{response.status_code}_bytes_{len(content)}"
            wordpress_diagnostics: list[str] = []
            if not visible_text:
                alternate_urls = [
                    _same_host_wordpress_json_alternate(
                        current,
                        response.headers.get("link", ""),
                    ),
                    _same_host_wordpress_query_route_endpoint(current),
                    _same_host_wordpress_slug_endpoint(current),
                ]
                tried_alternate_urls: set[str] = set()
                accepted_alternate_urls: list[str] = []
                for alternate_url in alternate_urls:
                    if not alternate_url or alternate_url in tried_alternate_urls:
                        continue
                    tried_alternate_urls.add(alternate_url)
                    try:
                        alternate = http.get(alternate_url, follow_redirects=False)
                        if alternate.status_code == 202:
                            accepted_alternate_urls.append(alternate_url)
                            wordpress_diagnostics.append(
                                f"accepted_{len(alternate.content)}"
                            )
                            continue
                        alternate.raise_for_status()
                        if len(alternate.content) > MAX_SOURCE_BYTES:
                            raise PriceSourceError("The supplier page is too large to process.")
                        try:
                            payload = alternate.json()
                        except (AttributeError, ValueError):
                            payload = None
                        rendered = _wordpress_rendered_html(payload)
                        visible_text = _visible_text_from_html(str(rendered or ""))
                        wordpress_diagnostics.append(
                            f"status_{alternate.status_code}_bytes_{len(alternate.content)}_text_{len(visible_text)}"
                        )
                        if visible_text:
                            return current, alternate.content, visible_text
                    except httpx.HTTPError as exc:
                        status_code = getattr(getattr(exc, "response", None), "status_code", "network")
                        wordpress_diagnostics.append(f"error_{status_code}")
                for delay_seconds in WORDPRESS_ACCEPTED_RETRY_DELAYS_SECONDS:
                    if visible_text or not accepted_alternate_urls:
                        break
                    time.sleep(delay_seconds)
                    retry_urls = accepted_alternate_urls
                    accepted_alternate_urls = []
                    for alternate_url in retry_urls:
                        try:
                            alternate = http.get(alternate_url, follow_redirects=False)
                            if alternate.status_code == 202:
                                accepted_alternate_urls.append(alternate_url)
                                continue
                            alternate.raise_for_status()
                            if len(alternate.content) > MAX_SOURCE_BYTES:
                                raise PriceSourceError("The supplier page is too large to process.")
                            try:
                                payload = alternate.json()
                            except (AttributeError, ValueError):
                                payload = None
                            rendered = _wordpress_rendered_html(payload)
                            visible_text = _visible_text_from_html(str(rendered or ""))
                            wordpress_diagnostics.append(
                                f"retry_status_{alternate.status_code}_bytes_{len(alternate.content)}_text_{len(visible_text)}"
                            )
                            if visible_text:
                                return current, alternate.content, visible_text
                        except httpx.HTTPError as exc:
                            status_code = getattr(getattr(exc, "response", None), "status_code", "network")
                            wordpress_diagnostics.append(f"retry_error_{status_code}")
            if not visible_text:
                raise PriceSourceError(
                    "This supplier page does not expose readable text. "
                    "Upload its PDF, screenshot, or photo instead. "
                    f"[url-fetch-v6 primary={primary_diagnostic} wordpress={','.join(wordpress_diagnostics) or 'not_attempted'}]"
                )
            return current, content, visible_text
        raise PriceSourceError("The supplier page redirected too many times.")
    except httpx.HTTPError as exc:
        raise PriceSourceError("The supplier page could not be downloaded.") from exc
    finally:
        if owns_client:
            http.close()


STRUCTURED_SPREADSHEET_MAX_ROWS_PER_AGENT_CALL = 12


def _read_spreadsheet_frames(
    file_name: str,
    data: bytes,
    *,
    nrows: int | None = None,
) -> dict[str, pd.DataFrame]:
    """Read legacy and OOXML workbooks without inventing a header row."""
    suffix = Path(file_name).suffix.lower()
    if suffix not in {".xls", ".xlsx"}:
        return {}
    kwargs: dict[str, object] = {
        "sheet_name": None,
        "header": None,
        "dtype": str,
    }
    if nrows is not None:
        kwargs["nrows"] = nrows
    if suffix == ".xls":
        kwargs["engine"] = "xlrd"
    return pd.read_excel(BytesIO(data), **kwargs)


def _spreadsheet_row_text(row: list[object]) -> str:
    return " | ".join(str(cell).strip() for cell in row if str(cell).strip())


def _spreadsheet_header_index(rows: list[list[object]]) -> int:
    """Find a conventional item-table header while preserving preamble evidence."""
    markers = {
        "sku", "item", "description", "material", "product", "quantity",
        "unit", "price", "amount", "total", "מק", "פריט", "כמות", "מחיר",
    }
    best_index = 0
    best_score = 0
    for index, row in enumerate(rows[:30]):
        tokens = {
            token
            for cell in row
            for token in re.findall(r"[a-zA-Zא-ת]+", str(cell).casefold())
        }
        score = len(tokens & markers)
        if score > best_score:
            best_index, best_score = index, score
    return best_index if best_score >= 2 else 0


def _spreadsheet_sheet_rows(frame: pd.DataFrame) -> list[list[object]]:
    return [
        list(row)
        for row in frame.fillna("").values.tolist()
        if any(str(cell).strip() for cell in row)
    ]


def extract_spreadsheet_text(file_name: str, data: bytes) -> str:
    suffix = Path(file_name).suffix.lower()
    if suffix == ".csv":
        text = data.decode("utf-8-sig", errors="replace")
        rows = list(csv.reader(text.splitlines()))
        return "\n".join(" | ".join(cell.strip() for cell in row) for row in rows)[:180_000]
    if suffix in {".xls", ".xlsx"}:
        sheets = _read_spreadsheet_frames(file_name, data)
        parts: list[str] = []
        for sheet_name, frame in sheets.items():
            parts.append(f"SHEET: {sheet_name}")
            parts.extend(_spreadsheet_row_text(row) for row in _spreadsheet_sheet_rows(frame))
        return "\n".join(parts)[:180_000]
    return ""


def extract_spreadsheet_text_chunks(file_name: str, data: bytes) -> list[str]:
    """Repeat workbook context and bounded row groups for independent agent calls."""
    suffix = Path(file_name).suffix.lower()
    if suffix not in {".xls", ".xlsx"}:
        return [extract_spreadsheet_text(file_name, data)]
    groups: list[str] = []
    for sheet_name, frame in _read_spreadsheet_frames(file_name, data).items():
        rows = _spreadsheet_sheet_rows(frame)
        if not rows:
            continue
        header_index = _spreadsheet_header_index(rows)
        context_rows = rows[:header_index]
        header_row = rows[header_index]
        data_rows = rows[header_index + 1:] or [header_row]
        prefix = [f"SHEET: {sheet_name}"]
        prefix.extend(_spreadsheet_row_text(row) for row in context_rows)
        header_text = _spreadsheet_row_text(header_row)
        for offset in range(0, len(data_rows), STRUCTURED_SPREADSHEET_MAX_ROWS_PER_AGENT_CALL):
            source_rows = data_rows[offset:offset + STRUCTURED_SPREADSHEET_MAX_ROWS_PER_AGENT_CALL]
            lines = [*prefix, f"TABLE HEADER: {header_text}"]
            lines.extend(_spreadsheet_row_text(row) for row in source_rows)
            groups.append("\n".join(lines))
    return groups or [extract_spreadsheet_text(file_name, data)]


def _spreadsheet_header_key(value: object) -> str:
    return re.sub(r"[^a-z0-9א-ת]+", "", str(value or "").casefold())


def _spreadsheet_row_evidence_records(file_name: str, data: bytes) -> list[dict[str, str]]:
    """Return literal row evidence keyed by the workbook's SKU or description.

    Agent extraction remains responsible for commercial interpretation. This
    helper merely prevents a proven column such as ``Format / size`` from
    disappearing before deterministic taxonomy and purchase-format parsing.
    """
    suffix = Path(file_name).suffix.lower()
    if suffix not in {".xls", ".xlsx"}:
        return []
    records: list[dict[str, str]] = []
    for _sheet_name, frame in _read_spreadsheet_frames(file_name, data).items():
        rows = _spreadsheet_sheet_rows(frame)
        if not rows:
            continue
        header_index = _spreadsheet_header_index(rows)
        header = rows[header_index]
        header_keys = [_spreadsheet_header_key(value) for value in header]
        sku_index = next(
            (index for index, key in enumerate(header_keys)
             if key in {"sku", "itemcode", "productcode", "מק"}),
            None,
        )
        description_index = next(
            (index for index, key in enumerate(header_keys)
             if key in {"itemdescription", "description", "item", "product", "material", "שםפריט"}),
            None,
        )
        if sku_index is None and description_index is None:
            continue
        for source_row in rows[header_index + 1:]:
            cells = [str(value or "").strip() for value in source_row]
            if not any(cells):
                continue
            evidence = " | ".join(
                f"{str(header[index]).strip()}: {cell}"
                for index, cell in enumerate(cells)
                if cell and index < len(header) and str(header[index]).strip()
            )
            if not evidence:
                continue
            records.append({
                "sku": cells[sku_index] if sku_index is not None and sku_index < len(cells) else "",
                "description": (
                    cells[description_index]
                    if description_index is not None and description_index < len(cells)
                    else ""
                ),
                "evidence": evidence,
            })
    return records


def enrich_price_source_rows_from_spreadsheet(
    result: dict[str, Any],
    *,
    file_name: str,
    data: bytes,
) -> dict[str, Any]:
    """Attach unambiguous structured-sheet row evidence before taxonomy.

    The context is deliberately private and transient. It is not rendered as
    the item's source-description line, and it never overwrites price, unit,
    quantity, SKU or any agent conclusion. It only gives the deterministic
    resolver literal source columns it can safely parse.
    """
    records = _spreadsheet_row_evidence_records(file_name, data)
    if not records:
        return result

    def key(value: object) -> str:
        return re.sub(r"[^\w]+", "", str(value or "").casefold(), flags=re.UNICODE)

    records_by_sku: dict[str, list[dict[str, str]]] = {}
    records_by_description: dict[str, list[dict[str, str]]] = {}
    for record in records:
        if sku := key(record["sku"]):
            records_by_sku.setdefault(sku, []).append(record)
        if description := key(record["description"]):
            records_by_description.setdefault(description, []).append(record)

    for row in result.get("rows") or []:
        if not isinstance(row, dict):
            continue
        candidates = records_by_sku.get(key(row.get("raw_sku")), [])
        if len(candidates) != 1:
            candidates = records_by_description.get(key(row.get("raw_description")), [])
        if len(candidates) == 1:
            row["_source_table_evidence"] = candidates[0]["evidence"]
    return result


def merge_price_source_agent_results(results: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Merge independently extracted spreadsheet row groups into one source result.

    The workbook-level header fields repeat in every request.  Rows and usage
    records are intentionally accumulated in input order; the first complete
    header remains authoritative so a later partial group cannot overwrite it.
    """
    if not results:
        raise PriceSourceError("No spreadsheet row groups could be extracted.")
    merged = deepcopy(dict(results[0]))
    merged["rows"] = []
    merged["_agent_usage"] = []
    for result in results:
        merged["rows"].extend(deepcopy(list(result.get("rows") or [])))
        usage = result.get("_agent_usage")
        if isinstance(usage, dict):
            merged["_agent_usage"].append(deepcopy(usage))
        elif isinstance(usage, list):
            merged["_agent_usage"].extend(
                deepcopy(item) for item in usage if isinstance(item, dict)
            )
        for key, value in result.items():
            if key in {"rows", "_agent_usage"}:
                continue
            if merged.get(key) in (None, "", [], {}):
                merged[key] = deepcopy(value)
    # Each agent group numbers its local table from one.  The persisted source
    # requires one source-wide sequence, and a spreadsheet row has no stable
    # supplier line id unless the evidence explicitly supplies one.
    for source_row_number, row in enumerate(merged["rows"], start=1):
        if isinstance(row, dict):
            row["source_row_number"] = source_row_number
    return merged


def _source_extension(file_name: str) -> str:
    suffix = Path(file_name).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise PriceSourceError("Upload PDF, XLS, XLSX, CSV, JPEG, PNG, TIFF, or HEIC")
    return suffix


def _date_or_none(value: str):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date().isoformat() if value else None
    except ValueError:
        return None


def list_price_sources(access) -> list[dict]:
    client = get_supabase_client()
    assert_company_owner(client, str(access.user_id), str(access.company_id))
    return (
        client.table("company_price_sources")
        .select(
            "source_id,source_name,source_kind,source_url,storage_path,mime_type,"
            "supplier_id,category,document_type,document_date,currency,vat_mode,status,"
            "processing_summary,created_at,processed_at,company_suppliers(supplier_name,supplier_hp)"
        )
        .eq("company_id", str(access.company_id))
        .neq("status", "archived")
        .order("created_at", desc=True)
        .execute()
    ).data or []


def _active_pricing_policies_by_family(client) -> dict[str, Mapping[str, Any]]:
    """Load the Global Pricing Key registry for the Price Source indicator.

    The ``KeyError`` branch only preserves the small in-memory repository
    doubles used by older unit tests.  A real database/RPC failure remains
    visible rather than silently reverting production to the old endpoint map.
    """
    try:
        policies = (
            client.table("reference_material_family_pricing_policies")
            .select("family_id,pricing_key_attribute_codes,purchase_format_policy,active")
            .eq("active", True)
            .execute()
        ).data or []
        families = (
            client.table("reference_material_families")
            .select("family_id,family_code,active")
            .eq("active", True)
            .execute()
        ).data or []
    except KeyError:
        return {}
    return pricing_policy_by_family_code(policies, families=families)


def list_price_catalog(access) -> list[dict]:
    """Return active normalized supplier offers enriched for catalog display."""
    client = get_supabase_client()
    company_id = str(access.company_id)
    assert_company_owner(client, str(access.user_id), company_id)
    offers = (
        client.table("company_material_offers")
        .select(
            "offer_id,company_material_id,supplier_id,source_id,source_row_id,"
            "source_price,source_unit,purchase_unit,calculation_unit,conversion_factor,"
            "normalized_price,normalized_unit,currency,vat_included,valid_from,"
            "confidence,created_at,purchasable_dimensions"
        )
        .eq("company_id", company_id)
        .eq("status", "active")
        .execute()
    ).data or []
    if not offers:
        return []
    pricing_policies = _active_pricing_policies_by_family(client)

    materials = (
        client.table("company_material_items")
        .select(
            "company_material_id,category,canonical_name,preferred_unit,"
            "specifications,reference_material_id,pricing_identity_id"
        )
        .eq("company_id", company_id)
        .neq("status", "archived")
        .execute()
    ).data or []
    suppliers = (
        client.table("company_suppliers")
        .select("supplier_id,supplier_name")
        .eq("company_id", company_id)
        .eq("active", True)
        .execute()
    ).data or []
    source_rows = (
        client.table("company_price_source_rows")
        .select(
            "row_id,raw_description,normalized_name,raw_price,raw_currency,raw_unit,"
            "raw_vat_included,purchase_unit,calculation_unit,conversion_factor,"
            "normalized_unit,result_status,evidence,reason_codes"
        )
        .eq("company_id", company_id)
        .execute()
    ).data or []
    sources = (
        client.table("company_price_sources")
        .select(
            "source_id,source_name,source_kind,source_url,processing_summary,"
            "currency,vat_mode,processed_at,created_at"
        )
        .eq("company_id", company_id)
        .execute()
    ).data or []

    material_by_id = {
        str(row["company_material_id"]): row for row in materials
    }
    supplier_by_id = {str(row["supplier_id"]): row for row in suppliers}
    source_row_by_id = {str(row["row_id"]): row for row in source_rows}
    source_by_id = {str(row["source_id"]): row for row in sources}
    catalog: list[dict] = []
    for offer in offers:
        material = material_by_id.get(str(offer.get("company_material_id")))
        if not material:
            continue
        supplier = supplier_by_id.get(str(offer.get("supplier_id")), {})
        source_row = source_row_by_id.get(str(offer.get("source_row_id")), {})
        source = source_by_id.get(str(offer.get("source_id")), {})
        category = canonical_price_source_category(str(material.get("category") or "Other"))
        # ``Other`` remains a temporary compatibility bucket. It cannot claim
        # a production department until Source Agent proves a catalog family.
        department = PRICE_CATALOG_DEPARTMENTS.get(category, "Wood")
        source_summary = source.get("processing_summary") or {}
        supplier_name = str(supplier.get("supplier_name") or "Unknown supplier")
        if source_summary.get("source_origin") == "company_internal":
            supplier_name = "Internal estimate"
        identity_status = material_identity_status(
            material,
            pricing_policies=pricing_policies,
            purchasable_dimensions=offer.get("purchasable_dimensions"),
        )
        specifications = dict(material.get("specifications") or {})
        material_family = str(specifications.get("material_family") or "").strip()
        stored_name = str(material.get("canonical_name") or "Material")
        canonical_name = stored_name
        offer_dimensions = offer.get("purchasable_dimensions") or {}
        # Format through the material component, but translate the global
        # resolver key back into its established user-facing entity first.
        if material_family:
            display_specifications = dict(specifications)
            if isinstance(offer_dimensions, Mapping):
                for field in ("length_mm", "width_mm", "depth_mm", "diameter_mm"):
                    if not display_specifications.get(field) and offer_dimensions.get(field):
                        display_specifications[field] = offer_dimensions[field]
            canonical_name = canonical_material_display_name(
                source_family_for_catalog_family(material_family),
                display_specifications,
                fallback=canonical_name,
            )
        catalog.append(
            {
                **offer,
                "department": department,
                "material_type": category,
                "canonical_name": canonical_name,
                "display_label": material_catalog_display_label(
                    stored_name if material_family else canonical_name, family=material_family,
                    purchase_kind=str(offer.get("purchase_unit") or ""),
                    specifications={**specifications, **{
                        key: offer_dimensions[key] for key in ("voltage_v", "rated_w_per_m")
                        if isinstance(offer_dimensions, Mapping) and key in offer_dimensions
                    }},
                ),
                "identity_status": {
                    "tone": identity_status.tone,
                    "label": identity_status.label,
                    "known_path": list(identity_status.known_path),
                    "missing": list(identity_status.missing),
                    "detail": identity_status.detail,
                },
                "original_name": str(source_row.get("raw_description") or ""),
                "source_row": source_row,
                "supplier_name": supplier_name,
                "source_name": str(source.get("source_name") or ""),
                "source_kind": str(source.get("source_kind") or ""),
                "source_url": str(source.get("source_url") or ""),
                "updated_at": (
                    offer.get("valid_from")
                    or source.get("processed_at")
                    or offer.get("created_at")
                    or source.get("created_at")
                ),
            }
        )
    return sorted(
        catalog,
        key=lambda row: (
            PRICE_CATALOG_DEPARTMENT_ORDER.get(str(row["department"]), 99),
            str(row["material_type"]).casefold(),
            str(row["canonical_name"]).casefold(),
            str(row["supplier_name"]).casefold(),
        ),
    )


def list_material_jobs(access) -> list[dict]:
    """Return active supplier material-job offers, separate from material offers."""
    client = get_supabase_client()
    company_id = str(access.company_id)
    assert_company_owner(client, str(access.user_id), company_id)
    offers = (
        client.table("company_supplier_operation_offers")
        .select(
            "operation_offer_id,operation_id,supplier_id,source_id,source_row_id,"
            "raw_service_name,source_price,pricing_basis,source_unit_label,currency,"
            "vat_included,valid_from,confidence,created_at"
        )
        .eq("company_id", company_id)
        .eq("status", "active")
        .execute()
    ).data or []
    if not offers:
        return []

    operation_ids = list({str(row.get("operation_id")) for row in offers if row.get("operation_id")})
    operations = []
    if operation_ids:
        operations = (
            client.table("reference_operations")
            .select("operation_id,operation_code,department,operation_name")
            .in_("operation_id", operation_ids)
            .execute()
        ).data or []
    suppliers = (
        client.table("company_suppliers")
        .select("supplier_id,supplier_name")
        .eq("company_id", company_id)
        .execute()
    ).data or []
    sources = (
        client.table("company_price_sources")
        .select(
            "source_id,source_name,source_kind,source_url,processing_summary,"
            "currency,vat_mode,processed_at,created_at"
        )
        .eq("company_id", company_id)
        .neq("status", "archived")
        .execute()
    ).data or []
    operation_by_id = {str(row["operation_id"]): row for row in operations}
    supplier_by_id = {str(row["supplier_id"]): row for row in suppliers}
    source_by_id = {str(row["source_id"]): row for row in sources}
    jobs: list[dict] = []
    for offer in offers:
        operation = operation_by_id.get(str(offer.get("operation_id")))
        source = source_by_id.get(str(offer.get("source_id")))
        if not operation or not source:
            continue
        supplier = supplier_by_id.get(str(offer.get("supplier_id")), {})
        summary = source.get("processing_summary") or {}
        supplier_name = str(supplier.get("supplier_name") or "Unknown supplier")
        if summary.get("source_origin") == "company_internal":
            supplier_name = "Internal estimate"
        operation_department = str(operation.get("department") or "").casefold()
        jobs.append(
            {
                **offer,
                "operation_name": str(operation.get("operation_name") or "Material job"),
                "operation_code": str(operation.get("operation_code") or ""),
                "department": {
                    "metal": "Metal",
                    "coating": "Coating",
                    "stone": "Stone",
                }.get(operation_department, "Wood"),
                "supplier_name": supplier_name,
                "source": source,
                "updated_at": (
                    offer.get("valid_from")
                    or source.get("processed_at")
                    or offer.get("created_at")
                    or source.get("created_at")
                ),
            }
        )
    # A previous build could store both an omitted and a "piece" unit for the
    # same supplier-defined job. Keep source history, but display one current
    # catalog offer, choosing the newest evidence deterministically.
    visible_jobs: dict[tuple[str, str, str, str, str, str, str], dict] = {}
    for job in jobs:
        identity = supplier_operation_offer_catalog_key(job)
        prior = visible_jobs.get(identity)
        if prior is None or str(job.get("updated_at") or "") > str(prior.get("updated_at") or ""):
            visible_jobs[identity] = job
    return sorted(
        visible_jobs.values(),
        key=lambda row: (
            str(row["department"]).casefold(),
            str(row["operation_name"]).casefold(),
            str(row["supplier_name"]).casefold(),
        ),
    )


def load_price_source_bytes(access, reference: str | None) -> bytes | None:
    prefix = f"storage://{PRICE_SOURCE_BUCKET}/"
    if not reference or not reference.startswith(prefix):
        return None
    object_path = reference.removeprefix(prefix)
    company_prefix = f"{access.company_id}/"
    if not object_path.startswith(company_prefix):
        raise PermissionError("Price source is not available to this company.")
    client = get_supabase_client()
    assert_company_owner(client, str(access.user_id), str(access.company_id))
    return client.storage.from_(PRICE_SOURCE_BUCKET).download(object_path)


def create_price_source_download_url(
    access,
    reference: str | None,
    *,
    file_name: str,
    expires_in: int = 3600,
) -> str | None:
    """Return a short-lived direct-download URL for an owned source file."""
    prefix = f"storage://{PRICE_SOURCE_BUCKET}/"
    if not reference or not reference.startswith(prefix):
        return None
    object_path = reference.removeprefix(prefix)
    company_prefix = f"{access.company_id}/"
    if not object_path.startswith(company_prefix):
        raise PermissionError("Price source is not available to this company.")
    client = get_supabase_client()
    assert_company_owner(client, str(access.user_id), str(access.company_id))
    response = client.storage.from_(PRICE_SOURCE_BUCKET).create_signed_url(
        object_path,
        expires_in,
        {"download": Path(file_name).name},
    )
    if isinstance(response, dict):
        return response.get("signedURL") or response.get("signed_url")
    return getattr(response, "signedURL", None) or getattr(response, "signed_url", None)


def load_price_source_rows(access, source_id: str) -> list[dict]:
    client = get_supabase_client()
    assert_company_owner(client, str(access.user_id), str(access.company_id))
    return (
        client.table("company_price_source_rows")
        .select("*")
        .eq("company_id", str(access.company_id))
        .eq("source_id", source_id)
        .order("source_row_number")
        .execute()
    ).data or []


def price_source_row_canonical_name(row: Mapping[str, Any]) -> str:
    """Render a processed source row through the shared material component.

    ``raw_description`` is immutable supplier evidence and is deliberately
    never used as a material name when a deterministic family is known.
    """
    evidence = row.get("evidence")
    evidence = evidence if isinstance(evidence, Mapping) else {}
    family = str(row.get("material_family") or evidence.get("material_family") or "").strip()
    attributes = row.get("identity_attributes")
    if not isinstance(attributes, Mapping):
        attributes = evidence.get("identity_attributes")
    return canonical_material_display_name(
        source_family_for_catalog_family(family),
        attributes if isinstance(attributes, Mapping) else {},
        fallback=row.get("normalized_name") or row.get("raw_description"),
    )


def list_unresolved_price_source_rows(access) -> list[dict]:
    """Return reviewable rows from non-archived sources with source context."""
    client = get_supabase_client()
    company_id = str(access.company_id)
    assert_company_owner(client, str(access.user_id), company_id)
    rows = (
        client.table("company_price_source_rows")
        .select("*")
        .eq("company_id", company_id)
        .eq("result_status", "unresolved")
        .order("created_at", desc=True)
        .execute()
    ).data or []
    if not rows:
        return []
    sources = (
        client.table("company_price_sources")
        .select(
            "source_id,source_name,source_kind,source_url,storage_path,mime_type,"
            "category,document_date,currency,status,processing_summary,"
            "company_suppliers(supplier_name)"
        )
        .eq("company_id", company_id)
        .neq("status", "archived")
        .execute()
    ).data or []
    sources_by_id = {str(source["source_id"]): source for source in sources}
    return [
        {
            **row,
            "canonical_name": price_source_row_canonical_name(row),
            "source": sources_by_id[str(row["source_id"])],
        }
        for row in rows
        if str(row.get("source_id")) in sources_by_id
    ]


def _owned_price_source(client, company_id: str, source_id: str) -> dict:
    rows = (
        client.table("company_price_sources")
        .select("*")
        .eq("company_id", company_id)
        .eq("source_id", source_id)
        .limit(1)
        .execute()
    ).data or []
    if not rows or rows[0].get("status") == "archived":
        raise PriceSourceError("Price source not found")
    return rows[0]


def save_price_source_supplier_settings(access, source_id: str, values: Mapping[str, Any]) -> dict:
    """Apply canonical supplier settings from any one of its source documents.

    A source is only an access point. Supplier name, HeadPay and VAT are
    canonical supplier facts, therefore the last explicit owner correction
    applies to every source and active offer in that supplier lane. Historic
    spellings remain aliases so a later OCR document still rejoins the same
    supplier after a deliberate rename.
    """
    client = get_supabase_client()
    company_id = str(access.company_id)
    assert_company_owner(client, str(access.user_id), company_id)
    source = _owned_price_source(client, company_id, source_id)
    requested_name = " ".join(str(values.get("supplier_name") or "").split())
    if not requested_name:
        raise PriceSourceError("Enter a canonical supplier name")
    requested_key = supplier_merge_key(requested_name)
    if not requested_key:
        raise PriceSourceError("Enter a readable canonical supplier name")
    requested_hp = re.sub(r"\D", "", str(values.get("supplier_hp") or ""))
    if requested_hp and not re.fullmatch(r"[1-9]\d{8}", requested_hp):
        raise PriceSourceError("HeadPay must contain exactly nine digits and cannot start with zero")
    vat_mode = str(values.get("vat_mode") or "")
    if vat_mode not in {"included", "excluded"}:
        raise PriceSourceError("Choose whether VAT is included")

    suppliers = (
        client.table("company_suppliers")
        .select("supplier_id,supplier_name,normalized_name,supplier_hp,categories,created_at")
        .eq("company_id", company_id)
        .execute()
    ).data or []
    supplier_id = str(source.get("supplier_id") or "")
    current_supplier = next(
        (candidate for candidate in suppliers if str(candidate.get("supplier_id") or "") == supplier_id),
        None,
    )
    if current_supplier is None:
        matched = match_existing_supplier(
            requested_name,
            suppliers,
            supplier_hp=requested_hp,
            aliases_by_supplier_id=_supplier_aliases_by_id(client, company_id),
        )
        if matched:
            current_supplier = matched
            supplier_id = str(matched["supplier_id"])
            client.table("company_price_sources").update(
                {"supplier_id": supplier_id, "updated_at": datetime.now(timezone.utc).isoformat()}
            ).eq("company_id", company_id).eq("source_id", source_id).execute()
        else:
            current_supplier = client.table("company_suppliers").insert(
                {
                    "company_id": company_id,
                    "supplier_name": requested_name,
                    "normalized_name": requested_key,
                    "supplier_hp": requested_hp or None,
                    "categories": [],
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            ).execute().data[0]
            supplier_id = str(current_supplier["supplier_id"])
            client.table("company_price_sources").update(
                {"supplier_id": supplier_id, "updated_at": datetime.now(timezone.utc).isoformat()}
            ).eq("company_id", company_id).eq("source_id", source_id).execute()

    for candidate in suppliers:
        if str(candidate.get("supplier_id") or "") == supplier_id:
            continue
        if supplier_merge_key(candidate.get("supplier_name") or candidate.get("normalized_name")) == requested_key:
            raise PriceSourceError("That canonical supplier name already belongs to another supplier")
        if requested_hp and str(candidate.get("supplier_hp") or "") == requested_hp:
            raise PriceSourceError("That HeadPay already belongs to another supplier")

    aliases = (
        client.table("company_supplier_aliases")
        .select("supplier_id,alias_name,normalized_name")
        .eq("company_id", company_id)
        .execute()
    ).data or []
    former_name = str(current_supplier.get("supplier_name") or "").strip()
    former_alias_key = _normalized_name(former_name)
    if former_name and former_alias_key:
        alias_owner = next(
            (alias for alias in aliases if str(alias.get("normalized_name") or "") == former_alias_key),
            None,
        )
        if alias_owner and str(alias_owner.get("supplier_id") or "") != supplier_id:
            raise PriceSourceError("The previous supplier name is already an alias for another supplier")
        if alias_owner is None:
            client.table("company_supplier_aliases").insert(
                {
                    "company_id": company_id,
                    "supplier_id": supplier_id,
                    "alias_name": former_name,
                    "normalized_name": former_alias_key,
                    "alias_kind": "manual",
                    "source_id": None,
                }
            ).execute()

    client.table("company_suppliers").update(
        {
            "supplier_name": requested_name,
            "normalized_name": requested_key,
            "supplier_hp": requested_hp or None,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    ).eq("company_id", company_id).eq("supplier_id", supplier_id).execute()

    supplier_sources = (
        client.table("company_price_sources")
        .select("source_id,document_date,processing_summary")
        .eq("company_id", company_id)
        .eq("supplier_id", supplier_id)
        .neq("status", "archived")
        .execute()
    ).data or []
    vat_included = vat_mode == "included"
    for supplier_source in supplier_sources:
        supplier_source_id = str(supplier_source["source_id"])
        summary = dict(supplier_source.get("processing_summary") or {})
        vat_rate, vat_rate_origin = price_source_vat_rate(
            document_date=supplier_source.get("document_date"),
            document_subtotal=summary.get("document_subtotal"),
            document_vat_amount=summary.get("document_vat_amount"),
            document_total=summary.get("document_total"),
        )
        summary.update(
            {
                "vat_basis": "manual_supplier_override",
                "vat_rate": vat_rate,
                "vat_rate_origin": vat_rate_origin,
                "supplier_settings_source_id": source_id,
            }
        )
        client.table("company_price_source_rows").update(
            {"raw_vat_included": vat_included}
        ).eq("company_id", company_id).eq("source_id", supplier_source_id).execute()
        client.table("company_price_sources").update(
            {
                "vat_mode": vat_mode,
                "processing_summary": summary,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        ).eq("company_id", company_id).eq("source_id", supplier_source_id).execute()
    client.table("company_material_offers").update(
        {"vat_included": vat_included}
    ).eq("company_id", company_id).eq("supplier_id", supplier_id).execute()
    client.table("company_supplier_operation_offers").update(
        {"vat_included": vat_included}
    ).eq("company_id", company_id).eq("supplier_id", supplier_id).execute()
    return {
        "supplier_id": supplier_id,
        "supplier_name": requested_name,
        "supplier_hp": requested_hp,
        "vat_mode": vat_mode,
        "source_count": len(supplier_sources),
    }


def _refresh_price_source_summary(client, company_id: str, source_id: str) -> None:
    source = _owned_price_source(client, company_id, source_id)
    rows = (
        client.table("company_price_source_rows")
        .select("result_status,raw_vat_included,evidence")
        .eq("company_id", company_id)
        .eq("source_id", source_id)
        .execute()
    ).data or []
    ready = sum(row.get("result_status") in {"new", "updated"} for row in rows)
    new = sum(
        row.get("result_status") == "new"
        and (row.get("evidence") or {}).get("comparison_status") != "unchanged"
        for row in rows
    )
    unchanged = sum(
        row.get("result_status") in {"new", "updated"}
        and (row.get("evidence") or {}).get("comparison_status") == "unchanged"
        for row in rows
    )
    updated = ready - new - unchanged
    unresolved = sum(row.get("result_status") == "unresolved" for row in rows)
    excluded = sum(row.get("result_status") == "excluded" for row in rows)
    material_types = sorted(
        {
            canonical_price_source_category(str((row.get("evidence") or {}).get("material_type") or "Other"))
            for row in rows
            if row.get("result_status") != "excluded"
        },
        key=str.casefold,
    )
    vat_values = {
        row.get("raw_vat_included")
        for row in rows
        if row.get("result_status") != "excluded"
    }
    vat_mode = (
        "included" if vat_values == {True}
        else "excluded" if vat_values == {False}
        else "unknown" if vat_values in (set(), {None})
        else "mixed"
    )
    summary = dict(source.get("processing_summary") or {})
    summary.update(
        {
            "ready": ready,
            "new": new,
            "updated": updated,
            "unchanged": unchanged,
            "unresolved": unresolved,
            "excluded": excluded,
            "total": len(rows),
            "material_types": material_types,
        }
    )
    category = material_types[0] if len(material_types) == 1 else "Mixed"
    client.table("company_price_sources").update(
        {
            "category": category,
            "vat_mode": vat_mode,
            "status": "ready" if unresolved == 0 else "partial",
            "processing_summary": summary,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    ).eq("company_id", company_id).eq("source_id", source_id).execute()


_SOURCE_DEFAULT_RESOLVED_REASONS = {
    "below_auto_activation_threshold",
    "unknown_currency",
    "unknown_vat",
    "vat_basis_unknown",
    "zero_quantity",
}
_SOURCE_DEFAULT_BLOCKING_REASONS = {
    "ambiguous_material",
    "ambiguous_unit",
    "document_total_mismatch",
    "material_type_unresolved",
    "missing_unit",
    "package_conversion_unresolved",
    "unsupported_material",
}
_INTERNAL_NON_MATERIAL_PATTERN = re.compile(
    r"\b(?:assembly|delivery|electricity|grand\s+total|installation|labor|labour|"
    r"margin|markup|overhead|rent|salary|shipping|subtotal|total|wages?|"
    r"амортизация|аренда|доставка|зарплата|итого|маржа|монтаж|накладные|наценка|"
    r"работа|работы|сборка|труд|הרכבה|התקנה|משלוח|עבודה|תקורה)\b",
    re.IGNORECASE,
)


def prepare_internal_estimate_row_defaults(
    row: dict,
    *,
    currency: str,
    vat_mode: str,
) -> dict:
    """Apply confirmed source defaults without hiding unresolved row evidence."""
    prepared = dict(row)
    reasons = set(prepared.get("reason_codes") or [])
    description = " ".join(
        str(prepared.get(key) or "")
        for key in ("raw_description", "normalized_name")
    ).casefold()
    if _INTERNAL_NON_MATERIAL_PATTERN.search(description):
        prepared["result_status"] = "excluded"
        prepared["reason_codes"] = sorted(reasons | {"internal_non_material_cost"})
        return prepared

    if not prepared.get("raw_currency"):
        prepared["raw_currency"] = currency
    if prepared.get("raw_vat_included") is None:
        prepared["raw_vat_included"] = vat_mode == "included"
    reasons -= _SOURCE_DEFAULT_RESOLVED_REASONS
    prepared["reason_codes"] = sorted(reasons)

    evidence = prepared.get("evidence") or {}
    material_type = canonical_price_source_category(
        str(evidence.get("material_type") or "Other")
    )
    purchase_unit = str(prepared.get("purchase_unit") or "")
    calculation_unit = str(prepared.get("calculation_unit") or "")
    try:
        raw_price = float(prepared.get("raw_price") or 0)
        conversion_factor = float(prepared.get("conversion_factor") or 0)
    except (TypeError, ValueError):
        raw_price = 0
        conversion_factor = 0
    can_activate = all(
        (
            raw_price > 0,
            bool(str(prepared.get("normalized_name") or "").strip()),
            bool(str(prepared.get("raw_unit") or "").strip()),
            len(str(prepared.get("raw_currency") or "").strip()) == 3,
            material_type in PRICE_SOURCE_CATEGORIES,
            purchase_unit in CANONICAL_UNIT_CODES - {"unknown", "other"},
            calculation_unit in CANONICAL_UNIT_CODES - {"unknown", "other"},
            conversion_factor > 0,
            not (reasons & _SOURCE_DEFAULT_BLOCKING_REASONS),
        )
    )
    if can_activate:
        prepared["normalized_price"] = raw_price / conversion_factor
        prepared["normalized_unit"] = calculation_unit
        prepared["result_status"] = "ready"
    else:
        prepared["result_status"] = "unresolved"
    return prepared


def apply_price_source_defaults(
    access,
    source_id: str,
    *,
    currency: str,
    vat_mode: str,
) -> dict[str, int]:
    """Confirm one internal source's currency and VAT, then activate safe rows."""
    normalized_currency = currency.strip().upper()
    if len(normalized_currency) != 3:
        raise PriceSourceError("Enter a three-letter currency code")
    if vat_mode not in {"included", "excluded"}:
        raise PriceSourceError("Choose whether VAT is included")

    client = get_supabase_client()
    company_id = str(access.company_id)
    assert_company_owner(client, str(access.user_id), company_id)
    source = _owned_price_source(client, company_id, source_id)
    summary = dict(source.get("processing_summary") or {})
    if summary.get("source_origin") != "company_internal":
        raise PriceSourceError("Source defaults are available for internal estimates")
    rows = (
        client.table("company_price_source_rows")
        .select("*")
        .eq("company_id", company_id)
        .eq("source_id", source_id)
        .order("source_row_number")
        .execute()
    ).data or []
    prepared_rows = [
        prepare_internal_estimate_row_defaults(
            row,
            currency=normalized_currency,
            vat_mode=vat_mode,
        )
        for row in rows
    ]
    ready_rows = [row for row in prepared_rows if row["result_status"] == "ready"]

    materials = (
        client.table("company_material_items")
        .select("company_material_id,category,normalized_name,status")
        .eq("company_id", company_id)
        .execute()
    ).data or []
    material_by_identity = {
        (str(item.get("category") or ""), str(item.get("normalized_name") or "")):
        item["company_material_id"]
        for item in materials
    }
    archived_material_ids = {
        str(item["company_material_id"])
        for item in materials
        if item.get("status") == "archived"
    }
    missing_materials: dict[tuple[str, str], dict] = {}
    for row in ready_rows:
        evidence = dict(row.get("evidence") or {})
        category = canonical_price_source_category(
            str(evidence.get("material_type") or "Other")
        )
        normalized_name = _normalized_name(str(row.get("normalized_name") or ""))
        identity = (category, normalized_name)
        if identity not in material_by_identity:
            missing_materials.setdefault(
                identity,
                {
                    "company_id": company_id,
                    "category": category,
                    "canonical_name": str(row["normalized_name"]),
                    "normalized_name": normalized_name,
                    "preferred_unit": row["calculation_unit"],
                    "created_from_source_id": source_id,
                },
            )
    if missing_materials:
        inserted = client.table("company_material_items").upsert(
            list(missing_materials.values()),
            on_conflict="company_id,category,normalized_name",
        ).execute().data or []
        material_by_identity.update(
            {
                (str(item["category"]), str(item["normalized_name"])):
                item["company_material_id"]
                for item in inserted
            }
        )
        if any(identity not in material_by_identity for identity in missing_materials):
            refreshed_materials = (
                client.table("company_material_items")
                .select("company_material_id,category,normalized_name,status")
                .eq("company_id", company_id)
                .execute()
            ).data or []
            material_by_identity.update(
                {
                    (str(item["category"]), str(item["normalized_name"])):
                    item["company_material_id"]
                    for item in refreshed_materials
                }
            )
    reused_archived_ids = {
        str(material_by_identity[
            (
                canonical_price_source_category(
                    str((row.get("evidence") or {}).get("material_type") or "Other")
                ),
                _normalized_name(str(row.get("normalized_name") or "")),
            )
        ])
        for row in ready_rows
    } & archived_material_ids
    if reused_archived_ids:
        client.table("company_material_items").update({"status": "private"}).in_(
            "company_material_id", sorted(reused_archived_ids)
        ).execute()

    active_offers = (
        client.table("company_material_offers")
        .select(
            "offer_id,company_material_id,supplier_id,source_id,supplier_sku,"
            "source_price,source_unit,purchase_unit,calculation_unit,conversion_factor,"
            "normalized_price,currency,vat_included,status"
        )
        .eq("company_id", company_id)
        .eq("status", "active")
        .execute()
    ).data or []
    offer_sources = (
        client.table("company_price_sources")
        .select("source_id,supplier_id,processing_summary")
        .eq("company_id", company_id)
        .execute()
    ).data or []
    source_by_id = {str(item["source_id"]): item for item in offer_sources}
    current_lane = price_offer_lane_key(
        supplier_id=source.get("supplier_id"),
        source_summary=summary,
        source_id=source_id,
    )
    offers_by_identity: dict[tuple[str, str], list[dict]] = {}
    for offer in active_offers:
        offer_source = source_by_id.get(str(offer.get("source_id") or ""), {})
        lane = price_offer_lane_key(
            supplier_id=offer_source.get("supplier_id") or offer.get("supplier_id"),
            source_summary=offer_source.get("processing_summary"),
            source_id=offer.get("source_id"),
        )
        offers_by_identity.setdefault(
            (str(offer.get("company_material_id") or ""), lane), []
        ).append(offer)

    offers_to_supersede: set[str] = set()
    offers_to_insert: list[dict] = []
    activated = 0
    unchanged = 0
    for row in ready_rows:
        evidence = dict(row.get("evidence") or {})
        category = canonical_price_source_category(
            str(evidence.get("material_type") or "Other")
        )
        identity = (category, _normalized_name(str(row.get("normalized_name") or "")))
        material_id = material_by_identity[identity]
        row["company_material_id"] = material_id
        matching = offers_by_identity.get((str(material_id), current_lane), [])
        comparison_row = {
            "raw_price": row.get("raw_price"),
            "raw_currency": row.get("raw_currency"),
            "raw_unit": row.get("raw_unit"),
            "raw_vat_mode": vat_mode,
            "purchase_unit": row.get("purchase_unit"),
            "calculation_unit": row.get("calculation_unit"),
            "conversion_factor": row.get("conversion_factor"),
            "normalized_price": row.get("normalized_price"),
        }
        is_unchanged = any(
            price_offer_matches_row(
                offer,
                comparison_row,
                default_currency=normalized_currency,
            )
            for offer in matching
        )
        comparison_status = "unchanged" if is_unchanged else (
            "updated" if matching else "new"
        )
        evidence["comparison_status"] = comparison_status
        row["evidence"] = evidence
        row["result_status"] = "updated" if is_unchanged else comparison_status
        if is_unchanged:
            unchanged += 1
            continue
        offers_to_supersede.update(str(offer["offer_id"]) for offer in matching)
        offers_to_insert.append(
            {
                "company_id": company_id,
                "company_material_id": material_id,
                "supplier_id": source.get("supplier_id"),
                "source_id": source_id,
                "source_row_id": row["row_id"],
                "supplier_sku": row.get("raw_sku"),
                "source_price": row["raw_price"],
                "source_unit": row["raw_unit"],
                "purchase_unit": row["purchase_unit"],
                "calculation_unit": row["calculation_unit"],
                "conversion_factor": row["conversion_factor"],
                "normalized_price": row["normalized_price"],
                "normalized_unit": row["calculation_unit"],
                "currency": normalized_currency,
                "price_scope": company_offer_price_scope(row),
                "vat_included": vat_mode == "included",
                "valid_from": source.get("document_date"),
                "confidence": row.get("confidence") or 0,
            }
        )
        activated += 1

    if offers_to_supersede:
        client.table("company_material_offers").update({"status": "superseded"}).in_(
            "offer_id", sorted(offers_to_supersede)
        ).execute()
    if offers_to_insert:
        client.table("company_material_offers").insert(offers_to_insert).execute()
    if prepared_rows:
        client.table("company_price_source_rows").upsert(
            prepared_rows,
            on_conflict="row_id",
        ).execute()
    client.table("company_price_sources").update(
        {
            "currency": normalized_currency,
            "vat_mode": vat_mode,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    ).eq("company_id", company_id).eq("source_id", source_id).execute()
    _link_price_source_references(client, company_id=company_id, source_id=source_id)
    _refresh_price_source_summary(client, company_id, source_id)
    return {
        "activated": activated,
        "unchanged": unchanged,
        "unresolved": sum(row["result_status"] == "unresolved" for row in prepared_rows),
        "excluded": sum(row["result_status"] == "excluded" for row in prepared_rows),
    }


def save_price_source_row(access, source_id: str, row_id: str, values: dict) -> dict:
    """Validate a reviewed row, activate its offer, and retain its source evidence."""
    client = get_supabase_client()
    company_id = str(access.company_id)
    assert_company_owner(client, str(access.user_id), company_id)
    alias_context = load_price_source_alias_context(client)
    source = _owned_price_source(client, company_id, source_id)
    matches = (
        client.table("company_price_source_rows")
        .select("*")
        .eq("company_id", company_id)
        .eq("source_id", source_id)
        .eq("row_id", row_id)
        .limit(1)
        .execute()
    ).data or []
    if not matches:
        raise PriceSourceError("Price row not found")
    row = matches[0]

    catalog_edit = values.get("catalog_edit") is True
    # Catalog identity is stable. Attribute enrichment is a separate owner
    # action, never a side effect of renaming a supplier-derived position.
    # Review still supplies its original name while it activates an unresolved
    # row for the first time.
    normalized_name = str(
        (row.get("normalized_name") or row.get("raw_description"))
        if catalog_edit else values.get("normalized_name") or ""
    ).strip()
    material_type = canonical_price_source_category(str(values.get("material_type") or ""))
    raw_unit = str(values.get("raw_unit") or "").strip()
    raw_currency = str(values.get("raw_currency") or source.get("currency") or "ILS").strip().upper()
    purchase_unit = str(values.get("purchase_unit") or "").strip()
    calculation_unit = str(values.get("calculation_unit") or "").strip()
    vat_mode = str(values.get("vat_mode") or "unknown")
    try:
        raw_price = float(values.get("raw_price") or 0)
        conversion_factor = float(values.get("conversion_factor") or 0)
    except (TypeError, ValueError) as exc:
        raise PriceSourceError("Enter a valid price and conversion quantity") from exc
    if not normalized_name:
        raise PriceSourceError("Enter a material name")
    if material_type not in PRICE_SOURCE_CATEGORIES:
        raise PriceSourceError("Choose a material type")
    if raw_price <= 0:
        raise PriceSourceError("Enter a positive price")
    if len(raw_currency) != 3:
        raise PriceSourceError("Enter a three-letter currency code")
    if not raw_unit:
        raise PriceSourceError("Enter the source unit")
    if purchase_unit not in CANONICAL_UNIT_CODES or purchase_unit in {"unknown", "other"}:
        raise PriceSourceError("Choose the purchase unit")
    if calculation_unit not in CANONICAL_UNIT_CODES or calculation_unit in {"unknown", "other"}:
        raise PriceSourceError("Choose the calculation unit")
    if conversion_factor <= 0:
        raise PriceSourceError("Enter a positive conversion quantity")
    if vat_mode not in {"included", "excluded"}:
        raise PriceSourceError("Choose whether VAT is included")

    normalized_price = raw_price / conversion_factor
    reviewed_specifications: dict[str, Any] = {}
    if not catalog_edit:
        # A Review save is the first moment an unresolved supplier row becomes
        # a company position.  Its approved name and the literal source line
        # must therefore enter the same deterministic taxonomy pass as an
        # automatically accepted row.  Previously this path created a blank
        # material item, so even an owner-entered "750 mm Blum" became red.
        # The SKU is deliberately absent from this input: it remains supplier
        # evidence only and can never complete a cross-supplier identity.
        review_context = " ".join(
            value for value in (normalized_name, str(row.get("raw_description") or "").strip())
            if value
        )
        review_candidate = {
            "item_kind": "material",
            "raw_description": review_context,
            "identity_attributes": {},
        }
        if apply_material_taxonomy(
            review_candidate,
            alias_context=alias_context,
        ):
            reviewed_specifications = dict(review_candidate.get("identity_attributes") or {})
            family = str(review_candidate.get("material_family") or "").strip()
            if family:
                reviewed_specifications["material_family"] = family
    # Review owns the company-facing name. Taxonomy enriches its structured
    # identity but must not silently rename an existing price-list position or
    # split its supplier lane because a display label was normalised.
    canonical_material_name = normalized_name
    normalized_key = _normalized_name(normalized_name)
    def enriched_catalog_identity(
        existing_specifications: Mapping[str, Any] | None,
    ) -> tuple[dict[str, Any], str | None]:
        """Add facts literally supplied through the Catalog attribute input.

        This is deliberately local and deterministic.  It never rewrites the
        supplier row or its raw evidence, and unknown wording stays unknown.
        """
        retained = dict(existing_specifications or {})
        context = " ".join(
            value for value in (
                str(retained.get("material_family") or "").strip(),
                str(values.get("attribute_text") or "").strip(),
            ) if value
        )
        candidate = {
            "item_kind": "material",
            "raw_description": context,
            "identity_attributes": retained,
        }
        if not apply_material_taxonomy(
            candidate,
            alias_context=alias_context,
        ):
            return retained, None
        derived = dict(candidate.get("identity_attributes") or {})
        for key, value in derived.items():
            if value not in (None, "", 0, 0.0, []):
                retained[key] = value
        family = str(candidate.get("material_family") or "").strip()
        if family:
            retained["material_family"] = family
        # The displayed company name is an output of the canonical identity,
        # never an owner-typed alias. This lets a confirmed attribute become
        # visible immediately while keeping the raw supplier description intact.
        canonical_name = str(candidate.get("normalized_name") or "").strip() or None
        return retained, canonical_name

    linked_material_id = str(row.get("company_material_id") or "").strip()
    linked_material: dict[str, Any] | None = None
    if catalog_edit and linked_material_id:
        linked = (
            client.table("company_material_items")
            .select("*")
            .eq("company_id", company_id)
            .eq("company_material_id", linked_material_id)
            .limit(1)
            .execute()
        ).data or []
        linked_material = linked[0] if linked else None
    existing = (
        client.table("company_material_items")
        .select("company_material_id")
        .eq("company_id", company_id)
        .eq("category", material_type)
        .eq("normalized_name", normalized_key)
        .limit(1)
        .execute()
    ).data or []
    source_lane = price_offer_lane_key(
        supplier_id=source.get("supplier_id"),
        source_summary=source.get("processing_summary"),
        source_id=source_id,
    )
    active_material_offers = []
    if linked_material is not None:
        # A Catalog edit modifies the existing company position. Looking it up
        # again by the new name would silently split one position into two.
        material_id = linked_material_id
        specifications, canonical_name = enriched_catalog_identity(
            linked_material.get("specifications")
        )
        identity_update = {
            "category": material_type,
            "preferred_unit": calculation_unit,
            "specifications": specifications,
            # The edited name may add a decisive fact, so resolve its
            # canonical reference again. Raw supplier provenance remains
            # attached to the source row and offer.
            "reference_material_id": None,
            "pricing_identity_id": None,
        }
        if canonical_name:
            identity_update["canonical_name"] = canonical_name
            identity_update["normalized_name"] = _normalized_name(canonical_name)
        client.table("company_material_items").update(
            identity_update
        ).eq("company_id", company_id).eq("company_material_id", material_id).execute()
        existing = [{"company_material_id": material_id}]
    if existing:
        material_id = existing[0]["company_material_id"]
        if reviewed_specifications:
            # An earlier Review save may have created this exact name before
            # the taxonomy hand-off existed.  Repair it deterministically on
            # the next save instead of preserving a structurally empty item.
            client.table("company_material_items").update(
                {
                    "category": material_type,
                    "canonical_name": canonical_material_name,
                    "normalized_name": normalized_key,
                    "preferred_unit": calculation_unit,
                    "specifications": reviewed_specifications,
                    "reference_material_id": None,
                    "pricing_identity_id": None,
                }
            ).eq("company_id", company_id).eq("company_material_id", material_id).execute()
        active_material_offers = (
            client.table("company_material_offers")
            .select("offer_id,source_id,source_row_id")
            .eq("company_id", company_id)
            .eq("company_material_id", material_id)
            .eq("status", "active")
            .execute()
        ).data or []
        offer_source_ids = {
            str(offer.get("source_id") or "") for offer in active_material_offers
        }
        offer_sources = (
            client.table("company_price_sources")
            .select("source_id,supplier_id,status,processing_summary")
            .eq("company_id", company_id)
            .execute()
        ).data or []
        source_by_id = {
            str(candidate.get("source_id") or ""): candidate
            for candidate in offer_sources
            if str(candidate.get("source_id") or "") in offer_source_ids
        }
        matching_lane_offers = [
            offer
            for offer in active_material_offers
            if price_offer_lane_key(
                supplier_id=(source_by_id.get(str(offer.get("source_id") or "")) or {}).get(
                    "supplier_id"
                ),
                source_summary=(
                    source_by_id.get(str(offer.get("source_id") or "")) or {}
                ).get("processing_summary"),
                source_id=offer.get("source_id"),
            )
            == source_lane
        ]
        result_status = "updated" if matching_lane_offers else "new"
    else:
        material = client.table("company_material_items").insert(
            {
                "company_id": company_id,
                "category": material_type,
                "canonical_name": canonical_material_name,
                "normalized_name": normalized_key,
                "preferred_unit": calculation_unit,
                "created_from_source_id": source_id,
                "specifications": reviewed_specifications,
            }
        ).execute().data[0]
        material_id = material["company_material_id"]
        result_status = "new"

    for previous_offer in matching_lane_offers if existing else []:
        client.table("company_material_offers").update({"status": "superseded"}).eq(
            "offer_id", previous_offer["offer_id"]
        ).execute()
    evidence = dict(row.get("evidence") or {})
    evidence["material_type"] = material_type
    evidence["item_kind"] = "material"
    evidence["comparison_status"] = result_status
    resolved_codes = {
        "normalized_price_unresolved",
        "below_auto_activation_threshold",
        "material_type_unresolved",
        "internal_price_lane_pending",
        "package_conversion_unresolved",
        "vat_basis_unknown",
    }
    reason_codes = sorted(
        (set(row.get("reason_codes") or []) - resolved_codes) | {"reviewed_by_user"}
    )
    updated = client.table("company_price_source_rows").update(
        {
            "raw_price": raw_price,
            "raw_currency": raw_currency,
            "raw_unit": raw_unit,
            "raw_vat_included": vat_mode == "included",
            "normalized_name": normalized_name,
            "normalized_price": normalized_price,
            "purchase_unit": purchase_unit,
            "calculation_unit": calculation_unit,
            "conversion_factor": conversion_factor,
            "normalized_unit": calculation_unit,
            "conversion_basis": {"description": "Reviewed by company owner"},
            "company_material_id": material_id,
            "result_status": result_status,
            "reason_codes": reason_codes,
            "evidence": evidence,
        }
    ).eq("company_id", company_id).eq("source_id", source_id).eq("row_id", row_id).execute().data[0]
    client.table("company_material_offers").insert(
        {
            "company_id": company_id,
            "company_material_id": material_id,
            "supplier_id": source.get("supplier_id"),
            "source_id": source_id,
            "source_row_id": row_id,
            "supplier_sku": row.get("raw_sku"),
            "source_price": raw_price,
            "source_unit": raw_unit,
            "purchase_unit": purchase_unit,
            "calculation_unit": calculation_unit,
            "conversion_factor": conversion_factor,
            "normalized_price": normalized_price,
            "normalized_unit": calculation_unit,
            "currency": raw_currency,
            "price_scope": company_offer_price_scope({
                "material_type": material_type,
                "material_family": (reviewed_specifications or {}).get("material_family"),
            }),
            "vat_included": vat_mode == "included",
            "valid_from": source.get("document_date"),
            "confidence": row.get("confidence") or 0,
        }
    ).execute()
    if not source.get("currency"):
        client.table("company_price_sources").update({"currency": raw_currency}).eq(
            "company_id", company_id
        ).eq("source_id", source_id).execute()
    _link_price_source_references(client, company_id=company_id, source_id=source_id)
    _refresh_price_source_summary(client, company_id, source_id)
    return updated


def remove_price_source_row(access, source_id: str, row_id: str) -> None:
    """Remove one offer from active pricing while retaining its audit record."""
    client = get_supabase_client()
    company_id = str(access.company_id)
    assert_company_owner(client, str(access.user_id), company_id)
    _owned_price_source(client, company_id, source_id)
    matches = (
        client.table("company_price_source_rows")
        .select("reason_codes")
        .eq("company_id", company_id)
        .eq("source_id", source_id)
        .eq("row_id", row_id)
        .limit(1)
        .execute()
    ).data or []
    if not matches:
        raise PriceSourceError("Price row not found")
    client.table("company_material_offers").update({"status": "archived"}).eq(
        "company_id", company_id
    ).eq("source_row_id", row_id).neq("status", "archived").execute()
    reason_codes = sorted(set((matches[0].get("reason_codes") or []) + ["removed_by_user"]))
    client.table("company_price_source_rows").update(
        {"result_status": "excluded", "reason_codes": reason_codes}
    ).eq("company_id", company_id).eq("source_id", source_id).eq("row_id", row_id).execute()
    _refresh_price_source_summary(client, company_id, source_id)


def purge_price_source(access, source_id: str) -> dict[str, int | bool]:
    """Permanently remove one source and evidence that belongs only to it."""
    client = get_supabase_client()
    company_id = str(access.company_id)
    assert_company_owner(client, str(access.user_id), company_id)
    source = _owned_price_source(client, company_id, source_id)
    page_rows = (
        client.table("company_price_source_pages")
        .select("storage_path")
        .eq("company_id", company_id)
        .eq("source_id", source_id)
        .execute().data or []
    )
    result = client.rpc(
        "purge_company_price_source",
        {
            "p_company_id": company_id,
            "p_source_id": source_id,
        },
    ).execute().data
    if isinstance(result, list):
        result = result[0] if result else {}
    if not isinstance(result, dict):
        result = {}
    storage_deleted = True
    storage_paths = {
        str(source.get("storage_path") or ""),
        *(str(page.get("storage_path") or "") for page in page_rows),
    }
    prefix = f"storage://{PRICE_SOURCE_BUCKET}/{company_id}/"
    paths_to_remove = [
        path.removeprefix(f"storage://{PRICE_SOURCE_BUCKET}/")
        for path in storage_paths if path.startswith(prefix)
    ]
    if paths_to_remove:
        try:
            client.storage.from_(PRICE_SOURCE_BUCKET).remove(paths_to_remove)
        except Exception:
            storage_deleted = False
            logger.exception("price_source_storage_purge_failed source_id=%s", source_id)
    return {
        "deleted_material_offers": int(result.get("deleted_material_offers") or 0),
        "deleted_operation_offers": int(result.get("deleted_operation_offers") or 0),
        "deleted_service_offers": int(result.get("deleted_service_offers") or 0),
        "deleted_rows": int(result.get("deleted_rows") or 0),
        "deleted_materials": int(result.get("deleted_materials") or 0),
        "deleted_supplier_aliases": int(result.get("deleted_supplier_aliases") or 0),
        "storage_deleted": storage_deleted,
    }


def process_price_source(
    access,
    *,
    department: str,
    uploaded_file=None,
    source_url: str = "",
    trace=None,
    client=None,
    owner_authorized: bool = False,
    batch_source_ids: set[str] | None = None,
    cancel_event: Event | None = None,
) -> PriceSourceProcessResult:
    """Process and persist one source. Ambiguous rows stay non-active."""
    def raise_if_cancelled() -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise PriceSourceProcessingCancelled("Price extraction was cancelled.")

    process_started = time.perf_counter()
    raise_if_cancelled()
    department = _validate_department(department)
    if (uploaded_file is None) == (not source_url.strip()):
        raise PriceSourceError("Add one file or one supplier URL.")

    company_id = str(access.company_id)
    client = client or get_supabase_client()
    _emit_marker(
        trace,
        "server.price_source_process_started",
        source_kind="file" if uploaded_file is not None else "url",
    )
    if not owner_authorized:
        assert_company_owner(client, str(access.user_id), company_id)
    company_profile_rows = (
        client.table("companies")
        .select("company_name,legal_name,legal_name_hebrew,company_registration_number")
        .eq("company_id", company_id)
        .limit(1)
        .execute()
    ).data or []
    company_identity = company_identity_blacklist(
        company_profile_rows[0] if company_profile_rows else None
    )
    source_id = str(uuid4())

    if uploaded_file is not None:
        _emit_marker(trace, "server.price_source_input_read_started", source_kind="file")
        source_read_started = time.perf_counter()
        source_name = str(uploaded_file.name)
        suffix = _source_extension(source_name)
        source_bytes = uploaded_file.getvalue()
        if not source_bytes or len(source_bytes) > MAX_SOURCE_BYTES:
            raise PriceSourceError("The price source must be between 1 byte and 50 MB")
        source_kind = "file"
        resolved_url = None
        _emit_duration(
            trace,
            "server.price_source_read",
            source_read_started,
            source_bytes=len(source_bytes),
        )
        parse_started = time.perf_counter()
        structured_text = extract_spreadsheet_text(source_name, source_bytes)
        spreadsheet_text_chunks = extract_spreadsheet_text_chunks(source_name, source_bytes)
        template_sha256 = price_source_template_fingerprint(source_name, source_bytes)
        _emit_duration(
            trace,
            "server.price_source_spreadsheet_parse",
            parse_started,
            extracted_chars=len(structured_text),
        )
        mime_type = CONTENT_TYPES[suffix]
    else:
        _emit_marker(trace, "server.price_source_input_read_started", source_kind="url")
        fetch_started = time.perf_counter()
        resolved_url, source_bytes, structured_text = fetch_public_page(source_url)
        _emit_duration(
            trace,
            "server.price_source_url_fetch",
            fetch_started,
            source_bytes=len(source_bytes),
            extracted_chars=len(structured_text),
        )
        source_name = resolved_url
        source_kind = "url"
        suffix = ".html"
        mime_type = "text/html"
        template_sha256 = None
        spreadsheet_text_chunks = []

    source_digest = sha256(source_bytes).hexdigest()
    _emit_marker(trace, "server.price_source_duplicate_check_started")
    duplicate = (
        client.table("company_price_sources")
        .select("source_id,processing_summary")
        .eq("company_id", company_id)
        .eq("source_sha256", source_digest)
        .neq("status", "archived")
        .limit(1)
        .execute()
    ).data or []
    if duplicate:
        _emit_marker(trace, "server.price_source_duplicate_found")
        duplicate_summary = _unchanged_duplicate_summary(duplicate[0])
        duplicate_summary["processing_duration_seconds"] = time.perf_counter() - process_started
        return PriceSourceProcessResult(
            source_id=str(duplicate[0]["source_id"]),
            summary=duplicate_summary,
        )

    text_layer_started = time.perf_counter()
    raise_if_cancelled()
    _emit_marker(trace, "server.price_source_text_layer_started", suffix=suffix)
    try:
        text_layer = prepare_price_source_text_layer(
            file_name=source_name,
            file_bytes=source_bytes,
            structured_text=structured_text,
        )
    except Exception as exc:
        _emit_duration(
            trace,
            "server.price_source_text_layer_failed",
            text_layer_started,
            suffix=suffix,
            error_type=type(exc).__name__,
        )
        raise PriceSourceError(f"Price source OCR failed: {exc}") from exc
    _emit_duration(
        trace,
        "server.price_source_text_layer",
        text_layer_started,
        strategy=text_layer.strategy,
        extracted_chars=len(text_layer.text),
        ocr_pages=len((text_layer.ocr_package or {}).get("pages") or []),
    )
    raise_if_cancelled()
    if text_layer.ocr_package:
        ocr_package = text_layer.ocr_package
        try:
            insert_agent_usage_event(
                client,
                {
                    "company_id": company_id,
                    "run_id": source_id,
                    "file_name": source_name,
                    "object_id": None,
                    "object_name": None,
                    "agent_name": "ocr",
                    "operation": "company_price_source_ocr",
                    "model": str(ocr_package.get("model") or "unknown"),
                    "prompt_version": str(ocr_package.get("contract_version") or "ocr_v2"),
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "status": "succeeded",
                    "duration_seconds": float(ocr_package.get("processing_seconds") or 0),
                    "started_at": str(ocr_package.get("started_at") or datetime.now(timezone.utc).isoformat()),
                    "finished_at": str(ocr_package.get("finished_at") or datetime.now(timezone.utc).isoformat()),
                    "raw_usage": {
                        "provider_usage": dict(ocr_package.get("usage") or {}),
                        "ocr_result": ocr_package,
                        "text_layer_strategy": text_layer.strategy,
                    },
                },
            )
        except Exception:
            logger.exception("Price source OCR usage persistence failed")

    agent_started = time.perf_counter()
    _emit_marker(trace, "server.price_source_agent_started")
    # OCR Markdown is body-oriented. Typed header/footer blocks remain local
    # seller-priority evidence for deterministic issuer repair. The external
    # commercial extraction request deliberately retains its established body
    # text contract.
    issuer_identity = issuer_identity_from_source_text(
        text_layer.issuer_evidence_text or text_layer.text
    )
    def run_agent_for_text(extracted_text: str) -> dict[str, Any]:
        return run_price_source_agent(
            company_id=company_id,
            department=department,
            source_name=source_name,
            source_kind=source_kind,
        # The commercial agent receives an auditable text layer only.  This
        # keeps image/scanned-PDF interpretation in the dedicated OCR stage.
            source_bytes=None,
        # A conflict recheck is not a second broad extraction. It may use the
        # original visual source only to verify the already-identified table
        # cells whose OCR reading is contradictory.
            source_evidence_bytes=text_layer.arithmetic_evidence_bytes or source_bytes,
            source_evidence_name=(
            f"{Path(source_name).stem}-invoice-table.png"
            if text_layer.arithmetic_evidence_bytes is not None
            else source_name
            ),
        # The first bounded recheck sees the enlarged OCR table crop. Only if
        # it returns no rows at all may the agent inspect the original photo
        # once, for those same conflict rows.
            source_original_evidence_bytes=source_bytes,
        # Digital PDFs retain a native text layer and structured tables retain
        # cells directly. The conservative visual pass is reserved for photos
        # and image uploads, where OCR geometry is the best price evidence.
            require_source_table_verification=text_layer.strategy == "image_ocr",
            extracted_text=extracted_text,
            import_id=source_id,
            trace=trace,
            cancel_requested=(cancel_event.is_set if cancel_event is not None else None),
        )

    # A one-call spreadsheet response is fragile beyond a few dozen rows.
    # Keep source-wide evidence locally, but ask the agent to normalize only
    # bounded table groups and reconcile them deterministically here.
    agent_text_groups = (
        spreadsheet_text_chunks
        if len(spreadsheet_text_chunks) > 1
        else [text_layer.text]
    )
    agent_results: list[dict[str, Any]] = []
    for extracted_text in agent_text_groups:
        raise_if_cancelled()
        try:
            agent_results.append(run_agent_for_text(extracted_text))
        except RuntimeError as exc:
            if cancel_event is not None and cancel_event.is_set():
                raise PriceSourceProcessingCancelled("Price extraction was cancelled.") from exc
            raise
    raise_if_cancelled()
    result = merge_price_source_agent_results(agent_results)
    if uploaded_file is not None:
        enrich_price_source_rows_from_spreadsheet(
            result,
            file_name=source_name,
            data=source_bytes,
        )
    supplier_issuer_evidence_repaired = repair_supplier_from_issuer_evidence(
        result,
        issuer_identity=issuer_identity,
        company_identity=company_identity,
    )
    supplier_company_identity_rejected = remove_company_identity_from_supplier_result(
        result, company_identity=company_identity,
    )
    header_document_number = invoice_number_from_source_text(text_layer.text)
    # A number explicitly attached to an invoice/receipt label is stronger
    # evidence than an arbitrary customer, order, or account number selected
    # by the model. Preserve the printed identifier even when it contains
    # letters or punctuation.
    if header_document_number:
        result["document_number"] = header_document_number
    # The Global Pricing Key registry makes the family-first extraction
    # contract explicit for every source type before formats and resolution.
    alias_context = load_price_source_alias_context(client)
    normalize_price_source_rows(
        result,
        pricing_policies=_active_pricing_policies_by_family(client),
        alias_context=alias_context,
    )
    apply_price_source_purchasable_dimensions(
        result,
        formats_by_family_code=active_material_family_supply_formats(client),
    )
    # VAT is decided after the canonical supplier has been resolved below.
    # That preserves the priority: explicit current evidence, seller legal
    # identifier, known supplier history, then the product-wide default.
    vat_basis = "unknown"
    # Keep the original table count before early exclusion. Source evidence is
    # intentionally not persisted for consumables and non-candidates, but the
    # terminal result must still account for every row the extraction read.
    extracted_row_count = len(result.get("rows") or [])
    discarded_non_candidates = discard_price_source_non_candidates(result)
    discarded_consumables = discard_price_source_consumables(result)
    operation_code_by_row_number = prepare_price_source_operation_rows(
        result, alias_context=alias_context,
    )
    operation_catalog_rows = (
        client.table("reference_operations")
        .select("operation_id,operation_code")
        .in_("operation_code", sorted(set(operation_code_by_row_number.values())))
        .execute().data
        or []
    ) if operation_code_by_row_number else []
    operation_ids_by_code = {
        str(row["operation_code"]): str(row["operation_id"])
        for row in operation_catalog_rows
    }
    operation_code_by_row_number = reconcile_price_source_operation_catalog(
        result,
        operation_code_by_row_number,
        tuple(operation_ids_by_code),
    )
    guard_price_source_department(result, department)
    material_types = price_source_material_types(result)
    category = material_types[0] if len(material_types) == 1 else "Mixed"
    semantic_sha256 = price_source_semantic_fingerprint(result)
    source_family_sha256, source_family_code = price_source_family_identity(
        result,
        source_name=source_name,
        source_kind=source_kind,
        template_sha256=template_sha256,
    )
    _emit_duration(
        trace,
        "server.price_source_agent",
        agent_started,
        extracted_rows=len(result.get("rows") or []),
    )
    usage_events = result.pop("_agent_usage", None)
    extraction_diagnostics = price_source_extraction_diagnostics(
        result,
        text_layer_strategy=text_layer.strategy,
        text_layer_characters=len(text_layer.text),
        ocr_pages=len((text_layer.ocr_package or {}).get("pages") or []),
    )
    if isinstance(usage_events, dict):
        usage_events = [usage_events]
    usage_records = [
        event for event in (usage_events or []) if isinstance(event, dict)
    ]
    raise_if_cancelled()
    if isinstance(usage_events, list):
        usage_started = time.perf_counter()
        for usage_event in usage_records:
            raw_usage = dict(usage_event.get("raw_usage") or {})
            raw_usage["price_source_extraction"] = extraction_diagnostics
            usage_event["raw_usage"] = raw_usage
            try:
                insert_agent_usage_event(client, usage_event)
            except Exception:
                logger.exception("Price source agent usage persistence failed")
        _emit_duration(trace, "server.price_source_usage_persist", usage_started)
    primary_usage = next(
        (
            event
            for event in usage_records
            if event.get("agent_name") == "price_source"
        ),
        None,
    )
    total_agent_duration = sum(
        float(event.get("duration_seconds") or 0)
        for event in usage_records
        if isinstance(event.get("duration_seconds"), (int, float))
    )
    token_cost_values: list[float] = []
    for event in usage_records:
        try:
            token_cost_values.append(float(event.get("total_cost_usd")))
        except (TypeError, ValueError):
            continue
    total_token_cost = sum(token_cost_values) if token_cost_values else None
    total_input_tokens = sum(
        int(event.get("input_tokens") or 0)
        for event in usage_records
        if isinstance(event.get("input_tokens"), (int, float))
    )
    total_output_tokens = sum(
        int(event.get("output_tokens") or 0)
        for event in usage_records
        if isinstance(event.get("output_tokens"), (int, float))
    )
    if not result.get("rows") and not normalize_invoice_number(result.get("document_number")):
        _emit_marker(trace, "server.price_source_agent_zero_rows", **extraction_diagnostics)
        raise PriceSourceError(
            "No priced rows were extracted from this source. "
            "The OCR and agent diagnostics were saved for analysis."
        )
    previous_revision, source_revision = _find_previous_source_revision(
        client,
        company_id,
        family_sha256=source_family_sha256,
        semantic_sha256=semantic_sha256,
    )

    benchmark_started = time.perf_counter()
    legacy_materials = (
        client.table("materials")
        .select("material_name,price,price_unit")
        .eq("company_id", company_id)
        .execute()
    ).data or []
    apply_legacy_price_benchmark(result, legacy_materials)
    _emit_duration(
        trace,
        "server.price_source_legacy_benchmark",
        benchmark_started,
        benchmark_rows=len(legacy_materials),
    )
    raise_if_cancelled()
    object_path = f"{company_id}/{source_id}{suffix}"
    storage_started = time.perf_counter()
    _emit_marker(trace, "server.price_source_storage_started")
    client.storage.from_(PRICE_SOURCE_BUCKET).upload(
        object_path,
        source_bytes,
        file_options={"content-type": mime_type, "upsert": "false"},
    )
    _emit_duration(
        trace,
        "server.price_source_storage_upload",
        storage_started,
        source_bytes=len(source_bytes),
    )
    if cancel_event is not None and cancel_event.is_set():
        try:
            client.storage.from_(PRICE_SOURCE_BUCKET).remove([object_path])
        except Exception:
            logger.exception("Cancelled Price Source storage cleanup failed")
        raise PriceSourceProcessingCancelled("Price extraction was cancelled.")

    superseded_offer_ids: list[str] = []
    source_is_new = True
    source_page_id: str | None = None
    inserted_rows: list[dict[str, Any]] = []
    try:
        raise_if_cancelled()
        database_started = time.perf_counter()
        _emit_marker(trace, "server.price_source_database_started")
        source_record_started = time.perf_counter()
        supplier_name = price_source_supplier_name(result)
        supplier_hp = str(result.get("supplier_hp") or "").strip()
        supplier_id = None
        # A valid HeadPay is enough to join an established supplier lane even
        # when the image OCR recovered the legal number but not a readable
        # issuer name. It must never create a new lane by itself, because a
        # name is still required for a new supplier record.
        if supplier_name or supplier_hp:
            existing_suppliers = (
                client.table("company_suppliers")
                .select("supplier_id,supplier_name,normalized_name,supplier_hp,categories,created_at")
                .eq("company_id", company_id)
                .execute()
            ).data or []
            supplier_aliases = _supplier_aliases_by_id(client, company_id)
            matched_supplier = match_existing_supplier(
                supplier_name,
                existing_suppliers,
                supplier_hp=supplier_hp,
                issuer_evidence_name=str(issuer_identity.get("supplier_name") or ""),
                aliases_by_supplier_id=supplier_aliases,
            )
            if matched_supplier:
                # Preserve an owner-renamed supplier lane. Source OCR proves
                # the lane through HeadPay but never overwrites its canonical
                # display name, such as the user's private `12334` alias.
                canonical_supplier_name = clean_supplier_name(
                    matched_supplier.get("supplier_name") or supplier_name
                )
                supplier_payload = {
                    "company_id": company_id,
                    "supplier_name": canonical_supplier_name,
                    "normalized_name": supplier_merge_key(canonical_supplier_name),
                    "supplier_hp": supplier_hp or matched_supplier.get("supplier_hp") or None,
                    "categories": sorted(set((matched_supplier.get("categories") or []) + material_types)),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                # Keep the first accepted supplier as the canonical row even
                # when its old normalized key still contained OCR legal noise.
                supplier_row = (
                    client.table("company_suppliers")
                    .update(supplier_payload)
                    .eq("supplier_id", matched_supplier["supplier_id"])
                    .execute()
                ).data[0]
            elif supplier_name:
                canonical_supplier_name = clean_supplier_name(supplier_name)
                supplier_payload = {
                    "company_id": company_id,
                    "supplier_name": canonical_supplier_name,
                    "normalized_name": supplier_merge_key(canonical_supplier_name),
                    "supplier_hp": supplier_hp or None,
                    "categories": material_types,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                supplier_row = (
                    client.table("company_suppliers")
                    .upsert(supplier_payload, on_conflict="company_id,normalized_name")
                    .execute()
                ).data[0]
            else:
                supplier_row = None
            if supplier_row:
                supplier_id = supplier_row["supplier_id"]
        current_vat_mode = str(result.get("vat_mode") or "unknown")
        if current_vat_mode in {"included", "excluded"}:
            apply_vat_basis_to_unknown_rows(
                result,
                vat_mode=current_vat_mode,
                reason_code="vat_inferred_from_document",
            )
            vat_basis = "explicit"
        else:
            legal_vat_basis = supplier_legal_identifier_vat_basis(
                text_layer.text,
                supplier_hp=supplier_hp,
            )
            legal_vat_inference = apply_known_supplier_vat_basis(
                result,
                vat_mode=legal_vat_basis,
            )
            if legal_vat_inference != "unknown":
                vat_basis = "inferred_supplier_legal_identifier"
        if vat_basis == "unknown" and supplier_id:
            # A partial supplier document can omit all VAT evidence. Once this
            # is the canonical supplier, reuse its one established billing
            # basis before falling through to the system default.
            supplier_vat_basis = known_supplier_vat_basis(
                client,
                company_id=company_id,
                supplier_id=str(supplier_id),
            )
            supplier_vat_inference = apply_known_supplier_vat_basis(
                result,
                vat_mode=supplier_vat_basis,
            )
            if supplier_vat_inference != "unknown":
                vat_basis = supplier_vat_inference
        if vat_basis == "unknown":
            vat_basis = apply_supplier_vat_default(result)
        vat_rate, vat_rate_origin = price_source_vat_rate(
            document_date=result.get("document_date"),
            document_subtotal=result.get("document_subtotal"),
            document_vat_amount=result.get("document_vat_amount"),
            document_total=result.get("document_total"),
        )
        discarded_low_value = discard_price_source_low_value_rows(
            result,
            vat_rate=vat_rate,
        )
        supplier_identity_rows_resolved = (
            resolve_rows_after_supplier_identity(result) if supplier_id else 0
        )
        existing_invoice_source = find_invoice_source(
            client,
            company_id=company_id,
            supplier_id=str(supplier_id) if supplier_id else None,
            document_number=result.get("document_number"),
        )
        source_is_new = existing_invoice_source is None
        if not result.get("rows") and source_is_new:
            raise PriceSourceError(
                "This invoice page has no priced rows and does not match an existing invoice."
            )
        if existing_invoice_source:
            source_id = str(existing_invoice_source["source_id"])
        source_page_id = str(uuid4())
        existing_row_numbers = (
            client.table("company_price_source_rows")
            .select("source_row_number")
            .eq("company_id", company_id)
            .eq("source_id", source_id)
            .execute().data or []
        ) if not source_is_new else []
        source_row_offset = max(
            (int(row.get("source_row_number") or 0) for row in existing_row_numbers),
            default=0,
        )
        ready_count = sum(row["status"] == "ready" for row in result["rows"])
        unresolved_count = sum(row["status"] == "unresolved" for row in result["rows"])
        persisted_excluded_count = sum(
            row["status"] == "excluded" for row in result["rows"]
        )
        excluded_count = (
            persisted_excluded_count
            + discarded_non_candidates
            + discarded_consumables
            + discarded_low_value
        )
        new_count = 0
        updated_count = 0
        unchanged_count = 0
        merged_count = 0
        status = "ready" if not unresolved_count else "partial"
        source_summary = {
            "ready": ready_count,
            "new": 0,
            "updated": 0,
            "unchanged": 0,
            "merged": 0,
            "unresolved": unresolved_count,
            "excluded": excluded_count,
            "discarded_non_candidates": discarded_non_candidates,
            "discarded_consumables": discarded_consumables,
            "discarded_low_value": discarded_low_value,
            "operation_services": len(operation_code_by_row_number),
            "total": extracted_row_count,
            "document_number": result["document_number"],
            "page_count": 1,
            "pages": [{"source_page_id": source_page_id, "source_name": source_name}],
            "supplier_hp": supplier_hp or None,
            "supplier_issuer_evidence_repaired": supplier_issuer_evidence_repaired,
            "supplier_company_identity_rejected": supplier_company_identity_rejected,
            "supplier_identity_rows_resolved": supplier_identity_rows_resolved,
            "source_origin": result["source_origin"],
            "price_context": result["price_context"],
            "document_subtotal": result["document_subtotal"],
            "document_vat_amount": result["document_vat_amount"],
            "document_total": result["document_total"],
            "vat_basis": vat_basis,
            "vat_rate": vat_rate,
            "vat_rate_origin": vat_rate_origin,
            "material_types": material_types,
            "semantic_sha256": semantic_sha256,
            "template_sha256": template_sha256,
            "source_family_sha256": source_family_sha256,
            "source_family_code": source_family_code,
            "source_revision": source_revision,
            "previous_source_id": (
                str(previous_revision.get("source_id")) if previous_revision else None
            ),
            "agent_duration_seconds": total_agent_duration or None,
            "token_cost": total_token_cost or None,
            "input_tokens": total_input_tokens or None,
            "output_tokens": total_output_tokens or None,
            "model": primary_usage.get("model") if primary_usage else None,
            "prompt_version": primary_usage.get("prompt_version") if primary_usage else None,
            "text_layer": {
                "strategy": text_layer.strategy,
                "characters": len(text_layer.text),
                "ocr_pages": len((text_layer.ocr_package or {}).get("pages") or []),
                "ocr_seconds": float((text_layer.ocr_package or {}).get("processing_seconds") or 0),
                "ocr_model": (text_layer.ocr_package or {}).get("model"),
            },
        }
        source_record = {
                "source_id": source_id,
                "company_id": company_id,
                "supplier_id": supplier_id,
                "source_supplier_name": supplier_name or None,
                "category": category,
                "source_kind": source_kind,
                "source_name": source_name,
                "source_url": resolved_url,
                "storage_path": f"storage://{PRICE_SOURCE_BUCKET}/{object_path}",
                "mime_type": mime_type,
                "source_sha256": source_digest,
                "document_type": result["document_type"],
                "document_date": _date_or_none(result["document_date"]),
                "currency": result["currency"] or None,
                "vat_mode": result["vat_mode"],
                "status": status,
                "processing_summary": source_summary,
                "created_by": str(access.user_id),
                "processed_at": datetime.now(timezone.utc).isoformat(),
            }
        if source_is_new:
            client.table("company_price_sources").insert(source_record).execute()
        else:
            previous_summary = dict(existing_invoice_source.get("processing_summary") or {})
            pages = list(previous_summary.get("pages") or [])
            pages.append({"source_page_id": source_page_id, "source_name": source_name})
            source_summary["pages"] = pages
            source_summary["page_count"] = len(pages)
            client.table("company_price_sources").update(
                {
                    "processing_summary": source_summary,
                    "processed_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            ).eq("company_id", company_id).eq("source_id", source_id).execute()
        client.table("company_price_source_pages").insert(
            {
                "source_page_id": source_page_id,
                "company_id": company_id,
                "source_id": source_id,
                "source_name": source_name,
                "source_kind": source_kind,
                "source_url": resolved_url,
                "storage_path": f"storage://{PRICE_SOURCE_BUCKET}/{object_path}",
                "mime_type": mime_type,
                "source_sha256": source_digest,
                "created_by": str(access.user_id),
            }
        ).execute()
        _emit_duration(trace, "server.price_source_database_source_record", source_record_started)
        if supplier_id and supplier_name:
            client.table("company_supplier_aliases").upsert(
                {
                    "company_id": company_id,
                    "supplier_id": supplier_id,
                    "alias_name": supplier_name,
                    "normalized_name": _normalized_name(supplier_name),
                    "alias_kind": "source_observed",
                    "source_id": source_id,
                },
                on_conflict="company_id,normalized_name",
            ).execute()

        offer_index_started = time.perf_counter()
        active_offers = (
            client.table("company_material_offers")
            .select(
                "offer_id,company_material_id,supplier_id,source_id,supplier_sku,source_price,source_unit,"
                "purchase_unit,calculation_unit,conversion_factor,normalized_price,"
                "currency,vat_included,status"
            )
            .eq("company_id", company_id)
            .eq("status", "active")
            .execute()
        ).data or []
        offer_sources = (
            client.table("company_price_sources")
            .select("source_id,supplier_id,status,processing_summary")
            .eq("company_id", company_id)
            .execute()
        ).data or []
        source_by_id = {
            str(candidate.get("source_id") or ""): candidate
            for candidate in offer_sources
        }
        active_operation_offers = (
            client.table("company_supplier_operation_offers")
            .select(
                "operation_offer_id,operation_id,supplier_id,source_id,source_price,"
                "pricing_basis,source_unit_label,currency,vat_included,status"
            )
            .eq("company_id", company_id)
            .eq("status", "active")
            .execute()
            .data
            or []
        )
        current_lane = price_offer_lane_key(
            supplier_id=supplier_id,
            source_summary=source_summary,
            source_id=source_id,
        )
        offers_by_identity: dict[tuple[str, str], list[dict]] = {}
        offers_by_sku: dict[tuple[str, str], list[dict]] = {}
        material_ids_to_restore: set[str] = set()
        for offer in active_offers:
            offer_source = source_by_id.get(str(offer.get("source_id") or ""), {})
            offer_lane = price_offer_lane_key(
                supplier_id=offer_source.get("supplier_id") or offer.get("supplier_id"),
                source_summary=offer_source.get("processing_summary"),
                source_id=offer.get("source_id"),
            )
            identity = (
                str(offer.get("company_material_id") or ""),
                offer_lane,
            )
            offers_by_identity.setdefault(identity, []).append(offer)
            sku = _normalized_name(str(offer.get("supplier_sku") or ""))
            if sku:
                offers_by_sku.setdefault((offer_lane, sku), []).append(
                    offer
                )
        operation_offers_by_identity: dict[tuple[str, str], list[dict]] = {}
        for offer in active_operation_offers:
            offer_source = source_by_id.get(str(offer.get("source_id") or ""), {})
            # A deleted source must not silently suppress a new visible job.
            # Older archive RPCs left operation offers active, so ignore those
            # stale records even before the repaired archive function runs.
            if offer_source.get("status") == "archived":
                continue
            offer_lane = price_offer_lane_key(
                supplier_id=offer_source.get("supplier_id") or offer.get("supplier_id"),
                source_summary=offer_source.get("processing_summary"),
                source_id=offer.get("source_id"),
            )
            identity = (str(offer.get("operation_id") or ""), offer_lane)
            operation_offers_by_identity.setdefault(identity, []).append(offer)

        _emit_duration(
            trace,
            "server.price_source_database_offer_index",
            offer_index_started,
            active_offers=len(active_offers),
            active_operation_offers=len(active_operation_offers),
            source_count=len(offer_sources),
        )

        material_index_started = time.perf_counter()
        current_lane_material_ids = sorted(
            {
                str(offer.get("company_material_id") or "")
                for identity, candidates in offers_by_identity.items()
                if identity[1] == current_lane
                for offer in candidates
                if str(offer.get("company_material_id") or "")
            }
        )
        current_lane_materials = (
            client.table("company_material_items")
            .select(
                "company_material_id,status,category,canonical_name,normalized_name,specifications"
            )
            .eq("company_id", company_id)
            .in_("company_material_id", current_lane_material_ids)
            .execute()
            .data
            or []
        ) if current_lane_material_ids else []
        material_by_id = {
            str(material.get("company_material_id")): material
            for material in current_lane_materials
            if material.get("company_material_id")
        }
        # A brand-only row is normally Review.  The one safe exception is a
        # prior offer from this same canonical supplier that proves the SKU,
        # price, unit, VAT and structure already map to one material family.
        for row in result["rows"]:
            if (
                row.get("item_kind") != "material"
                or row.get("status") != "unresolved"
                or "unknown_material_family" not in (row.get("reason_codes") or [])
            ):
                continue
            sku = _normalized_name(str(row.get("raw_sku") or ""))
            if not sku:
                continue
            candidates: dict[str, tuple[dict, str]] = {}
            for offer in offers_by_sku.get((current_lane, sku), []):
                material = material_by_id.get(str(offer.get("company_material_id") or ""))
                if not material or canonical_price_source_category(
                    str(material.get("category") or "")
                ) != canonical_price_source_category(str(row.get("material_type") or "")):
                    continue
                family = material_offer_proves_unknown_family(
                    offer, material, row,
                    default_currency=str(result.get("currency") or ""),
                )
                if family:
                    candidates[str(material["company_material_id"])] = (material, family)
            if len(candidates) == 1:
                _, family = next(iter(candidates.values()))
                row["material_family"] = family
                row["status"] = "ready"
                row["reason_codes"] = sorted(
                    (set(row.get("reason_codes") or set()) - {"unknown_material_family"})
                    | {"family_inherited_from_supplier_offer"}
                )

        ready_material_keys = {
            material_catalog_key(row)
            for row in result["rows"]
            if row["status"] == "ready" and row["item_kind"] == "material"
        }
        existing_material_rows = (
            client.table("company_material_items")
            .select("company_material_id,status,category,canonical_name,normalized_name,specifications")
            .eq("company_id", company_id)
            .execute()
            .data
            or []
        ) if ready_material_keys else []
        material_by_id.update({
            str(material.get("company_material_id")): material
            for material in existing_material_rows
            if material.get("company_material_id")
        })
        materials_by_key: dict[tuple[object, ...], dict] = {}
        for material in existing_material_rows:
            key = material_catalog_key_from_material(material)
            if key in ready_material_keys and key not in materials_by_key:
                materials_by_key[key] = material

        inferred_material_by_row_number: dict[int, dict] = {}
        for row in result["rows"]:
            if row["status"] != "ready" or row["item_kind"] != "material":
                continue
            candidates = []
            for identity, offers in offers_by_identity.items():
                if identity[1] != current_lane:
                    continue
                material = material_by_id.get(identity[0])
                if not material or canonical_price_source_category(
                    str(material.get("category") or "")
                ) != canonical_price_source_category(str(row["material_type"])):
                    continue
                if any(
                    material_offer_matches_extracted_row(
                        offer,
                        material,
                        row,
                        default_currency=str(result.get("currency") or ""),
                    ) or material_offer_matches_same_supplier_description(
                        offer,
                        material,
                        row,
                        default_currency=str(result.get("currency") or ""),
                    ) or material_offer_matches_same_supplier_material(
                        offer,
                        material,
                        row,
                        default_currency=str(result.get("currency") or ""),
                    )
                    for offer in offers
                ):
                    candidates.append(material)
            unique_candidates = {
                str(material["company_material_id"]): material for material in candidates
            }
            if len(unique_candidates) == 1:
                inferred_material_by_row_number[int(row["source_row_number"])] = next(
                    iter(unique_candidates.values())
                )

        new_material_payloads: list[dict] = []
        pending_material_rows: list[tuple[dict, tuple[object, ...]]] = []
        pending_material_key_by_row_number: dict[int, tuple[object, ...]] = {}
        for row in result["rows"]:
            if row["status"] != "ready" or row["item_kind"] != "material":
                continue
            if int(row["source_row_number"]) in inferred_material_by_row_number:
                continue
            key = material_catalog_key(row)
            if key in materials_by_key:
                continue
            pending_match = next(
                (
                    pending_key
                    for pending_row, pending_key in pending_material_rows
                    if price_rows_match_same_supplier_material(pending_row, row)
                ),
                None,
            )
            if pending_match is not None:
                pending_material_key_by_row_number[int(row["source_row_number"])] = pending_match
                continue
            identity_attributes = {
                attribute: value
                for attribute, value in (row.get("identity_attributes") or {}).items()
                if value not in (None, "", 0, 0.0, [])
            }
            identity_attributes["material_family"] = str(row.get("material_family") or "")
            identity_attributes["source_description_key"] = material_source_description_key(row)
            if _is_hardware_material(row) and str(row.get("raw_sku") or "").strip():
                identity_attributes["source_sku"] = str(row["raw_sku"]).strip()
            new_material_payloads.append(
                {
                    "company_id": company_id,
                    "category": key[0],
                    "canonical_name": row["normalized_name"],
                    "normalized_name": material_persisted_normalized_name(row),
                    "preferred_unit": row["calculation_unit"],
                    "specifications": identity_attributes,
                    "created_from_source_id": source_id,
                }
            )
            # Reserve the key now so duplicate rows from one source still share
            # one private material, as they did in the sequential path.
            materials_by_key[key] = {}
            pending_material_rows.append((row, key))
            pending_material_key_by_row_number[int(row["source_row_number"])] = key
        if new_material_payloads:
            created_materials = (
                client.table("company_material_items")
                .insert(new_material_payloads)
                .execute()
                .data
                or []
            )
            for material in created_materials:
                key = material_catalog_key_from_material(material)
                materials_by_key[key] = material
        _emit_duration(
            trace,
            "server.price_source_database_material_index",
            material_index_started,
            existing_materials=len(existing_material_rows),
            created_materials=len(new_material_payloads),
        )

        rows_apply_started = time.perf_counter()
        source_row_payloads: list[dict[str, Any]] = []
        offer_intents: list[dict[str, Any]] = []
        operation_offer_intents: list[dict[str, Any]] = []
        prior_offer_ids_to_supersede: set[str] = set()
        for row in result["rows"]:
            persisted_row_number = source_row_offset + int(row["source_row_number"])
            row_category = canonical_price_source_category(str(row["material_type"]))
            material_id = None
            result_status = row["status"]
            operation_code = operation_code_by_row_number.get(int(row["source_row_number"]))
            operation_id = operation_ids_by_code.get(operation_code or "")
            if result_status == "ready" and row["item_kind"] == "material":
                sku = _normalized_name(str(row.get("raw_sku") or ""))
                sku_offers = offers_by_sku.get((current_lane, sku), []) if sku else []
                sku_materials = [
                    material_by_id.get(str(offer.get("company_material_id") or ""))
                    for offer in sku_offers
                    if material_by_id.get(str(offer.get("company_material_id") or ""))
                    and material_offer_matches_extracted_row(
                        offer,
                        material_by_id[str(offer.get("company_material_id") or "")],
                        row,
                        default_currency=str(result.get("currency") or ""),
                    )
                ]
                pending_or_catalog_key = pending_material_key_by_row_number.get(
                    int(row["source_row_number"]), material_catalog_key(row)
                )
                existing = (
                    [sku_materials[0]]
                    if len({str(item.get("company_material_id")): item for item in sku_materials}) == 1
                    else [
                        inferred_material_by_row_number[int(row["source_row_number"])]
                    ]
                    if int(row["source_row_number"]) in inferred_material_by_row_number
                    else [
                        materials_by_key[pending_or_catalog_key]
                    ] if pending_or_catalog_key in materials_by_key else []
                )
                if existing:
                    material_id = existing[0]["company_material_id"]
                    if existing[0].get("status") == "archived":
                        material_ids_to_restore.add(str(material_id))
                    identity = (str(material_id), current_lane)
                    matching_offers = offers_by_identity.get(identity, [])
                    matches_existing_offer = matching_offers and any(
                        price_offer_matches_row(
                            offer,
                            row,
                            default_currency=str(result.get("currency") or ""),
                        )
                        for offer in matching_offers
                    )
                    if matches_existing_offer:
                        result_status = "unchanged"
                        if any(
                            str(offer.get("source_id") or "") == str(source_id)
                            for offer in matching_offers
                        ) or any(
                            str(offer.get("source_id") or "") in (batch_source_ids or set())
                            for offer in matching_offers
                        ):
                            merged_count += 1
                        else:
                            unchanged_count += 1
                    else:
                        result_status = "updated" if matching_offers else "new"
                        if matching_offers:
                            updated_count += 1
                        else:
                            new_count += 1
                else:
                    raise RuntimeError("Prepared company material was not available")
            elif result_status == "ready" and operation_id:
                pricing_basis = supplier_service_pricing_basis(
                    row.get("raw_unit"), operation_code=operation_code
                )
                identity = (str(operation_id), current_lane)
                matching_operation_offers = operation_offers_by_identity.get(identity, [])
                matches_existing_operation_offer = any(
                    supplier_operation_offer_matches_row(
                        offer,
                        row,
                        pricing_basis=pricing_basis,
                        default_currency=str(result.get("currency") or ""),
                    )
                    for offer in matching_operation_offers
                )
                if matches_existing_operation_offer:
                    result_status = "unchanged"
                    if any(
                        str(offer.get("source_id") or "") == str(source_id)
                        for offer in matching_operation_offers
                    ) or any(
                        str(offer.get("source_id") or "") in (batch_source_ids or set())
                        for offer in matching_operation_offers
                    ):
                        merged_count += 1
                    else:
                        unchanged_count += 1
                else:
                    result_status = "new"
                    new_count += 1

            result_status, persistence_reason_codes = persisted_price_source_result_status(
                str(result_status),
                company_material_id=str(material_id or "") or None,
                reference_operation_id=str(operation_id or "") or None,
            )
            if persistence_reason_codes:
                row["reason_codes"] = sorted(
                    set(row.get("reason_codes") or []) | set(persistence_reason_codes)
                )

            source_row_payloads.append(
                {
                    "source_id": source_id,
                    "source_page_id": source_page_id,
                    "company_id": company_id,
                    "source_row_number": persisted_row_number,
                    "raw_description": row["raw_description"],
                    "raw_sku": row["raw_sku"] or None,
                    "raw_price": row["raw_price"],
                    "raw_currency": row["raw_currency"] or None,
                    "raw_unit": row["raw_unit"] or None,
                    "raw_package_quantity": row["raw_package_quantity"] or None,
                    "raw_quantity": row["raw_quantity"] or None,
                    "raw_line_total": row["raw_line_total"] or None,
                    "raw_vat_included": True if row["raw_vat_mode"] == "included" else False if row["raw_vat_mode"] == "excluded" else None,
                    "normalized_name": row["normalized_name"] or None,
                    "normalized_price": row["normalized_price"] or None,
                    "purchase_unit": row["purchase_unit"] or None,
                    "calculation_unit": row["calculation_unit"] or None,
                    "conversion_factor": row["conversion_factor"] or None,
                    "normalized_unit": row["calculation_unit"] or None,
                    "conversion_basis": {"description": row["conversion_basis"]},
                    "company_material_id": material_id,
                    "row_kind": "operation_service" if operation_id else "material" if row["item_kind"] == "material" else "non_catalog",
                    "reference_operation_id": operation_id,
                    "result_status": "updated" if result_status == "unchanged" else result_status,
                    "confidence": row["confidence"],
                    "reason_codes": row["reason_codes"],
                    "evidence": {
                        "reference": row["evidence_reference"],
                        "material_type": row_category,
                        "item_kind": row["item_kind"],
                        "material_family": row["material_family"],
                        "identity_attributes": row["identity_attributes"],
                        "discount_percent": row["raw_discount_percent"],
                        "discount_amount": row["raw_discount_amount"],
                        "comparison_status": result_status,
                    },
                }
            )

            if material_id and result_status in {"new", "updated"}:
                identity = (str(material_id), current_lane)
                for previous_offer in offers_by_identity.get(identity, []):
                    pending_intent_index = previous_offer.get("_pending_intent_index")
                    if pending_intent_index is not None:
                        offer_intents[pending_intent_index]["status"] = "superseded"
                    else:
                        prior_offer_ids_to_supersede.add(str(previous_offer["offer_id"]))
                offer_intent = {
                    "source_row_number": persisted_row_number,
                    "status": "active",
                    "payload": {
                        "company_id": company_id,
                        "company_material_id": material_id,
                        "supplier_id": supplier_id,
                        "source_id": source_id,
                        "supplier_sku": row["raw_sku"] or None,
                        "source_price": row["raw_price"],
                        "source_unit": row["raw_unit"],
                        "purchase_unit": row["purchase_unit"],
                        "calculation_unit": row["calculation_unit"],
                        "conversion_factor": row["conversion_factor"],
                        "normalized_price": row["normalized_price"],
                        "normalized_unit": row["calculation_unit"],
                        "purchasable_dimensions": row.get("purchasable_dimensions") or {},
                        "currency": row["raw_currency"] or result["currency"],
                        "price_scope": company_offer_price_scope(row),
                        "vat_included": True if row["raw_vat_mode"] == "included" else False if row["raw_vat_mode"] == "excluded" else None,
                        "valid_from": _date_or_none(result["document_date"]),
                        "confidence": row["confidence"],
                    },
                }
                offer_intents.append(offer_intent)
                pending_offer = dict(offer_intent["payload"])
                pending_offer["_pending_intent_index"] = len(offer_intents) - 1
                offers_by_identity[identity] = [pending_offer]
                if sku:
                    offers_by_sku[(current_lane, sku)] = [pending_offer]
            elif operation_id and result_status == "new":
                pricing_basis = supplier_service_pricing_basis(
                    row.get("raw_unit"), operation_code=operation_code
                )
                operation_offer_intents.append(
                    {
                        "source_row_number": persisted_row_number,
                        "operation_id": operation_id,
                        "raw_service_name": row["raw_description"] or row["normalized_name"],
                        "supplier_sku": row["raw_sku"] or None,
                        "source_price": row["raw_price"],
                        "pricing_basis": pricing_basis,
                        "source_unit_label": row["raw_unit"] or None,
                        "currency": row["raw_currency"] or result["currency"],
                        "vat_included": True if row["raw_vat_mode"] == "included" else False if row["raw_vat_mode"] == "excluded" else None,
                        "valid_from": _date_or_none(result["document_date"]),
                        "confidence": row["confidence"],
                        "evidence": {"reference": row["evidence_reference"], "operation_code": operation_code},
                    }
                )
                operation_offers_by_identity[(str(operation_id), current_lane)] = [
                    {
                        "source_id": source_id,
                        "source_price": row["raw_price"],
                        "pricing_basis": pricing_basis,
                        "source_unit_label": row["raw_unit"],
                        "currency": row["raw_currency"] or result["currency"],
                        "vat_included": (
                            True if row["raw_vat_mode"] == "included"
                            else False if row["raw_vat_mode"] == "excluded" else None
                        ),
                    }
                ]

        inserted_rows = (
            client.table("company_price_source_rows").insert(source_row_payloads).execute().data
            or []
        ) if source_row_payloads else []
        row_id_by_number = {
            str(inserted.get("source_row_number")): inserted.get("row_id")
            for inserted in inserted_rows
        }
        if len(row_id_by_number) != len(source_row_payloads) or any(
            not row_id_by_number.get(str(row["source_row_number"]))
            for row in source_row_payloads
        ):
            raise RuntimeError("Inserted source rows could not be identified")

        if prior_offer_ids_to_supersede:
            client.table("company_material_offers").update(
                {"status": "superseded"}
            ).in_("offer_id", sorted(prior_offer_ids_to_supersede)).execute()
            superseded_offer_ids.extend(sorted(prior_offer_ids_to_supersede))

        offer_payloads: list[dict[str, Any]] = []
        for intent in offer_intents:
            payload = dict(intent["payload"])
            payload["source_row_id"] = row_id_by_number[str(intent["source_row_number"])]
            payload["status"] = intent["status"]
            offer_payloads.append(payload)
        if offer_payloads:
            client.table("company_material_offers").insert(offer_payloads).execute()

        operation_offer_payloads = []
        for intent in operation_offer_intents:
            payload = dict(intent)
            payload["source_row_id"] = row_id_by_number[str(payload.pop("source_row_number"))]
            payload.update({
                "company_id": company_id,
                "supplier_id": supplier_id,
                "source_id": source_id,
                "status": "active",
            })
            operation_offer_payloads.append(payload)
        if operation_offer_payloads:
            client.table("company_supplier_operation_offers").insert(operation_offer_payloads).execute()

        _emit_duration(
            trace,
            "server.price_source_database_rows_apply",
            rows_apply_started,
            extracted_rows=len(result["rows"]),
            active_rows=ready_count,
            source_rows_inserted=len(source_row_payloads),
            offers_inserted=len(offer_payloads),
            offers_superseded=len(prior_offer_ids_to_supersede),
        )

        if material_ids_to_restore:
            client.table("company_material_items").update(
                {"status": "private", "updated_at": datetime.now(timezone.utc).isoformat()}
            ).eq("company_id", company_id).in_(
                "company_material_id", sorted(material_ids_to_restore)
            ).execute()

        reference_linking = _link_price_source_references(
            client, company_id=company_id, source_id=source_id,
        )
        if reference_linking is not None:
            source_summary["reference_linking"] = reference_linking.as_dict()
        source_summary.update(
            {
                "new": new_count,
                "updated": updated_count,
                "unchanged": unchanged_count,
                "merged": merged_count,
                "processing_duration_seconds": time.perf_counter() - process_started,
            }
        )
        if not source_is_new:
            aggregate_rows = (
                client.table("company_price_source_rows")
                .select("result_status")
                .eq("company_id", company_id)
                .eq("source_id", source_id)
                .execute().data or []
            )
            previous_summary = dict(
                (existing_invoice_source or {}).get("processing_summary") or {}
            )
            previous_discarded_non_candidates = int(
                previous_summary.get("discarded_non_candidates") or 0
            )
            previous_discarded_consumables = int(
                previous_summary.get("discarded_consumables") or 0
            )
            previous_discarded_low_value = int(
                previous_summary.get("discarded_low_value") or 0
            )
            source_summary["discarded_non_candidates"] = (
                previous_discarded_non_candidates + discarded_non_candidates
            )
            source_summary["discarded_consumables"] = (
                previous_discarded_consumables + discarded_consumables
            )
            source_summary["discarded_low_value"] = (
                previous_discarded_low_value + discarded_low_value
            )
            # An invoice can arrive one photo at a time. Persist the count of
            # every table line across its pages, not only rows retained in the
            # price catalog.
            source_summary["total"] = int(previous_summary.get("total") or 0) + extracted_row_count
            source_summary["ready"] = sum(
                row.get("result_status") == "ready" for row in aggregate_rows
            )
            source_summary["unresolved"] = sum(
                row.get("result_status") == "unresolved" for row in aggregate_rows
            )
            source_summary["excluded"] = sum(
                row.get("result_status") == "excluded" for row in aggregate_rows
            ) + source_summary["discarded_non_candidates"] + source_summary["discarded_consumables"] + source_summary["discarded_low_value"]
            for key in ("new", "updated", "unchanged", "merged", "operation_services"):
                source_summary[key] = int(previous_summary.get(key) or 0) + int(
                    source_summary.get(key) or 0
                )
        if vat_basis == "explicit" and supplier_id:
            source_summary["supplier_vat_sources_confirmed"] = confirm_supplier_vat_history(
                client,
                company_id=company_id,
                supplier_id=str(supplier_id),
                confirmation_source_id=source_id,
                vat_mode=str(result.get("vat_mode") or ""),
            )
        client.table("company_price_sources").update(
            {"processing_summary": source_summary}
        ).eq("company_id", company_id).eq("source_id", source_id).execute()
        _emit_duration(
            trace,
            "server.price_source_database_apply",
            database_started,
            extracted_rows=len(result["rows"]),
            active_rows=ready_count,
            unresolved_rows=unresolved_count,
            excluded_rows=excluded_count,
        )
        _emit_duration(
            trace,
            "server.price_source_total",
            process_started,
            extracted_rows=len(result["rows"]),
        )
        return PriceSourceProcessResult(source_id=source_id, summary=source_summary)
    except Exception:
        cleanup_started = time.perf_counter()
        try:
            inserted_row_ids = [str(row.get("row_id")) for row in inserted_rows if row.get("row_id")]
            if source_is_new:
                client.table("company_material_offers").delete().eq("source_id", source_id).execute()
            elif inserted_row_ids:
                client.table("company_material_offers").delete().in_("source_row_id", inserted_row_ids).execute()
            for offer_id in superseded_offer_ids:
                client.table("company_material_offers").update({"status": "active"}).eq(
                    "offer_id", offer_id
                ).execute()
            if source_is_new:
                client.table("company_price_source_rows").delete().eq("source_id", source_id).execute()
                client.table("company_material_items").delete().eq("created_from_source_id", source_id).execute()
                client.table("company_price_sources").delete().eq("source_id", source_id).execute()
            elif source_page_id:
                client.table("company_price_source_rows").delete().eq("source_page_id", source_page_id).execute()
                client.table("company_price_source_pages").delete().eq("source_page_id", source_page_id).execute()
        except Exception:
            pass
        client.storage.from_(PRICE_SOURCE_BUCKET).remove([object_path])
        _emit_duration(trace, "server.price_source_cleanup", cleanup_started)
        raise
