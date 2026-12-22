"""Physical and boundary tests. No provider, catalogue writes or legacy decision pipeline."""
from copy import deepcopy
from collections import Counter
import json

import pytest

from agents import compact_json, detection_version
from tests.test_labor91_preview import sample
from tests.test_labor92_runtime import _input
from use_cases import estimation_cb_material_demand as pricing
from use_cases import estimation_parts_check_runtime as pc
from use_cases import estimation_runtime as worker
from use_cases import estimation
from use_cases.labor12 import VERSION, runtime
from use_cases.labor12.demand import BOARDS, FITTINGS
from use_cases.labor12.inventory import inventory
from use_cases.labor12.requests import KINDS, INVENTORY


PACK = dict(mapping={"M1":"original"},frames={"v":{}},evidence=dict(labels=[]),card=dict(object_id="one"))
CAT = dict(company_id="company",families={m[1] for m in [*BOARDS.values(),*FITTINGS.values()]},catalogs={})


def part(ref, kind, parent="", qty=1, size=(0,0,0,0), stock="inherit", **kw):
    return {**dict(ref=ref,kind=kind,name=kind,parent=parent,quantity=qty,mm=list(size),stock=stock,
                   material="",base="",features=[],profile_mm=0,motion="hinged",front=[],view="v",box=[],refs=[],note=""),**kw}


def raw(*members):
    return dict(elements=list(members),context=[],issues=[],shared=[])


def build(data, quantity=1, front=(), pack=PACK):
    source = deepcopy(data)
    obj = inventory(runtime.decode(data,INVENTORY),front,pack)
    assert source == data
    row = _input(dict(source_sha256="source"))
    row["input_payload"]["object"]["quantity"] = quantity
    report = dict(company_id="company",run_id="run",input_ids=["revision"],stage="Parts Check",
                  estimation_version=VERSION,objects={"one":obj},estimate_id="estimate",
                  item_sources={"one":dict(input_id="revision",quantity=quantity)})
    return report,row


def facts(report,row,**kw):
    return pricing.build_cb_material_facts(parts_report=report,input_rows=[row],
                                          catalog_context=CAT,**kw)["one"]


def quantity(f, role):
    return sum(r["quantity"] for r in f["net_demand"] if r["role"]==role)


def check_coverage(rep,f):
    issued = [r["part_id"] for r in rep["objects"]["one"]["parts"]]
    net = f["net_demand"]
    assert issued == [r["part_id"] for r in net]
    assert len(issued)==len(set(issued))
    assert all(bool(p.get("requirement_id")) != bool(p.get("pending")) for p in net)
    assert Counter(x["part_id"] for m in f["materials"] for x in m["part_sources"]) == Counter(
        p["part_id"] for p in net if "pending" not in p)


def test_same_section_distinct_spans_and_independent_platform():
    members = [part("case","case",size=(4000,1600,360,18),stock="veneer",base="mdf"),
               part("mount","mount","case"),part("base","slab",size=(4000,200,360,0),stock="stone")]
    for i,(width,n) in enumerate([(1000,3),(2000,1),(1000,3)]):
        members += [part(str(i),"bay","case",size=(width,0,0,0)),
                    part("s"+str(i),"shelf",str(i),n,(0,0,0,30),"stone",refs=["M1"],box=[1,1,20,20])]
    report,row = build(raw(*members))
    f = facts(report,row)
    check_coverage(report,f)
    assert quantity(f,"carcass_divider")==2 and quantity(f,"mounting_kit")==1
    assert quantity(f,"cabinet_shelf")==7
    shelves = [p for p in f["net_demand"] if p["role"]=="cabinet_shelf"]
    assert [p["length_mm"] for p in shelves]==[964,1964,964]
    assert {p["stock"] for p in shelves}=={"stone"}
    assert {p["thickness_mm"] for p in shelves}=={30}
    assert sum(p["area_m2"] for p in shelves)==pytest.approx(2.75054)
    slab, = (p for p in f["net_demand"] if p["role"]=="platform_slab")
    assert slab["thickness_mm"] is None and slab["area_m2"]==1.44
    assert not report["objects"]["one"]["composition_check"]["complete"]


def wardrobe():
    rows = [part("a","case",size=(1360,2815,600,17),stock="sandwich"),
            part("b","bay","a",size=(1000,0,600,0)),
            part("c","bay","a",size=(600,0,360,0),stock="veneer",base="mdf"),
            part("s","shelf","c",6),part("upper","shelf","b"),part("rail","rail","b"),
            part("shoe","tray","b",2,(940,0,500,17)),part("h","handle","b",2),
            part("void","opening","b",size=(500,150,0,0))]
    for i,h in enumerate([450,450,2215,2365,450,2365]):
        face = "door" if i<4 else "fixed_panel"
        rows.append(part("f"+str(i),face,"b" if i<4 else "c",1,
                         (490 if i<4 else 360,h,0,17),"acrylic_one_sided"))
    return raw(*rows)


def test_explicit_inventory_to_net_finish_and_hardware_without_catalogue():
    report,row = build(wardrobe())
    f = facts(report,row)
    check_coverage(report,f)
    assert quantity(f,"handle")==2 and quantity(f,"hinge")==12
    assert quantity(f,"pull_out_shelf")==2 and quantity(f,"pull_out_shelf_slide")==4
    assert quantity(f,"wardrobe_rail")==1 and quantity(f,"cabinet_shelf")==7
    s, = (p for p in f["net_demand"] if p["element_id"]=="s")
    assert (s["length_mm"],s["width_mm"],s["area_m2"],s["stock"]) == (566,355,1.20558,"veneered_mdf")
    acrylic = [p for p in f["net_demand"] if p["stock"]=="acrylic_one_sided"]
    assert len(acrylic)==6 and sum(p["area_m2"] for p in acrylic)==pytest.approx(3.69860)
    assert all(p["element_id"]!="void" for p in f["net_demand"])


