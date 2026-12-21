from copy import deepcopy
from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import load_workbook
from tests.test_estimation_cb_material_demand import _part, _input
from tests.test_proposal_summary import saved_snapshot
from tests.test_solid_wood import wood_plan
from use_cases.estimation_cb_material_demand import calculate_cb_materials
from use_cases.material_engine_adapter import replan_material_norm_snapshot
from use_cases.estimation_labor_v1 import labor_work_metrics
from use_cases.solid_wood import calculate_solid_wood
from use_cases.proposal_summary import build_summary_xlsx, summary_rows, HEIGHTS


def solid_catalog():
    family='timber_solid_wood_panel'
    return {'company_id':'company-1','families':[family],'catalogs':{
        'material_families':[{'family_id':'wood','family_code':family,'active':True}],
        'material_pricing_policies':[{'family_id':'wood','pricing_key_attribute_codes':['species','thickness'],
                                      'purchase_format_policy':'source_defined','active':True}],
        'items':[{'company_material_id':'oak50','canonical_name':'Oak dry boards 50 mm','status':'private',
                  'specifications':{'material_family':family,'species':'oak','thickness_mm':50}}],
        'offers':[{'offer_id':'oak-m3','company_material_id':'oak50','status':'active','currency':'ILS',
                   'price_scope':'material_only','normalized_price':10000,'source_price':10000,
                   'normalized_unit':'m3','source_unit':'m3','purchase_unit':'m3','conversion_factor':1,
                   'vat_included':False,'purchasable_dimensions':{}}]}}


def solid_parts():
    p=_part('tabletop',quantity=1,material_note={'source_text':['Solid oak wood'],
             'refs':['view-1:N01'],'basis':'ocr_material_note'},dimensions={
             a:{'mm':v,'refs':['view-1:D01']} for a,v in [('length',2000),('width',1000),('thickness',40)]})
    return {'stage':'Parts Check','run_id':'run-1','objects':{'object-1':{'parts':[p]}}}


def test_parts_to_cubic_purchase_to_manufacturing_and_quantity_replan():
    result=calculate_cb_materials(parts_report=solid_parts(),input_rows=[_input()],catalog_context=solid_catalog())
    plan=result['material_plan'];line,=plan['lines']
    assert line['purchase_kind']=='volume_direct'
    assert line['purchase_quantity']==pytest.approx(.1331)
    assert line['price_per_purchase_unit']==10000
    assert line['total_cost']==pytest.approx(1331)
    from use_cases.estimation import _material_rows_from_plan
    from ui.object_detail_view import material_rows_html
    html=material_rows_html(_material_rows_from_plan(plan,object_id='object-1'))
    assert html.count('data-quantity-decimals="1"')==2
    assert html.count('>0.1<')==2
    assert 'data-original-value="0.1331"' in html  # Exact quantity remains authoritative for the calculation.
    audit=calculate_solid_wood(plan,object_id='object-1')
    assert Decimal(audit['planned_minutes'])==Decimal('260.74375')
    second,_=replan_material_norm_snapshot(plan,{}, {'object-1':2},{},
        changed_keys={line['selection_key']},quantity_ratios={'object-1':Decimal(2)})
    second['object_quantities']={'object-1':2}  # Runtime publishes the priced configuration with the replan.
    assert second['lines'][0]['purchase_quantity']==pytest.approx(.2662)
    assert Decimal(calculate_solid_wood(second,object_id='object-1')['planned_minutes'])==Decimal('481.4875')


def test_manufacturing_is_in_part_production_total_once_and_manual_override_survives():
    from tests.test_labor_work_editing import labor_state
    state=labor_state();state['solid_wood']=calculate_solid_wood(wood_plan(2),object_id='o')
    before=labor_work_metrics(labor_state(),quantity=2)
    work=labor_work_metrics(state,quantity=2)
    extra=Decimal('481.4875')/60
    assert work['part-production']['hours']==before['part-production']['hours']+extra
    assert work['labor']['hours']==before['labor']['hours']+extra
    edited=labor_work_metrics(state,quantity=2,overrides={'solid-wood':'5'})
    assert edited['solid-wood']['hours']==10
    assert edited['part-coating']==work['part-coating']


