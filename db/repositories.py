from __future__ import annotations

from datetime import UTC, datetime
import json

import pandas as pd
from postgrest.types import ReturnMethod
from supabase import Client

from db.detection_audit import persist_usage_event, usage_row


def fetch_table(
    client: Client,
    table_name: str,
    order_by: str | None = None,
    filters: dict | None = None,
) -> pd.DataFrame:
    query = client.table(table_name).select("*")

    if filters:
        for key, value in filters.items():
            query = query.eq(key, value)

    if order_by:
        query = query.order(order_by)

    response = query.execute()
    return pd.DataFrame(response.data or [])


def fetch_company_overhead_settings(client: Client, company_id: str) -> pd.DataFrame:
    return fetch_table(client, "overhead_settings", filters={"company_id": company_id})


def fetch_company_production_capacity(client: Client, company_id: str) -> dict:
    """Aggregate reported Production hours, without reading private pay/name fields."""
    response = (client.table("company_employees").select("monthly_hours", count="exact")
                .eq("company_id", company_id).eq("department", "production")
                .is_("deleted_at", "null").execute())
    rows = response.data or []
    if getattr(response, "count", None) is not None and response.count > len(rows):
        raise ValueError("Production hours response was truncated.")
    from math import isfinite
    hours = 0.0
    unreported = 0
    for row in rows:
        try:
            value = float(row.get("monthly_hours") or 0)
        except (TypeError, ValueError):
            value = 0.0
        if isfinite(value) and value > 0:
            hours += value
        else:
            unreported += 1
    return {"reported_hours": hours, "employee_count": len(rows),
            "unreported_hours_count": unreported}


def fetch_company_production_labor_rate(client: Client, company_id: str) -> float | None:
    """Return the hours-weighted base wage, without exposing employee records."""
    from decimal import Decimal
    response = (client.table('company_employees')
                .select('pay_type,gross_hourly_rate,gross_monthly_salary,monthly_hours', count='exact')
                .eq('company_id', company_id).eq('department', 'production')
                .is_('deleted_at', 'null').execute())
    rows = response.data or []
    if getattr(response, 'count', None) is not None and response.count > len(rows):
        raise ValueError('Production wage response was truncated')
    if not rows:
        return None
    hours, wages = Decimal(0), Decimal(0)
    for row in rows:
        amount = Decimal(200) if row.get('pay_type') == 'monthly_salary' else Decimal(str(row.get('monthly_hours') or 0))
        if not amount.is_finite() or amount <= 0:
            raise ValueError('Production monthly hours are required to calculate the hourly wage')
        monthly = (Decimal(str(row.get('gross_monthly_salary') or 0))
                   if row.get('pay_type') == 'monthly_salary' else
                   Decimal(str(row.get('gross_hourly_rate') or 0)) * amount)
        if not monthly.is_finite() or monthly <= 0:
            raise ValueError('Production base wage is unavailable')
        hours += amount
        wages += monthly
    return float(wages / hours)


def fetch_company_overhead_monthly(client: Client, company_id: str) -> pd.DataFrame:
    monthly = fetch_table(client, "overhead_monthly", filters={"company_id": company_id})
    payroll = fetch_company_management_payroll(client, company_id)
    if monthly.empty:
        monthly = pd.DataFrame([{"company_id": company_id}])
    monthly['management_administration_cost'] = payroll
    return monthly


def fetch_company_management_payroll(client: Client, company_id: str) -> float:
    """Read only active nonproduction monthly employer totals, scoped to company."""
    from decimal import Decimal
    response = (client.table('company_employees').select('total_monthly_cost', count='exact')
                .eq('company_id', company_id).in_('department', ['management', 'office'])
                .is_('deleted_at', 'null').execute())
    rows = response.data or []
    if getattr(response, 'count', None) is not None and response.count > len(rows):
        raise ValueError('Management payroll response was truncated')
    total = Decimal(0)
    for row in rows:
        value = Decimal(str(row.get('total_monthly_cost')))
        if not value.is_finite() or value < 0:
            raise ValueError('Management payroll total is unavailable')
        total += value
    return float(total)


def fetch_estimate_driver_quantities(
    client: Client,
    company_id: str,
    estimate_id: str,
    object_id: str | None = None,
) -> pd.DataFrame:
    filters = {"company_id": company_id, "estimate_id": estimate_id}
    if object_id:
        filters["object_id"] = object_id

    return fetch_table(
        client,
        "estimate_driver_quantities",
        order_by="driver_code",
        filters=filters,
    )


