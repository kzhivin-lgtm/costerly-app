from copy import deepcopy

import pytest

from agents.detection_membership_v11 import (
    corroborating_marks, localize, ownership_request, targeted_questions, technical_request,
)
from agents.detection_ordinary_membership import is_technical_request


def request():
    group = {"items": {"properties": {"evidence": {"items": {"properties": {}}}}}}
    fields = {"object_hypotheses": group, "cross_sheet_results": {}, "source_links": {}, "annotation_assignments": {}}
    content = [{"type": "text", "text": "PDF page 1"}, {"type": "image"},
               {"type": "text", "text": "Q1|A=a|B=b\nQ2|A=a|B=r\nREQUIRED CROSS-SHEET PAIRS:\nX1 a b 99"}]
    return {"messages": [{"content": content}], "output_config": {"format": {"schema": {
        "properties": fields, "required": list(fields)}}}}


def test_primary_retains_inventory_without_separate_ownership_or_render_tasks():
    original = request()
    prepared = technical_request(original, render_ids={"r"})
    assert original == request()
    assert not is_technical_request(original) and is_technical_request(prepared)
    schema = prepared["output_config"]["format"]["schema"]
    assert list(schema["properties"]) == schema["required"] == ["object_hypotheses"]
    blocks = prepared["messages"][0]["content"]
    assert blocks[:-1] == original["messages"][0]["content"][:-1]
    assert blocks[-1]["text"] == "Q1|A=a|B=b\nCROSS-SHEET CANDIDATES:\nX1 a b 99"


def row(*refs, **changes):
    return {"observation": "same distinctive joint", "source_fact_ids": list(refs), **changes}


def test_localize_only_direct_connections_with_valid_refs():
    payload = {"object_hypotheses": [{"group_ids": ["a", "b", "c", "d"], "evidence": [
        row("registry_view:a", "b", "a"), row("b", "c"),
        row("c", "d", "reading"), row("a", "bad", group_id_a="a", group_id_b="bad"),
        row("a", "d", structural_witness={"witness_view_id": "ghost"}),
    ]}]}
    issues = localize(payload, view_pages=dict(a=1, b=1, c=2, d=2), facts={"reading": {"page_number": 1}})
    group, = payload["object_hypotheses"]
    assert group["group_ids"] == ["a", "b", "c"]
    assert [(r["group_id_a"], r["group_id_b"]) for r in group["evidence"]] == [("a", "b"), ("b", "c")]
    assert {r["reason"] for r in issues} == {"outside_pair", "invalid_pair", "unknown_witness", "uncovered_views"}


@pytest.mark.parametrize("refs", [[], ["a"], ["unknown"], ["reading"]])
def test_never_invent_corroboration(refs):
    payload = {"object_hypotheses": [{"group_ids": ["a", "b"], "evidence": [row(*refs)]}]}
    localize(payload, view_pages=dict(a=1, b=1),
             facts={"reading": {"coordinate_basis": "unlocalized", "page_number": 1}})
    assert not payload["object_hypotheses"]


def views():
    return [dict(group_id=i, page_number=1, evidence_class="object_evidence", representation_kind=k)
            for i, k in [("a", "front_elevation"), ("b", "plan_view")]]


def test_printed_mark_needs_independent_visual_support_and_exactly_two_projections():
    labels = {"1": [dict(mark="A", label_ref="f1", value_ref="f2")]}
    facts = [row("a", "b", evidence_type="unique_geometry", group_id_a="a", group_id_b="b")]
    assert len(corroborating_marks(facts, views(), labels)) == 1
    assert not corroborating_marks([], views(), labels)
    assert not corroborating_marks(facts, [*views(), dict(views()[0], group_id="c")], labels)
    assert not corroborating_marks(facts, views(), {1: labels["1"] * 2})


def test_targeted_review_ambiguous_high_scores_do_not_force_merges():
    scores = [dict(group_id_a=a, group_id_b=b, dimension_similarity_score=s)
              for a, b, s in [("a", "b", 100), ("b", "c", 99), ("d", "e", 95), ("a", "e", 94)]]
    usage = {"dimension_graph_audit": {"dimension_similarity_candidates": scores},
             "cross_sheet_review": {"printed_item_marks": {"2": [{"mark": "A"}]}}}
    registry = {x: (1 if x < "f" else 2, "section") for x in "abcdefg"}
    qs = {1: {tuple(k): "missing" for k in ["ab", "bc", "de", "ae"]}, 2: {("f", "g"): "missing"}}
    selected, skipped = targeted_questions(qs, usage, registry, {x: x for x in registry})
    assert selected == {1: {("d", "e"): "missing"}, 2: qs[2]}
    assert len(skipped) == 3


def test_ownership_cannot_rewrite_groups_and_skips_single_caption_owner():
    options = dict(sources={}, marks={}, annotations=[dict(annotation_id="n", page_number=1)], views=views())
    original = request()
    copy = deepcopy(original)
    extra = ownership_request(original, **options)
    assert copy == original
    assert extra["output_config"]["format"]["schema"]["required"] == ["annotation_assignments"]
    assert ownership_request(original, **options, caption_pairs=[dict(group_id_a="a", group_id_b="b")]) is None
    options["marks"] = {1: ["a", "b"]}
    extra = ownership_request(original, **options)
    assert set(extra["output_config"]["format"]["schema"]["properties"]) == {"annotation_assignments", "source_links"}


