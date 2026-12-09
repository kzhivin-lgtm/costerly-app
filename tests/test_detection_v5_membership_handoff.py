from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from agents.anthropic_adapter import (
    build_detection_v5_dimension_fingerprints,
    detection_paired_view_caption_facts,
    format_detection_v5_membership_handoff,
    format_detection_v5_review_handoff,
)
from agents.detection_pixel_outlines import (
    comparable_horizontal_spans,
    measure_view_outlines,
    rectangular_outline_size,
    same_page_outline_context,
)
from agents.schemas.detection_registry_schema import (
    compile_detection_v5_dimension_graph,
    compile_detection_v5_merge_edges,
    compile_detection_v5_semantic_facts,
)
from use_cases.estimation_requirements import context_for_sources
from use_cases.manufacturing_lexicon import relevant_context


def test_v5102_membership_handoff_marks_literal_source_ids_unambiguously():
    handoff = format_detection_v5_membership_handoff(
        visual_groups=[{
            "group_id": "VG-001",
            "page_number": 1,
            "evidence_class": "object_evidence",
            "representation_kind": "elevation",
            "visual_description": "Cabinet elevation",
            "bbox": {
                "top_left_x": 0, "top_left_y": 0,
                "bottom_right_x": 100, "bottom_right_y": 100,
            },
        }],
        source_facts=[{
            "fact_id": "SF00001",
            "page_number": 1,
            "text": "3310",
            "bbox": {
                "top_left_x": 10, "top_left_y": 10,
                "bottom_right_x": 20, "bottom_right_y": 20,
            },
        }],
    )

    assert "SRC=registry_view:VG-001;[SF00001] \"3310\"" in handoff
    assert "SF00001:3310" not in handoff


def test_membership_handoff_keeps_directly_owned_outer_dimension_reading():
    handoff = format_detection_v5_membership_handoff(
        visual_groups=[{
            "group_id": "VG-001",
            "page_number": 1,
            "evidence_class": "object_evidence",
            "representation_kind": "elevation",
            "visual_description": "Cabinet elevation",
            "bbox": {
                "top_left_x": 100, "top_left_y": 100,
                "bottom_right_x": 300, "bottom_right_y": 300,
            },
        }],
        source_facts=[{
            "fact_id": "VISDIM00001",
            "page_number": 1,
            "text": "3310",
            "visual_group_id": "VG-001",
            "bbox": {
                "top_left_x": 30, "top_left_y": 120,
                "bottom_right_x": 70, "bottom_right_y": 140,
            },
        }],
    )

    assert "[VISDIM00001] \"3310\"" in handoff


def test_registry_merges_a_sole_pair_with_positioned_complementary_captions():
    def bbox(left, top, right, bottom):
        return dict(top_left_x=left, top_left_y=top, bottom_right_x=right, bottom_right_y=bottom)

    views = [
        {"group_id": group_id, "page_number": 1, "bbox": bbox(index * 100, 40, index * 100 + 80, 140),
         "evidence_class": "object_evidence", "representation_kind": "elevation"}
        for index, group_id in enumerate(("A", "B", "C"))
    ]
    facts = [
        {"fact_id": "SF00001", "page_number": 1, "text": "# מבט חיצוני", "bbox": bbox(10, 20, 50, 34)},
        {"fact_id": "SF00002", "page_number": 1, "text": "מבט פנים", "bbox": bbox(110, 20, 150, 34)},
    ]

    def caption_facts(groups, sources):
        return detection_paired_view_caption_facts(groups, sources, [("A", "B")])

    authored_facts, audit = compile_detection_v5_semantic_facts(
        caption_facts(views[:2], facts), visual_groups=views[:2], source_facts=facts,
    )
    assert not audit["rejected"]
    assert authored_facts[0]["source_fact_ids"] == ["SF00001", "SF00002"]
    edges, _ = compile_detection_v5_merge_edges([], authored_facts)
    assert [edge["relationship"] for edge in edges] == ["same_object_view"]
    envelopes_include_captions = [
        {**view, "core_bbox": view["bbox"], "bbox": {**view["bbox"], "top_left_y": 15}}
        for view in views
    ]
    assert caption_facts(envelopes_include_captions[:2], facts) == caption_facts(views[:2], facts)
    assert not caption_facts(envelopes_include_captions, facts)
    assert not caption_facts(views, facts)
    assert not caption_facts(views[:2], [facts[0], {**facts[1], "text": "פנים הארון"}])
    assert {"document.exterior_view", "document.interior_view"} <= {
        term["id"] for term in relevant_context("מבט חיצוני\nמבט פנים")["terms"]
    }


