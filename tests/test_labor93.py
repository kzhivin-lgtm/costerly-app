"""Offline contract checks for the staging-only review and the 8.11 handoff."""
from copy import deepcopy
import json
from threading import Barrier

import pytest

from tests.test_labor91_preview import sample
from tests.test_labor92_runtime import _input
from use_cases.labor9 import group_review, runtime92, source_requirements
from use_cases.labor9.labor91.composition import _specified_rail


def batch(n):
    return {str(i): dict(pack=dict(media=[dict(view=str(i))],evidence=dict(readings=[],views=[i])),
                         result=dict(stages=dict(blocks={}))) for i in range(n)}


@pytest.mark.parametrize("n,counts",[(1,[1]),(3,[3]),(5,[5]),(6,[3,3]),(11,[3,4,4])])
def test_review_size_and_complete_partition(n,counts):
    data = batch(n)
    groups = group_review.groups(data)
    assert sorted(map(len,groups)) == counts
    assert sorted(sum(groups,[])) == sorted(data)


def test_keep_document_link_and_shared_projection_together():
    data = batch(11)
    data["10"]["pack"]["media"][0]["view"] = "4"
    data["4"]["result"]["stages"]["blocks"]["document"] = dict(links=[dict(plan_item="4",face_item="9")])
    groups = group_review.groups(data)
    assert any({"4","9","10"} <= set(g) for g in groups)
    assert sorted(sum(groups,[])) == sorted(data)


def correction(**kw):
    return dict(dict(object_id="one",kind="role",target="M01",source="M01",view="v1",
                     value="overall width",reason="horizontal dimension",box=[]),**kw)


@pytest.mark.parametrize("change",[dict(object_id="ignored"),dict(kind="price"),dict(view="foreign"),
                                    dict(target="M04"),dict(kind="owner",value="foreign"),dict(source="v1")])
def test_reject_unwitnessed_patches(change):
    with pytest.raises(ValueError):
        group_review.validate(dict(corrections=[correction(**change)]),
                              {"one":({"v1":{"M01","v1"}},{"E1"},set())})


@pytest.mark.parametrize("mode",["fix","timeout","foreign","issue"])
def test_group_review_uses_frozen_inputs_and_never_retries(sample,monkeypatch,tmp_path,mode):
    _,_,blob,facts,provider,_ = sample
    source = json.loads(provider.messages.create.return_value.content[0].text)
    pdf = tmp_path/"drawing.pdf"
    pdf.write_bytes(blob)
    # Exercise the correction path with a disputed measurement. Incomplete
    # inputs alone no longer trigger a paid review.
    monkeypatch.setattr(group_review, "conflicts",
        lambda entry, obj: iter([dict(measurement="M01", reason="conflicting_measurement")]))
    seen, roles = [], []
    compile_packet = runtime92.preview.compile_packet
    def compile_spy(pdf,pack,meta,raw,*args,**kwargs):
        roles.append(raw["measurements"][0]["role"])
        return compile_packet(pdf,pack,meta,raw,*args,**kwargs)
    monkeypatch.setattr(runtime92.preview,"compile_packet",compile_spy)
    def invoke(stage,body,validate):
        seen.append(stage)
        if "front:" in stage:
            return validate({"observations":[]})
        if "understanding" in stage:
            return validate(source)
        assert "OTHER_LABEL" not in str(body)
        if mode=="timeout":
            raise TimeoutError()
        edit = correction()
        if mode=="foreign":
            edit["object_id"] = "other"
        if mode=="issue":
            edit.update(kind="issue",target="v1",source="v1")
        return validate(dict(corrections=[edit]))
    report = runtime92.build_report(pdf=pdf,registry=facts,inputs=[_input(facts)],company="company",
                        run="run",user="user",event_id="event",invoke=invoke,review_requested=True)
    audit = report["objects"]["one"]["labor93_review"]
    trace = report["objects"]["one"]["labor10_resolution"]
    assert trace["phase"] == "final" and trace["preliminary"] != trace["final"]
    # A valid edit can leave the item unpriced. No correction discharges a missing bill.
    assert audit["pending"] == (mode!="fix" or not report["objects"]["one"]["composition_check"]["complete"])
    assert bool(audit.get("applied")) == (mode=="fix")
    assert roles == (["unknown","overall width"] if mode=="fix" else ["unknown"])
    assert source["measurements"][0]["role"]=="unknown"
    assert sorted(seen)==["labor93_review:1","labor93_understanding:one","labor95_front:one"] and seen[-1]=="labor93_review:1"


