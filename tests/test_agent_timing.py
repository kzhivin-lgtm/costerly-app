from island_fixture import image
import copy
from inspect import getsource
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import anthropic
import httpx
import pandas as pd
import pytest

from agents.anthropic_adapter import (
    _apply_reference_root_suffixes,
    DetectionVisualRegistryValidationError,
    apply_benchmark_run_suffix,
    build_agent_usage_event,
    build_detection_ocr_context,
    build_detection_v5_review_page_context_images,
    build_detection_v5_registry_visual_sources,
    create_claude_message,
    create_claude_message_streamed,
    extract_detection_document_dimension_unit_profile,
    extract_detection_page_drawing_codes,
    finalize_detection_same_page_membership_queue,
    normalize_detection_identity_fields,
    run_anthropic_detection_visual_registry_agent,
)
from agents.ocr_adapter import normalize_mistral_ocr_response
from ui.processing_stage import processing_stage_html
from ui.processing_forecast import (
    build_stage_progress_plan,
    estimate_file_review_seconds,
    minimum_history_observations,
)
from ui.js_guards import (
    install_company_logo_picker_guard,
    install_upload_interaction_guards,
    signal_app_ready_to_embed,
)
from screens.processing import expected_file_review_seconds
from use_cases.rfq_processing import (
    _latest_runtime_timings,
    _normalize_run,
    _ocr_storage_usage,
    _run_deferred_naming,
    _run_optional_ocr,
    save_file_review_object_name,
    save_file_review_run_metadata,
)
from db.repositories import insert_agent_usage_events


class _Usage:
    input_tokens = 100
    output_tokens = 20


class _Response:
    stop_reason="end_turn"
    usage = _Usage()


def _visual_registry_payload(payload):
    """Upgrade legacy Registry fixtures to the V4.59 three-stage contract."""
    if not isinstance(payload, dict) or "visual_groups" not in payload:
        return payload
    groups = copy.deepcopy(payload["visual_groups"])
    non_object_kinds = {
        "floor_plan", "title_block", "title_page", "cover", "cover_page", "legend",
    }
    classifications = []
    for index, group in enumerate(groups, start=1):
        if not isinstance(group, dict):
            continue
        group.setdefault("bbox", {
            "top_left_x": index * 10,
            "top_left_y": 10,
            "bottom_right_x": index * 10 + 5,
            "bottom_right_y": 20,
        })
        group.setdefault("core_bbox", copy.deepcopy(group["bbox"]))
        is_document_context = group.get("representation_kind") in non_object_kinds
        evidence_class = group.pop(
            "evidence_class",
            "document_context" if is_document_context else "object_evidence",
        )
        classification_reason = group.pop(
            "classification_reason",
            "Generic page context is not object-specific Evidence."
            if is_document_context
            else "The depiction directly shows a fabricated object or its construction.",
        )
        classifications.append({
            "group_id": group["group_id"], "evidence_class": evidence_class,
            "classification_reason": classification_reason,
        })
    return {
        "visual_groups": groups,
        "classifications": classifications,
        "object_hypotheses": copy.deepcopy(payload.get("object_hypotheses", [])),
        "candidate_region_exceptions": copy.deepcopy(
            payload.get("candidate_region_exceptions", [])
        ),
        "semantic_facts": copy.deepcopy(payload.get("semantic_facts", [])),
        "document_scope": copy.deepcopy(payload.get("document_scope", {
            "classification": "ordinary_object_set",
            "root_group_ids": [],
            "witnesses": [],
        })),
    }


def _visual_registry_response_sequence(payload,*,pages=1):
    from island_fixture import card,sheet
    from agents.detection_page_fusion import valid
    from agents.island_inventory import contract,issue_ids
    proposal=_visual_registry_payload(payload)
    views=proposal["visual_groups"]
    grouped={}
    types=contract()[1]["$defs"]["island"]["properties"]["t"]["enum"]
    for v in views:
        k=v["representation_kind"]
        kind=k if k in types else {"title_page":"cover","plan":"top_view","presentation_render":"render"}.get(k,"front_elevation")
        if kind=="section" and any(v["group_id"] in h["group_ids"] for h in proposal["object_hypotheses"]):
            kind="side_elevation"
        grouped.setdefault(v["page_number"],[]).append(card(kind,b=valid(v["core_bbox"]),bbox=list(valid(v["bbox"]))))
    sheets=[sheet(*grouped.get(i,[]),p=i) for i in range(1,max(pages,max(grouped,default=1))+1)]
    ids=issue_ids(sheets)
    issued={}
    for key,u in ids.items():
        if u["role"]=="Product View" or u["t"]=="render":
            match=next(v for v in views if list(valid(v["core_bbox"]))==u["core_bbox"] and v["page_number"]==u["p"])
            issued[match["group_id"]]=key
    reply=json.dumps({"object_hypotheses":proposal["object_hypotheses"],"presentation_render_decisions":[]})
    for k,val in issued.items():
        reply=reply.replace(json.dumps(k),json.dumps(val)).replace("registry_view:"+k,val)
    return [json.dumps(dict(sheets={f"p{s['p']}":{k:v for k,v in s.items() if k!='p'} for s in sheets})),reply]


def test_document_dimension_unit_profile_requires_one_explicit_unit_across_document():
    profile = extract_detection_document_dimension_unit_profile({
        "pages": [
            {"page_number": 1, "blocks": [{"content": "H=260 ס\"מ; panel thickness 18 mm"}]},
            {"page_number": 2, "images": [{"image_annotation": {"text": "W=331 cm"}}]},
        ],
    }, source_facts=[])

    assert profile == {
        "unit": "cm",
        "status": "one_explicit_document_unit",
        "evidence_pages": [1, 2],
    }

    conflicting_profile = extract_detection_document_dimension_unit_profile({
        "pages": [
            {"page_number": 1, "blocks": [{"content": "H=260 cm"}]},
            {"page_number": 2, "blocks": [{"content": "W=331 mm"}]},
        ],
    }, source_facts=[])

    assert conflicting_profile["unit"] == "unknown"
    assert conflicting_profile["status"] == "conflicting_explicit_document_units"


def test_v5_8_registry_visual_sources_are_bounded_to_fixed_object_views():
    sources = build_detection_v5_registry_visual_sources([
        {
            "group_id": "VG-P001-001", "page_number": 1,
            "evidence_class": "object_evidence",
            "bbox": {"top_left_x": 10, "top_left_y": 20,
                     "bottom_right_x": 110, "bottom_right_y": 220},
            "visual_description": "Dimensioned cabinet elevation.",
        },
        {
            "group_id": "VG-P001-002", "page_number": 1,
            "evidence_class": "document_context",
            "bbox": {"top_left_x": 10, "top_left_y": 240,
                     "bottom_right_x": 110, "bottom_right_y": 300},
            "visual_description": "Title block.",
        },
    ])

    assert sources == [{
        "fact_id": "registry_view:VG-P001-001",
        "page_number": 1,
        "bbox": {"top_left_x": 10, "top_left_y": 20,
                 "bottom_right_x": 110, "bottom_right_y": 220},
        "text": "Dimensioned cabinet elevation.",
        "source": "registry_membership_crop",
    }]


def test_v5_8_membership_page_context_is_low_resolution_and_page_bounded():
    from io import BytesIO
    from PIL import Image

    image = Image.new("RGB", (1600, 1200), "white")
    encoded = BytesIO()
    image.save(encoded, format="JPEG")

    contexts, audit = build_detection_v5_review_page_context_images(
        page_images=[encoded.getvalue()],
        visual_groups=[
            dict(group_id=f"g{p}", page_number=p, representation_kind="front_elevation",
                 role="Product View", evidence_class="object_evidence",
                 bbox=dict(top_left_x=10,top_left_y=20,bottom_right_x=110,bottom_right_y=130))
            for p in (1, 2)
        ],
    )

    assert audit[-1] == {"page_number": 2, "reason": "page unavailable"}
    assert [context["page_number"] for context in contexts] == [1]
    with Image.open(BytesIO(contexts[0]["bytes"])) as rendered:
        assert max(rendered.size) == 1024


def test_title_block_drawing_code_extractor_accepts_only_one_explicit_code_per_page():
    codes = extract_detection_page_drawing_codes({
        "pages": [
            {
                "page_number": 1,
                "blocks": [
                    {"type": "table", "content": (
                        "<table><tr><td>DRAWING NAME</td><td>N57</td></tr></table>"
                    )},
                    {"type": "text", "content": "Component label VEN-01"},
                ],
            },
            {
                "page_number": 2,
                "blocks": [{"type": "table", "content": (
                    "<table><tr><td>DRAWING NAME</td><td>N76B</td></tr></table>"
                )}],
            },
            {
                "page_number": 3,
                "blocks": [{"type": "table", "content": (
                    "<table>DRAWING NAME N57 N58</table>"
                )}],
            },
        ],
    })

    assert codes == {1: "N57", 2: "N76B"}


def test_shared_reference_splits_one_author_root_into_deterministic_child_codes():
    objects = [
        {"object_id": "object-001", "transport_label": "N57", "visual_group_ids": ["view-002"]},
        {"object_id": "object-002", "transport_label": "Cabinet assembly N57", "visual_group_ids": ["view-003"]},
        {"object_id": "object-003", "transport_label": "N57", "visual_group_ids": ["view-004"]},
    ]

    result = _apply_reference_root_suffixes(
        objects,
        proof_components=[["view-002"], ["view-003"], ["view-004"]],
        reference_links=[
            {"group_id_a": "view-001", "group_id_b": "view-002"},
            {"group_id_a": "view-001", "group_id_b": "view-003"},
            {"group_id_a": "view-001", "group_id_b": "view-004"},
        ],
        shared_reference_group_ids={"view-001"},
    )

    assert [item["transport_label"] for item in result] == [
        "N57A", "N57B", "N57C",
    ]


class _FakeStream:
    request_id = "req_benchmark_001"

    def __init__(self):
        self._response = _Response()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return None

    def __iter__(self):
        yield SimpleNamespace(type="message_start")
        yield SimpleNamespace(
            type="content_block_delta",
            delta=SimpleNamespace(type="text_delta", text="{"),
        )

    def get_final_message(self):
        return self._response


class _FakeMessages:
    def stream(self, **kwargs):
        return _FakeStream()


class _FakeClient:
    messages = _FakeMessages()


class _TimeoutMessages:
    @staticmethod
    def _error():
        return anthropic.APITimeoutError(
            request=httpx.Request("POST", "https://api.anthropic.com/v1/messages")
        )

    def create(self, **_kwargs):
        raise self._error()

    def stream(self, **_kwargs):
        raise self._error()


class _TimeoutClient:
    messages = _TimeoutMessages()