@pytest.mark.parametrize("role",KINDS + ["unfamiliar_component"])
def test_no_physical_role_can_disappear_from_demand(role):
    report,row = build(raw(part("p",role,qty=2,size=(900,650,450,18),stock="plywood")))
    f = facts(report,row)
    check_coverage(report,f)
    if role in ("opening","group","bay","level"):
        assert not f["net_demand"]
    else:
        assert f["net_demand"]


def test_partial_sizes_bad_link_and_no_overlap_are_local():
    observation = dict(count=3,cue="query",role="panel",box=[1,1,3,3],view="v")
    data = raw(part("a","case",size=(930,1700,0,17),stock="mdf",box=[1,1,20,20]),
               part("z","drawer","a",3,box=[850,850,900,900]),
               part("x","other","typo",0),part("b","handle","a",3))
    report,row = build(data,2,[observation])
    f = facts(report,row)
    assert quantity(f,"drawer_front")==6 and quantity(f,"drawer_slide")==12
    assert quantity(f,"handle")==6
    assert next(g["quantity"] for g in f["review_items"] if g["element"]=="Front 0")==3
    assert any(p.get("pending") and p["element_id"]=="x" for p in f["net_demand"])
    check_coverage(report,f)


def test_duplicate_identity_only_and_working_leaf_size():
    face = part("f","door","a",box=[2,2,10,10])
    report,row = build(raw(part("a","case",size=(900,600,400,17),stock="mdf"),
                           face,deepcopy(face),dict(face,ref="g",box=[10,2,18,10]),
                           part("hardware","hinge","f",3)))
    f = facts(report,row)
    assert [p["width_mm"] for p in f["net_demand"] if p["role"]=="door_front"]==[450,450]
    assert quantity(f,"hinge")==5
    assert len(report["objects"]["one"]["element_links"])==4


def test_broken_link_does_not_detach_descendant_or_lose_reused_id():
    report,row = build(raw(part("s","shelf","b",3),part("b","bay","bad",2,(650,0,350,0),"mdf"),
                           part("s","handle","b",2),part("u","group","w"),part("w","tray","u")))
    f = facts(report,row)
    check_coverage(report,f)
    assert quantity(f,"cabinet_shelf")==6 and quantity(f,"handle")==4
    assert next(p for p in f["net_demand"] if p["role"]=="cabinet_shelf")["length_mm"]==616
    assert quantity(f,"pull_out_shelf")==1 and len(f["review_items"])>=3


def test_explicit_common_case_retains_both_contents_and_one_shell():
    packs = {k:dict(PACK,card=dict(object_id=k,quantity=1)) for k in ("first","second")}
    answers = []
    for k in packs:
        source = raw(part("a","case",size=(1440,900,750,18),stock="mdf"),
                     part("p","side","a",2),part(k,"drawer","a",2))
        answers.append(([],source,[],False))
    answers[0][1]["shared"] = [dict(ref="a",cards=list(packs))]
    def totals():
        links = runtime.shared_cases(packs,answers)
        result = Counter()
        for k,(_,data,_,_) in zip(packs,answers):
            for p in inventory(data,[],packs[k],links[k])["parts"]:
                result[p["role"]] += p["quantity"]
        return result
    shared = totals()
    assert shared["carcass_side"]==2 and shared["carcass_top"]==1 and shared["drawer_front"]==4
    answers[0][1]["shared"] = []
    assert totals()["carcass_side"]==4


def test_edit_choices_order_and_identity():
    rep,row = build(raw(part("f","door",qty=2,size=(450,700,0,17),stock="mdf")),3)
    f = facts(rep,row)
    assert quantity(f,"door_front")==6
    gid = f["front_panel_groups"][0]["id"]
    row["input_payload"]["object"]["quantity"] = 1.5
    changed = facts(rep,row,front_panel_choices={"one":{gid:"veneered_mdf"}})
    check_coverage(rep,changed)
    assert quantity(changed,"door_front")==3
    assert changed["net_demand"][0]["stock"]=="veneered_mdf"
    assert rep["objects"]["one"]["parts"][0]["stock"]=="mdf"
    for key in ("input_id","run_id","company_id"):
        broken = deepcopy(row)
        (broken if key=="input_id" else broken["input_payload"])[key] = "foreign"
        with pytest.raises(ValueError):
            facts(rep,broken)


def test_compact_schema_and_front_failure_keep_understanding(sample,monkeypatch,tmp_path):
    _,_,blob,registry,_,_ = sample
    monkeypatch.setattr(detection_version,"DETECTION_1120",True)
    pdf = tmp_path/"source.pdf"
    pdf.write_bytes(blob)
    stages = []
    def invoke(stage,body,validate):
        stages.append(stage)
        wire, inverse = compact_json.prepare(body)
        assert wire!=body and inverse
        if "front:" in stage:
            raise pc.PartsCheckRequestError(stage,"deadline",usage_unavailable=True)
        assert "OTHER_LABEL" not in str(body)
        assert any(c["type"]=="image" for c in body["messages"][0]["content"])
        return validate(raw(part("m","handle",qty=4,view="v1")))
    rep=runtime.build_report(pdf=pdf,registry=registry,inputs=[_input(registry)],company="company",
                             run="run",user="user",event_id="event",invoke=invoke)
    assert stages==["labor12_front:one","labor12_understanding:one"]
    assert rep["objects"]["one"]["cost_unknown"]
    assert rep["objects"]["one"]["parts"][0]["quantity"]==4
    assert not rep["source_inventory_verified"]