def test_parallel_understanding_identity_and_single_group(sample,tmp_path,monkeypatch):
    monkeypatch.setattr(group_review, "conflicts",
        lambda entry, obj: iter([dict(measurement="M01", reason="conflicting_measurement")]))
    _,_,blob,facts,provider,_ = sample
    pdf = tmp_path/"drawing.pdf"
    pdf.write_bytes(blob)
    rows = [_input(facts)]
    for key in ("two","three"):
        row = deepcopy(rows[0])
        row["input_id"] = key
        row["input_payload"]["object"]["object_id"] = key
        rows.append(row)
    calls = []
    sync = Barrier(3,timeout=8)
    def invoke(stage,body,validate):
        calls.append(stage)
        if "review" in stage:
            return validate({"corrections":[]})
        if "front:" in stage:
            return validate({"observations":[]})
        sync.wait()
        return validate(json.loads(provider.messages.create.return_value.content[0].text))
    report = runtime92.build_report(pdf=pdf,registry=facts,inputs=rows,company="company",
                        run="run",user="user",event_id="event",invoke=invoke,review_requested=True)
    assert len(calls)==7 and calls[-1]=="labor93_review:1"
    assert list(report["objects"])==["one","two","three"]
    assert report["review_groups"]==[["one","two","three"]]


@pytest.mark.parametrize("quote,expected",[("штанга для верхней одежды",1),("clothes rail",1),
                                          ("מוט תלייה",1),("without clothes rail",0)])
def test_item_rail_uses_existing_lexicon_and_does_not_duplicate(quote,expected):
    info = source_requirements.interpret(quote)
    g = dict(source_requirements={"a":dict(**info,quote=quote,reasons=[],element_ids=["root"],
                                         origin="sheet",refs=["sheet.0"])})
    parts = [dict(role="carcass_side")]
    blocks = {"b":dict(family="cabinet",roots=["root"],parts=parts)}
    for _ in range(2):
        _specified_rail(g,blocks,lambda b,e,rows,reason:parts.extend(rows))
    assert sum(p["quantity"] for p in parts if p["role"]=="wardrobe_rail")==expected

@pytest.mark.parametrize("language",["Cabinet W90 x H200 x D54 cm",
                                     "Шкаф Ш90хВ200хГ54 см", "ארון רוחב90xגובה200xעומק54 ס״מ"])
def test_signed_envelope_survives_one_misassigned_span(language):
    from use_cases.labor9.drawing_evidence import Evidence
    item = Evidence.__new__(Evidence)
    item.ev = dict(sheet_text=[language])
    item.elements = {"A":dict(kind="cabinet")}
    item.records = {"A":dict(family="cabinet",scope="review",hold=None,possible_same_as=[],
                            evidence=dict(outlines=[dict(view="V")]))}
    item.ids = {}
    item.e = dict(dimensions={},observed_elements={})
    item.z = dict(source_scope={})
    rows = [("w",900,"width"),("bad",1650,"width"),("h",2000,"height")]
    item.read = {k:[k,["V"],str(n),n] for k,n,axis in rows}
    item.ledger = {k:dict(status="unresolved") for k,n,axis in rows}
    item.proposals = {k:dict(element="A",status="usable",role="overall "+axis) for k,n,axis in rows}
    item.schedule()
    assert {k:v["mm"] for k,v in item.e["dimensions"].items()} == {
        "cabinet.width":900,"cabinet.height":2000,"cabinet.depth":540}
    assert item.ledger["bad"]["status"]=="unresolved"


def test_no_cost_reconstruction_after_unmetered_review_timeout(monkeypatch):
    from use_cases import estimation_parts_check_runtime as pc
    monkeypatch.setattr(pc,"_reports",lambda *args:[dict(status="succeeded",raw_usage={
        "usage_unavailable":True,"request_cost_usd":None})])
    assert pc.load_estimation_cycle_cost(client=None,company_id="c",run_id="r",estimate_id="e") is None


def test_touch_hardware_deduplicated_and_existing_handles_excluded():
    from use_cases.labor9.labor91.parts import _push_latches
    fields = {key:dict(role="door",motion="hinged",view="v",box=[0,0,20,20]) for key in ("a","b","c")}
    geometry = dict(blocks={"b":dict(fields=fields)})
    g = dict(fields={key:dict(classification=dict(activation=act))
                     for key,act in zip(fields,("touch","handle","touch"))})
    parts = [dict(owner_id="b",role="door_front",instance_ref="v:"+k,quantity=1) for k in fields]
    parts.append(dict(owner_id="b",role="handle",instance_ref="v:c",quantity=1))
    for _ in range(2):
        _push_latches(g,geometry,[dict(block_id="b",parts=parts)],None)
    assert [r["instance_ref"] for r in parts if r["role"]=="push_latch"] == ["v:a"]



