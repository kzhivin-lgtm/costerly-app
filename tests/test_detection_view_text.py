from copy import deepcopy
import json

import pytest

from agents.detection_ordinary_membership import (
    batch_request,
    improve_local_crops,
    normalize_local_membership_hypotheses,
    primary_request,
)
from agents.detection_view_text import (
    ANNOTATION_MEMBERSHIP_INSTRUCTION,
    annotation_regions,
    bind_sheet_annotations,
    classify_page_readings,
    format_supplemental_membership,
    summarize_page_annotation_receipts,
)
from agents.ocr_adapter import build_ocr_evidence
from agents.ocr_contract import OCR_PROFILE_ANNOTATED_PAGE, build_mistral_ocr_request
from agents.schemas.detection_registry_schema import compile_detection_v5_semantic_facts
from use_cases.estimation_evidence import EvidenceArtifact, build_estimation_input
from use_cases.estimation_requirements import source_ledger


def box(x1, y1, x2, y2):
    return dict(top_left_x=x1, top_left_y=y1, bottom_right_x=x2, bottom_right_y=y2)


def test_review_on_page_without_ocr_keeps_original_crops(monkeypatch):
    request = {"messages": [{"content": [{"type": "image", "source": {"data": "existing-crop"}}]}]}
    ocr = {"pages": [{"page_number": 1, "dimensions": {"width": 100, "height": 100}}]}

    def unexpected_render(*_args, **_kwargs):
        raise AssertionError("This page has no OCR frame to re-render from")

    monkeypatch.setattr("agents.detection_ordinary_membership.render_detection_pdf_view_crops", unexpected_render)
    improve_local_crops(request, b"original PDF", ocr, {}, 2)
    assert request["messages"][0]["content"][0]["source"]["data"] == "existing-crop"


@pytest.mark.parametrize('references', [
    ['registry_view:V7-001', 'V7-002:registry_view'],
    ['V7-001', 'V7-002'],
])
def test_local_membership_resolves_view_references_before_validation(references):
    aliases = {"discovery-a": "V7-001", "discovery-b": "V7-002"}
    hypothesis = {
        "group_ids": ["V7-001", "V7-002"],
        "evidence": [{
            "evidence_type": "matching_topology", "strength": "standard",
            "observation": "Both drawings show a notched tall end panel and four doors beneath the counter.",
            "source_fact_ids": references.copy(),
        }],
    }
    marked = {"V7-001"}
    repaired, = normalize_local_membership_hypotheses([hypothesis], marked, aliases)
    assert repaired["group_ids"] == ["discovery-a", "discovery-b"]
    sources = [{"fact_id": f"registry_view:{view}"} for view in aliases]
    groups = [{"group_id": view, "evidence_class": "object_evidence"} for view in ("view-001", "view-002")]
    pair = {"group_id_a": "view-001", "group_id_b": "view-002"}
    accepted, ledger = compile_detection_v5_semantic_facts(
        [{**pair, **repaired["evidence"][0]}], visual_groups=groups, source_facts=sources,
    )
    assert ledger["rejected"] == []
    assert accepted[0]["source_fact_ids"] == ["registry_view:discovery-a", "registry_view:discovery-b"]
    assert normalize_local_membership_hypotheses([hypothesis], {"V7-003"}, aliases) == []

    hypothesis["evidence"][0]["source_fact_ids"][1] = "registry_view:V7-999"
    assert normalize_local_membership_hypotheses([hypothesis], marked, aliases) == []


def _batch_reference_inventory(source_count, page_count):
    from agents.anthropic_adapter import DETECTION_V5_MEMBERSHIP_JSON_SCHEMA

    schema = deepcopy(DETECTION_V5_MEMBERSHIP_JSON_SCHEMA)
    views = {f'V7-{index:03d}': ((index - 1) % page_count + 1, 'front_elevation')
             for index in range(1, max(2, page_count) + 1)}
    sources = {f'SF{index:05d}' for index in range(1, source_count + 1)}
    fields = schema['properties']['object_hypotheses']['items']['properties']
    fields['group_ids']['items']['enum'] = sorted(views)
    fields['evidence']['items']['properties']['source_fact_ids']['items']['enum'] = sorted(
        sources | views.keys() | {f'registry_view:{view}' for view in views}
    )
    request = {
        'messages': [{'content': [{'type': 'text', 'text': '\n'.join(
            f'{view}|P{page}|K={role}|D=cabinet|SRC=registry_view:{view}'
            for view, (page, role) in views.items()
        )}]}],
        'system': [], 'output_config': {'format': {'type': 'json_schema', 'schema': schema}},
    }
    return request, views, sources


