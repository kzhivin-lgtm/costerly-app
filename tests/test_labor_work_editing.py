from copy import deepcopy
from decimal import Decimal
from html.parser import HTMLParser

import pandas as pd
import pytest

from screens.estimation_labor_v1 import _labor_html
from use_cases.estimation_labor_v1 import labor_work_metrics, sheet_pay_metrics
from use_cases.labor_hours import BLOCKS, override_lines, overrides_from_lines, validate_hours
from ui.object_detail_view import overhead_section_html
from use_cases.overhead_engine import estimate_object_overhead


def labor_state():
    return {'status':'ready', 'result':{
        'in_house_route':'cnc', 'work':{'blank_count':4, 'machine_minutes':60,
            **{key:0 for key in ('setup_minutes','load_minutes','unload_minutes','cleanup_minutes',
                'cut_minutes','move_minutes','drilling_minutes','tool_change_minutes')}},
        'in_house':{'operator_hours':4}, 'file_preparation':{'minutes':60},
        'edge_banding':{'minutes':60,'metres':10}, 'cnc_edging':{'minutes':60},
        'issues':[], 'unplaced_blanks':0, 'joined_parts':[]},
        'assembly':{'planned_minutes':Decimal(120),'common_roles_for_review':[],'blocks':[]},
        'preparation':{'checking_minutes':30,'packing_minutes':15,'checking_known':True,
            'packing_partial':False,'interfaces':[],'packing_units':[],'issues':[]}}


def test_cnc_split_keeps_original_sheet_payroll_and_source_norms():
    state=labor_state();original=deepcopy(state)
    work=labor_work_metrics(state)
    assert work['sheet-processing']==sheet_pay_metrics(state['result'])
    assert [work[key]['hours'] for key in ('cnc-operator','file-preparation','edge-banding')]==[4,1,1]
    assert work['labor']['hours']==Decimal('8.75')
    assert work['labor']['total']==Decimal('546.88')
    assert state==original


def test_edge_visibility_uses_applicability_not_a_saved_zero_hour_override():
    state=labor_state()
    applicable=_labor_html(state,overrides={'edge-banding':'0'})
    assert 'data-line-id="edge-banding"' in applicable
    state['result']['edge_banding']={'minutes':0,'metres':0}
    state['result']['cnc_edging']={'minutes':0}
    absent=_labor_html(state)
    assert 'data-line-id="edge-banding"' not in absent
    assert 'data-line-id="edge-banding"' in _labor_html(state,overrides={'edge-banding':'2'})


def test_saved_old_sheet_override_is_retained_and_new_specific_edit_changes_one_share():
    state=labor_state();original=deepcopy(state)
    work=labor_work_metrics(state,overrides={'sheet-processing':'9'})
    assert [work[key]['hours'] for key in ('cnc-operator','file-preparation','edge-banding')]==[6,Decimal('1.5'),Decimal('1.5')]
    assert work['sheet-processing']['hours']==9
    changed=labor_work_metrics(state,overrides={'sheet-processing':'9','file-preparation':'2'})
    assert changed['cnc-operator']['hours']==6 and changed['edge-banding']['hours']==Decimal('1.5')
    assert changed['sheet-processing']['hours']==Decimal('9.5')
    assert state==original


@pytest.mark.parametrize('key', ['cnc-operator','file-preparation','edge-banding','part-coating',
    'assembly','additional-assembly','trial-fit','packing'])
def test_every_terminal_work_saves_per_item_and_counts_once(key):
    state=labor_state();baseline=labor_work_metrics(state)
    lines=override_lines({key:validate_hours('12.3')},estimate_id='e',object_id='o',company_id='c',quantity=3)
    overrides=overrides_from_lines(pd.DataFrame(lines));work=labor_work_metrics(state,quantity=3,overrides=overrides)
    assert overrides=={key:'4.1'} and work[key]['hours']==Decimal('12.3')
    assert lines[0]['cost']==0 and lines[0]['company_id']=='c'
    expected=(labor_work_metrics(state,quantity=3)['labor']['hours']
              -labor_work_metrics(state,quantity=3)[key]['hours']+Decimal('12.3'))
    assert work['labor']['hours']==expected


def test_unavailable_work_stays_unknown_until_explicit_override_including_zero():
    state={'status':'preparing'}
    assert labor_work_metrics(state)['labor'] is None
    work=labor_work_metrics(state,overrides={'trial-fit':'0'})
    assert work['trial-fit']['hours']==0 and work['packing'] is None
    assert work['labor']['hours']==0 and work['labor']['partial'] is True
    assert all(key not in BLOCKS for key in ('labor','part-production','cnc','assembly-stage','preparation-packing'))