def test_summary_exports_combined_production_and_exact_saved_costs_with_new_layout():
    source=saved_snapshot()
    for line in source['calculation']['lines']:
        raw=line['raw_agent_json'];m=deepcopy(raw['labor'])
        m.update(hours=2,pay=100,taxes=25,total=125)
        raw['labor_work']['part-production']=m;raw['labor']=m
    materials,labor=summary_rows(source)
    assert labor[0]['hours']==4 and labor[0]['total']==250
    sheet=load_workbook(BytesIO(build_summary_xlsx(snapshot=source))).active
    for col,cm in {'B':9,'C':5,'D':2.3,'E':2.3,'F':2.3,'G':2.3}.items():
        assert (sheet.column_dimensions[col].width*7+5)*2.54/96==pytest.approx(cm)
    for row in sheet.iter_rows(min_row=5,max_row=5,min_col=2,max_col=9):
        for cell in row:
            assert cell.font.name=='Arial' and cell.font.sz==10
            assert not cell.alignment.shrinkToFit
    assert sheet.row_dimensions[5].height==pytest.approx(HEIGHTS['position'])


def test_reference_oak_stock_is_rough_select_cubic_and_never_a_cheaper_glued_panel():
    ctx=solid_catalog();ctx['catalogs']['items']=[];ctx['catalogs']['offers']=[]
    ctx['catalogs']['material_pricing_policies'][0]['pricing_key_attribute_codes']=['species']
    def position(name,species,price,unit):
        return {'reference_position_id':name,'family_code':'timber_solid_wood_panel',
                'canonical_name':name,'specifications':{'species':species},'supply_formats':[],
                'prices':[{'model_price_id':name,'price_typical':price,'unit':unit,'currency':'ILS',
                           'status':'active','price_scope':'material_only'}]}
    ctx['catalogs']['reference_positions']=[
        position('Oak edge glued panel','oak',1,'m2'),
        position('European Oak rough sawn lumber utility grade','european oak',100,'m3'),
        position('European Oak planed lumber select grade','european oak',200,'m3'),
        position('European Oak rough sawn lumber select grade','european oak',6000,'m3')]
    result=calculate_cb_materials(parts_report=solid_parts(),input_rows=[_input()],catalog_context=ctx)
    line,=result['material_plan']['lines']
    assert line['purchase_kind']=='volume_direct' and line['total_cost']==pytest.approx(.1331*6000)
    assert 'rough sawn lumber select grade' in line['display_name']
    assert any(x.get('reference_species')=='european oak' for x in result['material_plan']['applied_material_defaults'])


def test_normalized_cubic_price_does_not_make_a_whole_board_fractional_purchase():
    from use_cases.material_engine_adapter import _offer_kind
    assert _offer_kind({'normalized_unit':'m3','source_unit':'piece','purchase_unit':'piece',
                        'purchasable_dimensions':{'length_mm':2000,'width_mm':100}})!='volume_direct'


def test_purchased_panel_requires_its_finished_thickness_and_finished_component_needs_quote():
    from use_cases.solid_wood import reference_stock_context
    material={'part_sources':[{'solid_wood_recipe':{'stock_form':'ready_panel'}}]}
    positions=[{'specifications':{'species':'oak','thickness':t},'prices':[{'unit':'m2'}]} for t in [20,40]]
    _,rows,_=reference_stock_context(material,{'species':'oak','thickness_mm':40},positions)
    assert rows==[positions[1]]
    material['part_sources'][0]['solid_wood_recipe']['stock_form']='finished_component'
    assert not reference_stock_context(material,{'species':'oak','thickness_mm':40},positions)[1]



def test_ready_butcher_panel_without_species_retains_priced_assumption_instead_of_raw_board_quote_gate():
    report=solid_parts()
    p=report['objects']['object-1']['parts'][0]
    p['role']='fixed_open_shelf'
    p['material_note']['source_text']=["Butcher block panel"]
    p['dimensions']['thickness']['mm']=30
    result=calculate_cb_materials(parts_report=report,input_rows=[_input()],catalog_context=solid_catalog())
    plan=result['material_plan']
    assert not plan['unresolved_requirement_ids']
    assert plan['assumption_fallbacks']
    assert sum(float(line['total_cost']) for line in plan['lines'])>0
    assert all(line.get('authority')!='company' for line in plan['lines'])
    panel_line, = (line for line in plan['lines'] if line['purchase_kind'] == 'area_direct')
    assert panel_line['purchase_quantity'] == pytest.approx(2)
    assert result['facts_by_object']['object-1']['materials'][0]['specification']['thickness_mm']==30


