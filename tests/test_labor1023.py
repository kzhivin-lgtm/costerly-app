"""Physical identity, coverage and non-destructive review. No external services."""
from collections import Counter
from copy import deepcopy

import pytest

from use_cases.labor9 import front_ai, group_review, runtime92
from use_cases.labor9.labor91 import (composition, front_resolution, geometry, parts,
                                    parts_check, projected)


def measure(mm):
    return dict(mm=mm, basis="printed_dimension", refs=["signed"])


def test_unique_child_binding_without_second_parent_outline():
    child = dict(scope="review", possible_same_as=[], parent=None,
                 proposal=dict(scope="make", kind="door", parent="A"),
                 source_observations=["bound"])
    data = dict(elements={"A":{}, "B":{}, "leaf":child}, observations={
        "bound":dict(view="v",box=[0,0,500,1000],unit="relative_1000")})
    row = dict(box=[0,0,50,200],view="v",contour="c1",role="door")
    frames = {"v":dict(width=100,height=200)}
    def candidates():
        return front_resolution.child_owners(data,frames,["A","B"],row)
    assert candidates()=={"A":"leaf"}
    child["possible_same_as"]=["other"]
    assert not candidates()
    child["possible_same_as"]=[]
    data["elements"]["other"]=deepcopy(child)
    data["elements"]["other"]["proposal"]["parent"]="B"
    assert len(candidates())==2
    child["scope"]="host"
    assert candidates()=={"B":"other"}


def test_local_contour_retained_as_geometry_only_when_other_view_supplied_label():
    v=dict(width=100,height=250,labels=set(),boxes={"a":[5,5,90,230]})
    row=dict(view="v",contour="a",box=[],label="foreign",role="fixed_panel",
             layer="Exterior",motion="fixed",cue="panel")
    result=front_ai.validate(dict(observations=[row]),{"v":v,"plan":dict(v,labels={"foreign"})})
    assert not result["observations"] and len(result["rejected"])==1
    assert result["rejected"][0]["geometry"]==dict(view="v",box=[5,5,90,230],contour="a")
    row["contour"]="foreign"
    assert "geometry" not in front_ai.validate(dict(observations=[row]),{"v":v})["rejected"][0]


@pytest.mark.parametrize("missing",["width","height","depth"])
def test_registered_body_keeps_two_axes_and_marks_one_assumption(missing):
    g=dict(elements={"r":dict(role="cabinet")},dimensions={},blocks={"b":{}},
           confirmed_bindings={}, assumptions={},spatial=dict(vertical_bands=[]))
    axes={"width":814,"depth":493,"height":2070}
    for key,n in axes.items():
        if key!=missing:
            g["dimensions"]["cabinet."+key]=dict(role=key,element="r",status="confirmed",**measure(n))
    b=dict(family="cabinet",roots=["r"])
    env=geometry._envelope(g,b,{},{},[])
    assert env[missing]["basis"]=="construction_assumption"
    assert all(env[k]["mm"]==n for k,n in axes.items() if k!=missing)
    g["dimensions"]["cabinet."+missing]=dict(element="r",role=missing,status="conflicting",**measure(99))
    assert missing not in geometry._envelope(g,b,{},{},[])


def test_disjoint_views_keep_measured_panels_once_and_motion_local():
    env={k:measure(n) for k,n in dict(width=1200,height=900,depth=420).items()}
    def field(v,motion):
        return dict(view=v,owner="x",role="door",motion=motion,layer="Exterior",
                    box=[0,0,60,90],dimensions=dict(width=measure(600),height=measure(900)))
    b=dict(roots=["x"],envelope=env,fields={"a":field("left","hinged"),"b":field("right","unknown")},
           outlines={v:[0,0,120,90] for v in ("left","right")},family="cabinet",issues=[])
    g=dict(elements={"x":dict(role="cabinet",parent=None)},source_requirements={},
           assumptions={},working_values={},service_access={},
           frames={v:dict(width=120,height=90) for v in ("left","right")})
    rows=parts._casework(g,b)
    counts=Counter(r["role"] for r in rows)
    assert counts["carcass_top"]==counts["door_front"]==counts["unresolved_front"]==1
    assert {r["instance_ref"] for r in rows if r["role"]=="hinge"}=={"left:a"}


