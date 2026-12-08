from copy import deepcopy

from tests.test_estimation_front_panels import _patch_witness
from use_cases.estimation import _material_rows_from_plan
from use_cases.estimation_front_material_patch import patch_front_material_plan
from use_cases.estimation_labor_v1 import sheet_layout_basis
from use_cases.estimation_sheet_materials import sheet_panel_controls, sheet_rows, available_choices
from use_cases.material_engine_adapter import settle_material_purchases


def test_front_and_body_have_independent_scopes_and_share_one_rounded_purchase():
    plan, lines, _ = _patch_witness()
    original = deepcopy(plan)
    groups = sheet_panel_controls(plan, lines, 'one')
    assert len(groups) == 2
    assert {g['front']: len(g['part_ids']) for g in groups} == {True: 3, False: 2}
    rows = sheet_rows(plan, _material_rows_from_plan(plan, object_id='one'), lines, 'one')
    assert {r['material_usage'] for r in rows} == {'carcass · 2 pc', 'visible panels · 3 pc'}
    assert sum(r['purchase_quantity_value'] for r in rows) == 1
    assert sum(r['total'] for r in rows) == sum(r['total_cost'] for r in plan['lines'])
    assert plan == original


def test_plinth_has_its_own_editor_and_does_not_move_other_parts_when_changed():
    from ui.material_groups import material_group_rows

    plan, lines, context = _patch_witness()
    source = next(source for row in lines for source in row['raw_agent_json']['facts']['part_sources']
                  if source['role'] == 'carcass_side')
    source['role'] = 'plinth_visible_run'
    groups = sheet_panel_controls(plan, lines, 'one')
    plinth, = (group for group in groups if group['material_class'] == 'plinth_panels')
    assert plinth['part_ids'] == [source['part_id']]
    rows = sheet_rows(plan, _material_rows_from_plan(plan, object_id='one'), lines, 'one')
    grouped = material_group_rows(rows)
    assert len(grouped['plinth']) == len(grouped['fronts']) == len(grouped['panels']) == 1
    assert sum(row['total'] for row in rows) == sum(line['total_cost'] for line in plan['lines'])
    assert sum(row['purchase_quantity_value'] for row in rows) == 1
    changed, facts, _ = patch_front_material_plan(
        plan, object_id='one', source_lines=lines, choices={plinth['id']: 'veneered_mdf@18'},
        contexts={'mdf_hdf': context}, sheet_groups=groups,
    )
    assert [part['part_id'] for part in facts[plinth['id']]['part_sources']] == plinth['part_ids']
    assert [group for group in changed['sheet_panel_groups']['one'] if group['id'] != plinth['id']] == [
        group for group in groups if group['id'] != plinth['id']
    ]


def test_plinth_with_matching_acrylic_joins_the_existing_decor_purchase():
    plan, lines, context = _patch_witness()
    catalogs = context['catalogs']
    raw_mdf = next(p for p in catalogs['reference_positions'] if p['family_code'] == 'mdf_hdf')
    acrylic = {**raw_mdf, 'reference_position_id': 'acrylic', 'canonical_name': 'MDF acrylic one-sided',
               'specifications': {**raw_mdf['specifications'], 'surface': 'acrylic_one_sided'}}
    catalogs['reference_positions'].append(acrylic)
    side = next(p for row in lines for p in row['raw_agent_json']['facts']['part_sources']
                if p['role'] == 'carcass_side')
    side['role'] = 'plinth_visible_run'
    groups = sheet_panel_controls(plan, lines, 'one')
    front, = (g for g in groups if g['front'])
    plinth, = (g for g in groups if g['material_class'] == 'plinth_panels')
    front['finish_group'] = 'ivory'
    catalog_by_family = {family: context for family in context['families']}
    choices = available_choices(plinth, catalog_by_family)
    assert [c['value'] for c in choices if c['value'].startswith('acrylic')] == ['acrylic_one_sided']
    plan, _, _ = patch_front_material_plan(plan, object_id='one', source_lines=lines, sheet_groups=groups,
        choices={front['id']: 'acrylic_one_sided@17'}, contexts=catalog_by_family)
    groups = sheet_panel_controls(plan, lines, 'one')
    plan, _, _ = patch_front_material_plan(plan, object_id='one', source_lines=lines, sheet_groups=groups,
        choices={plinth['id']: 'acrylic_one_sided@17'}, contexts=catalog_by_family)
    shared, = [line for line in plan['lines'] if 'acrylic' in line['selection_key']]
    assert shared['selection_key'].endswith('|decor=ivory') and shared['purchase_quantity'] == 1
    assert {a['part_id'] for a in shared['allocations']} == set(front['part_ids'] + plinth['part_ids'])


def test_scope_replacement_keeps_all_part_geometry_and_other_scope_stock():
    plan, lines, context = _patch_witness()
    groups = sheet_panel_controls(plan, lines, 'one')
    front = next(g for g in groups if g['front'])
    changed, facts, _ = patch_front_material_plan(plan, object_id='one', source_lines=lines,
        choices={front['id']: 'veneered_mdf@18'}, contexts={'mdf_hdf': context}, sheet_groups=groups)
    before = sorted((a['demand_id'], a['length_mm'], a['width_mm'], a['quantity'])
                    for l in plan['lines'] for a in l['allocations'])
    after = sorted((a['demand_id'], a['length_mm'], a['width_mm'], a['quantity'])
                   for l in changed['lines'] for a in l['allocations'])
    assert before == after
    assert {l['selection_key'].split('|')[0] for l in changed['lines']} == {'melamine_faced_particleboard', 'mdf_hdf'}
    assert facts[front['id']]['specification']['thickness_mm'] == 18
    assert next(g for g in changed['sheet_panel_groups']['one'] if not g['front']) == next(g for g in groups if not g['front'])


