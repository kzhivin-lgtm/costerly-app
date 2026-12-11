from __future__ import annotations

from use_cases.company_contact_links import format_contact_phone as _format_israeli_phone

import base64
from concurrent.futures import CancelledError, Future, ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from html import escape
import json
import logging
from math import isfinite
from pathlib import Path
import re
import time
from typing import TYPE_CHECKING, Callable
from urllib.parse import urlsplit
from uuid import uuid4

import streamlit as st
from streamlit.runtime.scriptrunner import get_script_run_ctx

from db.company_access import assert_company_owner
from db.supabase_client import get_supabase_client
from observability.runtime import LABOR_BUILD_VERSION, new_runtime_trace
from agents.schemas.price_source_schema import CANONICAL_UNIT_CODES, PRICE_SOURCE_CATEGORIES
from styles.company_profile import apply_company_profile_css
from state.company_credentials import CONTACT_EMAIL_CLAIM, SCOPED_AUTH_DOMAIN
from styles.object_detail import apply_object_detail_css
from ui import company_metrics_view
from ui.company_labor_bridge import company_labor_bridge
from ui.company_metrics_bridge import company_metrics_bridge
from ui.js_guards import (
    install_company_bank_details_input_guard,
    install_company_contacts_input_guard,
    install_company_logo_picker_guard,
    install_company_metrics_input_guard,
    install_company_profile_save_feedback,
    install_price_source_notice_guard,
    install_price_source_processing_guard,
    install_price_source_remove_guard,
    install_upload_dragover_guard,
)
from use_cases.email_addresses import is_valid_email_address
from use_cases.company_logo import (
    CompanyLogoError,
    NormalizedCompanyLogo,
    load_company_logo_bytes,
    normalize_company_logo,
    persist_company_logo,
)
from use_cases.price_sources import (
    PRICE_CATALOG_DEPARTMENTS,
    PriceSourceError,
    accepted_price_source_uploads,
    invalid_price_source_uploads,
    canonical_price_source_category,
    create_price_source_download_url,
    list_material_jobs,
    list_price_catalog,
    list_price_sources,
    list_unresolved_price_source_rows,
    load_price_source_bytes,
    load_price_source_rows,
    process_price_source,
    price_source_row_canonical_name,
    price_source_vat_rate,
    remove_price_source_row,
    render_price_source_preview,
    save_price_source_supplier_settings,
    split_price_source_uploads,
    validate_price_source_upload_selection,
)
from use_cases.price_source_runtime import (
    active_price_source_job,
    cancel_price_source_job,
    submit_price_lists_projection_jobs,
    submit_price_source_batch_job,
    submit_price_source_job,
    submit_price_source_purge_job,
    submit_price_source_row_save_job,
)
from use_cases.machinery import (
    CNC_ESTIMATE_LEVEL_DEFAULT,
    CNC_ESTIMATE_LEVEL_KEY,
    CNC_ESTIMATE_LEVELS,
    CNC_OPERATOR_RATE_KIND,
    INDUSTRY_LABELS,
    PROFILE_COSTING_MACHINE_CODES,
    PROFILE_MACHINE_SPECS,
    SHEET_PROCESSING_MACHINE_CODES,
    SUBCONTRACTOR_MACHINE_CODES,
    MachineryError,
    create_or_get_supplier,
    deactivate_company_machinery,
    deactivate_supplier_services,
    list_company_machinery,
    list_company_suppliers,
    list_supplier_services,
    save_company_machinery,
    save_supplier_service,
)

if TYPE_CHECKING:
    from state.company_auth import CompanyAccess


logger = logging.getLogger(__name__)


def _price_source_failure_message(error: Exception) -> str:
    """Give the owner actionable extraction diagnostics without dumping a trace."""
    detail = " ".join(str(error).split())[:280]
    if not detail:
        detail = "No error detail was returned."
    return f"Price extraction failed ({type(error).__name__}): {detail}"


PROFILE_COLUMNS = (
    "company_id,company_name,legal_name,legal_name_hebrew,"
    "company_registration_number,vat_file_number,public_email,public_phone,"
    "website_url,address_street,address_house_number,address_city,"
    "address_postal_code,address_country,linkedin_url,instagram_url,facebook_url,google_maps_url,waze_url,"
    "bank_name,bank_number,branch_number,account_number,iban,swift,logo_url"
)
PROFILE_FIELDS = tuple(
    field for field in PROFILE_COLUMNS.split(",") if field not in {"company_id", "logo_url"}
)
CONTACT_VALIDATION_FIELDS = (
    "public_email",
    "public_phone",
    "website_url",
    "address_postal_code",
    "facebook_url",
    "linkedin_url",
    "instagram_url",
    "google_maps_url",
    "waze_url",
)
BANK_DETAILS_VALIDATION_FIELDS = (
    "company_registration_number",
    "bank_number",
    "branch_number",
    "account_number",
    "iban",
    "swift",
)
_SOCIAL_CONTACT_HOSTS = {
    "facebook_url": {"facebook.com", "www.facebook.com"},
    "linkedin_url": {"linkedin.com", "www.linkedin.com"},
    "instagram_url": {"instagram.com", "www.instagram.com"},
}
PRICING_SETTING_FIELDS = (
    "vat_percent",
    "warranty_reserve_percent",
    "management_buffer_percent",
    "consumables_percent",
    "packaging_percent",
    "paint_consumables_percent",
    "sale_price_markup_percent",
    "advance_payment_percent",
    "delivery_percent",
    "installation_percent",
)
PRICING_MINIMUM_FIELDS = ("delivery_minimum", "installation_minimum")
METRIC_SETTING_INSERT_DEFAULTS = {
    "vat_percent": 18,
    "employer_load_percent": 25,
    "labor_contingency_percent": 10,
    "warranty_reserve_percent": 5,
    "management_buffer_percent": 5,
    "design_bureau_commission_percent": 0,
    "production_workers": 12,
    "workdays_per_month": 21,
    "hours_per_day": 8,
    "sale_price_markup_percent": 30,
    "delivery_percent": 3,
    "installation_percent": 10,
    "consumables_percent": 5,
    "packaging_percent": 1,
    "paint_consumables_percent": 10,
}
METRIC_GROUPS = (
    (
        "Facility / Rent / Arnona",
        (
            ("rent_facilities_cost", "Rent"),
            ("arnona_facilities_cost", "Arnona"),
            ("maintenance_fee_facilities_cost", "Maintenance fee"),
        ),
    ),
    (
        "Utilities / Safety",
        (
            ("electricity_utilities_cost", "Electricity"),
            ("water_utilities_cost", "Water"),
            ("compressed_air_gas_utilities_cost", "Compressed air / gas"),
            ("insurance_safety_fire_utilities_cost", "Insurance / safety / fire"),
        ),
    ),
    (
        "Machinery / Equipment",
        (
            ("equipment_depreciation_machinery_cost", "Equipment depreciation"),
            ("machine_consumables_wear_machinery_cost", "Machine consumables / wear"),
        ),
    ),
    (
        "Software / Shop Supplies / Waste",
        (
            ("software_subscriptions_admin_cost", "Software subscriptions"),
            ("shop_supplies_cleaning_admin_cost", "Shop supplies / cleaning"),
            ("waste_removal_admin_cost", "Waste removal"),
        ),
    ),
    (
        "Other Spendings",
        (("other_spendings_cost", "Other spendings"),),
    ),
)
METRIC_MONTHLY_FIELDS = tuple(
    field for _group, rows in METRIC_GROUPS for field, _label in rows
)
LABOR_DEPARTMENTS = {
    "management": "Management",
    "office": "Office",
    "production": "Production",
}
LABOR_POSITIONS = {
    "management": (
        ("owner_director", "Owner / Director"),
        ("general_manager", "General Manager"),
        ("project_manager", "Project Manager"),
        ("production_manager", "Production Manager"),
    ),
    "office": (
        ("accountant", "Accountant"),
        ("office_administrator", "Office Administrator"),
        ("estimator", "Estimator"),
        ("sales_manager", "Sales Manager"),
        ("designer_draftsperson", "Designer"),
    ),
    "production": (
        ("carpenter", "Carpenter"),
        ("welder", "Welder"),
        ("cnc_operator", "CNC Operator"),
        ("painter_finisher", "Painter"),
        ("installer", "Installer"),
        ("general_worker", "Worker"),
    ),
}
LABOR_LEGACY_POSITION_LABELS = {
    "cabinetmaker_joiner": "Carpenter",
}
LABOR_PAY_TYPES = {
    "monthly_salary": "Monthly Salary",
    "hourly_rate": "Hourly Rate",
}
LABOR_EMPLOYEE_COLUMNS = (
    "employee_id,company_id,worker_name,department,position_code,"
    "pay_type,gross_monthly_salary,gross_hourly_rate,monthly_hours,"
    "employment_factor,total_hourly_cost,total_monthly_cost,deleted_at,created_at"
)
LABOR_DEFAULT_EMPLOYMENT_FACTOR = 1.25
LABOR_EMPLOYMENT_FACTOR_HELP = (
    "**Includes:**\n"
    "- Employer pension\n"
    "- Severance pay\n"
    "- National Insurance (Bituach Leumi)\n"
    "- Vacation and public holidays\n"
    "- Sick leave\n"
    "- Recuperation pay\n\n"
    "**Excludes:**\n"
    "- Overtime\n"
    "- Shabbat and holiday premiums\n"
    "- Bonuses\n"
    "- Meals"
)


def _current_access(access: CompanyAccess) -> CompanyAccess:
    from state.company_auth import current_company_access

    fresh = current_company_access()
    if (
        fresh is None
        or fresh.user_id != access.user_id
        or fresh.company_id is None
        or fresh.company_id != access.company_id
    ):
        raise PermissionError("Company access changed. Please sign in again.")
    return fresh


def _clean(value: object) -> str:
    return str(value or "").strip()


def _optional(value: object) -> str | None:
    cleaned = _clean(value)
    return cleaned or None


def _brand_mark() -> str:
    try:
        return Path("assets/brand/costelry_mark_indigo.svg").read_text()
    except OSError:
        return ""


IN_HOUSE_PRICING_OPTIONS = {
    "unknown": ("Not provided", "unknown", None),
    "hourly": ("Per machine hour", "hourly", None),
    "sheet": ("Per sheet", "per_sheet", None),
    "part": ("Per part", "per_part", None),
    "job": ("Per job", "per_job", None),
    "quote_only": ("Quote each job", "quote_only", None),
}
SUPPLIER_PRICING_OPTIONS = {
    "quote_only": ("Quote each job", "quote_only", None),
    "hourly": ("Per machine hour", "hourly", "supplier_quote"),
    "sheet": ("Per sheet", "per_sheet", "supplier_quote"),
    "part": ("Per part", "per_part", "supplier_quote"),
    "job": ("Per job", "per_job", "supplier_quote"),
    "unknown": ("Not provided", "unknown", None),
}
MACHINERY_PRICING_LABELS = {
    "unknown": "Not provided",
    "hourly": "Per machine hour",
    "per_sheet": "Per sheet",
    "per_part": "Per part",
    "per_job": "Per job",
    "quote_only": "Quote each job",
}
CNC_ESTIMATE_LEVEL_LABELS = {
    1: "1 · Minimum reserve",
    2: "2 · Low reserve",
    3: "3 · Standard reserve",
    4: "4 · High reserve",
    5: "5 · Maximum reserve",
}
CNC_ESTIMATE_LEVEL_COMMENTS = {
    1: "Minimum reserve",
    2: "Low reserve",
    3: "Standard reserve",
    4: "High reserve",
    5: "Maximum reserve",
}


def _machinery_field_default(saved: dict, key: str, fallback=None):
    return (saved.get("capabilities") or {}).get(key, fallback)


def _machinery_number_text(field, saved_value: object) -> str:
    if saved_value in (None, ""):
        return ""
    try:
        value = float(saved_value)
    except (TypeError, ValueError):
        return str(saved_value)
    if field.unit == "mm" and field.input_unit == "m":
        value /= 1000
    return f"{value:g}"


def _machinery_number_storage_value(field, entered_value: object) -> object:
    text = str(entered_value or "").strip().replace(" ", "").replace(",", ".")
    if not text:
        return ""
    try:
        value = float(text)
    except ValueError:
        return text
    if field.unit == "mm" and field.input_unit == "m":
        value *= 1000
    return value


def _render_machine_capability_widget(field, saved: dict, key_prefix: str) -> object:
    display_unit = field.input_unit or field.unit
    unit_label = f" ({display_unit})" if display_unit else ""
    label = f"{field.label}{unit_label}{' *' if field.required else ''}"
    widget_key = f"{key_prefix}_{field.key}"
    default = _machinery_field_default(saved, field.key)
    if field.kind == "number":
        entered = st.text_input(
            label,
            value=_machinery_number_text(field, default),
            placeholder="e.g. 2.8" if display_unit == "m" else "",
            key=widget_key,
        )
        return _machinery_number_storage_value(field, entered)
    if field.kind == "multiselect":
        selected = st.pills(
            label,
            list(field.options),
            default=[item for item in (default or []) if item in field.options],
            selection_mode="multi",
            key=widget_key,
            width="stretch",
        )
        return list(selected or [])
    if field.kind == "boolean":
        return st.checkbox(label, value=bool(default), key=widget_key)
    return st.text_input(
        label,
        value=str(default or ""),
        key=widget_key,
    )


def _render_machine_capability_fields(
    spec,
    saved: dict,
    key_prefix: str,
    *,
    fields=None,
) -> dict:
    values: dict[str, object] = {}
    fields = list(fields if fields is not None else spec.fields)
    for start in range(0, len(fields), 3):
        columns = st.columns(3)
        for column, field in zip(columns, fields[start : start + 3]):
            with column:
                values[field.key] = _render_machine_capability_widget(
                    field, saved, key_prefix
                )
    return values


def _render_machinery_pricing(
    saved: dict,
    key_prefix: str,
    *,
    supplier: bool = False,
    method_column=None,
    options=None,
) -> tuple[str, dict]:
    saved_method = str(saved.get("pricing_method") or "unknown")
    saved_kind = str((saved.get("pricing") or {}).get("rate_kind") or "")
    options = options or (
        SUPPLIER_PRICING_OPTIONS if supplier else IN_HOUSE_PRICING_OPTIONS
    )
    selected_key = next(
        (
            key for key, (_label, method, rate_kind) in options.items()
            if method == saved_method
            and (rate_kind is None or rate_kind == saved_kind)
        ),
        "quote_only" if supplier else "unknown",
    )
    if method_column is None:
        method_column = st.columns(3)[0]
    with method_column:
        option_key = st.selectbox(
            "Supplier pricing method" if supplier else "Costing method",
            list(options),
            index=list(options).index(selected_key),
            format_func=lambda value: options[value][0],
            key=f"{key_prefix}_pricing_method",
        )
    _label, method, rate_kind = options[option_key]
    values: dict[str, object] = {}
    if method in {"hourly", "per_sheet", "per_part", "per_job"}:
        saved_pricing = saved.get("pricing") or {}
        preserved_in_house_kind = (
            saved_kind
            if saved_method == method
            and saved_kind in {"internal_cost", "customer_price"}
            else "internal_cost"
        )
        values["rate_kind"] = (
            rate_kind if supplier else preserved_in_house_kind
        )
        rate_columns = st.columns(3)
        with rate_columns[0]:
            values["rate"] = st.number_input(
                "Rate *",
                min_value=0.0,
                value=float(saved_pricing.get("rate") or 0),
                step=1.0,
                key=f"{key_prefix}_rate",
            )
        with rate_columns[1]:
            values["currency"] = st.text_input(
                "Currency *",
                value=str(saved_pricing.get("currency") or "ILS"),
                max_chars=3,
                key=f"{key_prefix}_currency",
            )
        with rate_columns[2]:
            values["setup_fee"] = st.number_input(
                "Setup fee",
                min_value=0.0,
                value=float(saved_pricing.get("setup_fee") or 0),
                step=1.0,
                key=f"{key_prefix}_setup_fee",
            )
        minimum_columns = st.columns(3)
        with minimum_columns[0]:
            values["minimum_charge"] = st.number_input(
                "Minimum charge",
                min_value=0.0,
                value=float(saved_pricing.get("minimum_charge") or 0),
                step=1.0,
                key=f"{key_prefix}_minimum_charge",
            )
    return method, values


def _render_cnc_operator_rate(
    saved: dict,
    key_prefix: str,
    *,
    method_column,
) -> tuple[str, dict]:
    saved_method = str(saved.get("pricing_method") or "unknown")
    saved_pricing = saved.get("pricing") or {}
    currency = str(saved_pricing.get("currency") or "ILS").upper()
    saved_rate = saved_pricing.get("rate") if saved_method == "hourly" else ""
    widget_key = f"{key_prefix}_operator_rate"
    with method_column:
        entered_rate = st.text_input(
            f"Operator rate / hour ({currency})",
            value=(
                _labor_form_number(saved_rate, decimals=0, grouped=True)
                if saved_rate not in (None, "")
                else ""
            ),
            help="Enter the operator's base hourly wage. Estimation adds employer costs separately.",
            key=widget_key,
            on_change=_format_grouped_number_input,
            args=(widget_key,),
        )
    normalized_rate = (
        str(entered_rate or "")
        .strip()
        .replace("\u202f", "")
        .replace(" ", "")
        .replace(",", "")
    )
    if not normalized_rate:
        return "unknown", {}
    pricing: dict[str, object] = {
        "rate": normalized_rate,
        "currency": currency,
        "rate_kind": CNC_OPERATOR_RATE_KIND,
    }
    for key in ("setup_fee", "minimum_charge"):
        if saved_pricing.get(key) not in (None, ""):
            pricing[key] = saved_pricing[key]
    return "hourly", pricing


def _mark_cnc_estimate_level_explicit(flag_key: str) -> None:
    st.session_state[flag_key] = True


def _render_cnc_estimate_level(
    saved: dict,
    key_prefix: str,
    *,
    route: str,
    column,
) -> int | None:
    saved_route = str(saved.get("availability_status") or "")
    saved_pricing = saved.get("pricing") or {}
    raw_saved_level = (
        saved_pricing.get(CNC_ESTIMATE_LEVEL_KEY)
        if saved_route == route
        else None
    )
    saved_level = (
        int(raw_saved_level)
        if raw_saved_level in CNC_ESTIMATE_LEVELS
        else None
    )
    widget_key = f"{key_prefix}_{route}_estimate_level"
    explicit_key = f"{widget_key}_explicit"
    displayed_level = st.session_state.get(
        widget_key,
        saved_level or CNC_ESTIMATE_LEVEL_DEFAULT,
    )
    if displayed_level not in CNC_ESTIMATE_LEVELS:
        displayed_level = CNC_ESTIMATE_LEVEL_DEFAULT
    slider_label = (
        "Estimate reserve "
        f":gray[{CNC_ESTIMATE_LEVEL_COMMENTS[int(displayed_level)]}]"
    )
    with column:
        selected_level = st.slider(
            slider_label,
            min_value=min(CNC_ESTIMATE_LEVELS),
            max_value=max(CNC_ESTIMATE_LEVELS),
            value=saved_level or CNC_ESTIMATE_LEVEL_DEFAULT,
            step=1,
            help=(
                "Choose how much reserve to include in the CNC cost estimate. "
                "Level 1 gives the lowest estimate with the least reserve. "
                "Level 5 gives the highest estimate with the most reserve. "
                "Level 3 is the standard setting"
            ),
            key=widget_key,
            on_change=_mark_cnc_estimate_level_explicit,
            args=(explicit_key,),
        )
    if saved_level is None and not st.session_state.get(explicit_key, False):
        return None
    return int(selected_level)


def _render_member_machinery(machine_rows: dict[str, dict], service_rows: list[dict], supplier_names: dict[str, str]) -> None:
    configured = [spec for spec in PROFILE_MACHINE_SPECS if spec.code in machine_rows]
    if not configured:
        st.info("Machinery has not been configured yet")
        return
    for industry, title in INDUSTRY_LABELS.items():
        group = [spec for spec in configured if spec.industry == industry]
        if not group:
            continue
        st.subheader(title)
        for spec in group:
            row = machine_rows[spec.code]
            status = "In-house" if row.get("availability_status") == "in_house" else "Not in-house"
            with st.expander(f"{spec.display_name} · {status}"):
                capabilities = row.get("capabilities") or {}
                for field in spec.fields:
                    value = capabilities.get(field.key)
                    if value not in (None, "", []):
                        display_unit = field.input_unit or field.unit
                        display_value = (
                            _machinery_number_text(field, value)
                            if field.kind == "number" else value
                        )
                        suffix = f" {display_unit}" if display_unit else ""
                        st.markdown(f"**{field.label}:** {display_value}{suffix}")
                pricing_method = str(row.get("pricing_method") or "unknown")
                if pricing_method != "unknown":
                    st.markdown(f"**Pricing:** {MACHINERY_PRICING_LABELS.get(pricing_method, pricing_method)}")
                if spec.code == "wood_cnc_router":
                    estimate_level = (row.get("pricing") or {}).get(
                        CNC_ESTIMATE_LEVEL_KEY
                    )
                    explicit_level = estimate_level in CNC_ESTIMATE_LEVELS
                    effective_level = (
                        int(estimate_level)
                        if explicit_level
                        else CNC_ESTIMATE_LEVEL_DEFAULT
                    )
                    default_suffix = "" if explicit_level else " (default)"
                    st.markdown(
                        "**Estimate level:** "
                        f"{CNC_ESTIMATE_LEVEL_LABELS[effective_level]}{default_suffix}"
                    )
                matching = [service for service in service_rows if service.get("machine_code") == spec.code]
                for service in matching:
                    supplier_name = supplier_names.get(str(service.get("supplier_id")), "Supplier")
                    st.markdown(f"**Regular subcontractor:** {supplier_name}")


def _machinery_saved_summary(
    spec,
    saved: dict,
    services: list[dict],
    supplier_names: dict[str, str],
) -> str:
    status = str(saved.get("availability_status") or "")
    if status == "not_in_house":
        matching = next(
            (
                service
                for service in services
                if service.get("machine_code") == spec.code
            ),
            None,
        )
        if matching:
            name = supplier_names.get(str(matching.get("supplier_id")), "Supplier")
            return f"Subcontractor: {name}"
        return ""
    if status != "in_house":
        return ""

    capabilities = saved.get("capabilities") or {}
    details: list[str] = []
    dimensions: list[tuple[str, str]] = []
    multi_added = False
    for field in spec.fields:
        value = capabilities.get(field.key)
        if value in (None, "", []):
            continue
        if field.kind == "number" and len(dimensions) < 2:
            unit = field.input_unit or field.unit or ""
            dimensions.append((_machinery_number_text(field, value), unit))
        elif field.kind == "multiselect" and not multi_added:
            details.append(", ".join(str(item) for item in value[:3]))
            multi_added = True
    if len(dimensions) >= 2 and dimensions[0][1] == dimensions[1][1]:
        details.insert(
            0,
            f"{dimensions[0][0]} × {dimensions[1][0]} {dimensions[0][1]}".strip(),
        )
    elif dimensions:
        details.insert(0, f"{dimensions[0][0]} {dimensions[0][1]}".strip())
    return " · ".join(["In-house", *details[:2]])