def test_pixel_outline_uses_physical_edges_instead_of_extended_floor_or_ruler():
    def crop_bytes(*, rectangle: bool) -> bytes:
        image = Image.new("L", (280, 340), "white")
        drawing = ImageDraw.Draw(image)
        if rectangle:
            drawing.rectangle((24, 20, 239, 297), outline=0)
        drawing.line((24, 297, 277, 297), fill=0)
        drawing.line((18, 321, 245, 321), fill=0)
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    assert rectangular_outline_size(crop_bytes(rectangle=True)) == (215, 277)
    assert rectangular_outline_size(crop_bytes(rectangle=False)) is None


def test_pixel_outline_is_fingerprint_evidence_with_independent_topology():
    groups = [
        {"group_id": "A", "page_number": 1, "representation_kind": "elevation"},
        {"group_id": "B", "page_number": 1, "representation_kind": "elevation"},
    ]
    packages = [
        {"visual_group_id": group["group_id"], "bbox": {
            "top_left_x": 0, "top_left_y": 0, "bottom_right_x": 100, "bottom_right_y": 100,
        }}
        for group in groups
    ]
    fingerprints = build_detection_v5_dimension_fingerprints(
        packages, document_unit="unknown", inventory_namespace="source",
        pixel_outlines={"A": (377, 559), "B": (381, 560)},
    )
    printed_edges, graph = compile_detection_v5_dimension_graph(fingerprints, visual_groups=groups)
    candidate, = graph["dimension_similarity_candidates"]
    assert candidate["dimension_similarity_score"] == 0
    assert candidate["pixel_outline"] == {"left_px": [377, 559], "right_px": [381, 560], "match": True}
    matches = {("A", "B"): candidate["pixel_outline"]}
    assert not compile_detection_v5_merge_edges(printed_edges, [], pixel_outline_matches=matches)[0]
    topology = {
        "group_id_a": "A", "group_id_b": "B", "evidence_type": "matching_topology",
        "strength": "standard", "source_fact_ids": ["registry_view:A", "registry_view:B"],
        "observation": "Both views show an offset divider in a two-bay carcass.",
    }
    edges, _ = compile_detection_v5_merge_edges(
        printed_edges, [topology], pixel_outline_matches=matches, visual_groups=groups,
    )
    assert [edge["relationship"] for edge in edges] == ["same_object_view"]
    ambiguous_matches = {**matches, ("A", "C"): candidate["pixel_outline"]}
    edges, _ = compile_detection_v5_merge_edges(
        printed_edges, [topology], pixel_outline_matches=ambiguous_matches,
        visual_groups=[*groups, {**groups[1], "group_id": "C"}],
    )
    assert [edge["relationship"] for edge in edges] == ["supporting_relation"]
    _, graph = compile_detection_v5_dimension_graph(
        fingerprints, visual_groups=[groups[0], {**groups[1], "page_number": 2}],
    )
    assert all("pixel_outline" not in candidate for candidate in graph["dimension_similarity_candidates"])


def test_hebrew_ocr_automatically_gets_the_shared_reference_in_both_stages():
    source = "מבט פנים"

    def handoff(text, *, include_hebrew_reference=True):
        return format_detection_v5_review_handoff(
            visual_groups=[], source_facts=[{"text": text}], draft_hypotheses=[],
            required_same_page_pairs=[], include_hebrew_reference=include_hebrew_reference,
        )

    assert '"document.interior_view"' in handoff(source)
    assert "HEBREW DRAWING REFERENCE" not in handoff("interior view")
    assert "HEBREW DRAWING REFERENCE" not in handoff(source, include_hebrew_reference=False)
    reference = context_for_sources({"object-1": {"block-1": source}})["object-1"]["reference"]
    assert reference["source_language"] == "hebrew"
    assert "document.interior_view" in {row["id"] for row in reference["terms"]}