def test_anthropic_usage_event_contains_duration():
    event = build_agent_usage_event(
        agent_name="detection",
        operation="rfq_detection",
        company_id="001",
        run_id="run_001",
        file_name="drawing.pdf",
        object_id=None,
        object_name=None,
        model="claude-haiku-4-5-20251001",
        prompt_version="detection_v1",
        response=_Response(),
        started_at="2026-07-17T10:00:00+00:00",
        finished_at="2026-07-17T10:00:12.345000+00:00",
    )

    assert event["duration_seconds"] == 12.345
    assert event["raw_usage"]["duration_seconds"] == 12.345


def test_streamed_message_records_first_token_and_generation_phases():
    with patch(
        "agents.anthropic_adapter.time.perf_counter",
        side_effect=[10.0, 10.1, 10.25, 10.5],
    ):
        response, diagnostics = create_claude_message_streamed(
            _FakeClient(),
            model="claude-haiku-4-5-20251001",
            max_tokens=8192,
            messages=[],
        )

    assert isinstance(response, _Response)
    assert diagnostics["request_id"] == "req_benchmark_001"
    assert diagnostics["first_event_seconds"] == 0.1
    assert diagnostics["time_to_first_token_seconds"] == 0.25
    assert diagnostics["generation_after_first_token_seconds"] == 0.25
    assert diagnostics["stream_total_seconds"] == 0.5
    assert diagnostics["stream_event_count"] == 2
    assert diagnostics["text_delta_count"] == 1


def test_membership_receipt_matches_provider_request_and_retains_rejected_schema(monkeypatch):
    from hashlib import sha256
    from observability import runtime

    schema = {"type": "object", "properties": {
        "source_fact_ids": {"type": "array", "items": {
            "type": "string", "enum": [f"SF{n:05}" for n in range(120)],
        }},
    }, "additionalProperties": False, "required": ["source_fact_ids"]}
    request = dict(model="claude-sonnet-4-6", max_tokens=128, messages=[
        {"role": "user", "content": "private document sentinel"}
    ], output_config={"format": {"type": "json_schema", "schema": schema}})
    schema["properties"]["conflict_pair_decisions"] = {"type":"array","items":{"type":"string"}}
    schema["required"].append("conflict_pair_decisions")
    monkeypatch.setattr(_Response, "stop_reason", "end_turn", raising=False)
    monkeypatch.setattr(_Response, "content", [SimpleNamespace(type="text", text='{"source_fact_ids":[],"conflict_pair_decisions":[]}')], raising=False)
    success = _FakeClient()
    with patch.object(success.messages, "stream", wraps=success.messages.stream) as sent:
        _, diagnostics = create_claude_message_streamed(success, membership_stage="primary", **request)
    def digest(value):
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return sha256(encoded.encode()).hexdigest()
    receipt = diagnostics["membership_request"]
    assert receipt["request_sha256"] == digest(sent.call_args.kwargs)
    wire = sent.call_args.kwargs["output_config"]["format"]["schema"]
    assert "enum" not in wire["properties"]["source_fact_ids"]["items"]
    assert receipt["schema_sha256"] == digest(wire)
    assert receipt["provider_request_id"] == "req_benchmark_001"

    client = MagicMock()
    http_request = httpx.Request("POST", "https://example.invalid/v1/messages")
    client.messages.stream.side_effect = anthropic.BadRequestError(
        "The compiled grammar is too large",
        response=httpx.Response(400, request=http_request, headers={"request-id": "req_failure"}),
        body=None,
    )
    with pytest.raises(runtime.MembershipRequestRejected) as rejected:
        create_claude_message_streamed(client, membership_stage="primary", **request)
    logged = []
    monkeypatch.setattr(runtime, "_enqueue", logged.append)
    runtime.report_runtime_failure("rfq_processing.review", rejected.value)
    event, = logged
    assert event["metadata"]["output_schema"] == wire
    stored = event["metadata"]["membership_request"]
    retry = stored["retry_rejection"]
    assert stored == {**receipt, "provider_request_id": "req_failure", "http_status": 400,
                      "retry_rejection": retry}
    assert retry["schema_sha256"] != stored["schema_sha256"]
    retry_schema = client.messages.stream.call_args.kwargs["output_config"]["format"]["schema"]
    assert "enum" not in retry_schema["properties"]["source_fact_ids"]["items"]
    assert event["build_version"] == runtime.LABOR_BUILD_VERSION
    assert "private document sentinel" not in json.dumps(event)


def test_message_timeout_is_not_misreported_as_connection_failure():
    with pytest.raises(RuntimeError, match="timed out") as exc_info:
        create_claude_message(_TimeoutClient(), messages=[])

    assert "connection failed" not in str(exc_info.value).lower()


def test_streamed_message_timeout_is_not_misreported_as_connection_failure():
    with pytest.raises(RuntimeError, match="timed out") as exc_info:
        create_claude_message_streamed(_TimeoutClient(), messages=[])

    assert "connection failed" not in str(exc_info.value).lower()


def test_streamed_message_has_an_optional_wall_clock_limit():
    with patch(
        "agents.anthropic_adapter.time.perf_counter",
        side_effect=[10.0, 71.0],
    ):
        with pytest.raises(RuntimeError, match="60-second limit"):
            create_claude_message_streamed(
                _FakeClient(), messages=[], max_stream_seconds=60.0
            )


def test_streamed_message_emits_first_event_and_first_token_phases():
    phases = []

    create_claude_message_streamed(
        _FakeClient(),
        messages=[],
        on_stream_phase=lambda phase, _elapsed: phases.append(phase),
    )

    assert phases == ["first_event", "first_token"]


def test_benchmark_suffix_is_applied_after_detection(monkeypatch):
    monkeypatch.setenv("BENCHMARK_RUN_SUFFIX", "baseline 3262")
    result = {
        "rfq_run": {"run_id": "project_run_001"},
        "detected_objects": [{"run_id": "project_run_001"}],
    }

    suffixed = apply_benchmark_run_suffix(result)

    assert suffixed["rfq_run"]["run_id"] == "project_run_001_baseline_3262"
    assert suffixed["detected_objects"][0]["run_id"] == (
        "project_run_001_baseline_3262"
    )


def test_benchmark_suffix_can_be_unique_per_run(monkeypatch):
    monkeypatch.setenv("BENCHMARK_RUN_SUFFIX", "duplicate-code")
    monkeypatch.setenv("BENCHMARK_UNIQUE_RUN_ID", "true")
    result = {
        "rfq_run": {"run_id": "project_run_001"},
        "detected_objects": [{"run_id": "project_run_001"}],
    }

    suffixed = apply_benchmark_run_suffix(result)

    run_id = suffixed["rfq_run"]["run_id"]
    assert run_id.startswith("project_run_001_duplicate-code_20")
    assert run_id.endswith("Z")
    assert suffixed["detected_objects"][0]["run_id"] == run_id


def test_processing_stage_shows_inline_timer_and_approved_subtitle():
    markup = processing_stage_html(
        progress_value=0.5,
        elapsed_seconds=65,
    )

    assert 'Detecting objects for the estimate<span class="post-upload-stage__timer">' in markup
    assert 'data-processing-elapsed-label>01:05</span>' in markup
    assert 'Reading your file<span class="costerly-waiting-dots">…</span>' in markup
    assert 'class="post-upload-title workflow-title"' in markup
    assert markup.count('class="workflow-title-mark"') == 1
    assert "Elapsed" not in markup and "RFQ" not in markup
    assert "taking longer than expected" not in markup


def test_processing_stage_starts_empty_until_elapsed_work_is_observed():
    markup = processing_stage_html(elapsed_seconds=0)

    assert 'style="width:0.0%;"' in markup
    slow_upload_markup = processing_stage_html(elapsed_seconds=0, include_slow_message=True)
    assert "Upload is taking longer than expected." in slow_upload_markup


def test_processing_stage_exposes_real_phase_and_completion():
    markup = processing_stage_html(
        progress_value=1,
        processing_phase="complete",
        complete=True,
    )

    assert 'data-processing-phase="complete"' in markup
    assert 'data-processing-complete="true"' in markup


def test_processing_stage_exposes_a_terminal_failure_without_a_live_timer():
    markup = processing_stage_html(
        progress_value=0.6,
        elapsed_seconds=56,
        complete=True,
        processing_phase="failed",
        error_message="RFQ processing failed: invalid render decision",
    )

    assert 'data-processing-failed="true"' in markup
    assert 'role="alert"' in markup
    assert "RFQ processing failed: invalid render decision" in markup


def test_processing_error_path_terminates_the_browser_progress_shell():
    processing_source = Path("screens/processing.py").read_text()
    guard_source = Path("ui/js_guards.py").read_text()
    review_source = Path("screens/file_review.py").read_text()

    assert 'processing_phase="failed"' in processing_source
    assert 'error_message=f"RFQ processing failed: {message}"' in processing_source
    assert "function processingErrorIsActive()" in guard_source
    assert "stage.dataset.processingFailed === 'true'" in guard_source
    assert "file-review-processing-error-marker" in review_source
def test_processing_stage_exposes_expected_file_review_seconds():
    markup = processing_stage_html(
        processing_phase="detection",
        expected_file_review_seconds=72,
    )

    assert 'data-expected-file-review-seconds="72"' in markup


def test_processing_stage_retains_internal_plan_without_visible_forecast():
    markup = processing_stage_html(
        elapsed_seconds=4,
        expected_file_review_seconds=125,
        processing_plan={"forecast_seconds": 125, "stages": []},
        processing_stage_id="discovery_1",
        processing_stage_started_at_ms=123,
        processing_run_token="run-1",
    )

    assert 'data-processing-elapsed-label>00:04</span>' in markup
    assert 'data-expected-file-review-seconds="125"' in markup
    assert 'post-upload-stage__forecast' not in markup
    assert '(F ' not in markup
    assert 'data-processing-stage-id="discovery_1"' in markup
    assert "data-processing-plan=" in markup


def test_stage_progress_plan_uses_exact_discovery_batch_shape():
    plan = build_stage_progress_plan(
        page_count=22,
        elapsed_seconds=18,
        plan_input={
            "registry_model": "claude-haiku",
            "candidate_region_count": 49,
            "review_image_estimate": 49,
            "discovery_batches_estimated_tokens": [100_000, 100_000, 71_000],
        },
    )

    discovery = [row for row in plan["stages"] if row["id"].startswith("discovery_")]
    assert len(discovery) == 3
    assert plan["forecast_seconds"] >= 18 + sum(
        float(row["expected_seconds"]) for row in discovery
    )


def test_stage_progress_plan_keeps_one_page_cold_start_near_short_real_lap():
    plan = build_stage_progress_plan(
        page_count=1,
        elapsed_seconds=2,
        plan_input={
            "registry_model": "claude-haiku",
            "candidate_region_count": 2,
            "review_image_estimate": 1,
            "discovery_batches_estimated_tokens": [17_822],
        },
    )

    assert plan["forecast_seconds"] == 26
    assert [stage["id"] for stage in plan["stages"]] == [
        "pre_fusion",
        "discovery_1",
        "membership_review",
        "registry_assembly",
        "saving",
        "file_review_handoff",
    ]


