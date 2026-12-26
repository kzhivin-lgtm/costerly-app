"""Forecast File Review arrival without changing RFQ processing work."""

from __future__ import annotations

import json
import math
from statistics import median
from typing import Any


def processing_page_bucket(page_count: int | None) -> str:
    if not isinstance(page_count, int) or isinstance(page_count, bool) or page_count < 1:
        return "unknown"
    if page_count <= 2:
        return "1-2"
    if page_count <= 6:
        return "3-6"
    if page_count <= 12:
        return "7-12"
    if page_count <= 20:
        return "13-20"
    return "21+"


def fallback_file_review_seconds(page_count: int | None) -> float:
    """Conservative cold-start forecast, superseded by same-company history."""
    return {
        "1-2": 40.0,
        "3-6": 60.0,
        "7-12": 90.0,
        "13-20": 150.0,
        "21+": 360.0,
        "unknown": 90.0,
    }[processing_page_bucket(page_count)]


def minimum_history_observations(page_count: int | None) -> int:
    """Return the evidence threshold for a timing forecast.

    A 21+ page run is unusually expensive to repeat merely to collect a third
    timing sample.  Two close, same-company runs are enough to replace the
    deliberately pessimistic cold-start figure; smaller files retain three.
    """
    return 2 if processing_page_bucket(page_count) == "21+" else 3


def _raw_usage(row: dict[str, Any]) -> dict[str, Any]:
    value = row.get("raw_usage") if isinstance(row, dict) else None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            value = None
    return value if isinstance(value, dict) else {}


def _duration(row: dict[str, Any]) -> float | None:
    try:
        value = float(row.get("duration_seconds"))
    except (AttributeError, TypeError, ValueError):
        value = None
    if value is None or value <= 0:
        try:
            value = float(_raw_usage(row).get("duration_seconds"))
        except (TypeError, ValueError):
            return None
    return value if value > 0 else None


def _cycle_page_count(row: dict[str, Any]) -> int | None:
    """Read the real page count from current or pre-V6.51 cycle telemetry."""
    raw = _raw_usage(row)
    direct = raw.get("page_count")
    if isinstance(direct, int) and not isinstance(direct, bool) and direct > 0:
        return direct
    # V6.47-V6.50 wrote page_count=0 for normal OCR PDFs, but their exact
    # post-Fusion plan already contains the real OCR page count. Reuse those
    # completed cycles instead of discarding valuable observed timing.
    plan = raw.get("stage_aware_progress_plan_input")
    planned = plan.get("page_count") if isinstance(plan, dict) else None
    return (
        planned
        if isinstance(planned, int) and not isinstance(planned, bool) and planned > 0
        else None
    )


def estimate_file_review_seconds(
    history: list[dict[str, Any]], *, page_count: int | None,
) -> dict[str, Any]:
    """Estimate to first File Review from successful same-company cycles.

    A page bucket normally needs three observations before it supersedes the
    conservative cold-start forecast.  The 21+ bucket needs two because each
    observed run is materially costly. Median is intentionally used instead of
    a mean so a provider outage or retry-heavy run cannot dominate the bar.
    """
    bucket = processing_page_bucket(page_count)
    values: list[float] = []
    for row in history:
        if str(row.get("status") or "") != "succeeded":
            continue
        if processing_page_bucket(_cycle_page_count(row)) != bucket:
            continue
        duration = _duration(row)
        if duration is not None:
            values.append(duration)
    if len(values) >= minimum_history_observations(page_count):
        return {
            "seconds": round(float(median(values)), 1),
            "source": "same_company_page_bucket_median",
            "sample_size": len(values),
            "page_bucket": bucket,
        }
    return {
        "seconds": fallback_file_review_seconds(page_count),
        "source": "conservative_cold_start",
        "sample_size": len(values),
        "page_bucket": bucket,
    }


