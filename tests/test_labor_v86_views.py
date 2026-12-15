from copy import deepcopy

import pytest
from jsonschema import ValidationError, validate

from tools.estimation_view_roles import planning_views
from tools.probe_estimation_v8_3 import PROJECTIONS
from use_cases.estimation_requirements import _general_front_stock


def scene(projection="Room plan"):
    pair = dict(group_id_a="outside", group_id_b="inside")
    source = dict(object_id="o", islands=[
        dict(island_id="outside", detection_view_kind="front_elevation"),
        dict(island_id="inside", detection_view_kind="plan_view")],
        accepted_observations=[dict(pair, evidence_type="matching_topology",
                                    observation="Two elevations of one cabinet, exterior and interior layout.")],
        dimension_correspondences=[dict(pair, evidence_facts=[
            dict(evidence_type="dimension_equality", source_fact_ids=[i]) for i in ("d1","d2")])])
    views = {v: dict(object_id="o", candidates=[
        dict(id=str(i), source="raster_cell", bbox=[150*i,0,150*i+145,500]) for i in range(2)])
             for v in ("outside", "inside")}
    faces = [dict(view_id=v, candidate_id=str(i), role=role)
             for v, role in (("outside", "hinged_door"), ("inside", "drawer")) for i in range(2)]
    result = dict(islands={"outside":"Front elevation", "inside":projection})
    return views, result, faces, {"objects":[source]}


@pytest.mark.parametrize("projection", sorted(PROJECTIONS))
def test_content_never_rewrites_measurement_projection(projection):
    from tools.probe_estimation_v8_native_blocks import wardrobe_layout
    views, result, faces, detection = scene(projection)
    original = deepcopy(result["islands"])
    routed = planning_views(views, result, faces, detection)
    assert result["islands"] == original
    assert result["view_content"] == {"outside":"Exterior", "inside":"Interior"}
    main, drawers = wardrobe_layout(detection["objects"][0], views, routed, faces, {"name":"Wardrobe"})
    assert main == "outside" and len(drawers) == 2
    assert all(r["view_id"]=="inside" for r in drawers)
    if projection not in ("Front elevation","Other"):
        assert result["understanding_issues"]["o"][0]["reason"] == "projection_conflict"


@pytest.mark.parametrize("case", ["room","other_product","single_span","duplicate","no_topology",
                                  "foreign_contour","no_drawer","cad","context"])
def test_ambiguous_views_cannot_override_a_plan(case):
    views, result, faces, detection = scene()
    obj = detection["objects"][0]
    evidence = obj["dimension_correspondences"][0]["evidence_facts"]
    if case == "room":
        obj["islands"][1]["detection_view_kind"] = "room_plan"
    if case == "other_product":
        views["inside"]["object_id"] = "foreign"
    if case == "single_span":
        evidence.pop()
    if case == "duplicate":
        evidence[1] = evidence[0]
    if case == "no_topology":
        obj["accepted_observations"].clear()
    if case == "foreign_contour":
        faces[-1]["candidate_id"] = "not-here"
    if case == "no_drawer":
        faces[2]["role"] = faces[3]["role"] = "unresolved_front"
    if case == "cad":
        views["inside"]["candidates"][0]["source"] = "cad"
    if case == "context":
        result["view_content"] = {"inside":"Context"}
    assert planning_views(views, result, faces, detection) == result["islands"]


def test_working_view_recovery_works_without_product_type_and_never_creates_a_second_front():
    views, result, faces, detection = scene("Render")
    result["islands"]["outside"] = "Other"
    routed = planning_views(views, result, faces[:2], detection)
    assert routed["outside"] == "Front elevation" and result["islands"]["outside"] == "Other"
    result["islands"]["inside"] = "Front elevation"
    assert planning_views(views, result, faces, detection)["outside"] == "Other"


