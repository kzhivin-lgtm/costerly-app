import json
from contextlib import nullcontext
from types import SimpleNamespace

import pytest
import agents.anthropic_adapter as anthropic_adapter

from agents.detection_ordinary_membership import same_sheet_render_ids
from agents.anthropic_adapter import (
    build_detection_candidate_region_audit,
    build_detection_view_evidence_packages,
    normalize_detection_v711_presentation_render_decisions,
    attach_detection_v711_presentation_render_components,
)
from agents.detection_fusion_candidate_regions import (
    build_detection_fusion_candidate_regions,
)


def _ocr_with_graphic_region() -> dict:
    return {"pages": [{"page_number": 1, "blocks": [
        {
            "type": "image", "content": "graphical drawing",
            "top_left_x": 300, "top_left_y": 100,
            "bottom_right_x": 900, "bottom_right_y": 800,
        },
        {
            "type": "text", "content": "sidebar note",
            "top_left_x": 0, "top_left_y": 0,
            "bottom_right_x": 200, "bottom_right_y": 900,
        },
    ]}]}


def test_fusion_candidate_region_enriches_graphic_bbox_with_source_facts():
    facts = [{
        "fact_id": "SF00001", "page_number": 1, "source": "native_pdf_text",
        "bbox": {"top_left_x": 400, "top_left_y": 200, "bottom_right_x": 500, "bottom_right_y": 250},
    }]
    assert build_detection_fusion_candidate_regions(_ocr_with_graphic_region(), facts) == [{
        "candidate_region_id": "CR-P001-001", "page_number": 1,
        "bbox": {
            "top_left_x": 300, "top_left_y": 100,
            "bottom_right_x": 900, "bottom_right_y": 800,
        },
        "basis": "mistral_graphic_region",
        "source_fact_ids": ["SF00001"],
    }]


def test_fusion_text_clusters_are_recall_fallback_when_no_graphic_region_exists():
    ocr = {"pages": [{
        "page_number": 1,
        "dimensions": {"width": 2000, "height": 2000},
        "blocks": [{
            "type": "text", "content": "OCR saw text, but no graphic block",
            "top_left_x": 0, "top_left_y": 0,
            "bottom_right_x": 100, "bottom_right_y": 100,
        }],
    }]}
    facts = [
        {"fact_id": "SF001", "page_number": 1, "bbox": {
            "top_left_x": 100, "top_left_y": 100,
            "bottom_right_x": 110, "bottom_right_y": 110,
        }},
        {"fact_id": "SF002", "page_number": 1, "bbox": {
            "top_left_x": 280, "top_left_y": 110,
            "bottom_right_x": 290, "bottom_right_y": 120,
        }},
        {"fact_id": "SF003", "page_number": 1, "bbox": {
            "top_left_x": 1000, "top_left_y": 1000,
            "bottom_right_x": 1010, "bottom_right_y": 1010,
        }},
        {"fact_id": "SF004", "page_number": 1, "bbox": {
            "top_left_x": 1200, "top_left_y": 1000,
            "bottom_right_x": 1210, "bottom_right_y": 1010,
        }},
    ]

    candidates = build_detection_fusion_candidate_regions(ocr, facts)

    assert [(row["candidate_region_id"], row["basis"], row["source_fact_ids"])
            for row in candidates] == [
        ("CR-P001-001", "fusion_text_cluster", ["SF001", "SF002"]),
        ("CR-P001-002", "fusion_text_cluster", ["SF003", "SF004"]),
    ]
    assert all(
        row["bbox"]["bottom_right_x"] > row["bbox"]["top_left_x"]
        and row["bbox"]["bottom_right_y"] > row["bbox"]["top_left_y"]
        for row in candidates
    )


