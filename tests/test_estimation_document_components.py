from copy import deepcopy
import pytest
from tools.estimation_document_components import bind, schema, MAX_COMPONENTS, MAX_NOTES, MAX_OBSERVATIONS, compile_components


def observed():
    return {"a":{"id":"a","object_id":"one","role":"fixed_open_shelf",
                 "source":{"view_id":"front","bbox_normalized":[.1,.2,.9,.22],"page":1}}}


def group(notes=None):
    return {"object_id":"one","role":"fixed_open_shelf","surfaces":[{"observation_ids":["a"],"dimension_notes":notes or []}]}


def note(**kw):
    return {"axis":"width","source_ref":"image:front","quote":"עומק 20 ס״מ","number":20,"unit":"cm",
            "bbox_crop_1000":[100,150,400,200],**kw}


def test_image_literal_preserves_coordinates_quote_units_and_source_frame():
    row=bind({"components":[group([note()])]},observed(),{"one":{}})["components"][0]["surfaces"][0]
    assert row["dimensions"]["width"]["mm"]==200
    assert row["dimensions"]["width"]["literal_source"]["view_id"]=="front"
    assert row["dimensions"]["width"]["source_quote"]=="עומק 20 ס״מ"


@pytest.mark.parametrize("box,expected", [
    ([1800, 560, 2070, 630], [1800 / 2300 * 1000, 800, 900, 900]),
    ([1800, 560, 2301, 630], None),
    ([1800, 560, 2070, 701], None),
])
def test_literal_pixel_bounds_depend_on_both_dimensions_of_the_image(box, expected):
    view = {**physical_views()["front"], "width": 2300, "height": 700}
    caption = note()
    del caption["bbox_crop_1000"]
    caption["bbox_px"] = box
    item = group([caption])
    item["surfaces"][0]["physical_source"] = {"view_id": "front", "bbox_px": [400, 100, 2150, 200]}
    result = bind({"components": [item]}, observed(), {"one": {}}, views={"front": view})
    surface = result["components"][0]["surfaces"][0]
    physical = surface["observations"][0]["source"]["physical_source"]
    assert physical["bbox_crop_1000"][2] == pytest.approx(2150 / 2300 * 1000)
    if expected is None:
        assert "width" not in surface["dimensions"]
        assert result["audit"]["rejected"][0]["reason"] == "unbound_component_dimension_note"
    else:
        source = surface["dimensions"]["width"]["literal_source"]
        assert source["bbox_crop_1000"] == pytest.approx(expected)
        assert source["frame_id"] == "front" and source["bbox_px"] == box


@pytest.mark.parametrize("frame_id,use_tick_span", [("detail", False), ("detail", True), ("front", True)])
def test_enlarged_caption_uses_its_crop_origin_and_scale_before_edge_binding(frame_id, use_tick_span):
    caption = {"axis": "thickness", "source_ref": "image:detail", "quote": "3", "number": 3,
               "unit": "cm", "bbox_px": [24, 215, 50, 250]}
    if frame_id == "front":
        caption.update(source_ref="image:front", bbox_px=[862, 207.5, 875, 225])
    item = group([caption])
    item["surfaces"][0]["physical_source"] = {
        "view_id": "front", "candidate_ids": ["slab"], "bbox_px": [100, 195, 800, 225],
    }
    views = {"front": {**physical_views()["front"], "projection": "Front elevation",
                       "candidates": [{"id": "slab", "bbox": [100, 210, 800, 225]},
                                      {"id": "neighbor", "bbox": [100, 195, 800, 210]}]}}
    anchors = {
        key: {"source_id": key, "view_id": "front", "object_id": "one", "axis": axis,
              "value_mm": mm, "bounds": span, "unit_basis": "cm"}
        for key, axis, mm, span in [("span", "x", 1200, [100, 700]), ("height", "y", 600, [250, 550])]
    }
    frames = {"detail": {"view_id": "front", "width": 200, "height": 400,
                         "crop_px": (850, 100, 950, 300), "view_size_px": (1000, 1000)}}
    if use_tick_span:
        frames["detail"]["vertical_span_px"] = (210, 225)
        item["surfaces"][0]["physical_source"]["candidate_ids"].append("neighbor")
    result = bind({"components": [item]}, observed(), {"one": {}}, anchors, views, detail_frames=frames)
    depth = result["components"][0]["surfaces"][0]["dimensions"]["thickness"]
    assert depth["mm"] == 30
    assert depth["literal_source"]["bbox_crop_1000"] == [862, 207.5, 875, 225]
    assert depth["native_edge_thickness_proof"]["candidate_ids"] == ["slab"]


@pytest.mark.parametrize("quote,printed,unit,edge_height,caption_y,expected", [
    ("1", 1, "cm", 5, 204, 10),
    ("4", 4, "cm", 20, 204, 40),
    ("5", 5, "cm", 25, 204, 50),
    ("12", 12, "mm", 6, 204, 12),
    ("30", 30, "mm", 15, 204, 30),
    ("4 cm", 4, "cm", 20, 204, 40),
    ("radius 4 cm", 4, "cm", 20, 204, None),
    ("4", 4, "cm", 12, 204, None),
    ("4", 4, "cm", 20, 600, None),
])
def test_bare_thickness_binds_only_to_a_calibrated_owned_edge(quote, printed, unit, edge_height, caption_y, expected):
    item = group([note(axis="thickness", quote=quote, number=printed, unit=unit,
                       bbox_crop_1000=[870, caption_y, 890, caption_y + 8])])
    item["shelf_mounting"] = "wall"
    item["surfaces"][0]["physical_source"] = {
        "view_id": "front", "candidate_ids": ["slab"], "bbox_crop_1000": [100, 195, 800, 225],
    }
    view = {**physical_views()["front"], "projection": "Front elevation",
            "candidates": [{"id": "slab", "bbox": [100, 200, 800, 200 + edge_height]}]}
    anchors = {
        key: {"source_id": key, "view_id": "front", "object_id": "one", "axis": axis,
              "value_mm": mm, "bounds": span, "unit_basis": unit}
        for key, axis, mm, span in [("span", "x", 1200, [100, 700]), ("height", "y", 600, [250, 550])]
    }
    result = bind({"components": [item]}, observed(), {"one": {}}, anchors, {"front": view})
    component, = result["components"]
    assert component["shelf_mounting"] == "wall"
    dims = component["surfaces"][0]["dimensions"]
    assert dims.get("thickness", {}).get("mm") == expected
    if expected is not None:
        assert dims["thickness"]["native_edge_thickness_proof"]["candidate_ids"] == ["slab"]


@pytest.mark.parametrize("change",[
    {"number":30},{"quote":"20"},{"quote":"בוצ׳ר"},{"source_ref":"image:foreign"},
    {"bbox_crop_1000":[100,100,100,100]},{"bbox_crop_1000":[-1,0,10,10]},
    {"axis":"thickness"}, {"source_ref":"imaginary OCR ref"},
])
def test_unproven_dimensions_remain_unknown_without_erasing_valid_component(change):
    result=bind({"components":[group([note(**change)])]},observed(),{"one":{}})
    assert len(result["components"])==1 and result["components"][0]["surfaces"][0]["dimensions"]=={}
    assert result["audit"]["rejected"]


def test_bad_component_identity_cannot_create_an_unobserved_part():
    result=bind({"components":[{**group(),"surfaces":[{"observation_ids":[],"dimension_notes":[]}]}]},observed(),{"one":{}})
    assert result["components"]==[] and result["audit"]["rejected"]


