"""Regressions for the staged, per-item Front -> Understanding contract."""
from copy import deepcopy
import json

import pytest

from tests.test_labor91_preview import sample
from use_cases.labor9 import detection_input, lab, preview
from use_cases.labor9.labor91 import front_resolution, geometry
from use_cases.labor9.labor91.composition import _interiors
from use_cases import estimation_cb_geometry_parts as cb


def test_one_compact_front_payload_keeps_the_evidence_and_the_images(sample):
    client,scope,blob,*_ = sample
    prepared = preview.prepare(client, scope, blob)
    pack,meta = prepared["pack"],prepared["meta"]
    base = preview.request(pack,meta)
    before = deepcopy(pack)
    ref = pack["media"][0]["view"]
    f = dict(package=meta["package_sha256"], observations=[
        dict(view=ref,index=3,role="drawer",box=[0,0,60,35],motion="pull_out",
             label="",layer="Exterior",cue="drawer",contour="C12")])
    body = preview.request(pack,meta,front=f)
    content = body["messages"][0]["content"]
    data=json.loads(content[0]["text"])
    row, = data.pop("front")
    assert row[:5]==[3,ref,"drawer","Exterior","pull_out"] and row[-1]=="drawer"
    assert data==json.loads(base["messages"][0]["content"][0]["text"])
    assert content[1:]==base["messages"][0]["content"][1:] and pack==before
    with pytest.raises(ValueError,match="foreign Front"):
        preview.request(pack,meta,front=dict(f,package="foreign"))


def test_neighbouring_unselected_view_blocks_extra_context():
    cards=[dict(object_id=k,evidence_page_refs=[dict(page_number=1,source_view_ids=[k])])
           for k in ["a","b"]]
    registry=dict(views=[dict(visual_group_id=k,page_number=1) for k in "abc"])
    assert detection_input.sheet_context(registry,cards,None)=={}


def test_single_selected_item_gets_masked_page_without_unselected_neighbours(tmp_path):
    import pymupdf
    pdf=tmp_path/"drawing.pdf"
    with pymupdf.open() as doc:
        doc.new_page(width=160,height=200)
        doc.save(pdf)
    cards=[dict(object_id="a",evidence_page_refs=[dict(page_number=1,source_view_ids=["v"])])]
    registry=dict(views=[dict(visual_group_id="v",page_number=1)],observations=[],
                  coordinate_frames=[dict(page_number=1,fusion_dimensions=dict(width=160,height=200))])
    notes,overview=detection_input.sheet_context(registry,cards,pdf)[1]
    assert overview and not notes
    registry["views"].append(dict(visual_group_id="ignored",page_number=1))
    assert detection_input.sheet_context(registry,cards,pdf)=={}


def test_section_size_is_local_to_an_unambiguous_caption_and_selection():
    def box(x,y,r,b):
        return dict(top_left_x=x,top_left_y=y,bottom_right_x=r,bottom_right_y=b)
    reg=dict(views=[dict(page_number=1,visual_group_id=k,bbox=box(x,50,x+60,100))
                    for k,x in [("inner",10),("base",80)]],
             observations=[dict(page_number=1,view_ids=[],text=t,id=t,status="retained",bbox=box(x,35,x+50,46))
                           for t,x in [("Shelf section",10),("Floor shelf section",80)]],
             measurements=[dict(view_ids=[k],id=k+"-mm",value_mm=v) for k,v in [("inner",26),("base",185)]])
    before=deepcopy(reg)
    assert detection_input.shelf_sections(reg,{1})[1]["mm"]==26
    assert detection_input.shelf_sections(reg,{2})=={} and before==reg
    reg["measurements"].append(dict(view_ids=["inner"],id="other",value_mm=60))
    assert detection_input.shelf_sections(reg,{1})=={}