def test_stage_progress_plan_uses_compatible_history_for_total_forecast():
    history = [
        {
            "status": "succeeded", "duration_seconds": duration,
            "raw_usage": {"page_count": 11},
        }
        for duration in (86.916, 93.823, 103.282)
    ]

    plan = build_stage_progress_plan(
        page_count=11,
        elapsed_seconds=21.95,
        plan_input={
            "registry_model": "claude-haiku",
            "candidate_region_count": 37,
            "review_image_estimate": 37,
            "discovery_batches_estimated_tokens": [118_860],
        },
        history=history,
    )

    assert plan["forecast_seconds"] == 94


def test_file_review_forecast_uses_history_only_after_three_same_bucket_runs():
    history = [
        {
            "status": "succeeded", "duration_seconds": duration,
            "raw_usage": {"page_count": 11},
        }
        for duration in (50, 70, 90)
    ]

    forecast = estimate_file_review_seconds(history, page_count=11)

    assert forecast == {
        "seconds": 70.0,
        "source": "same_company_page_bucket_median",
        "sample_size": 3,
        "page_bucket": "7-12",
    }
    assert expected_file_review_seconds(11, history=history) == 70.0
    assert expected_file_review_seconds(11, history=history[:2]) == 90.0


def test_file_review_forecast_recovers_page_count_from_pre_v651_stage_plan():
    history = [
        {
            "status": "succeeded", "duration_seconds": duration,
            "raw_usage": {
                "page_count": 0,
                "stage_aware_progress_plan_input": {"page_count": 11},
            },
        }
        for duration in (86.916, 93.823, 103.282)
    ]

    assert estimate_file_review_seconds(history, page_count=11)["seconds"] == 93.8


def test_large_file_forecast_uses_two_compatible_raw_usage_events():
    history = [
        {
            "status": "succeeded",
            # Production stores duration only in raw_usage.
            "raw_usage": json.dumps({"page_count": 22, "duration_seconds": duration}),
        }
        for duration in (346.457, 360.051)
    ]

    assert minimum_history_observations(22) == 2
    assert estimate_file_review_seconds(history, page_count=22) == {
        "seconds": 353.3,
        "source": "same_company_page_bucket_median",
        "sample_size": 2,
        "page_bucket": "21+",
    }


@pytest.mark.parametrize("batch_size",[1,2,7,31])
def test_discovery_uses_planned_output_capacity_on_every_batch(monkeypatch,batch_size):
    from agents import island_discovery as pipeline
    from island_fixture import run,sheet
    monkeypatch.setattr(pipeline,"IMAGE_LIMIT",batch_size)
    calls=[]
    def reply(request):
        keys = request["output_config"]["format"]["schema"]["properties"]["sheets"]["required"]
        return dict(sheets=[sheet(p=int(k[1:])) for k in keys])
    run(monkeypatch, [reply] * 2, n=batch_size+1, calls=calls)
    assert [call["max_tokens"] for call in calls]==[pipeline.REPLY_ALLOWANCE]*2
    assert all(call["temperature"]==0 for call in calls)


def test_processing_progress_uses_file_specific_stage_plan_and_real_stage_signals():
    source = getsource(install_upload_interaction_guards)

    assert "dataset.processingPlan" in source
    assert "dataset.processingPageCount" in source
    assert "activeStageId" in source
    assert "The forecast creates a continuous pace" in source
    assert "Exact stage" in source
    assert "__costerlyRealProcessingStageSeenV5" in source
    assert "if (window[PROCESSING_STAGE_SEEN_KEY]) return null" in source
    assert "__costerlyProcessingElapsedStartedAtV5" in source
    assert "document.querySelectorAll('.post-upload-stage .custom-progress-fill')" not in source
    assert "expectedPreparationSeconds" in source
    assert "const preparationSpan = Math.min(24, 20 + pageCount * 2)" in source
    assert "Math.exp(-elapsed / expectedPreparationSeconds)" in source
    assert "writeProgress(phaseProgress(stage))" in source
    assert "PRE_UPLOAD_PROGRESS_STATE_KEY" in source
    assert "fullLapElapsedSeconds" in source
    assert "nextStageFloor" in source
    assert "stageCeiling" in source
    assert "observedCompletedSeconds" in source
    assert "__costerlyUploadInteractionRuntime" in source
    assert "advanceProgress(state, calculated)" in source
    assert "function visibleProgressNode(stage)" in source
    assert "writeProgress(percent)" in source
    assert 'syncForecastFromStage(stage)' not in source
    assert "function updateForecastLabel(" not in source
    assert "state.stageExpectedSeconds" in source
    assert "Math.exp(-elapsed / 0.45)" in source
    assert "COSTERLY_UPLOAD_INTERACTION_GUARDS_V1_1_23" in source
    assert "costerly-upload-runtime-v1123-migrated" in source
    assert "parentWindow.location.reload();" in source
    assert "function finalizationState(stage)" in source
    assert "function advanceFinalization(state)" in source
    assert "function finishFinalization()" in source
    assert "processingResultRunId" in source


def test_processing_screen_counts_pdf_pages_before_rendering_the_pre_fusion_stage():
    source = Path("screens/processing.py").read_text()

    assert "def _initial_pdf_page_count" in source
    assert "processing_page_count=initial_page_count" in source
    assert '"value": "ocr", "page_count": initial_page_count' in source
    assert "clear_upload_processing_shell" not in source
    assert 'complete=True' in source


def test_processing_stage_carries_the_completed_run_id_to_the_browser_handoff():
    source = Path("ui/processing_stage.py").read_text()
    processing_source = Path("screens/processing.py").read_text()
    review_source = Path("screens/file_review.py").read_text()

    assert 'data-processing-result-run-id' in source
    assert "processing_result_run_id=run_id" in processing_source
    assert 'data-file-review-run-id="{html.escape(run_id)}"' in review_source


def test_processing_cycle_persists_ocr_page_count_for_future_forecasts():
    source = Path("use_cases/rfq_processing.py").read_text()

    assert '"page_count": int(\n                page_count' in source


def test_upload_processing_shell_is_scoped_to_the_estimate_upload_screen():
    source = getsource(install_upload_interaction_guards)

    assert "COSTERLY_UPLOAD_INTERACTION_GUARDS_V1_1_23" in source
    assert "function uploadScreenIsActive()" in source
    assert "document.querySelector('.upload-screen-active')" in source
    assert "if (!uploadScreenIsActive()) return;" in source
    assert "if (uploadScreenIsActive() && dropzone && dropHasFiles(event))" in source
    assert "costerly:rfq-upload-selected" in source
    assert "costerly:upload-callback-timeout" in source
    assert "pointer-events: none" in source
    assert "UPLOAD_CALLBACK_GRACE_MS = 18000" in source
    assert "function releaseUnconfirmedUpload(allowNativeGrace = true)" in source
    assert "function reportProcessingVisible()" in source
    show_shell = source.split("function showShell(source)", 1)[1].split(
        "function dropHasFiles", 1
    )[0]
    processing_visible = source.split("function reportProcessingVisible()", 1)[1].split(
        "function beginUploadCycle", 1
    )[0]
    assert "'upload_to_processing'" not in show_shell
    assert "startTransition(" in processing_visible


def test_last_estimate_uses_its_native_callback_without_outer_transition_shell():
    source = getsource(signal_app_ready_to_embed)

    assert 'if (control.closest(".st-key-header_last_estimate")) {' in source
    assert 'return "last_estimate";' not in source
    assert "cached Streamlit callback" in source


def test_upload_screen_uses_a_fresh_widget_identity_for_each_estimate_cycle():
    source = Path("screens/upload.py").read_text()

    assert '"rfq_upload_widget_generation"' in source
    assert 'key=f"rfq_upload_input_{upload_widget_generation}"' in source


def test_rfq_upload_and_processing_emit_distinct_runtime_boundaries():
    upload_source = Path("screens/upload.py").read_text()
    processing_source = Path("screens/processing.py").read_text()

    assert "server.rfq_upload_accepted" in upload_source
    assert "server.rfq_processing_queued" in upload_source
    assert "server.rfq_processing_worker_started" in processing_source


def test_company_logo_change_action_opens_picker_until_replacement_is_pending():
    source = getsource(install_company_logo_picker_guard)

    assert ".st-key-save_company_logo button" in source
    assert ".company-logo-change-mode" in source
    assert ".company-logo-pending" in source
    assert "input[type='file']" in source
    assert "input.click()" in source


def test_detection_input_cache_is_opt_in():
    from agents.anthropic_adapter import build_detection_system_content
    assert "cache_control" not in build_detection_system_content(prompt="instructions")[0]
    assert build_detection_system_content(cache_enabled=True,prompt="instructions")[0]["cache_control"]=={"type":"ephemeral"}


def test_detection_identity_fields_are_normalized_before_validation():
    result = {
        "rfq_run": {
            "run_id": "authoritative_run",
            "company_id": "wrong_company",
            "file_name": "wrong.pdf",
            "project_name": "Keep this semantic value",
        },
        "detected_objects": [
            {
                "run_id": "mismatched_run",
                "company_id": "another_company",
                "object_name": "Keep this object",
            }
        ],
    }

    normalized = normalize_detection_identity_fields(
        result,
        company_id="001",
        file_name="drawing.pdf",
    )

    assert normalized["rfq_run"]["run_id"] == "authoritative_run"
    assert normalized["rfq_run"]["company_id"] == "001"
    assert normalized["rfq_run"]["file_name"] == "drawing.pdf"
    assert normalized["rfq_run"]["project_name"] == "Keep this semantic value"
    assert normalized["detected_objects"][0]["run_id"] == "authoritative_run"
    assert normalized["detected_objects"][0]["company_id"] == "001"
    assert normalized["detected_objects"][0]["object_name"] == "Keep this object"


def test_detection_identity_fields_latinize_russian_project_identifier():
    result = {
        "rfq_run": {"run_id": "run-1", "project_name": "Комсомольская 7"},
        "detected_objects": [],
    }

    normalized = normalize_detection_identity_fields(
        result,
        company_id="001",
        file_name="drawing.pdf",
    )

    assert normalized["rfq_run"]["project_name"] == "Komsomolskaya 7"


def test_detection_normalizes_advisory_file_quality_before_schema_validation():
    result = {
        "rfq_run": {
            "run_id": "run-1",
            "file_quality_level": 5,
            "file_quality_label": "production_ready",
            "file_quality_confidence": 125,
            "status": "intake_parsed",
        },
        "detected_objects": [],
    }

    normalized = normalize_detection_identity_fields(
        result,
        company_id="001",
        file_name="drawing.pdf",
    )

    assert normalized["rfq_run"]["file_quality_level"] == 4
    assert normalized["rfq_run"]["file_quality_label"] == "production_ready"
    assert normalized["rfq_run"]["file_quality_confidence"] == 100.0


