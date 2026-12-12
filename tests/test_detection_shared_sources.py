from copy import deepcopy

import pytest

from agents.detection_shared_sources import KEYS, VERSION, freeze_zones, publish_zones
from use_cases.cycle_facts.registry import build_registry, object_measurements
from use_cases.estimation_detection_context_v7 import build_context


def box(x, y, r, b):
    return dict(zip(KEYS,(x,y,r,b),strict=True))


def test_two_products_only_known_from_one_elevation_keep_separate_pixels_and_dimensions():
    bbox = box(0,0,1000,1000)
    source = {"S1":{"group_id":"view-021","bbox":bbox,"page_number":1,
                    "representation_kind":"front_elevation","class":"object_evidence"}}
    rows = [dict(source="S1",anchor="",role="depiction",mark=str(n),
                 bounds=coords,witness=f"Distinct front and printed item {n}")
            for n,coords in [(8,[0,0,450,1000]), (9,[550,0,1000,1000])]]
    contract = freeze_zones(source, rows, {}, {"view-021":"view-021"})
    registry = {"objects":[dict(object_id="original",visual_group_ids=["view-021"])]}
    visual_map = {}
    publish_zones(contract,registry,visual_map)
    assert len(registry["objects"])==2
    assert contract["replaced_sources"] == ["view-021"]
    assert [s["group_id"] for s in visual_map["_registry_owned_evidence"]] == ["zone-0001","zone-0002"]
    facts = [dict(fact_id=f"SF{i}",source="native_pdf_text",page_number=1,kind="text",text=str(i*100),
                  bbox=box(x,100,x+10,112)) for i,x in [(1,25),(2,800),(3,490)]]
    audit = dict(source_zones=contract,
        view_evidence_packages=[dict(visual_group_id="view-021",page_number=1,bbox=bbox,source_facts=facts)],
        v5_9_coordinate_frame_audit=[dict(page_number=1,source="mistral_page_dimensions",
                                         fusion_dimensions=dict(width=1000,height=1000))],
        dimension_inventory_valid=True,dimension_inventory=[dict(group_id="view-021",occurrences=[
            dict(occurrence_id=f"D{i}",value_mm=i*100,source_fact_ids=[f"SF{i}"],unit_basis="mm",
                 normalized_bbox=box(.1,.1,.11,.11),original_text=str(i*100)) for i in (1,2,3)])])
    original_sha = "a"*64
    event = dict(id="det",run_id="cycle",company_id="company",raw_usage=audit)
    snapshot = build_registry(company_id="company",run_id="cycle",source_sha256=original_sha,audit=audit)
    inputs = [dict(input_id=f"input-{z['zone_id']}",original_content_sha256=original_sha,input_payload=dict(
        contract_version="estimation_input_v4",run_id="cycle",company_id="company",object=dict(object_id=z["object_id"],object_name="Renamed",quantity=1,
        evidence_pages=[dict(page_number=1,regions=[z["bbox"]])]),evidence={},document_context={}))
        for z in contract["zones"]]
    def export(items):
        return build_context(inputs=items,event=event,registry_snapshot=snapshot,
                             published_partition=True,include_measurements=True)
    out = export(inputs)
    for i,obj in enumerate(out["objects"],1):
        island, = obj["islands"]
        assert island["source_island_id"]=="view-021" and island["detection_view_kind"]=="front_elevation"
        measurement, = object_measurements(snapshot,obj)
        assert measurement["value_mm"]==i*100 and measurement["view_id"]==island["island_id"]
        assert measurement["source_ids"]==[f"SF{i}"]
        assert set(obj["source_fact_mapping"])=={f"SF{i}"}
    swapped=deepcopy(inputs)
    swapped[1]["input_payload"]["object"]["evidence_pages"]=swapped[0]["input_payload"]["object"]["evidence_pages"]
    with pytest.raises(ValueError,match="exact island mapping"):
        export(swapped)
    contract["contract_version"]="unsupported"
    with pytest.raises(ValueError,match="Unsupported Detection"):
        export(inputs)