def test_surface_stock_does_not_change_hardware_or_wood_imitation():
    from use_cases.estimation_cb_material_demand import _specified_surface
    for label in ("камень","Natural marble","marmo","שיש"):
        assert _specified_surface(dict(role="cabinet_shelf",material_hint=label))=="natural_stone_slab"
        assert _specified_surface(dict(role="hinge",material_hint=label)) is None
    for label in ("MDF stone effect","ЛДСП под мрамор","veneer","stone-look laminate"):
        assert _specified_surface(dict(role="tabletop",material_hint=label)) is None


def test_one_observation_does_not_require_another_box():
    data=dict(elements={"body":dict(scope="make",proposal={}),
                        "bay":dict(scope="make",parent="body",proposal=dict(front_refs=[0]))},
              routing={"scenarios":{"cabinet":{"roots":["body"]}}})
    cites=front_resolution._named_observations(data)
    assert front_resolution._direct_owner(data,{"body"},cites[0])==("body","bay")


@pytest.mark.parametrize("missing",[None,"middle","left"])
def test_local_width_unknown_never_suppresses_neighbouring_shelves(missing):
    members=["left","middle","right"]
    elements={"body":dict(role="cabinet",scope="make")}
    observations,dimensions={},{}
    components=[]
    for i,key in enumerate(members):
        elements[key]=dict(role="section."+key,parent="body",scope="make",
                           source_observations=[key],proposal={"kind":"section"})
        if key!=missing:
            dimensions["section."+key+".width"]=dict(element=key,mm=[900,1200,900][i],
                status="confirmed",refs=[key])
        observations[key]=dict(view="v",box=[100*i,0,100*i+100,250],unit="package_pixels")
        for j in range([2,1,2][i]):
            components.append(dict(view="v",box=[100*i,25+50*j,100*i+100,32+50*j],
                  owner="body",role="internal_shelf",layer="Interior",index=len(components),block="b"))
    g=dict(elements=elements,dimensions=dimensions,confirmed_bindings=dimensions,assumptions={},
           evidence={"labels":[]},observations=observations,frames={"v":dict(width=300,height=250)},
           front_components=components,view_roles={"v":"Front elevation"})
    block=dict(family="cabinet",roots=["body"],members=members,fields={},
               envelope={"width":cb.stock(3000),"depth":cb.stock(380)})
    snapshot=deepcopy(g)
    geometry._sections(g,"b",block)
    assert g==snapshot and len(block["shelf_sections"])==5
    captured=[]
    rows=[dict(role="carcass_side",dimensions=dict(thickness=cb.stock(18))),
          dict(role="carcass_top",dimensions=dict(length=cb.stock(2964)))]
    _interiors(g,"b",block,rows,lambda b,e,parts,note:captured.extend(
        (e,p["dimensions"]["length"]["mm"]) for p in parts))
    expected=[("left",864),("left",864),("middle",1164),("right",864),("right",864)]
    assert captured==[pair for pair in expected if pair[0]!=missing]


def test_group_assignment_only_splits_equal_measurements_once():
    bodies = [dict(ref=k,parent="",kind="section",name="bay") for k in ("a","b")]
    raw = dict(elements=bodies,measurements=[
        dict(element="a / b",ids=["left","right"],axis="width",purpose="section")])
    evidence=dict(readings=[["left",[],"",700],["right",[],"",700]])
    rows=lab._identify(raw,evidence)["measurements"]
    assert [(r["element"],r["ids"]) for r in rows]==[("E1",["left"]),("E2",["right"])]
    evidence["readings"][0][3]=820
    assert lab._identify(raw,evidence)["measurements"][0]["element"]=="?"


