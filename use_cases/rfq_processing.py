from __future__ import annotations

from observability import model_calls
from collections.abc import Iterable
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from uuid import uuid4
from copy import deepcopy
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from typing import Any
import json
import math
import re
import time
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from observability.runtime import RuntimeTrace

from agents.anthropic_adapter import (
    DetectionVisualRegistryValidationError,
    build_detection_ocr_context,
    detection_naming_split_enabled,
)
from agents.detection_agent import run_detection_agent
from agents.schemas.detection_schema import DETECTION_COVERAGE_WARNING_PREFIX
from agents.document_boilerplate import is_document_boilerplate, project_name_from_objects, site_project_name
from agents.document_identity import (
    DOCUMENT_IDENTITY_VERSION,
    run_document_identity_call,
)
from agents.detection_page_images import (
    DEFAULT_PAGE_IMAGE_DPI,
    estimated_inline_pdf_bytes,
    render_detection_pdf_pages,
    should_use_detection_page_images,
)
from agents.naming_lab import (
    NAMING_LAB_VERSION,
    NamingResponseError,
    apply_name_mapping,
    assign_ocr_drawing_indices,
    build_locked_naming_input,
    ensure_provisional_object_names,
    ensure_unique_object_ids,
    run_naming_lab_call,
)
from agents.ocr_comparison import ACTIVE_COMPARISON, OCRComparison
from agents.ocr_rendering import (
    run_mistral_document_evidence_ocr,
)
from agents.ocr_adapter import DEFAULT_MISTRAL_OCR_MODEL
from agents.mistral_ocr_delivery import MistralOCRDeliveryError
from config import agent_cost_category, calculate_llm_cost_usd, calculate_ocr_page_cost_usd
from db.repositories import (
    fetch_deferred_naming_status,
    fetch_deferred_document_identity_status,
    fetch_deferred_preview_status,
    fetch_agent_usage_events,
    fetch_rfq_detected_objects,
    fetch_rfq_detected_object_names,
    fetch_rfq_run,
    insert_agent_usage_event,
    insert_agent_usage_event_returning_id,
    update_rfq_detected_object,
    rename_file_review_object_if_unchanged,
    update_rfq_run,
    update_rfq_run_field_if_unchanged,
    upsert_rfq_detection_result,
)
from db.supabase_client import get_supabase_client
from db.company_access import assert_run_owned
from state.session import get_company_id
from use_cases.retry import read_with_retry
from use_cases.platform_admin import record_rfq_upload
from use_cases.estimation_originals import (
    persist_estimation_original,
    stored_original_metadata,
)
from use_cases.detection_previews import create_detection_previews, saved_presentation_preview_ref


_DIAGNOSTICS_EXECUTOR = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="rfq-diagnostics",
)
_NAMING_EXECUTOR = ThreadPoolExecutor(
    max_workers=4,
    thread_name_prefix="rfq-naming",
)
_PREVIEW_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rfq-preview")


def _usage_cost_total(events: Iterable[dict[str, Any]]) -> float | None:
    """Sum provider-recorded token cost without inventing a price for OCR or IO."""
    costs: list[float] = []
    for event in events:
        if not isinstance(event, dict) or str(event.get("status") or "") != "succeeded":
            continue
        try:
            cost = float(event.get("total_cost_usd"))
        except (TypeError, ValueError):
            continue
        if math.isfinite(cost) and cost >= 0:
            costs.append(cost)
    return round(sum(costs), 6) if costs else None