def test_direct_demand_through_publication_and_reopen_never_reenters_legacy(monkeypatch):
    from use_cases.labor9.labor91 import document
    from use_cases.labor9 import runtime92
    def forbidden(*a,**kw):
        pytest.fail("legacy decision function called")
    for mod,name in ((document,"reconcile"),(runtime92,"build_report"),
                     (pricing,"build_cb_material_demand"),(pricing,"_project_plywood"),
                     (pricing,"_checked_parts_for_estimate"),(pricing,"_estimated_part_dimensions")):
        monkeypatch.setattr(mod,name,forbidden)
    report,row = build(wardrobe())
    expected = deepcopy(report)
    import pandas as pd
    monkeypatch.setattr(worker,"build_estimation_material_context",lambda *a,**kw:CAT)
    for name in ("fetch_rfq_estimate_material_norm_overrides","fetch_rfq_estimate_material_purchase_overrides"):
        monkeypatch.setattr(worker,name,lambda *a:pd.DataFrame())
    result = worker._calculate_material_plan(client=None,estimate_id="estimate",company_id="company",
                                            parts_report=report,input_rows=[row],review_order=())
    assert report==expected
    plan = result["material_plan"]
    checked = plan["parts_check"]["one"]
    assert len(checked["parts"])==len(checked["net_demand"])==len(report["objects"]["one"]["parts"])
    assert len(checked["parts"])==sum(len(g["rows"]) for g in estimation._element_groups(checked))
    monkeypatch.setattr(worker,"_publish_material_demand_lines",lambda *a,**kw:None)
    monkeypatch.setattr(worker,"persist_material_assumption_fallbacks",lambda **kw:0)
    report["sheet_layout"] = worker.build_sheet_layout(report,plan)
    # This offline adapter feeds the production _full_cost_summary without database writes.
    from use_cases.labor9.labor91.wardrobe import _summary
    context = dict(settings=dict(production_monthly_hours=160,vat_percent=18),monthly={},plan=plan,
                   machinery={},parts=dict(status="ready",payload=json.dumps(report)),labor_hourly_rate=100)
    summary = _summary(report,result["facts_by_object"]["one"],context,"company")
    monkeypatch.setattr(estimation,"apply_material_plan_allocations",
                        lambda *a,saved_summaries,**kw:saved_summaries.update(one=summary))
    saved = []
    monkeypatch.setattr(worker,"upsert_rfq_estimate_material_plan",lambda *a,**kw:saved.append(kw["plan_payload"]))
    worker._build_and_persist_material_plan(client=None,estimate_id="estimate",company_id="company",
                                           parts_report=report,input_rows=[row],calculation=result)
    assert saved[0]["calculation_version"]=="labor12.3"
    assert not [i for i in saved[0]["labor92_check"]["issues"] if i["code"]!="layout"]
    assert saved[0]["status"]=="needs_review"
    assert json.loads(json.dumps(saved[0]))["parts_check"]["one"]["net_demand"]==checked["net_demand"]
    from use_cases.labor12.settlement import reconcile
    damaged = deepcopy(plan)
    allocation = next(a for a in damaged["object_material_costs"] if a["cost_ex_vat"] is not None)
    allocation["cost_ex_vat"] += 1
    audit = reconcile(report,dict(plan=damaged,facts=result["facts_by_object"],summaries={"one":summary}))
    assert audit["partial"] and any(i["code"]=="allocation_cost" for i in audit["issues"])


def test_whole_order_edit_uses_saved_counts_even_for_a_third(monkeypatch):
    import pandas as pd
    from unittest.mock import Mock
    report,row = build(wardrobe())
    monkeypatch.setattr(worker,"build_estimation_material_context",lambda *a,**kw:CAT)
    for name in ("fetch_rfq_estimate_material_norm_overrides","fetch_rfq_estimate_material_purchase_overrides"):
        monkeypatch.setattr(worker,name,lambda *a:pd.DataFrame())
    plan = worker._calculate_material_plan(client=None,estimate_id="estimate",company_id="company",
                  parts_report=report,input_rows=[row],review_order=())["material_plan"]
    source = deepcopy(plan["parts_check"]["one"]["net_demand"])
    monkeypatch.setattr(worker,"_saved_material_inputs",lambda *a,**k:pytest.fail("Unrelated storage read"))
    monkeypatch.setattr(worker,"fetch_rfq_estimate_material_plan",lambda *a:pd.DataFrame([dict(plan_payload=plan)]))
    monkeypatch.setattr(worker,"fetch_rfq_object_estimates",lambda *a:pd.DataFrame(
        [dict(object_id="one",quantity=plan["object_quantities"]["one"])]))
    for name in ("upsert_rfq_estimate_material_plan","delete_rfq_estimate_material_purchase_overrides",
                 "update_rfq_detected_object","update_rfq_object_estimate_quantity"):
        monkeypatch.setattr(worker,name,Mock(return_value=None))
    monkeypatch.setattr(estimation,"apply_material_plan_allocations",Mock(return_value=None))
    for n in (3,1):
        plan = worker._recalculate_edited_material_lines(None,"estimate","run","company",
                                                           set(),set(),{"one":n},{},{})
        net = plan["parts_check"]["one"]["net_demand"]
        assert [p["quantity"] for p in net]==[n*p["quantity"] for p in source]
    assert net==source


