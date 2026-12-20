"""Offline integration and failure boundaries for Labor 9.1 construction."""
from copy import deepcopy

import pytest

from use_cases.labor9.lab import snapshot_digest
from use_cases.labor9.labor91 import geometry, geometry_input, parts, pipeline


def signed(data):
    return dict(data, sha256=snapshot_digest(data))


def sample_input():
    data = dict(source=dict(item="item"), product=dict(quantity=3), evidence=dict(images={}),
                dimensions={}, confirmed_bindings=[], assumptions={}, working_values={},
                views={}, view_roles={"v":"Front elevation"}, frames={"v":dict(width=500,height=500)},
                blocks={}, fields={}, elements={}, service_access={}, overlap_evidence=[],
                spatial=dict(zones={},vertical_bands=[]),source_requirements={})
    for key in ("front_pending","block_pending","coverage_gaps","scope_coverage","unassigned_fields",
                "assumed_scope","interfaces","feature_links","content_links"):
        data[key] = []
    return data


def add_block(data, owner, family, **axes):
    data["elements"][owner] = dict(role=owner,scope="make")
    data["blocks"][owner] = dict(family=family,roots=[owner],members=[],field_refs=[],outlines={})
    for axis, value in axes.items():
        key = owner+"."+axis
        data["dimensions"][key] = dict(element=owner,mm=value,status="confirmed",role=axis,refs=[axis])
        data["confirmed_bindings"].append(key)


def field(data, owner, fid, role, box, *, layer="Exterior",motion="unknown"):
    data["blocks"][owner]["field_refs"].append(fid)
    data["fields"][fid] = dict(layer=layer,placement=box,block=owner,
        classification=dict(role=role,role_status="registered",motion=motion),
        evidence=dict(owner=owner,view="v",sources=[]))


@pytest.fixture
def local(monkeypatch):
    monkeypatch.setattr(geometry_input,"build",lambda data:signed(deepcopy(data)))
    return pipeline.run_geometry_parts


def test_multiple_owners_and_surfaces_are_not_multipliers(local):
    data = sample_input()
    for key, width in (("left",710),("right",815)):
        add_block(data,key,"cabinet",width=width,height=900,depth=430)
    field(data,"left","A","door",[0,0,110,200],motion="hinged")
    field(data,"right","B","door",[110,0,235,200])
    add_block(data,"shelf","hanging_shelf",width=1400,depth=175)
    data["spatial"]["zones"]["counter"] = dict(kind="surface_region",not_piece_count=True)
    saved = deepcopy(data)
    out = local(data)
    assert data == saved
    assert out == local(data)
    bill = out["parts"]
    assert not bill["provider_calls"] and not out["geometry"]["provider_calls"]
    obj = bill["objects"]["item"]
    assert obj["quantity"] == 3 and len(obj["blocks"]) == 3
    assert list(bill["surface_regions"]) == ["counter"] and not obj["shared_parts"]
    left,right,shelf = [b["parts"] for b in obj["blocks"]]
    assert any(r["role"]=="hinge" for r in left)
    assert not any(r["role"]=="hinge" for r in right)
    assert next(r for r in right if r["role"]=="unresolved_front")["dimensions"]["length"]["mm"] == 815
    assert len(shelf)==1 and shelf[0]["quantity"]==1
    rows = left+right+shelf
    assert len({r["part_id"] for r in rows}) == len(rows)


def test_unplaced_and_incomplete_layouts_stay_in_inventory(local):
    data = sample_input()
    add_block(data,"wall","wall_panels")
    field(data,"wall","A","fixed_panel",None)
    add_block(data,"untyped","standard")
    out = local(data)
    wall,unknown = out["parts"]["objects"]["item"]["blocks"]
    assert not wall["parts"] and wall["field_links"]["A"]["status"] == "pending"
    assert "unsupported_construction" in unknown["issues"]
    assert not out["parts"]["approved_for_cutting"]