def test_component_cannot_claim_another_objects_observation_or_reuse_it():
    duplicate=bind({"components":[group(),group()]},observed(),{"one":{}})
    assert not duplicate['components'] and duplicate['audit']['rejected']
    foreign=bind({"components":[{**group(),"object_id":"two"}]},observed(),{"one":{},"two":{}})
    assert not foreign['components'] and foreign['audit']['rejected']


@pytest.mark.parametrize("n",[MAX_COMPONENTS-1,MAX_COMPONENTS,MAX_COMPONENTS+1,1000])
def test_component_limit_below_and_exact(n):
    obs={f"a{i}":{**observed()["a"],"id":f"a{i}"} for i in range(n)}
    raw={"components":[{**group(),"surfaces":[{"observation_ids":[f"a{i}"],"dimension_notes":[]}]} for i in range(n)]}
    assert len(bind(raw,obs,{"one":{}})["components"])==n
    assert "maxItems" not in schema()["properties"]["components"]


def test_duplicate_observations_are_not_made_distinct_by_removing_composition_cap():
    result=bind({"components":[group()]*(MAX_COMPONENTS+1)},observed(),{"one":{}})
    assert len(result["components"]) <= 1
    assert "maxItems" not in schema()["properties"]["components"]


def test_existing_dimensioned_worktop_is_protected_from_extra_source_recipe():
    dim=lambda n:{"mm":n,"basis":"source_evidence","refs":[]}
    existing={"role":"shared_worktop","quantity":1,"dimensions":{"length":dim(1900),"width":dim(460),"thickness":dim(30)}}
    parts={"objects":{"one":{"blocks":[],"shared_parts":[{"id":"worktop","role":"worktop","parts":[deepcopy(existing)]}]}}}
    inventory={"objects":{"one":{"items":[],"source_review_findings":[]}}}
    binding=bind({"components":[{**group(),"role":"worktop"}]},observed(),{"one":{}})
    compile_components(parts,inventory,{"islands":{"front":"Front elevation"}},
        {"front":{"view_id":"front","width":1000,"height":1000,"bbox_normalized":[0,0,1,1]}},
        {"objects":{"one":{"printed_dimensions":{"front":[]}}}},binding)
    assert parts["objects"]["one"]["shared_parts"][0]["parts"]==[existing]
    assert len(parts["objects"]["one"]["shared_parts"])==1


def test_source_worktop_cannot_duplicate_the_native_top_of_a_supported_assembly():
    views = physical_views()
    views["front"].update(projection="Front elevation", candidates=[
        {"id": "top", "bbox": [100, 400, 900, 420]},
    ])
    existing = {"role": "tabletop", "dimensions": {"thickness": {"mm": 42, "refs": ["front:top"]}}}
    parts = {"objects": {"one": {"blocks": [{"parts": [existing]}], "shared_parts": []}}}
    g = measured_group([95, 399, 905, 421])
    g["role"] = "worktop"
    result = bind({"components": [g]}, observed(), {"one": {}}, views=views)
    compile_components(parts, {"objects": {"one": {"items": [], "source_review_findings": []}}},
                       {"islands": {"front": "Front elevation"}}, views,
                       {"objects": {"one": {"printed_dimensions": {}}}}, result)
    assert parts["objects"]["one"]["blocks"][0]["parts"] == [existing]
    assert not parts["objects"]["one"]["shared_parts"]


def test_top_polygon_is_kept_only_for_the_owned_calibrated_plan():
    views = physical_views()
    views["plan"] = {**views["front"], "view_id": "plan", "projection": "Top view"}
    views["front"]["projection"] = "Front elevation"
    g = measured_group([100, 400, 900, 420])
    polygon = [[10, 10], [960, 10], [960, 110], [10, 110]]
    g["surfaces"][0]["plan_source"] = {"view_id": "plan", "polygon_px": polygon}
    binding = bind({"components": [g]}, observed(), {"one": {}}, views=views)
    inv = {"objects": {"one": {"items": [], "source_review_findings": []}}}
    parts = {"objects": {"one": {"blocks": [], "shared_parts": []}}}
    analyze = {"islands": {"front": "Front elevation", "plan": "Top view"}}
    anchor = {"axis": "x", "bounds": [10, 960], "source_id": "plan-1", "value_mm": 1900}
    geo = {"objects": {"one": {"printed_dimensions": {"plan": [anchor]}}}}
    compile_components(parts, inv, analyze, views, geo, binding)
    shelf = parts["objects"]["one"]["shared_parts"][0]["parts"][0]
    assert shelf["shelf_outline"]["outer"]["polygon_px"] == polygon
    g["surfaces"][0]["plan_source"]["view_id"] = "front"
    result = bind({"components": [g]}, observed(), {"one": {}}, views=views)
    assert "plan_outline" not in result["components"][0]["surfaces"][0]


@pytest.mark.parametrize("label,role", [("מדף פנימי", "cabinet_shelf"), ("Floating shelf", "fixed_open_shelf")])
def test_shelf_type_does_not_depend_on_having_all_dimensions(label, role):
    obs = observed()
    obs["a"]["source"]["source_text"] = label
    views = physical_views()
    binding = bind({"components": [measured_group([100, 400, 900, 420])]}, obs, {"one": {}}, views=views)
    inventory = {"objects": {"one": {"items": [], "source_review_findings": []}}}
    parts = {"objects": {"one": {"blocks": [], "shared_parts": []}}}
    compile_components(parts, inventory, {"islands": {"front": "Front elevation"}}, views,
                       {"objects": {"one": {"printed_dimensions": {}}}}, binding)
    shelf, = parts["objects"]["one"]["shared_parts"][0]["parts"]
    assert shelf["role"] == role
    if role == "cabinet_shelf":
        assert {axis: shelf["dimensions"][axis]["mm"] for axis in ("length", "width")} == {
            "length": 1900, "width": 200}



def test_front_note_can_bind_a_plan_surface_of_the_same_object():
    obs=observed();obs['p']={"id":"p","object_id":"one","role":"native_footprint_candidate", "source":{"view_id":"plan","bbox_normalized":[0,0,1,1],"page":1}}
    raw={"components":[{"object_id":"one","role":"worktop","surfaces":[{"observation_ids":["p"],"dimension_notes":[note()]}]}]}
    result=bind(raw,obs,{"one":{}})
    assert result['components'][0]['surfaces'][0]['dimensions']['width']['mm']==200


@pytest.mark.parametrize('count',[15,16])
def test_surface_limit_below_and_exact(count):
    obs={f'a{i}':{**observed()['a'],'id':f'a{i}'} for i in range(count)}
    surfaces=[{'observation_ids':[f'a{i}'],'dimension_notes':[]} for i in range(count)]
    result=bind({'components':[{'object_id':'one','role':'worktop','surfaces':surfaces}]},obs,{'one':{}})
    assert len(result['components'][0]['surfaces'])==count


def test_surface_limit_over_rejects_without_choosing_one_depth():
    result=bind({'components':[{'object_id':'one','role':'worktop','surfaces':[{'observation_ids':['a'],'dimension_notes':[]}]*17}]},observed(),{'one':{}})
    assert not result['components'] and result['audit']['rejected']