def test_reference_alone_needs_a_real_owner_and_cannot_create_quantity():
    source={"S1":dict(group_id="context-page",bbox=box(1,1,201,201),page_number=2,
                      representation_kind="plan_view", **{"class":"document_context"})}
    rows=[dict(source="S1",anchor="fixed",role="reference",mark="08",bounds=[0,0,400,600],witness="arrow 8"),
          dict(source="S1",anchor="",role="unresolved",mark="",bounds=[],witness="no target")]
    c=freeze_zones(source,rows,{},{"fixed":"fixed"})
    reg={"objects":[dict(object_id="obj",visual_group_ids=["fixed"],estimation_evidence_pages=[1],
                         identity_pages=[1],quantity=1)]}
    publish_zones(c,reg,{})
    assert reg["objects"][0]["visual_group_ids"]==["fixed"]
    assert reg["objects"][0]["estimation_evidence_pages"]==[1,2]
    assert len(c["unresolved"])==len(c["zones"])==1
    assert c["zones"][0]["object_id"]=="obj" and c["contract_version"]==VERSION


def test_echoed_source_id_is_resolved_by_printed_mark_on_a_shared_sheet():
    groups = {"S1":("plan","plan_view"),"S2":("left","front_elevation"),"S3":("right","front_elevation")}
    sources = {key:dict(group_id=vid, representation_kind=kind, bbox=box(0,0,100,100),
                        page_number=1, **{"class":"object_evidence"}) for key,(vid,kind) in groups.items()}
    def row(source,mark,role,bounds):
        return dict(source=source,anchor=groups[source][0],mark=mark,role=role,bounds=bounds,witness="marked cabinet")
    rows = [row("S1","08","reference",[0,0,450,1000]), row("S1","9","reference",[550,0,1000,1000]),
            row("S2","8","depiction",[20,30,900,910]),row("S3","09","depiction",[20,30,900,910])]
    names={vid:vid for vid,_ in groups.values()}
    contract = freeze_zones(sources,rows,{},names,{1:[{"mark":"8"},{"mark":"9"}]})
    result = {"objects":[dict(object_id=vid,visual_group_ids=[vid],estimation_evidence_pages=[1],identity_pages=[1])
                         for vid in names]}
    publish_zones(contract,result,{})
    assert {z["mark"]:z["object_id"] for z in contract["zones"]} == {"08":"left","9":"right"}
    assert [o["object_id"] for o in result["objects"]] == ["left","right"]
    assert {z["source_id"] for z in contract["zones"]} == {"plan"}


def test_distinct_anchor_marks_block_direct_and_transitive_joins():
    from agents.detection_shared_sources import reconcile_anchor_ownership
    rows = [{"source_id":v,"role":"depiction","anchor":v,"mark":m,
             "witness":"label "+m,"bbox":{"top_left_x":0,"top_left_y":0,"bottom_right_x":10,"bottom_right_y":10}}
            for v,m in (("v1","08"),("v2","09"),("v3","09"))]
    contract = dict(anchor_marks=rows,sources={row["source_id"]:{"page_number":2} for row in rows})
    marks = {2:[{"mark":m,"value_ref":"value"+m,"label_ref":"label"} for m in ("8","9")]}
    def edge(a,b):
        return dict(group_id_a=a,group_id_b=b, relationship="same_object_view")
    blocked, added = reconcile_anchor_ownership(contract,[edge("v1","v2"),edge("v1","vx"),edge("v2","vx")],marks)
    assert blocked == {("v1","v2"),("v1","vx"),("v2","vx")}
    assert [(e["group_id_a"],e["group_id_b"]) for e in added] == [("v2","v3")]
    assert [f["source_view_id"] for f in added[0]["evidence_facts"]] == ["v2","v3"]
    assert not reconcile_anchor_ownership(contract,[edge("v1","v2")],{})[0]