def test_only_a_full_local_row_can_supply_overall_span():
    elems,obs,dims={},{},{}
    for eid,x,r,width in [("body",0,1000,0),("a",0,380,800),("b",380,1000,1300)]:
        elems[eid]=dict(parent="body" if width else None,role=eid,scope="make",
                         proposal=dict(kind="section"),source_observations=[eid])
        if width:
            dims[eid+".width"]=dict(element=eid,mm=width,status="confirmed",refs=[eid])
        obs[eid]=dict(view="v",box=[x,0,r,500],unit="relative_1000")
    g=dict(elements=elems,observations=obs,dimensions=dims,confirmed_bindings=dims,assumptions={},
           view_roles={"v":"Front elevation"})
    assert geometry._body_width(g,"body")["mm"]==2100
    obs["b"]["box"][1]=510
    obs["b"]["box"][3]=980
    assert not geometry._body_width(g,"body")
    obs["b"]["box"]=[400,0,1000,500]
    assert not geometry._body_width(g,"body")


def test_scheduled_return_is_its_own_body_without_a_third_shell(monkeypatch):
    from use_cases.labor9 import drawing_evidence
    monkeypatch.setattr(drawing_evidence,"signed_schedule",lambda notes:{
        "main":{"width":(900,[])}, "return":{"width":(500,[]),"depth":(400,[])}})
    raw=dict(elements=[dict(id=k,typed=True,parent=parent,kind=kind,scope="make") for k,parent,kind in
         [("whole","","cabinet"),("side","whole","section"),("main","whole","section"),("s","side","shelf")]],
         measurements=[dict(element=k,id=k,status="usable",axis="width",purpose="overall") for k in ("main","side")])
    evidence=dict(readings=[["main",[],"",900],["side",[],"",400]])
    before=deepcopy(raw)
    elems=drawing_evidence.scheduled_sections(raw,evidence)["elements"]
    assert [x["id"] for x in elems if not x["parent"] and x["scope"]=="make"]==["side","main"]
    assert elems[-1]["parent"]=="side" and raw==before
    evidence["readings"][1][3]=550
    assert drawing_evidence.scheduled_sections(raw,evidence)==raw
    evidence["readings"][1][3]=400
    raw["elements"].append(dict(id="base",kind="plinth",parent="whole",typed=True,scope="make"))
    raw["measurements"].append(dict(id="open",element="side",axis="width",purpose="overall",status="usable"))
    evidence["readings"].append(["open",[],"",500])
    result=drawing_evidence.scheduled_sections(raw,evidence)
    assert [e["id"] for e in result["elements"] if e["scope"]=="make" and not e["parent"]]==["side","main"]
    assert result["elements"][-1]==raw["elements"][-1] and result["measurements"]==raw["measurements"]
    evidence["readings"][-1][3]=700
    assert drawing_evidence.scheduled_sections(raw,evidence)==raw


def test_opposing_face_measurements_cannot_make_another_door_or_panel():
    from use_cases.labor9.labor91 import projected
    entry=dict(boxes={"upper":[2,0,52,45],"lower":[2,45,52,240]},refs=[],indices={"upper":0,"lower":1})
    g=dict(panel_contours={"end":entry},
           readings={"dim":dict(decision=dict(view="end",role="depth",status="confirmed",mm=500))},
           elements={k:dict(proposal=dict(front_refs=[i])) for i,k in enumerate(("a","b"))})
    b=dict(roots=["body"],fields={k:dict(view="face",role="door",claim=k) for k in ("a","b")},
           envelope=dict(depth=cb.dimension(500,"printed_dimension",["dim"]),
                         height=cb.dimension(2400,"printed_dimension",["height"])))
    rows=projected.panel_stacks(g,{"case":b})["case"]
    assert [(r["field"],r["width"]["mm"],r["height"]["mm"])for r in rows]==[("a",500,450),("b",500,1950)]
    # An elevation can already own one of the fields it measures.
    b["fields"]["a"]["view"]="end"
    assert projected.panel_stacks(g,{"case":b})["case"]==rows
    b["fields"]["b"]["role"]="fixed_panel"
    assert projected.panel_stacks(g,{"case":b})["case"]==rows
    assert not projected.panel_stacks(dict(g,panel_contours={"end":dict(boxes=entry["boxes"],refs=[])}),{"case":b})
    g["elements"]["b"]["proposal"]["front_refs"]=[0]
    assert not projected.panel_stacks(g,{"case":b})


