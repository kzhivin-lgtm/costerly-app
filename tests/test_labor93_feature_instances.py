"""Independent physical slots must survive handoff to the pricing inventory."""
from copy import deepcopy

from use_cases.labor9.labor91.feature_instances import _tray_slots, _mirror_lights, _detached_panels
from use_cases.labor9.labor91.parts_check import composition_check


def test_closed_rims_must_repeat_at_registered_shelves():
    block = dict(fields={str(i):dict(role="pull_out_shelf",view="v",box=[5,y,85,y+8])
                         for i,y in enumerate((30,75,120))})
    cells = [(7,y-13,80,y-1) for y in (30,75,120)]
    def find(boxes):
        return _tray_slots(block,"v",boxes,6,["width"])
    assert len(find(cells))==3
    assert not find(cells[:-1])
    assert not find([*cells,cells[0]])
    assert not find([(7,1,80,29),*cells[1:]])
    block["fields"]["0"]["role"]="drawer"
    assert len(find(cells))==2
    block["fields"]["1"]["pending"]=True
    assert not find(cells)


def test_detached_fascia_needs_unique_isolated_contour():
    import numpy as np
    white = np.ones((200,200),dtype=np.uint8)
    block = dict(envelope=dict(width=dict(mm=640)))
    def find(cells):
        return _detached_panels([("v","case",block,[20,90,180,180],cells,white,4,[])])
    box = (22,10,178,31)
    assert find([box])[0]["height"]["mm"]==84
    assert not find([box,(22,36,178,56)])
    white[9,18]=0
    assert not find([box])


def test_repeated_labels_do_not_multiply_the_light_or_cross_owners():
    m = dict(ref="a",overview="plan",region=[100,100,200,200])
    g = dict(elements={"x":dict(evidence=dict(captions=[dict(ref="a"),dict(ref="b")]))},
             evidence=dict(labels=[[k,"plan",[130,110,180,120],"LED"] for k in "ab"]))
    assert len(_mirror_lights(g,"x",[m]))==1
    assert not _mirror_lights(g,"x",[m,dict(m,ref="b")])
    assert not _mirror_lights(g,"x",[dict(m,overview="other")])


def test_component_count_follows_each_slot_even_when_totals_match():
    slots = [dict(ref=k,owners=["body"],kind="glass_box") for k in ("one","two")]
    parts = [dict(role="glass_box_"+role+"_wall",part_id=k+role,quantity=2,
                  owner_id="body",element_id="zone",instance_ref=k)
             for k in ("one","two") for role in ("end","long")]
    item = dict(parts=parts,feature_instances={"zone":slots},element_links={"zone":dict(
        role="glazing",scope="make",status="linked",part_ids=[p["part_id"] for p in parts])})
    assert composition_check(item)["complete"]
    other = deepcopy(item)
    other["parts"][0]["quantity"]=1
    other["parts"][2]["quantity"]=3
    assert len(composition_check(other)["gaps"])==2
    assert not composition_check(dict(item,parts=parts[:2]))["complete"]
    assert not composition_check(dict(item,parts=parts+[dict(parts[0],part_id="extra")]))["complete"]
    parts[0]["owner_id"]="another"
    assert not composition_check(item)["complete"]


def test_shared_slide_pack_is_counted_once_and_cannot_hide_a_missing_drawer():
    parts = [dict(role=role,part_id=f+role,block_id="body",quantity=n,field_id=f) for f in "ab"
             for role,n in [("drawer_front",1),("drawer_box_side",2),("drawer_box_end",2),("drawer_box_bottom",1)]]
    parts.append(dict(part_id="pack",block_id="body",role="drawer_slide",quantity=4))
    item = dict(parts=parts,field_links={f:dict(block_id="body",role="drawer",part_id=f+"drawer_front")
                                        for f in "ab"})
    assert composition_check(item)["complete"]
    parts[-1]["quantity"]=2
    assert not composition_check(item)["complete"]
    parts[-1]["quantity"]=4
    parts.pop(1)
    assert not composition_check(item)["complete"]


def test_one_gross_pane_cannot_certify_repeated_shelf_glazing():
    item = dict(parts=[dict(role="glass_panel",part_id="pane",quantity=1,element_id="g",block_id="case")],
                field_links={},element_links={"g":dict(role="glazing",scope="make",status="linked",part_ids=["pane"])})
    assert composition_check(item)["complete"]
    for i in ("top","bottom"):
        item["field_links"][i]=dict(role="pull_out_shelf",part_id=i,block_id="case")
        for role,n,pid in [("pull_out_shelf",1,i),("pull_out_shelf_slide",2,i+"slides")]:
            item["parts"].append(dict(part_id=pid,role=role,quantity=n,field_id=i,block_id="case"))
    assert [gap["reason"] for gap in composition_check(item)["gaps"]]==["unresolved_glazing_form"]
