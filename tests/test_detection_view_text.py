import json

from agents.detection_ordinary_membership import primary_request
from agents.detection_view_text import (
    ANNOTATION_MEMBERSHIP_INSTRUCTION,
    _response_items,
    annotation_regions,
    bind_sheet_annotations,
    views_requiring_ocr,
)
from agents.ocr_adapter import build_ocr_evidence
from agents.ocr_contract import OCR_PROFILE_VIEW, build_mistral_ocr_request
from use_cases.estimation_evidence import EvidenceArtifact, build_estimation_input
from use_cases.estimation_requirements import source_ledger


def box(x1, y1, x2, y2):
    return dict(top_left_x=x1, top_left_y=y1, bottom_right_x=x2, bottom_right_y=y2)


def fact(identifier, text, bbox):
    return dict(fact_id=identifier, page_number=1, kind="text", source="text", text=text, bbox=bbox)


def group(identifier, bbox, kind="section", evidence_class="object_evidence"):
    return dict(group_id=identifier, page_number=1, evidence_class=evidence_class,
                representation_kind=kind, bbox=bbox)


def test_whole_crop_ocr_is_opt_in_and_does_not_change_page_request():
    arguments = dict(model="mistral", document_url="data:image/jpeg;base64,abc")
    baseline = build_mistral_ocr_request(**arguments)
    crop = build_mistral_ocr_request(**arguments, profile=OCR_PROFILE_VIEW)
    assert "bbox_annotation_format" not in baseline
    assert "document_annotation_format" not in baseline
    assert "literal_items" in crop["bbox_annotation_format"]["json_schema"]["schema"]["properties"]
    assert crop["document"]["type"] == "image_url"
    assert {k for k, v in baseline.items() if crop[k] != v} == {"extract_header", "extract_footer"}


def test_view_ocr_coordinates_use_original_page_frame_and_preserve_repeated_marks():
    readings = [
        {"text": "מדף פנימי", "category": "text", "bbox_1000": dict(x1=100, y1=150, x2=300, y2=250)},
        {"text": "30 mm", "category": "dimension", "bbox_1000": dict(x1=400, y1=300, x2=500, y2=400)},
        {"text": "30 mm", "category": "dimension", "bbox_1000": dict(x1=400, y1=600, x2=500, y2=700)},
        {"text": "22", "category": "dimension", "bbox_1000": dict(x1=1000, y1=0, x2=2000, y2=20)},
    ]
    pages = [{
        "page_number": 1, "dimensions": {"width": 800, "height": 600},
        "images": [{"id": "drawing", **box(0, 0, 800, 600),
                    "image_annotation": json.dumps({"literal_items": readings}, ensure_ascii=False)}],
    }]
    package = {"pages": pages, "evidence": build_ocr_evidence(pages)}
    crop = {"group_id": "view-a", "page_number": 1, "crop_bbox": box(200, 400, 1000, 1000),
            "crop_dimensions": {"width": 400, "height": 300}}
    items = _response_items(package, crop, {"scale_x": 2, "scale_y": 2}, box(100, 200, 500, 500), [])
    assert [item["text"] for item in items] == ["מדף פנימי", "30 mm", "30 mm", "22"]
    assert [item["bbox"] for item in items] == [
        box(140, 245, 220, 275), box(260, 290, 300, 320), box(260, 380, 300, 410), {},
    ]
    assert items[-1]["coordinate_basis"] == "view_only"


def test_local_ocr_preserves_all_readings_and_labels_in_crop_margin():
    entries = [{"text": str(i), "category": "dimension"} for i in range(180)]
    entries.append({"text": "margin note", "bbox": box(1, 1, 9, 9), "category": "text"})
    crop = {"group_id": "v", "page_number": 1, "crop_bbox": box(0, 0, 100, 100),
            "crop_dimensions": {"width": 100, "height": 100}}
    package = {"pages": [{}], "evidence": {"text_blocks": [], "literal_items": entries}}
    items = _response_items(package, crop, {"scale_x": 1, "scale_y": 1}, box(10, 10, 90, 90), [])
    assert len(items) == len(entries)
    assert items[-1]["location_in_crop"] == "crop_margin"