class WorkEditors(HTMLParser):
    def __init__(self):
        super().__init__();self.editors=[]
    def handle_starttag(self,tag,attrs):
        data=dict(attrs)
        if data.get('data-field')=='labor_hours':self.editors.append(data['data-line-id'])


def test_actual_cnc_view_has_only_elements_and_work_breakdown_and_terminal_editors():
    state=labor_state();state['assembly']=None
    html=_labor_html(state,object_id='o',elements=[{'label':'B01','rows':[]}])
    parsed=WorkEditors();parsed.feed(html)
    assert set(parsed.editors)=={'cnc-operator','file-preparation','edge-banding',
        'part-coating','block-assembly','hardware-fitting','additional-assembly','trial-fit','packing','additional-work'}
    assert '>CNC</div>' in html and 'Elements' in html
    assert html.count('data-sheet-processing-route') == 2
    assert 'Subcontractor sheet rates' not in html and 'Materials + labor' not in html
    assert 'Social +25%' in html


def test_new_leaf_hours_feed_saved_self_cost_and_overhead_once(monkeypatch):
    from use_cases import estimation
    state=labor_state();original=deepcopy(state)
    monkeypatch.setattr(estimation,'load_object_labor',lambda *a,**k:state)
    hours={key:Decimal('1') for key in ('cnc-operator','file-preparation','edge-banding','assembly',
        'part-coating','additional-assembly','trial-fit','packing')}
    lines=pd.DataFrame(override_lines(hours,estimate_id='e',object_id='o',company_id='c',quantity=1))
    summary,_=estimation._full_cost_summary(None,estimate_id='e',obj={'object_id':'o','run_id':'r','company_id':'c','quantity':1},
        lines=lines,material_batch=1000,context={'plan':{'lines':[]},'parts':{'status':'ready','payload':'saved'},
        'machinery':{},'settings':{'production_workers':1,'workdays_per_month':20,'hours_per_day':8,'vat_percent':18},
        'monthly':{'rent_facilities_cost':1600}},persist=False)
    assert Decimal(summary['labor']['hours'])==8 and Decimal(summary['labor']['total'])==Decimal('562.5')
    assert Decimal(summary['overhead']['labor_hours'])==8 and summary['overhead']['cost']==80
    assert summary['self_cost_ex_vat']==1642.5
    assert set(summary['labor_work'])>=set(hours)
    assert state==original


def test_overhead_has_one_shared_header_outside_all_groups():
    result=estimate_object_overhead(company_id='c',estimate_id='e',object_id='o',
        settings={'production_workers':1,'workdays_per_month':20,'hours_per_day':8},
        overhead_monthly={'rent_facilities_cost':1600,'electricity_utilities_cost':160},labor_hours=8,labor_cost=500,material_cost=1000)
    html=overhead_section_html(result)
    assert html.count('>Monthly cost<')==1 and html.count('>Allocation<')==1
    assert html.index('object-detail-overhead-column-headings')<html.index('object-detail-group--leaf')
    assert '<details class="object-detail-group">' not in html


@pytest.mark.parametrize('rates, expected', [([(50,200),(100,200)],75), ([(50,100),(100,300)],87.5), ([(125,200)],125)])
def test_company_wage_uses_production_hours_not_an_unweighted_average(rates, expected):
    from types import SimpleNamespace
    from unittest.mock import MagicMock, call
    from db.repositories import fetch_company_production_labor_rate
    query = MagicMock()
    query.select.return_value = query.eq.return_value = query.is_.return_value = query
    query.execute.return_value = SimpleNamespace(data=[{'pay_type':'hourly_rate','gross_hourly_rate':rate,
                                                       'monthly_hours':hours} for rate,hours in rates],count=len(rates))
    assert fetch_company_production_labor_rate(SimpleNamespace(table=lambda _:query), 'company-a') == expected
    assert call('company_id','company-a') in query.eq.call_args_list
    assert call('department','production') in query.eq.call_args_list


def test_company_wage_reaches_render_saved_work_and_manual_hours():
    state = labor_state()
    state['labor_hourly_rate'] = 125
    state['coating'] = {'batches':[{'route':'in_house'}], 'hours':'2','partial':False}
    work = labor_work_metrics(state, overrides={'additional-work':3})
    assert work['sheet-processing']['pay'] == Decimal(750)
    assert work['additional-work']['pay'] == Decimal(375)
    assert work['part-coating']['pay'] == Decimal(250)
    html = _labor_html({**state,'coating':None}, overlay_revision='r',object_id='o')
    assert 'data-labor-hourly-rate="125"' in html
    assert 'data-unit="h"' in html
    assert html.count('data-overlay-layer="front"') == 1


