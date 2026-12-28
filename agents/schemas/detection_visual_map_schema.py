from __future__ import annotations

import re
import unicodedata
from typing import Any

from agents.membership_inventory import island_order

VISUAL_EVIDENCE_CLASSES = {
    "object_evidence",
    "document_context",
}


DETECTION_VISUAL_MAP_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["visual_groups"],
    "properties": {
        "visual_groups": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "group_id",
                    "page_number",
                    "location_hint",
                    "visual_description",
                    "representation_kind",
                ],
                "properties": {
                    "group_id": {"type": "string"},
                    "page_number": {"type": "integer", "minimum": 1},
                    "location_hint": {"type": "string"},
                    "visual_description": {"type": "string"},
                    "representation_kind": {"type": "string"},
                    "evidence_class": {
                        "type": "string",
                        "enum": sorted(VISUAL_EVIDENCE_CLASSES),
                    },
                    "owner_object_ids": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string"},
                    },
                },
            },
        },
    },
}


class DetectionVisualMapSchemaError(ValueError):
    pass


# Provider labels are open text. Only these values are used by geometry and
# membership rules. Keep projection direction and drawing purpose distinct.
_VIEW_KIND_ALIASES = {
    "plan_view": ("plan", "top", "top_view", "top_plan", "view_from_above", "technical_plan",
                  "plan_drawing", "orthographic_plan", "plan_projection", "view_in_plan",
                  "вид_сверху", "מבט_על", "תכנית_מבט_על"),
    "bottom_view": ("underside", "underside_view", "bottom_plan", "view_from_below", "вид_снизу"),
    "architectural_plan": (),
    "floor_plan": ("architectural_floor_plan", "floor_layout", "level_plan",
                   "whole_floor_plan", "план_этажа", "תכנית_קומה", "תוכנית_קומה"),
    "ceiling_plan": ("reflected_ceiling_plan", "rcp", "план_потолка"),
    "location_plan": ("site_plan", "key_plan", "location_map", "ситуационный_план"),
    "elevation": ("orthographic_elevation", "elevation_view", "technical_elevation",
                  "elevation_drawing", "vertical_view", "фасад", "חזית"),
    "front_elevation": ("front", "front_view", "front_elevation_view", "frontal_elevation", "вид_спереди"),
    "rear_elevation": ("rear", "rear_view", "back_view", "back_elevation", "вид_сзади"),
    "side_elevation": ("side", "side_view", "end_elevation", "end_view", "lateral_elevation", "вид_сбоку"),
    "left_elevation": ("left_view", "left_side_elevation", "вид_слева"),
    "right_elevation": ("right_view", "right_side_elevation", "вид_справа"),
    "interior_view": ("inside_view", "internal_view", "вид_изнутри", "מבט_פנים"),
    "exterior_view": ("outside_view", "external_view", "вид_снаружи", "מבט_חוץ"),
    "section": ("section_view", "cross_section", "longitudinal_section", "cutaway_view",
                "sectional_view", "section_drawing", "разрез", "сечение", "חתך"),
    "detail": ("detail_view", "detail_drawing", "enlarged_detail", "connection_detail",
               "construction_detail", "детальный_вид", "узел", "פרט"),
    "isometric_technical": (
        "isometric", "isometry", "isometric_view", "isometric_3d", "technical_isometric",
        "technical_isometric_view", "isometric_projection",
        "isometric_technical_perspective", "axonometric", "axonometry", "axonometric_view",
        "axonometric_projection", "technical_axonometric",
        "technical_axonometric_view", "axonometric_technical", "изометрия",
        "аксонометрия", "איזומטריה", "אקסונומטריה",
    ),
    # A construction line drawing can supply full membership evidence. Its
    # axonometric or isometric projection does not turn it into a 3D attachment.
    "technical_3d_line_drawing": ("axonometric_line_drawing", "isometric_line_drawing",
                                 "axonometric_drawing", "isometric_drawing"),
    "assembly_view": ("technical_assembly", "assembly_drawing"),
    "technical_drawing": (),
    "perspective_view": ("perspective", "technical_perspective", "перспектива"),
    "3d_view": ("3d", "three_dimensional_view", "трёхмерный_вид"),
    "exploded_view": ("exploded", "exploded_diagram", "exploded_isometric", "assembly_exploded_view"),
    "presentation_render": ("render", "rendering", "3d_render", "presentation_rendering",
                            "isometric_render", "photorealistic_render", "photo", "photograph",
                            "render_view", "rendered_view", "visualization", "visualisation",
                            "рендер", "фоторендер", "визуализация", "הדמיה", "הדמייה"),
    "title_block": ("drawing_title_block", "title_panel", "sheet_title_block", "штамп", "כותרת_גיליון"),
    "text_notes": ("notes", "text", "text_block", "document_text", "text_specification",
                   "specification_text", "specification_notes", "general_notes", "примечания", "מפרט"),
    "schedule": ("tabular_schedule", "door_schedule", "finish_schedule", "hardware_schedule", "ведомость"),
    "table": ("specification_table", "material_table", "dimension_table"),
    "legend": ("drawing_legend", "symbol_legend", "условные_обозначения"),
    "title_page": ("cover_page",),
    "material_sample": ("finish_sample", "material_swatch"),
    "sheet_index": ("sheet_list", "drawing_index"),
    "diagram": ("schematic", "schematic_view"),
    "native_pdf_graphic_placement": (),
    "continuous_consolidated_depiction": (),
    "unknown": ("unclassified", "unspecified", "other", "unrecognized"),
}