def test_slab_has_one_footprint_and_no_implied_solid_stock():
    from use_cases.labor9.labor91 import parts
    g=dict(elements={"s":dict(proposal=dict(typed=True,kind="slab",scope="make",material="Stone"))})
    b=dict(family="standard",roots=["s"],issues=[],fields={},
           envelope=dict(width=cb.stock(2100),height=cb.stock(180),depth=cb.stock(350)))
    row,=parts._recipe(g,b)
    assert row["dimensions"]["thickness"]["mm"] is None and row["material_hint"]=="Stone"
    assert row["dimensions"]["width"]["mm"]==350
    assert "slab_stock_thickness_unknown" in b["issues"]


def test_section_specification_is_not_a_second_count():
    from use_cases.labor9.labor91.composition import _section_shelves
    g=dict(requirements=[dict(element=k,id=k,text=t) for k,t in [
        ("a","One shelf and a recess"),("b","2 shelves"),("c","No shelf"),("d","Optional one shelf")]])
    assert list(_section_shelves(g,{"a","b","c","d"},{"b":[]}))==[("a",1,"a")]
    assert not list(_section_shelves(g,{"a"},{"a":[1]}))


def test_labels_and_leader_follow_physical_cells_independently_of_model_boxes():
    from use_cases.labor9.labor91.projected import place_fields
    frame=dict(width=400,height=200)
    native=dict(origin=(0,0),scale=1,edges=[(x,10,x,100) for x in [10,70,150,230]]+
                [(10,10,230,10),(10,100,230,100),(70,30,230,30),(70,60,230,60),(60,160,390,160)],
                diagonals=[(40,70,60,160),(40,70,36,80),(40,70,48,79)])
    widths={"l":60,"m":80,"r":80}
    g=dict(frames={"v":frame},readings={},fields={},elements={},evidence={"labels":[]})
    b=dict(section_divisions=2,section_widths={},roots=["root"],fields={},outlines={},
           envelope=dict(width=cb.stock(220),height=cb.dimension(15,"scaled_projection")))
    for (key,w),x in zip(widths.items(),[40,110,190]):
        g["readings"][key]=dict(views=["v"],unit="package_pixels",box=[x-5,0,x+5,8])
        b["section_widths"][key]=cb.dimension(w,"printed_dimension",[key])
    for k,label in [("a",[220,180,300,255]),("b",[400,180,500,255]),("c",[700,720,910,785])]:
        g["evidence"]["labels"].append([k,"v",label,""])
        g["fields"][k]=dict(inline_label=k)
        b["fields"][k]=dict(view="v",role="drawer",box=[5,5,70,25],section="r")
    snap=deepcopy(g)
    place_fields(g,b,{"v":native})
    assert g==snap and [f["section"] for f in b["fields"].values()]==["m","r","l"]
    assert b["fields"]["a"]["box"]==[70,30,150,60]
    assert b["envelope"]["height"]["mm"]==90


def test_drawer_recipe_and_check_use_group_count_without_doubling():
    from use_cases.labor9.labor91 import parts, parts_check
    g=dict(elements={"body":dict(role="cabinet",parent=None)},service_access={},source_requirements={},
           working_values={},assumptions={},frames={"v":dict(width=100,height=100)})
    b=dict(family="cabinet",roots=["body"],issues=[],envelope=dict(
        width=cb.stock(1400),height=cb.stock(800),depth=cb.stock(600)),section_widths={"left":cb.stock(500)},
        fields={"d":dict(role="drawer",layer="Interior",section="left",quantity=2,view="v",
            dimensions=dict(width=cb.stock(1400),height=cb.stock(600)))})
    rows=[dict(p,field_id="d",block_id="b") for p in parts._casework(g,b) if p.get("instance_ref")]
    by_id={p["role"]:p for p in rows}
    assert by_id["drawer_box_bottom"]["dimensions"]["length"]["mm"]==440
    assert by_id["drawer_box_bottom"]["quantity"]==2 and by_id["drawer_slide"]["quantity"]==4
    item=dict(field_links={"d":dict(block_id="b",role="drawer",quantity=2)})
    assert not parts_check._component_gaps(item,by_id)
    by_id["drawer_slide"]["quantity"]=2
    assert any(issue["reason"]=="component_quantity" for issue in parts_check._component_gaps(item,by_id))