def _render_owner_machinery(
    access: CompanyAccess,
    machine_rows: dict[str, dict],
    services: list[dict],
    supplier_names: dict[str, str],
) -> None:
    draft_state_key = f"company_machinery_draft:{access.company_id}"
    stored_drafts = st.session_state.get(draft_state_key)
    if not isinstance(stored_drafts, dict):
        stored_drafts = {}
    drafts: list[dict[str, object]] = []
    for industry, title in INDUSTRY_LABELS.items():
        with st.container(key=f"company_machinery_group_{industry}", border=True):
            st.markdown(
                '<div class="company-machinery-table-head">'
                f'<span>{escape(title)}</span>'
                '<span>Available in-house?</span>'
                '<span aria-hidden="true"></span>'
                '</div>',
                unsafe_allow_html=True,
            )
            for spec in (
                item for item in PROFILE_MACHINE_SPECS if item.industry == industry
            ):
                persisted = machine_rows.get(spec.code, {})
                persisted_status = str(persisted.get("availability_status") or "")
                stored_draft = stored_drafts.get(spec.code)
                saved = dict(persisted)
                if isinstance(stored_draft, dict):
                    draft_availability = str(stored_draft.get("availability") or "Not answered")
                    saved["availability_status"] = {
                        "Yes": "in_house", "No": "not_in_house",
                    }.get(draft_availability, "")
                    saved["capabilities"] = dict(stored_draft.get("capabilities") or {})
                    saved["pricing_method"] = str(stored_draft.get("pricing_method") or "unknown")
                    saved["pricing"] = dict(stored_draft.get("pricing") or {})
                    if stored_draft.get("estimate_level") is not None:
                        saved["pricing"][CNC_ESTIMATE_LEVEL_KEY] = stored_draft.get("estimate_level")
                saved_status = str(saved.get("availability_status") or "")
                initial = {
                    "in_house": "Yes",
                    "not_in_house": "No",
                }.get(saved_status, "Not answered")
                row_key = f"machinery_{spec.code}"
                detail_open_key = f"{row_key}_detail_open"
                previous_availability_key = f"{row_key}_previous_availability"
                availability_widget_key = f"{row_key}_availability"
                availability_only = (
                    not spec.fields
                    and spec.code not in PROFILE_COSTING_MACHINE_CODES
                    and spec.code not in SUBCONTRACTOR_MACHINE_CODES
                )
                if detail_open_key not in st.session_state:
                    st.session_state[detail_open_key] = False
                if previous_availability_key not in st.session_state:
                    st.session_state[previous_availability_key] = initial
                with st.container(key=f"{row_key}_row"):
                    name_column, answer_column, toggle_column = st.columns(
                        [1.45, 1, 0.13], gap="small"
                    )
                    with name_column:
                        st.markdown(
                            f'<div class="company-machinery-name">{escape(spec.display_name)}</div>',
                            unsafe_allow_html=True,
                        )
                        summary = _machinery_saved_summary(
                            spec, saved, services, supplier_names
                        )
                        if summary:
                            st.markdown(
                                '<div class="company-machinery-summary">'
                                f'{escape(summary)}</div>',
                                unsafe_allow_html=True,
                            )
                    with answer_column:
                        availability = st.segmented_control(
                            f"{spec.display_name}: available in-house?",
                            ["Not answered", "Yes", "No"],
                            default=initial,
                            key=availability_widget_key,
                            label_visibility="collapsed",
                            width="stretch",
                        )
                        availability_class = {
                            "Yes": "yes",
                            "No": "no",
                        }.get(availability, "not-answered")
                        st.markdown(
                            '<span class="machinery-availability-state '
                            f'machinery-selected-{availability_class}"></span>',
                            unsafe_allow_html=True,
                        )
                    availability_changed = (
                        availability != st.session_state[previous_availability_key]
                    )
                    with toggle_column:
                        if (
                            not availability_only
                            and (
                                availability == "Yes"
                                or (
                                    availability == "No"
                                    and spec.code in SUBCONTRACTOR_MACHINE_CODES
                                )
                            )
                            and st.button(
                                "⌃" if st.session_state[detail_open_key] else "⌄",
                                key=f"{row_key}_toggle",
                            )
                        ):
                            st.session_state[detail_open_key] = not st.session_state[
                                detail_open_key
                            ]
                if availability_changed:
                    st.session_state[detail_open_key] = (
                        availability != "Not answered"
                    )
                    st.session_state[previous_availability_key] = availability
                matching_services = [
                    service for service in services
                    if service.get("machine_code") == spec.code
                ]
                current_supplier_name = (
                    supplier_names.get(str(matching_services[0].get("supplier_id")), "")
                    if matching_services else ""
                )
                if isinstance(stored_draft, dict):
                    current_supplier_name = str(
                        stored_draft.get("subcontractor_name") or ""
                    )
                draft = {
                    "machine_code": spec.code,
                    "availability": availability,
                    "saved_status": persisted_status,
                    "capabilities": dict(saved.get("capabilities") or {}),
                    "pricing_method": str(saved.get("pricing_method") or "unknown"),
                    "pricing": dict(saved.get("pricing") or {}),
                    "estimate_level": (
                        (saved.get("pricing") or {}).get(CNC_ESTIMATE_LEVEL_KEY)
                        if spec.code == "wood_cnc_router" else None
                    ),
                    "subcontractor_name": current_supplier_name,
                    "original_supplier_name": current_supplier_name,
                }
                if (
                    availability_only
                    or (
                        availability == "No"
                        and spec.code not in SUBCONTRACTOR_MACHINE_CODES
                    )
                ):
                    drafts.append(draft)
                    continue
                if (
                    availability == "Not answered"
                    or not st.session_state[detail_open_key]
                ):
                    drafts.append(draft)
                    continue

                with st.container(key=f"{row_key}_detail"):
                    capabilities: dict[str, object] = {}
                    pricing_method = "unknown"
                    pricing: dict[str, object] = {}
                    estimate_level = None
                    subcontractor_name = ""
                    if availability == "Yes":
                        technical_fields = [
                            field for field in spec.fields
                            if field.kind not in {"multiselect", "boolean"}
                        ]
                        selector_fields = [
                            field for field in spec.fields
                            if field.kind == "multiselect"
                        ]
                        boolean_fields = [
                            field for field in spec.fields
                            if field.kind == "boolean"
                        ]
                        capabilities.update(
                            _render_machine_capability_fields(
                                spec,
                                saved,
                                row_key,
                                fields=technical_fields,
                            )
                        )
                        shows_costing = spec.code in PROFILE_COSTING_MACHINE_CODES
                        defer_costing = bool(
                            shows_costing and boolean_fields and not selector_fields
                        )
                        if len(selector_fields) == 1 and shows_costing:
                            selector_column, method_column = st.columns([2, 1])
                            with selector_column:
                                field = selector_fields[0]
                                capabilities[field.key] = _render_machine_capability_widget(
                                    field, saved, row_key
                                )
                            pricing_method, pricing = _render_machinery_pricing(
                                saved, row_key, method_column=method_column
                            )
                        elif selector_fields or (shows_costing and not defer_costing):
                            second_row = st.columns(3)
                            for index, field in enumerate(selector_fields[:2]):
                                with second_row[index]:
                                    capabilities[field.key] = (
                                        _render_machine_capability_widget(
                                            field, saved, row_key
                                        )
                                    )
                            if shows_costing:
                                pricing_method, pricing = _render_machinery_pricing(
                                    saved,
                                    row_key,
                                    method_column=second_row[
                                        min(len(selector_fields), 2)
                                    ],
                                )
                            if len(selector_fields) > 2:
                                capabilities.update(
                                    _render_machine_capability_fields(
                                        spec,
                                        saved,
                                        row_key,
                                        fields=selector_fields[2:],
                                    )
                                )
                        if boolean_fields and not defer_costing:
                            checkbox_row = st.columns(3)
                            for index, field in enumerate(boolean_fields[:3]):
                                with checkbox_row[index]:
                                    capabilities[field.key] = (
                                        _render_machine_capability_widget(
                                            field, saved, row_key
                                        )
                                    )
                        if defer_costing:
                            if spec.code == "wood_cnc_router":
                                costing_row = st.columns([1, 2])
                                pricing_method, pricing = _render_cnc_operator_rate(
                                    saved,
                                    row_key,
                                    method_column=costing_row[0],
                                )
                                estimate_level = _render_cnc_estimate_level(
                                    saved,
                                    row_key,
                                    route="in_house",
                                    column=costing_row[1],
                                )
                                checkbox_row = st.columns(3)
                                for index, field in enumerate(boolean_fields[:3]):
                                    with checkbox_row[index]:
                                        capabilities[field.key] = (
                                            _render_machine_capability_widget(
                                                field, saved, row_key
                                            )
                                        )
                            else:
                                detail_row = st.columns(3)
                                first_column_count = (
                                    2 if len(boolean_fields) >= 3 else 1
                                )
                                with detail_row[0]:
                                    for field in boolean_fields[:first_column_count]:
                                        capabilities[field.key] = (
                                            _render_machine_capability_widget(
                                                field, saved, row_key
                                            )
                                        )
                                with detail_row[1]:
                                    for field in boolean_fields[first_column_count:]:
                                        capabilities[field.key] = (
                                            _render_machine_capability_widget(
                                                field, saved, row_key
                                            )
                                        )
                                pricing_method, pricing = _render_machinery_pricing(
                                    saved,
                                    row_key,
                                    method_column=detail_row[2],
                                )
                    else:
                        detail_columns = st.columns(3)
                        supplier_column = detail_columns[0]
                        if spec.code in SUBCONTRACTOR_MACHINE_CODES:
                            with supplier_column:
                                no_supplier = "__no_supplier__"
                                add_supplier = "__add_supplier__"
                                existing_names = sorted(
                                    {
                                        name.strip()
                                        for name in supplier_names.values()
                                        if name.strip()
                                    },
                                    key=str.casefold,
                                )
                                if (
                                    current_supplier_name
                                    and current_supplier_name not in existing_names
                                ):
                                    existing_names.append(current_supplier_name)
                                supplier_options = [
                                    no_supplier,
                                    *existing_names,
                                    add_supplier,
                                ]
                                selected_supplier = (
                                    current_supplier_name
                                    if current_supplier_name
                                    else no_supplier
                                )
                                supplier_choice = st.selectbox(
                                    "Regular subcontractor",
                                    supplier_options,
                                    index=supplier_options.index(selected_supplier),
                                    format_func=lambda value: {
                                        no_supplier: "No regular subcontractor",
                                        add_supplier: "Add new subcontractor...",
                                    }.get(value, value),
                                    key=f"{row_key}_supplier_choice",
                                )
                            if supplier_choice == add_supplier:
                                with detail_columns[2]:
                                    subcontractor_name = st.text_input(
                                        "New subcontractor name",
                                        key=f"{row_key}_new_supplier",
                                    )
                            elif supplier_choice != no_supplier:
                                subcontractor_name = supplier_choice
                        if (
                            spec.code == "wood_cnc_router"
                            and saved_status == "not_in_house"
                        ):
                            estimate_level = _render_cnc_estimate_level(
                                saved,
                                row_key,
                                route="not_in_house",
                                column=detail_columns[1],
                            )
                draft.update({
                    "capabilities": capabilities,
                    "pricing_method": pricing_method,
                    "pricing": pricing,
                    "estimate_level": estimate_level,
                    "subcontractor_name": subcontractor_name,
                })
                drafts.append(draft)

    st.session_state[draft_state_key] = {
        str(draft["machine_code"]): dict(draft) for draft in drafts
    }
    if not st.button(
        "Save",
        key="company_machinery_save_all",
        type="primary",
        use_container_width=True,
    ):
        return
    sheet_processing_changed = False
    try:
        for draft in drafts:
            machine_code = str(draft["machine_code"])
            availability = str(draft["availability"])
            if availability == "Not answered":
                if not draft.get("saved_status"):
                    continue
                deactivate_company_machinery(access, machine_code=machine_code)
                sheet_processing_changed |= machine_code in SHEET_PROCESSING_MACHINE_CODES
                deactivate_supplier_services(access, machine_code=machine_code)
                continue
            status = "in_house" if availability == "Yes" else "not_in_house"
            desired_pricing = dict(draft.get("pricing") or {})
            if draft.get("estimate_level") is not None:
                desired_pricing[CNC_ESTIMATE_LEVEL_KEY] = draft.get("estimate_level")
            if status == draft.get("saved_status"):
                if status == "in_house" and (
                    dict(draft.get("capabilities") or {})
                    == dict(machine_rows.get(machine_code, {}).get("capabilities") or {})
                    and str(draft.get("pricing_method") or "unknown")
                    == str(machine_rows.get(machine_code, {}).get("pricing_method") or "unknown")
                    and desired_pricing
                    == dict(machine_rows.get(machine_code, {}).get("pricing") or {})
                ):
                    continue
                if status == "not_in_house" and (
                    str(draft.get("subcontractor_name") or "").strip()
                    == str(draft.get("original_supplier_name") or "").strip()
                    and draft.get("estimate_level")
                    == (machine_rows.get(machine_code, {}).get("pricing") or {}).get(
                        CNC_ESTIMATE_LEVEL_KEY
                    )
                ):
                    continue
            supplier_id = ""
            subcontractor_name = str(draft.get("subcontractor_name") or "").strip()
            if status == "not_in_house" and subcontractor_name:
                supplier = create_or_get_supplier(access, subcontractor_name)
                supplier_id = str(supplier["supplier_id"])
            save_company_machinery(
                access,
                machine_code=machine_code,
                availability_status=status,
                capabilities=dict(draft.get("capabilities") or {}),
                pricing_method=str(draft.get("pricing_method") or "unknown"),
                pricing=dict(draft.get("pricing") or {}),
                accepts_external_work=False,
                estimate_level=draft.get("estimate_level"),
            )
            sheet_processing_changed |= machine_code in SHEET_PROCESSING_MACHINE_CODES
            deactivate_supplier_services(access, machine_code=machine_code)
            if status == "not_in_house" and supplier_id:
                save_supplier_service(
                    access,
                    supplier_id=supplier_id,
                    machine_code=machine_code,
                    pricing_method="quote_only",
                )
        st.session_state.pop(f"company_machinery_snapshot:{access.company_id}", None)
        _invalidate_profile_read(access, "machinery")
        st.session_state.pop(draft_state_key, None)
        st.session_state[f"company_machinery_notice:{access.company_id}"] = (
            "Machinery saved"
        )
        st.rerun(scope="fragment")
    except (MachineryError, PermissionError) as exc:
        _profile_save_ack(access, "machinery", ok=False)
        st.error(str(exc))
    except Exception:
        _profile_save_ack(access, "machinery", ok=False)
        logger.exception("Company machinery batch save failed")
        st.error("Machinery settings could not be saved. Check the values and try again")
    finally:
        if sheet_processing_changed:
            comparisons = st.session_state.get("labor_v1_comparisons", {})
            for identity in list(comparisons):
                if identity[0] == access.company_id:
                    comparisons.pop(identity, None)


@st.fragment
def _render_machinery(access: CompanyAccess) -> None:
    st.markdown('<div class="company-machinery-active"></div>', unsafe_allow_html=True)
    notice = st.session_state.pop(
        f"company_machinery_notice:{access.company_id}", None
    )
    if notice:
        _profile_save_ack(access, "machinery")
    snapshot_key = f"company_machinery_snapshot:{access.company_id}"
    snapshot = st.session_state.get(snapshot_key)
    if not isinstance(snapshot, dict):
        try:
            snapshot = _profile_prepared_read(
                access, "machinery", lambda: _fetch_profile_machinery(access),
            )
            st.session_state[snapshot_key] = snapshot
        except Exception:
            st.error("Machinery settings are unavailable right now. Try again after the database update")
            return
    rows = list(snapshot.get("rows") or [])
    suppliers = list(snapshot.get("suppliers") or [])
    services = list(snapshot.get("services") or [])
    machine_rows = {str(row.get("machine_code")): row for row in rows}
    supplier_names = {str(row.get("supplier_id")): str(row.get("supplier_name") or "Supplier") for row in suppliers}
    if access.role != "owner":
        _render_member_machinery(machine_rows, services, supplier_names)
        return
    _render_owner_machinery(access, machine_rows, services, supplier_names)


def _fetch_company_profile(access: CompanyAccess) -> dict:
    rows = (
        get_supabase_client().table("companies")
        .select(PROFILE_COLUMNS)
        .eq("company_id", access.company_id)
        .limit(1)
        .execute()
    ).data or []
    if not rows:
        raise PermissionError("Company profile is unavailable.")
    return rows[0]


def load_company_profile(access: CompanyAccess) -> dict:
    return _profile_prepared_read(access, "company", lambda: _fetch_company_profile(access))


@st.cache_data(ttl=300, show_spinner=False)
def _load_company_metrics_by_id(company_id: str) -> tuple[dict, dict]:
    client = get_supabase_client()
    settings_rows = (
        client.table("overhead_settings")
        .select("company_id," + ",".join(PRICING_SETTING_FIELDS + PRICING_MINIMUM_FIELDS))
        .eq("company_id", company_id)
        .limit(1)
        .execute()
    ).data or []
    try:
        monthly_rows = (
            client.table("overhead_monthly")
            .select("company_id," + ",".join(METRIC_MONTHLY_FIELDS))
            .eq("company_id", company_id)
            .limit(1)
            .execute()
        ).data or []
    except Exception as exc:
        if "other_spendings_cost" not in str(exc):
            raise
        legacy_fields = tuple(
            field for field in METRIC_MONTHLY_FIELDS if field != "other_spendings_cost"
        )
        monthly_rows = (
            client.table("overhead_monthly")
            .select("company_id," + ",".join(legacy_fields))
            .eq("company_id", company_id)
            .limit(1)
            .execute()
        ).data or []
    settings = settings_rows[0] if settings_rows else {"company_id": company_id}
    monthly = monthly_rows[0] if monthly_rows else {"company_id": company_id}
    from db.repositories import fetch_company_management_payroll
    monthly['management_administration_cost'] = fetch_company_management_payroll(client, company_id)
    settings.setdefault("vat_percent", 18)
    return settings, monthly


def load_company_metrics(access: CompanyAccess) -> tuple[dict, dict]:
    return _load_company_metrics_by_id(str(access.company_id))


def _contact_url(value: object, *, allowed_hosts: set[str] | None = None) -> str:
    """Return a display/storage URL without a protocol, or raise for bad input."""
    text = _clean(value)
    if not text:
        return ""
    if not text.isascii():
        raise ValueError("Contact URLs must use Latin characters.")
    if any(character.isspace() for character in text):
        raise ValueError("Invalid contact URL.")

    parsed = urlsplit(text if "://" in text else f"https://{text}")
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Invalid contact URL.")
    host = parsed.hostname.lower().rstrip(".")
    labels = host.split(".")
    if (
        len(labels) < 2
        or any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
               or not label.replace("-", "").isalnum() for label in labels)
    ):
        raise ValueError("Invalid contact URL.")
    if allowed_hosts is not None and host not in allowed_hosts:
        raise ValueError("Invalid social profile URL.")
    if allowed_hosts is not None and not parsed.path.strip("/"):
        raise ValueError("A social profile URL needs a profile path.")

    if host.startswith("www."):
        host = host[4:]
    normalized = host + (parsed.path or "")
    if parsed.query:
        normalized += f"?{parsed.query}"
    return normalized


def _normalize_israeli_phone(value: object) -> str:
    digits = "".join(character for character in _clean(value) if character.isdigit())
    if digits.startswith("972"):
        digits = digits[3:]
    elif digits.startswith("0"):
        digits = digits[1:]
    if len(digits) not in {8, 9} or not digits or digits[0] not in "2345789":
        raise ValueError("Invalid Israeli phone number.")
    return f"+972{digits}"


def normalize_company_contact_values(values: dict[str, object]) -> dict[str, object]:
    """Validate supplied Contact fields and return their canonical stored values."""
    normalized: dict[str, object] = {}
    public_email = _clean(values.get("public_email")) if "public_email" in values else None
    if public_email is not None:
        if public_email and (not public_email.isascii() or not is_valid_email_address(public_email)):
            raise ValueError("Enter a valid official email address.")
        normalized["public_email"] = public_email

    if "public_phone" in values:
        phone = _clean(values.get("public_phone"))
        normalized["public_phone"] = _normalize_israeli_phone(phone) if phone else ""
    if "website_url" in values:
        normalized["website_url"] = _contact_url(values.get("website_url"))
    if "address_postal_code" in values:
        postal_code = _clean(values.get("address_postal_code"))
        if postal_code and (not postal_code.isdigit() or len(postal_code) != 7):
            raise ValueError("Invalid postal code.")
        normalized["address_postal_code"] = postal_code
    from use_cases.company_contact_links import MAP_HOSTS, contact_link
    for field in MAP_HOSTS:
        if field in values:
            normalized[field] = contact_link(field, values[field]).removeprefix('https://')
    for field, hosts in _SOCIAL_CONTACT_HOSTS.items():
        if field in values:
            normalized[field] = _contact_url(values.get(field), allowed_hosts=hosts)
    return normalized


def company_contact_validation_errors(values: dict[str, object]) -> set[str]:
    """Return every invalid submitted Contact field, without stopping at the first."""
    invalid_fields: set[str] = set()
    for field in CONTACT_VALIDATION_FIELDS:
        if field not in values:
            continue
        try:
            normalize_company_contact_values({field: values[field]})
        except ValueError:
            invalid_fields.add(field)
    return invalid_fields


def _normalized_bank_digits(value: object, *, exact_length: int | None = None) -> str:
    text = _clean(value)
    if text and not text.isdigit():
        raise ValueError("Bank number fields may contain digits only.")
    if exact_length is not None and len(text) != exact_length:
        raise ValueError("Company registration number must contain nine digits.")
    return text


def _normalized_bic(value: object) -> str:
    text = "".join(_clean(value).split()).upper()
    if text and not re.fullmatch(
        r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?", text
    ):
        raise ValueError("Invalid BIC.")
    return text


def _normalized_iban(value: object) -> str:
    text = "".join(_clean(value).split()).upper()
    if not text:
        return ""
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", text):
        raise ValueError("Invalid IBAN.")
    remainder = 0
    for character in text[4:] + text[:4]:
        digits = character if character.isdigit() else str(ord(character) - ord("A") + 10)
        for digit in digits:
            remainder = (remainder * 10 + int(digit)) % 97
    if remainder != 1:
        raise ValueError("Invalid IBAN.")
    return text


def normalize_company_bank_details(values: dict[str, object]) -> dict[str, object]:
    """Validate Bank Details and return their canonical stored values."""
    normalized: dict[str, object] = {}
    if "company_registration_number" in values:
        normalized["company_registration_number"] = _normalized_bank_digits(
            values.get("company_registration_number"), exact_length=9
        )
    for field in ("bank_number", "branch_number", "account_number"):
        if field in values:
            normalized[field] = _normalized_bank_digits(values.get(field))
    if "iban" in values:
        normalized["iban"] = _normalized_iban(values.get("iban"))
    if "swift" in values:
        normalized["swift"] = _normalized_bic(values.get("swift"))
    return normalized


def company_bank_details_validation_errors(values: dict[str, object]) -> set[str]:
    """Return all invalid submitted Bank Details fields in one pass."""
    invalid_fields: set[str] = set()
    for field in BANK_DETAILS_VALIDATION_FIELDS:
        if field not in values:
            continue
        try:
            normalize_company_bank_details({field: values[field]})
        except ValueError:
            invalid_fields.add(field)
    return invalid_fields


def save_company_profile(access: CompanyAccess, values: dict[str, object]) -> dict:
    fresh = _current_access(access)
    payload = {
        field: _optional(values[field])
        for field in PROFILE_FIELDS
        if field in values
    }
    if not payload:
        raise ValueError("No company details were provided.")

    if "company_name" in values:
        company_name = _clean(values.get("company_name"))
        if not company_name:
            raise ValueError("Company name is required.")
        payload["company_name"] = company_name

    payload.update({
        field: _optional(value)
        for field, value in normalize_company_contact_values(payload).items()
    })
    payload.update({
        field: _optional(value)
        for field, value in normalize_company_bank_details(payload).items()
    })

    client = get_supabase_client()
    assert_company_owner(client, fresh.user_id, fresh.company_id)
    result = (
        client.table("companies")
        .update(payload)
        .eq("company_id", fresh.company_id)
        .execute()
    )
    rows = result.data or []
    if len(rows) != 1 or str(rows[0].get("company_id")) != fresh.company_id:
        raise RuntimeError("The company profile was not saved.")
    _invalidate_profile_read(fresh, "company")
    return rows[0]


def save_company_metrics(
    access: CompanyAccess,
    settings_values: dict[str, object],
    monthly_values: dict[str, object],
) -> None:
    fresh = _current_access(access)
    client = get_supabase_client()
    assert_company_owner(client, fresh.user_id, fresh.company_id)

    monthly_payload = {"company_id": fresh.company_id}
    for field in METRIC_MONTHLY_FIELDS:
        value = float(monthly_values.get(field) or 0)
        if value < 0:
            raise ValueError("Monthly overhead costs cannot be negative.")
        monthly_payload[field] = int(round(value))

    monthly_update = {key: value for key, value in monthly_payload.items() if key != "company_id"}
    monthly_rows = (
        client.table("overhead_monthly")
        .update(monthly_update)
        .eq("company_id", fresh.company_id)
        .execute()
    ).data or []
    if not monthly_rows:
        client.table("overhead_monthly").insert(monthly_payload).execute()
    _load_company_metrics_by_id.clear()
    _invalidate_object_overhead_context(fresh.company_id)


def save_company_pricing(access: CompanyAccess, values: dict[str, object]) -> None:
    fresh = _current_access(access)
    client = get_supabase_client()
    assert_company_owner(client, fresh.user_id, fresh.company_id)
    payload: dict[str, int | float | None] = {}
    for field in PRICING_SETTING_FIELDS:
        if field == "advance_payment_percent":
            raw = values.get(field)
            if raw is None or raw == "":
                payload[field] = None
                continue
            if isinstance(raw, bool):
                raise ValueError("Advance payment must be a whole percentage between 0 and 100")
            value = float(raw)
            if not value.is_integer() or not 0 <= value <= 100:
                raise ValueError("Advance payment must be a whole percentage between 0 and 100")
            payload[field] = int(value)
            continue
        value = float(values.get(field) or 0)
        if not 0 <= value <= 100:
            raise ValueError("Pricing percentages must be between 0 and 100.")
        normalized = round(value, 2)
        payload[field] = int(normalized) if normalized.is_integer() else normalized
    for field in PRICING_MINIMUM_FIELDS:
        if field not in values:
            continue
        value = float(values[field] or 0)
        if not isfinite(value) or not 0 <= value < 1e12:
            raise ValueError("Minimum delivery and installation amounts must be finite and non-negative.")
        payload[field] = round(value, 2)
    rows = (
        client.table("overhead_settings")
        .update(payload)
        .eq("company_id", fresh.company_id)
        .execute()
    ).data or []
    if not rows:
        client.table("overhead_settings").insert({
            "company_id": fresh.company_id,
            **METRIC_SETTING_INSERT_DEFAULTS,
            **payload,
        }).execute()
    _load_company_metrics_by_id.clear()
    _invalidate_object_overhead_context(fresh.company_id)


