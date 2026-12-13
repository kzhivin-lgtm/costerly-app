from itertools import combinations

import pytest

from agents.detection_group_evidence import protect_partition
from agents.detection_membership_v11 import (
    cited_pairs, local_conflicts, targeted_questions, technical_request, validate_document_claims,
)
from agents.detection_projections import supported_triangle
from agents.document_boilerplate import site_project_name
from agents.naming_lab import assign_ocr_drawing_indices, build_locked_naming_input, compose_name_preview


def test_complete_endpoint_is_kept_and_witness_is_never_invented():
    row = dict(source_fact_ids=["a", "b"], structural_witness=dict(
        kind="endpoint_complete_view_contains_partial", witness_view_id="b"))
    pair, = cited_pairs(row, {"a", "b"})
    assert (pair["group_id_a"], pair["group_id_b"]) == ("b", "a")
    assert not list(cited_pairs(dict(row, source_fact_ids=["a"]), {"a", "b"}))
    row["structural_witness"]["kind"] = "third_view_shows_both"
    assert not list(cited_pairs(row, {"a", "b"}))
    row["source_fact_ids"].append("c")
    pair, = cited_pairs(row, {"a", "b", "c"})
    assert (pair["group_id_a"], pair["group_id_b"]) == ("a", "c")


def test_missing_and_duplicate_conflict_answers_are_local():
    row = dict(group_id_a="a", group_id_b="b", disposition="different_objects", reason="distinct owners")
    good = dict(row, group_id_a="d", group_id_b="c")
    audit = local_conflicts([row, row, good], [("a", "b"), ("b", "c"), ("c", "d")],
                            {v: "view-" + v for v in "abcd"})
    assert [r["disposition"] for r in audit] == ["insufficient_evidence", "insufficient_evidence", "different_objects"]
    assert audit[-1]["group_id_a"] == "view-c"


def test_negative_cannot_be_bypassed_through_another_member():
    edges = [dict(group_id_a=a, group_id_b=b, relationship="same_object_view")
             for a, b in ("ab", "cd", "bc", "ef")]
    log = []
    assert protect_partition(edges, {}, log, [("d", "a")]) == [edges[0], edges[1], edges[3]]
    assert log[0]["conflicts"] == [("a", "d")]
    assert log[-1]["checked"] == 7
    assert protect_partition(edges, {"a": ("item", "1"), "d": ("item", "2")}, []) == [
        edges[0], edges[1], edges[3]]


def test_complete_local_projection_question_keeps_both_missing_pairs():
    views = {k: (4, "elevation") for k in "abc"}
    pairs = list(combinations(views, 2))
    hint = dict(views=list(views), page=4, calls={"b": ["A", "1", "2"], "c": ["B", "3", "4"]},
                dimensions=[[a, b, [i]] for i, (a, b) in enumerate(pairs, 1)])
    scores = [dict(group_id_a=a, group_id_b=b, dimension_similarity_score=100 if i == 0 else 50)
              for i, (a, b) in enumerate(pairs)]
    usage = dict(dimension_graph_audit=dict(dimension_similarity_candidates=scores),
                 projection_review=dict(comparisons=[hint]))
    selected, deferred = targeted_questions({4: dict.fromkeys(pairs[1:], "span")}, usage, views, {v: v for v in views})
    assert set(selected[4]) == set(pairs[1:]) and not deferred
    hint["calls"]["b"][2] = "3"
    assert not supported_triangle(hint)


def test_local_conflict_does_not_add_a_second_proof_or_strength_field():
    evidence = dict(properties={"strength": {}, "source_fact_ids": {}}, required=["strength", "source_fact_ids"])
    props = dict(object_hypotheses=dict(items=dict(properties=dict(evidence=dict(items=evidence)))),
                 conflict_pair_decisions=dict(items=dict(properties=dict(evidence={}, verdict={}),
                                                       required=["evidence", "verdict"])))
    request = dict(output_config={"format": {"schema": {"properties": props}}},
                   messages=[dict(content=[dict(text="Q1|A=a|B=b")])])
    for conflicts in ([], [("a", "b")]):
        result = technical_request(request, conflicts=conflicts)["output_config"]["format"]["schema"]
        fields = result["properties"]["object_hypotheses"]["items"]["properties"]["evidence"]["items"]
        assert set(fields["required"]) == set(fields["properties"]) == {"source_fact_ids"}
        if conflicts:
            decision = result["properties"]["conflict_pair_decisions"]["items"]
            assert set(decision["required"]) == set(decision["properties"]) == {"verdict"}
    assert "strength" in evidence["properties"]