def test_compound_worktop_preserves_different_depths_and_one_owner():
    obs={'a':{**observed()['a'],'role':'worktop'},'b':{**observed()['a'],'id':'b','role':'worktop','source':{**observed()['a']['source'],'bbox_normalized':[.6,.2,1,.22]}}}
    raw={'components':[{'object_id':'one','role':'worktop','surfaces':[
        {'observation_ids':['a'],'dimension_notes':[note(number=46,quote='עומק 46 ס״מ')]},
        {'observation_ids':['b'],'dimension_notes':[note(number=36,quote='עומק 36 ס״מ')]}]}]}
    result=bind(raw,obs,{'one':{}})
    assert len(result['components'])==1
    assert [s['dimensions']['width']['mm'] for s in result['components'][0]['surfaces']]==[460,360]



def test_compiler_measures_the_same_nonrectangular_contour_it_draws():
    dims = {axis: {"mm": mm, "basis": "source_note_dimension", "refs": [axis]}
            for axis, mm in (("length", 1000), ("width", 400), ("thickness", 40))}
    plan = {"view_id": "plan", "object_id": "one", "page": 1, "width": 1000, "height": 500,
            "bbox_normalized": [0, 0, 1, 1]}
    points = [[0, 0], [1000, 0], [1000, 200], [500, 200], [500, 400], [0, 400]]
    binding = bind({"components": [{**group(), "role": "worktop"}]}, observed(), {"one": {}})
    surface, = binding["components"][0]["surfaces"]
    surface.update(dimensions=dims, plan_outline={"view_id": "plan", "polygon_px": points})
    parts = {"objects": {"one": {"blocks": [], "shared_parts": []}}}
    inventory = {"objects": {"one": {"items": [], "source_review_findings": []}}}
    geometry = {"objects": {"one": {"printed_dimensions": {"plan": [
        {"axis": "x", "bounds": [0, 1000], "value_mm": 1000, "source_id": "scale"}], "front": []}}}}
    front = {"view_id": "front", "width": 1000, "height": 500, "bbox_normalized": [0, 0, 1, 1]}
    compile_components(parts, inventory, {"islands": {"front": "Front elevation", "plan": "Top view"}},
                       {"front": front, "plan": plan}, geometry, binding)
    scope, = parts["objects"]["one"]["shared_parts"]
    worktop, = scope["parts"]
    outline, = worktop["worktop_outline"]["surfaces"]
    assert outline["area_m2"] == pytest.approx(.3)
    assert outline["polygon_px"] == outline["polygon_mm"] == points
    assert worktop["has_freeform_contours"] is True


def test_invalid_extra_light_does_not_erase_a_valid_shelf():
    valid=group([note()])
    wrong={**group(),"role":"led_strip_run"}
    for rows in ([valid,wrong],[wrong,valid]):
        result=bind({"components":rows},observed(),{"one":{}})
        assert len(result['components'])==1
        assert result['components'][0]['role']=='fixed_open_shelf'
        assert result['audit']['rejected']


@pytest.mark.parametrize("polarity,scope,expected_calls", [
    ("excluded", "all_matching_parts", 0),
    ("alternative", "all_matching_parts", 0),
    ("uncertain", "all_matching_parts", 0),
    ("required", "unresolved", 0),
    ("required", "all_matching_parts", 2),
])
def test_only_required_scoped_source_requirements_trigger_component_binding(polarity,scope,expected_calls):
    from tools.estimation_document_components import resolve
    calls=[]
    def invoke(stage,request,validate):
        calls.append(stage)
        return validate({"components":[]})
    finding={"role":"fixed_open_shelf", "source":observed()["a"]["source"]}
    inventory={"objects":{"one":{"source_review_findings":[finding]}},
               "sheets":[{"views":[{"id":"front","type":"Front elevation"}]}]}
    analyze={"understanding":{"one":{"source_requirements":[{
        "kind":"material","roles":["fixed_open_shelf"],"polarity":polarity,"scope":scope}]}},
        "islands":{"front":"Front elevation"}}
    result=resolve(invoke,[],analyze,inventory,{"front":{"object_id":"one"}},
        {"front":[]},{"objects":{"one":{"printed_dimensions":{}}}},
        lambda *a,**k:{"output_config":{}},lambda value:value)
    assert len(calls)==expected_calls
    assert result["components"]==[]


def physical_group(role, box):
    row=group();row["role"]=role
    row["surfaces"][0]["physical_source"]={"view_id":"front","bbox_crop_1000":box}
    return row


def physical_views():
    return {"front":{"view_id":"front","object_id":"one","page":1,"width":1000,"height":1000,"bbox_normalized":[.1,.1,.9,.9]}}


def test_shared_context_can_support_distinct_physical_shelf_and_worktop():
    result=bind({"components":[physical_group("fixed_open_shelf",[100,100,900,120]),
                               physical_group("worktop",[100,400,900,420])]},
                observed(),{"one":{}},views=physical_views())
    assert len(result["components"])==2 and not result["audit"]["rejected"]
    assert result["audit"]["represented"]==1
    owners=[c["surfaces"][0]["observations"][0]["id"] for c in result["components"]]
    assert len(set(owners))==2
    assert all(c["surfaces"][0]["supporting_observations"][0]["id"]=="a" for c in result["components"])


@pytest.mark.parametrize("box",[[100,100,900,120],[101,101,899,121]])
def test_shared_or_overlapping_primary_regions_cannot_create_two_material_components(box):
    result=bind({"components":[physical_group("fixed_open_shelf",[100,100,900,120]),
                               physical_group("worktop",box)]},observed(),{"one":{}},views=physical_views())
    assert not result["components"] and result["audit"]["rejected"]


@pytest.mark.parametrize("vertical_witness", [True, False])
def test_overlapping_shelf_and_worktop_require_distinct_dimensioned_elevation_edges(vertical_witness):
    shared_box = [100, 100, 900, 120]
    shelf = physical_group("fixed_open_shelf", shared_box)
    shelf["surfaces"][0]["physical_source"]["candidate_ids"] = ["upper-edge"]
    worktop = physical_group("worktop", shared_box)
    worktop["surfaces"][0].update(observation_ids=["counter-note"], dimension_notes=[
        {"axis": "length", "source_ref": "span", "quote": "1600", "number": 1600, "unit": "mm"}])
    observations = observed()
    observations["a"]["source"]["source_text"] = "open shelf"
    observations["counter-note"] = {**observations["a"], "id": "counter-note", "role": "worktop",
                                    "source": {**observations["a"]["source"], "source_text": "worktop"}}
    views = physical_views()
    views["front"].update(projection="Front elevation", candidates=[
        {"id": "upper-edge", "bbox": shared_box},
        {"id": "lower-edge", "bbox": [100, 420, 900, 440]},
    ])
    span = {"source_id": "span", "object_id": "one", "view_id": "front", "axis": "x",
            "value_mm": 1600, "bounds": [100, 900], "label": "1600"}
    anchors = {"span": span}
    if vertical_witness:
        anchors["levels"] = {**span, "source_id": "levels", "axis": "y", "value_mm": 600,
                              "bounds": [120, 420], "label": "600"}

    result = bind({"components": [shelf, worktop]}, observations, {"one": {}}, anchors, views)

    if not vertical_witness:
        assert not result["components"]
        return
    retained_shelf, retained_worktop = result["components"]
    assert retained_shelf["role"] == "fixed_open_shelf"
    assert retained_worktop["separate_elevation_levels"] == "levels"
    surface, = retained_worktop["surfaces"]
    assert surface["observations"][0]["source"]["physical_source"]["candidate_ids"] == ["lower-edge"]
    assert surface["dimensions"]["length"]["mm"] == 1600
    assert retained_worktop["id"] != retained_shelf["id"]


