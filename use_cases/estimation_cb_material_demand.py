"""Adapt preliminary CB Parts to the existing assembly BOM material contract."""

from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
from math import ceil, isfinite
import re

from use_cases.estimation_inventory_versions import CURRENT, INVENTORY_VERSIONS, PHYSICAL_BILL_VERSIONS
from use_cases.estimation_assembly_bom import ASSEMBLY_BOM_V1
from use_cases.estimation_cb_geometry_parts import (
    STANDARD_BACKING_THICKNESS_MM, VENEERED_MDF, _PROVISIONAL_STOCK, is_explicit_solid_wood_note, is_kitchen_name,
)
from use_cases.estimation_edge_banding import EDGE_FAMILY, edge_material_requirements, sheet_edge_run
from use_cases.estimation_front_panels import (
    FRONT_MATERIALS, FRONT_PART_ROLES, PLINTH_MATERIAL_ROLES, classify_front_materials,
    front_choices_by_part, front_material_groups, preserve_front_norms, front_material_base, visible_detail,
)
from use_cases.estimation_glass_parts import GLASS_SET_NAME, GLASS_SET_REQUIREMENT, finished_glass_part, finished_glass_set
from use_cases.estimation_mirror_parts import (
    MIRROR_QUOTE_REQUIREMENT, MIRROR_SET_NAME, MIRROR_SET_REQUIREMENT, finished_mirror_part, finished_mirror_set,
)
from use_cases.estimation_structural_bom import _CONSTRUCTION_MATERIAL_NAMES, _FAMILY_PREFERENCE
from use_cases.material_engine_adapter import build_material_plan, material_plan_input_fingerprint, material_plan_snapshot, settle_material_purchases
from use_cases.material_identity_resolution import normalize_material_phrase
from use_cases.material_normalization import WALL_MOUNTING_KIT, WALL_MOUNTING_SERIES
from use_cases.price_source_taxonomy import catalog_taxonomy_for_family, material_rule_for_text
from use_cases.solid_wood import purchased_panel_thickness, stock_recipe


from use_cases.estimation_node_contract import PART_MATERIAL_ROLES as _ROLES, part_reference

_COUNT_ROLES = {"leg", "drawer_slide", "pull_out_shelf_slide", "hinge", "gas_lift", "light_fixture"}
_LDSP_FAMILY = "melamine_faced_particleboard"
_LDSP_DEFAULT_THICKNESS_MM = 17
_DEFAULT_PANEL_FAMILY = "plywood"
_DEFAULT_PANEL_SURFACE = "laminated_two_sided"
_DEFAULT_PANEL_THICKNESS_MM = 17
_BACKING_FAMILY = "plywood_special"
_BACKING_CATALOG_NAME = "Plywood, 5 mm, HPL-faced"
_STANDARD_LED_STRIP = "LED strip standard output"
_LED_PROFILE_KIT = "LED aluminium U-profile with diffuser"
_LED_DRIVER = "Constant-voltage LED driver"
_LED_FAMILY = "hardware_electrical_component"
_LED_PROFILE_STOCK_MM = 2000
_LED_ESTIMATE_WATTS_PER_M = 6
_MOUNTING_FAMILY = "hardware_mounting_part"
_ROLE_FAMILY_PREFERENCE = {
    "light_fixture": ("hardware_electrical_component",),
    **_FAMILY_PREFERENCE,
    "carcass_sheet": _FAMILY_PREFERENCE["internal_sheet"],
    "backing_sheet": ("mdf_hdf",),
    "visible_sheet": _FAMILY_PREFERENCE["internal_sheet"],
    "worktop_substrate": _FAMILY_PREFERENCE["worktop_sheet"],
    "mirror": ("mirror",),
    "wardrobe_rail": ("hardware_storage_system",),
    "pull_out_shelf_slide": _FAMILY_PREFERENCE["drawer_slide"],
}
_MATERIAL_NAMES = {**_CONSTRUCTION_MATERIAL_NAMES, "mirror": "Mirror"}
_WORKTOP_DEFAULT_FAMILY = "engineered_quartz_mineral_hybrid"
_STONE_CUTOUT_FAMILIES = {"natural_stone_slab", _WORKTOP_DEFAULT_FAMILY, "sintered_ultra_compact_surface",
                          "porcelain_ceramic_slab", "solid_surface", "terrazzo_engineered_agglomerate"}
_CYRILLIC_OCR_GLYPHS = str.maketrans("авекмнорстухф", "abekmhopcyyxf")
_EXPOSURE_DEPENDENT_ROLES = {
    "carcass_side",
    "frame_side", "frame_cap", "vertical_rib", "seat_cover",
}
_GENERAL_EXTERIOR_FINISH = re.compile(
    r"גמר\s+הנגרות|גמר\s+(?:חיצוני|חזיתות)|גימור\s+הארון|"
    r"\b(?:joinery|cabinetry|exterior)\s+finish\b|"
    r"\b(?:all\s+)?(?:exterior|external|exposed|outward.facing)\s+(?:faces|surfaces|panels)\b|"
    r"наружн\w*\s+(?:отделк|поверхност)", re.I
)
_INTERNAL_CARCASS_ROLES = {"carcass_top", "carcass_bottom", "carcass_back", "carcass_divider",
                           "drawer_bay_divider", "cabinet_shelf", "drawer_box_side", "drawer_box_end"}
_ACRYLIC_FINISH = re.compile(r"אקריל|acrylic|акрил", re.I)
_ACRYLIC_PAINT = re.compile(r"צבע\s+אקריל|\bacrylic\s+(?:paint|lacquer|varnish)\b|акрил\w*\s+(?:краск|лак)", re.I)
_SPECIFIC_FINISH = re.compile(
    r"אקריל|פורמייקה|פורניר|מלמין|\b(?:acrylic|veneer|formica|hpl|melamine|lacquer|enamel)\b|"
    r"акрил|шпон|формик|меламин|эмаль|лакиров", re.I
)
_TWO_SIDED = re.compile(r"שני\s+צדדים|דו[־\s-]*צדד|\b(?:two|both|double)[ -]sid|двух?сторон|обе\s+сторон", re.I)


def _finish_text(requirement):
    return " ".join((requirement.get("quote", ""), requirement.get("value", "")))


def _exterior_finish_request(source):
    """One common, explicitly scoped finish may be inherited by exterior surfaces."""
    requests = [
        req for req in source.get("source_requirements", ())
        if req.get("kind") == "finish" and req.get("scope") == "all_matching_parts"
        and req.get("polarity") == "required" and _GENERAL_EXTERIOR_FINISH.search(_finish_text(req))
    ]
    return requests[0] if len(requests) == 1 else None


def _recorded_exterior_surface(row):
    return any(cue.get("finish") in {"plain", "wood_grain"} for cue in row.get("finish_surfaces", ()))


def _exterior_side_pair(rows, exterior):
    sides = [row for row in rows if row["role"] == "carcass_side"]
    if sum(row.get("quantity") or 0 for row in sides) != 2:
        return False
    exterior_id = (exterior or {}).get("id")
    return any(
        _recorded_exterior_surface(row)
        or (exterior_id and "carcass_side" in exterior.get("roles", ())
            and any(req.get("id") == exterior_id for req in row.get("manufacturing_requirements", ())))
        for row in sides if not row.get("source_exclusions")
    )


def _panel_finish_requests(row, exterior, exterior_surface):
    direct = [req for req in row.get("manufacturing_requirements", ())
              if req.get("kind") == "finish" and req.get("polarity") == "required"]
    if row["role"] in _INTERNAL_CARCASS_ROLES:
        return [req for req in direct if req.get("scope") == "located_feature"
                or set(req.get("roles", ())) == {row["role"]} and not _GENERAL_EXTERIOR_FINISH.search(_finish_text(req))]
    if exterior is None:
        return direct
    local = [req for req in direct if req.get("id") != exterior.get("id")
             and not _GENERAL_EXTERIOR_FINISH.search(_finish_text(req))]
    role = row["role"]
    if role in PLINTH_MATERIAL_ROLES:
        return local
    # Text scoped to one part overrides the general clause. Colour and equivalence
    # notes for the same set of parts qualify the common finish.
    exterior_roles = set(exterior.get("roles", ()))
    if any(
        req.get("scope") == "located_feature"
        or _SPECIFIC_FINISH.search(_finish_text(req))
        or (req.get("roles") and set(req["roles"]) != exterior_roles)
        for req in local
    ):
        return local
    if exterior_surface:
        return [exterior, *local]
    return local


def _positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def _source_scopes(stage, source):
    if stage == "CB Parts":
        return [(scope.get("block_id") or scope["id"], scope)
                for scope in [*source["blocks"], *source["shared_parts"]]]
    by_owner = {}
    for row in source["parts"]:
        by_owner.setdefault(row["owner_id"], {"parts": []})["parts"].append(row)
    return list(by_owner.items())


def _stock_alias_family(note, family_alias_context):
    text = normalize_material_phrase(note)
    matches = set()
    for family, context in family_alias_context.items():
        if family == "timber_solid_wood_panel" and not is_explicit_solid_wood_note(note):
            continue
        for alias in context.get("family_aliases", ()):
            phrase = normalize_material_phrase(alias)
            if phrase and re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text):
                matches.add(family)
                break
    return next(iter(matches)) if len(matches) == 1 else None