@pytest.mark.parametrize("valid", [True, False])
def test_document_claim_uses_two_distinct_grounded_captions(valid):
    claim = dict(group_id_a="a", group_id_b="b", evidence_type="explicit_document_relation",
                 source_fact_ids=["f1", "f2"] if valid else ["f1"])
    payload = dict(object_hypotheses=[dict(group_ids=["a", "b"], evidence=[claim])])
    issues = validate_document_claims(payload, dict.fromkeys("ab", ("item", "2")),
        {"a": dict(label="A", fact_id="f1"), "b": dict(label="B", fact_id="f2")})
    assert bool(issues) != valid
    assert bool(payload["object_hypotheses"]) == valid
    if valid:
        assert payload["object_hypotheses"][0]["evidence"][0]["strength"] == "direct"


def test_short_site_preserves_source_and_does_not_repeat_address():
    site = dict(value="г. Москва, Береговой проезд, д. 5, корп.1Б, кв. 472")
    title = site_project_name(dict(value="Shelves +1", source_label="CANONICAL_OBJECT_NAMES_FALLBACK"), site)
    assert title["value"] == "Береговой проезд 5" and "472" in site["value"]
    brand = site_project_name(dict(value="ROOMS"), site)
    assert site_project_name(brand, site)["value"] == "ROOMS · Береговой проезд 5"


def test_printed_index_requires_owner_and_is_not_repeated():
    def card(k):
        return dict(object_id=k, object_name="Object 01", evidence_page_refs=[dict(page_number=1, source_view_ids=[k])])
    facts = [dict(fact_id=i, page_number=1, bbox=[1, 2, 5, 6], text=t) for i, t in [("l", "Item"), ("v", "02")]]
    registry = dict(drawing_text=dict(page_readings=facts),
                    view_evidence_packages=[dict(visual_group_id=k, page_number=1) for k in "ab"],
                    cross_sheet_review=dict(printed_item_marks={1: [dict(mark="2", label_ref="l", value_ref="v")]}))
    items = [card("a"), card("b")]
    assign_ocr_drawing_indices(items, {}, registry=registry)
    assert all(i["object_name"] == "Object 01" for i in items)
    assign_ocr_drawing_indices(items[:1], {}, registry=registry)
    locked = build_locked_naming_input(items[:1], {})
    assert locked[0]["object_index"] == "02"
    assert compose_name_preview(locked, dict(names=[dict(object_id="a", name_en="02 Cabinet")]))[0]["display_name"] == "02 Cabinet"


@pytest.mark.parametrize("turn", [0, 90, 180, 270])
@pytest.mark.parametrize("prefix,digits", [("נ", "02"), ("ק", "014"), ("ص", "31")])
def test_cad_mark_is_preserved_exactly_at_all_rotations(turn, prefix, digits):
    import pymupdf
    from agents.naming_lab import extract_object_index
    from use_cases.object_names import object_display_name

    with pymupdf.open() as pdf:
        page = pdf.new_page(width=300, height=200)
        note = page.add_rect_annot((40, 60, 85, 80))
        note.set_info(title="AutoCAD SHX Text", content=f"{prefix}-{digits[::-1]}")
        page.set_rotation(turn)
        bounds = pymupdf.Rect(42, 62, 72, 78) * page.rotation_matrix * pymupdf.Matrix(2, 2)
        bbox = dict(zip(("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y"), bounds))
        size = dict(width=2*page.rect.width, height=2*page.rect.height)
        pdf_bytes = pdf.tobytes()

    card = dict(object_id="x", object_name="Object 01", evidence_page_refs=[dict(page_number=1, source_view_ids=["v"])])
    registry = dict(
        v5_9_coordinate_frame_audit=[dict(page_number=1, fusion_dimensions=size)],
        drawing_text=dict(page_readings=[
            dict(fact_id="label", text="Item number", page_number=1),
            dict(fact_id="value", text=digits+"-", page_number=1, bbox=bbox)]),
        view_evidence_packages=[dict(visual_group_id="v", page_number=1)],
        cross_sheet_review=dict(printed_item_marks={1: [
            dict(mark=str(int(digits)), label_ref="label", value_ref="value")]}))
    assign_ocr_drawing_indices([card], {}, registry=registry, pdf_bytes=pdf_bytes)
    locked = build_locked_naming_input([card], {})
    expected = prefix + "-" + digits
    assert locked[0]["object_index"] == expected
    assert extract_object_index(expected + " Cabinet") == expected
    result = dict(names=[dict(object_id="x", name_en=expected + " Cabinet")])
    assert object_display_name(compose_name_preview(locked, result)[0]["display_name"]) == expected + " Cabinet"


