"""Membership capacity controls. Use synthetic sheets and an offline provider."""

import re

import pytest

from agents import anthropic_adapter as adapter, island_discovery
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


@pytest.mark.parametrize("pages, counted", [(17, 300_000), (22, 300_000), (17, 999_999)])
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
    prepared, deliveries = [], []

    def count(client, **kwargs):
        prepared.append(kwargs["messages"])
        return counted  # Simulate a counted packet, not a measured page cost.

    def provider(client, **kwargs):
        deliveries.append(kwargs["membership_stage"])
        assert kwargs["membership_stage"] == "primary"
        assert prepared == [kwargs["messages"]]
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
    assert len(prepared) == 1 and deliveries == ["primary"]
