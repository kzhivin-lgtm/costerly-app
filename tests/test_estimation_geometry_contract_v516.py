from copy import deepcopy
import pytest
import pymupdf
from tools.estimation_block_geometry import printed_spans, tick_spans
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
