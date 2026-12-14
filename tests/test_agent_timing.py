import copy
from contextlib import nullcontext
from inspect import getsource
from io import BytesIO
import json
from pathlib import Path
from threading import Barrier, Event
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import anthropic
import httpx
import pandas as pd
import pytest
from PIL import Image

from agents.anthropic_adapter import (
    _discard_non_object_visual_registry_groups,
    _validate_and_apply_visual_registry_classifications,
    _apply_reference_root_suffixes,
    DEFAULT_CLAUDE_DETECTION_MODEL,
    DetectionVisualRegistryValidationError,
    validate_detection_v5_discovery_page_coverage,
    DETECTION_LOCKED_EVIDENCE_HANDOFF_TEMPERATURE,
    DETECTION_V613_PROPOSAL_TRUNCATION_RETRY_MAX_TOKENS,
    DETECTION_V634_ADA_DISCOVERY_MODEL,
    DETECTION_V611_SCOPE_OBSERVATION_MAX_CHARS,
    DETECTION_V843_ASSEMBLY_SCOPE_COMPACTION_PROMPT_VERSION,
    DETECTION_V842_SAFE_NON_RENDER_DECISION_PROMPT_VERSION,
    DETECTION_V847_STAR_HYPOTHESIS_COMPONENTS_VERSION,
    DETECTION_V848_PARALLEL_MEMBERSHIP_VERSION,
    DETECTION_V713_MEMBERSHIP_REVIEW_MAX_STREAM_SECONDS,
    apply_benchmark_run_suffix,
    build_agent_usage_event,
    build_detection_ocr_context,
    build_detection_v5_membership_page_context_images,
    build_detection_v5_registry_visual_sources,
    build_detection_system_content,
    build_detection_user_text,
    build_uploaded_file_content_block,
    create_claude_message,
    create_claude_message_streamed,
    extract_detection_document_dimension_unit_profile,
    extract_detection_page_drawing_codes,
    finalize_detection_same_page_membership_queue,
    normalize_detection_identity_fields,
    normalize_detection_v610_evidence_review_decisions,
    normalize_detection_v69_reconciliation_decisions,
    normalize_detection_v611_document_scope_group_ids,
    run_anthropic_detection_agent,
    run_anthropic_detection_visual_registry_agent,
    select_detection_v645_discovery_output_max_tokens,
    select_detection_v645_membership_output_max_tokens,
    validate_optional_detection_v611_document_scope,
    validate_detection_v611_document_scope,
)
from agents.schemas.detection_registry_schema import (
    REFERENCE_RELATIONSHIP,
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


def _visual_registry_response_sequence(payload):
    """Return separate Discovery and Membership Review fixtures."""
    proposal = _visual_registry_payload(payload)
    return [
        json.dumps(proposal),
        json.dumps({
            "object_hypotheses": copy.deepcopy(proposal.get("object_hypotheses", [])),
            "presentation_render_decisions": [],
        }),
    ]


def test_document_dimension_unit_profile_requires_one_explicit_unit_across_document():
    profile = extract_detection_document_dimension_unit_profile({
        "pages": [
            {"page_number": 1, "blocks": [{"content": "H=260 ס\"מ; panel thickness 18 mm"}]},
            {"page_number": 2, "images": [{"image_annotation": {"text": "W=331 cm"}}]},
        ],
    })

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
    })

    assert conflicting_profile["unit"] == "unknown"
    assert conflicting_profile["status"] == "conflicting_explicit_document_units"


def test_v611_document_scope_candidate_needs_a_real_view_relationship():
    groups = [
        {"group_id": "overview", "page_number": 1},
        {"group_id": "detail", "page_number": 2},
    ]
    decision = validate_detection_v611_document_scope({
        "classification": "assembly_set_candidate",
        "root_group_ids": ["overview"],
        "witnesses": [{
            "kind": "overview_detail_hierarchy",
            "group_ids": ["overview", "detail"],
            "observation": "The second drawing is an interior carcass detail of the overall cabinet.",
        }],
    }, visual_groups=groups)

    assert decision["decision"] == "assembly_set_candidate"
    assert decision["affects_membership"] is False
    assert decision["dimension_mismatch_policy"] == (
        "non_comparable_unless_finished_envelopes_conflict"
    )

    with pytest.raises(ValueError, match="lacks a relationship witness"):
        validate_detection_v611_document_scope({
            "classification": "assembly_set_candidate",
            "root_group_ids": ["overview"],
            "witnesses": [{
                "kind": "document_set_continuity",
                "group_ids": ["overview", "detail"],
                "observation": "The sheets share one title block.",
            }],
        }, visual_groups=groups)


def test_v843_compacts_only_assembly_scope_audit_prose_to_shared_limit():
    groups = [
        {"group_id": "overview", "page_number": 1},
        {"group_id": "detail", "page_number": 2},
    ]
    overlong_observation = (
        "The overview elevation and the connected detail document one "
        "commissioned cabinet assembly with shared dimensions, materials, "
        "hardware references, installation interfaces, and component hierarchy."
    )
    assert len(overlong_observation) > DETECTION_V611_SCOPE_OBSERVATION_MAX_CHARS

    decision = validate_detection_v611_document_scope({
        "classification": "assembly_set_candidate",
        "root_group_ids": ["overview"],
        "witnesses": [{
            "kind": "overview_detail_hierarchy",
            "group_ids": ["overview", "detail"],
            "observation": overlong_observation,
        }],
    }, visual_groups=groups)

    observation = decision["witnesses"][0]["observation"]
    assert len(observation) <= DETECTION_V611_SCOPE_OBSERVATION_MAX_CHARS
    assert overlong_observation.startswith(observation)
    assert observation == observation.rstrip()
    assert decision["witnesses"][0]["group_ids"] == ["overview", "detail"]

    at_limit_observation = "x" * DETECTION_V611_SCOPE_OBSERVATION_MAX_CHARS
    at_limit_decision = validate_detection_v611_document_scope({
        "classification": "assembly_set_candidate",
        "root_group_ids": ["overview"],
        "witnesses": [{
            "kind": "overview_detail_hierarchy",
            "group_ids": ["overview", "detail"],
            "observation": at_limit_observation,
        }],
    }, visual_groups=groups)
    assert at_limit_decision["witnesses"][0]["observation"] == at_limit_observation

    with pytest.raises(ValueError, match="exceeds its compact contract"):
        validate_detection_v611_document_scope({
            "classification": "ordinary_object_set",
            "root_group_ids": [],
            "witnesses": [{
                "kind": "overview_detail_hierarchy",
                "group_ids": ["overview", "detail"],
                "observation": overlong_observation,
            }],
        }, visual_groups=groups)


def test_v626_normalizes_document_scope_ids_to_registry_view_ids():
    scope = {
        "version": "detection_v6_11_document_scope_observation",
        "decision": "assembly_set_candidate",
        "root_group_ids": ["IG-P1-002"],
        "witnesses": [{
            "kind": "overview_detail_hierarchy",
            "group_ids": ["IG-P1-002", "IG-P2-001"],
            "observation": "Overview and detail belong to the same cabinet set.",
        }],
    }

    normalized = normalize_detection_v611_document_scope_group_ids(
        scope,
        group_id_mapping={"IG-P1-002": "view-002", "IG-P2-001": "view-003"},
    )

    assert normalized is not scope
    assert normalized["root_group_ids"] == ["view-002"]
    assert normalized["witnesses"][0]["group_ids"] == ["view-002", "view-003"]
    assert scope["root_group_ids"] == ["IG-P1-002"]


def test_v627_invalid_optional_scope_disables_compilation_without_losing_registry():
    groups = [
        {"group_id": "overview", "page_number": 1},
        {"group_id": "detail", "page_number": 2},
    ]

    decision, error = validate_optional_detection_v611_document_scope({
        "classification": "assembly_set_candidate",
        "root_group_ids": ["overview"],
        "witnesses": [{
            "kind": "overview_detail_hierarchy",
            "group_ids": ["overview", "hallucinated-group"],
            "observation": "The second drawing is a detail of the overall cabinet.",
        }],
    }, visual_groups=groups)

    assert decision is None
    assert error == "V6.11 document scope witness references an unknown group"


def test_v628_scope_witness_keeps_five_existing_groups_without_selection():
    groups = [
        {"group_id": f"view-{index:03d}", "page_number": index}
        for index in range(1, 6)
    ]

    decision, error = validate_optional_detection_v611_document_scope({
        "classification": "assembly_set_candidate",
        "root_group_ids": ["view-001"],
        "witnesses": [
            {
                "kind": "document_set_continuity",
                "group_ids": [group["group_id"] for group in groups],
                "observation": "Five authored sheets document one bounded assembly.",
            },
            {
                "kind": "overview_detail_hierarchy",
                "group_ids": ["view-001", "view-003"],
                "observation": "The cited overview and elevation show the same assembly.",
            },
        ],
    }, visual_groups=groups)

    assert error is None
    assert decision is not None
    assert decision["witnesses"][0]["group_ids"] == [
        "view-001", "view-002", "view-003", "view-004", "view-005",
    ]


def test_v628_scope_witness_reports_group_limit_separately_from_unknown_id():
    groups = [
        {"group_id": f"view-{index:03d}", "page_number": index}
        for index in range(1, 10)
    ]

    decision, error = validate_optional_detection_v611_document_scope({
        "classification": "assembly_set_candidate",
        "root_group_ids": ["view-001"],
        "witnesses": [{
            "kind": "document_set_continuity",
            "group_ids": [group["group_id"] for group in groups],
            "observation": "Nine authored sheets document one bounded assembly.",
        }],
    }, visual_groups=groups)

    assert decision is None
    assert error == "V6.11 document scope witness exceeds the group limit"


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

    contexts, audit = build_detection_v5_membership_page_context_images(
        page_images=[encoded.getvalue()], page_numbers={1, 2},
    )

    assert audit == [{"page_number": 2, "reason": "page unavailable"}]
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


