from copy import deepcopy
from decimal import Decimal

import pytest

from use_cases.finished_glass_pricing import catalog_rate
from use_cases.estimation_cb_geometry_parts import is_explicit_solid_wood_note


def glass_catalog():
    families = [{'family_id': f, 'family_code': f, 'active': True} for f in ('glass', 'mirror')]
    policies = [{'family_id': f, 'pricing_key_attribute_codes': ['thickness'],
                 'purchase_format_policy': 'source_defined', 'active': True} for f in ('glass', 'mirror')]
    return {'items': [], 'offers': [], 'material_families': families, 'material_pricing_policies': policies,
            'reference_positions': [
        {'reference_position_id': family + '-4', 'family_code': family, 'canonical_name': name,
         'specifications': {'thickness_mm': 4}, 'supply_formats': [],
         'prices': [{'model_price_id': family + '-price', 'status': 'active', 'currency': 'ILS',
                     'price_scope': 'material_only', 'unit': 'sqm', 'price_typical': rate}]}
        for family, name, rate in [('glass', 'Clear tempered glass 4 mm', 200), ('mirror', 'Silver mirror 4 mm', 300)]]}


def with_company(catalog=None, *, family='glass', name='Clear tempered glass', thickness=4, rate=250, **spec):
    result = deepcopy(catalog or glass_catalog())
    result['items'].append({'company_material_id': 'ci', 'canonical_name': name, 'status': 'private',
                           'specifications': {'material_family': family, 'thickness_mm': thickness, **spec}})
    result['offers'].append({'offer_id': 'co', 'company_material_id': 'ci', 'status': 'active', 'currency': 'ILS',
                             'price_scope': 'material_only', 'source_price': rate, 'normalized_price': rate,
                             'normalized_unit': 'm2', 'source_unit': 'sqm', 'purchase_unit': 'm2',
                             'vat_included': False, 'purchasable_dimensions': {}})
    return result


def test_company_priority_vat_and_original_scope_are_preserved():
    catalog = with_company(rate=354)
    catalog['offers'][0]['vat_included'] = True
    result = catalog_rate(catalog, family='glass', thickness=4, kind='tempered')
    assert result['authority'] == 'company'
    assert Decimal(result['rate_ils_m2']) == 300  # I is cheaper, C takes precedence.
    assert result['source_price_scope'] == 'material_only'
    assert result['purchase_coverage'] == 'owner_approved_finished_part'
    assert result['candidate_id'].startswith('company-offer:co')


def test_type_thickness_and_explicit_company_mirror_are_not_interchangeable():
    catalog = with_company(name='Clear float glass', thickness=4, rate=100)
    assert catalog_rate(catalog, family='glass', thickness=4, kind='tempered')['authority'] == 'israel_reference'
    assert catalog_rate(catalog, family='glass', thickness=6, kind='tempered') is None
    catalog = with_company(name='Glass mirror', finish='mirror', rate=250)
    result = catalog_rate(catalog, family='mirror', thickness=4, kind='silver')
    assert (result['authority'], Decimal(result['rate_ils_m2'])) == ('company', 250)
    assert catalog_rate(catalog, family='glass', thickness=4, kind='clear') is None
    assert catalog['items'][0]['specifications']['material_family'] == 'glass'


def test_missing_invalid_inactive_or_special_catalog_never_becomes_an_assumption():
    for catalog in (None, {}, {'items': [{'specifications': {'material_family': 'glass', 'thickness_mm': 'bad'},
                                      'canonical_name': 'tempered glass'}]}):
        assert catalog_rate(catalog, family='glass', thickness=4, kind='tempered') is None
    catalog = glass_catalog()
    catalog['reference_positions'][0]['prices'][0]['status'] = 'inactive'
    assert catalog_rate(catalog, family='glass', thickness=4, kind='tempered') is None
    for name in ['Bronze mirror', 'Antique mirror', 'Smoked mirror']:
        catalog = with_company(name=name, family='mirror')
        catalog['reference_positions'] = []
        assert catalog_rate(catalog, family='mirror', thickness=4, kind='silver') is None


@pytest.mark.parametrize('note', ['Solid oak wood', 'Solid European oak timber', 'Oak boards 50 mm',
    'Oak timber planks', 'дубовая доска 50 мм', 'доска из дуба', 'дуб в массиве', 'из массива дуба',
    'массив дуба под лак', 'מ עץ מלא'])
def test_unambiguous_solid_notes(note):
    assert is_explicit_solid_wood_note(note)


@pytest.mark.parametrize('note', ['oak', 'Natural oak', 'Real oak', 'furniture panel', 'мебельный щит',
    'деревянная доска', 'oak veneer', 'MDF with solid oak effect', 'имитация массива дуба',
    'под массив дуба', 'Solid oak or veneer', 'не массив дуба', 'шпонированная дубовая доска'])
def test_ambiguous_veneer_negative_or_alternative_notes_are_not_solid(note):
    assert not is_explicit_solid_wood_note(note)