@pytest.mark.parametrize('source_count', [95, 102, 1000])
@pytest.mark.parametrize('page_count', [1, 15])
@pytest.mark.parametrize('has_render_contract', [False, True])
def test_batch_membership_reuses_parent_reference_contract(source_count, page_count, has_render_contract):
    from jsonschema import ValidationError, validate

    request, views, sources = _batch_reference_inventory(source_count, page_count)
    if not has_render_contract:
        parent = request['output_config']['format']['schema']
        del parent['properties']['presentation_render_decisions']
        parent['required'].remove('presentation_render_decisions')
    before = deepcopy(request)
    prepared = batch_request(request, set(range(1, page_count + 1)), views)
    assert ('presentation_render_decisions' in prepared['output_config']['format']['schema']['properties']) == has_render_contract
    fields = prepared['output_config']['format']['schema']['properties']['same_page_witnesses']['items']['properties']
    assert set(fields['view_ids']['items']['enum']) == set(views)
    assert set(fields['source_fact_ids']['items']['enum']) == (
        sources | views.keys() | {f'registry_view:{view}' for view in views}
    )
    witness = dict(view_ids=['V7-001', 'V7-002'], topology='Matching cabinet return',
                   geometry='', source_fact_ids=['SF00086', f'SF{source_count:05d}'])
    contract = prepared['output_config']['format']['schema']['properties']['same_page_witnesses']['items']
    validate(witness, contract)
    validate({**witness, 'source_fact_ids': ['registry_view:V7-001', 'registry_view:V7-002']}, contract)
    for field, value in [('view_ids', ['V7-001 SF00086']),
                         ('source_fact_ids', ['V7-001 SF00086']),
                         ('source_fact_ids', ['SF99999'])]:
        with pytest.raises(ValidationError):
            validate({**witness, field: value}, contract)
    assert request == before
    fields['source_fact_ids']['items']['enum'].append('extra-test-source')
    assert 'extra-test-source' not in fields['view_ids']['items']['enum']
    assert request == before


@pytest.mark.parametrize('field', ['group_ids', 'source_fact_ids'])
def test_batch_membership_does_not_fall_back_to_free_text_without_parent_contract(field):
    request, views, _ = _batch_reference_inventory(102, 1)
    props = request['output_config']['format']['schema']['properties']['object_hypotheses']['items']['properties']
    target = props['group_ids'] if field == 'group_ids' else props['evidence']['items']['properties']['source_fact_ids']
    target['items'].pop('enum')
    with pytest.raises(ValueError, match='issued reference'):
        batch_request(request, {1}, views)


def fact(identifier, text, bbox):
    return dict(fact_id=identifier, page_number=1, kind="text", source="text", text=text, bbox=bbox)


def group(identifier, bbox, kind="section", evidence_class="object_evidence"):
    return dict(group_id=identifier, page_number=1, evidence_class=evidence_class,
                representation_kind=kind, bbox=bbox)


def test_page_ocr_adds_annotations_without_suppressing_outside_text():
    arguments = dict(model="mistral", document_url="data:image/jpeg;base64,abc")
    baseline = build_mistral_ocr_request(**arguments)
    annotated = build_mistral_ocr_request(**arguments, profile=OCR_PROFILE_ANNOTATED_PAGE)
    assert "bbox_annotation_format" not in baseline
    assert "literal_items" in annotated["bbox_annotation_format"]["json_schema"]["schema"]["properties"]
    assert {key: annotated[key] for key in baseline} == baseline


