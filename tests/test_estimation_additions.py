from copy import deepcopy
from uuid import uuid4
import pandas as pd
import pytest
from tests.test_estimation_front_panels import _patch_witness
from use_cases.estimation_additions import choices,additional_catalog,patch_additions,validate_addition
from use_cases.estimation import _object_detail_material_rows
from use_cases.estimation_sheet_materials import sheet_panel_controls,material_purchase_controls
from use_cases.estimation_front_material_patch import patch_front_material_plan
from use_cases.estimation_labor_v1 import sheet_layout_basis,labor_work_metrics,labor_pay_metrics,with_coating_work


def witness():
    plan,lines,context=_patch_witness()
    return plan,lines,{'company_id':'company','revision':'add-tests','catalogs':context['catalogs']},context


def test_done_rebinds_stable_scope_when_its_original_basket_disappears():
    plan,lines,catalog,context=witness();groups=sheet_panel_controls(plan,lines,'one')
    changed,_,_=patch_front_material_plan(plan,object_id='one',source_lines=lines,
        choices={g['id']:'veneered_mdf@18' for g in groups},contexts={'mdf_hdf':context},sheet_groups=groups)
    controls=material_purchase_controls(changed,lines,'one')
    assert {g['id'] for g in controls if not g.get('purchase_only')}=={g['id'] for g in groups}
    assert all(g['selection_key'].startswith('mdf_hdf') for g in controls if not g.get('purchase_only'))


def test_extra_material_uses_catalog_shared_rounding_and_no_new_parts():
    plan,lines,catalog,_=witness();before=deepcopy(plan)
    choice=next(r for r in choices(catalog).values() if r['family']=='melamine_faced_particleboard')
    req='additional-material-'+str(uuid4())
    result,affected=patch_additions(plan,{req:{'choice_id':choice['id'],'quantity':.2}},object_id='one',object_quantity=1,catalog=catalog)
    assert result['parts_check_source']==before['parts_check_source']
    assert result['parts_check']==before['parts_check']
    assert len(result['lines'])==len(before['lines'])
    assert sum(l['purchase_quantity'] for l in result['lines'])==sum(l['purchase_quantity'] for l in before['lines'])
    assert sheet_layout_basis(result)==sheet_layout_basis(before)
    rows=_object_detail_material_rows(result,pd.DataFrame(lines),'one')
    extra=next(r for r in rows if (r.get('purchase_scope') or {}).get('id')==req)
    assert extra['required_material_value']==pytest.approx(.2)
    assert not extra['material_usage']
    assert sum(r['total'] for r in rows)==pytest.approx(sum(c['cost_ex_vat'] for c in result['object_material_costs']))
    bigger,_=patch_additions(result,{req:{'choice_id':choice['id'],'quantity':5}},object_id='one',object_quantity=1,catalog=catalog)
    assert sum(l['purchase_quantity'] for l in bigger['lines'])>sum(l['purchase_quantity'] for l in before['lines'])
    assert sum(a['area_mm2'] or 0 for l in bigger['lines'] for a in l['allocations'] if a['material_requirement_id']==req)==pytest.approx(5000000)
    retry,_=patch_additions(bigger,{req:{'choice_id':choice['id'],'quantity':5}},object_id='one',object_quantity=1,catalog=catalog)
    assert retry['lines']==bigger['lines']
    assert ('one',req) in affected


def test_additional_catalog_has_only_existing_choices_and_never_exposes_a_price():
    _,_,catalog,_=witness();data=additional_catalog(catalog)
    assert data['families'] and data['choices']
    from use_cases.estimation_additions import ADDITION_GROUPS, ADDITION_FAMILY_GROUP
    import json
    from pathlib import Path
    known=json.loads((Path(__file__).parent/'ui/fixtures/material_group_catalog_families.json').read_text())
    assert {r['family'] for r in known} <= ADDITION_FAMILY_GROUP.keys()
    all_families=[f for _,_,families in ADDITION_GROUPS for f in families]
    assert len(all_families)==len(set(all_families)) and len(ADDITION_GROUPS)==9
    assert {g['code'] for g in data['groups']}=={f['group'] for f in data['families']}
    assert all(f['group']==ADDITION_FAMILY_GROUP[f['code']] for f in data['families'])
    assert {r['id'] for r in data['choices']}==set(choices(catalog))
    assert all('price' not in str(row) for row in data['choices'])
    assert all(row['unit']=='m²' for row in data['choices'])
    with pytest.raises(ValueError):validate_addition(catalog,{'choice_id':'from-another-catalog','quantity':1})
    choice=next(iter(choices(catalog)))
    for value in [0,-1,float('nan'),float('inf'),1000001]:
        with pytest.raises(ValueError):validate_addition(catalog,{'choice_id':choice,'quantity':value})