def test_default_calls_front_then_one_understanding_and_preserves_pending(sample, tmp_path, monkeypatch):
    from tests.test_labor92_runtime import _input
    from use_cases.labor9 import runtime92 as rt
    _,_,blob,facts,provider,_ = sample
    path=tmp_path/"drawing.pdf"
    path.write_bytes(blob)
    stages=[]
    def invoke(stage, body, validate):
        stages.append(stage.split(":")[0])
        if "front:" in stage:
            raise TimeoutError("Front unavailable")
        data=json.loads(body["messages"][0]["content"][0]["text"])
        assert data["front_unavailable"] and data["front"]==[] and data["views"]
        return validate(json.loads(provider.messages.create.return_value.content[0].text))
    monkeypatch.setattr(rt.review,"needs_review",lambda *args:pytest.fail("automatic review"))
    report=rt.build_report(pdf=path,registry=facts,inputs=[_input(facts)],company="company",
                           run="run",user="user",event_id="event",invoke=invoke)
    assert stages==["labor95_front","labor93_understanding"]
    review=report["objects"]["one"]["labor93_review"]
    assert review["skipped"]=="not_requested" and review["pending"] and not review["applied"]


def facing_cards():
    # Each side of one product has a different subdivision of the same span.
    from use_cases.labor9 import plan_sections
    obs=[]
    def mark(x,y,w,h,value):
        obs.append(dict(page_number=1,id="s"+str(len(obs)),view_ids=[],source="native_pdf_text",
                        text=str(value),status="retained",bbox=dict(top_left_x=x-w,top_left_y=y-h,
                        bottom_right_x=x+w,bottom_right_y=y+h)))
    cards={}
    for item,y,widths,depth in [("a",100,[400,800],500),("b",220,[300,600,300],300)]:
        elems={"body":dict(role="cabinet",scope="make",parent=None)}
        sizes,readings={},{}
        x=100
        for index,w in enumerate(widths):
            eid="s"+str(index)
            elems[eid]=dict(role=eid,parent="body",scope="make",proposal={"kind":"section"})
            readings[eid]=dict(views=["v"],box=[x,0,x+10,15])
            sizes[eid+".width"]=dict(mm=w,refs=[eid],element=eid,status="confirmed",role="width")
            mark(x+w/10,y,6,3,w)
            x+=w/5
        mark(132,160 if item=="a" else 240,3,6,depth)
        elems["top"]=dict(role="worktop",scope="make",parent="body",proposal={"kind":"worktop"})
        packet=dict(elements=elems,dimensions=sizes,readings=readings,source=dict(item=item),
                    views={"v":dict(page=1,projection="Front elevation")})
        blocks=dict(sha256="original",blocks={"case":dict(family="cabinet",roots=["body"])},
                    assumed_scope={},pending=[],scope_coverage=dict(unresolved_claims=[]))
        cards[item]=dict(scope=dict(item=item,quantity=2,company="c",run="r",user="u"),
          result=dict(stages=dict(packet=packet,blocks=blocks)),meta=dict(company="c",run="r",
          source_sha256="pdf",registry_sha256="registry",ocr_event_id="ocr"))
    data=plan_sections.marks(dict(unit_context={"effective_unit":"mm"},observations=obs),{1})
    for c in cards.values():
        c["plan_marks"]=data
    return cards