def test_exclusion_retains_manufacturing_allocations_and_restores_saved_price():
    plan, lines, context = _patch_witness()
    groups = sheet_panel_controls(plan, lines, 'one')
    front = next(g for g in groups if g['front'])
    plan, _, _ = patch_front_material_plan(plan, object_id='one', source_lines=lines,
        choices={front['id']: 'veneered_mdf@18'}, contexts={'mdf_hdf': context}, sheet_groups=groups)
    before = deepcopy(plan)
    front = next(g for g in plan['sheet_panel_groups']['one'] if g['front'])
    plan['sheet_purchase_exclusions'] = {'one': {front['id']: {
        'part_ids': front['part_ids'], 'requirement_ids': front['requirement_ids']}}}
    excluded = settle_material_purchases(plan)
    assert sheet_layout_basis(excluded) == sheet_layout_basis(before)
    assert [l['allocations'] for l in excluded['lines']] == [l['allocations'] for l in before['lines']]
    cost = lambda p: sum(r['cost_ex_vat'] for r in p['object_material_costs'])
    assert cost(excluded) < cost(before)
    assert next(l for l in excluded['lines'] if l['selection_key'].startswith('mdf_hdf'))['object_purchases']['one']['total'] == 0
    restored = deepcopy(excluded)
    restored['sheet_purchase_exclusions'] = {}
    restored = settle_material_purchases(restored)
    assert cost(restored) == cost(before)
    assert all(l['price_per_purchase_unit'] == old['price_per_purchase_unit']
               for l, old in zip(restored['lines'], before['lines'], strict=True))


def test_options_are_catalog_backed_and_do_not_offer_arbitrary_thin_sheets():
    plan, lines, context = _patch_witness()
    group = next(g for g in sheet_panel_controls(plan, lines, 'one') if not g['front'])
    choices = available_choices(group, {family: context for family in context['families']})
    assert next(c for c in choices if c['value'] == 'ldsp')['thicknesses'] == [17]
    assert next(c for c in choices if c['value'] == 'veneered_mdf')['thicknesses'] == [18]
    assert all(t >= 12 for c in choices for t in c['thicknesses'])


def test_body_material_replacement_and_restore_update_coating_ownership_once():
    from use_cases.part_coating import calculate_part_coating
    plan, lines, context = _patch_witness()
    groups = sheet_panel_controls(plan, lines, 'one')
    body = next(g for g in groups if not g['front'])
    plywood, changed, _ = patch_front_material_plan(plan, object_id='one', source_lines=lines,
        choices={body['id']: 'plywood@17'}, contexts={'plywood': context}, sheet_groups=groups)
    def published(source, updates):
        facts = {row['raw_agent_json']['facts']['requirement_id']: row['raw_agent_json']['facts'] for row in source}
        facts.update(updates)
        return [{'section': 'material', 'raw_agent_json': {'facts': fact}} for fact in facts.values()]
    first_lines = published(lines, changed)
    coated = calculate_part_coating(plywood, object_id='one', source_lines=first_lines, machinery={'availability': {'finish_wet_spray_booth': 'in_house'}})
    assert float(coated['hours']) > 0
    restored, changed_back, _ = patch_front_material_plan(plywood, object_id='one', source_lines=first_lines,
        choices={body['id']: 'ldsp@17'}, contexts={'melamine_faced_particleboard': context},
        sheet_groups=plywood['sheet_panel_groups']['one'])
    coating = calculate_part_coating(restored, object_id='one', source_lines=published(first_lines, changed_back), machinery={'availability': {'finish_wet_spray_booth': 'in_house'}})
    assert float(coating['hours']) == 0
    assert all(line['selection_key'].startswith('melamine_faced_particleboard') for line in restored['lines'])


def test_body_oil_uses_the_existing_oil_recipe_for_its_known_parts():
    from use_cases.part_coating import calculate_part_coating
    plan, lines, context = _patch_witness()
    groups = sheet_panel_controls(plan, lines, 'one')
    body = next(g for g in groups if not g['front'])
    changed, materials, _ = patch_front_material_plan(plan, object_id='one', source_lines=lines,
        choices={body['id']: 'plywood_oil@17'}, contexts={'plywood': context}, sheet_groups=groups)
    facts = {row['raw_agent_json']['facts']['requirement_id']: row['raw_agent_json']['facts'] for row in lines}
    facts.update(materials)
    coated = calculate_part_coating(changed, object_id='one', source_lines=[
        {'section': 'material', 'raw_agent_json': {'facts': fact}} for fact in facts.values()],
        machinery={'availability': {'finish_wet_spray_booth': 'in_house'}})
    assert coated['parts']
    assert {part['finish'] for part in coated['parts']} == {'oil'}
    assert {part['part_id'] for part in coated['parts']} == set(body['part_ids'])


def test_display_keeps_legacy_allocated_cost_instead_of_repricing_the_stock():
    plan, lines, _ = _patch_witness()
    plan = deepcopy(plan)
    for line in plan['lines']:
        line.pop('object_purchases', None)
    for row in plan['object_material_costs']:
        row['cost_ex_vat'] /= 2
    source_rows = _material_rows_from_plan(plan, object_id='one')
    rendered = sheet_rows(plan, source_rows, lines, 'one')
    assert sum(row['total'] for row in rendered) == sum(row['total'] for row in source_rows)


def test_exclusion_does_not_settle_an_unrelated_legacy_stock():
    plan, lines, context = _patch_witness()
    groups = sheet_panel_controls(plan, lines, 'one')
    front = next(g for g in groups if g['front'])
    plan, _, _ = patch_front_material_plan(plan, object_id='one', source_lines=lines,
        choices={front['id']: 'veneered_mdf@18'}, contexts={'mdf_hdf': context}, sheet_groups=groups)
    unrelated = deepcopy(plan['lines'][0])
    unrelated.update(selection_key='plywood|unrelated=legacy', candidate_id='legacy-manual-stock',
                     purchase_quantity=7, total_cost=1041.88)
    unrelated.pop('object_purchases', None)
    unrelated.pop('purchase_allocation_policy', None)
    for allocation in unrelated['allocations']:
        allocation.update(material_requirement_id='unrelated', demand_id='one:unrelated')
    plan['lines'].append(unrelated)
    plan['object_material_costs'].append({'object_id': 'one', 'material_requirement_id': 'unrelated', 'cost_ex_vat': 1041.88})
    front = next(g for g in plan['sheet_panel_groups']['one'] if g['front'])
    plan['sheet_purchase_exclusions'] = {'one': {front['id']: {
        'part_ids': front['part_ids'], 'requirement_ids': front['requirement_ids']}}}
    result = settle_material_purchases(plan, changed_keys={line['selection_key'] for line in plan['lines']
                                                         if line['selection_key'].startswith('mdf_hdf')})
    assert next(line for line in result['lines'] if line['selection_key'] == unrelated['selection_key']) == unrelated
    assert next(row for row in result['object_material_costs'] if row['material_requirement_id'] == 'unrelated')['cost_ex_vat'] == 1041.88


