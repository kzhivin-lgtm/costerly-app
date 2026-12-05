"""Presentation-only groups for existing Material purchase rows.

No price lookup, recalculation, storage or object/file-specific rules.
Every row has a category, including assumed prices and legacy untyped rows.
"""
from __future__ import annotations

import math
import re

from use_cases.price_source_taxonomy import catalog_taxonomy_for_family

MATERIAL_GROUPS = (
    ("fronts", "Visible panels"),
    ("plinth", "Plinth"),
    ("panels", "Panels & timber"),
    ("metal", "Metal"),
    ("glass", "Glass & mirrors"),
    ("hardware", "Hardware & electrical"),
    ("finishes", "Finishes & consumables"),
    ("other", "Other materials"),
)


# UI projection of existing Global catalog family codes, not price identities.
# All 59 active families were checked against their catalog categories on 29 Nov 2026.
_FAMILIES_BY_GROUP = {'panels': ('acrylic_pmma',
            'aluminium_composite_panel',
            'compact_laminate',
            'composite_sandwich_panel',
            'decorative_film_foil',
            'edge_banding',
            'engineered_quartz_mineral_hybrid',
            'fibreboard_hardboard',
            'gypsum_board',
            'hpl_cpl',
            'lightweight_sandwich_panel',
            'mdf_hdf',
            'melamine_faced_particleboard',
            'natural_stone_slab',
            'osb',
            'particleboard',
            'plywood',
            'plywood_special',
            'polycarbonate_petg_pvc_abs',
            'porcelain_ceramic_slab',
            'sheet_plastic',
            'sintered_ultra_compact_surface',
            'solid_surface',
            'terrazzo_engineered_agglomerate',
            'timber_solid_wood_panel',
            'vinyl_film',
            'wood_veneer'),
 'metal': ('angle',
           'flat_bar',
           'metal_flat_bar',
           'metal_profile_angle_channel',
           'metal_round_bar_rod_wire',
           'metal_tube',
           'rectangular_tube',
           'round_tube',
           'sheet_metal',
           'square_tube'),
 'glass': ('glass', 'mirror'),
 'hardware': ('hardware_connector',
              'hardware_door_system',
              'hardware_drawer_slide',
              'hardware_drawer_system',
              'hardware_electrical_component',
              'hardware_fastener',
              'hardware_furniture_system',
              'hardware_handle',
              'hardware_hinge',
              'hardware_leg_caster',
              'hardware_lift_system',
              'hardware_lock_latch',
              'hardware_mounting_part',
              'hardware_storage_system',
              'purchased_fabricated_component'),
 'finishes': ('filler_hardener_thinner',
              'packaging_material',
              'paint_lacquer_stain',
              'powder_coating',
              'primer')}
_FAMILY_GROUP = {family: group for group, families in _FAMILIES_BY_GROUP.items() for family in families}
_CATEGORY_GROUP = {'coating': 'finishes',
 'consumables': 'finishes',
 'glass': 'glass',
 'hardware_fasteners': 'hardware',
 'hardware_fittings': 'hardware',
 'hardware_systems': 'hardware',
 'metal_stock': 'metal',
 'packaging': 'finishes',
 'plastics': 'panels',
 'purchased_components': 'hardware',
 'stone': 'panels',
 'wood_panels': 'panels',
 'wood_solid': 'panels',
 'wood_surfaces': 'panels'}


def material_group_key(row: dict) -> str:
    if row.get("sheet_processing_service"):
        return "panels"
    # Price authority C/I/A is deliberately irrelevant to physical categorization.
    if row.get("locked") or row.get("is_coating") or row.get("coating_recipe"):
        return "finishes"
    if row.get("material_class") == "front_panels":
        return "fronts"
    if row.get("material_class") == "plinth_panels":
        return "plinth"
    family = str(row.get("material_family") or "").strip().casefold()
    canonical = catalog_taxonomy_for_family(family) or catalog_taxonomy_for_family(family.replace("_", " ")) or {}
    group = _FAMILY_GROUP.get(family) or _FAMILY_GROUP.get(canonical.get("family_code", ""))
    if group:
        return group
    category = str(row.get("category_code") or row.get("material_category_code") or "").casefold()
    if category in _CATEGORY_GROUP:
        return _CATEGORY_GROUP[category]
    role = str(row.get("entity_role_code") or canonical.get("entity_role_code") or "").casefold()
    if role in {"hardware", "purchased_fabricated_component"}:
        return "hardware"
    if role in {"consumable", "packaging"}:
        return "finishes"
    department = str(row.get("production_department_code") or canonical.get("production_department_code") or "").casefold()
    if department in {"wood", "stone"}:
        return "panels"
    if department in {"metal", "coating"}:
        return {"metal": "metal", "coating": "finishes"}[department]

    # Compatibility for old saved rows without a Global catalog family. Known
    # catalog families above always win over display wording or purchase units.
    name = str(row.get("item") or "").casefold()
    if (re.search(r"coat|lacquer|varnish|paint|adhesive|abrasive|sandpaper|consumable|packag", family)
            or re.search(r"\b(?:lacquer|varnish|paint|consumables?|packaging|wood oil)\b|лак|краск|расход|упаков", name)):
        return "finishes"
    if (family.startswith(("hardware_", "fastener", "electrical", "lighting"))
            or re.search(r"\b(?:led|hinge|latch|runner|drawer slide|handle|screw|bolt|wire|driver)\b|светодиод|петл|направляющ|защёл|защел", name)):
        return "hardware"
    if re.search(r"\b(?:glass|mirror)\b|стекло|зеркал", name):
        return "glass"
    if (re.search(r"metal|steel|alumin|stainless|brass|copper|iron", family)
            or re.search(r"\b(?:steel|alumin(?:ium|um)|stainless|brass|copper|metal)\b|металл|сталь|стальн|алюмин", name)):
        return "metal"
    unit = str(row.get("purchase_unit") or row.get("required_material_unit") or row.get("unit") or "").casefold()
    if (unit.startswith("sheet") or row.get("purchase_kind") == "sheet"
            or re.search(r"\b(?:plywood|mdf|hdf|board|timber|veneer|sheet|panel)\b|фанер|лдсп|мдф|панел|гипсокарт", name)):
        return "panels"
    if row.get("purchase_kind") == "piece" or unit.split(" ", 1)[0] in {"piece", "pieces", "pcs", "set", "pair", "ea"}:
        return "hardware"
    # Real untyped legacy rows stay truthful and collapsible, never a flat tail.
    return "other"


def material_group_rows(rows):
    grouped = {key: [] for key, _ in MATERIAL_GROUPS}
    for row in rows:
        grouped[material_group_key(row)].append(row)
    return grouped


def material_group_total(rows):
    values = [float(row["total"]) for row in rows
              if isinstance(row.get("total"), (int, float)) and math.isfinite(row["total"])]
    return sum(values) if values else None