def test_panel_stack_requires_signed_local_axis_unique_owner_and_closed_stack():
    g=dict(panel_contours={"end":dict(refs=["label"],boxes={"a":[0,0,45,40],"b":[0,42,45,210]})},
           readings={"signed":dict(decision=dict(view="end",role="depth",basis="signed_axes",
                    mm=450,status="confirmed"))},elements={},observations={})
    b=dict(family="cabinet",roots=["case"],fields={},envelope=dict(depth=measure(450),height=measure(2100)))
    def resolve(*others):
        return projected.panel_stacks(g,{"case":b,**dict(others)})
    assert len(resolve()["case"])==2
    assert not resolve(("another",deepcopy(b)))
    g["readings"]["signed"]["decision"]["view"]="other"
    assert not resolve()
    g["readings"]["signed"]["decision"]["view"]="end"
    g["panel_contours"]["end"]["boxes"]["b"][1]=80
    assert not resolve()


def test_signed_chain_respects_recess_and_refuses_non_closing_or_conflicting_marks():
    g=dict(frames={"v":dict(width=300,height=1000)},readings={})
    for i,(n,y) in enumerate(((200,100),(670,535),(130,935))):
        g["readings"][str(i)]=dict(unit="relative_1000",views=["v"],source_mm=n,
            box=[20,y-10,50,y+10],decision=dict(status="unresolved"))
    b=dict(envelope={"height":measure(1000)},outlines={"v":[30,0,260,1000]},fields={})
    for i,(x,y,d) in enumerate(((31,0,198),(31,202,868),(150,202,1000))):
        b["fields"][str(i)]=dict(view="v",role="door",box=[x,y,x+105,d],layer="Exterior",
                                 dimensions=dict(height=dict(mm=d-y,basis="scaled_projection")))
    def heights():
        z=deepcopy(b)
        geometry._row_chain(g,z)
        return [f["dimensions"]["height"]["mm"] for f in z["fields"].values()]
    b["roots"]=["r"]
    g.update(elements={"r":dict(role="cabinet")},dimensions={})
    assert heights()==[200,670,800]
    g["readings"]["2"]["source_mm"]=135
    assert heights()==[198,666,798]
    g["readings"]["2"].update(source_mm=130,decision=dict(status="conflicting"))
    assert heights()==[198,666,798]


def test_shelf_recovery_uses_whole_matching_region_only(monkeypatch):
    monkeypatch.setattr(projected, "_open_levels",
                        lambda row,img: [15,30,45] if row["box"][2]>80 else [])
    g=dict(elements={"body":dict(role="cabinet"),"s":dict(scope="review",source_observations=["z"])},
           frames={"side":dict(width=100,height=80)},observations={
               "z":dict(view="side",unit="relative_1000",box=[0,0,950,1000])},
           front_components=[dict(owner="body",index=1,role="open_shelf",element="s",view="side",
                                  box=[5,3,25,76],basis="shelf_bank")])
    b=dict(roots=["body"],envelope=dict(width=measure(800),depth=measure(490)))
    assert projected.shelf_bays(g,b,{"side":b"."})[0]["levels"]==[15,30,45]
    g["observations"]["z"]["view"]="elsewhere"
    assert not projected.shelf_bays(g,b,{"side":b"."})


def test_independent_shelf_group_and_repeat():
    b=dict(id="case",envelope=dict(depth=measure(490)),shelf_bays=[
        dict(element="other",span=measure(900),view="v",box=[0,0,90,120],upper=None,
             depth=None,levels=[30,70],front_observation=3)])
    rows=[dict(role="carcass_side",dimensions=dict(thickness=measure(18))),
          dict(role="cabinet_shelf",element_id="first")]
    def add(bid,eid,extra,why):
        rows.extend(dict(row,element_id=eid) for row in extra)
    for _ in range(2):
        composition._recovered_shelves(b,rows,add)
    assert sum(r.get("quantity",1) for r in rows if r["role"]=="cabinet_shelf")==3


def test_quantity_checked_per_field():
    x=dict(parts=[dict(part_id="p",role="door_front",quantity=1,field_id="a",block_id="b")],
           field_links={"a":dict(role="hinged_door",block_id="b",part_id="p")})
    assert parts_check.composition_check(x)["complete"]
    for bad in [0,2]:
        x["parts"][0]["quantity"]=bad
        assert not parts_check.composition_check(x)["complete"]


