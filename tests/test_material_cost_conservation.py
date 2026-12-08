"""Material identity and money stay independent of source tier and presentation."""
from copy import deepcopy
from decimal import Decimal

import pytest

from use_cases.material_engine import MaterialDemand, MaterialSupplyCandidate, MaterialEngineError, plan_material_purchases
from use_cases.material_engine_adapter import build_material_plan, material_plan_snapshot, settle_material_purchases, object_purchase_key
from use_cases.estimation import _material_rows_from_plan
from use_cases.estimation_sheet_materials import sheet_rows, sheet_panel_controls
from tests.test_material_engine_adapter import _catalogs, _offer, _reference_position, _reference_price, _reference_format


def catalog(authority):
    reference = _reference_position(prices=[_reference_price(unit='sheet', typical='137.17')], formats=[_reference_format()])
    return _catalogs(*([_offer('private-price', price='100.03')] if authority == 'company' else []),
                     reference_positions=[] if authority == 'assumption' else [reference])


def physical_facts():
    result = {}
    for oid, roles in [('first', ['door_front', 'carcass_side']), ('second', ['cabinet_shelf'])]:
        materials, parts = [], []
        for number, role in enumerate(roles):
            pid, rid = f'physical:{number}:panel', f'material-{number}'
            source = {'part_id': pid, 'role': role, 'owner_id': 'body', 'quantity': 1,
                      'measurements': {key: {'mm': value} for key, value in [('length', 500), ('width', 250), ('thickness', 18)]}}
            materials.append({'requirement_id': rid, 'source_name': 'Plywood', 'family': 'plywood',
                              'specification': {'thickness_mm': 18}, 'quantity': None, 'unit': None,
                              'part_sources': [source]})
            parts.append({'part_id': pid, 'material_requirement_id': rid, 'quantity': 1,
                          'length_mm': 500, 'width_mm': 250, 'rotation_allowed': True})
        result[oid] = {'object_id': oid, 'quantity': 1, 'composition_version': 'cb_parts_material_demand_v1',
                       'materials': materials, 'parts': parts}
    return result


def saved_plan(authority, identity='explicit'):
    facts = physical_facts()
    plan = material_plan_snapshot(build_material_plan(facts_by_object=facts, catalogs=catalog(authority)))
    plan['parts_check'] = {oid: {'materials': item['materials']} for oid, item in facts.items()}
    plan['object_quantities'] = {oid: 1 for oid in facts}
    assert {line['authority'] for line in plan['lines']} == {authority}
    for line in plan['lines']:
        for i, allocation in enumerate(line['allocations']):
            if identity == 'legacy':
                allocation.pop('part_id')
            elif identity == 'opaque':
                allocation['demand_id'] = f'purchase-demand-{i}'
    return settle_material_purchases(plan), facts


def projected(plan, facts):
    rows = []
    for oid, item in facts.items():
        source = [{'raw_agent_json': {'facts': material}} for material in item['materials']]
        before = _material_rows_from_plan(plan, object_id=oid)
        after = sheet_rows(plan, before, source, oid)
        assert sum(Decimal(str(row['total'])) for row in after) == sum(Decimal(str(row['total'])) for row in before)
        assert sum(row['purchase_quantity_value'] for row in after if not row.get('purchase_excluded')) == sum(row['purchase_quantity_value'] for row in before)
        rows.extend(after)
    assert sum(Decimal(str(row['total'])) for row in rows) == sum(Decimal(str(line['total_cost'])) for line in plan['lines'])
    return rows


@pytest.mark.parametrize('authority', ['company', 'israel_reference', 'assumption'])
@pytest.mark.parametrize('identity', ['explicit', 'legacy', 'opaque'])
def test_complete_basket_scope_reopen_and_manual_purchase_conserve_every_cent(authority, identity):
    plan, facts = saved_plan(authority, identity)
    assert len(plan['lines']) == 1
    assert plan['lines'][0]['purchase_quantity'] == 1
    rows = projected(plan, facts)
    assert len(rows) == 3 and all(row['total'] > 0 for row in rows)
    assert sum(row['required_material_value'] for row in rows) == .375
    assert sum(row['purchase_quantity_value'] for row in rows) == 1
    original = deepcopy(plan)
    reopened = settle_material_purchases(deepcopy(plan))
    assert projected(reopened, facts) == rows
    key = plan['lines'][0]['selection_key']
    edited = settle_material_purchases(plan, overrides={object_purchase_key('first', key): {'purchase_quantity': 2}})
    changed = projected(edited, facts)
    assert sum(row['purchase_quantity_value'] for row in changed) == 2
    assert all(row['total'] > 0 for row in changed)
    assert plan == original