def test_v645_large_file_requests_start_with_capacity_for_their_response_shape():
    assert select_detection_v645_discovery_output_max_tokens(30) == 8_192
    assert select_detection_v645_discovery_output_max_tokens(37) == 12_288
    assert select_detection_v645_discovery_output_max_tokens(49) == 12_288
    assert select_detection_v645_membership_output_max_tokens(64) == 6_144
    assert select_detection_v645_membership_output_max_tokens(96) == 12_288


def test_ordinary_discovery_uses_the_same_planned_output_capacity_as_batches():
    source = getsource(run_anthropic_detection_visual_registry_agent)

    assert "proposal_output_max_tokens = select_detection_v645_discovery_output_max_tokens(" in source
    assert "max_tokens=proposal_output_max_tokens" in source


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


def test_detection_input_cache_is_disabled_by_default_and_can_be_enabled():
    system = build_detection_system_content()
    document = build_uploaded_file_content_block("drawing.pdf", b"pdf")
    user_text = build_detection_user_text("drawing.pdf", "001")

    assert "cache_control" not in system[0]
    assert "commercial object" in system[0]["text"].lower()
    assert "cache_control" not in document
    assert "DETECTION PROMPT:" not in user_text

    cached_system = build_detection_system_content(cache_enabled=True)
    cached_document = build_uploaded_file_content_block(
        "drawing.pdf",
        b"pdf",
        cache_enabled=True,
    )
    assert cached_system[0]["cache_control"] == {"type": "ephemeral"}
    assert cached_document["cache_control"] == {"type": "ephemeral"}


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


def test_locked_evidence_handoff_uses_temperature_zero_and_records_it():
    payload = {
        "rfq_run": {
            "run_id": "run-1", "company_id": "company-1", "project_name": "Project",
            "file_name": "drawing.pdf", "source_type": "pdf", "design_partner": "unknown",
            "client": "unknown", "author": "unknown", "document_date": "unknown",
            "pages_detected": 1, "language": "en", "file_quality_level": 3,
            "file_quality_label": "detailed_drawings", "file_quality_confidence": 90,
            "file_quality_notes": "", "status": "intake_parsed", "created_at": "unknown",
        },
        "detected_objects": [{
            "run_id": "run-1", "company_id": "company-1", "object_id": "object-001",
            "object_name": "Object 1", "quantity": 1, "quantity_explicit": False,
            "review_required": False, "evidence_pages": "1", "approved": False,
            "created_at": "unknown",
            "evidence_page_refs": [{
                "page_number": 1, "source_label": "P1",
                "regions": [{"top_left_x": 1, "top_left_y": 2, "bottom_right_x": 30, "bottom_right_y": 40}],
            }],
        }],
    }
    requested_temperatures = []

    def fake_create(*_args, temperature, **_kwargs):
        requested_temperatures.append(temperature)
        return _Response(), {
            "request_started_at": "2026-10-18T00:00:00+00:00",
            "request_finished_at": "2026-10-18T00:00:01+00:00",
        }

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            side_effect=fake_create,
        ),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", return_value=json.dumps(payload)),
    ):
        result = run_anthropic_detection_agent(
            file_name="drawing.pdf", company_id="company-1", file_bytes=b"pdf",
            page_images=[b"page"], model="model", locked_registry={"objects": []},
        )

    assert requested_temperatures == [DETECTION_LOCKED_EVIDENCE_HANDOFF_TEMPERATURE]
    raw_usage = result["_agent_usage"]["raw_usage"]
    assert raw_usage["temperature"] == 0.0
    assert raw_usage["request_fingerprint"]


@pytest.mark.parametrize(("model", "category", "initial_budget", "retry_budget"), [
    ("model", None, 8192, DETECTION_V613_PROPOSAL_TRUNCATION_RETRY_MAX_TOKENS),
    ("claude-haiku-5-5", "ordinary_object_set", 8192, 12288),
])
def test_integrated_visual_registry_retries_only_a_proven_truncated_proposal(
    model, category, initial_budget, retry_budget,
):
    proposal = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "view_a", "page_number": 1, "location_hint": "left",
            "visual_description": "one cabinet", "representation_kind": "elevation",
        }],
    })
    if category:
        for field in ("object_hypotheses", "semantic_facts", "document_scope"):
            proposal.pop(field)
        proposal["page_coverage"] = {"1": ["view_a"]}
    requested_budgets = []

    def response_with_output_tokens(output_tokens):
        return SimpleNamespace(
            usage=SimpleNamespace(input_tokens=100, output_tokens=output_tokens),
            model="claude-haiku-4-5-20251001",
        )

    def fake_create(*_args, max_tokens, **kwargs):
        requested_budgets.append(max_tokens)
        if category and len(requested_budgets) <= 2:
            assert kwargs["thinking"] == {"type": "disabled"}
        else:
            assert "thinking" not in kwargs
        output_tokens = initial_budget if len(requested_budgets) == 1 else 20
        return response_with_output_tokens(output_tokens), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.select_detection_v645_discovery_output_max_tokens", return_value=initial_budget),
        patch("agents.anthropic_adapter.create_claude_message_streamed", side_effect=fake_create),
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=[
                '{"visual_groups":[{"group_id":"partial',
                json.dumps(proposal),
                json.dumps({"object_hypotheses": [], "presentation_render_decisions": []}),
            ],
        ),
    ):
        _, _, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None, model=model,
            document_category=category,
        )

    assert requested_budgets == [
        initial_budget,
        retry_budget,
        6144,
    ]
    retry = usage["raw_usage"]["v6_13_proposal_truncation_retry"]
    assert retry["attempted"] is True
    assert retry["reason"] == "initial_response_hit_budget_inside_json_string"
    assert len(retry["attempts"]) == 2
    assert usage["output_tokens"] == initial_budget + 40


def test_integrated_visual_registry_returns_map_and_locked_objects_in_one_call():
    payload = {
        "visual_groups": [{
            "group_id": "view_a", "page_number": 1, "location_hint": "left",
            "visual_description": "one cabinet", "representation_kind": "perspective",
        }],
        "objects": [{
            "component_anchor_group_id": "view_a", "transport_label": "Object 1",
            "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
            "visual_identity": "one cabinet", "boundary_basis": "one complete product",
        }],
        "merge_proofs": [],
        "page_coverage": [{
            "page_number": 1, "component_anchor_group_ids": ["view_a"],
            "evidence_reason": "cabinet view",
        }],
    }
    requested_budgets = []
    requested_temperatures = []

    def fake_create(*_args, max_tokens, temperature, **_kwargs):
        requested_budgets.append(max_tokens)
        requested_temperatures.append(temperature)
        return _Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        }

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", side_effect=fake_create),
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        visual_map, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )

    assert requested_budgets == [8192, 6144]
    assert requested_temperatures == [0.0, 0.0]
    assert visual_map["visual_groups"][0]["group_id"] == "view-001"
    assert visual_map["_registry_owned_evidence"] == [{
        "group_id": "view-001", "page_number": 1,
        "bbox": {
            "top_left_x": 10, "top_left_y": 10,
            "bottom_right_x": 15, "bottom_right_y": 20,
        },
        "representation_kind": "perspective",
        "visual_description": "one cabinet",
    }]
    assert registry["objects"][0]["visual_group_ids"] == ["view-001"]
    assert registry["objects"][0]["estimation_evidence_pages"] == [1]
    assert usage["operation"] == "rfq_detection_visual_registry"
    assert usage["raw_usage"]["temperature"] == 0.0
    assert usage["raw_usage"]["registry_decision_audit"] == _visual_registry_payload(payload)
    assert usage["raw_usage"]["classification_decisions"] == [{
        "group_id": "view_a",
        "page_number": 1,
        "evidence_class": "object_evidence",
        "representation_kind": "perspective",
        "classification_reason": "The depiction directly shows a fabricated object or its construction.",
    }]


@pytest.mark.parametrize("source_count", [95, 96, 102, 1000])
@pytest.mark.parametrize("category", [None, "ordinary_object_set"])
def test_membership_provider_schema_keeps_all_issued_references_without_size_cutoff(
    monkeypatch, source_count, category,
):
    from jsonschema import ValidationError, validate
    from agents.anthropic_adapter import _prepare_claude_request

    proposal = _visual_registry_payload({"visual_groups": [{
        "group_id": "raw-view", "page_number": 1, "location_hint": "left",
        "visual_description": "one cabinet", "representation_kind": "front_elevation",
    }]})
    if category:
        for field in ("object_hypotheses", "semantic_facts", "document_scope"):
            proposal.pop(field)
        proposal["page_coverage"] = {"1": ["raw-view"]}
    facts = [{
        "fact_id": f"SF{index:05d}", "page_number": 1,
        "text": f"Source caption {index}", "kind": "literal:text", "source": "mistral_ocr",
        "bbox": {"top_left_x": 10, "top_left_y": 10, "bottom_right_x": 15, "bottom_right_y": 20},
    } for index in range(1, source_count + 1)]
    issued = {fact["fact_id"] for fact in facts}

    def compact_inventory(page_readings, annotations, *, aliases=None, shown_fact_ids=None):
        # Isolate the schema boundary from the text formatter's own character
        # budget. Every injected visible ID belongs to the real test inventory.
        assert {row["fact_id"] for row in page_readings} == issued
        shown_fact_ids.update(issued)
        return "SOURCE REFERENCES: " + " ".join(sorted(issued))

    monkeypatch.setattr("agents.anthropic_adapter.build_detection_page_evidence_inventory", lambda _: facts)
    monkeypatch.setattr("agents.anthropic_adapter.format_supplemental_membership", compact_inventory)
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
        _, registry, _ = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None,
            model="claude-haiku-5-5", document_category=category,
        )
    assert create.call_count == 2
    assert len(registry["objects"]) == 1
    # Ordinary preprocessing and SDK preparation have both run before this
    # assertion; inspect the final schema rather than an isolated enum helper.
    request = _prepare_claude_request(copy.deepcopy(create.call_args_list[1].kwargs))
    props = request["output_config"]["format"]["schema"]["properties"]
    assert 'presentation_render_decisions' not in props  # No render Views were issued.
    reference = props["object_hypotheses"]["items"]["properties"]["evidence"]["items"]["properties"]["source_fact_ids"]["items"]
    assert issued <= set(reference["enum"])
    view_ids = props['object_hypotheses']['items']['properties']['group_ids']['items']['enum']
    assert {f'registry_view:{view_id}' for view_id in view_ids} <= set(reference['enum'])
    assert len([value for value in reference["enum"] if value.startswith("SF")]) == source_count
    validate("SF00086", reference)
    validate(f"SF{source_count:05d}", reference)
    for invalid in ("V7-001 SF00086", "SF 00086", "SF00086:V7-001", "SF99999"):
        with pytest.raises(ValidationError):
            validate(invalid, reference)