def progress_stage_id(label: str) -> str | None:
    """Identify actual receipts. A recovery is never a restart of batch one."""
    if label.startswith("Discovery layout recovery"):
        return "coverage"
    if label.startswith("Discovery batch "):
        try:
            n = int(label.split()[2])
            return f"discovery_{n}" if n > 0 else None
        except (IndexError, ValueError):
            return None
    return {
        "Discovery started": "discovery_1",
        "Island verification": "visual_check",
        "OCR rereading": "rereading",
        "Discovery coverage recovery": "coverage",
        "Conflict visual verification started": "visual_check",
        "Render role verification started": "role_check",
        "Membership review started": "membership_review",
        "Membership review retry 1": "membership_review",
        "Registry assembly started": "registry_assembly",
        "Focused membership pair review": "focus",
        "Same-sheet render matching started": "renders",
        "Detection Registry completed": "registry_done",
        "Saving results": "saving",
    }.get(label)


def _remaining_times(history, page_count, batch_count):
    """Median remaining seconds and work after each receipt, from existing company history."""
    samples = {}
    for row in history:
        if not isinstance(row, dict) or row.get("status") != "succeeded":
            continue
        raw = _raw_usage(row)
        shape = raw.get("stage_aware_progress_plan_input")
        batches = shape.get("discovery_batches_estimated_tokens") if isinstance(shape, dict) else None
        if (not isinstance(batches, list) or len(batches) != batch_count
                or processing_page_bucket(_cycle_page_count(row)) != processing_page_bucket(page_count)):
            continue
        ledger = raw.get("v6_43_processing_stage_ledger")
        if not isinstance(ledger, list) or not ledger:
            continue
        # Ledger ends at server completion. Reserve time for persistence and first paint.
        remaining = min(15., max(3., float(page_count or 1) * .6))
        receipts = {}
        for step in reversed(ledger):
            if not isinstance(step, dict) or not isinstance(step.get("label"), str):
                break
            seconds = step.get("duration_seconds")
            if not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds < 0:
                break
            key = progress_stage_id(step["label"])
            if key:
                receipts[key] = (remaining + seconds, remaining)
            remaining += seconds
        else:
            if "saving" in receipts:
                for key, timing in receipts.items():
                    samples.setdefault(key, []).append(timing)
    minimum = minimum_history_observations(page_count)
    return {key: [round(median(values), 2) for values in zip(*timings)]
            for key, timings in samples.items() if len(timings) >= minimum}