def test_naming_isolates_extra_duplicate_and_missing_ids_instead_of_shifting_names():
    from agents.naming_lab import apply_name_mapping, isolate_naming_rows
    locked = [dict(object_id=k, current_name="Original " + k) for k in "abc"]
    detected = deepcopy(locked)
    result = {"names": [dict(object_id=key, name_en=name, name_original="")
                        for key, name in [("x", "Table"), ("b", "Shelf"), ("a", "Chair"), ("b", "Door")]]}
    issues = isolate_naming_rows(locked, result)
    assert [issue["reason"] for issue in issues] == ["unissued_id", "duplicate_id", "missing_id"]
    apply_name_mapping(detected, locked, result)
    assert [v["object_name"] for v in detected] == ["Chair", "Original b", "Original c"]
    with pytest.raises(ValueError, match="unique"):
        isolate_naming_rows([locked[0], locked[0]], result)


def test_naming_sixteenth_proposal_cannot_create_or_rename_a_fifteenth_card():
    from agents.naming_lab import apply_name_mapping, isolate_naming_rows
    locked = [dict(object_id=f"object-{k:03d}", current_name=str(k)) for k in range(1, 16)]
    detected = deepcopy(locked)
    result = {"names": [dict(object_id=f"object-{k:03d}", name_en=f"Cabinet {k}", name_original="")
                        for k in range(16, 0, -1)]}
    assert isolate_naming_rows(locked, result) == [{"row": 0, "reason": "unissued_id"}]
    apply_name_mapping(detected, locked, result)
    assert [v["object_name"] for v in detected] == [f"Cabinet {i}" for i in range(1, 16)]


@pytest.mark.parametrize("answer, status", [
    ('{"annotation_assignments": [], "object_hypotheses": [{"group_ids":["x"]}]}', "end_turn"),
    ("{}", "incomplete"), ("{", "invalid_json"), ('{"annotation_assignments":[1]}', "incomplete"),
])
def test_auxiliary_call_is_single_and_cannot_change_technical_groups(monkeypatch, answer, status):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from agents.detection_membership_v11 import collect_ownership
    from agents import anthropic_adapter
    monkeypatch.setattr(anthropic_adapter, "summarize_detection_provider_call", lambda **kw: {})
    response = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=answer)])
    stream = Mock(return_value=(response, {}))
    extra = ownership_request(request(), sources={}, marks={}, views=views(),
                              annotations=[dict(annotation_id="n", page_number=1)])
    extra["model"] = "test"
    extra["messages"][0]["content"][1]["source"] = {"data": "abcd"}
    result, audit = collect_ownership(extra, stream=stream, client=None)
    stream.assert_called_once()
    assert result == ({"annotation_assignments": []} if status == "end_turn" else {})
    assert audit["status"] == status
    stream.side_effect = RuntimeError("cancelled")
    with pytest.raises(RuntimeError, match="cancelled"):
        collect_ownership(extra, stream=stream, client=None)


@pytest.mark.parametrize("vertical", [False, True])
def test_exterior_captions_require_unique_adjacent_view_and_matching_visual_evidence(vertical):
    from agents.detection_item_review import exterior_captions, caption_relations, counterevidence

    def box(x, y, r, b):
        if vertical:
            x, y, r, b = y, x, b, r
        return dict(top_left_x=x, top_left_y=y, bottom_right_x=r, bottom_right_y=b)

    views = [dict(group_id=g, page_number=1, evidence_class="object_evidence",
                  bbox=box(x, 10, x+100, 110)) for x, g in [(10, "a"), (210, "b")]]
    rows = [dict(location="outside_views", fact_id=g, page_number=1, text=f"Elevation {g} [4]",
                 bbox=box(x, 116, x+60, 126)) for x, g in [(20, "a"), (220, "b")]]
    caps = exterior_captions(rows, views)
    assert set(caps) == {"a", "b"}
    assert not exterior_captions(rows, views + [dict(v, group_id="dup") for v in views])
    assert not exterior_captions([dict(rows[0], bbox=box(20, 130, 80, 140))], views)
    assert not exterior_captions([dict(rows[0], page_number=2)], views)
    assert not exterior_captions([dict(rows[0], text="410")], views)
    pair = dict(group_id_a="a", group_id_b="b")
    proof = [dict(pair, evidence_type="matching_topology")]
    matching = [dict(pair, same_page=True, pixel_outline={"match":True})]
    marks = {1:[{"mark":"4"}]}
    assert caption_relations(caps, proof, matching, marks)[0]["source_fact_ids"] == ["a","b"]
    assert not caption_relations(caps, [], matching, marks)
    assert not caption_relations(caps, proof, [], marks)
    assert not caption_relations(caps, proof, matching, {1:marks[1]*2})
    assert not caption_relations(dict(caps, b=dict(caps["b"], mark="5")), proof, matching, marks)
    facts = {"a":{"a":caps["a"]}}
    assert counterevidence(dict(view="a",role="reference"), [], facts)
    assert not counterevidence(dict(view="a",role="depiction"), [], facts)