def test_selected_stock_does_not_change_inventory_or_fill_an_unknown_thickness():
    report,row = build(raw(part("a","shelf",size=(927,0,415,0),stock="stone"),
                           part("b","other",qty=2,stock="unknown")))
    result = pricing.calculate_cb_materials(parts_report=report,input_rows=[row],catalog_context=CAT,
                                           size_all_sheets=True)
    saved = result["material_plan"]["parts_check"]["one"]
    assert saved["parts"][0]["thickness_mm"] is None
    assert saved["net_demand"][0]["area_m2"]==pytest.approx(.384705)
    assert saved["net_demand"][1]["pending"] and saved["parts"][1]["quantity"]==2
    assert result["material_plan"]["status"]=="needs_review"


def test_understanding_failure_is_local_and_never_retried(sample,tmp_path):
    _,_,blob,registry,_,_ = sample
    rows = [_input(registry),_input(registry)]
    rows[1]["input_id"] = "revision2"
    rows[1]["input_payload"]["object"]["object_id"] = "two"
    pdf = tmp_path/"source.pdf"
    pdf.write_bytes(blob)
    stages = []
    def invoke(stage,body,validate):
        stages.append(stage)
        if "front:" in stage:
            return validate(dict(observations=[dict(view="v1",role="panel",box=[],contour="",count=3,cue="")]))
        if stage.endswith(":one"):
            raise pc.PartsCheckRequestError(stage,"incomplete_response")
        return validate(raw(part("m","handle",qty=4,view="v1",front=[0])))
    report=runtime.build_report(pdf=pdf,registry=registry,inputs=rows,company="company",
                                run="run",user="user",event_id="event",invoke=invoke)
    assert len(stages)==len(set(stages))==4
    assert report["objects"]["one"]["inventory_issues"][1]["quantity"]==3
    assert report["objects"]["two"]["parts"][0]["quantity"]==4
    result=pricing.calculate_cb_materials(parts_report=report,input_rows=rows,catalog_context=CAT,
                                          size_all_sheets=True)
    assert result["material_plan"]["status"]=="needs_review"
    assert not result["facts_by_object"]["one"]["parts"]
    assert result["facts_by_object"]["two"]["net_demand"][0]["quantity"]==8


def test_same_view_at_different_angles_changes_only_source_coordinates():
    from use_cases.labor12.evidence import local_box
    from use_cases.estimation_source_images import overlay_box
    for angle in (0,90,180,270):
        crop = local_box([50,100,150,200],[0,0,200,400],angle)
        assert overlay_box(crop,dict(width=1000,height=1000),dict(rotate=angle),
                           dict(width=200,height=400))==[50,100,150,200]


def test_legacy_entry_points_are_unreachable_from_new_modules():
    import ast
    from pathlib import Path
    for source in Path(runtime.__file__).parent.glob("*.py"):
        tree = ast.parse(source.read_text())
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom):
                module = node.module or ""
                if module=="use_cases.labor9":
                    assert [x.name for x in node.names]==["preview_enabled"]
                else:
                    assert not module.startswith(("use_cases.labor9.", "use_cases.labor10", "tools."))
            if isinstance(node,ast.Import):
                assert not any(x.name.startswith(("use_cases.labor9","use_cases.labor10","tools."))
                               for x in node.names)


def test_production_uses_issued_counts_and_order_once(monkeypatch):
    from use_cases import block_assembly, preparation_packing, additional_assembly
    from use_cases.part_coating import calculate_part_coating
    def forbidden(*args,**kw):
        pytest.fail("legacy set reconstruction")
    monkeypatch.setattr(block_assembly,"_block_operations",forbidden)
    monkeypatch.setattr(preparation_packing,"node_descriptor",forbidden)
    data = raw(part("c","case",size=(1050,1200,500,17),stock="mdf"),
               part("d","door","c",2,(500,1000,0,20),"veneer",base="mdf"),
               part("m1","mirror","c",1,(200,300,0,5)),
               part("m2","mirror","c",1,(200,300,0,5)))
    report,row = build(data,3)
    assembly = block_assembly.calculate_block_assembly(report,object_id="one")
    counts = {op["operation"]:op["quantity"] for op in assembly["blocks"][0]["operations"]}
    assert counts["carcass"]==1 and counts["door_fitting"]==2 and counts["hinge_and_plate"]==6
    assert len(additional_assembly.calculate_additional_assembly(report,object_id="one")["rows"])==2
    assert len(preparation_packing.packing_units(report["objects"]["one"]))==1
    f = facts(report,row)
    plan = dict(lines=[],object_quantities=dict(one=3),parts_check=dict(one={}),
                front_panel_groups=dict(one=f["front_panel_groups"]),front_panel_choices={})
    result = calculate_part_coating(plan,object_id="one",machinery={"availability":{"finish_wet_spray_booth":"in_house"}})
    assert result["area_m2"]==pytest.approx(6.36) and result["parts"][0]["quantity"]==6