def _ocr_stock_alias_family(note, family_alias_context):
    # A role-labelled thickness note can contain Latin OCR for a Cyrillic
    # material token. Compare its leading token only against shared aliases.
    token = normalize_material_phrase(note).split()[0:1]
    if not token or not re.fullmatch(r"[a-z]{6,}", token[0]):
        return None
    observed = token[0].replace("ph", "f").replace("n", "h")
    matches = set()
    for family, context in family_alias_context.items():
        if family == "timber_solid_wood_panel" and not is_explicit_solid_wood_note(note):
            continue
        for alias in context.get("family_aliases", ()):
            phrase = normalize_material_phrase(alias)
            if not re.fullmatch(r"[а-яё]{6,}", phrase):
                continue
            expected = phrase.translate(_CYRILLIC_OCR_GLYPHS)
            if (len(observed) == len(expected) and observed[:3] == expected[:3]
                    and sum(a != b for a, b in zip(observed, expected)) <= 1):
                matches.add(family)
    return next(iter(matches)) if len(matches) == 1 else None


_VENEER = re.compile(r"\bveneer(?:ed)?\b|шпон\w*|פורניר", re.I)
_PLYWOOD_COATING = re.compile(r"\b(?:hpl|formica|melamine|veneer|acrylic)\b|шпон|формик|меламин|פורמייקה|פורניר|מלמין", re.I)
_VENEER_DEFAULT_MM = 18
_VENEER_THICKNESS_REASON = "Standard veneered MDF thickness."


def _plain_plywood_sizes(catalogs):
    """Keep one cutting group when the catalog has only uncoated plywood at a thickness.

    The original Israel Reference series identifies stock by grade and species,
    with no surface field. A competing finish requires an explicit raw request.
    """
    plain, other = set(), set()
    for row in catalogs.get("reference_positions", ()):
        if row.get("family_code") != "plywood":
            continue
        spec = row.get("specifications") or {}
        size = spec.get("thickness", spec.get("thickness_mm"))
        rules = {(p.get("model_metadata") or {}).get("pricing_rule_id") for p in row.get("prices", ())}
        if (not spec.get("surface") and rules and
                rules <= {"IL-PANEL-BIRCH-CURVE", "IL-PANEL-PLYWOOD-CURVE"}):
            plain.add(size)
        else:
            other.add(size)
    for item in catalogs.get("items", ()):
        spec = item.get("specifications") or {}
        if spec.get("material_family") == "plywood" and item.get("status") != "archived":
            size = spec.get("thickness_mm", spec.get("thickness"))
            if size is None and (spec.get("surface") or _PLYWOOD_COATING.search(item.get("canonical_name") or "")
                                 or re.search("laminat|ламинир|מצופה", item.get("canonical_name") or "", re.I)):
                return set()
            other.add(size)
    return plain - other - {None}


def _provisional_thickness(thickness):
    """Replace only missing or generic provisional stock, never a measured layer or matched sheet."""
    return (not _positive(thickness.get("mm")) or
            (thickness.get("basis") == "construction_assumption" and thickness.get("mm") == 17
             and not thickness.get("refs") and thickness.get("reason") in (None, _PROVISIONAL_STOCK)))


def _source_material(measurements, family_alias_context, material_note=None):
    source = material_note or measurements.get("thickness", {})
    if source.get("basis") != "ocr_material_note":
        return None, {}, (), ()
    notes = source.get("source_text") or ()
    if isinstance(notes, str):
        notes = (notes,)
    if not notes:
        return None, {}, (), ()
    materials = set()
    for note in notes:
        words = note.casefold().split(maxsplit=1)
        token = words[0].strip(".,:;()") if words else ""
        if token in {"ldsp", "лдсп"}:
            materials.add((_LDSP_FAMILY, None))
            continue
        family = {"мдф": "mdf", "хдф": "hdf"}.get(token)
        if not family and re.search(r"\bшпонированн\w*\s+мдф\b", note, re.I):
            family = "mdf"
        explicit_solid = is_explicit_solid_wood_note(note)
        if explicit_solid:
            family = "solid timber"
        if not family and (rule := material_rule_for_text(note)):
            family = rule.family
        if family == "solid timber" and not explicit_solid:
            return None, {}, notes, ()
        taxonomy = catalog_taxonomy_for_family(family)
        if not taxonomy:
            alias_family = (_stock_alias_family(note, family_alias_context)
                            or _ocr_stock_alias_family(note, family_alias_context))
            if alias_family:
                materials.add((alias_family, None))
                continue
            return None, {}, notes, ()
        code = taxonomy["family_code"]
        board_type = family if code == "mdf_hdf" and family in {"mdf", "hdf"} else None
        materials.add((code, board_type))
    refs = tuple(source.get("refs", ()))
    if len(materials) == 1 and refs:
        family, board_type = materials.pop()
        spec={"board_type": board_type} if board_type else {}
        if family=="plywood":
            text=" ".join(notes).casefold()
            if re.search(r"\braw\b|unlaminated|необлиц|לא מצופה",text):spec["surface"]="raw"
            elif re.search(r"laminat|ламинир|מצופה",text):
                spec["surface"]="laminated_two_sided" if re.search(r"two.sided|double.sided|двухсторон|דו צדדי|שני צדדים",text) else "laminated"
        if board_type == "mdf" and _VENEER.search(" ".join(notes)):
            spec["surface"] = "veneer_one_sided" if re.search(
                r"one[ -]sided|single[ -]sided|односторон|חד[ -]צדדי", " ".join(notes), re.I) else "veneer_two_sided"
        return family, spec, notes, refs
    return None, {}, notes, ()


def _declared_edge_finish(notes):
    """Read a declared decor or RAL code, never a colour inferred from a render."""
    labels = set()
    for note in notes:
        ral = re.search(r"\bral\s*(\d{4})\b", note, re.IGNORECASE)
        if ral:
            labels.add(f"RAL {ral[1]}")
        elif decor := re.search(r"(?:\b(?:colou?r|decor|цвет|декор|גוון))\s*[:=]\s*([^,;/\n]+)", note, re.IGNORECASE):
            labels.add(normalize_material_phrase(decor[1]))
    labels.discard("")
    return next(iter(labels)) if len(labels) == 1 else ""


def _part_material_identity(hint, known_family, catalog_names):
    """Use the common taxonomy and catalog names when the role has no stock default."""
    tokens = set(normalize_material_phrase(hint).split())
    if not tokens:
        return known_family, None
    rule = material_rule_for_text(hint)
    taxonomy = catalog_taxonomy_for_family(rule.family) if rule else None
    family = known_family or (taxonomy or {}).get("family_code")
    families = {code for code, name in catalog_names if tokens <= name}
    if not family and len(families) == 1:
        family = next(iter(families))
    # A descriptive hint/catalog match cannot replace a bound OCR material note.
    return (None if family == "timber_solid_wood_panel" else family), hint


def _specified_surface(row):
    """Preserve a part's stone specification before applying a panel stock default."""
    if row.get("role") not in {"tabletop", "cabinet_shelf", "fixed_open_shelf", "interior_shelf"}:
        return
    hint = str(row.get("material_hint") or "").strip()
    if not hint or re.search(
        r"\b(?:effect|look|imitation|decor|laminate|laminated|melamine|hpl|mdf|plywood|printed|faux|not|without)\b"
        r"|под камень|эффект|декор|имитац|ламинир|под мрамор|без камня|не камень|דמוי|פורמייקה", hint, re.I):
        return
    rule = material_rule_for_text(hint)
    family = (catalog_taxonomy_for_family(rule.family) or {}).get("family_code") if rule else None
    if family in _STONE_CUTOUT_FAMILIES:
        return family
    if re.search(r"искусствен|кварц|керамик|engineered|artificial|composite|אבן מלאכותית",hint,re.I):
        return
    if not family and re.search(r"\b(?:marmo|мрамор\w*|гранит\w*|камень|каменн\w*|stone|אבן)\b",hint,re.I):
        return "natural_stone_slab"


from use_cases.estimation_cb_geometry_parts import _estimated_part_dimensions


def _lighting_accessories(materials, object_quantity, lighting_family, review_items):
    strips = [row for row in materials.values() if row.get("identity_hint") == _STANDARD_LED_STRIP]
    if not strips:
        return
    for strip in strips:
        strip["quantity"] = round(strip["quantity"], 6)
        strip["led_watts_per_m"] = _LED_ESTIMATE_WATTS_PER_M
    installed_m = sum(Decimal(str(row["quantity"])) for row in strips)
    installed_per_object = installed_m / Decimal(str(object_quantity))
    watts = installed_per_object * Decimal(_LED_ESTIMATE_WATTS_PER_M) * Decimal("1.25")
    capacity = int(watts.to_integral_value(rounding=ROUND_CEILING))
    refs = list(dict.fromkeys(ref for strip in strips for ref in strip["evidence_refs"]))
    sources = [part for strip in strips for part in strip["part_sources"]]
    for name, role, quantity, unit in (
        (_LED_PROFILE_KIT, "led_profile_kit", float(installed_m), "m"),
        (_LED_DRIVER, "led_power_supply", object_quantity, "piece"),
    ):
        materials[role] = {
            "requirement_id": f"cb-material-{len(materials) + 1:03d}",
            "source_name": name, "family": lighting_family,
            "material_role": role, "identity_hint": name, "specification": {},
            "basis": "construction_assumption", "evidence_refs": refs,
            "quantity": quantity, "unit": unit, "part_sources": sources,
        }
    driver = materials["led_power_supply"]
    profile = materials["led_profile_kit"]
    cuts = {}
    for source in sources:
        length = source["measurements"]["length"]
        segments = length.get("segments") or [{"length_mm": length["mm"], "quantity": 1}]
        for segment in segments:
            full, remainder = divmod(segment["length_mm"], _LED_PROFILE_STOCK_MM)
            quantity = segment["quantity"] * source["quantity"]
            if full:
                cuts[_LED_PROFILE_STOCK_MM] = cuts.get(_LED_PROFILE_STOCK_MM, 0) + full * quantity
            if remainder:
                cuts[remainder] = cuts.get(remainder, 0) + quantity
    profile["linear_cuts"] = [{"length_mm": length, "quantity": count} for length, count in sorted(cuts.items())]
    driver["lighting_capacity"] = {
        "minimum_w": capacity, "watts_per_m": _LED_ESTIMATE_WATTS_PER_M, "headroom_percent": 25,
        "installed_m_per_object": float(installed_per_object),
    }
    if any(row.get("reason") == "lighting_route_length_unresolved" for row in review_items):
        driver["lighting_capacity"]["partial"] = True


