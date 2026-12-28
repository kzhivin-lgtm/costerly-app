"""Exercise the live 6.1 boundary without sending drawings to a provider."""

from copy import deepcopy
import re

import pytest

from agents import anthropic_adapter as adapter
from agents import detection_ordinary_membership as membership
from agents.detection_shared_sources import freeze_source_links, source_catalog
from agents.island_inventory import issue_ids, registry_projection
from agents.membership_inventory import is_membership_view, validate_inventory
from agents.schemas.detection_visual_map_schema import (
    DetectionVisualMapSchemaError,
    normalize_detection_visual_map_group_ids,
    validate_detection_visual_map,
)
from island_fixture import card, image, mock_response, run, sheet


def inventory():
    sheets = [
        sheet(card("floor_plan"), card("heading", (150, 20, 260, 100))),
        sheet(card("section"), card("front_elevation", (130, 20, 190, 100)),
              card("unknown", (210, 20, 310, 100)), card("photograph", (20, 150, 120, 260)),
              card("side_elevation", (150, 150, 240, 260), mods=["detail"]),
              card("render", (250, 150, 370, 260), mods=["reference"]), p=2),
    ]
    issued = issue_ids(sheets)
    issued["sheet-2-view-5"]["detail_parent"] = "sheet-2-view-2"
    pages = {s["p"]: {"size": (400, 300), "cr": {}} for s in sheets}
    payload, _ = registry_projection(sheets, pages, issued)
    return issued, payload["visual_groups"]


def test_inventory_preserves_original_meaning_and_only_an_established_parent():
    issued, groups = inventory()
    validate_inventory(groups, issued)
    assert [g["representation_kind"] for g in groups] == [v["t"] for v in issued.values()]
    assert [g["role"] for g in groups] == [v["role"] for v in issued.values()]
    assert [g["group_id"] for g in groups if is_membership_view(g)] == [
        "sheet-2-view-2", "sheet-2-view-4",
    ]
    assert [g["detail_parent"] for g in groups if "detail_parent" in g] == ["sheet-2-view-2"]
    for unsupported in (None, "sheet-3-view-1", "sheet-2-view-5", [1, 2, 3, 4]):
        issued["sheet-2-view-5"]["detail_parent"] = unsupported
        with pytest.raises(ValueError):
            validate_inventory(groups, issued)
        clean = deepcopy(groups)
        del clean[-2]["detail_parent"]
        validate_inventory(clean, issued)


def test_missing_duplicate_and_changed_metadata_are_rejected():
    issued, groups = inventory()
    for invalid in (groups[:-1], [groups[0], *groups[:-1]],
                    [dict(groups[0], group_id="S1"), *groups[1:]]):
        with pytest.raises(ValueError):
            validate_inventory(invalid, issued)
    for key, value in (("role", "Product View"), ("representation_kind", "text_notes"),
                       ("page_number", 2), ("bbox", {}), ("core_bbox", {})):
        with pytest.raises(ValueError):
            validate_inventory([dict(groups[0], **{key: value}), *groups[1:]], issued)


def test_source_and_owner_use_the_same_issued_namespace():
    _, groups = inventory()
    sources = source_catalog(groups)
    retained = {g["group_id"]: g["group_id"] for g in groups if is_membership_view(g)}
    link = dict(source="sheet-1-view-1", anchor="sheet-2-view-2", mark="", witness="plan arrow")
    result = freeze_source_links(sources, [link, dict(link, source="S1"), dict(link, anchor="V7-001"),
                                           dict(link, anchor="sheet-2-view-4")], {}, retained)
    kept, = result["proposals"]
    assert (kept["source_id"], kept["anchor"]) == (link["source"], link["anchor"])
    assert len(result["unresolved"]) == 3


def test_registry_keeps_gaps_rejects_mixing_reordering_and_cross_page_ids():
    _, groups = inventory()
    selected = [g for g in groups if is_membership_view(g)]

    def checked(rows):
        payload = adapter._visual_map_from_registry_groups(rows)
        return validate_detection_visual_map(normalize_detection_visual_map_group_ids(payload))

    assert [r["group_id"] for r in checked(selected)["visual_groups"]] == [
        "sheet-2-view-2", "sheet-2-view-4",
    ]
    for rows in (selected[::-1], [selected[0]] * 2, [selected[0], dict(selected[1], page_number=3)],
                 [dict(selected[0], group_id="view-001"), selected[1]]):
        with pytest.raises(DetectionVisualMapSchemaError):
            checked(rows)


def test_real_membership_request_carries_all_roles_and_unchanged_ids(monkeypatch):
    sheets = [sheet(card("legend", (5, 10, 120, 100)), card("section", (130, 10, 245, 100)),
                    card("front_elevation", (310, 10, 399, 100)))]
    cache = {"result": run(monkeypatch, [dict(sheets=sheets)])}
    issued = deepcopy(cache["result"][2]["islands"])
    captured = []

    def stream(client, **request):
        captured.append(request)
        fields = request["output_config"]["format"]["schema"]["properties"]
        return mock_response({name: [] for name in fields}, request["model"])

    hooks = adapter.DetectionRegistryHooks(
        stream, normalize_detection_visual_map_group_ids,
        adapter.compile_detection_v5_semantic_facts, adapter.compile_detection_v5_merge_edges,
        lambda **kw: 500, membership_inventory=lambda *args: None, defer_render_review=True,
    )
    _, registry, event = adapter.run_anthropic_detection_visual_registry_agent(
        file_name="test.png", company_id="test", file_bytes=image(), page_images=[image()],
        regions=[], ocr_package={"evidence": {}}, verified_inventory=cache, review_hooks=hooks,
    )
    usage = event["raw_usage"]
    assert usage["island_verification"]["islands"] == issued
    assert {v["role"] for v in issued.values()} == {
        "Product View", "Supporting Evidence", "Document Context",
    }
    assert registry["objects"][0]["visual_group_ids"] == ["sheet-1-view-3"]
    request = captured[0]
    assert membership.inventory_of(request)[0] == {"sheet-1-view-3": (1, "front_elevation")}
    text = request["messages"][0]["content"][-1]["text"]
    for key, island in issued.items():
        assert text.count(f'{key}|P1|Type={island["t"]}|Role={island["role"]}|') == 1
    assert not re.search(r"V7-|registry_view:sheet-|^S[0-9]+ ", text, re.MULTILINE)
    overview, = usage["v5_9_review_page_context_audit"]
    overlay, = overview["overlays"]
    assert overlay["label"] == overlay["group_id"] == "sheet-1-view-3"
    assert overlay["label_bbox"][2] < overview["overview_size"][0]