def test_additional_hours_are_separate_and_survive_preserved_coating_refresh():
    from tests.test_labor_work_editing import labor_state
    state=labor_state();base=labor_work_metrics(state);extra=labor_work_metrics(state,overrides={'additional-work':'2.5'})
    assert extra['additional-work']==labor_pay_metrics(2.5)
    assert extra['labor']['hours']==base['labor']['hours']+extra['additional-work']['hours']
    assert extra['labor']['total']==base['labor']['total']+extra['additional-work']['total']
    refreshed=with_coating_work(extra,None,overrides={'additional-work':'2.5'})
    assert refreshed['additional-work']==extra['additional-work']
    assert refreshed['labor']['hours']==extra['labor']['hours']


@pytest.mark.parametrize('kind,fields,unit',[
    ('piece',{'quantity':2},'pc'),
    ('linear_cut',{'length_mm':2000,'quantity':1},'m'),
    ('volume_direct',{'volume_mm3':2000000000,'quantity':None},'m³'),
])
def test_added_non_sheet_quantity_keeps_the_catalog_unit(kind,fields,unit):
    plan,lines,_,_=witness();req='additional-material-'+str(uuid4())
    stock=deepcopy(plan['lines'][0]);stock.update(selection_key='extra|kind='+kind,purchase_kind=kind,
        purchase_quantity=2,total_cost=100,purchasable_dimensions={},package_quantity=1,
        display_name='Additional purchase',label_specifications={})
    stock.pop('object_purchases',None)
    stock['allocations']=[{**stock['allocations'][0], 'material_requirement_id':req,'demand_id':'one:'+req,
        'area_mm2':None,'length_mm':None,'width_mm':None,'quantity':None,**fields}]
    plan['lines'].append(stock);plan['object_material_costs'].append({'object_id':'one','material_requirement_id':req,'cost_ex_vat':100})
    plan['additional_materials']={'one':{req:{'material':{},'display_unit':unit}}}
    row=next(r for r in _object_detail_material_rows(plan,pd.DataFrame(lines),'one') if (r.get('purchase_scope') or {}).get('id')==req)
    assert row['required_material_value']==2 and row['required_material_unit']==unit
    assert row['total']==100


def test_combined_material_and_manual_hours_save_reuses_physical_labor_but_updates_full_cost(monkeypatch):
    from use_cases import estimation as e
    from use_cases.labor_hours import override_lines,validate_hours
    from tests.test_labor_work_editing import labor_state
    plan,source,_,_=witness();obj={'object_id':'one','company_id':'company','run_id':'run','quantity':1}
    context={'plan':plan,'parts':{},'machinery':{},'settings':{'production_workers':2,'workdays_per_month':21,
             'hours_per_day':8,'vat_percent':18},'monthly':{'rent_facilities_cost':1000}}
    monkeypatch.setattr(e,'load_object_labor',lambda *a,**k:labor_state())
    base,_=e._full_cost_summary(object(),estimate_id='estimate',obj=obj,lines=pd.DataFrame(source),material_batch=0,context=context,persist=False)
    rows=source+[{'source':e._FULL_COST_SOURCE,'raw_agent_json':base}]+override_lines({'additional-work':validate_hours('2.5')},
        estimate_id='estimate',object_id='one',company_id='company',quantity=1)
    def forbidden(*a,**k):raise AssertionError('Manual hours rebuilt the accepted physical route')
    monkeypatch.setattr(e,'load_object_labor',forbidden)
    changed,_=e._full_cost_summary(object(),estimate_id='estimate',obj=obj,lines=pd.DataFrame(rows),material_batch=0,
        context={**context,'preserve_labor':True},persist=False)
    assert float(changed['labor']['hours'])==pytest.approx(float(base['labor']['hours'])+2.5)
    assert float(changed['labor']['total'])==pytest.approx(float(base['labor']['total'])+156.25)
    assert changed['materials_batch']==base['materials_batch']
    assert changed['overhead']['cost']>base['overhead']['cost']
    assert changed['self_cost_ex_vat']>base['self_cost_ex_vat']+156.25
    assert changed['vat_amount']==round(changed['self_cost_ex_vat']*.18,2)