def _invalidate_object_overhead_context(company_id: str) -> None:
    _load_company_metrics_by_id.clear(str(company_id))
    affected = set()
    for identity, comparison in st.session_state.get("labor_v1_comparisons", {}).items():
        if str(identity[0]) == str(company_id):
            comparison.pop("overhead_context", None)
            affected.add(identity[2])
    for estimate_id, data in st.session_state.get("objects_estimation_data_cache", {}).items():
        if str(data.get("company_id")) == str(company_id):
            affected.add(estimate_id)
    for (estimate_id, _), data in st.session_state.get("object_detail_data_cache", {}).items():
        if str(data.get("company_id")) == str(company_id):
            affected.add(estimate_id)
    st.session_state.setdefault("objects_estimation_cache_dirty", set()).update(affected)
    st.session_state.setdefault("object_detail_data_cache_dirty", set()).update(affected)


def save_company_contacts(
    access: CompanyAccess, name: str, public_email: str, public_phone: str
) -> dict:
    """Keep the original focused update contract for existing callers."""
    fresh = _current_access(access)
    name = name.strip()
    if not name:
        raise ValueError("Company name is required.")
    contacts = normalize_company_contact_values({
        "public_email": public_email,
        "public_phone": public_phone,
    })
    client = get_supabase_client()
    assert_company_owner(client, fresh.user_id, fresh.company_id)
    result = (
        client.table("companies")
        .update({
            "company_name": name,
            "public_email": contacts["public_email"] or None,
            "public_phone": contacts["public_phone"] or None,
        })
        .eq("company_id", fresh.company_id)
        .execute()
    )
    rows = result.data or []
    if len(rows) != 1 or str(rows[0].get("company_id")) != fresh.company_id:
        raise RuntimeError("The company profile was not saved.")
    _invalidate_profile_read(fresh, "company")
    return rows[0]


def load_company_members(access: CompanyAccess) -> list[dict]:
    fresh = _current_access(access)
    return _profile_prepared_read(fresh, "members", lambda: _fetch_company_members(fresh))


def _fetch_company_members(fresh: CompanyAccess) -> list[dict]:
    client = get_supabase_client()
    rows = (
        client.table("company_members")
        .select("user_id,role")
        .eq("company_id", fresh.company_id)
        .execute()
    ).data or []
    members = []
    for row in rows:
        user_id = str(row["user_id"])
        try:
            response = client.auth.admin.get_user_by_id(user_id)
            metadata = getattr(response.user, "app_metadata", None) or {}
            email = str(metadata.get(CONTACT_EMAIL_CLAIM) or response.user.email or "Email unavailable")
        except Exception:
            email = fresh.email if user_id == fresh.user_id else "Email unavailable"
        members.append({
            "User ID": user_id,
            "Email": email,
            "Role": "Company Admin" if row["role"] == "owner" else "Team Member",
        })
    return sorted(
        members,
        key=lambda item: (item["Role"] != "Company Admin", item["Email"].lower()),
    )


def _owner_access(access: CompanyAccess) -> tuple[CompanyAccess, object]:
    fresh = _current_access(access)
    if fresh.role != "owner":
        raise PermissionError("Only the company owner can access employee costs.")
    client = get_supabase_client()
    assert_company_owner(client, fresh.user_id, fresh.company_id)
    return fresh, client


@st.cache_data(ttl=60, show_spinner=False)
def _load_company_employees_by_id(company_id: str) -> list[dict]:
    client = get_supabase_client()
    return (
        client.table("company_employees")
        .select(LABOR_EMPLOYEE_COLUMNS)
        .eq("company_id", company_id)
        .is_("deleted_at", "null")
        .order("worker_name")
        .execute()
    ).data or []


def load_company_employees(access: CompanyAccess) -> list[dict]:
    # ``access`` was resolved from the authenticated session in this same app
    # run. Repeating the privileged owner lookup here added a network roundtrip
    # to every form-widget rerun. Mutations still revalidate through
    # ``_owner_access`` immediately before writing.
    if access.role != "owner" or not access.company_id:
        raise PermissionError("Only the company owner can access employee costs.")
    return _profile_prepared_read(
        access, "employees", lambda: _load_company_employees_by_id(str(access.company_id)),
    )


def add_company_employee(
    access: CompanyAccess,
    *,
    worker_name: str,
    department: str,
    position_code: str,
    pay_type: str,
    gross_monthly_salary: float = 0,
    gross_hourly_rate: float = 0,
    monthly_hours: float = 0,
    employment_factor: float = LABOR_DEFAULT_EMPLOYMENT_FACTOR,
    total_hourly_cost: float = 0,
    total_monthly_cost: float = 0,
) -> dict:
    payload = _company_employee_payload(
        worker_name=worker_name,
        department=department,
        position_code=position_code,
        pay_type=pay_type,
        gross_monthly_salary=gross_monthly_salary,
        gross_hourly_rate=gross_hourly_rate,
        monthly_hours=monthly_hours,
        employment_factor=employment_factor,
        total_hourly_cost=total_hourly_cost,
        total_monthly_cost=total_monthly_cost,
    )
    fresh, client = _owner_access(access)
    result = client.table("company_employees").insert({
        "company_id": fresh.company_id,
        **payload,
    }).execute()
    rows = result.data or []
    if len(rows) != 1 or str(rows[0].get("company_id")) != fresh.company_id:
        raise RuntimeError("The worker was not added.")
    _load_company_employees_by_id.clear()
    _invalidate_profile_read(fresh, "employees")
    _invalidate_object_overhead_context(fresh.company_id)
    return rows[0]


def _company_employee_payload(
    *,
    worker_name: str,
    department: str,
    position_code: str,
    pay_type: str,
    gross_monthly_salary: float = 0,
    gross_hourly_rate: float = 0,
    monthly_hours: float = 0,
    employment_factor: float = LABOR_DEFAULT_EMPLOYMENT_FACTOR,
    total_hourly_cost: float = 0,
    total_monthly_cost: float = 0,
) -> dict:
    worker_name = _clean(worker_name)
    if not worker_name:
        raise ValueError("Worker name is required.")
    if department not in LABOR_DEPARTMENTS:
        raise ValueError("Select a valid department.")
    allowed_positions = {code for code, _label in LABOR_POSITIONS[department]}
    if position_code not in allowed_positions:
        raise ValueError("Select a valid position for this department.")
    if pay_type not in LABOR_PAY_TYPES:
        raise ValueError("Select a valid pay type.")
    factor = round(float(employment_factor or 0), 2)
    if factor <= 0:
        raise ValueError("Employment factor must be greater than zero.")

    payload = {
        "worker_name": worker_name,
        "department": department,
        "position_code": position_code,
        "pay_type": pay_type,
        "gross_monthly_salary": None,
        "gross_hourly_rate": None,
        "monthly_hours": None,
        "employment_factor": factor,
        "total_hourly_cost": None,
        "total_monthly_cost": None,
    }
    if pay_type == "monthly_salary":
        salary_value = float(gross_monthly_salary or 0)
        salary = int(salary_value)
        if salary <= 0:
            raise ValueError("Monthly salary must be greater than zero.")
        if salary_value != salary:
            raise ValueError("Monthly salary must be a whole number.")
        monthly_cost = round(
            float(total_monthly_cost or (salary * factor)),
            2,
        )
        if monthly_cost <= 0:
            raise ValueError("Total monthly cost must be greater than zero.")
        payload["gross_monthly_salary"] = salary
        payload["total_monthly_cost"] = monthly_cost
    else:
        hourly_rate_value = float(gross_hourly_rate or 0)
        hourly_rate = int(hourly_rate_value)
        hours_value = float(monthly_hours or 0)
        hours = int(hours_value)
        if hourly_rate <= 0:
            raise ValueError("Hourly rate must be greater than zero.")
        if hourly_rate_value != hourly_rate:
            raise ValueError("Hourly rate must be a whole number.")
        if hours <= 0:
            raise ValueError("Average hours per month must be greater than zero.")
        if hours_value != hours:
            raise ValueError("Average hours per month must be a whole number.")
        hourly_cost = round(
            float(total_hourly_cost or (hourly_rate * factor)),
            2,
        )
        monthly_cost = round(
            float(total_monthly_cost or (hourly_rate * hours * factor)),
            2,
        )
        if hourly_cost <= 0:
            raise ValueError("Total hourly cost must be greater than zero.")
        if monthly_cost <= 0:
            raise ValueError("Total monthly cost must be greater than zero.")
        payload["gross_hourly_rate"] = hourly_rate
        payload["monthly_hours"] = hours
        payload["total_hourly_cost"] = hourly_cost
        payload["total_monthly_cost"] = monthly_cost
    return payload


def update_company_employee(
    access: CompanyAccess,
    employee_id: str,
    **values: object,
) -> dict:
    employee_id = _clean(employee_id)
    if not employee_id:
        raise ValueError("Select a worker to edit.")
    payload = _company_employee_payload(**values)
    fresh, client = _owner_access(access)
    result = (
        client.table("company_employees")
        .update(payload)
        .eq("company_id", fresh.company_id)
        .eq("employee_id", employee_id)
        .execute()
    )
    rows = result.data or []
    if (
        len(rows) != 1
        or str(rows[0].get("company_id")) != fresh.company_id
        or str(rows[0].get("employee_id")) != employee_id
    ):
        raise RuntimeError("The worker was not updated.")
    _load_company_employees_by_id.clear()
    _invalidate_profile_read(fresh, "employees")
    _invalidate_object_overhead_context(fresh.company_id)
    return rows[0]


def archive_company_employee(access: CompanyAccess, employee_id: str) -> dict:
    employee_id = _clean(employee_id)
    if not employee_id:
        raise ValueError("Select a worker to remove.")
    fresh, client = _owner_access(access)
    result = (
        client.table("company_employees")
        .update({"deleted_at": datetime.now(timezone.utc).isoformat()})
        .eq("company_id", fresh.company_id)
        .eq("employee_id", employee_id)
        .is_("deleted_at", "null")
        .execute()
    )
    rows = result.data or []
    if (
        len(rows) != 1
        or str(rows[0].get("company_id")) != fresh.company_id
        or str(rows[0].get("employee_id")) != employee_id
    ):
        raise RuntimeError("The worker was not removed.")
    _load_company_employees_by_id.clear()
    _invalidate_profile_read(fresh, "employees")
    _invalidate_object_overhead_context(fresh.company_id)
    return rows[0]


def _text_input(
    profile: dict,
    label: str,
    field: str,
    *,
    widget_key: str | None = None,
    **kwargs,
) -> str:
    return st.text_input(
        label,
        value=_clean(profile.get(field)),
        key=widget_key or f"profile_{field}",
        **kwargs,
    )


def _profile_save_button(label: str) -> bool:
    """Render the single emphasized Save action used by every Profile form."""
    action = label.removeprefix("Save ").lower().replace(" ", "_")
    return st.form_submit_button(label, key=f"profile_save_{action}", type="primary", use_container_width=True)



def _read_only_group(title: str, items: list[tuple[str, object]]) -> None:
    rows = "".join(
        '<div class="company-profile-readonly-item">'
        f'<span>{escape(label)}</span><strong>{escape(_clean(value) or "Not set")}</strong></div>'
        for label, value in items
    )
    st.markdown(
        f'<section class="company-profile-readonly"><h3>{escape(title)}</h3>'
        f'<div class="company-profile-readonly-grid">{rows}</div></section>',
        unsafe_allow_html=True,
    )


def _profile_save_ack(access: CompanyAccess, action: str, *, ok: bool = True) -> None:
    """An invisible receipt emitted only after an existing persistence result."""
    if ok:
        from ui.objects_workflow import invalidate_proposal
        for estimate_id, data in st.session_state.get('objects_estimation_data_cache', {}).items():
            if str(data.get('company_id')) == str(access.company_id):
                invalidate_proposal(estimate_id)
    st.markdown(
        '<span style="display:none" data-profile-save-ack="' + uuid4().hex
        + '" data-profile-save-company="' + escape(str(access.company_id), quote=True)
        + '" data-profile-save-action="' + escape(action, quote=True)
        + '" data-profile-save-ok="' + str(ok).lower() + '"></span>',
        unsafe_allow_html=True,
    )


def _save_profile_section(
    access: CompanyAccess,
    values: dict[str, object],
    *,
    success_message: str,
) -> None:
    action = success_message.removesuffix(" saved").lower().replace(" ", "_")
    try:
        save_company_profile(access, values)
        _profile_save_ack(access, action)
    except ValueError as exc:
        _profile_save_ack(access, action, ok=False)
        st.error(str(exc))
    except PermissionError:
        _profile_save_ack(access, action, ok=False)
        st.error("Only the company owner can save these details.")
    except Exception:
        _profile_save_ack(access, action, ok=False)
        st.error("Company details were not saved. Try again in a moment.")


@st.cache_data(ttl=300, show_spinner=False)
def _load_company_logo_preview(company_id: str, reference: str) -> bytes | None:
    return load_company_logo_bytes(
        client=get_supabase_client(),
        company_id=company_id,
        reference=reference,
    )


def _logo_preview_html(png_bytes: bytes | None) -> str:
    if png_bytes:
        source = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
        body = f'<img src="{source}" alt="Company logo preview" />'
    else:
        body = "<span>Logo</span>"
    return f'<div class="company-logo-preview">{body}</div>'


def _pending_company_logo(uploaded_file, trace=None) -> tuple[NormalizedCompanyLogo | None, str | None]:
    source = uploaded_file.getvalue()
    digest = hashlib.sha256(source).hexdigest()
    pending = st.session_state.get("_company_logo_pending")
    if isinstance(pending, dict) and pending.get("digest") == digest:
        return pending.get("logo"), pending.get("error")

    started_at = time.perf_counter()
    try:
        logo = normalize_company_logo(source)
    except CompanyLogoError as exc:
        duration_ms = (time.perf_counter() - started_at) * 1000
        if trace is not None:
            trace.event(
                "server.company_logo_normalize",
                status="error",
                duration_ms=duration_ms,
                metadata={
                    "source_bytes": len(source),
                    "error_type": type(exc).__name__,
                },
            )
        st.session_state._company_logo_pending = {
            "digest": digest,
            "logo": None,
            "error": str(exc),
        }
        return None, str(exc)

    if trace is not None:
        trace.event(
            "server.company_logo_normalize",
            duration_ms=(time.perf_counter() - started_at) * 1000,
            metadata={
                "source_format": logo.source_format,
                "source_bytes": len(source),
                "source_width": logo.source_width,
                "source_height": logo.source_height,
                "content_width": logo.content_width,
                "content_height": logo.content_height,
                "output_bytes": len(logo.png_bytes),
            },
        )
    st.session_state._company_logo_pending = {
        "digest": digest,
        "logo": logo,
        "error": None,
    }
    return logo, None


def _save_company_logo(
    access: CompanyAccess,
    logo: NormalizedCompanyLogo,
    previous_reference: str | None,
    *,
    trace=None,
) -> None:
    fresh = _current_access(access)
    client = get_supabase_client()
    assert_company_owner(client, fresh.user_id, fresh.company_id)
    persist_company_logo(
        client=client,
        company_id=fresh.company_id,
        png_bytes=logo.png_bytes,
        previous_reference=previous_reference,
        trace=trace,
    )
    _invalidate_profile_read(fresh, "company")


def _render_company_logo_card(
    access: CompanyAccess,
    profile: dict,
    *,
    editable: bool,
    trace=None,
) -> None:
    reference = _clean(profile.get("logo_url"))
    current_logo = None
    if reference:
        try:
            if trace is None:
                current_logo = _load_company_logo_preview(str(access.company_id), reference)
            else:
                with trace.span("server.company_logo_load"):
                    current_logo = _load_company_logo_preview(str(access.company_id), reference)
        except Exception:
            logger.exception("Company logo preview load failed")

    with st.container(key="company_logo_card"):
        st.markdown(
            '<div class="company-logo-table-heading">Company Logo</div>',
            unsafe_allow_html=True,
        )
        with st.container(key="company_logo_body"):
            pending_logo = None
            pending_error = None
            uploaded_file = None
            notice = st.session_state.pop("_company_logo_notice", None)
            if editable:
                uploader_version = int(
                    st.session_state.get("_company_logo_uploader_version") or 0
                )
                uploader_key = f"company_logo_upload_{uploader_version}"
                selected_file = st.session_state.get(uploader_key)
                if selected_file is not None:
                    pending_logo, pending_error = _pending_company_logo(
                        selected_file,
                        trace=trace,
                    )

                def render_logo_uploader(container_key: str):
                    with st.container(key=container_key):
                        return st.file_uploader(
                            "Company logo",
                            type=["png", "svg", "pdf"],
                            accept_multiple_files=False,
                            key=uploader_key,
                            label_visibility="collapsed",
                        )

                preview = (
                    pending_logo.png_bytes
                    if pending_logo is not None
                    else current_logo
                )
                if preview is not None:
                    upload_column, preview_column = st.columns(
                        2,
                        gap="medium",
                        vertical_alignment="top",
                    )
                    with upload_column:
                        uploaded_file = render_logo_uploader(
                            "company_logo_pending_upload"
                        )
                    with preview_column:
                        st.markdown(
                            _logo_preview_html(preview),
                            unsafe_allow_html=True,
                        )
                else:
                    uploaded_file = render_logo_uploader("company_logo_empty_upload")

                if uploaded_file is not None and selected_file is None:
                    _pending_company_logo(uploaded_file, trace=trace)
                    _rerun_profile_fragment()
            elif current_logo is not None:
                st.markdown(_logo_preview_html(current_logo), unsafe_allow_html=True)

            if pending_error:
                st.error(pending_error)
            if notice:
                _profile_save_ack(access, "logo")

            button_label = "Change Logo" if reference else "Save Logo"
            if editable and reference:
                st.markdown(
                    '<div class="company-logo-change-mode" style="display:none"></div>',
                    unsafe_allow_html=True,
                )
                install_company_logo_picker_guard()
            if pending_logo is not None:
                st.markdown(
                    '<div class="company-logo-pending" style="display:none"></div>',
                    unsafe_allow_html=True,
                )
            logo_action_clicked = editable and st.button(
                button_label,
                key="save_company_logo",
                type="primary",
                use_container_width=True,
                disabled=pending_logo is None and not reference,
            )
            if logo_action_clicked and pending_logo is not None:
                try:
                    _save_company_logo(
                        access,
                        pending_logo,
                        reference,
                        trace=trace,
                    )
                except PermissionError:
                    _profile_save_ack(access, "logo", ok=False)
                    st.error("Only the company owner can save the logo.")
                except Exception:
                    _profile_save_ack(access, "logo", ok=False)
                    logger.exception("Company logo save failed")
                    st.error("The company logo was not saved. Try again in a moment.")
                else:
                    st.session_state.pop("_company_logo_pending", None)
                    st.session_state._company_logo_uploader_version = (
                        int(st.session_state.get("_company_logo_uploader_version") or 0) + 1
                    )
                    st.session_state._company_logo_notice = "Company logo saved"
                    _rerun_profile_fragment()


def _price_source_supplier(source: dict) -> str:
    summary = source.get("processing_summary") or source.get("summary") or {}
    if summary.get("source_origin") == "company_internal":
        return "Internal estimate"
    supplier = source.get("company_suppliers")
    if isinstance(supplier, dict):
        return str(supplier.get("supplier_name") or "Unknown supplier")
    if isinstance(supplier, list) and supplier:
        return str(supplier[0].get("supplier_name") or "Unknown supplier")
    return "Unknown supplier"


def _price_source_short_text(value: object, *, limit: int = 20) -> str:
    """Keep table cells compact while retaining the full value in title text."""
    text = str(value or "")
    return text if len(text) <= limit else f"{text[:limit - 1].rstrip()}…"


def _price_source_supplier_markup(value: object) -> str:
    full = str(value or "Unknown supplier")
    return (
        f'<span class="price-catalog-cell price-catalog-supplier" title="{escape(full)}">'
        f'{escape(_price_source_short_text(full))}</span>'
    )


def _price_source_review_supplier_markup(source: dict) -> str:
    """Show supplier and invoice identity together for Review decisions."""
    supplier = _price_source_supplier(source)
    invoice = _price_source_invoice_label(source)
    return (
        _price_source_supplier_markup(supplier)
        + f'<span class="price-review-source-invoice" title="{escape(invoice)}">'
        f'{escape(_price_source_short_text(invoice, limit=26))}</span>'
    )


def _price_catalog_number(value: object) -> str:
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return "0"
    text = f"{int(number + .5):,}"
    return text.replace(",", "\u202f")


def _price_catalog_value(row: dict) -> str:
    currency = str(row.get("currency") or "").upper()
    prefix = "₪" if currency == "ILS" else f"{currency} " if currency else ""
    unit = str(row.get("normalized_unit") or row.get("calculation_unit") or "")
    suffix = f" / {escape(unit)}" if unit else ""
    return f"{prefix}{_price_catalog_number(row.get('normalized_price'))}{suffix}"


def _price_source_vat_rate(source: dict | None) -> float | None:
    """Recompute VAT from source evidence, including legacy source summaries."""
    summary = (source or {}).get("processing_summary") or {}
    try:
        rate, _origin = price_source_vat_rate(
            document_date=(source or {}).get("document_date"),
            document_subtotal=summary.get("document_subtotal"),
            document_vat_amount=summary.get("document_vat_amount"),
            document_total=summary.get("document_total"),
        )
    except (TypeError, ValueError):
        return None
    return rate


def _price_source_amounts(
    row: dict,
    *,
    value_key: str,
    unit_key: str,
    source: dict | None,
) -> tuple[str, str]:
    """Display ex-VAT and VAT-inclusive values where the evidence proves both."""
    try:
        amount = float(row.get(value_key) or 0)
    except (TypeError, ValueError):
        return "Missing", "—"
    if amount <= 0:
        return "Missing", "—"
    currency = str(row.get("currency") or row.get("raw_currency") or "").upper()
    prefix = "₪" if currency == "ILS" else f"{currency} " if currency else ""
    unit = str(row.get(unit_key) or "")
    suffix = f" / {escape(unit)}" if unit else ""
    vat_included = row.get("vat_included")
    if vat_included is None:
        vat_included = row.get("raw_vat_included")
    rate = _price_source_vat_rate(source)
    if vat_included is True:
        including = amount
        excluding = amount / (1 + rate) if rate is not None else None
    else:
        excluding = amount
        including = amount * (1 + rate) if rate is not None else None
    format_value = lambda value: f"{prefix}{_price_catalog_number(value)}{suffix}"
    return format_value(excluding) if excluding is not None else "—", format_value(including) if including is not None else "—"