def _stub_edit_endpoint(monkeypatch):
    import pandas as pd
    from concurrent.futures import Future
    from use_cases import estimation, estimation_runtime
    plan, source, _ = _patch_witness()
    calls, writes = [], []
    monkeypatch.setattr(estimation, 'get_supabase_client', lambda: object())
    monkeypatch.setattr(estimation, '_assert_screen_estimate_access', lambda *a: calls.append('owned'))
    monkeypatch.setattr(estimation, '_object_material_context', lambda *a, **k: {
        'object_id': 'one', 'company_id': 'company', 'run_id': 'run', 'quantity': 1})
    monkeypatch.setattr(estimation, 'fetch_rfq_estimate_material_plan', lambda *a: pd.DataFrame([{'plan_payload': plan}]))
    monkeypatch.setattr(estimation, 'fetch_rfq_estimate_lines_for_object', lambda *a, **k: pd.DataFrame(source))
    monkeypatch.setattr(estimation, 'upsert_rfq_estimate_lines', lambda *a, **k: writes.extend(k['lines']))
    monkeypatch.setattr(estimation, 'company_auth_enabled', lambda: False)
    def receipt(**kwargs):
        calls.append(kwargs)
        future = Future();future.set_result(plan);return future
    monkeypatch.setattr(estimation_runtime, 'queue_material_plan_recalculation', receipt)
    monkeypatch.setattr(estimation_runtime, 'preview_front_panel_materials', receipt)
    return plan, source, calls, writes


def test_sheet_preview_is_owned_read_only_and_retains_the_existing_queue(monkeypatch):
    from use_cases.estimation import save_object_detail_material_edits
    plan, source, calls, writes = _stub_edit_endpoint(monkeypatch)
    group = next(g for g in sheet_panel_controls(plan, source, 'one') if g['front'])
    save_object_detail_material_edits(estimate_id='estimate', object_id='one', preview=True,
        edits=[{'field':'sheet_material','lineId':'__sheet_scope__:'+group['id'],'value':'mdf@17'}]).result()
    assert calls[0] == 'owned'
    assert calls[-1]['sheet_edits'] == {('one', group['id']): {'choice': 'mdf@17'}}
    assert writes == []


def test_exclusion_saves_only_its_scope_and_purchase_quantity_is_a_stock_delta(monkeypatch):
    from use_cases.estimation import save_object_detail_material_edits
    plan, source, calls, writes = _stub_edit_endpoint(monkeypatch)
    group = next(g for g in sheet_panel_controls(plan, source, 'one') if g['front'])
    key = '__sheet_scope__:'+group['id']
    save_object_detail_material_edits(estimate_id='estimate', object_id='one',
        edits=[{'field':'material_excluded','lineId':key,'value':True}]).result()
    assert calls[-1]['sheet_edits'] == {('one', group['id']): {'excluded': True}}
    assert not calls[-1]['quantity_edits'] and not calls[-1]['front_choice_edits']
    save_object_detail_material_edits(estimate_id='estimate', object_id='one',
        edits=[{'field':'purchase_quantity','lineId':key,'value':2}]).result()
    assert list(calls[-1]['purchase_edits'].values()) == [2]  # Approved: front baseline 1, total = 1 + (2 - 1).
    assert calls[-1]['sheet_edits'] == {('one', group['id']): {'purchase_quantity': 2}}
    assert writes == []


def test_required_area_changes_only_its_known_requirements(monkeypatch):
    from use_cases.estimation import save_object_detail_material_edits
    plan, source, calls, writes = _stub_edit_endpoint(monkeypatch)
    group = next(g for g in sheet_panel_controls(plan, source, 'one') if not g['front'])
    save_object_detail_material_edits(estimate_id='estimate', object_id='one',
        edits=[{'field':'required_material','lineId':'__sheet_scope__:'+group['id'],'value':2}]).result()
    rows = calls[-1]['norm_edits']
    assert {key[1] for key in rows} == set(group['requirement_ids'])
    assert sum(row['quantity_per_item'] for row in rows.values()) == 2
    assert not calls[-1]['sheet_edits'] and not calls[-1]['quantity_edits']
    assert writes == []


def test_foreign_sheet_scope_and_nonboolean_exclusion_cannot_write(monkeypatch):
    import pytest
    from use_cases.estimation import save_object_detail_material_edits
    plan, source, calls, writes = _stub_edit_endpoint(monkeypatch)
    group = sheet_panel_controls(plan, source, 'one')[0]
    for key, value in [('foreign', True), (group['id'], 'true')]:
        with pytest.raises(ValueError):
            save_object_detail_material_edits(estimate_id='estimate', object_id='one',
                edits=[{'field':'material_excluded','lineId':'__sheet_scope__:'+key,'value':value}])
    assert not any(isinstance(call, dict) for call in calls)
    assert writes == []


def test_unit_price_save_is_estimate_owned_and_does_not_write_catalogs(monkeypatch):
    import pytest
    from use_cases.estimation import save_object_detail_material_edits
    plan, source, calls, writes = _stub_edit_endpoint(monkeypatch)
    key = plan['lines'][0]['selection_key']
    save_object_detail_material_edits(estimate_id='estimate', object_id='one', edits=[
        {'field':'unit_price','lineId':'__material_price__:'+key,'value':175}]).result()
    assert calls[-1]['unit_price_edits'] == {key:175}
    assert not calls[-1]['norm_edits'] and not calls[-1]['purchase_edits']
    assert writes == []
    for bad_key, value in [('foreign',1),(key,-1),(key,175.25),(key,float('nan')),(key,float('inf'))]:
        with pytest.raises(ValueError):
            save_object_detail_material_edits(estimate_id='estimate', object_id='one', edits=[
                {'field':'unit_price','lineId':'__material_price__:'+bad_key,'value':value}])


