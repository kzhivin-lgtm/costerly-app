"""Confirmation must consume a saved calculation, never create a new one."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
import streamlit as st

from screens import object_detail, objects, estimation_labor_v1 as labor
from use_cases import estimation


class Query:
    def __init__(self, client):
        self.client, self.filters, self.values = client, {}, None

    def select(self, columns):
        self.columns = columns.split(',')
        return self

    def update(self, values):
        self.values = values
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, value):
        return self

    def execute(self):
        if self.values is not None and self.client.before_update:
            self.client.before_update()
        rows = [row for row in self.client.rows.values()
                if all(row.get(key) == value for key, value in self.filters.items())]
        self.client.calls.append(('write' if self.values is not None else 'read', deepcopy(self.filters)))
        if self.values is not None:
            for row in rows:
                row.update(self.values)
            if self.client.lose_ack:
                self.client.lose_ack = False
                raise ConnectionError('Accepted write, lost response')
            return SimpleNamespace(data=deepcopy(rows))
        return SimpleNamespace(data=[{key: row.get(key) for key in self.columns} for row in rows])


class Client:
    def __init__(self):
        self.rows = {oid: dict(estimate_id='e', object_id=oid, company_id='c', quantity=1,
                              status='completed', approved=False, updated_at='saved-' + oid,
                              self_cost_ex_vat=100 if oid == 'A' else 200, vat_amount=18, self_cost_total=118)
                     for oid in ('A', 'B')}
        self.calls, self.before_update, self.lose_ack = [], None, False

    def table(self, name):
        assert name == 'rfq_object_estimates', 'Approval must not read/write lines, purchases or material plans'
        return Query(self)


@pytest.fixture
def db(monkeypatch):
    client = Client()
    monkeypatch.setattr(estimation, 'get_supabase_client', lambda: client)
    monkeypatch.setattr(estimation, '_assert_screen_estimate_access', lambda *_a, **_kw: None)
    monkeypatch.setattr(estimation, '_recalculate_object_estimate_totals', lambda *a, **kw: pytest.fail('No costing during Approve'))
    return client


@pytest.mark.parametrize('order', [('A', 'B'), ('B', 'A')])
def test_unchanged_approval_order_preserves_both_results_and_neighbour_confirmation(db, order):
    original = deepcopy(db.rows)
    for oid in order:
        result = estimation.approve_object_estimate(estimate_id='e', object_id=oid,
                                                   expected_updated_at='saved-' + oid)
        assert result['approved'] is True and result['costs_changed'] is False
        assert all(db.rows[key]['approved'] for key in order[:order.index(oid) + 1])
    for oid, row in db.rows.items():
        assert {k: v for k, v in row.items() if k not in {'approved', 'updated_at'}} == {
            k: v for k, v in original[oid].items() if k not in {'approved', 'updated_at'}}
    assert [kind for kind, _ in db.calls] == ['read', 'write', 'read', 'write']


def test_save_acknowledgement_is_approved_without_a_second_calculation(db):
    db.rows['A'].update(self_cost_ex_vat=321, updated_at='saved-edit', approved=False)
    result = estimation.approve_object_estimate(estimate_id='e', object_id='A', expected_updated_at='saved-edit')
    assert result['object']['self_cost_ex_vat'] == 321
    assert db.rows['B']['updated_at'] == 'saved-B'
    assert [kind for kind, _ in db.calls] == ['read', 'write']


def test_stale_saved_result_is_not_silently_confirmed(db):
    db.rows['A']['updated_at'] = 'newer-edit'
    with pytest.raises(ValueError, match='object changed'):
        estimation.approve_object_estimate(estimate_id='e', object_id='A', expected_updated_at='saved-A')
    assert not db.rows['A']['approved'] and len(db.calls) == 1


def test_edit_between_confirmation_read_and_write_is_rejected_atomically(db):
    db.before_update = lambda: db.rows['A'].update(updated_at='concurrent-edit')
    with pytest.raises(ValueError, match='changed while approving'):
        estimation.approve_object_estimate(estimate_id='e', object_id='A')
    assert not db.rows['A']['approved']
    assert db.calls[-1][1]['updated_at'] == 'saved-A'


def test_lost_ack_retry_reads_accepted_confirmation_without_writing_again(db):
    db.lose_ack = True
    with pytest.raises(ConnectionError, match='lost response'):
        estimation.approve_object_estimate(estimate_id='e', object_id='A')
    assert db.rows['A']['approved'] is True
    result = estimation.approve_object_estimate(estimate_id='e', object_id='A', expected_updated_at='saved-A')
    assert result['approved'] is True
    assert [kind for kind, _ in db.calls] == ['read', 'write', 'read']


@pytest.mark.parametrize('status', ['pending', 'running', 'failed'])
def test_unfinished_calculation_cannot_be_approved(db, status):
    db.rows['A']['status'] = status
    with pytest.raises(ValueError, match='not ready'):
        estimation.approve_object_estimate(estimate_id='e', object_id='A')
    assert not db.rows['A']['approved'] and len(db.calls) == 1


def test_ownership_is_checked_before_confirmation_read(db, monkeypatch):
    def deny(*a, **kw):
        raise PermissionError('not owned')
    monkeypatch.setattr(estimation, '_assert_screen_estimate_access', deny)
    with pytest.raises(PermissionError, match='not owned'):
        estimation.approve_object_estimate(estimate_id='e', object_id='A')
    assert db.calls == []


def test_missing_object_is_not_reported_as_confirmed(db):
    with pytest.raises(PermissionError, match='not part'):
        estimation.approve_object_estimate(estimate_id='e', object_id='missing')
    assert all(not row['approved'] for row in db.rows.values())


def test_save_prepares_only_committed_dependencies_and_approve_back_are_read_free(monkeypatch):
    st.session_state.clear()
    first, second = ('c', 'r', 'e', 'A'), ('c', 'r', 'e', 'B')
    neighbour = {'quantity': 1, 'approved': True, 'self_cost': {'excl_vat': 200}}
    prior_labor = {'status': 'ready', 'assembly': {}, 'preparation': {}, 'overhead_context': {'status': 'ready'}}
    st.session_state.object_detail_data_cache = {('e', 'A'): {'approved': False}, ('e', 'B'): neighbour}
    st.session_state.labor_v1_comparisons = {first: prior_labor.copy(), second: prior_labor}
    st.session_state.objects_estimation_data_cache = {'e': {'company_id': 'c', 'rows': [
        {'object_key': 'A', 'status': 'completed', 'reviewed': False},
        {'object_key': 'B', 'status': 'completed', 'reviewed': True}]}}
    calls=[]
    monkeypatch.setattr(object_detail, 'get_supabase_client', object)
    monkeypatch.setattr(labor, '_calculate', lambda *a, **kw: calls.append(('labor', kw['identity'])) or {'status': 'ready', 'assembly': {}, 'preparation': {}})
    monkeypatch.setattr(object_detail, 'refresh_objects_estimation_prices', lambda e, data, **kw: calls.append(('project', kw)) or data)
    receipt={'approved': False, 'updated_at': 'saved-edit', 'self_cost': {'excl_vat': 321}}
    object_detail._reconcile_saved_details('e', 'A', {'_object_detail_receipts': {'A': receipt}}, receipt, refresh_labor=True)
    assert calls[0] == ('labor', first) and len(calls) == 2
    assert st.session_state.object_detail_data_cache[('e', 'B')] is neighbour
    assert st.session_state.labor_v1_comparisons[second] is prior_labor
    monkeypatch.setattr(object_detail, 'approve_object_estimate', lambda **kw: {'costs_changed': False, 'object': {'updated_at': 'approved-edit'}})
    object_detail._approve_current_object_and_return(estimate_id='e', object_id='A')
    for _ in range(10):
        object_detail._return_to_objects()
        data, error = objects._load_objects_screen_data('e')
        assert error is None and all(row['reviewed'] for row in data['rows'])
        assert 'e' not in st.session_state.get('objects_estimation_cache_dirty', set())
    assert len(calls) == 2, 'Approve and no-edit Back must not repeat Save preparation'


def test_navigation_prefetch_explicitly_forbids_cost_writes(monkeypatch):
    calls=[]
    monkeypatch.setattr(objects, 'load_object_detail_data', lambda **kw: calls.append(kw) or {'company_id': 'c', 'run_id': ''})
    monkeypatch.setattr(objects, 'get_supabase_client', object)
    monkeypatch.setattr(labor, '_load_overhead_context', lambda *a: {'status': 'ready'})
    objects._load_prepared_object_navigation(estimate_id='e', object_id='A', company_id='c')
    assert calls == [{'estimate_id': 'e', 'object_id': 'A', 'company_id': 'c', 'refresh_costs': False}]


def test_missing_write_acknowledgement_never_fabricates_success(db, monkeypatch):
    monkeypatch.setattr(estimation, 'update_rfq_object_estimate_approved', lambda *a, **kw: None)
    with pytest.raises(RuntimeError, match='not acknowledged'):
        estimation.approve_object_estimate(estimate_id='e', object_id='A')
    assert not db.rows['A']['approved']


def test_read_only_detail_load_uses_saved_summary_without_cost_or_policy_writes(db, monkeypatch):
    import pandas as pd
    db.rows['A']['approved'] = True
    saved = {'version': estimation._FULL_COST_SOURCE, 'partial': False, 'part_coating': {'batches': []}}
    monkeypatch.setattr(estimation, 'fetch_rfq_object_estimates', lambda *a: pd.DataFrame([dict(db.rows['A'], run_id='r')]))
    monkeypatch.setattr(estimation, 'fetch_rfq_estimate_lines_for_object', lambda *a, **kw: pd.DataFrame([
        {'source': estimation._FULL_COST_SOURCE, 'section': 'overhead', 'cost': 0, 'raw_agent_json': saved}]))
    monkeypatch.setattr(estimation, 'fetch_rfq_estimate_material_plan', lambda *a: pd.DataFrame([{'plan_status': 'planned',
        'plan_payload': {'parts_check_source': {'run_id': 'r'}, 'object_quantities': {'A': 1}}}]))
    monkeypatch.setattr(estimation, 'fetch_company_overhead_settings', lambda *a: pd.DataFrame([{'vat_percent': 18}]))
    monkeypatch.setattr(estimation, '_load_object_presentation_preview', lambda *a, **kw: None)
    monkeypatch.setattr(estimation, '_with_saved_led_catalog_specs', lambda client, plan: plan)
    monkeypatch.setattr(estimation, '_with_saved_element_ownership', lambda client, checked, *a, **kw: checked)
    monkeypatch.setattr(estimation, 'update_rfq_estimate_line', lambda *a, **kw: pytest.fail('Background policy write'))
    result = estimation.load_object_detail_data(estimate_id='e', object_id='A', refresh_costs=False)
    assert result['approved'] is True and result['updated_at'] == 'saved-A'
    assert result['part_coating'] == saved['part_coating'] and result['cost_policy'] == estimation._FULL_COST_SOURCE
    assert db.calls == []


def test_job_started_between_read_and_confirmation_cannot_approve_an_active_result(db):
    db.before_update = lambda: db.rows['A'].update(status='running')
    with pytest.raises(ValueError, match='changed while approving'):
        estimation.approve_object_estimate(estimate_id='e', object_id='A')
    assert not db.rows['A']['approved']
    assert db.calls[-1][1]['status'] == 'completed'


def test_post_save_projection_failure_keeps_project_reconcilable_and_unconfirmed(monkeypatch):
    st.session_state.clear()
    neighbour={'approved': True}
    st.session_state.object_detail_data_cache={('e', 'A'): {'approved': True}, ('e', 'B'): neighbour}
    st.session_state.objects_estimation_data_cache={'e': {'rows': [
        {'object_key': 'A', 'reviewed': True}, {'object_key': 'B', 'reviewed': True}]}}
    def fail(*a, **kw):
        raise ConnectionError('Saved, but view refresh failed')
    monkeypatch.setattr(object_detail, 'refresh_objects_estimation_prices', fail)
    with pytest.raises(ConnectionError, match='view refresh failed'):
        object_detail._reconcile_saved_details('e', 'A', {}, {'approved': False, 'updated_at': 'saved-edit'})
    assert 'e' in st.session_state.objects_estimation_cache_dirty
    assert st.session_state.objects_estimation_data_cache['e']['rows'] == [
        {'object_key': 'A', 'reviewed': False}, {'object_key': 'B', 'reviewed': True}]
    assert st.session_state.object_detail_data_cache[('e', 'B')] is neighbour


def _legacy_shared_sheet():
    return {'status': 'planned', 'reason_codes': [], 'object_material_costs': [], 'lines': [{
        'selection_key': 'sheet', 'candidate_id': 'offer', 'display_name': 'Shared sheet', 'purchase_kind': 'sheet',
        'purchasable_dimensions': {'length_mm': 2400, 'width_mm': 1220}, 'package_quantity': 1,
        'price_per_purchase_unit': 100, 'purchase_quantity': 1, 'total_cost': 100,
        'currency': 'ILS', 'authority': 'company', 'allocations': [
            {'object_id': oid, 'material_requirement_id': 'sheet', 'demand_id': oid, 'area_mm2': 300000}
            for oid in ('A', 'B')]}]}


def test_unrelated_save_does_not_reinterpret_legacy_draft_purchases():
    from use_cases.material_engine_adapter import material_review_purchases, settle_material_purchases
    old = material_review_purchases(_legacy_shared_sheet())
    before = estimation._project_material_purchase_rows(old, include_metadata=True)
    assert before[0]['total_cost'] == 100
    saved = settle_material_purchases(old, changed_keys=set())
    assert saved['lines'] == old['lines'] and saved['object_material_costs'] == old['object_material_costs']
    assert estimation._project_material_purchase_rows(saved, include_metadata=True) == before
    # A later unrelated Save must not promote old drafts merely because the
    # top-level stable order now includes every object.
    again = settle_material_purchases(saved, changed_keys=set())
    assert estimation._project_material_purchase_rows(again, include_metadata=True) == before


def test_unrelated_save_preserves_completed_legacy_manual_purchases():
    from use_cases.material_engine_adapter import material_review_purchases, settle_material_purchases, object_purchase_key
    old = material_review_purchases(_legacy_shared_sheet(), review_order=('A', 'B'),
        overrides={object_purchase_key('B', 'sheet'): {'purchase_quantity': 2}})
    before = estimation._project_material_purchase_rows(old, include_metadata=True)
    assert before[0]['total_cost'] == 300 and before[0]['purchase_quantity_value'] == 3
    saved = settle_material_purchases(old, changed_keys=set())
    assert saved['object_material_costs'] == old['object_material_costs']
    assert estimation._project_material_purchase_rows(saved, include_metadata=True) == before


def test_initial_saved_stock_is_fully_allocated_before_any_approval():
    from use_cases.material_engine_adapter import settle_material_purchases
    saved = settle_material_purchases(_legacy_shared_sheet())
    rows = estimation._project_material_purchase_rows(saved, include_metadata=True)
    assert rows[0]['purchase_quantity_value'] == 1 and rows[0]['total_cost'] == 100
    assert sum(row['cost_ex_vat'] for row in saved['object_material_costs']) == 100
    assert saved['lines'][0]['object_purchases']['B']['quantity'] == 0
