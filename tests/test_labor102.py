"""Calculation boundaries independent of client drawings and provider access."""
from copy import deepcopy

import pytest

from use_cases.labor9 import drawing_evidence, group_review, lab, role_evidence, source_requirements
from use_cases.labor9.labor91 import parts, parts_check


def response(ids):
    return dict(views=[dict(view="v")], requirements=[],
                elements=[dict(id="body",regions=[],parent="")],
                measurements=[dict(ids=ids,element="body",role="width",status="usable",basis="")])


EVIDENCE = dict(views=[dict(view="v")],readings=[["a"],["b"],["c"]])


def test_expand_preserves_source_rows_without_promoting_omissions():
    raw=response(["a","c"])
    original=deepcopy(raw)
    result=lab.expand(raw,EVIDENCE)
    assert raw==original
    assert {r["id"]:r["status"] for r in result["measurements"]}=={
        "a":"usable","c":"usable","b":"unresolved"}
    assert lab.expand(result,EVIDENCE)==result


@pytest.mark.parametrize("ids", [[],["a","a"],["other"]])
def test_expand_cannot_create_or_repeat_source_ids(ids):
    rows = lab.expand(response(ids),EVIDENCE)["measurements"]
    assert [r["id"] for r in rows] == ["a","b","c"]
    assert [r["id"] for r in rows if r["status"]=="usable"] == (["a"] if "a" in ids else [])


@pytest.mark.parametrize("parent", ["body","foreign","child"])
def test_bad_parent_does_not_transfer_ownership(parent):
    raw=response(["a"])
    raw["elements"][0]["parent"]=parent
    raw["elements"].append(dict(id="child",parent="body",regions=[]))
    assert lab.expand(raw,EVIDENCE)["elements"][0]["parent"]=="?"


@pytest.mark.parametrize("text", ["Width 1 200 mm; Height 210 cm; Depth 400 mm",
                                  "Ширина 1 200 мм; Высота 210 см; Глубина 400 мм"])
def test_envelope_units_are_local_to_the_label(text):
    assert drawing_evidence.specifications(text)==dict(width=1200,height=2100,depth=400)
    assert not drawing_evidence.specifications(text+"; Width 1150 mm")
    assert not drawing_evidence.specifications("1200 x 2100 x 400")


def test_body_component_is_not_a_second_body():
    assert role_evidence.case_component(dict(kind="cabinet side",name="Left side"))=="panel"
    assert not role_evidence.constituent(dict(kind="cabinet",name="Side cabinet"))


def test_unresolved_part_survives_scope_downgrade_but_boundary_does_not_need_a_part():
    element=dict(scope="review",proposed_scope="make",part_ids=[],status="review")
    obj=dict(parts=[dict(part_id="side",role="carcass_side",quantity=1)],element_links={"feature":element})
    check=parts_check.composition_check(obj)
    assert not check["complete"] and check["gaps"][0]["reason"]=="unresolved_component"
    element["status"]="boundary"
    assert parts_check.composition_check(obj)["complete"]


def test_resolution_only_sees_disputed_views():
    p=dict(readings={"a":dict(views=["first"],decision=dict(status="unresolved")),
                     "b":dict(views=["last"],decision=dict(status="conflicting"))})
    entry=dict(result=dict(stages=dict(packet=p)))
    obj=dict(parts=[{}],labor10_resolution=dict(questions=[]),composition_check=dict(gaps=[]))
    assert group_review.needs_review(entry,obj)
    focus=group_review.focus_views(entry,obj)
    assert focus=={"last"}
    assert group_review._views("x",["x"],{"x":{"first":1,"last":2}},
                               dict(readings=[["a",["first"]],["b",["last"]]],labels=[]),p,focus)==["last"]
    p["readings"]["b"]["decision"]["status"]="unresolved"
    assert not group_review.needs_review(entry,obj)


def test_explicit_handles_stay_on_their_own_fields():
    packet=dict(elements={},evidence=dict(sheet_text=["Дверцы с ручками (без push-pull)."],
                                         labels=[],context=[]))
    req=source_requirements.extract(packet,dict(scenarios={},item_features={}))
    g=dict(source_requirements=req, elements={"lower":{},"knob":dict(
        proposal=dict(scope="make",kind="handle",parent="lower"))},
        fields={"top":dict(evidence=dict(claim="upper")),"base":dict(evidence=dict(claim="lower"))})
    note,=parts.front_requirements(g)
    assert note["fields"]==["base"]
    g["elements"]["knob"]["proposal"]["parent"]="unknown"
    assert not parts.front_requirements(g)
    packet["evidence"]["sheet_text"]=["Дверцы без ручек."]
    assert all(r["polarity"]=="excluded" for r in
               source_requirements.extract(packet,dict(scenarios={},item_features={})).values())


def test_tray_count_does_not_double_existing_parts_or_cross_dividers():
    from use_cases.labor9.labor91 import composition
    g=dict(front_components=[dict(block="b",role="pull_out_shelf",quantity=3,
                                  element="tray",label="label",view="a")])
    b=dict(family="wardrobe",roots=["cab"],envelope=dict(width={},height={},depth={}))
    for role in ("pull_out_shelf","carcass_divider","drawer_bay_divider"):
        b["parts"]=[dict(role=role)]
        composition._specified_trays(g,{"b":b},lambda *args:pytest.fail("duplicate or ungrounded tray"))


@pytest.mark.parametrize("conflict", [False,True])
def test_tier_recovery_requires_distinct_complete_noncompeting_projection(conflict):
    from use_cases.labor9.labor91.front_resolution import _complete_tiers
    boxes=[[0,0,48,98],[52,0,100,98],[0,102,48,200],[52,102,100,200]]
    rows=[dict(owner="c",role="door",status="added",view="partial",index=i,
               box=b,element="upper" if i<2 else "lower",motion="hinged")
          for i,b in enumerate(boxes[:3])]
    fields={i:dict(owner="c",view="partial",sources=[["front_ai",i]]) for i in range(3)}
    el=lambda k:dict(scope="review",possible_same_as=[],source_observations=[k],
                     proposal=dict(kind="door",scope="make",parent="c"))
    data=dict(aspect_checks={"c":dict(ratio=.5)},elements={k:el(k) for k in ("upper","lower")},
              observations={k:dict(view="full",box=v,unit="relative_1000")
                            for k,v in (("upper",[0,0,1000,500]),("lower",[0,500,1000,1000]))},
              view_content={"full":"Exterior"})
    if conflict:
        fields[0]["sources"].append(["measured",1])
    calls=[]
    _complete_tiers(data,{"full":dict(width=100,height=200)},fields,rows,
                    {"full":dict(closed_boxes=boxes)},lambda *args,**kw:calls.append((args,kw)),set())
    if conflict:
        assert not calls and len(fields)==3
    else:
        assert len(calls)==4
        assert [kw["claim"] for _,kw in calls].count("lower")==2
        assert sum(args[5][0]=="closed_front_grid" for args,_ in calls)==1
