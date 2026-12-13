import pytest
from unittest.mock import patch
from io import BytesIO

from PIL import Image

from agents.detection_agent import (
    DEFAULT_CLAUDE_DETECTION_V4_MODEL,
    _build_v621_naming_source_crops,
    _compile_confirmed_assembly_set_registry,
    _enforce_shared_track_door_system_quantity,
    _presentation_visual_map_with_backfilled_evidence,
    _build_v619_naming_annotated_pages,
    _merge_registry_evidence,
    _record_locked_evidence_handoff_audit,
    _registry_to_detection_result,
    run_detection_agent,
)
from agents.anthropic_adapter import (
    DetectionVisualRegistryValidationError,
    _apply_detection_v642_multilingual_observations,
    apply_detection_explicit_quantities,
    build_detection_view_evidence_packages,
    extract_detection_explicit_quantity_candidates,
)
from agents.schemas.detection_schema import validate_detection_result
from use_cases.rfq_processing import (
    _normalize_run,
    _persist_detection_audit_before_file_review,
    process_uploaded_rfq,
)


def test_registry_evidence_keeps_full_estimation_set_not_only_visual_dossier():
    result = {
        "detected_objects": [{
            "object_id": "object-001",
            "evidence_pages": "1,9",
            "evidence_page_refs": [
                {"page_number": 1, "source_label": "1", "roles": ["identity"]},
                {"page_number": 9, "source_label": "9", "roles": ["overall_dimensions"]},
            ],
        }],
    }
    registry = {"objects": [{
        "object_id": "object-001", "quantity": 1, "quantity_explicit": False,
        "estimation_evidence_pages": [1, 9, 10, 13],
    }]}

    merged = _merge_registry_evidence(result, registry)

    assert merged["detected_objects"][0]["evidence_pages"] == "1,9,10,13"
    assert merged["detected_objects"][0]["evidence_page_refs"] == [
        {"page_number": 1, "source_label": "1", "regions": []},
        {"page_number": 9, "source_label": "9", "regions": []},
        {"page_number": 10, "source_label": "10", "regions": []},
        {"page_number": 13, "source_label": "13", "regions": []},
    ]


def test_registry_locks_complete_system_quantity_against_component_count():
    result = {
        "detected_objects": [{
            "object_id": "object-001", "quantity": 2, "quantity_explicit": True,
            "evidence_pages": "1", "evidence_page_refs": [],
        }],
    }
    registry = {"objects": [{
        "object_id": "object-001", "quantity": 1, "quantity_explicit": False,
        "estimation_evidence_pages": [1],
    }]}

    merged = _merge_registry_evidence(result, registry)

    assert merged["detected_objects"][0]["quantity"] == 1
    assert merged["detected_objects"][0]["quantity_explicit"] is False


@pytest.mark.parametrize(
    ("literal", "expected_quantity"),
    [
        ("04 / TRAY 5 PCS", 5),
        ("04 / TRAY QUANTITY: 5", 5),
        ("04 / TRAY 5 pieces", 5),
        ("04 / ПОДДОН 5 ШТ", 5),
        ("04 / ПОДДОН 5 штук", 5),
        ("04 / ПОДДОН количество: 5", 5),
        ("04 / מגש 5 יח׳", 5),
        ("04 / מגש כמות: 5", 5),
        ("04 / מגש 5 יחידות", 5),
    ],
)
def test_explicit_quantity_aliases_cover_english_russian_and_hebrew(
    literal, expected_quantity,
):
    candidates = extract_detection_explicit_quantity_candidates(literal)

    assert [candidate["quantity"] for candidate in candidates] == [expected_quantity]


def test_caption_bound_explicit_quantity_replaces_registry_default():
    registry = {"objects": [{
        "object_id": "object-002", "quantity": 1, "quantity_explicit": False,
        "visual_group_ids": ["view-002"],
    }]}
    evidence = [{
        "visual_group_id": "view-002", "page_number": 1,
        "bbox": {"top_left_x": 100, "top_left_y": 100, "bottom_right_x": 600, "bottom_right_y": 700},
        "source_facts": [{
            "fact_id": "SF00070", "page_number": 1,
            "bbox": {"top_left_x": 120, "top_left_y": 120, "bottom_right_x": 340, "bottom_right_y": 155},
            "text": "04 / ПОДДОН 5 ШТ",
        }],
    }]

    resolved, audit = apply_detection_explicit_quantities(
        registry, view_evidence_packages=evidence,
    )

    assert resolved["objects"][0]["quantity"] == 5
    assert resolved["objects"][0]["quantity_explicit"] is True
    assert audit == [{
        "object_id": "object-002",
        "decision": "accepted_unambiguous_caption_quantity",
        "candidates": [{
            "quantity": 5, "marker": "ШТ", "literal": "5 ШТ",
            "visual_group_id": "view-002", "fact_id": "SF00070", "page_number": 1,
        }],
        "published_quantity": 5,
        "quantity_explicit": True,
    }]