def test_per_view_contours_are_hints_and_understanding_owns_occurrences(sample, tmp_path, monkeypatch):
    from use_cases.labor12.evidence import prepare
    from use_cases.labor12.requests import request
    _,_,blob,reg,_,_ = sample
    pdf = tmp_path/"drawing.pdf"
    pdf.write_bytes(blob)
    pack = prepare(pdf,reg,[_input(reg)],"company","run")["one"]
    media, = pack["media"]
    assert media["front"]
    view = media["view"]
    frame = media["front"]
    label,coords = next(iter(frame["contours"].items()))
    x,y,r,b = coords
    content = request(pack)["messages"][0]["content"]
    assert [r["type"] for r in content]==["text","text","image","text","image","text"]
    assert json.loads(content[-1]["text"])["views"][view][label]==[round(x),round(y),round(r-x),round(b-y)]
    # Same local label in another projection, plus an unlocated field and a manual box.
    pack["media"].append(dict(media,view="reverse",front=dict(frame,contours={label:[0,0,55,45]})))
    observations = [dict(view=view,role="door",contour=label,box=[],cue="seam"),
                    dict(view="reverse",role="door",contour=label,box=[],cue="other view"),
                    dict(view=view,role="fixed",contour="?",box=[750,0,980,800],cue="return"),
                    dict(view=view,role="unknown",contour="",box=[],cue="side")]
    calls = []
    monkeypatch.setattr(detection_version,"DETECTION_1120",True)
    def invoke(stage,body,validate):
        calls.append(stage)
        wire,inverse = compact_json.prepare(body)
        assert inverse and wire!=body
        if "front:" in stage:
            assert "count" not in body["output_config"]["format"]["schema"]["properties"]["observations"]["items"]["properties"]
            return validate(dict(observations=observations))
        context = json.loads(body["messages"][0]["content"][0]["text"])
        assert [row[3] for row in context["front"]]==[
            [round(n*1000/w) for n,w in zip(coords,frame["size"]*2)],
            [0,0,round(55e3/frame["size"][0]),round(45e3/frame["size"][1])],
            [750,0,980,800],[]]
        assert "OTHER_LABEL" not in str(body)
        return validate(raw(part("d","door",size=(460,1200,18),front=[0,1]),
                            part("s","fixed_panel",size=(330,1200,18),front=[2,3]),
                            part("x","handle",front=[99])))
    front,answer,errors,unknown = runtime.read(pack,invoke)
    assert len(calls)==2 and not errors and not unknown
    assert len(front)==4
    obj = inventory(answer,front,pack)
    assert [p["role"] for p in obj["parts"]]==["door_front","hinge","fixed_panel","handle"]
    assert any(i["reason"]=="Unknown Front reference" for i in obj["composition_check"]["gaps"])


def test_two_local_levels_recess_perpendicular_shelves_and_single_case():
    data = raw(part("body","case",size=(1360,2815,600,17),stock="sandwich"),
               part("main","bay","body",size=(1000,0,0,0)),
               part("end","bay","body",size=(360,0,0,0)),
               part("top","group","main",size=(0,450,0,0)),
               part("lower","group","main",size=(0,2365,0,0)),
               part("u","door","top",2,(0,0,17),stock="acrylic_one_sided"),
               part("l","door","lower",size=(0,0,17),stock="acrylic_one_sided"),
               part("void","opening","l",size=(500,150,0,0)),
               part("r","door","lower",size=(0,0,17),stock="acrylic_one_sided"),
               part("h1","handle","l"),part("h2","handle","r"),
               part("fixed1","fixed_panel","end",size=(360,450,17),stock="acrylic_one_sided"),
               part("fixed2","fixed_panel","end",size=(360,2365,17),stock="acrylic_one_sided"),
               part("sideview","group","end",size=(600,0,360,0)),
               part("s","shelf","sideview",6,(0,0,18),"veneer",material="Oak"),
               part("rail","rail","main"),part("trays","tray","main",2,(940,500,17)),
               part("upper","shelf","main",size=(0,0,17)))
    report,row = build(data)
    f = facts(report,row)
    check_coverage(report,f)
    assert len(report["objects"]["one"]["blocks"])==1
    assert quantity(f,"carcass_divider")==1 and quantity(f,"carcass_side")==2
    assert quantity(f,"door_front")==4 and quantity(f,"fixed_panel")==2
    assert quantity(f,"handle")==2 and quantity(f,"hinge")==12
    assert quantity(f,"cabinet_shelf")==7 and quantity(f,"wardrobe_rail")==1
    assert quantity(f,"pull_out_shelf_slide")==4 and quantity(f,"pull_out_shelf")==2
    acrylic = [p for p in f["net_demand"] if p["stock"]=="acrylic_one_sided"]
    assert sum(p["area_m2"] for p in acrylic)==pytest.approx(3.7534)
    assert [(p["width_mm"],p["length_mm"]) for p in acrylic if p["role"]=="door_front"]==[
        (500,450),(500,2215),(500,2365)]
    veneer, = [p for p in f["net_demand"] if p["stock"]=="veneered_mdf"]
    assert veneer["quantity"]==6 and veneer["area_m2"]==1.20558
    assert not any(p["element_id"]=="void" for p in f["net_demand"])


@pytest.mark.parametrize("size",[(420,1930,18),(420,1930,18,18),(18,1930,420,18)])
def test_side_cut_does_not_turn_into_a_strip_or_add_a_partition_between_levels(size):
    report,row = build(raw(part("a","case",size=(860,1930,420,18),stock="mdf"),
                           part("b","bay","a",size=(860,980,420,0)),
                           part("c","bay","a",size=(860,950,420,0)),
                           part("d","side","a",2,size)))
    f = facts(report,row)
    assert quantity(f,"carcass_divider")==0
    side, = [p for p in f["net_demand"] if p["role"]=="carcass_side"]
    assert (side["quantity"],side["length_mm"],side["width_mm"],side["thickness_mm"])==(2,1930,420,18)


def test_known_leaf_and_proportions_share_only_remaining_span():
    data = raw(part("level","group",size=(1400,740,0,0)),
               part("p","fixed_panel","level",size=(200,740,17)),
               part("x","door","level",size=(0,0,17),box=[100,20,300,950]),
               part("y","door","level",size=(0,0,17),box=[350,20,750,950]))
    f = facts(*build(data))
    assert [p["width_mm"] for p in f["net_demand"] if p["role"]=="door_front"]==[400,800]