def _physical_unit(row, role, measurements):
    unit = str(row.get("unit") or "").strip().lower()
    if unit == "ea":
        unit = "piece"
    if role in _COUNT_ROLES or unit in {"ea", "piece", "pair", "set"}:
        return unit or "piece"
    if _positive(measurements.get("length", {}).get("mm")) and "width" not in measurements:
        return "m"
    return None


def _worktop_requirements(row, part_source, object_quantity, families, materials, review_items,
                          family_alias_context, *, kitchen, parts, guarded=False):
    outline = row.get("worktop_outline") or {}
    surfaces = outline.get("surfaces") or ()
    count = row["quantity"]
    area_resolved = (outline.get("area_basis") == "gross_plan_outline" and bool(surfaces)
                     and all(_positive(surface.get("area_m2")) for surface in surfaces))
    count_resolved = _positive(count) and int(count) == count
    if count is not None and not count_resolved:
        raise ValueError(f"Invalid part quantity for {part_source['part_id']}")
    multiplier = (count if count_resolved else 1) * part_source["scope_quantity"] * object_quantity
    finish_view = outline.get("finish_evidence", {}).get("view_id")
    stock_family, stock_spec, stock_notes, stock_refs = _source_material(
        row["dimensions"], family_alias_context, row.get("material_note"),
    )
    refs = list(dict.fromkeys([*part_source["evidence_refs"], *outline.get("source_refs", ()),
                               *outline.get("seam_source_refs", ()), *([finish_view] if finish_view else [])]))
    part_id = part_source["part_id"]
    kitchen = row.get("kitchen_worktop", outline.get("kitchen_worktop", kitchen))
    surface_families = {}
    for surface in surfaces if area_resolved else ({"id": "main", "material_role": "main_worktop"},):
        main = surface["material_role"] == "main_worktop"
        explicit = main and stock_family in families
        default_family = _WORKTOP_DEFAULT_FAMILY if main else _DEFAULT_PANEL_FAMILY
        default = kitchen and default_family in families and (not main or not stock_notes)
        family = stock_family if explicit else default_family if default else None
        measurements = {**row["dimensions"], **surface.get("dimensions", {})}
        if explicit and family == "timber_solid_wood_panel":
            measurements["thickness"] = purchased_panel_thickness(
                measurements.get("thickness", {}), " ".join(stock_notes), stock_refs)
        surface_thickness = (_DEFAULT_PANEL_THICKNESS_MM if default and not main
                             else measurements.get("thickness", {}).get("mm"))
        if explicit:
            source_name = " / ".join(stock_notes)
        elif default:
            source_name = "Artificial stone" if main else "Laminated plywood"
        else:
            source_name = "Main worktop material" if main else "Contrasting finish on beveled end"
        evidence = list(dict.fromkeys([*refs, *surface.get("source_refs", ()), *(stock_refs if explicit else ())]))
        quantity = round(surface["area_m2"] * multiplier, 6) if area_resolved else None
        specification = {"thickness_mm": surface_thickness} if _positive(surface_thickness) else {}
        if default and not main:
            specification["surface"] = _DEFAULT_PANEL_SURFACE
        if explicit:
            specification.update(stock_spec)
        physical_source = {**part_source, "part_id": part_id + ":" + surface["id"], "surface": surface, "evidence_refs": evidence,
                           "source_quantity": count, "scope_quantity": part_source["scope_quantity"]}
        if family == "timber_solid_wood_panel" and area_resolved:
            physical_source["measurements"] = measurements
            recipe = stock_recipe(physical_source, {"source_name": source_name, "specification": specification})
            if recipe:
                physical_source["solid_wood_recipe"] = recipe
                specification["thickness_mm"] = float(recipe["rough_thickness_mm"])
                if recipe["species"]:
                    specification["species"] = recipe["species"]
                if recipe["stock_form"] == "ready_panel" and recipe["species"]:
                    source_name = f"{recipe['species'].title()} edge-glued solid wood panel"
        surface_families[surface["material_role"]] = family
        materials[part_id, surface["id"]] = {
            "requirement_id": f"cb-material-{len(materials) + 1:03d}",
            "source_name": source_name,
            "family": family, "material_role": "worktop_sheet",
            "specification": specification,
            "basis": "ocr_material_note" if explicit else "construction_assumption" if default else "material_unresolved",
            "evidence_refs": evidence, "quantity": quantity, "unit": "m2",
            "part_sources": [physical_source],
            **({"area_basis": outline["area_basis"]} if area_resolved else {"geometry_pending": True}),
        }
        if guarded and explicit:
            from use_cases.material_constraints import constraints_for, fixed_thickness
            constraints = constraints_for(row, family, stock_notes)
            if family in {"plywood", "plywood_special", "mdf_hdf", "faced_mdf", _LDSP_FAMILY} and fixed_thickness(
                    measurements.get("thickness", {})):
                constraints["thickness_mm"] = specification["thickness_mm"] = surface_thickness
            if constraints:
                materials[part_id, surface["id"]]["constraints"] = constraints
        if (family == "timber_solid_wood_panel" and area_resolved
                and physical_source.get("solid_wood_recipe", {}).get("stock_form") == "ready_panel"):
            # Each demand keeps its part ID and uses the finished contour area.
            material = materials[part_id, surface["id"]]
            material.update(quantity=None, unit=None)
            parts.append({"part_id": part_id + ":" + surface["id"], "assembly_id": part_source["scope_id"],
                "component_role": row["role"], "material_requirement_id": material["requirement_id"],
                "quantity": multiplier,
                "length_mm": measurements["length"]["mm"], "width_mm": measurements["width"]["mm"],
                "finished_area_m2": surface["area_m2"],
                "rotation_allowed": False, "cnc_rotation_allowed": False,
                "basis": "worktop_outline", "evidence_refs": evidence,
                "solid_wood_recipe": physical_source["solid_wood_recipe"]})
        if not area_resolved or not family or not count_resolved:
            reason = ("worktop_cut_geometry_unresolved" if not area_resolved else
                      "worktop_material_family_unresolved" if not family else "quantity_unresolved")
            review_items.append({"part_id": part_id, "surface_id": surface["id"], "reason": reason,
                                 "area_m2": quantity, "part_source": part_source})
    _worktop_cutout_requirements(row, part_source, object_quantity, materials, surface_families,
                                area_resolved=area_resolved)


def _worktop_cutout_requirements(row, part_source, object_quantity, materials, surface_families, *, area_resolved):
    count = row["quantity"]
    if not _positive(count) or int(count) != count:
        return
    part_id = part_source["part_id"]
    quantity = ceil(count * part_source["scope_quantity"] * object_quantity)
    for cutout in row.get("worktop_cutouts", ()):
        key = part_id, cutout["id"], "operation_service"
        if key in materials:
            continue
        family = surface_families.get(cutout["surface"])
        if cutout["surface"] == "unknown" and area_resolved and len(surface_families) == 1:
            family = next(iter(surface_families.values()))
        refs = [cutout["view_id"], cutout["id"]]
        requirement_id = f"cb-material-{len(materials) + 1:03d}"
        materials[key] = {
            "requirement_id": requirement_id, "source_name": "Worktop cutout", "family": None,
            "material_role": "worktop_cutout", "item_kind": "operation_service",
            "operation_code": "stone_cutout" if family in _STONE_CUTOUT_FAMILIES else None,
            "specification": {"worktop_family": family},
            "basis": "source_evidence", "evidence_refs": refs, "quantity": quantity, "unit": "piece",
            "part_sources": [{**part_source, "cutout": cutout, "evidence_refs": refs}],
        }


def _mounting_requirement(source, quantity, materials):
    key = ("wall_mounting_kit",)
    kit = materials.setdefault(key, {
        "requirement_id": f"cb-material-{len(materials) + 1:03d}",
        "source_name": WALL_MOUNTING_KIT, "identity_hint": "mounting kit",
        "family": _MOUNTING_FAMILY, "material_role": "wall_mounting_kit",
        "specification": {"model_series": WALL_MOUNTING_SERIES},
        "basis": "construction_assumption", "evidence_refs": [], "quantity": 0, "unit": "set", "part_sources": [],
    })
    kit["quantity"] += quantity
    kit["evidence_refs"] = list(dict.fromkeys([*kit["evidence_refs"], *source["evidence_refs"]]))
    kit["part_sources"].append({**source, "quantity": quantity})


_FRONT_PLYWOOD_MM = 18
_FRONT_PLYWOOD_REASON = "Provisional exposed plywood thickness."
_PLINTH_REASON = "Match the unambiguous front stock of this object."


