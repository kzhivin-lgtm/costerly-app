"""Detection 11.1: ownership is separate from projection geometry and reference planes."""

from itertools import combinations
import pytest

from agents.anthropic_adapter import isolate_render_rows
from agents.detection_group_evidence import (
    caption_questions,
    plan_links,
    protect_partition,
    resolve_groups,
    verified_fields,
)
from agents.detection_membership_v11 import localize
from agents.detection_ordinary_membership import preserves_components
from agents.detection_projections import comparison_sets, prepare_projections


def box(x, y, r, b):
    return dict(top_left_x=x, top_left_y=y, bottom_right_x=r, bottom_right_y=b)


def reading(key, value, x=10, y=10):
    return dict(fact_id=key, text=value, page_number=1, bbox=box(x, y, x + 4, y + 4))


def group(key, role, bounds=None):
    return dict(
        group_id=key,
        representation_kind=role,
        page_number=1,
        evidence_class="object_evidence",
        bbox=bounds or box(0, 0, 100, 100),
    )


def test_partition_before_pair_star_keeps_the_correct_siblings():
    row = dict(
        evidence_type="explicit_document_relation",
        observation="Elevation lettering",
        source_fact_ids=["a", "registry_view:b", "c"],
    )
    payload = dict(object_hypotheses=[dict(group_ids=list("abc"), evidence=[row])])
    labels = {v: ((1, "product"), "5" if v == "a" else "9") for v in "abc"}
    localize(payload, view_pages=dict.fromkeys("abc", 1), facts={}, labels=labels)
    assert payload["object_hypotheses"][0]["group_ids"] == ["b", "c"]
    edges = [dict(group_id_a=a, group_id_b=b, relationship="same_object_view") for a, b in ["ax", "xb", "bc"]]
    assert protect_partition(edges, labels, []) == [edges[0], edges[2]]


def test_focus_only_for_matching_verified_field_and_projection_geometry():
    readings = [
        reading("title", "product"),
        reading("num", "05"),
        reading("fa", "Elevation F [5]"),
        reading("fb", "Elevation G [05]"),
    ]
    marks = {1: [dict(label_ref="title", value_ref="num", mark="5")]}
    captions = {
        v: dict(label=k, kind="Elevation", fact_id="f" + v, text=r["text"], page=1, mark="05")
        for v, k, r in zip("ab", "fg", readings[2:])
    }
    pair = dict(
        group_id_a="a",
        group_id_b="b",
        features=[dict(left_mm=800, right_mm=800)],
        pixel_outline=dict(match=True),
    )
    usage = dict(
        drawing_text=dict(exterior_captions=captions, page_readings=readings),
        dimension_graph_audit=dict(dimension_similarity_candidates=[pair]),
        view_evidence_packages=[dict(visual_group_id=v, page_number=1) for v in "ab"],
        cross_sheet_review=dict(printed_item_marks=marks),
    )
    assert caption_questions(usage) == {("a", "b")}
    readings[1]["coordinate_basis"] = "unlocalized"
    assert not verified_fields(readings, marks) and not caption_questions(usage)


@pytest.mark.parametrize(
    "missing", ["", "uncited", "witness_only", "callout", "dimensions", "negative", "competitor"]
)
def test_cited_member_can_also_be_a_structural_witness(missing):
    groups = [group(v, "section" if v == "s" else "plan_view") for v in "abs"]
    support = dict(kind="third_view_shows_both", witness_view_id="a", connection="JD-11 common joint")
    row = dict(
        evidence_type="direct_shared_structure",
        structural_witness=support,
        source_fact_ids=list("ab" if missing == "uncited" else "abs"),
        observation="matching joint",
    )
    hypotheses = [dict(group_ids=list("bs" if missing == "witness_only" else "abs"), evidence=[row])]
    if missing == "competitor":
        hypotheses.append(dict(group_ids=["b", "unissued"], evidence=[]))
    ids = {k: k for k in "abs"}
    dims = [
        dict(
            group_id_a=a,
            group_id_b=b,
            dimension_similarity_score=100,
            features=[dict(left_mm=n, right_mm=n) for n in [100, 900]],
        )
        for a, b in combinations("abs", 2)
    ]
    edges, trace = resolve_groups(
        hypotheses=hypotheses,
        mapping=ids,
        aliases=ids,
        groups=groups,
        edges=[],
        accepted=[dict(row, group_id_a="b", group_id_b="s")],
        dimensions=dims[1:] if missing == "dimensions" else dims,
        captions={},
        marks={},
        readings=[],
        packages=[
            dict(visual_group_id=k, source_facts=[reading("item", "JD-11")])
            for k in ("ab" if missing == "callout" else "abs")
        ],
        catalog={},
        proposals=[],
        negatives=[("b", "s")] if missing == "negative" else [],
    )
    assert len(edges) == (0 if missing else 2)
    assert bool(trace) == (not missing)