def test_integrated_visual_registry_omits_scope_from_ordinary_contract():
    payload = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "view_a", "page_number": 1, "location_hint": "left",
            "visual_description": "one cabinet", "representation_kind": "perspective",
        }],
    })
    payload.pop("document_scope")
    provider_calls = []

    def fake_create(*_args, **kwargs):
        provider_calls.append(kwargs)
        return _Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", side_effect=fake_create),
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=[json.dumps(payload), json.dumps({"object_hypotheses": [], "presentation_render_decisions": []})],
        ),
    ):
        _, _, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
            document_category="ordinary_object_set",
        )

    proposal_call = provider_calls[0]
    proposal_schema = proposal_call["output_config"]["format"]["schema"]
    assert "document_scope" not in proposal_schema["required"]
    assert "document_scope" not in proposal_schema["properties"]
    assert "document_scope" not in json.dumps(proposal_call["system"])
    review_call = provider_calls[1]
    assert review_call["max_stream_seconds"] == (
        DETECTION_V713_MEMBERSHIP_REVIEW_MAX_STREAM_SECONDS
    )
    assert usage["raw_usage"]["v6_11_document_scope"] is None


@pytest.mark.parametrize("recovery_succeeds", [True, False])
def test_ordinary_discovery_verifies_source_conflicts_before_membership(recovery_succeeds):
    def group(group_id, page, x, kind):
        bbox = {"top_left_x": x, "top_left_y": 10, "bottom_right_x": x + 10, "bottom_right_y": 20}
        return {
            "group_id": group_id, "page_number": page, "location_hint": "middle",
            "visual_description": "one depiction", "representation_kind": kind,
            "bbox": bbox, "core_bbox": bbox,
        }

    def discovery(groups, pages):
        payload = _visual_registry_payload({"visual_groups": groups})
        for field in ("object_hypotheses", "semantic_facts", "document_scope"):
            payload.pop(field)
        payload["page_coverage"] = {
            str(page): [item["group_id"] for item in groups if item["page_number"] == page]
            for page in pages
        }
        return payload

    overview = group("cover", 1, 10, "title_block")
    render = group("render", 2, 30, "presentation_render")
    recovered = [group("elevation", 2, 30, "elevation"),
                 group("detail", 2, 60, "section"), group("plan", 3, 90, "plan")]
    candidates = [
        {"candidate_region_id": f"CR-{i}", "page_number": item["page_number"],
         "bbox": item["bbox"], "basis": "mistral_graphic_region", "source_fact_ids": []}
        for i, item in enumerate([overview, *recovered], start=1)
    ]
    diagnostics = {"request_started_at": "2026-10-16T00:00:00+00:00",
                   "request_finished_at": "2026-10-16T00:00:01+00:00"}
    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.build_detection_fusion_candidate_regions", return_value=candidates),
        patch("agents.anthropic_adapter.build_detection_conflict_targets", return_value=[]),
        patch("agents.anthropic_adapter.create_claude_message_streamed",
              return_value=(_Response(), diagnostics)) as stream,
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=[
            json.dumps(discovery([overview, render], [1, 2, 3])),
            json.dumps(discovery(recovered if recovery_succeeds else [], [2, 3] if recovery_succeeds else [])),
            json.dumps({"object_hypotheses": [], "presentation_render_decisions": []}),
        ]),
        (nullcontext() if recovery_succeeds else pytest.raises(
            DetectionVisualRegistryValidationError, match="could not verify every page",
        )) as failure,
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"one", b"two", b"three"], regions=[], ocr_package=None,
            model="claude-haiku-5-5", document_category="ordinary_object_set",
        )

    if not recovery_succeeds:
        assert stream.call_count == 2
        gaps = failure.value.usage_event["raw_usage"]["discovery_coverage_gaps"]
        assert gaps["unresolved_pages"] == [2, 3]
        return
    assert stream.call_count == 3
    assert [call.kwargs.get("thinking") for call in stream.call_args_list] == [
        {"type": "disabled"}, {"type": "disabled"}, None,
    ]
    recovery = usage["raw_usage"]["v8_4_11_discovery_coverage_recovery"]
    assert [row["recovered_pages"] for row in recovery] == [[2, 3]]
    assert usage["input_tokens"] == 300
    assert sorted(obj["identity_pages"] for obj in registry["objects"]) == [[2], [2], [3]]


@pytest.mark.parametrize(("recovery_outcome", "batched"), [
    ("recovered", False), ("omitted", False), ("timeout", False), ("recovered", True),
    ("wrong_count", False), ("wrong_count", True), ("lost_view", True),
])
def test_ordinary_discovery_requires_every_page_before_membership(recovery_outcome, batched):
    def discovery(*, view_pages, covered_pages):
        groups = [
            {
                "group_id": f"view-{page}", "page_number": page,
                "location_hint": "centre", "visual_description": "independent elevation",
                "representation_kind": "elevation",
            }
            for page in view_pages
        ]
        payload = _visual_registry_payload({"visual_groups": groups})
        for field in ("object_hypotheses", "semantic_facts", "document_scope"):
            payload.pop(field)
        payload["page_coverage"] = {
            str(page): int(page in view_pages) for page in covered_pages
        }
        return json.dumps(payload)

    diagnostics = {
        "request_started_at": "2026-10-16T00:00:00+00:00",
        "request_finished_at": "2026-10-16T00:00:01+00:00",
    }
    recover_last_page = recovery_outcome in {"recovered", "wrong_count"}
    partial = recovery_outcome == "lost_view"
    recovery = discovery(view_pages=[11], covered_pages=[11]) if recover_last_page else discovery(
        view_pages=[], covered_pages=[],
    )
    discovery_replies = [
        discovery(view_pages=[3], covered_pages=range(1, 7)),
        discovery(view_pages=[10], covered_pages=range(7, 11)),
    ] if batched else [discovery(view_pages=[3, 10], covered_pages=range(1, 11))]
    if recovery_outcome in {"wrong_count", "lost_view"}:
        last = json.loads(discovery_replies[-1])
        if recovery_outcome == "lost_view":
            original = json.loads(discovery(view_pages=[11], covered_pages=[11]))
            last["visual_groups"] += original["visual_groups"]
            last["classifications"] += original["classifications"]
            recovery = discovery(view_pages=[], covered_pages=[11])
        last["page_coverage"]["11"] = 2
        discovery_replies[-1] = json.dumps(last)
    retry_index = len(discovery_replies)
    replies = [
        *discovery_replies,
        recovery,
        json.dumps({"object_hypotheses": [], "presentation_render_decisions": []}),
    ]
    responses = [(_Response(), diagnostics)] * len(replies)
    if recovery_outcome == "timeout":
        responses[retry_index] = anthropic.APITimeoutError(
            request=httpx.Request("POST", "https://api.anthropic.com"),
        )
        del replies[retry_index]
    batches = [
        {"page_numbers": list(range(1, 7)), "estimated_tokens": 100_000},
        {"page_numbers": list(range(7, 12)), "estimated_tokens": 100_000},
    ]
    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.build_detection_v641_full_page_discovery_batches",
              return_value=(batches, 200_000) if batched else ([], 10_000)),
        patch("agents.anthropic_adapter._v641_count_input_tokens", return_value=100_000),
        patch("agents.anthropic_adapter.build_detection_fusion_candidate_regions", return_value=[]),
        patch("agents.anthropic_adapter.build_detection_conflict_targets", return_value=[]),
        patch("agents.anthropic_adapter.create_claude_message_streamed", side_effect=responses) as stream,
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=replies),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"] * 11, regions=[], ocr_package=None,
            model="claude-haiku-5-5", document_category="ordinary_object_set",
        )

    assert stream.call_count == retry_index + 2
    expected_batches = [list(range(1, 7)), list(range(7, 12))] if batched else [list(range(1, 12))]
    # Initial HTTP requests can start in either order. Recovery still runs last.
    initial = sorted(stream.call_args_list[:retry_index], key=lambda call:
        call.kwargs["output_config"]["format"]["schema"]["properties"]["sheets"]["items"]["properties"]["page_number"]["enum"][0])
    for call, pages in zip([*initial, stream.call_args_list[retry_index]], [*expected_batches, [11]], strict=True):
        schema = call.kwargs["output_config"]["format"]["schema"]["properties"]["sheets"]["items"]
        assert schema["properties"]["page_number"]["enum"] == pages
        assert set(schema["required"]) == {"page_number", "views"}
        assert call.kwargs["thinking"] == {"type": "disabled"}
    retry_content = stream.call_args_list[retry_index].kwargs["messages"][0]["content"]
    assert sum(block["type"] == "image" for block in retry_content) == 1
    assert any("page 11" in block.get("text", "").lower() for block in retry_content)
    if recover_last_page or partial:
        assert sorted(obj["identity_pages"] for obj in registry["objects"]) == [[3], [10], [11]]
    else:
        assert sorted(obj["identity_pages"] for obj in registry["objects"]) == [[3], [10]]
    gaps = usage["raw_usage"]["discovery_coverage_gaps"]
    if not recover_last_page:
        assert gaps.pop("review_pages") == [11]
    if recovery_outcome in {"wrong_count", "lost_view"}:
        assert gaps.pop("receipt_issues")[0]["reason"] == "island_count_mismatch"
    assert gaps == {
        "expected_pages": list(range(1, 12)),
        "returned_pages": list(range(1, 11)),
        "omitted_pages": [11],
        "confirmed_pages": list(range(1, 12 if recover_last_page else 11)),
        "unresolved_pages": [] if recover_last_page else [11],
    }
    if recovery_outcome == "timeout":
        assert usage["raw_usage"]["v8_4_11_discovery_coverage_recovery"][0]["error"].startswith("APITimeoutError")


