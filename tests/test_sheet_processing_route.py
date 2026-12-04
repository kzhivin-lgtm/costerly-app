from copy import deepcopy
from decimal import Decimal
import pytest
from use_cases.sheet_processing_route import material_rows, procurement, validate_route
from use_cases.estimation_labor_v1 import sheet_pay_metrics, labor_work_metrics
from tests.test_object_cost_hierarchy import sheet_result


def test_supplier_replaces_only_included_stock_and_tape_without_payroll_on_fee():
    result = sheet_result()
    result.update(selected_route="subcontractor", subcontractor={"materials":[{"selection_key":"s", "bundle_ex_vat":300}],
        "unpriced_sheets":0,"machining_ex_vat":30})
    result["work"]["sheet_count"]=1
    result["file_preparation"]["supplier_includes_preparation"]=True
    result["edge_banding"].update(supplier_includes_tape=True, supplier_ex_vat=40, supplier_unpriced_metres=0)
    plan={"lines":[{"selection_key":"s","allocations":[{"object_id":"one","material_requirement_id":"sheet"}]}],
          "parts_check":{"one":{"materials":[{"material_role":"edge_banding","requirement_id":"tape"}]}}}
    receipt=procurement(result,plan,"one")
    rows=[{"item":n,"requirement_ids":[n],"total":v} for n,v in
          (("sheet",100),("tape",10),("light",20),("wood",200),("handle",30))]
    before=deepcopy(rows)
    external=material_rows(rows,receipt)
    assert [x["item"] for x in external]==["light","wood","handle","Subcontractor sheet processing"]
    assert sum(x["total"] for x in external)==620 and receipt["amount"]==370
    assert sheet_pay_metrics(result)["total"]==0
    assert rows==before and material_rows(rows,None)==before
    # Saved in-house overrides survive but cannot re-add supplier's staff.
    work=labor_work_metrics({"status":"ready","result":result},overrides={"sheet-processing":"999","cnc-operator":"999"})
    assert work["sheet-processing"]["hours"]==0


def test_external_preparation_stays_our_paid_work_and_missing_quote_stays_partial():
    result=sheet_result(); result["selected_route"]="subcontractor"
    result["file_preparation"]["supplier_includes_preparation"]=False
    assert sheet_pay_metrics(result)["hours"]==Decimal(".5")
    result.update(subcontractor={"materials":[{"selection_key":"s","bundle_ex_vat":None}],"unpriced_sheets":1,"machining_ex_vat":0})
    result["edge_banding"].update(supplier_includes_tape=False,supplier_ex_vat=0,supplier_unpriced_metres=0)
    assert procurement(result,{"lines":[]},"one")["partial"]


@pytest.mark.parametrize("value",[None,"CNC","other","",1,True])
def test_invalid_routes_are_rejected(value):
    with pytest.raises(ValueError):validate_route(value)


def test_orthographic_consensus_rejects_bad_ocr_anchor_without_changing_its_digits():
    from tools.estimation_block_geometry import validated_view_spans
    view={"view_id":"v","width":1000,"height":1000}
    spans=[{"axis":a,"bounds":[0,n],"value_mm":v,"source_id":str(i)} for i,(a,n,v) in enumerate(
        [("x",400,1600),("y",200,800),("y",300,1200),("x",100,100)])]
    original=deepcopy(spans);kept,rejected=validated_view_spans(view,spans)
    assert kept==spans[:3] and rejected[0]["value_mm"]==100 and spans==original
    assert "corroborated" in rejected[0]["reason"]
    # One or two readings, or an evenly split drawing, cannot establish a verdict.
    assert validated_view_spans(view,spans[:1]+spans[-1:])[1]==[]
    split=spans[:2]+[dict(spans[2],value_mm=300),spans[3]]
    assert validated_view_spans(view,split)[1]==[]


def test_handle_allowance_is_30_only_for_unmatched_handles():
    from use_cases.material_engine_adapter import _assumption_candidate
    def make(family):
        return _assumption_candidate(object_id="one",requirement_id="r",material={"family":family,"unit":"piece"},selection_key=None,parts=[],reason_code="no_candidate")
    handle, audit=make("hardware_handle")
    assert handle.price_per_purchase_unit==30 and audit["assumption_price"]["amount"]==30
    assert make("hardware_electrical_component")[0].price_per_purchase_unit==200


@pytest.mark.parametrize("route",["in_house","subcontractor"])
def test_saved_route_uses_serialized_plan_and_existing_cost_receipt_without_material_rebuild(monkeypatch, route):
    import pandas as pd
    from use_cases import estimation_runtime as runtime, estimation
    old={"status":"planned","lines":[],"parts_check":{},"object_quantities":{"one":1},"front_panel_choices":{},"object_material_costs":[]}
    original=deepcopy(old); writes=[]; costs=[]
    monkeypatch.setattr(runtime,"fetch_rfq_estimate_material_plan",lambda *_:pd.DataFrame([{"plan_payload":old}]))
    monkeypatch.setattr(runtime,"fetch_rfq_object_estimates",lambda *_:pd.DataFrame([{"object_id":"one","quantity":1}]))
    monkeypatch.setattr(runtime,"upsert_rfq_estimate_material_plan",lambda *a,**kw:writes.append(kw))
    monkeypatch.setattr(estimation,"apply_material_plan_allocations",lambda *a,**kw:costs.append(kw) or {"one":{"approved":False}})
    result=runtime._recalculate_front_panel_materials(None,estimate_id="e",run_id="r",company_id="c",choices={},
        quantity_edits={},norm_edits={},purchase_edits={},sheet_edits={("one","__processing_route__"):{"route":route}})
    assert old==original and result["sheet_processing_choices"]=={"one":route}
    assert len(writes)==1 and costs[0]["preserve_labor"] is False
    assert costs[0]["changed_quantity_objects"]=={"one"}
    assert result["_object_detail_receipts"]["one"]["approved"] is False


def test_failed_route_publication_is_not_reported_as_success(monkeypatch):
    import pandas as pd
    from use_cases import estimation_runtime as runtime, estimation
    old={"status":"planned","lines":[],"parts_check":{},"object_quantities":{"one":1},"object_material_costs":[]}
    monkeypatch.setattr(runtime,"fetch_rfq_estimate_material_plan",lambda *_:pd.DataFrame([{"plan_payload":old}]))
    monkeypatch.setattr(runtime,"fetch_rfq_object_estimates",lambda *_:pd.DataFrame([{"object_id":"one","quantity":1}]))
    monkeypatch.setattr(estimation,"apply_material_plan_allocations",lambda *a,**kw:{})
    def fail(*a,**kw):raise RuntimeError("write failed")
    monkeypatch.setattr(runtime,"upsert_rfq_estimate_material_plan",fail)
    with pytest.raises(RuntimeError,match="write failed"):
        runtime._recalculate_front_panel_materials(None,estimate_id="e",run_id="r",company_id="c",choices={},
            quantity_edits={},norm_edits={},purchase_edits={},sheet_edits={("one","__processing_route__"):{"route":"subcontractor"}})
    assert "sheet_processing_choices" not in old