def test_quantity_caption_just_above_view_is_owned_without_claiming_dimensions():
    visual_groups = [
        {"group_id": "view-001", "page_number": 1},
        {"group_id": "view-002", "page_number": 1},
    ]
    bboxes = {
        "view-001": {"top_left_x": 100, "top_left_y": 300, "bottom_right_x": 500, "bottom_right_y": 700},
        "view-002": {"top_left_x": 700, "top_left_y": 300, "bottom_right_x": 1100, "bottom_right_y": 700},
    }
    packages = build_detection_view_evidence_packages(
        visual_groups=visual_groups,
        group_bboxes=bboxes,
        source_facts=[
            {
                "fact_id": "SF00001", "page_number": 1,
                "bbox": {"top_left_x": 190, "top_left_y": 180, "bottom_right_x": 330, "bottom_right_y": 210},
                "text": "04 / TRAY 5 PCS",
            },
            {
                "fact_id": "SF00002", "page_number": 1,
                "bbox": {"top_left_x": 220, "top_left_y": 340, "bottom_right_x": 280, "bottom_right_y": 370},
                "text": "540",
            },
        ],
    )

    assert packages[0]["quantity_caption_halo_source_fact_ids"] == ["SF00001"]
    assert packages[1]["quantity_caption_halo_source_fact_ids"] == []
    registry = {"objects": [{
        "object_id": "object-001", "quantity": 1, "quantity_explicit": False,
        "visual_group_ids": ["view-001"],
    }]}
    resolved, audit = apply_detection_explicit_quantities(
        registry, view_evidence_packages=packages,
    )

    assert resolved["objects"][0]["quantity"] == 5
    assert resolved["objects"][0]["quantity_explicit"] is True
    assert audit[0]["candidates"][0]["fact_id"] == "SF00001"


def test_multilingual_fallback_publishes_only_literal_facts_owned_by_locked_object():
    registry = {"objects": [{
        "object_id": "object-003", "transport_label": "Object 03",
        "quantity": 1, "quantity_explicit": False,
        "visual_group_ids": ["view-003"],
    }]}
    evidence = [{
        "visual_group_id": "view-003", "source_facts": [{
            "fact_id": "SF003", "text": "LAPAS NOSAUKUMS: CF-13 LETE. DAUDZUMS: 2 Gab.",
        }],
    }]

    resolved, audit = _apply_detection_v642_multilingual_observations(
        registry,
        view_evidence_packages=evidence,
        observations=[{
            "object_id": "object-003", "fact_id": "SF003",
            "source_object_code": "CF-13", "explicit_quantity": 2,
        }, {
            "object_id": "object-003", "fact_id": "SF-not-owned",
            "source_object_code": "CF-99", "explicit_quantity": 9,
        }],
    )

    assert resolved["objects"][0]["transport_label"] == "CF-13"
    assert resolved["objects"][0]["quantity"] == 2
    assert resolved["objects"][0]["quantity_explicit"] is True
    assert audit[1]["reason"] == "fact_not_owned_by_object"


def test_conflicting_caption_quantities_preserve_the_safe_default():
    registry = {"objects": [{
        "object_id": "object-001", "quantity": 1, "quantity_explicit": False,
        "visual_group_ids": ["view-001", "view-002"],
    }]}
    evidence = [
        {
            "visual_group_id": group_id, "page_number": 1,
            "bbox": {"top_left_x": 100, "top_left_y": 100, "bottom_right_x": 600, "bottom_right_y": 700},
            "source_facts": [{
                "fact_id": fact_id, "page_number": 1,
                "bbox": {"top_left_x": 120, "top_left_y": 120, "bottom_right_x": 340, "bottom_right_y": 155},
                "text": literal,
            }],
        }
        for group_id, fact_id, literal in (
            ("view-001", "SF00001", "01 / BENCH 2 PCS"),
            ("view-002", "SF00002", "01 / BENCH 3 PCS"),
        )
    ]

    resolved, audit = apply_detection_explicit_quantities(
        registry, view_evidence_packages=evidence,
    )

    assert resolved["objects"][0]["quantity"] == 1
    assert resolved["objects"][0]["quantity_explicit"] is False
    assert audit[0]["decision"] == "conflicting_caption_quantities_preserved_default"


def test_registry_result_marks_review_only_for_a_conflicting_explicit_quantity():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Built-in kitchen",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one integrated kitchen", "boundary_basis": "one envelope",
    }, {
        "object_id": "object-002", "transport_label": "Tray D1",
        "quantity": 5, "quantity_explicit": True, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-002"],
        "visual_identity": "five identical trays", "boundary_basis": "caption quantity",
    }, {
        "object_id": "object-003", "transport_label": "Bench",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-003"],
        "visual_identity": "one unresolved bench", "boundary_basis": "conflicting captions",
    }]}

    result = _registry_to_detection_result(
        registry,
        company_id="001",
        file_name="objects.pdf",
        page_count=1,
        review_required_object_ids={"object-003"},
    )

    assert [item["review_required"] for item in result["detected_objects"]] == [
        False, False, True,
    ]


