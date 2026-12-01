from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import logging
from math import isfinite
import re
from typing import TYPE_CHECKING, Mapping, Sequence

from db.company_access import assert_company_owner
from db.supabase_client import get_supabase_client

if TYPE_CHECKING:
    from state.company_auth import CompanyAccess


PRICING_METHODS = {
    "unknown",
    "hourly",
    "per_sheet",
    "per_part",
    "per_job",
    "quote_only",
}
STRUCTURED_PRICING_METHODS = {"hourly", "per_sheet", "per_part", "per_job"}
CNC_ESTIMATE_LEVELS = (1, 2, 3, 4, 5)
CNC_ESTIMATE_LEVEL_DEFAULT = 3
CNC_ESTIMATE_LEVEL_KEY = "estimate_level"
CNC_OPERATOR_RATE_KIND = "operator_wage"
SHEET_PROCESSING_MACHINE_CODES = ("wood_cnc_router", "wood_panel_saw", "wood_edge_bander")
LOGGER = logging.getLogger(__name__)


class MachineryError(ValueError):
    pass


@dataclass(frozen=True)
class CapabilityField:
    key: str
    label: str
    kind: str = "number"
    unit: str | None = None
    input_unit: str | None = None
    required: bool = False
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class MachineSpec:
    code: str
    industry: str
    display_name: str
    description: str
    fields: tuple[CapabilityField, ...]


def _number(
    key: str,
    label: str,
    unit: str,
    *,
    input_unit: str | None = None,
    required: bool = False,
) -> CapabilityField:
    return CapabilityField(key, label, "number", unit, input_unit, required)


def _multi(key: str, label: str, options: Sequence[str], *, required: bool = False) -> CapabilityField:
    return CapabilityField(key, label, "multiselect", None, None, required, tuple(options))


def _text(key: str, label: str, *, required: bool = False) -> CapabilityField:
    return CapabilityField(key, label, "text", None, None, required)


def _boolean(key: str, label: str) -> CapabilityField:
    return CapabilityField(key, label, "boolean")


METAL_MATERIALS = ("Mild steel", "Stainless steel", "Aluminum", "Brass", "Copper")


