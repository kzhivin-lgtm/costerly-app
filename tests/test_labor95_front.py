"""Independent Front bound to the same card, not a second production inventory."""
import json
from threading import Barrier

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
    dict(role="counterfeit"),dict(layer="??"),dict(motion="incorrect"),dict(cue="")])
def test_foreign_front_observation_isolated(change):
    result=front_ai.validate(dict(observations=[obs(**change),obs()]),frames())
    assert len(result["rejected"])==1
    assert [r["box"] for r in result["observations"]]==[[20,30,200,100]]


@pytest.mark.parametrize("failure",[False,True])
def test_concurrent_visual_calls_and_review(sample,monkeypatch,tmp_path,failure):
    _,_,blob,facts,provider,_ = sample
    path=tmp_path/"one.pdf"
    path.write_bytes(blob)
    sync=Barrier(2,timeout=8)
    seen=[]
    def invoke(stage,body,validate):
        seen.append(stage)
        assert body["model"]=="claude-sonnet-4-6"
        assert "OTHER_LABEL" not in str(body)
        if "review" in stage:
            return validate(dict(corrections=[]))
        sync.wait()
        if "front:" in stage:
            assert "Contour map v1" in str(body)
            if failure:
                raise TimeoutError()
            return validate(dict(observations=[]))
        return validate(json.loads(provider.messages.create.return_value.content[0].text))
    result=runtime92.build_report(pdf=path,registry=facts,inputs=[_input(facts)],company="company",
                                  run="run",user="user",event_id="event",invoke=invoke)
    assert sorted(seen[:2])==["labor93_understanding:one","labor95_front:one"]
    assert seen[2:]==["labor93_review:1"]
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
