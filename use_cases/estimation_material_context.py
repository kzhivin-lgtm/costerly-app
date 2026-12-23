"""Read-only catalog context consumed by Estimation V3 Material Engine."""

from __future__ import annotations

from hashlib import sha256
import json
import logging
from typing import Any, Mapping

import streamlit as st

from db.repositories import fetch_estimation_resolver_material_families
from use_cases.catalog_aliases import build_estimation_alias_context
from use_cases.israel_reference_catalog import load_active_israel_reference_positions, position_label
from use_cases.labor14 import VERSION


def _rows(client: Any, table: str, *, filters: Mapping[str, Any]) -> list[dict[str, Any]]:
    page_size, start, result = 1_000, 0, []
    while True:
        query = client.table(table).select("*")
        for key, value in filters.items():
            query = query.eq(key, value)
        page = query.range(start, start + page_size - 1).execute().data or []
        result.extend(dict(row) for row in page)
        if len(page) < page_size:
            return result
        start += page_size


def _optional_rows(client: Any, table: str, *, filters: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Read a newly introduced catalog extension without breaking a staged deploy."""
    try:
        return _rows(client, table, filters=filters)
    except Exception as exc:
        # PostgREST can expose either PostgreSQL 42P01 or PGRST205 while the
        # application deploy arrives before its additive migration. Do not
        # conceal any other catalog read failure.
        message = str(exc)
        if table in message and ("42P01" in message or "PGRST205" in message or "does not exist" in message):
            return []
        raise


# Bump when the reader or the projected fields change independently of the data.
CATALOG_QUERY = "IL-materials-v1"


@st.cache_data(ttl=300, max_entries=4, show_spinner=False)
def _reference(_client, database, company_id, query, stamp):
    """One refresh per key. The editor also gets the new snapshot on a miss."""
    from use_cases.sheet_editor_catalog import load_sheet_editor_catalog
    snapshot = load_sheet_editor_catalog(_client, company_id, fresh=True)
    data = snapshot["catalogs"]
    if not snapshot.get("revision") or not data["reference_positions"]:
        raise ValueError("Missing reference snapshot")
    active = {p["family_id"] for p in data["material_pricing_policies"]}
    families = {r["family_code"] for r in data["material_families"] if r["family_id"] in active}
    aliases = _rows(_client, "reference_material_family_aliases", filters={"active": True})
    positions = [
        dict(r, display_label=position_label(r["canonical_name"], r["family_code"],
                                           r["specifications"], r["prices"], r["supply_formats"]))
        for r in data["reference_positions"]
    ]
    return dict(revision=snapshot["revision"], families=families, aliases=aliases,
                catalogs=dict(reference_positions=positions, material_families=data["material_families"],
                              material_pricing_policies=data["material_pricing_policies"],
                              material_default_variants=data["material_default_variants"]))


def _versioned_reference(client, company_id):
    database = str(getattr(client, "supabase_url", "") or "")
    if not database or not callable(getattr(client, "rpc", None)):
        return None
    try:
        result = (client.table("market_material_model_prices")
                  .select("catalog_version,updated_at", count="exact").eq("market_code", "IL")
                  .eq("status", "active").order("updated_at", desc=True).limit(1).execute())
        if result.count and result.data and result.data[0].get("updated_at"):
            row = result.data[0]
            stamp = (result.count, row["catalog_version"], row["updated_at"])
            return _reference(client, database, str(company_id), CATALOG_QUERY, stamp)
    except Exception as exc:
        # Stay on the existing company-filtered reader, never reuse an unverified cache entry.
        logging.getLogger(__name__).warning("Reference snapshot unavailable (%s)", type(exc).__name__)
    return None


def build_estimation_material_context(
    client: Any, company_id: str, *, parts_report: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Load only catalog data needed for deterministic material purchasing."""
    from use_cases.sheet_editor_catalog import warm_sheet_editor_catalog
    ref = _versioned_reference(client, company_id) if (parts_report or {}).get("estimation_version") == VERSION else None
    if ref:
        families = ref["families"]
        family_rows = ref["catalogs"]["material_families"]
        aliases = ref["aliases"]
    else:
        warm_sheet_editor_catalog(client, company_id)
        families = fetch_estimation_resolver_material_families(client)
        family_rows = _rows(client, "reference_material_families", filters={"active": True})
        aliases = _rows(client, "reference_material_family_aliases", filters={"active": True})
    family_alias_context = build_estimation_alias_context(
        family_codes=families, pricing_key_fields_by_family={}, family_rows=family_rows,
        family_alias_rows=aliases,
        pricing_key_alias_rows=(),
    )
    mirror_offers = ()
    if parts_report and any(
        part.get("role") == "mirror_glass"
        for item in parts_report["objects"].values()
        for scope in (item, *item.get("blocks", ()), *item.get("shared_parts", ()))
        for part in scope.get("parts", ())
    ):
        mirror_offers = _rows(client, "market_material_offers", filters={
            "market_code": "IL", "price_scope": "fabricated_component",
            "conversion_basis->>pricing_basis": "per_finished_piece_using_its_area",
            "conversion_basis->>grade": "silver",
        })
    # The editor filters its company items. Always use all current terms and
    # operation prices for purchasing, and keep estimate overrides outside the cache.
    live = {
        "items": _rows(client, "company_material_items", filters={"company_id": company_id}),
        "offers": _rows(client, "company_material_offers", filters={"company_id": company_id}),
        "supplier_operation_offers": _optional_rows(
            client, "company_supplier_operation_offers", filters={"company_id": company_id, "status": "active"},
        ),
        "operations": _optional_rows(client, "reference_operations", filters={"active": True}),
        "israel_operation_prices": _optional_rows(
            client, "market_operation_service_prices", filters={"market_code": "IL", "status": "active"},
        ),
        "finished_mirror_offers": mirror_offers,
    }
    reference = ref["catalogs"] if ref else {
        "reference_positions": load_active_israel_reference_positions(client),
        "material_families": family_rows,
        "material_pricing_policies": _rows(client, "reference_material_family_pricing_policies", filters={"active": True}),
        "material_default_variants": _optional_rows(
            client,
            "reference_material_family_default_variants",
            filters={"active": True},
        ),
    }
    context = dict(company_id=company_id, families=families, family_alias_context=family_alias_context,
                   catalogs={**live, **reference})
    if ref:
        # Row order is immaterial to the identity of a set of offers.
        terms = {key: sorted(json.dumps(row, sort_keys=True) for row in rows)
                 for key, rows in {**live, "aliases": aliases}.items()}
        context["catalog_revision"] = dict(query=CATALOG_QUERY, reference=ref["revision"],
                                           terms=sha256(json.dumps(terms, sort_keys=True).encode()).hexdigest())
    return context


def build_front_material_context(client: Any, company_id: str, family: str, *, defaults_only=False) -> dict[str, Any]:
    """Read only the selected front stock family and its active offers/defaults."""
    from use_cases.israel_reference_catalog import _rows as selected_rows

    families = selected_rows(client, "reference_material_families", filters={"active": True, "family_code": family})
    ids = [row["family_id"] for row in families]
    defaults = selected_rows(client, "reference_material_family_default_variants",
                             filters={"active": True}, in_filter=("family_id", ids))
    items = selected_rows(client, "company_material_items", filters={
        "company_id": company_id, "specifications->>material_family": family,
    })
    return {"company_id": company_id, "families": {family}, "front_defaults_only": defaults_only, "catalogs": {
        "material_families": families, "items": items,
        "offers": selected_rows(client, "company_material_offers", filters={"company_id": company_id},
                                 in_filter=("company_material_id", [row["company_material_id"] for row in items])),
        "reference_positions": load_active_israel_reference_positions(client, family_codes=[family],
            **({"model_ids": [row["reference_position_id"] for row in defaults]} if defaults_only else {})),
        "material_pricing_policies": selected_rows(client, "reference_material_family_pricing_policies",
                                                    filters={"active": True}, in_filter=("family_id", ids)),
        "material_default_variants": defaults,
    }}