def test_fusion_adds_uncovered_native_pdf_cluster_beside_mistral_graphic_region():
    facts = [
        {"fact_id": "SF-IN", "page_number": 1, "source": "native_pdf_text", "text": "600", "bbox": {
            "top_left_x": 400, "top_left_y": 200,
            "bottom_right_x": 410, "bottom_right_y": 210,
        }},
        {"fact_id": "SF-OUT-1", "page_number": 1, "source": "native_pdf_text", "text": "600", "bbox": {
            "top_left_x": 1100, "top_left_y": 300,
            "bottom_right_x": 1110, "bottom_right_y": 310,
        }},
        {"fact_id": "SF-OUT-2", "page_number": 1, "source": "native_pdf_text", "text": "800", "bbox": {
            "top_left_x": 1300, "top_left_y": 300,
            "bottom_right_x": 1310, "bottom_right_y": 310,
        }},
        {"fact_id": "SF-OCR-ONLY", "page_number": 1, "source": "mistral_ocr", "bbox": {
            "top_left_x": 1500, "top_left_y": 300,
            "bottom_right_x": 1510, "bottom_right_y": 310,
        }},
        *[
            {"fact_id": f"SF-REV-{value}", "page_number": 1, "source": "native_pdf_text",
             "text": str(value), "bbox": {
                 "top_left_x": 100 + value * 20, "top_left_y": 1100,
                 "bottom_right_x": 110 + value * 20, "bottom_right_y": 1110,
             }}
            for value in range(1, 11)
        ],
        {"fact_id": "SF-TITLE-TEXT", "page_number": 1, "source": "native_pdf_text", "text": "PROJECT",
         "bbox": {"top_left_x": 100, "top_left_y": 1600, "bottom_right_x": 110, "bottom_right_y": 1610}},
        {"fact_id": "SF-TITLE-NUMBER", "page_number": 1, "source": "native_pdf_text", "text": "607",
         "bbox": {"top_left_x": 300, "top_left_y": 1600, "bottom_right_x": 310, "bottom_right_y": 1610}},
    ]

    candidates = build_detection_fusion_candidate_regions(_ocr_with_graphic_region(), facts)

    assert [(row["candidate_region_id"], row["basis"], row["source_fact_ids"])
            for row in candidates] == [
        ("CR-P001-001", "mistral_graphic_region", ["SF-IN"]),
        ("CR-P001-002", "fusion_text_cluster", ["SF-OUT-1", "SF-OUT-2"]),
    ]
    assert candidates[1]["role"] == "coverage_only"
    assert len(candidates)==2 and all("pair" not in c for c in candidates)


def test_candidate_region_without_island_requires_a_registry_explanation_in_audit():
    candidates = [{
        "candidate_region_id": "CR-P001-001", "page_number": 1,
        "bbox": {"top_left_x": 300, "top_left_y": 100, "bottom_right_x": 900, "bottom_right_y": 800},
        "basis": "mistral_graphic_region", "source_fact_ids": [],
    }]
    audit = build_detection_candidate_region_audit(
        candidate_regions=candidates,
        candidate_region_exceptions=[{
            "candidate_region_id": "CR-P001-001", "reason": "title block",
        }],
        visual_groups=[], group_bboxes={}, group_id_mapping={},
    )
    assert audit[0]["status"] == "explained_non_island"


def test_v711_render_decision_creates_one_cross_page_visual_fact():
    facts, audit = normalize_detection_v711_presentation_render_decisions(
        [{
            "render_group_id": "render", "disposition": "attach",
            "technical_group_id": "technical", "evidence_type": "matching_topology",
            "visual_witness": "Both views show the same three triangular shelf bays.",
        }],
        visual_groups=[
            {"group_id": "render", "page_number": 3, "evidence_class": "object_evidence", "representation_kind": "presentation_render"},
            {"group_id": "technical", "page_number": 8, "evidence_class": "object_evidence", "representation_kind": "elevation"},
        ],
        group_id_mapping={"render": "view-010", "technical": "view-024"},
    )

    assert audit[0]["technical_group_id"] == "view-024"
    assert facts == [{
        "group_id_a": "view-010", "group_id_b": "view-024",
        "evidence_type": "matching_topology", "strength": "standard",
        "observation": "Both views show the same three triangular shelf bays.",
        "source_fact_ids": ["registry_view:view-010", "registry_view:view-024"],
    }]