@pytest.mark.parametrize("change",["quantity","material","dimension","new_gap"])
def test_already_partial_review_cannot_destroy_a_sibling(change):
    row=dict(part_id="p",role="hinge",quantity=3,block_id="b",instance_ref="v:f",
             dimensions={"length":measure(300)},material_note={"refs":["q"]})
    before=dict(parts=[row],composition_check=dict(complete=False,gaps=[dict(reason="unrelated")]))
    after=deepcopy(before)
    if change=="quantity":
        after["parts"][0]["quantity"]=1
    elif change=="material":
        after["parts"][0].pop("material_note")
    elif change=="dimension":
        after["parts"][0]["dimensions"]["length"]=measure(220)
    else:
        after["composition_check"]["gaps"].append(dict(reason="missing_part",field="unrelated"))
    def record(obj):
        return {"item":("sig",dict(objects={"item":obj}),{})}
    checks={"item":dict(applied=False)}
    old=record(before)
    result=runtime92._settle_changes(lambda *_:record(after),{"item":1},{"item":2},old,checks)
    assert result is old and not checks["item"]["applied"]


def test_actionable_owner_conflict_focuses_source_instead_of_unrelated_accessory():
    p=dict(readings={},elements={"leaf":dict(source_observations=["o"])},
           observations={"o":dict(view="face")})
    entry=dict(result=dict(stages=dict(packet=p)))
    obj=dict(parts=[{}],labor10_resolution=dict(questions=[]),
             labor95_front=dict(observations=[dict(index=2,view="face",reason="conflicting_owner",
                  role="door",status="pending",contour="k")]),
             composition_check=dict(gaps=[dict(reason="unresolved_front_observation",cause="conflicting_owner",
                                               role="door",observation=2)]))
    assert group_review.focus_views(entry,obj)=={"face"}
    obj["composition_check"]["gaps"][0]["cause"]="competing_appearance"
    assert not group_review.needs_review(entry,obj)


def test_explicit_finish_follows_only_the_unique_located_shelves():
    def scope(key,view):
        return dict(block_id=key,roots=[key],parts=[
            dict(part_id=key+str(i),role="cabinet_shelf",view_id=view) for i in range(3)])
    req=dict(selector="shelf",status="review",polarity="required",kinds=["finish"],
             reasons=["ambiguous_owner"],quote="Open end shelves, oak veneer",refs=["q"],terms=[])
    g=dict(source_requirements={"s":req},evidence=dict(labels=[
        ["l","v",[],"Side view (open shelves)"],["m","z",[],"Internal shelves"]]))
    obj=dict(blocks=[scope("end","v"),scope("main","z")],shared_parts=[])
    def notes():
        items=[]
        parts_check._located_finishes(g,obj,items)
        return items
    assert notes()[0]["scope_ids"]==["end"]
    g["source_requirements"]["echo"]=dict(req,quote="Fronts acrylic\nOpen shelves - oak veneer")
    assert len(notes())==1 and "acrylic" not in notes()[0]["quote"]
    g["source_requirements"]["echo"]["quote"]="Open shelves - ash veneer"
    assert not notes()
    del g["source_requirements"]["echo"]
    req["polarity"]="alternative"
    assert not notes()
    req["polarity"]="required"
    req["quote"]="Upper shelf, oak veneer"
    assert not notes()
    req["quote"]="Open end shelves, oak veneer"
    obj["blocks"].append(scope("second","v"))
    assert not notes()


def test_grouped_quantity_cannot_be_certified_by_one_member():
    obj=dict(parts=[dict(part_id="p",role="door_front",block_id="a",field_id="f1",quantity=1)],
             element_links={"e":dict(status="linked",role="fronts",scope="make",part_ids=["p"],
                                     field_ids=["f1","f2"])},
             field_links={"f1":dict(role="hinged_door",part_id="p",block_id="a")})
    assert any(r.get("reason")=="incomplete_group" for r in parts_check.composition_check(obj)["gaps"])