def test_service_access_kept_once_without_solid_back_or_hinges(local):
    data = sample_input()
    add_block(data,"unit","cabinet",width=400,height=500,depth=200)
    add_block(data,"wall","wall_panels",width=900)
    field(data,"wall","A","fixed_panel",[0,0,180,300])
    data["service_access"]["unit"] = True
    data["spatial"]["vertical_bands"] = [dict(zone="wall",interval_mm=1500,refs=["height"])]
    data["overlap_evidence"] = [dict(hosts=["A"],action="frame_opening",element="unit",
                                    view="v",opening=[20,60,100,160],unit="package_pixels")]
    unit,wall = local(data)["parts"]["objects"]["item"]["blocks"]
    assert not {"carcass_back","hinge"} & {r["role"] for r in unit["parts"]}
    panel, = wall["parts"]
    hole, = panel["openings"]
    assert hole["element"] == "unit" and not hole["approved_for_cutting"]


def test_ownership_and_image_guards(local):
    data = sample_input()
    for key in ("a","b"):
        add_block(data,key,"cabinet",width=440,height=700,depth=380)
        field(data,key,key,"door",[0,0,60,100])
    with pytest.raises(ValueError,match="claimed twice"):
        local(data)
    with pytest.raises(ValueError,match="different view"):
        local(data,{"v":b"foreign"})
    data["fields"]["b"]["placement"] = [60,0,120,100]
    g,z = geometry.resolve(data)
    other = sample_input()
    with pytest.raises(ValueError,match="foreign geometry"):
        parts.compile_parts(signed(other),z)
    z["blocks"]["a"]["envelope"].clear()
    with pytest.raises(ValueError,match="modified"):
        parts.compile_parts(g,z)


@pytest.mark.parametrize("name",["unit","ארון","шкаф"])
def test_row_chain_uses_registered_labels_in_both_columns(local,name):
    data = sample_input()
    data["product"]["name"] = name
    add_block(data,"body","dresser",width=900,depth=470)
    data["readings"] = {}
    for i,(height,y,top,bottom) in enumerate(((210,100,0,55),(290,185,55,130))):
        ref = "mark"+str(i)
        data["dimensions"]["body.row."+ref+".height"] = dict(
            status="confirmed",role="height",element=None,mm=height,refs=[ref])
        data["readings"][ref] = dict(box=[0,y-5,10,y+5],unit="relative_1000",views=["v"],source_mm=height)
        for x in (0,110):
            field(data,"body",ref+str(x),"drawer",[x,top,x+110,bottom])
    def heights():
        b, = local(data)["parts"]["objects"]["item"]["blocks"]
        return [r["dimensions"]["width"]["mm"] for r in b["parts"] if r["role"]=="drawer_front"]
    assert heights() == [210,290]*2
    data["readings"]["mark1"]["box"] = [0,295,10,305]
    assert heights() != [210,290]*2
    data["readings"]["mark1"]["box"] = [0,180,10,190]
    data["readings"]["mark0"]["views"] = ["other"]
    assert heights() != [210,290]*2


def test_conflicting_scale_and_foreign_owner_cannot_lend_dimensions():
    g = sample_input()
    add_block(g,"a","cabinet",width=750)
    assert geometry._size(g,"a.width","b") is None
    blocks = {k:dict(family="cabinet",outlines={"v":[0,0,90,100]},
                envelope={"width":geometry.dimension(mm,"printed_dimension")})
              for k,mm in (("one",900),("two",1400))}
    assert not dict(geometry._calibrations(g,blocks))


def test_caption_alone_cannot_duplicate_a_registered_bank():
    data = sample_input()
    data["elements"]["shared"] = dict(evidence=dict(outlines=[dict(view="a"),dict(view="b")]))
    data["fields"]["candidate"] = dict(evidence=dict(sources=[["labelled_in_bay","shared"]]))
    candidate = dict(role="drawer",view="b",role_status="candidate")
    block = dict(fields=dict(candidate=candidate,confirmed=dict(role="drawer",view="a",role_status="registered")),
                 issues=[])
    geometry._mark_shared_candidates(data,{"x":block})
    assert candidate["pending"] == "cross_view_quantity"