def test_page_ocr_preserves_annotations_and_ordinary_text_in_one_coordinate_frame():
    readings = [
        {"text": "מדף פנימי", "category": "text", "bbox_1000": dict(x1=100, y1=150, x2=300, y2=250)},
        {"text": "30 mm", "category": "dimension", "bbox_1000": dict(x1=400, y1=300, x2=500, y2=400)},
        {"text": "30 mm", "category": "dimension", "bbox_1000": dict(x1=400, y1=600, x2=500, y2=700)},
    ]
    pages = [{
        "page_number": 1, "dimensions": {"width": 800, "height": 600},
        "blocks": [{"type": "text", "content": "Top view", **box(10, 20, 70, 35)}],
        "images": [
            {"id": "drawing", **box(0, 100, 800, 600),
             "image_annotation": json.dumps({"literal_items": readings}, ensure_ascii=False)},
            {"id": "missing"},
            {"id": "empty", "image_annotation": '{"literal_items":[]}'},
            {"id": "invalid", "image_annotation": "bad"},
        ],
    }]
    from agents.anthropic_adapter import build_detection_page_evidence_inventory

    evidence = build_ocr_evidence(pages)
    facts = build_detection_page_evidence_inventory({"evidence": evidence})
    items = classify_page_readings([group("view-a", box(30, 100, 750, 590))], [], facts)
    assert [item["text"] for item in items] == ["Top view", "מדף פנימי", "30 mm", "30 mm"]
    assert [item["bbox"] for item in items[1:]] == [
        box(80, 175, 240, 225), box(320, 250, 400, 300), box(320, 400, 400, 450),
    ]
    assert [item["location"] for item in items] == ["outside_views", "inside_view", "inside_view", "inside_view"]
    handoff = format_supplemental_membership(items, [], aliases={"view-a": "V7-001"})
    assert 'P1 [SF00001] text "Top view"' in handoff
    assert 'V7-001 [SF00002] literal:text "מדף פנימי"' in handoff
    receipts = summarize_page_annotation_receipts({"pages": pages})
    assert [x["state"] for x in receipts["pages"][0]["images"]] == [
        "returned_readings", "missing_annotation", "empty_annotation", "invalid_annotation",
    ]


def test_membership_preserves_all_rows_and_full_literals():
    readings = [fact(str(i), f"Mark {i} " + "evidence " * 100, box(120, 45, 135, 60)) for i in range(180)]
    rows = classify_page_readings([group("v", box(10, 10, 90, 90))], [], readings)
    handoff = format_supplemental_membership(rows, [])
    assert len(rows) == len(readings)
    assert all(row["location"] == "outside_views" for row in rows)
    assert len(handoff) > 16000
    assert all(f'[{r["fact_id"]}] text "{r["text"].strip()}"' in handoff for r in rows)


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


def test_old_view_ocr_receipt_keeps_source_ordinals_in_new_registry():
    from agents.anthropic_adapter import build_detection_page_evidence_inventory

    package = {"evidence": {
        "text_blocks": [fact("before", "Original caption", box(10, 10, 80, 20))],
        "drawing_text": {"view_ocr": [{
            "fact_id": "SF00002", "kind": "literal:text", "text": "Older note",
            "page_number": 1, "bbox": box(25, 50, 80, 60), "source": "mistral_view_ocr",
        }]},
    }}
    assert [(row["fact_id"], row["text"]) for row in build_detection_page_evidence_inventory(package)] == [
        ("SF00001", "Original caption"), ("SF00002", "Older note"),
    ]


def test_membership_uses_code_issued_view_ids_and_derives_visual_strength():
    from agents.anthropic_adapter import derive_membership_visual_strength, restore_detection_membership_view_ids
    from agents.schemas.detection_registry_schema import compile_detection_v5_semantic_facts

    proposal = {"object_hypotheses": [{"group_ids": ["V7-001", "V7-002"], "evidence": [{
        "evidence_type": "matching_topology", "strength": "single_object_sheet",
        "observation": "Both projections show a cabinet with a recessed pair of doors at the left end.",
        "source_fact_ids": ["V7-001:registry_view", "V7-002"],
    }]}]}
    normalized = restore_detection_membership_view_ids(proposal, {"left": "V7-001", "right": "V7-002"})
    assert derive_membership_visual_strength(normalized)[0]["to"] == "standard"
    hypothesis = normalized["object_hypotheses"][0]
    visual_fact = {
        **hypothesis["evidence"][0],
        "group_id_a": hypothesis["group_ids"][0],
        "group_id_b": hypothesis["group_ids"][1],
    }
    groups = [group("left", box(0, 0, 100, 100)), group("right", box(200, 0, 300, 100))]
    sources = [{"fact_id": "registry_view:left"}, {"fact_id": "registry_view:right"}]
    accepted, audit = compile_detection_v5_semantic_facts([visual_fact], visual_groups=groups, source_facts=sources)
    assert accepted[0]["source_fact_ids"] == ["registry_view:left", "registry_view:right"]
    assert audit["source_id_normalizations"][0]["original_source_fact_id"] == "right"
    wrong_case = {**visual_fact, "source_fact_ids": ["registry_view:left", "V7-999:registry_view"]}
    rejected, audit = compile_detection_v5_semantic_facts([wrong_case], visual_groups=groups, source_facts=sources)
    assert not rejected
    assert audit["rejected"][0]["reason"] == "unknown_source_fact"