def test_registry_metadata_fallback_marks_only_that_graph_package_for_review():
    result = {
        "detected_objects": [{
            "object_id": "object-001", "review_required": False,
            "quantity": 3, "quantity_explicit": True,
            "evidence_page_refs": [],
        }],
    }
    registry = {"objects": [{
        "object_id": "object-001", "quantity": 1,
        "quantity_explicit": False, "estimation_evidence_pages": [1],
    }]}

    merged = _merge_registry_evidence(
        result,
        registry,
        review_required_object_ids={"object-001"},
    )

    assert merged["detected_objects"][0]["quantity"] == 1
    assert merged["detected_objects"][0]["review_required"] is True


def test_registry_source_transport_label_overrides_evidence_pass_name():
    result = {"detected_objects": [{
        "object_id": "object-001", "object_name": "Kitchen",
        "quantity": 1, "quantity_explicit": False,
        "evidence_page_refs": [{"page_number": 1, "source_label": "1", "regions": []}],
    }]}
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Kitchen N56",
        "quantity": 1, "quantity_explicit": False,
        "estimation_evidence_pages": [1],
    }]}

    merged = _merge_registry_evidence(result, registry)

    assert merged["detected_objects"][0]["object_name"] == "Kitchen N56"


def test_locked_evidence_handoff_audit_records_final_registry_invariants():
    event = {"raw_usage": {"attempt_label": "primary"}}
    registry = {"objects": [{
        "object_id": "object-001", "quantity": 1,
        "estimation_evidence_pages": [1, 3],
    }]}
    result = {"detected_objects": [{
        "object_id": "object-001", "quantity": 1,
        "evidence_page_refs": [
            {"page_number": 1, "regions": []},
            {"page_number": 3, "regions": []},
        ],
    }]}

    audited = _record_locked_evidence_handoff_audit(
        event, registry=registry, result=result,
    )

    assert audited["raw_usage"]["attempt_label"] == "primary"
    assert audited["raw_usage"]["locked_evidence_handoff_audit"] == {
        "registry_object_ids": ["object-001"],
        "result_object_ids": ["object-001"],
        "object_sequence_preserved": True,
        "registry_quantities": {"object-001": 1},
        "result_quantities": {"object-001": 1},
        "quantity_preserved": True,
        "registry_evidence_pages": {"object-001": [1, 3]},
        "result_evidence_pages": {"object-001": [1, 3]},
        "evidence_page_contract_preserved": True,
        "fallback_review_required_object_ids": [],
    }


def test_registry_resolves_shared_track_leaves_to_one_commercial_door_system():
    registry = {"objects": [{
        "object_id": "object-002",
        "transport_label": "Object 2",
        "quantity": 2,
        "quantity_explicit": False,
        "visual_identity": "Two sliding door leaves on an overhead track",
        "boundary_basis": "One continuous track forms one commercial door system",
        "identity_pages": [1],
        "estimation_evidence_pages": [1],
    }]}

    resolved = _enforce_shared_track_door_system_quantity(registry)

    assert resolved["objects"][0]["quantity"] == 1
    assert resolved["objects"][0]["quantity_explicit"] is False


def test_registry_only_result_materializes_every_registry_package_without_handoff():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1, 2, 3, 4, 5],
        "visual_group_ids": ["view-001"], "visual_identity": "one kitchen",
        "boundary_basis": "one integrated kitchen package",
    }]}
    result = _registry_to_detection_result(
        registry, company_id="001", file_name="kitchen.pdf", page_count=5,
    )

    assert result["detected_objects"][0]["evidence_pages"] == "1,2,3,4,5"
    assert result["detected_objects"][0]["evidence_page_refs"] == [
        {"page_number": page, "source_label": f"P{page}", "regions": []}
        for page in range(1, 6)
    ]
    assert validate_detection_result(result) == result


def test_v626_confirmed_assembly_scope_compiles_one_document_wide_evidence_package():
    registry = {"objects": [
        {
            "object_id": "object-001", "transport_label": "Door",
            "quantity": 1, "quantity_explicit": False,
            "identity_pages": [1], "estimation_evidence_pages": [1, 2],
            "visual_group_ids": ["overview", "door-detail"],
            "visual_identity": "door views", "boundary_basis": "proof graph",
        },
        {
            "object_id": "object-002", "transport_label": "Shelving",
            "quantity": 1, "quantity_explicit": False,
            "identity_pages": [5], "estimation_evidence_pages": [5, 6],
            "visual_group_ids": ["cabinet", "shelf-detail"],
            "visual_identity": "shelving views", "boundary_basis": "proof graph",
        },
    ]}
    visual_map = {"_registry_owned_evidence": [
        {"group_id": "overview", "page_number": 1},
        {"group_id": "door-detail", "page_number": 2},
        {"group_id": "cabinet", "page_number": 5},
        {"group_id": "shelf-detail", "page_number": 6},
    ]}
    scope = {
        "decision": "assembly_set_candidate",
        "root_group_ids": ["overview"],
        "witnesses": [{"kind": "overview_detail_hierarchy"}],
    }

    compiled, audit = _compile_confirmed_assembly_set_registry(
        registry, visual_map=visual_map, document_scope=scope, page_count=6,
    )

    assert audit["applied"] is True
    assert audit["retained_visual_group_ids"] == [
        "overview", "door-detail", "cabinet", "shelf-detail",
    ]
    assert compiled == {"objects": [{
        "object_id": "object-001",
        "transport_label": "Built-in joinery set",
        "quantity": 1,
        "quantity_explicit": False,
        "identity_pages": [1],
        "estimation_evidence_pages": [1, 2, 3, 4, 5, 6],
        "visual_group_ids": ["overview", "door-detail", "cabinet", "shelf-detail"],
        "visual_identity": (
            "One confirmed built-in joinery assembly set with overview "
            "and connected component evidence."
        ),
        "boundary_basis": (
            "V6.26 confirmed document scope: cited overview/root views "
            "and connected component witnesses. All Registry-owned "
            "Islands and uploaded sheets are retained for Estimation."
        ),
    }]}
    result = _registry_to_detection_result(
        compiled, company_id="001", file_name="set.pdf", page_count=6,
        visual_map=visual_map,
    )
    assert result["detected_objects"][0]["evidence_pages"] == "1,2,3,4,5,6"
    assert validate_detection_result(result) == result