def test_price_draft_keeps_original_offer_when_material_is_replaced_in_same_save(monkeypatch):
    from use_cases.estimation import save_object_detail_material_edits
    from use_cases.estimation_front_panels import front_plan_revision
    from use_cases.material_engine_adapter import material_price_identity,reprice_material_unit_prices
    plan,source,calls,writes=_stub_edit_endpoint(monkeypatch)
    old=plan['lines'][0]
    preview=deepcopy(plan)
    preview['_front_preview_base']=front_plan_revision(plan)
    preview['lines'][0].update(selection_key=old['selection_key']+'|replacement',candidate_id='replacement-offer')
    group=sheet_panel_controls(preview,source,'one')[0]
    save_object_detail_material_edits(estimate_id='estimate',object_id='one',front_preview=preview,edits=[
        {'field':'sheet_material','lineId':'__sheet_scope__:'+group['id'],'value':'mdf@17'},
        {'field':'unit_price','lineId':'__material_price__:'+old['selection_key'],'value':175}]).result()
    target='__saved_price_offer__:'+material_price_identity(old)
    assert calls[-1]['unit_price_edits']=={target:175} and writes==[]
    dormant,_=reprice_material_unit_prices(preview,calls[-1]['unit_price_edits'])
    assert dormant['lines'][0]['price_per_purchase_unit']==preview['lines'][0]['price_per_purchase_unit']
    restored,_=reprice_material_unit_prices(plan,overrides=dormant['material_unit_price_overrides'])
    assert restored['lines'][0]['price_per_purchase_unit']==175


def test_shared_exclusion_preserves_active_manual_quantity_and_restores_both():
    from use_cases.material_engine_adapter import object_purchase_key
    plan, source, _ = _patch_witness()
    groups = sheet_panel_controls(plan, source, 'one')
    body = next(g for g in groups if not g['front'])
    front = next(g for g in groups if g['front'])
    plan['sheet_panel_groups'] = {'one': groups}
    plan['sheet_purchase_quantities'] = {'one': {front['id']: 2}}
    stock = plan['lines'][0]['selection_key']
    plan = settle_material_purchases(plan, overrides={object_purchase_key('one', stock): {'purchase_quantity': 3}})
    before = deepcopy(plan)
    for selected, expected_quantity in [(front, 1), (body, 2)]:
        excluded = deepcopy(before)
        excluded['sheet_purchase_exclusions'] = {'one': {selected['id']: {
            'part_ids': selected['part_ids'], 'requirement_ids': selected['requirement_ids']}}}
        excluded = settle_material_purchases(excluded, changed_keys={stock})
        assert excluded['lines'][0]['object_purchases']['one']['quantity'] == expected_quantity
        excluded['sheet_purchase_exclusions'] = {}
        restored = settle_material_purchases(excluded, changed_keys={stock})
        assert restored['lines'][0]['object_purchases']['one']['quantity'] == 3
        assert restored['review_purchase_overrides'] == before['review_purchase_overrides']


def test_sheet_runtime_persists_scope_quantity_and_exclusion_without_recomputing_labor(monkeypatch):
    import pandas as pd
    from use_cases import estimation, estimation_runtime as runtime
    from db import repositories
    from use_cases.material_engine_adapter import object_purchase_key
    plan, lines, _ = _patch_witness()
    group = next(g for g in sheet_panel_controls(plan, lines, 'one') if g['front'])
    saved, applications = [], []
    monkeypatch.setattr(runtime, 'fetch_rfq_estimate_material_plan', lambda *a: pd.DataFrame([{'plan_payload': plan}]))
    monkeypatch.setattr(runtime, 'fetch_rfq_object_estimates', lambda *a: pd.DataFrame([{'object_id': 'one', 'quantity': 1}]))
    monkeypatch.setattr(repositories, 'fetch_rfq_estimate_lines_for_object', lambda *a, **k: pd.DataFrame(lines))
    monkeypatch.setattr(runtime, 'upsert_rfq_estimate_material_purchase_overrides', lambda *a, **k: saved.append(k))
    monkeypatch.setattr(runtime, 'upsert_rfq_estimate_material_plan', lambda *a, **k: saved.append(k))
    monkeypatch.setattr(estimation, 'apply_material_plan_allocations', lambda *a, **k: applications.append(k) or {})
    stock = plan['lines'][0]['selection_key']
    kwargs = dict(client=object(), estimate_id='estimate', company_id='company', run_id='run',
        choices={}, quantity_edits={}, norm_edits={}, purchase_edits={stock: 3},
        sheet_edits={('one', group['id']): {'purchase_quantity': 2}})
    result = runtime._recalculate_front_panel_materials(**kwargs)
    assert result['review_purchase_overrides'][object_purchase_key('one', stock)]['purchase_quantity'] == 3
    assert result['lines'][0]['object_purchases']['one']['quantity'] == 3
    assert applications[-1]['preserve_labor'] is True
    plan.clear();plan.update(result)
    kwargs.update(purchase_edits={}, sheet_edits={('one', group['id']): {'excluded': True}})
    result = runtime._recalculate_front_panel_materials(**kwargs)
    assert result['lines'][0]['object_purchases']['one']['quantity'] == 1
    assert applications[-1]['preserve_labor'] is True
    tombstone=result['sheet_purchase_exclusions']['one'][group['id']]
    assert tombstone['display_purchase_quantity'] == 2
    plan.clear();plan.update(result)
    kwargs['sheet_edits']={('one',group['id']): {'excluded': False, 'choice': 'ldsp@17'}}
    restored=runtime._recalculate_front_panel_materials(**kwargs)
    assert restored['lines'][0]['object_purchases']['one']['quantity'] == 3
    assert applications[-1]['preserve_labor'] is True


def test_both_scope_purchase_edits_accumulate_once_on_shared_stock(monkeypatch):
    from use_cases.estimation import save_object_detail_material_edits
    plan, source, calls, _ = _stub_edit_endpoint(monkeypatch)
    groups = sheet_panel_controls(plan, source, 'one')
    save_object_detail_material_edits(estimate_id='estimate', object_id='one', edits=[
        {'field':'purchase_quantity','lineId':'__sheet_scope__:'+g['id'],'value':2}
        for g in groups]).result()
    queued=next(call for call in calls if isinstance(call,dict))
    assert list(queued['purchase_edits'].values()) == [4]
    assert len(queued['sheet_edits']) == 2