def test_monthly_production_salary_has_200_hours_in_company_average():
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    from db.repositories import fetch_company_production_labor_rate
    query = MagicMock()
    query.select.return_value = query.eq.return_value = query.is_.return_value = query
    query.execute.return_value = SimpleNamespace(data=[
        {'pay_type':'monthly_salary','gross_monthly_salary':20000,'monthly_hours':None},
        {'pay_type':'hourly_rate','gross_hourly_rate':50,'monthly_hours':100},
    ], count=2)
    assert fetch_company_production_labor_rate(SimpleNamespace(table=lambda _:query), 'company') == pytest.approx(25000/300)


def test_subcontracted_coating_reuses_work_row_without_recipe_details():
    from screens.estimation_labor_v1 import _coating_row
    audit = {'booth_availability':'not_in_house', 'parts':[{}], 'batches':[
        {'route':'not_in_house','finish':'lacquer','area_m2':6.52}], 'area_m2':6.52}
    before = deepcopy(audit)
    html = _coating_row(audit, None, {'amount':956.35,'label':'Coating'})
    assert '<div class="object-detail-work-row"' in html
    assert 'data-field="subcontractor_unit_price"' in html
    assert '>₪147</div>' in html and '>6.5</span>' in html
    assert 'data-coating-area="6.52"' in html
    assert 'data-field="labor_hours"' not in html
    assert 'Included in finish recipe' not in html
    assert 'data-work-route' not in html
    assert audit == before


def test_legacy_manual_budget_without_split_is_not_invented_as_edge_banding():
    state=labor_state()
    state['result']['in_house']['operator_hours']=0
    state['result']['file_preparation']['minutes']=0
    state['result']['cnc_edging']['minutes']=0
    work=labor_work_metrics(state,overrides={'sheet-processing':'9'})
    assert work['sheet-processing']['hours']==9
    assert work['cnc-operator']['hours']==9 and work['edge-banding']['hours']==0


def test_manual_sheet_hours_are_rendered_even_when_calculated_source_is_unavailable():
    html=_labor_html({'status':'preparing'},overrides={'sheet-processing':'2'})
    assert 'data-field="labor_hours" data-line-id="sheet-processing" data-original-value="2"' in html
    assert 'Preparing Sheet Processing' in html


def test_cnc_is_readonly_rollup_before_reference_elements_and_keeps_source_cost():
    import re
    state=labor_state();original=deepcopy(state)
    html=_labor_html(state,object_id='o',elements=[{'label':'B01','rows':[]}], overrides={'file-preparation':'2'})
    summary=re.search(r'data-cost-band="cnc"(.*?)</summary>',html,re.S).group(1)
    assert 'data-labor-aggregate="true"' in summary
    assert 'data-labor-detail="cnc"' in summary
    assert 'contenteditable' not in summary
    assert '>7.0<' in summary and '>₪350<' in summary and '>₪438<' in summary
    assert html.index('data-cost-band="cnc"') < html.index('class="object-detail-cnc-elements"')
    assert labor_work_metrics(state,overrides={'file-preparation':'2'})['labor']['hours']==Decimal('9.75')
    assert state==original


def test_coating_visibility_retains_real_finishes_mixed_parts_and_positive_overrides():
    state = labor_state()
    state['coating'] = {'parts': [], 'batches': [], 'issues': [], 'partial': False, 'hours': '0'}
    def hidden(overrides=None):
        import re
        return bool(re.search(r'data-cost-band="part-coating"[^>]*\bhidden\b', _labor_html(state, overrides=overrides)))
    assert hidden()
    assert not hidden({'part-coating': '2'})
    for applicable in ({'parts': [{}]}, {'partial': True}, {'issues': ['finish unknown']}):
        state['coating'] = {**{'parts': [], 'batches': [], 'issues': [], 'partial': False, 'hours': '0'}, **applicable}
        assert not hidden()


def test_solid_wood_row_requires_owned_parts_or_explicit_work():
    state = labor_state()
    state['solid_wood'] = {'parts': [], 'operations': [], 'hours': '0', 'partial': True}
    assert 'data-cost-band="solid-wood"' not in _labor_html(state)
    state['solid_wood']['parts'] = [{'part_id': 'worktop', 'recipe': None, 'quantity': '1'}]
    assert 'data-cost-band="solid-wood"' in _labor_html(state)
    state['solid_wood']['parts'] = []
    assert 'data-cost-band="solid-wood"' in _labor_html(state, overrides={'solid-wood': '2'})