def test_v626_keeps_original_registry_without_a_confirmed_scope():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one object", "boundary_basis": "one envelope",
    }]}

    compiled, audit = _compile_confirmed_assembly_set_registry(
        registry,
        visual_map={"_registry_owned_evidence": [{
            "group_id": "view-001", "page_number": 1,
        }]},
        document_scope={"decision": "ordinary_object_set", "root_group_ids": []},
        page_count=1,
    )

    assert compiled is registry
    assert audit["applied"] is False
    assert audit["reason"] == "document_scope_not_confirmed"


def test_v616_registry_materializes_only_registry_owned_bbox_regions():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "N57",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one cabinet", "boundary_basis": "one envelope",
    }]}
    result = _registry_to_detection_result(
        registry, company_id="001", file_name="cabinet.pdf", page_count=1,
        visual_map={"_registry_owned_evidence": [{
            "group_id": "view-001", "page_number": 1,
            "bbox": {
                "top_left_x": 10, "top_left_y": 20,
                "bottom_right_x": 300, "bottom_right_y": 400,
            },
        }]},
    )

    assert result["detected_objects"][0]["evidence_page_refs"][0]["regions"] == [{
        "top_left_x": 10.0, "top_left_y": 20.0,
        "bottom_right_x": 300.0, "bottom_right_y": 400.0,
    }]
    assert result["detected_objects"][0]["evidence_page_refs"][0]["presentation_preview_bbox"] == {
        "top_left_x": 10.0, "top_left_y": 20.0,
        "bottom_right_x": 300.0, "bottom_right_y": 400.0,
    }


def test_source_degraded_registry_backfills_preview_sidecar_only_after_registry_lock():
    registry = {"objects": [{
        "object_id": "object-001", "visual_group_ids": ["native-001"],
    }]}
    visual_map = {"visual_groups": [{
        "group_id": "native-001", "page_number": 1,
        "representation_kind": "front_elevation",
        "visual_description": "front view",
        "bbox": {
            "top_left_x": 10, "top_left_y": 20,
            "bottom_right_x": 300, "bottom_right_y": 400,
        },
    }]}

    presentation_visual_map, audit = _presentation_visual_map_with_backfilled_evidence(
        registry, visual_map=visual_map,
    )

    assert audit == {
        "applied": True,
        "reason": "source_degraded_presentation_backfill",
        "count": 1,
        "group_ids": ["native-001"],
    }
    assert "_registry_owned_evidence" not in visual_map
    result = _registry_to_detection_result(
        {"objects": [{
            "object_id": "object-001", "transport_label": "Object 1",
            "quantity": 1, "quantity_explicit": False,
            "estimation_evidence_pages": [1], "visual_group_ids": ["native-001"],
        }]},
        company_id="001", file_name="page-23.pdf", page_count=1,
        visual_map=presentation_visual_map,
    )
    assert result["detected_objects"][0]["evidence_page_refs"][0]["presentation_preview_bbox"] == {
        "top_left_x": 10.0, "top_left_y": 20.0,
        "bottom_right_x": 300.0, "bottom_right_y": 400.0,
    }


def test_registry_selects_elevation_for_preview_and_naming_source_crop():
    def page() -> bytes:
        output = BytesIO()
        Image.new("RGB", (1000, 700), "white").save(output, format="JPEG")
        return output.getvalue()

    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False,
        "estimation_evidence_pages": [1],
        "visual_group_ids": ["section", "elevation"],
    }]}
    visual_map = {"_registry_owned_evidence": [
        {"group_id": "section", "page_number": 1, "representation_kind": "section", "bbox": {
            "top_left_x": 10, "top_left_y": 10, "bottom_right_x": 900, "bottom_right_y": 600,
        }},
        {"group_id": "elevation", "page_number": 1, "representation_kind": "elevation", "bbox": {
            "top_left_x": 100, "top_left_y": 100, "bottom_right_x": 400, "bottom_right_y": 500,
        }},
    ]}
    ocr = {"pages": [{"page_number": 1, "dimensions": {"width": 1000, "height": 700}}]}

    result = _registry_to_detection_result(
        registry, company_id="001", file_name="cabinet.pdf", page_count=1,
        visual_map=visual_map,
    )
    preview = result["detected_objects"][0]["evidence_page_refs"][0]["presentation_preview_bbox"]
    assert preview == {
        "top_left_x": 100.0, "top_left_y": 100.0,
        "bottom_right_x": 400.0, "bottom_right_y": 500.0,
    }

    crops, audit = _build_v621_naming_source_crops(
        registry=registry, visual_map=visual_map, ocr_package=ocr, page_images=[page()],
    )
    assert crops["object-001"]["group_id"] == "elevation"
    assert crops["object-001"]["representation_kind"] == "elevation"
    assert isinstance(crops["object-001"]["bytes"], bytes)
    assert audit["selected_group_ids"] == {"object-001": "elevation"}


