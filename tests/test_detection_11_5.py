"""A cited member may explain a relation. A shared source never proves a merge."""
from copy import deepcopy
from itertools import permutations

import pytest

from agents.detection_group_evidence import context_callouts, resolve_groups
from agents.detection_membership_v11 import localize
from agents.detection_ordinary_membership import focused_page_questions
from agents.detection_shared_sources import PLAN_KINDS, freeze_source_links, source_catalog


def claim(witness, refs, kind="matching_topology"):
    return dict(evidence_type=kind, source_fact_ids=refs, observation="Matching pane layout",
                structural_witness=dict(kind="third_view_shows_both", witness_view_id=witness))


def localized(members, *rows):
    payload = dict(object_hypotheses=[dict(group_ids=list(members), evidence=list(rows))])
    issues = localize(payload, view_pages=dict.fromkeys("abcd", 1), facts={})
    return payload["object_hypotheses"], issues


@pytest.mark.parametrize("witness", "abc")
def test_topology_independent_of_optional_role_and_order(witness):
    for members in permutations("abc"):
        row = claim(witness, ["registry_view:" + v for v in reversed(members)])
        original = deepcopy(row)
        plain = dict(row)
        del plain["structural_witness"]
        groups, issues = localized(members, row)
        assert not issues and groups[0]["group_ids"] == list("abc")
        assert (groups, issues) == localized(members, plain)
        assert row == original


def test_external_uncited_and_explicit_endpoints():
    groups, _ = localized("ab", claim("d", list("abd")))
    assert groups[0]["group_ids"] == list("ab")
    groups, _ = localized("abc", claim("c", list("ab")))
    assert groups[0]["group_ids"] == list("ab")
    explicit = dict(claim("c", list("abc")), group_id_a="a", group_id_b="b")
    groups, _ = localized("abc", explicit)
    assert groups[0]["group_ids"] == list("ab")
    assert not localized("ab", claim("missing", list("ab")))[0]
    assert not localized("ab", claim("b", ["a"]))[0]


@pytest.mark.parametrize("explicit", [True, False])
def test_no_fake_third_view_or_new_question(explicit):
    row = claim("b", list("ab"), "direct_shared_structure")
    if explicit:
        row.update(group_id_a="a", group_id_b="b")
    groups, issues = localized("ab", row)
    assert not groups and issues[0]["reason"] == "third_witness_is_endpoint"
    assert issues[0]["endpoints"] == ["a", "b"]
    groups, _ = localized("ab", row, claim("d", list("abd")))
    assert [e["evidence_type"] for e in groups[0]["evidence"]] == ["matching_topology"]
    dims = []
    usage = dict(scoped_reference_issues=issues, dimension_graph_audit=dict(dimension_similarity_candidates=dims))
    views = dict.fromkeys("ab", (1, "elevation"))
    def questions(components=("A", "B")):
        return focused_page_questions(usage, views, {"a": "A", "b": "B"}, [("b", "a")], components)
    assert not questions()
    pair = dict(group_id_a="A", group_id_b="B")
    dims.append(dict(pair, dimension_similarity_score=100))
    assert "third view" in questions()[1]["a", "b"]
    assert not questions(["AB"])
    usage["v7_14_conflict_membership"] = dict(decisions=[dict(pair, disposition="different_objects")])
    assert not questions()


def box(x):
    return dict(top_left_x=x, top_left_y=1, bottom_right_x=x+10, bottom_right_y=11)


def fact(key, text, x=2):
    return dict(fact_id=key, text=text, page_number=1, bbox=box(x))


def plan_case(kind, context, drop=None):
    groups = [dict(group_id=v, representation_kind="elevation", page_number=1,
                   evidence_class="object_evidence", bbox=box(30)) for v in "ab"]
    plan = dict(group_id="p", page_number=1, representation_kind=kind, bbox=box(1),
                evidence_class="document_context" if context else "object_evidence")
    catalog = source_catalog([plan, *groups])
    if not context:
        groups.append(plan)
    calls = [fact("first", "[4]"), fact("second", "[6]"), fact("left", "A"), fact("right", "B")]
    calls = [r for r in calls if r["fact_id"] != drop]
    readings = calls + [fact("title", "Item", 30)]
    caps, marks = {}, []
    for v, n in zip("ab", "46"):
        text = "Elevation " + v
        caps[v] = dict(page=1, kind="front", label=v, text=text, fact_id="cap"+v, mark=n)
        readings.extend([fact("cap"+v, text, 30), fact("num"+v, n, 30)])
        marks.append(dict(mark=n, label_ref="title", value_ref="num"+v))
    mapping = {g["group_id"]: g["group_id"] for g in groups}
    proposals = []
    edges, _ = resolve_groups(hypotheses=[], mapping=mapping, aliases={}, groups=groups, edges=[],
                              accepted=[], dimensions=[], captions=caps, marks={1: marks}, readings=readings,
                              packages=[dict(visual_group_id="p", source_facts=calls)] if not context else [],
                              catalog=catalog, proposals=proposals, projections=[], negatives=[])
    assert not edges
    return freeze_source_links(catalog, proposals, {}, mapping)["proposals"]


@pytest.mark.parametrize("kind", ["plan_view", "location_plan", "architectural_plan", "floor_plan"])
@pytest.mark.parametrize("context", [False, True])
def test_plan_kind_and_context_do_not_change_owners(kind, context):
    assert kind in PLAN_KINDS
    plans = plan_case(kind, context)
    assert sorted((p["anchor"], p["mark"]) for p in plans) == [("a", "4"), ("b", "6")]
    assert all(p["role"] == "reference" and p["scope"] == "whole_source" for p in plans)
    assert not plan_case(kind, context, "right")
    assert not plan_case(kind, context, "second")
    assert not plan_case("elevation", context)


def test_context_directions_are_local_and_unambiguous():
    catalog = source_catalog([dict(group_id="ctx", page_number=1, representation_kind="location_plan",
                                   evidence_class="document_context", bbox=box(1))])
    caps = {v: dict(page=1, kind="front", label=v, text="Front "+v, fact_id="cap"+v) for v in "bc"}
    readings = [fact("cap"+v, "Front "+v, 30) for v in "bc"] + [fact(v, v.upper()) for v in "bc"]
    fields = {(1, "15"): "title"}
    def hints():
        return context_callouts(1, catalog, caps, readings, fields)
    assert hints()["calls"] == {"b": ["b"], "c": ["c"]}
    assert not context_callouts(1, catalog, caps, readings, {})
    assert not context_callouts(1, dict(catalog, other={**catalog["ctx"], "group_id": "other"}), caps, readings, fields)
    for change in [dict(coordinate_basis="unlocalized"), dict(page_number=2), dict(bbox=box(50))]:
        readings[-1] = dict(fact("c", "C"), **change)
        assert not hints()