def test_actual_island_request_uses_separate_exact_content_ids():
    from tools.probe_estimation_v8_3 import classify_islands
    views, result, _, detection = scene("Front elevation")
    def invoke(stage, request, bind):
        schema = request["output_config"]["format"]["schema"]
        layout = schema["properties"]["views"]
        assert "views" in schema["required"]
        assert layout["type"] == "array"
        rows = [dict(view_id="inside", projection="Other", content="Interior"),
                dict(view_id="outside", projection="Front elevation", content="Exterior")]
        validate(rows, layout)
        for bad in (dict(rows[0], view_id="foreign"), dict(rows[0], content="Top view"),
                    dict(rows[0], projection="Interior"), {"view_id":"inside","projection":"Other"}):
            with pytest.raises(ValidationError):
                validate([bad, rows[1]], layout)
            with pytest.raises(ValueError):
                bind(dict(views=[bad, rows[1]], understanding={}))
        for bad in (rows[:1], rows + rows[:1], [rows[0], rows[0]], None):
            with pytest.raises(ValueError):
                bind(dict(views=bad, understanding={}))
        with pytest.raises(ValueError):
            bind(dict(views=rows, islands={}, understanding={}))
        return bind(dict(views=rows, understanding={}))
    actual = classify_islands(invoke, views, {}, detection, include_worktop_cutouts=True)
    assert actual["view_content"] == {"inside":"Interior", "outside":"Exterior"}
    assert actual["islands"] == {"inside":"Other", "outside":"Front elevation"}
    assert "views" not in actual


@pytest.mark.parametrize("count", [6, 20, 100])
def test_view_contract_defines_each_classification_enum_only_once(count):
    from tools.estimation_understanding_contract import response_schema
    from tools.estimation_view_roles import CONTENT
    views = {f"v{i}": {} for i in range(count)}
    schema = response_schema(views, {"one": []}, PROJECTIONS, {"door"}, 24,
                             finishes=True, view_content=True)
    fields = schema["properties"]["views"]["items"]["properties"]
    assert set(fields["view_id"]["enum"]) == set(views)
    assert set(fields["projection"]["enum"]) == PROJECTIONS
    assert set(fields["content"]["enum"]) == set(CONTENT)
    assert set(schema["properties"]) == {"views", "understanding"}


@pytest.mark.parametrize("quote", ["Шкаф. Фанера.", "Plywood", "MDF"])
def test_unqualified_stock_and_matching_finish_cover_only_the_matching_front(quote):
    stock = dict(kind="material",scope="all_cabinets",polarity="required",quote=quote,
                 roles=["carcass_side","carcass_top","carcass_bottom"])
    finish = dict(kind="finish",scope="all_cabinets",polarity="required",roles=["door_front"])
    assert _general_front_stock(stock,[stock,finish]) == {"door_front"}
    assert not _general_front_stock(stock,[stock])
    assert not _general_front_stock(stock,[stock,finish,dict(stock,roles=["door_front"])])
    assert not _general_front_stock(stock,[stock,dict(finish,scope="located_feature")])
    for change in (dict(quote="Корпус: фанера."), dict(quote="Carcass only: plywood"),
                   dict(polarity="alternative"), dict(thickness_mm=19), dict(scope_ids=["b"])):
        item = dict(stock,**change)
        assert not _general_front_stock(item,[item,finish])


def test_only_a_unique_match_can_recover_an_unknown_exterior():
    views, result, faces, detection = scene("Top view")
    source = detection["objects"][0]
    source["islands"][0].pop("detection_view_kind")
    result["islands"]["outside"] = "Other"
    result["view_content"] = {"outside":"Exterior"}
    assert planning_views(views, result, faces[:2], detection)["outside"] == "Other"
    source["accepted_observations"].append(dict(group_id_a="inside", group_id_b="outside",
                                                evidence_type="unique_geometry"))
    assert planning_views(views, result, faces[:2], detection)["outside"] == "Front elevation"
    assert result["elevation_candidates"] == ["outside"]
    assert result["islands"]["outside"] == "Other"


@pytest.mark.parametrize("fault", ["none", "unprinted", "no_depth", "no_anchor", "wrong_plan",
                                   "wrong_elevation", "one_axis", "default_height", "render"])