@pytest.mark.parametrize("plan_kind", ["plan_view", "plan", "Technical Plan", "מבט על"])
def test_elevation_and_plan_share_a_horizontal_span_without_a_two_axis_match(plan_kind):
    groups = [
        {"group_id": "elevation", "page_number": 1, "representation_kind": "elevation"},
        {"group_id": "plan", "page_number": 1, "representation_kind": plan_kind},
    ]
    bbox = {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 280, "bottom_right_y": 340}
    crops, frames, packages = [], [], []
    for group, end_y in zip(groups, (299, 82), strict=True):
        image = Image.new("L", (280, 340), "white")
        drawing = ImageDraw.Draw(image)
        drawing.rectangle((24, 20, 239, end_y), outline=0)
        drawing.line((14, 324, 260, 324), fill=0)
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        group_id = group["group_id"]
        crops.append({"group_id": group_id, "bytes": buffer.getvalue()})
        frames.append({"group_id": group_id, "crop_bbox": bbox, "crop_dimensions": {"width": 280, "height": 340}})
        packages.append({"visual_group_id": group_id, "bbox": bbox})

    pair = ("elevation", "plan")
    sizes, spans = measure_view_outlines(groups, [pair], crops, frames)
    assert sizes == {}
    assert spans == {"elevation": 215, "plan": 215}
    assert "Compare this axis only" in same_page_outline_context(groups, [pair], sizes, spans)[0]
    fingerprints = build_detection_v5_dimension_fingerprints(
        packages, document_unit="unknown", inventory_namespace="source", pixel_horizontal_spans=spans,
    )
    edges, audit = compile_detection_v5_dimension_graph(fingerprints, visual_groups=groups)
    candidate, = audit["dimension_similarity_candidates"]
    assert candidate["pixel_horizontal_span"] == {"left_px": 215, "right_px": 215, "match": True}
    assert "pixel_outline" not in candidate
    assert not edges
    width = {pair: candidate["pixel_horizontal_span"]}
    topology = {"group_id_a": pair[0], "group_id_b": pair[1], "evidence_type": "matching_topology",
                "strength": "standard", "source_fact_ids": [], "observation": "Both show the same offset divider."}
    assert not compile_detection_v5_merge_edges(edges, [], visual_groups=groups,
                                                pixel_horizontal_span_matches=width)[0]
    merged, audit = compile_detection_v5_merge_edges(edges, [topology], visual_groups=groups,
                                                      pixel_horizontal_span_matches=width)
    assert merged[0]["relationship"] == "same_object_view"
    assert merged[0]["pixel_horizontal_span"] == candidate["pixel_horizontal_span"]
    assert audit["edges"][0]["pixel_horizontal_corroboration"] is True


def test_horizontal_span_requires_one_partner_with_matching_topology_on_the_same_sheet():
    groups = [
        {"group_id": "A", "page_number": 1, "representation_kind": "elevation"},
        {"group_id": "B", "page_number": 1, "representation_kind": "plan_view"},
        {"group_id": "C", "page_number": 1, "representation_kind": "plan_view"},
    ]
    pair = ("A", "B")
    span = {"left_px": 602, "right_px": 607, "match": True}
    topology = {"group_id_a": pair[0], "group_id_b": pair[1], "evidence_type": "matching_topology",
                "strength": "standard", "source_fact_ids": [], "observation": "Both show the same offset divider."}
    case_inputs = (
        (groups, {pair: span, ("A", "C"): span}, topology, {}),
        (groups, {pair: {**span, "match": False}}, topology, {}),
        ([groups[0], {**groups[1], "page_number": 2}], {pair: span}, topology, {}),
        (groups, {pair: span}, {**topology, "evidence_type": "unique_geometry"}, {}),
        (groups, {pair: span}, topology, {pair: "contradictory_geometry"}),
    )
    for views, widths, fact, blocked in case_inputs:
        edges, _ = compile_detection_v5_merge_edges([], [fact], visual_groups=views,
            pixel_horizontal_span_matches=widths, merge_blocked_pairs=blocked)
        assert edges[0]["relationship"] == "supporting_relation"


@pytest.mark.parametrize("kind", ["floor_plan", "architectural floor plan", "bottom_view", "location_plan"])
def test_other_plan_like_views_do_not_compare_width_to_elevation(kind):
    groups = [
        {"group_id": "elevation", "page_number": 1, "representation_kind": "elevation"},
        {"group_id": "plan", "page_number": 1, "representation_kind": kind},
    ]
    assert not comparable_horizontal_spans(*groups)
    assert not same_page_outline_context(groups, [("elevation", "plan")], {}, {"elevation": 500, "plan": 500})