def _object_lock_log(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Record the immutable quote-unit decision before Naming can change labels."""
    return [
        {
            "object_id": str(item.get("object_id") or ""),
            "creator_label": str(item.get("object_name") or ""),
            "quantity": item.get("quantity"),
            "evidence_pages": list(item.get("evidence_page_refs") or []),
            "review_required": bool(item.get("review_required")),
        }
        for item in objects
        if isinstance(item, dict)
    ]


def _runtime_event(
    *,
    agent_name: str,
    operation: str,
    company_id: str,
    run_id: str,
    file_name: str,
    model: str,
    prompt_version: str,
    started_at: str,
    finished_at: str,
    duration_seconds: float,
    raw_usage: dict[str, Any] | None = None,
    status: str = "succeeded",
) -> dict[str, Any]:
    usage = dict(raw_usage or {})
    usage["duration_seconds"] = duration_seconds
    usage["cost_category"] = agent_cost_category(agent_name)
    costs = {"input_cost_usd": None, "output_cost_usd": None, "total_cost_usd": None}
    if agent_name in {"naming", "document_identity"}:
        costs = calculate_llm_cost_usd(
            model=model,
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
        )
        attempts = usage.get("provider_attempts") if agent_name == "naming" else None
        if attempts and len(attempts) > 1:
            charges = [calculate_llm_cost_usd(model=model, input_tokens=row["input_tokens"],
                                             output_tokens=row["output_tokens"]) for row in attempts]
            costs = {key: str(sum(Decimal(row[key]) for row in charges)) if
                     all(row[key] is not None for row in charges) else None for key in costs}
    elif agent_name == "ocr":
        provider_usage = usage.get("provider_usage")
        if not isinstance(provider_usage, dict):
            provider_usage = {}
        try:
            pages_processed = int(provider_usage.get("pages_processed") or 0)
        except (TypeError, ValueError):
            pages_processed = -1
        result = usage.get("ocr_result") or {}
        receipts = [page for attempt in (result.get("ocr_delivery") or {}).get("attempts", [])
                    for page in attempt.get("pages", []) if page.get("outcome") == "succeeded"]
        annotated = (sum(int(page.get("pages_processed") or 0) for page in receipts
                         if page.get("profile") in {"annotated_page_evidence", "view_literals"})
                     if receipts else pages_processed if result.get("profile") in {"annotated_page_evidence", "view_literals"} else 0)
        costs = calculate_ocr_page_cost_usd(
            model=model,
            pages_processed=pages_processed, annotated_pages=annotated,
        )
    return {
        "company_id": company_id,
        "run_id": run_id,
        "file_name": file_name,
        "object_id": None,
        "object_name": None,
        "agent_name": agent_name,
        "operation": operation,
        "model": model,
        "prompt_version": prompt_version,
        "input_tokens": (int(provider_usage.get('input_tokens') or 0) if agent_name == 'ocr' else 0),
        "output_tokens": (int(provider_usage.get('output_tokens') or 0) if agent_name == 'ocr' else 0),
        **costs,
        "status": status,
        "duration_seconds": duration_seconds,
        "started_at": started_at,
        "finished_at": finished_at,
        "raw_usage": usage,
    }


def _ocr_storage_usage(
    ocr_package: dict[str, Any],
    *,
    detection_context: str | None = None,
) -> dict[str, Any]:
    """Build the complete, auditable OCR payload stored with the usage event."""
    return {
        "provider_usage": dict(ocr_package.get("usage") or {}),
        "ocr_result": ocr_package,
        "candidate_ocr_context": build_detection_ocr_context(ocr_package),
        "detection_context": detection_context
        if detection_context is not None
        else build_detection_ocr_context(ocr_package),
    }


def _persist_rfq_diagnostics(
    *,
    client: Any,
    cycle_event: dict[str, Any],
) -> None:
    """Persist the cycle metrics after the synchronous OCR handoff."""
    try:
        insert_agent_usage_event(client, cycle_event)
    except Exception as exc:
        print(f"[Usage Ledger] Could not save RFQ diagnostics: {exc}")


def _runtime_load():
    """Process and container counters, never attributed to a single worker."""
    import sys
    from pathlib import Path

    metrics = {"process_cpu_seconds": round(time.process_time(), 4)}
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        metrics["process_peak_rss_bytes"] = peak if sys.platform == "darwin" else peak * 1024
    except (ImportError, OSError, ValueError):
        pass
    if sys.platform == "linux":
        try:
            counters = dict(row.split() for row in Path("/sys/fs/cgroup/cpu.stat").read_text().splitlines())
            metrics["cgroup_throttled_usec"] = int(counters["throttled_usec"])
            metrics["cgroup_memory_bytes"] = int(Path("/sys/fs/cgroup/memory.current").read_text())
        except (OSError, KeyError, ValueError):
            pass
    return metrics


def _persist_detection_audit_before_file_review(
    *,
    client: Any,
    usage_events: list[dict[str, Any]],
) -> None:
    """Durably store the Registry audit before exposing File Review.

    The Registry response contains the only complete record of router choice,
    Islands, roles, evidence, graph decisions and model reasoning.  It cannot
    be relegated to the best-effort diagnostics executor, because its failure
    would leave an apparently successful File Review without an analyzable
    Detection decision.
    """
    from db.detection_audit import DetectionAuditSaveError
    for event in usage_events:
        try:
            insert_agent_usage_event(client, event)
        except DetectionAuditSaveError:
            raise
        except Exception as exc:
            raise RuntimeError(
                "Detection audit could not be saved; File Review was not shown."
            ) from exc


def _persist_runtime_event(event: dict[str, Any]) -> None:
    """Persist a lightweight runtime marker outside the UI render path."""
    try:
        insert_agent_usage_event(get_supabase_client(), event)
    except Exception as exc:
        print(f"[Usage Ledger] Could not save runtime marker: {exc}")


def _save_original(**kwargs):
    """A failed write may already have reached storage. Reuse its content path."""
    try:
        return persist_estimation_original(**kwargs)
    except Exception:
        return persist_estimation_original(**kwargs)


def _run_optional_ocr(
    *,
    file_name: str,
    file_bytes: bytes,
    expected_page_count: int | None = None,
    comparison: OCRComparison | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Return stored OCR diagnostics plus OCR evidence for Detection when available."""
    started_at = datetime.now(UTC).isoformat()
    started = time.perf_counter()
    try:
        package = run_mistral_document_evidence_ocr(
            file_name=file_name,
            file_bytes=file_bytes,
            bounded_delivery=True,
            expected_page_count=expected_page_count,
            **({"on_rendered_page": comparison.submit_page,
                "vector_pages": getattr(comparison, "vector_pages", None),
                "dimension_pages": getattr(comparison, "dimension_pages", None)} if comparison else {}),
        )
    except Exception as exc:
        finished_at = datetime.now(UTC).isoformat()
        elapsed_seconds = round(time.perf_counter() - started, 3)
        error = str(exc)
        print(f"[OCR fallback] Detection will use the original file only: {error}")
        delivery = None
        if isinstance(exc, MistralOCRDeliveryError):
            delivery = {
                **exc.delivery,
                "source_sha256": sha256(file_bytes).hexdigest(),
                "source_bytes": len(file_bytes),
            }
        package = {
            "model": DEFAULT_MISTRAL_OCR_MODEL,
            "contract_version": "ocr_v2",
            "profile": "evidence",
            "status": "failed",
            "error": error,
            **({"ocr_delivery": delivery} if delivery is not None else {}),
            "pages": [],
            "evidence": {"text_blocks": [], "literal_items": []},
            "usage": {},
            "processing_seconds": elapsed_seconds,
            "started_at": started_at,
            "finished_at": finished_at,
        }
        if (comparison is not None):
            comparison.prepare_primary(package)
        return package, None
    if (comparison is not None):
        comparison.prepare_primary(package)
        package["processing_seconds"] = round(time.perf_counter()-started,3)
    return package, package


def _run_deferred_naming(
    *,
    client: Any,
    detected_objects: list[dict[str, Any]],
    locked_objects: list[dict[str, Any]],
    company_id: str,
    run_id: str,
    file_name: str,
    file_bytes: bytes = b"",
    page_images: list[bytes] | None = None,
    annotated_visual_pages_by_number: dict[int, bytes] | None = None,
    object_source_crops_by_id: dict[str, dict[str, Any]] | None = None,
    provisional_project_name: str | None = None,
) -> dict[str, Any]:
    """Name locked objects after File Review is allowed to open."""
    started_at = datetime.now(UTC).isoformat()
    started = time.perf_counter()
    persistence_audit: dict[str, Any] = {"write_attempts": []}
    print(f"[Naming Agent] Started deferred naming for run {run_id}")
    try:
        wanted_pages = {
            int(page)
            for item in locked_objects
            for page in item.get("evidence_pages") or []
            if isinstance(page, int) and page > 0
        }
        if annotated_visual_pages_by_number:
            visual_pages = dict(annotated_visual_pages_by_number)
        else:
            source_pages = page_images
            if source_pages is None and file_bytes and file_name.lower().endswith(".pdf"):
                source_pages, _ = render_detection_pdf_pages(file_bytes)
            elif source_pages is None and file_bytes:
                source_pages = [file_bytes]
            elif source_pages is None:
                source_pages = []
            visual_pages = {
                number: source_pages[number - 1]
                for number in wanted_pages
                if number <= len(source_pages)
            }
        naming_kwargs: dict[str, Any] = {}
        if visual_pages:
            naming_kwargs["visual_pages_by_number"] = visual_pages
        if object_source_crops_by_id:
            naming_kwargs["object_source_crops_by_id"] = object_source_crops_by_id
        naming_result = run_naming_lab_call(locked_objects, **naming_kwargs)
        apply_name_mapping(detected_objects, locked_objects, naming_result)
        names: dict[str, str] = {}
        for provisional, named in zip(locked_objects, detected_objects, strict=True):
            object_id = str(named.get("object_id") or "")
            old_name = str(
                provisional.get("persisted_name") or provisional.get("current_name") or ""
            )
            new_name = str(named.get("object_name") or old_name)
            persisted = rename_file_review_object_if_unchanged(
                client,
                company_id=company_id,
                run_id=run_id,
                object_id=object_id,
                expected_name=old_name,
                object_name=new_name,
            )
            persistence_audit["write_attempts"].append(
                {
                    "object_id": object_id,
                    "expected_name": old_name,
                    "requested_name": new_name,
                    "accepted": persisted,
                }
            )
            if not persisted:
                raise RuntimeError(
                    "Naming result was not persisted because the provisional object name changed."
                )
            names[object_id] = new_name

        readback_names = {
            str(row.get("object_id") or ""): str(row.get("object_name") or "")
            for row in fetch_rfq_detected_object_names(client, run_id)
            if str(row.get("object_id") or "")
        }
        readback_mismatches = [
            {
                "object_id": object_id,
                "requested_name": requested_name,
                "readback_name": readback_names.get(object_id, ""),
            }
            for object_id, requested_name in names.items()
            if readback_names.get(object_id) != requested_name
        ]
        persistence_audit["immediate_readback_names"] = readback_names
        persistence_audit["readback_mismatches"] = readback_mismatches
        if readback_mismatches:
            failed_ids = ", ".join(item["object_id"] for item in readback_mismatches)
            raise RuntimeError(
                "Naming persistence read-back mismatch for object IDs: "
                f"{failed_ids}."
            )

        # Project identity belongs exclusively to Document Identity or a user
        # edit. Naming publishes Object names only, even for a one-object RFQ.
        persistence_audit["project_name_fallback"] = {
            "accepted": False,
            "reason": "owned_by_document_identity",
        }

        naming_seconds = float(naming_result["duration_seconds"])
        naming_event = _runtime_event(
            agent_name="naming",
            operation="locked_object_naming_deferred",
            company_id=company_id,
            run_id=run_id,
            file_name=file_name,
            model=str(naming_result["model"]),
            prompt_version=NAMING_LAB_VERSION,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            duration_seconds=naming_seconds,
            raw_usage={
                "input_tokens": naming_result["input_tokens"],
                "output_tokens": naming_result["output_tokens"],
                "provider_attempts": naming_result.get("provider_attempts", []),
                "names": names,
                "validation": naming_result["validation"],
                "naming_decision_audit": naming_result.get("naming_decision_audit", []),
                "persistence_audit": persistence_audit,
                "deferred": True,
            },
        )
        insert_agent_usage_event(client, naming_event)
        return {
            "status": "succeeded",
            "names": names,
            "naming_seconds": naming_seconds,
            "token_cost": _usage_cost_total([naming_event]),
        }
    except Exception as exc:
        finished_at = datetime.now(UTC).isoformat()
        naming_seconds = round(time.perf_counter() - started, 3)
        error = str(exc)
        print(f"[Naming Agent] Deferred naming failed for run {run_id}: {error}")
        attempts = exc.attempts if isinstance(exc, NamingResponseError) else []
        failure_event = _runtime_event(
            agent_name="naming",
            operation="locked_object_naming_deferred",
            company_id=company_id,
            run_id=run_id,
            file_name=file_name,
            model=exc.model if isinstance(exc, NamingResponseError) else "unknown",
            prompt_version=NAMING_LAB_VERSION,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=naming_seconds,
            raw_usage={
                "deferred": True,
                "error": error,
                "provider_attempts": attempts,
                "input_tokens": sum(attempt["input_tokens"] for attempt in attempts),
                "output_tokens": sum(attempt["output_tokens"] for attempt in attempts),
                "persistence_audit": persistence_audit,
            },
            status="failed",
        )
        try:
            insert_agent_usage_event(client, failure_event)
        except Exception as telemetry_exc:
            print(
                "[Naming Agent] Could not persist failure telemetry for run "
                f"{run_id}: {telemetry_exc}"
            )
        return {
            "status": "failed",
            "names": {},
            "naming_seconds": naming_seconds,
            "error": error,
        }


def _run_deferred_document_identity(
    *,
    client: Any,
    company_id: str,
    run_id: str,
    file_name: str,
    ocr_package: dict[str, Any],
    page_images: list[bytes] | None = None,
    file_bytes: bytes = b"",
    naming_future: Future | None = None,
    detected_objects: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Resolve document fields, then use canonical objects only for an absent project."""
    started_at = datetime.now(UTC).isoformat()
    started = time.perf_counter()
    persistence_audit: list[dict[str, Any]] = []
    call_audit = {}
    try:
        result = run_document_identity_call(page_images=page_images or [], ocr_package=ocr_package,
                                            file_bytes=file_bytes, file_name=file_name, call_audit=call_audit)
        identity = result["identity"]
        fallback_audit: dict[str, Any] = {"applied": False, "wait_seconds": 0.0}
        project_address = result.get("project_address") or {}
        if str(project_address.get("value") or "unknown").strip().casefold() not in ("", "unknown"):
            identity["project_name"] = site_project_name(identity["project_name"], project_address)
        elif (str(identity["project_name"].get("value") or "unknown").casefold() == "unknown"
              or identity["project_name"].get("source_label") == "ADDRESS_AS_PROJECT_FALLBACK"):
            names: list[str] = []
            if naming_future is not None:
                before_wait = time.perf_counter()
                # Submitted before this task in the same existing executor.
                # Never block File Review/render or add another model/poll.
                try:
                    naming = naming_future.result()
                    if naming.get("status") == "succeeded":
                        names = list((naming.get("names") or {}).values())
                except Exception as exc:
                    fallback_audit["naming_error"] = str(exc)
                fallback_audit["wait_seconds"] = round(time.perf_counter() - before_wait, 3)
            else:
                names = [str(item.get("object_name") or "") for item in detected_objects or []]
            fallback = project_name_from_objects(names)
            if fallback != "unknown":
                identity["project_name"] = {
                    "value": fallback, "source_page": 0,
                    "source_corner": "object_names", "source_label": "CANONICAL_OBJECT_NAMES_FALLBACK",
                }
                fallback_audit.update(applied=True, names=names)
        for field, evidence in identity.items():
            value = str(evidence.get("value") or "unknown")
            if value == "unknown":
                persistence_audit.append({"field": field, "value": value, "persisted": False})
                continue
            persisted = update_rfq_run_field_if_unchanged(
                client,
                run_id=run_id,
                field=field,
                expected_value="unknown",
                value=value,
            )
            persistence_audit.append({"field": field, "value": value, "persisted": persisted})
        event = _runtime_event(
            agent_name="document_identity",
            operation="document_identity_deferred",
            company_id=company_id,
            run_id=run_id,
            file_name=file_name,
            model=str(result["model"]),
            prompt_version=DOCUMENT_IDENTITY_VERSION,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            duration_seconds=round(time.perf_counter() - started, 3),
            raw_usage={
                "input_tokens": result["input_tokens"], "output_tokens": result["output_tokens"],
                "identity": identity, "project_address": project_address, "project_name_fallback": fallback_audit,
                "field_diagnostics": call_audit, "crop_audit": result["crop_audit"], "model_call_succeeded": True,
                "persistence_audit": persistence_audit,
                "deferred": True,
            },
        )
        insert_agent_usage_event(client, event)
        return {"status": "succeeded", "identity": identity}
    except Exception as exc:
        duration_seconds = round(time.perf_counter() - started, 3)
        error = str(exc)
        print(f"[Document Identity] Deferred metadata failed for run {run_id}: {error}")
        event = _runtime_event(
            agent_name="document_identity",
            operation="document_identity_deferred",
            company_id=company_id,
            run_id=run_id,
            file_name=file_name,
            model=call_audit.get("model", "unknown"),
            prompt_version=DOCUMENT_IDENTITY_VERSION,
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            duration_seconds=duration_seconds,
            raw_usage={"deferred": True, "error": error, "persistence_audit": persistence_audit,
                       "field_diagnostics": call_audit, "input_tokens": call_audit.get("input_tokens", 0),
                       "output_tokens": call_audit.get("output_tokens", 0)},
            status="failed",
        )
        try:
            insert_agent_usage_event(client, event)
        except Exception as telemetry_exc:
            print(f"[Document Identity] Could not persist failure telemetry: {telemetry_exc}")
        return {"status": "failed", "error": error}


def assign_server_run_id(detection_result: dict[str, Any], run_id: str | None = None) -> str:
    """Replace a model-generated RFQ key with a globally unique server key."""
    run_id = run_id or f"run_{uuid4().hex}"
    detection_result["rfq_run"]["run_id"] = run_id
    for detected_object in detection_result["detected_objects"]:
        detected_object["run_id"] = run_id
    return run_id


def _initial_pdf_page_count(*, file_name: str, file_bytes: bytes) -> int | None:
    """Read PDF page count before OCR, without rendering or calling a model."""
    if not file_name.lower().endswith(".pdf") or not file_bytes:
        return None
    try:
        import pymupdf

        document = pymupdf.open(stream=file_bytes, filetype="pdf")
        try:
            count = len(document)
        finally:
            document.close()
        return count if count > 0 else None
    except Exception as exc:
        print(f"[Processing Forecast] Initial PDF page count unavailable: {exc}")
        return None


@model_calls.operation("detection")
def process_uploaded_rfq(
    *,
    file_name: str,
    file_bytes: bytes,
    company_id: str,
    user_id: str | None = None,
    progress_callback: Callable[..., None] | None = None,
    runtime_trace: RuntimeTrace | None = None,
) -> dict:
    """Run RFQ detection once and persist the validated result to Supabase."""
    cycle_started_at = datetime.now(UTC).isoformat()
    cycle_started = time.perf_counter()
    load_samples = {"start": _runtime_load()}
    stage_ledger: list[dict[str, Any]] = []
    active_stage: dict[str, Any] | None = None
    progress_plan_input: dict[str, Any] | None = None

    def stage_id(label: str) -> str:
        if label == "Preparing document pages":
            return "page_preparation"
        if label == "OCR reading document":
            return "ocr"
        if label == "Fusion and route started":
            return "fusion_and_route"
        if label == "Detection Registry started":
            return "discovery_preparation"
        if label.startswith("Discovery"):
            return "discovery"
        if label == "Island verification":
            return "island_verification"
        if label == "Island Classification":
            return "island_classification"
        if label == "OCR rereading":
            return "ocr_rereading"
        if label == "Membership review started":
            return "membership_review"
        if label == "Registry assembly started":
            return "registry_and_evidence"
        if label == "Saving results":
            return "publish_file_review"
        return "orchestration"

    def emit_progress(
        label: str,
        page_count: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Record one transition and forward it to the visual-only screen."""
        nonlocal active_stage, progress_plan_input
        now = time.perf_counter()
        if active_stage is not None:
            stage_ledger.append({
                **active_stage,
                "duration_seconds": round(now - float(active_stage["started_at_monotonic"]), 3),
            })
        active_stage = {
            "stage": stage_id(label),
            "label": label,
            "started_at_monotonic": now,
        }
        if page_count is not None:
            active_stage["page_count"] = int(page_count)
        progress_metadata = dict(metadata or {})
        progress_metadata["elapsed_seconds"] = round(now - cycle_started, 3)
        if progress_metadata:
            active_stage["metadata"] = progress_metadata
        if label == "Processing plan prepared" and metadata:
            progress_plan_input = dict(metadata)
        if progress_callback:
            progress_callback(label, page_count, progress_metadata)

    def finalize_stage_ledger() -> list[dict[str, Any]]:
        if active_stage is not None:
            stage_ledger.append({
                **active_stage,
                "duration_seconds": round(
                    time.perf_counter() - float(active_stage["started_at_monotonic"]), 3,
                ),
            })
        return [
            {key: value for key, value in row.items() if key != "started_at_monotonic"}
            for row in stage_ledger
        ]

    client = get_supabase_client()
    try:
        record_rfq_upload(
            client,
            company_id=company_id,
            user_id=user_id,
            file_bytes=file_bytes,
        )
    except Exception as exc:
        print(f"[Product Analytics] Could not record RFQ upload: {exc}")
    original_future = _DIAGNOSTICS_EXECUTOR.submit(
        (_save_original),
        client=client,
        company_id=company_id,
        file_name=file_name,
        file_bytes=file_bytes,
    )
    page_images = None
    page_image_diagnostics: dict[str, Any] = {}
    use_page_images = should_use_detection_page_images(
        file_name=file_name,
        file_bytes=file_bytes,
    )
    initial_page_count = _initial_pdf_page_count(
        file_name=file_name, file_bytes=file_bytes,
    )
    comparison = OCRComparison.for_document(file_bytes, company_id, file_name, initial_page_count, client)
    model_calls.bind(rfq_run_id=getattr(comparison, "run_id", None))
    render_start = time.perf_counter()
    if use_page_images:
        emit_progress("Preparing document pages", initial_page_count)
        page_images, page_image_diagnostics = render_detection_pdf_pages(file_bytes)
    preview_render_seconds = round(time.perf_counter() - render_start, 4) if use_page_images else 0
    emit_progress("OCR reading document", initial_page_count)
    ocr_package, detection_ocr_package = _run_optional_ocr(
        file_name=file_name,
        file_bytes=file_bytes,
        expected_page_count=initial_page_count,
        **({"comparison": comparison} if comparison else {}),
    )
    if runtime_trace is not None:
        runtime_trace.event(
            "server.ocr_delivery",
            status="error" if ocr_package.get("status") == "failed" else "ok",
            duration_ms=1000 * float(ocr_package.get("processing_seconds") or 0),
            metadata={
                "rfq_run_id": getattr(comparison, "run_id", None),
                "page_count": initial_page_count or (ocr_package.get("ocr_delivery") or {}).get("page_count"),
                "ocr_page_count": len(ocr_package.get("pages") or []),
            },
            ocr_delivery=ocr_package.get("ocr_delivery"),
        )
    if detection_ocr_package is None and ocr_package.get("status") == "failed":
        # Even a failed Mistral delivery may have usable Google page reads.
        detection_ocr_package = ocr_package
    detection_context = build_detection_ocr_context(detection_ocr_package)
    if page_images:
        page_count = len(page_images)
    else:
        pages = ocr_package.get("pages")
        page_count = initial_page_count or (len(pages) if isinstance(pages, list) and pages else None)
    emit_progress("Fusion and route started", page_count)
    load_samples["ocr_end"] = _runtime_load()
    detection_started = time.perf_counter()
    comparison_token = ACTIVE_COMPARISON.set(comparison)
    try:
        if detection_ocr_package:
            from agents.document_scale import aliases, BASE
            vocabulary = aliases(client)
            if vocabulary != BASE:
                detection_ocr_package = dict(detection_ocr_package, length_aliases=vocabulary)
        detection_result = run_detection_agent(
            file_name=file_name,
            company_id=company_id,
            file_bytes=file_bytes,
            ocr_package=detection_ocr_package,
            page_images=page_images,
            stage_callback=lambda label, metadata=None: emit_progress(
                label, page_count, metadata,
            ),
        )
    except DetectionVisualRegistryValidationError as exc:
        failed_run_id = getattr(comparison, "run_id", None) or f"run_{uuid4().hex}"
        exc.usage_event.update(company_id=company_id, run_id=failed_run_id)
        model_calls.bind(rfq_run_id=failed_run_id)
        if comparison:
            comparison.finish(ocr_package, [])
        try:
            insert_agent_usage_event(client, exc.usage_event)
        except Exception as telemetry_exc:
            print(f"[Detection] Validation audit failed run={failed_run_id} cause={type(telemetry_exc).__name__}")
            raise DetectionVisualRegistryValidationError(
                f"{exc} The validation audit could not be saved.", usage_event=exc.usage_event
            ) from telemetry_exc
        raise
    except Exception:
        if comparison:
            comparison.finish(ocr_package, [])
        raise
    finally:
        ACTIVE_COMPARISON.reset(comparison_token)
        # Some pages have no labels. Release their unused path packets as well.
        if comparison is not None:
            getattr(comparison, "dimension_pages", {}).clear()
    detection_seconds = round(time.perf_counter() - detection_started, 3)
    load_samples["detection_end"] = _runtime_load()
    naming_annotated_pages = detection_result.pop("_naming_annotated_pages", None)
    naming_source_crops = detection_result.pop("_naming_source_crops", None)
    usage_events = detection_result.pop("_agent_usage_events", [])
    legacy_usage_event = detection_result.pop("_agent_usage", None)
    if isinstance(legacy_usage_event, dict):
        usage_events.append(legacy_usage_event)
    # A model-generated run_id is not globally unique. In multi-company mode,
    # mint it on the server before any service-role upsert can overwrite another
    # company's RFQ with the same model-generated value.
    from state.company_auth import company_auth_enabled
    if comparison:
        assign_server_run_id(detection_result, comparison.run_id)
        comparison.finish(ocr_package, usage_events)
    elif company_auth_enabled():
        assign_server_run_id(detection_result)
    # Detection records its usage before authenticated persistence mints the
    # server run ID. Keep every later stage on the same correlation key.
    for usage_event in usage_events:
        usage_event["run_id"] = detection_result["rfq_run"]["run_id"]
    detection_token_cost = _usage_cost_total(usage_events)
    naming_seconds = 0.0
    naming_future = None
    document_identity_future = None
    locked_objects = None
    object_id_mapping = detection_result.pop("_published_object_ids", None)
    if detection_naming_split_enabled() and detection_result["detected_objects"]:
        if object_id_mapping is None:
            object_id_mapping = ensure_unique_object_ids(detection_result["detected_objects"])
        ensure_provisional_object_names(detection_result["detected_objects"])
        # Source codes are useful Naming evidence, but not an interim File
        # Review label. Keep persisted Detection objects neutral until terminal
        # Naming applies the code and category together.
        naming_source_objects = deepcopy(detection_result["detected_objects"])
        for source, persisted in zip(
            naming_source_objects,
            detection_result["detected_objects"],
            strict=True,
        ):
            source["_persisted_object_name"] = str(persisted.get("object_name") or "")
        registry_usage = next((event.get("raw_usage") or {} for event in usage_events
                               if event.get("operation") == "rfq_detection_visual_registry"), {})
        assign_ocr_drawing_indices(
            naming_source_objects, ocr_package, registry=registry_usage,
            pdf_bytes=file_bytes if file_name.lower().endswith(".pdf") else None,
        )
        locked_objects = build_locked_naming_input(
            naming_source_objects,
            ocr_package,
        )
    if object_id_mapping is None:
        object_id_mapping = {obj["object_id"]: obj["object_id"] for obj in detection_result["detected_objects"]}
    for usage_event in usage_events:
        raw = usage_event.get("raw_usage") or {}
        if usage_event.get("operation") == "rfq_detection_visual_registry":
            from agents.detection_page_receipts import review_pages
            if pages := review_pages(raw):
                ocr_package.setdefault("evidence", {})["discovery_review_pages"] = pages
            raw["published_view_ids"] = {
                obj["object_id"]: [view for ref in obj.get("evidence_page_refs", [])
                                    for view in ref.get("source_view_ids", [])]
                for obj in detection_result["detected_objects"]
                if any("source_view_ids" in ref for ref in obj.get("evidence_page_refs", []))
            }
        contract = raw.get("source_zones")
        if contract:
            for zone in contract.get("zones", []):
                zone["object_id"] = object_id_mapping[zone["object_id"]]
            if "published_objects" in contract:
                contract["published_objects"] = {object_id_mapping[oid]:views for oid,views in contract["published_objects"].items()}
            ocr_package.setdefault("evidence", {})["source_zones"] = contract
        drawing_text = raw.get("drawing_text")
        if drawing_text:
            ocr_package.setdefault("evidence", {})["drawing_text"] = {
                key: [
                    {**record, "object_ids": [object_id_mapping[oid] for oid in record.get("object_ids", ())
                                             if oid in object_id_mapping]}
                    for record in drawing_text[key]
                ]
                for key in ("view_ocr", "annotation_bindings")
            }
    run_id = detection_result["rfq_run"]["run_id"]
    model_calls.bind(rfq_run_id=run_id)

    # Build source memory for this cycle only, after the server issues its run ID.
    from hashlib import sha256
    from use_cases.cycle_facts.registry import build_registry, snapshot_digest
    for source_event in reversed(usage_events):
        source_audit = source_event.get("raw_usage") or {}
        if source_event.get("operation") == "rfq_detection_visual_registry" and source_audit.get("view_evidence_packages"):
            cycle_facts = build_registry(company_id=company_id, run_id=run_id,
                                         source_sha256=sha256(file_bytes).hexdigest(), audit=source_audit)
            ocr_package.setdefault("evidence", {})["cycle_facts"] = cycle_facts
            source_audit["cycle_facts_manifest"] = {"contract_version": cycle_facts["contract_version"],
                                                     "sha256": snapshot_digest(cycle_facts),
                                                     "source_count": len(cycle_facts["observations"]),
                                                     "measurement_count": len(cycle_facts["measurements"])}
            break

    audit_started = time.perf_counter()
    _persist_detection_audit_before_file_review(
        client=client,
        usage_events=usage_events,
    )
    audit_seconds = round(time.perf_counter() - audit_started, 3)
    emit_progress("Saving results")
    if is_document_boilerplate(detection_result["rfq_run"].get("project_name")):
        detection_result["rfq_run"]["project_name"] = "unknown"
    save_started = time.perf_counter()
    # Both upserts and the obsolete-card cleanup have stable run/object
    # identities, so a lost acknowledgement cannot duplicate a result.
    read_with_retry(lambda: upsert_rfq_detection_result(client, detection_result))
    result_save_seconds = round(time.perf_counter() - save_started, 3)
    detection_result["_calculation_source_ready"] = _calculation_source_receipt(usage_events)
    detection_result["_discovery_review_pages"] = _discovery_review_pages(usage_events)
    preview_future = None
    if detection_result["detected_objects"]:
        preview_future = _PREVIEW_EXECUTOR.submit(
            create_detection_previews,
            client=client, company_id=company_id, run_id=run_id,
            file_name=file_name, file_bytes=file_bytes,
            objects=deepcopy(detection_result["detected_objects"]),
            ocr_package=deepcopy(ocr_package), page_images=page_images,
        )
    if locked_objects is not None:
        naming_future = _NAMING_EXECUTOR.submit(
            model_calls.inherit(_run_deferred_naming),
            client=client,
            detected_objects=deepcopy(detection_result["detected_objects"]),
            locked_objects=locked_objects,
            company_id=company_id,
            run_id=run_id,
            file_name=file_name,
            file_bytes=file_bytes,
            annotated_visual_pages_by_number=deepcopy(naming_annotated_pages)
            if isinstance(naming_annotated_pages, dict) else None,
            object_source_crops_by_id=deepcopy(naming_source_crops)
            if isinstance(naming_source_crops, dict) else None,
            provisional_project_name=str(detection_result["rfq_run"].get("project_name") or ""),
        )
    document_identity_future = _NAMING_EXECUTOR.submit(
        model_calls.inherit(_run_deferred_document_identity),
        client=client,
        company_id=company_id,
        run_id=run_id,
        file_name=file_name,
        ocr_package=deepcopy(ocr_package),
        page_images=page_images, file_bytes=file_bytes,
        naming_future=naming_future,
        detected_objects=deepcopy(detection_result["detected_objects"]),
    )

    ocr_seconds = float(ocr_package.get("processing_seconds") or 0)
    render_seconds = float(page_image_diagnostics.get("render_seconds") or 0)
    rendered_page_dpi = int(
        page_image_diagnostics.get("requested_dpi")
        or page_image_diagnostics.get("dpi")
        or DEFAULT_PAGE_IMAGE_DPI
    )
    document_route = (
        f"jpeg_pages_{rendered_page_dpi}dpi_haiku_4_5"
        if use_page_images else "inline_base64"
    )
    cycle_finished_at = datetime.now(UTC).isoformat()
    total_seconds = round(time.perf_counter() - cycle_started, 3)
    cycle_event = _runtime_event(
        agent_name="orchestration",
        operation="rfq_processing_cycle",
        company_id=company_id,
        run_id=run_id,
        file_name=file_name,
        model="deterministic",
        prompt_version="rfq_processing_deferred_naming",
        started_at=cycle_started_at,
        finished_at=cycle_finished_at,
        duration_seconds=total_seconds,
        raw_usage={
            "ocr_seconds": ocr_seconds,
            "render_seconds": render_seconds,
            "document_route": document_route,
            "source_bytes": len(file_bytes),
            "estimated_inline_pdf_bytes": estimated_inline_pdf_bytes(file_bytes),
            # Normal PDFs obtain their pages from OCR, while JPEG-origin files
            # use rendered-page diagnostics. Persist the actual count for both
            # so the next file can use a compatible historical F forecast.
            "page_count": int(
                page_count
                or page_image_diagnostics.get("page_count")
                or 0
            ),
            "detection_seconds": detection_seconds,
            "naming_seconds": naming_seconds,
            "naming_deferred": naming_future is not None,
            "document_identity_deferred": document_identity_future is not None,
            "preview_deferred": preview_future is not None,
            "object_lock_log": _object_lock_log(detection_result["detected_objects"]),
            "stage_aware_progress_plan_input": progress_plan_input,
            "v6_43_processing_stage_ledger": finalize_stage_ledger(),
            "load_samples": {**load_samples, "saved": _runtime_load()},
            "detection_preview_render_seconds": preview_render_seconds,
            "detection_audit_save_seconds": audit_seconds,
            "detection_result_save_seconds": result_save_seconds,
        },
    )
    ocr_event = _runtime_event(
        agent_name="ocr",
        operation="document_ocr",
        company_id=company_id,
        run_id=run_id,
        file_name=file_name,
        model=str(ocr_package.get("model") or "unknown"),
        prompt_version=str(ocr_package.get("contract_version") or "ocr_v2"),
        started_at=str(ocr_package.get("started_at") or cycle_started_at),
        finished_at=str(ocr_package.get("finished_at") or cycle_finished_at),
        duration_seconds=ocr_seconds,
        raw_usage=_ocr_storage_usage(ocr_package, detection_context=detection_context),
        status="failed" if ocr_package.get("status") == "failed" or (
            (not (ocr_package.get('primary_ocr') or {}).get('ready_to_save'))) else "succeeded",
    )
    ocr_cost = _usage_cost_total([ocr_event])
    tc1 = round((detection_token_cost or 0) + (ocr_cost or 0), 6)
    ocr_event_id = None
    receipt = {"status": "pending", "estimated_cost_usd": ocr_event.get("total_cost_usd"),
               "page_count": len(ocr_package.get("pages") or [])}
    cycle_event["raw_usage"]["primary_ocr_persistence"] = receipt
    from use_cases.ocr_archive import archive_usage
    receipt["ocr_timings"] = ocr_package.get("timings", {})
    save_started = time.perf_counter()
    try:
        archived = archive_usage(client, ocr_event, receipt, store=_save_original)
        ledger_start = time.perf_counter()
        try:
            ocr_event_id = insert_agent_usage_event_returning_id(client, archived)
        finally:
            receipt["ledger_seconds"] = round(time.perf_counter() - ledger_start, 4)
    except Exception as exc:
        receipt.update(status="failed", error_type=type(exc).__name__,
                       code=str(getattr(exc, "code", ""))[:80])
        print(f"[Estimation] OCR handoff failed run={run_id} stage={receipt['stage']} "
              f"error={receipt['error_type']} code={receipt['code']}")
    else:
        receipt["status"] = "saved" if ocr_event_id else "missing_id"
        if ocr_event_id:
            receipt["stage"] = "complete"
    receipt["save_seconds"] = round(time.perf_counter()-save_started, 4)
    from agents.detection_coverage import saved_coverage
    primary = ocr_package.get("primary_ocr",{"pages":[],"ready_to_save":False})
    cycle_event["raw_usage"]["primary_ocr"] = saved_coverage(primary, receipt["status"]=="saved")
    original = None
    original_wait_started = time.perf_counter()
    try:
        original = original_future.result()
    except Exception as exc:
        print(f"[Estimation Original] Could not store source: {exc}")
    cycle_event["raw_usage"]["original_storage"] = "saved" if original is not None else "failed"
    if original is not None:
        # The private source already exists in Storage. Its immutable identity
        # belongs in the processing ledger so File Review can restore it after
        # a browser refresh without duplicating document bytes.
        original_metadata = stored_original_metadata(original)
        cycle_event["raw_usage"]["estimation_original"] = original_metadata
        # This small durable link must exist before File Review is shown. The
        # larger cycle event is intentionally deferred, which otherwise leaves
        # a refresh-sized window with a stored source but no recoverable owner.
        source_event = _runtime_event(
            agent_name="orchestration",
            operation="rfq_source_original",
            company_id=company_id,
            run_id=run_id,
            file_name=file_name,
            model="deterministic",
            prompt_version="rfq_source_reference_v1",
            started_at=cycle_started_at,
            finished_at=datetime.now(UTC).isoformat(),
            duration_seconds=0,
            raw_usage={"estimation_original": original_metadata},
        )
        try:
            insert_agent_usage_event(client, source_event)
        except Exception as exc:
            print(f"[Estimation Original] Could not persist source reference: {exc}")
    cycle_event["raw_usage"]["post_cycle_estimation_original_wait_seconds"] = round(
        time.perf_counter() - original_wait_started,
        3,
    )
    _DIAGNOSTICS_EXECUTOR.submit(
        _persist_rfq_diagnostics,
        client=client,
        cycle_event=cycle_event,
    )

    return {
        "run_id": run_id,
        "detection_result": detection_result,
        "ocr_package": ocr_package,
        "ocr_event_id": ocr_event_id,
        "original": original,
        "naming_future": naming_future,
        "document_identity_future": document_identity_future,
        "preview_future": preview_future,
        "timings": {
            "ocr_seconds": ocr_seconds,
            "preview_render_seconds": preview_render_seconds,
            "audit_save_seconds": audit_seconds,
            "result_save_seconds": result_save_seconds,
            "render_seconds": render_seconds,
            "document_route": document_route,
            "detection_seconds": detection_seconds,
            "naming_seconds": naming_seconds,
            # Backwards-compatible alias. TC1 covers every completed
            # Detection request, including page-priced OCR.
            "token_cost": tc1,
            "detection_cost": tc1,
            "naming_status": "pending" if naming_future is not None else "not_started",
            "total_seconds": total_seconds,
        },
    }


def load_file_review_data(run_id: str) -> dict[str, Any]:
    """Load persisted detection data and adapt it for the File Review renderer."""
    client = get_supabase_client()
    from state.company_auth import company_auth_enabled
    if company_auth_enabled():
        assert_run_owned(client, run_id, get_company_id())
    # Ownership must be accepted before these independent projections start.
    # Retain all usage events: timing/cost accounting needs more than the cycle.
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="file-review-read") as executor:
        run_future = executor.submit(read_with_retry, lambda: fetch_rfq_run(client, run_id))
        objects_future = executor.submit(read_with_retry, lambda: fetch_rfq_detected_objects(client, run_id))
        usage_future = executor.submit(read_with_retry, lambda: fetch_agent_usage_events(client, run_id))
        run_df, objects_df, usage_df = run_future.result(), objects_future.result(), usage_future.result()

    if run_df.empty:
        raise RuntimeError(f"RFQ run not found in Supabase: {run_id}")

    run = run_df.iloc[0].to_dict()
    objects = [row.to_dict() for _, row in objects_df.iterrows()]
    restored = not usage_df.empty and "operation" in usage_df and bool((usage_df["operation"]=="project_version_restore").any())
    timings = _latest_runtime_timings(usage_df)
    if restored:
        # Restored drafts have restore/source receipts, not an OCR cycle.
        # Historical processing timings are optional for this persisted path.
        timings = {**(timings or {}), "naming_seconds":0, "preview_seconds":0}

    return {
        "run": _normalize_run(run),
        "objects": [_normalize_object(item) for item in objects],
        "timings": timings,
        "source": _persisted_estimation_original(usage_df),
        "discovery_review_pages": _discovery_review_pages(usage_df.to_dict("records")),
        "calculation_source_ready": _calculation_source_receipt(usage_df.to_dict("records"))
        if not restored else None,
    }


def _discovery_review_pages(events):
    from agents.detection_page_receipts import review_pages
    return sorted({page for e in events if e.get("operation") == "rfq_detection_visual_registry"
                   for page in review_pages(e.get("raw_usage"))})


def _calculation_source_receipt(usage_events: Iterable[dict[str, Any]]) -> bool | None:
    """Use the same published Registry evidence prerequisite as Parts Check."""
    # Page-level review flags remain diagnostic. Use only a published registry
    # with actual views to establish readiness for the detected objects.
    known_detection = False
    for event in usage_events:
        operation = str(event.get("operation") or "")
        if operation.startswith("rfq_detection_"):
            known_detection = True
        if operation == "rfq_detection_visual_registry":
            raw_usage = event.get("raw_usage")
            if (event.get("status") == "succeeded"
                    and isinstance(raw_usage, dict)
                    and (raw_usage.get("view_evidence_packages") or raw_usage.get("file_review_has_views") is True)):
                return True
    return False if known_detection else None


def _persisted_estimation_original(usage_df: pd.DataFrame) -> dict[str, object] | None:
    """Return the newest valid private-original identity for a reviewed RFQ."""
    if usage_df.empty:
        return None
    cycle_rows = usage_df[
        usage_df.get("operation", pd.Series(dtype=str)).isin(
            {"rfq_processing_cycle", "rfq_source_original"}
        )
    ]
    for _, row in cycle_rows.iloc[::-1].iterrows():
        raw_usage = row.get("raw_usage")
        if isinstance(raw_usage, str):
            try:
                raw_usage = json.loads(raw_usage)
            except (TypeError, ValueError):
                raw_usage = {}
        if not isinstance(raw_usage, dict):
            continue
        source = raw_usage.get("estimation_original")
        if not isinstance(source, dict):
            continue
        try:
            size_bytes = int(source.get("size_bytes") or 0)
        except (TypeError, ValueError):
            continue
        storage_ref = str(source.get("storage_ref") or "")
        content_sha256 = str(source.get("content_sha256") or "")
        if (
            storage_ref.startswith("storage://rfq-estimation-originals/")
            and len(content_sha256) == 64
            and size_bytes > 0
        ):
            return {
                "storage_ref": storage_ref,
                "content_sha256": content_sha256,
                "mime_type": str(source.get("mime_type") or "application/octet-stream"),
                "size_bytes": size_bytes,
            }
    return None


def record_file_review_first_render(
    *,
    company_id: str,
    run_id: str,
    file_name: str,
    processing_to_render_seconds: float,
) -> None:
    """Record the first server-side File Review render without delaying it."""
    event = _runtime_event(
        agent_name="orchestration",
        operation="file_review_first_render",
        company_id=company_id,
        run_id=run_id,
        file_name=file_name,
        model="deterministic",
        prompt_version="file_review_handoff_timing_v1",
        started_at=datetime.now(UTC).isoformat(),
        finished_at=datetime.now(UTC).isoformat(),
        duration_seconds=round(processing_to_render_seconds, 3),
        raw_usage={
            "processing_to_file_review_first_render_seconds": round(
                processing_to_render_seconds,
                3,
            ),
        },
    )
    _DIAGNOSTICS_EXECUTOR.submit(_persist_runtime_event, event)


def load_file_review_naming_publication(run_id: str, *, client=None, company_id=None) -> dict[str, Any]:
    """Read the durable deferred-Naming result without reloading File Review.

    The Naming worker saves object names before it writes its terminal ledger
    entry.  A terminal event therefore makes the narrow name query safe and
    avoids invalidating the Detection result or the preview cache.
    """
    client = client if client is not None else get_supabase_client()
    from state.company_auth import company_auth_enabled
    if company_auth_enabled():
        assert_run_owned(client, run_id, company_id if company_id is not None else get_company_id())

    event = fetch_deferred_naming_status(client, run_id)
    if not event:
        return {"status": "pending"}

    status = str(event.get("status") or "failed")
    raw_usage = event.get("raw_usage") or {}
    if isinstance(raw_usage, str):
        try:
            raw_usage = json.loads(raw_usage)
        except (TypeError, ValueError):
            raw_usage = {}
    try:
        duration_seconds = float(
            event.get("duration_seconds")
            or (raw_usage.get("duration_seconds") if isinstance(raw_usage, dict) else 0)
            or 0
        )
    except (TypeError, ValueError):
        duration_seconds = 0.0
    if status != "succeeded":
        return {
            "status": "failed",
            "naming_seconds": duration_seconds,
            "error": str(raw_usage.get("error") or "Naming did not complete."),
        }

    names = {
        str(row.get("object_id") or ""): str(row.get("object_name") or "")
        for row in fetch_rfq_detected_object_names(client, run_id)
        if str(row.get("object_id") or "")
    }
    token_cost = _usage_cost_total([{
        "status": status,
        "total_cost_usd": event.get("total_cost_usd"),
    }])
    return {
        "status": "succeeded",
        "names": names,
        "naming_seconds": duration_seconds,
        "token_cost": token_cost,
    }


def load_file_review_document_identity_publication(run_id: str, *, client=None, company_id=None) -> dict[str, Any]:
    """Read the terminal document-identity result for the live review card."""
    client = client if client is not None else get_supabase_client()
    from state.company_auth import company_auth_enabled
    if company_auth_enabled():
        assert_run_owned(client, run_id, company_id if company_id is not None else get_company_id())

    event = fetch_deferred_document_identity_status(client, run_id)
    if not event:
        return {"status": "pending"}
    status = str(event.get("status") or "failed")
    if status != "succeeded":
        raw_usage = event.get("raw_usage") or {}
        if isinstance(raw_usage, str):
            try:
                raw_usage = json.loads(raw_usage)
            except (TypeError, ValueError):
                raw_usage = {}
        return {
            "status": "failed",
            "error": str(raw_usage.get("error") or "Document identity did not complete."),
        }

    run_df = fetch_rfq_run(client, run_id)
    if run_df.empty:
        return {"status": "failed", "error": "RFQ run was not found."}
    run = _normalize_run(run_df.iloc[0].to_dict())
    return {
        "status": "succeeded",
        "metadata": {
            field: str(run.get(field) or "unknown")
            for field in ("project_name", "partner", "client")
        },
    }


def load_file_review_preview_publication(run_id: str) -> dict[str, Any]:
    """Read the durable terminal Preview result without reloading File Review."""
    client = get_supabase_client()
    from state.company_auth import company_auth_enabled
    if company_auth_enabled():
        assert_run_owned(client, run_id, get_company_id())

    event = fetch_deferred_preview_status(client, run_id)
    if not event:
        return {"status": "pending"}

    raw_usage = event.get("raw_usage") or {}
    if isinstance(raw_usage, str):
        try:
            raw_usage = json.loads(raw_usage)
        except (TypeError, ValueError):
            raw_usage = {}
    try:
        duration_seconds = float(
            event.get("duration_seconds")
            or (raw_usage.get("duration_seconds") if isinstance(raw_usage, dict) else 0)
            or 0
        )
    except (TypeError, ValueError):
        duration_seconds = 0.0
    return {
        "status": str(event.get("status") or "failed"),
        "preview_seconds": duration_seconds,
    }


def build_file_review_data(
    detection_result: dict[str, Any],
    *,
    timings: dict[str, Any] | None = None,
    original: Any = None,
) -> dict[str, Any]:
    """Adapt the just-persisted Detection result for first File Review render.

    Processing already owns this validated payload. Reusing it avoids an
    immediate ownership lookup plus three sequential reads of the same run.
    Later renders and restored sessions continue to use load_file_review_data().
    """
    run = detection_result.get("rfq_run") or {}
    objects = detection_result.get("detected_objects") or []
    return {
        "run": _normalize_run(run if isinstance(run, dict) else {}),
        "objects": [
            _normalize_object(item)
            for item in objects
            if isinstance(item, dict)
        ],
        "timings": dict(timings or {}),
        "source": stored_original_metadata(original) if original is not None else None,
        "calculation_source_ready": detection_result.get("_calculation_source_ready"),
        "discovery_review_pages": detection_result.get("_discovery_review_pages", []),
    }


def _latest_runtime_timings(usage_df: pd.DataFrame) -> dict[str, float] | None:
    if usage_df.empty:
        return None

    cycle_rows = usage_df[
        usage_df.get("operation", pd.Series(dtype=str)) == "rfq_processing_cycle"
    ]
    if cycle_rows.empty:
        return None

    row = cycle_rows.iloc[-1].to_dict()
    raw_usage = row.get("raw_usage")
    if isinstance(raw_usage, str):
        try:
            import json

            raw_usage = json.loads(raw_usage)
        except (TypeError, ValueError):
            raw_usage = {}
    if not isinstance(raw_usage, dict):
        raw_usage = {}

    total_seconds = row.get("duration_seconds")
    if total_seconds is None or pd.isna(total_seconds):
        total_seconds = raw_usage.get("duration_seconds", 0)

    naming_rows = usage_df[
        usage_df.get("operation", pd.Series(dtype=str)) == "locked_object_naming_deferred"
    ]
    naming_seconds = float(raw_usage.get("naming_seconds") or 0)
    if not naming_rows.empty:
        naming_row = naming_rows.iloc[-1]
        if str(naming_row.get("status") or "") == "succeeded":
            candidate = naming_row.get("duration_seconds")
            if candidate is None or pd.isna(candidate):
                naming_usage = naming_row.get("raw_usage") or {}
                if isinstance(naming_usage, str):
                    try:
                        naming_usage = json.loads(naming_usage)
                    except (TypeError, ValueError):
                        naming_usage = {}
                if isinstance(naming_usage, dict):
                    candidate = naming_usage.get("duration_seconds")
            if candidate is not None and not pd.isna(candidate):
                naming_seconds = float(candidate)

    usage_events = [row.to_dict() for _, row in usage_df.iterrows()]
    def is_naming_event(event: dict[str, Any]) -> bool:
        return (
            str(event.get("agent_name") or "") == "naming"
            or str(event.get("operation") or "") == "locked_object_naming_deferred"
        )

    detection_events = [event for event in usage_events if not is_naming_event(event)]
    detection_cost = _usage_cost_total(detection_events)
    naming_cost = _usage_cost_total([event for event in usage_events if is_naming_event(event)])
    naming_status = "pending"
    if not naming_rows.empty:
        naming_status = str(naming_rows.iloc[-1].get("status") or "failed")
    elif not bool(raw_usage.get("naming_deferred")):
        naming_status = "not_started"
    full_cost = None
    if naming_status == "succeeded" and detection_cost is not None:
        full_cost = round(detection_cost + (naming_cost or 0), 6)

    return {
        "ocr_seconds": float(raw_usage.get("ocr_seconds") or 0),
        "detection_seconds": float(raw_usage.get("detection_seconds") or 0),
        "naming_seconds": naming_seconds,
        "token_cost": detection_cost,
        "detection_cost": detection_cost,
        "full_cost": full_cost,
        "naming_status": naming_status,
        "total_seconds": float(total_seconds or 0),
    }


class FileReviewNameConflict(RuntimeError):
    """A stale File Review card attempted to replace a newer object name."""

    def __init__(self, current_name: str) -> None:
        self.current_name = current_name
        super().__init__("Object name changed while File Review was open.")


def _current_object_name(client: Any, *, run_id: str, object_id: str) -> str:
    """Read the authoritative name after a failed compare-and-set update."""
    for row in fetch_rfq_detected_object_names(client, run_id):
        if str(row.get("object_id") or "") == object_id:
            return str(row.get("object_name") or "")
    return ""


def _queue_object_name_write_audit(
    *,
    company_id: str,
    run_id: str,
    object_id: str,
    expected_name: str | None,
    requested_name: str,
    write_source: str,
) -> None:
    """Durably identify a post-Detection object-name writer without blocking it."""
    event = _runtime_event(
        agent_name="orchestration",
        operation="rfq_object_name_write",
        company_id=company_id,
        run_id=run_id,
        file_name="",
        model="deterministic",
        prompt_version="object_name_write_provenance_v1",
        started_at=datetime.now(UTC).isoformat(),
        finished_at=datetime.now(UTC).isoformat(),
        duration_seconds=0.0,
        raw_usage={
            "write_source": write_source,
            "expected_name": expected_name,
            "requested_name": requested_name,
        },
    )
    event["object_id"] = object_id
    event["object_name"] = requested_name
    _DIAGNOSTICS_EXECUTOR.submit(_persist_runtime_event, event)


def apply_file_review_edits(
    *,
    run_id: str,
    object_edits: dict[str, dict[str, Any]],
    company_id: str | None = None,
) -> set[str]:
    """Save File Review object edits and return object ids ignored for estimation."""
    client = get_supabase_client()
    from state.company_auth import company_auth_enabled
    if company_auth_enabled():
        if not company_id:
            raise PermissionError("Company ID is required for background RFQ edits.")
        assert_run_owned(client, run_id, company_id)
    ignored_object_ids: set[str] = set()

    for object_id, edit in object_edits.items():
        if edit.get("ignored"):
            ignored_object_ids.add(str(object_id))

        object_name = str(edit.get("name") or "").strip()
        quantity = _parse_quantity(edit.get("quantity"))

        # Name commits happen immediately in File Review. Continue is only a
        # guarded fallback: it may save a still-pending manual edit, but it
        # must never let a stale placeholder overwrite deferred Naming.
        if object_name and "expected_name" not in edit:
            raise RuntimeError("File Review name edit is missing its observed value.")
        if object_name and object_name != str(edit.get("expected_name") or "").strip():
            expected_name = str(edit.get("expected_name") or "").strip()
            if not rename_file_review_object_if_unchanged(
                client,
                company_id=str(company_id or get_company_id()),
                run_id=run_id,
                object_id=str(object_id),
                expected_name=expected_name,
                object_name=object_name,
            ):
                current = _current_object_name(client, run_id=run_id, object_id=str(object_id))
                if current != object_name:
                    raise FileReviewNameConflict(current)
            _queue_object_name_write_audit(
                company_id=str(company_id or get_company_id()),
                run_id=run_id,
                object_id=str(object_id),
                expected_name=expected_name,
                requested_name=object_name,
                write_source="file_review_continue",
            )

        values: dict[str, Any] = {}
        if quantity is not None:
            values["quantity"] = quantity

        if values:
            update_rfq_detected_object(
                client,
                run_id=run_id,
                object_id=str(object_id),
                values=values,
            )

    return ignored_object_ids


_FILE_REVIEW_RUN_FIELDS = {
    "project_name": "project_name",
    "partner": "design_partner",
    "client": "client",
}


def save_file_review_run_metadata(
    *,
    run_id: str,
    values: dict[str, Any],
    company_id: str | None = None,
) -> dict[str, str]:
    """Persist editable File Review project metadata without creating catalogs."""
    normalized: dict[str, str] = {}
    update_values: dict[str, str] = {}
    for field, column in _FILE_REVIEW_RUN_FIELDS.items():
        if field not in values:
            continue
        value = str(values.get(field) or "").strip()
        if not value:
            raise ValueError(f"{field.replace('_', ' ').title()} cannot be empty.")
        if len(value) > 240:
            raise ValueError(f"{field.replace('_', ' ').title()} is too long.")
        normalized[field] = value
        update_values[column] = value

    if not update_values:
        raise ValueError("No editable File Review metadata was provided.")

    client = get_supabase_client()
    from state.company_auth import company_auth_enabled
    if company_auth_enabled():
        owner_company_id = company_id or get_company_id()
        if not owner_company_id:
            raise PermissionError("Company ID is required for RFQ metadata edits.")
        assert_run_owned(client, str(run_id), str(owner_company_id))

    update_rfq_run(client, run_id=str(run_id), values=update_values)
    return normalized


def submit_file_review_name_writes(*, company_id, run_id, object_edits, previous=None):
    """One event-triggered name-only batch, using the existing RFQ executor.

    No model call, estimate shell, recalculation or UI-thread IO. Successive
    accepted edits of the same working run wait only on their own prior batch.
    Project harvests completion through its existing scoped refresh fragment.
    """
    edits = {str(oid): dict(edit) for oid, edit in object_edits.items()}
    def persist():
        client = get_supabase_client()
        assert_run_owned(client, run_id, company_id)
        if previous is not None:
            prior = previous.result()
            if prior.get("status") == "succeeded":
                for oid, edit in edits.items():
                    if edit.get("expected_name") == (prior.get("expected_names") or {}).get(oid):
                        edit["expected_name"] = (prior.get("names") or {}).get(oid, edit["expected_name"])
        expected = {oid: edit["expected_name"] for oid, edit in edits.items()}
        try:
            apply_file_review_edits(run_id=run_id, company_id=company_id, object_edits=edits)
        except Exception as exc:
            # Read authoritative names after a possibly accepted/partially accepted
            # write. Never pretend a timed-out response proves a rollback.
            try:
                names = {str(r["object_id"]): str(r["object_name"])
                         for r in fetch_rfq_detected_object_names(client, run_id)}
            except Exception:
                names = {}
            return {"status": "failed", "error": str(exc), "names": names, "expected_names": expected}
        return {"status": "succeeded", "names": {oid: edit["name"] for oid, edit in edits.items()},
                "expected_names": expected}
    return _NAMING_EXECUTOR.submit(persist)


def save_file_review_object_name(
    *,
    run_id: str,
    object_id: str,
    object_name: str,
    expected_name: str | None = None,
) -> str:
    """Persist one File Review name without replacing a newer result.

    The optional legacy path is retained for non-File-Review callers created
    before compare-and-set support. Current File Review always supplies its
    observed value and therefore uses the guarded path below.
    """
    normalized_name = str(object_name or "").strip()
    if not normalized_name:
        raise ValueError("Object name cannot be empty.")

    client = get_supabase_client()
    from state.company_auth import company_auth_enabled
    if company_auth_enabled():
        assert_run_owned(client, str(run_id), get_company_id())
    if expected_name is None:
        update_rfq_detected_object(
            client,
            run_id=str(run_id),
            object_id=str(object_id),
            values={"object_name": normalized_name},
        )
        _queue_object_name_write_audit(
            company_id=get_company_id(),
            run_id=str(run_id),
            object_id=str(object_id),
            expected_name=None,
            requested_name=normalized_name,
            write_source="file_review_legacy_direct",
        )
        return normalized_name

    if not rename_file_review_object_if_unchanged(
        client,
        company_id=str(get_company_id()),
        run_id=str(run_id),
        object_id=str(object_id),
        expected_name=str(expected_name or "").strip(),
        object_name=normalized_name,
    ):
        raise FileReviewNameConflict(
            _current_object_name(client, run_id=str(run_id), object_id=str(object_id)),
        )
    _queue_object_name_write_audit(
        company_id=get_company_id(),
        run_id=str(run_id),
        object_id=str(object_id),
        expected_name=str(expected_name or "").strip(),
        requested_name=normalized_name,
        write_source="file_review_inline",
    )
    return normalized_name


def _normalize_run(run: dict[str, Any]) -> dict[str, Any]:
    """Convert the Supabase RFQ row to the compact UI contract."""
    partner = run.get("design_partner")
    if partner is None or partner == "":
        partner = run.get("client_or_design_partner")
    notes = run.get("file_quality_notes")
    return {
        "project_name": run.get("project_name"),
        "partner": partner,
        "client": run.get("client"),
        "file_quality": run.get("file_quality_label"),
        "detection_coverage_warning": (
            notes if isinstance(notes, str) and notes.startswith(DETECTION_COVERAGE_WARNING_PREFIX)
            else None
        ),
        "file_name": run.get("file_name"),
        "pages_detected": run.get("pages_detected"),
        "source_type": run.get("source_type"),
        "author": run.get("author"),
        "document_date": run.get("document_date"),
        "language": run.get("language"),
        "file_quality_confidence": _percent(run.get("file_quality_confidence")),
        "run_id": run.get("run_id"),
        "status": run.get("status"),
    }


def _normalize_object(item: dict[str, Any]) -> dict[str, Any]:
    """Convert one Supabase detected object row to the File Review card contract."""
    normalized = {
        "object_id": item.get("object_id"),
        "name": item.get("object_name"),
        "quantity": _clean_number(item.get("quantity")),
        "review_required": bool(item.get("review_required")),
    }
    preview_ref = _preview_ref(item)
    if preview_ref:
        normalized["preview_ref"] = preview_ref
    elif any(
        isinstance(ref, dict) and isinstance(ref.get("presentation_preview_bbox"), dict)
        for ref in item.get("evidence_page_refs") or []
    ):
        normalized["preview_pending"] = True
    return normalized


def _preview_ref(item: dict[str, Any]) -> str | None:
    return saved_presentation_preview_ref(item)


def _split_notes(value: Any) -> list[str]:
    """Normalize agent note strings into bullet-list items for UI rendering."""
    if value is None or _is_missing(value):
        return []

    if isinstance(value, str):
        normalized = value.replace("\n", ";")
        normalized = re.sub(r"(?<=[.!?])\s+(?=[A-ZА-Я])", ";", normalized)
        parts = normalized.split(";")
        return _normalize_note_items(parts)

    if isinstance(value, Iterable) and not isinstance(value, (bytes, bytearray, dict)):
        return _normalize_note_items(str(item) for item in value)

    return _normalize_note_items([str(value)])


def _normalize_note_items(values: Iterable[str]) -> list[str]:
    items = []
    for value in values:
        item = _normalize_note_item(value)
        if item:
            items.append(item)
    return items


def _normalize_note_item(value: str) -> str:
    """Apply File Review bullet copy style."""
    item = value.strip(" -•")
    while item.endswith("."):
        item = item[:-1].rstrip()
    if not item:
        return ""
    return item[0].lower() + item[1:]


def _format_dimensions(dimensions: dict[str, Any]) -> str:
    raw_text = dimensions.get("raw_text")
    if raw_text and not _is_missing(raw_text):
        return str(raw_text)

    unit = dimensions.get("unit") or "mm"
    parts = []
    labels = [
        ("W", dimensions.get("width")),
        ("D", dimensions.get("depth")),
        ("H", dimensions.get("height")),
    ]
    for label, value in labels:
        if value and not _is_missing(value):
            parts.append(f"{label} {_clean_number(value)}")

    if not parts:
        return "—"

    return " × ".join(parts) + f" {unit}"


def _percent(value: Any) -> str:
    if value is None or _is_missing(value):
        return "—"
    return f"{_clean_number(value)}%"


def _clean_number(value: Any) -> str:
    if value is None or _is_missing(value):
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return str(int(number))
    return str(number)


def _parse_quantity(value: Any) -> float | None:
    """Parse user-entered quantity without failing the whole review save."""
    if value is None or _is_missing(value):
        return None
    try:
        text = str(value).strip().replace(",", ".")
        if not text:
            return None
        return float(text)
    except (TypeError, ValueError):
        return None


def _is_missing(value: Any) -> bool:
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False