@pytest.mark.parametrize(("batched", "recovery_has_text"), [
    (True, True), (True, False), (False, True),
])
def test_ordinary_discovery_recovers_response_without_text(batched, recovery_has_text):
    def discovery(pages):
        groups = [
            {
                "group_id": f"view-{page}", "page_number": page, "location_hint": "centre",
                "visual_description": "independent elevation", "representation_kind": "elevation",
            }
            for page in pages
        ]
        payload = _visual_registry_payload({"visual_groups": groups})
        for field in ("object_hypotheses", "semantic_facts", "document_scope"):
            payload.pop(field)
        payload["page_coverage"] = {str(page): [f"view-{page}"] for page in pages}
        return payload

    def response(payload=None):
        return SimpleNamespace(
            usage=_Usage(),
            stop_reason="end_turn" if payload is not None else "max_tokens",
            content=(
                [SimpleNamespace(type="text", text=json.dumps(payload))]
                if payload is not None else [SimpleNamespace(type="thinking")]
            ),
        )

    initial_pages = [1, 2] if batched else [1, 2, 3]
    batches = [
        {"page_numbers": initial_pages, "estimated_tokens": 100_000},
        {"page_numbers": [3], "estimated_tokens": 100_000},
    ] if batched else []
    diagnostics = {
        "request_started_at": "2026-10-16T00:00:00+00:00",
        "request_finished_at": "2026-10-16T00:00:01+00:00",
    }
    replies = [response(), *([response(discovery([3]))] if batched else [])]
    retry_index = len(replies)
    replies += [
        response(discovery(initial_pages)) if recovery_has_text else response(),
        response({"object_hypotheses": [], "presentation_render_decisions": []}),
    ]

    later_answer = Event()
    first_sent = False

    def reply(client, **request):
        nonlocal first_sent
        props = request["output_config"]["format"]["schema"]["properties"]
        if "sheets" not in props:
            index = retry_index + 1
        elif props["sheets"]["items"]["properties"]["page_number"]["enum"] == [3]:
            index = 1
            later_answer.set()
        elif first_sent:
            index = retry_index
        else:
            first_sent = True
            if batched:
                assert later_answer.wait(5), "The next batch did not start independently"
            index = 0
        return replies[index], {**diagnostics, "request_id": f"request-{index}"}

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.build_detection_v641_full_page_discovery_batches",
              return_value=(batches, 200_000 if batched else 10_000)),
        patch("agents.anthropic_adapter._v641_count_input_tokens", return_value=100_000),
        patch("agents.anthropic_adapter.build_detection_fusion_candidate_regions", return_value=[]),
        patch("agents.anthropic_adapter.build_detection_conflict_targets", return_value=[]),
        patch("agents.anthropic_adapter.create_claude_message_streamed", side_effect=reply) as stream,
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"] * 3, regions=[], ocr_package=None,
            model="claude-haiku-5-5", document_category="ordinary_object_set",
        )

    assert stream.call_count == retry_index + 2
    retry_content = stream.call_args_list[retry_index].kwargs["messages"][0]["content"]
    assert sum(block["type"] == "image" for block in retry_content) == len(initial_pages)
    if recovery_has_text:
        assert sorted(obj["identity_pages"] for obj in registry["objects"]) == [[1], [2], [3]]
    else:
        assert [obj["identity_pages"] for obj in registry["objects"]] == [[3]]
        assert usage["raw_usage"]["discovery_coverage_gaps"]["review_pages"] == [1,2]
    audit = usage["raw_usage"]
    assert audit["discovery_coverage_gaps"]["unresolved_pages"] == ([] if recovery_has_text else [1, 2])
    assert audit["empty_discovery_responses"][0] == {
        "page_numbers": initial_pages, "attempt": "initial",
        "request_id": "request-0", "stop_reason": "max_tokens",
        "content_block_types": ["thinking"],
    }
    if batched:
        attempts = (
            audit["v6_13_proposal_truncation_retry"]["attempts"]
        )
        assert not attempts[0]["accepted"]
        assert [(a["request_id"], a["page_numbers"]) for a in attempts[:2]] == [
            ("request-0", [1, 2]), ("request-1", [3]),
        ]
    if not recovery_has_text:
        assert audit["empty_discovery_responses"][1]["attempt"] == "coverage_recovery"


@pytest.mark.parametrize("kind", ["isometric_technical", "isometric_3d", "Technical Axonometric View"])
@pytest.mark.parametrize("matched", [True, False])
def test_isometric_membership_uses_primary_attachment_without_extra_requests(matched, kind):
    proposal = _visual_registry_payload({"visual_groups": [
        {"group_id": "iso", "page_number": 1, "location_hint": "left",
         "visual_description": "technical isometric of stepped drawer cabinet",
         "representation_kind": kind},
        {"group_id": "front", "page_number": 1, "location_hint": "right",
         "visual_description": "dimensioned elevation of stepped drawer cabinet",
         "representation_kind": "orthographic_elevation"},
    ]})
    proposal.pop("document_scope")
    review = {"object_hypotheses": [], "presentation_render_decisions": [{
        "render_group_id": "iso", "technical_group_id": "front" if matched else "",
        "disposition": "attach" if matched else "unresolved",
        "evidence_type": "matching_topology" if matched else "none",
        "visual_witness": "Both Views show the same stepped drawer base and offset panel junction.",
    }]}
    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", return_value=(_Response(), {
            "request_started_at": "2026-11-19T00:00:00+00:00",
            "request_finished_at": "2026-11-19T00:00:01+00:00",
        })) as stream,
        patch("agents.anthropic_adapter.extract_text_from_claude_response",
              side_effect=[json.dumps(proposal), json.dumps(review)]),
    ):
        visual_map, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
            document_category="ordinary_object_set")
    assert stream.call_count == 2
    assert len(registry["objects"]) == 1
    assert visual_map["visual_groups"][0]["representation_kind"] == "isometric_technical"
    from agents.anthropic_adapter import _prepare_claude_request
    from jsonschema import validate, ValidationError
    prepared = _prepare_claude_request(copy.deepcopy(stream.call_args_list[1].kwargs))
    render_fields = prepared['output_config']['format']['schema']['properties'][
        'presentation_render_decisions']['items']['properties']
    assert render_fields['render_group_id']['enum'] == ['V7-001']
    assert render_fields['technical_group_id']['enum'] == ['', 'V7-002']
    with pytest.raises(ValidationError):
        validate('V7-002', render_fields['render_group_id'])
    with pytest.raises(ValidationError):
        validate('V7-001', render_fields['technical_group_id'])
    assert usage["raw_usage"]["excluded_presentation_render_group_ids"] == ([] if matched else ["view-001"])
    policy = usage["raw_usage"]["semantic_ledger_audit"]["v7_11_presentation_render"]
    assert policy["accepted_edge_count"] == int(matched)
    assert policy["attachment_view_kinds"] == {"view-001": "isometric_technical"}

    expected_audit = []
    if kind != "isometric_technical":
        expected_audit.append({
            "group_id": "iso", "page_number": 1, "from": kind, "to": "isometric_technical",
        })
    expected_audit.append({
        "group_id": "front", "page_number": 1, "from": "orthographic_elevation", "to": "elevation",
    })
    assert usage["raw_usage"]["representation_kind_normalization_audit"] == expected_audit


@pytest.mark.parametrize("kind", ["presentation_render", "isometric_technical"])
def test_presentation_render_without_technical_match_never_creates_registry_object(kind):
    proposal = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "render", "page_number": 1, "location_hint": "centre",
            "visual_description": "photorealistic kitchen presentation image",
            "representation_kind": kind,
        }],
    })
    proposal.pop("document_scope")

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=[
                json.dumps(proposal),
                json.dumps({
                    "object_hypotheses": [],
                    "presentation_render_decisions": [{
                        "render_group_id": "render",
                        "disposition": "no_match",
                        "technical_group_id": "",
                        "evidence_type": "none",
                        "visual_witness": "No technical View depicts this render's cabinet.",
                    }],
                }),
            ],
        ),
    ):
        visual_map, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
            document_category="ordinary_object_set",
        )

    assert registry["objects"] == []
    assert "_registry_owned_evidence" not in visual_map
    assert usage["raw_usage"]["excluded_presentation_render_group_ids"] == ["view-001"]
    assert usage["raw_usage"]["presentation_render_component_audit"] == [{
        "group_ids": ["view-001"],
        "disposition": ("excluded_unattached_presentation_render" if kind == "presentation_render"
                        else "excluded_unattached_isometric_technical"),
        "reason": ("Presentation render/photo has no proven technical View in its component."
                   if kind == "presentation_render" else
                   "Attachment-only View has no proven technical anchor in its component."),
    }]
    assert visual_map["visual_groups"][0]["representation_kind"] == kind
    assert usage["raw_usage"]["v6_14_document_scope_requested"] is False