@pytest.mark.parametrize(('price_unit', 'price'), [('m2', 590), ('sheet', 1475)])
def test_butcher_surfaces_and_floating_shelf_share_area_pricing_and_keep_mounting_separate(price_unit, price):
    context = solid_catalog()
    context['families'].extend(['hardware_mounting_part', 'plywood'])
    family = context['families'][0]
    catalog = context['catalogs']
    catalog['material_pricing_policies'][0]['pricing_key_attribute_codes'] = ['species']
    catalog['reference_positions'] = [{
        'reference_position_id': 'oak40', 'family_code': family,
        'canonical_name': 'Oak edge-glued solid wood panel', 'specifications': {'species': 'oak', 'thickness': 40},
        'prices': [{'model_price_id': 'oak40', 'price_typical': price, 'unit': price_unit, 'currency': 'ILS',
                    'status': 'active', 'price_scope': 'material_only', 'model_metadata': {'vat_included': True}}],
        'supply_formats': [
            {'supply_format_id': 'unit', 'purchase_unit': 'm2',
             'purchasable_dimensions': {'length_mm': 1000, 'width_mm': 1000}},
            {'supply_format_id': 'sheet', 'purchase_unit': 'sheet',
             'purchasable_dimensions': {'length_mm': 2500, 'width_mm': 1000}},
        ],
    }]
    layout = lambda length, width: {'length': {'mm': length}, 'width': {'mm': width},
                                   'thickness': {'mm': 30, 'basis': 'construction_assumption'}}
    note = {'basis': 'ocr_material_note', 'refs': ['front:note'], 'source_text': ["הפלטה העליונה והמדף: בוצ'ר"]}
    surfaces = [
        {'id': str(index), 'material_role': 'main_worktop', 'area_m2': length * width / 1_000_000,
         'dimensions': layout(length, width)}
        for index, (length, width) in enumerate([(1830, 360), (1050, 295)])
    ]
    worktop = _part('shared_worktop', quantity=1, material_note=note, dimensions=layout(2880, 360),
        worktop_outline={'area_basis': 'gross_plan_outline', 'surfaces': surfaces})
    shelf = _part('fixed_open_shelf', owner_id='shelf', quantity=1, shelf_mounting='wall', material_note=note,
                  dimensions=layout(1830, 220), source_component_binding={'id': 'shelf'})
    supported = _part('fixed_open_shelf', owner_id='other', quantity=1, shelf_mounting='casework', material_hint='Shelf rests on cabinets',
                      source_component_binding={'id': 'other'})
    report = {'stage': 'Parts Check', 'run_id': 'run-1',
              'objects': {'object-1': {'parts': [worktop, shelf, supported, _part('cabinet_shelf', quantity=1)]}}}
    result = calculate_cb_materials(parts_report=report, input_rows=[_input()], catalog_context=context)
    plan = result['material_plan']
    wood, = (line for line in plan['lines'] if line['selection_key'].startswith(family))
    assert wood['purchase_kind'] == 'area_direct'
    assert wood['purchase_quantity'] == pytest.approx(1.37115)
    assert wood['price_per_purchase_unit'] == pytest.approx(500)
    assert {a['area_mm2'] for a in wood['allocations']} == {658800, 309750, 402600}
    demands = result['facts_by_object']['object-1']['materials']
    assert all(m['specification']['thickness_mm'] == 40 for m in demands if m['family'] == family)
    kit, = (m for m in demands if m.get('material_role') == 'wall_mounting_kit')
    assert (kit['quantity'], kit['unit']) == (1, 'set')
    assert {part['owner_id'] for part in kit['part_sources']} == {'shelf'}
    reserve, = (m['assumption_price'] for m in plan['assumption_fallbacks'] if m['material_requirement_id'] == kit['requirement_id'])
    assert (reserve['amount'], reserve['unit'], reserve['basis_kind']) == (80, 'set', 'estimator_allowance')
    from use_cases.estimation import _material_rows_from_plan
    row, = (row for row in _material_rows_from_plan(plan, object_id='object-1')
            if row['item'] == 'Wall mounting kit')
    assert (row['purchase_quantity_value'], row['purchase_unit'], row['total']) == (1, 'set', 80)


