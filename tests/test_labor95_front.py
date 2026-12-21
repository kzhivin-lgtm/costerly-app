"""Independent Front bound to the same card, not a second production inventory."""
import json

import pytest

from tests.test_labor91_preview import sample
from tests.test_labor92_runtime import _input
from use_cases.labor9 import front_ai, runtime92
from use_cases.labor9.labor91 import front_resolution


def obs(**kwargs):
    return dict(dict(view="v1",contour="C01",box=[],role="drawer",layer="Exterior",
                     motion="pull_out",label="label",cue="Drawer"),**kwargs)


def frames():
    return {"v1":dict(width=500,height=300,labels={"label"},boxes={"C01":[20,30,200,100]})}


@pytest.mark.parametrize("change", [dict(view="foreign"),dict(contour="C02"),dict(label="another"),
    dict(contour="",box=[0,0,200,1200]),dict(contour="",box=[True,0,5,5]),dict(box=[2,3,6,9]),
    dict(role="counterfeit"),dict(layer="??"),dict(motion="incorrect"),dict(cue=None)])
def test_foreign_front_observation_isolated(change):
    result=front_ai.validate(dict(observations=[obs(**change),obs()]),frames())
    assert len(result["rejected"])==1
    assert [r["box"] for r in result["observations"]]==[[20,30,200,100]]


@pytest.mark.parametrize("failure",[False,True])
def test_front_before_understanding_and_no_automatic_review(sample,monkeypatch,tmp_path,failure):
    _,_,blob,facts,provider,_ = sample
    path=tmp_path/"one.pdf"
    path.write_bytes(blob)
    seen=[]
    def invoke(stage,body,validate):
        seen.append(stage)
        assert body["model"]=="claude-sonnet-4-6"
        assert "OTHER_LABEL" not in str(body)
        if "review" in stage:
            return validate(dict(corrections=[]))
        if "front:" in stage:
            assert "Contour map v1" in str(body)
            if failure:
                raise TimeoutError()
            return validate(dict(observations=[]))
        data=json.loads(body["messages"][0]["content"][0]["text"])
        assert data["front"]==[] and data.get("front_unavailable",False) is failure
        return validate(json.loads(provider.messages.create.return_value.content[0].text))
    result=runtime92.build_report(pdf=path,registry=facts,inputs=[_input(facts)],company="company",
                                  run="run",user="user",event_id="event",invoke=invoke)
    assert seen==["labor95_front:one","labor93_understanding:one"]
    assert not seen[2:]  # Missing Front data alone is not a contradiction.
    item=result["objects"]["one"]
    assert item["labor95_front"]["pending"] is failure
    if failure:
        assert item["labor93_review"]["cost_unknown"] and item["labor93_review"]["pending"]


def test_glass_box_is_one_slot_even_with_four_walls():
    rows=[dict(index=i,view="v1",role="glass_box",box=[10,6,40,28],owner="glass",status="component")
          for i in range(2)]
    f=dict(independent=dict(observations=rows,rejected=[]),fields={},placements={"f":[10,28,40,30]})
    parts=[dict(part_id=role,role=role,instance_ref="v1:f",quantity=2)
           for role in ("glass_box_end_wall","glass_box_long_wall")]
    item=dict(parts=parts,element_links={"glass":dict(part_ids=[p["part_id"] for p in parts])})
    a,b=front_resolution.audit(f,item)["observations"]
    assert len(a["part_ids"])==2
    assert b["status"]=="pending"


@pytest.mark.parametrize("role",front_ai.ROLES)
def test_preserve_individual_roles(role):
    result=front_ai.validate(dict(observations=[obs(role=role)]),frames())
    assert result["observations"][0]["role"]==role
    assert role in front_resolution.FIELD_ROLES or role in front_resolution.RECIPES or role=="opening"


@pytest.mark.parametrize("text,special",[("Fixed glass shelf",False),("Glass shelf with a notch",True),
    ("Стеклянная полка с вырезом",True),("מדף זכוכית",False),("מדף זכוכית עם קידוח",True)])