@pytest.mark.parametrize("count",[1,2,4])
def test_discovery_receipt_includes_every_call(monkeypatch,count):
    from agents import island_discovery as pipeline
    from island_fixture import run,sheet,card
    monkeypatch.setattr(pipeline,"IMAGE_LIMIT",1)
    calls=[]
    def reply(request):
        key, = request["output_config"]["format"]["schema"]["properties"]["sheets"]["required"]
        return dict(sheets=[sheet(card(), p=int(key[1:]))])
    _,_,report=run(monkeypatch, [reply] * count, n=count, calls=calls)
    assert [row["page_numbers"] for row in report["calls"]] == [[i+1] for i in range(count)]
    assert len(calls)==len(report["calls"])==count
    assert sum(r["input_tokens"] for r in report["calls"])==11*count
    assert sum(r["output_tokens"] for r in report["calls"])==7*count
    assert all(r["temperature"]==0 for r in calls)


@pytest.mark.parametrize("source_count", [95, 96, 102, 1000])
def test_membership_provider_schema_keeps_all_issued_references_without_size_cutoff(
    monkeypatch, source_count,
):
    from jsonschema import ValidationError, validate
    from agents.anthropic_adapter import _prepare_claude_request
    from agents.detection_membership_wire import (
        compact_membership_reference_enums, validate_compact_membership_references,
    )

    from island_fixture import card, image
    proposal = dict(sheets={"p1": dict(islands=[card(b=(10, 10, 15, 20))], excluded=[])})


    facts = [{
        "fact_id": f"SF{index:05d}", "page_number": 1,
        "text": f"Source caption {index}", "kind": "literal:text", "source": "mistral_ocr",
        "bbox": {"top_left_x": 10, "top_left_y": 10, "bottom_right_x": 15, "bottom_right_y": 20},
    } for index in range(1, source_count + 1)]
    issued = {fact["fact_id"] for fact in facts}

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", return_value=(_Response(), {
            "request_started_at": "2026-12-09T08:10:00+00:00",
            "request_finished_at": "2026-12-09T08:10:01+00:00",
        })) as create,
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=[
            json.dumps(proposal),
            json.dumps({"object_hypotheses": []}),
        ]),
    ):
        _, registry, event = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package={"evidence": {"text_blocks": facts}},
        )
    assert create.call_count == 2
    assert len(registry["objects"]) == 1
    # Ordinary preprocessing and SDK preparation have both run before this
    # assertion; inspect the final schema rather than an isolated enum helper.
    request = _prepare_claude_request(copy.deepcopy(create.call_args_list[1].kwargs))
    props = request["output_config"]["format"]["schema"]["properties"]
    assert 'presentation_render_decisions' not in props  # No render Views were issued.
    reference = props["object_hypotheses"]["items"]["properties"]["evidence"]["items"]["properties"]["source_fact_ids"]["items"]
    view_ids = props['object_hypotheses']['items']['properties']['group_ids']['items']['enum']
    assert reference["enum"] == view_ids == ["sheet-1-view-1"]
    validate(view_ids[0], reference)
    for invalid in ("SF00086", f"SF{source_count:05d}", "V7-001 SF00086",
                    "SF 00086", "SF00086:V7-001", "SF99999", "registry_view:sheet-1-view-1"):
        with pytest.raises(ValidationError):
            validate(invalid, reference)

    # 6.3 preserves every fact in Python, including the last value at each
    # historical grammar boundary. Check the actual transmitted values too.
    ledger = event["raw_usage"]["drawing_text"]["page_readings"]
    assert {row["fact_id"] for row in ledger} == issued
    assert all(row["membership"] == "text_shown" for row in ledger)
    assert "SF0" not in json.dumps(request)
    text = request["messages"][0]["content"][-1]["text"]
    rows = {line.split(" ", 1)[0]: json.loads(line.split(" ", 1)[1])
            for line in text.splitlines() if line.startswith("P1|sheet-1-view-1|")}
    decoded = {row["fact_id"]: rows[f'P1|{row["ocr_position"]["scope"]}|{row["ocr_kind"]}'][
        row["ocr_position"]["index"]] for row in ledger}
    assert decoded == {row["fact_id"]: row["text"] for row in facts}
    assert sum(map(len, rows.values())) == source_count

    # Stress the enum boundary with actual allowed proof types. Above 95
    # references Python still validates every entry, including the last one.
    many = [f"sheet-1-view-{i}" for i in range(1, source_count + 1)]
    reference["enum"] = many
    wire, allowed = compact_membership_reference_enums(request["output_config"]["format"]["schema"])
    item = wire["properties"]["object_hypotheses"]["items"]["properties"]["evidence"]["items"][
        "properties"]["source_fact_ids"]["items"]
    assert ("enum" in item) == (source_count < 96)
    if source_count < 96:
        assert item["enum"] == many
        validate(many[-1], item)
        with pytest.raises(ValidationError):
            validate("SF00086", item)
    else:
        assert set(allowed.values()) == {frozenset(many)}
        answer = {"object_hypotheses": [{"evidence": [{"source_fact_ids": many}]}]}
        validate_compact_membership_references(answer, allowed)
        for invalid in ("SF00086", f"sheet-1-view-{source_count+1}"):
            answer["object_hypotheses"][0]["evidence"][0]["source_fact_ids"] = [invalid]
            with pytest.raises(ValueError):
                validate_compact_membership_references(answer, allowed)


@pytest.mark.parametrize("batched",[False,True])
@pytest.mark.parametrize("recovery_outcome",["recovered","omitted","wrong_count","lost_view","timeout"])
def test_ordinary_discovery_requires_every_page_before_membership(monkeypatch,recovery_outcome,batched):
    from agents import island_discovery as pipeline
    from island_fixture import run, sheet, card
    monkeypatch.setattr(pipeline,"IMAGE_LIMIT",6 if batched else 100)
    pages=[sheet(card(),p=i) for i in range(1,11)]
    def initial(request):
        keys = tuple(request["output_config"]["format"]["schema"]["properties"]["sheets"]["required"])
        assert keys in (tuple(f"p{i}" for i in range(1,7)), tuple(f"p{i}" for i in range(7,12)))
        return dict(sheets=pages[:6] if keys[0] == "p1" else pages[6:])
    answers=[initial, initial] if batched else [dict(sheets=pages)]
    def timeout(req): raise TimeoutError("injected")
    answers.append({"recovered":dict(sheets=[sheet(card(),p=11)]),
                    "omitted":dict(sheets=[]),"wrong_count":dict(sheets=[sheet(p=11)]*2),
                    "lost_view":dict(sheets=[sheet(card(ev=["bad"]),p=11)]),"timeout":timeout}[recovery_outcome])
    calls=[]
    if recovery_outcome=="recovered":
        _,coverage,report=run(monkeypatch,answers,n=11,calls=calls)
        assert len(coverage)==len(report["islands"])==11 and report["calls"][-1]["page_numbers"]==[11]
    else:
        with pytest.raises(TimeoutError if recovery_outcome=="timeout" else ValueError):
            run(monkeypatch,answers,n=11,calls=calls)
    assert len(calls)==2+int(batched)
    assert all("sheets" in c["output_config"]["format"]["schema"]["properties"] for c in calls)


@pytest.mark.parametrize("batched",[False,True])
@pytest.mark.parametrize("recovery_has_text",[False,True])
def test_ordinary_discovery_recovers_response_without_text(monkeypatch,batched,recovery_has_text):
    from agents import island_discovery as pipeline
    from island_fixture import run, sheet, card
    monkeypatch.setattr(pipeline,"IMAGE_LIMIT",2 if batched else 100)
    # The second independent batch can arrive before the first batch's retries.
    def answer(req):
        pages = req["output_config"]["format"]["schema"]["properties"]["sheets"]["required"]
        if len(pages) > 1 or not recovery_has_text:
            return None
        return dict(sheets=[sheet(card(), p=int(pages[0][1:]))])

    answers = [answer] * 4
    if recovery_has_text:
        _,coverage,report=run(monkeypatch,answers,n=3)
        assert len(coverage)==len(report["islands"])==3
        assert report["delivery_errors"] and len(report["calls"])==4
    else:
        with pytest.raises(ValueError):run(monkeypatch,answers,n=3)


@pytest.mark.parametrize("t",["architectural_plan","floor_plan","heading","title_block","sheet_index","legend","cover"])
def test_context_follows_type_instead_of_page_area(t):
    from agents.island_inventory import role
    from island_fixture import card
    assert role(card(t))=="Document Context"


def test_visual_registry_keeps_semantic_facts_outside_dimension_queue_for_global_proof_forest():
    payload = _visual_registry_payload({
        "visual_groups": [
            {"group_id": "VG-A", "page_number": 1, "location_hint": "left",
             "visual_description": "two-bay cabinet elevation", "representation_kind": "elevation"},
            {"group_id": "VG-B", "page_number": 1, "location_hint": "right",
             "visual_description": "matching cabinet section", "representation_kind": "section"},
        ],
        "object_hypotheses": [{
            "group_ids": ["VG-A", "VG-B"],
            "hypothesis_reason": "Both views show the same two-bay cabinet assembly.",
            "evidence": [{
                "evidence_type": "matching_topology", "strength": "standard",
                "observation": "The same two-bay carcass and door order recur.",
                "source_fact_ids": [],
            }],
        }],
        "semantic_facts": [],
    })
    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", return_value=(_Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        })),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, _, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package=None,
        )

    assert len(usage["raw_usage"]["semantic_ledger_audit"]["accepted"]) == 1
    assert usage["raw_usage"]["semantic_ledger_audit"]["rejected"] == []
    trace = usage["raw_usage"]
    assert trace["semantic_ledger_audit"]["outside_dimension_queue"] == []
    assert trace["dimension_graph_audit"]["v6_67_review_same_page_queue"]["required_same_page_pair_count"] == 1
    assert trace["island_verification"]["calls"][0]["image_count"] == 1
    assert trace["island_verification"]["calls"][0]["context_characters"] > 0
    assert trace["island_verification"]["verification_calls"] == []
    assert trace["v5_9_review"]["context_characters"] > 0


