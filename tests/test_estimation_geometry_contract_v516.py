from copy import deepcopy
import pytest
import pymupdf
from tools.estimation_block_geometry import bind_dimension, printed_spans, span, tick_spans
from tools.estimation_casework_geometry import cabinet_specification_depth, supplement_casework_geometry
from tools.estimation_orthographic_geometry import calibrated_owned_routes, depth_geometry
from use_cases.estimation_geometry_scale import corroborated_scale


@pytest.mark.parametrize("weight",[0,.1,.36,1.2])
@pytest.mark.parametrize("fragmented_tick",[False,True])
def test_native_architectural_ticks_bind_source_labels_independently_of_pen_weight(weight,fragmented_tick):
    doc=pymupdf.open();p=doc.new_page(width=100,height=100)
    p.draw_line((10,50),(90,50),color=(0,0,0),width=weight)
    for x in (10,90):
        if fragmented_tick:
            p.draw_line((x-1,51),(x,50),color=(0,0,0),width=weight)
            p.draw_line((x,50),(x+1,49),color=(0,0,0),width=weight)
        else:p.draw_line((x-1,51),(x+1,49),color=(0,0,0),width=weight)
    view={"bbox_normalized":[0,0,1,1],"width":1100,"height":1100,"view_id":"front","page":1}
    label={"value_mm":800,"original_text":"80","normalized_bbox":{"top_left_x":.45,"top_left_y":.46,"bottom_right_x":.55,"bottom_right_y":.49},
           "label_axis":"x","occurrence_id":"source:80","source_refs":["ocr:1"],"unit_basis":"cm"}
    result=printed_spans(p,view,[label],fragmented=True)
    assert len(result)==1 and result[0]["value_mm"]==800
    assert result[0]["bounds"] == pytest.approx([100,900],abs=1)
    assert result[0]["source_id"]=="source:80" and result[0]["notation"]=="architectural_ticks"
    doc.close()


def test_ticks_without_baseline_cannot_create_a_dimension():
    assert list(tick_spans([((98,502),(102,498)),((898,502),(902,498))],(1000,1000))) == []


def depth_requirement(quote, ref="ocr:record:p1:b0001"):
    return {"kind": "dimension", "polarity": "required", "quote": quote, "source_ref": ref}


@pytest.mark.parametrize(("quote", "depth", "included"), [
    ('עומק הארון 27,5 ס"מ כולל דלתות', 275, True),
    ("Wardrobe depth 0.42 m including fronts", 420, True),
    ("Cabinet depth 360 mm", 360, False),
    ("Глубина шкафа 31 см, включая фасады", 310, True),
])
def test_depth_from_owned_specification_retains_unit_scope_and_citation(quote, depth, included):
    row = depth_requirement(quote)
    result = cabinet_specification_depth([row], {1})
    assert result == {"value_mm": depth, "method": "source_note_dimension", "includes_fronts": included,
                      "sources": [{"source_id": row["source_ref"], "label": quote}]}


def test_conflicting_or_unowned_depth_leaves_the_axis_unresolved():
    direct = depth_requirement("Cabinet depth 380 mm")
    assert cabinet_specification_depth([direct], {2}) is None
    assert cabinet_specification_depth([direct, depth_requirement("Cabinet depth 420 mm")], {1}) is None
    assert cabinet_specification_depth([depth_requirement("Cabinet depth 380–420 mm")], {1}) is None
    assert cabinet_specification_depth([depth_requirement("Cabinet depth 380")], {1}) is None
    assert cabinet_specification_depth([depth_requirement("Cabinet shelf depth 380 mm")], {1}) is None
    assert cabinet_specification_depth([depth_requirement('עומק מדף בארון 38 ס"מ')], {1}) is None


def test_front_geometry_uses_halo_dimension_without_expanding_the_locked_view():
    doc = pymupdf.open()
    page = doc.new_page(width=120, height=100)
    page.draw_line((108, 10), (108, 90), color=(0, 0, 0), width=.1)
    for y in (10, 90):
        page.draw_line((107, y + 1), (109, y - 1), color=(0, 0, 0), width=.1)
    view = {"bbox_normalized": [0, 0, 100 / 120, 1], "width": 1100, "height": 1100, "view_id": "front", "page": 1}
    label = {"value_mm": 800, "original_text": "80", "normalized_bbox": {
        "top_left_x": 1.06, "top_left_y": .48, "bottom_right_x": 1.10, "bottom_right_y": .52,
    }, "label_axis": "y", "occurrence_id": "source:80", "source_refs": ["ocr:1"], "unit_basis": "cm"}
    assert printed_spans(page, view, [label], fragmented=True) == []
    found, = printed_spans(page, view, [label], fragmented=True, dimension_halo=True)
    assert found["bounds"] == pytest.approx([100, 900], abs=1)
    assert found["across"] == pytest.approx(1080, abs=1)
    assert found["source_id"] == "source:80"
    doc.close()


def anchor(value,bounds=(0,1000),axis="x",ident="source:1"):
    return {"axis":axis,"bounds":list(bounds),"value_mm":value,"source_id":ident}


def test_corroboration_rejects_one_bad_label_and_keeps_physical_aspect():
    view={"view_id":"front","width":1000,"height":500}
    values=[anchor(1000),anchor(250,(0,500),"y","height"),anchor(120,(0,120),"x","width2"),anchor(9000,(0,5),"x","bad")]
    assert corroborated_scale(view,{"front":values})[0]==1
    assert corroborated_scale(view,{"front":[anchor(1000),anchor(2000,(0,1000),"y")]}) is None