def upsert_rfq_detection_result(client: Client, detection_result: dict) -> None:
    rfq_run = detection_result["rfq_run"]
    detected_objects = detection_result["detected_objects"]

    run_id = rfq_run["run_id"]
    run_row = dict(rfq_run)
    design_partner = str(run_row.get("design_partner") or "unknown").strip()
    end_client = str(run_row.get("client") or "unknown").strip()
    run_row["client_or_design_partner"] = (
        design_partner if design_partner and design_partner != "unknown" else end_client
    )

    client.table("rfq_runs").upsert(
        run_row, on_conflict="run_id", returning=ReturnMethod.minimal,
    ).execute()

    # Preserve the previous cards if the replacement write fails. Only prune
    # rows observed for this run, with bounded requests for large documents.
    cards = client.table("rfq_detected_objects")
    retained = {row["object_id"] for row in detected_objects}
    if detected_objects:
        cards.upsert(detected_objects, on_conflict="run_id,object_id",
                     returning=ReturnMethod.minimal).execute()
    offset = 0
    obsolete = []
    while True:
        saved = (cards.select("object_id").eq("run_id", run_id).order("object_id")
                 .range(offset, offset + 199).execute().data or [])
        obsolete.extend(row["object_id"] for row in saved if row["object_id"] not in retained)
        if len(saved) < 200:
            break
        offset += len(saved)
    for start in range(0, len(obsolete), 100):
        (cards.delete(returning=ReturnMethod.minimal).eq("run_id", run_id)
         .in_("object_id", obsolete[start:start + 100]).execute())


def insert_agent_usage_event(client: Client, usage_event: dict) -> None:
    """Persist one usage event without requesting the stored evidence back."""
    persist_usage_event(client, usage_event)


def insert_agent_usage_event_returning_id(client: Client, usage_event: dict) -> str:
    """Return the identity of the acknowledged immutable handoff event."""
    return persist_usage_event(client, usage_event)


def insert_estimation_object_input(
    client: Client,
    *,
    run_id: str,
    company_id: str,
    object_id: str,
    original_file_ref: str,
    original_content_sha256: str,
    original_mime_type: str,
    original_size_bytes: int,
    ocr_event_id: str,
    input_payload: dict,
    artifacts: list[dict],
    object_input_revision: int = 1,
) -> str:
    """Insert one immutable object revision and its evidence refs."""
    response = client.table("rfq_estimation_object_inputs").insert({
        "run_id": run_id, "company_id": company_id, "object_id": object_id,
        "object_input_revision": object_input_revision, "original_file_ref": original_file_ref,
        "original_content_sha256": original_content_sha256,
        "original_mime_type": original_mime_type,
        "original_size_bytes": original_size_bytes, "ocr_event_id": ocr_event_id,
        "contract_version": input_payload["contract_version"], "input_payload": input_payload,
    }).select("input_id").execute()
    rows = response.data or []
    if len(rows) != 1 or not rows[0].get("input_id"):
        raise RuntimeError("Estimation input insert did not return input_id.")
    input_id = str(rows[0]["input_id"])
    client.table("rfq_estimation_evidence_artifacts").insert([
        {"input_id": input_id, "page_number": row["page_number"],
         "source_label": str(row.get("source_label") or row["page_number"]),
         "artifact_kind": row["artifact_kind"], "storage_ref": row["storage_ref"]}
        for row in artifacts
    ], returning=ReturnMethod.minimal).execute()
    return input_id