def _project_plywood(parts_report, aliases):
    """A single documented wood finish can displace a visual veneer guess.

    Use only the current document's explicitly specified fronts. Never infer
    a project finish from another object's visual guess or catalog fallback.
    """
    refs, finishes = set(), set()
    for obj in parts_report["objects"].values():
        for req in obj.get("source_requirements", ()):
            if not FRONT_PART_ROLES.intersection(req.get("roles") or ()):
                continue
            if req.get("kind") not in {"material", "finish"}:
                continue
            if req.get("polarity") != "required" or req.get("scope") == "located_feature":
                return ()
            if req["kind"] == "finish":
                finishes.add(normalize_material_phrase(req.get("quote") or req.get("value") or ""))
            else:
                rule = material_rule_for_text(req.get("quote") or "")
                if not rule or rule.family != "plywood":
                    return ()
        for part in obj.get("parts", ()):
            if part["role"] not in FRONT_PART_ROLES:
                continue
            family, spec, notes, ids = _source_material(part.get("dimensions", {}), aliases, part.get("material_note"))
            if not notes:
                continue
            if (family != "plywood" or spec.get("surface") not in (None, "raw")
                    or _PLYWOOD_COATING.search(" ".join(notes))):
                return ()
            if _SPECIFIC_PLYWOOD.search(" ".join(notes)) or re.search(r"\boil\b|масл|שמן", " ".join(notes), re.I):
                return ()
            refs.update(ids)
    if len(finishes) > 1 or any(re.search(r"oil|масл|שמן|paint|краск|эмал|צבע|без лак|unfinish", f) for f in finishes):
        return ()
    return tuple(sorted(refs))


def _common_front(groups, choices):
    """A plinth with its own specification or multiple possible finishes stays independent."""
    if not groups:
        return None
    stocks = {}
    for group in groups:
        selected = choices.get(group["id"])
        choice = selected if selected and selected != "source" else group.get("source_choice")
        if choice not in FRONT_MATERIALS:
            return None
        _, family, spec = FRONT_MATERIALS[choice]
        if not selected or selected == "source":
            spec = group["specification"]
        stocks[choice, tuple(sorted(spec.items()))] = (choice, family, spec)
    return next(iter(stocks.values())) if len(stocks) == 1 else None


_SPECIFIC_PLYWOOD = re.compile(r"\b(?:birch|okoume|bamboo|poplar|pine|exterior|marine|grade|бер[её]з\w*|сорт\w*|ליבנה|[abc]+/[abc]+)\b", re.I)


def _has_standard_laminate(catalogs):
    for row in (catalogs or {}).get("reference_positions", ()):
        spec = row.get("specifications") or {}
        if (row.get("family_code") == "plywood" and spec.get("surface") == _DEFAULT_PANEL_SURFACE
                and spec.get("thickness", spec.get("thickness_mm")) == _DEFAULT_PANEL_THICKNESS_MM):
            return True
    return False


def _birch_stock(catalogs):
    """Bind both the sheet format and its live price to the same reference position."""
    return next((x["canonical_name"] for x in (catalogs or {}).get("reference_positions", ())
                 if x.get("family_code") == "plywood"
                 and re.fullmatch(r"Plywood, 18 mm, All-birch\s+B/B, interior dry", x.get("canonical_name") or "", re.I)), None)