def rectangle(ident,box):
    l,t,r,b=box
    return {"id":ident,"bbox":box,"area":(r-l)*(b-t),"polygon":[[l,t],[r,t],[r,b],[l,b]]}


@pytest.mark.parametrize(("axis", "ends", "expected"), [
    ("x", [-0.1, 700], [0, 700]),
    ("x", [-2, 1002], [0, 1000]),
    ("x", [2, 700], [2, 700]),
    ("y", [80, 802], [100, 1000]),
])
def test_span_normalizes_endpoints_within_native_crop_margin(axis, ends, expected):
    view = {"view_id": "front", "page": 1, "width": 1000, "height": 800}
    measured = span(view, axis, ends, "first edge", "last edge", ["frame"])
    assert measured["bounds_1000"] == expected
    assert measured["contour_ids"] == ["frame"]


@pytest.mark.parametrize("ends", [[-2.1, 700], [1, 1002.1], [100, 50], [-0.1, 0], [1000, 1001]])
def test_span_rejects_outside_margin_or_empty_visible_intervals(ends):
    view = {"view_id": "front", "page": 1, "width": 1000, "height": 800}
    with pytest.raises(ValueError, match="boundary pair must lie in its source Island"):
        span(view, "x", ends, "first edge", "last edge", ["frame"])


def test_rejected_optional_width_keeps_verified_height_and_specified_depth():
    box = [10, 150, 450, 870]
    block = {"id": "A", "basis": "visible_front_band", "positions": [["door"]],
             "appearances": [{"view_id": "front", "bbox": box}]}
    view = {"view_id": "front", "page": 1, "width": 1000, "height": 1000,
            "candidates": [rectangle("door", box), rectangle("side", [-3, 150, 10, 870])]}
    readings = {}
    supplement_casework_geometry(
        {"blocks": [block]}, {"front": view}, {"front": "Front elevation"},
        {"front": [anchor(1500, (150, 870), "y", "height")]}, readings,
        requirements=[depth_requirement("Wardrobe depth 500 mm")], shared_pages=set(),
        halo_inventory={}, read_halo=lambda *_: [], span=span, bind_dimension=bind_dimension,
    )
    assert readings["A"]["width"]["method"] == "unresolved"
    assert readings["A"]["width"]["value_mm"] is None
    assert readings["A"]["height"]["value_mm"] == 1500
    assert readings["A"]["depth"]["value_mm"] == 500


@pytest.mark.parametrize("auxiliary_projection", [None, "Section"])
def test_resolve_a_direct_front_span_even_when_depth_and_scale_are_unknown(auxiliary_projection):
    box = [100, 150, 450, 870]
    block = {"id": "A", "basis": "visible_front_band", "positions": [["door"]],
             "appearances": [{"view_id": "front", "bbox": box}]}
    view = {"view_id": "front", "page": 1, "width": 1000, "height": 1000,
            "candidates": [rectangle("door", box)]}
    readings = {}
    views = {"front": view}
    projections = {"front": "Front elevation"}
    if auxiliary_projection:
        views["auxiliary"] = {"view_id": "auxiliary", "page": 1}
        projections["auxiliary"] = auxiliary_projection
    supplement_casework_geometry({"blocks": [block]}, views, projections,
                                 {"front": []}, readings,
                                 requirements=[], shared_pages=set(), halo_inventory={"front": [{"label": "height"}]},
                                 read_halo=lambda _, __: [anchor(1500, (150, 870), "y", "face-height")],
                                 span=span, bind_dimension=bind_dimension)
    assert readings["A"]["height"]["value_mm"] == 1500
    assert readings["A"]["width"]["value_mm"] is None
    assert readings["A"]["depth"]["value_mm"] is None


def scene():
    front={"view_id":"front","width":1000,"height":1000}
    plan={"view_id":"plan","width":1000,"height":1000,"candidates":[rectangle("left",[0,0,600,450]),rectangle("right",[600,100,1000,450])]}
    printed={"front":[anchor(1000)],"plan":[anchor(1000)]}
    records={key:{"view":"front","box":box,"lower":False,"plan_refs":[],"extensions":[]}
             for key,box in {"B01":[0,0,350,760],"B02":[600,0,1000,760]}.items()}
    return {"front":front},plan,printed,records


def test_linked_views_recover_distinct_depths_when_footprint_also_contains_an_appliance_niche():
    views,plan,printed,records=scene()
    routes=calibrated_owned_routes(views,plan,records,printed,{"front"})
    assert set(routes)=={"front"}
    depths=[depth_geometry(plan,r,routes["front"],False)[1] for r in records.values()]
    assert [b-a for a,b in depths]==[450,350]


def test_unlinked_views_never_register_merely_by_similar_shape():
    views,plan,printed,records=scene()
    assert calibrated_owned_routes(views,plan,records,printed,set()) == {}


def test_repeated_symmetric_bays_do_not_prove_registration_direction():
    views,plan,printed,records=scene()
    plan["candidates"]=[rectangle("left",[0,0,400,450]),rectangle("right",[600,0,1000,450])]
    records["B01"]["box"][2] = 400
    assert calibrated_owned_routes(views,plan,records,printed,{"front"}) == {}