def test_visual_registry_materializes_view_package_from_immutable_source_fact():
    # Discovery receives 2212 x 1659 pixels. The 46 px edge projects to 50 px on the source.
    payload = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "cabinet", "page_number": 1, "location_hint": "center",
            "visual_description": "cabinet elevation", "representation_kind": "elevation",
            "bbox": {
                "top_left_x": 0, "top_left_y": 0,
                "bottom_right_x": 46, "bottom_right_y": 46,
            },
        }],
    })
    ocr_package = {"evidence": {"text_blocks": [{
        "page_number": 1, "source": "native_pdf_text",
        "bbox": {"top_left_x": 10, "top_left_y": 20, "bottom_right_x": 40, "bottom_right_y": 30},
        "text": "358",
    }, {
        "page_number": 1, "source": "native_pdf_text",
        "bbox": {"top_left_x": 60, "top_left_y": 20, "bottom_right_x": 70, "bottom_right_y": 30},
        "text": "outside",
    }]}}

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image((2400,1800))], regions=[], ocr_package=ocr_package,
        )

    package = usage["raw_usage"]["view_evidence_packages"][0]
    assert package["page_view_ref"] == "P01.V1"
    assert package["source_fact_ids"] == ["SF00001"]
    assert package["source_facts"][0]["text"] == "358"
    assert package["membership_basis"] == (
        "unique_evidence_envelope_or_core_nearest_owner"
    )
    assert package["bbox"] == {
        "top_left_x": 0, "top_left_y": 0,
        "bottom_right_x": 50, "bottom_right_y": 50,
    }
    assert registry["objects"][0]["visual_group_ids"] == ["sheet-1-view-1"]


def test_visual_registry_retains_visual_island_without_source_text():
    payload = _visual_registry_payload({
        "visual_groups": [
            {
                "group_id": "real", "page_number": 1, "location_hint": "left",
                "visual_description": "cabinet elevation", "representation_kind": "elevation",
                "bbox": {
                    "top_left_x": 0, "top_left_y": 0,
                    "bottom_right_x": 50, "bottom_right_y": 50,
                },
            },
            {
                "group_id": "empty", "page_number": 1, "location_hint": "right",
                "visual_description": "apparent side view", "representation_kind": "side_elevation",
                "bbox": {
                    "top_left_x": 60, "top_left_y": 0,
                    "bottom_right_x": 100, "bottom_right_y": 50,
                },
            },
        ],
    })
    ocr_package = {"evidence": {"text_blocks": [{
        "page_number": 1, "source": "native_pdf_text",
        "bbox": {"top_left_x": 10, "top_left_y": 20, "bottom_right_x": 40, "bottom_right_y": 30},
        "text": "358",
    }]}}

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image((2400,1800))], regions=[], ocr_package=ocr_package,
        )

    raw_usage = usage["raw_usage"]
    assert [item["visual_group_id"] for item in raw_usage["view_evidence_packages"]] == ["sheet-1-view-1", "sheet-1-view-2"]
    assert raw_usage["discarded_empty_evidence_visual_groups"] == []
    assert registry["objects"][0]["visual_group_ids"] == ["sheet-1-view-1"]


def test_integrated_visual_registry_uses_two_literal_overall_dimensions_to_merge():
    payload = {
        "visual_groups": [
            {
                "group_id": "elevation", "page_number": 1, "location_hint": "left",
                "visual_description": "sliding door system elevation",
                "representation_kind": "elevation",
            },
            {
                "group_id": "plan", "page_number": 1, "location_hint": "right",
                "visual_description": "sliding door system plan",
                "representation_kind": "plan",
            },
        ],
        "objects": [{
            "component_anchor_group_id": "elevation", "transport_label": "D01",
            "quantity": 1, "quantity_explicit": True, "identity_pages": [1],
            "visual_identity": "one door system in elevation and plan",
            "boundary_basis": "matching track and three-leaf sequence",
        }],
        "merge_proofs": [{
            "group_id_a": "elevation", "group_id_b": "plan",
            "relationship": "same_object_view",
            "evidence_facts": [
                {"evidence_type": "dimension_transform", "evidence_pages": [1], "observation": "The plan track length matches the elevation after the axis change."},
                {"evidence_type": "matching_topology", "evidence_pages": [1], "observation": "Both views show the same three-leaf track sequence."},
            ],
            "commercial_inseparability": "Both views show one common track and frame.",
        }],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["elevation"],
            "evidence_reason": "both views show D01",
        }],
    }

    response_payload = _visual_registry_payload(payload)

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(response_payload)),
    ):
        visual_map, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package=None,
        )

    assert [group["group_id"] for group in visual_map["visual_groups"]] == [
        "sheet-1-view-1", "sheet-1-view-2",
    ]
    # V4.54 dimensions are supporting facts only. They cannot merge packages.
    assert [item["visual_group_ids"] for item in registry["objects"]] == [
        ["sheet-1-view-1"], ["sheet-1-view-2"],
    ]
    assert usage["raw_usage"]["accepted_merge_edges"] == []
    assert usage["raw_usage"]["dimension_inventory_valid"] is True
    assert usage["raw_usage"]["dimension_inventory_group_count"] == 2
    assert usage["raw_usage"]["proof_graph_components"] == [
        {"canonical_anchor_group_id": "sheet-1-view-1", "visual_group_ids": ["sheet-1-view-1"]},
        {"canonical_anchor_group_id": "sheet-1-view-2", "visual_group_ids": ["sheet-1-view-2"]},
    ]


def test_integrated_visual_registry_keeps_upload_actionable_when_dimension_index_is_invalid():
    payload = _visual_registry_payload({
        "visual_groups": [
            {"group_id": "left", "page_number": 1, "location_hint": "left", "visual_description": "cabinet elevation", "representation_kind": "elevation"},
            {"group_id": "right", "page_number": 1, "location_hint": "right", "visual_description": "cabinet side", "representation_kind": "side_elevation"},
        ],
        "objects": [{
            "component_anchor_group_id": "left", "transport_label": "N56",
            "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
            "visual_identity": "cabinet", "boundary_basis": "one cabinet",
        }],
        "merge_proofs": [{
            "group_id_a": "left", "group_id_b": "right",
            "relationship": "same_object_view",
            "evidence_facts": [{
                "evidence_type": "explicit_document_relation", "evidence_pages": [1],
                "observation": "N56 labels both views.",
            }],
            "commercial_inseparability": "Both views identify N56.",
        }],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["left"],
            "evidence_reason": "cabinet views",
        }],
    })

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package=None,
        )

    assert [item["visual_group_ids"] for item in registry["objects"]] == [
        ["sheet-1-view-1"], ["sheet-1-view-2"],
    ]
    assert usage["raw_usage"]["dimension_inventory_valid"] is True
    assert usage["raw_usage"]["dimension_inventory_error"] is None


def test_integrated_visual_registry_keeps_title_code_as_label_but_not_graph_edge():
    payload = {
        "visual_groups": [
            {"group_id": "overview", "page_number": 1, "location_hint": "upper", "visual_description": "kitchen, island and cabinet together", "representation_kind": "plan"},
            {"group_id": "kitchen", "page_number": 1, "location_hint": "lower left", "visual_description": "dedicated kitchen elevation", "representation_kind": "elevation"},
            {"group_id": "island", "page_number": 1, "location_hint": "lower center", "visual_description": "dedicated island elevation", "representation_kind": "elevation"},
            {"group_id": "cabinet", "page_number": 1, "location_hint": "lower right", "visual_description": "dedicated cabinet elevation", "representation_kind": "elevation"},
        ],
        "objects": [
            {"component_anchor_group_id": "kitchen", "transport_label": "N57", "quantity": 1, "quantity_explicit": False, "identity_pages": [1], "visual_identity": "kitchen", "boundary_basis": "dedicated kitchen view"},
            {"component_anchor_group_id": "island", "transport_label": "N57", "quantity": 1, "quantity_explicit": False, "identity_pages": [1], "visual_identity": "island", "boundary_basis": "dedicated island view"},
            {"component_anchor_group_id": "cabinet", "transport_label": "N57", "quantity": 1, "quantity_explicit": False, "identity_pages": [1], "visual_identity": "cabinet", "boundary_basis": "dedicated cabinet view"},
        ],
        "proof_edges": [
            {"group_id_a": "kitchen", "group_id_b": "overview", "relationship": "reference_link", "evidence_facts": [{"evidence_type": "matching_topology", "evidence_pages": [1], "observation": "Overview visibly locates the kitchen."}], "commercial_inseparability": "Shared overview reference, not a merge."},
            {"group_id_a": "island", "group_id_b": "overview", "relationship": "reference_link", "evidence_facts": [{"evidence_type": "matching_topology", "evidence_pages": [1], "observation": "Overview visibly locates the island."}], "commercial_inseparability": "Shared overview reference, not a merge."},
            {"group_id_a": "cabinet", "group_id_b": "overview", "relationship": "reference_link", "evidence_facts": [{"evidence_type": "matching_topology", "evidence_pages": [1], "observation": "Overview visibly locates the cabinet."}], "commercial_inseparability": "Shared overview reference, not a merge."},
        ],
        "page_coverage": [{
            "page_number": 1,
            "component_anchor_group_ids": ["kitchen", "island", "cabinet"],
            "evidence_reason": "The composite overview and dedicated views inform all three products.",
        }],
    }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", return_value=(_Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        })),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image((2400,1800))], regions=[], ocr_package={"pages": [{
                "page_number": 1,
                "blocks": [{"type": "table", "content": "<table>DRAWING NAME N57</table>"}],
            }]},
        )

    assert [item["transport_label"] for item in registry["objects"]] == [
        "N57", "N57", "N57", "N57",
    ]
    assert [item["visual_group_ids"] for item in registry["objects"]] == [
        ["sheet-1-view-1"], ["sheet-1-view-2"], ["sheet-1-view-3"], ["sheet-1-view-4"],
    ]
    assert usage["raw_usage"]["reference_link_count"] == 0
    assert usage["raw_usage"]["dimension_graph_audit"]["page_drawing_codes"] == {"1": "N57"}
    assert usage["raw_usage"]["dimension_graph_audit"]["source_root_merge_edge_count"] == 0
    assert usage["raw_usage"]["registry_graph_review_required_object_ids"] == [
        "object-001", "object-002", "object-003", "object-004",
    ]
    assert usage["raw_usage"]["unassigned_object_evidence_group_count"] == 0


def test_integrated_visual_registry_does_not_accept_model_package_metadata():
    payload = {
        "visual_groups": [
            {"group_id": "view_a", "page_number": 1, "location_hint": "upper left", "visual_description": "shelving", "representation_kind": "elevation"},
        ],
        "objects": [
            {"component_anchor_group_id": "view_a", "transport_label": "Object 1", "quantity": 1, "quantity_explicit": False, "identity_pages": [1], "visual_identity": "shelving", "boundary_basis": "one complete product"},
            {"component_anchor_group_id": "view_a", "transport_label": "Object 2", "quantity": 1, "quantity_explicit": False, "identity_pages": [1], "visual_identity": "unresolved", "boundary_basis": "unresolved"},
        ],
        "merge_proofs": [],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["view_a"],
            "evidence_reason": "both are claimed on this page",
        }],
    }

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", return_value=(_Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        })),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package=None,
        )
    assert [item["transport_label"] for item in registry["objects"]] == ["Unlabelled"]
    assert usage["raw_usage"]["registry_metadata_fallback_object_ids"] == ["object-001"]
    assert usage["raw_usage"]["registry_metadata_audit"]["discarded_metadata_rows"] == []


