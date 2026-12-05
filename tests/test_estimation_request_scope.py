"""Source completeness and bounded scheduling, including multi-page inputs."""
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Lock
import time

from jsonschema import ValidationError, validate
import pytest

from tools.probe_estimation_v8_3 import classify_islands, provider_request, route_estimation_request
from tools.estimation_understanding_contract import response_schema
from use_cases.estimation_requirements import MAX_REQUIREMENTS


def test_release_sonnet_route_matches_benchmark_and_preserves_explicit_haiku_front():
    content = [{"type": "text", "text": "Unchanged drawing evidence"}]
    original = provider_request("Source understanding", content, max_tokens=9000)
    request = route_estimation_request(original)
    assert request == {"model": "claude-sonnet-5-5", "max_tokens": 13096,
                       "thinking": {"type": "adaptive"}, "output_config": {"effort": "medium"},
                       "system": "Source understanding", "messages": [{"role": "user", "content": content}]}
    assert original["model"] == "claude-sonnet-4-6" and original["max_tokens"] == 9000
    assert route_estimation_request(request) is request
    front = route_estimation_request(provider_request("Marked front", content, model="claude-haiku-5-5", max_tokens=2500))
    assert front["model"] == "claude-haiku-5-5"
    assert front["max_tokens"] == 2500
    assert front["thinking"] == {"type": "disabled"}
    assert route_estimation_request(provider_request("Short review", content, max_tokens=600))["max_tokens"] == 8192


def source_case(objects, views_per_object):
    views, images, inputs, detection = {}, {}, [], {"objects": [], "unit_context": {"effective_unit": "cm"}}
    for index in range(objects):
        oid = f"object-{index:03d}"
        owned = []
        for page in range(views_per_object):
            vid = f"{oid}-view-{page:03d}"
            views[vid] = {"object_id": oid, "page": page + 1, "view_id": vid}
            images[vid] = [{"type": "text", "text": f"{vid}: owned source image"}]
            owned.append(vid)
        detection["objects"].append({"object_id": oid, "islands": owned})
        inputs.append({"input_payload": {"object": {"object_id": oid}, "evidence": {"ocr_blocks": [
            {"block_ref": f"ocr:{oid}", "text": f"Immutable manufacturing source for {oid}"}]}}})
    return views, images, inputs, detection


def empty_understanding():
    return {"name": "Cabinet", "description": "A source object", "characteristics": [],
            "source_requirements": [], "worktop_cutouts": [], "finish_surfaces": [], "wood_grain": []}


def test_twelve_independent_objects_keep_every_view_and_source_without_a_giant_packet():
    views, images, inputs, detection = source_case(12, 2)
    packets, lock = [], Lock()
    active = peak = 0

    def invoke(stage, request, bind):
        nonlocal active, peak
        context = json.loads(request["messages"][0]["content"][0]["text"])
        with lock:
            active += 1
            peak = max(peak, active)
            packets.append((stage, context))
        try:
            time.sleep(.005)  # Expose concurrent scheduling, not a runtime timer.
            assert len(context["objects"]) == 1
            oid, vids = next(iter(context["objects"].items()))
            assert context["detection"]["objects"] == [next(row for row in detection["objects"] if row["object_id"] == oid)]
            assert context["manufacturing_sources"][oid]["source_text"] == {f"ocr:{oid}": f"Immutable manufacturing source for {oid}"}
            assert "material_notes" not in context
            assert len(request["messages"][0]["content"]) == 1 + len(vids)
            body = {"islands": {vid: "Front elevation" for vid in vids}, "understanding": {oid: empty_understanding()}}
            validate(body, request["output_config"]["format"]["schema"])
            return bind(body)
        finally:
            with lock:
                active -= 1

    # Same pool shape as run_initial: no extra worker pool for the object packets.
    with ThreadPoolExecutor(max_workers=3) as pool:
        result = pool.submit(classify_islands, invoke, views, images, detection,
                             include_worktop_cutouts=True, inputs=inputs, executor=pool).result(timeout=5)
    assert 1 < peak <= 3
    assert len(packets) == 12 and len({stage for stage, _ in packets}) == 12
    assert result["islands"].keys() == views.keys()
    assert len(result["understanding"]) == 12


def test_one_object_with_fifteen_linked_pages_is_never_split_or_truncated():
    views, images, inputs, detection = source_case(1, 15)
    calls = []

    def invoke(stage, request, bind):
        context = json.loads(request["messages"][0]["content"][0]["text"])
        calls.append(context)
        assert set(next(iter(context["objects"].values()))) == views.keys()
        assert len(request["messages"][0]["content"]) == 16
        return bind({"islands": {vid: "Front elevation" for vid in views},
                     "understanding": {"object-000": empty_understanding()}})

    result = classify_islands(invoke, views, images, detection, include_worktop_cutouts=True, inputs=inputs)
    assert len(calls) == 1 and len(result["islands"]) == 15


