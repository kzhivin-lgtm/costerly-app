"""Regression boundaries for joint owner evidence and continuous progress."""
from itertools import permutations

import pytest

from agents.detection_membership_followup import review_split_candidates
from agents.detection_ordinary_membership import (
    compatible_additions, group_overrides, partial_group_questions,
)
from ui.processing_forecast import build_stage_progress_plan, progress_stage_id


def record():
    return dict(status="end_turn", mark="A", accepted_pairs=[["a", "b"], ["a", "c"]],
                views={k: dict(role="depiction", fact="SF"+k, feature="local joint "+k) for k in "abc"})


def test_group_beats_indirect_veto_only_inside_its_own_boundary():
    def link(a, b):
        return dict(group_id_a=a, group_id_b=b, relationship="same_object_view")
    negatives = {("b", "c"), ("a", "b"), ("c", "x")}
    for order in permutations(record()["accepted_pairs"]):
        result = group_overrides([{**record(), "accepted_pairs": order}], negatives, set())
        assert result == {("b", "c"), ("a", "b")}
        base = [link("a","b")]
        extra = [link("a","c"), link("c","x")]
        assert compatible_additions(base, extra, negatives-result, {}) == extra[:1]
        assert group_overrides([record()], negatives, {("b", "c")}) == set()


@pytest.mark.parametrize("invalid", [
    {"fact": "SFa"}, {"role": "other"}, {"role": "reference"}, {"feature": ""},
    {"role": "uncertain"}, {"fact": None},
])
def test_weak_group_cannot_reverse_a_pair(invalid):
    r = record()
    r["views"]["b"].update(invalid)
    assert not group_overrides([r], {("a","c")}, set())
    assert not group_overrides([{**record(), "accepted_pairs": [["a","b"]]}], {("a","b")}, set())


def test_partial_projection_only_nominates_one_unresolved_view():
    views = dict.fromkeys("abc", (1, "elevation"))
    canonical = {v:v.upper() for v in views}
    group = dict(group_ids=list(views), evidence=[dict(observation="matching bays", source_fact_ids=["a","b"])])
    questions = {}
    def check(scores, hypotheses):
        pairs = [("a","c"), ("b","c")]
        deferred = [dict(page=1, views=list(p), reason="no_unique_target") for p in pairs]
        usage = {"dimension_graph_audit": {"dimension_similarity_candidates": [
            dict(group_id_a=a.upper(), group_id_b=b.upper(), dimension_similarity_score=score)
            for (a,b),score in zip(pairs,scores)]}}
        ctx = partial_group_questions(hypotheses, usage, views, canonical, questions, deferred)
        return ctx, len(deferred)
    assert check([98,98], [group]) == ({},2)
    assert check([94,80], [group]) == ({},2)
    assert check([99,80], [group,group]) == ({},2)
    assert not questions
    assert check([99,80], [group]) == ({("a","c"):["a","b","c"]},1)
    assert list(questions[1]) == [("a","c")]


def test_split_request_sees_the_owner_and_only_answers_the_requested_pair():
    def capture(**request):
        content = request["messages"][0]["content"]
        assert sum(x["type"]=="image" for x in content)==3
        assert list(request["output_config"]["format"]["schema"]["properties"]) == ["P1"]
        return None, {}
    proof, decisions, _ = review_split_candidates(
        [dict(group_id_a="a",group_id_b="b")], dict.fromkeys("abcx",b"image"), [],
        model="fixture",stream=capture,components=[["a","c"],["b"],["x"]])
    assert not proof and decisions[0]["status"]=="incomplete_response"


def test_same_page_count_different_work_and_recovery():
    assert progress_stage_id("Discovery batch 3 of 3") == "discovery_3"
    assert progress_stage_id("Discovery coverage recovery") == "coverage"
    assert progress_stage_id("Discovery unknown") is None
    def history(n,seconds):
        return dict(status="succeeded",raw_usage=dict(page_count=15,duration_seconds=seconds+5,
            stage_aware_progress_plan_input=dict(discovery_batches_estimated_tokens=[10000]*n),
            v6_43_processing_stage_ledger=[
                dict(label="Discovery batch 1 of 3" if n>1 else "Discovery started",duration_seconds=seconds),
                dict(label="Saving results",duration_seconds=5)]))
    rows=[history(n,n*70) for n in (1,3) for _ in range(3)]
    bad=history(3,800)
    bad["raw_usage"]["v6_43_processing_stage_ledger"][0]["duration_seconds"]="unknown"
    def plan(n):
        return build_stage_progress_plan(page_count=15,elapsed_seconds=10,history=rows+[bad],
            plan_input=dict(discovery_batches_estimated_tokens=[10000]*n))
    assert plan(1)["remaining"]["discovery_1"] == [84,14]
    assert plan(3)["remaining"]["discovery_1"] == [224,14]
    assert plan(2)["remaining"] == {}