def build_stage_progress_plan(
    *,
    page_count: int | None,
    elapsed_seconds: float,
    plan_input: dict[str, Any],
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build one file-specific, immutable progress plan after Fusion.

    Historical receipt times steer one continuous clock. The work estimate
    also covers new document shapes that have no comparable history yet.
    """
    raw_batches = plan_input.get("discovery_batches_estimated_tokens")
    if not isinstance(raw_batches, list):
        raw_batches = []
    batch_tokens = [
        max(1, int(value))
        for value in raw_batches
        if isinstance(value, (int, float))
    ]
    if not batch_tokens:
        batch_tokens = [max(10_000, int(plan_input.get("full_estimated_input_tokens") or 10_000))]

    model = str(plan_input.get("registry_model") or "").lower()
    model_multiplier = 1.35 if "sonnet" in model else 1.0
    candidate_regions = max(0, int(plan_input.get("candidate_region_count") or 0))
    review_images = max(
        int(plan_input.get("review_image_estimate") or 0),
        int(plan_input.get("page_count") or page_count or 0),
    )

    # These are transparent cold-start work-unit estimates. Historical cycles
    # take precedence as soon as their sample is adequate. The cold path is
    # calibrated to a short real lap, rather than treating every one-page
    # document as a 40-second document before the first useful observation.
    discovery_seconds = [
        round(model_multiplier * max(9.0, 3.0 + tokens / 3_000.0), 1)
        for tokens in batch_tokens
    ]
    review_seconds = round(
        model_multiplier * max(7.0, 4.0 + review_images * 0.45), 1,
    )
    registry_seconds = round(max(3.0, 2.0 + candidate_regions * 0.04), 1)
    saving_seconds = 2.0
    # The File Review payload and first render follow Detection but are still
    # part of the lap the user sees. Keep that explicit in the plan instead of
    # allowing a finished Detection result to teleport the bar to 100%.
    handoff_seconds = 3.0
    observed_seconds = max(1.0, float(elapsed_seconds))
    unscaled_remaining = (
        sum(discovery_seconds)
        + review_seconds
        + registry_seconds
        + saving_seconds
        + handoff_seconds
    )
    historical_forecast = estimate_file_review_seconds(
        history or [], page_count=page_count,
    )
    historical_seconds = float(historical_forecast["seconds"])
    raw_shape_seconds = observed_seconds + unscaled_remaining
    # Exact batch shape distributes the remaining work. Once we have enough
    # same-page-bucket observations, their median is the estimate of the total
    # lap. The earlier `max()` made an intentionally rough token estimate
    # override real production history and could only make F worse.
    forecast_seconds = (
        max(observed_seconds + 10.0, historical_seconds)
        if historical_forecast["source"] == "same_company_page_bucket_median"
        else raw_shape_seconds
    )
    timing = _remaining_times(history or [], page_count, len(batch_tokens))
    if "discovery_1" in timing:
        forecast_seconds = observed_seconds + timing["discovery_1"][0]
    remaining_target = max(1.0, forecast_seconds - observed_seconds)
    scale = remaining_target / unscaled_remaining

    stages: list[dict[str, Any]] = [{
        "id": "pre_fusion",
        "label": "OCR and Fusion",
        "expected_seconds": round(observed_seconds, 1),
    }]
    for number, seconds in enumerate(discovery_seconds, start=1):
        stages.append({
            "id": f"discovery_{number}",
            "label": f"Discovery batch {number} of {len(discovery_seconds)}",
            "expected_seconds": round(seconds * scale, 1),
            "estimated_input_tokens": batch_tokens[number - 1],
        })
    stages.extend([
        {
            "id": "membership_review",
            "label": "Membership review",
            "expected_seconds": round(review_seconds * scale, 1),
        },
        {
            "id": "registry_assembly",
            "label": "Registry assembly",
            "expected_seconds": round(registry_seconds * scale, 1),
        },
        {
            "id": "saving",
            "label": "Saving results",
            "expected_seconds": round(saving_seconds * scale, 1),
        },
        {
            "id": "file_review_handoff",
            "label": "Preparing File Review",
            "expected_seconds": round(handoff_seconds * scale, 1),
        },
    ])
    return {
        "version": "stage_aware_progress_v1",
        "forecast_seconds": int(round(forecast_seconds)),
        "page_count": page_count,
        "plan_input": dict(plan_input),
        "stages": stages,
        "remaining": timing,
    }


def stage_progress_floor(plan: dict[str, Any] | None, stage_id: str | None) -> float:
    """Return the completed-stage floor without inventing current-stage work."""
    if not isinstance(plan, dict) or not stage_id:
        return 0.0
    stages = plan.get("stages")
    if not isinstance(stages, list):
        return 0.0
    total = sum(max(0.0, float(row.get("expected_seconds") or 0)) for row in stages)
    if total <= 0:
        return 0.0
    if stage_id in {"coverage", "visual_check", "rereading", "role_check"}:
        stage_id = "membership_review"
    if stage_id in {"focus", "renders"}:
        stage_id = "registry_assembly"
    if stage_id == "registry_done":
        stage_id = "saving"
    completed = 0.0
    for row in stages:
        if str(row.get("id") or "") == stage_id:
            break
        completed += max(0.0, float(row.get("expected_seconds") or 0))
    return max(0.0, min(0.985, completed / total))