def test_explicit_child_thickness_and_count(local):
    data = sample_input()
    add_block(data,"rack","shelving",width=780,depth=360)
    data["elements"]["plates"] = dict(role="steel_shelves", parent="rack", scope="make")
    data["spatial"]["zones"]["rack"] = dict(visible_horizontal_rows=4)
    data["dimensions"]["metal.size"] = dict(
        element="plates",role="thickness",mm=5,status="confirmed",refs=["ts"])
    obj = local(data)["parts"]["objects"]["item"]
    row, = obj["blocks"][0]["parts"]
    assert row["quantity"] == 4 and row["material_hint"] == "steel"
    assert row["dimensions"]["thickness"]["mm"] == 5 and row["element_id"] == "plates"

def _checked_example(monkeypatch):
    from use_cases.labor9.labor91 import parts_check
    data = sample_input()
    data["source"].update(run="run",document="pdf",package="packet")
    data["evidence"]["labels"] = []
    data["views"]["v"] = dict(page=2)
    data["feature_links"] = {}
    add_block(data,"base","cabinet",width=730,height=740,depth=460)
    field(data,"base","face","door",[0,0,180,200],motion="hinged")
    add_block(data,"wall","wall_panels")
    for b in data["blocks"].values():
        b["basis"] = "registered_run"
    data["elements"]["light"] = dict(scope="make",role="lighting")
    data["source_requirements"]["sheet"] = dict(selector="carcass",status="selector",polarity="required",
        kinds=["material"],refs=["mark"],quote="Plywood 15 mm",thickness_mm=15,terms=[],element_ids=[])
    monkeypatch.setattr(geometry_input,"build",lambda data:signed(deepcopy(data)))
    g,z = geometry.resolve(data)
    bill = parts.compile_parts(g,z)
    return g,z,bill,parts_check.replay_input(g,"company")


def test_parts_check_preserves_identity_and_unrepresented_elements(monkeypatch):
    from use_cases.labor9.labor91 import parts_check
    g,z,bill,row = _checked_example(monkeypatch)
    before = deepcopy(bill)
    report = parts_check.build(g,z,bill,row)
    obj = report["objects"]["item"]
    assert bill == before
    assert obj["element_links"]["light"]["status"] == "pending"
    assert obj["element_links"]["wall"]["status"] == "pending"
    assert obj["field_links"]["face"]["role"] == "hinged_door"
    assert report["stage"] == "Parts Check" and not report["source_inventory_verified"]
    ids = [r["part_id"] for r in obj["parts"]]
    assert ids == [r["part_id"] for r in bill["objects"]["item"]["blocks"][0]["parts"]]
    top, = [r for r in obj["parts"] if r["role"]=="carcass_top"]
    assert top["dimensions"]["length"]["mm"] == 700
    assert top["part_id"] in obj["requirement_links"]["sheet"]["part_ids"]
    assert row["input_payload"]["object"]["quantity"] == 3 and top["quantity"] == 1


@pytest.mark.parametrize("mutation",["company","item","run","bill","quantity"])
def test_parts_check_rejects_mixed_inputs(monkeypatch,mutation):
    from use_cases.labor9.labor91 import parts_check
    g,z,bill,row = _checked_example(monkeypatch)
    payload = row["input_payload"]
    if mutation == "company":
        payload["company_id"] = "wrong"
    elif mutation == "item":
        payload["object"]["object_id"] = "wrong"
    elif mutation == "run":
        payload["run_id"] = "wrong"
    elif mutation == "bill":
        bill["objects"]["item"]["blocks"].clear()
    else:
        payload["object"]["quantity"] = 1
    with pytest.raises(ValueError,match="foreign|modified"):
        parts_check.build(g,z,bill,row)


def test_pricing_audit_separates_missing_demand_from_assumed_purchase(monkeypatch):
    from use_cases.labor9.labor91 import parts_check
    g,z,bill,row = _checked_example(monkeypatch)
    report = parts_check.build(g,z,bill,row)
    report["sheet_layout"] = dict(issues=[])
    rows = report["objects"]["item"]["parts"]
    facts = dict(object_id="item",run_id="run",input_id=row["input_id"],materials=[
        dict(requirement_id="req",family="plywood",part_sources=rows[:2])])
    ref = dict(object_id="item",material_requirement_id="req")
    plan = dict(parts_check_source=report,object_material_costs=[dict(ref,cost_ex_vat=70)],
                lines=[dict(authority="assumption",display_name="Board",allocations=[ref])])
    trace = parts_check.coverage(report,facts,plan)
    assert trace["parts"][rows[0]["part_id"]]["status"] == "assumed_price"
    assert trace["parts"][rows[-1]["part_id"]]["status"] == "no_demand"
    plan["object_material_costs"].clear()
    assert parts_check.coverage(report,facts,plan)["unallocated_requirements"] == ["req"]