def test_integrated_visual_registry_rejects_invalid_optional_scope_only():
    payload = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "view_a", "page_number": 1, "location_hint": "left",
            "visual_description": "one cabinet", "representation_kind": "perspective",
        }],
        "document_scope": {
            "classification": "assembly_set_candidate",
            "root_group_ids": ["view_a"],
            "witnesses": [{
                "kind": "overview_detail_hierarchy",
                "group_ids": ["view_a", "missing_view"],
                "observation": "The missing view is described as a cabinet detail.",
            }],
        },
    })

    def fake_create(*_args, **_kwargs):
        return _Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        }

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", side_effect=fake_create),
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=[json.dumps(payload), json.dumps({"object_hypotheses": [], "presentation_render_decisions": []})],
        ),
    ):
        visual_map, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
            document_category="assembly_set",
        )

    assert visual_map["visual_groups"][0]["group_id"] == "view-001"
    assert registry["objects"][0]["visual_group_ids"] == ["view-001"]
    assert usage["raw_usage"]["v6_11_document_scope"] is None
    assert usage["raw_usage"]["v6_11_document_scope_validation_error"] == (
        "V6.11 document scope witness references an unknown group"
    )
    assert usage["prompt_version"] == (
        DETECTION_V843_ASSEMBLY_SCOPE_COMPACTION_PROMPT_VERSION
    )


def test_v67_mistral_anchor_contract_replaces_a_freehand_proposal_bbox():
    proposal = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "view_a", "page_number": 1, "location_hint": "centre",
            "visual_description": "one cabinet elevation", "representation_kind": "elevation",
            "bbox": {"top_left_x": 10, "top_left_y": 10,
                     "bottom_right_x": 980, "bottom_right_y": 980},
            "core_bbox": {"top_left_x": 10, "top_left_y": 10,
                          "bottom_right_x": 980, "bottom_right_y": 980},
        }],
    })
    proposal.pop("object_hypotheses")
    proposal.pop("semantic_facts")
    proposal["page_coverage"] = [{
        "page_number": 1, "visual_group_ids": ["view_a"],
    }]
    proposal["candidate_region_decisions"] = [{
        "candidate_region_id": "CR-P001-001", "decision": "accept",
        "group_id": "view_a",
        "reason": "The Mistral graphic region exactly encloses this elevation.",
        "source_fact_ids": [],
    }]
    ocr_package = {"pages": [{
        "page_number": 1,
        "blocks": [{
            "type": "image", "content": "cabinet elevation",
            "top_left_x": 100, "top_left_y": 120,
            "bottom_right_x": 800, "bottom_right_y": 850,
        }],
    }]}

    def fake_create(*_args, **_kwargs):
        return _Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        }

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", side_effect=fake_create),
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=[json.dumps(proposal), json.dumps({"object_hypotheses": [], "presentation_render_decisions": []})],
        ),
    ):
        visual_map, _, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=ocr_package,
            model="claude-sonnet-4-6", mistral_anchor_admission=True,
        )

    expected_bbox = {
        "top_left_x": 100, "top_left_y": 120,
        "bottom_right_x": 800, "bottom_right_y": 850,
    }
    assert visual_map["visual_groups"][0]["group_id"] == "view-001"
    assert usage["raw_usage"]["registry_decision_audit"]["visual_groups"][0]["bbox"] == expected_bbox
    assert usage["prompt_version"] == DETECTION_V842_SAFE_NON_RENDER_DECISION_PROMPT_VERSION
    assert usage["raw_usage"]["v6_7_mistral_anchor_admission_audit"][0]["status"] == "accepted_anchor"


def test_v610_small_mistral_anchor_route_audits_each_sparse_link_before_merge():
    proposal = _visual_registry_payload({
        "visual_groups": [
            {
                "group_id": "raw_left", "page_number": 1, "location_hint": "left",
                "visual_description": "L-shaped cabinet 1830 by 1188 return",
                "representation_kind": "perspective",
                "bbox": {"top_left_x": 100, "top_left_y": 100,
                         "bottom_right_x": 700, "bottom_right_y": 800},
                "core_bbox": {"top_left_x": 100, "top_left_y": 100,
                              "bottom_right_x": 700, "bottom_right_y": 800},
            },
            {
                "group_id": "raw_right", "page_number": 1, "location_hint": "right",
                "visual_description": "second view of L-shaped cabinet 1830 by 1188 return",
                "representation_kind": "elevation",
                "bbox": {"top_left_x": 900, "top_left_y": 100,
                         "bottom_right_x": 1500, "bottom_right_y": 800},
                "core_bbox": {"top_left_x": 900, "top_left_y": 100,
                              "bottom_right_x": 1500, "bottom_right_y": 800},
            },
        ],
    })
    proposal.pop("object_hypotheses")
    proposal.pop("semantic_facts")
    proposal["page_coverage"] = [{
        "page_number": 1, "visual_group_ids": ["raw_left", "raw_right"],
    }]
    proposal["candidate_region_decisions"] = [
        {
            "candidate_region_id": "CR-P001-001", "decision": "accept",
            "group_id": "raw_left", "reason": "The Mistral graphic anchor encloses the left cabinet view.",
            "source_fact_ids": [],
        },
        {
            "candidate_region_id": "CR-P001-002", "decision": "accept",
            "group_id": "raw_right", "reason": "The Mistral graphic anchor encloses the right cabinet view.",
            "source_fact_ids": [],
        },
    ]
    evidence_review = {"pairwise_decisions": [{
        "group_id_a": "raw_left", "group_id_b": "raw_right",
        "trigger_criterion": "geometry",
        "disposition": "same_object", "reason": "The same uncommon L return is visible in both views.",
        "criteria": {
            "identifier": "not_visible",
            "topology": "supports_same_object",
            "geometry": "supports_same_object",
            "dimensions": "not_visible",
            "construction": "not_visible",
        },
        "evidence": [{
            "evidence_type": "unique_geometry", "strength": "standard",
            "observation": "Both views show the uncommon L-shaped 1830 by 1188 cabinet return.",
            "source_fact_ids": ["registry_view:raw_left", "registry_view:raw_right"],
        }, {
            "evidence_type": "matching_topology", "strength": "standard",
            "observation": "Both views show three equal drawer bays ending at the same L-shaped 1830 by 1188 return.",
            "source_fact_ids": ["registry_view:raw_left", "registry_view:raw_right"],
        }],
    }]}
    ocr_package = {"pages": [{"page_number": 1, "blocks": [
        {"type": "image", "content": "left cabinet", "top_left_x": 100, "top_left_y": 100,
         "bottom_right_x": 700, "bottom_right_y": 800},
        {"type": "image", "content": "right cabinet", "top_left_x": 900, "top_left_y": 100,
         "bottom_right_x": 1500, "bottom_right_y": 800},
    ]}]}

    def fake_create(*_args, **_kwargs):
        return _Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        }

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            side_effect=fake_create,
        ) as create_message,
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=[json.dumps(proposal), json.dumps(evidence_review)],
        ),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=ocr_package,
            model="claude-sonnet-4-6", mistral_anchor_admission=True,
        )

    assert registry["objects"][0]["visual_group_ids"] == ["view-001", "view-002"]
    assert usage["prompt_version"] == "detection_v6_10_combined_evidence_review"
    assert usage["raw_usage"]["v6_10_candidate_pair_count"] == 1
    assert usage["raw_usage"]["v6_10_evidence_review"] is not None
    assert create_message.call_count == 2
    assert (usage["input_tokens"], usage["output_tokens"]) == (200, 40)
    decision = usage["raw_usage"]["semantic_ledger_audit"]["v6_10_pairwise_decisions"][0]
    assert decision["trigger_criterion"] == "geometry"
    assert decision["computed_strength"] == "strong"
    assert [row["assessment"] for row in decision["criteria"]] == [
        "not_visible", "supports_same_object", "supports_same_object",
        "not_visible", "not_visible",
    ]


def test_v610_negative_pair_discards_misplaced_positive_evidence():
    pairs, facts, audit = normalize_detection_v610_evidence_review_decisions(
        [{
            "group_id_a": "view-a", "group_id_b": "view-b",
            "trigger_criterion": "geometry",
            "disposition": "different_objects",
            "reason": "The finished envelopes are visibly different.",
            "criteria": {
                "identifier": "not_visible",
                "topology": "contradicts_same_object",
                "geometry": "supports_same_object",
                "dimensions": "not_visible",
                "construction": "not_visible",
            },
            "evidence": [{
                "evidence_type": "unique_geometry", "strength": "standard",
                "observation": "Both views have a similar shallow return.",
                "source_fact_ids": ["registry_view:view-a", "registry_view:view-b"],
            }],
        }],
        allowed_group_ids={"view-a", "view-b"},
    )

    assert pairs == [("view-a", "view-b")]
    assert facts == []
    assert audit[0]["disposition"] == "different_objects"
    assert audit[0]["evidence_count"] == 0
    assert audit[0]["discarded_negative_evidence_count"] == 1


def test_v610_reconciliation_ignores_outside_row_and_falls_back_for_required_row():
    facts, audit = normalize_detection_v69_reconciliation_decisions(
        [{
            "candidate_group_id": "view-x",
            "reference_component_id": "RC001",
            "comparison_group_id": "view-a",
            "disposition": "same_object",
            "reason": "This row is addressed to the wrong candidate.",
            "criteria": [{
                "criterion": name,
                "assessment": "supports_same_object",
                "observation": "Irrelevant because this row is outside the matrix.",
            } for name in ("identifier", "topology", "geometry", "dimensions", "construction")],
            "evidence": [],
        }],
        expected_matrix=[{
            "candidate_group_id": "view-c", "reference_component_id": "RC001",
        }],
        components={"RC001": ["view-a", "view-b"]},
    )

    assert facts == []
    assert audit[0]["status"] == "ignored_outside_reconciliation_matrix"
    assert audit[1]["status"] == "runtime_fallback_missing_reconciliation_row"
    assert audit[1]["candidate_group_id"] == "view-c"
    assert audit[1]["disposition"] == "insufficient_evidence"