DETECTION_VIEW_KINDS = tuple(sorted(_VIEW_KIND_ALIASES))

_VIEW_KIND_BY_TOKEN = {
    token: canonical
    for canonical, aliases in _VIEW_KIND_ALIASES.items()
    for token in (canonical, *aliases)
}


def normalize_detection_view_kind(value: str) -> str:
    """Resolve known spelling variants without inferring an ambiguous projection."""
    token = unicodedata.normalize("NFKC", value).strip().casefold()
    token = re.sub(r"[\s_‐‑‒–—-]+", "_", token)
    return _VIEW_KIND_BY_TOKEN.get(token, "unknown")


def normalize_detection_representation_kinds(result: Any) -> tuple[Any, list[dict[str, Any]]]:
    """Normalize provider labels while preserving group IDs and an audit of changes."""
    if not isinstance(result, dict) or not isinstance(result.get("visual_groups"), list):
        return result, []
    groups, audit = [], []
    for group in result["visual_groups"]:
        raw = group.get("representation_kind") if isinstance(group, dict) else None
        if isinstance(raw, str) and raw.strip():
            kind = normalize_detection_view_kind(raw)
            if kind != raw:
                audit.append({
                    "group_id": group.get("group_id"),
                    "page_number": group.get("page_number"),
                    "from": raw,
                    "to": kind,
                })
                group = {**group, "representation_kind": kind}
        groups.append(group)
    return ({**result, "visual_groups": groups} if audit else result), audit


def normalize_detection_visual_map_group_ids(result: dict[str, Any]) -> dict[str, Any]:
    """Canonicalize provider group IDs without changing visual content.

    The IDs are internal join keys, not model judgment. Claude may choose a
    different but unique sequence despite the JSON example, so normalize that
    presentation variance before enforcing the strict map-to-registry join.
    """
    if not isinstance(result, dict) or not isinstance(result.get("visual_groups"), list):
        return result
    groups = result["visual_groups"]
    raw_ids: list[str] = []
    for group in groups:
        if not isinstance(group, dict):
            return result
        raw_id = str(group.get("group_id") or "").strip()
        if not raw_id:
            return result
        raw_ids.append(raw_id)
    # Never reissue a Python ID, even in an invalid mixed list. Validation rejects the latter.
    if any(key.startswith("sheet-") for key in raw_ids):
        return result
    if len(raw_ids) != len(set(raw_ids)):
        return result

    canonical_ids = {
        raw_id: f"view-{index:03d}"
        for index, raw_id in enumerate(raw_ids, start=1)
    }
    for group, raw_id in zip(groups, raw_ids, strict=True):
        group["group_id"] = canonical_ids[raw_id]
    return result


def validate_detection_visual_map(
    result: dict[str, Any],
    *,
    require_evidence_class: bool = False,
    require_owner_object_ids: bool = False,
) -> dict[str, Any]:
    if not isinstance(result, dict) or set(result) != {"visual_groups"}:
        raise DetectionVisualMapSchemaError("visual map must contain only visual_groups")
    groups = result["visual_groups"]
    if not isinstance(groups, list):
        raise DetectionVisualMapSchemaError("visual_groups must be a list")

    last_island = None
    for index, group in enumerate(groups, start=1):
        required = {
            "group_id", "page_number", "location_hint", "visual_description",
            "representation_kind",
        }
        if require_evidence_class:
            required.add("evidence_class")
        if require_owner_object_ids:
            required.add("owner_object_ids")
        if not isinstance(group, dict) or set(group) != required:
            raise DetectionVisualMapSchemaError("visual group fields do not match contract")
        island = island_order(group["group_id"], group["page_number"])
        if island:
            if (index > 1 and last_island is None) or (last_island and island <= last_island):
                raise DetectionVisualMapSchemaError("island IDs must be unique and ordered")
            last_island = island
        elif last_island or group["group_id"] != f"view-{index:03d}":
            raise DetectionVisualMapSchemaError("visual group IDs must be ordered")
        if (
            not isinstance(group["page_number"], int)
            or group["page_number"] < 1
            or not all(str(group[key]).strip() for key in (
                "location_hint", "visual_description", "representation_kind",
            ))
            or (
                require_evidence_class
                and group["evidence_class"] not in VISUAL_EVIDENCE_CLASSES
            )
            or (
                require_owner_object_ids
                and (
                    not isinstance(group["owner_object_ids"], list)
                    or not group["owner_object_ids"]
                    or len(group["owner_object_ids"])
                    != len(set(group["owner_object_ids"]))
                    or not all(
                        isinstance(object_id, str) and object_id.strip()
                        for object_id in group["owner_object_ids"]
                    )
                )
            )
        ):
            raise DetectionVisualMapSchemaError("visual group is invalid")
    return result