def test_additional_work_is_in_the_frozen_summary_and_uses_saved_not_live_rates():
    from tests.test_proposal_summary import saved_snapshot
    from use_cases.proposal_summary import summary_rows,build_summary_xlsx
    from openpyxl import load_workbook
    from io import BytesIO
    snapshot=saved_snapshot();saved=snapshot['calculation']['lines'][0]['raw_agent_json']
    saved['labor_work']['additional-work']={'hours':2.5,'pay':125,'taxes':31.25,'total':156.25}
    saved['labor']={'hours':3.5,'pay':175,'taxes':43.75,'total':218.75}
    rows=summary_rows(snapshot)[1];extra=next(r for r in rows if r['name']=='Additional Work')
    assert extra['hours']==2.5 and extra['taxes']==31.25 and extra['total']==156.25
    workbook=load_workbook(BytesIO(build_summary_xlsx(snapshot=snapshot)))
    assert any('Additional Work' in row for row in workbook.active.values)


@pytest.mark.parametrize('family,specs',[('hardware_hinge',({},{})),('hardware_drawer_slide',({'nominal_length':300},{'nominal_length':500}))])
def test_explicit_hardware_model_keeps_its_price_unit_and_independent_purchase(family,specs):
    plan,_,catalog,_=witness();catalog['revision']='scoped-'+family
    c=catalog['catalogs'];c['material_families'].append({'family_id':family,'family_code':family,'active':True})
    c['material_pricing_policies'].append({'family_id':family,'active':True,'purchase_format_policy':'not_required',
        'pricing_key_attribute_codes':['nominal_length'] if family=='hardware_drawer_slide' else []})
    for index,(spec,price) in enumerate(zip(specs,(20,80))):
        c['reference_positions'].append({'reference_position_id':'exact-'+str(index),'family_code':family,
            'canonical_name':'Runner, '+str(spec.get('nominal_length',index))+' mm' if specs[0] else 'Hinge, Model '+str(index),
            'specifications':spec,'prices':[{'model_price_id':'price-'+str(index),'status':'active','currency':'ILS',
             'price_scope':'retail_package','unit':'ea','price_typical':price}],'supply_formats':[]})
    offered=[r for r in choices(catalog).values() if r['family']==family and not r.get('legacy_only')]
    assert len(offered)==2
    edits={'additional-material-'+str(uuid4()):{'choice_id':row['id'],'quantity':2} for row in offered}
    result,_=patch_additions(plan,edits,object_id='one',object_quantity=1,catalog=catalog)
    stock=[r for r in result['lines'] if r['selection_key'].split('|',1)[0]==family and '|catalog_variant=' in r['selection_key']]
    assert len(stock)==2 and sorted(r['total_cost'] for r in stock)==[40,160]
    assert result['parts_check']==plan['parts_check']
    assert all(r['authority']=='israel_reference' for r in stock)


def test_final_company_marker_matches_the_priced_company_choice_and_filtered_menu():
    plan,_,catalog,_=witness();catalog['revision']='company-final-choice'
    c=catalog['catalogs'];c['items']=[{'company_material_id':'owned','canonical_name':'MDF 17 mm',
        'specifications':{'material_family':'mdf_hdf','board_type':'mdf','surface':'raw','thickness':17}}]
    c['offers']=[{'offer_id':'offer','company_material_id':'owned','status':'active','currency':'ILS','price_scope':'material_only',
        'normalized_unit':'sqm','normalized_price':80,'source_price':238.144,'source_unit':'sheet','purchase_unit':'sheet',
        'vat_included':False,'purchasable_dimensions':{'length_mm':2440,'width_mm':1220}}]
    d=additional_catalog(catalog);owned=[r for r in d['choices'] if r['company']]
    assert len(owned)==1 and owned[0]['values']['thickness']=='17'
    req='additional-material-'+str(uuid4());result,_=patch_additions(plan,{req:{'choice_id':owned[0]['id'],'quantity':1}},object_id='one',object_quantity=1,catalog=catalog)
    row=next(r for r in result['lines'] if any(a['material_requirement_id']==req for a in r['allocations']))
    assert row['authority']=='company' and row['candidate_id'].endswith('offer')
    assert all('price' not in r for r in d['choices'])