def test_plan_has_one_owner_even_when_both_cards_claim_the_surface():
    from use_cases.labor9 import document_blocks
    cards=facing_cards()
    original=deepcopy(cards)
    combined=document_blocks.reconcile(cards)
    docs={k:v["stages"]["blocks"]["document"] for k,v in combined.items()}
    assert cards==original and docs["a"]["assembly"]==docs["b"]["assembly"]
    assert docs["a"]["assembly"]["depth_mm"]==800 and docs["a"]["assembly"]["width_mm"]==1200
    assert docs["a"]["assembly"]["quantity"]==2
    assert len(docs["a"]["owned"])==1 and not docs["b"]["owned"]
    assert docs["b"]["references"]["top"]["item"]=="a"
    assert document_blocks.reconcile({"b":cards["b"]})=={}
    assert document_blocks.reconcile(dict(reversed(cards.items())))==combined


@pytest.mark.parametrize("fault",["one_side","different_quantity","second_copy","missing_depth","conflicting_width"])
def test_plan_does_not_merge_unrelated_or_incomplete_selections(fault):
    from use_cases.labor9 import document_blocks
    cards=facing_cards()
    marks=cards["a"]["plan_marks"][1]
    if fault=="one_side":
        del cards["b"]
    if fault=="different_quantity":
        cards["b"]["scope"]["quantity"]=1
    if fault=="second_copy":
        marks.extend([("duplicate"+k,mm,[x+800,y,r+800,b]) for k,mm,(x,y,r,b) in marks])
    if fault=="missing_depth":
        marks.pop()
    if fault=="conflicting_width":
        packet=cards["b"]["result"]["stages"]["packet"]
        packet["dimensions"]["s0.width"]["mm"]=350
        packet["dimensions"]["s2.width"]["mm"]=250
    assert not document_blocks.reconcile(cards)


def test_plan_preserves_geometry_when_page_axes_swap():
    from use_cases.labor9 import plan_sections
    cards=facing_cards()
    before,=plan_sections.match(cards)
    for data in cards["a"]["plan_marks"][1]:
        x,y,r,b=data[2]
        data[2][:]=[y,x,b,r]
    after,=plan_sections.match(cards)
    assert before==after


def interrupted_case(widths, *, scope="context", floor=900):
    """Negative widths stand for gaps in the synthetic input only."""
    size=sum(map(abs,widths))
    bay=dict(role="unit",scope="make",source_observations=["outline"])
    elems={"body":bay}
    obs={"outline":dict(box=[0,40,1000,900],unit="relative_1000",view="front")}
    readings={}
    cursor=0
    for i,w in enumerate(widths):
        x=cursor*1000/size
        cursor+=abs(w)
        r=cursor*1000/size
        eid="slot"+str(i)
        elems[eid]=dict(scope=scope if w<0 else "make",role=eid,parent="body",source_observations=[eid],
                        proposal={"kind":"opening" if w<0 else "section"})
        obs[eid]=dict(view="front",box=[x,100,r,floor],unit="relative_1000")
        readings["ref"+str(i)]=dict(views=["front"],source_mm=abs(w),box=[x,940,r,960],
                                    proposal=dict(element=eid,status="usable",axis="width"))
    dims={"unit.width":dict(element="body",status="confirmed",mm=size,refs=["total"])}
    p=dict(elements=elems,views={"front":dict(projection="Front elevation",page=5)},
           dimensions=dims,observations=obs,readings=readings)
    b=dict(family="cabinet",roots=["body"],members=list(elems),issues=[],fields={},
           outlines={"front":[0,40,1000,900]},
           envelope=dict(width=cb.dimension(size,"printed_dimension"),height=cb.stock(2050),depth=cb.stock(430)))
    return p,b