@pytest.mark.parametrize("disposition", ["no_match", "unresolved", "attach"])
def test_v711_blank_render_witness_cannot_create_an_attachment(disposition):
    row = {
        "render_group_id": "render", "disposition": disposition,
        "technical_group_id": "", "evidence_type": "none", "visual_witness": " ",
    }
    groups = [
        {"group_id": "render", "evidence_class": "object_evidence", "representation_kind": "presentation_render"},
        {"group_id": "technical", "evidence_class": "object_evidence", "representation_kind": "elevation"},
    ]
    if disposition == "attach":
        row.update(technical_group_id="technical", evidence_type="matching_topology")
        with pytest.raises(ValueError, match="decision is invalid"):
            normalize_detection_v711_presentation_render_decisions(
                [row], visual_groups=groups, group_id_mapping={},
            )
        return

    facts, audit = normalize_detection_v711_presentation_render_decisions(
        [row], visual_groups=groups, group_id_mapping={},
    )
    assert facts == []
    assert audit == [{**row, "visual_witness": ""}]


def test_v711_render_decision_requires_every_render_and_a_technical_target():
    with pytest.raises(ValueError, match="cover every render"):
        normalize_detection_v711_presentation_render_decisions(
            [],
            visual_groups=[{
                "group_id": "render", "page_number": 3,
                "evidence_class": "object_evidence", "representation_kind": "presentation_render",
            }],
            group_id_mapping={"render": "view-010"},
        )


def test_v711_ordinary_route_audits_omitted_renders_without_creating_edges():
    groups = [
        {"group_id": group_id, "evidence_class": "object_evidence", "representation_kind": kind}
        for group_id, kind in (("omitted", "presentation_render"), ("render", "presentation_render"), ("elevation", "elevation"))
    ]
    attachment = {
        "render_group_id": "render", "disposition": "attach", "technical_group_id": "elevation",
        "evidence_type": "matching_topology", "visual_witness": "The same two-tier bay has a diagonal gusset.",
    }
    facts, audit = normalize_detection_v711_presentation_render_decisions(
        [attachment], visual_groups=groups, group_id_mapping={"omitted": "view-001"},
        allow_omitted_renders=True,
    )
    assert [(fact["group_id_a"], fact["group_id_b"]) for fact in facts] == [("render", "elevation")]
    assert audit == [{
        "render_group_id": "view-001", "disposition": "unresolved", "technical_group_id": "",
        "evidence_type": "none", "visual_witness": "", "decision_source": "missing_model_decision",
    }, attachment]


def test_v711_ordinary_primary_render_self_link_is_eligible_for_review():
    row = {
        "render_group_id": "render", "disposition": "attach", "technical_group_id": "render",
        "evidence_type": "matching_topology", "visual_witness": "registry_view:render",
    }
    groups = [{
        "group_id": "render", "page_number": 1,
        "evidence_class": "object_evidence", "representation_kind": "presentation_render",
    }]

    facts, audit = normalize_detection_v711_presentation_render_decisions(
        [row], visual_groups=groups, group_id_mapping={"render": "view-001"},
        recover_invalid_attachments=True,
    )

    assert facts == []
    assert audit == [{
        "render_group_id": "view-001", "disposition": "unresolved", "technical_group_id": "",
        "evidence_type": "none", "visual_witness": "", "decision_source": "invalid_primary_attachment",
        "rejected_attachment": row,
    }]


def test_render_ownership_routes_to_same_sheet_only_when_both_crops_exist():
    inventory = [
        ("local-render", 1, "presentation_render"),
        ("local-drawing", 1, "elevation"),
        ("cross-sheet-render", 2, "presentation_render"),
        ("drawing-without-crop", 2, "section"),
    ]
    content = [
        block for view_id, page, _ in inventory[:-1]
        for block in ({"text": f"Object View {view_id}, PDF page {page}"}, {"type": "image"})
    ]
    content.append({"text": "\n".join(
        f"{view_id}|P{page}|K={role}|D=View|" for view_id, page, role in inventory
    )})
    assert same_sheet_render_ids({"messages": [{"content": content}]}) == {"local-render"}


