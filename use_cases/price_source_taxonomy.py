"""Bilingual deterministic taxonomy for supplier price-source rows.

This module deliberately knows nothing about supplier identity, H.P. numbers,
issuer OCR or merge candidates. It receives one extracted line and can only
refine its material category, family and literal product attributes.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Mapping

from use_cases.catalog_aliases import PriceSourceAliasContext
from use_cases.material_normalization import (
    IDENTITY_ATTRIBUTE_DEFAULTS,
    canonical_material_display_name,
    normalize_identity_attributes,
)
from use_cases.hardware_product_system_registry import (
    BRAND_NAME_BY_CODE,
    HARDWARE_BRAND_SEEDS,
    PRODUCT_SYSTEM_SEEDS,
)
from use_cases.material_identity_resolution import normalize_material_phrase


@dataclass(frozen=True)
class TaxonomyRule:
    category: str
    family: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class BrandRule:
    """A recognised manufacturer, deliberately scoped to proven categories.

    A brand is preservation evidence, never category evidence.  For example,
    the word ``Blum`` cannot turn unrelated source text into Hardware; it can
    only be retained after ordinary wording already proved a Hardware family.
    """

    brand: str
    categories: tuple[str, ...]
    aliases: tuple[str, ...]


def product_system_for_text(
    text: str,
    *,
    material_family: str,
    catalog_brand: str,
) -> tuple[str, str] | None:
    """Return an exact recognised Hardware Product System and its brand.

    The caller must independently establish the Hardware family first. A
    system is never extracted from a supplier SKU and never supplies a length,
    capacity, price or a physical-model variant.
    """
    requested_brand = str(catalog_brand or "").casefold()
    matches = [
        seed
        for seed in PRODUCT_SYSTEM_SEEDS
        if _SOURCE_FAMILY_BY_CATALOG_FAMILY.get(seed.family_code) == material_family
        and _has_alias(text, seed.aliases)
        and (not requested_brand or BRAND_NAME_BY_CODE[seed.brand_code].casefold() == requested_brand)
    ]
    if not matches:
        return None
    selected = max(matches, key=lambda seed: max(len(alias) for alias in seed.aliases))
    return selected.canonical_name, BRAND_NAME_BY_CODE[selected.brand_code]


# Keep the four product areas represented by the existing catalog categories:
# Wood (sheets, solid timber, supplies and fittings), Metal, Coating and the
# separate Material Jobs lane.  English and Hebrew aliases resolve to exactly
# the same canonical category/family.
MATERIAL_RULES: tuple[TaxonomyRule, ...] = (
    TaxonomyRule("Hardware", "coat hook", (
        "coat hook", "clothes hook", "wardrobe coat hook", "וו תלייה למעילים", "וו תליה למעילים", "וו לבגדים",
    )),
    # Wood, furniture fittings first so a metal hinge never becomes Metal.
    # A push-to-open catch is a closure, never a hinge. Keep it before the
    # broad hinge rule because supplier wording can mention a hinge-compatible
    # door or glass door in the same line.
    TaxonomyRule("Hardware", "door closure", (
        "push-to-open", "push to open", "push latch", "push catch", "touch latch",
        "butterfly latch", "butterfly catch", "פתיחה בלחיצה", "תופסן לחיצה",
        "לחיצה פרפר",
    )),
    # Plinth clips are small hardware components, not drawer runners. The
    # distinct family is retained so the universal hardware-unit rule assigns
    # a piece, while actual rails continue to use a left/right set.
    TaxonomyRule("Hardware", "plinth clip", (
        "plinth clip", "plinth socket", "socle clip", "plinth fitting",
        "toe kick clip", "תופסן סוקל", "תופסן לסוקל", "תופסן סוקל",
        "תופחן סוקל",
    )),
    TaxonomyRule("Hardware", "drawer slide", (
        "drawer slide", "drawer runner", "drawer rail", "undermount", "runner",
        "ball bearing slide", "concealed slide", "soft close slide", "telescopic slide",
        "movento", "tandem", "telescopic runner",
        "מסילת מגירה", "מסילה למגירה", "מסילה תחתית", "מסילה כפולה",
        "מסילה טלסקופית", "מסילה נסתרת", "מסילה כדורים", "מסילות מגירה",
        "מסילות", "מובנטו", "טנדם", "טלסקופית",
    )),
    TaxonomyRule("Hardware", "hinge", (
        "hinge", "hinges", "concealed hinge", "cup hinge", "soft close hinge",
        "piano hinge", "pivot hinge", "ציר", "צירים", "צירי", "ציר ספר",
        "ציר נסתר", "ציר קלפה", "ציר טריקה שקטה",
    )),
    TaxonomyRule("Hardware", "door closure", (
        "door closure", "door closer", "glass door closure", "glass door hinge",
        "glass hinge", "סוגר דלת", "ציר לזכוכית", "ציר דלת זכוכית",
    )),
    TaxonomyRule("Hardware", "mounting plate", (
        "mounting plate", "connector plate", "fixing plate", "hinge plate",
        "mounting bracket", "bracket", "clip", "latch", "shelf support", "shelf pin",
        "shelf hanger", "shelf bracket", "corner bracket", "פלטת חיבור", "פלטת הרכבה",
        "פלטה לציר", "תושבת", "קליפ", "סוגר", "תומך מדף", "מתלה מדף",
        "מתלה ת מדף", "פין מדף", "זוויתן לרהיט",
    )),
    TaxonomyRule("Hardware", "handle", (
        "handle", "knob", "pull", "drawer handle", "cabinet handle", "profile handle",
        "ידית", "ידיות", "כפתור", "כפתורים", "ידית פרופיל",
    )),
    TaxonomyRule("Hardware", "furniture leg", (
        "furniture leg", "cabinet leg", "plinth leg", "adjustable leg", "leveling foot",
        "רגלית", "רגל מתכווננת", "רגל לארון", "רגל מטבח",
    )),
    TaxonomyRule("Hardware", "caster", (
        "caster", "castor", "wheel", "trolley wheel", "גלגל", "גלגלת",
        "גלגל לעגלה", "גלגל לרהיט",
    )),
    TaxonomyRule("Hardware", "plinth profile", (
        "plinth profile", "plinth rail", "toe kick profile", "socle profile",
        "סוקל", "פרופיל סוקל", "פס סוקל",
    )),
    TaxonomyRule("Hardware", "drilling fixture", (
        "drilling fixture", "drilling template", "jig", "דגם קידוח",
        "שבלונת קידוח", "מתקן קידוח",
    )),
    TaxonomyRule("Hardware", "furniture connector", (
        "connector", "cabinet connector", "cam lock", "confirmat", "dowel",
        "bolt", "furniture screw", "minifix", "connector bolt", "cam fitting",
        "מחבר", "מחברי רהיט", "אקסצנטרי", "דיבל", "בורג רהיטים", "מיני פיקס",
    )),
    TaxonomyRule("Hardware", "lift mechanism", (
        "lift mechanism", "flap lift", "stay lift", "gas lift", "gas strut", "gas spring",
        "soft close damper", "magnetic catch", "מנגנון קלפה", "מנגנון הרמה",
        "בוכנת גז", "קפיץ גז", "בולם טריקה", "תופסן מגנטי",
    )),
    # Wood sheets. Twin and Okoume prove plywood, but are attributes, not brands.
    TaxonomyRule("Wood Sheets", "plywood", (
        "plywood", "фанера", "lumber core", "sanded plywood", "blockboard", "marine plywood",
        "לביד", "לבידים", "דיקט", "סנדוויץ", "סנדויץ", "לביד ימי", "לוח לבוד",
        "okume", "okoume", "אוקומה", "אוקמה", "twin", "טווין", "combi", "קומבי",
    )),
    TaxonomyRule("Wood Sheets", "mdf", (
        "mdf", "m.d.f", "m d f", "moisture resistant mdf", "fire retardant mdf",
        # Hebrew invoices and OCR use both the spoken abbreviation and the
        # compact printed form. Dotted and spaced forms cover OCR separating
        # the letters without turning an unrelated Hebrew word into MDF.
        "מדי אף", "אמ די אף", "מדפ", "מ.ד.פ", "מ ד פ", "mdf ירוק", "מדפ ירוק",
    )),
    TaxonomyRule("Wood Sheets", "hdf", (
        "hdf", "high density fibreboard", "high-density fibreboard", "хдф",
    )),
    TaxonomyRule("Wood Sheets", "particleboard", (
        "particleboard", "chipboard", "melamine board", "laminated board", "ldsp",
        "סיבית", "מלמין", "שבבית", "לוח מלמין",
    )),
    TaxonomyRule("Wood Sheets", "hardboard", ("hardboard", "hdf", "מזונית", "הארדבורד")),
    TaxonomyRule("Wood Sheets", "osb", ("osb", "oriented strand board", "או אס בי", "לוח שבבי עץ")),
    TaxonomyRule("Wood Sheets", "laminated panel", (
        "laminated panel", "laminated mdf", "laminated plywood", "formica panel", "פורמייקה",
        "לוח מצופה", "לוח למינציה", "לוח פורמייקה",
    )),
    TaxonomyRule("Glass", "glass", ("glass", "mirror", "זכוכית", "מראה")),
    # Edge wording wins over the polymer substrate. A PVC or ABS edge roll is
    # never a sheet merely because its source description starts with PVC/ABS.
    TaxonomyRule("Wood Supplies", "edge banding", (
        "edge band", "edge banding", "edgeband", "abs edge", "pvc edge",
        "קנט", "קנטים", "פס קנט",
    )),
    TaxonomyRule("Plastics & Composites", "acrylic sheet", (
        "acrylic", "pmma", "plexiglas", "perspex", "acrylite", "optix",
        "פרספקס", "אקריל", "אקריליק", "פלקסיגלס",
    )),
    TaxonomyRule("Plastics & Composites", "abs sheet", (
        "abs", "איי בי אס", "א ב ס",
    )),
    TaxonomyRule("Plastics & Composites", "polycarbonate sheet", (
        "polycarbonate", "palsun", "tuffak", "פוליקרבונט", "פלסן",
    )),
    TaxonomyRule("Plastics & Composites", "petg sheet", (
        "petg", "vivak", "ויוואק",
    )),
    TaxonomyRule("Plastics & Composites", "pvc sheet", (
        "foam pvc", "foamed pvc", "rigid pvc", "palight", "pvc", "פי וי סי", "פלייט",
    )),
    TaxonomyRule("Plastics & Composites", "plastic sheet", (
        "hdpe", "polypropylene", "pp sheet", "ptfe", "hips", "plastic sheet",
        "לוח פלסטיק", "פוליפרופילן", "פוליאתילן",
    )),
    TaxonomyRule("Plastics & Composites", "vinyl film", (
        "vinyl film", "vinyl wrap", "oracal", "orajet", "oraguard",
        "מדבקת ויניל", "יריעת ויניל", "אורקל",
    )),
    TaxonomyRule("Plastics & Composites", "aluminium composite panel", (
        "aluminium composite", "aluminum composite", "acp", "acm", "alucobond",
        "dibond", "alucore", "alucodual", "alubond", "reynobond",
        "אלוקובונד", "דיבונד", "לוח קומפוזיט אלומיניום", "פנל אלומיניום מרוכב",
    )),
    TaxonomyRule("Plastics & Composites", "composite sandwich panel", (
        "sandwich panel", "honeycomb panel", "frp", "carbon fibre laminate",
        "panel sandwich", "פנל סנדוויץ", "לוח סנדוויץ", "לוח מרוכב", "כוורת אלומיניום",
    )),
    TaxonomyRule("Solid Wood", "solid timber", (
        "solid wood", "timber", "lumber", "plank", "board", "beam", "batten", "slat",
        "butcher block", "glulam", "finger joint", "עץ מלא", "קורה", "קורות", "קרש", "קרשים",
        "לוח עץ", "סרגל", "לטה", "לוחות עץ", "בוצ׳ר", "בוצר", "עץ גושני", "קורות מודבקות",
    )),
    TaxonomyRule("Wood Supplies", "veneer", ("veneer", "wood veneer", "פורניר", "שכבת פורניר")),
    # Stone fabricated surfaces. Keep these before generic glass and plastic
    # words: a quartz or porcelain slab is a Stone catalog material, even when
    # a supplier calls it a "surface" or includes a brand-like trade name.
    TaxonomyRule("Stone", "engineered quartz", (
        "engineered quartz", "quartz slab", "quartz surface", "caesarstone",
        "אבן קיסר", "קוורץ", "משטח קוורץ",
    )),
    TaxonomyRule("Stone", "sintered stone", (
        "sintered stone", "ultra compact", "dekton", "neolith", "lapitec",
        "אבן סינטרית", "דקטון", "ניאולית",
    )),
    TaxonomyRule("Stone", "porcelain", (
        "porcelain slab", "ceramic slab", "large format porcelain", "גרניט פורצלן",
        "פורצלן", "לוח קרמיקה",
    )),
    TaxonomyRule("Stone", "solid surface", (
        "solid surface", "corian", "hi-macs", "hanex", "אבן אקרילית", "קוריאן",
    )),
    TaxonomyRule("Stone", "terrazzo", (
        "terrazzo", "agglomerate", "terrazzo slab", "טרצו", "אגלומרט",
    )),
    TaxonomyRule("Stone", "natural stone", (
        "natural stone", "marble", "granite", "quartzite", "travertine", "limestone",
        "onyx", "basalt", "carrara", "stone slab", "שיש", "גרניט", "קוורציט",
        "טרוורטין", "אוניקס", "אבן טבעית",
    )),
    # Metal.
    TaxonomyRule("Metal Profiles", "metal tube", (
        "square tube", "rectangular tube", "round tube", "steel tube", "metal tube", "pipe",
        "צינור", "צינור מרובע", "צינור מלבני", "צינור עגול", "צינור פלדה",
    )),
    TaxonomyRule("Metal Profiles", "metal angle", (
        "steel angle", "metal angle", "angle iron", "l angle", "זווית", "זוויתן", "פרופיל זווית",
    )),
    TaxonomyRule("Metal Profiles", "metal channel", (
        "metal channel", "steel channel", "u channel", "c channel", "תעלה", "פרופיל u", "פרופיל c",
    )),
    TaxonomyRule("Metal Profiles", "metal profile", (
        "metal profile", "aluminium profile", "aluminum profile", "profile", "extrusion",
        "פרופיל", "פרופילי", "פרופיל אלומיניום", "פרופיל מתכת",
    )),
    TaxonomyRule("Metal Sheets", "metal sheet", (
        "sheet metal", "steel sheet", "aluminium sheet", "aluminum sheet", "stainless sheet",
        "steel plate", "aluminium plate", "aluminum plate", "פח", "פחים", "לוח אלומיניום", "פח נירוסטה",
    )),
    TaxonomyRule("Metal Supplies", "metal flat bar", (
        "flat bar", "metal strip", "פס שטוח", "פס מתכת",
    )),
    TaxonomyRule("Metal Supplies", "metal bar", (
        "round bar", "flat bar", "solid bar", "rod", "wire", "rebar", "metal strip",
        "מוט", "פס שטוח", "חוט", "מוט עגול", "ברזל בניין", "פס מתכת",
    )),
    # Coating.
    TaxonomyRule("Paints & Coatings", "powder coating", ("powder coat", "powder coating", "אבקת צבע", "צביעה בתנור")),
    TaxonomyRule("Paints & Coatings", "epoxy coating", ("epoxy paint", "epoxy coating", "אפוקסי", "צבע אפוקסי")),
    TaxonomyRule("Paints & Coatings", "polyurethane coating", ("polyurethane", "pu coating", "פוליאוריתן", "צבע פוליאוריתן")),
    TaxonomyRule("Paints & Coatings", "primer", ("primer", "undercoat", "יסוד", "פריימר", "צבע יסוד")),
    TaxonomyRule("Paints & Coatings", "lacquer", ("lacquer", "varnish", "clear coat", "לכה", "לכות", "לכה שקופה")),
    TaxonomyRule("Paints & Coatings", "paint", ("paint", "colour paint", "acrylic paint", "צבע", "צבעים", "צבע אקרילי")),
    TaxonomyRule("Coating Supplies", "coating material", (
        "stain", "wood stain", "wood filler", "putty", "hardener", "thinner", "sealer", "catalyst",
        "wood oil", "wax", "מרק", "שפכטל", "מדלל", "מקשה", "סילר", "זרז", "בייץ", "שמן עץ", "ווקס",
    )),
)


# The source extractor deals in human-readable family terms. This projection
# carries the same proven fact into the Global registry vocabulary without
# making an unproven catalog link or creating a Global model.
_CATALOG_FAMILY_PROJECTIONS: dict[str, tuple[str, str, str | None]] = {
    "mdf": ("mdf_hdf", "material", "wood"),
    "hdf": ("mdf_hdf", "material", "wood"),
    "laminated panel": ("mdf_hdf", "material", "wood"),
    "plywood": ("plywood", "material", "wood"),
    "particleboard": ("particleboard", "material", "wood"),
    "hardboard": ("fibreboard_hardboard", "material", "wood"),
    "osb": ("osb", "material", "wood"),
    "solid timber": ("timber_solid_wood_panel", "material", "wood"),
    "veneer": ("wood_veneer", "material", "wood"),
    "edge banding": ("edge_banding", "material", "wood"),
    "glass": ("glass", "material", "glass_plastics"),
    "acrylic sheet": ("acrylic_pmma", "material", "glass_plastics"),
    "abs sheet": ("polycarbonate_petg_pvc_abs", "material", "glass_plastics"),
    "polycarbonate sheet": ("polycarbonate_petg_pvc_abs", "material", "glass_plastics"),
    "petg sheet": ("polycarbonate_petg_pvc_abs", "material", "glass_plastics"),
    "pvc sheet": ("polycarbonate_petg_pvc_abs", "material", "glass_plastics"),
    "plastic sheet": ("sheet_plastic", "material", "glass_plastics"),
    "vinyl film": ("vinyl_film", "material", "glass_plastics"),
    "aluminium composite panel": ("aluminium_composite_panel", "material", "glass_plastics"),
    "composite sandwich panel": ("composite_sandwich_panel", "material", "glass_plastics"),
    "natural stone": ("natural_stone_slab", "material", "stone"),
    "engineered quartz": ("engineered_quartz_mineral_hybrid", "material", "stone"),
    "sintered stone": ("sintered_ultra_compact_surface", "material", "stone"),
    "porcelain": ("porcelain_ceramic_slab", "material", "stone"),
    "solid surface": ("solid_surface", "material", "stone"),
    "terrazzo": ("terrazzo_engineered_agglomerate", "material", "stone"),
    "metal tube": ("metal_tube", "material", "metal"),
    "metal angle": ("metal_profile_angle_channel", "material", "metal"),
    "metal channel": ("metal_profile_angle_channel", "material", "metal"),
    "metal profile": ("metal_profile_angle_channel", "material", "metal"),
    "metal sheet": ("sheet_metal", "material", "metal"),
    "metal flat bar": ("metal_flat_bar", "material", "metal"),
    "metal bar": ("metal_round_bar_rod_wire", "material", "metal"),
    "powder coating": ("powder_coating", "material", "coating"),
    "epoxy coating": ("paint_lacquer_stain", "material", "coating"),
    "polyurethane coating": ("paint_lacquer_stain", "material", "coating"),
    "primer": ("primer", "material", "coating"),
    "lacquer": ("paint_lacquer_stain", "material", "coating"),
    "paint": ("paint_lacquer_stain", "material", "coating"),
    "coating material": ("filler_hardener_thinner", "material", "coating"),
    "hinge": ("hardware_hinge", "hardware", None),
    "coat hook": ("hardware_storage_system", "hardware", None),
    "drawer slide": ("hardware_drawer_slide", "hardware", None),
    "drawer system": ("hardware_drawer_system", "hardware", None),
    "door closure": ("hardware_lock_latch", "hardware", None),
    "plinth clip": ("hardware_mounting_part", "hardware", None),
    "mounting plate": ("hardware_mounting_part", "hardware", None),
    "handle": ("hardware_handle", "hardware", None),
    "furniture leg": ("hardware_leg_caster", "hardware", None),
    "caster": ("hardware_leg_caster", "hardware", None),
    "plinth profile": ("hardware_mounting_part", "hardware", None),
    "drilling fixture": ("hardware_mounting_part", "hardware", None),
    "furniture connector": ("hardware_connector", "hardware", None),
    "lift mechanism": ("hardware_lift_system", "hardware", None),
}

_SOURCE_FAMILY_BY_CATALOG_FAMILY = {
    family_code: source_family
    for source_family, (family_code, _entity_role, _department) in _CATALOG_FAMILY_PROJECTIONS.items()
}


def catalog_taxonomy_for_family(material_family: str) -> dict[str, str] | None:
    """Return catalog evidence facts for an already proven source family.

    The result is persisted as source evidence only. It cannot create or link
    a Global model, Israel Listing or Company Catalog item by itself.
    """
    projection = _CATALOG_FAMILY_PROJECTIONS.get(str(material_family or ""))
    if not projection:
        return None
    family_code, entity_role_code, production_department_code = projection
    payload = {
        "family_code": family_code,
        "entity_role_code": entity_role_code,
        "resolution": "deterministic_source_taxonomy_v1",
    }
    if production_department_code:
        payload["production_department_code"] = production_department_code
    return payload


def source_family_for_catalog_family(family_code: str) -> str:
    """Return the Resolver-facing family name for one Global family code.

    Object Facts must classify a purchasable form, not a material grade.  The
    source family is therefore preferred where the source taxonomy has one;
    otherwise the stable Global family code itself is the valid vocabulary.
    """
    normalized = str(family_code or "").strip()
    return _SOURCE_FAMILY_BY_CATALOG_FAMILY.get(normalized, normalized)


# The curated catalogue is deliberately multilingual. Each entry has one
# English canonical display name and recognises Latin spelling, Israeli Hebrew
# transliteration, and only safe OCR variants. It is still not a fuzzy
# proper-name detector: an unknown name is preserved as candidate evidence,
# rather than being silently lost or permitted to select a material category.
#
# Israeli distributors are not listed merely because they sell a brand. These
# are product manufacturers or product-system brands. A supplier name belongs
# to supplier matching, not material identity.
_HARDWARE_BRAND_RULES: tuple[BrandRule, ...] = tuple(
    BrandRule(seed.canonical_name, ("Hardware",), seed.aliases)
    for seed in HARDWARE_BRAND_SEEDS
)


BRAND_RULES: tuple[BrandRule, ...] = (
    # Hardware and furniture fittings. Product vocabulary comes from the
    # Global registry above, so Hebrew and OCR aliases cannot drift from the
    # Global Brand records seeded into the database.
    *_HARDWARE_BRAND_RULES,
    # Wood sheet manufacturers. Hebrew names are input aliases, not display.
    BrandRule("EGGER", ("Wood Sheets",), ("egger", "אגר")),
    BrandRule("Kronospan", ("Wood Sheets",), ("kronospan", "קרונוספן")),
    BrandRule("Finsa", ("Wood Sheets",), ("finsa", "פינסה")),
    BrandRule("SWISS KRONO", ("Wood Sheets",), ("swiss krono", "swisskrono", "סוויס קרונו", "שוויץ קרונו")),
    BrandRule("Pfleiderer", ("Wood Sheets",), ("pfleiderer", "פפליידרר", "פליידרר")),
    BrandRule("Kaindl", ("Wood Sheets",), ("kaindl", "קאינדל")),
    BrandRule("Sonae Arauco", ("Wood Sheets",), ("sonae arauco", "סונאה אראוקו")),
    BrandRule("Arauco", ("Wood Sheets",), ("arauco", "אראוקו")),
    BrandRule("Unilin", ("Wood Sheets",), ("unilin", "יונילין")),
    BrandRule("Kastamonu", ("Wood Sheets",), ("kastamonu", "קסטמונו")),
    # Edge systems are branded wood supplies, rather than sheet manufacturers.
    BrandRule("REHAU", ("Wood Supplies",), ("rehau", "רהאו")),
    BrandRule("Döllken", ("Wood Supplies",), ("dollken", "döllken", "דולקן")),
    BrandRule("Ostermann", ("Wood Supplies",), ("ostermann", "אוסטרמן")),
    # Metals. AISI is deliberately not here: it is a grade, not a brand.
    BrandRule("Outokumpu", ("Metal Sheets", "Metal Profiles"), ("outokumpu", "אאוטוקומפו")),
    BrandRule("SSAB", ("Metal Sheets", "Metal Profiles"), ("ssab",)),
    BrandRule("ArcelorMittal", ("Metal Sheets", "Metal Profiles"), ("arcelormittal", "ארסלור מיטאל")),
    BrandRule("Novelis", ("Metal Sheets", "Metal Profiles"), ("novelis", "נובליס")),
    BrandRule("Hydro", ("Metal Sheets", "Metal Profiles"), ("norsk hydro", "hydro aluminium", "הידרו")),
    BrandRule("Aluprof", ("Metal Profiles",), ("aluprof", "אלופרוף")),
    BrandRule("Schüco", ("Metal Profiles",), ("schuco", "schüco", "שוקו")),
    BrandRule("Klil", ("Metal Profiles",), ("klil", "קליל")),
    # Flat and architectural glass.
    BrandRule("Guardian", ("Glass",), ("guardian", "גרדיאן")),
    BrandRule("Pilkington", ("Glass",), ("pilkington", "פילקינגטון")),
    BrandRule("AGC", ("Glass",), ("agc",)),
    BrandRule("Saint-Gobain", ("Glass",), ("saint gobain", "saint-gobain", "סנט גוביין")),
    BrandRule("Şişecam", ("Glass",), ("sisecam", "şişecam", "שישקאם")),
    # Coating manufacturers, including durable Israeli paint brands.
    BrandRule("Sayerlack", ("Paints & Coatings", "Coating Supplies"), ("sayerlack", "סיירלאק")),
    BrandRule("Milesi", ("Paints & Coatings", "Coating Supplies"), ("milesi", "מילזי", "מילסי")),
    BrandRule("Renner", ("Paints & Coatings", "Coating Supplies"), ("renner", "רנר")),
    BrandRule("Sirca", ("Paints & Coatings", "Coating Supplies"), ("sirca", "סירקה")),
    BrandRule("ICA", ("Paints & Coatings", "Coating Supplies"), ("ica",)),
    BrandRule("Sherwin-Williams", ("Paints & Coatings", "Coating Supplies"), ("sherwin williams", "sherwin-williams", "שרווין וויליאמס")),
    BrandRule("AkzoNobel", ("Paints & Coatings", "Coating Supplies"), ("akzonobel", "akzo nobel", "אקזו נובל")),
    BrandRule("Tambour", ("Paints & Coatings", "Coating Supplies"), ("tambour", "טמבור")),
    BrandRule("Nirlat", ("Paints & Coatings", "Coating Supplies"), ("nirlat", "נירלט")),
    # Plastics, films and composite panels. The first three are particularly
    # relevant in Israel because Palram manufactures these material families
    # locally; each product brand remains distinct when printed on a source.
    BrandRule("Palram", ("Plastics & Composites",), ("palram", "פלרם")),
    BrandRule("PALSUN", ("Plastics & Composites",), ("palsun", "פלסן")),
    BrandRule("PALIGHT", ("Plastics & Composites",), ("palight", "פלייט")),
    BrandRule("PALCLEAR", ("Plastics & Composites",), ("palclear", "פלקר")),
    BrandRule("PALGLAS", ("Plastics & Composites",), ("palglas", "פלגלס")),
    BrandRule("PLEXIGLAS", ("Plastics & Composites",), ("plexiglas", "פרספקס", "פלקסיגלס")),
    BrandRule("Perspex", ("Plastics & Composites",), ("perspex",)),
    BrandRule("ACRYLITE", ("Plastics & Composites",), ("acrylite",)),
    BrandRule("PLASKOLITE", ("Plastics & Composites",), ("plaskolite",)),
    BrandRule("OPTIX", ("Plastics & Composites",), ("optix",)),
    BrandRule("TUFFAK", ("Plastics & Composites",), ("tuffak",)),
    BrandRule("VIVAK", ("Plastics & Composites",), ("vivak", "ויוואק")),
    BrandRule("VYCOM", ("Plastics & Composites",), ("vycom",)),
    BrandRule("ORAFOL", ("Plastics & Composites",), ("orafol", "אורפול")),
    BrandRule("ORACAL", ("Plastics & Composites",), ("oracal", "oracle", "אורקל")),
    BrandRule("ORAJET", ("Plastics & Composites",), ("orajet", "אוראג'ט")),
    BrandRule("ORAGUARD", ("Plastics & Composites",), ("oraguard", "אוראגארד")),
    BrandRule("ALUCOBOND", ("Plastics & Composites",), ("alucobond", "אלוקובונד")),
    BrandRule("DIBOND", ("Plastics & Composites",), ("dibond", "דיבונד")),
    BrandRule("ALUCORE", ("Plastics & Composites",), ("alucore", "אלוקור")),
    BrandRule("ALUCODUAL", ("Plastics & Composites",), ("alucodual", "אלוקודואל")),
    BrandRule("ALUBOND", ("Plastics & Composites",), ("alubond", "אלובונד")),
    BrandRule("Reynobond", ("Plastics & Composites",), ("reynobond", "ריינובונד")),
)


ATTRIBUTE_RULES: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "substrate": (
        ("plywood", ("plywood", "לביד", "דיקט", "סנדוויץ", "סנדויץ")),
        ("mdf", ("mdf", "m.d.f", "m d f", "מדי אף", "אמ די אף", "מדפ", "מ.ד.פ", "מ ד פ")),
        ("particleboard", ("particleboard", "chipboard", "סיבית", "שבבית")),
        ("hdf", ("hdf", "hardboard", "מזונית", "הארדבורד")),
        ("osb", ("osb", "oriented strand board", "או אס בי")),
    ),
    "species": (
        ("okoume", ("okume", "okoume", "אוקומה", "אוקמה")),
        ("birch", ("birch", "בירץ", "ליבנה")),
        ("pine", ("pine", "אורן")),
        ("oak", ("oak", "אלון")),
        ("poplar", ("poplar", "צפצפה")),
        ("beech", ("beech", "בוק", "אשור")),
        ("ash", ("ash", "מילה")),
        ("maple", ("maple", "מייפל")),
        ("walnut", ("walnut", "אגוז")),
        ("spruce", ("spruce", "אשוחית")),
        ("fir", ("fir", "אשוח")),
        ("cedar", ("cedar", "ארז")),
        ("teak", ("teak", "טיק")),
        ("acacia", ("acacia", "שיטה")),
        ("mahogany", ("mahogany", "מהגוני")),
        ("bamboo", ("bamboo", "במבוק")),
        ("cherry", ("cherry", "דובדבן")),
        ("olive", ("olive", "זית")),
        ("eucalyptus", ("eucalyptus", "אקליפטוס")),
    ),
    "construction": (
        ("perforated", ("perforated", "perforation", "מחורר", "מנוקב")),
    ),
    # These names are preserved in the private company catalog, because a
    # supplier can price them differently. They are not separate estimation
    # classes: the sheet resolver maps each one to generic raw plywood.
    "plywood_variant": (
        ("twin", ("twin", "טווין")),
        ("combi", ("combi", "קומבי")),
    ),
    "finish": (
        ("glossy", ("high gloss", "glossy", "gloss", "מבריק")),
        ("matte", ("matte", "matt", "מט")),
        ("rough", ("rough", "textured", "texture", "מחוספס", "טקסטור")),
        ("sanded", ("sanded", "sanding", "שיוף", "משויף")),
        ("polished", ("polished", "polish", "מלוטש")),
        ("mirror", ("mirror", "mirrored", "מראה")),
        ("brushed", ("brushed", "brush finish", "מברש", "מוברש")),
        ("natural", ("natural", "טבעי", "טבעית")),
    ),
    "coating": (
        ("melamine", ("melamine", "מלמין")),
        ("laminated", ("laminated", "laminate", "למינציה", "מצופה")),
        ("formica", ("formica", "פורמייקה", "פורמיקה")),
        ("veneer", ("veneer", "פורניר")),
        ("polymer", ("polymer", "פולימר")),
    ),
    "colour": (
        ("white", ("white", "לבן", "לבנה")),
        ("black", ("black", "שחור", "שחורה")),
        ("grey", ("grey", "gray", "אפור", "אפורה")),
        ("green", ("green", "ירוק", "ירוקה")),
        ("red", ("red", "אדום", "אדומה")),
        ("blue", ("blue", "כחול", "כחולה")),
        ("brown", ("brown", "חום", "חומה")),
        ("beige", ("beige", "בז׳", "בז")),
    ),
    "grade": (
        ("stainless", ("stainless", "נירוסטה", "נירוסט")),
        ("galvanized", ("galvanized", "zinc coated", "מגולוון", "מגלוון")),
        ("treated", ("treated", "impregnated", "מטופל", "מחוטא")),
        ("moisture-resistant", ("moisture resistant", "water resistant", "mr mdf", "דוחה לחות", "עמיד לחות")),
        ("fire-retardant", ("fire retardant", "fire resistant", "fr mdf", "מעכב בעירה", "חסין אש")),
        ("marine", ("marine plywood", "marine grade", "לביד ימי")),
        ("kiln-dried", ("kiln dried", "dried", "יבש", "מיובש")),
        ("rough-sawn", ("rough sawn", "unplaned", "לא מוקצע", "מנוסר")),
        ("planed", ("planed", "מוקצע")),
        ("aluminium", ("aluminium", "aluminum", "אלומיניום")),
        ("carbon-steel", ("carbon steel", "mild steel", "פלדה", "ברזל")),
        ("brass", ("brass", "פליז")),
        ("bronze", ("bronze", "ברונזה")),
        ("copper", ("copper", "נחושת")),
    ),
}

_IDENTITY_ATTRIBUTE_DEFAULTS = IDENTITY_ATTRIBUTE_DEFAULTS


def _literal_sheet_dimensions(text: str) -> tuple[int, int]:
    """Return only dimensions actually written in the source line.

    Some Israeli invoices use ``2* 3100`` or ``1* 3100`` beside sheet names.
    The star is a sheet notation, not a second dimension. A second side is
    accepted only from an explicit ``x`` or ``×`` separator. Otherwise retain
    the single proven span and never invent a square 3100×3100 sheet.
    """
    explicit_pair = re.search(
        r"(?<!\d)([1-5]\d{3})\s*(?:x|×)\s*([1-5]\d{3})(?!\d)",
        text,
        flags=re.IGNORECASE,
    )
    if explicit_pair:
        return int(explicit_pair.group(1)), int(explicit_pair.group(2))
    spans = [
        int(value)
        for value in re.findall(r"(?<!\d)([1-5]\d{3})(?!\d)", text)
    ]
    return (0, spans[0]) if spans else (0, 0)


JOB_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("supplier_cut_and_edge_banding", (
        "cut and edge", "cutting and edge", "cut + edge", "cutting + edge",
        "חיתוך וקנט", "חיתוך וקנטים", "חיתוך + קנט", "חיתוך + קנטים",
        "פס חיתוך וקנט", "פס חיתוך + קנט",
    )),
    ("edge_banding", ("edge band", "edge banding", "edgeband", "קנט", "קנטים")),
    ("cnc_vertical_drilling", ("drilling", "drill", "קידוח")),
    ("cnc_grooving", ("groove", "dado", "חריץ")),
    ("cnc_router_profile_cutting", ("router", "כרסום")),
    ("cnc_router_profile_cutting", ("cnc cutting", "cnc routing", "cnc machining", "עיבוד cnc", "כרסום cnc")),
    ("panel_saw_cutting", ("cutting", "panel saw", "חיתוך", "ניסור")),
    ("carcass_assembly", ("assembly", "הרכבה", "הרכבת", "הרכב")),
    ("solid_wood_jointing_planing", ("planing service", "wood planing", "הקצעה")),
    ("veneer_lamination", ("veneer pressing", "veneer press", "כבישת פורניר", "הדבקת פורניר")),
    ("metal_profile_cutting", ("metal profile cutting", "tube cutting", "profile cutting", "חיתוך פרופיל", "חיתוך צינור")),
    ("sheet_laser_cutting", ("laser cutting", "laser cut", "חיתוך לייזר")),
    ("sheet_shearing", ("sheet shearing", "guillotine cutting", "חיתוך גיליוטינה")),
    ("metal_drilling", ("metal drilling", "קידוח מתכת")),
    ("metal_milling", ("metal milling", "כרסום מתכת")),
    ("metal_punching", ("metal punching", "ניקוב מתכת")),
    ("sheet_metal_bending", ("sheet bending", "press brake", "כיפוף פח")),
    ("metal_profile_bending", ("profile bending", "tube bending", "כיפוף פרופיל", "כיפוף צינור")),
    ("mig_mag_welding", ("mig welding", "mag welding", "mig mag", "רתכת mig", "ריתוך mig")),
    ("tig_welding", ("tig welding", "רתכת tig", "ריתוך tig")),
    ("metal_grinding", ("metal grinding", "grinding weld", "השחזת מתכת", "ליטוש ריתוך")),
    ("metal_polishing", ("metal polishing", "polishing metal", "ליטוש מתכת")),
    ("metal_assembly", ("metal assembly", "הרכבת מתכת")),
    ("glass_cutting", ("glass cutting", "mirror cutting", "חיתוך זכוכית", "חיתוך מראה")),
    ("glass_edge_processing", ("glass polishing", "glass edge", "ליטוש זכוכית", "עיבוד קצה זכוכית")),
    ("glass_drilling", ("glass drilling", "קידוח זכוכית")),
    ("glass_tempering", ("glass tempering", "חיסום זכוכית")),
    ("finish_surface_preparation", ("surface preparation", "finish preparation", "הכנה לצבע", "הכנת שטח")),
    ("wood_staining", ("wood staining", "staining service", "ביצוע בייץ", "צביעת בייץ")),
    ("wood_priming", ("wood priming", "priming service", "צביעת יסוד")),
    ("wood_lacquering", ("wood lacquering", "lacquering service", "צביעת לכה")),
    ("wet_spray_painting", ("spray painting", "wet painting", "צביעה רטובה", "צביעה בהתזה")),
    ("powder_coating_application", ("powder coating service", "powder painting", "צביעה באבקה", "צביעה בתנור")),
    ("wet_spray_painting", ("spray booth", "spray lacquer", "צביעה בהתזה", "צביעה באקדח")),
)

# These phrases are unambiguously paid work even when the commercial model
# calls the line a material. They are intentionally narrower than JOB_RULES:
# a bare "edge band" can still be an edge-band roll and must remain a material.
FORCED_OPERATION_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("supplier_cut_and_edge_banding", JOB_RULES[0][1]),
    ("edge_banding", (
        "edge banding service", "edge-banding service", "edge banding application",
        "הדבקת קנט", "הדבקת קנטים", "עבודת קנט", "עבודת קנטים",
    )),
    ("cnc_vertical_drilling", ("drilling service", "drilling work", "עבודת קידוח", "שירות קידוח")),
    ("cnc_grooving", ("grooving service", "grooving work", "עבודת חריץ", "שירות חריץ")),
    ("cnc_router_profile_cutting", ("router service", "routing service", "עבודת כרסום", "שירות כרסום")),
    ("cnc_router_profile_cutting", ("cnc cutting service", "cnc routing service", "עיבוד cnc", "שירות cnc")),
    ("carcass_assembly", ("assembly service", "assembly work", "עבודת הרכבה", "שירות הרכבה")),
    ("solid_wood_jointing_planing", ("planing service", "wood planing service", "עבודת הקצעה", "שירות הקצעה")),
    ("veneer_lamination", ("veneer pressing service", "עבודת הדבקת פורניר", "שירות כבישת פורניר")),
    ("metal_profile_cutting", ("metal profile cutting service", "tube cutting service", "עבודת חיתוך פרופיל", "שירות חיתוך צינור")),
    ("sheet_laser_cutting", ("laser cutting service", "laser cutting work", "עבודת חיתוך לייזר", "שירות חיתוך לייזר")),
    ("sheet_shearing", ("sheet shearing service", "guillotine cutting service", "עבודת חיתוך גיליוטינה")),
    ("metal_drilling", ("metal drilling service", "עבודת קידוח מתכת", "שירות קידוח מתכת")),
    ("metal_milling", ("metal milling service", "עבודת כרסום מתכת", "שירות כרסום מתכת")),
    ("metal_punching", ("metal punching service", "עבודת ניקוב מתכת", "שירות ניקוב מתכת")),
    ("sheet_metal_bending", ("sheet bending service", "press brake service", "עבודת כיפוף פח", "שירות כיפוף פח")),
    ("metal_profile_bending", ("profile bending service", "tube bending service", "עבודת כיפוף פרופיל", "שירות כיפוף צינור")),
    ("mig_mag_welding", ("mig welding service", "mag welding service", "עבודת ריתוך mig", "שירות ריתוך mig")),
    ("tig_welding", ("tig welding service", "עבודת ריתוך tig", "שירות ריתוך tig")),
    ("metal_grinding", ("metal grinding service", "עבודת השחזת מתכת", "שירות ליטוש ריתוך")),
    ("metal_polishing", ("metal polishing service", "עבודת ליטוש מתכת", "שירות ליטוש מתכת")),
    ("metal_assembly", ("metal assembly service", "עבודת הרכבת מתכת", "שירות הרכבת מתכת")),
    ("glass_cutting", ("glass cutting service", "mirror cutting service", "עבודת חיתוך זכוכית", "שירות חיתוך זכוכית")),
    ("glass_edge_processing", ("glass edge processing service", "עבודת ליטוש זכוכית", "שירות עיבוד זכוכית")),
    ("glass_drilling", ("glass drilling service", "עבודת קידוח זכוכית", "שירות קידוח זכוכית")),
    ("glass_tempering", ("glass tempering service", "עבודת חיסום זכוכית", "שירות חיסום זכוכית")),
    ("finish_surface_preparation", ("surface preparation service", "עבודת הכנה לצבע", "שירות הכנת שטח")),
    ("wood_staining", ("wood staining service", "עבודת בייץ", "שירות צביעת בייץ")),
    ("wood_priming", ("wood priming service", "עבודת צביעת יסוד", "שירות צביעת יסוד")),
    ("wood_lacquering", ("wood lacquering service", "עבודת צביעת לכה", "שירות צביעת לכה")),
    ("wet_spray_painting", ("spray painting service", "wet painting service", "עבודת צביעה רטובה", "שירות צביעה בהתזה")),
    ("powder_coating_application", ("powder coating service", "powder painting service", "עבודת צביעה באבקה", "שירות צביעה בתנור")),
)


def source_row_text(row: Mapping[str, Any]) -> str:
    # Taxonomy is grounded in source wording. A model-supplied family from a
    # previous pass must not create a false species/category proof.
    return " ".join(
        str(value or "")
        for value in (
            row.get("raw_description") or row.get("normalized_name") or "",
            # Structured workbook columns are literal row evidence. They are
            # transient processing context, not a replacement for the source
            # description shown to the user or a model-produced attribute.
            row.get("_source_table_evidence") or "",
        )
    ).casefold()


_HEBREW_FINAL_FORMS = str.maketrans({
    "ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ",
})
_TAXONOMY_NOISE_RE = re.compile(r"[\u0591-\u05c7'\"׳״`.,;:/\\|()[\]{}+=*_\-]+")
_TAXONOMY_CONNECTORS = {"and", "plus", "with", "ו"}
_OCR_NEAR_COLLISIONS = frozenset({frozenset({"glass", "gloss"})})


def _canonical_taxonomy_text(value: object) -> str:
    """Make literal Hebrew and English evidence comparable without translation.

    Invoice OCR varies punctuation, niqqud, Hebrew final forms and the joined
    conjunction ``ו``. Normalising those forms is deterministic evidence
    handling, unlike guessing a category from an unrelated brand name.
    """
    text = str(value or "").casefold().translate(_HEBREW_FINAL_FORMS)
    text = _TAXONOMY_NOISE_RE.sub(" ", text)
    return " ".join(text.split())


def _without_hebrew_conjunction(token: str) -> str:
    return token[1:] if len(token) > 2 and token.startswith("ו") else token


def _edit_distance_at_most_one(left: str, right: str) -> bool:
    """Return whether two short OCR tokens differ by at most one edit."""
    if left == right:
        return True
    if abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        mismatches = sum(a != b for a, b in zip(left, right))
        return mismatches <= 1
    shorter, longer = (left, right) if len(left) < len(right) else (right, left)
    index = 0
    while index < len(shorter) and shorter[index] == longer[index]:
        index += 1
    return shorter[index:] == longer[index + 1:]


def _compound_alias_matches(text: str, alias: str) -> bool:
    """Allow one OCR typo only when a phrase has multiple corroborating words."""
    alias_tokens = [
        token for token in _canonical_taxonomy_text(alias).split()
        if token not in _TAXONOMY_CONNECTORS
    ]
    if len(alias_tokens) < 2:
        return False
    text_tokens = [
        _without_hebrew_conjunction(token)
        for token in _canonical_taxonomy_text(text).split()
    ]
    for alias_token in alias_tokens:
        candidate_tokens = [token for token in text_tokens if token == alias_token]
        if candidate_tokens:
            continue
        # A one-character OCR error in a short Hebrew root is acceptable only
        # because another independent word in the same compound phrase must
        # match too. Single-word aliases never use this fallback.
        if not any(
            len(alias_token) >= 3
            and frozenset({token, alias_token}) not in _OCR_NEAR_COLLISIONS
            and _edit_distance_at_most_one(token, alias_token)
            for token in text_tokens
        ):
            return False
    return True


def _has_alias(text: str, aliases: tuple[str, ...]) -> bool:
    canonical_text = _canonical_taxonomy_text(text)
    for alias in aliases:
        canonical_alias = _canonical_taxonomy_text(alias)
        # A taxonomy token must not match inside another word. In particular,
        # ``stain`` in ``stainless`` is not coating evidence.
        if canonical_alias and re.search(
            rf"(?<!\w){re.escape(canonical_alias)}(?!\w)", canonical_text,
            flags=re.UNICODE,
        ):
            return True
        if _compound_alias_matches(canonical_text, canonical_alias):
            return True
    return False


_DRAWER_SYSTEM_RULE = TaxonomyRule("Hardware", "drawer system", (
    "drawer system", "drawer box", "metal drawer box", "drawer side",
    "merivobox", "legrabox", "tandembox", "metabox", "lineabox",
    "avantech", "arcitech", "innotech", "matrix drawer", "tekform",
    "vertex drawer", "pure-box", "magic-star", "מריבובוקס", "מריבוקס", "מריובוקס",
    "לגרבוקס", "טנדמבוקס", "מטאבוקס", "מגירת מתכת", "דופן מגירה",
    "פרופיל חזית לפנימית",
))


def _has_exact_alias(text: str, aliases: tuple[str, ...]) -> bool:
    canonical_text = _canonical_taxonomy_text(text)
    return any(
        canonical_alias and re.search(
            rf"(?<!\w){re.escape(canonical_alias)}(?!\w)", canonical_text,
            flags=re.UNICODE,
        )
        for alias in aliases
        for canonical_alias in (_canonical_taxonomy_text(alias),)
    )


def _shared_family_rule_for_text(
    text: str,
    *,
    alias_context: PriceSourceAliasContext | None,
) -> TaxonomyRule | None:
    """Use catalog aliases only after the established source taxonomy misses.

    This is deliberately exact.  A spreadsheet header such as ``Line total``
    plus a dimension separator ``x`` must never be able to select a Product
    System or replace a material Family.
    """
    if alias_context is None:
        return None
    canonical_text = _canonical_taxonomy_text(text)
    matches: list[tuple[int, str]] = []
    for family_code, aliases in alias_context.family_aliases.items():
        if family_code in alias_context.ambiguous_family_aliases:
            continue
        for alias in aliases:
            canonical_alias = _canonical_taxonomy_text(alias)
            alias_tokens = tuple(token for token in canonical_alias.split() if len(token) > 1)
            exact_phrase = _has_exact_alias(text, (alias,))
            same_tokens = (
                len(alias_tokens) > 1
                and all(
                    re.search(rf"(?<!\w){re.escape(token)}(?!\w)", canonical_text)
                    for token in alias_tokens
                )
            )
            if exact_phrase or same_tokens:
                matches.append((len(_canonical_taxonomy_text(alias)), family_code))
    if not matches:
        return None
    _length, family_code = max(matches)
    category = str(alias_context.family_categories.get(family_code) or "Other")
    return TaxonomyRule(
        category=category,
        family=source_family_for_catalog_family(family_code),
        aliases=(),
    )


def material_rule_for_text(
    text: str,
    *,
    alias_context: PriceSourceAliasContext | None = None,
) -> TaxonomyRule | None:
    # Product-system words are long and OCR-prone. Unlike broad family words,
    # they must match literally here: ``Mario Box`` cannot become MERIVOBOX.
    # Exact recognised systems are still classified before raw "glass" or
    # "profile" wording takes the line into a material department.
    if _has_exact_alias(text, _DRAWER_SYSTEM_RULE.aliases):
        return _DRAWER_SYSTEM_RULE
    # Supplier spreadsheets regularly call a glued solid-wood sheet a
    # ``solid oak panel`` (or the equivalent species), not "solid wood".
    # ``panel`` alone is far too broad: MDF, plywood and composite panels must
    # keep their own rules.  Promote it only when the source literally proves
    # both solid construction and a known timber species.
    canonical_text = _canonical_taxonomy_text(text)
    has_solid_panel = bool(re.search(r"(?<!\\w)solid(?!\\w).*?(?<!\\w)panel(?!\\w)", canonical_text))
    has_known_species = any(
        _has_alias(text, aliases)
        for _species, aliases in ATTRIBUTE_RULES["species"]
    )
    if has_solid_panel and has_known_species:
        return next(rule for rule in MATERIAL_RULES if rule.family == "solid timber")
    static_rule = next((rule for rule in MATERIAL_RULES if _has_alias(text, rule.aliases)), None)
    return static_rule or _shared_family_rule_for_text(text, alias_context=alias_context)


def brand_for_text(text: str, *, category: str) -> str:
    """Return a curated brand only after the material category is proven."""
    return next(
        (
            rule.brand for rule in BRAND_RULES
            if category in rule.categories and _has_alias(text, rule.aliases)
        ),
        "",
    )


_BRAND_CANDIDATE_NOISE = frozenset({
    "abs", "aluminium", "aluminum", "assembly", "black", "blue", "box", "carbon", "closure", "edge",
    "door", "drawer", "front", "glass", "grey", "high", "hinge", "internal",
    "large", "left", "mdf", "metal", "okoume", "particleboard", "plywood",
    "gas", "polyurethane", "powder", "profile", "pvc", "pure", "right", "sheet", "small",
    "solid", "stainless", "steel", "twin", "white", "wood", "natural",
})


def _brand_candidate_from_text(text: str) -> str:
    """Keep an unlisted Latin proper-name candidate without classifying by it.

    The catalog is deliberately incomplete. A final two-word title-cased or
    uppercase run such as ``Mario Box`` is useful brand evidence, while
    ordinary title-cased product prose such as ``Glass Door`` is not. The
    candidate remains low-confidence metadata and never changes a category.
    """
    tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9-]*\b", str(text or ""))
    runs: list[list[str]] = []
    current: list[str] = []
    for token in tokens:
        is_proper = (
            (len(token) > 1 and token.isupper())
            or (len(token) > 1 and token[0].isupper())
        )
        if is_proper:
            current.append(token)
            continue
        if current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    for run in reversed(runs):
        for index, token in enumerate(run):
            # Product codes are SKU evidence, not a candidate manufacturer.
            # Keeping one in the identity would recreate the same material
            # merely because an invoice has an unknown stock code.
            if any(character.isdigit() for character in token):
                continue
            if token.casefold() in _BRAND_CANDIDATE_NOISE:
                continue
            candidate = run[index:index + 2]
            return " ".join(candidate)
    return ""


def _explicit_technical_grade(text: str) -> str:
    """Extract standards and alloy grades, never treating them as brands."""
    match = re.search(
        r"\b(?:aisi\s*[- ]?)?(?:304l?|316l?|201|430|s[0-9]{3}|st\s*[- ]?37|"
        r"al\s*[- ]?(?:6061|6063|5083))\b",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    if not match:
        return ""
    value = match.group(0).upper().replace("-", " ")
    if value.startswith("AISI"):
        digits = re.sub(r"\D", "", value)
        return f"AISI {digits}" if digits else ""
    return re.sub(r"\s+", "", value)


def _explicit_profile_primary_attribute(text: str) -> str:
    """Use an explicit profile section as the primary display attribute."""
    match = re.search(
        r"(?<!\d)(\d{1,3}(?:\.\d+)?)\s*(?:x|×)\s*(\d{1,3}(?:\.\d+)?)\s*(?:mm|מ[\"״']?מ)?",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    if not match:
        return ""
    return f"{match.group(1)}×{match.group(2)} mm"


def _decimal_label(value: float) -> str:
    return str(int(value)) if value.is_integer() else str(value)


def _metal_type_for_text(text: str) -> str:
    """Return only a literally proven, price-bearing base metal or alloy."""
    value = _canonical_taxonomy_text(text)
    grade = _explicit_technical_grade(text)
    if "stainless" in value or "נירוסט" in value:
        return f"stainless steel {grade}" if grade else "stainless steel"
    # 201, 304, 304L, 316 and 430 are stainless designations in the metal
    # supplier vocabulary. On a line already proven as sheet/profile stock,
    # they are sufficient evidence of the base metal, not a model number.
    if grade in {"201", "304", "304L", "316", "316L", "430"}:
        return f"stainless steel {grade}"
    if any(marker in value for marker in ("aluminium", "aluminum", "אלומיניום")):
        return f"aluminium {grade}" if grade else "aluminium"
    if any(marker in value for marker in ("brass", "פליז")):
        return "brass"
    if any(marker in value for marker in ("bronze", "ברונזה")):
        return "bronze"
    if any(marker in value for marker in ("copper", "נחושת")):
        return "copper"
    if any(marker in value for marker in ("mild steel", "carbon steel", "steel", "פלדה", "ברזל")):
        return "carbon steel"
    return ""


def _metric_dimension(value: str, unit: str | None) -> float:
    parsed = float(value)
    normalized_unit = str(unit or "mm").casefold()
    return parsed * 10 if normalized_unit in {"cm", 'ס"מ', "ס׳מ", "ס״מ", "סמ"} else parsed


def _profile_dimensions(text: str) -> tuple[float, float, float]:
    """Read ``section × section × wall`` only when it is printed as one run."""
    match = re.search(
        r"(?<!\d)(\d{1,3}(?:\.\d+)?)\s*(?:x|×)\s*"
        r"(\d{1,3}(?:\.\d+)?)\s*(?:x|×)\s*"
        r"(\d{1,2}(?:\.\d+)?)\s*(mm|m\.?m\.?|cm|ס[\"״']?מ)?(?!\w)",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    if not match:
        return 0, 0, 0
    unit = match.group(4)
    return (
        _metric_dimension(match.group(1), unit),
        _metric_dimension(match.group(2), unit),
        _metric_dimension(match.group(3), unit),
    )


def _profile_section_dimensions(text: str) -> tuple[float, float]:
    """Read an explicit two-sided hollow-profile section.

    A source seldom states the furniture-grade wall thickness. ``20 × 20``
    still proves the square section and must not be discarded merely because
    the trailing ``× 1.5`` is absent.
    """
    match = re.search(
        r"(?<!\d)(\d{1,3}(?:\.\d+)?)\s*(?:x|×)\s*"
        r"(\d{1,3}(?:\.\d+)?)\s*(mm|m\.?m\.?|cm|ס[\"״']?מ)?(?!\s*(?:x|×))",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    if not match:
        return 0, 0
    unit = match.group(3)
    return (
        _metric_dimension(match.group(1), unit),
        _metric_dimension(match.group(2), unit),
    )


def _round_tube_dimensions(text: str) -> tuple[float, float]:
    value = str(text or "")
    match = re.search(
        r"(?:round\s+tube|round\s+pipe|צינור\s+עגול)[^\d]{0,32}"
        r"(\d{1,3}(?:\.\d+)?)\s*(mm|m\.?m\.?|cm|ס[\"״']?מ)?\s*(?:x|×)\s*"
        r"(\d{1,2}(?:\.\d+)?)\s*(mm|m\.?m\.?|cm|ס[\"״']?מ)?",
        value,
        flags=re.IGNORECASE,
    )
    if not match:
        return 0, 0
    return (
        _metric_dimension(match.group(1), match.group(2)),
        _metric_dimension(match.group(3), match.group(4) or match.group(2)),
    )


def _edge_banding_dimensions(text: str) -> tuple[float, float]:
    match = re.search(
        r"(?<!\d)(\d{1,3}(?:\.\d+)?)\s*(mm|m\.?m\.?|cm|ס[\"״']?מ)?\s*"
        r"(?:x|×)\s*(\d{1,2}(?:\.\d+)?)\s*(mm|m\.?m\.?|cm|ס[\"״']?מ)?",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    if not match:
        return 0, 0
    return (
        _metric_dimension(match.group(1), match.group(2)),
        _metric_dimension(match.group(3), match.group(4) or match.group(2)),
    )


def _stone_type_for_text(text: str) -> str:
    aliases = (
        ("granite", ("granite", "גרניט")),
        ("marble", ("marble", "שיש")),
        ("quartzite", ("quartzite", "קוורציט")),
        ("travertine", ("travertine", "טרוורטין")),
        ("limestone", ("limestone", "אבן גיר")),
        ("onyx", ("onyx", "אוניקס")),
        ("basalt", ("basalt", "בזלת")),
    )
    return next((canonical for canonical, values in aliases if _has_alias(text, values)), "")


def _coating_system_for_family(family: str) -> str:
    return {
        "powder coating": "powder coating",
        "epoxy coating": "epoxy",
        "polyurethane coating": "polyurethane",
        "primer": "primer",
        "lacquer": "lacquer",
        "paint": "paint",
    }.get(family, "")


def _apply_family_pricing_facts(
    attributes: dict[str, Any],
    *,
    family: str,
    text: str,
) -> None:
    """Populate only deterministic Pricing Key facts for the proven family."""
    if family in {"mdf", "hdf"}:
        attributes["board_type"] = family
    if family in {"metal sheet", "metal tube", "metal angle", "metal channel", "metal profile", "metal flat bar", "metal bar"}:
        if metal_type := _metal_type_for_text(text):
            attributes["metal_type"] = metal_type
    if family == "metal tube":
        # The first number in ``40×20×2`` or ``25×1.5`` is a section, not a
        # sheet thickness. Do not carry that accidental generic parser value
        # into later price matching.
        attributes["thickness_mm"] = 0
        canonical = _canonical_taxonomy_text(text)
        first, second, wall = _profile_dimensions(text)
        if not (first and second):
            first, second = _profile_section_dimensions(text)
        if first and second:
            # Explicit two-sided dimensions are stronger evidence than the
            # loose English word "tube". Furniture sources routinely call a
            # 20 × 20 square hollow profile a tube.
            attributes["section_profile"] = (
                "square_tube_20x20" if first == second == 20
                else "rectangular_tube_40x20" if {first, second} == {20, 40}
                else "square tube" if first == second else "rectangular tube"
            )
            attributes["primary_attribute"] = f"{_decimal_label(first)}×{_decimal_label(second)} mm"
            if wall:
                attributes["wall_thickness_mm"] = wall
        else:
            diameter, wall = _round_tube_dimensions(text)
            if diameter and wall:
                attributes["section_profile"] = (
                    "round_tube_d20" if diameter == 20 else "round tube"
                )
                attributes["primary_attribute"] = f"Ø{_decimal_label(diameter)} mm"
                attributes["diameter_mm"] = diameter
                attributes["wall_thickness_mm"] = wall
            elif "rectangular" in canonical or "מלבני" in canonical:
                attributes["section_profile"] = "rectangular_tube_40x20"
            elif "square" in canonical or "מרובע" in canonical:
                attributes["section_profile"] = "square_tube_20x20"
            else:
                # A bare tube means the approved round Ø20 baseline. This is
                # deliberately last: any explicit two-sided section wins.
                attributes["section_profile"] = "round_tube_d20"
    elif family in {"metal angle", "metal channel", "metal profile"}:
        attributes["thickness_mm"] = 0
        profile = {
            "metal angle": "angle",
            "metal channel": "channel",
            "metal profile": "profile",
        }[family]
        attributes["section_profile"] = profile
        first, second, wall = _profile_dimensions(text)
        if first and second:
            attributes["primary_attribute"] = f"{_decimal_label(first)}×{_decimal_label(second)} mm"
        if wall:
            attributes["wall_thickness_mm"] = wall
    elif family == "metal flat bar":
        width, thickness = _edge_banding_dimensions(text)
        if width and thickness:
            attributes["width_mm"] = width
            attributes["thickness_mm"] = thickness
            attributes["primary_attribute"] = f"{_decimal_label(width)}×{_decimal_label(thickness)} mm"
            attributes["section_profile"] = "flat bar"
    elif family == "metal bar":
        diameter = _explicit_thickness_mm(text)
        if diameter:
            # A round bar's printed dimension is a diameter, never sheet
            # thickness. This is the only price-bearing dimensional axis for
            # this family.
            attributes["thickness_mm"] = 0
            attributes["diameter_mm"] = diameter
            attributes["primary_attribute"] = f"Ø{_decimal_label(diameter)} mm"
    elif family == "natural stone":
        attributes["finish"] = ""
        if stone_type := _stone_type_for_text(text):
            attributes["stone_type"] = stone_type
    elif family in {"powder coating", "epoxy coating", "polyurethane coating", "primer", "lacquer", "paint"}:
        attributes["coating_system"] = _coating_system_for_family(family)
    elif family == "edge banding":
        width, thickness = _edge_banding_dimensions(text)
        if width and thickness:
            attributes["width_mm"] = width
            attributes["thickness_mm"] = thickness
            attributes["primary_attribute"] = f"{_decimal_label(width)}×{_decimal_label(thickness)} mm"
        canonical_text = _canonical_taxonomy_text(text)
        if "pvc" in canonical_text or "פי וי סי" in canonical_text:
            attributes["substrate"] = "pvc"
        elif "abs" in canonical_text or "איי בי אס" in canonical_text:
            attributes["substrate"] = "abs"


def job_operation_for_text(
    text: str,
    *,
    alias_context: PriceSourceAliasContext | None = None,
) -> str | None:
    matches = [
        (len(_canonical_taxonomy_text(alias)), code)
        for code, aliases in JOB_RULES
        for alias in aliases
        if _has_alias(text, (alias,))
    ]
    static_operation = max(matches, default=(0, ""))[1] or None
    if static_operation or alias_context is None:
        return static_operation
    alias_matches = [
        (len(alias), str(payload.get("operation_code") or ""))
        for alias, payload in alias_context.operation_aliases.items()
        if _has_exact_alias(text, (alias,))
    ]
    return max(alias_matches, default=(0, ""))[1] or None


def forced_operation_for_text(text: str) -> str | None:
    """Return a service code only for wording that cannot denote stock."""
    matches = [
        (len(_canonical_taxonomy_text(alias)), code)
        for code, aliases in FORCED_OPERATION_RULES
        for alias in aliases
        if _has_alias(text, (alias,))
    ]
    return max(matches, default=(0, ""))[1] or None


def _explicit_thickness_mm(text: str) -> float:
    """Read source-proven thickness, including common Hebrew/English aliases.

    A number becomes a thickness only when it has a physical unit, an explicit
    thickness label, or immediately follows a known sheet-material token.
    Gauge and cal are intentionally not converted here: their millimetre
    equivalent depends on material and standard.
    """
    value = str(text or "")
    explicit = re.search(
        r"(?<!\d)(\d{1,3}(?:\.\d+)?)\s*"
        r"(mm|m\.?m\.?|millimet(?:er|re)s?|מ[\"״']?מ|ס[\"״']?מ|cm|centimet(?:er|re)s?)(?!\w)",
        value,
        flags=re.IGNORECASE,
    )
    if explicit:
        thickness = float(explicit.group(1))
        unit = explicit.group(2).casefold()
        if unit.startswith(("cm", "ס")) or "centimet" in unit:
            thickness *= 10
        return thickness if 0.1 <= thickness <= 10_000 else 0

    labelled = re.search(
        # ``t`` is an accepted drawing abbreviation, but it must be an
        # independent token.  Without these boundaries the final letter of
        # ``lift 100 N`` was read as a thickness label.
        r"(?:(?<!\w)(?:thickness|thk|th\.?|t\.?)(?!\w)|עובי)\s*[:=]?\s*(\d{1,3}(?:\.\d+)?)(?!\d)",
        value,
        flags=re.IGNORECASE,
    )
    if labelled:
        thickness = float(labelled.group(1))
        return thickness if 0.1 <= thickness <= 100 else 0

    compact_sheet = re.search(
        r"(?:\b(?:mdf|hdf|plywood|particleboard|osb|hardboard|twin|combi)\b|"
        r"מדפ|לביד|דיקט|סיבית|מזונית|טווין|קומבי)\s*(\d{1,2}(?:\.\d+)?)(?!\d)",
        value,
        flags=re.IGNORECASE,
    )
    if compact_sheet:
        thickness = float(compact_sheet.group(1))
        return thickness if 0.1 <= thickness <= 100 else 0
    return 0


def _drawer_slide_depth_mm(text: str) -> float:
    """Return a drawer runner's explicit nominal depth in millimetres.

    This is intentionally narrower than generic dimension parsing. A bare
    number in a supplier SKU is not a depth, while a stated 55/75/76 cm runner
    length is the identity-defining attribute for this Hardware family.
    """
    match = re.search(
        r"(?<!\d)(\d{2,4}(?:\.\d+)?)\s*"
        r"(mm|cm|מ[\"״']?מ|ס[\"״']?מ|ס)(?!\w)",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    if not match:
        return 0
    value = float(match.group(1))
    unit = match.group(2).casefold()
    # Some Hebrew invoice OCR drops the final ``מ`` from ``ס״מ``. This parser
    # runs only after the line is proven to be a drawer slide, so a bare Hebrew
    # ``ס`` after a plausible nominal length is safely a centimetre signal.
    depth = value * 10 if unit in {"cm", 'ס"מ', "ס׳מ", "ס״מ", "סמ", "ס"} else value
    return depth if 250 <= depth <= 1_200 else 0


def apply_operation_taxonomy(
    row: dict[str, Any],
    *,
    alias_context: PriceSourceAliasContext | None = None,
) -> str | None:
    """Repair a material-vs-service model error from literal source wording.

    This deterministic pass has no supplier inputs. It promotes only explicit
    service phrases, preserving bare product phrases such as a PVC edge-band
    roll for the material taxonomy.
    """
    operation_code = forced_operation_for_text(source_row_text(row))
    if not operation_code:
        return None
    row["item_kind"] = "operation_service"
    row["material_type"] = "Other"
    row["material_family"] = "supplier processing"
    if operation_code == "supplier_cut_and_edge_banding":
        row["normalized_name"] = "Cutting and edge banding"
    row["reason_codes"] = sorted(
        set(row.get("reason_codes") or []) | {"taxonomy_operation_service"}
    )
    return operation_code


def _taxonomy_material_name(rule: TaxonomyRule, attributes: Mapping[str, Any]) -> str:
    """Build the shared compact display from structured, proven facts only."""
    return canonical_material_display_name(rule.family, attributes)


def _apply_plywood_facing(row, attributes):
    """Supplier facing notation is a stock fact, never a quantity multiplier.

    Interpret only the original description of a proven plywood row. Keep
    decor in raw evidence; it cannot split this assorted stock identity.
    """
    raw=str(row.get("raw_description") or "")
    faces=set()
    for match in re.finditer(r"(?<!\d)(?:([12])\s*\*(?!\s*\d)|\*\s*([12])(?!\d))",raw):
        prefix=raw[:match.start()].rstrip()
        if prefix and prefix[-1].isdigit():continue
        if re.search(r"(?:qty|quantity|כמות)\s*$",prefix,re.I):continue
        faces.add(int(match.group(1) or match.group(2)))
    uncoated=bool(re.search(r"(?<![א-ת])גלוי(?![א-ת])|\b(?:raw|uncoated|unlaminated)\b",raw,re.I))
    if len(faces)>1 or faces and uncoated:
        row["status"]="needs_review"
        row["reason_codes"]=sorted({*row.get("reason_codes",()),"material_surface_conflict"})
        return
    if uncoated:
        attributes["surface"]="raw"
    elif faces:
        attributes["surface"]="laminated_"+("two" if next(iter(faces))==2 else "one")+"_sided"
        attributes["colour"]=attributes["finish"]=""
        if attributes.get("brand_basis") != "catalog":
            attributes["brand"]="";attributes["brand_basis"]="unknown"


def _discard_redundant_plywood_brand(attributes: dict[str, Any]) -> None:
    """Keep plywood trade variants once, as a secondary source fact.

    Twin, Combi and Okoume are often emitted by extraction as a candidate
    brand as well as a variant or species. They are not hardware-style brands
    and must neither appear twice in a company material name nor affect the
    generic raw-plywood estimation class.
    """
    brand = normalize_material_phrase(attributes.get("brand"))
    if not brand:
        return
    non_brand_terms = {
        normalize_material_phrase(attributes.get("plywood_variant")),
        normalize_material_phrase(attributes.get("species")),
        "okuma",
        "okume",
        "okoume",
        "twin",
        "combi",
    }
    if brand in non_brand_terms:
        attributes["brand"] = ""
        attributes["brand_basis"] = "unknown"


def _apply_shared_pricing_key_aliases(
    attributes: dict[str, Any],
    *,
    family: str,
    text: str,
    alias_context: PriceSourceAliasContext | None,
) -> None:
    """Add only literal catalog Pricing Key facts to an already proven Family."""
    if alias_context is None:
        return
    taxonomy = catalog_taxonomy_for_family(family) or {}
    family_code = str(taxonomy.get("family_code") or "")
    for field, values in alias_context.attribute_value_aliases.get(family_code, {}).items():
        if attributes.get(field):
            continue
        canonical_text = _canonical_taxonomy_text(text)
        matches = []
        for canonical_value, aliases in values.items():
            for alias in aliases:
                canonical_alias = _canonical_taxonomy_text(alias)
                tokens = tuple(token for token in canonical_alias.split() if len(token) > 1)
                if _has_exact_alias(text, (alias,)) or (
                    len(tokens) > 1
                    and all(
                        re.search(rf"(?<!\w){re.escape(token)}(?!\w)", canonical_text)
                        for token in tokens
                    )
                ):
                    matches.append((len(canonical_alias), canonical_value))
        if matches:
            attributes[field] = max(matches)[1]


def apply_material_taxonomy(
    row: dict[str, Any],
    *,
    alias_context: PriceSourceAliasContext | None = None,
) -> bool:
    """Apply only literal bilingual evidence to one material row.

    Unknown terms are intentionally retained in the raw line. They cannot undo
    a category independently proven by the remaining text.
    """
    if row.get("item_kind") != "material":
        return False
    text = source_row_text(row)
    rule = material_rule_for_text(text, alias_context=alias_context)
    if not rule:
        return False

    source_attributes = dict(row.get("identity_attributes") or {})
    # Taxonomy is now deliberately applied before schema validation. Preserve
    # the strict identity contract even when a rule clears an unsupported model
    # guess or only proves one field.
    attributes = normalize_identity_attributes(source_attributes)
    # A structured field must be explicitly source-proved. The normalizer does
    # not keep stale agent guesses merely because they are grammatical words.
    # They remain in raw evidence, but never identity, merge or display.
    for field in (*ATTRIBUTE_RULES, "surface"):
        attributes.pop(field, None)
    # Dimensions generated by a prior model pass are not source evidence.
    # The taxonomy below restores only dimensions proven by deterministic
    # source parsing, so they can safely participate in the universal name.
    for field in ("thickness_mm", "width_mm", "length_mm", "depth_mm", "diameter_mm"):
        attributes[field] = 0
    # Display identity must be reconstructed from source evidence as well.
    # A previous model phrase can be helpful context in raw evidence, but it
    # must not keep arbitrary prose alive as an identity attribute.
    attributes["primary_attribute"] = ""
    for field, values in ATTRIBUTE_RULES.items():
        for canonical, aliases in values:
            if _has_alias(text, aliases):
                if field == "construction":
                    # Construction facts compose. A Twin sheet may also be
                    # perforated, and both distinctions belong to its merge
                    # identity, rather than whichever alias appears first.
                    attributes[field] = " ".join(sorted({
                        *str(attributes.get(field) or "").split(), canonical,
                    }))
                    continue
                attributes[field] = canonical
                break
    _apply_shared_pricing_key_aliases(
        attributes,
        family=rule.family,
        text=text,
        alias_context=alias_context,
    )
    catalog_brand = brand_for_text(text, category=rule.category)
    existing_brand = str(attributes.get("brand") or "").strip()
    if catalog_brand:
        attributes["brand"] = catalog_brand
        attributes["brand_basis"] = "catalog"
    elif existing_brand:
        # The extractor can retain a source-proved brand that has not reached
        # our curated catalogue yet. It is a candidate, never a category cue.
        attributes["brand"] = existing_brand
        attributes["brand_basis"] = "candidate"
    elif candidate_brand := _brand_candidate_from_text(str(row.get("raw_description") or "")):
        attributes["brand"] = candidate_brand
        attributes["brand_basis"] = "candidate"
    if rule.category == "Hardware":
        product_system = product_system_for_text(
            text,
            material_family=rule.family,
            catalog_brand=(
                str(attributes.get("brand") or "")
                if attributes.get("brand_basis") == "catalog" else ""
            ),
        )
        if product_system:
            system_name, system_brand = product_system
            attributes["product_system"] = system_name
            # The exact recognised system is curated, family-scoped evidence
            # of its manufacturer. It may never classify a non-Hardware line.
            if attributes.get("brand_basis") != "catalog":
                attributes["brand"] = system_brand
                attributes["brand_basis"] = "catalog"
    literal_thickness = _explicit_thickness_mm(text)
    if literal_thickness:
        attributes["thickness_mm"] = literal_thickness
    sheet_categories = {
        "Wood Sheets", "Metal Sheets", "Glass", "Plastics & Composites", "Stone",
    }
    if rule.category in sheet_categories:
        try:
            thickness = float(attributes.get("thickness_mm") or 0)
        except (TypeError, ValueError):
            thickness = 0
        if thickness:
            attributes["primary_attribute"] = (
                f"{int(thickness) if thickness.is_integer() else thickness} mm"
            )
    elif rule.category == "Metal Profiles":
        attributes["primary_attribute"] = _explicit_profile_primary_attribute(text)
    elif rule.family == "drawer slide":
        # The supplier SKU can encode a model such as 55B or 76B. Those are
        # not runner lengths, and a model/agent numeric guess must never make
        # a slide look complete. Retain only an explicit length printed in the
        # source text, for example 550 mm or 55 cm.
        attributes["depth_mm"] = 0
        attributes["length_mm"] = 0
        attributes["width_mm"] = 0
        depth = _drawer_slide_depth_mm(text)
        if depth:
            attributes["depth_mm"] = depth
            attributes["primary_attribute"] = (
                f"{int(depth) if depth.is_integer() else depth} mm"
            )
    elif rule.category == "Hardware" and not str(attributes.get("primary_attribute") or "").strip():
        try:
            first_dimension = _explicit_thickness_mm(text)
        except (TypeError, ValueError):
            first_dimension = 0
        if first_dimension:
            attributes["primary_attribute"] = (
                f"{int(first_dimension) if first_dimension.is_integer() else first_dimension} mm"
            )
    if technical_grade := _explicit_technical_grade(text):
        attributes["grade"] = technical_grade
    _apply_family_pricing_facts(attributes, family=rule.family, text=text)
    if rule.family == "plywood":
        _discard_redundant_plywood_brand(attributes)
        _apply_plywood_facing(row,attributes)
    attributes = normalize_identity_attributes(attributes)
    if rule.category in sheet_categories or rule.family == "solid timber":
        # Model-generated dimensions are not source evidence. Rebuild this
        # pair from literal text so a single 3100 span cannot become 3100×3100
        # or acquire an unrelated 2400 side. Solid timber panels use the same
        # explicit pair grammar, but retain their distinct Family policy.
        attributes["width_mm"], attributes["length_mm"] = _literal_sheet_dimensions(text)
    taxonomy = catalog_taxonomy_for_family(rule.family) or {}
    catalog_family_code = str(taxonomy.get("family_code") or rule.family)
    if catalog_family_code == "mdf_hdf":
        # The shared alias catalog can identify this Family through historical
        # wording such as HDF/hardboard, while source taxonomy may call the
        # matched rule differently.  The literal source term decides the
        # approved subfamily, never its thickness.
        canonical_text = _canonical_taxonomy_text(text)
        attributes["board_type"] = (
            "hdf" if re.search(r"(?<!\w)(?:hdf|хдф)(?!\w)|high[ -]density fibreboard", canonical_text)
            else "mdf"
        )
        if re.search(r"veneer|veneered|шпон|פורניר", canonical_text):
            attributes["surface"] = "veneer_two_sided"
        elif re.search(r"hpl|formica|פורמייקה", canonical_text):
            attributes["surface"] = "hpl_two_sided"
        elif re.search(r"melamine|melamin|מלמין", canonical_text):
            attributes["surface"] = "melamine_two_sided"
        elif re.search(r"laminat|laminated|למינציה|מצופה", canonical_text):
            attributes["surface"] = "laminated"
        else:
            attributes["surface"] = "raw"
    row["identity_attributes"] = attributes
    row["material_type"] = rule.category
    row["material_family"] = catalog_family_code
    canonical_name = _taxonomy_material_name(rule, attributes)
    # Every ingestion route converges on this compact canonical form. Raw
    # supplier prose remains intact in ``raw_description`` for evidence, but
    # secondary non-attributes can neither leak into the catalog nor split a
    # material identity downstream.
    row["normalized_name"] = canonical_name
    reasons = set(row.get("reason_codes") or [])
    reasons.discard("unknown_product_term")
    reasons.add(f"taxonomy_{rule.category.casefold().replace(' ', '_')}")
    row["reason_codes"] = sorted(reasons)
    # Do not override a real pricing, VAT, unit, or arithmetic blocker.  A
    # row unresolved solely because the model did not recognise a term that
    # the deterministic taxonomy does recognise is safe to continue.
    if row.get("status") == "unresolved" and not (reasons & {
        "missing_unit", "ambiguous_unit", "package_conversion_unresolved",
        "line_total_inconsistent", "unit_price_mismatch", "vat_basis_unknown",
        "document_total_mismatch", "ambiguous_material",
    }):
        row["status"] = "ready"
    return True


def normalize_sheet_name(name: object) -> str:
    return re.sub(r"\s+", " ", re.sub(
        r"\b(?:sheet|sheets|panel|board|\d+\s*[- ]?sheet)\b", "", str(name or ""), flags=re.I,
    )).strip(" ,-")