def test_duplicate_surface_inside_one_component_cannot_double_area():
    g=physical_group("worktop",[100,400,900,420]);g["surfaces"]*=2
    result=bind({"components":[g]},observed(),{"one":{}},views=physical_views())
    assert not result["components"]


@pytest.mark.parametrize("view",["foreign",[],None])
def test_physical_source_requires_owned_view(view):
    g=physical_group("fixed_open_shelf",[100,100,900,120]);g["surfaces"][0]["physical_source"]["view_id"]=view
    assert not bind({"components":[g]},observed(),{"one":{}},views=physical_views())["components"]


@pytest.mark.parametrize("units,expected",[(["cm","cm"],200),(["cm"],None),(["cm","mm"],None)])
def test_bare_image_number_requires_same_view_unit_consensus(units,expected):
    anchors={str(i):{"object_id":"one","view_id":"front","unit_basis":u,"source_id":str(i),"value_mm":1000}
             for i,u in enumerate(units)}
    r=bind({"components":[group([note(quote="20")])]},observed(),{"one":{}},anchors)
    size=r["components"][0]["surfaces"][0]["dimensions"].get("width",{}).get("mm")
    assert size==expected
    if expected:assert r["components"][0]["surfaces"][0]["dimensions"]["width"]["unit_basis"]=="source_view_dimension_consensus"


def test_scaled_shelf_contour_uses_direct_extents_for_area(monkeypatch):
    from tools.estimation_document_components import _verified_plan_outline

    monkeypatch.setattr("use_cases.estimation_geometry_scale.corroborated_scale",
                        lambda *_: (4, {"source_id": "scale"}))
    surface = {"plan_outline": {"view_id": "plan", "polygon_px": [[0, 0], [260, 0], [260, 65], [0, 65]]},
               "observations": []}
    geometry = {"objects": {"one": {"printed_dimensions": {}}}}
    sizes = {"length": {"mm": 1000, "basis": "source_note_dimension"},
             "width": {"mm": 250, "basis": "printed_dimension"}}
    assert _verified_plan_outline(surface, "one", sizes, {"plan": {}}, geometry,
                                  fit_source_dimensions=True)["area_m2"] == .25
    sizes["width"]["mm"] = 200
    assert _verified_plan_outline(surface, "one", sizes, {"plan": {}}, geometry,
                                  fit_source_dimensions=True) is None


def test_other_view_unit_consensus_cannot_calibrate_image_number():
    anchors={str(i):{"object_id":"one","view_id":"other","unit_basis":"cm","source_id":str(i),"value_mm":1000} for i in range(2)}
    r=bind({"components":[group([note(quote="20")])]},observed(),{"one":{}},anchors)
    assert not r["components"][0]["surfaces"][0]["dimensions"]


def resolver_case(invoke, *, findings=True):
    from tools.estimation_document_components import resolve
    inventory={"objects":{"one":{"source_review_findings":([{"role":"fixed_open_shelf","source":observed()["a"]["source"]}] if findings else [])}},
               "sheets":[{"views":[{"id":"front","type":"Front elevation"}]}]}
    analyze={"understanding":{"one":{"source_requirements":[{"kind":"material","roles":["fixed_open_shelf"],"polarity":"required","scope":"all_matching_parts"}]}},"islands":{"front":"Front elevation"}}
    from tools.estimation_document_components import candidates
    obs=candidates(inventory,physical_views())
    def actual_invoke(stage,request,validate):
        def with_source_id(raw):
            raw=deepcopy(raw)
            for component in raw['components']:
                for surface in component['surfaces']:
                    surface['observation_ids']=[next(iter(obs)) if value=='a' else value for value in surface['observation_ids']]
            return validate(raw)
        return invoke(stage,request,with_source_id)
    return resolve(actual_invoke,[],analyze,inventory,physical_views(),{"front":[]},
        {"objects":{"one":{"printed_dimensions":{}}}},lambda *a,**k:{"output_config":{}},lambda x:x)


def measured_group(box):
    g=physical_group("fixed_open_shelf",box)
    g["surfaces"][0]["dimension_notes"]=[note(),note(axis="length",quote="190 cm",number=190)]
    return g


def test_bounded_correction_keeps_each_measured_shelf_even_if_same_role():
    calls=[];good=measured_group([100,100,900,120]);other=physical_group("fixed_open_shelf",[100,300,900,320])
    def invoke(stage,request,validate):
        calls.append(stage)
        if len(calls)==1:return validate({"components":[good,other]})
        return validate({"components":[measured_group([100,300,900,320])]})
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r["components"])==2
    assert not r["audit"]["remaining_issues"]


def test_correction_cannot_duplicate_an_unresolved_shelf_by_moving_its_region():
    initial = physical_group("fixed_open_shelf", [100, 100, 900, 120])
    initial["surfaces"][0]["dimension_notes"] = [note(axis="length", quote="190 cm", number=190)]
    moved = measured_group([100, 300, 900, 320])

    def invoke(stage, request, validate):
        return validate({"components": [moved if stage.endswith("correction") else initial]})

    result = resolver_case(invoke)
    shelf, = result["components"]
    surface, = shelf["surfaces"]
    assert surface["dimensions"]["length"]["mm"] == 1900
    assert "width" not in surface["dimensions"]
    assert result["audit"]["remaining_issues"]
    assert "physical inventory" in result["audit"]["correction_error"]


def test_failed_correction_does_not_erase_measured_sibling_or_retry_forever():
    calls=[];good=measured_group([100,100,900,120]);other=physical_group("fixed_open_shelf",[100,300,900,320])
    def invoke(stage,request,validate):
        calls.append(stage)
        if len(calls)==1:return validate({"components":[good,other]})
        raise TimeoutError("bounded test failure")
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r["components"])==2
    assert r["audit"]["remaining_issues"] and r["audit"]["correction_error"]


def test_foreign_correction_row_does_not_erase_valid_independent_repair():
    calls=[];good=measured_group([100,100,900,120]);other=physical_group("fixed_open_shelf",[100,300,900,320])
    def invoke(stage,request,validate):
        calls.append(stage)
        if len(calls)==1:return validate({"components":[good,other]})
        foreign={**measured_group([100,700,900,720]),"object_id":"foreign"}
        return validate({"components":[foreign,measured_group([100,300,900,320])]})
    result=resolver_case(invoke)
    assert len(calls)==2 and len(result['components'])==2
    assert all(c['object_id']=='one' for c in result['components'])
    assert all(c['surfaces'][0]['dimensions']['width']['mm']==200 for c in result['components'])
    assert result['audit']['remaining_issues']==[dict(code='correction_component_rejected',
        reason='Component correction has a foreign object')]
    assert any(r['code']=='correction_component_rejected' for r in result['audit']['rejected'])


def test_rejected_worktop_change_preserves_independent_shelf_repair():
    shelf=physical_group('fixed_open_shelf',[100,100,900,120])
    worktop=physical_group('worktop',[100,500,900,520])
    for component in (shelf,worktop):
        component['surfaces'][0]['dimension_notes']=[note(axis='length',quote='190 cm',number=190)]
    changed=deepcopy(worktop)
    changed['surfaces'][0]['dimension_notes']=[note(axis='length',quote='180 cm',number=180),note()]
    def invoke(stage,request,validate):
        return validate({'components':[measured_group([100,100,900,120]),changed]
                         if stage.endswith('correction') else [shelf,worktop]})
    result=resolver_case(invoke)
    by_role={c['role']:c for c in result['components']}
    assert by_role['fixed_open_shelf']['surfaces'][0]['dimensions']['width']['mm']==200
    top=by_role['worktop']['surfaces'][0]['dimensions']
    assert top['length']['mm']==1900 and 'width' not in top
    assert any(r.get('code')=='correction_group_rejected' for r in result['audit']['rejected'])