def test_v619_naming_uses_one_annotated_page_per_registry_island_page():
    def page() -> bytes:
        output = BytesIO()
        Image.new("RGB", (1000, 700), "white").save(output, format="JPEG")
        return output.getvalue()

    registry = {"objects": [
        {"object_id": "object-001", "visual_group_ids": ["view-001", "view-003"]},
        {"object_id": "object-002", "visual_group_ids": ["view-002"]},
    ]}
    visual_map = {"_registry_owned_evidence": [
        {"group_id": "view-001", "page_number": 1, "bbox": {
            "top_left_x": 10, "top_left_y": 20, "bottom_right_x": 210, "bottom_right_y": 220,
        }},
        {"group_id": "view-002", "page_number": 1, "bbox": {
            "top_left_x": 500, "top_left_y": 20, "bottom_right_x": 800, "bottom_right_y": 220,
        }},
        {"group_id": "view-003", "page_number": 2, "bbox": {
            "top_left_x": 20, "top_left_y": 250, "bottom_right_x": 300, "bottom_right_y": 600,
        }},
    ]}
    ocr = {"pages": [
        {"page_number": 1, "dimensions": {"width": 1000, "height": 700}},
        {"page_number": 2, "dimensions": {"width": 1000, "height": 700}},
    ]}

    pages, audit = _build_v619_naming_annotated_pages(
        registry=registry,
        visual_map=visual_map,
        ocr_package=ocr,
        page_images=[page(), page()],
    )

    assert set(pages) == {1, 2}
    assert audit["annotated_page_count"] == 2
    assert audit["overlay_view_count"] == 3
    first_page_labels = {
        item["label"] for item in audit["overlay_audit"][0]["overlays"]
    }
    assert first_page_labels == {"object-001", "object-002"}


def test_v49_routes_default_registry_to_haiku_without_evidence_handoff():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one object", "boundary_basis": "one envelope",
    }]}
    registry_call: dict = {}

    def capture_registry(**kwargs):
        registry_call.update(kwargs)
        return {"visual_groups": []}, registry, {
            "event": "visual_registry",
            "raw_usage": {"discovery_coverage_gaps": {"unresolved_pages": []}},
        }

    with (
        patch("agents.detection_agent.get_secret", side_effect=lambda _name, default: default),
        patch("agents.detection_agent.build_detection_registry_regions", return_value=[]) as regions_builder,
        patch(
            "agents.detection_agent.run_anthropic_detection_visual_registry_agent",
            side_effect=capture_registry,
        ),
    ):
        result = run_detection_agent(
            file_name="drawing.pdf", company_id="001", file_bytes=b"pdf", page_images=[b"page", b"page"],
            ocr_package={"evidence": {"text_blocks": [
                {"page_number": 1, "text": "Cabinet", "bbox": {"top_left_x": 10, "top_left_y": 10, "bottom_right_x": 80, "bottom_right_y": 30}},
                {"page_number": 1, "text": "Detail", "bbox": {"top_left_x": 400, "top_left_y": 400, "bottom_right_x": 480, "bottom_right_y": 420}},
            ]}},
        )

    assert registry_call["model"] == DEFAULT_CLAUDE_DETECTION_V4_MODEL
    assert registry_call["regions"] == []
    assert registry_call["mistral_anchor_admission"] is False
    regions_builder.assert_not_called()
    assert len(result["_agent_usage_events"]) == 1
    assert len(result["detected_objects"]) == 1
    assert _normalize_run(result["rfq_run"])["detection_coverage_warning"] is None