def test_interior_duplicate_and_non_shelf_members_do_not_inflate_quantity(local):
    data = sample_input()
    add_block(data,"unit","cabinet",width=960,height=1550,depth=410)
    field(data,"unit","leaf","door",[0,0,240,390],motion="hinged")
    data["elements"]["s"] = dict(role="shelves",scope="make",parent="unit")
    member = dict(owner="unit",element="s",view="v",unit="package_pixels",behind=["leaf"])
    data["interior_observations"] = [dict(member,box=[10,y,210,y+4]) for y in (50,51,130,190,250)]
    data["contents"] = dict(observations={str(i):dict(role=role) for i,role in enumerate(
        ("shelf","shelf","shelf","drawer_cap","zone_divider"))},zones=[])
    out = local(data)
    rows = out["parts"]["objects"]["item"]["blocks"][0]["parts"]
    shelves = [r for r in rows if r["role"]=="cabinet_shelf"]
    assert len(shelves)==2 and all(r["status"]=="provisional" for r in shelves)
    data["elements"]["s"]["scope"]="context"
    assert not any(r["role"]=="cabinet_shelf" for r in local(data)["parts"]["objects"]["item"]["blocks"][0]["parts"])


def test_shared_surface_belongs_to_item_and_is_priced_once(monkeypatch):
    from use_cases.labor9.labor91 import parts_check
    data = sample_input()
    data["source"].update(run="run",document="doc",package="pkg")
    data["evidence"]["labels"] = []
    data["views"]["v"] = dict(page=1)
    for i,owner in enumerate(("a","b")):
        add_block(data,owner,"kitchen",width=550,height=790,depth=550)
        data["blocks"][owner]["basis"]="cabinet_run"
        field(data,owner,"door"+owner,"door",[i*100,0,(i+1)*100,150],motion="hinged")
    data["elements"]["surface"]=dict(scope="make",role="worktop.group")
    data["feature_links"]={"surface":dict(status="shared",block_refs=["b","a"])}
    data["spatial"]["zones"]["worktop.group"]=dict(kind="surface_region",not_piece_count=True)
    for axis,mm in (("width",1150),("depth",600)):
        data["dimensions"]["worktop.group."+axis] = dict(
            element="surface",status="confirmed",role=axis,mm=mm,refs=[axis])
    monkeypatch.setattr(geometry_input,"build",lambda data:signed(deepcopy(data)))
    g,z=geometry.resolve(data)
    bill=parts.compile_parts(g,z)
    report=parts_check.build(g,z,bill,parts_check.replay_input(g,"tenant"))
    obj=report["objects"]["item"]
    top, = [r for r in obj["parts"] if r["role"]=="shared_worktop"]
    assert len(obj["blocks"])==2 and top["quantity"]==1
    assert top["worktop_outline"]["surfaces"][0]["area_m2"]==pytest.approx(.69)
    assert obj["element_links"]["surface"]["part_ids"]==[top["part_id"]]
    report["sheet_layout"]=dict(issues=[])
    facts=dict(object_id="item",run_id="run",input_id=report["input_ids"][0],materials=[
        dict(requirement_id="m",family="stone",part_sources=[
            dict(part_id=top["part_id"]+":main",surface=dict(id="main"))])])
    plan=dict(parts_check_source=report,lines=[],object_material_costs=[
        dict(object_id="item",material_requirement_id="m",cost_ex_vat=350)])
    assert parts_check.coverage(report,facts,plan)["parts"][top["part_id"]]["status"]=="allocated"