MACHINE_SPECS: tuple[MachineSpec, ...] = (
    MachineSpec("wood_cnc_router", "woodworking", "CNC router", "Routing, drilling and profiling sheet goods or solid wood", (
        _number("work_area_x_mm", "Working length", "mm", input_unit="m", required=True),
        _number("work_area_y_mm", "Working width", "mm", input_unit="m", required=True),
        _number("max_thickness_mm", "Maximum thickness", "mm"),
        _boolean("solid_wood", "Solid wood"),
        _boolean("horizontal_drilling", "Horizontal drilling"),
        _boolean("five_axis_machining", "5-axis machining"),
    )),
    MachineSpec("wood_panel_saw", "woodworking", "Panel cutting saw", "Straight panel sizing and cutting", ()),
    MachineSpec("wood_edge_bander", "woodworking", "Edge bander", "Application and finishing of panel edge material", ()),
    MachineSpec("wood_boring_machine", "woodworking", "Boring machine", "Repeatable construction and hardware drilling", (
        _number("max_panel_length_mm", "Maximum panel length", "mm", input_unit="m"),
        _number("max_panel_width_mm", "Maximum panel width", "mm", input_unit="m"),
        _boolean("cnc_controlled", "CNC-controlled drilling"),
    )),
    MachineSpec("wood_veneer_press", "woodworking", "Veneer or laminating press", "Flat pressing of veneer or laminate", (
        _number("platen_length_mm", "Press length", "mm", input_unit="m", required=True),
        _number("platen_width_mm", "Press width", "mm", input_unit="m", required=True),
        _number("press_force_t", "Pressing force", "t", required=True),
    )),
    MachineSpec("wood_solid_preparation", "woodworking", "Solid wood machining", "Planing, thicknessing and dimensioning solid wood", ()),
    MachineSpec("wood_wide_belt_sander", "woodworking", "Wide-belt sander or calibrator", "Calibrating and sanding panels or solid wood", ()),
    MachineSpec("wood_case_clamp", "woodworking", "Case clamp or assembly press", "Squaring and pressing assembled cases", (
        _number("max_length_mm", "Maximum case width", "mm", input_unit="m"),
        _number("max_height_mm", "Maximum case height", "mm", input_unit="m"),
        _number("max_depth_mm", "Maximum case depth", "mm", input_unit="m"),
    )),
    MachineSpec("metal_sheet_laser", "metalworking", "Sheet laser cutter", "Profile cutting of sheet metal", (
        _number("work_area_x_mm", "Working length", "mm", input_unit="m", required=True),
        _number("work_area_y_mm", "Working width", "mm", input_unit="m", required=True),
        _number("laser_power_kw", "Laser power", "kW"),
        _boolean("copper_brass", "Copper / brass"),
        _boolean("bevel_cutting", "Bevel cutting"),
    )),
    MachineSpec("metal_tube_laser", "metalworking", "Tube / profile cutting", "Profile cutting of tube and section", (
        _number("max_stock_length_mm", "Maximum length", "mm", input_unit="m", required=True),
        _number("max_profile_size_mm", "Maximum profile size", "mm", required=True),
        _text("material_thickness_limits", "Materials and wall thicknesses", required=True),
    )),
    MachineSpec("metal_press_brake", "metalworking", "Sheet metal bending", "Controlled bending of sheet metal", ()),
    MachineSpec("metal_sheet_shear", "metalworking", "Sheet shear or guillotine", "Straight cutting of sheet metal", (
        _number("max_cut_length_mm", "Maximum cut length", "mm", input_unit="m", required=True),
        _text("material_thickness_limits", "Material and thickness limits"),
    )),
    MachineSpec("metal_punch_press", "metalworking", "Metal press", "Punching, stamping and press operations", (
        _number("table_length_mm", "Table length", "mm", input_unit="m", required=True),
        _number("table_width_mm", "Table width", "mm", input_unit="m", required=True),
        _number("press_force_t", "Pressing force", "t", required=True),
    )),
    MachineSpec("metal_profile_saw", "metalworking", "Solid metal machining", "Cutting and machining solid metal, tube and profiles", ()),
    MachineSpec("metal_profile_bender", "metalworking", "Tube / profile bending", "Controlled bending of tube and profiles", ()),
    MachineSpec("metal_rolling_machine", "metalworking", "Metal rolling", "Rolling plate and sections to a radius", ()),
    MachineSpec("metal_welding", "metalworking", "Welding", "MIG, MAG, TIG or other welding processes", ()),
    MachineSpec("metal_deburring", "metalworking", "Deburring or grinding machine", "Edge cleanup, deburring and grinding", (
        _number("max_width_mm", "Maximum working width", "mm", input_unit="m"),
        _multi("processes", "Processes", ("Deburring", "Edge rounding", "Grinding", "Brushing")),
    )),
    MachineSpec("metal_drill_tap", "metalworking", "Drill or tapping station", "Hole drilling, countersinking and tapping", (
        _number("max_drill_diameter_mm", "Maximum drilling diameter", "mm"),
        _text("thread_range", "Typical tapping range"),
    )),
    MachineSpec("finish_wet_spray_booth", "finishing", "Spray painting", "Controlled liquid coating application", (
        _number("max_part_length_mm", "Maximum length", "mm", input_unit="m"),
        _number("max_part_width_mm", "Maximum width", "mm", input_unit="m"),
        _number("max_part_height_mm", "Maximum height", "mm", input_unit="m"),
    )),
    MachineSpec("finish_drying_chamber", "finishing", "Drying or curing chamber", "Controlled drying or curing of wet finishes", (
        _number("max_part_length_mm", "Maximum part length", "mm", input_unit="m"),
        _number("max_temperature_c", "Maximum temperature", "°C"),
    )),
    MachineSpec("finish_powder_booth", "finishing", "Powder coating", "Controlled powder application and recovery", (
        _number("max_part_length_mm", "Maximum length", "mm", input_unit="m"),
        _number("max_part_width_mm", "Maximum width", "mm", input_unit="m"),
        _number("max_part_height_mm", "Maximum height", "mm", input_unit="m"),
    )),
    MachineSpec("finish_powder_oven", "finishing", "Powder-curing oven", "Thermal curing of powder coating", (
        _number("inside_length_mm", "Internal length", "mm", input_unit="m", required=True),
        _number("inside_width_mm", "Internal width", "mm", input_unit="m", required=True),
        _number("inside_height_mm", "Internal height", "mm", input_unit="m", required=True),
        _number("max_temperature_c", "Maximum temperature", "°C"),
    )),
    MachineSpec("finish_sandblast_booth", "finishing", "Sandblasting", "Abrasive surface preparation", ()),
    MachineSpec("finish_wash_line", "finishing", "Washing or degreasing line", "Cleaning and pretreatment before coating", (
        _number("max_part_length_mm", "Maximum part length", "mm", input_unit="m"),
        _multi("processes", "Processes", ("Degreasing", "Rinsing", "Phosphating", "Conversion coating")),
    )),
    MachineSpec("finish_polishing", "finishing", "Polishing or buffing station", "Mechanical polishing and buffing", ()),
    MachineSpec("finish_galvanizing", "finishing", "Galvanizing", "Zinc coating for corrosion protection", ()),
)