@pytest.mark.parametrize("mutation", ["", "no cut", "no spans", "mixed", "unlocalized"])
def test_split_only_with_independent_projections(mutation):
    plan = group("p", "elevation", box(0, 0, 200, 50))
    front = group("f", "elevation", box(0, 60, 180, 160))
    payload = dict(
        visual_groups=[plan, front],
        classifications=[dict(group_id=v, evidence_class="object_evidence") for v in "pf"],
    )
    facts = [
        reading("top", "Top view"),
        reading("left", "K"),
        reading("right", "K", 50),
        reading("cut", "K - K", 10, 170),
        reading("h", "45"),
        reading("d", "67"),
        reading("w", "320"),
        reading("h2", "45", 10, 80),
        reading("d2", "67", 10, 85),
        reading("w2", "320", 120, 90),
    ]
    if mutation == "no cut":
        facts.pop(2)
    if mutation == "no spans":
        facts.pop()
    if mutation == "unlocalized":
        facts[0]["coordinate_basis"] = "unlocalized"
    boxes = [box(0, 60, 40, 160), box(30 if mutation == "mixed" else 50, 60, 200, 160)]
    regions = [
        dict(candidate_region_id=str(i), bbox=b, basis="mistral_graphic_region", page_number=1)
        for i, b in enumerate(boxes)
    ]
    audit = prepare_projections(
        payload, facts, regions, {1: dict(fusion_dimensions=dict(width=250, height=200))}
    )
    assert len(payload["visual_groups"]) == (3 if not mutation else 2)
    if not mutation:
        assert audit[-1]["previous_bbox"] == box(0, 60, 180, 160)
        assert plan["representation_kind"] == "plan_view" and front["bbox"] == boxes[1]
        assert payload["visual_groups"][-1]["bbox"] == boxes[0]


def test_three_distinct_shared_axes_only_nominate_views():
    groups = [group("p", "plan_view"), group("e", "elevation"), group("s", "section")]
    inv = [
        dict(group_id=g["group_id"], occurrences=[dict(value_mm=v) for v in vs])
        for g, vs in zip(groups, [(20, 600), (600, 900), (20, 900)])
    ]
    assert comparison_sets(inv, groups, [])[0]["views"] == ["e", "p", "s"]
    inv[-1]["occurrences"].pop()
    assert not comparison_sets(inv, groups, [])


def test_only_new_conflicts_are_blocked():
    assert preserves_components(["ab", "c"], ["ab", "c"], ["ab"])
    assert not preserves_components(["ab", "c"], ["abc"], ["ac"])
    assert not preserves_components(["ab", "c"], ["a", "bc"], [])


@pytest.mark.parametrize("bad", ["extra", "duplicate", "foreign", "type", "unknown"])
def test_render_failure_is_local_to_its_id(bad):
    groups = [group("f", "section"), group("a", "presentation_render"), group("b", "presentation_render")]
    first = dict(
        render_group_id="a",
        disposition="attach",
        technical_group_id="f",
        evidence_type="matching_topology",
        visual_witness="distinctive stepped front",
    )
    second = dict(first, render_group_id="b")
    changes = {
        "extra": dict(disposition="no_match"),
        "duplicate": {},
        "foreign": dict(technical_group_id="other"),
        "type": dict(visual_witness=[]),
        "unknown": dict(render_group_id="ghost"),
    }
    rows = [first, dict(second, **changes[bad])]
    if bad == "duplicate":
        rows.append(second)
    facts, _, issues = isolate_render_rows(rows, groups, dict(a="x", b="y", f="front"))
    assert issues and [(f["group_id_a"], f["group_id_b"]) for f in facts] == [("x", "front")]


@pytest.mark.parametrize("drop", ["", "mark", "letter", "field", "boundary"])
def test_plan_extension_needs_distinct_calls_and_one_physical_boundary(drop):
    catalog = {
        "main": group("plan", "plan_view", box(0, 0, 90, 40)),
        "extension": group("tail", "elevation", box(0 if drop != "boundary" else 10, 30, 40, 100)),
    }
    catalog["main"]["class"] = "document_context"
    catalog["extension"]["class"] = "object_evidence"
    captions = {v: dict(label=v, kind="elevation", page=1) for v in "ab"}
    readings = [reading("mark", "12-"), reading("letter", "A", 8, 80), reading("ref", "B", 70, 10)]
    links = plan_links(
        "tail",
        set("ab"),
        page=1,
        catalog=catalog,
        token={"tail": "extension"},
        captions=captions,
        fields={} if drop == "field" else {(1, "12"): "title"},
        readings=[r for r in readings if r["fact_id"] != drop],
        packages={},
        roles={},
    )
    assert [k for k, *_ in links] == ([] if drop else ["main", "extension"])


@pytest.mark.parametrize("vertical", [True, False])
def test_outside_plan_caption_requires_unique_owner(vertical):
    view = group("p", "section")
    payload = dict(visual_groups=[view], classifications=[dict(group_id="p", evidence_class="object_evidence")])
    caption = reading("t", "Top view")
    caption["bbox"] = box(100, 20, 105, 70) if vertical else box(20, 100, 70, 105)
    assert prepare_projections(payload, [caption], [], {})[0]["action"] == "authored_plan"
    view["representation_kind"] = "section"
    caption["text"] = "see top view for notes"
    assert not prepare_projections(payload, [caption], [], {})


