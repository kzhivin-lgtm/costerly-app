"""Presentation-only groups for existing Material purchase rows.

No price lookup, recalculation, storage or object/file-specific rules.
Unclassified legacy rows retain their existing table, rather than disappearing.
"""
from __future__ import annotations

import math
import re

MATERIAL_GROUPS = (
    ("panels", "Panels & timber"),
    ("metal", "Metal"),
    ("glass", "Glass & mirrors"),
    ("hardware", "Hardware & electrical"),
    ("finishes", "Finishes & consumables"),
)


def material_group_key(row: dict) -> str:
    family = str(row.get("material_family") or "").casefold()
    name = str(row.get("item") or "").casefold()
    if (row.get("locked") or row.get("is_coating") or row.get("coating_recipe")
            or re.search(r"coat|lacquer|varnish|paint|adhesive|abrasive|sandpaper|consumable|packag", family)
            or re.search(r"\b(?:lacquer|varnish|paint|consumables?|packaging|wood oil)\b|лак|краск|расход|упаков", name)):
        return "finishes"
    if (family.startswith(("hardware_", "fastener", "electrical", "lighting"))
            or re.search(r"\b(?:led|hinge|latch|runner|drawer slide|handle|screw|bolt|wire|driver)\b|светодиод|петл|направляющ|защёл|защел", name)):
        return "hardware"
    if (family in {"glass", "mirror"}
            or re.search(r"\b(?:glass|mirror)\b|стекло|зеркал", name)):
        return "glass"
    if (re.search(r"metal|steel|alumin|aluminium|stainless|brass|copper|iron", family)
            or re.search(r"\b(?:steel|alumin(?:ium|um)|stainless|brass|copper|metal)\b|металл|сталь|стальн|алюмин", name)):
        return "metal"
    unit = str(row.get("purchase_unit") or "").casefold()
    if (family.startswith(("plywood", "mdf", "hdf", "melamine", "particleboard", "solid_wood", "timber", "veneer", "edge_band", "gypsum", "acrylic", "plastic", "stone", "worktop"))
            or unit.startswith("sheet") or row.get("purchase_kind") == "sheet"
            or re.search(r"\b(?:plywood|mdf|hdf|board|timber|veneer|sheet|panel)\b|фанер|лдсп|мдф|панел|гипсокарт", name)):
        return "panels"
    return "other"


def material_group_rows(rows):
    grouped = {key: [] for key, _ in MATERIAL_GROUPS}
    grouped["other"] = []
    for row in rows:
        grouped[material_group_key(row)].append(row)
    return grouped


def material_group_total(rows):
    values = [float(row["total"]) for row in rows
              if isinstance(row.get("total"), (int, float)) and math.isfinite(row["total"])]
    return sum(values) if values else None