def test_glass_shelf_purchasing_and_duplicate_source(text,special):
    from use_cases.labor9.labor91.composition import _labelled_glazing
    from use_cases.estimation_glass_parts import finished_glass_part
    rows=[]
    candidate=dict(role="glass_shelf",view="v",owner="case",label="label",contour="C01",box=[10,100,490,106])
    g=dict(front_components=[candidate,candidate],frames={"v":dict(width=500,height=800)},
           evidence=dict(labels=[["label","v",[150,95,850,115],text]]))
    block=dict(family="display_cabinet",roots=["case"],parts=[],outlines={"v":[0,0,500,800]},
               envelope={k:dict(mm=v,refs=["d"]) for k,v in [("width",1000),("height",1600),("depth",400)]})
    _labelled_glazing(g,{"bid":block},lambda bid,eid,parts,reason:rows.extend(parts))
    pane,=rows
    quoted=finished_glass_part(pane,pane["dimensions"],family="glass",multiplier=1)
    assert pane["role"]=="glass_panel" and quoted["quantity"]==1
    assert quoted["standard_rectangle"] is not special


def test_split_shared_shelf_row_only_with_coherent_bay_spans():
    from types import SimpleNamespace
    from use_cases.labor9.measured_case import _measured_bays
    spans = {k:dict(view="inside",axis="x",lo=l,hi=r,line=700,mm=(r-l)*2)
             for k,l,r in [("left",20,475),("right",495,980)]}
    boxes = {"case":[0,0,1000,900],"left":[20,0,480,900],"right":[490,0,990,900]}
    captions = {"upper":[("word",[145,50,190,68]),("phrase",[100,52,190,72]),("other",[600,52,690,72])],
                "lower":[("second",[600,302,690,322])]}
    obj = SimpleNamespace(box=lambda k,v:boxes[k],elements=boxes,
        records={k:dict(hold=False,possible_same_as=[],scope="review") for k in boxes},
        proposals={k:dict(element=k) for k in spans},ledger={k:dict(status="unresolved") for k in spans},
        labels={ref:("inside",box,"Shelf") for values in captions.values() for ref,box in values})
    def layout():
        return _measured_bays(obj,"case","inside",[0,0,1000,900],spans,2000,captions)
    left,right = layout()
    assert left["levels"]=={"upper":["phrase"]}
    assert right["levels"]=={"upper":["other"],"lower":["second"]}
    obj.records["right"]["scope"]="excluded"
    assert not layout()
    obj.records["right"]["scope"]="review"
    spans["right"]["line"]=200
    assert not layout()
    spans["right"]["line"]=700
    spans["right"]["mm"]=1700
    assert not layout()


@pytest.mark.parametrize("text",["Handles: edge handle","Ручки: торцевые","אופן פתיחה: ידית רוכבת"])
def test_local_hardware_notes_are_scoped_and_deduplicated(text):
    from use_cases.labor9.detection_input import sheet_notes
    row = dict(text=text,view_ids=[],bbox=dict(top_left_x=2,top_left_y=2,bottom_right_x=50,bottom_right_y=12))
    additional = []
    assert sheet_notes([row,row],False,local=additional)==[]
    assert additional==[text]
    additional.clear()
    assert sheet_notes([row],True,local=additional)==[]
    assert not additional


def test_issues_may_cite_several_known_labels_but_cannot_change_scope():
    from use_cases.labor9.group_review import partition
    edit=dict(object_id="one",view="v",kind="issue",target="v",box=[],source="a, b",
              reason="Two labels",value="Check count")
    witnesses={"one":({"v":{"a","b"},"w":{"c"}},{"root"},{"a","b","c"})}
    result=partition(dict(corrections=[edit,dict(edit,source="a, c"),
                      dict(edit,kind="scope",target="root",value="make"),dict(edit,source="a, a")]),witnesses)
    assert result["one"]["proposed"]==[edit]
    assert len(result["one"]["rejected"])==3