def test_correction_can_fill_thickness_without_changing_measured_length_or_width():
    initial = measured_group([100, 100, 900, 120])
    initial["surfaces"][0]["dimension_notes"].append(note(axis="thickness", quote="3", number=3))
    corrected = deepcopy(initial)
    corrected["surfaces"][0]["dimension_notes"] = [note(axis="thickness", quote="thickness 3 cm", number=3)]

    def invoke(stage, request, validate):
        return validate({"components": [corrected if stage.endswith("correction") else initial]})

    result = resolver_case(invoke)
    component, = result["components"]
    dimensions = component["surfaces"][0]["dimensions"]
    assert {axis: value["mm"] for axis, value in dimensions.items()} == {
        "width": 200, "length": 1900, "thickness": 30,
    }
    assert not result["audit"]["remaining_issues"]


def test_missing_observations_still_preserve_required_shelf_completeness():
    def forbidden(*args):raise AssertionError("No owned image observations to bind")
    r=resolver_case(forbidden,findings=False)
    assert r["audit"]["required_roles_by_object"]=={"one":["fixed_open_shelf"]}


def test_corrective_crop_adjustment_replaces_unresolved_owner_without_appending_old_one():
    calls=[];initial=physical_group("fixed_open_shelf",[100,300,900,320])
    def invoke(stage,request,validate):
        calls.append(stage)
        return validate({"components":[initial if len(calls)==1 else measured_group([100,300,900,325])]})
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r["components"])==1
    assert not r["audit"]["remaining_issues"] and not r["audit"]["rejected"]


@pytest.mark.parametrize("value,unit,expected",[(20,"cm",200),(200,"mm",200),(.2,"m",200),
                                               (20,"mm",None),(200,"cm",None),(30,"cm",None)])
def test_source_literal_accepts_only_mathematically_equivalent_unit_pairs(value,unit,expected):
    r=bind({"components":[group([note(number=value,unit=unit)])]},observed(),{"one":{}})
    d=r["components"][0]["surfaces"][0]["dimensions"].get("width",{})
    assert d.get("mm")==expected
    if expected and unit!="cm":
        assert d["printed_measurement"]=={"number":20,"unit":"cm"}
        assert d["source_quote"]==note()["quote"]


def test_bare_number_conversion_still_requires_consistent_same_view_units():
    anchors={str(i):{"object_id":"one","view_id":"front","unit_basis":"cm","source_id":str(i),"value_mm":1000} for i in range(2)}
    raw={"components":[group([note(quote="20",number=200,unit="mm")])]}
    assert bind(raw,observed(),{"one":{}},anchors)["components"][0]["surfaces"][0]["dimensions"]["width"]["mm"]==200
    assert not bind(raw,observed(),{"one":{}})["components"][0]["surfaces"][0]["dimensions"]


@pytest.mark.parametrize("quote,number,unit",[("length 1 m, depth 20 cm",20,"m"),("weight 20 kg",200,"mm")])
def test_unit_proof_cannot_mix_unrelated_numbers_and_units(quote,number,unit):
    anchors={str(i):{"object_id":"one","view_id":"front","unit_basis":"cm","source_id":str(i),"value_mm":1000} for i in range(2)}
    r=bind({"components":[group([note(quote=quote,number=number,unit=unit)])]},observed(),{"one":{}},anchors)
    assert not r["components"][0]["surfaces"][0]["dimensions"]


def test_shelf_surface_bound_matches_schema_binder_and_compiler():
    from tools.estimation_document_components import MAX_SHELF_SURFACES
    branches = schema()["properties"]["components"]["items"]["anyOf"]
    shelf_schema = next(x for x in branches if "fixed_open_shelf" in x["properties"]["role"]["enum"])
    assert shelf_schema["properties"]["surfaces"]["maxItems"] == MAX_SHELF_SURFACES == 1
    g = physical_group("fixed_open_shelf", [100,100,900,120])
    assert len(bind({"components":[g]}, observed(), {"one":{}}, views=physical_views())["components"]) == 1
    g["surfaces"].append({**deepcopy(g["surfaces"][0]), "physical_source":{"view_id":"front","bbox_crop_1000":[100,300,900,320]}})
    r = bind({"components":[g]}, observed(), {"one":{}}, views=physical_views())
    assert not r["components"] and "fixed_open_shelf" in r["audit"]["rejected"][0]["reason"]


def test_grouped_raster_casework_shelves_keep_independent_physical_owners():
    group = physical_group("fixed_open_shelf", [100,100,900,120])
    group["shelf_mounting"] = "casework"
    group["surfaces"].extend(physical_group("fixed_open_shelf", [100,300,900,320])["surfaces"])
    views = physical_views()
    views["front"]["candidates"] = [{"id": "R1", "source": "raster_cell", "bbox": [10,10,20,20]}]
    result = bind({"components":[group]}, observed(), {"one":{}}, views=views)
    assert len(result["components"]) == 2
    assert all(len(c["surfaces"]) == 1 for c in result["components"])


def test_multiple_shelves_reach_parts_as_distinct_pieces_even_without_dimensions():
    groups = [physical_group("fixed_open_shelf", [100,y,900,y+20]) for y in [100,300,500]]
    binding = bind({"components":groups}, observed(), {"one":{}}, views=physical_views())
    parts = {"objects":{"one":{"blocks":[],"shared_parts":[]}}}
    inv = {"objects":{"one":{"items":[],"source_review_findings":[]}}}
    compile_components(parts, inv, {"islands":{"front":"Front elevation"}}, physical_views(),
                       {"objects":{"one":{"printed_dimensions":{}}}}, binding)
    shelves = [p for scope in parts["objects"]["one"]["shared_parts"] for p in scope["parts"]]
    assert len(shelves) == 3 and all(p["role"] == "fixed_open_shelf" and p["quantity"] == 1 for p in shelves)
    assert len({p["instance_ref"] for p in shelves}) == 3
    # Labor 7.2.3 continues a preliminary estimate, preserving source uncertainty
    # and each physical shelf identity rather than dropping its material area.
    for shelf in shelves:
        width = shelf["dimensions"]["width"]
        assert width["mm"] == 250 and width["basis"] == "construction_assumption"
        assert width["unresolved_source"]["mm"] is None
        assert width["owner"]["component_id"] == shelf["instance_ref"]


def test_invalid_direct_compile_cannot_silently_drop_accepted_shelf():
    binding = bind({"components":[physical_group("fixed_open_shelf", [100,100,900,120])]},
                   observed(), {"one":{}}, views=physical_views())
    binding["components"][0]["surfaces"] *= 2  # Simulate an incompatible old/internal caller.
    with pytest.raises(ValueError, match="cannot be transferred"):
        compile_components({"objects":{"one":{"blocks":[],"shared_parts":[]}}},
            {"objects":{"one":{"items":[],"source_review_findings":[]}}},
            {"islands":{"front":"Front elevation"}}, physical_views(),
            {"objects":{"one":{"printed_dimensions":{}}}}, binding)