def test_partial_code_is_not_a_number_or_a_guessed_prefix():
    import pymupdf
    from agents.naming_lab import _shx_item_codes, extract_object_index

    registry = dict(v5_9_coordinate_frame_audit=[dict(page_number=1, fusion_dimensions=dict(width=300, height=200))])
    facts = {"x": dict(page_number=1, text="02-", bbox=dict(
        top_left_x=41, top_left_y=62, bottom_right_x=72, bottom_right_y=78))}
    marks = {1: [dict(value_ref="x")]}
    assert not _shx_item_codes(b"bad PDF", registry, marks, facts)
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=300, height=200)
        for x, code in [(165, "נ-20"), (40, "נ-21"), (40, "N-20"), (40, "נ–20")]:
            note = page.add_rect_annot((x, 60, x+45, 80))
            note.set_info(title="AutoCAD SHX Text", content=code)
        assert not _shx_item_codes(pdf.tobytes(), registry, marks, facts)
        for prefix in ("נ", "ק"):
            note = page.add_rect_annot((40, 60, 85, 80))
            note.set_info(title="AutoCAD SHX Text", content=prefix+"-20")
        assert not _shx_item_codes(pdf.tobytes(), registry, marks, facts)
    assert extract_object_index("ab-002b base cabinet") == "ab-002b"


@pytest.mark.parametrize("literal", ["נ-02", "נ־02", "נ–02", "N-02", "n-02", "02-", "#02"])
def test_authored_literal_never_loses_or_invents_characters(literal):
    from use_cases.object_names import object_display_name
    box = dict(top_left_x=12, top_left_y=1, bottom_right_x=22, bottom_right_y=10)
    facts = [dict(fact_id=k, page_number=1, bbox=box, text=t) for k, t in [("l", "מספר פריט"), ("v", literal)]]
    registry = dict(drawing_text=dict(page_readings=facts),
                    view_evidence_packages=[dict(visual_group_id="a", page_number=1)],
                    cross_sheet_review=dict(printed_item_marks={1: [dict(mark="2", label_ref="l", value_ref="v")]}))
    cards = [dict(object_id="x", object_name="Object 01", evidence_page_refs=[dict(page_number=1, source_view_ids=["a"])])]
    assign_ocr_drawing_indices(cards, {}, registry=registry)
    locked = build_locked_naming_input(cards, {})
    if literal == "02-":
        assert locked[0]["object_index"] == ""
        return
    assert locked[0]["object_index"] == literal
    result = dict(names=[dict(object_id="x", name_en=literal + " cabinet")])
    name = compose_name_preview(locked, result)[0]["display_name"]
    assert name.split()[0] == literal
    if literal.startswith("נ"):
        assert object_display_name(name) == literal + " Cabinet"


@pytest.mark.parametrize("label", ["מספר פריט", "מספר הפריט:", "מס׳ פריט", "מס' הפריט", "מס. פריט"])
def test_hebrew_item_number_label_is_singular_and_spatial(label):
    from agents.detection_cross_sheet import printed_item_marks
    def cell(key, text, x, y):
        return dict(fact_id=key, page_number=1, text=text, bbox=dict(
            top_left_x=x, top_left_y=y, bottom_right_x=x+40, bottom_right_y=y+10))
    code = cell("value", "נ־02", 10, 40)
    expected = {1: [dict(mark="2", label_ref="label", value_ref="value")]}
    assert printed_item_marks([code, cell("label", label, 60, 40)]) == expected
    assert not printed_item_marks([code, cell("label", label, 60, 60)])
    for other in ["מספר פריטים", "מספר הפריטים", "מס׳ פריטים", "כמות", "מספר גיליון",
                  "תאור פריט", "תיאור פריט", "מיקום פריט", "חזית", "חתך", "תכנית"]:
        assert not printed_item_marks([code, cell("label", other, 60, 40)])


@pytest.mark.parametrize("role, blocked, count", [
    ("section", False, 2), ("section", True, 0), ("plan_view", False, 0),
])
def test_two_separately_called_sections_require_full_projection_proof(role, blocked, count):
    from agents.detection_group_evidence import resolve_groups

    ids = {v: v for v in "abc"}
    hint = dict(views=list(ids), page=1, calls={"b": ["A", "1", "2"], "c": ["B", "3", "4"]},
                dimensions=[[a, b, [i]] for i, (a, b) in enumerate(combinations(ids, 2), 1)])
    args = dict(
        hypotheses=[dict(group_ids=list(ids), evidence=[])], mapping=ids, aliases={},
        groups=[dict(group_id=k, page_number=1, representation_kind=r)
                for k, r in zip(ids, ["plan_view", "section", role])],
        edges=[], accepted=[], dimensions=[], captions={}, marks={}, packages=[], catalog={}, proposals=[],
        readings=[dict(fact_id=k, text=k, page_number=1, bbox={"x": 1}) for k in "1234"],
        projections=[hint], negatives=[("b", "c")] if blocked else [],
    )
    assert len(resolve_groups(**args)[0]) == count
    hint["calls"]["c"][2] = "2"
    assert not resolve_groups(**args)[0]