def test_v634_ada_uses_v631_haiku_discovery_and_sonnet_review():
    proposal = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "raw_view", "page_number": 1, "location_hint": "centre",
            "visual_description": "one freestanding cabinet elevation",
            "representation_kind": "elevation",
            "bbox": {"top_left_x": 100, "top_left_y": 120,
                     "bottom_right_x": 800, "bottom_right_y": 850},
            "core_bbox": {"top_left_x": 100, "top_left_y": 120,
                          "bottom_right_x": 800, "bottom_right_y": 850},
        }],
    })
    proposal.pop("object_hypotheses")
    proposal.pop("semantic_facts")
    proposal.pop("document_scope")
    proposal["page_coverage"] = [{
        "page_number": 1, "visual_group_ids": ["raw_view"],
    }]
    proposal["candidate_region_decisions"] = [{
        "candidate_region_id": "CR-P001-001", "decision": "accept",
        "group_id": "raw_view",
        "reason": "The Mistral graphic anchor encloses this cabinet elevation.",
        "source_fact_ids": [],
    }]
    ocr_package = {"pages": [{"page_number": 1, "blocks": [{
        "type": "image", "content": "cabinet elevation",
        "top_left_x": 100, "top_left_y": 120,
        "bottom_right_x": 800, "bottom_right_y": 850,
    }]}]}

    def fake_create(*_args, **_kwargs):
        return _Response(), {
            "request_started_at": "2026-10-16T00:00:00+00:00",
            "request_finished_at": "2026-10-16T00:00:01+00:00",
        }

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            side_effect=fake_create,
        ) as create_message,
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=[json.dumps(proposal), json.dumps({"object_hypotheses": [], "presentation_render_decisions": []})],
        ),
    ):
        _, _, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=ocr_package,
            model="claude-sonnet-4-6", mistral_anchor_admission=True,
            document_category="ada_sparse_multi_object",
        )

    assert [call.kwargs["model"] for call in create_message.call_args_list] == [
        "claude-haiku-4-5-20251001",
        "claude-sonnet-4-6",
    ]
    discovery_call = create_message.call_args_list[0].kwargs
    assert discovery_call["preserve_model"] is True
    assert discovery_call["temperature"] == 0
    discovery_schema = discovery_call["output_config"]["format"]["schema"]
    assert "visual_description" in discovery_schema["properties"]["visual_groups"]["items"]["required"]
    review_call = create_message.call_args_list[1].kwargs
    assert "preserve_model" not in review_call
    review_schema = review_call["output_config"]["format"]["schema"]
    assert "view_descriptions" not in review_schema["properties"]
    assert "|D=one freestanding cabinet elevation|" in review_call["messages"][0]["content"][-1]["text"]
    assert usage["prompt_version"] == DETECTION_V847_STAR_HYPOTHESIS_COMPONENTS_VERSION
    assert usage["raw_usage"]["v6_34_ada_haiku_discovery_sonnet_review_active"] is True
    assert usage["raw_usage"]["v6_35_ada_pair_local_membership_active"] is True
    assert usage["raw_usage"]["v6_36_ada_connected_pair_local_membership_active"] is True
    assert usage["raw_usage"]["v6_37_ada_covered_pair_local_membership_active"] is True
    assert usage["raw_usage"]["v8_4_7_star_hypothesis_components_active"] is True
    assert usage["raw_usage"]["v6_10_combined_evidence_review_active"] is False
    assert usage["raw_usage"]["v6_10_candidate_pair_count"] == 0
    assert usage["raw_usage"]["v6_10_reconciliation_pair_count"] == 0
    assert usage["raw_usage"]["v5_9_proposal"]["model"] == DETECTION_V634_ADA_DISCOVERY_MODEL
    assert usage["raw_usage"]["v5_9_review"]["model"] == "claude-sonnet-4-6"
    assert (usage["input_tokens"], usage["output_tokens"]) == (200, 40)
    assert usage["input_cost_usd"] == "0.000400"
    assert usage["output_cost_usd"] == "0.000400"
    assert usage["total_cost_usd"] == "0.000800"

    invalid_proposal = copy.deepcopy(proposal)
    invalid_proposal.pop("candidate_region_decisions")
    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            side_effect=fake_create,
        ),
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            return_value=json.dumps(invalid_proposal),
        ),
        pytest.raises(DetectionVisualRegistryValidationError) as raised,
    ):
        run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=ocr_package,
            model="claude-sonnet-4-6", mistral_anchor_admission=True,
            document_category="ada_sparse_multi_object",
        )

    assert str(raised.value) == (
        "Detection proposal response failed the V5.10.1 discovery contract"
    )
    assert raised.value.usage_event["model"] == DETECTION_V634_ADA_DISCOVERY_MODEL
    assert raised.value.usage_event["raw_usage"]["validation_stage"] == (
        "v5_10_1_discovery_contract"
    )


@pytest.mark.parametrize("missing_pair", [False, True])
def test_v848_ada_compares_every_same_sheet_pair_independently_of_grouping(missing_pair):
    proposal = _visual_registry_payload({
        "visual_groups": [
            {
                "group_id": "raw-plan", "page_number": 1,
                "location_hint": "upper left",
                "visual_description": "L-shaped kitchen plan with corner cabinet",
                "representation_kind": "plan",
                "bbox": {"top_left_x": 100, "top_left_y": 100,
                         "bottom_right_x": 700, "bottom_right_y": 500},
                "core_bbox": {"top_left_x": 100, "top_left_y": 100,
                              "bottom_right_x": 700, "bottom_right_y": 500},
            },
            {
                "group_id": "raw-left", "page_number": 1,
                "location_hint": "lower left",
                "visual_description": "left elevation of the L-shaped kitchen",
                "representation_kind": "elevation",
                "bbox": {"top_left_x": 100, "top_left_y": 600,
                         "bottom_right_x": 700, "bottom_right_y": 1000},
                "core_bbox": {"top_left_x": 100, "top_left_y": 600,
                              "bottom_right_x": 700, "bottom_right_y": 1000},
            },
            {
                "group_id": "raw-right", "page_number": 1,
                "location_hint": "lower right",
                "visual_description": "right elevation of the same kitchen tower run",
                "representation_kind": "elevation",
                "bbox": {"top_left_x": 800, "top_left_y": 600,
                         "bottom_right_x": 1400, "bottom_right_y": 1000},
                "core_bbox": {"top_left_x": 800, "top_left_y": 600,
                              "bottom_right_x": 1400, "bottom_right_y": 1000},
            },
        ],
    })
    proposal.pop("object_hypotheses")
    proposal.pop("semantic_facts")
    proposal.pop("document_scope")
    proposal["page_coverage"] = [{
        "page_number": 1,
        "visual_group_ids": ["raw-plan", "raw-left", "raw-right"],
    }]
    proposal["candidate_region_decisions"] = [
        {
            "candidate_region_id": "CR-P001-001", "decision": "accept",
            "group_id": "raw-plan", "reason": "The anchor encloses the kitchen plan.",
            "source_fact_ids": [],
        },
        {
            "candidate_region_id": "CR-P001-002", "decision": "accept",
            "group_id": "raw-left", "reason": "The anchor encloses the left elevation.",
            "source_fact_ids": [],
        },
        {
            "candidate_region_id": "CR-P001-003", "decision": "accept",
            "group_id": "raw-right", "reason": "The anchor encloses the right elevation.",
            "source_fact_ids": [],
        },
    ]
    review = {
        "object_hypotheses": [
            {
                "group_ids": ["view-001", "view-002"],
                "hypothesis_reason": "The plan and left elevation show the same corner run.",
                "evidence": [{
                    "evidence_type": "matching_topology", "strength": "standard",
                    "observation": "The distinctive corner cabinet run occurs in both Views.",
                    "group_id_a": "raw-plan", "group_id_b": "raw-left", "source_fact_ids": [],
                }],
            },
            {
                "group_ids": ["view-001", "view-003"],
                "hypothesis_reason": "The plan and right elevation show the same tower end.",
                "evidence": [{
                    "evidence_type": "unique_geometry", "strength": "standard",
                    "observation": "The distinctive tall end unit occurs in both Views.",
                    "group_id_a": "raw-plan", "group_id_b": "raw-right", "source_fact_ids": [],
                }],
            },
        ],
        "presentation_render_decisions": [],
    }
    ocr_package = {"pages": [{"page_number": 1, "blocks": [
        {"type": "image", "content": "kitchen plan", "top_left_x": 100,
         "top_left_y": 100, "bottom_right_x": 700, "bottom_right_y": 500},
        {"type": "image", "content": "left elevation", "top_left_x": 100,
         "top_left_y": 600, "bottom_right_x": 700, "bottom_right_y": 1000},
        {"type": "image", "content": "right elevation", "top_left_x": 800,
         "top_left_y": 600, "bottom_right_x": 1400, "bottom_right_y": 1000},
    ]}]}

    image = BytesIO()
    Image.new("RGB", (1600, 1200), "white").save(image, format="PNG")
    concurrent_calls = Barrier(2, timeout=5)
    calls = {}

    def fake_create(*_args, **kwargs):
        properties = kwargs["output_config"]["format"]["schema"]["properties"]
        content = kwargs["messages"][0]["content"][-1]["text"]
        if "candidate_region_decisions" in properties:
            payload = proposal
            actor, start, finish = "discovery", "00", "01"
        else:
            concurrent_calls.wait()
            if "object_hypotheses" in properties:
                from jsonschema import validate, ValidationError
                pair_schema = properties["object_hypotheses"]["items"]["properties"]["evidence"]["items"]
                assert {"group_id_a", "group_id_b"}.issubset(pair_schema["required"])
                assert "source_fact_ids" not in pair_schema["required"]
                assert pair_schema["properties"]["source_fact_ids"]["items"]["enum"] == [
                    "raw-left", "raw-plan", "raw-right",
                    "registry_view:raw-left", "registry_view:raw-plan", "registry_view:raw-right",
                ]
                validate(review["object_hypotheses"][0]["evidence"][0], pair_schema)
                for invalid in (
                    {"group_id_a": "raw-plan"},
                    {"group_id_a": ["raw-plan", "raw-left", "raw-right"], "group_id_b": "raw-left"},
                    {"group_id_a": "unknown-view", "group_id_b": "raw-left"},
                    {"group_id_a": "raw-plan", "group_id_b": "raw-left", "group_id_c": "raw-right"},
                ):
                    row = {**review["object_hypotheses"][0]["evidence"][0], **invalid}
                    if "group_id_b" not in invalid:
                        row.pop("group_id_b")
                    with pytest.raises(ValidationError):
                        validate(row, pair_schema)
                calls["grouping"] = content
                payload = review
                actor, start, finish = "membership", "02", "04"
            else:
                assert list(properties) == ["Q001", "Q002", "Q003"]
                calls["pairs"] = content
                payload = {key: {"decision": "same", "observation": "The cabinet plan and profiles align."}
                           for key in properties if not (missing_pair and key == "Q003")}
                actor, start, finish = "same-sheet", "02", "07"
        response = _Response()
        response.payload = payload
        return response, {
            "request_id": f"req-{actor}",
            "request_started_at": f"2026-11-05T00:00:{start}+00:00",
            "request_finished_at": f"2026-11-05T00:00:{finish}+00:00",
        }

    def run():
        return run_anthropic_detection_visual_registry_agent(
            file_name="lev-2.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[image.getvalue()], regions=[], ocr_package=ocr_package,
            model="claude-sonnet-4-6", mistral_anchor_admission=True,
            document_category="ada_sparse_multi_object",
        )

    with (
        patch("agents.anthropic_adapter.get_secret", return_value="model"),
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=MagicMock()),
        patch("agents.anthropic_adapter.create_claude_message_streamed", side_effect=fake_create) as create_message,
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=lambda response: json.dumps(response.payload),
        ),
    ):
        if missing_pair:
            with pytest.raises(DetectionVisualRegistryValidationError, match="required View pair") as raised:
                run()
            assert raised.value.usage_event["raw_usage"]["v8_4_8_same_sheet_review"]["status"] == "invalid"
            assert create_message.call_count == 3
            return
        _, registry, usage = run()

    assert create_message.call_count == 3
    assert calls["pairs"].count("\nQ") == 3
    assert "REQUIRED SAME-PAGE MEMBERSHIP QUEUE" not in calls["grouping"]
    assert usage["prompt_version"] == DETECTION_V848_PARALLEL_MEMBERSHIP_VERSION
    assert len(usage["raw_usage"]["v8_4_8_same_sheet_review"]["decisions"]) == 3
    membership_timing = usage["raw_usage"]["v5_9_review"]["request_timing"]
    pairs_timing = usage["raw_usage"]["v8_4_8_same_sheet_review"]["request_timing"]
    assert membership_timing == {
        "request_id": "req-membership",
        "request_started_at": "2026-11-05T00:00:02+00:00",
        "request_finished_at": "2026-11-05T00:00:04+00:00",
    }
    assert pairs_timing == {
        "request_id": "req-same-sheet",
        "request_started_at": "2026-11-05T00:00:02+00:00",
        "request_finished_at": "2026-11-05T00:00:07+00:00",
    }
    assert usage["raw_usage"]["request_started_at"] == "2026-11-05T00:00:00+00:00"
    assert usage["raw_usage"]["request_finished_at"] == pairs_timing["request_finished_at"]
    assert (usage["input_tokens"], usage["output_tokens"]) == (300, 60)
    assert [item["visual_group_ids"] for item in registry["objects"]] == [[
        "view-001", "view-002", "view-003",
    ]]
    star_audit = usage["raw_usage"]["v5_merge_audit"][
        "v8_4_7_star_hypothesis_components"
    ]
    assert star_audit["active"] is True
    assert star_audit["components"] == [{
        "hypothesis_indexes": [0, 1],
        "shared_anchor_group_ids": ["view-001"],
        "group_ids": ["view-001", "view-002", "view-003"],
        "status": "coalesced_after_pair_local_proof",
    }]


