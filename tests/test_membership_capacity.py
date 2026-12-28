"""Membership capacity controls. Use synthetic sheets and an offline provider."""

import re

import pytest

from agents import anthropic_adapter as adapter, detection_membership_wire as wire, island_discovery
from agents.detection_membership_wire import check_membership_capacity
from agents.island_discovery import REVIEW_MODEL
from island_fixture import card, image, mock_response, run, sheet


def test_capacity_uses_the_model_and_reserves_the_full_reply():
    check_membership_capacity(REVIEW_MODEL, images=600, input_tokens=987_712, output_tokens=12_288)
    check_membership_capacity(REVIEW_MODEL, images=107, input_tokens=None, output_tokens=6144)
    with pytest.raises(ValueError, match="601 images"):
        check_membership_capacity(REVIEW_MODEL, images=601)
    with pytest.raises(ValueError, match="987713 input and 12288 reserved"):
        check_membership_capacity(REVIEW_MODEL, input_tokens=987_713, output_tokens=12_288)
    with pytest.raises(ValueError, match="128 MB"):
        check_membership_capacity(REVIEW_MODEL, body_bytes=128 * 1024 * 1024 + 1)


@pytest.mark.parametrize("pages, counted", [(17, 300_000), (22, 300_000), (17, 999_999), (22, None)])
def test_large_document_keeps_distant_sheets_and_all_overviews_in_one_primary(monkeypatch, pages, counted):
    # 17 sheets exceed the old limit with overviews. 22 exceed it with crops alone.
    monkeypatch.setattr(island_discovery, "IMAGE_LIMIT", 8)

    def discovery(request):
        keys = request["output_config"]["format"]["schema"]["properties"]["sheets"]["required"]
        return {"sheets": [
            sheet(*(card(b=(5 + i * 79, 30, 67 + i * 79, 130)) for i in range(5)), p=int(k[1:]))
            for k in keys
        ]}

    frozen = run(monkeypatch, [discovery] * pages, n=pages)
    all_ids = set(frozen[2]["islands"])
    assert len(all_ids) == pages * 5 and len(frozen[2]["calls"]) > 1
    if counted is not None:
        # Force the near-limit path on a small, real packet without creating a huge fixture.
        monkeypatch.setattr(wire, "COUNT_AT", 0)
    prepared, deliveries = [], []

    def count(client, **kwargs):
        prepared.append(kwargs["messages"])
        return counted  # Simulate a counted packet, not a measured page cost.

    def provider(client, **kwargs):
        deliveries.append(kwargs["membership_stage"])
        assert kwargs["membership_stage"] == "primary"
        assert prepared == ([kwargs["messages"]] if counted is not None else [])
        blocks = kwargs["messages"][0]["content"]
        labels = [b["text"] for b in blocks[:-1:2]]
        assert len(labels) == pages * 6
        assert all(b["type"] == "image" for b in blocks[1:-1:2])
        overviews = {int(m[1]) for label in labels if (m := re.match(r"PDF page (\d+) full-page", label))}
        assert overviews == set(range(1, pages + 1))
        assert {label.split()[2].rstrip(",") for label in labels if label.startswith("Object View ")} == all_ids
        assert all(f"{uid}|" in blocks[-1]["text"] for uid in all_ids)
        fields = kwargs["output_config"]["format"]["schema"]["properties"]
        output = {name: [] for name in fields}
        output["standalone_view_ids"] = sorted(all_ids)
        return mock_response(output, kwargs["model"])

    hooks = adapter.DetectionRegistryHooks(
        provider, adapter.normalize_detection_visual_map_group_ids,
        adapter.compile_detection_v5_semantic_facts, adapter.compile_detection_v5_merge_edges, count,
        membership_inventory=lambda *args: None, defer_render_review=True,
    )
    inputs = dict(
        file_name="sheets.png", company_id="local", file_bytes=image(), page_images=[image()] * pages,
        regions=[], ocr_package={"evidence": {}}, verified_inventory={"result": frozen}, review_hooks=hooks,
    )
    if counted == 999_999:
        with pytest.raises(ValueError, match="reserved output tokens"):
            adapter.run_anthropic_detection_visual_registry_agent(**inputs)
        assert len(prepared) == 1 and not deliveries
        return
    _, _, event = adapter.run_anthropic_detection_visual_registry_agent(**inputs)
    log = event["raw_usage"]["v6_41_review_context_transport"]
    assert log["input_tokens"] == counted
    assert log["page_context_count"] == pages and log["view_crop_count"] == 5 * pages
    assert log["image_count"] == 6 * pages
    assert log["output_reserve"] == 12_288
    assert log["count_route"] == ("provider" if counted is not None else "local")
    assert len(prepared) == int(counted is not None) and deliveries == ["primary"]