def test_top_discovery_supplies_front_view_without_fabricating_a_part_from_the_view():
    from tools.estimation_document_components import candidates
    views = physical_views()
    views["plan"] = {**deepcopy(views["front"]),"view_id":"plan"}
    finding = {"role":"worktop","source":{"view_id":"plan","bbox_normalized":[.2,.3,.8,.5],"page":1}}
    inv = {"objects":{"one":{"source_review_findings":[finding]}},
           "sheets":[{"views":[{"id":"front","type":"Front elevation"},{"id":"plan","type":"Top view"}]}]}
    obs = candidates(inv, views)
    assert "linked-view:front" in obs and "linked-view:plan" in obs
    raw = {"components":[{"object_id":"one","role":"fixed_open_shelf","surfaces":[
        {"observation_ids":["linked-view:front"],"dimension_notes":[]}]}]}
    assert not bind(raw, obs, {"one":{}}, views=views)["components"]
    raw["components"][0]["surfaces"][0]["physical_source"] = {"view_id":"front","bbox_crop_1000":[100,100,900,120]}
    assert len(bind(raw, obs, {"one":{}}, views=views)["components"]) == 1


def test_bad_multi_surface_shelf_uses_existing_single_corrective_pass():
    invalid = physical_group("fixed_open_shelf", [100,100,900,120])
    invalid["surfaces"].append({**deepcopy(invalid["surfaces"][0]),"physical_source":{"view_id":"front","bbox_crop_1000":[100,300,900,320]}})
    calls=[]
    def invoke(stage, request, validate):
        calls.append(stage)
        if len(calls)==1:return validate({"components":[invalid]})
        return validate({"components":[measured_group([100,100,900,120]),measured_group([100,300,900,320])]})
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r["components"])==2 and not r["audit"]["remaining_issues"]


def test_horizontal_instruction_blocks_are_english_and_role_conditional():
    from tools.estimation_horizontal_instructions import horizontal_instructions
    assert "CONDITIONAL BLOCK: WORKTOP" in horizontal_instructions(worktop=True,shelf=False)
    assert "CONDITIONAL BLOCK: WALL" not in horizontal_instructions(worktop=True,shelf=False)
    assert horizontal_instructions(worktop=False,shelf=False)==""
    text=horizontal_instructions()
    assert not any("\u0590" <= c <= "\u05ff" or "\u0400" <= c <= "\u04ff" for c in text)
    assert "different" in text.lower() and "driver per shelf" in text and "worktop_cutouts" in text


def test_new_source_worktop_keeps_existing_opening_requirements():
    dim=lambda v:{"mm":v,"basis":"unresolved" if v is None else "construction_assumption","refs":[]}
    cuts=[{"id":"sink-1","view_id":"front","bbox_px":[100,100,120,120],"fixture_hint":"sink","surface":"main_worktop"}]
    old={"role":"shared_worktop","quantity":1,"dimensions":{"length":dim(None),"width":dim(None),"thickness":dim(30)},
         "worktop_cutouts":cuts,"kitchen_worktop":True}
    parts={"objects":{"one":{"blocks":[],"shared_parts":[{"id":"worktop","role":"worktop","parts":[old]}]}}}
    g=measured_group([100,400,900,420]);g['role']='worktop'
    binding=bind({'components':[g]},observed(),{'one':{}},views=physical_views())
    compile_components(parts,{'objects':{'one':{'items':[],'source_review_findings':[]}}},
        {'islands':{'front':'Front elevation'}},physical_views(),
        {'objects':{'one':{'printed_dimensions':{}}}},binding)
    result=parts['objects']['one']['shared_parts'][0]['parts']
    assert len(result)==1 and result[0]['worktop_cutouts']==cuts and result[0]['kitchen_worktop']
    assert result[0]['worktop_outline']['kitchen_worktop']


def test_zero_surface_shelf_is_rejected_instead_of_creating_a_lost_part():
    result=bind({'components':[{'object_id':'one','role':'fixed_open_shelf','surfaces':[]}]},observed(),{'one':{}})
    assert not result['components'] and result['audit']['rejected']


def test_corrective_frame_change_does_not_add_another_shelf_from_same_elevation_note():
    calls=[]
    good=measured_group([103,300,700,420])
    changed=physical_group('fixed_open_shelf',[113,270,620,410])
    def invoke(stage,request,validate):
        calls.append(stage)
        # A rejected extra dimension triggers the existing corrective pass.
        if len(calls)==1:
            raw=deepcopy(good)
            raw['surfaces'][0]['dimension_notes'].append(note(axis='thickness',quote='4',number=4))
            return validate({'components':[raw]})
        return validate({'components':[changed]})
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r['components'])==1
    assert r['components'][0]['surfaces'][0]['dimensions']['length']['mm']==1900


def test_same_source_stack_keeps_distinct_elevation_planes_and_top_overlap_is_not_identity():
    views=physical_views();views['front']['projection']='Front elevation'
    a=physical_group('fixed_open_shelf',[100,100,900,120])
    b=physical_group('fixed_open_shelf',[100,300,900,320])
    assert len(bind({'components':[a,b]},observed(),{'one':{}},views=views)['components'])==2
    views['front']['projection']='Top view'
    from tools.estimation_document_components import _same_elevation_shelf_observation
    r=bind({'components':[a]},observed(),{'one':{}},views=views)
    assert not _same_elevation_shelf_observation(r['components'][0],r['components'][0])


def test_source_shelf_cannot_duplicate_an_already_typed_pull_out_shelf():
    views=physical_views();views['front']['candidates']=[{'id':'P1','bbox':[100,100,900,120]}]
    existing={'objects':{'one':{'blocks':[{'block_id':'B','parts':[{'role':'pull_out_shelf','quantity':1,'instance_ref':'front:P1'}]}]}}}
    before=deepcopy(existing)
    r=bind({'components':[physical_group('fixed_open_shelf',[100,100,900,120])]},
        observed(),{'one':{}},views=views,parts=existing)
    assert not r['components']
    assert r['audit']['retained_existing_parts'][0]['role']=='pull_out_shelf'
    assert existing==before
    distinct=bind({'components':[physical_group('fixed_open_shelf',[100,300,900,320])]},
        observed(),{'one':{}},views=views,parts=existing)
    assert len(distinct['components'])==1 and not distinct['audit']['retained_existing_parts']


def test_provisional_fixed_role_cannot_override_an_explicit_sliding_shelf_note():
    obs=observed();obs['a']['source']['evidence']='Callout pointing to a sliding shelf in the display unit'
    obs['a']['source']['source_text']='Выдвижная полка'
    r=bind({'components':[physical_group('fixed_open_shelf',[100,100,900,120])]},obs,{'one':{}},views=physical_views())
    assert not r['components']
    assert r['audit']['rejected'][0]['reason']=='moving_shelf_evidence_cannot_create_fixed_shelf'
    obs['a']['source']['evidence']='A fixed shelf, not a sliding shelf'
    obs['a']['source']['source_text']='Неподвижная полка'
    assert len(bind({'components':[physical_group('fixed_open_shelf',[100,100,900,120])]},obs,{'one':{}},views=physical_views())['components'])==1