@pytest.mark.parametrize("explicit", [False,True])
def test_suspended_veneered_case_and_built_up_slab(explicit):
    members = [part("body","case",size=(4000,1600,360,18),stock="veneer",
                    features=["wall_hung"],material="Oak"),
               part("base","slab",size=(4000,200,360,30),stock="stone",
                    features=["exposed_front","exposed_left","exposed_right"])]
    if explicit:
        members.append(part("kit","mount","body"))
    for i,(width,n) in enumerate([(1000,3),(2000,1),(1000,3)]):
        members += [part(str(i),"bay","body",size=(width,0,0,0)),
                    part("s"+str(i),"shelf",str(i),n,(0,0,30),"stone")]
    report,row = build(raw(*members))
    f = facts(report,row)
    check_coverage(report,f)
    assert quantity(f,"mounting_kit")==1 and quantity(f,"carcass_divider")==2
    assert quantity(f,"cabinet_shelf")==7
    assert quantity(f,"platform_slab")==1 and quantity(f,"stone_return")==3
    assert [m["specification"]["surface"] for m in f["materials"] if m["material_role"]=="carcass_sheet"]==["veneer_two_sided"]
    assert all(p["stock"]!="ldsp" for p in f["net_demand"])
    base = [p for p in f["net_demand"] if p["element_id"]=="base"]
    assert sum(p["area_m2"] for p in base)==pytest.approx(2.384)
    assert sum(p["area_m2"] for p in f["net_demand"] if p["role"]=="cabinet_shelf")==pytest.approx(2.75054)
    assert {p["thickness_mm"] for p in base}=={30}
    assert report["objects"]["one"]["packing_units"][1]["dimensions_mm"]==dict(width=4000,height=200,depth=360)


@pytest.mark.parametrize("height,stock,features,expected",[
    (40,40,[],40), (80,80,[],None), (80,0,["solid_stone"],80), (80,80,["solid_stone"],80),
    (150,0,["exposed_front"],None)])
def test_stone_profile_convention_preserves_explicit_solid_stock(height,stock,features,expected):
    f = facts(*build(raw(part("x","slab",size=(1700,height,310,stock),stock="engineered_stone",features=features))))
    slab, = [p for p in f["net_demand"] if p["role"]=="platform_slab"]
    assert slab["thickness_mm"]==expected
    assert quantity(f,"stone_return")==int("exposed_front" in features)


def test_explicit_substrate_finish_pair_is_one_quote():
    f = facts(*build(raw(part("a","shelf",size=(800,390,19),stock="veneer",base="plywood"))))
    line, = f["net_demand"]
    assert line["area_m2"]==.312 and line["stock"]=="veneer_on_plywood" and line["pending"]
    assert not f["materials"]


@pytest.mark.parametrize("version", ["labor12", "labor12.1"])
def test_labor12_saved_report_stays_on_direct_inventory_path(version):
    report,row = build(wardrobe())
    report["estimation_version"]=version
    f = facts(report,row)
    check_coverage(report,f)
    assert quantity(f,"hinge")==12 and quantity(f,"handle")==2


@pytest.mark.parametrize("explicit", [True,False])
def test_shared_case_keeps_one_suspension_including_a_return_view_specification(explicit):
    packs = {k:dict(PACK,card=dict(object_id=k,quantity=1)) for k in ("first","second")}
    answers = []
    for k in packs:
        source = raw(part("a","case",size=(1600,900,410,0),stock="mdf",
                          features=["wall_hung"] if k=="second" else []))
        if explicit and k=="second":
            source["elements"].append(part("m","mount","a",2))
        answers.append(([],source,[],False))
    answers[1][1]["shared"] = [dict(ref="a",cards=list(packs))]
    common = runtime.shared_cases(packs, answers)
    kits = [p for k,(_,data,_,_) in zip(packs,answers)
            for p in inventory(data,[],packs[k],common[k])["parts"] if p["role"]=="mounting_kit"]
    assert len(kits)==1 and kits[0]["quantity"]==(2 if explicit else 1)
    assert kits[0]["wall_mount"]


def test_failed_geometry_still_supplies_masked_crops_and_unlocated_fields(sample,monkeypatch,tmp_path):
    from use_cases.labor12 import evidence,requests
    _,_,blob,registry,_,_ = sample
    pdf = tmp_path/"source.pdf"
    pdf.write_bytes(blob)
    def unreadable(*args):
        raise ValueError("no optional overlay")
    monkeypatch.setattr(evidence,"front_crop",unreadable)
    pack = evidence.prepare(pdf,registry,[_input(registry)],"company","run")["one"]
    body = requests.request(pack)
    assert len([b for b in body["messages"][0]["content"] if b["type"]=="image"])==1
    obs = dict(view="v1",role="mirror",box=[],cue="",contour="C03")
    assert requests.locate_front(pack,[obs])==[obs]
    assert "OTHER_LABEL" not in str(body)


def test_horizontal_cut_and_section_height_have_independent_fields():
    data = raw(part("x","slab",size=(2870,425,20),stock="stone",profile_mm=180,
                    features=["exposed_front","exposed_right"]),
               part("a","tray",size=(720,478,16),stock="mdf",profile_mm=105))
    f = facts(*build(data))
    assert [(p["length_mm"],p["width_mm"],p["thickness_mm"]) for p in f["net_demand"]
            if p["stock"]!="hardware"]==[(2870,425,20),(2870,180,20),(425,180,20),(720,478,16)]