def build_cb_material_demand(*, parts_report, input_row, allowed_material_families, catalog_names=(),
                             family_alias_context=None, mirror_offers=(), front_material_choices=None, catalogs=None,
                             project_plywood=(), plinth_stock=None):
    """Emit a requirement for every identified part, retaining provisional evidence."""
    family_alias_context = family_alias_context or {}
    payload = input_row["input_payload"]
    obj = payload["object"]
    object_id = obj["object_id"]
    object_quantity = obj["quantity"]
    kitchen = is_kitchen_name(obj.get("object_name"))
    from use_cases.material_constraints import constraints_for, fixed_thickness
    from use_cases.estimation_front_panels import _specified_oil
    guarded = parts_report.get("enforce_material_constraints", False)
    stage = parts_report["stage"]
    if stage not in {"CB Parts", "Parts Check"} or not _positive(object_quantity):
        raise ValueError("Parts demand requires an immutable object input with a positive quantity")
    if parts_report.get("run_id", payload["run_id"]) != payload["run_id"]:
        raise ValueError("Parts Check must belong to the same run as the immutable object input")
    source = parts_report["objects"][object_id]
    exterior_finish = _exterior_finish_request(source)
    scopes = _source_scopes(stage, source)
    if len(scopes) != len({key for key, _ in scopes}):
        raise ValueError("Block and shared part IDs must be unique within the object")
    materials, parts, review_items, assumptions, edge_runs = {}, [], [], [], []
    glass_sources, glass_parts = [], []
    mirror_groups = defaultdict(list)
    inventory_issues = list(source.get("inventory_issues", source.get("inventory_review_items", ())))
    coverage = parts_report.get("source_coverage")
    if coverage and coverage != "reviewed":
        inventory_issues.append({"reason": coverage})
    inventory_issues.extend({"reason": "unassigned_source_finding", "finding": finding}
                            for finding in parts_report.get("unassigned_source_findings", ()))
    duplicate_refs = {(issue["role"], issue["source_ref"]) for issue in inventory_issues
                      if issue["reason"] == "duplicate_part_evidence"}
    object_parts = [row for _, scope in scopes for row in scope["parts"]]
    envelopes = {block.get("id", block.get("block_id")): block.get("envelope", {})
                 for block in source.get("blocks", ())}
    mounted = set()
    for block in source.get("blocks", ()):
        bid = block.get("id") or block.get("block_id")
        mount = block.get("wall_mount") or {}
        if not bid or bid in mounted or not mount.get("view_id") or not mount.get("evidence"):
            continue
        copies = block.get("quantity", 1)
        if not _positive(copies) or int(copies) != copies:
            review_items.append({"part_id": bid, "reason": "mounting_quantity_unresolved"})
            continue
        mounted.add(bid)
        _mounting_requirement({
            "owner_id": bid, "scope_id": bid, "block_id": bid, "part_id": f"{bid}:wall_mount",
            "role": "block_mounting_kit", "scope_quantity": copies, "wall_mount": mount, "dimensions": {},
            "evidence_refs": ["image:" + mount["view_id"]],
        }, ceil(copies * object_quantity), materials)
    plain_plywood_sizes = None
    birch_stock = _birch_stock(catalogs)
    standard_laminate = _has_standard_laminate(catalogs)
    source_part_count = 0
    for scope_id, scope in scopes:
        assumptions.extend(f"{scope_id}: {note}" for note in scope.get("review", ()))
        if not scope["parts"]:
            review_items.append({"part_id": scope_id, "reason": "construction_unresolved"})
        exterior_side_pair = _exterior_side_pair(scope["parts"], exterior_finish)
        for index, row in enumerate(scope["parts"], start=1):
            source_part_count += 1
            part_id = part_reference(row, scope_id, index)
            multiplier = row.get("scope_quantity", scope.get("quantity", 1))
            if not _positive(multiplier) or int(multiplier) != multiplier:
                raise ValueError(f"Invalid scope quantity for {scope_id}")
            role = _ROLES.get(row["role"])
            # The opening mechanism can be pending on a measured exterior leaf.
            # Its own required finish still selects sheet stock, never fittings.
            specified_leaf = (row["role"] == "unresolved_front" and row.get("field_id")
                              and row.get("instance_ref") and not row.get("source_exclusions") and any(
                                  r.get("kind") == "finish" and r.get("polarity") == "required"
                                  and row["role"] in (r.get("roles") or ())
                                  for r in row.get("manufacturing_requirements", ())))
            if specified_leaf:
                role = _ROLES["fixed_panel"]
            if role == "drawer_slide" and row.get("material_hint") == "concealed soft-close pull-out slide":
                role = "pull_out_shelf_slide"
            measurements = _estimated_part_dimensions(
                row, scope["parts"], object_parts, envelopes.get(row.get("block_id") or scope_id, {}),
            )
            refs = list(dict.fromkeys(ref for value in measurements.values() for ref in value.get("refs", ())))
            refs = list(dict.fromkeys([*refs, *row.get("count_refs", ()),
                                       *([row["instance_ref"]] if row.get("instance_ref") else [])]))
            part_source = {**row, "part_id": part_id, "scope_id": scope_id,
                           "scope_quantity": multiplier, "evidence_refs": refs}
            duplicate = (row["role"], row.get("instance_ref")) in duplicate_refs
            if duplicate:
                review_items.append({"part_id": part_id, "role": row["role"], "reason": "duplicate_part_evidence",
                                     "part_source": part_source})
                continue
            if row["role"] == "led_strip_run" and not _positive(measurements.get("length", {}).get("mm")):
                review_items.append({"part_id": part_id, "role": row["role"], "part_source": part_source,
                                     "reason": "lighting_route_length_unresolved"})
                continue
            if row["role"] == "plinth_kit":
                missing = [axis for axis in ("length", "width") if not _positive(measurements.get(axis, {}).get("mm"))]
                if missing:
                    review_items.append({"part_id": part_id, "role": row["role"], "part_source": part_source,
                                         "missing_dimensions": missing, "reason": "dimensions_unresolved"})
                    continue
            if row["role"] == "shared_worktop":
                _worktop_requirements(
                    row, part_source, object_quantity, allowed_material_families, materials, review_items,
                    family_alias_context, kitchen=kitchen, parts=parts, guarded=guarded,
                )
                continue
            unit = _physical_unit(row, role, measurements)
            has_sheet_geometry = not unit and all(_positive(measurements.get(axis, {}).get("mm"))
                                                  for axis in ("length", "width"))
            source_family, material_spec, notes, material_refs = _source_material(
                measurements, family_alias_context, row.get("material_note"))
            if (parts_report.get("estimation_version")=="labor11.1" and has_sheet_geometry
                    and not source_family and not notes and not row.get("source_exclusions")
                    and (surface := _specified_surface(row))):
                source_family = surface
                notes = (row["material_hint"],)
                # The drawing can specify the surface without specifying the
                # stock, stone variety or construction of a deep profile.
                review_items.append(dict(part_id=part_id, role=row["role"],
                                         reason="surface_stock_requires_confirmation", part_source=part_source))
                if (measurements.get("thickness") or {}).get("basis")=="construction_assumption":
                    measurements["thickness"] = {"mm":None,"basis":"unresolved","refs":[]}
            if source_family == "timber_solid_wood_panel" and row["role"] in {"tabletop", "fixed_open_shelf"}:
                measurements["thickness"] = purchased_panel_thickness(
                    measurements.get("thickness", {}), " ".join(notes), material_refs)
            observed = (row["role"] in _EXPOSURE_DEPENDENT_ROLES and row.get("quantity") == 1
                        and _recorded_exterior_surface(row))
            exterior_surface = row["role"] not in _INTERNAL_CARCASS_ROLES and not row.get("source_exclusions") and (
                visible_detail(row) or bool(specified_leaf) or observed or (row["role"] == "carcass_side" and exterior_side_pair)
            )
            finish_requests = _panel_finish_requests(row, exterior_finish, exterior_surface)
            # A specified finish on the side itself is evidence of exposure,
            # even if the visual stage could not classify its face.
            if (row["role"] == "carcass_side" and source_family == "plywood"
                    and not row.get("source_exclusions") and any(
                        "carcass_side" in (r.get("roles") or ()) and r.get("scope") == "all_cabinets"
                        and re.search(r"тониров|морилк|лак\b|\bstain(?:ed)?\b|lacquer|varnish|לכה", _finish_text(r), re.I)
                        for r in finish_requests)):
                exterior_surface = True
            if exterior_surface:
                part_source["exterior_surface"] = True
            if exterior_finish is not None and exterior_finish in finish_requests:
                part_source["exterior_finish"] = {
                    "requirement_id": exterior_finish.get("id"),
                    "source_ref": exterior_finish.get("source_ref"),
                    "value": exterior_finish.get("value"),
                }
            acrylic = [req for req in finish_requests
                       if _ACRYLIC_FINISH.search(_finish_text(req)) and not _ACRYLIC_PAINT.search(_finish_text(req))]
            incompatible_note = bool(notes and re.search(
                r"\b(?:hpl|formica|veneer|butcher)\b|פורמייקה|פורניר|בוצ[׳']|шпон|формик",
                " ".join(notes), re.I,
            ))
            acrylic_mdf = bool(
                acrylic and not incompatible_note and not unit
                and (source_family == "mdf_hdf" or role in {
                    "carcass_sheet", "internal_sheet", "backing_sheet", "visible_sheet", "worktop_sheet",
                })
                and (source_family is None or source_family == "mdf_hdf" and material_spec.get("board_type") != "hdf")
                and "mdf_hdf" in allowed_material_families
            )
            if material_refs and row.get("material_note"):
                material_refs = tuple(dict.fromkeys([*material_refs, *measurements.get("thickness", {}).get("refs", ())]))
            preferences = (source_family,) if source_family else _ROLE_FAMILY_PREFERENCE.get(role, ())
            thickness = measurements.get("thickness", {})
            constraints = constraints_for(row, source_family, notes) if guarded else {}
            oil = guarded and source_family in {"plywood","plywood_special"} and _specified_oil(row)
            default_backing = (
                role == "backing_sheet" and not notes and not source_family
                and ("plywood" in allowed_material_families or _BACKING_FAMILY in allowed_material_families)
                and (not _positive(thickness.get("mm")) or thickness.get("mm") == STANDARD_BACKING_THICKNESS_MM
                     or thickness.get("basis") == "construction_assumption")
            )
            explicit_hpl = (role == "backing_sheet" and _BACKING_FAMILY in allowed_material_families
                            and source_family in {"plywood", _BACKING_FAMILY}
                            and thickness.get("mm") == STANDARD_BACKING_THICKNESS_MM
                            and re.search(r"\bhpl\b", " ".join(notes), re.I))
            if explicit_hpl:
                preferences = (_BACKING_FAMILY,)
            if default_backing:
                preferences = ("plywood", _BACKING_FAMILY)
                if not _positive(thickness.get("mm")) or thickness.get("basis") == "construction_assumption":
                    measurements["thickness"] = {
                        "mm": STANDARD_BACKING_THICKNESS_MM, "basis": "construction_assumption",
                        "reason": "Standard plywood for cabinet backs and drawer bottoms.",
                    }
            visual_stock = row.get("visual_stock", {})
            kitchen_face = kitchen and role == "visible_sheet"
            visible_veneer = (not kitchen_face and row["role"] not in PLINTH_MATERIAL_ROLES
                              and not notes and not unit and visual_stock.get("surface") == "wood_grain"
                              and visual_stock.get("material", VENEERED_MDF) == VENEERED_MDF
                              and "mdf_hdf" in allowed_material_families)
            inherit_project = (project_plywood and visible_veneer and row["role"] in FRONT_PART_ROLES
                               and not finish_requests and not row.get("source_exclusions")
                               and not row.get("sheet_layup") and "plywood" in allowed_material_families)
            plinth = (plinth_stock if row["role"] in PLINTH_MATERIAL_ROLES and not notes
                      and not finish_requests and not row.get("source_exclusions") and not unit else None)
            if inherit_project:
                visible_veneer = False
                preferences = ("plywood",)
                part_source["project_finish_refs"] = list(project_plywood)
            elif plinth:
                finish_choice, plinth_family, material_spec = plinth
                preferences = (plinth_family,)
                part_source["inherited_front_choice"] = finish_choice
            elif acrylic_mdf:
                visible_veneer = False
                default_backing = False
                preferences = ("mdf_hdf",)
            elif visible_veneer:
                preferences = ("mdf_hdf",)
            family = next((f for f in preferences if f in allowed_material_families), None)
            identity_hint = "Wardrobe rail" if role == "wardrobe_rail" else None
            if row["role"] == "led_strip_run" and _LED_FAMILY in allowed_material_families:
                family, identity_hint = _LED_FAMILY, _STANDARD_LED_STRIP
            elif row["role"] == "light_fixture" and _LED_FAMILY in allowed_material_families:
                family, identity_hint = _LED_FAMILY, "Integrated light fixture"
            elif role == "hinge" and row.get("instance_ref") and not notes and any(
                    peer["role"] == "door_front" and peer.get("instance_ref") == row["instance_ref"]
                    for peer in scope["parts"]):
                identity_hint = "Standard concealed hinge, 110 degree, full overlay"
            elif not role and source_family and (row.get("material_note") or {}).get("canonical_name_hint"):
                identity_hint = row["material_note"]["canonical_name_hint"]
            elif not role and not source_family:
                family, identity_hint = _part_material_identity(row.get("material_hint") or row["role"],
                                                               family, catalog_names)
                if not family and (alias_family := _stock_alias_family(identity_hint, family_alias_context)) and alias_family != "timber_solid_wood_panel":
                    family = alias_family
                    if family == "gypsum_board":
                        identity_hint = None
            if glass := finished_glass_part(row, measurements, family=family, multiplier=multiplier):
                glass_sources.append({**part_source, "measurements": measurements})
                glass_parts.append(glass)
                continue
            choice = (front_material_choices or {}).get(part_id)
            visible_plywood = (family == "plywood" and (inherit_project or plinth
                                or (exterior_surface and source_family == "plywood"))
                                and material_spec.get("surface") in (None, "raw")
                                and not _PLYWOOD_COATING.search(" ".join(notes)) and not choice and not acrylic)
            if not row.get("sheet_layup") and _provisional_thickness(thickness):
                if plinth and material_spec.get("thickness_mm"):
                    measurements["thickness"] = dict(mm=material_spec["thickness_mm"], basis="construction_assumption",
                                                     refs=[], reason=_PLINTH_REASON)
                elif visible_plywood:
                    measurements["thickness"] = dict(mm=_FRONT_PLYWOOD_MM, basis="construction_assumption",
                                                     refs=[], reason=_FRONT_PLYWOOD_REASON)
            veneered = visible_veneer or str(material_spec.get("surface", "")).startswith("veneer_")
            if (veneered and not choice and not acrylic_mdf and not row.get("sheet_layup")
                    and not (plinth and material_spec.get("thickness_mm"))
                    and _provisional_thickness(thickness)):
                measurements["thickness"] = {
                    "mm": _VENEER_DEFAULT_MM, "basis": "construction_assumption", "refs": [],
                    "reason": _VENEER_THICKNESS_REASON,
                }
            thickness_mm = measurements.get("thickness", {}).get("mm")
            if role == "visible_sheet" and family == _LDSP_FAMILY and not notes and not _positive(thickness_mm):
                thickness_mm = _LDSP_DEFAULT_THICKNESS_MM
            count = row["quantity"]
            missing = [axis for axis, value in measurements.items() if not _positive(value.get("mm"))]
            fallback_reason = None
            pending_sheet = bool(not unit and not has_sheet_geometry and family
                                 and "length" in measurements and "width" in measurements)
            if notes and not source_family:
                fallback_reason = "material_note_unresolved"
            elif not family:
                fallback_reason = "material_family_unavailable"
            elif not unit and not has_sheet_geometry and not pending_sheet:
                fallback_reason = "dimensions_unresolved"
            reason = fallback_reason or ("dimensions_unresolved" if missing else
                                         "quantity_unresolved" if count is None else None)
            if reason and role != "mirror":
                review_items.append({"part_id": part_id, "role": row["role"], "missing_dimensions": missing,
                                     "reason": reason, "part_source": part_source})
            if count is None:
                count = 1
                if role != "mirror":
                    assumptions.append(f"{part_id}: one unit estimated for the identified part.")
                if role in {"drawer_slide", "pull_out_shelf_slide"} and unit == "piece":
                    unit = "set"
            if not _positive(count) or int(count) != count:
                raise ValueError(f"Invalid part quantity for {part_id}")
            quantity = ceil(count * multiplier * object_quantity)
            unit = unit or (None if has_sheet_geometry or (pending_sheet and not fallback_reason) else "piece")
            spec = dict(material_spec)
            if row["role"] == "coat_hook":
                spec["model_series"] = "coat hook"
            default_panel=(family==_DEFAULT_PANEL_FAMILY and not notes and not source_family
                           and role in {"carcass_sheet","internal_sheet","visible_sheet","worktop_substrate"}
                           and not default_backing and not visible_veneer and not plinth and not inherit_project)
            # A general carcass plywood note and the standard laminate can share
            # one cut plan only when the catalog has that finished stock.
            if (role in {"carcass_sheet", "internal_sheet"} and source_family == "plywood" and not exterior_surface
                    and thickness_mm == _DEFAULT_PANEL_THICKNESS_MM and not material_spec.get("surface")
                    and not finish_requests and not _PLYWOOD_COATING.search(" ".join(notes))
                    and not constraints.get("species") and not oil
                    and not _SPECIFIC_PLYWOOD.search(" ".join(notes)) and standard_laminate):
                spec["surface"] = _DEFAULT_PANEL_SURFACE
            if default_panel:
                spec["surface"]=_DEFAULT_PANEL_SURFACE
                if not _positive(thickness_mm):thickness_mm=_DEFAULT_PANEL_THICKNESS_MM
            if _positive(thickness_mm) and not unit:
                spec["thickness_mm"] = thickness_mm
            basis = "source_evidence" if material_refs else "construction_assumption"
            name = notes[0] if notes else identity_hint or _MATERIAL_NAMES.get(family, row.get("material_hint") or row["role"])
            if (row.get("material_note") or {}).get("canonical_name_hint"):
                name = row["material_note"]["canonical_name_hint"]
            plain_worktop = (row["role"] == "tabletop" and not notes and has_sheet_geometry
                             and any(cue["finish"] == "plain" for cue in row.get("finish_surfaces", ())))
            premium = (visible_plywood and thickness_mm == _FRONT_PLYWOOD_MM
                       and birch_stock and not constraints.get("species") and not _SPECIFIC_PLYWOOD.search(" ".join(notes)))
            if visible_plywood:
                if plain_plywood_sizes is None:
                    plain_plywood_sizes = _plain_plywood_sizes(catalogs or {})
                if premium:
                    identity_hint = birch_stock
                    spec.pop("surface", None)
                elif thickness_mm not in plain_plywood_sizes:
                    spec["surface"] = "raw"
                if row["role"] not in FRONT_PART_ROLES:
                    part_source.setdefault("inherited_front_choice", "plywood")
            if family == "mdf_hdf" and not material_refs and (
                    plain_worktop or role in {"carcass_sheet", "backing_sheet", "internal_sheet", "worktop_substrate"}):
                spec.update(board_type="hdf" if role == "backing_sheet" else "mdf", surface="raw")
                if role == "backing_sheet":
                    name = "HDF"
            if visible_veneer:
                name = "Veneered MDF"
                spec.update(board_type="mdf", surface="veneer_two_sided")
            if acrylic and not incompatible_note and family in {
                "plywood", "plywood_special", "mdf_hdf", "faced_mdf", "melamine_faced_particleboard",
            }:
                if acrylic_mdf:
                    sided = "two" if any(_TWO_SIDED.search(_finish_text(req)) for req in acrylic) else "one"
                    spec.update(board_type="mdf", surface=f"acrylic_{sided}_sided")
                    # A provisional part thickness may use the catalog's nominal stock.
                    if "assumption" in str(thickness.get("basis", "")):
                        spec.pop("thickness_mm", None)
                    name = f"MDF acrylic {sided}-sided"
                    identity_hint = None
                else:
                    spec["surface"] = "acrylic_faced"
                    name = "Acrylic-faced " + name
                material_refs = tuple(dict.fromkeys([*material_refs, *[req["source_ref"] for req in acrylic]]))
                basis = "source_evidence"
            if choice:
                name, family, selected_spec = FRONT_MATERIALS[choice]
                if family not in allowed_material_families:
                    raise ValueError("The selected front panel material is not available in the catalog.")
                thickness_basis = str(measurements.get("thickness", {}).get("basis") or "")
                keep_thickness = bool(thickness_basis and thickness_basis != "unknown"
                                      and "assumption" not in thickness_basis and "default" not in thickness_basis)
                spec = {**selected_spec, **({"thickness_mm": thickness_mm}
                                          if keep_thickness and _positive(thickness_mm) else {})}
                if not keep_thickness:
                    thickness_mm = None
                    measurements["thickness"] = {
                        "mm": None, "basis": "unknown",
                        "reason": "Use the selected material's approved catalog thickness default.",
                    }
                # Family and finish identify the choice. A UI label is not a
                # catalog name constraint (Veneered MDF may be named MDF veneer).
                identity_hint = None
                visible_veneer = front_material_base(choice) == "veneered_mdf"
                basis = "user_selection"
                fallback_reason = None
            if default_panel and not choice and not acrylic:
                name = "Laminated plywood"
                identity_hint = None
            coated_backing = (default_backing or explicit_hpl) and family == _BACKING_FAMILY
            if (role == "backing_sheet" and family == "plywood" and not finish_requests
                    and thickness_mm == STANDARD_BACKING_THICKNESS_MM):
                part_source["unfinished_backing"] = True
            if default_backing and not coated_backing:
                name, identity_hint = "Plywood backing", None
            if coated_backing:
                name = "White single-sided HPL plywood backing"
                identity_hint = _BACKING_CATALOG_NAME
            layup = row.get("sheet_layup") if visible_veneer and has_sheet_geometry else None
            cut_quantity = quantity
            if (layup and _positive(layup.get("layer_mm")) and type(layup.get("layer_count")) is int
                    and 1 < layup["layer_count"] <= 4
                    and layup["layer_mm"] * layup["layer_count"] == layup.get("finished_mm") == thickness_mm):
                spec["thickness_mm"] = layup["layer_mm"]
                cut_quantity *= layup["layer_count"]
                assumptions.append(f"{part_id}: {layup['layer_count']} sheet layers per finished panel.")
            if role in {"drawer_slide", "pull_out_shelf_slide"}:
                if unit in {"set", "pair"}:
                    quantity *= 2
                elif unit != "piece" or int(count * multiplier) % 2:
                    raise ValueError("Runner pieces must form complete sets")
                else:
                    quantity = 2 * ceil(count * multiplier * object_quantity / 2)
                unit = "piece"
                length = measurements.get("length", {})
                if _positive(length.get("mm")):
                    spec["depth_mm"] = length["mm"]
            variant = row.get("colour_temperature_k") if unit == "m" else None
            if coated_backing:
                variant = "white"
            elif premium:
                variant = "birch-bb-interior"
            finish_group = visual_stock.get("finish_group") if visible_veneer else None
            if acrylic_mdf and not choice:
                finish_group = normalize_material_phrase(acrylic[0].get("quote") or acrylic[0]["value"])
            demand_role = "visible_sheet" if visible_veneer else role
            solid_recipe = None
            if family == 'timber_solid_wood_panel' and not unit:
                solid_recipe = stock_recipe({**part_source, 'measurements': measurements},
                                            {'source_name': name, 'specification': spec})
                if solid_recipe:
                    spec['thickness_mm'] = float(solid_recipe['rough_thickness_mm'])
                    if solid_recipe['species']:
                        spec['species'] = solid_recipe['species']
                    if solid_recipe['stock_form'] == 'boards':
                        name = f"{solid_recipe['species'] or 'Solid wood'} dry boards {spec['thickness_mm']:g} mm"
                        identity_hint = None
                    elif solid_recipe['stock_form'] == 'ready_panel' and solid_recipe['species']:
                        name = f"{solid_recipe['species'].title()} edge-glued solid wood panel"
                        identity_hint = None
            if (oil and not choice and not acrylic and spec.get("surface") in (None, "raw")
                    and family in {"plywood","plywood_special"}):
                part_source["inherited_front_choice"] = "plywood_oil"
                constraints["finish"] = "oil"
            if (guarded and not unit and not solid_recipe and not layup and fixed_thickness(thickness)
                    and family in {"plywood", "plywood_special", "mdf_hdf", "faced_mdf", _LDSP_FAMILY}):
                constraints["thickness_mm"] = spec["thickness_mm"] = thickness["mm"]
            key = (demand_role, family, name, basis, unit, tuple(sorted(spec.items())), fallback_reason,
                   variant, finish_group, tuple(sorted(constraints.items())))
            if role == "mirror" or family == "mirror":
                # Keep the legacy grouping slot so later requirements keep their saved override IDs.
                materials.setdefault(key, {})
                mirror_dimensions = dict(row["dimensions"])
                mirror = finished_mirror_part(row, mirror_dimensions, multiplier=multiplier, offers=mirror_offers, catalogs=catalogs)
                if mirror["thickness_estimated"]:
                    mirror_dimensions["thickness"] = {
                        "mm": mirror["thickness_mm"], "basis": "construction_assumption",
                        "reason": "Standard 4 mm mirror estimating allowance.",
                    }
                requirement = MIRROR_QUOTE_REQUIREMENT if mirror["total"] is None else MIRROR_SET_REQUIREMENT
                mirror_groups[requirement].append((mirror, {**part_source, "measurements": mirror_dimensions}))
                continue
            if key not in materials:
                materials[key] = {
                    "requirement_id": f"cb-material-{len(materials) + 1:03d}",
                    "source_name": name, "family": family, "material_role": demand_role,
                    "specification": spec, "basis": basis, "evidence_refs": [],
                    "quantity": 0 if unit else None, "unit": unit, "part_sources": [],
                }
                if constraints:
                    materials[key]["constraints"] = constraints
                if pending_sheet and not fallback_reason:
                    materials[key]["geometry_pending"] = True
                if role in {"drawer_slide", "pull_out_shelf_slide"}:
                    materials[key]["purchase_package_quantity"] = 2
                if fallback_reason:
                    materials[key]["assumption_reason"] = fallback_reason
                if identity_hint:
                    materials[key]["identity_hint"] = identity_hint
                if variant:
                    materials[key]["purchase_variant"] = variant if coated_backing or premium else f"{variant}K"
                if finish_group:
                    materials[key]["finish_group"] = finish_group
            material = materials[key]
            material["evidence_refs"] = list(dict.fromkeys([
                *material["evidence_refs"], *material_refs, *(visual_stock.get("refs", ()) if visible_veneer else ()),
                *(refs if row["role"] == "led_strip_run" else ()),
            ]))
            material["part_sources"].append({**part_source, "quantity": cut_quantity, "unit": unit,
                                             "source_quantity": row["quantity"], "source_unit": row.get("unit"),
                                             "measurements": measurements,
                                             **({'solid_wood_recipe': solid_recipe} if solid_recipe else {})})
            if row["role"] == "fixed_open_shelf" and row.get("shelf_mounting") != "casework":
                _mounting_requirement(part_source, quantity, materials)
            if unit:
                material["quantity"] += quantity * measurements["length"]["mm"] / 1000 if unit == "m" else quantity
            elif has_sheet_geometry:
                material.pop("geometry_pending", None)
                shelf_outline = (row.get("shelf_outline") or {}).get("outer") or {}
                finished_area = (shelf_outline.get("area_m2")
                                 if (solid_recipe or {}).get("stock_form") == "ready_panel" else None)
                parts.append({
                    "part_id": part_id, "assembly_id": scope_id, "component_role": row["role"],
                    "material_requirement_id": material["requirement_id"], "quantity": cut_quantity,
                    "length_mm": measurements["length"]["mm"], "width_mm": measurements["width"]["mm"],
                    "rotation_allowed": demand_role not in {"visible_sheet", "worktop_sheet"},
                    "cnc_rotation_allowed": (
                        choice == "mdf" or (family not in {"plywood", "plywood_special"}
                        and "veneer" not in name.casefold()
                        and visual_stock.get("surface") != "wood_grain"
                        and all(cue.get("finish") != "wood_grain" for cue in row.get("finish_surfaces", ())))
                    ),
                    "basis": "construction_assumption", "evidence_refs": refs,
                    "assumption_reason": "Cut geometry comes from the preliminary Parts estimate.",
                    **({"finished_area_m2": finished_area} if finished_area else {}),
                    **({'solid_wood_recipe': solid_recipe} if solid_recipe else {}),
                })
                if EDGE_FAMILY in allowed_material_families and not fallback_reason:
                    # Manual stock changes leave an unspecified thickness for catalog selection.
                    # Keep the veneer edge demand until that selection is resolved.
                    edge_thickness = thickness_mm or (_VENEER_DEFAULT_MM if visible_veneer else None)
                    edge = sheet_edge_run(
                        role=row["role"], family=family, specifications=spec,
                        length_mm=measurements["length"]["mm"], width_mm=measurements["width"]["mm"],
                        thickness_mm=edge_thickness, quantity=quantity,
                    )
                    if edge:
                        if edge["tape_kind"] in {"melamine", "abs"} and material_refs:
                            edge["finish_group"] = _declared_edge_finish(notes)
                        edge_runs.append({"part_id": part_id, **edge})
    if glass_parts:
        glass_set = finished_glass_set(glass_parts, catalogs=catalogs)
        materials[("finished_glass_set",)] = {
            "requirement_id": GLASS_SET_REQUIREMENT, "source_name": GLASS_SET_NAME,
            "family": "glass", "material_role": "finished_glass_set", "specification": {},
            "basis": "construction_assumption", "evidence_refs": list(dict.fromkeys(
                ref for source in glass_sources for ref in source["evidence_refs"]
            )),
            "quantity": object_quantity, "unit": "set", "part_sources": glass_sources,
            "finished_glass_set": glass_set,
        }
    for edge in edge_material_requirements(edge_runs):
        materials[("edge_tape", edge["requirement_id"])] = edge
    if _LED_FAMILY in allowed_material_families:
        _lighting_accessories(materials, object_quantity, _LED_FAMILY, review_items)
    for requirement, group in sorted(mirror_groups.items()):
        mirrors, sources = zip(*group, strict=True)
        materials[(requirement,)] = {
            "requirement_id": requirement, "source_name": MIRROR_SET_NAME, "family": "mirror",
            "material_role": "finished_mirror", "specification": {}, "basis": "construction_assumption",
            "evidence_refs": list(dict.fromkeys(ref for source in sources for ref in source["evidence_refs"])),
            "quantity": object_quantity, "unit": "set", "part_sources": list(sources),
            "finished_mirror_set": finished_mirror_set(list(mirrors)),
        }
    review_items.extend({"part_id": row["instance_ref"], "role": row["role"], "reason": "ownership_unresolved"}
                        for row in source.get("unassigned_fronts", ()))
    for index, issue in enumerate(inventory_issues, 1):
        part_id = issue.get("item_id") or issue.get("source_ref") or f"inventory-review-{index}"
        review_items.append({**issue, "part_id": part_id})
    return {
        "contract_version": ASSEMBLY_BOM_V1, "composition_version": "cb_parts_material_demand_v1",
        "input_id": input_row["input_id"], "object_input_revision": input_row.get("object_input_revision", 1),
        "company_id": payload["company_id"], "run_id": payload["run_id"],
        "object_id": object_id, "object_name": obj.get("object_name") or object_id, "quantity": object_quantity,
        "status": "review_required" if review_items else "ready", "materials": [row for row in materials.values() if row],
        "source_part_count": source_part_count,
        "parts": parts, "review_items": review_items, "assumptions": list(dict.fromkeys(assumptions)),
        **({"edge_runs": edge_runs} if edge_runs else {}),
        "primary_preview_ref": next((a["storage_ref"] for a in payload.get("evidence", {}).get("artifacts", [])
                                     if a.get("storage_ref")), ""),
    }