def test_ocr_revisits_opaque_technical_view_without_resending_good_neighbor_or_render():
    views = [group("a", box(0, 0, 100, 100)), group("b", box(140, 0, 240, 100)),
             group("photo", box(300, 0, 400, 100), "presentation_render")]
    ocr = {"pages": [{"page_number": 1, "images": [box(0, 0, 100, 100), box(300, 0, 400, 100)]}]}
    sources = [fact("note", "Drawer", box(145, 10, 180, 30)), fact("dim", "27", box(200, 40, 215, 60))]
    assert [x["group_id"] for x in views_requiring_ocr(views, [], ocr, sources)] == ["a"]


def test_annotation_scope_is_independent_of_membership_and_survives_estimation_handoff():
    a = group("left", box(0, 0, 100, 200))
    b = group("right", box(300, 0, 400, 200))
    explicit = group("note", box(420, 0, 680, 100), "text_notes", "document_context")
    administrative = group("title", box(510, 500, 720, 560), "title_block", "document_context")
    sources = [
        fact("sf1", "Apply clear coating", box(420, 10, 640, 30)),
        fact("sf2", "Studio project issue date", box(520, 502, 610, 520)),
        fact("sf3", "Mount shelves via concealed supports", box(430, 150, 730, 165)),
    ]
    views = [a, b, explicit, administrative]
    registry = {"objects": [{"object_id": "left-obj", "visual_group_ids": ["left"]},
                            {"object_id": "right-obj", "visual_group_ids": ["right"]}]}
    annotations = annotation_regions(views, sources)
    assert [x["annotation_id"] for x in annotations] == ["note", "title", "ocr-note-sf3"]
    assignments = [
        {"annotation_id": "note", "view_ids": ["right"], "reason": "leader to right unit", "disposition": "applies"},
        {"annotation_id": "ocr-note-sf3", "view_ids": ["foreign"], "reason": "wrong page", "disposition": "applies"},
    ]
    bindings = bind_sheet_annotations(annotations, assignments, registry, views)
    assert [x["object_ids"] for x in bindings] == [["right-obj"], [], []]
    assert bindings[1]["reason"] == "administrative_sheet_context"
    assert bindings[2]["reason"] == "multiple_objects_without_supported_scope"
    combined = {"objects": [{"object_id": "one", "visual_group_ids": ["left", "right"]}]}
    assert bind_sheet_annotations(annotations, [], combined, views)[2]["object_ids"] == ["one"]

    package = {"evidence": {"text_blocks": sources, "drawing_text": {
        "annotation_bindings": bindings, "view_ocr": [{
            **fact("sf4", "Preserve this internal label", box(350, 55, 380, 65)),
            "object_ids": ["right-obj"], "visual_group_id": "right", "category": "text",
        }],
    }}}
    frozen = [build_estimation_input(
        run={"run_id": "rfq", "company_id": "c"}, detected_object={"object_id": oid, "evidence_pages": "1"},
        ocr_event_id="receipt", ocr_package=package, versions={},
        evidence_artifacts=[EvidenceArtifact("storage://rfq-estimation-evidence/page", 1, "page")],
    ) for oid in ("left-obj", "right-obj")]
    ledger = source_ledger([{"input_payload": item} for item in frozen], ["left-obj", "right-obj"])
    assert not ledger["left-obj"]
    assert list(ledger["right-obj"].values()) == ["Apply clear coating", "Preserve this internal label"]
    assert frozen[1]["evidence"]["ocr_literal_items"][0]["visual_group_id"] == "right"


def test_ordinary_runtime_keeps_annotation_instruction_and_removes_sample_citations():
    prepared = primary_request({
        "messages": [{"content": [{"type": "text", "text": 'Some [SF00007] "note"'}]}],
        "system": [{"type": "text", "text": "obsolete prompt"}],
        "output_config": {"format": {"schema": {"properties": {"annotation_assignments": {}}}}},
    })
    assert ANNOTATION_MEMBERSHIP_INSTRUCTION in prepared["system"][0]["text"]
    assert "SF00202" not in prepared["system"][0]["text"]
    assert 'SF00007="note"' in prepared["messages"][0]["content"][0]["text"]