@pytest.mark.parametrize('authority', ['company', 'israel_reference', 'assumption'])
def test_exclusion_restore_and_reordering_do_not_duplicate_stock(authority):
    plan, facts = saved_plan(authority)
    source = [{'raw_agent_json': {'facts': m}} for m in facts['first']['materials']]
    front = next(g for g in sheet_panel_controls(plan, source, 'first') if g['front'])
    excluded = deepcopy(plan)
    excluded['sheet_purchase_exclusions'] = {'first': {front['id']: {'part_ids': front['part_ids'], 'requirement_ids': front['requirement_ids']}}}
    excluded = settle_material_purchases(excluded)
    rows = projected(excluded, facts)
    assert sum(row['purchase_quantity_value'] for row in rows if not row.get('purchase_excluded')) == 1
    assert next(row for row in rows if row.get('sheet_scope', {}).get('front'))['total'] == 0
    excluded['sheet_purchase_exclusions'] = {}
    restored = settle_material_purchases(excluded)
    assert projected(restored, facts) == projected(plan, facts)
    reverse = dict(reversed(list(facts.items())))
    result = material_plan_snapshot(build_material_plan(facts_by_object=reverse, catalogs=catalog(authority)))
    assert result['lines'] == material_plan_snapshot(build_material_plan(facts_by_object=facts, catalogs=catalog(authority)))['lines']


@pytest.mark.parametrize('price',[0,175])
def test_estimate_price_preserves_manual_units_exclusions_and_quantity_replanning(price):
    from use_cases.material_engine_adapter import reprice_material_unit_prices, replan_material_norm_snapshot
    plan, facts = saved_plan('company')
    source = [{'raw_agent_json':{'facts':m}} for m in facts['first']['materials']]
    front = next(g for g in sheet_panel_controls(plan,source,'first') if g['front'])
    key = plan['lines'][0]['selection_key']
    plan = settle_material_purchases(plan,overrides={object_purchase_key('first',key):{'purchase_quantity':2}})
    plan['sheet_purchase_exclusions'] = {'first':{front['id']:{'part_ids':front['part_ids'],'requirement_ids':front['requirement_ids']}}}
    plan = settle_material_purchases(plan,changed_keys={key})
    before = deepcopy(plan)
    edited, _ = reprice_material_unit_prices(plan,{key:price})
    assert edited['lines'][0]['purchase_quantity'] == before['lines'][0]['purchase_quantity']
    assert edited['lines'][0]['allocations'] == before['lines'][0]['allocations']
    assert next(r for r in edited['object_material_costs'] if r['object_id']=='first' and r['material_requirement_id'] in front['requirement_ids'])['cost_ex_vat'] == 0
    projected(edited,facts)
    rebuilt, _ = replan_material_norm_snapshot(edited,{}, {'first':2,'second':1},{},changed_keys={key},quantity_ratios={'first':Decimal(2)})
    rebuilt = settle_material_purchases(rebuilt,changed_keys={key})
    rebuilt, _ = reprice_material_unit_prices(rebuilt,overrides=edited['material_unit_price_overrides'])
    assert rebuilt['lines'][0]['price_per_purchase_unit'] == price
    projected(rebuilt,facts)
    assert plan == before


@pytest.mark.parametrize('difference, expected', [('same', 1), ('reference', 2), ('thickness', 2), ('finish', 2), ('no_note', 2), ('partial_note', 2)])
def test_incomplete_price_key_shares_only_source_proven_compatible_stock(difference, expected):
    facts = physical_facts()
    # Two objects deliberately use different display names and numeric types.
    for i, (oid, item) in enumerate(facts.items()):
        item['materials'] = item['materials'][:1]
        item['parts'] = item['parts'][:1]
        m = item['materials'][0]
        m.update(family='timber_solid_wood_panel', source_name='Name '+str(i), specification={'thickness_mm': 30 if i == 0 else 30.0})
        m['part_sources'][0]['material_note'] = {'basis': 'ocr_material_note', 'refs': ['source:common-material'], 'source_text': ['Common specified timber panel']}
        if i and difference == 'reference': m['part_sources'][0]['material_note']['refs'] = ['source:other-material']
        if i and difference == 'thickness': m['specification']['thickness_mm'] = 40
        if i and difference == 'finish': m['finish_group'] = 'different-finish'
        if difference == 'no_note': m['part_sources'][0].pop('material_note')
        if i and difference == 'partial_note':
            unproved = deepcopy(m['part_sources'][0]);unproved.pop('material_note');unproved['part_id'] += '-unproved'
            m['part_sources'].append(unproved)
            item['parts'].append({**item['parts'][0], 'part_id': unproved['part_id']})
    catalogs = {'items': [], 'offers': [], 'reference_positions': [],
                'material_families': [{'family_id': 'timber', 'family_code': 'timber_solid_wood_panel', 'active': True}],
                'material_pricing_policies': [{'family_id': 'timber', 'pricing_key_attribute_codes': ['species'], 'active': True}]}
    result = build_material_plan(facts_by_object=facts, catalogs=catalogs)
    assert len(result.plan.lines) == expected
    assert sum(line.purchase_quantity for line in result.plan.lines) == expected
    assert sum(line.total_cost for line in result.plan.lines) == 200 * expected
    assert {x['reason_code'] for x in result.assumption_fallbacks} == {'material_pricing_key_incomplete'}
    assert all('species' not in m['specification'] for item in facts.values() for m in item['materials'])