def test_same_quantity_with_reordered_ids_can_gain_a_component():
    row=dict(part_id="p",role="door_front",field_id="f",block_id="b",quantity=1,
             dimensions={"height":measure(500)},material_note={"refs":["q","r"]})
    def records(rows):
        return {"a":(None,{"objects":{"a":dict(parts=rows,composition_check=dict(complete=True))}},None)}
    new=records([dict(row,part_id="r",material_note={"refs":["r","q"]}),dict(
        part_id="h",role="handle",quantity=1)])
    checks={"a":dict(applied=False)}
    assert runtime92._settle_changes(lambda *_:new,{},{"a":1},records([row]),checks) is new
    assert checks["a"]["applied"]


def test_child_contradicted_by_parent_on_other_registered_elevation_is_not_inherited():
    frames={v:dict(width=100,height=200) for v in ("v","reference")}
    data=dict(elements={"main":dict(source_observations=["parent"]),
                       "leaf":dict(scope="review",possible_same_as=[],parent=None,
                            source_observations=["here","there"],
                            proposal=dict(scope="make",kind="door",parent="main"))},
              observations={k:dict(view=v,unit="relative_1000",box=[x,0,x+400,1000])
                            for k,v,x in [("here","v",0),("there","reference",0),("parent","reference",600)]})
    row=dict(box=[0,0,40,200],view="v",contour="local",role="door")
    assert not front_resolution.child_owners(data,frames,["main"],row)


def test_exact_duplicate_does_not_suppress_closed_grid_and_tier_order_is_irrelevant():
    frames={k:dict(width=200,height=400) for k in ("partial","full")}
    data=dict(source=dict(package="p"),repeats=[],routing=dict(scenarios=dict(cabinet=dict(roots=["case"]))),
              evidence=dict(labels=[]),elements={"case":dict(scope="make",possible_same_as=[],evidence={},
                  source_observations=[],existence="confirmed",role="cabinet")},
              observations={},front_regions={},source_requirements={},aspect_checks={"case":dict(ratio=.5)},
              islands={k:"Front elevation" for k in frames},view_content={k:"Exterior" for k in frames})
    boxes=[[x,y,x+98,y+198] for y in (0,200) for x in (0,100)]
    for i,k in enumerate(("u","l")):
        data["elements"][k]=dict(evidence={},scope="review",role=None,parent=None,possible_same_as=[],
            source_observations=[k+v for v in frames],proposal=dict(scope="make",kind="door",parent="case"))
        for v in frames:
            data["observations"][k+v]=dict(view=v,unit="relative_1000",box=[0,500*i,1000,500*(i+1)])
    for indexes in ([0,1,3,0],[3,0],[1,3,0],[]):
        fields={}
        def add(owner,view,box,unit,role,source,status,motion,claim=None):
            fields[str(len(fields))]=dict(owner=owner,box=box,role=role,view=view,unit=unit,claim=claim,
                status=status,content="Exterior",motion=motion,sources=[source])
        rows=[dict(index=j,box=boxes[i],view="partial",role="door",motion="hinged",layer="Exterior",
                   label="",contour=str(i)) for j,i in enumerate(indexes)]
        front_resolution.integrate(data,frames,fields,add,[],dict(package="p",observations=rows,rejected=[]),
                                   dict(full=dict(closed_boxes=boxes)))
        assert Counter(f["claim"] for f in fields.values())=={"u":2,"l":2}
        assert {f["view"] for f in fields.values()}=={"full"}
        if not indexes:
            assert {f["motion"] for f in fields.values()}=={"unknown"}


def test_existing_local_label_covers_broad_open_bank_but_not_a_foreign_view():
    labels={"id":("a",[],"Open shelving")}
    assert front_resolution.open_bank_label(labels,"a","")=="id"
    assert not front_resolution.open_bank_label(labels,"b","")
    assert not front_resolution.open_bank_label(labels,"b","id")
    assert not front_resolution.open_bank_label(labels,"a","foreign")


