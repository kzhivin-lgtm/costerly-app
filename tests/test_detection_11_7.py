"""Detection 11.7 regression tests. All transports are local."""
import json
from unittest.mock import patch

import pytest
from jsonschema import Draft202012Validator

from agents import anthropic_adapter as a
from agents.detection_disputed_readings import LIMIT, candidates, material, settle, transcribe
from agents.detection_ordinary_membership import (
    FOCUSED_LIMIT, compatible_additions, local_admission_questions, pair_answers, pair_slots, request_hash,
)


def primary_request(active):
    from test_agent_timing import _Response, _visual_registry_payload
    groups = [
        dict(group_id=f"raw-{i}", page_number=1 if i < 3 else 2, representation_kind="elevation",
             location_hint="middle", visual_description="independent manufactured view")
        for i in range(1, 4)
    ]
    discovery = _visual_registry_payload(dict(visual_groups=groups))
    for k in ("document_scope", "semantic_facts", "object_hypotheses"):
        discovery.pop(k)
    discovery["page_coverage"] = {"1": 2, "2": 1}
    captured = []
    replies = iter([json.dumps(discovery), json.dumps({"object_hypotheses": []})])

    def stream(client, **kwargs):
        captured.append(kwargs)
        return _Response(), {"request_started_at": "2026-10-16T00:00:00+00:00",
                             "request_finished_at": "2026-10-16T00:00:01+00:00"}

    hooks = a.DetectionRegistryHooks(
        stream, a.normalize_detection_visual_map_group_ids, a.compile_detection_v5_semantic_facts,
        a.compile_detection_v5_merge_edges, lambda **kw: 5000, membership_inventory=lambda *args: None,
    )
    pairs = [("raw-1", "raw-2")] if active else []
    with (patch.object(a, "get_anthropic_client", return_value=object()),
          patch.object(a, "extract_text_from_claude_response", side_effect=lambda r: next(replies)),
          patch.object(a, "build_detection_v714_conflict_membership_matrix", return_value=(pairs, {}))):
        _, _, usage = a.run_anthropic_detection_visual_registry_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf", page_images=[b"1", b"2"],
            regions=[], ocr_package=None, model="claude-haiku-5-5",
            document_category="ordinary_object_set", review_hooks=hooks,
        )
    return captured[-1], usage["raw_usage"]


def test_ordinary_membership_request_independent_of_local_admission():
    plain, before = primary_request(False)
    conflict, after = primary_request(True)
    assert request_hash(plain) == request_hash(conflict)
    assert before["membership_view_labels"] == after["membership_view_labels"]
    assert set(conflict["output_config"]["format"]["schema"]["properties"]) == {
        "object_hypotheses", "standalone_view_ids", "uncertain_view_ids",
    }
    assert after["v7_14_conflict_membership"]["route"] == "focused"


def test_admitted_pair_only_once_and_only_if_unresolved():
    labels = {"a": "v1", "b": "v2"}
    usage = dict(membership_view_labels=labels, v7_14_conflict_membership=dict(
        route="focused", required_pairs=[dict(group_id_a="a", group_id_b="b")]))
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


@pytest.mark.parametrize("n", [1, FOCUSED_LIMIT-1, FOCUSED_LIMIT, FOCUSED_LIMIT+1])
def test_focused_grammar_and_local_authority(n):
    pairs = [("a", str(i)) for i in range(n)]
    if n > FOCUSED_LIMIT:
        with pytest.raises(ValueError):
            pair_slots(pairs)
        return
    slots, schema = pair_slots(pairs)
    answer = {k: dict(verdict="same", both_visible=True, topology="Unique recessed handle", geometry="")
              for k in slots}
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
    assert len(accept()) == n-1
    del answer["P1"]["source_fact_ids"]
    answer["P1"]["both_visible"] = False
    assert len(accept()) == n-1
    answer["P1"]["both_visible"] = True
    visible.remove("0")
    assert len(accept()) == n-1
    visible.add("0")
    issued.remove("registry_view:0")
    assert len(accept()) == n-1