def wire(refs):
    return response_schema({"front": {}}, {"one": ["front"]}, {"Front elevation"},
                           {"tabletop"}, 24, finishes=True, source_refs={"one": refs})


def requirement(ref):
    return {"kind": "material", "scope": "all_matching_parts", "polarity": "required",
            "roles": ["tabletop"], "source_ref": ref, "quote": "בוצ'ר", "value": "Butcher block",
            "quantity": None, "thickness_mm": None}


@pytest.mark.parametrize("ref", ["view-001", "image:front", "another-object-ocr"])
def test_understanding_cannot_generate_non_ocr_or_foreign_requirement_refs(ref):
    body = {"islands": {"front": "Front elevation"}, "understanding": {"one": empty_understanding()}}
    body["understanding"]["one"]["source_requirements"] = [requirement("ocr:one")]
    validate(body, wire(["ocr:one"]))
    body["understanding"]["one"]["source_requirements"][0]["source_ref"] = ref
    with pytest.raises(ValidationError):
        validate(body, wire(["ocr:one"]))


@pytest.mark.parametrize("count", [MAX_REQUIREMENTS - 1, MAX_REQUIREMENTS, MAX_REQUIREMENTS + 1])
def test_ocr_ref_scoping_keeps_the_existing_requirement_cardinality_contract(count):
    body = {"islands": {"front": "Front elevation"}, "understanding": {"one": empty_understanding()}}
    body["understanding"]["one"]["source_requirements"] = [requirement("ocr:one") for _ in range(count)]
    if count > MAX_REQUIREMENTS:
        with pytest.raises(ValidationError):
            validate(body, wire(["ocr:one"]))
    else:
        validate(body, wire(["ocr:one"]))


def test_no_ocr_source_means_no_fabricated_ocr_requirement():
    body = {"islands": {"front": "Front elevation"}, "understanding": {"one": empty_understanding()}}
    validate(body, wire([]))
    body["understanding"]["one"]["source_requirements"] = [requirement("imagined")]
    with pytest.raises(ValidationError):
        validate(body, wire([]))


def test_component_binding_keeps_twelve_objects_independent_with_three_requests_at_most():
    from tools.estimation_document_components import resolve
    views, images, _, _ = source_case(12, 1)
    inventory = {'objects': {}, 'sheets': [{'views': []}]}
    analyze = {'understanding': {}, 'islands': {}}
    geometry = {'objects': {}}
    for vid, view in views.items():
        oid = view['object_id']
        view.update(width=1000, height=1000, bbox_normalized=[0,0,1,1], candidates=[])
        inventory['objects'][oid] = {'source_review_findings': [{'role': 'fixed_open_shelf', 'source': {
            'view_id': vid, 'page': view['page'], 'bbox_normalized': [.1,.2,.9,.22]}}]}
        inventory['sheets'][0]['views'].append({'id': vid, 'type': 'Front elevation'})
        analyze['islands'][vid] = 'Front elevation'
        analyze['understanding'][oid] = {'source_requirements': [{'kind': 'material', 'roles': ['fixed_open_shelf'],
                                                                'polarity': 'required', 'scope': 'all_matching_parts'}]}
        geometry['objects'][oid] = {'printed_dimensions': {}}
    lock, calls = Lock(), []
    active = peak = 0
    def invoke(stage, params, bind):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
            calls.append(stage)
        try:
            context = params['messages'][0]['content'][0]
            assert len(context['source_text']) == 1
            oid = next(iter(context['source_text']))
            assert {row['object_id'] for row in context['observations'].values()} == {oid}
            vid = next(vid for vid, view in views.items() if view['object_id'] == oid)
            ident = next(iter(context['observations']))
            note = lambda axis, n: {'axis': axis, 'source_ref': 'image:' + vid, 'quote': f'{n} cm',
                                    'number': n, 'unit': 'cm', 'bbox_crop_1000': [10,10,100,30]}
            time.sleep(.005)
            return bind({'components': [{'object_id': oid, 'role': 'fixed_open_shelf', 'surfaces': [{
                'observation_ids': [ident], 'physical_source': {'view_id': vid, 'bbox_crop_1000': [100,200,900,220]},
                'dimension_notes': [note('length', 190), note('width', 20)]}]}]})
        finally:
            with lock:
                active -= 1
    result = resolve(invoke, [], analyze, inventory, views, images, geometry,
                     lambda system, content, **kw: {'output_config': {}, 'messages': [{'content': content}]}, lambda obj: obj)
    assert 1 < peak <= 3 and len(calls) == len(set(calls)) == 12
    assert len(result['components']) == 12 and len(result['audit']['objects']) == 12
    assert not result['audit']['remaining_issues'] and result['audit']['corrective_calls'] == 0