@pytest.mark.parametrize("specified",[True,False])
def test_veneer_purchase_uses_declared_surface_with_explicit_and_assumed_base(specified):
    data = raw(part("c","case",stock="veneer",size=(1950,785,390,18),material="Oak",
                    features=["wall_hung"],base="ldsp" if specified else ""))
    f = facts(*build(data))
    side = next(r for r in f["net_demand"] if r["role"]=="carcass_side")
    assert side["stock"]==("veneer_on_ldsp" if specified else "veneered_mdf")
    assert bool(side.get("pending"))==specified
    assert not any(m["family"]=="melamine_faced_particleboard" for m in f["materials"])
    kit, = (m for m in f["materials"] if m["material_role"]=="wall_mounting_kit")
    assert kit["quantity"]==1 and kit["unit"]=="set"
    assert kit["specification"]["model_series"]=="floating shelf mounting kit"


def test_sheet_context_uses_explicit_exclusions_but_never_another_product(sample, tmp_path):
    from use_cases.cycle_facts.registry import proof_digest
    from use_cases.labor12.evidence import prepare
    from use_cases.labor12.requests import request
    _,_,blob,reg,_,_ = sample
    path = tmp_path/"source.pdf"
    path.write_bytes(blob)
    reg["observations"].append(dict(id="new",page_number=1,text="Local finish",view_ids=[]))
    audit = dict(view_evidence_packages=[dict(visual_group_id="v2")],
                 published_view_ids={"one":["v1"]}, excluded_presentation_render_group_ids=["v2"])
    reg["detection_proof_sha256"] = proof_digest(audit)

    def context(event):
        pack = prepare(path,reg,[_input(reg)],"company","run",detection_audit=event)["one"]
        assert list(pack["frames"])==["v1"]
        assert all("OTHER_LABEL" not in str(request(pack,obs)) for obs in (None,[]))
        assert "Local finish" not in str(request(pack))
        return "Local finish" in str(request(pack,[]))

    assert context(audit)
    assert not context(None)
    assert not context(dict(audit,excluded_presentation_render_group_ids=[]))
    assert not context(dict(audit,view_evidence_packages=[]))
    assert not context(dict(audit,published_view_ids={"one":["v1"],"two":["v2"]}))


def test_local_rows_share_remaining_height_and_recess_only_once():
    data = raw(part("shell","case",size=(1810,2420,540,18),stock="sandwich"),
               part("a","bay","shell",size=(1230,0,0,0)),
               part("b","bay","shell"),part("up","level","a",size=(0,370,0,0)),
               part("low","level","a"),part("other","level","b"),
               part("three","door","up",3,(0,0,18),"acrylic_one_sided"),
               part("short","door","low",size=(0,0,18),stock="acrylic_one_sided"),
               part("gap","opening","short",size=(615,210,0,0)),
               part("full","door","low",size=(0,0,18),stock="acrylic_one_sided"),
               part("end","fixed_panel","other",size=(0,0,18),stock="acrylic_one_sided"))
    def cut():
        f = facts(*build(data))
        assert quantity(f,"carcass_divider")==1
        return {p["element_id"]:(p["width_mm"],p["length_mm"]) for p in f["net_demand"]
                if p["stock"]=="acrylic_one_sided"}
    expected = dict(three=(410,370),short=(615,1840),full=(615,2050),end=(580,2420))
    assert cut()==expected
    next(e for e in data["elements"] if e["ref"]=="short")["mm"][1]=1840
    assert cut()==expected


def test_finish_is_one_stock_decision_with_an_optional_explicit_base():
    props = INVENTORY["properties"]["elements"]["items"]["properties"]
    assert {"veneer","acrylic_one_sided","acrylic_two_sided"} <= set(props["stock"]["enum"])
    assert not set(props["features"]["items"]["enum"]).intersection(props["stock"]["enum"])
    f = facts(*build(raw(part("c","case",size=(1200,1900,350,18),stock="sandwich"),
                        part("s","shelf","c",3,(0,0,18),"veneer",material="American oak"),
                        part("d","door","c",size=(600,1000,18),stock="acrylic_two_sided"))))
    assert {p["stock"] for p in f["net_demand"] if p["element_id"]=="c"}=={"sandwich","mdf"}
    assert [p["stock"] for p in f["net_demand"] if p["element_id"]=="s"]==["veneered_mdf"]
    assert any(p["stock"]=="acrylic_two_sided" for p in f["net_demand"])


@pytest.mark.parametrize("features,returns",[
    ([],1), (["top_only"],0), (["solid_stone"],0),
    (["exposed_front","exposed_right","exposed_left"],3), (["exposed_left"],1)])
def test_stone_profile_assumes_only_a_front_when_faces_unknown(features,returns):
    q = raw(part("x","slab",size=(2130,375,0),stock="marble",profile_mm=125,features=features))
    f = facts(*build(q))
    assert quantity(f,"platform_slab")==1 and quantity(f,"stone_return")==returns
    assert quantity(f,"stone_underside")==0
    assert all(p["stone_type"]=="marble" for p in f["net_demand"])
    if not features:
        assert sum(p["area_m2"] for p in f["net_demand"])==pytest.approx(2.13*(.375+.125))