def next_estimation_object_input_revision(
    client: Client,
    *,
    run_id: str,
    object_id: str,
) -> int:
    response = (
        client.table("rfq_estimation_object_inputs")
        .select("object_input_revision")
        .eq("run_id", run_id)
        .eq("object_id", object_id)
        .order("object_input_revision", desc=True)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return int(rows[0].get("object_input_revision") or 0) + 1 if rows else 1


def fetch_estimation_fact_result(
    client: Client,
    *,
    input_id: str,
    agent_version: str,
) -> dict | None:
    """Return the immutable result for this exact input and extractor version."""
    response = (
        client.table("rfq_estimation_object_fact_results")
        .select("*")
        .eq("input_id", input_id)
        .eq("agent_version", agent_version)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return dict(rows[0]) if rows else None


def fetch_estimation_object_input(client: Client, *, input_id: str) -> dict | None:
    """Read one immutable evidence package for a controlled extractor replay."""
    response = (
        client.table("rfq_estimation_object_inputs")
        .select("*")
        .eq("input_id", input_id)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return dict(rows[0]) if rows else None


def fetch_latest_estimation_facts_by_object(
    client: Client,
    *,
    run_id: str,
    agent_version: str | None = None,
) -> dict[str, dict]:
    """Return the latest persisted Object Facts result for each object in a run."""
    input_rows = (
        client.table("rfq_estimation_object_inputs")
        .select("input_id,object_id,object_input_revision,created_at")
        .eq("run_id", run_id)
        .order("object_input_revision", desc=True)
        .execute()
        .data
        or []
    )
    input_ids = [str(row.get("input_id")) for row in input_rows if row.get("input_id")]
    if not input_ids:
        return {}
    result_rows_query = (
        client.table("rfq_estimation_object_fact_results")
        .select("fact_result_id,input_id,agent_version,status,facts_payload,created_at")
        .in_("input_id", input_ids)
        .order("created_at", desc=True)
    )
    if agent_version:
        result_rows_query = result_rows_query.eq("agent_version", agent_version)
    result_rows = (
        result_rows_query.execute()
        .data
        or []
    )
    result_by_input: dict[str, dict] = {}
    for row in result_rows:
        result_by_input.setdefault(str(row.get("input_id") or ""), dict(row))

    by_object: dict[str, dict] = {}
    for input_row in input_rows:
        object_id = str(input_row.get("object_id") or "")
        result = result_by_input.get(str(input_row.get("input_id") or ""))
        if object_id and result and object_id not in by_object:
            by_object[object_id] = {**dict(input_row), **result}
    return by_object


def fetch_active_israel_material_families(client: Client) -> set[str]:
    """Load the bounded material-family vocabulary from active Israel price classes."""
    page_size = 1000
    start = 0
    families: set[str] = set()
    while True:
        response = (
            client.table("reference_material_pricing_identities")
            .select("price_attributes")
            .eq("market_code", "IL")
            .eq("status", "active")
            .range(start, start + page_size - 1)
            .execute()
        )
        rows = response.data or []
        families.update(
            str((row.get("price_attributes") or {}).get("material_family") or "").strip()
            for row in rows
            if isinstance(row, dict)
        )
        if len(rows) < page_size:
            break
        start += page_size
    return {family for family in families if family}


def fetch_estimation_resolver_material_families(client: Client) -> set[str]:
    """Load only purchasable material families supported by active policies.

    ``reference_material_pricing_identities`` contains historical pricing
    classes such as ``stainless_steel``.  They are valid evidence categories,
    but not necessarily Resolver families.  Giving those to the extraction
    agent lets it confuse a material grade with a purchasable form, for example
    emitting ``stainless_steel`` instead of ``metal tube``.
    """
    family_rows = (
        client.table("reference_material_families")
        .select("family_id,family_code")
        .eq("active", True)
        .execute()
        .data
        or []
    )
    family_by_id = {
        str(row.get("family_id") or ""): str(row.get("family_code") or "").strip()
        for row in family_rows
        if row.get("family_id") and str(row.get("family_code") or "").strip()
    }
    policy_rows = (
        client.table("reference_material_family_pricing_policies")
        .select("family_id")
        .eq("active", True)
        .execute()
        .data
        or []
    )
    return {
        family_by_id[str(row.get("family_id") or "")]
        for row in policy_rows
        if family_by_id.get(str(row.get("family_id") or ""))
    }


def insert_estimation_fact_result(
    client: Client,
    *,
    input_id: str,
    agent_version: str,
    facts_payload: dict,
    agent_usage_event_id: str,
) -> str:
    """Persist one already-validated immutable Object Facts result."""
    response = client.table("rfq_estimation_object_fact_results").insert({
        "input_id": input_id,
        "agent_usage_event_id": agent_usage_event_id,
        "agent_version": agent_version,
        "contract_version": facts_payload["contract_version"],
        "status": facts_payload["status"],
        "facts_payload": facts_payload,
    }).select("fact_result_id").execute()
    rows = response.data or []
    if len(rows) != 1 or not rows[0].get("fact_result_id"):
        raise RuntimeError("Estimation Object Facts insert did not return fact_result_id.")
    return str(rows[0]["fact_result_id"])


def insert_estimation_failure_trace(
    client: Client,
    *,
    input_id: str,
    agent_version: str,
    stage: str,
    error_type: str,
    error_message: str,
) -> str:
    """Persist a bounded technical trace, never a model response or CoT."""
    response = client.table("rfq_estimation_failure_traces").insert({
        "input_id": input_id,
        "agent_version": agent_version,
        "stage": stage,
        "error_type": error_type[:120],
        "error_message": error_message[:400],
    }).select("failure_trace_id").execute()
    rows = response.data or []
    if len(rows) != 1 or not rows[0].get("failure_trace_id"):
        raise RuntimeError("Estimation failure trace insert did not return failure_trace_id.")
    return str(rows[0]["failure_trace_id"])


def insert_agent_usage_events(client: Client, usage_events: list[dict]) -> None:
    """Insert runtime diagnostics in one request using the current DB schema."""
    if usage_events:
        rows = [usage_row(event) for event in usage_events]
        client.table("agent_usage_events").insert(rows, returning=ReturnMethod.minimal).execute()


def fetch_rfq_run(client: Client, run_id: str) -> pd.DataFrame:
    return fetch_table(
        client,
        "rfq_runs",
        filters={"run_id": run_id},
    )


def fetch_rfq_detected_objects(client: Client, run_id: str) -> pd.DataFrame:
    return fetch_table(
        client,
        "rfq_detected_objects",
        order_by="object_id",
        filters={"run_id": run_id},
    )


def fetch_rfq_detected_object_names(client: Client, run_id: str) -> list[dict]:
    """Load only the object names needed by deferred File Review Naming."""
    response = (
        client.table("rfq_detected_objects")
        .select("object_id,object_name")
        .eq("run_id", run_id)
        .order("object_id")
        .execute()
    )
    return list(response.data or [])


def fetch_rfq_detected_object_presentation(
    client: Client, *, company_id: str, run_id: str, object_id: str,
) -> dict:
    """Read one saved UI crop without loading other objects or source pages."""
    response = (
        client.table("rfq_detected_objects")
        .select("evidence_page_refs")
        .eq("company_id", company_id)
        .eq("run_id", run_id)
        .eq("object_id", object_id)
        .limit(1)
        .execute()
    )
    return next(iter(response.data or []), {})


def update_rfq_run(
    client: Client,
    *,
    run_id: str,
    values: dict,
) -> None:
    """Persist an allowlisted RFQ-run edit after ownership validation upstream."""
    client.table("rfq_runs").update(values).eq("run_id", run_id).execute()


def fetch_agent_usage_events(client: Client, run_id: str) -> pd.DataFrame:
    """Load every cost row, plus only the JSON fields consumed by File Review."""
    table = client.table("agent_usage_events")
    timing_fields = ("duration_seconds", "ocr_seconds", "detection_seconds", "naming_seconds",
                     "naming_deferred", "estimation_original")
    projection = ",".join([
        "id", "operation", "agent_name", "status", "total_cost_usd", "created_at",
        *(f"{key}:raw_usage->{key}" for key in timing_fields),
        "review_pages:raw_usage->discovery_coverage_gaps->review_pages",
        "has_views:raw_usage->file_review_has_views",
    ])
    events = []
    historical = []
    while True:
        offset = len(events)
        rows = (table.select(projection).eq("run_id", run_id).order("created_at").order("id")
                .range(offset, offset + 199).execute().data or [])
        for row in rows:
            raw = {key: row.pop(key) for key in timing_fields if row.get(key) is not None}
            has_views = row.pop("has_views", None)
            pages = row.pop("review_pages", None)
            if row["operation"] == "rfq_detection_visual_registry":
                if isinstance(has_views, bool):
                    raw["file_review_has_views"] = has_views
                    raw["discovery_coverage_gaps"] = {"review_pages": pages or []}
                else:
                    historical.append(row)
            elif not raw and row["operation"] in {
                "rfq_processing_cycle", "rfq_source_original", "locked_object_naming_deferred",
            }:
                # Older rows may contain a serialized JSON string.
                historical.append(row)
            row["raw_usage"] = raw
            events.append(row)
        if len(rows) < 200:
            break
    for start in range(0, len(historical), 50):
        group = {row["id"]: row for row in historical[start:start + 50]}
        for old in (table.select("id,raw_usage").eq("run_id", run_id)
                    .in_("id", list(group)).execute().data or []):
            group[old["id"]]["raw_usage"] = old["raw_usage"]
    return pd.DataFrame(events)


def fetch_recent_rfq_processing_cycles(
    client: Client, *, company_id: str, limit: int = 80,
) -> list[dict]:
    """Return only this company's completed File Review timing history."""
    response = (
        client.table("agent_usage_events")
        # `duration_seconds` is not a production column.  Runtime events
        # intentionally carry it inside `raw_usage` for schema compatibility.
        .select("raw_usage,status,created_at")
        .eq("company_id", company_id)
        .eq("agent_name", "orchestration")
        .eq("operation", "rfq_processing_cycle")
        .eq("status", "succeeded")
        .order("created_at", desc=True)
        .limit(max(1, min(int(limit), 200)))
        .execute()
    )
    return [dict(row) for row in response.data or []]


def fetch_deferred_naming_status(client: Client, run_id: str) -> dict | None:
    """Return the terminal Naming ledger entry for one run, if it exists."""
    response = (
        client.table("agent_usage_events")
        # duration_seconds is an optional later migration.  Production stores
        # the same value in raw_usage on older schemas.
        .select("status,total_cost_usd,raw_usage,created_at")
        .eq("run_id", run_id)
        .eq("agent_name", "naming")
        .eq("operation", "locked_object_naming_deferred")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return dict(rows[0]) if rows else None


def fetch_deferred_document_identity_status(client: Client, run_id: str) -> dict | None:
    """Return the terminal post-Detection document-identity ledger entry."""
    response = (
        client.table("agent_usage_events")
        .select("status,raw_usage,created_at")
        .eq("run_id", run_id)
        .eq("agent_name", "document_identity")
        .eq("operation", "document_identity_deferred")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return dict(rows[0]) if rows else None


def fetch_deferred_preview_status(client: Client, run_id: str) -> dict | None:
    """Return the terminal Preview ledger entry for one run, if it exists."""
    response = (
        client.table("agent_usage_events")
        .select("status,raw_usage,created_at")
        .eq("run_id", run_id)
        .eq("agent_name", "preview")
        .eq("operation", "detection_object_previews")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return dict(rows[0]) if rows else None


def fetch_latest_ocr_result(client: Client, run_id: str, *, company_id: str | None = None, before: str | None = None) -> dict | None:
    """Load the latest complete OCR result and Detection handoff for a run."""
    query = (
        client.table("agent_usage_events")
        .select("id,raw_usage")
        .eq("run_id", run_id)
        .eq("agent_name", "ocr")
        .eq("operation", "document_ocr")
        .order("created_at", desc=True)
        .limit(1)
    )
    if company_id:
        query=query.eq("company_id",company_id)
    if before:
        query=query.lte("created_at",before)
    response=query.execute()
    if not response.data:
        return None

    raw_usage = response.data[0].get("raw_usage") or {}
    if isinstance(raw_usage, str):
        try:
            raw_usage = json.loads(raw_usage)
        except (TypeError, ValueError):
            return None
    if not isinstance(raw_usage, dict):
        return None

    ocr_result = raw_usage.get("ocr_result")
    if not isinstance(ocr_result, dict):
        return None
    return {
        "ocr_event_id": str(response.data[0].get("id") or ""),
        "ocr_result": ocr_result,
        "detection_context": str(raw_usage.get("detection_context") or ""),
    }


def update_rfq_detected_object(
    client: Client,
    *,
    run_id: str,
    object_id: str,
    values: dict,
) -> None:
    """Persist user edits from File Review before estimation starts."""
    client.table("rfq_detected_objects").update(values).eq(
        "run_id",
        run_id,
    ).eq(
        "object_id",
        object_id,
    ).execute()


def update_rfq_detected_object_name_if_unchanged(
    client: Client,
    *,
    run_id: str,
    object_id: str,
    expected_name: str,
    object_name: str,
) -> bool:
    """Apply a name only while the caller's observed value is still current."""
    response = (
        client.table("rfq_detected_objects")
        .update({"object_name": object_name})
        .eq("run_id", run_id)
        .eq("object_id", object_id)
        .eq("object_name", expected_name)
        .select("object_id,object_name")
        .execute()
    )
    rows = response.data or []
    return (
        len(rows) == 1
        and str(rows[0].get("object_id") or "") == object_id
        and str(rows[0].get("object_name") or "") == object_name
    )


def rename_file_review_object_if_unchanged(
    client: Client, *, company_id: str, run_id: str, object_id: str,
    expected_name: str, object_name: str,
) -> bool:
    """Commit a manual canonical name and its working-estimate mirrors atomically."""
    result=client.rpc('rename_file_review_object',{
        'p_company_id':company_id,'p_run_id':run_id,'p_object_id':object_id,
        'p_expected_name':expected_name,'p_object_name':object_name,
    }).execute()
    return result.data is True


def update_rfq_run_project_name_if_unchanged(
    client: Client,
    *,
    run_id: str,
    expected_project_name: str,
    project_name: str,
) -> bool:
    """Publish a one-object naming fallback without replacing a user edit."""
    response = (
        client.table("rfq_runs")
        .update({"project_name": project_name})
        .eq("run_id", run_id)
        .eq("project_name", expected_project_name)
        .select("run_id,project_name")
        .execute()
    )
    rows = response.data or []
    return (
        len(rows) == 1
        and str(rows[0].get("run_id") or "") == run_id
        and str(rows[0].get("project_name") or "") == project_name
    )


def update_rfq_run_field_if_unchanged(
    client: Client,
    *,
    run_id: str,
    field: str,
    expected_value: str,
    value: str,
) -> bool:
    """Publish one deferred document field without replacing a user edit."""
    allowed_fields = {
        "project_name", "design_partner", "client", "author", "document_date",
    }
    if field not in allowed_fields:
        raise ValueError("RFQ run field is not eligible for deferred metadata")
    response = (
        client.table("rfq_runs")
        .update({field: value})
        .eq("run_id", run_id)
        .eq(field, expected_value)
        .select(f"run_id,{field}")
        .execute()
    )
    rows = response.data or []
    return (
        len(rows) == 1
        and str(rows[0].get("run_id") or "") == run_id
        and str(rows[0].get(field) or "") == value
    )


def upsert_rfq_estimate_shell(
    client: Client,
    *,
    estimate_id: str,
    run_id: str,
    company_id: str,
    object_estimates: list[dict],
) -> None:
    """Create the estimation work shell without running the Estimation Agent."""
    client.table("rfq_estimates").upsert(
        {
            "estimate_id": estimate_id,
            "run_id": run_id,
            "company_id": company_id,
            "status": "pending",
        },
        on_conflict="estimate_id",
    ).execute()

    if object_estimates:
        client.table("rfq_object_estimates").upsert(
            object_estimates,
            on_conflict="estimate_id,object_id",
        ).execute()


def fetch_rfq_estimate(client: Client, estimate_id: str) -> pd.DataFrame:
    return fetch_table(
        client,
        "rfq_estimates",
        filters={"estimate_id": estimate_id},
    )


def fetch_rfq_object_estimates(client: Client, estimate_id: str) -> pd.DataFrame:
    return fetch_table(
        client,
        "rfq_object_estimates",
        order_by="object_id",
        filters={"estimate_id": estimate_id},
    )


def fetch_rfq_object_quantity(client: Client, *, estimate_id: str, object_id: str) -> float:
    """Read only the canonical quantity for one saved object."""
    rows = (client.table("rfq_object_estimates").select("quantity")
            .eq("estimate_id", estimate_id).eq("object_id", object_id).limit(1).execute()).data or []
    if not rows:
        raise PermissionError("Object is not part of this estimate")
    return float(rows[0]["quantity"])


def fetch_rfq_estimate_pricing_overrides(client: Client, estimate_id: str) -> pd.DataFrame:
    return fetch_table(
        client,
        "rfq_estimate_pricing_overrides",
        order_by="object_key",
        filters={"estimate_id": estimate_id},
    )


def fetch_rfq_estimate_lines_for_object(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
) -> pd.DataFrame:
    return fetch_table(
        client,
        "rfq_estimate_lines",
        order_by="sort_order",
        filters={"estimate_id": estimate_id, "object_id": object_id},
    )


def fetch_rfq_estimate_material_plan(client: Client, estimate_id: str) -> pd.DataFrame:
    """Return the latest document-wide Material Engine plan for one estimate."""
    return fetch_table(
        client,
        "rfq_estimate_material_plans",
        filters={"estimate_id": estimate_id},
    )


def fetch_rfq_estimate_material_norm_overrides(client: Client, estimate_id: str) -> pd.DataFrame:
    """Return user-owned per-item material norms for one estimate."""
    return fetch_table(
        client,
        "rfq_estimate_material_norm_overrides",
        order_by="object_id",
        filters={"estimate_id": estimate_id},
    )


def fetch_rfq_estimate_material_purchase_overrides(client: Client, estimate_id: str) -> pd.DataFrame:
    return fetch_table(client, "rfq_estimate_material_purchase_overrides", order_by="selection_key", filters={"estimate_id": estimate_id})


def upsert_rfq_estimate_material_plan(
    client: Client,
    *,
    estimate_id: str,
    company_id: str,
    plan_payload: dict,
    plan_status: str | None = None,
    input_fingerprint: str | None = None,
) -> dict | None:
    """Replace the derived plan snapshot when the estimate is recalculated."""
    status = plan_status or str(plan_payload.get("status") or "pending")
    result = client.table("rfq_estimate_material_plans").upsert(
        {
            "estimate_id": estimate_id,
            "company_id": company_id,
            "plan_status": status,
            "input_fingerprint": input_fingerprint or plan_payload.get("input_fingerprint"),
            "plan_payload": plan_payload,
            "updated_at": datetime.now(UTC).isoformat(),
        },
        on_conflict="estimate_id",
    ).execute()
    rows = getattr(result, 'data', None)
    return rows[0] if isinstance(rows, list) and rows and isinstance(rows[0], dict) else None


def create_or_update_catalog_gap_job(
    client: Client,
    *,
    gap_fingerprint: str,
    gap_type: str,
    market_code: str,
    normalized_statement: str,
    route_critical_attributes: dict,
) -> str:
    """Return one durable, deduplicated Staff research job for a material gap."""
    existing_rows = (
        client.table("catalog_gap_jobs")
        .select("gap_job_id,occurrence_count")
        .eq("gap_fingerprint", gap_fingerprint)
        .limit(1)
        .execute()
        .data
        or []
    )
    now = datetime.now(UTC).isoformat()
    if existing_rows:
        existing = dict(existing_rows[0])
        gap_job_id = str(existing["gap_job_id"])
        client.table("catalog_gap_jobs").update({
            "occurrence_count": int(existing.get("occurrence_count") or 0) + 1,
            "updated_at": now,
        }).eq("gap_job_id", gap_job_id).execute()
        return gap_job_id
    rows = (
        client.table("catalog_gap_jobs")
        .insert({
            "gap_fingerprint": gap_fingerprint,
            "gap_type": gap_type,
            "market_code": market_code,
            "normalized_statement": normalized_statement,
            "route_critical_attributes": route_critical_attributes,
            "status": "research_pending",
            "occurrence_count": 1,
            "updated_at": now,
        })
        .select("gap_job_id")
        .execute()
        .data
        or []
    )
    if len(rows) != 1 or not rows[0].get("gap_job_id"):
        raise RuntimeError("Catalog Gap Job insert did not return gap_job_id.")
    return str(rows[0]["gap_job_id"])


def fetch_active_estimate_case_assumptions(client: Client, *, estimate_id: str) -> list[dict]:
    rows = (
        client.table("estimate_case_assumptions")
        .select("assumption_id,object_id,chosen_assumption")
        .eq("estimate_id", estimate_id)
        .eq("status", "active")
        .execute()
        .data
        or []
    )
    return [dict(row) for row in rows]


def insert_estimate_case_assumption(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
    company_id: str,
    fact_result_id: str | None,
    gap_job_id: str,
    assumption_kind: str,
    chosen_assumption: dict,
    research_sources: list,
    calculation_impact: dict,
    confidence: float,
) -> str:
    rows = (
        client.table("estimate_case_assumptions")
        .insert({
            "estimate_id": estimate_id,
            "object_id": object_id,
            "company_id": company_id,
            "fact_result_id": fact_result_id,
            "gap_job_id": gap_job_id,
            "assumption_kind": assumption_kind,
            "chosen_assumption": chosen_assumption,
            "research_sources": research_sources,
            "calculation_impact": calculation_impact,
            "confidence": confidence,
        })
        .select("assumption_id")
        .execute()
        .data
        or []
    )
    if len(rows) != 1 or not rows[0].get("assumption_id"):
        raise RuntimeError("Estimate Assumption insert did not return assumption_id.")
    return str(rows[0]["assumption_id"])


def update_estimate_case_assumption(
    client: Client,
    *,
    assumption_id: str,
    gap_job_id: str,
    fact_result_id: str | None,
    chosen_assumption: dict,
    research_sources: list,
    calculation_impact: dict,
    confidence: float,
) -> None:
    client.table("estimate_case_assumptions").update({
        "gap_job_id": gap_job_id,
        "fact_result_id": fact_result_id,
        "chosen_assumption": chosen_assumption,
        "research_sources": research_sources,
        "calculation_impact": calculation_impact,
        "confidence": confidence,
    }).eq("assumption_id", assumption_id).execute()


def insert_catalog_gap_job_occurrence(
    client: Client, *, gap_job_id: str, assumption_id: str, company_id: str,
) -> None:
    client.table("catalog_gap_job_occurrences").insert({
        "gap_job_id": gap_job_id,
        "assumption_id": assumption_id,
        "company_id": company_id,
    }).execute()


def upsert_rfq_estimate_material_norm_override(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
    material_requirement_id: str,
    company_id: str,
    quantity_per_item: float,
    unit: str,
    source_line_id: str,
) -> None:
    """Persist the user-edited net material norm, never a purchase quantity."""
    upsert_rfq_estimate_material_norm_overrides(client, rows=[
        {
            "estimate_id": estimate_id,
            "object_id": object_id,
            "material_requirement_id": material_requirement_id,
            "company_id": company_id,
            "quantity_per_item": quantity_per_item,
            "unit": unit,
            "source_line_id": source_line_id,
        },
    ])


def upsert_rfq_estimate_material_norm_overrides(client: Client, *, rows: list[dict]) -> None:
    """Save all requirements of a displayed material row in one write."""
    updated_at = datetime.now(UTC).isoformat()
    client.table("rfq_estimate_material_norm_overrides").upsert(
        [{**row, "updated_at": updated_at} for row in rows],
        on_conflict="estimate_id,object_id,material_requirement_id",
    ).execute()


def upsert_rfq_estimate_material_purchase_override(client: Client, *, estimate_id: str, selection_key: str, company_id: str, purchase_quantity: float) -> None:
    upsert_rfq_estimate_material_purchase_overrides(
        client, estimate_id=estimate_id, company_id=company_id, quantities={selection_key: purchase_quantity},
    )


def upsert_rfq_estimate_material_purchase_overrides(
    client: Client, *, estimate_id: str, company_id: str, quantities: dict[str, float],
) -> None:
    updated_at = datetime.now(UTC).isoformat()
    client.table("rfq_estimate_material_purchase_overrides").upsert([
        {"estimate_id": estimate_id, "selection_key": key, "company_id": company_id,
         "purchase_quantity": quantity, "updated_at": updated_at}
        for key, quantity in quantities.items()
    ], on_conflict="estimate_id,selection_key").execute()


def delete_rfq_estimate_material_purchase_overrides(
    client: Client, *, estimate_id: str, company_id: str, selection_keys: set[str],
) -> None:
    if selection_keys:
        client.table("rfq_estimate_material_purchase_overrides").delete().eq(
            "estimate_id", estimate_id,
        ).eq("company_id", company_id).in_("selection_key", sorted(selection_keys)).execute()


def mark_rfq_estimate_material_plan_stale(
    client: Client,
    *,
    estimate_id: str,
    company_id: str,
    reason_code: str,
    previous_plan: dict | None = None,
) -> None:
    """Invalidate the derived purchase plan after an estimate input changes."""
    payload = {
        "contract_version": "estimate_material_plan_v1",
        "lines": [],
        **(previous_plan or {}),
        "status": "stale",
        "reason_codes": [reason_code],
        "input_fingerprint": None,
    }
    upsert_rfq_estimate_material_plan(
        client,
        estimate_id=estimate_id,
        company_id=company_id,
        plan_payload=payload,
        plan_status="stale",
        input_fingerprint=None,
    )


def reset_rfq_object_estimate_approvals(client: Client, *, estimate_id: str) -> None:
    """Any shared material-plan change invalidates every object approval."""
    client.table("rfq_object_estimates").update(
        {"approved": False, "updated_at": datetime.now(UTC).isoformat()}
    ).eq("estimate_id", estimate_id).execute()


def fetch_rfq_estimate_lines(client: Client, estimate_id: str) -> pd.DataFrame:
    return fetch_table(
        client,
        "rfq_estimate_lines",
        order_by="sort_order",
        filters={"estimate_id": estimate_id},
    )


def replace_rfq_estimate_lines_for_object(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
    lines: list[dict],
) -> None:
    """Replace material/labor estimate lines for one object estimate."""
    client.table("rfq_estimate_lines").delete().eq(
        "estimate_id",
        estimate_id,
    ).eq(
        "object_id",
        object_id,
    ).execute()

    if lines:
        client.table("rfq_estimate_lines").upsert(
            lines,
            on_conflict="estimate_id,line_id",
        ).execute()


def upsert_rfq_estimate_lines(client: Client, *, lines: list[dict]) -> None:
    """Persist additive deterministic lines without replacing the object BOM."""
    if not lines:
        return
    client.table("rfq_estimate_lines").upsert(
        lines,
        on_conflict="estimate_id,line_id",
    ).execute()


def delete_stale_parts_check_material_lines(
    client: Client, *, estimate_id: str, object_id: str, last_sort_order: int,
) -> None:
    """Remove generated rows beyond the current material list after it shrinks."""
    (client.table("rfq_estimate_lines").delete()
     .eq("estimate_id", estimate_id).eq("object_id", object_id)
     .eq("section", "material").eq("source", "parts_check")
     .gt("sort_order", last_sort_order).execute())


def replace_rfq_overhead_lines_for_object(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
    lines: list[dict],
) -> None:
    """Replace deterministic overhead lines for one object estimate."""
    client.table("rfq_estimate_lines").delete().eq(
        "estimate_id",
        estimate_id,
    ).eq(
        "object_id",
        object_id,
    ).eq(
        "section",
        "overhead",
    ).execute()

    if lines:
        client.table("rfq_estimate_lines").upsert(
            lines,
            on_conflict="estimate_id,line_id",
        ).execute()


def update_rfq_estimate_line(
    client: Client,
    *,
    estimate_id: str,
    line_id: str,
    values: dict,
) -> None:
    """Update deterministic pricing fields for one estimate line."""
    client.table("rfq_estimate_lines").update(values).eq(
        "estimate_id",
        estimate_id,
    ).eq(
        "line_id",
        line_id,
    ).execute()


def update_rfq_object_estimate_totals(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
    self_cost_ex_vat: float | None,
    vat_amount: float | None,
    self_cost_total: float | None,
    approved: bool | None = None,
) -> dict | None:
    """Persist deterministic self-cost totals for one object estimate."""
    values = {
        "self_cost_ex_vat": self_cost_ex_vat,
        "vat_amount": vat_amount,
        "self_cost_total": self_cost_total,
        "updated_at": datetime.now(UTC).isoformat(),
    }
    if approved is not None:
        values["approved"] = approved
    response = client.table("rfq_object_estimates").update(values).eq(
        "estimate_id",
        estimate_id,
    ).eq(
        "object_id",
        object_id,
    ).execute()
    rows = response.data or []
    return rows[0] if rows else None


def update_rfq_object_estimate_approved(
    client: Client, *, estimate_id: str, object_id: str, approved: bool,
    expected_updated_at: str | None = None, expected_status: str | None = None,
) -> dict:
    """Persist confirmation of one unchanged saved object, with optional CAS."""
    query = client.table('rfq_object_estimates').update({
        'approved': approved, 'updated_at': datetime.now(UTC).isoformat(),
    }).eq('estimate_id', estimate_id).eq('object_id', object_id)
    if expected_updated_at is not None:
        query = query.eq('updated_at', expected_updated_at)
    if expected_status is not None:
        query = query.eq('status', expected_status)
    rows = query.execute().data or []
    if not rows:
        raise ValueError('The object changed while approving. Reopen its current saved result.')
    return rows[0]


def fetch_rfq_object_confirmation(client: Client, *, estimate_id: str, object_id: str) -> dict:
    rows = (client.table('rfq_object_estimates').select(
        'object_id,company_id,quantity,status,approved,updated_at,self_cost_ex_vat,vat_amount,self_cost_total'
    ).eq('estimate_id', estimate_id).eq('object_id', object_id).limit(1).execute().data or [])
    if not rows:
        raise PermissionError('Object is not part of this estimate')
    return rows[0]


def update_rfq_object_estimate_quantity(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
    quantity: float,
    approved: bool = False,
) -> None:
    """Mirror canonical object quantity into an estimate and reset approval."""
    client.table("rfq_object_estimates").update(
        {
            "quantity": quantity,
            "approved": approved,
            "updated_at": datetime.now(UTC).isoformat(),
        },
    ).eq(
        "estimate_id",
        estimate_id,
    ).eq(
        "object_id",
        object_id,
    ).execute()


def fetch_rfq_object_detail_draft(
    client: Client,
    *,
    user_id: str,
    estimate_id: str,
    object_id: str,
) -> list[dict]:
    """Return one authenticated user's staged Object Detail draft."""
    response = (
        client.table("rfq_object_detail_drafts")
        .select("edits")
        .eq("user_id", user_id)
        .eq("estimate_id", estimate_id)
        .eq("object_id", object_id)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if not rows:
        return []
    edits = rows[0].get("edits") or []
    return edits if isinstance(edits, list) else []


def delete_rfq_object_detail_draft(
    client: Client,
    *,
    user_id: str,
    estimate_id: str,
    object_id: str,
) -> None:
    """Delete a staged draft only after authoritative persistence succeeds."""
    (
        client.table("rfq_object_detail_drafts")
        .delete()
        .eq("user_id", user_id)
        .eq("estimate_id", estimate_id)
        .eq("object_id", object_id)
        .execute()
    )


def update_rfq_object_estimate_status(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
    status: str,
) -> None:
    client.table("rfq_object_estimates").update(
        {"status": status},
    ).eq(
        "estimate_id",
        estimate_id,
    ).eq(
        "object_id",
        object_id,
    ).execute()


def update_rfq_object_estimate_progress(
    client: Client,
    *,
    estimate_id: str,
    object_id: str,
    status: str,
    progress_percent: int,
    progress_label: str,
) -> None:
    """Persist object estimation progress, falling back to status-only schema."""
    progress_percent = max(0, min(100, int(progress_percent)))
    try:
        client.table("rfq_object_estimates").update(
            {
                "status": status,
                "progress_percent": progress_percent,
                "progress_label": progress_label,
                "progress_updated_at": datetime.now(UTC).isoformat(),
            },
        ).eq(
            "estimate_id",
            estimate_id,
        ).eq(
            "object_id",
            object_id,
        ).execute()
    except Exception:
        update_rfq_object_estimate_status(
            client,
            estimate_id=estimate_id,
            object_id=object_id,
            status=status,
        )