def test_local_estimate_includes_reserve_and_never_rejects_on_estimate_alone(monkeypatch):
    assert not wire.needs_membership_count(REVIEW_MODEL, 793_855, 6144)
    assert wire.needs_membership_count(REVIEW_MODEL, 793_856, 6144)
    assert wire.needs_membership_count(REVIEW_MODEL, None, 6144)
    assert wire.needs_membership_count("another-model", 1, 6144)
    request = dict(
        membership_stage="primary", model=REVIEW_MODEL, max_stream_seconds=90, max_tokens=6144,
        system="test", messages=[dict(role="user", content=[
            dict(type="image", source=dict(type="base64", media_type="image/jpeg", data="YWJj")),
            dict(type="text", text="Шкаф"),
        ])], output_config={"format": {"type": "json_schema", "schema": {
            "type": "object", "properties": {"result": {"type": "string"}}, "required": ["result"],
        }}},
    )
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: None)
    counted = []

    def count(**kwargs):
        counted.append(kwargs)
        return 42

    plan = adapter.plan_membership_request(request, [(28, 29)], count)
    assert plan["visual_patches"] == 2 and not counted and plan["input_tokens"] is None
    assert plan["metadata_bytes"] + 4 == plan["stream_body_bytes"]
    assert plan["routing_upper_bound"] == plan["metadata_bytes"] + 2
    assert plan["local_input_estimate"] == (45 * plan["metadata_bytes"] + 99) // 100 + 2
    monkeypatch.setattr(wire, "COUNT_AT", plan["routing_upper_bound"] + 6145)
    assert adapter.plan_membership_request(request, [(28, 29)], count)["count_route"] == "local"
    retry = adapter.plan_membership_request(dict(request, max_tokens=12288), [(28, 29)], count, previous=plan)
    assert retry["input_tokens"] == 42 and len(counted) == 1
    assert counted[0]["messages"] == request["messages"]
    bad = adapter.plan_membership_request(request, [(None, 10)], lambda **kw: None)
    assert bad["count_route"] == "unknown" and bad["local_input_estimate"] is None
    assert adapter.plan_membership_request(request, [], count)["count_route"] == "provider"
    huge = adapter.plan_membership_request(dict(request, system="X" * 1_000_000), [(28, 29)], count)
    assert huge["local_input_estimate"] < 500_000
    assert huge["routing_upper_bound"] > 1_000_000
    assert huge["input_tokens"] == 42
    assert request["messages"][0]["content"][0]["source"]["data"] == "YWJj"


def test_output_headroom_and_increased_retry():
    assert adapter.select_detection_v645_membership_output_max_tokens(64) == 6144
    assert adapter.select_detection_v645_membership_output_max_tokens(65) == 12_288
    assert adapter.select_detection_v645_membership_output_max_tokens(150) == 13_884
    assert wire.membership_retry_budget(12_288, None) == 24_576
    assert wire.membership_retry_budget(12_288, 980_000) == 20_000
    assert wire.membership_retry_budget(12_288, 987_712) is None
    assert wire.membership_retry_budget(wire.MAX_RESPONSE_TOKENS, None) is None


@pytest.mark.parametrize("kind", ["front_elevation", "render"])
def test_one_discovery_delivery_counts_final_contract_once_and_retries_only_the_answer(monkeypatch, kind):
    frozen = run(monkeypatch, [{"sheets": [sheet(card(kind))]}])
    assert len(frozen[2]["calls"]) == 1
    monkeypatch.setattr(wire, "COUNT_AT", 0)
    counted, attempts = [], []

    def count(client, **kwargs):
        counted.append(adapter.compact_json.prepare(kwargs)[0])
        return 300_000

    def provider(client, **request):
        if request["membership_stage"] != "primary":
            return mock_response({k: [] for k in request["output_config"]["format"]["schema"]["properties"]},
                                 request["model"])
        attempts.append(request["max_tokens"])
        actual, _ = adapter._prepare_stream_request(request, membership_stage="primary")
        wire_request, _ = adapter.compact_json.prepare(actual)
        assert len(counted) == 1
        assert counted[0] == {k: wire_request[k] for k in ("system", "messages", "output_config", "model")}
        if kind == "render":
            from agents.detection_ordinary_membership import PRIMARY_RULE
            assert PRIMARY_RULE in request["system"][0]["text"]
        if len(attempts) == 1:
            response, info = mock_response({}, request["model"], reason="max_tokens")
            response.content[0].text = '{"rows":['
            return response, info
        return mock_response({k: [] for k in request["output_config"]["format"]["schema"]["properties"]},
                             request["model"])

    hooks = adapter.DetectionRegistryHooks(
        provider, adapter.normalize_detection_visual_map_group_ids,
        adapter.compile_detection_v5_semantic_facts, adapter.compile_detection_v5_merge_edges, count,
        membership_inventory=lambda *args: None, defer_render_review=True,
    )
    _, _, event = adapter.run_anthropic_detection_visual_registry_agent(
        file_name="page.png", company_id="local", file_bytes=image(), page_images=[image()],
        regions=[], ocr_package={"evidence": {}}, verified_inventory={"result": frozen}, review_hooks=hooks,
    )
    log = event["raw_usage"]["v6_41_review_context_transport"]
    assert log["input_tokens"] == 300_000 and log["output_reserve"] == 12_288
    assert len(counted) == 1 and attempts == [6144, 12_288]