@pytest.mark.parametrize("grouped", [False, True])
def test_same_sheet_render_review_keeps_primary_matches_and_rejects_off_sheet_targets(monkeypatch, grouped):
    inventory = [
        ("already-attached", 1, "presentation_render"),
        ("unmatched", 1, "presentation_render"),
        ("front", 1, "elevation"),
        ("omitted", 2, "presentation_render"),
        ("side", 2, "section"),
        ("isolated", 3, "presentation_render"),
    ]
    groups = [
        dict(group_id=group_id, page_number=page, representation_kind=kind, evidence_class="object_evidence")
        for group_id, page, kind in inventory
    ]
    mapping = {group_id: f"view-{index}" for index, (group_id, _, _) in enumerate(inventory)}
    monkeypatch.setattr(anthropic_adapter, "get_anthropic_client", lambda: SimpleNamespace(
        with_options=lambda **kwargs: nullcontext(object()),
    ))

    def send(client, **request):
        blocks = request["messages"][0]["content"]
        visible_ids = [block["text"].split(",")[0].removeprefix("Object View ") for block in blocks[:-1:2]]
        if visible_ids[0] == "unmatched":
            assert visible_ids == ["unmatched", "front"] + (["side"] if grouped else [])
        else:
            assert visible_ids == ["omitted", "side"] + (["front"] if grouped else [])
        if grouped:
            assert 'Assembled technical items: [["front", "side"]]' in blocks[-1]["text"]
            assert 'Allowed local anchors: ' + json.dumps([visible_ids[1]]) in blocks[-1]["text"]
        # The first page can link locally. The second gets a forged off-sheet target.
        payload = {"presentation_render_decisions": [{
            "render_group_id": visible_ids[0], "disposition": "attach", "technical_group_id": "front",
            "evidence_type": "unique_geometry", "visual_witness": "The two panels share the same offset return.",
        }]}
        return SimpleNamespace(
            stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(payload))],
        ), {"request_started_at": "2026-11-12T10:00:00+00:00", "request_finished_at": "2026-11-12T10:00:01+00:00"}

    facts, audit = anthropic_adapter.review_detection_unattached_renders_on_same_sheet(
        owners=[[mapping["front"], mapping["side"]]] if grouped else None,
        primary_decisions=[
            {"render_group_id": mapping[group_id], "disposition": disposition}
            for group_id, disposition in (
                ("already-attached", "attach"), ("unmatched", "no_match"),
                ("omitted", "unresolved"), ("isolated", "no_match"),
            )
        ],
        visual_groups=groups, group_id_mapping=mapping,
        view_crops=[dict(group_id=group_id, page_number=page, bytes=b"crop") for group_id, page, _ in inventory],
        page_context_images=[], model=anthropic_adapter.CLAUDE_HAIKU_MODEL, stream_message=send,
    )

    assert [(fact["group_id_a"], fact["group_id_b"]) for fact in facts] == [
        (mapping["unmatched"], mapping["front"]),
    ]
    assert [row["status"] for row in audit["sheets"]] == ["reviewed", "failed", "no_comparable_crops"]