@pytest.mark.parametrize(("quoted_unit", "quantity"), [("m2", 2), ("sheet", 1)])
def test_company_panel_offer_prices_a_contour_by_area(quoted_unit, quantity):
    context = solid_catalog()
    catalog = context["catalogs"]
    item, = catalog["items"]
    item["canonical_name"] = "Oak edge-glued solid wood panel"
    item["specifications"]["thickness_mm"] = 40
    offer, = catalog["offers"]
    offer.update(source_unit=quoted_unit, normalized_unit=quoted_unit, purchase_unit=quoted_unit,
                 normalized_price=500, source_price=500)
    if quoted_unit == "sheet":
        offer.update(normalized_price=1000, source_price=1000,
                     purchasable_dimensions={"length_mm": 2000, "width_mm": 1000})
    report = solid_parts()
    worktop, = report["objects"]["object-1"]["parts"]
    worktop["role"] = "shared_worktop"
    worktop["material_note"]["source_text"] = ["Oak butcher block panel"]
    dimensions = worktop["dimensions"] = {axis: {"mm": value, "basis": "source_evidence", "refs": []}
                                         for axis, value in (("length", 3000), ("width", 500), ("thickness", 40))}
    worktop["worktop_outline"] = {"area_basis": "gross_plan_outline", "surfaces": [
        {"id": "main", "material_role": "main_worktop", "area_m2": 1.2, "dimensions": dimensions},
    ]}
    plan = calculate_cb_materials(parts_report=report, input_rows=[_input(quantity)],
                                  catalog_context=context)["material_plan"]
    line, = plan["lines"]
    assert (line["authority"], line["purchase_kind"]) == ("company", "area_direct")
    assert (line["purchase_quantity"], line["price_per_purchase_unit"], line["total_cost"]) == (
        1.2 * quantity, 500, 600 * quantity,
    )
    assert not line["purchasable_dimensions"]
    allocation, = line["allocations"]
    assert allocation["area_mm2"] == 1_200_000 * quantity


@pytest.mark.parametrize("wording,expected_thickness,expected_species", [
    ("Oak butcher block for worktop, thickness 4 cm", 40, "oak"),
    ("Material: oak, finger-jointed; Thickness: 30 mm", 30, "oak"),
    ("בוצ׳ר אגוז, עובי 3 ס״מ", 30, "walnut"),
    ("Walnut edge-glued panel, THK 20 mm", 20, "walnut"),
])
def test_owned_material_notes_select_purchased_stock_from_specification(wording, expected_thickness, expected_species):
    report = solid_parts()
    row = report['objects']['object-1']['parts'][0]
    row['material_note']['source_text'] = [wording]
    row['dimensions']['thickness'] = {'mm': 30, 'basis': 'construction_assumption'}
    material, = calculate_cb_materials(parts_report=report, input_rows=[_input()],
        catalog_context=solid_catalog())['facts_by_object']['object-1']['materials']
    recipe = material['part_sources'][0]['solid_wood_recipe']
    assert recipe['stock_form'] == 'ready_panel'
    assert (material['specification']['thickness_mm'], recipe['species']) == (expected_thickness, expected_species)


@pytest.mark.parametrize('text',["Solid wood", "Finished tabletop, solid wood"])
def test_raw_boards_and_finished_component_quote_protection_is_preserved(text):
    report=solid_parts();report['objects']['object-1']['parts'][0]['material_note']['source_text']=[text]
    plan=calculate_cb_materials(parts_report=report,input_rows=[_input()],catalog_context=solid_catalog())['material_plan']
    assert plan['unresolved_requirement_ids']
    assert 'solid_wood_m3_quote_required' in plan['reason_codes']
    assert not plan['assumption_fallbacks']


def test_invalid_serialized_catalog_families_cannot_silently_trigger_fallback_prices():
    context=solid_catalog();context['families']=str(set(context['families']))
    with pytest.raises(ValueError,match='collection'):
        calculate_cb_materials(parts_report=solid_parts(),input_rows=[_input()],catalog_context=context)