def test_reference_finds_unique_physical_depiction_in_every_row_order():
    from itertools import permutations
    sources = {v: dict(group_id=v, page_number=3, bbox=box(0, 0, 100, 100),
                       representation_kind=k) for v, k in (("plan", "plan_view"), ("front", "front_elevation"))}
    rows = [dict(source_id=sid, mark=mark, bbox=box(x, 10, x+25, 95), role=role,
                 target_basis=basis, anchor=None, witness="A local projection of the marked cabinet")
            for sid, role, basis in (("plan", "reference", "matching_projection"), ("front", "depiction", "outline"))
            for x, mark in ((5, "07"), (55, "32"))]
    reference = None
    for order in permutations(rows):
        contract = dict(proposals=list(order), sources=sources, unresolved=[])
        registry = {"objects": [dict(object_id=sid, visual_group_ids=[sid],
                                     estimation_evidence_pages=[3], identity_pages=[3]) for sid in sources]}
        publish_zones(contract, registry, {})
        assert not contract["unresolved"] and len(registry["objects"]) == 2
        for obj in registry["objects"]:
            uses = [z for z in contract["zones"] if z["object_id"] == obj["object_id"]]
            assert len({z["mark"] for z in uses}) == 1
            assert {z["role"] for z in uses} == {"reference", "depiction"}
        if reference is None:
            reference = (contract["zones"], registry)
        assert (contract["zones"], registry) == reference


@pytest.mark.parametrize("corroborated", [False, True])
@pytest.mark.parametrize("boxed_label", [False, True])
def test_anchorless_plan_callout_needs_independently_confirmed_owner(corroborated, boxed_label):
    sources = {"S1": dict(group_id="floor", page_number=3, bbox=box(0,0,100,100),
                          representation_kind="floor_plan", **{"class":"document_context"}),
               "S2": dict(group_id="front", page_number=3, bbox=box(0,0,100,100),
                          representation_kind="front_elevation", **{"class":"object_evidence"})}
    rows = [dict(source="S1", anchor="", role="reference", mark="07", target_basis="label_only",
                 label_bounds=[10,10,150,130] if boxed_label else [], bounds=[], witness="printed arrow 07")]
    if corroborated:
        rows.append(dict(source="S2", anchor="front", role="depiction", mark="07",
                         bounds=[10,10,900,980], witness="07 printed on front"))
    z = freeze_zones(sources, rows, {}, {"front":"front"}, {3:[{"mark":"7"}]})
    registry = {"objects":[dict(object_id="cabinet",visual_group_ids=["front"],identity_pages=[3],
                                estimation_evidence_pages=[3],quantity=1)]}
    publish_zones(z,registry,{})
    assert len(registry["objects"]) == 1 and registry["objects"][0]["visual_group_ids"] == ["front"]
    assert [row["object_id"] for row in z["zones"]] == (["cabinet"] if corroborated else [])
    if not corroborated:
        assert z["unresolved"][0]["reason"] == ("reference_without_owner" if boxed_label else "whole_plan_without_unique_corresponding_view")
    elif not boxed_label:
        reference, = z["zones"]
        assert reference["bbox"] == sources["S1"]["bbox"] and reference["role"] == "reference"


def test_measured_footprint_on_room_plan_requires_a_separate_physical_owner():
    from agents.detection_shared_sources import zone_packages
    source = {"S1":dict(group_id="room", bbox=box(0,0,1000,1000), page_number=1,
                        representation_kind="floor_plan", **{"class":"document_context"})}
    row = dict(source="S1", role="depiction", anchor="front", mark="",
               target_basis="outline", bounds=[20,50,400,700], witness="stepped footprint matches the elevation")
    registry = {"objects":[dict(object_id="cabinet", visual_group_ids=["front"], quantity=1,
                                identity_pages=[1], estimation_evidence_pages=[1])]}
    geometry = freeze_zones(source, [row], {}, {"front":"front"})
    publish_zones(geometry, registry, {})
    facts = [dict(page_number=1, bbox=box(x,80,x+20,100), fact_id=fid)
             for x,fid in ((120,"cabinet-span"),(730,"door-span"))]
    zones = zone_packages(geometry, [], {1:{"fusion_dimensions":{"width":1000,"height":1000}}},
                          page_readings=facts)
    zone, = zones.values()
    assert [f["fact_id"] for f in zone["source_facts"]] == ["cabinet-span"]
    assert zone["object_id"] == "cabinet" and zone["source_bbox"] == source["S1"]["bbox"]
    assert len(registry["objects"]) == registry["objects"][0]["quantity"] == 1
    for proposals,reason in (([], "plan_not_answered"),
                             ([{**row,"anchor":""}], "plan_depiction_without_physical_owner"),
                             ([{**row,"role":"unresolved"}], "plan_without_confirmed_link")):
        pending = freeze_zones(source, proposals, {}, {"front":"front"})
        assert pending["sources"] and not pending["proposals"]
        assert pending["unresolved"][0]["reason"] == reason