def test_correction_only_requests_images_of_affected_objects(monkeypatch):
    from tools import estimation_document_components as components

    first = physical_group("fixed_open_shelf", [100, 100, 900, 120])
    corrected = measured_group([100, 100, 900, 120])
    sibling = measured_group([100, 100, 900, 120])
    sibling["object_id"] = "two"
    sibling["surfaces"][0]["dimension_notes"].append(
        note(axis="thickness", quote="thickness 17 mm", number=17, unit="mm"))
    for surface in sibling["surfaces"]:
        surface["observation_ids"] = ["sibling"]
        surface["physical_source"]["view_id"] = "sibling-view"
        for measurement in surface["dimension_notes"]:
            measurement["source_ref"] = "image:sibling-view"

    observations = observed()
    observations["sibling"] = {
        **deepcopy(observations["a"]), "id": "sibling", "object_id": "two",
        "source": {**observations["a"]["source"], "view_id": "sibling-view"},
    }
    monkeypatch.setattr(components, "candidates", lambda *_: observations)
    views = physical_views()
    views["sibling-view"] = {**views["front"], "view_id": "sibling-view", "object_id": "two"}
    analyze = {"understanding": {"one": {}, "two": {}},
               "islands": {"front": "Front elevation", "sibling-view": "Front elevation"}}
    inventory = {"objects": {"one": {}, "two": {}}}
    geometry = {"objects": {"one": {"printed_dimensions": {}}, "two": {"printed_dimensions": {}}}}

    def invoke(stage, request, validate):
        if not stage.endswith("correction"):
            return validate({"components": [first, sibling]})
        context = request["content"][0]
        assert list(context["observations"]) == ["a"]
        assert list(context["image_frames"]) == ["front"]
        assert set(context["source_text"]) == {"one"}
        return validate({"components": [corrected]})

    result = components.resolve(invoke, [], analyze, inventory, views, {"front": [], "sibling-view": []},
                                geometry, lambda _s, content, **_kw: {"output_config": {}, "content": content},
                                lambda context: context)
    assert {row["object_id"] for row in result["components"]} == {"one", "two"}
    assert not result["audit"]["remaining_issues"]


def labelled_body_case():
    from tools.probe_estimation_v8_native_blocks import labelled_bank_blocks
    from test_estimation_orthographic_blocks import rectangle
    view = {"view_id": "front", "object_id": "one", "page": 1, "width": 1000, "height": 1000,
            "bbox_normalized": [.1, .2, .9, .8], "candidates": [
                rectangle("C01", [100, 100, 500, 200]), rectangle("C02", [500, 100, 900, 200])]}
    planner = labelled_bank_blocks(view=view, faces=[
        {"candidate_id": cid, "role": "drawer"} for cid in ("C01", "C02")])
    assert len(planner["blocks"]) == 1 and isinstance(planner["blocks"][0]["appearances"], dict)
    analyze = {"islands": {"front": "Axonometric view"}, "objects": {"one": {"planner": planner}}}
    geometry = {"objects": {"one": {"printed_dimensions": {}, "blocks": [
        {"block_id": "B01", "measurements": {"width": {"value_mm": 1000}, "depth": {"value_mm": 450}}}]}}}
    return analyze, {"front": view}, geometry


@pytest.mark.parametrize("representation", ["native", "orthographic"])
@pytest.mark.parametrize("observations", [1, 2])
def test_source_bound_worktop_uses_same_owned_body_in_both_planner_formats(representation, observations):
    from tools.estimation_document_components import finalize_surface_dimensions
    from use_cases.estimation_cb_geometry_parts import dimension
    analyze, views, geometry = labelled_body_case()
    if representation == "orthographic":
        analyze["objects"]["one"]["planner"]["blocks"][0]["appearances"] = [
            {"view_id": "front", "bbox": [100, 100, 900, 200]}]
    source = {"view_id": "front", "bbox_normalized": [.18, .25, .82, .3]}
    component = {"id": "issued-component", "object_id": "one", "role": "worktop", "surfaces": [
        {"id": "issued-surface", "observations": [{"source": deepcopy(source)} for _ in range(observations)]}]}
    length = {**dimension(1100, "source_note_dimension", ["SF00086"]), "source_quote": "length 110 cm"}
    thickness = dimension(30, "source_note_dimension", ["SF00087"])
    sizes = {"length": length, "width": dimension(None, "unresolved", ["issued-surface"]), "thickness": thickness}
    prior = deepcopy((analyze, views, geometry, component, length, thickness))
    finalize_surface_dimensions(component, [sizes], geometry, analyze, views, dimension(17, "construction_assumption"))
    assert sizes["width"]["mm"] == 470  # Owning body 450 + existing overhang policy 20.
    assert sizes["width"]["owner"]["component_id"] == "issued-component"
    assert sizes["width"]["unresolved_source"]["mm"] is None
    assert (analyze, views, geometry, component, sizes["length"], sizes["thickness"]) == prior


@pytest.mark.parametrize("ownership", ["absent", "ambiguous"])
def test_missing_or_ambiguous_worktop_body_uses_explicit_norm_not_an_arbitrary_body(ownership):
    from tools.estimation_document_components import finalize_surface_dimensions
    from use_cases.estimation_cb_geometry_parts import dimension
    analyze, views, geometry = labelled_body_case()
    if ownership == "absent":
        geometry["objects"]["one"]["blocks"] = []
    else:
        planner = analyze["objects"]["one"]["planner"]
        planner["blocks"].append({**deepcopy(planner["blocks"][0]), "id": "B02"})
        geometry["objects"]["one"]["blocks"].append(
            {"block_id": "B02", "measurements": {"depth": {"value_mm": 700}}})
    component = {"id": "component", "object_id": "one", "role": "worktop", "surfaces": [
        {"id": "surface", "observations": [{"source": {"view_id": "front", "bbox_normalized": [.18, .25, .82, .3]}}]}]}
    sizes = {"length": dimension(1100, "printed_dimension"), "width": dimension(None, "unresolved")}
    finalize_surface_dimensions(component, [sizes], geometry, analyze, views, dimension(30, "construction_assumption"))
    assert sizes["width"]["mm"] == 600 and sizes["width"]["basis"] == "construction_assumption"
    assert "no uniquely bound" in sizes["width"]["reason"]


def test_bound_shelf_compiles_with_real_labelled_blocks_without_rewriting_confirmed_dimensions():
    analyze, views, geometry = labelled_body_case()
    # This exercises the source binder and Parts compiler, with the actual native
    # producer present, unlike the earlier fixture that omitted objects/planner.
    raw = measured_group([100, 100, 900, 120])
    binding = bind({"components": [raw]}, observed(), {"one": {}}, views=views)
    expected = deepcopy(binding["components"][0]["surfaces"][0]["dimensions"])
    parts = {"objects": {"one": {"blocks": [], "shared_parts": []}}}
    inventory = {"objects": {"one": {"items": [], "source_review_findings": []}}}
    prior = deepcopy((analyze, views, geometry, binding))
    compile_components(parts, inventory, analyze, views, geometry, binding)
    shelves = [part for scope in parts["objects"]["one"]["shared_parts"] for part in scope["parts"]]
    assert len(shelves) == 1 and shelves[0]["role"] == "fixed_open_shelf"
    assert shelves[0]["dimensions"]["length"] == expected["length"]
    assert shelves[0]["dimensions"]["width"] == expected["width"]
    assert (analyze, views, geometry, binding) == prior