def test_scope_manual_quantity_follows_type_change_without_stale_shared_override():
    from use_cases.estimation_sheet_materials import rebase_sheet_purchase_preferences
    from use_cases.material_engine_adapter import object_purchase_key
    plan, source, context = _patch_witness()
    groups=sheet_panel_controls(plan,source,'one');front=next(g for g in groups if g['front'])
    plan['sheet_panel_groups']={'one':groups}
    plan['sheet_purchase_quantities']={'one':{front['id']:2}}
    key=plan['lines'][0]['selection_key']
    plan=settle_material_purchases(plan,overrides={object_purchase_key('one',key):{'purchase_quantity':3}})
    changed,_,_=patch_front_material_plan(plan,object_id='one',source_lines=source,
        choices={front['id']:'veneered_mdf@18'},contexts={'mdf_hdf':context},sheet_groups=groups)
    for group in changed['sheet_panel_groups']['one']:
        ids={'one:'+part for part in group['part_ids']}
        group['selection_key']=next(line['selection_key'] for line in changed['lines']
            if any(a['demand_id'] in ids for a in line['allocations']))
    result=rebase_sheet_purchase_preferences(changed,object_ids={'one'},
        changed_keys={line['selection_key'] for line in changed['lines']},source_lines={'one':source})
    rows=sheet_rows(result,_material_rows_from_plan(result,object_id='one'),source,'one')
    assert {r['sheet_scope']['front']:r['purchase_quantity_value'] for r in rows} == {False:1,True:2}
    assert abs(sum(r['total'] for r in rows)-sum(r['cost_ex_vat'] for r in result['object_material_costs'])) < .01


def test_non_sheet_purchase_is_reversible_without_removing_manufacturing_demands():
    from use_cases.estimation import _object_detail_material_rows
    import pandas as pd
    plan,source,_=_patch_witness()
    hardware=deepcopy(plan['lines'][0]);hardware.update(selection_key='hardware_hinge|model=test',
        display_name='Hinge',purchase_kind='piece',package_quantity=1,price_per_purchase_unit=35,
        purchase_quantity=4,total_cost=140,label_specifications={})
    hardware.pop('object_purchases',None)
    hardware['allocations']=[{**hardware['allocations'][0],'material_requirement_id':'hinges','demand_id':'one:hinges','quantity':4}]
    plan['lines'].append(hardware);plan['object_material_costs'].append({'object_id':'one','material_requirement_id':'hinges','cost_ex_vat':140})
    rows=_object_detail_material_rows(plan,pd.DataFrame(source),'one');row=next(r for r in rows if r.get('material_family')=='hardware_hinge')
    group=row['purchase_scope'];before=deepcopy(plan)
    plan['sheet_purchase_exclusions']={'one':{group['id']:{'part_ids':[], 'requirement_ids':group['requirement_ids'],
        'display_purchase_quantity':4,'display_total':140}}}
    excluded=settle_material_purchases(plan,changed_keys={hardware['selection_key']})
    shown=next(r for r in _object_detail_material_rows(excluded,pd.DataFrame(source),'one') if r.get('material_family')=='hardware_hinge')
    assert shown['purchase_excluded'] and shown['total']==0 and shown['purchase_quantity_value']==4
    assert [l['allocations'] for l in excluded['lines']]==[l['allocations'] for l in before['lines']]
    excluded['sheet_purchase_exclusions']={};restored=settle_material_purchases(excluded,changed_keys={hardware['selection_key']})
    assert next(r for r in restored['object_material_costs'] if r['material_requirement_id']=='hinges')['cost_ex_vat']>0


def test_derived_coating_purchase_retains_recipe_and_restores_displayed_amount():
    from use_cases.estimation_sheet_materials import purchase_row_scopes
    plan={'lines':[]};recipe={'item':'Oak oil coating','coating_recipe':True,'is_coating':True,
        'required_material_value':2,'purchase_quantity_value':2,'total':120}
    row=purchase_row_scopes(plan,[deepcopy(recipe)],'one')[0];scope=row['purchase_scope'];assert scope['row_only']
    plan['material_row_exclusions']={'one':{scope['id']:{'display_total':120,'display_purchase_quantity':2}}}
    excluded=purchase_row_scopes(plan,[deepcopy(recipe)],'one')[0]
    assert excluded['total']==0 and excluded['coating_recipe'] and excluded['required_material_value']==2
    assert excluded['excluded_display_total']==120
    plan['material_row_exclusions']={}
    assert purchase_row_scopes(plan,[deepcopy(recipe)],'one')[0]['total']==120


def test_database_compatibility_rules_filter_candidates_before_price_matching():
    plan,source,context=_patch_witness();group=next(g for g in sheet_panel_controls(plan,source,'one') if not g['front'])
    rules=[{'source_family_code':group['family'],'purpose':'sheet','target_choice':'veneered_mdf',
            'structural_threshold_mm':12,'structural_minimum_mm':18}]
    choices=available_choices(group,{family:context for family in context['families']},rules=rules)
    assert {c['value'] for c in choices}<={'ldsp','veneered_mdf'}
    assert next(c for c in choices if c['value']=='veneered_mdf')['thicknesses']==[18]


def test_derived_purchase_save_reprices_the_object_even_without_stock_allocations(monkeypatch):
    import pandas as pd
    from use_cases import estimation as e
    plan={'status':'planned','lines':[],'parts_check_source':{'version':'saved'},
          'material_row_exclusions':{'one':{'oil':{'display_total':120}}}}
    calls=[]
    monkeypatch.setattr(e,'fetch_rfq_estimate_lines',lambda *a:pd.DataFrame([]))
    monkeypatch.setattr(e,'fetch_rfq_estimate_lines_for_object',lambda *a,**k:pd.DataFrame([]))
    monkeypatch.setattr(e,'fetch_company_overhead_settings',lambda *a:pd.DataFrame([{'vat_percent':18}]))
    monkeypatch.setattr(e,'_material_policy_lines',lambda **k:[])
    monkeypatch.setattr(e,'_full_cost_context',lambda *a,**k:{'preserve_labor':k.get('preserve_labor')})
    monkeypatch.setattr(e,'_recalculate_object_estimate_totals',lambda *a,**k:calls.append(k))
    monkeypatch.setattr(e,'update_rfq_object_estimate_progress',lambda *a,**k:None)
    e.apply_material_plan_allocations(object(),estimate_id='estimate',plan_snapshot=plan,
        changed_requirements={('one','__purchase_row__:oil')},preserve_labor=True,
        object_contexts={'one':{'object_id':'one','company_id':'company'}})
    assert len(calls)==1 and calls[0]['object_id']=='one'
    assert calls[0]['cost_context']['preserve_labor'] is True
    assert calls[0]['plan_snapshot']==plan