def build_cb_material_facts(*, parts_report, input_rows, catalog_context, object_ids=None, front_panel_choices=None):
    """Bind the checked document to the same immutable inputs and catalog tenant."""
    if parts_report.get("estimation_version") in INVENTORY_VERSIONS:
        if parts_report["estimation_version"] in PHYSICAL_BILL_VERSIONS:
            from use_cases.labor13.demand import build_facts
        else:
            from use_cases.labor12.demand import build_facts
        return build_facts(parts_report, input_rows, catalog_context, object_ids, front_panel_choices)
    facts = {}
    run_ids = set()
    if isinstance(catalog_context["families"], (str, bytes)):
        raise ValueError("Material family codes require a collection, not a serialized string")
    allowed = set(catalog_context["families"])
    catalog_names = [(position.get("family_code"), set(normalize_material_phrase(position.get("canonical_name")).split()))
                     for position in catalog_context["catalogs"].get("reference_positions", ())
                     if position.get("family_code") in allowed]
    project_plywood = _project_plywood(parts_report, catalog_context.get("family_alias_context") or {})
    for row in input_rows:
        item = build_cb_material_demand(parts_report=parts_report, input_row=row, allowed_material_families=allowed,
                                       catalog_names=catalog_names,
                                       family_alias_context=catalog_context.get("family_alias_context"),
                                       mirror_offers=catalog_context["catalogs"].get("finished_mirror_offers", ()),
                                       catalogs=catalog_context["catalogs"], project_plywood=project_plywood)
        if item["company_id"] != catalog_context["company_id"] or item["object_id"] in facts:
            raise ValueError("Parts costing requires matching catalog tenant and unique object inputs")
        groups = front_material_groups(item["materials"])
        choices = (front_panel_choices or {}).get(item["object_id"], {})
        selected = front_choices_by_part(groups, choices)
        effective = item
        plinth_stock = (_common_front(groups, choices)
                        if any(part["component_role"] in PLINTH_MATERIAL_ROLES for part in item["parts"]) else None)
        if selected or plinth_stock:
            effective = build_cb_material_demand(
                parts_report=parts_report, input_row=row, allowed_material_families=allowed,
                catalog_names=catalog_names, family_alias_context=catalog_context.get("family_alias_context"),
                mirror_offers=catalog_context["catalogs"].get("finished_mirror_offers", ()),
                front_material_choices=selected, catalogs=catalog_context["catalogs"],
                project_plywood=project_plywood, plinth_stock=plinth_stock,
            )
        facts[item["object_id"]] = classify_front_materials(item, effective, groups, choices)
        run_ids.add(item["run_id"])
    expected_objects = parts_report["objects"].keys() if object_ids is None else object_ids
    if len(run_ids) != 1 or facts.keys() != expected_objects:
        raise ValueError("Parts costing requires matching immutable inputs from the same run")
    if "input_ids" in parts_report:
        checked_inputs = set(parts_report["input_ids"])
        fact_inputs = {item["input_id"] for item in facts.values()}
        if (object_ids is None and checked_inputs != fact_inputs) or not fact_inputs <= checked_inputs:
            raise ValueError("Parts Check input revisions differ from the material demand inputs")
    return facts


