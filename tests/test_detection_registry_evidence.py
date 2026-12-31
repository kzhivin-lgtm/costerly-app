import pytest
from unittest.mock import MagicMock, patch
from io import BytesIO

from PIL import Image

from agents.detection_agent import (
    _build_v621_naming_source_crops,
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


def test_saved_registry_backfills_preview_sidecar_only_after_registry_lock():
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
        "reason": "saved_registry_presentation_backfill",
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


@pytest.mark.parametrize("graphic_count",[0,1,2,4,10,33])
def test_image_sources_are_evidence_with_one_model_contract(monkeypatch,graphic_count):
    from island_fixture import run,card,sheet
    from agents.detection_page_fusion import rectangle
    from config import CLAUDE_HAIKU_MODEL
    graphics=[dict(page_number=1,graphic_id=str(i),bbox=rectangle((20+i,22,75+i,65))) for i in range(graphic_count)]
    calls=[]
    _,_,report=run(monkeypatch,[dict(sheets=[sheet(card(b=(18,18,115,72)))])],
        package=dict(evidence=dict(graphic_regions=graphics)),calls=calls)
    assert len(calls)==1 and calls[0]["model"]==CLAUDE_HAIKU_MODEL
    assert len(report["islands"])==1 and len(report["candidates"][1])==graphic_count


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


@pytest.mark.parametrize("audit_offline", [False, True])
def test_processing_persists_visual_registry_validation_audit_before_reraising(monkeypatch, audit_offline):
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
    comparison = MagicMock(run_id="run_abc123", dimension_pages={})
    monkeypatch.setattr("use_cases.rfq_processing.OCRComparison.for_document", lambda *_args: comparison)
    def persist(_client, event):
        persisted.append(event)
        if audit_offline:
            raise TimeoutError("private backend details")
    monkeypatch.setattr("use_cases.rfq_processing.insert_agent_usage_event", persist)

    published: list[dict] = []
    monkeypatch.setattr("use_cases.rfq_processing.upsert_rfq_detection_result", lambda _db, result: published.append(result))
    with pytest.raises(DetectionVisualRegistryValidationError, match="could not verify every page") as error:
        process_uploaded_rfq(
            file_name="drawing.pdf", file_bytes=b"pdf", company_id="001",
        )

    assert persisted == [failure_event]
    assert failure_event["company_id"] == "001" and failure_event["run_id"] == comparison.run_id
    assert ("audit could not be saved" in str(error.value)) == audit_offline
    assert "private backend details" not in str(error.value)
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