MACHINE_SPEC_BY_CODE = {spec.code: spec for spec in MACHINE_SPECS}
PROFILE_MACHINE_CODES = (
    "wood_cnc_router",
    "wood_panel_saw",
    "wood_edge_bander",
    "wood_veneer_press",
    "wood_solid_preparation",
    "wood_wide_belt_sander",
    "metal_sheet_laser",
    "metal_press_brake",
    "metal_punch_press",
    "metal_profile_bender",
    "metal_rolling_machine",
    "metal_profile_saw",
    "finish_wet_spray_booth",
    "finish_powder_booth",
    "finish_sandblast_booth",
    "finish_galvanizing",
)
PROFILE_MACHINE_SPECS = tuple(MACHINE_SPEC_BY_CODE[code] for code in PROFILE_MACHINE_CODES)
SUBCONTRACTOR_MACHINE_CODES = frozenset(
    {
        "wood_cnc_router",
        "metal_sheet_laser",
        "finish_wet_spray_booth",
        "finish_powder_booth",
    }
)
PROFILE_COSTING_MACHINE_CODES = frozenset(
    {
        "wood_cnc_router",
    }
)
INDUSTRY_LABELS = {
    "woodworking": "Woodworking",
    "metalworking": "Metalworking",
    "finishing": "Painting & Finishing",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_text(value: object) -> str:
    return str(value or "").strip()


def _normalized_name(value: str) -> str:
    return re.sub(r"[^\w]+", " ", value.casefold(), flags=re.UNICODE).strip()


def _require_company(access: CompanyAccess) -> str:
    company_id = _clean_text(access.company_id)
    if not company_id:
        raise PermissionError("Company access is required.")
    return company_id


def _validate_capabilities(machine_code: str, values: Mapping[str, object]) -> dict:
    spec = MACHINE_SPEC_BY_CODE.get(machine_code)
    if spec is None:
        raise MachineryError("Unknown machinery catalog item.")
    allowed = {field.key: field for field in spec.fields}
    result: dict[str, object] = {}
    for key, raw_value in values.items():
        field = allowed.get(key)
        if field is None:
            continue
        if field.kind == "number":
            if raw_value in (None, ""):
                continue
            try:
                value = float(raw_value)
            except (TypeError, ValueError) as exc:
                raise MachineryError(f"{field.label} must be a number.") from exc
            if value == 0:
                continue
            if value < 0:
                raise MachineryError(f"{field.label} must be greater than zero.")
            result[key] = value
        elif field.kind == "boolean":
            result[key] = bool(raw_value)
        elif field.kind == "multiselect":
            selected = [str(item) for item in (raw_value or []) if str(item) in field.options]
            if selected:
                result[key] = selected
        else:
            cleaned = _clean_text(raw_value)
            if cleaned:
                result[key] = cleaned
    missing = [field.label for field in spec.fields if field.required and not result.get(field.key)]
    if missing:
        raise MachineryError("Complete the required fields: " + ", ".join(missing))
    return result


def _validate_pricing(method: str, values: Mapping[str, object]) -> tuple[str, dict]:
    if method not in PRICING_METHODS:
        raise MachineryError("Choose a valid pricing method.")
    if method in {"unknown", "quote_only"}:
        return method, {}
    try:
        rate = float(values.get("rate") or 0)
    except (TypeError, ValueError) as exc:
        raise MachineryError("Enter a valid rate.") from exc
    if not isfinite(rate) or rate <= 0:
        raise MachineryError("Enter a rate greater than zero.")
    currency = _clean_text(values.get("currency")).upper()
    if len(currency) != 3:
        raise MachineryError("Enter a three-letter currency code.")
    pricing: dict[str, object] = {"rate": rate, "currency": currency}
    rate_kind = _clean_text(values.get("rate_kind"))
    if rate_kind:
        if rate_kind not in {"internal_cost", "customer_price", "supplier_quote", CNC_OPERATOR_RATE_KIND}:
            raise MachineryError("Choose a valid rate type.")
        pricing["rate_kind"] = rate_kind
    for key in ("setup_fee", "minimum_charge"):
        if values.get(key) not in (None, ""):
            try:
                amount = float(values[key])
            except (TypeError, ValueError) as exc:
                raise MachineryError("Setup fee and minimum charge must be numbers.") from exc
            if amount < 0:
                raise MachineryError("Setup fee and minimum charge cannot be negative.")
            pricing[key] = amount
    return method, pricing


def _validate_cnc_estimate_level(value: object) -> int:
    try:
        level = int(value)
    except (TypeError, ValueError) as exc:
        raise MachineryError("Choose a CNC estimate level from 1 to 5.") from exc
    if level not in CNC_ESTIMATE_LEVELS:
        raise MachineryError("Choose a CNC estimate level from 1 to 5.")
    return level


def effective_cnc_estimate_level(machine: Mapping[str, object]) -> tuple[int, bool]:
    """Return the active CNC level and whether the owner set it explicitly."""
    pricing = machine.get("pricing") or {}
    if not isinstance(pricing, Mapping):
        return CNC_ESTIMATE_LEVEL_DEFAULT, False
    raw_level = pricing.get(CNC_ESTIMATE_LEVEL_KEY)
    if raw_level is None:
        return CNC_ESTIMATE_LEVEL_DEFAULT, False
    try:
        return _validate_cnc_estimate_level(raw_level), True
    except MachineryError:
        return CNC_ESTIMATE_LEVEL_DEFAULT, False


def list_company_machinery(access: CompanyAccess) -> list[dict]:
    company_id = _require_company(access)
    return (
        get_supabase_client().table("company_machinery")
        .select("company_machine_id,company_id,machine_code,availability_status,display_name,capabilities,pricing_method,pricing,accepts_external_work,source,verified_at,active,updated_at")
        .eq("company_id", company_id)
        .eq("active", True)
        .execute()
    ).data or []


def load_cnc_operator_wage(client, company_id: str) -> float | None:
    """Read the base hourly wage for the company's own wood router in ILS."""
    rows = (
        client.table("company_machinery")
        .select("pricing_method,pricing")
        .eq("company_id", company_id)
        .eq("machine_code", "wood_cnc_router")
        .eq("availability_status", "in_house")
        .eq("active", True)
        .limit(1)
        .execute()
    ).data or []
    return _cnc_operator_wage(rows[0]) if rows else None


def load_sheet_processing_machinery(client, company_id: str) -> dict:
    rows = (
        client.table("company_machinery")
        .select("machine_code,availability_status,pricing_method,pricing")
        .eq("company_id", company_id)
        .eq("active", True)
        .in_("machine_code", (*SHEET_PROCESSING_MACHINE_CODES, "finish_wet_spray_booth", "wood_solid_preparation", "wood_wide_belt_sander"))
        .execute()
    ).data or []
    machines = {row["machine_code"]: row for row in rows}
    router = machines.get("wood_cnc_router", {})
    return {
        "availability": {code: row.get("availability_status") for code, row in machines.items()},
        "cnc_operator_wage": _cnc_operator_wage(router) if router.get("availability_status") == "in_house" else None,
    }


def _cnc_operator_wage(row) -> float | None:
    if row.get("pricing_method") != "hourly":
        return None
    pricing = row.get("pricing") or {}
    # Existing CNC profiles stored the same field under the old Machine rate label.
    if pricing.get("rate_kind") not in {None, "", "internal_cost", CNC_OPERATOR_RATE_KIND}:
        return None
    if str(pricing.get("currency") or "").upper() != "ILS":
        return None
    try:
        wage = float(pricing.get("rate"))
    except (TypeError, ValueError):
        return None
    return wage if isfinite(wage) and wage > 0 else None


def list_company_suppliers(access: CompanyAccess) -> list[dict]:
    company_id = _require_company(access)
    return (
        get_supabase_client().table("company_suppliers")
        .select("supplier_id,supplier_name,categories,active")
        .eq("company_id", company_id)
        .eq("active", True)
        .order("supplier_name")
        .execute()
    ).data or []


def list_supplier_services(access: CompanyAccess) -> list[dict]:
    company_id = _require_company(access)
    return (
        get_supabase_client().table("company_supplier_services")
        .select("supplier_service_id,company_id,supplier_id,machine_code,capabilities,pricing_method,pricing,typical_lead_time_days,preferred,verified_at,active,updated_at")
        .eq("company_id", company_id)
        .eq("active", True)
        .execute()
    ).data or []


def save_company_machinery(
    access: CompanyAccess,
    *,
    machine_code: str,
    availability_status: str,
    capabilities: Mapping[str, object] | None = None,
    pricing_method: str = "unknown",
    pricing: Mapping[str, object] | None = None,
    accepts_external_work: bool | None = None,
    estimate_level: object = None,
) -> dict:
    company_id = _require_company(access)
    if machine_code not in MACHINE_SPEC_BY_CODE:
        raise MachineryError("Unknown machinery catalog item.")
    if availability_status not in {"in_house", "not_in_house"}:
        raise MachineryError("Choose whether this capability is available in-house.")
    client = get_supabase_client()
    assert_company_owner(client, access.user_id, company_id)
    if availability_status == "in_house":
        clean_capabilities = _validate_capabilities(machine_code, capabilities or {})
        clean_method, clean_pricing = _validate_pricing(pricing_method, pricing or {})
        external_work = bool(accepts_external_work)
    else:
        clean_capabilities = {}
        clean_method = "unknown"
        clean_pricing = {}
        external_work = None
    clean_estimate_level = None
    if estimate_level is not None:
        if machine_code != "wood_cnc_router":
            raise MachineryError("Estimate level is available only for CNC router.")
        clean_estimate_level = _validate_cnc_estimate_level(estimate_level)
        clean_pricing[CNC_ESTIMATE_LEVEL_KEY] = clean_estimate_level
    previous_level = CNC_ESTIMATE_LEVEL_DEFAULT
    previous_level_explicit = False
    previous_route = None
    if clean_estimate_level is not None:
        previous_rows = (
            client.table("company_machinery")
            .select("availability_status,pricing")
            .eq("company_id", company_id)
            .eq("machine_code", machine_code)
            .eq("active", True)
            .limit(1)
            .execute()
        ).data or []
        if previous_rows:
            previous_route = str(previous_rows[0].get("availability_status") or "")
            if previous_route == availability_status:
                previous_level, previous_level_explicit = (
                    effective_cnc_estimate_level(previous_rows[0])
                )
    payload = {
        "company_id": company_id,
        "machine_code": machine_code,
        "availability_status": availability_status,
        "capabilities": clean_capabilities,
        "pricing_method": clean_method,
        "pricing": clean_pricing,
        "accepts_external_work": external_work,
        "source": "owner_confirmed",
        "verified_at": _now(),
        "active": True,
        "updated_at": _now(),
    }
    rows = (
        client.table("company_machinery")
        .upsert(payload, on_conflict="company_id,machine_code")
        .execute()
    ).data or []
    if not rows:
        raise MachineryError("Machinery settings could not be saved.")
    if (
        clean_estimate_level is not None
        and (
            previous_route != availability_status
            or previous_level != clean_estimate_level
            or not previous_level_explicit
        )
    ):
        try:
            client.table("company_cnc_estimate_level_events").insert(
                {
                    "company_id": company_id,
                    "user_id": access.user_id,
                    "route": (
                        "in_house"
                        if availability_status == "in_house"
                        else "subcontractor"
                    ),
                    "previous_level": previous_level,
                    "previous_level_explicit": previous_level_explicit,
                    "selected_level": clean_estimate_level,
                    "source": "machinery_setting",
                }
            ).execute()
        except Exception:
            LOGGER.exception(
                "CNC estimate-level feedback event could not be recorded",
                extra={"company_id": company_id, "route": availability_status},
            )
    return rows[0]


def deactivate_company_machinery(
    access: CompanyAccess,
    *,
    machine_code: str,
) -> None:
    company_id = _require_company(access)
    if machine_code not in MACHINE_SPEC_BY_CODE:
        raise MachineryError("Unknown machinery catalog item.")
    client = get_supabase_client()
    assert_company_owner(client, access.user_id, company_id)
    (
        client.table("company_machinery")
        .update({"active": False, "updated_at": _now()})
        .eq("company_id", company_id)
        .eq("machine_code", machine_code)
        .execute()
    )


def create_or_get_supplier(access: CompanyAccess, supplier_name: str) -> dict:
    company_id = _require_company(access)
    clean_name = _clean_text(supplier_name)
    normalized = _normalized_name(clean_name)
    if not normalized:
        raise MachineryError("Enter the supplier name.")
    client = get_supabase_client()
    assert_company_owner(client, access.user_id, company_id)
    existing = (
        client.table("company_suppliers")
        .select("supplier_id,supplier_name,categories,active")
        .eq("company_id", company_id)
        .eq("normalized_name", normalized)
        .limit(1)
        .execute()
    ).data or []
    categories = sorted(set((existing[0].get("categories") or []) + ["production_services"])) if existing else ["production_services"]
    rows = (
        client.table("company_suppliers")
        .upsert(
            {
                "company_id": company_id,
                "supplier_name": clean_name,
                "normalized_name": normalized,
                "categories": categories,
                "active": True,
                "updated_at": _now(),
            },
            on_conflict="company_id,normalized_name",
        )
        .execute()
    ).data or []
    if not rows:
        raise MachineryError("The supplier could not be saved.")
    return rows[0]


def save_supplier_service(
    access: CompanyAccess,
    *,
    supplier_id: str,
    machine_code: str,
    pricing_method: str = "quote_only",
    pricing: Mapping[str, object] | None = None,
    typical_lead_time_days: object = None,
    preferred: bool = True,
) -> dict:
    company_id = _require_company(access)
    if machine_code not in MACHINE_SPEC_BY_CODE:
        raise MachineryError("Unknown machinery catalog item.")
    client = get_supabase_client()
    assert_company_owner(client, access.user_id, company_id)
    supplier_rows = (
        client.table("company_suppliers")
        .select("supplier_id")
        .eq("company_id", company_id)
        .eq("supplier_id", supplier_id)
        .eq("active", True)
        .limit(1)
        .execute()
    ).data or []
    if not supplier_rows:
        raise PermissionError("Supplier is not available to this company.")
    clean_method, clean_pricing = _validate_pricing(pricing_method, pricing or {})
    lead_time = None
    if typical_lead_time_days not in (None, ""):
        try:
            lead_time = float(typical_lead_time_days)
        except (TypeError, ValueError) as exc:
            raise MachineryError("Lead time must be a number of days.") from exc
        if lead_time < 0:
            raise MachineryError("Lead time cannot be negative.")
    rows = (
        client.table("company_supplier_services")
        .upsert(
            {
                "company_id": company_id,
                "supplier_id": supplier_id,
                "machine_code": machine_code,
                "pricing_method": clean_method,
                "pricing": clean_pricing,
                "typical_lead_time_days": lead_time,
                "preferred": bool(preferred),
                "verified_at": _now(),
                "active": True,
                "updated_at": _now(),
            },
            on_conflict="company_id,supplier_id,machine_code",
        )
        .execute()
    ).data or []
    if not rows:
        raise MachineryError("The supplier service could not be saved.")
    return rows[0]


def deactivate_supplier_services(access: CompanyAccess, *, machine_code: str) -> None:
    """Deactivate current routing choices while retaining their audit history."""
    company_id = _require_company(access)
    if machine_code not in MACHINE_SPEC_BY_CODE:
        raise MachineryError("Unknown machinery catalog item.")
    client = get_supabase_client()
    assert_company_owner(client, access.user_id, company_id)
    (
        client.table("company_supplier_services")
        .update({"active": False, "preferred": False, "updated_at": _now()})
        .eq("company_id", company_id)
        .eq("machine_code", machine_code)
        .eq("active", True)
        .execute()
    )


def build_company_production_context(company_id: str, *, client=None) -> dict:
    """Build a bounded, deterministic snapshot for Estimation Agent input."""
    company_id = _clean_text(company_id)
    if not company_id:
        raise MachineryError("Company is required for production routing.")
    client = client or get_supabase_client()
    machinery = (
        client.table("company_machinery")
        .select("machine_code,availability_status,capabilities,pricing_method,pricing,accepts_external_work,verified_at")
        .eq("company_id", company_id)
        .eq("active", True)
        .execute()
    ).data or []
    for row in machinery:
        if row.get("machine_code") == "wood_cnc_router":
            level, explicit = effective_cnc_estimate_level(row)
            row["estimate_level"] = level
            row["estimate_level_explicit"] = explicit
    suppliers = (
        client.table("company_suppliers")
        .select("supplier_id,supplier_name")
        .eq("company_id", company_id)
        .eq("active", True)
        .execute()
    ).data or []
    supplier_names = {str(row["supplier_id"]): row.get("supplier_name") for row in suppliers}
    services = (
        client.table("company_supplier_services")
        .select("supplier_service_id,supplier_id,machine_code,capabilities,pricing_method,pricing,typical_lead_time_days,preferred,verified_at")
        .eq("company_id", company_id)
        .eq("active", True)
        .execute()
    ).data or []
    for row in services:
        row["supplier_name"] = supplier_names.get(str(row.get("supplier_id")))
    service_ids = [row["supplier_service_id"] for row in services if row.get("supplier_service_id")]
    offers: list[dict] = []
    if service_ids:
        offers = (
            client.table("company_service_offers")
            .select("service_offer_id,supplier_service_id,source_price,source_unit,currency,vat_included,setup_fee,minimum_charge,material_included,delivery_included,valid_from,confidence,created_at")
            .eq("company_id", company_id)
            .eq("status", "active")
            .in_("supplier_service_id", service_ids)
            .order("created_at", desc=True)
            .execute()
        ).data or []
    return {
        "schema_version": "machinery_context_v1",
        "generated_at": _now(),
        "company_id": company_id,
        "machines": machinery,
        "supplier_services": services,
        "active_supplier_offers": offers,
        "price_precedence": [
            "active_supplier_offer",
            "supplier_quote_history",
            "confirmed_in_house_rate",
            "regional_market_benchmark",
            "needs_review",
        ],
        "routing_rules": {
            "manual_fallback_requires_explicit_confirmation": True,
            "panel_material_manual_fallback_allowed": True,
            "metal_basic_cutting_requires_explicit_confirmation": True,
            "wood_cnc_default_sheet_materials": [
                "MDF",
                "Particleboard / LDSP",
                "Plywood",
                "Melamine-faced board",
            ],
            "powder_coating_requires": ["finish_powder_booth", "finish_powder_oven"],
        },
    }