@pytest.mark.parametrize('persisted_hours', [False, True])
def test_price_only_reuses_saved_work_and_recalculates_only_dependent_reserves(monkeypatch, persisted_hours):
    from use_cases import estimation
    from use_cases.part_coating import calculate_part_coating
    obj={'object_id':'o','company_id':'c','run_id':'r','estimate_id':'e','quantity':1}
    work=labor_work_metrics(labor_state())
    audit=calculate_part_coating({'lines':[]},object_id='o')
    settings={'production_monthly_hours':200,'vat_percent':18,'warranty_reserve_percent':5}
    monthly={'rent_facilities_cost':1600}
    previous=estimate_object_overhead(company_id='c',estimate_id='e',object_id='o',settings=settings,
        overhead_monthly=monthly,labor_hours=float(work['labor']['hours']),labor_cost=float(work['labor']['total']),material_cost=1000)
    saved={'basis_sha256':'before','labor_basis_sha256':'same-work','labor':work['labor'],'labor_work':work,
        'labor_blocks':{'sheet_processing':work['sheet-processing'],'assembly':work['assembly-stage']},
        'overhead':previous,'part_coating':audit,'labor_hourly_rate':125,'quantity':1}
    if persisted_hours:
        # Actual saved JSON retains Decimal hours as text, unlike the live object.
        saved['overhead'] = {**previous, 'labor_hours':str(previous['labor_hours'])}
    policies=estimation._material_policy_lines(estimate_id='e',object_id='o',company_id='c',settings=settings,
        primary_material_total=1000,coating_material_total=0)
    lines=pd.DataFrame([{'source':estimation._FULL_COST_SOURCE,'raw_agent_json':saved},*policies])
    plan={'lines':[],'parts_check':{'o':{'materials':[]}}}
    context=estimation._saved_pricing_context(obj,lines,plan)
    assert context and context['pricing_only']
    monkeypatch.setattr(estimation,'calculate_part_coating',lambda *a,**k:pytest.fail('Unchanged coating recalculated'))
    monkeypatch.setattr(estimation,'load_object_labor',lambda *a,**k:pytest.fail('Unchanged work recalculated'))
    monkeypatch.setattr('use_cases.solid_wood.calculate_solid_wood',lambda *a,**k:pytest.fail('Unchanged solid wood recalculated'))
    monkeypatch.setattr(estimation,'estimate_object_overhead',lambda *a,**k:pytest.fail('Monthly overhead recalculated'))
    monkeypatch.setattr(estimation,'_object_detail_material_rows',lambda *a,**k:[{'item':'Board','total':2000}])
    result,_=estimation._full_cost_summary(None,estimate_id='e',obj=obj,lines=lines,material_batch=2000,context=context,persist=False)
    expected=estimate_object_overhead(company_id='c',estimate_id='e',object_id='o',settings=settings,
        overhead_monthly=monthly,labor_hours=float(work['labor']['hours']),labor_cost=float(work['labor']['total']),material_cost=2000,
        partial=bool(work['labor']['partial']))
    import json
    assert result['labor'] == json.loads(json.dumps(saved['labor'],default=str))
    assert result['part_coating'] == json.loads(json.dumps(audit,default=str))
    assert result['overhead']=={**expected, 'labor_hours':saved['overhead']['labor_hours']}
    old_monthly=[row for row in previous['lines'] if 'percent' not in row['raw_agent_json']]
    new_monthly=[row for row in result['overhead']['lines'] if 'percent' not in row['raw_agent_json']]
    assert new_monthly == old_monthly


@pytest.mark.parametrize('hours',[0,3.5])
def test_incremental_overhead_matches_full_calculation_including_zero_hours(hours):
    from use_cases.overhead_engine import reprice_overhead_materials
    kwargs={'company_id':'c','estimate_id':'e','object_id':'o',
        'settings':{'production_monthly_hours':200,'vat_percent':18,'warranty_reserve_percent':5},
        'overhead_monthly':{'rent_facilities_cost':1600},'labor_hours':hours,'labor_cost':hours*125}
    previous=estimate_object_overhead(**kwargs,material_cost=1000)
    assert reprice_overhead_materials(previous,material_cost=2000,labor_cost=hours*125)==estimate_object_overhead(
        **kwargs,material_cost=2000)
