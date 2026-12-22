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
                   material="",motion="hinged",front=[],view="v",box=[],refs=[],note=""),**kw}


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
    members = [part("case","case",size=(4000,1600,360,18),stock="veneered_mdf"),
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
            part("c","bay","a",size=(600,0,360,0),stock="veneered_mdf"),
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
    if role in ("opening","group","bay"):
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
    assert saved[0]["calculation_version"]=="labor12"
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
            return validate(dict(observations=[dict(view="v1",role="panel",box=[],count=3,cue="")]))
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
               part("d","door","c",2,(500,1000,0,20),"veneered_mdf"),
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