@pytest.mark.parametrize("values,occupied",[
    ([425,-870,975],[425,975]), ([250,500,-800,550,-910,725,300],[750,550,1025]),
    ([-740,420,250],[670]), ([710,-950,710],[710,710])])
def test_floor_interruptions_partition_the_body_without_a_plan(values,occupied):
    from use_cases.labor9 import plan_sections
    from use_cases.labor9.labor91 import parts
    p,b=interrupted_case(values)
    p["readings"]=dict(reversed(p["readings"].items()))
    layout=plan_sections.occupied_runs(p,b,{})
    g=dict(p,working_values={},service_access={},assumptions={},source_requirements={},
           confirmed_bindings={},attributes={},requirements=[])
    geometry._occupied(g,b,layout)
    assert [r["envelope"]["width"]["mm"] for r in b["runs"]]==occupied
    rows=parts._casework(g,b)
    assert [p["dimensions"]["length"]["mm"] for p in rows if p["role"]=="carcass_bottom"]==[
        w-2*parts.SHEET for w in occupied]
    assert sum(p["quantity"] for p in rows if p["role"]=="carcass_side")==len(occupied)*2


@pytest.mark.parametrize("scope,floor",[("host",900),("make",900),("context",710)])
def test_appliances_and_raised_voids_do_not_interrupt_floor_runs(scope,floor):
    from use_cases.labor9 import plan_sections
    p,b=interrupted_case([630,-540,695],scope=scope,floor=floor)
    assert plan_sections.occupied_runs(p,b,{}) is None


def test_plan_depth_is_local_even_for_reversed_views_and_conflicting_depths():
    from use_cases.labor9 import plan_sections
    p,b=interrupted_case([350,550,-750,1150])
    marks=[("a",1150,[109,7,121,13]),("b",750,[299,99,311,105]),("c",900,[464,7,476,13]),
           ("d",415,[60,59,66,71]),("e",650,[410,44,416,56]),("f",720,[300,45,306,57])]
    def result():
        runs=plan_sections.occupied_runs(p,b,{5:marks})["intervals"]
        return [(x["mm"],x.get("depth_mm")) for x in runs if not x["void"]]
    assert result()==[(900,650),(1150,415)]
    marks.append(("unrelated",490,[140,59,146,71]))
    assert result()==[(900,650),(1150,None)]


def test_plan_surface_requires_the_same_element_and_body_at_both_checks():
    part=dict(part_id="p",role="shared_worktop",assembly_id="plan",block_id="case",element_id="lid",quantity=1)
    row=dict(index=0,role="worktop",owner="body",element="lid",label="",status="component")
    src=dict(fields={},independent=dict(observations=[row],rejected=[]))
    item=dict(parts=[part],element_links={"body":dict(part_ids=["p"])})
    item["labor95_front"]=front_resolution.audit(src,item,[dict(index=0,block="case")])
    assert item["labor95_front"]["observations"][0]["part_ids"]==["p"]
    assert not list(front_resolution.component_gaps(item,{"p":part}))
    for wrong in (dict(element_id="other"),dict(block_id="other"),dict(assembly_id=None)):
        incorrect=dict(part,**wrong)
        assert list(front_resolution.component_gaps(item,{"p":incorrect}))
        unmatched=front_resolution.audit(src,dict(item,parts=[incorrect]),[dict(index=0,block="case")])
        assert unmatched["observations"][0]["reason"]=="no_matching_part"