def test_printed_grid_requires_a_visible_separator_and_independent_height():
    from use_cases.labor9.labor91.geometry import _printed_face_grid
    cell = dict(view="v",box=[0,0,500,100],row=1,height_ref="height")
    field = dict(view="v",box=cell["box"],owner="a",role="drawer",dimensions={})
    block = dict(fields={"f":field},issues=[],envelope=dict(width=dict(mm=530)))
    g = dict(frames={"v":dict(width=1000,height=1000)},elements={
        "a":dict(quantity_status="measured_with_faces",cells=[cell])},
        evidence=dict(labels=[]),dimensions=dict(height=dict(mm=100,status="confirmed",refs=["edge"])),
        readings={key:dict(unit="relative_1000",views=["v"],proposal=dict(status="duplicate"),
                          box=[x,40,x+25,60],source_mm=n)
                  for key,x,n in [("w",150,500),("h",280,100)]})
    assert not _printed_face_grid(g,block,"a")
    g["evidence"]["labels"] = [["mark","v",[220,40,230,60],"×"]]
    g["dimensions"]["height"]["mm"]=90
    assert not _printed_face_grid(g,block,"a") and not field["dimensions"]
    g["dimensions"]["height"]["mm"]=100
    assert _printed_face_grid(g,block,"a")
    assert {axis:d["mm"] for axis,d in field["dimensions"].items()}==dict(width=500,height=100)


def test_cross_view_height_requires_matching_registered_grid():
    import numpy as np
    from use_cases.labor9.drawing_evidence import Evidence
    doc = Evidence.__new__(Evidence)
    doc.facts = {"registrations":[dict(method="shared_envelope",owner="cab",views=["inside","face"])]}
    doc._facade_grid = lambda owner,view: ("leaf",[10,60,110])
    gray = np.full((152,120),255,dtype=np.uint8)
    gray[[10,50,140],10:110] = 0
    doc.gray = lambda view:gray
    def recover(candidates):
        return doc._cross_view_height("body","cab","inside",dict(width=1000,height=1320),400,candidates)
    candidate = ("span","leaf",900)
    assert recover([candidate]) == ("span",900)
    assert not recover([("span","other",900)])
    assert not recover([candidate,("conflict","leaf",899)])
    gray[50,62:110] = 255
    assert not recover([candidate])


def test_closed_grid_fallback_has_no_guessed_rows_or_shared_gaps():
    from use_cases.labor9.labor91.visual import closed_front_grid
    boxes = [[12,11,57,49],[63,12,108,49],[12,52,58,110],[62,52,108,110]]
    def grid(rows):
        return closed_front_grid([10,60,110],rows,1)
    cells = grid(boxes)
    assert len(cells)==4 and cells[0][3]==cells[2][1]
    assert not grid(boxes[:-1])
    assert not grid(boxes+[boxes[0]])
    assert not closed_front_grid([10,60,110],boxes,2)
    assert not grid([*boxes[:2],[12,70,58,110],[62,70,108,110]])


def test_review_partition_ignores_bad_view_but_retains_other_items_and_valid_siblings():
    witnesses = {k:({"v1":{"v1","M01"}},{"E1"},set()) for k in ("one","two")}
    valid = correction()
    issue = correction(kind="issue",source="v1",target="v1",object_id="two")
    bad = correction(kind="issue",source="v1",target="v2")
    result = group_review.partition({"corrections":[bad,valid,issue]},witnesses)
    assert result["one"]["proposed"]==[valid]
    assert result["one"]["rejected"]==[dict(index=0,reason="wrong view")]
    assert result["two"]==dict(proposed=[issue],rejected=[])
    conflict = group_review.partition({"corrections":[valid,correction(value="height")]},witnesses)
    assert not conflict["one"]["proposed"] and len(conflict["one"]["rejected"])==2


def test_local_review_does_not_lose_unrelated_edits_on_invalid_inventory():
    def inventory(k,ok):
        return None,dict(objects={k:dict(parts=[1] if ok else [],composition_check=dict(complete=ok))}),None
    def resolve(packets,previous):
        return {k:inventory(k,v!="invalid") for k,v in packets.items()}
    compiled = dict(a="initial",b="initial",c="initial")
    records = resolve(compiled,{})
    checks = {k:dict(applied=False) for k in compiled}
    result = runtime92._settle_changes(resolve,compiled,dict(a="ok",b="invalid",c="ok"),records,checks)
    assert checks["a"]["applied"] and checks["c"]["applied"]
    assert not checks["b"]["applied"] and checks["b"]["pending"]
    assert result["b"]==records["b"]


def test_scope_to_parts_checks_ownership_and_does_not_count_hardware_as_drawers():
    from use_cases.labor9.labor91.parts_check import composition_check
    item = dict(parts=[dict(part_id="box",role="carcass_side",quantity=2),
                       dict(part_id="slide",role="drawer_slide",quantity=4)],
                element_links={"e":dict(scope="make",role="drawers.2",status="linked",part_ids=["slide"]),
                               "x":dict(scope="make",role="worktop",status="operation",part_ids=[])},
                labor91_assumptions=dict(working={"drawers.2.visible_drawers":dict(unit="count",working=2)}))
    assert not composition_check(item)["complete"]
    item["parts"].append(dict(part_id="elsewhere",role="drawer_front",quantity=2))
    assert not composition_check(item)["complete"]
    item["element_links"]["e"]["part_ids"].append("elsewhere")
    assert composition_check(item)["complete"]
    item["field_links"]={"unbound":dict(status="pending")}
    assert not composition_check(item)["complete"]