def test_labelled_bank_owned_by_whole_section_does_not_require_a_second_element():
    frame = dict(width=200,height=400)
    data=dict(source=dict(package="p"),repeats=[],routing=dict(scenarios=dict(cabinet=dict(roots=["case"]))),
              evidence=dict(labels=[("caption","v",[],"Open shelves")]),aspect_checks={},
              elements={"case":dict(scope="make",possible_same_as=[],evidence={},role="cabinet",
                                     source_observations=["a"],existence="confirmed")},
              observations={"a":dict(view="v",unit="relative_1000",box=[0,0,1000,1000])},
              front_regions={"case":["a"]},source_requirements={},islands={"v":"Side view"},
              view_content={"v":"Interior"})
    row=dict(view="v",layer="Interior",box=[5,10,190,380],role="open_shelf",motion="fixed",
             label="caption",index=0,contour="")
    def read():
        return front_resolution.integrate(data,{"v":frame},{},None,[],
            dict(package="p",observations=[row],rejected=[]),{})["observations"][0]
    assert read().get("basis")=="shelf_bank"
    data["elements"]["case"]["possible_same_as"]=["another"]
    assert not read().get("basis")


def test_unclaimed_tier_needs_registered_grid_and_unique_parent():
    frames={k:dict(width=200,height=400) for k in ("partial","full")}
    data=dict(source=dict(package="p"),repeats=[],routing=dict(scenarios=dict(cabinet=dict(roots=["case"]))),
              evidence=dict(labels=[]),elements={"case":dict(scope="make",possible_same_as=[],evidence={},
                  source_observations=["body"],existence="confirmed",role="cabinet"),
                  "pair":dict(evidence={},scope="review",role=None,parent=None,possible_same_as=[],
                  source_observations=list(frames),proposal=dict(scope="make",kind="door",parent="case"))},
              observations={k:dict(view=k,unit="relative_1000",box=[0,500,1000,1000]) for k in frames},
              front_regions={"case":["body"]},source_requirements={},aspect_checks={"case":dict(ratio=.5)},
              islands={k:"Front elevation" for k in frames},view_content={k:"Exterior" for k in frames})
    data["observations"]["body"]=dict(view="full",unit="relative_1000",box=[0,0,1000,1000])
    boxes=[[x,y,x+98,y+198] for y in (0,200) for x in (0,100)]
    rows=[dict(index=i,box=boxes[i],view="partial",role="door",motion="hinged",layer="Exterior",
               label="",contour=str(i)) for i in [0,1,3]]
    def read():
        fields={}
        def add(owner,view,box,unit,role,source,status,motion,claim=None):
            fields[str(len(fields))]=dict(owner=owner,box=box,role=role,view=view,unit=unit,claim=claim,
                status=status,content="Exterior",motion=motion,sources=[source])
        front_resolution.integrate(data,frames,fields,add,[],dict(package="p",observations=rows,rejected=[]),
                                   dict(full=dict(closed_boxes=boxes)))
        return [f for f in fields.values() if f["view"]=="full"]
    assert Counter(f["claim"] for f in read())=={"pair":2,None:2}
    rows[0]["role"]="drawer"
    assert not read()
    rows[0]["role"]="door"
    data["observations"]["body"]["box"]=[0,500,1000,1000]
    assert not read()


def test_opening_upgrade_keeps_already_signed_panel_size():
    old=dict(part_id="a",quantity=1,field_id="F",role="unresolved_front",dimensions={"width":measure(350)})
    before=runtime92._protected_inventory(dict(parts=[old]))
    assert not before-runtime92._protected_inventory(dict(parts=[dict(old,role="door_front")]))
    assert before-runtime92._protected_inventory(dict(parts=[dict(old,role="door_front",dimensions={})]))


def test_registered_constituent_does_not_suppress_enclosing_body():
    from use_cases.labor9.element_resolution import nested_component
    body=[0,0,600,900]
    strip=[0,805,600,900]
    claims={"parent":dict(parent=""),"child":dict(parent="parent")}
    assert nested_component(claims,{"child":"plinth"},"parent",body,"child",strip)
    assert not nested_component(claims,{"child":"cabinet"},"parent",body,"child",strip)
    assert not nested_component(claims,{"child":"plinth"},"parent",body,"child",body)
    claims["child"]["parent"]=""
    assert not nested_component(claims,{"child":"plinth"},"parent",body,"child",strip)