@pytest.mark.parametrize('kind', ['sheet', 'area_direct', 'linear_stock', 'linear_cut', 'volume_direct', 'piece', 'direct'])
def test_engine_carries_physical_identity_for_every_purchase_form(kind):
    demand = MaterialDemand('opaque-demand', 'object', 'family', 'stock', 1, 'piece', ('candidate',),
                            part_id='physical-panel', material_requirement_id='material',
                            length_mm=500, width_mm=250, volume_mm3=1000000)
    candidate = MaterialSupplyCandidate('candidate', 'family', 'stock', kind, 13,
                                        purchasable_dimensions={'length_mm': 2440, 'width_mm': 1220})
    plan = plan_material_purchases(demands=[demand], candidates=[candidate])
    assert plan.status == 'planned'
    assert plan.lines[0].allocations
    assert {a.part_id for a in plan.lines[0].allocations} == {'physical-panel'}


def test_duplicate_physical_demand_is_rejected_before_a_second_purchase():
    demand = MaterialDemand('same-demand', 'object', 'family', 'stock', 1, 'piece', ('candidate',))
    candidate = MaterialSupplyCandidate('candidate', 'family', 'stock', 'piece', 13)
    with pytest.raises(MaterialEngineError, match='demand ids must be unique'):
        plan_material_purchases(demands=[demand, demand], candidates=[candidate])


def test_overlapping_sheet_scopes_cannot_double_assign_a_physical_part():
    plan, facts = saved_plan('assumption')
    source = [{'raw_agent_json': {'facts': m}} for m in facts['first']['materials']]
    groups = sheet_panel_controls(plan, source, 'first')
    duplicate = deepcopy(groups[0]);duplicate['id'] += '-duplicate'
    plan['sheet_panel_groups'] = {'first': groups + [duplicate]}
    with pytest.raises(MaterialEngineError, match='exactly one sheet scope'):
        sheet_rows(plan, _material_rows_from_plan(plan, object_id='first'), source, 'first')


@pytest.mark.parametrize('authority', ['company', 'israel_reference', 'assumption'])
def test_full_cost_project_and_frozen_summary_use_the_same_material_amount(monkeypatch, authority):
    import json
    import pandas as pd
    from use_cases import estimation
    from use_cases.proposal_summary import summary_rows, SUMMARY_TEMPLATE
    from tests.test_labor_work_editing import labor_state
    plan, facts = saved_plan(authority)
    monkeypatch.setattr(estimation, 'load_object_labor', lambda *args, **kwargs: labor_state())
    rows, saved = [], []
    for oid, item in facts.items():
        source = pd.DataFrame([{'section': 'material', 'source': 'parts_check', 'cost': 0,
                               'raw_agent_json': {'facts': m}} for m in item['materials']])
        summary, _ = estimation._full_cost_summary(None, estimate_id='estimate',
            obj={'object_id': oid, 'company_id': 'company', 'run_id': 'run', 'quantity': 1},
            lines=source, material_batch=0, context={'plan': plan, 'parts': {}, 'machinery': {},
                'settings': {'production_workers': 1, 'workdays_per_month': 20, 'hours_per_day': 8, 'vat_percent': 18},
                'monthly': {}}, persist=False)
        assert Decimal(str(summary['materials_batch'])).quantize(Decimal('.01')) == sum((Decimal(str(row['total'])) for row in summary['summary_materials']), Decimal(0)).quantize(Decimal('.01'))
        assert summary['self_cost_ex_vat'] == round(summary['materials_batch'] + float(summary['labor']['total']) + summary['overhead']['cost'], 2)
        price = estimation._suggested_sale_price(summary['self_cost_ex_vat'], 30)
        rows.append({'object_key': oid, 'name': oid, 'quantity': 1, 'status': 'review_required',
                     'self_cost_unit': summary['self_cost_ex_vat'], 'sale_price_unit': price, 'sale_price_total': price})
        saved.append({'object_id': oid, 'source': 'object_costs_v3_1', 'raw_agent_json': summary})
    purchases = sum((Decimal(str(row['total'])) for line in saved for row in line['raw_agent_json']['summary_materials']
                     if not row.get('coating_recipe') and not row.get('locked')), Decimal(0))
    assert purchases == sum(Decimal(str(line['total_cost'])) for line in plan['lines'])
    costs, project_summary = estimation._objects_project_pricing(rows)
    frozen = json.loads(json.dumps({'rows': rows, 'project_costs': costs, 'summary': project_summary,
        'document': {'summary_template': SUMMARY_TEMPLATE},
        'calculation': {'material_plan': {'plan_payload': plan}, 'lines': saved}}))
    original = deepcopy(frozen)
    materials, labor = summary_rows(frozen)
    assert sum((Decimal(str(row['total'])) for row in materials), Decimal(0)).quantize(Decimal('.01')) == sum(Decimal(str(line['raw_agent_json']['materials_batch'])) for line in saved)
    stock_rows = [row for row in materials if str(row.get('unit') or '').startswith('sheet')]
    assert sum(row['quantity'] for row in stock_rows) == 1
    assert frozen == original