def test_shared_tier_is_reference_not_a_second_door(local):
    data=sample_input()
    add_block(data,"cab","cabinet",width=905,height=1450,depth=420)
    field(data,"cab","a","door",[40,50,180,200],motion="hinged")
    field(data,"cab","b","door",[40,200,180,380],motion="hinged")
    data["elements"]["tier"]=dict(role="fronts.top",scope="make",
        evidence=dict(outlines=[dict(view="v",box=[70,50,380,400])]))
    data["feature_links"]={"tier":dict(status="linked",block_refs=["cab"])}
    rows=local(data)["parts"]["objects"]["item"]["blocks"][0]["parts"]
    assert len([r for r in rows if r["role"]=="door_front"])==2
    assert [r["field_id"] for r in rows if r.get("feature_alias")=="tier"]==["a"]


def test_mirror_finish_scoped_to_its_region():
    from use_cases.labor9.labor91.composition import _finish
    data=sample_input()
    data["elements"]["glass"]=dict(role="mirror")
    data["evidence"]["labels"]=[["ref","v",[100,100,130,140],"ברונזה"]]
    assert _finish(data,"glass","mirror",dict(view="v",box=[0,0,200,200]))=="bronze mirror"
    assert _finish(data,"glass","mirror",dict(view="v",box=[0,210,200,400]))=="mirror"


def test_plinth_stock_split_keeps_distinct_material_ids():
    from use_cases.estimation_front_panels import classify_front_materials
    sources=[dict(part_id=r,role=r) for r in ("closure_exterior_skin","plinth_visible_run","door_front")]
    base=dict(materials=[dict(requirement_id="orig",part_sources=sources)])
    effective=dict(materials=[dict(requirement_id="orig",part_sources=sources[::2]),
                              dict(requirement_id="new",part_sources=sources[1:2])],
                   parts=[dict(part_id=s["part_id"],material_requirement_id="orig") for s in sources])
    groups=[dict(id="orig",mixed=True,part_ids=["door_front"],source_choice="source")]
    result=classify_front_materials(base,effective,groups,{})
    assert [r["material_requirement_id"] for r in result["parts"]]==["orig-body","orig-body-plinth","orig-front"]
    assert len(result["materials"])==3


def test_audit_follows_one_purchase_through_two_summary_rows():
    from use_cases.labor9.labor91.cost_audit import reconcile
    part = dict(part_id="side",quantity=2)
    allocation = dict(object_id="obj",material_requirement_id="stock",**part)
    report = dict(objects={"obj":dict(parts=[part])},sheet_layout=dict(groups=[
        dict(selection_key="ply",candidate_id="offer",layout=dict(stock_count=1,splits=[]))]))
    facts = dict(object_id="obj",quantity=1,materials=[dict(requirement_id="stock",family="plywood",
        part_sources=[dict(part,source_quantity=2)])])
    line = dict(selection_key="ply",candidate_id="offer",purchase_kind="sheet",purchase_quantity=1,
                allocations=[allocation],total_cost=100)
    plan = dict(lines=[line],object_material_costs=[dict(allocation,cost_ex_vat=100)])
    rows = [dict(unit_price_line_id="__material_price__:ply", total=v) for v in (25,75)]
    rows.append(dict(item="pack",locked=True,policy_basis="materials",policy_percent=1,total=1))
    summary = dict(summary_materials=rows,materials_batch=101,subcontracted_work={"coat":dict(amount=5)},
                   labor=dict(total="22"),overhead=dict(material_cost=106,cost=12),
                   self_cost_ex_vat=140,partial=False)
    coverage = dict(parts={"side":dict(demands=[dict(requirement="stock")])},unallocated_requirements=[])
    def check():
        return reconcile(report,facts,plan,summary,coverage)
    audit = check()
    assert audit["balanced"] and audit["purchases"]["ply"]["rows"]==[0,1]
    assert audit["totals"]["self_cost"]==14000
    assert audit["complete"] and audit["routes"]["side"] == [
        dict(requirement="stock",purchase="ply",rows=[0,1])]
    summary["labor_work"] = {"part-production":{"total":20},"part-coating":{"total":2}}
    assert check()["complete"]
    summary["labor_work"].pop("part-coating")
    assert "labor_components" in {i["code"] for i in check()["issues"]}
    summary.pop("labor_work")
    coverage["unallocated_requirements"].append("stock")
    assert "missing_price" in {i["code"] for i in check()["issues"]}
    coverage["unallocated_requirements"].clear()
    plan["object_material_costs"].clear()
    assert not check()["complete"]
    plan["object_material_costs"].append(dict(allocation,cost_ex_vat=100))
    part["dimensions"] = dict(thickness=dict(mm=18,basis="printed_dimension"))
    line["label_specifications"] = dict(thickness=16)
    assert "explicit_thickness" in {i["code"] for i in check()["issues"]}
    part["dimensions"]["thickness"]["basis"] = "construction_assumption"
    assert check()["complete"] and check()["thickness_changes"][0]["after"] == 16
    rows[0]["purchase_quantity_value"] = rows[1]["purchase_quantity_value"] = 1
    assert "purchase_quantity" in {i["code"] for i in check()["issues"]}
    allocation["quantity"]=1
    line["purchase_quantity"]=0
    rows[-1]["total"]=0
    rows.pop(0)
    summary["self_cost_ex_vat"]=150
    assert {"policy_base","purchase_cost","sheet_shortage","sheet_quantity","self_cost"} <= {
        i["code"] for i in check()["issues"]}