def test_v846_rejects_source_fact_exception_before_membership_review():
    proposal = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "view_a", "page_number": 1, "location_hint": "left",
            "visual_description": "one cabinet", "representation_kind": "elevation",
        }],
    })
    proposal.pop("object_hypotheses")
    proposal.pop("semantic_facts")
    proposal["page_coverage"] = [{
        "page_number": 1, "visual_group_ids": ["view_a"],
    }]
    proposal["candidate_region_exceptions"] = [{
        "candidate_region_id": "SF00001",
        "reason": "footer text is not a distinct drawing",
    }]

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-11-05T00:00:00+00:00",
                "request_finished_at": "2026-11-05T00:00:01+00:00",
            }),
        ) as create_message,
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            return_value=json.dumps(proposal),
        ),
        pytest.raises(DetectionVisualRegistryValidationError) as raised,
    ):
        run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )

    assert str(raised.value) == (
        "Detection proposal response failed validation: "
        "candidate region exceptions are invalid"
    )
    assert raised.value.usage_event["raw_usage"]["validation_stage"] == (
        "detection_v8_4_6_candidate_exception_contract"
    )
    create_message.assert_called_once()


def test_whole_architectural_floor_plan_is_demoted_to_document_context():
    payload = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "plan", "page_number": 2, "location_hint": "whole page",
            "visual_description": "Complete whole-level architectural layout with rooms, walls and door swings.",
            "representation_kind": "floor_plan",
            "evidence_class": "object_evidence",
            "classification_reason": "Complete floor plan showing spatial room layout and architectural circulation.",
            "bbox": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 1000, "bottom_right_y": 1000},
            "core_bbox": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 1000, "bottom_right_y": 1000},
        }],
    })
    enriched, audit = _validate_and_apply_visual_registry_classifications(
        payload, page_frames={2: {"fusion_dimensions": {"width": 1000, "height": 1000}}},
    )
    assert enriched["visual_groups"][0]["evidence_class"] == "document_context"
    assert audit[0]["evidence_class"] == "document_context"


def test_whole_architectural_floor_plan_is_demoted_when_model_mislabels_representation_kind():
    payload = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "plan", "page_number": 2, "location_hint": "whole page",
            "visual_description": "Architectural floor plan with room layouts, dimensions and colored zones.",
            "representation_kind": "object_evidence",
            "evidence_class": "object_evidence",
            "classification_reason": "Architectural floor plan depicting room layouts and spatial organization.",
            "bbox": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 1000, "bottom_right_y": 1000},
            "core_bbox": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 1000, "bottom_right_y": 1000},
        }],
    })
    enriched, audit = _validate_and_apply_visual_registry_classifications(
        payload, page_frames={2: {"fusion_dimensions": {"width": 1000, "height": 1000}}},
    )
    assert enriched["visual_groups"][0]["evidence_class"] == "document_context"
    assert audit[0]["classification_reason"] == (
        "Whole-level architectural plan is document context, not an isolated fabricated item."
    )


def test_object_evidence_survives_imprecise_floor_plan_representation_kind():
    payload = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "cabinet-plan", "page_number": 7,
            "location_hint": "lower left",
            "visual_description": (
                "Orthographic top view of one cabinet carcass with local "
                "dimensions and internal divisions."
            ),
            "representation_kind": "floor_plan",
            "evidence_class": "object_evidence",
            "classification_reason": (
                "The bounded technical depiction directly specifies one fabricated cabinet."
            ),
        }],
    })

    enriched, audit = _validate_and_apply_visual_registry_classifications(payload)
    effective, discarded = _discard_non_object_visual_registry_groups(enriched)

    assert audit[0]["evidence_class"] == "object_evidence"
    assert discarded == []
    assert [group["group_id"] for group in effective["visual_groups"]] == [
        "cabinet-plan"
    ]


def test_small_plan_like_group_is_not_forced_to_document_context_on_multi_island_page():
    payload = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "object-plan", "page_number": 3, "location_hint": "top",
            "visual_description": "Architectural floor plan with room layouts, walls and circulation.",
            "representation_kind": "floor_plan",
            "evidence_class": "object_evidence",
            "classification_reason": "Floor plan showing room layout, walls and circulation.",
            "bbox": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 600, "bottom_right_y": 600},
            "core_bbox": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 600, "bottom_right_y": 600},
        }, {
            "group_id": "other-view", "page_number": 3, "location_hint": "bottom",
            "visual_description": "Dimensioned cabinet elevation.", "representation_kind": "elevation",
            "evidence_class": "object_evidence",
            "classification_reason": "Dimensioned fabricated cabinet elevation.",
        }],
    })

    enriched, audit = _validate_and_apply_visual_registry_classifications(
        payload, page_frames={3: {"fusion_dimensions": {"width": 1000, "height": 1000}}},
    )

    assert enriched["visual_groups"][0]["evidence_class"] == "object_evidence"
    assert audit[0]["evidence_class"] == "object_evidence"