def _price_catalog_date(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return "—"
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime("%d.%m.%Y")
    except ValueError:
        return escape(text[:10])


def _price_catalog_count(count: int) -> str:
    return f"{count} {'price' if count == 1 else 'prices'}"


def _material_jobs_count(count: int) -> str:
    return f"{count} {'job' if count == 1 else 'jobs'}"


_PRICE_CATALOG_GRID = [0.24, 1.82, 0.9, 0.9, 1.25, 0.72, 0.46, 0.98]
_PRICE_REVIEW_GRID = [0.24, 1.68, 0.8, 0.9, 1.18, 0.72, 0.42, 0.9]


def _render_price_catalog_grid_header(item_label: str) -> None:
    """Render the one shared Price Lists table header for every department."""
    header = st.columns(_PRICE_CATALOG_GRID)
    for column, label in zip(
        header,
        ("", item_label, "Category", "Supplier", "Price", "Updated", "", ""),
    ):
        if label:
            column.markdown(
                f'<span class="price-source-row-label">{label}</span>',
                unsafe_allow_html=True,
            )


def _price_catalog_grid_columns():
    """Return the exact shared row grid used by materials and Supplier Operations."""
    return st.columns(_PRICE_CATALOG_GRID, vertical_alignment="center")


def _price_source_amount_markup(net_price: str, gross_price: str) -> str:
    """Render both VAT bases in one compact, consistently aligned cell."""
    return (
        f'<span class="price-catalog-cell price-catalog-cell-nowrap">{net_price}</span>'
        f'<span class="price-catalog-price-incl">({gross_price} incl. VAT)</span>'
    )


def _price_catalog_url_label(value: str) -> str:
    try:
        parsed = urlsplit(value)
    except ValueError:
        return value
    label = f"{parsed.netloc}{parsed.path}".rstrip("/")
    return label or value


def _price_source_category_label(value: str) -> str:
    return canonical_price_source_category(value)


def _price_source_department(category: str) -> str:
    return PRICE_CATALOG_DEPARTMENTS.get(canonical_price_source_category(category), "Wood")


def _price_source_department_label(value: str) -> str:
    return "Coating" if value == "Finishing" else value


def _price_source_material_types(source: dict) -> list[str]:
    summary = source.get("processing_summary") or {}
    values = summary.get("material_types") or []
    material_types = sorted(
        {
            canonical_price_source_category(str(value))
            for value in values
            if str(value).strip()
        },
        key=str.casefold,
    )
    if material_types:
        return material_types
    category = canonical_price_source_category(str(source.get("category") or "Other"))
    return [] if category == "Mixed" else [category]


def _price_source_classification(source: dict) -> tuple[str, str]:
    material_types = _price_source_material_types(source)
    departments = sorted(
        {
            PRICE_CATALOG_DEPARTMENTS.get(material_type, "Wood")
            for material_type in material_types
        }
    )
    department_label = (
        _price_source_department_label(departments[0])
        if len(departments) == 1
        else "Multiple departments"
    )
    material_label = material_types[0] if len(material_types) == 1 else "Mixed materials"
    return department_label, material_label


def _price_source_document_date(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").strftime("%m/%d/%y")
    except ValueError:
        return text


def _price_source_context_label(value: object) -> str:
    return {
        "public_list": "Public list",
        "supplier_quote": "Supplier quote",
        "customer_transaction": "Customer transaction",
        "internal_cost_estimate": "Internal cost estimate",
        "customer_sale": "Customer sale",
        "unknown": "Unknown context",
    }.get(str(value or ""), str(value or "").replace("_", " ").title())


def _price_source_document_type_label(value: object) -> str:
    labels = {
        "tax_invoice": "Invoice",
        "invoice": "Invoice",
        "price_list": "Price list",
        "supplier_web_page": "Supplier page",
        "internal_estimate": "Internal estimate",
        "customer_quote": "Customer quote",
    }
    return labels.get(str(value or ""), "Source document")


def _price_source_invoice_label(source: dict) -> str:
    """Prefer the business invoice identifier over an opaque upload filename."""
    summary = source.get("processing_summary") or source.get("summary") or {}
    document_number = str(summary.get("document_number") or "").strip()
    return document_number or str(source.get("source_name") or "")


def _price_source_file_format_label(source: dict) -> str:
    mime_type = str(source.get("mime_type") or "").casefold()
    known = {
        "application/pdf": "PDF",
        "image/jpeg": "JPG",
        "image/png": "PNG",
        "image/tiff": "TIFF",
        "image/heic": "HEIC",
        "text/csv": "CSV",
        "application/vnd.ms-excel": "XLS",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "XLSX",
        "text/html": "URL",
    }
    if mime_type in known:
        return known[mime_type]
    suffix = Path(str(source.get("source_name") or "")).suffix.lstrip(".").upper()
    return suffix or ("URL" if source.get("source_kind") == "url" else "File")


def _price_source_document_label(source: dict) -> str:
    return f"{_price_source_document_type_label(source.get('document_type'))}, {_price_source_file_format_label(source)}"


def _price_source_tc(value: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "TC unavailable"
    if number > 0 and number < 0.001:
        return "TC <0.001"
    return f"TC {number:.3f}"


def _price_source_money(value: object, currency: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    if number <= 0:
        return ""
    code = str(currency or "").upper()
    prefix = "₪" if code == "ILS" else f"{code} " if code else ""
    return f"{prefix}{_price_catalog_number(number)}"


def _price_source_row_material_type(row: dict, source: dict) -> str:
    evidence = row.get("evidence")
    if isinstance(evidence, dict) and evidence.get("material_type"):
        return canonical_price_source_category(str(evidence["material_type"]))
    return canonical_price_source_category(str(source.get("category") or "Other"))


def _price_source_direct_url(access: CompanyAccess, source: dict) -> str | None:
    if source.get("source_kind") == "url" and source.get("source_url"):
        return str(source["source_url"])
    source_id = str(source.get("source_id") or "")
    cache = st.session_state.setdefault("_price_source_direct_urls", {})
    cached = cache.get(source_id)
    now = time.monotonic()
    if isinstance(cached, dict) and float(cached.get("expires_at") or 0) > now:
        return str(cached.get("url") or "") or None
    try:
        url = create_price_source_download_url(
            access,
            str(source.get("storage_path") or ""),
            file_name=str(source.get("source_name") or "price-source"),
        )
    except Exception:
        logger.exception("Price source download URL creation failed")
        return None
    if url:
        cache[source_id] = {"url": url, "expires_at": now + 3300}
    return url


def _render_price_source_action(container, *, source_url: str, key: str) -> None:
    """Render the one compact source action used by every material row."""
    container.link_button(
        "↗",
        source_url,
        key=f"source_action_{key}",
        help="Open source",
    )


def _price_source_material_name_markup(canonical_name: object, original_name: object) -> str:
    """Render the common canonical-name plus immutable-evidence component."""
    canonical = str(canonical_name or original_name or "Price item").strip()
    original = str(original_name or "").strip()
    markup = f'<span class="price-catalog-material-name">{escape(canonical)}</span>'
    if original and original.casefold() != canonical.casefold():
        markup += f'  \n<span class="price-catalog-original-name">{escape(original)}</span>'
    return markup


@st.cache_data(ttl=60, show_spinner=False)
def _load_price_lists_snapshot(
    company_id: str,
    user_id: str,
    _access: CompanyAccess,
) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """Reuse a tenant-scoped read snapshot across fragment UI interactions."""
    if company_id != str(_access.company_id) or user_id != str(_access.user_id):
        raise PermissionError("Price snapshot access does not match the active company")
    return (
        list_price_sources(_access),
        list_price_catalog(_access),
        list_unresolved_price_source_rows(_access),
        list_material_jobs(_access),
    )


def _clear_price_lists_snapshot() -> None:
    _load_price_lists_snapshot.clear()
    st.session_state.pop("_price_lists_projection_state", None)


def _price_lists_projection_state(access: CompanyAccess) -> dict:
    """Return the current tenant-scoped asynchronous Price Lists projections."""
    identity = (str(access.company_id), str(access.user_id))
    state = st.session_state.get("_price_lists_projection_state")
    if isinstance(state, dict) and state.get("identity") == identity:
        return state
    state = {
        "identity": identity,
        "futures": submit_price_lists_projection_jobs(
            access=access,
            loaders={
                "sources": list_price_sources,
                "catalog": list_price_catalog,
                "review": list_unresolved_price_source_rows,
                "material_jobs": list_material_jobs,
            },
        ),
        "results": {},
        "errors": {},
        "refresh_futures": {},
        "refresh_generation": {},
        "completed_refreshes": {},
        "revision": 0,
    }
    st.session_state["_price_lists_projection_state"] = state
    return state


def _request_price_lists_projection_refresh(
    access: CompanyAccess,
    names: set[str],
) -> dict[str, int]:
    """Refresh changed Price List views without blanking unrelated projections."""
    loaders = {
        "catalog": list_price_catalog,
        "review": list_unresolved_price_source_rows,
        "sources": list_price_sources,
        "material_jobs": list_material_jobs,
    }
    state = _price_lists_projection_state(access)
    refresh_futures = state.setdefault("refresh_futures", {})
    generations = state.setdefault("refresh_generation", {})
    requested: dict[str, int] = {}
    for name in names:
        loader = loaders.get(name)
        if loader is None:
            continue
        generation = int(generations.get(name) or 0) + 1
        generations[name] = generation
        requested[name] = generation
        refresh_futures[name] = (
            generation,
            submit_price_lists_projection_jobs(access=access, loaders={name: loader})[name],
        )
    return requested


def _poll_price_lists_projections(access: CompanyAccess) -> tuple[dict, dict, dict]:
    """Collect completed projections without making the upload wait for reads."""
    state = _price_lists_projection_state(access)
    futures = state["futures"]
    results = state["results"]
    errors = state["errors"]
    for name, future in futures.items():
        if name in results or name in errors or not future.done():
            continue
        try:
            results[name] = future.result()
            state["revision"] = int(state.get("revision") or 0) + 1
        except Exception:
            logger.exception("Price Lists projection failed projection=%s", name)
            errors[name] = "Price Lists data could not be loaded. Try again."
            state["revision"] = int(state.get("revision") or 0) + 1
    refresh_futures = state.setdefault("refresh_futures", {})
    for name, (generation, future) in list(refresh_futures.items()):
        if not future.done():
            continue
        refresh_futures.pop(name, None)
        if generation != int(state.get("refresh_generation", {}).get(name) or 0):
            continue
        try:
            results[name] = future.result()
            errors.pop(name, None)
        except Exception:
            logger.exception("Price Lists refresh failed projection=%s", name)
            errors[name] = "Price Lists data could not be refreshed. Try again."
        completed_refreshes = state.get("completed_refreshes")
        if not isinstance(completed_refreshes, dict):
            completed_refreshes = {}
            state["completed_refreshes"] = completed_refreshes
        completed_refreshes[name] = generation
        state["revision"] = int(state.get("revision") or 0) + 1
    return results, errors, futures


_PROFILE_READ_EXECUTOR = ThreadPoolExecutor(max_workers=3, thread_name_prefix="profile-read")
_PROFILE_READ_TTL_SECONDS = 60


def _profile_preload_state(access: CompanyAccess) -> dict:
    identity = (str(access.company_id), str(access.user_id), str(access.role))
    state = st.session_state.get("company_profile_preload")
    if not isinstance(state, dict) or state.get("identity") != identity:
        if isinstance(state, dict):
            for entry in state["entries"].values():
                entry["future"].cancel()
        state = {"identity": identity, "entries": {}}
        st.session_state.company_profile_preload = state
    return state


def _invalidate_profile_read(access: CompanyAccess, name: str) -> None:
    entry = _profile_preload_state(access)["entries"].pop(name, None)
    if entry:
        entry["future"].cancel()


def _profile_prepared_read(access: CompanyAccess, name: str, loader: Callable):
    entries = _profile_preload_state(access)["entries"]
    entry = entries.get(name)
    if entry and time.monotonic() - entry["started_at"] < _PROFILE_READ_TTL_SECONDS:
        try:
            return deepcopy(entry["future"].result())
        except Exception:
            entries.pop(name, None)
            raise
    if entry:
        entry["future"].cancel()
    value = loader()
    future = Future()
    future.set_result(value)
    entries[name] = {"future": future, "started_at": time.monotonic()}
    return deepcopy(value)


def _fetch_profile_machinery(access: CompanyAccess) -> dict:
    return {
        "rows": list_company_machinery(access),
        "suppliers": list_company_suppliers(access),
        "services": list_supplier_services(access),
    }


def _start_post_overhead_warmup(access: CompanyAccess, *, trace=None) -> None:
    """Warm the remaining reads after Overhead, once per resource and identity."""
    entries = _profile_preload_state(access)["entries"]
    loaders = {
        "company": lambda: _fetch_company_profile(access),
        "members": lambda: _fetch_company_members(access),
        "machinery": lambda: _fetch_profile_machinery(access),
    }
    if access.role == "owner":
        loaders["employees"] = lambda: _load_company_employees_by_id(str(access.company_id))
    for name, loader in loaders.items():
        entry = entries.get(name)
        if entry and time.monotonic() - entry["started_at"] < _PROFILE_READ_TTL_SECONDS:
            continue
        if entry:
            entry["future"].cancel()
        entries[name] = {
            "future": _PROFILE_READ_EXECUTOR.submit(loader),
            "started_at": time.monotonic(),
        }
    state = _price_lists_projection_state(access) if access.role == "owner" else None
    if trace is not None:
        trace.event(
            "server.profile_post_overhead_warmup_started",
            metadata={
                "profile_futures": len(entries),
                "price_list_futures": len(state["futures"]) if state else 0,
            },
        )


def _render_price_lists_loading() -> None:
    st.markdown(
        '<div class="price-catalog-empty-row price-lists-projection-loading" '
        'role="status"><span class="price-lists-projection-spinner" '
        'aria-hidden="true"></span>Loading catalog<span class="costerly-waiting-dots">…</span></div>',
        unsafe_allow_html=True,
    )


def _set_price_review_page(page: int) -> None:
    st.session_state.price_review_page = page


def _cancel_price_source_row_edit() -> None:
    st.session_state.pop("_editing_price_source_row", None)
    st.session_state.pop("_price_source_action_location", None)


def _open_price_source_row_review(target: tuple[str, str]) -> None:
    """Open a review editor before the fragment reruns its projections."""
    st.session_state.pop("_selected_price_source_id", None)
    st.session_state["_editing_price_source_row"] = target
    st.session_state["_price_source_action_location"] = "review"


def _cancel_price_source_row_removal() -> None:
    st.session_state.pop("_removing_price_source_row", None)
    st.session_state.pop("_price_source_action_location", None)


def _start_price_source_purge_action(access: CompanyAccess, source_id: str) -> None:
    """Hide a source immediately, then finish its irreversible purge in background."""
    source_id = str(source_id)
    pending = st.session_state.setdefault("_price_source_purge_pending", {})
    if source_id in pending:
        return
    try:
        future = submit_price_source_purge_job(access=access, source_id=source_id)
    except Exception:
        logger.exception("Price source purge could not start")
        st.session_state._price_source_action_error = (
            "The source could not be removed. Try again"
        )
    else:
        pending[source_id] = future
        hidden = st.session_state.setdefault("_price_source_purging_ids", set())
        hidden.add(source_id)
        # The callback reruns Streamlit immediately. Preserve the interaction
        # surface the user is actively working in for consecutive deletes.
        st.session_state["_price_source_library_open_once"] = True


def _process_pending_price_source_purges() -> bool:
    """Complete optimistic source removals and restore a row only on failure."""
    pending = st.session_state.get("_price_source_purge_pending") or {}
    hidden = st.session_state.setdefault("_price_source_purging_ids", set())
    changed = False
    for source_id, future in list(pending.items()):
        if not isinstance(future, Future) or not future.done():
            continue
        changed = True
        pending.pop(source_id, None)
        try:
            result = future.result()
        except Exception:
            logger.exception("Price source purge failed source_id=%s", source_id)
            hidden.discard(source_id)
            st.session_state._price_source_action_error = (
                "The source could not be removed. It is visible again. Try again"
            )
        else:
            # Keep this boundary for the rest of the browser session. A
            # projection that began before the purge can finish after this
            # callback and must never reintroduce its deleted records.
            st.session_state.setdefault("_price_source_deleted_ids", set()).add(source_id)
            hidden.discard(source_id)
            state = st.session_state.get("_price_lists_projection_state") or {}
            # Do not force a full app rerun once the database worker returns.
            # The current snapshot already reflects the optimistic deletion,
            # so remove the deleted source from every loaded projection and
            # let the next ordinary refresh fetch the authoritative data.
            for name, records in (state.get("results") or {}).items():
                if isinstance(records, list):
                    state["results"][name] = _without_purging_price_source_records(
                        records, {source_id}
                    )
            st.session_state["_price_source_library_open_once"] = True
            st.session_state.pop("_price_source_notice", None)
            # The disappearing row is the only success acknowledgement for a
            # delete. Green terminal feedback is reserved for extraction runs.
    if not pending:
        st.session_state.pop("_price_source_purge_pending", None)
        if changed:
            # Optimistic filtering prevents jumps during a rapid delete run.
            # Catalog, Review, and Operations refresh after the final worker,
            # while Source Library stays available for more deletes.
            st.session_state["_price_source_purge_reconcile_requested"] = True
    if not hidden:
        st.session_state.pop("_price_source_purging_ids", None)
    return changed


def _start_price_source_purge_reconcile(access: CompanyAccess) -> bool:
    """Refresh deleted-source projections without closing Source Library."""
    if not st.session_state.get("_price_source_purge_reconcile_requested"):
        return False
    if _price_source_has_unsubmitted_selection():
        return False
    generations = _request_price_lists_projection_refresh(
        access, {"catalog", "review", "material_jobs"}
    )
    st.session_state["_price_source_purge_refresh_pending"] = {
        "generations": generations,
        "completed": set(),
    }
    st.session_state.pop("_price_source_purge_reconcile_requested", None)
    return True


def _settle_price_source_purge_reconcile() -> None:
    """Keep the central delete spinner until every affected view is fresh."""
    pending = st.session_state.get("_price_source_purge_refresh_pending")
    if not isinstance(pending, dict):
        return
    expected = pending.get("generations") or {}
    completed = pending.setdefault("completed", set())
    state = st.session_state.get("_price_lists_projection_state") or {}
    refreshes = state.get("completed_refreshes") or {}
    if not isinstance(refreshes, dict):
        return
    for name, generation in expected.items():
        if int(refreshes.get(name) or 0) >= int(generation):
            completed.add(name)
    if set(expected).issubset(completed):
        st.session_state.pop("_price_source_purge_refresh_pending", None)


def _without_purging_price_source_records(
    records: list[dict],
    purging_source_ids: set[str],
) -> list[dict]:
    """Hide every record from an optimistically deleted source immediately.

    A source deletion is intentionally asynchronous.  The catalog, review
    queue, and material-job list must follow the same optimistic UI boundary
    as Source Library rather than waiting for the database worker to finish.
    """
    if not purging_source_ids:
        return records
    return [
        record
        for record in records
        if str(record.get("source_id") or "") not in purging_source_ids
    ]


def _price_source_hidden_ids() -> set[str]:
    """Return source IDs hidden by an active or completed session purge."""
    return {
        str(source_id)
        for key in ("_price_source_purging_ids", "_price_source_deleted_ids")
        for source_id in st.session_state.get(key, set())
    }


def _save_price_source_row_action(
    access: CompanyAccess,
    source_id: str,
    row_id: str,
    field_keys: dict[str, str],
    fixed_values: dict[str, object],
) -> None:
    values = dict(fixed_values)
    # Only the Catalog editor may enrich the company item's structured facts.
    # Review deliberately has no identity controls and must remain price/unit-only.
    values["catalog_edit"] = "attribute_text" in field_keys
    values.update({name: st.session_state.get(key) for name, key in field_keys.items()})
    raw_price = values.get("raw_price")
    if isinstance(raw_price, str):
        # The compact editor is deliberately a plain input. Accept the decimal
        # separator used by the current locale, then let the domain service own
        # the positive-number validation.
        values["raw_price"] = raw_price.strip().replace(" ", "").replace(",", ".")
    target = (str(source_id), str(row_id))
    pending = st.session_state.setdefault("_price_source_row_save_pending", {})
    if target in pending:
        return
    try:
        future = submit_price_source_row_save_job(
            access=access,
            source_id=source_id,
            row_id=row_id,
            values=values,
        )
    except PriceSourceError as exc:
        st.session_state._price_source_action_error = str(exc)
    except Exception:
        logger.exception("Price source row save failed")
        st.session_state._price_source_action_error = "The price could not be saved. Try again"
    else:
        pending[target] = {
            "future": future,
            "action_id": str(uuid4()),
            "submitted_at": time.monotonic(),
        }
        st.session_state.pop("_editing_price_source_row", None)
        st.session_state.pop("_price_source_action_location", None)


def _price_source_saving_row_targets() -> set[tuple[str, str]]:
    pending = {
        (str(source_id), str(row_id))
        for source_id, row_id in (st.session_state.get("_price_source_row_save_pending") or {})
    }
    reconcile = {
        (str(source_id), str(row_id))
        for source_id, row_id in (
            st.session_state.get("_price_source_row_save_reconcile_pending") or {}
        )
    }
    return pending | reconcile


def _render_price_source_save_progress() -> None:
    """Show one non-blocking status for independently saving rows."""
    count = len(_price_source_saving_row_targets())
    if not count:
        return
    label = "price" if count == 1 else "prices"
    st.markdown(
        '<div class="price-lists-projection-loading price-source-save-progress" '
        'role="status"><span class="price-lists-projection-spinner" '
        'aria-hidden="true"></span>'
        f'<span>Updating {count} {label}<span class="costerly-waiting-dots">…</span></span></div>',
        unsafe_allow_html=True,
    )


def _process_pending_price_source_row_saves(
    access: CompanyAccess,
    *,
    trace=None,
) -> bool:
    """Finish optimistic Review saves and restore a row only on failure."""
    pending = st.session_state.get("_price_source_row_save_pending") or {}
    changed = False
    for target, pending_save in list(pending.items()):
        future = (
            pending_save.get("future")
            if isinstance(pending_save, dict)
            else pending_save
        )
        if (
            trace is not None
            and isinstance(pending_save, dict)
            and not pending_save.get("accepted_marker_emitted")
        ):
            observed_at = time.monotonic()
            trace.event(
                "server.price_source_row_save_accepted",
                duration_ms=(
                    observed_at - float(pending_save.get("submitted_at") or observed_at)
                ) * 1000,
                metadata={"action_id": str(pending_save["action_id"])},
            )
            pending_save["accepted_marker_emitted"] = True
        if not isinstance(future, Future) or not future.done():
            continue
        changed = True
        pending.pop(target, None)
        save_succeeded = False
        try:
            future.result()
        except PriceSourceError as exc:
            st.session_state._price_source_action_error = str(exc)
            if trace is not None and isinstance(pending_save, dict):
                trace.event(
                    "server.price_source_row_save_failed",
                    status="error",
                    metadata={"action_id": str(pending_save["action_id"])},
                )
        except Exception:
            logger.exception("Price source row save failed target=%s", target)
            st.session_state._price_source_action_error = (
                "The price could not be saved. It is visible again. Try again"
            )
            if trace is not None and isinstance(pending_save, dict):
                trace.event(
                    "server.price_source_row_save_failed",
                    status="error",
                    metadata={"action_id": str(pending_save["action_id"])},
                )
        else:
            save_succeeded = True
            saved_at = time.monotonic()
            reconcile = st.session_state.setdefault(
                "_price_source_row_save_reconcile_pending", {}
            )
            details = {
                "action_id": (
                    str(pending_save.get("action_id"))
                    if isinstance(pending_save, dict)
                    else str(uuid4())
                ),
                "submitted_at": (
                    float(pending_save.get("submitted_at") or saved_at)
                    if isinstance(pending_save, dict)
                    else saved_at
                ),
            }
            requested = _request_price_lists_projection_refresh(
                access, {"catalog", "review"}
            )
            details["catalog_generation"] = int(requested["catalog"])
            reconcile[target] = details
            if trace is not None:
                trace.event(
                    "server.price_source_row_save_persisted",
                    duration_ms=(saved_at - details["submitted_at"]) * 1000,
                    metadata={"action_id": details["action_id"]},
                )
            # A completed write only refreshes Catalog and Review. The other
            # Price Lists projections stay interactive and keep their snapshot.
    if not pending:
        st.session_state.pop("_price_source_row_save_pending", None)
    return changed


def _settle_price_source_row_save_reconciliations(*, trace=None) -> None:
    """Reveal saved rows only after the refreshed Catalog has rendered."""
    state = st.session_state.get("_price_lists_projection_state") or {}
    completed_raw = state.get("completed_refreshes")
    completed = dict(completed_raw) if isinstance(completed_raw, dict) else {}
    if not completed:
        return
    reconcile = st.session_state.get("_price_source_row_save_reconcile_pending") or {}
    if not reconcile:
        return
    catalog_generation = completed.get("catalog")
    if catalog_generation is None:
        return
    completed.pop("catalog", None)
    state["completed_refreshes"] = completed
    settled = {
        target: details
        for target, details in reconcile.items()
        if int(details.get("catalog_generation") or 0) <= int(catalog_generation)
    }
    remaining = {
        target: details
        for target, details in reconcile.items()
        if target not in settled
    }
    if remaining:
        st.session_state["_price_source_row_save_reconcile_pending"] = remaining
    else:
        st.session_state.pop("_price_source_row_save_reconcile_pending", None)
    settled_at = time.monotonic()
    if trace is not None:
        for details in settled.values():
            trace.event(
                "server.price_source_row_save_catalog_ready",
                duration_ms=(settled_at - float(details["submitted_at"])) * 1000,
                metadata={"action_id": str(details["action_id"])},
            )


def _open_price_source_supplier_settings(source_id: str) -> None:
    st.session_state["_editing_price_source_supplier"] = source_id


def _cancel_price_source_supplier_settings() -> None:
    st.session_state.pop("_editing_price_source_supplier", None)


def _save_price_source_supplier_settings_action(
    access: CompanyAccess,
    source_id: str,
    field_keys: dict[str, str],
) -> None:
    values = {name: st.session_state.get(key) for name, key in field_keys.items()}
    try:
        save_price_source_supplier_settings(access, source_id, values)
    except PriceSourceError as exc:
        st.session_state._price_source_action_error = str(exc)
    except Exception:
        logger.exception("Supplier settings save failed")
        st.session_state._price_source_action_error = "The supplier settings could not be saved. Try again"
    else:
        _clear_price_lists_snapshot()
        st.session_state.pop("_editing_price_source_supplier", None)
        _set_price_source_action_notice("Supplier settings updated")


def _remove_price_source_row_action(
    access: CompanyAccess,
    source_id: str,
    row_id: str,
) -> None:
    try:
        remove_price_source_row(access, source_id, row_id)
    except Exception:
        logger.exception("Price source row removal failed")
        st.session_state._price_source_action_error = "The price could not be removed. Try again"
    else:
        _clear_price_lists_snapshot()
        st.session_state.pop("_removing_price_source_row", None)
        st.session_state.pop("_editing_price_source_row", None)
        st.session_state.pop("_price_source_action_location", None)
        _set_price_source_action_notice("Saved")


_PRICE_CATALOG_DEPARTMENTS = ("Wood", "Metal", "Glass & Plastics", "Stone", "Coating", "Hardware")


def _price_group_changed(key, priority_key, name):
    opened = bool(st.session_state.get(key))
    st.session_state[key + "_open_intent"] = opened
    if opened:
        st.session_state[priority_key] = name


def _price_group_priority_key(access):
    return f"price_group_priority_{access.company_id}_{access.user_id}"


def _price_group(access, name, label, *, open_once=False):
    # Native widget identity also includes its count label. Preserve the last
    # explicit user intent outside widget state when background counts change.
    key = f"price_group_{access.company_id}_{access.user_id}_{name}"
    label_key, intent_key = key + "_label", key + "_open_intent"
    if open_once:
        st.session_state[intent_key] = True
        st.session_state[key] = True
    elif st.session_state.get(label_key) != label or key not in st.session_state:
        st.session_state[key] = bool(st.session_state.get(intent_key, False))
    st.session_state[label_key] = label
    return st.expander(label, expanded=False, key=key, on_change=_price_group_changed,
                       args=(key, _price_group_priority_key(access), name))


def _render_pending_price_catalog(access):
    columns = st.columns(3)
    for column, label, key, value in zip(columns,
            ("Department", "Material type", "Supplier"),
            ("price_catalog_department", "price_catalog_material_type", "price_catalog_supplier"),
            ("All departments", "All material types", "All suppliers")):
        with column:
            st.selectbox(label, [value], key=key, disabled=True)
    st.markdown('<div class="price-catalog-title price-catalog-title-main"><span>Material prices</span></div>', unsafe_allow_html=True)
    opened = []
    for name in _PRICE_CATALOG_DEPARTMENTS:
        group = _price_group(access, name, name)
        if group.open:
            opened.append((name, group))
    priority = st.session_state.get(_price_group_priority_key(access))
    for _name, group in sorted(opened, key=lambda item: item[0] != priority)[:1]:
        with group:
            _render_price_lists_loading()


def _render_price_catalog(access: CompanyAccess, catalog: list[dict], sources: list[dict]) -> None:
    # A loaded empty department must not take vertical space.  Review and
    # Source Library are deliberately rendered by their own projections below.
    if not catalog:
        return
    department = "All departments"
    material_type = "All material types"
    supplier = "All suppliers"
    if catalog:
        department_column, type_column, supplier_column = st.columns(3)
        department_options = ["All departments"] + [
            item for item in (
                "Wood", "Metal", "Glass & Plastics", "Stone", "Coating", "Hardware",
            )
            if any(row.get("department") == item for row in catalog)
        ]
        with department_column:
            department = st.selectbox(
                "Department",
                department_options,
                format_func=_price_source_department_label,
                key="price_catalog_department",
            )
        type_options = ["All material types"] + sorted(
            {
                str(row.get("material_type") or "Other")
                for row in catalog
                if department == "All departments" or row.get("department") == department
            },
            key=str.casefold,
        )
        with type_column:
            material_type = st.selectbox(
                "Material type",
                type_options,
                format_func=_price_source_category_label,
                key="price_catalog_material_type",
            )
        supplier_options = ["All suppliers"] + sorted(
            {str(row.get("supplier_name") or "Unknown supplier") for row in catalog},
            key=str.casefold,
        )
        with supplier_column:
            supplier = st.selectbox(
                "Supplier",
                supplier_options,
                key="price_catalog_supplier",
            )

    saving_rows = _price_source_saving_row_targets()
    visible = [
        row for row in catalog
        if (department == "All departments" or row.get("department") == department)
        and (material_type == "All material types" or row.get("material_type") == material_type)
        and (supplier == "All suppliers" or row.get("supplier_name") == supplier)
        and (
            str(row.get("source_id") or ""),
            str(row.get("source_row_id") or ""),
        ) not in saving_rows
    ]
    if catalog and not visible:
        st.info("No material prices match these filters")
        return

    departments: dict[str, list[dict]] = {}
    for row in visible:
        departments.setdefault(str(row["department"]), []).append(row)

    department_labels = {
        "Wood": "Wood", "Metal": "Metal", "Glass & Plastics": "Glass & Plastics",
        "Stone": "Stone", "Coating": "Coating", "Hardware": "Hardware",
    }
    sources_by_id = {str(source["source_id"]): source for source in sources}
    st.markdown(
        '<div class="price-catalog-title price-catalog-title-main"><span>Material prices</span>'
        f'<span>{len(visible)} active {"price" if len(visible) == 1 else "prices"}</span></div>',
        unsafe_allow_html=True,
    )
    opened = []
    for department_name in _PRICE_CATALOG_DEPARTMENTS:
        rows = departments.get(department_name) or []
        if not rows:
            continue
        group = _price_group(access, department_name,
                f'{department_labels[department_name]} · {_price_catalog_count(len(rows))}')
        # Keep an active editor mounted if its group is closed, preserving drafts.
        actions = (st.session_state.get("_editing_price_source_row"),
                   st.session_state.get("_removing_price_source_row"))
        owns_action = any((str(r.get("source_id") or ""), str(r.get("source_row_id") or "")) in actions for r in rows)
        if group.open or owns_action:
            opened.append((department_name, group, rows))
        else:
            # Replace the row block explicitly. A following timer fragment can
            # interrupt Streamlit's cleanup of widgets omitted by this rerun.
            group.empty()
    # Headers keep their visual order; fill the last requested section first.
    priority = st.session_state.get(_price_group_priority_key(access))
    for _department_name, group, rows in sorted(opened, key=lambda item: item[0] != priority):
        with group.container():
            _render_price_catalog_grid_header("Material")
            for row in rows:
                source_id = str(row.get("source_id") or "")
                row_id = str(row.get("source_row_id") or "")
                title = str(row.get("display_label") or row.get("canonical_name") or "Material")
                original_name = str(row.get("original_name") or "")
                supplier_name = str(row.get("supplier_name") or "Unknown supplier")
                source = sources_by_id.get(source_id) or {}
                with st.container(key=f"price_catalog_row_{row_id}"):
                    remove_col, material_col, category_col, supplier_col, price_col, date_col, source_col, edit_col = _price_catalog_grid_columns()
                    if remove_col.button("×", key=f"catalog_remove_{row_id}"):
                        st.session_state._removing_price_source_row = (source_id, row_id)
                        st.session_state._price_source_action_location = "catalog"
                    material_col.markdown(
                        _price_source_material_name_markup(title, original_name),
                        unsafe_allow_html=True,
                    )
                    category_col.markdown(
                        f'<span class="price-catalog-cell">{escape(_price_source_category_label(str(row.get("material_type") or "Other")))}</span>',
                        unsafe_allow_html=True,
                    )
                    supplier_col.markdown(
                        _price_source_supplier_markup(supplier_name),
                        unsafe_allow_html=True,
                    )
                    net_price, gross_price = _price_source_amounts(
                        row,
                        value_key="normalized_price",
                        unit_key="normalized_unit",
                        source=source,
                    )
                    price_col.markdown(_price_source_amount_markup(net_price, gross_price), unsafe_allow_html=True)
                    date_col.markdown(
                        f'<span class="price-catalog-cell price-catalog-cell-nowrap">{_price_catalog_date(row.get("updated_at"))}</span>',
                        unsafe_allow_html=True,
                    )
                    source_url = _price_source_direct_url(access, source)
                    if source_url:
                        _render_price_source_action(
                            source_col,
                            source_url=source_url,
                            key=f"catalog_{row_id}",
                        )
                    identity_status = dict(row.get("identity_status") or {})
                    status_col, edit_button_col = edit_col.columns([0.16, 0.84], gap="small")
                    status_col.markdown(
                        '<span class="price-catalog-identity-dot price-catalog-identity-dot-'
                        f'{escape(str(identity_status.get("tone") or "red"))}" '
                        f'title="{escape(str(identity_status.get("detail") or "Identity unresolved"))}" '
                        'aria-label="Material identity status"></span>',
                        unsafe_allow_html=True,
                    )
                    if edit_button_col.button("Edit", key=f"catalog_edit_{row_id}"):
                        st.session_state.pop("_selected_price_source_id", None)
                        st.session_state._editing_price_source_row = (source_id, row_id)
                        st.session_state._price_source_action_location = "catalog"

                    target = (source_id, row_id)
                    if (
                        st.session_state.get("_removing_price_source_row") == target
                        and st.session_state.get("_price_source_action_location") == "catalog"
                    ):
                        _render_price_source_row_remove_confirmation(access, target)
                    if (
                        st.session_state.get("_editing_price_source_row") == target
                        and st.session_state.get("_price_source_action_location") == "catalog"
                    ):
                        if source:
                            source_row = row.get("source_row")
                            if not source_row:
                                source_row = next(
                                    (
                                        item
                                        for item in load_price_source_rows(access, source_id)
                                        if str(item.get("row_id")) == row_id
                                    ),
                                    None,
                                )
                            if source_row:
                                source_row = {
                                    **source_row,
                                    "identity_status": identity_status,
                                }
                                _render_price_source_row_editor(access, source, source_row)


def _price_source_review_reason(row: dict) -> str:
    return "Unit" if _price_source_review_field(row) == "unit" else "Price"


def _price_source_review_field(row: dict) -> str:
    unit_reasons = {
        "missing_unit",
        "ambiguous_unit",
        "package_conversion_unresolved",
    }
    return "unit" if unit_reasons & set(row.get("reason_codes") or []) else "price"


def _render_price_source_row_editor(
    access: CompanyAccess,
    source: dict,
    row: dict,
    *,
    review_only: bool = False,
) -> None:
    source_id = str(source["source_id"])
    row_id = str(row["row_id"])
    material_type = _price_source_row_material_type(row, source)
    # "Other" is an ingestion fallback, not a category a person can select in
    # the catalog. Active catalog rows must be assigned to one of the real lanes.
    categories = [
        category for category in PRICE_SOURCE_CATEGORIES if category != "Other"
    ]
    units = [item for item in sorted(CANONICAL_UNIT_CODES) if item not in {"other", "unknown"}]
    purchase_unit = str(row.get("purchase_unit") or row.get("raw_unit") or "")
    calculation_unit = str(
        row.get("calculation_unit") or row.get("normalized_unit") or purchase_unit
    )
    vat_mode = (
        "included" if row.get("raw_vat_included") is True
        else "excluded" if row.get("raw_vat_included") is False
        else str(source.get("vat_mode") or "excluded")
    )
    if calculation_unit not in units:
        calculation_unit = purchase_unit if purchase_unit in units else "piece"
    if purchase_unit not in units:
        purchase_unit = calculation_unit
    raw_unit = str(row.get("raw_unit") or purchase_unit)
    try:
        conversion_factor = float(row.get("conversion_factor") or 1)
    except (TypeError, ValueError):
        conversion_factor = 1
    if conversion_factor <= 0:
        conversion_factor = 1
    field_keys = {
        name: f"price_row_{name}_{source_id}_{row_id}"
        for name in (
            "raw_price",
            "calculation_unit",
        )
    }
    if not review_only:
        field_keys.update({
            name: f"price_row_{name}_{source_id}_{row_id}"
            for name in ("attribute_text", "material_type")
        })
    fixed_values = {
        # Review resolves price evidence only. The catalog identity remains
        # immutable here, so a typo correction cannot silently split a merge.
        "normalized_name": str(row.get("normalized_name") or row.get("raw_description") or ""),
        "material_type": material_type,
        "raw_currency": str(row.get("raw_currency") or source.get("currency") or "ILS"),
        "vat_mode": vat_mode if vat_mode in {"included", "excluded"} else "excluded",
        "raw_unit": raw_unit,
        "purchase_unit": purchase_unit,
        "conversion_factor": conversion_factor,
    }
    review_field = _price_source_review_field(row) if review_only else ""
    with st.form(f"price_source_row_form_{source_id}_{row_id}", border=False):
        if not review_only:
            identity_status = dict(row.get("identity_status") or {})
            if identity_status:
                known_path = " · ".join(str(item) for item in identity_status.get("known_path") or ())
                missing = ", ".join(str(item) for item in identity_status.get("missing") or ())
                st.markdown(
                    '<div class="price-catalog-identity-summary price-catalog-identity-summary-'
                    f'{escape(str(identity_status.get("tone") or "red"))}">'
                    f'<span class="price-catalog-identity-dot price-catalog-identity-dot-{escape(str(identity_status.get("tone") or "red"))}"></span>'
                    f'<span><strong>{escape(str(identity_status.get("label") or "Identity"))}</strong>'
                    + (f' · {escape(known_path)}' if known_path else '')
                    + (f' · Missing: {escape(missing)}' if missing else '')
                    + '</span></div>',
                    unsafe_allow_html=True,
                )
            name_col, type_col = st.columns([1.7, 1])
            with name_col:
                st.text_input(
                    "Add attributes",
                    value="",
                    placeholder="For example: 750 mm, white, Movento",
                    key=field_keys["attribute_text"],
                )
            with type_col:
                selected_type = material_type if material_type in categories else categories[0]
                st.selectbox(
                    "Material type",
                    categories,
                    index=categories.index(selected_type),
                    key=field_keys["material_type"],
                )
        price_col, calculation_unit_col, save_col, cancel_col = st.columns(
            [1, 1, 0.52, 0.62], gap="small"
        )
        with price_col:
            if review_field == "price":
                with st.container(key=f"price_source_review_price_{row_id}"):
                    raw_price = st.text_input(
                        "Price (excl VAT)",
                        value=str(row.get("raw_price") or 0).replace(".", ","),
                        key=field_keys["raw_price"],
                    )
            else:
                raw_price = st.text_input(
                    f"Source price ({'incl' if fixed_values['vat_mode'] == 'included' else 'ex'} VAT)",
                    value=str(row.get("raw_price") or 0).replace(".", ","),
                    key=field_keys["raw_price"],
                )
        with calculation_unit_col:
            if review_field == "unit":
                with st.container(key=f"price_source_review_unit_{row_id}"):
                    selected_calculation_unit = st.selectbox(
                        "Estimation unit",
                        units,
                        index=units.index(calculation_unit),
                        key=field_keys["calculation_unit"],
                    )
            else:
                selected_calculation_unit = st.selectbox(
                    "Estimation unit",
                    units,
                    index=units.index(calculation_unit),
                    key=field_keys["calculation_unit"],
                )
        with save_col:
            st.markdown(
                '<span class="price-source-form-control-spacer" '
                'aria-hidden="true">&nbsp;</span>',
                unsafe_allow_html=True,
            )
            st.form_submit_button(
                "Save", type="primary", key=f"save_price_row_{source_id}_{row_id}",
                on_click=_save_price_source_row_action,
                args=(access, source_id, row_id, field_keys, fixed_values),
                use_container_width=True,
            )
        with cancel_col:
            st.markdown(
                '<span class="price-source-form-control-spacer" '
                'aria-hidden="true">&nbsp;</span>',
                unsafe_allow_html=True,
            )
            st.form_submit_button(
                "Cancel", key=f"cancel_price_row_{source_id}_{row_id}",
                on_click=_cancel_price_source_row_edit,
                use_container_width=True,
            )
def _render_price_source_row_remove_confirmation(
    access: CompanyAccess,
    target: tuple[str, str],
) -> None:
    source_id, row_id = target
    warning_col, confirm_col, cancel_col = st.columns(
        [5.4, 0.72, 0.62],
        gap="small",
        vertical_alignment="center",
    )
    warning_col.warning("Remove this price from the active catalog?")
    confirm_col.button(
        "Remove",
        key=f"confirm_remove_price_row_{source_id}_{row_id}",
        type="primary",
        on_click=_remove_price_source_row_action,
        args=(access, source_id, row_id),
    )
    cancel_col.button(
        "Cancel",
        key=f"cancel_remove_price_row_{source_id}_{row_id}",
        on_click=_cancel_price_source_row_removal,
    )


def _render_price_source_supplier_settings(access: CompanyAccess, source: dict) -> None:
    """Render the canonical supplier card from any of that supplier's sources."""
    source_id = str(source["source_id"])
    supplier = source.get("company_suppliers") or {}
    if isinstance(supplier, list):
        supplier = supplier[0] if supplier else {}
    field_keys = {
        name: f"price_source_supplier_{name}_{source_id}"
        for name in ("supplier_name", "supplier_hp", "vat_mode")
    }
    vat_mode = str(source.get("vat_mode") or "excluded")
    if vat_mode not in {"included", "excluded"}:
        vat_mode = "excluded"
    with st.form(f"price_source_supplier_form_{source_id}", border=False):
        name_col, hp_col, vat_col, save_col, cancel_col = st.columns(
            [1.45, 0.65, 0.55, 0.60, 0.70], gap="small"
        )
        with name_col:
            st.text_input(
                "Canonical supplier",
                value=str(supplier.get("supplier_name") or _price_source_supplier(source)),
                key=field_keys["supplier_name"],
            )
        with hp_col:
            st.text_input(
                "HeadPay",
                value=str(supplier.get("supplier_hp") or ""),
                key=field_keys["supplier_hp"],
            )
        with vat_col:
            st.selectbox(
                "VAT",
                ("excluded", "included"),
                index=("excluded", "included").index(vat_mode),
                format_func=lambda value: "Ex" if value == "excluded" else "Inc",
                key=field_keys["vat_mode"],
            )
        with save_col:
            st.form_submit_button(
                "Save", type="primary", key=f"save_price_source_supplier_{source_id}",
                on_click=_save_price_source_supplier_settings_action,
                args=(access, source_id, field_keys),
                use_container_width=True,
            )
        with cancel_col:
            st.form_submit_button(
                "Cancel", key=f"cancel_price_source_supplier_{source_id}",
                on_click=_cancel_price_source_supplier_settings,
                use_container_width=True,
            )


def _render_price_source_review_queue(
    access: CompanyAccess,
    review_rows: list[dict],
) -> None:
    if not review_rows:
        return
    saving_rows = _price_source_saving_row_targets()
    review_rows = [
        row for row in review_rows
        if (str(row.get("source_id") or ""), str(row.get("row_id") or "")) not in saving_rows
    ]
    if not review_rows:
        return
    with st.container(key="price_source_review_queue"):
        st.markdown(
            '<div class="price-catalog-title"><span>Needs review</span>'
            f'<span>{len(review_rows)} {"price" if len(review_rows) == 1 else "prices"}</span></div>',
            unsafe_allow_html=True,
        )
        with st.container(key="price_review_header"):
            header = st.columns(_PRICE_REVIEW_GRID)
            for column, label in zip(
                header,
                ("", "Material", "Category", "Supplier", "Price", "Reason", "", ""),
            ):
                if label:
                    column.markdown(
                        f'<span class="price-source-row-label">{label}</span>',
                        unsafe_allow_html=True,
        )
        page_size = 5
        page_count = max(1, (len(review_rows) + page_size - 1) // page_size)
        page = min(max(int(st.session_state.get("price_review_page", 0)), 0), page_count - 1)
        st.session_state.price_review_page = page
        visible_review_rows = review_rows[page * page_size : (page + 1) * page_size]
        for row in visible_review_rows:
            source = row["source"]
            source_id = str(row["source_id"])
            row_id = str(row["row_id"])
            target = (source_id, row_id)
            with st.container(key=f"price_review_row_{row_id}"):
                remove_col, item_col, category_col, supplier_col, price_col, reason_col, source_col, review_col = st.columns(
                    _PRICE_REVIEW_GRID,
                    vertical_alignment="center",
                )
                if remove_col.button("×", key=f"review_remove_{row_id}"):
                    st.session_state._removing_price_source_row = target
                    st.session_state._price_source_action_location = "review"
                canonical_name = str(row.get("canonical_name") or price_source_row_canonical_name(row))
                original_name = str(row.get("raw_description") or "Price item")
                item_col.markdown(
                    _price_source_material_name_markup(canonical_name, original_name),
                    unsafe_allow_html=True,
                )
                category = _price_source_row_material_type(row, source)
                category_col.markdown(
                    '<span class="price-catalog-cell">?</span>'
                    if category == "Other"
                    else f'<span class="price-catalog-cell">{escape(_price_source_category_label(category))}</span>',
                    unsafe_allow_html=True,
                )
                supplier_col.markdown(
                    _price_source_review_supplier_markup(source),
                    unsafe_allow_html=True,
                )
                net_price, gross_price = _price_source_amounts(
                    row,
                    value_key="raw_price",
                    unit_key="raw_unit",
                    source=source,
                )
                price_col.markdown(_price_source_amount_markup(net_price, gross_price), unsafe_allow_html=True)
                reason_col.markdown(
                    f'<span class="price-source-needs-review">{escape(_price_source_review_reason(row))}</span>',
                    unsafe_allow_html=True,
                )
                source_url = _price_source_direct_url(access, source)
                if source_url:
                    _render_price_source_action(
                        source_col,
                        source_url=source_url,
                        key=f"review_{row_id}",
                    )
                review_col.button(
                    "Review",
                    key=f"review_price_{row_id}",
                    on_click=_open_price_source_row_review,
                    args=(target,),
                )

                if (
                    st.session_state.get("_removing_price_source_row") == target
                    and st.session_state.get("_price_source_action_location") == "review"
                ):
                    _render_price_source_row_remove_confirmation(access, target)
                if (
                    st.session_state.get("_editing_price_source_row") == target
                    and st.session_state.get("_price_source_action_location") == "review"
                ):
                    _render_price_source_row_editor(access, source, row, review_only=True)

        if page_count > 1:
            with st.container(key="price_review_pagination"):
                previous_col, next_col, page_col, _ = st.columns(
                    [0.55, 0.45, 0.4, 5.3],
                    gap="small",
                )
                previous_col.button(
                    "Previous",
                    disabled=page == 0,
                    key="price_review_previous",
                    on_click=_set_price_review_page,
                    args=(page - 1,),
                )
                next_col.button(
                    "Next",
                    disabled=page == page_count - 1,
                    key="price_review_next",
                    on_click=_set_price_review_page,
                    args=(page + 1,),
                )
                page_col.markdown(
                    f'<span class="price-review-page">{page + 1} / {page_count}</span>',
                    unsafe_allow_html=True,
                )


def _render_material_jobs(access: CompanyAccess, jobs: list[dict]) -> None:
    """Render the independent Supplier Operations projection when it has rows."""
    if not jobs:
        return
    with st.container(key="material_jobs_section"):
        with _price_group(access, "supplier-operations",
                f'Supplier Operations · {_material_jobs_count(len(jobs))}') as group:
            if not group.open:
                return
            _render_price_catalog_grid_header("Job")
            for job in jobs:
                job_id = str(job.get("operation_offer_id") or job.get("source_row_id") or "job")
                with st.container(key=f"price_catalog_row_job_{job_id}"):
                    _, name_col, category_col, supplier_col, price_col, date_col, source_col, _ = _price_catalog_grid_columns()
                    operation_name = str(job.get("operation_name") or "Material job")
                    original_name = str(job.get("raw_service_name") or "")
                    name_col.markdown(
                        f'<span class="price-catalog-material-name">{escape(operation_name)}</span>'
                        + (
                            f'  \n<span class="price-catalog-original-name">{escape(original_name)}</span>'
                            if original_name and original_name.casefold() != operation_name.casefold()
                            else ""
                        ),
                        unsafe_allow_html=True,
                    )
                    category_col.markdown(
                        f'<span class="price-catalog-cell">{escape(_price_source_department_label(str(job.get("department") or "Wood")))}</span>',
                        unsafe_allow_html=True,
                    )
                    supplier_col.markdown(
                        _price_source_supplier_markup(job.get("supplier_name")),
                        unsafe_allow_html=True,
                    )
                    net_price, gross_price = _price_source_amounts(
                        job,
                        value_key="source_price",
                        unit_key="source_unit_label",
                        source=job.get("source"),
                    )
                    price_col.markdown(
                        _price_source_amount_markup(net_price, gross_price),
                        unsafe_allow_html=True,
                    )
                    date_col.markdown(
                        f'<span class="price-catalog-cell price-catalog-cell-nowrap">{_price_catalog_date(job.get("updated_at"))}</span>',
                        unsafe_allow_html=True,
                    )
                    source_url = _price_source_direct_url(access, job.get("source") or {})
                    if source_url:
                        _render_price_source_action(
                            source_col,
                            source_url=source_url,
                            key=f"material_job_{job_id}",
                        )


def _render_price_source_details(access: CompanyAccess, source: dict) -> None:
    rows = load_price_source_rows(access, str(source["source_id"]))
    summary = source.get("processing_summary") or {}
    department_label, material_label = _price_source_classification(source)
    original = None
    if source.get("source_kind") != "url" and source.get("storage_path"):
        try:
            original = load_price_source_bytes(access, str(source["storage_path"]))
        except Exception:
            logger.exception("Price source original load failed")

    with st.container(key="price_source_detail_top"):
        detail_column, action_column = st.columns(
            [4, 1.35],
            gap="large",
            vertical_alignment="center",
        )
        with detail_column:
            st.markdown(
                '<div class="price-source-detail-heading">'
                f'<strong>{escape(_price_source_supplier(source))}</strong>'
                f'<span>{escape(str(source.get("source_name") or ""))}</span>'
                f'<small>{escape(department_label)}</small>'
                f'<small>{escape(material_label)}</small>'
                '</div>',
                unsafe_allow_html=True,
            )
        with action_column:
            if source.get("source_kind") == "url" and source.get("source_url"):
                st.link_button(
                    "Open Original Source",
                    str(source["source_url"]),
                    use_container_width=True,
                )
            elif original:
                st.download_button(
                    "Download Original Source",
                    data=original,
                    file_name=Path(str(source.get("source_name") or "price-source")).name,
                    mime=str(source.get("mime_type") or "application/octet-stream"),
                    key=f'download_price_source_{source["source_id"]}',
                    use_container_width=True,
                )
    st.caption(
        f'{int(summary.get("ready") or 0)} prices updated · '
        f'{int(summary.get("unresolved") or 0)} unresolved · '
        f'{int(summary.get("excluded") or 0)} excluded'
    )
    metadata = []
    if summary.get("document_number"):
        metadata.append(f'Document {summary["document_number"]}')
    document_date = _price_source_document_date(source.get("document_date"))
    if document_date:
        metadata.append(document_date)
    if summary.get("price_context"):
        metadata.append(_price_source_context_label(summary.get("price_context")))
    for label, key in (
        ("Subtotal", "document_subtotal"),
        ("VAT", "document_vat_amount"),
        ("Total", "document_total"),
    ):
        formatted = _price_source_money(summary.get(key), source.get("currency"))
        if formatted:
            metadata.append(f"{label} {formatted}")
    duration = summary.get("agent_duration_seconds")
    if isinstance(duration, (int, float)):
        metadata.append(f"Agent {duration:.1f}s")
    metadata.append(_price_source_tc(summary.get("token_cost")))
    st.caption(" · ".join(metadata))
    mime_type = str(source.get("mime_type") or "application/octet-stream")
    if original and mime_type in {"image/jpeg", "image/png"}:
        st.image(original, caption="Original source", use_container_width=True)
    if not rows:
        st.info("No product rows were extracted from this source.")
        return
    visible_rows = [row for row in rows if row.get("result_status") != "excluded"]
    visible_rows.sort(key=lambda row: row.get("result_status") != "unresolved")
    editing = st.session_state.get("_editing_price_source_row")
    removing = st.session_state.get("_removing_price_source_row")
    header_columns = st.columns([0.3, 2.5, 1.15, 1, 1, 0.65, 1, 0.75])
    for column, label in zip(
        header_columns,
        ("", "Source Item", "Material Type", "Source Price", "Estimation Price", "VAT", "Status", ""),
    ):
        if label:
            column.markdown(f'<span class="price-source-row-label">{label}</span>', unsafe_allow_html=True)
    for row in visible_rows:
        row_id = str(row.get("row_id"))
        source_price = row.get("raw_price")
        normalized_price = row.get("normalized_price")
        source_value = (
            f'{escape(str(row.get("raw_currency") or ""))} {source_price:g} / '
            f'{escape(str(row.get("raw_unit") or "?"))}'
            if isinstance(source_price, (int, float)) and source_price > 0
            else ""
        )
        normalized_value = (
            f'{normalized_price:g} / '
            f'{escape(str(row.get("calculation_unit") or row.get("normalized_unit") or "?"))}'
            if isinstance(normalized_price, (int, float)) and normalized_price > 0
            else ""
        )
        purchase_unit = str(row.get("purchase_unit") or "")
        calculation_unit = str(row.get("calculation_unit") or row.get("normalized_unit") or "")
        conversion_factor = row.get("conversion_factor")
        if (
            normalized_value
            and purchase_unit
            and calculation_unit
            and isinstance(conversion_factor, (int, float))
            and (purchase_unit != calculation_unit or conversion_factor != 1)
        ):
            normalized_value += (
                f'<br><small>{escape(purchase_unit)} = '
                f'{conversion_factor:g} {escape(calculation_unit)}</small>'
            )
        with st.container(key=f"price_source_row_{row_id}"):
            remove_col, item_col, type_col, source_col, estimate_col, vat_col, status_col, action_col = st.columns(
                [0.3, 2.5, 1.15, 1, 1, 0.65, 1, 0.75],
                vertical_alignment="center",
            )
            if remove_col.button("×", key=f"remove_price_row_{row_id}"):
                st.session_state._removing_price_source_row = (str(source["source_id"]), row_id)
                st.session_state._price_source_action_location = "details"
            item_col.markdown(
                _price_source_material_name_markup(
                    price_source_row_canonical_name(row),
                    row.get("raw_description"),
                ),
                unsafe_allow_html=True,
            )
            type_col.markdown(escape(_price_source_row_material_type(row, source)))
            source_col.markdown(source_value or "Missing", unsafe_allow_html=True)
            estimate_col.markdown(normalized_value or "Missing", unsafe_allow_html=True)
            vat_col.markdown(
                "Included" if row.get("raw_vat_included") is True
                else "Excluded" if row.get("raw_vat_included") is False
                else "Unknown"
            )
            if row.get("result_status") == "unresolved":
                status_col.markdown(
                    f'<span class="price-source-needs-review">{escape(_price_source_review_reason(row))}</span>',
                    unsafe_allow_html=True,
                )
                action_label = "Review"
            else:
                comparison_status = str((row.get("evidence") or {}).get("comparison_status") or "")
                status_label = (
                    "Unchanged"
                    if comparison_status == "unchanged"
                    else f'Active · {float(row.get("confidence") or 0):.0f}%'
                )
                status_col.markdown(
                    f'<span class="price-source-active">{status_label}</span>',
                    unsafe_allow_html=True,
                )
                action_label = "Edit"
            if action_col.button(action_label, key=f"edit_price_row_{row_id}"):
                st.session_state._editing_price_source_row = (str(source["source_id"]), row_id)
                st.session_state._price_source_action_location = "details"

            target = (str(source["source_id"]), row_id)
            if (
                removing == target
                and st.session_state.get("_price_source_action_location") == "details"
            ):
                _render_price_source_row_remove_confirmation(access, target)

            if (
                editing == target
                and st.session_state.get("_price_source_action_location") == "details"
            ):
                _render_price_source_row_editor(access, source, row)


def _queue_price_source_processing(
    access: CompanyAccess,
    uploader_key: str,
    trace=None,
) -> None:
    """Capture the selected source before the Price Lists fragment reruns."""
    st.session_state.pop("_price_source_error", None)
    selected_files = list(st.session_state.get(uploader_key) or [])
    uploaded_files = accepted_price_source_uploads(selected_files)
    try:
        validate_price_source_upload_selection(selected_files)
        if not uploaded_files:
            raise PriceSourceError("Add at least one file.")
    except PriceSourceError as exc:
        st.session_state._price_source_processing = False
        st.session_state.pop("_price_source_pending", None)
        st.session_state._price_source_error = str(exc)
        st.session_state._price_source_start_rejected = True
        return

    processing_cycle = int(
        st.session_state.get("_price_source_processing_cycle") or 0
    ) + 1
    st.session_state._price_source_processing_cycle = processing_cycle
    try:
        future = submit_price_source_batch_job(
            access=access,
            uploaded_files=split_price_source_uploads(uploaded_files),
            trace=trace,
        )
    except Exception as exc:
        st.session_state._price_source_processing = False
        st.session_state.pop("_price_source_pending", None)
        st.session_state._price_source_error = _price_source_failure_message(exc)
        st.session_state._price_source_start_rejected = True
        return
    st.session_state._price_source_pending = {
        "future": future,
        "job_id": (
            active.job_id
            if (active := active_price_source_job(str(access.company_id))) is not None
            and active.future is future
            else None
        ),
        "processing_cycle": processing_cycle,
        # The completion banner belongs to this exact selection, not to a
        # mutable selection counter read after a fragment rerender.
        "selection_cycle": int(
            st.session_state.get("_price_source_selection_cycle") or 0
        ),
        "user_cycle_started_at": time.perf_counter(),
        "user_cycle_started_at_epoch_ms": int(time.time() * 1000),
    }
    st.session_state._price_source_processing = True
    # A terminal banner describes a completed extraction only. File selection
    # invalidation is asynchronous relative to the button callback, so clear
    # it again at this accepted-job boundary.
    st.session_state.pop("_price_source_notice", None)
    st.session_state.pop("_price_source_error", None)
    st.session_state.pop("_price_source_start_rejected", None)


def _cancel_price_source_processing(access: CompanyAccess) -> None:
    """Request cancellation of the exact background job displayed to this user."""
    pending = st.session_state.get("_price_source_pending") or {}
    job_id = str(pending.get("job_id") or "")
    if not job_id:
        return
    if cancel_price_source_job(str(access.company_id), job_id):
        st.session_state._price_source_cancelling = True

def _synchronize_price_source_file_selection(files: list[object]) -> None:
    """Clear a terminal result once per new uploader selection.

    This runs inside the Price Lists fragment after Streamlit has delivered the
    files. A file-uploader ``on_change`` callback forces a whole-app rerun and
    makes a selected document appear several seconds after a drop.
    """
    if not files:
        return
    fingerprint = tuple(
        (
            str(getattr(file, "file_id", "") or ""),
            str(getattr(file, "name", "") or ""),
            int(getattr(file, "size", 0) or 0),
        )
        for file in files
    )
    if fingerprint == st.session_state.get("_price_source_selection_fingerprint"):
        return
    st.session_state["_price_source_selection_fingerprint"] = fingerprint
    _begin_price_source_selection()


def _begin_price_source_selection() -> None:
    """Invalidate the prior terminal dashboard before a new source runs."""
    st.session_state["_price_source_selection_cycle"] = int(
        st.session_state.get("_price_source_selection_cycle") or 0
    ) + 1
    st.session_state.pop("_price_source_notice", None)
    st.session_state.pop("_price_source_error", None)


def _price_source_has_unsubmitted_selection() -> bool:
    """Return whether an Extract click still owns a selected source.

    A completed delete has to refresh the parent Price Lists fragment, otherwise
    it can keep displaying the pre-delete catalog snapshot.  It must not do so
    while a file has been selected, because an app rerun would remount
    the uploader before its Extract callback reads that selection.
    """
    uploader_version = int(st.session_state.get("_price_source_uploader_version") or 0)
    uploader_key = f"price_source_upload_{uploader_version}"
    files = accepted_price_source_uploads(
        list(st.session_state.get(uploader_key) or [])
    )
    return bool(files)


def _price_source_notice_text(source: dict | None) -> str:
    if not source:
        return "Price source processed"
    summary = source.get("processing_summary") or source.get("summary") or {}
    total = int(summary.get("total") or 0)
    has_diff_counts = any(key in summary for key in ("new", "updated", "unchanged", "merged"))
    ready = int(summary.get("ready") or 0)
    new = int(summary.get("new") or 0)
    updated = int(summary.get("updated") or 0)
    unchanged = int(summary.get("unchanged") or 0)
    merged = int(summary.get("merged") or 0)
    unresolved = int(summary.get("unresolved") or 0)
    excluded = int(summary.get("excluded") or 0)
    source_count = int(summary.get("source_count") or 0)
    if summary.get("exact_duplicate"):
        parts = ["Already processed"]
        if unchanged:
            parts.append(f"{unchanged} unchanged")
        if unresolved:
            parts.append(f"{unresolved} unresolved")
    elif has_diff_counts:
        parts = [
            f'{total} {"row" if total == 1 else "rows"} extracted',
            f"{new} recorded",
            f"{updated} updated",
            f"{merged} merged",
            f"{unchanged} already in catalog",
            f"{unresolved} review",
        ]
    else:
        parts = [
            f'{total} {"row" if total == 1 else "rows"} extracted',
            f"{ready} recorded",
            f"{unresolved} review",
        ]
    if source_count > 1:
        parts.insert(0, f"{source_count} sources processed")
    if excluded:
        parts.append(f"{excluded} excluded")
    duration = summary.get("agent_duration_seconds")
    if isinstance(duration, (int, float)):
        parts.append(f"Agent {duration:.1f} s")
    full_cycle = summary.get("full_cycle_duration_seconds")
    if isinstance(full_cycle, (int, float)):
        parts.append(f"Full cycle {full_cycle:.1f} s")
    failed_source_count = int(summary.get("failed_source_count") or 0)
    if failed_source_count:
        parts.append(f"{failed_source_count} failed")
    parts.append(_price_source_tc(summary.get("token_cost")))
    return " · ".join(parts)


def _render_price_source_add(
    access: CompanyAccess,
    *,
    trace=None,
    cycle_result: dict | None = None,
    cycle_error: str | None = None,
) -> None:
    processing = bool(st.session_state.get("_price_source_processing"))
    processing_cycle = int(
        st.session_state.get("_price_source_processing_cycle") or 0
    )
    selection_cycle = int(
        st.session_state.get("_price_source_selection_cycle") or 0
    )
    with st.container(key="price_source_add_card"):
        st.markdown(
            '<span class="price-source-selection-marker" '
            f'data-selection-cycle="{selection_cycle}"></span>',
            unsafe_allow_html=True,
        )
        with st.container(key="price_source_add_body"):
            uploader_version = int(st.session_state.get("_price_source_uploader_version") or 0)
            uploader_key = f"price_source_upload_{uploader_version}"
            # This component writes an iframe. Install it before the columns so
            # the subsequent dashboard remains in the right control column.
            install_price_source_processing_guard()
            file_column, details_column = st.columns(2, gap="large")
            with file_column:
                uploaded_files = st.file_uploader(
                    "Upload file or photos",
                    accept_multiple_files=True,
                    key=uploader_key,
                    type=["pdf", "xls", "xlsx", "csv", "jpg", "jpeg", "png", "tif", "tiff", "heic", "heif"],
                    disabled=processing,
                    label_visibility="collapsed",
                    help=(
                        "Upload up to 6 files in any supported format. Each file is processed "
                        "separately and is merged only when supplier and invoice number match."
                    ),
                )
                selected_files = list(uploaded_files or [])
                accepted_files = accepted_price_source_uploads(selected_files)
                invalid_files = invalid_price_source_uploads(selected_files)
                _synchronize_price_source_file_selection(selected_files)
                file_previews = []
                for accepted_file in accepted_files:
                    preview = render_price_source_preview(
                        str(accepted_file.name), accepted_file.getvalue()
                    )
                    if preview:
                        file_previews.append(
                            {
                                "name": str(accepted_file.name),
                                "data_uri": "data:image/png;base64,"
                                + base64.b64encode(preview).decode("ascii"),
                            }
                        )
                install_upload_dragover_guard(
                    file_previews=file_previews
                )
            with details_column:
                st.markdown(
                    '<div class="price-source-upload-heading">Add price source</div>',
                    unsafe_allow_html=True,
                )
                if processing:
                    pending = st.session_state.get("_price_source_pending") or {}
                    started_at_ms = int(
                        pending.get("user_cycle_started_at_epoch_ms") or 0
                    )
                    st.markdown(
                        '<span class="price-source-processing-marker" '
                        f'data-processing-cycle="{processing_cycle}" '
                        f'data-started-at-ms="{started_at_ms}"></span>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        '<span class="price-source-processing-complete-marker" '
                        f'data-processing-cycle="{processing_cycle}"></span>',
                        unsafe_allow_html=True,
                    )
                    if st.session_state.pop("_price_source_start_rejected", False):
                        st.markdown(
                            '<span class="price-source-start-rejected-marker"></span>',
                            unsafe_allow_html=True,
                        )
                st.button(
                    "Extracting prices" if processing else "Extract prices",
                    key="process_price_source",
                    type="primary",
                    use_container_width=True,
                    disabled=processing or not accepted_files or bool(invalid_files),
                    on_click=_queue_price_source_processing,
                    args=(access, uploader_key, trace),
                )
                if processing:
                    st.button(
                        "Cancelling…" if st.session_state.get("_price_source_cancelling") else "Cancel extraction",
                        key="cancel_price_source",
                        use_container_width=True,
                        disabled=bool(st.session_state.get("_price_source_cancelling")),
                        on_click=_cancel_price_source_processing,
                        args=(access,),
                    )
                if invalid_files:
                    st.error("Use PDF, XLS, XLSX, CSV, JPEG, PNG, TIFF, HEIC or HEIF files")
                if cycle_result:
                    if cycle_result.get("cancelled"):
                        st.info("Extraction cancelled")
                    else:
                        _render_price_source_cycle_result(
                            _price_source_notice_text(cycle_result),
                            processing_cycle=int(
                                cycle_result.get("processing_cycle") or processing_cycle
                            ),
                            selection_cycle=int(
                                cycle_result.get("selection_cycle") or selection_cycle
                            ),
                        )
                elif cycle_error:
                    _render_price_source_cycle_error(
                        cycle_error,
                        processing_cycle=processing_cycle,
                        selection_cycle=selection_cycle,
                    )

def _process_pending_price_source(access: CompanyAccess, *, trace=None) -> None:
    if not st.session_state.get("_price_source_processing"):
        return

    pending = st.session_state.get("_price_source_pending") or {}
    future = pending.get("future")
    if not isinstance(future, Future) or not future.done():
        return

    uploader_version = int(st.session_state.get("_price_source_uploader_version") or 0)
    try:
        result = future.result()
    except CancelledError:
        st.session_state._price_source_notice = {
            "cancelled": True,
            "processing_cycle": pending.get("processing_cycle"),
            "selection_cycle": pending.get("selection_cycle"),
        }
    except PriceSourceError as exc:
        if "cancelled" in str(exc).casefold():
            st.session_state._price_source_notice = {
                "cancelled": True,
                "processing_cycle": pending.get("processing_cycle"),
                "selection_cycle": pending.get("selection_cycle"),
            }
        else:
            st.session_state._price_source_error = str(exc)
    except PermissionError:
        st.session_state._price_source_error = "Only the company owner can add price sources."
    except Exception as exc:
        logger.exception("Price source processing failed")
        st.session_state._price_source_error = _price_source_failure_message(exc)
    else:
        _clear_price_lists_snapshot()
        st.session_state._price_source_uploader_version = uploader_version + 1
        st.session_state.pop("_price_source_selection_fingerprint", None)
        if hasattr(result, "summary"):
            summary = dict(result.summary)
            summary["full_cycle_duration_seconds"] = (
                time.perf_counter() - float(pending.get("user_cycle_started_at") or time.perf_counter())
            )
            st.session_state._price_source_notice = {
                "source_id": getattr(result, "source_id", None),
                "summary": summary,
                "processing_cycle": pending.get("processing_cycle"),
                "selection_cycle": pending.get("selection_cycle"),
            }
        else:
            st.session_state._price_source_notice = result
        if trace:
            trace.event(
                "server.price_source_ui_terminal_result",
                metadata={
                    "processing_cycle": pending.get("processing_cycle"),
                    "source_id": getattr(result, "source_id", None),
                    "outcome": "success",
                },
            )
    finally:
        st.session_state._price_source_processing = False
        st.session_state.pop("_price_source_cancelling", None)
        st.session_state.pop("_price_source_pending", None)


def _restore_active_price_source_processing(access: CompanyAccess) -> None:
    """Reattach a reloaded browser session to its still-running server job."""
    if st.session_state.get("_price_source_processing"):
        return
    active = active_price_source_job(str(access.company_id))
    if active is None:
        return
    processing_cycle = int(
        st.session_state.get("_price_source_processing_cycle") or 0
    ) + 1
    st.session_state._price_source_processing_cycle = processing_cycle
    st.session_state._price_source_pending = {
        "future": active.future,
        "processing_cycle": processing_cycle,
        "selection_cycle": int(
            st.session_state.get("_price_source_selection_cycle") or 0
        ),
        "user_cycle_started_at": active.started_at,
        "user_cycle_started_at_epoch_ms": active.started_at_epoch_ms,
        "job_id": getattr(active, "job_id", None),
    }
    st.session_state._price_source_processing = True
    st.session_state.pop("_price_source_error", None)
    st.session_state.pop("_price_source_start_rejected", None)


@st.fragment(run_every=1.0, parallel=True)
def _render_price_source_processing_status(access: CompanyAccess, *, trace=None) -> None:
    """Refresh only the terminal state while the worker runs in background."""
    purge_finished = _process_pending_price_source_purges()
    save_finished = _process_pending_price_source_row_saves(access, trace=trace)
    if _start_price_source_purge_reconcile(access):
        st.rerun(scope="app")
        return
    if purge_finished:
        if not _price_source_has_unsubmitted_selection():
            st.rerun(scope="app")
        return
    if save_finished:
        return
    if not st.session_state.get("_price_source_processing"):
        return
    pending = st.session_state.get("_price_source_pending") or {}
    future = pending.get("future")
    if isinstance(future, Future) and future.done():
        _process_pending_price_source(access, trace=trace)
        st.rerun(scope="app")


def _set_price_source_action_notice(message: str) -> None:
    st.session_state._price_source_action_notice = {
        "message": message,
        "created_at": time.monotonic(),
    }


def _render_price_source_toast(message: str, *, duration_ms: int, kind: str) -> None:
    st.markdown(
        '<div class="price-lists-toast price-lists-toast-' + escape(kind) + '" '
        f'data-duration-ms="{duration_ms}"><span>{escape(message)}</span>'
        '<button type="button" aria-label="Dismiss">×</button></div>',
        unsafe_allow_html=True,
    )
    install_price_source_notice_guard()


def _render_price_source_cycle_result(
    message: str,
    *,
    processing_cycle: int,
    selection_cycle: int,
) -> None:
    """Keep the terminal extraction result directly below the upload controls."""
    st.markdown(
        '<div class="price-lists-toast price-lists-toast-result price-source-cycle-result" '
        f'data-duration-ms="0" data-processing-cycle="{processing_cycle}" '
        f'data-selection-cycle="{selection_cycle}"><span>'
        + escape(message)
        + '</span><button type="button" aria-label="Dismiss">×</button></div>',
        unsafe_allow_html=True,
    )
    install_price_source_notice_guard()


def _render_price_source_cycle_error(
    message: str,
    *,
    processing_cycle: int,
    selection_cycle: int,
) -> None:
    st.markdown(
        '<div class="price-lists-toast price-source-cycle-result price-source-cycle-error" '
        f'data-duration-ms="0" data-processing-cycle="{processing_cycle}" '
        f'data-selection-cycle="{selection_cycle}"><span>'
        + escape(message) + '</span>'
        '<button type="button" aria-label="Dismiss">×</button></div>',
        unsafe_allow_html=True,
    )
    install_price_source_notice_guard()


@st.fragment
def _render_price_lists(access: CompanyAccess, *, trace=None) -> None:
    if access.role != "owner":
        st.info("Price sources are available to the company owner.")
        return

    _restore_active_price_source_processing(access)
    _process_pending_price_source(access, trace=trace)
    _process_pending_price_source_row_saves(access, trace=trace)

    # Keep the dashboard in the upload card, so it cannot leave a detached
    # blank region after the processing marker is removed.
    notice_result = st.session_state.get("_price_source_notice")
    if st.session_state.get("_price_source_processing"):
        # The queue callback clears the prior terminal result. This guard also
        # prevents stale session state from rendering during a rerun race.
        cycle_result = None
    elif isinstance(notice_result, dict):
        cycle_result = notice_result
    elif notice_result:
        state = st.session_state.get("_price_lists_projection_state") or {}
        cycle_result = next(
            (
                source
                for source in (state.get("results", {}).get("sources") or [])
                if str(source.get("source_id")) == str(notice_result)
            ),
            None,
        )
    else:
        cycle_result = None
    error = st.session_state.pop("_price_source_error", None)
    _render_price_source_add(
        access, trace=trace, cycle_result=cycle_result, cycle_error=error,
    )
    _render_price_source_processing_status(access, trace=trace)
    install_price_source_remove_guard()

    action_notice = st.session_state.get("_price_source_action_notice")
    if isinstance(action_notice, dict):
        age = time.monotonic() - float(action_notice.get("created_at") or 0)
        if age < 5:
            _render_price_source_toast(
                str(action_notice.get("message") or "Saved"),
                duration_ms=max(1, int((5 - age) * 1000)),
                kind="saved",
            )
        else:
            st.session_state.pop("_price_source_action_notice", None)
    elif action_notice:
        _set_price_source_action_notice(str(action_notice))
    action_error = st.session_state.pop("_price_source_action_error", None)
    if action_error:
        st.error(action_error)

    _render_price_lists_projections(access, trace=trace)
    _refresh_price_lists_projections(access)


@st.fragment
def _render_price_lists_projections(access: CompanyAccess, *, trace=None) -> None:
    """Render the ordered projections as soon as each background read completes."""
    results, errors, _futures = _poll_price_lists_projections(access)
    _settle_price_source_row_save_reconciliations(trace=trace)
    _settle_price_source_purge_reconcile()
    hidden_source_ids = _price_source_hidden_ids()

    def projection(name: str) -> list[dict] | None:
        records = results.get(name)
        if records is None:
            return None
        return _without_purging_price_source_records(records, hidden_source_ids)

    sources = projection("sources")
    catalog = projection("catalog")
    review_rows = projection("review")
    material_jobs = projection("material_jobs")

    # Each projection can become usable independently. Closed groups do not
    # build row widgets, so a selected catalog group takes rendering priority.
    with st.container(key="price_catalog_shell"):
        with st.container(key="price_catalog_section"):
            if st.session_state.get("_price_source_purge_refresh_pending"):
                _render_price_lists_loading()
            else:
                _render_price_source_save_progress()
                if errors.get("catalog"):
                    st.info(errors["catalog"])
                elif catalog is None:
                    _render_pending_price_catalog(access)
                elif catalog:
                    _render_price_catalog(access, catalog, sources or [])

                if errors.get("material_jobs"):
                    st.info(errors["material_jobs"])
                elif material_jobs:
                    _render_material_jobs(access, material_jobs)

                if errors.get("review"):
                    st.info(errors["review"])
                elif review_rows:
                    with _price_group(access, "review", f"Needs review · {len(review_rows)}") as group:
                        if group.open or st.session_state.get("_editing_price_source_row"):
                            _render_price_source_review_queue(access, review_rows)

        with st.container(key="price_source_library_section"):
            st.markdown(
                '<span id="source-library" class="price-source-library-anchor"></span>',
                unsafe_allow_html=True,
            )
            library_open_once = bool(
                st.session_state.pop("_price_source_library_open_once", False)
            )
            with _price_group(access, "source-library",
                    f'Source library · {len(sources) if sources is not None else "…"}',
                    open_once=library_open_once) as group:
                if not group.open:
                    return
                if sources is None and not errors.get("sources"):
                    _render_price_lists_loading()
                    return
                visible_sources = sources or []
                if errors.get("sources"):
                    st.info(errors["sources"])
                elif not visible_sources:
                    st.info("No source documents yet.")
                else:
                    with st.container(key="price_source_list_card"):
                        header = st.columns([2.15, 1.1, 0.95, 0.55, 0.62, 0.62, 0.72])
                        for column, label in zip(
                            header,
                            ("Supplier / source", "Document type", "Department", "Rows", "", ""),
                        ):
                            if label:
                                column.markdown(
                                    f'<span class="price-source-row-label">{label}</span>',
                                    unsafe_allow_html=True,
                                )
                        for source in visible_sources:
                            source_id = str(source["source_id"])
                            summary = source.get("processing_summary") or {}
                            # This keyed wrapper is the only DOM node the client may
                            # hide optimistically. Do not target Streamlit's generic
                            # horizontal blocks: they can contain unrelated page UI.
                            with st.container(key=f"price_source_row_{source_id}"):
                                left, document_col, department_col, items_col, action_col, settings_col, remove_col = st.columns(
                                    [2.15, 1.1, 0.95, 0.55, 0.62, 0.62, 0.72],
                                    vertical_alignment="center",
                                )
                                with left:
                                    st.markdown(
                                        f'<span class="price-source-library-supplier" title="{escape(_price_source_supplier(source))}">'
                                        f'{escape(_price_source_short_text(_price_source_supplier(source)))}</span>'
                                        f'<span class="price-source-file" title="{escape(_price_source_invoice_label(source))}">'
                                        f'{escape(_price_source_short_text(_price_source_invoice_label(source), limit=32))}</span>',
                                        unsafe_allow_html=True,
                                    )
                                with document_col:
                                    st.markdown(
                                        f'<span class="price-catalog-cell">{escape(_price_source_document_label(source))}</span>',
                                        unsafe_allow_html=True,
                                    )
                                with department_col:
                                    department_label, _ = _price_source_classification(source)
                                    st.markdown(
                                        f'<span class="price-catalog-cell">{escape(department_label)}</span>',
                                        unsafe_allow_html=True,
                                    )
                                with items_col:
                                    row_count = int(summary.get("total") or 0)
                                    st.markdown(
                                        f'<span class="price-catalog-cell">{row_count}</span>',
                                        unsafe_allow_html=True,
                                    )
                                with action_col:
                                    source_url = _price_source_direct_url(access, source)
                                    if source_url:
                                        st.link_button(
                                            "View",
                                            source_url,
                                            key=f"view_price_source_{source_id}",
                                            use_container_width=True,
                                        )
                                    elif source.get("source_kind") != "url":
                                        # Keep a missing Storage original visible as a recoverable
                                        # source-integrity issue. A blank action cell looked like a
                                        # rendering fault and gave the owner no explanation or remedy.
                                        st.button(
                                            "Unavailable",
                                            key=f"view_price_source_unavailable_{source_id}",
                                            disabled=True,
                                            help="The original upload is unavailable. Re-upload the source to restore View.",
                                            use_container_width=True,
                                        )
                                with settings_col:
                                    st.button(
                                        "Edit",
                                        key=f"edit_price_source_supplier_{source_id}",
                                        use_container_width=True,
                                        on_click=_open_price_source_supplier_settings,
                                        args=(source_id,),
                                    )
                                with remove_col:
                                    st.button(
                                        "Delete",
                                        key=f"delete_price_source_{source_id}",
                                        use_container_width=True,
                                        on_click=_start_price_source_purge_action,
                                        args=(access, source_id),
                                    )
                            if st.session_state.get("_editing_price_source_supplier") == source_id:
                                _render_price_source_supplier_settings(access, source)


@st.fragment(run_every=1.0, parallel=True)
def _refresh_price_lists_projections(access: CompanyAccess) -> None:
    """Refresh the page only when a background projection has new data."""
    state = _price_lists_projection_state(access)
    before = int(state.get("revision") or 0)
    results, errors, _futures = _poll_price_lists_projections(access)
    after = int(state.get("revision") or 0)
    if after > before and not _price_source_has_unsubmitted_selection():
        st.rerun(scope="app")



def _render_owner_bank_details(access: CompanyAccess, profile: dict) -> None:
    with st.form("company_profile_company_details"):
        first_left, first_right = st.columns(2)
        with first_left:
            company_name = _text_input(profile, "Company name", "company_name")
        with first_right:
            registration = _text_input(
                profile, "Company registration number (ח.פ. / ע.פ. / ע.מ.)", "company_registration_number"
            )

        legal_name_left, legal_name_right = st.columns(2)
        with legal_name_left:
            legal_name_hebrew = _text_input(
                profile,
                "Company legal name (Hebrew)",
                "legal_name_hebrew",
            )
        with legal_name_right:
            legal_name = _text_input(
                profile,
                "Company legal name (English)",
                "legal_name",
            )

        bank_first_left, bank_first_right = st.columns(2)
        with bank_first_left:
            bank_name = _text_input(profile, "Bank name", "bank_name")
        with bank_first_right:
            bank_number = _text_input(profile, "Bank number", "bank_number")

        bank_second_left, bank_second_right = st.columns(2)
        with bank_second_left:
            branch_number = _text_input(profile, "Branch number", "branch_number")
        with bank_second_right:
            account_number = _text_input(profile, "Account number", "account_number")

        international_left, international_right = st.columns(2)
        with international_left:
            iban = _text_input(profile, "IBAN", "iban")
        with international_right:
            swift = _text_input(profile, "BIC", "swift")
        saved = _profile_save_button("Save Bank Details")
    invalid_fields: set[str] = set()
    if saved:
        bank_values = {
            "company_name": company_name,
            "company_registration_number": registration,
            "legal_name_hebrew": legal_name_hebrew,
            "bank_name": bank_name,
            "bank_number": bank_number,
            "branch_number": branch_number,
            "account_number": account_number,
            "legal_name": legal_name,
            "iban": iban,
            "swift": swift,
        }
        invalid_fields = company_bank_details_validation_errors(bank_values)
        if not invalid_fields:
            _save_profile_section(access, bank_values, success_message="Bank details saved")
        else:
            _profile_save_ack(access, "bank_details", ok=False)
    install_company_bank_details_input_guard(invalid_fields)


def _render_owner_contacts(access: CompanyAccess, profile: dict, *, trace=None) -> None:
    with st.form("company_profile_contacts"):
        contact_left, contact_right = st.columns(2)
        with contact_left:
            official_email = _text_input(
                profile, "Official email", "public_email", placeholder="office@company.com"
            )
        with contact_right:
            phone = st.text_input(
                "Phone",
                value=_format_israeli_phone(profile.get("public_phone")),
                key="profile_public_phone",
                placeholder="+972 00 000 0000",
            )
        website = _text_input(profile, "Website", "website_url", placeholder="https://company.com")

        address_first_left, address_first_right = st.columns(2)
        with address_first_left:
            street = _text_input(profile, "Street", "address_street")
        with address_first_right:
            house_number = _text_input(profile, "House Number", "address_house_number")
        address_second_left, address_second_right = st.columns(2)
        with address_second_left:
            city = _text_input(profile, "City", "address_city")
        with address_second_right:
            postal_code = _text_input(profile, "Postal code", "address_postal_code")

        social_left, social_middle, social_right = st.columns(3)
        with social_left:
            facebook = _text_input(
                profile, "Facebook", "facebook_url", placeholder="https://facebook.com/..."
            )
        with social_middle:
            linkedin = _text_input(
                profile, "LinkedIn", "linkedin_url", placeholder="https://linkedin.com/company/..."
            )
        with social_right:
            instagram = _text_input(
                profile, "Instagram", "instagram_url", placeholder="https://instagram.com/..."
            )
        maps_left, maps_right = st.columns(2)
        with maps_left:
            google_maps = _text_input(profile, "Google Maps", "google_maps_url", placeholder="https://maps.app.goo.gl/...")
        with maps_right:
            waze = _text_input(profile, "Waze", "waze_url", placeholder="https://waze.com/ul?...")
        saved = _profile_save_button("Save Contacts")
    invalid_fields: set[str] = set()
    if saved:
        contact_values = {
            "public_email": official_email,
            "public_phone": phone,
            "website_url": website,
            "address_street": street,
            "address_house_number": house_number,
            "address_city": city,
            "address_postal_code": postal_code,
            "linkedin_url": linkedin,
            "instagram_url": instagram,
            "facebook_url": facebook,
            "google_maps_url": google_maps,
            "waze_url": waze,
        }
        invalid_fields = company_contact_validation_errors(contact_values)
        if not invalid_fields:
            _save_profile_section(access, contact_values, success_message="Contacts saved")
        else:
            _profile_save_ack(access, "contacts", ok=False)
    install_company_contacts_input_guard(invalid_fields)
    _render_company_logo_card(access, profile, editable=True, trace=trace)


def _render_member_bank_details(profile: dict) -> None:
    _read_only_group("Bank Details", [
        ("Company name", profile.get("company_name")),
        ("Company registration number", profile.get("company_registration_number")),
        ("Company legal name (Hebrew)", profile.get("legal_name_hebrew")),
        ("Bank name", profile.get("bank_name")),
        ("Bank number", profile.get("bank_number")),
        ("Branch number", profile.get("branch_number")),
        ("Account number", profile.get("account_number")),
        ("Company legal name (English)", profile.get("legal_name")),
        ("IBAN", profile.get("iban")),
        ("BIC", profile.get("swift")),
    ])


def _render_member_contacts(access: CompanyAccess, profile: dict, *, trace=None) -> None:
    _read_only_group("Contacts", [
        ("Official email", profile.get("public_email")),
        ("Phone", profile.get("public_phone")),
        ("Website", profile.get("website_url")),
        ("Street", profile.get("address_street")),
        ("House Number", profile.get("address_house_number")),
        ("City", profile.get("address_city")),
        ("Postal code", profile.get("address_postal_code")),
        ("Facebook", profile.get("facebook_url")),
        ("LinkedIn", profile.get("linkedin_url")),
        ("Instagram", profile.get("instagram_url")),
        ("Google Maps", profile.get("google_maps_url")),
        ("Waze", profile.get("waze_url")),
    ])
    _render_company_logo_card(access, profile, editable=False, trace=trace)


def _metric_amount(value: object) -> float:
    try:
        cleaned = (
            str(value or "0")
            .replace("₪", "")
            .replace("%", "")
            .replace(",", "")
            .replace("\u202f", "")
            .replace(" ", "")
            .strip()
        )
        return max(0.0, float(cleaned or 0))
    except (TypeError, ValueError):
        return 0.0


def _metric_money(value: object) -> str:
    return f"₪{round(_metric_amount(value)):,}".replace(",", "\u202f")


def _metric_percent_text(value: object) -> str:
    number = min(100.0, _metric_amount(value))
    if number == int(number):
        return f"{int(number)}%"
    text = f"{number:.2f}".rstrip("0").rstrip(".")
    return f"{text}%"


def _ensure_metric_text_state(key: str, default: str) -> None:
    if key not in st.session_state or not isinstance(st.session_state[key], str):
        st.session_state[key] = default


def _normalize_metric_money(key: str) -> None:
    st.session_state[key] = _metric_money(st.session_state.get(key))


def _normalize_metric_percent(key: str) -> None:
    st.session_state[key] = _metric_percent_text(st.session_state.get(key))


def _metric_vat(field: str, net_amount: float, vat_percent: float) -> int:
    if field == "arnona_facilities_cost":
        return 0
    return round(net_amount * vat_percent / 100)


def _consume_company_metrics_snapshot(
    access: CompanyAccess,
    raw_snapshot: str | None,
) -> str | None:
    if not raw_snapshot:
        return None
    snapshot = json.loads(str(raw_snapshot))
    nonce = snapshot.get("nonce") if isinstance(snapshot, dict) else None
    if not isinstance(nonce, str) or not nonce:
        raise ValueError("Overhead expenses payload is invalid.")
    if nonce == st.session_state.get("_company_metrics_consumed_nonce"):
        return None
    st.session_state["_company_metrics_consumed_nonce"] = nonce

    monthly_values = snapshot.get("monthly")
    if not isinstance(monthly_values, dict):
        raise ValueError("Overhead expenses payload is invalid.")
    save_company_metrics(access, {}, monthly_values)
    return "Overhead expenses saved"


def _consume_company_pricing_snapshot(access: CompanyAccess, raw_snapshot: str | None) -> str | None:
    if not raw_snapshot:
        return None
    snapshot = json.loads(str(raw_snapshot))
    nonce = snapshot.get("nonce") if isinstance(snapshot, dict) else None
    if not isinstance(nonce, str) or not nonce:
        raise ValueError("Pricing Cost payload is invalid.")
    if nonce == st.session_state.get("_company_pricing_consumed_nonce"):
        return None
    st.session_state["_company_pricing_consumed_nonce"] = nonce
    settings_values = snapshot.get("settings")
    if not isinstance(settings_values, dict):
        raise ValueError("Pricing Cost payload is invalid.")
    save_company_pricing(access, settings_values)
    return "Pricing Cost saved"


@st.fragment
def _render_metrics_save(access: CompanyAccess) -> None:
    save_message = None
    try:
        with st.container(key="company_metrics_bridge_host"):
            raw_snapshot = company_metrics_bridge(key="company_metrics_bridge", mode="metrics")
        save_message = _consume_company_metrics_snapshot(access, raw_snapshot)
    except ValueError as exc:
        _profile_save_ack(access, "metrics", ok=False)
        st.error(str(exc))
    except PermissionError:
        _profile_save_ack(access, "metrics", ok=False)
        st.error("Only the company owner can save these overhead expenses.")
    except Exception:
        _profile_save_ack(access, "metrics", ok=False)
        logger.exception("Company overhead expenses save failed")
        st.error("Overhead expenses were not saved. Try again in a moment.")
        return

    if save_message:
        _profile_save_ack(access, "metrics")


@st.fragment
def _render_pricing_save(access: CompanyAccess) -> None:
    try:
        with st.container(key="company_pricing_bridge_host"):
            raw_snapshot = company_metrics_bridge(key="company_pricing_bridge", mode="pricing")
        save_message = _consume_company_pricing_snapshot(access, raw_snapshot)
    except ValueError as exc:
        _profile_save_ack(access, "pricing", ok=False)
        st.error(str(exc))
        return
    except PermissionError:
        _profile_save_ack(access, "pricing", ok=False)
        st.error("Only the company owner can save these pricing settings.")
        return
    except Exception:
        _profile_save_ack(access, "pricing", ok=False)
        logger.exception("Company pricing save failed")
        st.error("Pricing Cost was not saved. Try again in a moment.")
        return
    if save_message:
        _profile_save_ack(access, "pricing")


def _render_metrics(access: CompanyAccess) -> None:
    try:
        settings, monthly = load_company_metrics(access)
    except Exception:
        st.error("Overhead expenses are unavailable right now. Try again in a moment.")
        return

    editable = access.role == "owner"
    with st.container(key="company_metrics_card", border=True):
        vat_percent = min(100.0, _metric_amount(settings.get("vat_percent", 18)))

        st.markdown(
            company_metrics_view.table_html(
                (("Management & Administration", (("management_administration_cost", "Management and office payroll"),)),) + METRIC_GROUPS,
                monthly,
                vat_percent,
                editable=editable,
                readonly_fields=('management_administration_cost',),
                vat_exempt_fields=('management_administration_cost',),
            ),
            unsafe_allow_html=True,
        )

        if editable:
            st.markdown(company_metrics_view.save_action_html(), unsafe_allow_html=True)
            install_company_metrics_input_guard()
            _render_metrics_save(access)


def _render_pricing(access: CompanyAccess) -> None:
    try:
        settings, _monthly = load_company_metrics(access)
    except Exception:
        st.error("Pricing Cost is unavailable right now. Try again in a moment.")
        return
    editable = access.role == "owner"
    with st.container(key="company_pricing_card", border=True):
        st.markdown(company_metrics_view.pricing_table_html(settings, editable=editable), unsafe_allow_html=True)
        if editable:
            st.markdown(company_metrics_view.save_action_html(label="SAVE PRICING COST", action="pricing"), unsafe_allow_html=True)
            install_company_metrics_input_guard()
            _render_pricing_save(access)


def _render_users(access: CompanyAccess) -> None:
    from state.company_auth import create_company_join_url, remove_company_member

    try:
        members = load_company_members(access)
        removable_members = {
            str(member.get("User ID") or ""): member
            for member in members
            if member.get("Role") != "Company Admin" and member.get("User ID")
        }
        rows = "".join(
            "<tr>"
            f"<td>{escape(str(member['Email']))}</td>"
            f"<td>{escape(str(member['Role']))}</td>"
            + (
                '<td class="company-user-action-cell">'
                + (
                    '<button type="button" class="company-user-delete" '
                    'data-company-user-delete '
                    f'data-member-id="{escape(str(member.get("User ID") or ""))}" '
                    'aria-label="Remove user access" title="Remove user access">×</button>'
                    if member.get("Role") != "Company Admin"
                    else ""
                )
                + "</td>"
                if access.role == "owner"
                else ""
            )
            + "</tr>"
            for member in members
        )
        action_header = "<th aria-label=\"Action\"></th>" if access.role == "owner" else ""
        markup = (
            '<div class="company-profile-users"><table>'
            f'<thead><tr><th>Email</th><th>Role</th>{action_header}</tr></thead>'
            f"<tbody>{rows}</tbody></table></div>"
        )
    except Exception:
        st.error("Company users are unavailable right now.")
        return

    st.markdown(markup, unsafe_allow_html=True)

    if access.role != "owner":
        return

    raw_user_request = None
    with st.container(key="company_users_bridge_host"):
        raw_user_request = company_labor_bridge(key="company_users_bridge")
    if raw_user_request:
        try:
            request = json.loads(raw_user_request)
        except (TypeError, json.JSONDecodeError):
            request = None
        if isinstance(request, dict):
            nonce = _clean(request.get("nonce"))
            member_id = _clean(request.get("memberId"))
            if (
                request.get("action") == "user_delete"
                and nonce
                and nonce != st.session_state.get("_company_user_action_nonce")
                and member_id in removable_members
            ):
                st.session_state._company_user_action_nonce = nonce
                st.session_state._company_user_remove_id = member_id

    member_id = _clean(st.session_state.get("_company_user_remove_id"))
    removing = removable_members.get(member_id)
    if removing:
        def cancel_remove() -> None:
            st.session_state._company_user_remove_id = ""

        def confirm_remove() -> None:
            started_at = time.perf_counter()
            try:
                remove_company_member(access, member_id)
                _invalidate_profile_read(access, "members")
                st.session_state._company_user_remove_id = ""
                st.session_state._company_user_removed = True
                st.session_state.company_profile_tab = "Users"
                st.session_state._runtime_completed_action = {
                    "action": "company_member_access_removed",
                    "status": "ok",
                    "duration_ms": (time.perf_counter() - started_at) * 1000,
                }
            except (PermissionError, ValueError) as exc:
                st.session_state._company_user_remove_error = str(exc)
            except Exception:
                logger.exception("Company member removal failed")
                st.session_state._company_user_remove_error = (
                    "The user's access was not removed. Try again in a moment."
                )

        with st.container(key="company_user_remove_confirmation", border=True):
            st.warning(f"Remove access for {removing['Email']}?")
            remove_error = st.session_state.pop("_company_user_remove_error", None)
            if remove_error:
                st.error(remove_error)
            confirm_column, cancel_column = st.columns([3, 1])
            with confirm_column:
                st.button(
                    "Remove Access",
                    key="company_user_remove_confirm",
                    type="primary",
                    use_container_width=True,
                    on_click=confirm_remove,
                )
            with cancel_column:
                st.button(
                    "Cancel",
                    key="company_user_remove_cancel",
                    use_container_width=True,
                    on_click=cancel_remove,
                )
        return

    if st.session_state.pop("_company_user_removed", False):
        _profile_save_ack(access, "users_remove")

    def generate_invitation() -> None:
        started_at = time.perf_counter()
        try:
            st.session_state._company_generated_invite_url = (
                create_company_join_url(access)
            )
            st.session_state.company_profile_tab = "Users"
            st.session_state.pop("_company_invite_error", None)
            st.session_state._runtime_completed_action = {
                "action": "company_member_invite_created",
                "status": "ok",
                "duration_ms": (time.perf_counter() - started_at) * 1000,
            }
        except Exception:
            logger.exception("Company member invitation creation failed")
            st.session_state._company_invite_error = (
                "The invitation link could not be created. Try again in a moment."
            )

    st.button(
        "Generate Invitation Link",
        key="company_generate_invitation",
        type="primary",
        use_container_width=True,
        on_click=generate_invitation,
    )

    invite_error = st.session_state.pop("_company_invite_error", None)
    if invite_error:
        st.error(invite_error)

    generated_url = str(st.session_state.get("_company_generated_invite_url") or "")
    if generated_url:
        safe_url = escape(generated_url, quote=True)
        st.markdown(
            '<div class="company-profile-users company-profile-invite">'
            '<table><thead><tr><th>Invitation Link · Valid for 24 Hours</th></tr></thead>'
            '<tbody><tr><td><div class="company-profile-invite-value">'
            f'<span class="company-profile-invite-text">{escape(generated_url)}</span>'
            '<button type="button" class="company-invite-copy" '
            f'data-company-invite-copy data-invite-url="{safe_url}" '
            'aria-label="Copy invitation link">Copy</button>'
            '</div></td></tr></tbody></table></div>',
            unsafe_allow_html=True,
        )


def _labor_position_label(position_code: object) -> str:
    code = _clean(position_code)
    for positions in LABOR_POSITIONS.values():
        for candidate, label in positions:
            if candidate == code:
                return label
    if code in LABOR_LEGACY_POSITION_LABELS:
        return LABOR_LEGACY_POSITION_LABELS[code]
    return code.replace("_", " ").title() or "Not set"


def _labor_employment_factor(employee: dict) -> float:
    return round(
        float(
            employee.get("employment_factor")
            or LABOR_DEFAULT_EMPLOYMENT_FACTOR
        ),
        2,
    )


def _labor_hourly_cost(employee: dict) -> float | None:
    if employee.get("pay_type") != "hourly_rate":
        return None
    if employee.get("total_hourly_cost") is not None:
        return round(float(employee.get("total_hourly_cost") or 0), 2)
    return round(
        float(employee.get("gross_hourly_rate") or 0)
        * _labor_employment_factor(employee),
        2,
    )


def _labor_monthly_cost(employee: dict) -> float:
    if employee.get("total_monthly_cost") is not None:
        return round(float(employee.get("total_monthly_cost") or 0), 2)
    base_cost = (
        float(employee.get("gross_hourly_rate") or 0)
        * float(employee.get("monthly_hours") or 0)
        if employee.get("pay_type") == "hourly_rate"
        else float(employee.get("gross_monthly_salary") or 0)
    )
    return round(base_cost * _labor_employment_factor(employee), 2)


def _labor_money(value: object) -> str:
    amount = int(float(value or 0) + .5)
    return f"₪{amount:,}".replace(",", "\u202f")


def _labor_number(value: object) -> str:
    amount = round(float(value or 0), 2)
    return str(int(amount)) if amount == int(amount) else f"{amount:.2f}".rstrip("0")


def _labor_pay_details(employee: dict) -> str:
    if employee.get("pay_type") == "hourly_rate":
        return (
            f"{_labor_money(employee.get('gross_hourly_rate'))}/h · "
            f"{_labor_number(employee.get('monthly_hours'))}h"
        )
    return _labor_money(employee.get("gross_monthly_salary"))


def _labor_table_pay_type(pay_type: object) -> str:
    return {
        "hourly_rate": "Hourly",
        "monthly_salary": "Monthly",
    }.get(_clean(pay_type), "Not set")


def _render_employee_list(employees: list[dict]) -> None:
    if not employees:
        st.info("No workers have been added yet.")
        return
    rows = "".join(
        "<tr>"
        '<td><div class="company-labor-actions">'
        '<button type="button" class="company-labor-edit" data-company-labor-edit '
        f'data-employee-id="{escape(_clean(employee.get("employee_id")))}" '
        'aria-label="Edit worker" title="Edit worker">✎</button>'
        '<button type="button" class="company-labor-delete" data-company-labor-delete '
        f'data-employee-id="{escape(_clean(employee.get("employee_id")))}" '
        'aria-label="Remove worker" title="Remove worker">×</button>'
        "</div></td>"
        f"<td><strong>{escape(_clean(employee.get('worker_name')))}</strong></td>"
        f"<td>{escape(LABOR_DEPARTMENTS.get(_clean(employee.get('department')), 'Not set'))}</td>"
        f"<td>{escape(_labor_position_label(employee.get('position_code')))}</td>"
        f"<td>{escape(_labor_table_pay_type(employee.get('pay_type')))}</td>"
        f"<td>{escape(_labor_pay_details(employee))}</td>"
        f"<td><strong>{escape(_labor_money(_labor_monthly_cost(employee)))}</strong></td>"
        "</tr>"
        for employee in sorted(
            employees,
            key=lambda item: (
                {"production": 0, "management": 1, "office": 2}.get(
                    _clean(item.get("department")), 3
                ),
                _clean(item.get("worker_name")).lower(),
            ),
        )
    )
    total_hours = sum(
        float(employee.get("monthly_hours") or 0)
        for employee in employees
        if employee.get("pay_type") == "hourly_rate"
    )
    total_cost = sum(_labor_monthly_cost(employee) for employee in employees)
    st.markdown(
        '<div class="company-profile-users company-labor-list"><table>'
        '<colgroup><col class="company-labor-col-actions">'
        '<col class="company-labor-col-worker">'
        '<col class="company-labor-col-department">'
        '<col class="company-labor-col-position">'
        '<col class="company-labor-col-pay-type">'
        '<col class="company-labor-col-details"><col class="company-labor-col-monthly">'
        '</colgroup>'
        '<thead><tr class="company-labor-total-row">'
        '<th colspan="5">Total Monthly</th>'
        f'<th>{escape(_labor_number(total_hours))} h</th>'
        f'<th>{escape(_labor_money(total_cost))}</th></tr>'
        '<tr><th aria-label="Actions"></th><th>Worker</th><th>Department</th>'
        '<th>Position</th><th>Pay Type</th><th>Pay Details</th><th>Monthly</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def _apply_labor_form_reset() -> None:
    if not st.session_state.pop("_labor_form_reset_pending", False):
        return
    st.session_state["_labor_form_version"] = int(
        st.session_state.get("_labor_form_version", 0)
    ) + 1
    st.session_state["_labor_edit_employee_id"] = ""
    st.session_state["_labor_delete_employee_id"] = ""
    for key in list(st.session_state):
        if str(key).startswith("labor_form_"):
            st.session_state.pop(key, None)


def _clear_labor_position(position_key: str) -> None:
    st.session_state.pop(position_key, None)


def _labor_input_number(
    value: object,
    *,
    label: str,
    decimals: int,
    whole: bool = False,
) -> float:
    cleaned = (
        str(value or "")
        .replace("₪", "")
        .replace(",", "")
        .replace("\u202f", "")
        .replace(" ", "")
        .strip()
    )
    try:
        number = float(cleaned)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a number.") from None
    if number <= 0:
        raise ValueError(f"{label} must be greater than zero.")
    if whole and number != int(number):
        raise ValueError(f"{label} must be a whole number.")
    return float(int(number)) if whole else round(number, decimals)


def _labor_form_number(
    value: object,
    *,
    decimals: int = 2,
    grouped: bool = False,
) -> str:
    number = round(float(value or 0), decimals)
    if number == int(number):
        integer = f"{int(number):,}" if grouped else str(int(number))
        return integer.replace(",", "\u202f")
    template = f"{{:,.{decimals}f}}" if grouped else f"{{:.{decimals}f}}"
    return template.format(number).rstrip("0").rstrip(".").replace(",", "\u202f")


def _format_grouped_number_input(widget_key: str, decimals: int = 2) -> None:
    value = st.session_state.get(widget_key)
    if str(value or "").strip() == "":
        return
    st.session_state[widget_key] = _labor_form_number(
        _metric_amount(value),
        decimals=decimals,
        grouped=True,
    )


def _clear_labor_pay_values(key_prefix: str) -> None:
    for suffix in (
        "gross_monthly_salary",
        "gross_hourly_rate",
        "monthly_hours",
        "employment_factor",
        "total_hourly_cost",
        "total_monthly_cost",
    ):
        st.session_state.pop(f"{key_prefix}_{suffix}", None)


def _sync_labor_totals(key_prefix: str, pay_type: str) -> None:
    factor = _metric_amount(
        st.session_state.get(
            f"{key_prefix}_employment_factor",
            LABOR_DEFAULT_EMPLOYMENT_FACTOR,
        )
    )
    st.session_state[f"{key_prefix}_employment_factor"] = f"{factor:.2f}"
    if pay_type == "monthly_salary":
        salary_key = f"{key_prefix}_gross_monthly_salary"
        salary = _metric_amount(st.session_state.get(salary_key))
        st.session_state[salary_key] = _labor_form_number(
            salary,
            decimals=0,
            grouped=True,
        )
        st.session_state[f"{key_prefix}_total_monthly_cost"] = _labor_money(
            salary * factor
        )
        return
    rate_key = f"{key_prefix}_gross_hourly_rate"
    hours_key = f"{key_prefix}_monthly_hours"
    hourly_rate = _metric_amount(st.session_state.get(rate_key))
    monthly_hours = _metric_amount(st.session_state.get(hours_key))
    st.session_state[rate_key] = _labor_form_number(
        hourly_rate,
        decimals=0,
        grouped=True,
    )
    st.session_state[hours_key] = _labor_form_number(
        monthly_hours,
        decimals=1,
        grouped=True,
    )
    st.session_state[f"{key_prefix}_total_hourly_cost"] = _labor_money(
        hourly_rate * factor
    )
    st.session_state[f"{key_prefix}_total_monthly_cost"] = _labor_money(
        hourly_rate * monthly_hours * factor
    )


def _format_labor_total_input(widget_key: str) -> None:
    st.session_state[widget_key] = _labor_money(
        _metric_amount(st.session_state.get(widget_key))
    )


def _consume_labor_action_request(
    raw_request: str | None,
) -> tuple[str, str] | None:
    if not raw_request:
        return None
    try:
        request = json.loads(raw_request)
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(request, dict):
        return None
    nonce = _clean(request.get("nonce"))
    employee_id = _clean(request.get("employeeId"))
    action = _clean(request.get("action")) or "edit"
    if not nonce or not employee_id or action not in {"edit", "delete"}:
        return None
    if nonce == st.session_state.get("_labor_action_consumed_nonce"):
        return None
    st.session_state["_labor_action_consumed_nonce"] = nonce
    return action, employee_id


def _consume_labor_edit_request(raw_request: str | None) -> str | None:
    request = _consume_labor_action_request(raw_request)
    if request is None or request[0] != "edit":
        return None
    return request[1]


def _render_labor_costs(access: CompanyAccess, *, trace=None) -> None:
    if access.role != "owner":
        st.info("Labor cost details are available only to the company owner.")
        return

    _apply_labor_form_reset()
    if st.session_state.pop("_labor_employee_added", False):
        _profile_save_ack(access, "labor")
    if st.session_state.pop("_labor_employee_updated", False):
        _profile_save_ack(access, "labor")
    if st.session_state.pop("_labor_employee_archived", False):
        _profile_save_ack(access, "labor_remove")

    try:
        if trace is None:
            employees = load_company_employees(access)
        else:
            with trace.span("server.labor_employee_list_load"):
                employees = load_company_employees(access)
    except PermissionError:
        st.error("Only the company owner can view employee costs.")
        return
    except Exception:
        logger.exception("Company employee list load failed")
        st.error("Worker costs are unavailable right now. Try again in a moment.")
        return

    _render_employee_list(employees)
    employee_by_id = {
        str(employee.get("employee_id")): employee
        for employee in employees
        if employee.get("employee_id")
    }
    raw_edit_request = None
    with st.container(key="company_labor_bridge_host"):
        raw_edit_request = company_labor_bridge(key="company_labor_bridge")
    action_request = _consume_labor_action_request(raw_edit_request)
    if action_request is not None and action_request[1] in employee_by_id:
        action, requested_employee_id = action_request
        if action == "edit":
            st.session_state["_labor_delete_employee_id"] = ""
            st.session_state["_labor_edit_employee_id"] = requested_employee_id
            st.session_state["_labor_form_version"] = int(
                st.session_state.get("_labor_form_version", 0)
            ) + 1
        else:
            st.session_state["_labor_edit_employee_id"] = ""
            st.session_state["_labor_delete_employee_id"] = requested_employee_id

    delete_employee_id = _clean(st.session_state.get("_labor_delete_employee_id"))
    deleting = employee_by_id.get(delete_employee_id)
    if deleting:
        with st.container(key="company_labor_delete_confirmation", border=True):
            st.warning(
                f"Remove {_clean(deleting.get('worker_name'))} from active workers? "
                "The saved record will be retained."
            )
            confirm_column, cancel_column = st.columns([3, 1])
            with confirm_column:
                confirmed = st.button(
                    "Remove Worker",
                    key="company_labor_delete_confirm",
                    type="primary",
                    use_container_width=True,
                )
            with cancel_column:
                delete_cancelled = st.button(
                    "Cancel",
                    key="company_labor_delete_cancel",
                    use_container_width=True,
                )
        if delete_cancelled:
            st.session_state["_labor_delete_employee_id"] = ""
            _rerun_profile_fragment()
        if confirmed:
            try:
                action_started_at = time.perf_counter()
                if trace is None:
                    archive_company_employee(access, delete_employee_id)
                else:
                    with trace.span("server.labor_employee_archive"):
                        archive_company_employee(access, delete_employee_id)
                st.session_state["_runtime_completed_action"] = {
                    "action": "labor_employee_archive",
                    "status": "ok",
                    "duration_ms": (time.perf_counter() - action_started_at) * 1000,
                }
                st.session_state["_labor_delete_employee_id"] = ""
                st.session_state["_labor_employee_archived"] = True
                _rerun_profile_fragment()
            except (PermissionError, ValueError) as exc:
                st.error(str(exc))
            except Exception:
                logger.exception("Company employee archive failed")
                st.error("The worker was not removed. Try again in a moment.")
        return
    edit_employee_id = _clean(st.session_state.get("_labor_edit_employee_id"))
    editing = employee_by_id.get(str(edit_employee_id))
    version = int(st.session_state.get("_labor_form_version", 0))
    mode = str(edit_employee_id or "new")
    key_prefix = f"labor_form_{version}_{mode}"

    default_department = _clean(editing.get("department")) if editing else ""
    department_labels = tuple(LABOR_DEPARTMENTS.values())
    default_department_label = LABOR_DEPARTMENTS.get(default_department)
    department_index = (
        department_labels.index(default_department_label)
        if default_department_label in department_labels else None
    )
    default_pay_type = _clean(editing.get("pay_type")) if editing else ""
    pay_labels = tuple(LABOR_PAY_TYPES.values())
    default_pay_label = LABOR_PAY_TYPES.get(default_pay_type)
    pay_index = pay_labels.index(default_pay_label) if default_pay_label in pay_labels else None

    with st.container(key="company_labor_card", border=True):
        worker_column, department_column = st.columns([2, 1])
        with worker_column:
            worker_name = st.text_input(
                "Worker name",
                value=_clean(editing.get("worker_name")) if editing else "",
                key=f"{key_prefix}_worker_name",
                placeholder="Name, nickname, or identifier",
            )

        position_key = f"{key_prefix}_position"
        with department_column:
            department_label = st.selectbox(
                "Department",
                options=department_labels,
                index=department_index,
                placeholder="Select department",
                key=f"{key_prefix}_department",
                on_change=_clear_labor_position,
                args=(position_key,),
            )
        department = next(
            (code for code, label in LABOR_DEPARTMENTS.items() if label == department_label),
            None,
        )
        position_column, pay_type_column = st.columns(2)
        position_options = LABOR_POSITIONS.get(department, ())
        position_labels = tuple(label for _code, label in position_options)
        default_position_label = (
            _labor_position_label(editing.get("position_code"))
            if editing and department == default_department else None
        )
        position_index = (
            position_labels.index(default_position_label)
            if default_position_label in position_labels else None
        )
        with position_column:
            position_label = st.selectbox(
                "Position",
                options=position_labels,
                index=position_index,
                placeholder="Select position",
                disabled=department is None,
                key=position_key,
            )
        position_code = next(
            (code for code, label in position_options if label == position_label),
            None,
        )
        with pay_type_column:
            pay_label = st.selectbox(
                "Pay type",
                options=pay_labels,
                index=pay_index,
                placeholder="Select pay type",
                key=f"{key_prefix}_pay_type",
                on_change=_clear_labor_pay_values,
                args=(key_prefix,),
            )
        pay_type = next(
            (code for code, label in LABOR_PAY_TYPES.items() if label == pay_label),
            None,
        )
        gross_monthly_salary_raw = ""
        gross_hourly_rate_raw = ""
        monthly_hours_raw = ""
        total_hourly_cost_raw = ""
        total_monthly_cost_raw = ""
        employment_factor_raw = (
            f"{_labor_employment_factor(editing):.2f}"
            if editing else f"{LABOR_DEFAULT_EMPLOYMENT_FACTOR:.2f}"
        )
        if pay_type == "monthly_salary":
            salary_column, factor_column, total_column = st.columns(3)
            with salary_column:
                gross_monthly_salary_raw = st.text_input(
                    "Monthly Salary",
                    value=_labor_form_number(
                        editing.get("gross_monthly_salary"),
                        decimals=0,
                        grouped=True,
                    ) if editing else "",
                    key=f"{key_prefix}_gross_monthly_salary",
                    placeholder="0",
                    on_change=_sync_labor_totals,
                    args=(key_prefix, "monthly_salary"),
                )
            with factor_column:
                employment_factor_raw = st.text_input(
                    "Employment Factor",
                    value=employment_factor_raw,
                    key=f"{key_prefix}_employment_factor",
                    help=LABOR_EMPLOYMENT_FACTOR_HELP,
                    on_change=_sync_labor_totals,
                    args=(key_prefix, "monthly_salary"),
                )
            initial_monthly_cost = (
                _labor_monthly_cost(editing) if editing else 0
            )
            with total_column:
                total_monthly_cost_raw = st.text_input(
                    "Total Monthly Cost",
                    value=_labor_money(initial_monthly_cost),
                    key=f"{key_prefix}_total_monthly_cost",
                    on_change=_format_labor_total_input,
                    args=(f"{key_prefix}_total_monthly_cost",),
                )
        elif pay_type == "hourly_rate":
            rate_column, hours_column = st.columns(2)
            with rate_column:
                gross_hourly_rate_raw = st.text_input(
                    "Hourly Rate",
                    value=_labor_form_number(
                        editing.get("gross_hourly_rate"),
                        decimals=0,
                        grouped=True,
                    ) if editing else "",
                    key=f"{key_prefix}_gross_hourly_rate",
                    placeholder="0",
                    on_change=_sync_labor_totals,
                    args=(key_prefix, "hourly_rate"),
                )
            with hours_column:
                monthly_hours_raw = st.text_input(
                    "Average Hours per Month",
                    value=_labor_form_number(
                        editing.get("monthly_hours"),
                        decimals=1,
                        grouped=True,
                    ) if editing else "",
                    key=f"{key_prefix}_monthly_hours",
                    placeholder="0",
                    on_change=_sync_labor_totals,
                    args=(key_prefix, "hourly_rate"),
                )
            factor_column, hourly_total_column, monthly_total_column = st.columns(3)
            with factor_column:
                employment_factor_raw = st.text_input(
                    "Employment Factor",
                    value=employment_factor_raw,
                    key=f"{key_prefix}_employment_factor",
                    help=LABOR_EMPLOYMENT_FACTOR_HELP,
                    on_change=_sync_labor_totals,
                    args=(key_prefix, "hourly_rate"),
                )
            initial_hourly_cost = _labor_hourly_cost(editing) if editing else 0
            initial_monthly_cost = _labor_monthly_cost(editing) if editing else 0
            with hourly_total_column:
                total_hourly_cost_raw = st.text_input(
                    "Total Hourly Cost",
                    value=_labor_money(initial_hourly_cost),
                    key=f"{key_prefix}_total_hourly_cost",
                    on_change=_format_labor_total_input,
                    args=(f"{key_prefix}_total_hourly_cost",),
                )
            with monthly_total_column:
                total_monthly_cost_raw = st.text_input(
                    "Total Monthly Cost",
                    value=_labor_money(initial_monthly_cost),
                    key=f"{key_prefix}_total_monthly_cost",
                    on_change=_format_labor_total_input,
                    args=(f"{key_prefix}_total_monthly_cost",),
                )

        if editing:
            save_column, cancel_column = st.columns([3, 1])
            with save_column:
                submitted = st.button(
                    "Save Worker",
                    key=f"{key_prefix}_save",
                    type="primary",
                    use_container_width=True,
                )
            with cancel_column:
                cancelled = st.button(
                    "Cancel Edit",
                    key=f"{key_prefix}_cancel",
                    use_container_width=True,
                )
        else:
            submitted = st.button(
                "Add Worker",
                key=f"{key_prefix}_add",
                type="primary",
                use_container_width=True,
            )
            cancelled = False
    if cancelled:
        st.session_state["_labor_form_reset_pending"] = True
        _rerun_profile_fragment()
    if submitted:
        try:
            gross_monthly_salary = 0.0
            gross_hourly_rate = 0.0
            monthly_hours = 0.0
            total_hourly_cost = 0.0
            total_monthly_cost = 0.0
            employment_factor = _labor_input_number(
                employment_factor_raw,
                label="Employment factor",
                decimals=2,
            )
            if pay_type == "monthly_salary":
                gross_monthly_salary = _labor_input_number(
                    gross_monthly_salary_raw,
                    label="Monthly salary",
                    decimals=0,
                    whole=True,
                )
                total_monthly_cost = _labor_input_number(
                    total_monthly_cost_raw,
                    label="Total monthly cost",
                    decimals=0,
                    whole=True,
                )
            elif pay_type == "hourly_rate":
                gross_hourly_rate = _labor_input_number(
                    gross_hourly_rate_raw,
                    label="Hourly rate",
                    decimals=0,
                    whole=True,
                )
                total_hourly_cost = _labor_input_number(
                    total_hourly_cost_raw,
                    label="Total hourly cost",
                    decimals=0,
                    whole=True,
                )
                total_monthly_cost = _labor_input_number(
                    total_monthly_cost_raw,
                    label="Total monthly cost",
                    decimals=0,
                    whole=True,
                )
                monthly_hours = _labor_input_number(
                    monthly_hours_raw,
                    label="Average hours per month",
                    decimals=1,
                )
            values = {
                "worker_name": worker_name,
                "department": department or "",
                "position_code": position_code or "",
                "pay_type": pay_type or "",
                "gross_monthly_salary": gross_monthly_salary,
                "gross_hourly_rate": gross_hourly_rate,
                "monthly_hours": monthly_hours,
                "employment_factor": employment_factor,
                "total_hourly_cost": total_hourly_cost,
                "total_monthly_cost": total_monthly_cost,
            }
            action_started_at = time.perf_counter()
            if editing and trace is None:
                update_company_employee(access, str(edit_employee_id), **values)
            elif editing:
                with trace.span("server.labor_employee_update"):
                    update_company_employee(access, str(edit_employee_id), **values)
            elif trace is None:
                add_company_employee(access, **values)
            else:
                with trace.span("server.labor_employee_insert"):
                    add_company_employee(access, **values)
            st.session_state["_runtime_completed_action"] = {
                "action": (
                    "labor_employee_update" if editing else "labor_employee_insert"
                ),
                "status": "ok",
                "duration_ms": (time.perf_counter() - action_started_at) * 1000,
            }
            st.session_state["_labor_form_reset_pending"] = True
            st.session_state[
                "_labor_employee_updated" if editing else "_labor_employee_added"
            ] = True
            _rerun_profile_fragment()
        except ValueError as exc:
            _profile_save_ack(access, "labor", ok=False)
            st.error(str(exc))
        except PermissionError:
            _profile_save_ack(access, "labor", ok=False)
            st.error("Only the company owner can change worker costs.")
        except Exception:
            _profile_save_ack(access, "labor", ok=False)
            logger.exception("Company employee write failed")
            action = "updated" if editing else "added"
            st.error(f"The worker was not {action}. Try again in a moment.")


def _open_upload_screen() -> None:
    """Set navigation state before Streamlit starts the next script render."""
    from state.session import set_screen

    set_screen("upload")


def _open_platform_admin_screen() -> None:
    """Set navigation before Streamlit renders the Admin dashboard."""
    from state.session import set_screen

    set_screen("admin")


def _rerun_profile_fragment() -> None:
    context = get_script_run_ctx(suppress_warning=True)
    scope = "fragment" if context and context.fragment_ids_this_run else "app"
    st.rerun(scope=scope)


def render_company_profile(
    access: CompanyAccess,
    *,
    platform_access=None,
    trace=None,
    render_header_controls: Callable[[], None] | None = None,
    render_ready: Callable | None = None,
) -> None:
    phase_started_at = time.perf_counter()

    def finish_phase(name: str, summary_key: str) -> None:
        nonlocal phase_started_at
        finished_at = time.perf_counter()
        if trace is not None:
            duration_ms = (finished_at - phase_started_at) * 1000
            trace.event(
                name,
                duration_ms=duration_ms,
            )
            trace.annotate(**{summary_key: round(duration_ms, 3)})
        phase_started_at = finished_at

    apply_company_profile_css()
    apply_object_detail_css()
    st.markdown(
        '<div class="company-profile-active" style="display:none"></div>',
        unsafe_allow_html=True,
    )
    finish_phase("server.company_profile_styles", "p_styles_ms")

    def render_profile_title() -> None:
        st.markdown(
            f'<div class="company-profile-heading"><div class="company-profile-mark">{_brand_mark()}</div>'
            '<h1>Company Profile</h1></div>',
            unsafe_allow_html=True,
        )

    from ui.layout import render_screen_header

    render_screen_header(render_profile_title, render_header_controls)
    if access.email.endswith(f"@{SCOPED_AUTH_DOMAIN}"):
        st.caption(f"Company code for sign in · {access.company_id}")
    finish_phase("server.company_profile_header", "p_header_ms")

    with st.container(key="company_profile_feedback_bridge"):
        install_company_profile_save_feedback(str(access.company_id), numeric_field_suffixes=sorted({
            field.key for spec in PROFILE_MACHINE_SPECS for field in spec.fields if field.kind == "number"
        } | {"operator_rate", "gross_monthly_salary", "gross_hourly_rate", "total_monthly_cost",
             "total_hourly_cost", "monthly_hours", "employment_factor"}))
    _render_profile_tabs(access, trace=trace, render_ready=render_ready)


@st.fragment
def _render_profile_tabs(
    access: CompanyAccess, *, trace=None, render_ready: Callable | None = None,
) -> None:
    context = get_script_run_ctx(suppress_warning=True)
    fragment_rerun = bool(context and context.fragment_ids_this_run)
    if fragment_rerun and render_ready is not None:
        trace = new_runtime_trace(
            session_state=st.session_state,
            requested_trace_id=None,
            screen="account",
            started_at=time.perf_counter(),
            build_version=LABOR_BUILD_VERSION,
        )
        try:
            access = _current_access(access)
        except PermissionError:
            st.rerun(scope="app")

    phase_started_at = time.perf_counter()

    def finish_phase(name: str, summary_key: str) -> None:
        nonlocal phase_started_at
        finished_at = time.perf_counter()
        if trace is not None:
            duration_ms = (finished_at - phase_started_at) * 1000
            trace.event(name, duration_ms=duration_ms)
            trace.annotate(**{summary_key: round(duration_ms, 3)})
        phase_started_at = finished_at

    st.markdown('<span data-costerly-profile-fragment="true"></span>', unsafe_allow_html=True)
    expenses_tab, labor_tab, pricing_tab, machinery_tab, prices_tab, contacts_tab, company_tab, users_tab = st.tabs(
        [
            "Overhead Expenses",
            "Labor Costs",
            "Pricing Cost",
            "Machinery",
            "Price Lists",
            "Contacts",
            "Bank Details",
            "Users",
        ],
        key="company_profile_tab",
        on_change="rerun",
    )
    finish_phase("server.company_profile_tabs", "p_tabs_ms")
    if trace is not None:
        trace.annotate(
            profile_tab=str(st.session_state.get("company_profile_tab") or "Overhead Expenses"),
            profile_fragment=fragment_rerun,
        )

    if expenses_tab.open:
        with expenses_tab:
            if trace is None:
                _render_metrics(access)
            else:
                with trace.span("server.expenses_render"):
                    _render_metrics(access)
        _start_post_overhead_warmup(access, trace=trace)
    elif labor_tab.open:
        with labor_tab:
            if trace is None:
                _render_labor_costs(access)
            else:
                with trace.span("server.labor_costs_render"):
                    _render_labor_costs(access, trace=trace)
    elif pricing_tab.open:
        with pricing_tab:
            _render_pricing(access)
    elif machinery_tab.open:
        with machinery_tab:
            if trace is None:
                _render_machinery(access)
            else:
                with trace.span("server.machinery_render"):
                    _render_machinery(access)
    elif contacts_tab.open or company_tab.open:
        try:
            if trace is None:
                profile = load_company_profile(access)
            else:
                with trace.span("server.company_settings_load"):
                    profile = load_company_profile(access)
        except Exception:
            st.error("Company profile is unavailable right now. Try again in a moment.")
            finish_phase("server.company_profile_content", "p_body_ms")
            if render_ready is not None:
                render_ready(trace)
            return

        if contacts_tab.open:
            with contacts_tab:
                if access.role == "owner":
                    _render_owner_contacts(access, profile, trace=trace)
                else:
                    _render_member_contacts(access, profile, trace=trace)
        else:
            with company_tab:
                if access.role == "owner":
                    _render_owner_bank_details(access, profile)
                else:
                    _render_member_bank_details(profile)
    elif users_tab.open:
        with users_tab:
            if trace is None:
                _render_users(access)
            else:
                with trace.span("server.users_render"):
                    _render_users(access)
    elif prices_tab.open:
        with prices_tab:
            if trace is None:
                _render_price_lists(access)
            else:
                with trace.span("server.price_sources_render"):
                    _render_price_lists(access, trace=trace)

    finish_phase("server.company_profile_content", "p_body_ms")
    if render_ready is not None:
        render_ready(trace)