def test_body_and_front_cost_shares_are_positive_even_when_a_scope_buys_zero():
    plan, lines, _ = _patch_witness()
    plan = settle_material_purchases(plan)
    rows = sheet_rows(plan, _material_rows_from_plan(plan, object_id='one'), lines, 'one')
    assert len(rows) == 2 and any(row['purchase_quantity_value'] == 0 for row in rows)
    assert all(row['required_material_value'] > 0 and row['total'] > 0 for row in rows)
    assert sum(row['total'] for row in rows) == sum(row['cost_ex_vat'] for row in plan['object_material_costs'])
    for row in rows:
        assert row['sheet_cost_pool'] == {'other_required': 0, 'other_quantity': 0}
    a,b=rows
    assert abs(a['total']/b['total']-a['required_material_value']/b['required_material_value']) < .01


def test_saved_shared_cost_receipt_includes_neighbour_whose_share_changed(monkeypatch):
    import pandas as pd
    from use_cases import estimation, estimation_runtime
    from use_cases.estimation_front_panels import front_plan_revision
    prior = {'status':'planned','lines':[], 'object_quantities':{'a':1,'b':1},
             'object_material_costs':[{'object_id':'a','material_requirement_id':'wood','cost_ex_vat':100},
                                      {'object_id':'b','material_requirement_id':'wood','cost_ex_vat':0}]}
    preview = deepcopy(prior)
    preview['object_material_costs']=[{**row,'cost_ex_vat':50} for row in prior['object_material_costs']]
    preview['_front_preview_base']=front_plan_revision(prior)
    preview['_front_preview_owners']=[['a','wood']]
    monkeypatch.setattr(estimation_runtime,'fetch_rfq_estimate_material_plan',lambda *_:pd.DataFrame([{'plan_payload':prior}]))
    monkeypatch.setattr(estimation_runtime,'fetch_rfq_object_estimates',lambda *_:pd.DataFrame([
        {'object_id':'a','quantity':1},{'object_id':'b','quantity':1}]))
    published=[]
    monkeypatch.setattr(estimation,'apply_material_plan_allocations',lambda _client,**kw:published.append(kw) or {})
    monkeypatch.setattr(estimation_runtime,'upsert_rfq_estimate_material_plan',lambda *_args,**_kw:None)
    estimation_runtime._recalculate_front_panel_materials(object(),estimate_id='e',run_id='r',company_id='c',
        choices={},quantity_edits={},norm_edits={},purchase_edits={},front_preview=preview)
    assert published[0]['changed_requirements']=={('a','wood'),('b','wood')}


def test_v512_whole_sheet_distribution_minimises_zeroes_and_prioritises_fronts():
    from use_cases.estimation_sheet_materials import distribute_sheet_units
    groups = [{'id':'body','front':False}, {'id':'front','front':True}]
    assert distribute_sheet_units(1, groups, {'body':9,'front':1}) == {'body':0,'front':1}
    assert distribute_sheet_units(2, groups, {'body':9,'front':1}) == {'body':1,'front':1}
    for total in range(20):
        result = distribute_sheet_units(total, groups, {'body':9,'front':1})
        assert sum(result.values()) == total
        assert all(isinstance(value,int) and value >= 0 for value in result.values())
        assert sum(value==0 for value in result.values()) == max(0,len(groups)-total)
    plan, lines, _ = _patch_witness()
    plan = settle_material_purchases(plan)
    before = deepcopy(plan)
    rows = sheet_rows(plan, _material_rows_from_plan(plan,object_id='one'), lines, 'one')
    assert {r['sheet_scope']['front']:r['purchase_quantity_value'] for r in rows} == {False:0,True:1}
    assert sum(r['purchase_quantity_value'] for r in rows) == 1
    assert all(r['total'] > 0 for r in rows)
    assert sum(r['total'] for r in rows) == sum(r['total_cost'] for r in plan['lines'])
    assert plan == before


def test_v512_shared_is_only_the_display_of_an_automatic_sheet_zero():
    from ui.object_detail_view import _row_values
    from ui.object_detail_view import MATERIAL_PURCHASE_COLUMNS
    plan, lines, _ = _patch_witness();plan=settle_material_purchases(plan)
    rows=sheet_rows(plan,_material_rows_from_plan(plan,object_id='one'),lines,'one')
    body=next(r for r in rows if not r['sheet_scope']['front'])
    section={'columns':MATERIAL_PURCHASE_COLUMNS}
    cell=_row_values(section,body)[4]
    assert '>shared</div>' in cell and 'data-original-value="0"' in cell
    assert '>shared</div>' not in _row_values(section,{**body,'purchase_is_manual':True})[4]
    assert '>shared</div>' not in _row_values(section,{**body,'purchase_quantity_value':2})[4]
    assert '>shared</div>' not in _row_values(section,{**body,'purchase_kind':'piece'})[4]



def test_exact_part_binding_beats_a_requirement_shared_by_normal_and_cnc_stock():
    from use_cases.estimation_sheet_materials import _scope_allocation
    plan,lines,_=_patch_witness()
    groups=sheet_panel_controls(plan,lines,'one')
    body=next(g for g in groups if not g['front'])
    normal=plan['lines'][0]
    moved=deepcopy(next(a for a in normal['allocations'] if a['demand_id'].endswith(body['part_ids'][0])))
    remaining=next(a for a in normal['allocations'] if a['demand_id'].endswith(body['part_ids'][1]))
    moved['material_requirement_id']=remaining['material_requirement_id']
    normal['allocations']=[a for a in normal['allocations'] if a['demand_id']!=moved['demand_id']]
    cnc={**deepcopy(normal),'selection_key':normal['selection_key']+'|cnc_stock=large-format','allocations':[moved]}
    plan['lines'].append(cnc)
    first={**deepcopy(body),'part_ids':[body['part_ids'][0]],'requirement_ids':[moved['material_requirement_id']]}
    second={**deepcopy(body),'id':'other-body','part_ids':[body['part_ids'][1]],'requirement_ids':[moved['material_requirement_id']]}
    plan['sheet_panel_groups']={'one':[first,second,next(g for g in groups if g['front'])]}
    corrected=sheet_panel_controls(plan,lines,'one')
    assert corrected[0]['selection_key']==cnc['selection_key']
    assert corrected[1]['selection_key']==normal['selection_key']
    owned=[{a['demand_id'] for line in plan['lines'] for a in line['allocations'] if _scope_allocation(a,g,'one')} for g in corrected]
    assert all(not a&b for i,a in enumerate(owned) for b in owned[i+1:])
    assert set.union(*owned)=={a['demand_id'] for line in plan['lines'] for a in line['allocations']}