def test_v5_discovery_page_coverage_requires_every_page_and_every_island():
    groups = [
        {"group_id": "P1.A", "page_number": 1},
        {"group_id": "P2.A", "page_number": 2},
    ]
    coverage = [
        {"page_number": 1, "visual_group_ids": ["P1.A"]},
        {"page_number": 2, "visual_group_ids": ["P2.A"]},
    ]

    audit = validate_detection_v5_discovery_page_coverage(
        coverage, visual_groups=groups, page_count=2,
    )

    assert [item["page_number"] for item in audit] == [1, 2]
    with pytest.raises(ValueError, match="omits a supplied page"):
        validate_detection_v5_discovery_page_coverage(
            coverage[:1], visual_groups=groups, page_count=2,
        )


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
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )

    assert len(usage["raw_usage"]["semantic_ledger_audit"]["accepted"]) == 1
    assert usage["raw_usage"]["semantic_ledger_audit"]["rejected"] == []
    assert usage["raw_usage"]["semantic_ledger_audit"]["outside_dimension_queue"] == [{
        "reason": "derived_semantic_fact_outside_dimension_queue_accepted",
        "group_id_a": "view-001",
        "group_id_b": "view-002",
    }]
    trace = usage["raw_usage"]
    assert trace["rendered_page_image_count"] == 1
    assert trace["registry_crop_image_count"] == 0
    assert trace["registry_crop_image_bytes"] == 0
    assert trace["page_evidence_inventory_characters"] > 0
    assert trace["fusion_page_profile_characters"] == 0
    assert trace["v5_9_proposal"]["context_characters"] > 0
    assert trace["v5_9_review"]["context_characters"] > 0
    assert trace["candidate_pair_queue_audit"]["selected_candidate_count"] == (
        trace["candidate_pair_queue_count"]
    )


def test_visual_registry_materializes_view_package_from_immutable_source_fact():
    payload = _visual_registry_payload({
        "visual_groups": [{
            "group_id": "cabinet", "page_number": 1, "location_hint": "center",
            "visual_description": "cabinet elevation", "representation_kind": "elevation",
            "bbox": {
                "top_left_x": 0, "top_left_y": 0,
                "bottom_right_x": 50, "bottom_right_y": 50,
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
            page_images=[b"page"], regions=[], ocr_package=ocr_package, model="model",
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
    assert registry["objects"][0]["visual_group_ids"] == ["view-001"]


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
                "visual_description": "apparent section", "representation_kind": "section",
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
            page_images=[b"page"], regions=[], ocr_package=ocr_package, model="model",
        )

    raw_usage = usage["raw_usage"]
    assert [item["visual_group_id"] for item in raw_usage["view_evidence_packages"]] == ["view-001", "view-002"]
    assert raw_usage["discarded_empty_evidence_visual_groups"] == []
    assert registry["objects"][0]["visual_group_ids"] == ["view-001"]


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
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )

    assert [group["group_id"] for group in visual_map["visual_groups"]] == [
        "view-001", "view-002",
    ]
    # V4.54 dimensions are supporting facts only. They cannot merge packages.
    assert [item["visual_group_ids"] for item in registry["objects"]] == [
        ["view-001"], ["view-002"],
    ]
    assert usage["raw_usage"]["accepted_merge_edges"] == []
    assert usage["raw_usage"]["dimension_inventory_valid"] is True
    assert usage["raw_usage"]["dimension_inventory_group_count"] == 2
    assert usage["raw_usage"]["proof_graph_components"] == [
        {"canonical_anchor_group_id": "view-001", "visual_group_ids": ["view-001"]},
        {"canonical_anchor_group_id": "view-002", "visual_group_ids": ["view-002"]},
    ]


def test_integrated_visual_registry_keeps_upload_actionable_when_dimension_index_is_invalid():
    payload = _visual_registry_payload({
        "visual_groups": [
            {"group_id": "left", "page_number": 1, "location_hint": "left", "visual_description": "cabinet elevation", "representation_kind": "elevation"},
            {"group_id": "right", "page_number": 1, "location_hint": "right", "visual_description": "cabinet section", "representation_kind": "section"},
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
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )

    assert [item["visual_group_ids"] for item in registry["objects"]] == [
        ["view-001"], ["view-002"],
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
            page_images=[b"page"], regions=[], ocr_package={"pages": [{
                "page_number": 1,
                "blocks": [{"type": "table", "content": "<table>DRAWING NAME N57</table>"}],
            }]}, model="model",
        )

    assert [item["transport_label"] for item in registry["objects"]] == [
        "N57", "N57", "N57", "N57",
    ]
    assert [item["visual_group_ids"] for item in registry["objects"]] == [
        ["view-001"], ["view-002"], ["view-003"], ["view-004"],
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
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )
    assert [item["transport_label"] for item in registry["objects"]] == ["Unlabelled"]
    assert usage["raw_usage"]["registry_metadata_fallback_object_ids"] == ["object-001"]
    assert usage["raw_usage"]["registry_metadata_audit"]["discarded_metadata_rows"] == []


def test_integrated_visual_registry_keeps_unproved_group_as_review_fallback():
    payload = {
        "visual_groups": [
            {"group_id": "view_a", "page_number": 1, "location_hint": "left", "visual_description": "cabinet elevation", "representation_kind": "elevation"},
            {"group_id": "view_b", "page_number": 1, "location_hint": "right", "visual_description": "cabinet section", "representation_kind": "section"},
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
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )
    assert [item["visual_group_ids"] for item in registry["objects"]] == [
        ["view-001"], ["view-002"],
    ]
    assert [item["transport_label"] for item in registry["objects"]] == [
        "Unlabelled", "Unlabelled",
    ]
    assert usage["raw_usage"]["registry_metadata_fallback_object_ids"] == [
        "object-001", "object-002",
    ]
    assert usage["raw_usage"]["registry_metadata_audit"]["fallback_component_anchor_group_ids"] == [
        "view-001", "view-002",
    ]


def test_registry_uses_the_same_atomic_visual_group_contract_for_all_models():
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
    prompts: list[str] = []

    def fake_system_content(*, prompt):
        prompts.append(prompt)
        return prompt

    with (
        patch("agents.anthropic_adapter.get_anthropic_client", return_value=object()),
        patch(
            "agents.anthropic_adapter.create_claude_message_streamed",
            return_value=(_Response(), {
                "request_started_at": "2026-10-16T00:00:00+00:00",
                "request_finished_at": "2026-10-16T00:00:01+00:00",
            }),
        ),
        patch(
            "agents.anthropic_adapter.extract_text_from_claude_response",
            side_effect=(
                _visual_registry_response_sequence(payload)
                + _visual_registry_response_sequence(payload)
            ),
        ),
        patch("agents.anthropic_adapter.build_detection_system_content", side_effect=fake_system_content),
    ):
        _, _, haiku_usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None,
            model=DEFAULT_CLAUDE_DETECTION_MODEL,
        )
        _, _, sonnet_usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], regions=[], ocr_package=None,
            model="claude-sonnet-4-6",
        )

    assert haiku_usage["prompt_version"] == DETECTION_V842_SAFE_NON_RENDER_DECISION_PROMPT_VERSION
    assert sonnet_usage["prompt_version"] == DETECTION_V842_SAFE_NON_RENDER_DECISION_PROMPT_VERSION
    assert prompts[0] == prompts[2]
    assert prompts[1] == prompts[3]
    assert prompts[0] != prompts[1]
    assert "related_group_ids" not in prompts[0]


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
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"one", b"two"], regions=[], ocr_package=None, model="model",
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
            page_images=[b"cover", b"drawing"], regions=[], ocr_package=None, model="model",
        )

    assert registry["objects"][0]["visual_group_ids"] == ["view-001"]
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
            page_images=[b"plan", b"elevation"], regions=[], ocr_package=None, model="model",
        )

    assert [group["page_number"] for group in visual_map["visual_groups"]] == [2]
    assert registry["objects"][0]["visual_group_ids"] == ["view-001"]
    assert usage["raw_usage"]["classification_decisions"][0] == {
        "group_id": "generic-plan",
        "page_number": 1,
        "evidence_class": "document_context",
        "representation_kind": "floor_plan",
        "classification_reason": "Generic page context is not object-specific Evidence.",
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
            page_images=[b"cover"], regions=[], ocr_package=None, model="model",
        )

    assert visual_map == {"visual_groups": []}
    assert registry == {"objects": []}
    assert usage["raw_usage"]["classification_decisions"][0]["evidence_class"] == "document_context"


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
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )

    assert [item["estimation_evidence_pages"] for item in registry["objects"]] == [[1], [1]]
    assert usage["raw_usage"]["graph_page_coverage_supplements"] == [{
        "page_number": 1,
        "object_id": "object-001",
        "visual_group_id": "view-001",
        "source": "component_group",
    }, {
        "page_number": 1,
        "object_id": "object-002",
        "visual_group_id": "view-002",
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
        patch("agents.anthropic_adapter.extract_text_from_claude_response", side_effect=_visual_registry_response_sequence(payload)),
    ):
        _, registry, usage = run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"one", b"two"], regions=[], ocr_package=None, model="model",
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
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )

    event = raised.value.usage_event
    assert event["status"] == "failed"
    assert event["raw_usage"]["validation_stage"] == "v5_9_proposal_json"
    assert event["raw_usage"]["response_character_count"] == len(raw_text)
    assert event["raw_usage"]["response_text_sha256"]
    assert event["raw_usage"]["max_tokens"] == 8192
    assert event["raw_usage"]["raw_response_persisted"] is False
    assert event["raw_usage"]["top_level_sections_started"] == [
        "visual_groups", "classifications",
    ]
    assert event["raw_usage"]["terminal_top_level_section"] == "classifications"
    assert event["raw_usage"]["terminal_json_property_key"] == "classification_reason"
    assert event["raw_usage"]["terminal_response_ends_inside_string"] is True
    assert event["raw_usage"]["output_token_budget_utilization_percent"] > 0
    create_message.assert_called_once()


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
            page_images=[b"page"], regions=[], ocr_package=None, model="model",
        )

    assert [item["object_id"] for item in registry["objects"]] == [
        "object-001", "object-002",
    ]
    assert usage["raw_usage"]["registry_decision_audit"] == _visual_registry_payload(payload)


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