def test_counted_bank_can_be_split_into_distinct_members_but_not_multiply_each():
    from use_cases.labor9.source_requirements import tray_specification
    data=dict(evidence=dict(sheet_text=["2 pull-out shelves"],labels=[]),front_components=[],
              elements={"case":{}},observations={})
    for i in range(2):
        key=str(i)
        data["elements"][key]=dict(scope="review",source_observations=[key],
            proposal=dict(scope="make",kind="pull_out_shelf",parent="case"))
        data["observations"][key]=dict(view="v",unit="relative_1000",box=[20,200*i,980,200*i+180])
    block=dict(family="cabinet",roots=["case"],parts=[dict(role="carcass_top")],
               envelope=dict(width=measure(1100),height=measure(2100),depth=measure(600)))
    def run():
        result=[]
        composition._specified_trays(data,{"a":block},
            lambda bid,eid,items,reason:result.extend((eid,p["role"],p["quantity"]) for p in items))
        return sorted(result)
    assert run()==[(eid,role,q) for eid in ("0","1")
                   for role,q in [("pull_out_shelf",1),("pull_out_shelf_slide",2)]]
    data["evidence"]["sheet_text"]=["3 pull-out shelves"]
    assert not run()
    data["evidence"]["sheet_text"]=["2 pull-out shelves"]
    data["observations"]["1"]=data["observations"]["0"]
    assert not tray_specification(data)