def test_geometry_recovery_requires_complete_native_evidence(fault):
    from tools.estimation_block_geometry import _calibrated_elevation
    projections = {"f": "Other", "p": "Top view"}
    printed = {"f":[dict(axis="x",value_mm=600),dict(axis="y",value_mm=720)],
               "p":[dict(axis="x",value_mm=450)]}
    bind = dict(elevation_view_id="f",anchor_contour_ids=["P1"])
    values = dict(width=dict(view_id="f",axis="x",method="scaled_projection",value_mm=600),
                  height=dict(view_id="f",axis="y",method="printed_dimension",value_mm=720),
                  depth=dict(view_id="p",projection_binding=bind,method="scaled_projection",value_mm=450))
    if fault=="unprinted": printed["p"] = []
    if fault=="no_depth": values["depth"]["value_mm"] = None
    if fault=="no_anchor": bind["anchor_contour_ids"] = []
    if fault=="wrong_plan": projections["p"] = "Room plan"
    if fault=="wrong_elevation": bind["elevation_view_id"] = "other"
    if fault=="one_axis": printed["f"].pop()
    if fault=="default_height": values["height"]["method"] = "construction_assumption"
    if fault=="render": projections["f"] = "Render"
    assert _calibrated_elevation("f", projections, printed, {"b":values}) == (fault=="none")

def test_internal_face_stock_does_not_cross_to_drawer_boxes_or_other_blocks():
    from use_cases.estimation_requirements import apply_source_requirements

    def make(role, ref):
        return dict(role=role, instance_ref=ref, dimensions={})
    doors = [make("door_front","a:1"), make("drawer_front","b:1"), make("drawer_box_side","b:1"),
             make("drawer_front","a:2")]
    stock = dict(kind="material", id="wood", scope="all_cabinets", polarity="required",
                 roles=["carcass_side","carcass_top","carcass_bottom"], source_ref="s",
                 quote="Plywood", thickness_mm=None, value="Plywood")
    finish = dict(stock, kind="finish", id="coat", quote="Lacquer", value="Lacquer", roles=["door_front"])
    owner = dict(id="block", interior_drawers=[dict(view_id="b", contour_id="1")])
    analyze = dict(objects={"o": dict(planner=dict(blocks=[owner]))},
                   understanding={"o": dict(source_requirements=[stock, finish])})
    def material_targets():
        block = dict(block_id="block", parts=deepcopy(doors))
        parts = dict(objects={"o":dict(blocks=[block], shared_parts=[])})
        apply_source_requirements(parts, analyze)
        return ["material_note" in p for p in block["parts"]]
    assert material_targets() == [True, True, False, False]
    owner["id"] = "foreign"
    assert material_targets() == [True, False, False, False]

@pytest.mark.parametrize("conflict", ["none","different_doors","local_note","unresolved","drawer_exception"])
def test_inner_front_inherits_only_consistent_door_stock_and_finish(conflict):
    from use_cases.estimation_requirements import _inherit_internal_fronts
    finish = dict(kind="finish", quote="Lacquer")
    door = dict(role="door_front", instance_ref="v:1", material_note={"source_text":["Plywood"]},
                manufacturing_requirements=[finish])
    other = dict(deepcopy(door), instance_ref="v:2")
    inner = dict(role="drawer_front", instance_ref="i:1", quantity=1, dimensions={"length":{"mm":800}})
    owner = dict(id="b", interior_drawers=[dict(view_id="i",contour_id="1")])
    requirements = []
    if conflict=="different_doors":
        other["material_note"] = {"source_text":["MDF"]}
    elif conflict=="local_note":
        inner["material_note"] = {"source_text":["Laminate"]}
    elif conflict=="unresolved":
        requirements.append(dict(kind="material", roles=[], scope="unresolved", polarity="required"))
    elif conflict=="drawer_exception":
        requirements.append(dict(kind="finish", roles=["drawer_front"], scope="located_feature", polarity="required"))
    before = deepcopy(inner)
    obj = dict(blocks=[dict(block_id="b",parts=[door,other,inner])])
    _inherit_internal_fronts(obj, dict(blocks=[owner]), requirements)
    if conflict=="none":
        assert inner["material_note"] == door["material_note"]
        assert inner["manufacturing_requirements"] == [finish]
        assert inner["dimensions"] == before["dimensions"] and inner["quantity"] == 1
        assert inner["inherited_front_stock"]["door_refs"] == ["v:1","v:2"]
    else:
        assert inner == before