def test_integrated_visual_registry_keeps_unproved_group_as_review_fallback():
    payload = {
        "visual_groups": [
            {"group_id": "view_a", "page_number": 1, "location_hint": "left", "visual_description": "cabinet elevation", "representation_kind": "elevation"},
            {"group_id": "view_b", "page_number": 1, "location_hint": "right", "visual_description": "cabinet side", "representation_kind": "side_elevation"},
        ],
        "objects": [{
            "component_anchor_group_id": "view_a", "transport_label": "N76B",
            "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
            "visual_identity": "cabinet", "boundary_basis": "claimed one cabinet",
        }],
        "merge_proofs": [],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["view_a"],
            "evidence_reason": "cabinet elevation",
        }],
    }

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", return_value=(_Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        })),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package=None,
        )
    assert [item["visual_group_ids"] for item in registry["objects"]] == [
        ["sheet-1-view-1"], ["sheet-1-view-2"],
    ]
    assert [item["transport_label"] for item in registry["objects"]] == [
        "Unlabelled", "Unlabelled",
    ]
    assert usage["raw_usage"]["registry_metadata_fallback_object_ids"] == [
        "object-001", "object-002",
    ]
    assert usage["raw_usage"]["registry_metadata_audit"]["fallback_component_anchor_group_ids"] == [
        "sheet-1-view-1", "sheet-1-view-2",
    ]


def test_integrated_visual_registry_derives_missing_page_coverage_from_graph():
    payload = {
        "visual_groups": [{
            "group_id": "view_a", "page_number": 1, "location_hint": "left",
            "visual_description": "one cabinet", "representation_kind": "perspective",
        }],
        "objects": [{
            "component_anchor_group_id": "view_a", "transport_label": "Object 1",
            "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
            "visual_identity": "one cabinet",
            "boundary_basis": "one complete product",
        }],
        "merge_proofs": [],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["view_a"],
            "evidence_reason": "cabinet view",
        }],
    }

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload,pages=2)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image((2400,1800)), image((2400,1800))], regions=[], ocr_package=None,
        )

    assert registry["objects"][0]["estimation_evidence_pages"] == [1]
    assert usage["raw_usage"]["page_coverage_count"] == 2


def test_integrated_visual_registry_excludes_non_object_pages_from_estimation_evidence():
    payload = {
        "visual_groups": [{
            "group_id": "view_a", "page_number": 2, "location_hint": "center",
            "visual_description": "cabinet elevation", "representation_kind": "elevation",
        }],
        "objects": [{
            "component_anchor_group_id": "view_a", "transport_label": "N56",
            "quantity": 1, "quantity_explicit": True, "identity_pages": [2],
            "visual_identity": "cabinet", "boundary_basis": "one finished cabinet",
        }],
        "merge_proofs": [],
        "page_coverage": [
            {
                "page_number": 1, "component_anchor_group_ids": [],
                "evidence_reason": "cover page has project metadata only",
            },
            {
                "page_number": 2, "component_anchor_group_ids": ["view_a"],
                "evidence_reason": "object-specific cabinet elevation",
            },
        ],
    }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, _ = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image((2400,1800)), image((2400,1800))], regions=[], ocr_package=None,
        )

    assert registry["objects"][0]["visual_group_ids"] == ["sheet-2-view-1"]
    assert registry["objects"][0]["estimation_evidence_pages"] == [2]


def test_integrated_visual_registry_discards_document_context_before_pair_ledger():
    payload = {
        "visual_groups": [
            {
                "group_id": "generic-plan", "page_number": 1,
                "location_hint": "center", "visual_description": "full floor plan with furniture zones",
                "representation_kind": "floor_plan",
            },
            {
                "group_id": "cabinet-elevation", "page_number": 2,
                "location_hint": "center", "visual_description": "cabinet elevation",
                "representation_kind": "elevation",
            },
        ],
        "objects": [{
            "component_anchor_group_id": "cabinet-elevation", "transport_label": "N56",
            "quantity": 1, "quantity_explicit": True, "identity_pages": [1, 2],
            "visual_identity": "one cabinet", "boundary_basis": "one finished cabinet",
        }],
        "merge_proofs": [{
            "group_id_a": "cabinet-elevation", "group_id_b": "generic-plan",
            "relationship": "same_object_view",
            "evidence_facts": [{
                "evidence_type": "explicit_document_relation", "evidence_pages": [1, 2],
                "observation": "The plan and elevation carry the N56 label.",
            }],
            "commercial_inseparability": "The plan and elevation describe one cabinet.",
        }],
        "page_coverage": [
            {
                "page_number": 1, "component_anchor_group_ids": [],
                "evidence_reason": "generic floor plan",
            },
            {
                "page_number": 2, "component_anchor_group_ids": ["cabinet-elevation"],
                "evidence_reason": "object-specific cabinet elevation",
            },
        ],
    }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        visual_map, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image((2400,1800)), image((2400,1800))], regions=[], ocr_package=None,
        )

    assert [group["page_number"] for group in visual_map["visual_groups"]] == [2]
    assert registry["objects"][0]["visual_group_ids"] == ["sheet-2-view-1"]
    assert usage["raw_usage"]["classification_decisions"][0] == {
        "group_id": "sheet-1-view-1",
        "page_number": 1,
        "role": "Document Context",
        "representation_kind": "floor_plan",
        "classification_reason": "Document Context / floor_plan",
    }


def test_integrated_visual_registry_accepts_document_only_upload_without_object_package():
    payload = {
        "visual_groups": [{
            "group_id": "title", "page_number": 1, "location_hint": "full page",
            "visual_description": "cover page with project title",
            "representation_kind": "title_page",
        }],
        "objects": [],
        "merge_proofs": [],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": [],
            "evidence_reason": "cover page only",
        }],
    }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        visual_map, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="cover.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image((2400,1800))], regions=[], ocr_package=None,
        )

    assert visual_map == {"visual_groups": []}
    assert registry == {"objects": []}
    assert usage["raw_usage"]["classification_decisions"][0]["role"] == "Document Context"


def test_integrated_visual_registry_reconciles_missing_object_on_only_page():
    payload = {
        "visual_groups": [
            {
                "group_id": "view_a", "page_number": 1, "location_hint": "left",
                "visual_description": "cabinet", "representation_kind": "perspective",
            },
            {
                "group_id": "view_b", "page_number": 1, "location_hint": "right",
                "visual_description": "counter", "representation_kind": "perspective",
            },
        ],
        "objects": [
            {
                "component_anchor_group_id": "view_a", "transport_label": "Object 1",
                "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
                "visual_identity": "cabinet",
                "boundary_basis": "separate cabinet",
            },
            {
                "component_anchor_group_id": "view_b", "transport_label": "Object 2",
                "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
                "visual_identity": "counter",
                "boundary_basis": "separate counter",
            },
        ],
        "merge_proofs": [],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["view_a"],
            "evidence_reason": "cabinet drawing",
        }],
    }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package=None,
        )

    assert [item["estimation_evidence_pages"] for item in registry["objects"]] == [[1], [1]]
    assert usage["raw_usage"]["graph_page_coverage_supplements"] == [{
        "page_number": 1,
        "object_id": "object-001",
        "visual_group_id": "sheet-1-view-1",
        "source": "component_group",
    }, {
        "page_number": 1,
        "object_id": "object-002",
        "visual_group_id": "sheet-1-view-2",
        "source": "component_group",
    }]


def test_integrated_visual_registry_keeps_valid_graph_when_page_coverage_is_incomplete():
    payload = {
        "visual_groups": [{
            "group_id": "view_a", "page_number": 1, "location_hint": "left",
            "visual_description": "cabinet", "representation_kind": "perspective",
        }],
        "objects": [{
            "component_anchor_group_id": "view_a", "transport_label": "Object 1",
            "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
            "visual_identity": "cabinet",
            "boundary_basis": "one cabinet",
        }],
        "merge_proofs": [],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["view_a"],
            "evidence_reason": "cabinet drawing",
        }],
    }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload,pages=2)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image((2400,1800)), image((2400,1800))], regions=[], ocr_package=None,
        )

    assert registry["objects"][0]["estimation_evidence_pages"] == [1]
    assert usage["raw_usage"]["page_coverage_count"] == 2


def test_integrated_visual_registry_json_failure_carries_transport_diagnostics():
    raw_text = (
        '{"visual_groups":[{"group_id":"G01"}],'
        '"classifications":[{"group_id":"G01","classification_reason":"'
    )

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ) as create_message,
        patch("agents.anthropic_adapter.extract_text_from_claude_response", return_value=raw_text),
        pytest.raises(DetectionVisualRegistryValidationError) as raised,
    ):
        run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package=None,
        )

    event = raised.value.usage_event
    assert event["status"] == "failed"
    assert event["raw_usage"]["validation_stage"] == "discovery"
    assert event["raw_usage"]["response_character_count"] == len(raw_text)
    assert event["raw_usage"]["response_text_sha256"]
    assert event["raw_usage"]["max_tokens"] == 16384
    assert event["raw_usage"]["raw_response_persisted"] is False
    assert event["raw_usage"]["top_level_sections_started"] == [
        "visual_groups", "classifications",
    ]
    assert event["raw_usage"]["terminal_top_level_section"] == "classifications"
    assert event["raw_usage"]["terminal_json_property_key"] == "classification_reason"
    assert event["raw_usage"]["terminal_response_ends_inside_string"] is True
    assert event["raw_usage"]["output_token_budget_utilization_percent"] > 0
    assert create_message.call_count==2


def test_integrated_visual_registry_allows_one_physical_page_for_multiple_components():
    payload = {
        "visual_groups": [
            {"group_id": "view_a", "page_number": 1, "location_hint": "left", "visual_description": "first cabinet elevation", "representation_kind": "elevation"},
            {"group_id": "view_b", "page_number": 1, "location_hint": "right", "visual_description": "second cabinet elevation", "representation_kind": "elevation"},
        ],
        "objects": [
            {
                "component_anchor_group_id": "view_a", "transport_label": "Object 1",
                "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
                "visual_identity": "first cabinet",
                "boundary_basis": "first complete envelope",
            },
            {
                "component_anchor_group_id": "view_b", "transport_label": "Object 2",
                "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
                "visual_identity": "second cabinet",
                "boundary_basis": "second complete envelope",
            },
        ],
        "merge_proofs": [],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["view_a", "view_b"],
            "evidence_reason": "one physical sheet contains both separate cabinets",
        }],
    }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image()], regions=[], ocr_package=None,
        )

    assert [item["object_id"] for item in registry["objects"]] == [
        "object-001", "object-002",
    ]
    audit = usage["raw_usage"]["registry_decision_audit"]
    ids = {group["group_id"] for group in audit["visual_groups"]}
    assert ids == {"sheet-1-view-1","sheet-1-view-2"}
    assert {c["group_id"] for c in audit["classifications"] if c["role"]=="Product View"} == ids
    assert [r["core_bbox"] for r in audit["visual_groups"]] == [r["core_bbox"] for r in _visual_registry_payload(payload)["visual_groups"]]


