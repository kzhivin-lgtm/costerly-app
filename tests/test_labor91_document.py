"""Offline document settlement. IDs may repeat across items, never within an item."""
from copy import deepcopy

import pytest

from use_cases.labor9.labor91 import document


def record(oid):
    ref = dict(company_id="c",run_id="r",source_sha256="pdf")
    row = dict(input_id="in-"+oid,input_payload=dict(company_id="c",run_id="r",
        evidence=dict(cycle_facts_ref=ref),object=dict(object_id=oid,quantity=1)))
    report = dict(stage="Parts Check",source_pdf_sha256="pdf",source_audit_sha256="proof-"+oid,
        run_id="r",input_ids=[row["input_id"]],objects={oid:dict(parts=[dict(part_id="panel",quantity=1)])})
    return report,row


def combine(records):
    return document.combine(records,object_order=["A","B"],company_id="c")


def test_combination_is_stable_and_does_not_mutate_checked_items():
    records = [record("B"),record("A")]
    original = deepcopy(records)
    report,rows = combine(records)
    assert list(report["objects"]) == ["A","B"]
    assert [r["input_id"] for r in rows] == ["in-A","in-B"]
    assert report == combine(reversed(records))[0]
    report["objects"]["A"]["parts"].clear()
    assert records == original


@pytest.mark.parametrize("field", ["company_id","run_id","source_sha256"])
def test_reject_mixed_identity_even_with_equal_item_counts(field):
    records = [record("A"),record("B")]
    records[1][1]["input_payload"]["evidence"]["cycle_facts_ref"][field] = "other"
    with pytest.raises(ValueError,match="mixed"):
        combine(records)


def test_roster_and_revisions():
    a,b = record("A"),record("B")
    for rows in ([a],[a,a],[a,b,record("C")]):
        with pytest.raises(ValueError):
            combine(rows)
    b[0]["input_ids"] = ["old"]
    with pytest.raises(ValueError,match="foreign"):
        combine([a,b])


def fixture():
    report,_ = combine([record("A"),record("B")])
    report["sheet_layout"] = dict(issues=[],groups=[dict(selection_key="sheet",candidate_id="ply",
        layout=dict(stock_count=1,splits=[]))])
    line = dict(selection_key="sheet",candidate_id="ply",purchase_kind="sheet",
        purchase_quantity=1,price_per_purchase_unit=100,total_cost=100,display_name="Plywood",
        object_purchases={},authority="company",allocations=[])
    plan = dict(parts_check_source=report,object_material_costs=[],lines=[line])
    facts,summaries = {},{}
    for oid,area,qty,price in [("A",250000,1,25),("B",750000,0,75)]:
        ref = dict(object_id=oid, material_requirement_id="req")
        line["allocations"].append(dict(ref,part_id="panel",quantity=1,area_mm2=area))
        line["object_purchases"][oid] = dict(quantity=qty,total=price)
        plan["object_material_costs"].append(dict(ref,cost_ex_vat=price))
        facts[oid] = dict(object_id=oid,input_id="in-"+oid,run_id="r",quantity=1,
            materials=[dict(family="plywood",requirement_id="req",part_sources=[
                dict(part_id="panel",quantity=1,source_quantity=1)])])
        report["objects"][oid]["parts"][0]["role"] = "door_front"
        row = dict(unit_price_line_id="__material_price__:sheet",purchase_quantity_value=qty,
                   required_material_value=area/1e6,total=price)
        summaries[oid] = dict(summary_materials=[row],materials_batch=price,
            subcontracted_work={},labor=dict(total=10),overhead=dict(cost=1,material_cost=price),
            self_cost_ex_vat=price+11,partial=False)
    return report,dict(plan=plan,facts=facts,summaries=summaries)


def test_same_local_ids_zero_topup_and_positive_area_share():
    report,priced = fixture()
    audit = document.reconcile(report,priced)
    assert audit["complete"],audit["issues"]
    assert audit["totals"]["self_cost"] == 12200
    assert audit["formats"][0]["purchased"] == 1
    assert audit["coverage"]["B"]["cost_audit"]["totals"]["purchases"] == 7500


def test_moving_one_cent_between_owners_keeps_total_but_breaks_area_policy():
    report,priced = fixture()
    line = priced["plan"]["lines"][0]
    for row,value in zip(priced["plan"]["object_material_costs"],[25.01,74.99]):
        row["cost_ex_vat"] = value
        line["object_purchases"][row["object_id"]]["total"] = value
    audit = document.reconcile(report,priced)
    assert {"sheet_area_share","requirement_share"} <= {i["code"] for i in audit["issues"]}


def test_missing_item_cannot_silently_reduce_document_price():
    report,priced = fixture()
    del priced["summaries"]["B"]
    audit = document.reconcile(report,priced)
    assert not audit["complete"] and audit["partial"]
    assert "missing_summary" in {i["code"] for i in audit["issues"]}


def test_inherited_finish_is_visible_even_when_all_costs_balance():
    report,priced = fixture()
    priced["facts"]["B"]["materials"][0]["part_sources"][0]["project_finish_refs"] = ["note"]
    audit = document.reconcile(report,priced)
    assert audit["complete"] and audit["partial"]
    assert audit["inherited_finishes"] == [dict(object_id="B",part_id="panel",family="plywood",source_refs=["note"])]


def test_shortage_is_checked_against_whole_document():
    report,priced = fixture()
    report["sheet_layout"]["groups"][0]["layout"]["stock_count"] = 2
    audit = document.reconcile(report,priced)
    assert not audit["complete"]
    assert [i["code"] for i in audit["issues"]] == ["sheet_shortage"]