def test_required_linear_metres_queue_automatic_purchase_recalculation(monkeypatch):
    import pytest
    from use_cases.estimation import save_object_detail_material_edits
    from use_cases.estimation_sheet_materials import material_purchase_controls
    plan, source, calls, writes = _stub_edit_endpoint(monkeypatch)
    key='edge_banding|variant=veneer'
    plan['lines'].append({'selection_key':key,'candidate_id':'edge-offer','authority':'company','currency':'ILS',
        'display_name':'Veneer edge','purchase_kind':'linear_cut','purchasable_dimensions':{},'package_quantity':1,
        'purchase_quantity':2,'price_per_purchase_unit':10,'total_cost':20,'allocations':[
            {'object_id':'one','material_requirement_id':'edge','demand_id':'one:edge',
             'length_mm':2000,'quantity':None}]})
    plan['object_material_costs'].append({'object_id':'one','material_requirement_id':'edge','cost_ex_vat':20})
    group=next(g for g in material_purchase_controls(plan,source,'one') if g['selection_key']==key)
    assert group['purchase_only']
    save_object_detail_material_edits(estimate_id='estimate',object_id='one',edits=[
        {'field':'required_material','lineId':'__purchase_scope__:'+group['id'],'value':10}]).result()
    assert calls[-1]['norm_keys'] == {key}
    assert calls[-1]['norm_edits'][('one','edge')]['quantity_per_item'] == 10
    assert calls[-1]['norm_edits'][('one','edge')]['unit'] == 'm'
    assert not calls[-1]['purchase_edits'] and writes == []
    count = len(calls)
    with pytest.raises(ValueError,match='one decimal'):
        save_object_detail_material_edits(estimate_id='estimate',object_id='one',edits=[
            {'field':'required_material','lineId':'__purchase_scope__:'+group['id'],'value':10.25}])
    assert len([call for call in calls[count:] if isinstance(call,dict)]) == 0


def test_coating_unit_price_endpoint_accepts_only_owned_finish(monkeypatch):
    import pytest
    from use_cases import estimation
    plan, source, calls, writes = _stub_edit_endpoint(monkeypatch)
    audit={'issues':[],'batches':[{'finish':'lacquer','label':'Wood lacquer','route':'in_house',
        'area_m2':2,'material_cost':44,'effective_material_rate':22}]}
    source.append({'source':estimation._FULL_COST_SOURCE,'raw_agent_json':{'part_coating':audit}})
    estimation.save_object_detail_material_edits(estimate_id='estimate',object_id='one',edits=[
        {'field':'unit_price','lineId':'__material_price__:__coating_material__:lacquer','value':30}]).result()
    assert calls[-1]['unit_price_edits']=={'__coating_material__:lacquer':30}
    assert writes==[]
    with pytest.raises(ValueError,match='valid unit price'):
        estimation.save_object_detail_material_edits(estimate_id='estimate',object_id='one',edits=[
            {'field':'unit_price','lineId':'__material_price__:__coating_material__:oil','value':30}])


def test_required_area_resets_its_scope_and_keeps_other_manual_scope(monkeypatch):
    import pandas as pd
    from use_cases import estimation, estimation_runtime as runtime
    from db import repositories
    from use_cases.material_engine_adapter import object_purchase_key
    plan, source, _ = _patch_witness()
    groups=sheet_panel_controls(plan,source,'one')
    front=next(g for g in groups if g['front']);body=next(g for g in groups if not g['front'])
    stock=plan['lines'][0]['selection_key']
    plan['sheet_panel_groups']={'one':groups}
    plan['sheet_purchase_quantities']={'one':{front['id']:2,body['id']:1}}
    plan=settle_material_purchases(plan,overrides={object_purchase_key('one',stock):{'purchase_quantity':3}})
    monkeypatch.setattr(runtime,'fetch_rfq_estimate_material_plan',lambda *a:pd.DataFrame([{'plan_payload':plan}]))
    monkeypatch.setattr(runtime,'fetch_rfq_object_estimates',lambda *a:pd.DataFrame([{'object_id':'one','quantity':1}]))
    monkeypatch.setattr(repositories,'fetch_rfq_estimate_lines_for_object',lambda *a,**k:pd.DataFrame(source))
    monkeypatch.setattr(runtime,'fetch_rfq_estimate_material_purchase_overrides',lambda *a:pd.DataFrame([
        {'selection_key':object_purchase_key('one',stock),'purchase_quantity':3}]))
    monkeypatch.setattr(runtime,'fetch_rfq_estimate_material_norm_overrides',lambda *a:pd.DataFrame())
    for name in ('upsert_rfq_estimate_material_norm_overrides','delete_rfq_estimate_material_purchase_overrides',
                 'upsert_rfq_estimate_material_purchase_overrides','upsert_rfq_estimate_material_plan'):
        monkeypatch.setattr(runtime,name,lambda *a,**k:None)
    monkeypatch.setattr(estimation,'apply_material_plan_allocations',lambda *a,**k:{})
    norms={('one',req):{'unit':'m2','quantity_per_item':8/len(body['requirement_ids'])}
           for req in body['requirement_ids']}
    result=runtime._recalculate_edited_material_lines(object(),'estimate','run','company',{stock},set(),{},norms,{})
    assert result['sheet_purchase_quantities']['one']=={front['id']:2}
    rows=sheet_rows(result,_material_rows_from_plan(result,object_id='one'),source,'one')
    assert next(row for row in rows if row.get('sheet_scope',{}).get('id')==front['id'])['purchase_quantity_value']==2
    assert result['lines'][0]['purchase_quantity']>3
    assert sum(row['total'] for row in rows)==result['lines'][0]['total_cost']


def test_unchanged_unit_price_does_not_queue_a_save(monkeypatch):
    from use_cases.estimation import save_object_detail_material_edits
    plan,source,calls,writes=_stub_edit_endpoint(monkeypatch)
    line=plan['lines'][0]
    from math import floor
    result=save_object_detail_material_edits(estimate_id='estimate',object_id='one',edits=[
        {'field':'unit_price','lineId':'__material_price__:'+line['selection_key'],'value':floor(line['price_per_purchase_unit']+.5)}]).result()
    assert result is plan and writes==[]
    assert not any(isinstance(call,dict) for call in calls)