def test_file_review_run_keeps_partner_and_client_roles_separate():
    normalized = _normalize_run(
        {
            "project_name": "Example",
            "design_partner": "Studio A",
            "client": "Developer B",
            "file_quality_label": "detailed_drawings",
        }
    )

    assert normalized["partner"] == "Studio A"
    assert normalized["client"] == "Developer B"
    assert normalized["file_quality"] == "detailed_drawings"




def test_ocr_storage_preserves_full_result_and_detection_context():
    provider_response = {
        "model": "mistral-ocr-4-0",
        "pages": [
            {
                "index": 0,
                "markdown": "QTY 3",
                "header": "PROJECT 472",
                "footer": "PAGE 23",
            }
        ],
        "usage_info": {"pages_processed": 1, "doc_size_bytes": 100},
    }
    package = normalize_mistral_ocr_response(
        provider_response,
        file_name="drawing.pdf",
        file_bytes=b"pdf",
        model="mistral-ocr-4-0",
        elapsed_seconds=1,
    )

    stored = _ocr_storage_usage(package)

    assert stored["provider_usage"]["pages_processed"] == 1
    assert stored["ocr_result"]["raw_response"] == provider_response
    assert "QTY 3" in stored["detection_context"]
    assert "QTY 3" in stored["candidate_ocr_context"]


def test_ocr_storage_can_preserve_actual_spatial_detection_handoff():
    package = {
        "usage": {"pages_processed": 1},
        "pages": [{"page_number": 1}],
        "evidence": {
            "text_blocks": [],
            "literal_items": [
                {
                    "page_number": 1,
                    "source_image_id": "img-0.jpeg",
                    "source_image_bbox": {},
                    "text": "2695",
                    "category": "dimension",
                    "region": "center",
                    "occurrences": 1,
                }
            ],
        },
    }
    context = build_detection_ocr_context(package)

    stored = _ocr_storage_usage(package, detection_context=context)

    assert stored["detection_context"] == context
    assert "2695" in stored["detection_context"]


def test_ocr_failure_falls_back_to_original_file_without_ocr(monkeypatch):
    def fail_ocr(**_kwargs):
        raise RuntimeError("Mistral OCR request failed: timed out")

    monkeypatch.setattr(
        "use_cases.rfq_processing.run_mistral_document_evidence_ocr",
        fail_ocr,
    )

    stored_package, detection_package = _run_optional_ocr(
        file_name="drawing.pdf",
        file_bytes=b"pdf",
    )

    assert detection_package is None
    assert stored_package["status"] == "failed"
    assert "timed out" in stored_package["error"]
    assert build_detection_ocr_context(detection_package) == "OCR text layer: unavailable"


def test_usage_diagnostics_are_batched_for_legacy_schema():
    class Execute:
        def execute(self):
            return None

    class Table:
        def __init__(self):
            self.rows = None

        def insert(self, rows, *, returning):
            assert returning == "minimal"
            self.rows = rows
            return Execute()

    class Client:
        def __init__(self):
            self.target = Table()

        def table(self, name):
            assert name == "agent_usage_events"
            return self.target

    client = Client()
    insert_agent_usage_events(
        client,
        [
            {
                "agent_name": "detection",
                "duration_seconds": 12.5,
                "raw_usage": {"input_tokens": 100},
            },
            {
                "agent_name": "naming",
                "duration_seconds": 2.5,
                "raw_usage": {},
            },
        ],
    )

    assert len(client.target.rows) == 2
    assert "duration_seconds" not in client.target.rows[0]
    assert client.target.rows[0]["raw_usage"]["duration_seconds"] == 12.5
    assert client.target.rows[1]["raw_usage"]["duration_seconds"] == 2.5


def test_deferred_naming_updates_locked_names_and_returns_without_detection_changes(
    monkeypatch,
):
    updates = []
    events = []
    detected_objects = [
        {"object_id": "object-001", "object_name": "Object 1", "quantity": 1}
    ]
    locked_objects = [
        {
            "object_id": "object-001",
            "object_index": "",
            "current_name": "Object 1",
        }
    ]

    monkeypatch.setattr(
        "use_cases.rfq_processing.run_naming_lab_call",
        lambda _locked: {
            "names": [
                {
                    "object_id": "object-001",
                    "name_en": "Display cabinet",
                    "name_original": "",
                }
            ],
            "duration_seconds": 2.25,
            "model": "test-model",
            "input_tokens": 20,
            "output_tokens": 5,
            "validation": {"accepted": True, "violations": []},
        },
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.rename_file_review_object_if_unchanged",
        lambda _client, **kwargs: updates.append(kwargs) or True,
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.insert_agent_usage_event",
        lambda _client, event: events.append(event),
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.fetch_rfq_detected_object_names",
        lambda _client, _run_id: [
            {"object_id": "object-001", "object_name": "Display cabinet"},
        ],
    )

    result = _run_deferred_naming(
        client=object(),
        detected_objects=detected_objects,
        locked_objects=locked_objects,
        company_id="001",
        run_id="run-001",
        file_name="drawing.pdf",
        provisional_project_name="25 items",
    )

    assert result == {
        "status": "succeeded",
        "names": {"object-001": "Display cabinet"},
        "naming_seconds": 2.25,
        "token_cost": 0.000045,
    }
    assert updates[0]["expected_name"] == "Object 1"
    assert updates[0]["company_id"] == "001"
    assert updates[0]["object_name"] == "Display cabinet"
    assert events[0]["raw_usage"]["persistence_audit"]["project_name_fallback"] == {
        "accepted": False,
        "reason": "owned_by_document_identity",
    }
    assert events[0]["operation"] == "locked_object_naming_deferred"
    assert events[0]["raw_usage"]["names"] == {"object-001": "Display cabinet"}
    assert events[0]["raw_usage"]["persistence_audit"]["readback_mismatches"] == []


def test_deferred_naming_never_writes_project_identity(monkeypatch):
    events = []
    detected_objects = [{"object_id": "object-001", "object_name": "Object 01"}]
    locked_objects = [{"object_id": "object-001", "current_name": "Object 01"}]
    monkeypatch.setattr(
        "use_cases.rfq_processing.run_naming_lab_call",
        lambda _locked: {
            "names": [{"object_id": "object-001", "name_en": "Built-in cabinetry", "name_original": ""}],
            "duration_seconds": 1.0,
            "model": "test-model",
            "input_tokens": 1,
            "output_tokens": 1,
            "validation": {"accepted": True, "violations": []},
        },
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.rename_file_review_object_if_unchanged",
        lambda _client, **_kwargs: True,
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.fetch_rfq_detected_object_names",
        lambda _client, _run_id: [{"object_id": "object-001", "object_name": "Built-in cabinetry"}],
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.insert_agent_usage_event",
        lambda _client, event: events.append(event),
    )

    result = _run_deferred_naming(
        client=object(),
        detected_objects=detected_objects,
        locked_objects=locked_objects,
        company_id="001",
        run_id="run-identity-race",
        file_name="cabinet.pdf",
        provisional_project_name="unknown",
    )

    assert result["status"] == "succeeded"
    assert events[0]["raw_usage"]["persistence_audit"]["project_name_fallback"] == {
        "accepted": False,
        "reason": "owned_by_document_identity",
    }


def test_deferred_naming_uses_prebuilt_annotated_source_pages(monkeypatch):
    received: dict = {}
    events = []

    def naming_call(locked, *, visual_pages_by_number=None):
        received["locked"] = locked
        received["pages"] = visual_pages_by_number
        return {
            "names": [{
                "object_id": "object-001", "name_en": "Display cabinet", "name_original": "",
            }],
            "duration_seconds": 1.0,
            "model": "test-model",
            "input_tokens": 1,
            "output_tokens": 1,
            "validation": {"accepted": True, "violations": []},
        }

    monkeypatch.setattr("use_cases.rfq_processing.run_naming_lab_call", naming_call)
    monkeypatch.setattr(
        "use_cases.rfq_processing.rename_file_review_object_if_unchanged",
        lambda _client, **_kwargs: True,
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.fetch_rfq_detected_object_names",
        lambda _client, _run_id: [{"object_id": "object-001", "object_name": "Display cabinet"}],
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.insert_agent_usage_event",
        lambda _client, event: events.append(event),
    )

    result = _run_deferred_naming(
        client=object(),
        detected_objects=[{"object_id": "object-001", "object_name": "Object 01"}],
        locked_objects=[{"object_id": "object-001", "current_name": "Object 01"}],
        company_id="001",
        run_id="run-annotated-pages",
        file_name="drawing.pdf",
        annotated_visual_pages_by_number={3: b"annotated-page"},
    )

    assert result["status"] == "succeeded"
    assert received["pages"] == {3: b"annotated-page"}
    assert events[0]["status"] == "succeeded"


def test_deferred_naming_passes_bounded_object_source_crops(monkeypatch):
    received: dict = {}

    def naming_call(locked, **kwargs):
        received["locked"] = locked
        received.update(kwargs)
        return {
            "names": [{
                "object_id": "object-001", "name_en": "Kitchen", "name_original": "",
                "name_basis": "Sink in elevation.",
                "category_evidence": {
                    "kind": "visual_direct_cue", "cue": "sink",
                    "page_number": 3, "visual_group_id": "view-001",
                },
            }],
            "duration_seconds": 1.0,
            "model": "test-model",
            "input_tokens": 1,
            "output_tokens": 1,
            "validation": {"accepted": True, "violations": []},
        }

    monkeypatch.setattr("use_cases.rfq_processing.run_naming_lab_call", naming_call)
    monkeypatch.setattr(
        "use_cases.rfq_processing.rename_file_review_object_if_unchanged",
        lambda _client, **_kwargs: True,
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.fetch_rfq_detected_object_names",
        lambda _client, _run_id: [{"object_id": "object-001", "object_name": "Kitchen"}],
    )
    monkeypatch.setattr("use_cases.rfq_processing.insert_agent_usage_event", lambda *_args: None)

    result = _run_deferred_naming(
        client=object(),
        detected_objects=[{"object_id": "object-001", "object_name": "Object 01"}],
        locked_objects=[{
            "object_id": "object-001", "current_name": "Object 01",
            "evidence_pages": [3],
        }],
        company_id="001",
        run_id="run-source-crop",
        file_name="drawing.pdf",
        object_source_crops_by_id={"object-001": {
                "page_number": 3, "group_id": "view-001",
                "representation_kind": "elevation", "bytes": b"crop",
        }},
    )

    assert result["status"] == "succeeded"
    assert received["object_source_crops_by_id"]["object-001"]["bytes"] == b"crop"