@pytest.mark.parametrize("core_size,expected_requests", [(10, 1), (7, 2)])
def test_render_retry_requires_a_tighter_technical_crop(monkeypatch, core_size, expected_requests):
    source = dict(top_left_x=0, top_left_y=0, bottom_right_x=10, bottom_right_y=10)
    core = {**source, "bottom_right_x": core_size, "bottom_right_y": core_size}
    groups = [
        dict(group_id="render", page_number=1, representation_kind="presentation_render", evidence_class="object_evidence"),
        dict(group_id="drawing", page_number=1, representation_kind="section", evidence_class="object_evidence", core_bbox=core),
    ]
    monkeypatch.setattr(anthropic_adapter, "get_anthropic_client", lambda: SimpleNamespace(
        with_options=lambda **kwargs: nullcontext(object()),
    ))
    rendered_boxes = []

    def render_pdf(_pdf, _page, _frame, boxes):
        rendered_boxes.append(boxes["drawing"])
        return {view_id: b"crop" for view_id in boxes}

    def send(_client, **_request):
        row = {
            "render_group_id": "render", "disposition": "unresolved", "technical_group_id": "",
            "evidence_type": "none", "visual_witness": "The detail is too small to compare.",
        }
        content = json.dumps({"presentation_render_decisions": [row]})
        return SimpleNamespace(
            stop_reason="end_turn", content=[SimpleNamespace(type="text", text=content)],
        ), {"request_started_at": "2026-11-12T10:00:00+00:00", "request_finished_at": "2026-11-12T10:00:01+00:00"}

    monkeypatch.setattr(anthropic_adapter, "render_detection_pdf_view_crops", render_pdf)
    _, audit = anthropic_adapter.review_detection_unattached_renders_on_same_sheet(
        primary_decisions=[{"render_group_id": "render", "disposition": "unresolved"}],
        visual_groups=groups, group_id_mapping={"render": "render", "drawing": "drawing"},
        view_crops=[dict(group_id=group["group_id"], page_number=1, bytes=b"crop") for group in groups],
        page_context_images=[], model=anthropic_adapter.CLAUDE_HAIKU_MODEL, stream_message=send,
        file_bytes=b"pdf", crop_audit=[dict(group_id=group["group_id"], source_bbox=source) for group in groups],
        coordinate_frames={1: {"fusion_dimensions": {"width": 10, "height": 10}}},
    )

    assert sum("provider" in row for row in audit["sheets"]) == expected_requests
    assert rendered_boxes == ([source, core] if expected_requests == 2 else [source])


def test_v711_render_decision_ignores_only_safe_known_non_render_no_match():
    facts, audit = normalize_detection_v711_presentation_render_decisions(
        [
            {
                "render_group_id": "material-sample", "disposition": "no_match",
                "technical_group_id": "", "evidence_type": "none",
                "visual_witness": "This is a finish sample, not a presentation render.",
            },
            {
                "render_group_id": "render", "disposition": "no_match",
                "technical_group_id": "", "evidence_type": "none",
                "visual_witness": "No technical view proves this render's object.",
            },
        ],
        visual_groups=[
            {"group_id": "render", "page_number": 3, "evidence_class": "object_evidence", "representation_kind": "presentation_render"},
            {"group_id": "material-sample", "page_number": 3, "evidence_class": "object_evidence", "representation_kind": "material_sample"},
        ],
        group_id_mapping={"render": "view-010", "material-sample": "view-011"},
    )

    assert facts == []
    assert audit == [
        {
            "render_group_id": "view-010", "disposition": "no_match",
            "technical_group_id": "", "evidence_type": "none",
            "visual_witness": "No technical view proves this render's object.",
        },
        {
            "render_group_id": "view-011", "disposition": "ignored_non_render_no_match",
            "technical_group_id": "", "evidence_type": "none",
            "visual_witness": "This is a finish sample, not a presentation render.",
        },
    ]


def test_v711_render_decision_accepts_cabinet_trace_with_extra_material_sample():
    facts, audit = normalize_detection_v711_presentation_render_decisions(
        [
            {
                "render_group_id": "IG-P1-001", "disposition": "attach",
                "technical_group_id": "IG-P1-002", "evidence_type": "matching_topology",
                "visual_witness": "The render and elevation show the same cabinet interior.",
            },
            {
                "render_group_id": "IG-P2-004", "disposition": "no_match",
                "technical_group_id": "", "evidence_type": "none",
                "visual_witness": "No technical View proves this hinge render.",
            },
            {
                "render_group_id": "IG-P3-003", "disposition": "no_match",
                "technical_group_id": "", "evidence_type": "none",
                "visual_witness": "This is a wood-grain material sample.",
            },
            {
                "render_group_id": "IG-P3-004", "disposition": "no_match",
                "technical_group_id": "", "evidence_type": "none",
                "visual_witness": "No technical View proves this mounting-clip render.",
            },
        ],
        visual_groups=[
            {"group_id": "IG-P1-001", "evidence_class": "object_evidence", "representation_kind": "presentation_render"},
            {"group_id": "IG-P1-002", "evidence_class": "object_evidence", "representation_kind": "plan_elevation"},
            {"group_id": "IG-P2-004", "evidence_class": "object_evidence", "representation_kind": "presentation_render"},
            {"group_id": "IG-P3-003", "evidence_class": "object_evidence", "representation_kind": "material_sample"},
            {"group_id": "IG-P3-004", "evidence_class": "object_evidence", "representation_kind": "presentation_render"},
        ],
        group_id_mapping={
            "IG-P1-001": "view-001", "IG-P1-002": "view-002",
            "IG-P2-004": "view-006", "IG-P3-003": "view-009",
            "IG-P3-004": "view-010",
        },
    )

    assert facts == [{
        "group_id_a": "view-001", "group_id_b": "view-002",
        "evidence_type": "matching_topology", "strength": "standard",
        "observation": "The render and elevation show the same cabinet interior.",
        "source_fact_ids": ["registry_view:view-001", "registry_view:view-002"],
    }]
    assert [row["render_group_id"] for row in audit] == [
        "view-001", "view-006", "view-010", "view-009",
    ]
    assert audit[-1]["disposition"] == "ignored_non_render_no_match"