def test_only_paired_repeated_dashes_count():
    import numpy as np
    from use_cases.labor9.labor91.projected import _paired_levels
    pixels = np.full((240,120),255,dtype=np.uint8)
    for y in (40,90,140):
        for x in range(5,112,15):
            pixels[y,x:x+9]=0
    assert not _paired_levels(pixels,(0,0,120,230))
    for y in (40,90,140):
        pixels[y+3]=pixels[y]
    assert _paired_levels(pixels,(0,0,120,230))==[41.5,91.5,141.5]
    assert not _paired_levels(pixels,(0,0,120,110))


def test_projected_grid_requires_matching_levels_and_closed_width_chain():
    from use_cases.labor9.labor91.projected import panel_spans
    g = sample_input()
    g["frames"]["v"]=dict(width=500,height=500)
    g["spatial"]["zones"]["wall.v"]=dict(plan="plan")
    g["dimensions"]={"wall.v.width":dict(mm=1000)}
    for ref in ("a","b"):
        g["dimensions"]["wall.v.bay."+ref+".width"]=dict(mm=500,refs=[ref],status="confirmed")
    g["spatial"]["vertical_bands"]=[dict(view="v",interval_mm=1000,lower_mm=k,upper_mm=k+1000,
        refs=[str(k),str(k+1000)]) for k in (0,1000)]
    g["readings"]={str(k):dict(views=["v"],source_mm=k,unit="relative_1000",box=[10,y,20,y])
                   for k,y in [(0,900),(1000,600),(2000,100)]}
    block = dict(fields={str(i):dict(view="v",box=b) for i,b in enumerate(
        ([20,50,180,300],[184,50,344,300],[184,300,344,450]))})
    assert len(panel_spans(g,block,"v"))==3
    g["readings"]["0"]["views"]=["different"]
    assert not panel_spans(g,block,"v")
    g["readings"]["0"]["views"]=["v"]
    g["dimensions"]["wall.v.width"]["mm"]=1200
    assert not panel_spans(g,block,"v")


def test_closure_edges_do_not_create_more_stock():
    from use_cases.labor9.labor91.composition import scope_links
    g=sample_input()
    add_block(g,"host","cabinet")
    cell = dict(owner_id="host",not_extra_board=True)
    g["elements"]["strip"]=dict(role="closure",scope="make",cells=[cell])
    side = dict(part_id="s",role="carcass_side",quantity=2)
    obj=dict(blocks=[dict(roots=["host"],parts=[side])],shared_parts=[])
    result=scope_links(g,dict(blocks=g["blocks"]),obj)
    assert result["strip"]["action"]=="boundary" and result["strip"]["host_part_ids"]==["s"]
    cell["not_extra_board"]=False
    assert scope_links(g,dict(blocks=g["blocks"]),obj)["strip"]["action"]=="unresolved"