def test_front_component_is_checked_even_when_recipe_is_absent():
    from use_cases.labor9.labor91.parts_check import composition_check
    row=dict(role="internal_shelf",index=3,view="v",owner="root",label="caption",status="component")
    front=dict(independent=dict(observations=[row],rejected=[]),fields={})
    item=dict(parts=[],element_links={"root":dict(part_ids=[],scope="review")},field_links={})
    assignment=[dict(row,block="b")]
    item["labor95_front"]=front_resolution.audit(front,item,assignment)
    assert composition_check(item)["gaps"][0]["reason"]=="missing_front_component"
    part=dict(role="cabinet_shelf",part_id="p",block_id="b",front_label="caption",quantity=1)
    item["parts"].append(part)
    item["element_links"]["root"]["part_ids"].append("p")
    item["labor95_front"]=front_resolution.audit(front,item,assignment)
    assert composition_check(item)["complete"]
    for change in (dict(block_id="other"),dict(front_label="foreign"),dict(role="door_front"),dict(quantity=0)):
        item["parts"]=[dict(part,**change)]
        assert not composition_check(item)["complete"]
    item["parts"]=[part]
    rows=item["labor95_front"]["observations"]
    rows.append(dict(rows[0],index=4))
    assert not composition_check(item)["complete"]


@pytest.mark.parametrize("carrier,attachment",[
    ("Hinged door", "Concealed hinges"), ("דלת","צירים נסתרים"),
    ("Дверь с петлями","Мебельные петли"), ("Drawer","Drawer slides"),
    ("Фасад", "Ручка"), ("Cabinet door", "Door handle"),
])
def test_overlapping_hardware_does_not_hide_the_leaf_or_clear_real_duplicates(carrier,attachment):
    import base64
    from io import BytesIO
    from PIL import Image
    from use_cases.labor9 import element_resolution

    png = BytesIO()
    Image.new("L",(100,100),255).save(png,"PNG")
    pack = dict(evidence=dict(labels=[],readings=[]),media=[dict(view="v",png=base64.b64encode(png.getvalue()))])
    def claim(key,kind,box):
        return dict(id=key,name=kind,kind=kind,scope="make",evidence=kind,regions=[dict(view="v",box=box)])
    elements = [claim("leaf",carrier,[10,10,900,900]),claim("fitting",attachment,[10,700,900,920]),
                claim("duplicate",carrier,[12,11,901,900])]
    z = dict(effective=dict(elements={},dimensions={}),source_scope={x["id"]:"review" for x in elements},
             measurements={},claims={})
    element_resolution.resolve(pack,dict(elements=elements,measurements=[]),dict(held={},roles={}),z)
    result=z["element_decisions"]
    assert result["leaf"]["possible_same_as"]==["duplicate"]
    assert result["duplicate"]["possible_same_as"]==["leaf"]
    assert not result["fitting"]["possible_same_as"]


@pytest.mark.parametrize("caption,matched",[
    ("ווי תלייה למעילים",True), ("крючки для одежды",True), ("Coat hooks",True),
    ("мебельная штанга",False), ("מוט תלייה",False), ("Clothes rail",False),
    ("Hanging rail with coat hooks",False), ("מוט תלייה עם ווי תלייה",False),
    ("Штанга и крючки",False), ("Without coat hooks",False), ("крючки или полка",False),
])
def test_rail_requires_distinct_evidence_from_a_counted_hook_row(caption,matched):
    entry=dict(role="coat_hook.a",scope="make",purpose="confirmed",existence="confirmed",
               possible_same_as=[],evidence=dict(captions=[dict(ref="ref",view="inside",placement="inside")]))
    count=dict(basis="regular_row_at_hook_caption",working=4,details=dict(view="inside",marks=[1,2,3,4]))
    data=dict(elements={"a":entry},assumptions={"coat_hook.a.count":count})
    row=dict(view="inside",label="ref")
    labels={"ref":("inside",[1,2,3,4],caption)}
    assert front_resolution._hook_owner(data,row,labels)==("a" if matched else None)
    assert not front_resolution._hook_owner(data,dict(row,view="other"),labels)
    count["working"]=3
    assert not front_resolution._hook_owner(data,row,labels)
    count["working"]=4
    data["elements"]["b"]=dict(entry,role="coat_hook.b")
    data["assumptions"]["coat_hook.b.count"]=count
    assert not front_resolution._hook_owner(data,row,labels)