def test_v627_scope_scout_routes_single_assembly_candidate_to_haiku_registry():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one assembly", "boundary_basis": "one envelope",
    }]}
    registry_call: dict = {}

    def capture_registry(**kwargs):
        registry_call.update(kwargs)
        return {"visual_groups": []}, registry, {"event": "visual_registry"}

    def capture_scope_scout(**_kwargs):
        return (
            {
                "classification": "single_assembly_candidate",
                "evidence_pages": [1, 2],
                "rationale": "overview followed by connected details",
            },
            {"event": "scope_scout"},
        )

    two_islands_page = {
        "dimensions": {"width": 1000, "height": 1000},
        "images": [
            {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 400, "bottom_right_y": 400},
            {"top_left_x": 500, "top_left_y": 0, "bottom_right_x": 900, "bottom_right_y": 400},
        ],
    }
    with (
        patch("agents.detection_agent.get_secret", side_effect=lambda _name, default: default),
        patch(
            "agents.detection_agent.assess_detection_source_capability",
            return_value={"route_eligible": False, "route_reason": "ordinary", "page_count": 2},
        ),
        patch(
            "agents.detection_agent.run_anthropic_detection_visual_registry_agent",
            side_effect=capture_registry,
        ),
        patch(
            "agents.detection_agent.run_anthropic_detection_v627_scope_scout",
            side_effect=capture_scope_scout,
        ),
    ):
        result = run_detection_agent(
            file_name="stair.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"one", b"two"], ocr_package={
                "pages": [two_islands_page, two_islands_page],
                "evidence": {"text_blocks": [
                    {"page_number": 1, "text": "overview", "bbox": {"top_left_x": 10, "top_left_y": 10, "bottom_right_x": 80, "bottom_right_y": 30}},
                    {"page_number": 2, "text": "detail", "bbox": {"top_left_x": 10, "top_left_y": 10, "bottom_right_x": 80, "bottom_right_y": 30}},
                ]},
            },
        )

    assert registry_call["model"] == "claude-haiku-5-5"
    assert registry_call["mistral_anchor_admission"] is False
    route = result["_agent_usage_events"][1]["raw_usage"]["detection_v6_12_document_category"]
    assert route["category"] == "assembly_set"
    assert route["decision"] == "assembly_set_scope_scout"


def test_v65_routes_adda_style_registry_to_sonnet_without_static_discovery_crops():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one object", "boundary_basis": "one envelope",
    }]}
    registry_call: dict = {}

    def capture_registry(**kwargs):
        registry_call.update(kwargs)
        return {"visual_groups": []}, registry, {"event": "visual_registry"}

    def capture_scope_scout(**_kwargs):
        return (
            {
                "classification": "multi_object_risk",
                "evidence_pages": [1],
                "rationale": "two independent systems are shown",
            },
            {"event": "scope_scout"},
        )

    two_islands_page = {
        "dimensions": {"width": 1000, "height": 1000},
        "images": [
            {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 400, "bottom_right_y": 400},
            {"top_left_x": 500, "top_left_y": 0, "bottom_right_x": 900, "bottom_right_y": 400},
        ],
    }
    with (
        patch("agents.detection_agent.get_secret", side_effect=lambda _name, default: default),
        patch(
            "agents.detection_agent.build_detection_registry_regions",
        ) as regions_builder,
        patch(
            "agents.detection_agent.run_anthropic_detection_visual_registry_agent",
            side_effect=capture_registry,
        ),
        patch(
            "agents.detection_agent.run_anthropic_detection_v627_scope_scout",
            side_effect=capture_scope_scout,
        ),
    ):
        result = run_detection_agent(
            file_name="adda.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"one", b"two"], ocr_package={
                "pages": [two_islands_page, two_islands_page],
                "evidence": {"text_blocks": [
                    {"page_number": 1, "text": "Object A", "bbox": {"top_left_x": 10, "top_left_y": 10, "bottom_right_x": 80, "bottom_right_y": 30}},
                    {"page_number": 1, "text": "Object B", "bbox": {"top_left_x": 400, "top_left_y": 400, "bottom_right_x": 480, "bottom_right_y": 420}},
                    {"page_number": 2, "text": "Object A", "bbox": {"top_left_x": 10, "top_left_y": 10, "bottom_right_x": 80, "bottom_right_y": 30}},
                    {"page_number": 2, "text": "Object B", "bbox": {"top_left_x": 400, "top_left_y": 400, "bottom_right_x": 480, "bottom_right_y": 420}},
                ]},
            },
        )

    assert registry_call["model"] == "claude-sonnet-4-6"
    assert registry_call["regions"] == []
    assert registry_call["mistral_anchor_admission"] is True
    regions_builder.assert_not_called()
    assert len(result["_agent_usage_events"]) == 2


def test_v629_sparse_native_graphics_preserve_adda_before_scope_scout():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one object", "boundary_basis": "one envelope",
    }]}
    registry_call: dict = {}

    def capture_registry(**kwargs):
        registry_call.update(kwargs)
        return {"visual_groups": []}, registry, {"event": "visual_registry"}

    two_islands_page = {
        "dimensions": {"width": 1000, "height": 1000},
        "images": [
            {"top_left_x": 0, "top_left_y": 0, "bottom_right_x": 400, "bottom_right_y": 400},
            {"top_left_x": 500, "top_left_y": 0, "bottom_right_x": 900, "bottom_right_y": 400},
        ],
    }
    with (
        patch("agents.detection_agent.get_secret", side_effect=lambda _name, default: default),
        patch(
            "agents.detection_agent.assess_detection_source_capability",
            return_value={
                "route_eligible": False,
                "route_reason": "ordinary",
                "page_count": 2,
                "source_fact_count": 5,
            },
        ),
        patch(
            "agents.detection_agent.run_anthropic_detection_visual_registry_agent",
            side_effect=capture_registry,
        ),
        patch(
            "agents.detection_agent.run_anthropic_detection_v627_scope_scout",
            side_effect=AssertionError("sparse native graphics must not call the scope scout"),
        ),
    ):
        result = run_detection_agent(
            file_name="graphic-pack.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"one", b"two"], ocr_package={
                "pages": [two_islands_page, two_islands_page],
                "evidence": {
                    "graphic_regions": [
                        {"source": "native_pdf_image_xobject"}
                        for _ in range(24)
                    ],
                },
            },
        )

    assert registry_call["model"] == "claude-sonnet-4-6"
    assert registry_call["mistral_anchor_admission"] is True
    route = result["_agent_usage_events"][0]["raw_usage"]["detection_v6_12_document_category"]
    assert route["decision"] == "ada_boundary_risk_sparse_native_graphics"
    assert "v6_29_sparse_native_graphics_preserve_ada" in route["reasons"]