@pytest.mark.parametrize("legacy", [False, True], ids=["current", "saved_legacy_package"])
def test_unlocated_ocr_keeps_parent_context_without_dimension_or_identity_proof(legacy):
    from agents.anthropic_adapter import (
        build_detection_dimension_candidates, build_detection_page_evidence_inventory,
        build_detection_view_evidence_packages,
    )
    from use_cases.cycle_facts.registry import build_registry

    first, second = group("A", box(0, 0, 100, 100)), group("B", box(110, 0, 200, 100))
    images = []
    for image_id, frame, value, glyph in [
        ("facade", first["bbox"], "99", dict(x1=9600, y1=9600, x2=9630, y2=9620)),
        ("section", second["bbox"], "99", dict(x1=300, y1=400, x2=350, y2=450)),
        ("shared", box(0, 0, 200, 100), "H=60", None),
        ("sheet", {}, "unplaced note", None),
    ]:
        images.append({"id": image_id, **frame, "image_annotation": {"literal_items": [
            {"text": value, "category": "text", "bbox_1000": glyph}
        ]}})
    evidence = build_ocr_evidence([{"page_number": 1, "images": images}])
    unlocated = [i for i in evidence["literal_items"] if i["coordinate_basis"] == "unlocalized"]
    assert len(unlocated) == 3 and all(i["bbox"] is None for i in unlocated)
    if legacy:
        for item in unlocated:
            item.update(coordinate_basis="source_image_bbox_legacy", bbox=item["source_image_bbox"])
        evidence["declared_dimension_literals"][0]["source_bbox"] = box(0, 0, 200, 100)
    package = {"evidence": evidence}
    facts = build_detection_page_evidence_inventory(package)
    readings = classify_page_readings([first, second], [], facts)
    coarse = {r["source_image_id"]: r for r in readings if r.get("coordinate_basis") == "unlocalized"}
    assert coarse["facade"]["visual_group_id"] == "A"
    assert coarse["shared"]["location"] == "image_context" and coarse["shared"]["visual_group_id"] is None
    assert coarse["sheet"]["location"] == "page_context" and coarse["sheet"]["visual_group_id"] is None
    assert all(not r["bbox"] for r in coarse.values())
    assert "A image=facade (context only" in format_supplemental_membership(readings, [])
    candidates = build_detection_dimension_candidates(package)
    assert next(c for c in candidates if c["value"] == "99")["bbox"] == box(137, 40, 142, 45)
    packages = build_detection_view_evidence_packages(
        visual_groups=[first, second], group_bboxes={"A": first["bbox"], "B": second["bbox"]}, source_facts=facts,
    )
    assert packages[0]["source_facts"] == []
    assert [f["text"] for f in packages[1]["source_facts"]] == ["99"]
    semantic, audit = compile_detection_v5_semantic_facts([{
        "group_id_a": "A", "group_id_b": "B", "evidence_type": "explicit_document_relation",
        "strength": "direct", "observation": "Both drawings reference the same identifier.",
        "source_fact_ids": [coarse["facade"]["fact_id"]],
    }], visual_groups=[first, second], source_facts=facts)
    assert semantic == [] and audit["rejected"]
    snapshot = build_registry(company_id="1", run_id="demo", source_sha256="a" * 64, audit={
        "view_evidence_packages": packages, "drawing_text": {"page_readings": readings},
    })
    observation = next(o for o in snapshot["observations"] if o["id"] == coarse["facade"]["fact_id"])
    assert observation["source_image_bbox"] == first["bbox"] and observation["context_view_id"] == "A"
    assert observation["view_ids"] == [] and not snapshot["measurements"]
