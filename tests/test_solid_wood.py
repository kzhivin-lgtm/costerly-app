from copy import deepcopy
from decimal import Decimal
import pytest

from use_cases.solid_wood import stock_recipe, calculate_solid_wood
from use_cases.part_coating import calculate_part_coating


def wood_plan(quantity=1, text='Solid oak wood'):
    source={'part_id':'B01:tabletop:001','role':'tabletop','quantity':1,'source_quantity':1,'scope_quantity':1,
            'material_note':{'source_text':[text],'refs':['drawing:1']},
            'measurements':{a:{'mm':v} for a,v in [('length',2000),('width',1000),('thickness',40)]}}
    return {'object_quantities':{'o':quantity}, 'parts_check':{'o':{'materials':[
        {'requirement_id':'solid-top','family':'timber_solid_wood_panel','source_name':text,
         'material_role':'visible_sheet','unit':None,'quantity':None,'specification':{},'part_sources':[source]}]}},
        'front_panel_groups':{},'front_panel_choices':{}}


def test_reference_purchase_geometry_and_unrounded_single_allowance():
    plan=wood_plan(); before=deepcopy(plan)
    source=plan['parts_check']['o']['materials'][0]['part_sources'][0]
    r=stock_recipe(source)
    assert Decimal(r['volume_per_part_mm3'])/10**9==Decimal('.1331')
    assert r['rough_thickness_mm']=='50' and r['strip_count']==11
    result=calculate_solid_wood(plan,object_id='o')
    assert Decimal(result['planned_minutes'])==Decimal('260.74375')
    assert plan==before


def test_two_tops_share_machine_setups_and_keep_two_layups():
    a=calculate_solid_wood(wood_plan(),object_id='o')
    b=calculate_solid_wood(wood_plan(2),object_id='o')
    assert Decimal(b['planned_minutes'])==Decimal('481.4875')
    assert Decimal(a['planned_minutes'])*2-Decimal(b['planned_minutes'])==40
    glue=next(r for r in b['operations'] if r['operation']=='glue')
    assert Decimal(glue['active_minutes'])==Decimal('116.4')


def test_compatible_objects_share_setups_without_sharing_ownership():
    plan=wood_plan()
    plan['parts_check']['other']=deepcopy(plan['parts_check']['o'])
    plan['object_quantities']['other']=1
    a=calculate_solid_wood(plan,object_id='o');b=calculate_solid_wood(plan,object_id='other')
    assert Decimal(a['planned_minutes'])+Decimal(b['planned_minutes'])==Decimal('481.4875')


def test_ready_panel_and_finished_component_never_pay_for_board_glueup():
    a=calculate_solid_wood(wood_plan(text='Solid oak ready panel'),object_id='o')
    assert not {'glue','joint-plane','calibrate'} & {r['operation'] for r in a['operations']}
    b=calculate_solid_wood(wood_plan(text='Solid oak finished component'),object_id='o')
    assert b['hours']=='0' and not b['operations']


def test_narrow_stock_no_gluing_missing_geometry_and_external_routes():
    plan=wood_plan();source=plan['parts_check']['o']['materials'][0]['part_sources'][0]
    source['measurements']['width']['mm']=80
    a=calculate_solid_wood(plan,object_id='o')
    assert not any(r['operation']=='glue' for r in a['operations'])
    source['measurements']['thickness']['mm']=None
    assert calculate_solid_wood(plan,object_id='o')['partial']
    assert calculate_solid_wood(wood_plan(),object_id='o',machinery={'availability':{'wood_solid_preparation':'subcontractor'}})['partial']


@pytest.mark.parametrize('finish,expected', [('lacquer',Decimal(4)+Decimal('4.24')*Decimal(32)/60),('oil',Decimal('4.24')*35/60)])
def test_solid_finish_uses_finished_area_once_and_complete_recipe(finish,expected):
    plan=wood_plan(text='Solid oak '+finish)
    result=calculate_part_coating(plan,object_id='o',machinery={'availability':{'finish_wet_spray_booth':'in_house'}})
    assert result['area_m2']==4.24
    assert Decimal(result['hours'])==pytest.approx(expected)
    assert result['preparation_operations']
    assert not result['partial']
    if finish=='oil':
        assert not any(r['operation']=='primer' for r in result['preparation_operations'])


def test_unfinished_and_heavy_repairs_do_not_become_fake_free_finished_work():
    a=calculate_part_coating(wood_plan(text='Solid oak no finish'),object_id='o')
    assert not a['batches'] and a['hours']=='0'
    b=calculate_part_coating(wood_plan(text='Solid oak heavy filling'),object_id='o',machinery={'availability':{'finish_wet_spray_booth':'in_house'}})
    assert b['partial'] and b['hours'] is None


def test_front_replacement_removes_old_solid_recipe_and_finish_effects_remain_bounded():
    plan=wood_plan(text='Solid oak high gloss lacquer')
    a=calculate_part_coating(plan,object_id='o',machinery={'availability':{'finish_wet_spray_booth':'in_house'}})
    assert a['parts'][0]['material_multiplier']=='2'
    plan['front_panel_groups']={'o':[{'id':'front','part_ids':['B01:tabletop:001'], 'part_sources':[],
                                          'source_choice':None}]}
    plan['front_panel_choices']={'o':{'front':'ldsp'}}
    assert not calculate_solid_wood(plan,object_id='o')['parts']
    assert not calculate_part_coating(plan,object_id='o')['batches']