def test_v632_sparse_single_page_mistral_regions_preserve_adda_before_scope_scout():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one object", "boundary_basis": "one envelope",
    }]}
    registry_call: dict = {}

    def capture_registry(**kwargs):
        registry_call.update(kwargs)
        return {"visual_groups": []}, registry, {"event": "visual_registry"}

    blocks = [
        {
            "type": "image",
            "top_left_x": 20 + index * 150,
            "top_left_y": 20,
            "bottom_right_x": 140 + index * 150,
            "bottom_right_y": 260,
        }
        for index in range(6)
    ]
    with (
        patch("agents.detection_agent.get_secret", side_effect=lambda _name, default: default),
        patch(
            "agents.detection_agent.assess_detection_source_capability",
            return_value={
                "route_eligible": False,
                "route_reason": "ordinary",
                "page_count": 1,
                "source_fact_count": 16,
            },
        ),
        patch(
            "agents.detection_agent.run_anthropic_detection_visual_registry_agent",
            side_effect=capture_registry,
        ),
        patch(
            "agents.detection_agent.run_anthropic_detection_v627_scope_scout",
            side_effect=AssertionError("V6.32 direct Ada route must not call the scope scout"),
        ),
    ):
        result = run_detection_agent(
            file_name="lev.pdf", company_id="001", file_bytes=b"pdf",
            page_images=[b"page"], ocr_package={
                "pages": [{"page_number": 1, "blocks": blocks}],
                "evidence": {
                    "page_profiles": [{"page_number": 1, "representation": "mixed"}],
                },
            },
        )

    assert registry_call["model"] == "claude-sonnet-4-6"
    assert registry_call["mistral_anchor_admission"] is True
    route = result["_agent_usage_events"][0]["raw_usage"]["detection_v6_12_document_category"]
    assert route["decision"] == "ada_boundary_risk_single_page_mistral_graphics"
    assert "v6_32_single_page_mistral_graphics_preserve_ada" in route["reasons"]
    assert route["signals"]["v6_32_scope_scout"] == {
        "classification": "not_run_single_page_mistral_graphics",
    }


def test_source_degraded_route_uses_v532_pairwise_structural_admission_audit_and_forces_the_base_model():
    registry = {"objects": [{
        "object_id": "object-001", "transport_label": "Object 1",
        "quantity": 1, "quantity_explicit": False, "identity_pages": [1],
        "estimation_evidence_pages": [1], "visual_group_ids": ["view-001"],
        "visual_identity": "one visual object", "boundary_basis": "one envelope",
    }]}
    source_degraded_call: dict = {}

    def capture_source_degraded(**kwargs):
        source_degraded_call.update(kwargs)
        return {"route": "v5_32", "registry": registry}, {"raw_usage": {}}

    with (
        patch("agents.detection_agent.get_secret", side_effect=lambda _name, default: default),
        patch(
            "agents.detection_agent.run_anthropic_detection_v5_source_degraded_pairwise_structural_admission_audit",
            side_effect=capture_source_degraded,
        ),
        patch(
            "agents.detection_agent.run_anthropic_detection_visual_registry_agent",
            side_effect=AssertionError("ordinary V5 must not run for source-degraded input"),
        ),
    ):
        result = run_detection_agent(
            file_name="scan.png", company_id="001", file_bytes=b"image",
            page_images=[b"page"], ocr_package={"evidence": {"text_blocks": []}},
        )

    assert "post_discovery_view_crops" not in source_degraded_call
    assert "component_only_partition_repair" not in source_degraded_call
    assert source_degraded_call["model"] == DEFAULT_CLAUDE_DETECTION_V4_MODEL
    assert result["detected_objects"][0]["object_id"] == "object-001"
    assert result["_agent_usage_events"][0]["raw_usage"]["detection_v6_12_document_category"]["category"] == "source_degraded_visual"


def test_detection_audit_is_persisted_synchronously_and_must_succeed(monkeypatch):
    persisted: list[dict] = []
    event = {
        "company_id": "001", "run_id": "run-001", "file_name": "drawing.pdf",
        "agent_name": "detection", "operation": "rfq_detection_visual_registry",
        "model": "test-model", "prompt_version": "detection_v5_19",
        "status": "succeeded", "raw_usage": {"route": "source_degraded"},
    }
    monkeypatch.setattr(
        "use_cases.rfq_processing.insert_agent_usage_event",
        lambda _client, received: persisted.append(received),
    )

    _persist_detection_audit_before_file_review(
        client=object(), usage_events=[event],
    )

    assert persisted == [event]

    monkeypatch.setattr(
        "use_cases.rfq_processing.insert_agent_usage_event",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("database unavailable")),
    )
    with pytest.raises(RuntimeError, match="Detection audit could not be saved"):
        _persist_detection_audit_before_file_review(
            client=object(), usage_events=[event],
        )