def test_handles_on_case_are_limited_to_the_intersected_leaf_group():
    data=dict(elements={"body":{},"handles":dict(source_observations=["h"])},
              observations={"h":dict(view="v",unit="relative_1000",box=[400,500,600,800])},fields={})
    for i in range(4):
        k=str(i)
        data["elements"][k]=dict(source_observations=[k],proposal=dict(parent="body"))
        data["fields"][k]=dict(evidence=dict(owner="body",claim=k,role="door"))
        x,y=500*(i%2),400*(i//2)
        data["observations"][k]=dict(view="v",unit="relative_1000",box=[x,y,x+500,y+400])
    assert parts._handle_fields(data,"handles","body")==["2","3"]
    data["observations"]["h"]["view"]="other"
    assert not parts._handle_fields(data,"handles","body")


def test_registered_tier_carries_unique_fixed_shelf_even_without_front_callout():
    g=dict(elements={"a":dict(scope="make"),"s":dict(scope="review",source_observations=["o"],
           proposal=dict(scope="make",kind="fixed_open_shelf",parent="a"))},
           view_content={"inside":"Interior"}, observations={"o":dict(view="inside")},
           readings={"m":dict(proposal=dict(element="s",status="usable"),decision=dict(status="unresolved"),
                              source_mm=320)})
    b=dict(roots=["a"],fields={"f":dict(role="door",dimensions={"height":measure(320)})})
    b["fields"]["f"]["dimensions"]["height"]["refs"]=["m","v"]
    assert composition._tier_shelf(g,b)==("s","inside",["m"])
    g["readings"]["m"]["decision"]["status"]="conflicting"
    assert not composition._tier_shelf(g,b)
    g["readings"]["m"]["decision"]["status"]="unresolved"
    g["elements"]["s"]["proposal"]["parent"]="other"
    assert not composition._tier_shelf(g,b)
    g["elements"]["s"]["proposal"]["parent"]="a"
    g["view_content"]["inside"]="Exterior"
    assert not composition._tier_shelf(g,b)
    g["view_content"]["inside"]="Interior"
    g["readings"]["m"]["proposal"]["element"]="a"
    g["readings"]["inside_mark"]=dict(proposal=dict(element="s",status="duplicate"),
                                       decision=dict(status="unresolved"),views=["inside"],source_mm=320)
    assert composition._tier_shelf(g,b)==("s","inside",["inside_mark","m"])
    g["readings"]["inside_mark"]["views"]=["other"]
    assert not composition._tier_shelf(g,b)


def test_individual_front_readings_in_a_labelled_section_use_physical_board_count(monkeypatch):
    monkeypatch.setattr(projected,"_open_levels",lambda *args:[12,30,48,66])
    g=dict(elements={"body":dict(role="cabinet",scope="make",source_observations=["o"])},
           observations={"o":dict(view="v",unit="relative_1000",box=[50,50,950,920])},
           evidence=dict(labels=[("c","v",[],"Open shelves")]),frames={"v":dict(width=100,height=400)},
           front_components=[dict(view="v",role="internal_shelf",owner="body",index=i)
                             for i in range(3)])
    b=dict(roots=["body"],envelope=dict(width=measure(740),depth=measure(300)))
    result=projected.shelf_bays(g,b,{"v":b"."})
    assert len(result)==1 and len(result[0]["levels"])==4
    g["elements"]["peer"]=dict(g["elements"]["body"])
    assert not projected.shelf_bays(g,b,{"v":b"."})
    del g["elements"]["peer"]
    g["evidence"]["labels"]=[]
    assert projected.shelf_bays(g,b,{"v":b"."})==result
    g["front_components"]=[]
    assert not projected.shelf_bays(g,b,{"v":b"."})


def test_unassigned_cell_may_extend_aligned_outline_but_cannot_create_a_door():
    env=dict(width=measure(900),height=measure(1800))
    fields={"a":dict(box=[0,0,49,46],layer="Exterior",view="v",role="door"),
            "b":dict(box=[51,0,100,46],layer="Exterior",view="v",role="door")}
    g=dict(unassigned_faces={"v":[[51,49,100,200],[105,0,155,200]]})
    boxes={"v":[0,0,100,46]}
    geometry._partial_outlines(g,fields,boxes,env)
    assert boxes["v"]==[0,0,100,200] and len(fields)==2
    boxes["v"]=[0,0,100,46]
    g["unassigned_faces"]["v"]=[[51,49,100,130]]
    geometry._partial_outlines(g,fields,boxes,env)
    assert boxes["v"]==[0,0,100,46]


def test_partial_row_with_a_cropped_neighbour_is_not_scaled_to_full_case_height():
    env=dict(width=measure(800),height=measure(2400))
    fields={k:dict(box=box,layer="Exterior",view="v",role="door",owner="a")
            for k,box in (("a",[15,15,133,115]),("b",[137,15,255,115]))}
    g=dict(unassigned_faces={"v":[[135,119,255,655]]},
           elements={"a":{"cells":[],"role":"cabinet"}},dimensions={},assumptions={},
           spatial=dict(vertical_bands=[]))
    boxes={"v":[15,15,255,115]}
    geometry._partial_outlines(g,fields,boxes,env)
    block=dict(roots=["a"],family="cabinet",fields=fields,outlines=boxes,envelope=env)
    for f in fields.values():
        h=geometry._face_dimensions(g,block,f,{})["height"]
        assert h["mm"]==333 and h["basis"]=="scaled_projection"
    assert len(fields)==2
    assert dict(geometry._calibrations(g,{"x":block}))["v"][0]==800/240


def test_specified_rail_uses_unique_nested_claim_in_absence_of_front():
    from use_cases.labor9 import source_requirements
    quote="Clothes rail"
    note=dict(**source_requirements.interpret(quote),quote=quote,reasons=["unspecified_scope"],
              element_ids=[],origin="sheet",refs=["sheet.1"])
    roots={"a":dict(scope="make",source_observations=["left"]),
           "b":dict(scope="make",source_observations=["right"])}
    rail=dict(scope="review",proposal=dict(kind="rod",parent="a",scope="make"),source_observations=["bar"])
    def region(box):
        return dict(view="inside",unit="relative_1000",box=box)
    g=dict(source_requirements={"note":note},frames={"inside":dict(width=500,height=400)},
           elements=dict(**roots,r=rail),view_content={"inside":"Interior"},
           observations=dict(left=region([10,10,600,990]),right=region([600,10,990,990]),
                             bar=region([10,300,600,335])))
    def run():
        blocks={k:dict(family="cabinet",roots=[k],parts=[dict(role="carcass_side")]) for k in roots}
        found=[]
        def add(b,e,rows,reason):
            blocks[b]["parts"].extend(rows)
            found.extend((b,e,p["role"],p["quantity"]) for p in rows)
        for _ in range(2):
            composition._specified_rail(g,blocks,add)
        return found
    assert run()==[("a","r","wardrobe_rail",1)]
    g["observations"]["right"]=deepcopy(g["observations"]["left"])
    assert not run()
    g["observations"]["right"]=region([600,10,990,990])
    rail["proposal"]["parent"]="b"
    assert not run()
    rail["proposal"]["parent"]="a"
    rail["scope"]="excluded"
    assert not run()
    rail["scope"]="review"
    note["polarity"]="excluded"
    assert not run()
    g["source_requirements"].clear()
    assert not run()
