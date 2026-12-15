from copy import deepcopy
import pytest
from jsonschema import validate,ValidationError
from agents.anthropic_adapter import strip_schema_for_claude
from tools.estimation_understanding_contract import response_schema,canonical_projection


def contract():
    return response_schema({"front":{},"plan":{}},{"one":[],"two":[]},
        {"Front elevation","Top view","Axonometric view"},{"tabletop","door_front"},24,finishes=True)


def body():
    obj={"name":"Cabinet","description":"One physical item","characteristics":[],
         "source_requirements":[],"wall_hung_casework":[],"worktop_cutouts":[],"finish_surfaces":[],"wood_grain":[]}
    return {"islands":{"front":"Front elevation","plan":"Top view"},"understanding":{"one":deepcopy(obj),"two":deepcopy(obj)}}


def test_wire_schema_requires_every_exact_object_and_view_identity():
    validate(body(),strip_schema_for_claude(contract()))
    for missing in ("one","two"):
        data=body();data['understanding'].pop(missing)
        with pytest.raises(ValidationError):validate(data,strip_schema_for_claude(contract()))
    data=body();data['islands'].pop('plan')
    with pytest.raises(ValidationError):validate(data,strip_schema_for_claude(contract()))


def test_wire_enum_blocks_projection_alias_but_legacy_normalizer_accepts_unambiguous_short_form():
    data=body();data['islands']['front']='Axonometric'
    with pytest.raises(ValidationError):validate(data,strip_schema_for_claude(contract()))
    data['islands']['front']=canonical_projection(data['islands']['front'],{'Axonometric view'})
    validate(data,strip_schema_for_claude(contract()))
    with pytest.raises(ValueError):canonical_projection('unknown perspective',{'Axonometric view'})


def test_wire_cannot_create_a_new_commercial_object_for_a_component():
    data=body();data['understanding']['one-worktop']=data['understanding'].pop('one')
    with pytest.raises(ValidationError):validate(data,strip_schema_for_claude(contract()))


def test_estimation_keeps_known_projection_and_reports_incomplete_local_reply():
    import json

    from tools.probe_estimation_v8_3 import classify_islands

    views = {"front": {"object_id": "one"}, "plan": {"object_id": "one"}, "end": {"object_id": "two"}}
    detection = {"objects": [{"object_id": "one", "islands": [
        {"island_id": "front", "detection_view_kind": "elevation"},
        {"island_id": "plan", "detection_view_kind": "plan_view"},
    ]}]}

    def invoke(stage, request, bind):
        context = json.loads(request["messages"][0]["content"][0]["text"])
        assert context["detection"]["objects"][0]["islands"][1]["detection_view_kind"] == "plan_view"
        return bind({"islands": {"end": "Side view"},
                     "understanding": {"one": body()["understanding"]["one"]}})

    result = classify_islands(invoke, views, {}, detection)
    assert result["islands"] == {"front": "Other", "plan": "Top view", "end": "Side view"}
    assert result["understanding_issues"] == {
        "one": [{"reason": "projection_unresolved", "view_id": "front"}],
        "two": [{"reason": "object_understanding_unresolved"}],
    }
    assert result["understanding"]["one"]["name"] == "Cabinet"
    assert result["understanding"]["two"]["source_requirements"] == []


def test_missing_elevation_does_not_abort_native_planning_for_its_object():
    from tools.probe_estimation_v8_native_blocks import orthographic_blocks

    result = orthographic_blocks(views={"view-1": {}}, projections={"view-1": "Other"},
                                 faces=[], detection={"objects": []})

    assert result == {"elevation_ids": [], "blocks": [], "object_parts": []}


def test_island_map_normalizes_only_known_source_refs_in_the_object_ledger():
    from tools.estimation_casework_geometry import cabinet_specification_depth
    from tools.probe_estimation_v8_3 import classify_islands

    depth_note = "Cabinet depth 20 cm including doors"
    wood_note = "Door fronts: solid oak, 20 mm."
    depth_ref, wood_ref = "ocr:page:p1:b01", "ocr:page:p1:b02"
    foreign_ref = "ocr:page:p1:b03"
    views = {"front": {"object_id": "one"}, "side": {"object_id": "two"}}
    detection = {"objects": [{"object_id": "one", "islands": [], "source_fact_mapping": {
        "SF00001": depth_ref, "SF00002": wood_ref, "SF00003": foreign_ref,
    }}]}
    notes_by_object = {"one": [(depth_ref, depth_note), (wood_ref, wood_note)],
                       "two": [(foreign_ref, "Cabinet depth 50 cm")]}
    inputs = [{"input_payload": {"object": {"object_id": oid}, "evidence": {"ocr_blocks": [
        {"block_ref": ref, "text": text} for ref, text in notes
    ]}}} for oid, notes in notes_by_object.items()]
    dimension = {"kind": "dimension", "scope": "all_cabinets", "polarity": "required",
                 "roles": ["carcass_side"], "source_ref": "SF00001", "quote": depth_note,
                 "value": "200 mm", "quantity": None, "thickness_mm": None}

    def invoke(stage, request, bind):
        return bind({"islands": {"front": "Front elevation", "side": "Side view"}, "understanding": {
            "one": {
                "source_requirements": [dimension, {**dimension, "source_ref": depth_ref},
                    {**dimension, "source_ref": "SF00003", "quote": "Cabinet depth 50 cm"},
                    {**dimension, "quote": "Cabinet depth 90 cm"}],
                "wood_grain": [{"role": "door_front", "view_id": "front", "material": "solid_wood",
                                "source_ref": "SF00002", "source_quote": wood_note}],
            },
            "two": {"source_requirements": []},
        }})

    result = classify_islands(invoke, views, {}, detection, include_worktop_cutouts=True, inputs=inputs)
    obj = result["understanding"]["one"]
    requirement, = obj["source_requirements"]
    assert requirement["source_ref"] == depth_ref
    assert cabinet_specification_depth([requirement], {1})["value_mm"] == 200
    assert len(obj["requirement_audit"]["rejected"]) == 2
    assert obj["wood_grain"][0]["solid_wood_note"]["ref"] == wood_ref