def _checked_parts_for_estimate(rows, estimated, estimated_counts, glass_part_ids):
    owner_counts = {}
    parts = []
    for row in rows:
        owner = row["owner_id"]
        owner_counts[owner] = owner_counts.get(owner, 0) + 1
        part_id = part_reference(row, owner, owner_counts[owner])
        estimates = estimated.get(part_id, {})
        dimensions = {**row["dimensions"], **estimates}
        parts.append({"component_role": row["role"], "block_id": row.get("block_id"),
                      **({"material_class": "front_panels"} if row["role"] in FRONT_PART_ROLES else {}),
                      "quantity": estimated_counts.get(part_id, row.get("quantity")),
                      **{key: row[key] for key in ("scope_quantity", "colour_temperature_k") if key in row},
                      **{f"{axis}_mm": dimensions.get(axis, {}).get("mm")
                         for axis in ("length", "width", "thickness")},
                      **({"quantity_basis": "construction_assumption"} if part_id in estimated_counts else {}),
                      **({"finished_glass": True} if part_id in glass_part_ids else {}),
                      **({"estimated_dimensions": estimates} if estimates else {})})
    return parts


def calculate_cb_materials(*, parts_report, input_rows, catalog_context,
                           material_norm_overrides=None, material_purchase_overrides=None, material_review_order=(),
                           front_panel_choices=None, size_all_sheets=False):
    """Calculate one document through the existing estimate-wide Material Plan."""
    facts = build_cb_material_facts(parts_report=parts_report, input_rows=input_rows, catalog_context=catalog_context,
                                    front_panel_choices=front_panel_choices)
    material_norm_overrides = preserve_front_norms(facts, material_norm_overrides)
    catalogs = catalog_context["catalogs"]
    fingerprint = material_plan_input_fingerprint(
        facts_by_object=facts, material_default_variants=catalogs.get("material_default_variants") or (),
        size_all_sheets=size_all_sheets,
        material_norm_overrides=material_norm_overrides, material_purchase_overrides=material_purchase_overrides,
    )
    through_layout = size_all_sheets and parts_report.get("estimation_version") == CURRENT
    result = build_material_plan(
        facts_by_object=facts, catalogs=catalogs, material_norm_overrides=material_norm_overrides,
        material_purchase_overrides=material_purchase_overrides, resolve_oversized_cnc=True,
        size_all_sheets=size_all_sheets, defer_layout=through_layout,
    )
    snapshot = material_plan_snapshot(result, input_fingerprint=fingerprint)
    if not through_layout:
        snapshot = settle_material_purchases(snapshot, object_order=material_review_order,
                                             overrides=material_purchase_overrides)
    allocations = {(row["object_id"], row["material_requirement_id"]) for row in snapshot["object_material_costs"]}
    unresolved = set(snapshot["unresolved_requirement_ids"])
    fallback_objects = {row["object_id"] for row in snapshot["assumption_fallbacks"] if row.get("assumption_price")}
    defaults = {(row["object_id"], row["material_requirement_id"]): row["applied_specifications"]
                for row in snapshot["applied_material_defaults"] if row.get("applied_specifications")}
    coverage = {}
    for oid, item in facts.items():
        missing = [material["requirement_id"] for material in item["materials"]
                   if (oid, material["requirement_id"]) not in allocations]
        if parts_report.get("estimation_version") in INVENTORY_VERSIONS:
            if parts_report["estimation_version"] in PHYSICAL_BILL_VERSIONS:
                from use_cases.labor13.demand import presentation
            else:
                from use_cases.labor12.demand import presentation
            coverage[oid] = presentation(parts_report["objects"][oid], item, missing, oid in fallback_objects)
            continue
        issues = item["review_items"]
        checked_parts = parts_report["objects"][oid].get("parts", ()) if parts_report["stage"] == "Parts Check" else ()
        estimates = {}
        estimated_counts = {}
        glass_material = next((m for m in item["materials"] if m["requirement_id"] == GLASS_SET_REQUIREMENT), {})
        glass_set = glass_material.get("finished_glass_set")
        glass_ids = {source["part_id"] for source in glass_material.get("part_sources", ())}
        mirror_sets = {m["requirement_id"]: m["finished_mirror_set"] for m in item["materials"]
                       if "finished_mirror_set" in m}
        for material in item["materials"]:
            stock_default = defaults.get((oid, material["requirement_id"]), {})
            for source in material["part_sources"]:
                dimensions = source.get("measurements", source["dimensions"])
                original = source["dimensions"]
                updated = {axis: value for axis, value in dimensions.items()
                           if _positive(value.get("mm")) and not _positive(original.get(axis, {}).get("mm"))}
                if (dimensions.get("thickness", {}).get("reason") in {
                        _VENEER_THICKNESS_REASON, _PLINTH_REASON, _FRONT_PLYWOOD_REASON}
                        and dimensions["thickness"].get("mm") != original.get("thickness", {}).get("mm")):
                    updated["thickness"] = dimensions["thickness"]
                if (material.get("material_role") == "backing_sheet" and "thickness" in dimensions
                        and original.get("thickness", {}).get("basis") == "construction_assumption"
                        and original["thickness"].get("mm") != dimensions["thickness"]["mm"]):
                    updated["thickness"] = dimensions["thickness"]
                thickness = stock_default.get("thickness_mm", stock_default.get("thickness"))
                selected_front_default = (material.get("material_class") == "front_panels"
                                          and material.get("basis") == "user_selection"
                                          and not _positive(dimensions.get("thickness", {}).get("mm")))
                if _positive(thickness) and (not _positive(original.get("thickness", {}).get("mm"))
                                            or selected_front_default):
                    updated["thickness"] = {"mm": thickness, "basis": "israel_reference_default",
                                             "reason": "Approved catalog default for the missing thickness."}
                if updated:
                    estimates[source["part_id"]] = updated
                if "source_quantity" in source and source["source_quantity"] is None:
                    estimated_counts[source["part_id"]] = 1
        coverage[oid] = {"source_part_count": item["source_part_count"], "issues": issues,
                         "unpriced_requirements": missing,
                         "has_estimated_costs": oid in fallback_objects or bool(estimates or estimated_counts or
                                                                               (glass_set and glass_set["set_price"])
                                                                               or any(package["set_price"] is not None and
                                                                                      package["authority"] == "assumption"
                                                                                      for package in mirror_sets.values())),
                         "has_unresolved_demands": any(value.startswith(f"{oid}:") for value in unresolved),
                         "materials": [
                             {**{key: material.get(key) for key in ("requirement_id", "source_name", "unit", "quantity",
                                                                  "material_role", "family", "specification", "part_sources")},
                              **({key: material[key] for key in ("family", "specification")}
                                 if material.get("geometry_pending") else {}),
                              **({key: material[key] for key in ('family', 'specification', 'part_sources')}
                                 if material.get('family') == 'timber_solid_wood_panel' else {})}
                             for material in item["materials"]
                         ],
                         "blocks": [{key: block[key] for key in ("id", "name", "basis") if key in block}
                                    for block in parts_report["objects"][oid].get("blocks", ()) if "id" in block],
                         "parts": _checked_parts_for_estimate(checked_parts, estimates, estimated_counts, glass_ids),
                         **({"finished_glass_set": glass_set} if glass_set else {}),
                         **({"finished_mirror_sets": mirror_sets} if mirror_sets else {}),
                         "primary_preview_ref": item["primary_preview_ref"]}
    from use_cases.part_coating import wood_lacquer_quote
    if quote := wood_lacquer_quote(catalogs, catalog_context["company_id"]):
        snapshot["wood_lacquer_quote"] = quote
    snapshot["parts_check"] = coverage
    if size_all_sheets:
        # Retain the assumption and its price. A panel still needs a physical
        # layout when its precise material is unresolved.
        panels = {(oid,p.get("part_id")) for oid,obj in parts_report["objects"].items()
                  for p in obj["parts"] if p["role"] in {
                      "unresolved_front","door_front","drawer_front","lift_up_front","fixed_panel",
                      "cabinet_shelf","carcass_top","carcass_bottom","carcass_side","carcass_back"}}
        for line in snapshot["lines"]:
            if (line.get("authority")=="assumption" and line.get("purchase_kind")=="sheet"
                    and ":material:" in line["selection_key"] and line["allocations"]
                    and all(a.get("part_id") and (a["object_id"],a["part_id"]) in panels
                            for a in line["allocations"])):
                line["assumed_panel_layout"] = True
    snapshot["front_panel_groups"] = {oid: item["front_panel_groups"] for oid, item in facts.items()}
    snapshot["front_panel_choices"] = {oid: dict(choices) for oid, choices in (front_panel_choices or {}).items()}
    raw_mdf_parts = {f"{oid}:{part_id}" for oid, item in facts.items()
                     for group in item["front_panel_groups"] if group["choice"] == "mdf"
                     and group.get("source_choice") != "mdf" for part_id in group["part_ids"]}
    for line in snapshot["lines"]:
        for allocation in line.get("allocations", ()):
            from use_cases.material_engine import allocation_part_id
            physical_id = str(allocation["object_id"]) + ":" + str(allocation_part_id(allocation) or "")
            if physical_id in raw_mdf_parts:
                allocation["front_panel_material_choice"] = "mdf"
    snapshot["edge_runs_by_object"] = {oid: item.get("edge_runs", []) for oid, item in facts.items()}
    snapshot["parts_check_source"] = {key: parts_report[key] for key in ("run_id", "estimate_id", "input_ids", "source_audit_sha256",
                                                                        "overlay_revision")
                                      if key in parts_report}
    if any(row["issues"] or row["unpriced_requirements"] or row["has_unresolved_demands"]
           or row["has_estimated_costs"] for row in coverage.values()):
        snapshot["status"] = "needs_review"
        snapshot["reason_codes"].append("cb_parts_review_required")
    calculation = {"composition_version": "cb_parts_material_demand_v1", "facts_by_object": facts}
    if through_layout:
        from use_cases.estimation_labor_v1 import build_sheet_layout, purchase_sheet_counts
        snapshot["object_quantities"] = {oid: float(item["quantity"]) for oid, item in facts.items()}
        layout = build_sheet_layout(parts_report, snapshot, for_purchase=True)
        calculation["sheet_layout"] = layout
        snapshot = settle_material_purchases(snapshot, object_order=material_review_order,
                                             overrides=material_purchase_overrides,
                                             sheet_counts=purchase_sheet_counts(layout, snapshot))
    return dict(calculation, material_plan=snapshot)