@pytest.mark.parametrize("left,right,kind", [
    ("N - 02", "n-02", None), ("A-02", "A-03", "identifier"), ("1,50", "1.50", None),
    ("35", "3.5", "dimension"), ("section A", "Section B", "caption"),
    ("חזית A", "חזית A.", None), ("Фасад А", "Фасад Б", "caption"),
    ("Room 15 m²", "Mirror panel", "area_label"), ("חיפוי מראה", 'מטבח 15 מ"ר', "area_label"),
    ("regular note", "unrelated note", None), ("5 20 33", "52033", None),
])
def test_material_only(left, right, kind):
    assert material(left, right) == material(right, left) == kind


def test_unlocalized_neighbors_and_unresolved_alternatives_are_not_votes():
    box = dict(top_left_x=10, top_left_y=20, bottom_right_x=85, bottom_right_y=30)
    facts = [dict(fact_id=str(i), source=source, page_number=1, bbox=area, text=text)
             for i, (source, area, text) in enumerate([
                 ("mistral_ocr", box, "A-01"), ("google_page", {}, "A-02"),
                 ("google_page", dict(box, top_left_y=32, bottom_right_y=42), "A-03"),
             ])]
    assert not candidates(facts, [])
    facts.append(dict(fact_id="3", source="google_page", page_number=1, bbox=box, text="A-04"))
    rows = candidates(facts, [])
    assert len(rows) == 1
    for answer, expected in [("A-01", {"3"}), ("A-04", {"0"}), ("A-99", {"0", "3"}), ("", {"0", "3"})]:
        assert settle(rows, {"L1": {}}, {"L1": answer})[0] == expected
    assert settle(rows, {}, {"L1": "A-01"})[0] == {"0", "3"}
    assert len(facts) == 4


@pytest.mark.parametrize("n", [0, LIMIT-1, LIMIT, LIMIT+1])
def test_dispute_transport_blind_and_bounded(n):
    blocks = {f"L{i+1}": dict(type="image", source=dict(data="AA==")) for i in range(n)}
    def stream(client, **kwargs):
        assert [b["text"] for b in kwargs["messages"][0]["content"] if b["type"] == "text"] == list(blocks)
        assert set(kwargs["output_config"]["format"]["schema"]["required"]) == set(blocks)
        raise OSError("offline")
    with patch.object(a, "get_anthropic_client", return_value=None):
        if n > LIMIT:
            with pytest.raises(ValueError):
                transcribe(blocks, "test", stream)
        else:
            answers, receipt = transcribe(blocks, "test", stream)
            assert not answers and receipt["status"] == ("unavailable" if n else "no_crops")


@pytest.mark.parametrize("answer,accepted", [("B חזית", True), ("חזית B", True), ("C חזית", False),
                                              ("9-] B חזית", False)])
def test_rtl_order_does_not_rewrite_the_author(answer, accepted):
    rows = [dict(page=1, kind="caption", bbox={}, alternatives={"חזיתb": ["one"], "חיותb": ["two"]},
                 fragments={})]
    _, audit = settle(rows, {"L1": {}}, {"L1": answer})
    assert audit[0]["confirmed_ids"] == (["one"] if accepted else [])


def test_rotation_with_two_valid_readings_is_unresolved():
    rows = [dict(page=1, kind="dimension", bbox={}, alternatives={"60": ["a"], "09": ["b"]}, fragments={})]
    assert settle(rows, {"L1": {}}, {"L1": "60"})[0] == {"a", "b"}


def test_indirect_conflict_does_not_undo_independent_addition():
    def edge(a, b):
        return dict(group_id_a=a, group_id_b=b, relationship="same_object_view")
    ledger = {}
    original = [edge("a", "b")]
    added = [edge("b", "c"), edge("x", "y")]
    assert compatible_additions(original, added, {("a", "c")}, ledger) == [edge("x", "y")]
    assert original == [edge("a", "b")]
    assert ledger["local_exclusions"][0]["action"] == "negative_pair"