def test_processing_persists_visual_registry_validation_audit_before_reraising(monkeypatch):
    failure_event = {
        "company_id": "001", "run_id": None, "file_name": "drawing.pdf",
        "agent_name": "detection", "operation": "rfq_detection_visual_registry",
        "model": "test-model", "prompt_version": "test-prompt", "input_tokens": 1,
        "output_tokens": 1, "status": "failed", "raw_usage": {"discovery_coverage_gaps": {"unresolved_pages": [2]}},
    }
    persisted: list[dict] = []
    ocr_package = {
        "model": "none", "contract_version": "ocr_v2", "status": "skipped",
        "pages": [], "evidence": {"text_blocks": [], "literal_items": []}, "usage": {},
        "processing_seconds": 0.0,
    }

    monkeypatch.setattr("use_cases.rfq_processing.get_supabase_client", lambda: object())
    monkeypatch.setattr("use_cases.rfq_processing.record_rfq_upload", lambda **_kwargs: None)
    monkeypatch.setattr("use_cases.rfq_processing.persist_estimation_original", lambda **_kwargs: None)
    monkeypatch.setattr("use_cases.rfq_processing.should_use_detection_page_images", lambda **_kwargs: False)
    monkeypatch.setattr("use_cases.rfq_processing._run_optional_ocr", lambda **_kwargs: (ocr_package, None))
    monkeypatch.setattr(
        "use_cases.rfq_processing.run_detection_agent",
        lambda **_kwargs: (_ for _ in ()).throw(
            DetectionVisualRegistryValidationError("Detection could not verify every page", usage_event=failure_event)
        ),
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.insert_agent_usage_event",
        lambda _client, event: persisted.append(event),
    )

    published: list[dict] = []
    monkeypatch.setattr("use_cases.rfq_processing.upsert_rfq_detection_result", lambda _db, result: published.append(result))
    with pytest.raises(DetectionVisualRegistryValidationError, match="could not verify every page"):
        process_uploaded_rfq(
            file_name="drawing.pdf", file_bytes=b"pdf", company_id="001",
        )

    assert persisted == [failure_event]
    assert published == []


def test_final_object_ids_reach_both_naming_images_after_shared_plan_removal():
    page = BytesIO()
    Image.new("RGB", (800, 600), "white").save(page, format="PNG")
    groups = []
    objects = []
    for position, old_id in enumerate(("object-001", "object-003")):
        group_id = f"view-{position + 1:03d}"
        groups.append(dict(group_id=group_id, page_number=1, representation_kind="elevation",
                           evidence_class="object_evidence", bbox={
                               "top_left_x": 100 + 300 * position, "top_left_y": 50,
                               "bottom_right_x": 300 + 300 * position, "bottom_right_y": 350,
                           }))
        objects.append(dict(object_id=old_id, transport_label="Cabinet", quantity=1,
                            quantity_explicit=False, identity_pages=[1], estimation_evidence_pages=[1],
                            visual_group_ids=[group_id], visual_identity="cabinet", boundary_basis="one envelope"))
    with (
        patch("agents.detection_agent.load_detection_visual_registry_prompt", return_value="Registry prompt"),
        patch("agents.detection_agent.get_secret", side_effect=lambda _name, default: default),
        patch("agents.detection_agent.assess_detection_source_capability", return_value={"route_eligible": False}),
        patch("agents.detection_agent.detection_naming_split_enabled", return_value=True),
        patch("agents.detection_agent.run_anthropic_detection_visual_registry_agent",
              return_value=({"visual_groups": groups, "_registry_owned_evidence": groups}, {"objects": objects}, {"raw_usage": {}})),
    ):
        result = run_detection_agent(file_name="drawing.png", company_id="001", file_bytes=page.getvalue(),
                                     page_images=[page.getvalue()], ocr_package={
                                         "pages": [{"page_number": 1, "dimensions": {"width": 800, "height": 600}}],
                                         "evidence": {"text_blocks": [{"page_number": 1, "text": "Cabinet",
                                                                        "bbox": groups[0]["bbox"]}]},
                                     })
    assert result["_published_object_ids"] == {"object-001": "object-001", "object-003": "object-002"}
    assert [obj["object_id"] for obj in result["detected_objects"]] == ["object-001", "object-002"]
    assert {oid: crop["group_id"] for oid, crop in result["_naming_source_crops"].items()} == {
        "object-001": "view-001", "object-002": "view-002",
    }
    raw = result["_agent_usage_events"][-1]["raw_usage"]
    labels = raw["v6_19_naming_annotated_pages"]["overlay_audit"][0]["overlays"]
    assert {row["group_id"]: row["label"] for row in labels} == {
        "view-001": "object-001", "view-002": "object-002",
    }