def test_dimensioned_cells_use_local_width_and_share_each_layer_only_once():
    from use_cases.labor9.labor91.projected import place_fields
    p,b=interrupted_case([400,650,550])
    p["readings"]["total"]=dict(box=[170,0,190,9],views=["front"],unit="package_pixels")
    p["readings"]["rise"]=dict(box=[350,73,361,87],views=["front"],unit="package_pixels")
    p.update(frames={"front":dict(width=400,height=200)},evidence={"labels":[]},fields={})
    b["envelope"].update(height=cb.dimension(700,"printed_dimension",["rise"]),
                         width=cb.dimension(1600,"printed_dimension",["total"]))
    native=dict(origin=(0,0),scale=1,edges=[(x,10,x,150) for x in [20,100,230,340]]+
                [(20,y,340,y) for y in [10,90,150]],diagonals=[])
    for k,role,layer,x in [("a","door","Exterior",320),("b","drawer","Exterior",470),
                           ("c","drawer","Interior",355),("d","door","Exterior",740)]:
        p["fields"][k]=dict(inline_label=k)
        p["evidence"]["labels"].append([k,"front",[x,500,x+40,555],""])
        b["fields"][k]=dict(view="front",layer=layer,role=role,box=[0,0,1,1])
    place_fields(p,b,{"front":native})
    for f in b["fields"].values():
        assert f["placement_basis"]=="labelled_cell"
        f["dimensions"]=dict(height=cb.dimension(300,"scaled_projection"))
    assert b["fields"]["a"]["box"]==[100,90,230,150]
    assert b["fields"]["d"]["width_reading"]=="ref2"
    geometry._share_openings(b)
    assert [f["dimensions"]["height"]["mm"] for f in b["fields"].values()]==[150,150,300,300]
    assert b["issues"]==["verify_shared_opening:a,b"]


def test_continuous_header_does_not_restore_a_body_in_a_gap():
    from use_cases.labor9 import plan_sections
    p,b=interrupted_case([760,-880,900,-725,430])
    p["elements"]["cap"]=dict(parent="body",scope="make",role="cap",proposal={"kind":"wall_panel"},
                                source_observations=["cap"])
    p["observations"]["cap"]=dict(view="front",box=[0,40,1000,95],unit="relative_1000")
    p["dimensions"]["cap.height"]=dict(mm=220,refs=["h"],element="cap",status="confirmed")
    p.update(assumptions={},confirmed_bindings=p["dimensions"])
    geometry._occupied(p,b,plan_sections.occupied_runs(p,b,{}))
    assert b["header"]["element"]=="cap"
    assert [r["envelope"]["height"]["mm"] for r in b["runs"]]==[1830]*3
    p["observations"]["cap"]["box"][2]=240
    assert not plan_sections.occupied_runs(p,b,{})["header"]


def test_duplicate_word_and_numeric_counts_refer_to_the_same_section():
    from use_cases.labor9.labor91.composition import _section_shelves
    g=dict(requirements=[dict(element="zone",id=str(i),text=t)
                         for i,t in enumerate(["Four fixed shelves","4 shelves"])])
    assert list(_section_shelves(g,{"zone"},{}))==[("zone",4,"0")]
    g["requirements"][1]["text"]="3 shelves"
    assert not list(_section_shelves(g,{"zone"},{}))


def test_one_surface_seen_in_two_views_is_referenced_without_a_second_delivery():
    part=dict(part_id="surface",role="tabletop",block_id="base",element_id="piece",quantity=1)
    observations=[dict(index=i,view=view,role="worktop",owner="piece",label="",status="component")
                  for i,view in enumerate(("face","side"))]
    source=dict(fields={},independent=dict(observations=observations,rejected=[]))
    item=dict(parts=[part],element_links={"piece":dict(part_ids=["surface"])})
    links=[dict(index=i,block="base") for i in range(2)]
    item["labor95_front"]=front_resolution.audit(source,item,links)
    first,second=item["labor95_front"]["observations"]
    assert first["part_ids"]==["surface"] and second["reference_part_id"]=="surface"
    assert second["status"]=="excluded" and second["reason"]=="repeated_detail"
    assert not list(front_resolution.component_gaps(item,{"surface":part}))
    assert list(front_resolution.component_gaps(item,{"surface":dict(part,element_id="unrelated")}))
    observations[1]["view"]="face"
    assert front_resolution.audit(source,item,links)["observations"][1]["status"]=="pending"
