"""Projection-independent item review and bounded two-view reconciliation."""
import pytest

from agents.detection_item_review import review_split_items
from agents.detection_ordinary_membership import (
    compatible_additions, focused_exclusions, focused_page_questions, group_overrides,
)
from agents.schemas.detection_visual_map_schema import normalize_detection_view_kind


def fact(key, text, x):
    return dict(fact_id=key, page_number=1, text=text,
                bbox=dict(top_left_x=x, top_left_y=10, bottom_right_x=x+20, bottom_right_y=20))


def review(kind="unknown", *, evidence="object_evidence", shared=False, ref=False,
           second_mark=False, source="b", overlap=False, third=False):
    fields = [fact("field", "Item number:", 10), fact("num", "7", 34)]
    if second_mark:
        fields.append(fact("num2", "8", 58))
    views = {"a": (1, "elevation"), "b": (1, kind)}
    if third:
        views["c"] = (1, "elevation")
    packages = [dict(visual_group_id=v, evidence_class=evidence if v == "b" else "object_evidence",
                     source_facts=[fact(v, "Wall cladding", 80 + i * 50)])
                for i, v in enumerate(views)]
    if overlap:
        packages[0]["source_facts"].append(packages[1]["source_facts"][0])
    if source == "num":
        packages[1]["source_facts"].append(fields[1])
    usage = dict(
        cross_sheet_review={"pairs": []}, drawing_text={"page_readings": fields},
        proof_graph_components=[{"visual_group_ids": [v]} for v in views],
        dimension_inventory=[], view_evidence_packages=packages,
        source_zones={"proposals": [{"source_id": "b"}] if shared else []},
    )
    blocks = [b for v in views for b in ({"text": f"Object View {v}, PDF page 1"}, {"type": "image"})]
    def inspect(images, handoff, pages, schema):
        answer = [dict(view=v, role="reference" if ref and v == "b" else "depiction",
                       fact=source if v == "b" else v, feature=f"Panel return {v}") for v in views]
        return answer, {"status": "end_turn"}
    return review_split_items(
        usage=usage, request={"messages": [{"content": blocks + [{}]}]},
        views=views, canonical={v: v for v in views}, call=inspect,
    )


def recover(result, *verdicts, forbidden=False):
    edges, audit = result
    decisions = [dict(status="answered", views=["B", "A"], verdict=v) for v in verdicts]
    negatives, different = focused_exclusions(decisions, {"A": "a", "B": "b"})
    hard = {("a", "b")} if forbidden else set()
    allowed = group_overrides(audit, negatives, hard, different_pairs=different)
    return compatible_additions([], edges, hard | (negatives - allowed), {})


@pytest.mark.parametrize("kind", [
    "floor_plan", "assembly_view", "exterior_view", "technical_3d_line_drawing",
    "elevation", normalize_detection_view_kind("elevation_section"),
])
def test_same_number_and_two_distinct_local_inscriptions_can_reopen_different(kind):
    result = review(kind)
    assert result[1][0]["independent_pairs"] == [["a", "b"]]
    assert len(recover(result, "different")) == 1
    assert not recover(result, "different", forbidden=True)
    assert not recover(result, "reference")
    assert not recover(result, "different", "reference")


@pytest.mark.parametrize("kwargs", [
    dict(kind="presentation_render"), dict(kind="isometric_technical"),
    dict(kind="floor_plan", evidence="document_context"), dict(shared=True),
    dict(ref=True), dict(second_mark=True), dict(source="a"),
    dict(source="num"), dict(overlap=True),
])
def test_attachments_conflicts_and_non_independent_sources_cannot_reopen(kwargs):
    assert not recover(review(**kwargs), "different")


def test_unknown_participates_in_full_group_without_changing_geometry():
    edges, audit = review(third=True)
    assert set(audit[0]["views"]) == {"a", "b", "c"}
    assert len(edges) == 2
    assert group_overrides(audit, {("b", "c")}, set()) == {("b", "c")}


def test_two_same_projection_views_can_be_questioned_without_creating_proof():
    usage = dict(dimension_graph_audit={"dimension_similarity_candidates": []},
                 cross_sheet_review={"printed_item_marks": {1: [{"mark": "7"}]}})
    def questions(kind):
        return focused_page_questions(usage, {"a": (1, "elevation"), "b": (1, kind)},
                                      {"a": "a", "b": "b"}, [("a", "b")], [["a"], ["b"]])
    assert ("a", "b") in questions("elevation")[1]
    assert not questions("presentation_render")
    assert not questions("isometric_technical")
    usage["cross_sheet_review"]["printed_item_marks"][1].append({"mark": "8"})
    assert not questions("elevation")