def test_broad_shared_alias_or_hint_cannot_bypass_bound_solid_evidence():
    from tests.test_estimation_cb_material_demand import _part, _input
    from use_cases.estimation_cb_material_demand import build_cb_material_demand
    aliases = {'timber_solid_wood_panel': {'family_aliases': ['furniture panel', 'мебельный щит', 'Solid oak']}}
    for role, note in [('tabletop', 'furniture panel'), ('unlisted_panel', 'Solid oak')]:
        row = _part(role, material_hint=note)
        if role == 'tabletop':
            row['material_note'] = {'basis': 'ocr_material_note', 'source_text': note, 'refs': ['ocr:N01']}
        facts = build_cb_material_demand(parts_report={'stage': 'Parts Check', 'run_id': 'run-1',
            'objects': {'object-1': {'parts': [row]}}}, input_row=_input(),
            allowed_material_families={'timber_solid_wood_panel', 'mdf_hdf'}, family_alias_context=aliases)
        assert not any(m.get('family') == 'timber_solid_wood_panel' for m in facts['materials'])


def test_explicit_board_note_requires_ocr_refs_then_keeps_solid_pipeline():
    from tests.test_estimation_cb_material_demand import _part, _input
    from use_cases.estimation_cb_material_demand import build_cb_material_demand
    for refs in ([], ['ocr:N01']):
        row = _part('tabletop', material_note={'basis': 'ocr_material_note', 'source_text': 'дубовая доска', 'refs': refs})
        facts = build_cb_material_demand(parts_report={'stage': 'Parts Check', 'run_id': 'run-1',
            'objects': {'object-1': {'parts': [row]}}}, input_row=_input(),
            allowed_material_families={'timber_solid_wood_panel', 'mdf_hdf'})
        assert any(m.get('family') == 'timber_solid_wood_panel' for m in facts['materials']) == bool(refs)


def test_finished_quantities_manual_purchase_and_catalog_identity_survive_replanning():
    from tests.test_estimation_cb_material_demand import _part, _input
    from use_cases.estimation_cb_material_demand import calculate_cb_materials
    from use_cases.material_engine_adapter import replan_material_norm_snapshot, reprice_material_purchase_snapshot
    from use_cases.estimation import _material_rows_from_plan
    part = _part('glass_box_lid', quantity=2, material_hint='4 mm clear tempered glass', dimensions={
        'length': {'mm': 1000}, 'width': {'mm': 500}, 'thickness': {'mm': 4}})
    catalog = with_company(rate=250)
    plan = calculate_cb_materials(parts_report={'stage': 'Parts Check', 'run_id': 'run-1',
        'objects': {'object-1': {'parts': [part]}}}, input_rows=[_input()],
        catalog_context={'company_id': 'company-1', 'families': ['glass'], 'catalogs': catalog})['material_plan']
    line, = plan['lines']
    assert line['total_cost'] == 250
    assert line['label_specifications']['catalog_candidate_ids'] == ['company-offer:co']
    assert _material_rows_from_plan(plan, object_id='object-1')[0]['price_source'] == 'C'
    updated, _ = replan_material_norm_snapshot(plan, {}, {'object-1': 2}, {},
        changed_keys={line['selection_key']}, quantity_ratios={'object-1': Decimal(2)})
    assert updated['lines'][0]['total_cost'] == 500
    edited, _ = reprice_material_purchase_snapshot(updated, {line['selection_key']: {'purchase_quantity': 3}})
    assert edited['lines'][0]['total_cost'] == 750
    # Changing the live catalog cannot change already captured costs.
    catalog['offers'][0]['normalized_price'] = 999
    assert plan['lines'][0]['total_cost'] == 250


def test_compound_processing_does_not_match_plain_tempered_rate():
    from use_cases.estimation_glass_parts import finished_glass_part, finished_glass_set
    row = {'role': 'glass_box_lid', 'quantity': 1, 'material_hint': 'Acid-etched tempered glass'}
    dims = {axis: {'mm': value} for axis, value in [('length', 1000), ('width', 500), ('thickness', 4)]}
    part = finished_glass_part(row, dims, family='glass', multiplier=1)
    assert finished_glass_set([part], catalogs=glass_catalog())['set_price'] is None


def test_summary_uses_frozen_identities_of_finished_set_components():
    from tests.test_proposal_summary import saved_snapshot
    from use_cases.proposal_summary import summary_rows
    snapshot = saved_snapshot()
    line = snapshot['calculation']['material_plan']['plan_payload']['lines'][0]
    line.update(candidate_id='finished-mirror-set:a', label_specifications={
        'mirror_pieces_per_set': 1, 'catalog_candidate_ids': ['company-offer:co', 'israel-reference:mi:price']})
    snapshot['document']['summary_sources'] = {
        'company-offer:co': {'material_id': 'company-mirror', 'supplier_name': 'Company supplier'},
        'israel-reference:mi:price': {'material_id': 'mi', 'supplier_name': 'Israel supplier'}}
    before = deepcopy(snapshot)
    material = summary_rows(snapshot)[0][0]
    assert material['material_id'] == 'company-mirror, mi'
    assert material['supplier'] == 'Company supplier, Israel supplier'
    assert snapshot == before