def test_complete_projection_question_requires_all_three_strengths_and_visual_proofs():
    from agents.detection_membership_v11 import targeted_questions
    from agents.detection_ordinary_membership import unambiguous_recovery_edges

    views = {k: (3, "plan_view" if k == "p" else "elevation") for k in "pab"}
    ids = {k: k for k in views}
    pairs = list(combinations(sorted(views), 2))
    queue = {3: dict.fromkeys(pairs, "spans")}
    scores = [dict(group_id_a=a, group_id_b=b, dimension_similarity_score=99) for a, b in pairs]
    usage = dict(dimension_graph_audit=dict(dimension_similarity_candidates=scores))
    assert not targeted_questions(queue, usage, views, ids)[0]
    usage["projection_review"] = dict(comparisons=[dict(page=3, views=list(views))])
    assert set(targeted_questions(queue, usage, views, ids)[0][3]) == set(pairs)
    scores[0]["dimension_similarity_score"] = 60
    assert not targeted_questions(queue, usage, views, ids)[0]
    groups = [[k] for k in views]
    assert not unambiguous_recovery_edges(scores, groups)
    assert unambiguous_recovery_edges(scores, groups, projection_sets={frozenset(views)}) == scores
    assert not unambiguous_recovery_edges(scores, groups, projection_sets={frozenset("abq")})


@pytest.mark.parametrize("case", [
    "complete", "partial", "missing_owner", "ambiguous", "low", "negative", "wrong_page",
    "missing_box", "unlocalized", "competitor", "shared", "context", "render", "explicit",
    "no_semantics", "external", "missing_pair", "witness", "unissued",
])
def test_group_with_localized_fact_ids_preserves_prior_decisions(case):
    ids = {v: v for v in "abc"}
    groups = [group(v, "section" if v == "c" else "elevation") for v in ids]
    packages = [dict(visual_group_id=v, source_facts=[reading("fact-" + v, "60")]) for v in ids]
    row = dict(evidence_type="matching_topology", observation="Same asymmetric end bay in all projections.",
               source_fact_ids=["fact-" + v for v in ids])
    hypotheses = [dict(group_ids=list(ids), evidence=[row])]
    edges = [
        dict(group_id_a=a, group_id_b=b, same_page=True, page_a=1, page_b=1,
             dimension_similarity_score=95, relationship="supporting_relation", evidence_facts=[])
        for a, b in combinations(ids, 2)
    ]
    if case == "partial":
        edges[0]["relationship"] = "same_object_view"
    if case == "missing_owner":
        row["source_fact_ids"].pop()
    if case == "unissued":
        row["source_fact_ids"].append("unknown")
    if case == "ambiguous":
        packages[0]["source_facts"].append(reading("fact-c", "60"))
    if case == "low":
        edges[-1]["dimension_similarity_score"] = 94.99
    if case == "missing_pair":
        edges.pop()
    if case == "wrong_page":
        packages[1]["source_facts"][0]["page_number"] = 2
    if case == "missing_box":
        packages[1]["source_facts"][0].pop("bbox")
    if case == "unlocalized":
        packages[1]["source_facts"][0]["coordinate_basis"] = "unlocalized"
    if case == "competitor":
        hypotheses.append(dict(group_ids=["a", "x"], evidence=[]))
    if case == "context":
        groups[0]["evidence_class"] = "document_context"
    if case == "render":
        groups[0]["representation_kind"] = "presentation_render"
    if case == "explicit":
        row.update(group_id_a="a", group_id_b="b")
    if case == "witness":
        row.update(structural_witness=dict(witness_view_id="a"))
    if case == "no_semantics":
        row["observation"] = ""
    if case == "external":
        edges.append(dict(edges[-1], group_id_b="x"))
    result, trace = resolve_groups(
        hypotheses=hypotheses, mapping=ids, aliases={}, groups=groups, edges=edges,
        accepted=[], dimensions=[], captions={}, marks={}, readings=[], packages=packages,
        catalog={"S1": dict(groups[0])}, proposals=[dict(source="S1")] if case == "shared" else [],
        negatives=[("b", "c")] if case == "negative" else [],
    )
    if case not in {"complete", "partial"}:
        assert result == edges and not trace
        return
    merged = [e for e in result if e["relationship"] == "same_object_view"]
    assert len(merged) == 2 and len(result) == len(edges)
    assert len(trace[0]["pairs"]) == (1 if case == "partial" else 2)
    for e in merged:
        if case == "partial" and e is edges[0]:
            continue
        assert e["dimension_similarity_score"] == 95
        assert e["evidence_facts"][-1]["source_fact_ids"] == [
            "fact-" + e["group_id_a"], "fact-" + e["group_id_b"]]