@pytest.mark.parametrize("version",["labor12.1",VERSION])
def test_stone_pricing_preserves_source_type_and_legacy_sheet_demand(version):
    data = raw(part("a","shelf",size=(880,460,30),stock="stone"),
               part("b","shelf",size=(880,460,30),stock="granite"),
               part("c","slab",size=(1650,410,0),stock="limestone"),
               part("d","shelf",size=(880,460,30),stock="engineered_stone"))
    rep,row = build(data)
    rep["estimation_version"] = version
    f = facts(rep,row)
    by_part = {p["element_id"]:m["specification"] for m in f["materials"] for p in m["part_sources"]}
    assert by_part["a"]["thickness_mm"]==30
    assert "purchase_basis" not in by_part["d"]
    assert next(p for p in f["net_demand"] if p["element_id"]=="c")["thickness_mm"] is None
    if version=="labor12.1":
        assert "purchase_basis" not in by_part["a"]
    else:
        assert by_part["a"]==by_part["b"]==dict(thickness_mm=30,purchase_basis="area_direct")
        assert by_part["c"]==dict(purchase_basis="area_direct")
        assert [p["stone_type"] for p in f["net_demand"] if p.get("stone_type")]==["granite","limestone"]


def _area_catalog():
    from tests.test_material_engine_adapter import _reference_price, _reference_format
    cat = deepcopy(CAT)
    family = dict(family_id="stone",family_code="natural_stone_slab",active=True)
    db = cat["catalogs"]
    db["material_families"] = [family]
    db["material_pricing_policies"] = [dict(family_id="stone",active=True,
        pricing_key_attribute_codes=["thickness","stone_type"],purchase_format_policy="required")]
    db["reference_positions"], db["material_default_variants"] = [], []
    for priority,(variant,mm,rate) in enumerate((
            ("sheet",20,900),("area-20",20,1500),("area-30",30,1800),
            ("area-12",12,1410),("area-13",13,1410),("other",30,1080)),1):
        db["reference_positions"].append(dict(family,reference_position_id=variant,canonical_name=variant,
            specifications=dict(thickness=mm,stone_type="marble"),
            prices=[_reference_price(variant,unit="m2",typical=rate)],supply_formats=[_reference_format()]))
        if variant=="other":
            continue
        db["material_default_variants"].append(dict(default_variant_id=variant,family_id="stone",active=True,
            reference_position_id=variant,priority=priority*10,
            applicability_specifications={} if variant=="sheet" else dict(purchase_basis="area_direct"),
            default_specifications=dict(thickness_mm=mm,stone_type="marble")))
    return cat


def test_area_purchase_uses_linked_prices_exact_area_and_updated_reference():
    from use_cases.material_engine_adapter import reprice_material_unit_prices
    cat = _area_catalog()
    data = raw(part("a","slab",size=(1200,405,0),stock="stone"),
               part("b","shelf",size=(440,215,20),stock="quartzite"),
               part("c","shelf",qty=3,size=(955,312,30),stock="granite"))
    rep,row = build(data,quantity=2)
    def calculate():
        return pricing.calculate_cb_materials(parts_report=rep,input_rows=[row],catalog_context=cat,
                                              material_review_order=["one"],size_all_sheets=True)["material_plan"]
    plan = calculate()
    assert not plan["assumption_fallbacks"] and not plan["unresolved_requirement_ids"]
    assert len(plan["lines"])==2
    by_price = {x["price_per_purchase_unit"]:x for x in plan["lines"]}
    for rate,area in ((1500,2*(1.2*.405+.44*.215)),(1800,6*.955*.312)):
        line = by_price[rate]
        assert line["authority"]=="israel_reference" and line["purchase_kind"]=="area_direct"
        assert line["purchase_quantity"]==pytest.approx(area)
        assert line["total_cost"]==round(area*rate,2)
    projected = estimation._project_material_purchase_rows(plan,include_metadata=True)
    assert {m["purchase_unit"] for m in projected}=={"m²"}
    old = deepcopy(plan)
    edited,_ = reprice_material_unit_prices(plan,{by_price[1800]["selection_key"]:1250})
    assert {l["price_per_purchase_unit"] for l in edited["lines"]}=={1250,1500}
    cat["catalogs"]["reference_positions"][2]["prices"][0]["price_typical"] = 1995
    assert {l["price_per_purchase_unit"] for l in calculate()["lines"]}=={1500,1995}
    assert plan==old


@pytest.mark.parametrize("mm,nominal,rate",[
    (0,20,1500),(11,12,1410),(12,12,1410),(13,13,1410),(14,13,1410),
    (18,20,1500),(25,30,1800),(40,30,1800),
])
def test_area_pricing_uses_reference_thickness_only_for_cost(mm,nominal,rate):
    cat = _area_catalog()
    cat["catalogs"]["material_default_variants"].reverse()
    rep,row = build(raw(part("a","shelf",size=(1000,300,mm),stock="travertine")))
    plan = pricing.calculate_cb_materials(parts_report=rep,input_rows=[row],catalog_context=cat)["material_plan"]
    line, = plan["lines"]
    assert line["display_name"]==f"area-{nominal}"
    assert line["purchase_quantity"]==.3 and line["total_cost"]==.3*rate
    cut, = plan["parts_check"]["one"]["net_demand"]
    assert cut["stone_type"]=="travertine" and cut["thickness_mm"]==(mm or None)
    assert not plan["assumption_fallbacks"]


@pytest.mark.parametrize("mm,index",[(0,1),(20,1),(30,2),(11,3),(13,4)])
def test_inactive_area_price_never_becomes_another_size_or_sheet(mm,index):
    cat = _area_catalog()
    cat["catalogs"]["reference_positions"][index]["prices"][0]["status"]="inactive"
    rep,row = build(raw(part("c","shelf",size=(1000,300,mm),stock="stone")))
    plan = pricing.calculate_cb_materials(parts_report=rep,input_rows=[row],catalog_context=cat)["material_plan"]
    assert not plan["lines"] and plan["unresolved_requirement_ids"]
    assert not plan["assumption_fallbacks"]
    assert plan["parts_check"]["one"]["net_demand"][0]["area_m2"]==.3
