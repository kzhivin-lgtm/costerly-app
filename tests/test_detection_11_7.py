"""Detection 11.7 regression tests. All transports are local."""

import json
from unittest.mock import patch

import pytest
from jsonschema import Draft202012Validator

from agents import anthropic_adapter as a
from agents.detection_ordinary_membership import (
    FOCUSED_LIMIT,
    compatible_additions,
    local_admission_questions,
    pair_answers,
    pair_slots,
    request_hash,
)


def primary_request(active, *, count=2):
    from island_fixture import card, sheet, image, mock_response

    discovery = dict(
        sheets=[
            sheet(*(card(b=(20 + i * 50, 30, 58 + i * 50, 120)) for i in range(count))),
            sheet(card(), p=2),
        ]
    )
    captured = []

    def stream(client, **kwargs):
        captured.append(kwargs)
        fields = kwargs["output_config"]["format"]["schema"]["properties"]
        if "sheets" in fields:
            if "dimension_unit" in fields:
                discovery["dimension_unit"] = "mm"
            return mock_response(discovery, kwargs["model"])
        return mock_response({k: [] for k in fields}, kwargs["model"])

    hooks = a.DetectionRegistryHooks(
        stream,
        a.normalize_detection_visual_map_group_ids,
        a.compile_detection_v5_semantic_facts,
        a.compile_detection_v5_merge_edges,
        lambda **kw: 5000,
        membership_inventory=lambda *args: None,
    )
    with patch.object(a, "get_anthropic_client", return_value=object()):
        _, _, usage = a.run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf",
            company_id="001",
            file_bytes=b"pdf",
            page_images=[image(), image()],
            regions=[],
            ocr_package={"evidence": {"annotation_receipts": []}} if active else {},
            review_hooks=hooks,
        )
    return captured[-1], usage["raw_usage"]


def test_ordinary_membership_request_independent_of_local_admission():
    plain, before = primary_request(False)
    conflict, after = primary_request(True)
    assert request_hash(plain) == request_hash(conflict)
    assert before["issued_view_ids"] == after["issued_view_ids"]
    assert all(key == value for key, value in after["issued_view_ids"].items())
    assert set(conflict["output_config"]["format"]["schema"]["properties"]) == {
        "object_hypotheses",
        "standalone_view_ids",
        "uncertain_view_ids",
    }
    assert len(after["island_verification"]["islands"]) == 3


def test_admitted_pair_only_once_and_only_if_unresolved():
    labels = {"a": "v1", "b": "v2"}
    usage = dict(
        membership_view_labels=labels,
        v7_14_conflict_membership=dict(
            route="focused", required_pairs=[dict(group_id_a="a", group_id_b="b")]
        ),
    )
    views = {"v1": (1, "plan"), "v2": (1, "section")}
    canon = {"v1": "x", "v2": "y"}
    q = {}
    local_admission_questions(q, usage, views, canon, [["x", "y"]])
    assert not q
    local_admission_questions(q, usage, views, canon, [["x"], ["y"]])
    assert list(q[1]) == [("v1", "v2")]
    q[1]["v1", "v2"] = "independent reason"
    local_admission_questions(q, usage, views, canon, [["x"], ["y"]])
    assert q == {1: {("v1", "v2"): "independent reason"}}


@pytest.mark.parametrize("n", [1, FOCUSED_LIMIT - 1, FOCUSED_LIMIT, FOCUSED_LIMIT + 1])
def test_focused_grammar_and_local_authority(n):
    pairs = [("a", str(i)) for i in range(n)]
    if n > FOCUSED_LIMIT:
        with pytest.raises(ValueError):
            pair_slots(pairs)
        return
    slots, schema = pair_slots(pairs)
    answer = {
        k: dict(verdict="same", both_visible=True, topology="Unique recessed handle", geometry="")
        for k in slots
    }
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(answer)
    assert "source_fact_ids" not in json.dumps(schema)
    visible = {v for pair in pairs for v in pair}
    issued = {"registry_view:" + v for v in visible}

    def accept():
        return pair_answers(answer, slots, issued, visible, {p: {} for p in pairs})

    assert len(accept()) == n
    assert accept()[0]["source_fact_ids"] == ["registry_view:a", "registry_view:0"]
    answer["P1"]["source_fact_ids"] = ["registry_view:neighbor"]
    assert len(accept()) == n - 1
    del answer["P1"]["source_fact_ids"]
    answer["P1"]["both_visible"] = False
    assert len(accept()) == n - 1
    answer["P1"]["both_visible"] = True
    visible.remove("0")
    assert len(accept()) == n - 1
    visible.add("0")
    issued.remove("registry_view:0")
    assert len(accept()) == n - 1


@pytest.mark.parametrize(
    "text,other,same",
    [
        ("60", "09", False),
        ("35", "3.5", False),
        ("30 мм", "30MM", True),
        ("1 600", "1600", True),
        ("~35", "35", False),
        ("1,50", "1.50", True),
    ],
)
def test_numeric_reread_requires_independent_confirmation(text, other, same):
    from agents.ocr_reread import reconcile_crop
    from agents.detection_page_fusion import rectangle

    box = rectangle((1, 1, 22, 22))
    rows = [dict(source=k, text=t, bbox=box) for k, t in [("google_crop", text), ("mistral_crop", other)]]
    accepted, report = reconcile_crop(1, dict(bbox=box), rows)
    assert bool(accepted) == same and report["observations"] == rows


@pytest.mark.parametrize("n", [0, 1, 4, 5, 17, 25])
def test_all_independent_regions_are_targeted_once(n):
    from agents.ocr_reread import reread_regions
    from agents.detection_page_fusion import rectangle

    regions = [dict(page_number=1, bbox=rectangle((2, i * 50, 44, i * 50 + 25))) for i in range(n)]
    rereads = reread_regions(dict(page_number=1), dict(missing_readings=regions * 2), [])
    assert len(rereads) == n


@pytest.mark.parametrize("text", ["חזית B", "חזית A", "Фасад Б", "No. A-23"])
def test_supplemental_text_preserves_original(text):
    from agents.ocr_reread import reconcile_crop
    from agents.detection_page_fusion import rectangle

    box = rectangle((1, 1, 22, 22))
    rows = [dict(source="google_crop", text=text, bbox=box)]
    accepted, report = reconcile_crop(1, dict(bbox=box), rows)
    assert accepted[0]["text"] == report["observations"][0]["text"] == text


def test_indirect_conflict_does_not_undo_independent_addition():
    def edge(a, b):
        return dict(group_id_a=a, group_id_b=b, relationship="same_object_view")

    ledger = {}
    original = [edge("a", "b")]
    added = [edge("b", "c"), edge("x", "y")]
    assert compatible_additions(original, added, {("a", "c")}, ledger) == [edge("x", "y")]
    assert original == [edge("a", "b")]
    assert ledger["local_exclusions"][0]["action"] == "negative_pair"