def test_v711_render_decision_rejects_non_render_attachment():
    with pytest.raises(ValueError, match="decision is invalid"):
        normalize_detection_v711_presentation_render_decisions(
            [{
                "render_group_id": "material-sample", "disposition": "attach",
                "technical_group_id": "technical", "evidence_type": "matching_topology",
                "visual_witness": "An invalid attachment from a material sample.",
            }],
            visual_groups=[
                {"group_id": "material-sample", "page_number": 3, "evidence_class": "object_evidence", "representation_kind": "material_sample"},
                {"group_id": "technical", "page_number": 3, "evidence_class": "object_evidence", "representation_kind": "elevation"},
            ],
            group_id_mapping={},
        )


def test_v711_render_decision_extends_a_covered_component_only():
    components = attach_detection_v711_presentation_render_components(
        [["view-001", "view-002"], ["view-003"]],
        [{"group_id_a": "view-010", "group_id_b": "view-002"}],
    )

    assert components == [["view-001", "view-002", "view-010"], ["view-003"]]


def test_evidence_envelope_keeps_external_dimension_with_its_single_island():
    envelope = {
        "top_left_x": 100, "top_left_y": 100,
        "bottom_right_x": 500, "bottom_right_y": 540,
    }
    packages = build_detection_view_evidence_packages(
        visual_groups=[{
            "group_id": "view-001", "page_number": 1,
            "evidence_class": "object_evidence",
        }],
        group_bboxes={"view-001": envelope},
        group_core_bboxes={"view-001": {
            "top_left_x": 120, "top_left_y": 120,
            "bottom_right_x": 480, "bottom_right_y": 480,
        }},
        source_facts=[{
            "fact_id": "SF00001", "page_number": 1, "text": "407",
            "bbox": {
                "top_left_x": 350, "top_left_y": 505,
                "bottom_right_x": 380, "bottom_right_y": 525,
            },
        }],
    )

    assert packages[0]["source_fact_ids"] == ["SF00001"]
    assert packages[0]["core_bbox"]["bottom_right_y"] == 480


def test_evidence_envelope_overlap_uses_core_and_never_duplicates_a_fact():
    packages = build_detection_view_evidence_packages(
        visual_groups=[
            {"group_id": "left", "page_number": 1, "evidence_class": "object_evidence"},
            {"group_id": "right", "page_number": 1, "evidence_class": "object_evidence"},
        ],
        group_bboxes={
            "left": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 100, "bottom_right_y": 100},
            "right": {"top_left_x": 80, "top_left_y": 0, "bottom_right_x": 180, "bottom_right_y": 100},
        },
        group_core_bboxes={
            "left": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 90, "bottom_right_y": 100},
            "right": {"top_left_x": 100, "top_left_y": 0, "bottom_right_x": 180, "bottom_right_y": 100},
        },
        source_facts=[{
            "fact_id": "SF00001", "page_number": 1, "text": "407",
            "bbox": {"top_left_x": 82, "top_left_y": 10, "bottom_right_x": 88, "bottom_right_y": 20},
        }],
    )

    assert packages[0]["source_fact_ids"] == ["SF00001"]
    assert packages[1]["source_fact_ids"] == []