def test_native_interior_shelves_survive_a_grouped_reply_and_missing_target_boxes():
    from tools.estimation_document_components import resolve

    rows = []
    for y in (200, 460):
        rows.append({"stage": "front", "role": "fixed_open_shelf", "scope": "block_member",
                     "source": {"page": 1, "view_id": "front", "bbox_normalized": None,
                                "source_text": "internal shelf", "callout_bbox_normalized": [.2, (y - 40) / 1000, .6, y / 1000]}})
    hints = {"role": "fixed_open_shelf", "source": observed()["a"]["source"]}
    inventory = {"objects": {"one": {"source_review_findings": [hints]}},
                 "unassigned_source_findings": rows, "sheets": [{"views": [{"id": "front", "type": "Front elevation"}]}]}
    view = {**physical_views()["front"], "projection": "Front elevation", "bbox_normalized": [0, 0, 1, 1], "candidates": [
        {"id": "upper", "bbox": [100, 200, 900, 210]}, {"id": "lower", "bbox": [100, 460, 900, 470]},
    ]}
    anchor = {"axis": "x", "bounds": [100, 900], "source_id": "bay-span", "label": "800",
              "value_mm": 800, "unit_basis": "mm", "view_id": "front"}
    analyze = {"understanding": {"one": {}}, "islands": {"front": "Front elevation"}}
    geometry = {"objects": {"one": {"printed_dimensions": {"front": [anchor]}}}}

    def invoke(stage, request, validate):
        raw = {"object_id": "one", "role": "fixed_open_shelf", "surfaces": [
            {"observation_ids": ["linked-view:front"],
             "physical_source": {"view_id": "front", "bbox_px": [100, y, 900, y + 10], "candidate_ids": [name]},
             "dimension_notes": []} for name, y in (("upper", 200), ("lower", 460))]}
        return validate({"components": [] if stage.endswith("correction") else [raw]})

    result = resolve(invoke, [], analyze, inventory, {"front": view}, {"front": []}, geometry,
                     lambda *args, **kwargs: {"output_config": {}}, lambda x: x)
    assert len(result["components"]) == 2
    assert len(result["audit"]["native_interior_shelf_ids"]) == 2
    assert [row["surfaces"][0]["dimensions"]["length"]["mm"] for row in result["components"]] == [800, 800]
    assert len({row["id"] for row in result["components"]}) == 2


def test_model_cannot_multiply_shelves_in_a_proved_pull_out_bay_without_distinct_evidence():
    from tools.estimation_document_components import _overlaps_operating_shelf_bay

    physical = {"source": {"view_id": "front", "physical_source": {"bbox_crop_1000": [110, 250, 390, 280]}}}
    support = {"role": "fixed_open_shelf", "source": {"evidence": "several shelves in elevation"}}
    component = {"role": "fixed_open_shelf", "shelf_mounting": "casework",
                 "surfaces": [{"observations": [physical], "supporting_observations": [support]}]}
    planned = {"planner": {"blocks": [{"id": "A", "appearances": {"axon": ["shelf"]}}]},
               "front": {"faces": [{"view_id": "axon", "candidate_id": "shelf", "role": "pull_out_shelf"}]}}
    geometry = {"blocks": [{"block_id": "A", "measurements": {
        "width": {"method": "printed_dimension", "view_id": "front", "axis": "x", "bounds_1000": [100, 400]},
        "height": {"view_id": "front", "axis": "y", "bounds_1000": [150, 500]}}}]}
    assert _overlaps_operating_shelf_bay(component, planned, geometry)
    support["source"]["source_text"] = "fixed shelf"
    assert not _overlaps_operating_shelf_bay(component, planned, geometry)
    support["source"].pop("source_text")
    physical["source"]["physical_source"]["bbox_crop_1000"] = [450, 250, 700, 280]
    assert not _overlaps_operating_shelf_bay(component, planned, geometry)


def test_independent_shelf_callout_targets_survive_and_a_wrong_alias_is_removed():
    from tools.estimation_document_components import _with_leader_shelves
    from use_cases.estimation_cb_parts_coverage import retained_component_callouts

    vid = "front"
    callouts = {"leader_readings": [
        {"id": ident, "role": "fixed_open_shelf", "source_text": "Open shelf"} for ident in ("A1", "A2")]}
    leaders = {ident: {"tips": [{"contours": [cid]}]}
               for ident, cid in (("A1", "upper"), ("A2", "lower"))}
    observations = [{"kind": "printed_callout", "role": row["role"], "source": {
        key: row[key] for key in ("view_id", "annotation_id", "source_text", "tips")
    }} for row in retained_component_callouts(vid, callouts, leaders)]
    assert len(observations) == 2
    inventory = {"objects": {"one": {"observations": observations}}}
    view = {**physical_views()[vid], "bbox_normalized": [0, 0, 1, 1], "projection": "Front elevation",
            "candidates": [{"id": "upper", "bbox": [100, 200, 800, 220]},
                           {"id": "lower", "bbox": [100, 500, 800, 520]}]}
    regions = {"a": {"id": "a", "object_id": "one", "role": "fixed_open_shelf",
                     "source": {"view_id": vid, "page": 1, "source_text": "Open shelf",
                                "bbox_normalized": [.2, .19, .7, .24]}}}
    alias = physical_group("fixed_open_shelf", [100, 320, 800, 340])
    accepted = bind({"components": [alias]}, regions, {"one": {}}, views={vid: view})["components"]
    assert len(accepted) == 1
    _with_leader_shelves(accepted, inventory, {vid: view})
    assert {row["id"] for row in accepted} == {"fixed-shelf:front:upper", "fixed-shelf:front:lower"}


@pytest.mark.parametrize("case", [
    "drawer_edges", "caption_ru", "caption_he", "kitchen", "unknown", "own_contour", "annotated",
    "own_depth", "own_thickness", "other_width", "other_view", "worktop_requirement", "plan", "no_top",
])
@pytest.mark.parametrize("wardrobe", [False, True])
def test_only_identified_dresser_reuses_its_unlabelled_case_top(case, wardrobe):
    from tools.estimation_document_components import _dresser_case_top

    block = dict(envelope=dict(width=dict(mm=1050)), parts=[
        dict(role="drawer_front",instance_ref="v:d"), dict(role="carcass_top")])
    obj = dict(blocks=[block])
    understanding = dict(name="Hallway unit", description="Chest of drawers")
    dims = dict(length=dict(mm=1050))
    source = dict(projection="Front elevation", view_id="v", physical_source=dict(candidate_ids=["d"]))
    surface = dict(observations=[dict(role="physical_feature_region",source=source)],
                   supporting_observations=[dict(role="linked_view_context")])
    component = dict(surfaces=[surface])
    if case.startswith("caption"):
        understanding.update(description="Storage unit", source_requirements=[
            dict(polarity="required", quote="Комод в прихожей" if case=="caption_ru" else "שידת מגירות")])
    elif case == "kitchen":
        understanding["name"] = "Kitchen with drawer unit"
    elif case == "unknown":
        understanding["description"] = "Two columns of drawers"
    elif case == "own_contour":
        source["physical_source"]["candidate_ids"].append("top")
    elif case == "annotated":
        source["annotation_id"] = "note"
    elif case == "own_depth":
        dims["width"] = dict(mm=650)
    elif case == "own_thickness":
        dims["thickness"] = dict(mm=24)
    elif case == "other_width":
        dims["length"]["mm"] = 1090
    elif case == "other_view":
        source["projection"] = "Top view"
    elif case == "worktop_requirement":
        understanding["source_requirements"] = [dict(roles=["shared_worktop"], polarity="required")]
    elif case == "plan":
        component["verified_plan_outline"] = {"length_mm":1050}
    elif case == "no_top":
        block["parts"].pop()
    if wardrobe:
        block["parts"][0]["role"] = "door_front"
        if case not in {"unknown", "kitchen"}:
            understanding.update(name="Wardrobe", description="Tall cabinet")
            if case == "drawer_edges":
                source["physical_source"]["candidate_ids"] = []
    expected = case in {"drawer_edges","caption_ru","caption_he"}
    assert _dresser_case_top(component, obj, understanding, dims) == expected