def test_mixed_sheet_area_price_purchase_and_hours_save_only_the_selected_scope(monkeypatch):
    import pandas as pd
    from use_cases import estimation, estimation_runtime as runtime
    from db import repositories
    plan, source, calls, writes = _stub_edit_endpoint(monkeypatch)
    # One original requirement contains both a visible and a body side.
    body = next(row['raw_agent_json']['facts'] for row in source
                if len(row['raw_agent_json']['facts']['part_sources']) > 1)
    body['part_sources'][0].update(role='carcass_side', exterior_surface=False, exterior_finish=None)
    groups = sheet_panel_controls(plan, source, 'one')
    group = next(g for g in groups if g['mixed'] and g['front'])
    stock = group['selection_key']
    before = deepcopy(plan)
    estimation.save_object_detail_material_edits(estimate_id='estimate', object_id='one', edits=[
        {'field':'required_material','lineId':'__sheet_scope__:'+group['id'],'value':2},
        {'field':'purchase_quantity','lineId':'__sheet_scope__:'+group['id'],'value':2},
        {'field':'unit_price','lineId':'__material_price__:'+stock,'value':500},
        {'field':'labor_hours','lineId':'part-coating','value':10},
    ])
    request = calls[-1]
    assert request['sheet_edits'][('one', group['id'])]['isolate_norm'] is True
    assert writes and request['norm_edits'][('one', group['front_requirement_id'])]['quantity_per_item'] == 2
    saved_lines = []
    monkeypatch.setattr(runtime, 'fetch_rfq_estimate_material_plan', lambda *a: pd.DataFrame([{'plan_payload':plan}]))
    monkeypatch.setattr(runtime, 'fetch_rfq_object_estimates', lambda *a: pd.DataFrame([{'object_id':'one','quantity':1}]))
    monkeypatch.setattr(repositories, 'fetch_rfq_estimate_lines_for_object', lambda *a, **k: pd.DataFrame(source))
    monkeypatch.setattr(runtime, 'upsert_rfq_estimate_lines', lambda *a, **k: saved_lines.extend(k['lines']))
    for name in ('upsert_rfq_estimate_material_norm_overrides', 'upsert_rfq_estimate_material_purchase_overrides',
                 'delete_rfq_estimate_material_purchase_overrides', 'upsert_rfq_estimate_material_plan'):
        monkeypatch.setattr(runtime, name, lambda *a, **k: None)
    monkeypatch.setattr(estimation, 'apply_material_plan_allocations', lambda *a, **k: {})
    def forbidden(*a, **k):
        raise AssertionError('A numeric save must not rebuild Parts or read the material catalog')
    monkeypatch.setattr('use_cases.estimation_material_context.build_front_material_context', forbidden)
    monkeypatch.setattr('use_cases.sheet_editor_catalog.load_sheet_editor_catalog', forbidden)
    result = runtime._recalculate_front_panel_materials(None, estimate_id='estimate', run_id='run', company_id='company',
        choices={}, quantity_edits={}, norm_edits=request['norm_edits'], purchase_edits=request['purchase_edits'],
        sheet_edits=request['sheet_edits'])
    assert plan == before
    source_by_req = {r['raw_agent_json']['facts']['requirement_id']:r for r in source}
    source_by_req.update({r['raw_agent_json']['facts']['requirement_id']:r for r in saved_lines})
    rows = sheet_rows(result, _material_rows_from_plan(result,object_id='one'), list(source_by_req.values()), 'one')
    selected = next(row for row in rows if row.get('sheet_scope',{}).get('id') == group['id'])
    assert selected['required_material_value'] == 2
    assert selected['purchase_quantity_value'] == 2
    untouched = {a['demand_id']:a for line in before['lines'] for a in line['allocations']
                 if a['demand_id'].split(':',1)[-1] not in group['part_ids']}
    after = {a['demand_id']:a for line in result['lines'] for a in line['allocations']}
    assert all(after[key] == allocation for key, allocation in untouched.items())
    assert sum(row['total'] for row in rows) == sum(line['total_cost'] for line in result['lines'])


def test_two_mixed_scope_norms_keep_disjoint_sources_and_conserve_saved_costs():
    plan, source, _ = _patch_witness()
    fact = next(r['raw_agent_json']['facts'] for r in source if len(r['raw_agent_json']['facts']['part_sources']) > 1)
    fact['part_sources'][0].update(role='carcass_side', exterior_surface=False, exterior_finish=None)
    groups = sheet_panel_controls(plan, source, 'one')
    mixed = [g for g in groups if g['mixed']]
    assert len(mixed) == 2
    result, facts, _ = patch_front_material_plan(plan, object_id='one', source_lines=source,
        choices={}, contexts={}, sheet_groups=groups, norm_group_ids={g['id'] for g in mixed})
    ids = [p['part_id'] for f in facts.values() for p in f.get('part_sources', ())]
    assert len(ids) == len(set(ids))
    assert set(ids) == {p['part_id'] for g in mixed for p in g['part_sources']}
    assert sum(r['cost_ex_vat'] for r in result['object_material_costs']) == sum(r['total_cost'] for r in result['lines'])
    assert [r['purchase_quantity'] for r in result['lines']] == [r['purchase_quantity'] for r in plan['lines']]


def test_coating_material_unit_price_uses_the_same_estimate_override_without_changing_recipe():
    import pandas as pd
    from use_cases.estimation import _object_detail_material_rows
    from use_cases.material_engine_adapter import reprice_material_unit_prices
    def audit(area,finish='lacquer'):
        return {'issues':[],'batches':[{'finish':finish,'label':'Wood lacquer' if finish=='lacquer' else 'Wood oil',
            'route':'in_house','area_m2':area,'material_cost':area*22,'effective_material_rate':22}]}
    original={'status':'planned','lines':[],'object_material_costs':[]}
    key='__coating_material__:lacquer'
    edited,_=reprice_material_unit_prices(original,{key:30})
    one=_object_detail_material_rows(edited,pd.DataFrame(),'A',coating=audit(6.52))
    two=_object_detail_material_rows(edited,pd.DataFrame(),'B',coating=audit(2.12))
    oil=_object_detail_material_rows(edited,pd.DataFrame(),'C',coating=audit(2.12,'oil'))
    for rows,total in [(one,195.6),(two,63.6)]:
        row=next(row for row in rows if row.get('coating_finish')=='lacquer')
        assert row['unit_price_line_id']=='__material_price__:'+key
        assert row['unit_price_is_manual'] and row['purchase_unit_cost']==30 and row['total']==total
    assert next(row for row in oil if row.get('coating_finish')=='oil')['purchase_unit_cost']==22
    assert 'material_unit_price_overrides' not in original