def test_dimension_halo_expands_envelope_to_outer_numeric_dimension_when_unique():
    packages = build_detection_view_evidence_packages(
        visual_groups=[{
            "group_id": "view-001", "page_number": 1,
            "evidence_class": "object_evidence",
        }],
        group_bboxes={"view-001": {
            "top_left_x": 100, "top_left_y": 100,
            "bottom_right_x": 500, "bottom_right_y": 500,
        }},
        source_facts=[{
            "fact_id": "SF00407", "page_number": 1, "text": "407",
            "bbox": {
                "top_left_x": 320, "top_left_y": 550,
                "bottom_right_x": 350, "bottom_right_y": 572,
            },
        }],
    )

    assert packages[0]["source_fact_ids"] == ["SF00407"]
    assert packages[0]["dimension_envelope_source_fact_ids"] == ["SF00407"]
    assert packages[0]["bbox"] == {
        "top_left_x": 100, "top_left_y": 100,
        "bottom_right_x": 500, "bottom_right_y": 592,
    }
    assert packages[0]["core_bbox"] == {
        "top_left_x": 100, "top_left_y": 100,
        "bottom_right_x": 500, "bottom_right_y": 500,
    }


def test_dimension_halo_does_not_capture_small_revision_numbers():
    packages = build_detection_view_evidence_packages(
        visual_groups=[{
            "group_id": "view-001", "page_number": 1,
            "evidence_class": "object_evidence",
        }],
        group_bboxes={"view-001": {
            "top_left_x": 100, "top_left_y": 100,
            "bottom_right_x": 500, "bottom_right_y": 500,
        }},
        source_facts=[{
            "fact_id": "SF00010", "page_number": 1, "text": "10",
            "bbox": {
                "top_left_x": 320, "top_left_y": 550,
                "bottom_right_x": 340, "bottom_right_y": 572,
            },
        }],
    )

    assert packages[0]["source_fact_ids"] == []
    assert packages[0]["dimension_envelope_source_fact_ids"] == []
    assert packages[0]["bbox"] == {
        "top_left_x": 100, "top_left_y": 100,
        "bottom_right_x": 500, "bottom_right_y": 500,
    }


def test_extended_dimension_halo_adds_vertical_room_without_claiming_side_metadata():
    bbox = {"top_left_x": 100, "top_left_y": 100, "bottom_right_x": 500, "bottom_right_y": 500}
    options = {
        "visual_groups": [{"group_id": "view-001", "page_number": 1}],
        "group_bboxes": {"view-001": bbox},
        "source_facts": [
            {"fact_id": fact_id, "page_number": 1, "text": value, "bbox": {
                "top_left_x": x, "top_left_y": y, "bottom_right_x": x + 10, "bottom_right_y": y + 10,
            }}
            for fact_id, value, x, y in [("dimension", "60", 200, 580), ("sheet-number", "607", 10, 320)]
        ],
    }
    baseline, = build_detection_view_evidence_packages(**options)
    expanded, = build_detection_view_evidence_packages(**options, dimension_halo_vertical_min_px=96)
    assert baseline["source_fact_ids"] == []
    assert expanded["source_fact_ids"] == ["dimension"]
    assert expanded["bbox"]["bottom_right_y"] == 610
    assert expanded["core_bbox"] == bbox


def test_dimension_halo_leaves_numeric_fact_unowned_when_two_islands_overlap():
    packages = build_detection_view_evidence_packages(
        visual_groups=[
            {"group_id": "left", "page_number": 1, "evidence_class": "object_evidence"},
            {"group_id": "right", "page_number": 1, "evidence_class": "object_evidence"},
        ],
        group_bboxes={
            "left": {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 100, "bottom_right_y": 100},
            "right": {"top_left_x": 180, "top_left_y": 0, "bottom_right_x": 280, "bottom_right_y": 100},
        },
        source_facts=[{
            "fact_id": "SF00407", "page_number": 1, "text": "407",
            "bbox": {"top_left_x": 136, "top_left_y": 40, "bottom_right_x": 144, "bottom_right_y": 60},
        }],
    )

    assert [package["source_fact_ids"] for package in packages] == [[], []]
