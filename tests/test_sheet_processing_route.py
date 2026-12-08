from copy import deepcopy
from decimal import Decimal
import pytest
from use_cases.sheet_processing_route import material_rows, procurement, validate_route
from use_cases.estimation_labor_v1 import sheet_pay_metrics, labor_work_metrics
from tests.test_object_cost_hierarchy import sheet_result


@pytest.mark.parametrize(("family", "format_mm", "specs", "variant", "stock_rate", "expected"), [
    ("mdf_hdf", (2800, 1300), {"surface": "acrylic_two_sided"}, "", 670, 720.85),
    ("plywood", (2440, 1220), {}, "plywood_surface:laminated_two_sided", 110, 160.85),
])
def test_finished_sheet_stock_uses_cutting_budget_without_replacing_known_stock_price(
        family, format_mm, specs, variant, stock_rate, expected):
    from use_cases.estimation_cnc_supplier_rates import supplier_sheet_rate

    assert supplier_sheet_rate(family, thickness_mm=17, size_mm=format_mm, specs=specs, stock_rate=stock_rate,
                               variant=variant) == (expected, "stock_plus_straight_cut_estimate")
    assert supplier_sheet_rate(family, thickness_mm=17, size_mm=format_mm, specs=specs, stock_rate=None,
                               variant=variant) == (None, "quote_required")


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
    from use_cases.labor_hours import override_lines
    from use_cases.subcontracted_work import choice_lines, split_costs
    kept, fees = split_costs(external, {"sheet-processing": 310.45})
    assert sum(x["total"] for x in kept) == 250
    assert fees["sheet-processing"] == {"label": "Sheet Processing", "amount": 310.45, "manual": True}
    assert split_costs(rows, {"sheet-processing": 310.45}) == (before, {})
    identity = {"estimate_id": "estimate", "object_id": "one", "company_id": "company"}
    quote, = choice_lines({"sheet-processing": 310.45}, **identity)
    hours, = override_lines({"packing": Decimal("2.3")}, quantity=1, **identity)
    assert quote.keys() == hours.keys()


def test_external_preparation_stays_our_paid_work_and_missing_quote_stays_partial():
    result=sheet_result(); result["selected_route"]="subcontractor"
    result["file_preparation"]["supplier_includes_preparation"]=False
    assert sheet_pay_metrics(result)["hours"]==Decimal(".5")
    result.update(subcontractor={"materials":[{"selection_key":"s","bundle_ex_vat":None}],"unpriced_sheets":1,"machining_ex_vat":0})
    result["edge_banding"].update(supplier_includes_tape=False,supplier_ex_vat=0,supplier_unpriced_metres=0)
    receipt=procurement(result,{"lines":[]},"one")
    assert receipt["partial"]
    assert material_rows([],receipt)[-1]["total"] is None


def test_supplier_includes_a_mixed_visible_scope_without_removing_other_purchases():
    rows = [
        {'item':'Visible panels','sheet_scope':{'requirement_ids':[],
            'source_requirement_ids':['shared-board']},'total':100},
        {'item':'LED','requirement_ids':['led'],'total':30},
        {'item':'Hardware','requirement_ids':['hinge'],'total':20},
    ]
    before = deepcopy(rows)
    result = material_rows(rows, {'route':'subcontractor','requirements':['shared-board'],
                                 'amount':400,'partial':False})
    assert [r['item'] for r in result] == ['LED','Hardware','Subcontractor sheet processing']
    assert sum(r['total'] for r in result) == 450
    assert rows == before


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



def test_edit_receipt_uses_acknowledged_material_costs_without_recalculating_old_lines(monkeypatch):
    import pandas as pd
    from use_cases import estimation, sheet_editor_catalog
    monkeypatch.setattr(estimation,'get_supabase_client',lambda:None)
    monkeypatch.setattr(sheet_editor_catalog,'warm_sheet_editor_catalog',lambda *args:None)
    def forbidden(*a,**kw):raise AssertionError('A receipt must not reinterpret pre-write material lines')
    monkeypatch.setattr(estimation,'_object_detail_material_rows',forbidden)
    row={'item':'Subcontractor sheet processing','total':269,'purchase_unit_cost':269,'sheet_processing_service':True}
    summary={'sheet_procurement':{'route':'subcontractor'},'summary_materials':[row],'materials_batch':269,'labor':{'total':0},'overhead':{'cost':0},
             'version':'object_costs_v3_1','self_cost_ex_vat':269,'vat_amount':48.42,'self_cost_total':317.42}
    receipt=estimation._project_detail_receipt({'object_id':'one','company_id':'c','quantity':1},pd.DataFrame([]),{},summary)
    assert receipt['sections'][0]['rows']==[]
    assert receipt['subcontracted_work']['sheet-processing']['amount']==269
    assert receipt['self_cost']['excl_vat']==receipt['subcontracted_work']['sheet-processing']['amount']
    from ui.material_groups import material_group_key
    assert material_group_key(row)=='panels'



def test_source_rebuild_retains_saved_route_for_the_existing_object(monkeypatch):
    import pandas as pd
    from use_cases import estimation_runtime as runtime
    previous={'sheet_processing_choices':{'one':'subcontractor'}}
    monkeypatch.setattr(runtime,'fetch_rfq_object_estimates',lambda *a:pd.DataFrame([{'object_id':'one','quantity':2}]))
    monkeypatch.setattr(runtime,'_saved_material_inputs',lambda *a:({},[]))
    monkeypatch.setattr(runtime,'fetch_rfq_estimate_material_plan',lambda *a:pd.DataFrame([{'plan_payload':previous}]))
    monkeypatch.setattr(runtime,'_calculate_material_plan',lambda **kw:{'material_plan':{},'facts_by_object':{}})
    monkeypatch.setattr(runtime,'_build_and_persist_material_plan',lambda **kw:kw['calculation']['material_plan'])
    result=runtime._recalculate_from_parts_check(None,estimate_id='e',run_id='r',company_id='c')
    assert result['sheet_processing_choices']=={'one':'subcontractor'}
    assert previous=={'sheet_processing_choices':{'one':'subcontractor'}}