def test_deferred_naming_records_readback_mismatch_as_failure(monkeypatch):
    events = []
    detected_objects = [{"object_id": "object-003", "object_name": "Object 3"}]
    locked_objects = [{"object_id": "object-003", "current_name": "Object 3"}]
    monkeypatch.setattr(
        "use_cases.rfq_processing.run_naming_lab_call",
        lambda _locked: {
            "names": [{"object_id": "object-003", "name_en": "TV console", "name_original": ""}],
            "duration_seconds": 1.0,
            "model": "test-model",
            "input_tokens": 1,
            "output_tokens": 1,
            "validation": {"accepted": True, "violations": []},
        },
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.rename_file_review_object_if_unchanged",
        lambda _client, **_kwargs: True,
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.fetch_rfq_detected_object_names",
        lambda _client, _run_id: [
            {"object_id": "object-003", "object_name": "Object 3"},
        ],
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.insert_agent_usage_event",
        lambda _client, event: events.append(event),
    )

    result = _run_deferred_naming(
        client=object(),
        detected_objects=detected_objects,
        locked_objects=locked_objects,
        company_id="001",
        run_id="run-003",
        file_name="drawing.pdf",
    )

    assert result["status"] == "failed"
    assert "object-003" in result["error"]
    audit = events[0]["raw_usage"]["persistence_audit"]
    assert audit["readback_mismatches"] == [{
        "object_id": "object-003",
        "requested_name": "TV console",
        "readback_name": "Object 3",
    }]


def test_deferred_naming_records_failure(monkeypatch):
    events = []
    monkeypatch.setattr(
        "use_cases.rfq_processing.run_naming_lab_call",
        lambda _locked: (_ for _ in ()).throw(RuntimeError("provider failed")),
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.insert_agent_usage_event",
        lambda _client, event: events.append(event),
    )

    result = _run_deferred_naming(
        client=object(),
        detected_objects=[],
        locked_objects=[],
        company_id="001",
        run_id="run-001",
        file_name="drawing.pdf",
    )

    assert result["status"] == "failed"
    assert result["error"] == "provider failed"
    assert events[0]["status"] == "failed"
    assert events[0]["raw_usage"]["error"] == "provider failed"


def test_file_review_timings_restore_deferred_naming_duration_and_cycle_tc():
    usage = pd.DataFrame([
        {
            "operation": "rfq_processing_cycle", "status": "succeeded",
            "duration_seconds": None,
            "raw_usage": json.dumps({
                "duration_seconds": 12.3, "ocr_seconds": 1.2,
                "detection_seconds": 9.1, "naming_seconds": 0.0,
            }),
            "total_cost_usd": None,
        },
        {
            "operation": "rfq_detection", "status": "succeeded",
            "duration_seconds": None,
            "raw_usage": {"duration_seconds": 9.1},
            "total_cost_usd": "0.010311",
        },
        {
            "operation": "locked_object_naming_deferred", "status": "succeeded",
            "duration_seconds": None,
            "raw_usage": json.dumps({"duration_seconds": 1.557}),
            "total_cost_usd": "0.003294",
        },
    ])

    assert _latest_runtime_timings(usage) == {
        "ocr_seconds": 1.2,
        "detection_seconds": 9.1,
        "naming_seconds": 1.557,
        "token_cost": 0.010311,
        "detection_cost": 0.010311,
        "full_cost": 0.013605,
        "naming_status": "succeeded",
        "total_seconds": 12.3,
    }


def test_file_review_name_is_trimmed_and_saved_immediately(monkeypatch):
    updates = []
    audits = []
    client = object()
    monkeypatch.setattr(
        "use_cases.rfq_processing.get_supabase_client",
        lambda: client,
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.update_rfq_detected_object",
        lambda actual_client, **kwargs: updates.append((actual_client, kwargs)),
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing._queue_object_name_write_audit",
        lambda **kwargs: audits.append(kwargs),
    )

    saved_name = save_file_review_object_name(
        run_id="run-001",
        object_id="object-001",
        object_name="  Reception desk  ",
    )

    assert saved_name == "Reception desk"
    assert updates == [
        (
            client,
            {
                "run_id": "run-001",
                "object_id": "object-001",
                "values": {"object_name": "Reception desk"},
            },
        )
    ]
    assert audits == [{
        "company_id": "001",
        "run_id": "run-001",
        "object_id": "object-001",
        "expected_name": None,
        "requested_name": "Reception desk",
        "write_source": "file_review_legacy_direct",
    }]


def test_file_review_project_metadata_is_trimmed_and_saved_without_catalog_writes(monkeypatch):
    updates = []
    client = object()
    monkeypatch.setattr("use_cases.rfq_processing.get_supabase_client", lambda: client)
    monkeypatch.setattr(
        "use_cases.rfq_processing.update_rfq_run",
        lambda actual_client, **kwargs: updates.append((actual_client, kwargs)),
    )

    saved = save_file_review_run_metadata(
        run_id="run-001",
        values={
            "project_name": "  Restaurant Olen  ",
            "partner": "  Bureau Yolochka  ",
            "client": "  Restaurant Group LLC  ",
        },
    )

    assert saved == {
        "project_name": "Restaurant Olen",
        "partner": "Bureau Yolochka",
        "client": "Restaurant Group LLC",
    }
    assert updates == [
        (
            client,
            {
                "run_id": "run-001",
                "values": {
                    "project_name": "Restaurant Olen",
                    "design_partner": "Bureau Yolochka",
                    "client": "Restaurant Group LLC",
                },
            },
        )
    ]


def test_file_review_project_metadata_rejects_unknown_fields_and_empty_values(monkeypatch):
    monkeypatch.setattr("use_cases.rfq_processing.get_supabase_client", lambda: object())

    with pytest.raises(ValueError, match="Project Name cannot be empty"):
        save_file_review_run_metadata(
            run_id="run-001",
            values={"project_name": "  ", "untrusted": "ignored"},
        )

    with pytest.raises(ValueError, match="No editable"):
        save_file_review_run_metadata(
            run_id="run-001",
            values={"untrusted": "ignored"},
        )


def test_v667_same_page_membership_queue_is_complete_only_for_retained_object_evidence():
    pairs, audit = finalize_detection_same_page_membership_queue(
        visual_groups=[
            {"group_id": "view-1", "page_number": 1, "evidence_class": "object_evidence"},
            {"group_id": "view-2", "page_number": 1, "evidence_class": "object_evidence"},
            {"group_id": "view-3", "page_number": 1, "evidence_class": "object_evidence"},
            {"group_id": "context-1", "page_number": 1, "evidence_class": "document_context"},
            {"group_id": "view-4", "page_number": 2, "evidence_class": "object_evidence"},
            {"group_id": "floor-1", "page_number": 2, "evidence_class": "floor_plan"},
        ],
    )

    assert pairs == [
        ("view-1", "view-2"),
        ("view-1", "view-3"),
        ("view-2", "view-3"),
    ]
    assert audit["basis"] == "post_discovery_retained_object_evidence"
    assert audit["counts_by_page"] == {"1": 3, "2": 1}
    assert audit["required_same_page_pair_count"] == 3


def _run_island_membership(types):
    from io import BytesIO
    from PIL import Image, ImageDraw
    from island_fixture import card, sheet, image, mock_response
    from agents import anthropic_adapter as aa

    page = image()
    if "technical_3d" in types:
        # Provide the depth edges of the declared view so a blank fixture
        # does not itself require a classification review.
        drawing = Image.new("RGB", (400, 300), "white")
        pen = ImageDraw.Draw(drawing)
        for i, kind in enumerate(types):
            x = 16 + 100 * i
            pen.rectangle((x, 34, x + 52, 74), outline="black", width=2)
            if kind == "technical_3d":
                pen.line([(x, 34), (x+20, 16), (x+72, 16), (x+72, 56), (x+52, 74)], fill="black", width=2)
                pen.line([(x+52, 34), (x+72, 16)], fill="black", width=2)
        buf = BytesIO()
        drawing.save(buf, "PNG")
        page = buf.getvalue()

    captured=[]
    def stream(client,**request):
        fields=request["output_config"]["format"]["schema"]["properties"]
        captured.append(tuple(fields))
        value={k:[] for k in fields}
        if "sheets" in fields:
            value["sheets"]=[sheet(*(card(t,b=(10+100*i,10,100+100*i,80)) for i,t in enumerate(types)))]
        return mock_response(value, request["model"])
    hooks=aa.DetectionRegistryHooks(stream,aa.normalize_detection_visual_map_group_ids,
        aa.compile_detection_v5_semantic_facts,aa.compile_detection_v5_merge_edges,
        lambda **kw:5000,membership_inventory=lambda *args:None)
    with patch.object(aa,'get_anthropic_client',return_value=object()):
        _,registry,usage=aa.run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf",company_id="001",file_bytes=b"pdf",page_images=[page],
            regions=[],ocr_package={},review_hooks=hooks)
    return captured,registry,usage["raw_usage"]

def test_membership_compares_every_same_sheet_pair_independently_of_grouping():
    from itertools import combinations
    calls,registry,report=_run_island_membership(["front_elevation","rear_elevation","top_view"])
    assert len(calls)==2
    assert len(registry["objects"])==3
    queue=report["dimension_graph_audit"]["v6_67_review_same_page_queue"]
    pairs=[(r["group_id_a"],r["group_id_b"]) for r in queue["required_same_page_pairs"]]
    assert len(pairs)==queue["required_same_page_pair_count"]==3
    assert set(pairs)==set(combinations(sorted(report["issued_view_ids"]),2))


def test_isometric_membership_uses_primary_attachment_without_extra_requests():
    calls,registry,report=_run_island_membership(["front_elevation","technical_3d"])
    assert len(calls)==2
    assert len(report["issued_view_ids"])==2
    assert "presentation_render_decisions" not in calls[-1]
    assert len(registry["objects"])==2
    assert report["excluded_presentation_render_group_ids"]==[]


@pytest.mark.parametrize("kind",["render","photograph"])
def test_presentation_render_without_technical_match_never_creates_registry_object(kind):
    calls,registry,report=_run_island_membership([kind])
    assert len(calls)==2
    assert registry["objects"]==[]
    assert report["excluded_presentation_render_group_ids"]==["sheet-1-view-1"]
    assert report["island_verification"]["islands"]["sheet-1-view-1"]["role"]=="Supporting Evidence"
