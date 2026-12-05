from copy import deepcopy
import pytest
from tools.estimation_document_components import bind, schema, MAX_COMPONENTS, MAX_NOTES, MAX_OBSERVATIONS, compile_components


def observed():
    return {"a":{"id":"a","object_id":"one","role":"fixed_open_shelf",
                 "source":{"view_id":"front","bbox_normalized":[.1,.2,.9,.22],"page":1}}}


def group(notes=None):
    return {"object_id":"one","role":"fixed_open_shelf","surfaces":[{"observation_ids":["a"],"dimension_notes":notes or []}]}


def note(**kw):
    return {"axis":"width","source_ref":"image:front","quote":"עומק 20 ס״מ","number":20,"unit":"cm",
            "bbox_crop_1000":[100,150,400,200],**kw}


def test_image_literal_preserves_coordinates_quote_units_and_source_frame():
    row=bind({"components":[group([note()])]},observed(),{"one":{}})["components"][0]["surfaces"][0]
    assert row["dimensions"]["width"]["mm"]==200
    assert row["dimensions"]["width"]["literal_source"]["view_id"]=="front"
    assert row["dimensions"]["width"]["source_quote"]=="עומק 20 ס״מ"


@pytest.mark.parametrize('coordinate,valid',[(-1,False),(0,True),(999,True),(1000,True),(1001,False)])
def test_dimension_text_wire_bounds_match_the_binder(coordinate,valid):
    from jsonschema import validate,ValidationError
    spec=schema()['properties']['components']['items']['anyOf'][0]['properties']['surfaces']['items']['properties']['dimension_notes']['items']
    value=note(bbox_crop_1000=[coordinate,150,400,200])
    if valid:
        validate(value,spec)
    else:
        with pytest.raises(ValidationError):validate(value,spec)


def test_top_contour_map_is_present_even_when_caption_closeups_exist(monkeypatch):
    from io import BytesIO
    from PIL import Image
    from tools.estimation_document_components import resolve
    from tools import probe_estimation_v7_4_visual_front as visual
    image=Image.new('RGB',(1000,1000),'white');buffer=BytesIO();image.save(buffer,format='PNG');png=buffer.getvalue()
    view={**physical_views()['front'],'candidates':[{'id':'C01','bbox':[100,100,900,300],
        'polygon':[(100,100),(900,100),(900,300),(100,300)],'area':160000}]}
    finding={'role':'fixed_open_shelf','kind':'front','source':{**observed()['a']['source'],'source_text':'Open shelf'}}
    inventory={'objects':{'one':{'source_review_findings':[finding]}},
        'sheets':[{'views':[{'id':'front','type':'Top view'}]}]}
    original=visual.contour_map;drawn=[]
    def draw(image,contours):
        drawn.extend(c['id'] for c in contours)
        return original(image,contours)
    monkeypatch.setattr(visual,'contour_map',draw)
    def invoke(stage,request,validate):
        content=request['messages'][0]['content']
        assert any('closed and periodic hidden contour IDs' in c.get('text','') for c in content)
        assert sum(c.get('type')=='image' for c in content)==2
        return validate({'components':[]})
    resolve(invoke,[],{'understanding':{},'islands':{'front':'Top view'}},inventory,{'front':view},
        {'front':[{'type':'text','text':'clean'},visual.image_block(png)]},
        {'objects':{'one':{'printed_dimensions':{}}}},
        lambda system,content,**kw:{'output_config':{},'messages':[{'content':content}]},lambda obj:obj,
        captions={'front':(png,{})})
    assert drawn==['C01']


def test_dimension_details_keep_both_stock_bands_without_pen_weight_filter():
    from tools.estimation_document_components import dimension_detail_bands
    view={**physical_views()['front'],'projection':'Front elevation','candidates':[
        {'bbox':[100,200,900,220]},{'bbox':[100,205,500,220]},{'bbox':[100,600,900,640]},
        {'bbox':[100,200,120,800]}]}
    before=deepcopy(view)
    assert dimension_detail_bands(view)==[[0,160,1000,261],[0,560,1000,681]]
    assert view==before
    assert dimension_detail_bands({**view,'projection':'Axonometric view'})==[]


def test_source_dimension_strip_is_encoded_as_an_actual_png():
    from base64 import b64decode
    from io import BytesIO
    from PIL import Image
    from tools.estimation_document_components import resolve
    from tools.probe_estimation_v7_4_visual_front import image_block
    image=Image.new('RGB',(1000,1000),'white');buffer=BytesIO();image.save(buffer,format='PNG')
    view={**physical_views()['front'],'candidates':[{'id':'C01','bbox':[100,400,900,420],
        'polygon':[(100,400),(900,400),(900,420),(100,420)],'area':16000}]}
    finding={'role':'fixed_open_shelf','source':observed()['a']['source']}
    inventory={'objects':{'one':{'source_review_findings':[finding]}},
        'sheets':[{'views':[{'id':'front','type':'Front elevation'}]}]}
    def invoke(stage,request,validate):
        content=request['messages'][0]['content']
        assert any('enlarged native thin-edge' in c.get('text','') for c in content)
        images=[c for c in content if c.get('type')=='image']
        assert len(images)==2
        for item in images:
            with Image.open(BytesIO(b64decode(item['source']['data']))) as decoded:
                assert decoded.format=='PNG'
        return validate({'components':[]})
    resolve(invoke,[],{'understanding':{},'islands':{'front':'Front elevation'}},inventory,{'front':view},
        {'front':[{'type':'text','text':'clean'},image_block(buffer.getvalue())]},
        {'objects':{'one':{'printed_dimensions':{}}}},
        lambda system,content,**kw:{'output_config':{},'messages':[{'content':content}]},lambda obj:obj)


@pytest.mark.parametrize("change",[
    {"number":30},{"quote":"20"},{"quote":"בוצ׳ר"},{"source_ref":"image:foreign"},
    {"bbox_crop_1000":[100,100,100,100]},{"bbox_crop_1000":[-1,0,10,10]},
    {"axis":"thickness"}, {"source_ref":"imaginary OCR ref"},
])
def test_unproven_dimensions_remain_unknown_without_erasing_valid_component(change):
    result=bind({"components":[group([note(**change)])]},observed(),{"one":{}})
    assert len(result["components"])==1 and result["components"][0]["surfaces"][0]["dimensions"]=={}
    assert result["audit"]["rejected"]


def test_bad_component_identity_cannot_create_an_unobserved_part():
    result=bind({"components":[{**group(),"surfaces":[{"observation_ids":[],"dimension_notes":[]}]}]},observed(),{"one":{}})
    assert result["components"]==[] and result["audit"]["rejected"]


def test_component_cannot_claim_another_objects_observation_or_reuse_it():
    duplicate=bind({"components":[group(),group()]},observed(),{"one":{}})
    assert not duplicate['components'] and duplicate['audit']['rejected']
    foreign=bind({"components":[{**group(),"object_id":"two"}]},observed(),{"one":{},"two":{}})
    assert not foreign['components'] and foreign['audit']['rejected']


@pytest.mark.parametrize("n",[MAX_COMPONENTS-1,MAX_COMPONENTS])
def test_component_limit_below_and_exact(n):
    obs={f"a{i}":{**observed()["a"],"id":f"a{i}"} for i in range(n)}
    raw={"components":[{**group(),"surfaces":[{"observation_ids":[f"a{i}"],"dimension_notes":[]}]} for i in range(n)]}
    assert len(bind(raw,obs,{"one":{}})["components"])==n
    assert schema()["properties"]["components"]["maxItems"]==MAX_COMPONENTS


def test_component_limit_over_rejects_instead_of_truncating():
    with pytest.raises(ValueError):bind({"components":[group()]*(MAX_COMPONENTS+1)},observed(),{"one":{}})


def test_existing_dimensioned_worktop_is_protected_from_extra_source_recipe():
    dim=lambda n:{"mm":n,"basis":"source_evidence","refs":[]}
    existing={"role":"shared_worktop","quantity":1,"dimensions":{"length":dim(1900),"width":dim(460),"thickness":dim(30)}}
    parts={"objects":{"one":{"blocks":[],"shared_parts":[{"id":"worktop","role":"worktop","parts":[deepcopy(existing)]}]}}}
    inventory={"objects":{"one":{"items":[],"source_review_findings":[]}}}
    binding=bind({"components":[{**group(),"role":"worktop"}]},observed(),{"one":{}})
    compile_components(parts,inventory,{"islands":{"front":"Front elevation"}},
        {"front":{"view_id":"front","width":1000,"height":1000,"bbox_normalized":[0,0,1,1]}},
        {"objects":{"one":{"printed_dimensions":{"front":[]}}}},binding)
    assert parts["objects"]["one"]["shared_parts"][0]["parts"]==[existing]
    assert len(parts["objects"]["one"]["shared_parts"])==1



def test_front_note_can_bind_a_plan_surface_of_the_same_object():
    obs=observed();obs['p']={"id":"p","object_id":"one","role":"native_footprint_candidate", "source":{"view_id":"plan","bbox_normalized":[0,0,1,1],"page":1}}
    raw={"components":[{"object_id":"one","role":"worktop","surfaces":[{"observation_ids":["p"],"dimension_notes":[note()]}]}]}
    result=bind(raw,obs,{"one":{}})
    assert result['components'][0]['surfaces'][0]['dimensions']['width']['mm']==200


def test_dimension_anchor_must_span_its_physical_plan_not_the_neighboring_overall_depth():
    view={'view_id':'front','object_id':'one','projection':'Top view','page':1,'width':1000,'height':1000,
          'bbox_normalized':[0,0,1,1], 'candidates':[{'id':'slab','polygon':[(100,100),(900,100),(900,300),(100,300)],
                                                     'bbox':[100,100,900,300]}]}
    anchor={'object_id':'one','view_id':'front','axis':'y','bounds':[100,800],'label':'700',
            'value_mm':700,'source_id':'overall'}
    g=physical_group('worktop',[100,100,900,300])
    g['surfaces'][0]['physical_source']['candidate_ids']=['slab']
    g['surfaces'][0]['plan_source']={'view_id':'front','candidate_ids':['slab'],'polygon_crop_1000':[]}
    g['surfaces'][0]['dimension_notes']=[note(source_ref='dimension:overall',quote='700',number=700,unit='mm',bbox_crop_1000=None)]
    r=bind({'components':[g]},observed(),{'one':{}},{'overall':anchor},{'front':view})
    assert not r['components'] and 'conflicts with selected Top view contour' in r['audit']['rejected'][0]['reason']
    anchor.update(bounds=[100,300],label='200',value_mm=200)
    g['surfaces'][0]['dimension_notes'][0].update(quote='200',number=200)
    r=bind({'components':[g]},observed(),{'one':{}},{'overall':anchor},{'front':view})
    assert r['components'][0]['surfaces'][0]['dimensions']['width']['mm']==200


def test_native_edge_and_separate_overlapping_plan_reach_the_shelf_part():
    front={**physical_views()['front'], 'projection':'Front elevation', 'candidates':[
        {'id':'edge','bbox':[100,400,900,420],'polygon':[(100,400),(900,400),(900,420),(100,420)]}]}
    plan={**deepcopy(front),'view_id':'plan','projection':'Top view','candidates':[
        {'id':'plane','bbox':[100,100,900,300],'polygon':[(100,100),(900,100),(900,300),(100,300)]}]}
    g=measured_group([10,10,50,50])
    g['surfaces'][0]['physical_source'].update(candidate_ids=['edge'],bbox_crop_1000=None)
    g['surfaces'][0]['plan_source']={'view_id':'plan','candidate_ids':['plane'],'polygon_crop_1000':[]}
    b=bind({'components':[g]},observed(),{'one':{}},views={'front':front,'plan':plan})
    surface=b['components'][0]['surfaces'][0]
    assert surface['observations'][0]['source']['physical_source']['bbox_crop_1000']==[100,400,900,420]
    assert surface['plan_source']['view_id']=='plan'
    parts={'objects':{'one':{'blocks':[],'shared_parts':[]}}}
    compile_components(parts,{'objects':{'one':{'items':[],'source_review_findings':[]}}},
        {'islands':{'front':'Front elevation','plan':'Top view'}},{'front':front,'plan':plan},
        {'objects':{'one':{'printed_dimensions':{}}}},b)
    shelf=parts['objects']['one']['shared_parts'][0]['parts'][0]
    assert shelf['quantity']==1 and shelf['shelf_outline']['view_id']=='plan'
    assert shelf['shelf_outline']['area_m2']==pytest.approx(.38)


@pytest.mark.parametrize('height,accepted',[(20,True),(80,False)])
def test_bare_graphical_thickness_needs_matching_native_edge_and_independent_view_units(height,accepted):
    view={**physical_views()['front'],'projection':'Front elevation','candidates':[
        {'id':'edge','bbox':[100,400,900,400+height],
         'polygon':[(100,400),(900,400),(900,400+height),(100,400+height)]}]}
    anchors={str(i):{'object_id':'one','view_id':'front','axis':'x','bounds':[100,end],
                     'value_mm':end-100,'source_id':str(i),'label':str((end-100)/10),'unit_basis':'cm'}
             for i,end in enumerate((900,500))}
    g=physical_group('fixed_open_shelf',[0,0,10,10])
    g['surfaces'][0]['physical_source'].update(candidate_ids=['edge'],bbox_crop_1000=None)
    g['surfaces'][0]['dimension_notes']=[note(axis='thickness',quote='2',number=2,unit='cm')]
    r=bind({'components':[g]},observed(),{'one':{}},anchors,{'front':view})
    if accepted:
        thickness=r['components'][0]['surfaces'][0]['dimensions']['thickness']
        assert thickness['mm']==20 and thickness['native_edge_thickness_proof']['candidate_ids']==['edge']
        assert thickness['source_quote']=='2'
    else:
        assert not r['components'] and 'Graphical thickness conflicts' in r['audit']['rejected'][0]['reason']


def test_wire_plan_variants_cannot_request_both_a_native_shape_and_a_second_polygon():
    variants=schema()['properties']['components']['items']['anyOf'][0]['properties']['surfaces']['items']['properties']['plan_source']['anyOf']
    native,traced,unknown=variants
    assert set(native['required'])=={'view_id','candidate_ids'} and native['additionalProperties'] is False
    assert set(traced['required'])=={'view_id','polygon_crop_1000'} and traced['additionalProperties'] is False
    assert unknown=={'type':'null'}


@pytest.mark.parametrize('role',['fixed_open_shelf','worktop','mirror','lighting','material_callout'])
def test_first_caption_reader_keeps_native_annotation_for_every_physical_role(role):
    from tools.estimation_v9_source_review import read_front_components
    view={'view_id':'view','page':1,'object_id':'one','bbox_normalized':[0,0,1,1]}
    tips=[{'xy_px':[400,200],'root_px':[700,100],'contours':['target']}]
    raw={'reviewed_view_ids':['view'],'findings':[{'view_id':'view','role':role,'scope':'standalone',
        'bbox':[100,100,900,200],'evidence':'A printed caption identifies this target',
        'source_text':'caption','callout_bbox':[500,20,900,100],'annotation_id':'A01'}]}
    result=read_front_components(lambda stage,request,validate:validate(raw),{'view':view},{'view':[]},
        lambda *a,**k:{'output_config':{}},lambda value:value,
        captions={'view':(b'caption',{'A01':{'tips':tips}})},image_block=lambda value:{'type':'image'})
    assert result[0]['source']['annotation_id']=='A01' and result[0]['source']['tips']==tips


def test_bound_named_caption_target_overrides_a_downstream_guessed_carrier():
    view={**physical_views()['front'],'projection':'Front elevation','candidates':[
        {'id':'correct','bbox':[100,400,900,420],'polygon':[(100,400),(900,400),(900,420),(100,420)]},
        {'id':'wrong','bbox':[100,100,900,300],'polygon':[(100,100),(900,100),(900,300),(100,300)]}],
        'arrows':[{'root':[500,350],'tips':[{'xy':[500,410],'hits':['correct'],'binding_basis':'interior'}]}]}
    obs=observed();obs['a'].update(named_carrier=True,evidence_kind='front')
    obs['a']['source'].update(annotation_id='A01',source_text='Open shelf',tips=[{'xy_px':[500,410],'contours':['correct']}])
    g=physical_group('fixed_open_shelf',[100,100,900,300]);g['surfaces'][0]['physical_source']['candidate_ids']=['wrong']
    result=bind({'components':[g]},obs,{'one':{}},views={'front':view})
    source=result['components'][0]['surfaces'][0]['observations'][0]['source']
    assert source['physical_source']['candidate_ids']==['correct']
    assert source['native_caption_link']['leader_id']=='front:A01'
    assert source['physical_source']['bbox_crop_1000']==[100,400,900,420]


def test_correction_keeps_locked_caption_target_and_its_visual_highlight():
    from io import BytesIO
    from PIL import Image
    from tools.estimation_document_components import resolve
    from tools.probe_estimation_v7_4_visual_front import image_block
    image=Image.new('RGB',(1000,1000),'white');buf=BytesIO();image.save(buf,format='PNG');png=buf.getvalue()
    tips=[{'xy_px':[500,410],'contours':['C01']}]
    view={**physical_views()['front'],'candidates':[{'id':'C01','bbox':[100,400,900,420],
        'polygon':[(100,400),(900,400),(900,420),(100,420)],'area':16000}],
        'arrows':[{'root':[500,350],'tips':[{'xy':[500,410],'hits':['C01']}]}]}
    finding={'role':'fixed_open_shelf','kind':'front','source':{**observed()['a']['source'],
        'source_text':'Open shelf','annotation_id':'A01','tips':tips}}
    inventory={'objects':{'one':{'source_review_findings':[finding]}},
        'sheets':[{'views':[{'id':'front','type':'Axonometric view'}]}]}
    calls=[]
    def invoke(stage,request,validate):
        content=request['messages'][0]['content'];context=content[0];calls.append(stage)
        assert context['locked_caption_targets'][0]['tips']==tips
        assert any('filled orange' in item.get('text','') for item in content)
        if 'correction' in stage:return validate({'repairs':[]})
        ident=next(i for i,o in context['observations'].items() if o['role']=='fixed_open_shelf')
        return validate({'components':[{'object_id':'one','role':'fixed_open_shelf','surfaces':[{
            'observation_ids':[ident],'physical_source':{'view_id':'front','leader_id':'front:A01',
                'tip_index':0,'candidate_ids':[],'bbox_crop_1000':None},'plan_source':None,'dimension_notes':[]}]}]})
    result=resolve(invoke,[],{'understanding':{},'islands':{'front':'Axonometric view'}},inventory,{'front':view},
        {'front':[{'type':'text','text':'clean'},image_block(png)]},
        {'objects':{'one':{'printed_dimensions':{}}}},
        lambda system,content,**kw:{'output_config':{},'messages':[{'content':content}]},lambda obj:obj,
        captions={'front':(png,{})})
    assert len(calls)==2 and result['audit']['remaining_issues']


def test_a_real_dimension_on_another_elevation_is_not_a_bound_perspective_shelf_dimension():
    front={**physical_views()['front'],'projection':'Axonometric view','candidates':[
        {'id':'plane','bbox':[100,400,900,420],'polygon':[(100,400),(900,400),(900,420),(100,420)]}],
        'arrows':[{'root':[500,350],'tips':[{'xy':[500,410],'hits':['plane'],'binding_basis':'interior'}]}]}
    elevation={**physical_views()['front'],'view_id':'other','projection':'Front elevation'}
    obs=observed();obs['a'].update(named_carrier=True,evidence_kind='front')
    obs['a']['source'].update(annotation_id='A01',source_text='Open shelf',tips=[{'xy_px':[500,410]}])
    obs['other']={'id':'other','object_id':'one','role':'linked_view_context','source':{'view_id':'other'}}
    anchors={'x':{'source_id':'x','object_id':'one','view_id':'other','axis':'x','bounds':[100,900],
                  'label':'1188','value_mm':1188}}
    g=physical_group('fixed_open_shelf',[100,400,900,420])
    g['surfaces'][0]['dimension_notes']=[note(axis='length',source_ref='dimension:x',quote='1188',number=1188,unit='mm',bbox_crop_1000=None)]
    r=bind({'components':[g]},obs,{'one':{}},anchors,{'front':front,'other':elevation})
    surface=r['components'][0]['surfaces'][0]
    assert 'length' not in surface['dimensions']
    assert surface['unbound_dimension_readings']['length']['mm']==1188
    assert any(x['reason']=='dimension_carrier_unresolved' for x in r['audit']['rejected'])


@pytest.mark.parametrize('count',[15,16])
def test_surface_limit_below_and_exact(count):
    obs={f'a{i}':{**observed()['a'],'id':f'a{i}'} for i in range(count)}
    surfaces=[{'observation_ids':[f'a{i}'],'dimension_notes':[]} for i in range(count)]
    result=bind({'components':[{'object_id':'one','role':'worktop','surfaces':surfaces}]},obs,{'one':{}})
    assert len(result['components'][0]['surfaces'])==count


def test_surface_limit_over_rejects_without_choosing_one_depth():
    result=bind({'components':[{'object_id':'one','role':'worktop','surfaces':[{'observation_ids':['a'],'dimension_notes':[]}]*17}]},observed(),{'one':{}})
    assert not result['components'] and result['audit']['rejected']


def test_compound_worktop_preserves_different_depths_and_one_owner():
    obs={'a':{**observed()['a'],'role':'worktop'},'b':{**observed()['a'],'id':'b','role':'worktop','source':{**observed()['a']['source'],'bbox_normalized':[.6,.2,1,.22]}}}
    raw={'components':[{'object_id':'one','role':'worktop','surfaces':[
        {'observation_ids':['a'],'dimension_notes':[note(number=46,quote='עומק 46 ס״מ')]},
        {'observation_ids':['b'],'dimension_notes':[note(number=36,quote='עומק 36 ס״מ')]}]}]}
    result=bind(raw,obs,{'one':{}})
    assert len(result['components'])==1
    assert [s['dimensions']['width']['mm'] for s in result['components'][0]['surfaces']]==[460,360]



def test_invalid_extra_light_does_not_erase_a_valid_shelf():
    valid=group([note()])
    wrong={**group(),"role":"led_strip_run"}
    for rows in ([valid,wrong],[wrong,valid]):
        result=bind({"components":rows},observed(),{"one":{}})
        assert len(result['components'])==1
        assert result['components'][0]['role']=='fixed_open_shelf'
        assert result['audit']['rejected']


@pytest.mark.parametrize("polarity,scope,expected_calls", [
    ("excluded", "all_matching_parts", 0),
    ("alternative", "all_matching_parts", 0),
    ("uncertain", "all_matching_parts", 0),
    ("required", "unresolved", 0),
    ("required", "all_matching_parts", 2),
])
def test_only_required_scoped_source_requirements_trigger_component_binding(polarity,scope,expected_calls):
    from tools.estimation_document_components import resolve
    calls=[]
    def invoke(stage,request,validate):
        calls.append(stage)
        return validate({"components":[]})
    finding={"role":"fixed_open_shelf", "source":observed()["a"]["source"]}
    inventory={"objects":{"one":{"source_review_findings":[finding]}},
               "sheets":[{"views":[{"id":"front","type":"Front elevation"}]}]}
    analyze={"understanding":{"one":{"source_requirements":[{
        "kind":"material","roles":["fixed_open_shelf"],"polarity":polarity,"scope":scope}]}},
        "islands":{"front":"Front elevation"}}
    result=resolve(invoke,[],analyze,inventory,{"front":{"object_id":"one"}},
        {"front":[]},{"objects":{"one":{"printed_dimensions":{}}}},
        lambda *a,**k:{"output_config":{}},lambda value:value)
    assert len(calls)==expected_calls
    assert result["components"]==[]


def physical_group(role, box):
    row=group();row["role"]=role
    row["surfaces"][0]["physical_source"]={"view_id":"front","bbox_crop_1000":box}
    return row


def physical_views():
    return {"front":{"view_id":"front","object_id":"one","page":1,"width":1000,"height":1000,"bbox_normalized":[.1,.1,.9,.9]}}


def test_shared_context_can_support_distinct_physical_shelf_and_worktop():
    result=bind({"components":[physical_group("fixed_open_shelf",[100,100,900,120]),
                               physical_group("worktop",[100,400,900,420])]},
                observed(),{"one":{}},views=physical_views())
    assert len(result["components"])==2 and not result["audit"]["rejected"]
    assert result["audit"]["represented"]==1
    owners=[c["surfaces"][0]["observations"][0]["id"] for c in result["components"]]
    assert len(set(owners))==2
    assert all(c["surfaces"][0]["supporting_observations"][0]["id"]=="a" for c in result["components"])


@pytest.mark.parametrize("box",[[100,100,900,120],[101,101,899,121]])
def test_shared_or_overlapping_primary_regions_cannot_create_two_material_components(box):
    result=bind({"components":[physical_group("fixed_open_shelf",[100,100,900,120]),
                               physical_group("worktop",box)]},observed(),{"one":{}},views=physical_views())
    assert not result["components"] and result["audit"]["rejected"]


def test_duplicate_surface_inside_one_component_cannot_double_area():
    g=physical_group("worktop",[100,400,900,420]);g["surfaces"]*=2
    result=bind({"components":[g]},observed(),{"one":{}},views=physical_views())
    assert not result["components"]


@pytest.mark.parametrize("view",["foreign",[],None])
def test_physical_source_requires_owned_view(view):
    g=physical_group("fixed_open_shelf",[100,100,900,120]);g["surfaces"][0]["physical_source"]["view_id"]=view
    assert not bind({"components":[g]},observed(),{"one":{}},views=physical_views())["components"]


@pytest.mark.parametrize("units,expected",[(["cm","cm"],200),(["cm"],None),(["cm","mm"],None)])
def test_bare_image_number_requires_same_view_unit_consensus(units,expected):
    anchors={str(i):{"object_id":"one","view_id":"front","unit_basis":u,"source_id":str(i),"value_mm":1000}
             for i,u in enumerate(units)}
    r=bind({"components":[group([note(quote="20")])]},observed(),{"one":{}},anchors)
    size=r["components"][0]["surfaces"][0]["dimensions"].get("width",{}).get("mm")
    assert size==expected
    if expected:assert r["components"][0]["surfaces"][0]["dimensions"]["width"]["unit_basis"]=="source_view_dimension_consensus"


def test_other_view_unit_consensus_cannot_calibrate_image_number():
    anchors={str(i):{"object_id":"one","view_id":"other","unit_basis":"cm","source_id":str(i),"value_mm":1000} for i in range(2)}
    r=bind({"components":[group([note(quote="20")])]},observed(),{"one":{}},anchors)
    assert not r["components"][0]["surfaces"][0]["dimensions"]


def resolver_case(invoke, *, findings=True):
    from tools.estimation_document_components import resolve
    inventory={"objects":{"one":{"source_review_findings":([{"role":"fixed_open_shelf","source":observed()["a"]["source"]}] if findings else [])}},
               "sheets":[{"views":[{"id":"front","type":"Front elevation"}]}]}
    analyze={"understanding":{"one":{"source_requirements":[{"kind":"material","roles":["fixed_open_shelf"],"polarity":"required","scope":"all_matching_parts"}]}},"islands":{"front":"Front elevation"}}
    from tools.estimation_document_components import candidates
    obs=candidates(inventory,physical_views())
    def actual_invoke(stage,request,validate):
        def with_source_id(raw):
            raw=deepcopy(raw)
            components = raw.get('components', [component for row in raw.get('repairs', []) for component in row['components']])
            for component in components:
                for surface in component['surfaces']:
                    surface['observation_ids']=[next(iter(obs)) if value=='a' else value for value in surface['observation_ids']]
            if stage.endswith('-correction') and 'repairs' not in raw:
                # Keep the original regression fixtures, adapting only their
                # transport to the now-targeted corrective response contract.
                context = request['messages'][0]['content'][0]
                targets = context['repair_targets']
                raw = {'repairs': [{'target_id': next(iter(targets)), 'components': components}]}
            return validate(raw)
        return invoke(stage,request,with_source_id)
    return resolve(actual_invoke,[],analyze,inventory,physical_views(),{"front":[]},
        {"objects":{"one":{"printed_dimensions":{}}}},
        lambda system,content,**kw:{"output_config":{},"messages":[{"content":content}]},lambda x:x)


def measured_group(box):
    g=physical_group("fixed_open_shelf",box)
    g["surfaces"][0]["dimension_notes"]=[note(),note(axis="length",quote="190 cm",number=190)]
    return g


def test_geometry_repair_cannot_lose_a_valid_axis_because_its_repeated_ocr_ref_is_bad():
    initial=measured_group([100,300,900,320])
    initial['surfaces'][0]['dimension_notes']=[n for n in initial['surfaces'][0]['dimension_notes'] if n['axis']=='length']
    calls=[]
    def invoke(stage,request,validate):
        calls.append(stage)
        if len(calls)==1:
            return validate({'components':[initial]})
        changed=measured_group([100,300,900,320])
        for n in changed['surfaces'][0]['dimension_notes']:
            if n['axis']=='length':n['source_ref']='wrong-ocr-ref'
        return validate({'components':[changed]})
    result=resolver_case(invoke)
    assert len(calls)==2 and len(result['components'])==1
    dims=result['components'][0]['surfaces'][0]['dimensions']
    assert dims['length']['mm']==1900 and dims['width']['mm']==200
    assert dims['length']['refs'][0].startswith('image-literal:front:')
    assert not result['audit']['remaining_issues'] and result['audit']['retained_source_readings']


def test_bounded_correction_keeps_each_measured_shelf_even_if_same_role():
    calls=[];good=measured_group([100,100,900,120]);other=physical_group("fixed_open_shelf",[100,300,900,320])
    def invoke(stage,request,validate):
        calls.append(stage)
        if len(calls)==1:return validate({"components":[good,other]})
        return validate({"components":[measured_group([100,300,900,320])]})
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r["components"])==2
    assert not r["audit"]["remaining_issues"]


def test_failed_correction_does_not_erase_measured_sibling_or_retry_forever():
    calls=[];good=measured_group([100,100,900,120]);other=physical_group("fixed_open_shelf",[100,300,900,320])
    def invoke(stage,request,validate):
        calls.append(stage)
        if len(calls)==1:return validate({"components":[good,other]})
        raise TimeoutError("bounded test failure")
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r["components"])==2
    assert r["audit"]["remaining_issues"] and r["audit"]["correction_error"]


def test_repair_packet_edits_only_unresolved_target_and_keeps_frozen_repeat_out_of_quantities():
    good = measured_group([100,100,900,120])
    pending = physical_group('fixed_open_shelf', [100,300,900,320])
    calls = []
    def invoke(stage, request, validate):
        calls.append(stage)
        if len(calls) == 1:
            refs = request['output_config']['format']['schema']['$defs']['dimension_note']['properties']['source_ref']['enum']
            assert refs == ['image:front']
            return validate({'components': [good, pending]})
        context = request['messages'][0]['content'][0]
        assert len(context['repair_targets']) == 1 and len(context['frozen_components']) == 1
        ident, target = next(iter(context['repair_targets'].items()))
        assert target['previous_component']['surfaces'][0]['physical_source'] == pending['surfaces'][0]['physical_source']
        assert 'previous_components' not in context and 'protected_components' not in context
        changed_frozen = measured_group([105,100,895,122])
        return validate({'repairs': [{'target_id': ident, 'components': [changed_frozen, measured_group([100,300,900,320])]}]})
    result = resolver_case(invoke)
    assert len(calls) == 2 and len(result['components']) == 2
    assert len(result['audit']['ignored_frozen_repetitions']) == 1
    assert len(result['audit']['repaired_target_ids']) == 1 and not result['audit']['remaining_issues']
    first = result['components'][0]['surfaces'][0]
    assert first['observations'][0]['source']['physical_source'] == good['surfaces'][0]['physical_source']


def test_bad_repair_target_cannot_cancel_an_independent_valid_repair():
    pending = [physical_group('fixed_open_shelf', [100,y,900,y+20]) for y in (100,300)]
    def invoke(stage, request, validate):
        if not stage.endswith('-correction'):
            return validate({'components': pending})
        context = request['messages'][0]['content'][0]
        repairs = []
        for ident, target in context['repair_targets'].items():
            box = target['previous_component']['surfaces'][0]['physical_source']['bbox_crop_1000']
            component = measured_group(box)
            if box[1] == 100:
                component['object_id'] = 'foreign'
            repairs.append({'target_id': ident, 'components': [component]})
        return validate({'repairs': list(reversed(repairs))})
    result = resolver_case(invoke)
    assert len(result['components']) == 2 and len(result['audit']['repaired_target_ids']) == 1
    assert result['audit']['repair_rejections'] and result['audit']['remaining_issues']
    sizes = [component['surfaces'][0]['dimensions'] for component in result['components']]
    assert sum(bool(size.get('width')) for size in sizes) == 1


def test_conflicting_shelf_depth_repair_gets_the_actual_error_and_preserves_worktop():
    shelf = physical_group('fixed_open_shelf', [100,100,900,120])
    shelf['surfaces'][0]['dimension_notes'] = [note(), note(quote='46 cm', number=46)]
    worktop = measured_group([100,500,900,520])
    worktop['role'] = 'worktop'
    def invoke(stage, request, validate):
        if not stage.endswith('-correction'):
            return validate({'components': [shelf, worktop]})
        packet = request['messages'][0]['content'][0]
        ident, target = next(iter(packet['repair_targets'].items()))
        assert target['role'] == 'fixed_open_shelf'
        assert {'reason': 'conflicting_axis_values', 'axis': 'width', 'values_mm': [200,460]} in target['diagnostics']
        assert len(packet['frozen_components']) == 1 and packet['frozen_components'][0]['role'] == 'worktop'
        fixed = measured_group([100,100,900,120])
        notes = fixed['surfaces'][0]['dimension_notes']
        fixed['surfaces'][0]['dimension_notes'] = {axis: next(({k:v for k,v in row.items() if k != 'axis'}
            for row in notes if row['axis'] == axis), None) for axis in ('length','width','thickness')}
        return validate({'repairs': [{'target_id': ident, 'components': [fixed]}]})
    result = resolver_case(invoke)
    assert {row['role'] for row in result['components']} == {'worktop','fixed_open_shelf'}
    assert not result['audit']['remaining_issues']
    assert next(row for row in result['components'] if row['role'] == 'fixed_open_shelf')['surfaces'][0]['dimensions']['width']['mm'] == 200


def test_axis_slot_normalizer_preserves_historical_notes_and_forbids_unknown_axes():
    from tools.estimation_document_components import normalize_component_notes
    old = {'components': [group([note()])]}
    assert normalize_component_notes(old) == old
    wire = deepcopy(old)
    wire['components'][0]['surfaces'][0]['dimension_notes'] = {
        'length': None, 'width': {k:v for k,v in note().items() if k != 'axis'}, 'thickness': None}
    assert normalize_component_notes(wire) == old
    assert isinstance(wire['components'][0]['surfaces'][0]['dimension_notes'], dict)
    for bad in ({'width': None}, {'length': None, 'width': None, 'radius': None}):
        wire['components'][0]['surfaces'][0]['dimension_notes'] = bad
        with pytest.raises(ValueError):
            normalize_component_notes(wire)


def test_repair_retains_known_measurement_when_model_only_supplies_the_missing_axis():
    pending = physical_group('fixed_open_shelf', [100,300,900,320])
    pending['surfaces'][0]['dimension_notes'] = [note(axis='length', quote='190 cm', number=190)]
    def invoke(stage, request, validate):
        if not stage.endswith('-correction'):
            return validate({'components': [pending]})
        ident = next(iter(request['messages'][0]['content'][0]['repair_targets']))
        repaired = physical_group('fixed_open_shelf', [100,300,900,320])
        repaired['surfaces'][0]['dimension_notes'] = [note()]
        return validate({'repairs': [{'target_id': ident, 'components': [repaired]}]})
    result = resolver_case(invoke)
    assert not result['audit']['remaining_issues']
    sizes = result['components'][0]['surfaces'][0]['dimensions']
    assert sizes['length']['mm'] == 1900 and sizes['width']['mm'] == 200


@pytest.mark.parametrize('kind', ['unchanged', 'contradict_known_axis', 'foreign_target'])
def test_nonprogressing_or_foreign_repair_retains_prior_evidence_without_another_retry(kind):
    pending = physical_group('fixed_open_shelf', [100,300,900,320])
    pending['surfaces'][0]['dimension_notes'] = [note(axis='length', quote='190 cm', number=190)]
    calls = []
    def invoke(stage, request, validate):
        calls.append(stage)
        if len(calls) == 1:
            return validate({'components': [pending]})
        ident = next(iter(request['messages'][0]['content'][0]['repair_targets']))
        group = deepcopy(pending)
        if kind == 'contradict_known_axis':
            group['surfaces'][0]['dimension_notes'] = [note(axis='length', quote='200 cm', number=200), note()]
        return validate({'repairs': [{'target_id': 'foreign' if kind == 'foreign_target' else ident, 'components': [group]}]})
    result = resolver_case(invoke)
    assert len(calls) == 2 and len(result['components']) == 1
    assert result['components'][0]['surfaces'][0]['dimensions']['length']['mm'] == 1900
    assert result['audit']['repair_rejections'] and not result['audit']['repaired_target_ids']


def test_missing_observations_still_preserve_required_shelf_completeness():
    def forbidden(*args):raise AssertionError("No owned image observations to bind")
    r=resolver_case(forbidden,findings=False)
    assert r["audit"]["required_roles_by_object"]=={"one":["fixed_open_shelf"]}


def test_corrective_crop_adjustment_replaces_unresolved_owner_without_appending_old_one():
    calls=[];initial=physical_group("fixed_open_shelf",[100,300,900,320])
    def invoke(stage,request,validate):
        calls.append(stage)
        return validate({"components":[initial if len(calls)==1 else measured_group([100,300,900,325])]})
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r["components"])==1
    assert not r["audit"]["remaining_issues"] and not r["audit"]["rejected"]


@pytest.mark.parametrize("value,unit,expected",[(20,"cm",200),(200,"mm",200),(.2,"m",200),
                                               (20,"mm",None),(200,"cm",None),(30,"cm",None)])
def test_source_literal_accepts_only_mathematically_equivalent_unit_pairs(value,unit,expected):
    r=bind({"components":[group([note(number=value,unit=unit)])]},observed(),{"one":{}})
    d=r["components"][0]["surfaces"][0]["dimensions"].get("width",{})
    assert d.get("mm")==expected
    if expected and unit!="cm":
        assert d["printed_measurement"]=={"number":20,"unit":"cm"}
        assert d["source_quote"]==note()["quote"]


def test_bare_number_conversion_still_requires_consistent_same_view_units():
    anchors={str(i):{"object_id":"one","view_id":"front","unit_basis":"cm","source_id":str(i),"value_mm":1000} for i in range(2)}
    raw={"components":[group([note(quote="20",number=200,unit="mm")])]}
    assert bind(raw,observed(),{"one":{}},anchors)["components"][0]["surfaces"][0]["dimensions"]["width"]["mm"]==200
    assert not bind(raw,observed(),{"one":{}})["components"][0]["surfaces"][0]["dimensions"]


def test_unique_bare_literal_and_same_view_units_override_incorrect_model_conversion():
    anchors={str(i):{'object_id':'one','view_id':'front','unit_basis':'cm','source_id':str(i),'value_mm':1000} for i in range(2)}
    raw={'components':[group([note(quote='111',number=1100,unit='mm')])]}
    width=bind(raw,observed(),{'one':{}},anchors)['components'][0]['surfaces'][0]['dimensions']['width']
    assert width['mm']==1110 and width['source_quote']=='111'
    assert width['discarded_model_normalization']=={'number':1100,'unit':'mm'}
    assert not bind(raw,observed(),{'one':{}})['components'][0]['surfaces'][0]['dimensions']


@pytest.mark.parametrize("quote,number,unit",[("length 1 m, depth 20 cm",20,"m"),("weight 20 kg",200,"mm")])
def test_unit_proof_cannot_mix_unrelated_numbers_and_units(quote,number,unit):
    anchors={str(i):{"object_id":"one","view_id":"front","unit_basis":"cm","source_id":str(i),"value_mm":1000} for i in range(2)}
    r=bind({"components":[group([note(quote=quote,number=number,unit=unit)])]},observed(),{"one":{}},anchors)
    assert not r["components"][0]["surfaces"][0]["dimensions"]


def test_shelf_surface_bound_matches_schema_binder_and_compiler():
    from tools.estimation_document_components import MAX_SHELF_SURFACES
    branches = schema()["properties"]["components"]["items"]["anyOf"]
    shelf_schema = next(x for x in branches if "fixed_open_shelf" in x["properties"]["role"]["enum"])
    assert shelf_schema["properties"]["surfaces"]["maxItems"] == MAX_SHELF_SURFACES == 1
    g = physical_group("fixed_open_shelf", [100,100,900,120])
    assert len(bind({"components":[g]}, observed(), {"one":{}}, views=physical_views())["components"]) == 1
    g["surfaces"].append({**deepcopy(g["surfaces"][0]), "physical_source":{"view_id":"front","bbox_crop_1000":[100,300,900,320]}})
    r = bind({"components":[g]}, observed(), {"one":{}}, views=physical_views())
    assert not r["components"] and "fixed_open_shelf" in r["audit"]["rejected"][0]["reason"]


def test_multiple_shelves_reach_parts_as_distinct_pieces_even_without_dimensions():
    groups = [physical_group("fixed_open_shelf", [100,y,900,y+20]) for y in [100,300,500]]
    binding = bind({"components":groups}, observed(), {"one":{}}, views=physical_views())
    parts = {"objects":{"one":{"blocks":[],"shared_parts":[]}}}
    inv = {"objects":{"one":{"items":[],"source_review_findings":[]}}}
    compile_components(parts, inv, {"islands":{"front":"Front elevation"}}, physical_views(),
                       {"objects":{"one":{"printed_dimensions":{}}}}, binding)
    shelves = [p for scope in parts["objects"]["one"]["shared_parts"] for p in scope["parts"]]
    assert len(shelves) == 3 and all(p["role"] == "fixed_open_shelf" and p["quantity"] == 1 for p in shelves)
    assert len({p["instance_ref"] for p in shelves}) == 3
    assert all(p["dimensions"]["width"]["mm"] is None for p in shelves)


def test_invalid_direct_compile_cannot_silently_drop_accepted_shelf():
    binding = bind({"components":[physical_group("fixed_open_shelf", [100,100,900,120])]},
                   observed(), {"one":{}}, views=physical_views())
    binding["components"][0]["surfaces"] *= 2  # Simulate an incompatible old/internal caller.
    with pytest.raises(ValueError, match="cannot be transferred"):
        compile_components({"objects":{"one":{"blocks":[],"shared_parts":[]}}},
            {"objects":{"one":{"items":[],"source_review_findings":[]}}},
            {"islands":{"front":"Front elevation"}}, physical_views(),
            {"objects":{"one":{"printed_dimensions":{}}}}, binding)


def test_top_discovery_supplies_front_view_without_fabricating_a_part_from_the_view():
    from tools.estimation_document_components import candidates
    views = physical_views()
    views["plan"] = {**deepcopy(views["front"]),"view_id":"plan"}
    finding = {"role":"worktop","source":{"view_id":"plan","bbox_normalized":[.2,.3,.8,.5],"page":1}}
    inv = {"objects":{"one":{"source_review_findings":[finding]}},
           "sheets":[{"views":[{"id":"front","type":"Front elevation"},{"id":"plan","type":"Top view"}]}]}
    obs = candidates(inv, views)
    assert "linked-view:front" in obs and "linked-view:plan" in obs
    raw = {"components":[{"object_id":"one","role":"fixed_open_shelf","surfaces":[
        {"observation_ids":["linked-view:front"],"dimension_notes":[]}]}]}
    assert not bind(raw, obs, {"one":{}}, views=views)["components"]
    raw["components"][0]["surfaces"][0]["physical_source"] = {"view_id":"front","bbox_crop_1000":[100,100,900,120]}
    assert len(bind(raw, obs, {"one":{}}, views=views)["components"]) == 1


def test_bad_multi_surface_shelf_uses_existing_single_corrective_pass():
    invalid = physical_group("fixed_open_shelf", [100,100,900,120])
    invalid["surfaces"].append({**deepcopy(invalid["surfaces"][0]),"physical_source":{"view_id":"front","bbox_crop_1000":[100,300,900,320]}})
    calls=[]
    def invoke(stage, request, validate):
        calls.append(stage)
        if len(calls)==1:return validate({"components":[invalid]})
        return validate({"components":[measured_group([100,100,900,120]),measured_group([100,300,900,320])]})
    r=resolver_case(invoke)
    assert len(calls)==2 and len(r["components"])==2 and not r["audit"]["remaining_issues"]


def test_horizontal_instruction_blocks_are_english_and_role_conditional():
    from tools.estimation_horizontal_instructions import horizontal_instructions
    assert "CONDITIONAL BLOCK: WORKTOP" in horizontal_instructions(worktop=True,shelf=False)
    assert "CONDITIONAL BLOCK: WALL" not in horizontal_instructions(worktop=True,shelf=False)
    assert horizontal_instructions(worktop=False,shelf=False)==""
    text=horizontal_instructions()
    assert not any("\u0590" <= c <= "\u05ff" or "\u0400" <= c <= "\u04ff" for c in text)
    assert "different" in text.lower() and "driver per shelf" in text and "worktop_cutouts" in text


def test_new_source_worktop_keeps_existing_opening_requirements():
    dim=lambda v:{"mm":v,"basis":"unresolved" if v is None else "construction_assumption","refs":[]}
    cuts=[{"id":"sink-1","view_id":"front","bbox_px":[100,100,120,120],"fixture_hint":"sink","surface":"main_worktop"}]
    old={"role":"shared_worktop","quantity":1,"dimensions":{"length":dim(None),"width":dim(None),"thickness":dim(30)},
         "worktop_cutouts":cuts,"kitchen_worktop":True}
    parts={"objects":{"one":{"blocks":[],"shared_parts":[{"id":"worktop","role":"worktop","parts":[old]}]}}}
    g=measured_group([100,400,900,420]);g['role']='worktop'
    binding=bind({'components':[g]},observed(),{'one':{}},views=physical_views())
    compile_components(parts,{'objects':{'one':{'items':[],'source_review_findings':[]}}},
        {'islands':{'front':'Front elevation'}},physical_views(),
        {'objects':{'one':{'printed_dimensions':{}}}},binding)
    result=parts['objects']['one']['shared_parts'][0]['parts']
    assert len(result)==1 and result[0]['worktop_cutouts']==cuts and result[0]['kitchen_worktop']
    assert result[0]['worktop_outline']['kitchen_worktop']


def test_zero_surface_shelf_is_rejected_instead_of_creating_a_lost_part():
    result=bind({'components':[{'object_id':'one','role':'fixed_open_shelf','surfaces':[]}]},observed(),{'one':{}})
    assert not result['components'] and result['audit']['rejected']


def test_redundant_rejected_note_does_not_reextract_an_already_measured_shelf():
    calls=[]
    good=measured_group([103,300,700,420])
    changed=physical_group('fixed_open_shelf',[113,270,620,410])
    def invoke(stage,request,validate):
        calls.append(stage)
        # An unproved extra note must not regenerate an already measured part.
        if len(calls)==1:
            raw=deepcopy(good)
            raw['surfaces'][0]['dimension_notes'].append(note(axis='thickness',quote='4',number=4))
            return validate({'components':[raw]})
        return validate({'components':[changed]})
    r=resolver_case(invoke)
    assert len(calls)==1 and len(r['components'])==1
    assert r['components'][0]['surfaces'][0]['dimensions']['length']['mm']==1900


def test_same_source_stack_keeps_distinct_elevation_planes_and_top_overlap_is_not_identity():
    views=physical_views();views['front']['projection']='Front elevation'
    a=physical_group('fixed_open_shelf',[100,100,900,120])
    b=physical_group('fixed_open_shelf',[100,300,900,320])
    assert len(bind({'components':[a,b]},observed(),{'one':{}},views=views)['components'])==2
    views['front']['projection']='Top view'
    from tools.estimation_document_components import _same_elevation_shelf_observation
    r=bind({'components':[a]},observed(),{'one':{}},views=views)
    assert not _same_elevation_shelf_observation(r['components'][0],r['components'][0])


def test_source_shelf_cannot_duplicate_an_already_typed_pull_out_shelf():
    views=physical_views();views['front']['candidates']=[{'id':'P1','bbox':[100,100,900,120]}]
    existing={'objects':{'one':{'blocks':[{'block_id':'B','parts':[{'role':'pull_out_shelf','quantity':1,'instance_ref':'front:P1'}]}]}}}
    before=deepcopy(existing)
    r=bind({'components':[physical_group('fixed_open_shelf',[100,100,900,120])]},
        observed(),{'one':{}},views=views,parts=existing)
    assert not r['components']
    assert r['audit']['retained_existing_parts'][0]['role']=='pull_out_shelf'
    assert existing==before
    distinct=bind({'components':[physical_group('fixed_open_shelf',[100,300,900,320])]},
        observed(),{'one':{}},views=views,parts=existing)
    assert len(distinct['components'])==1 and not distinct['audit']['retained_existing_parts']


def test_provisional_fixed_role_cannot_override_an_explicit_sliding_shelf_note():
    obs=observed();obs['a']['source']['evidence']='Callout pointing to a sliding shelf in the display unit'
    obs['a']['source']['source_text']='Выдвижная полка'
    r=bind({'components':[physical_group('fixed_open_shelf',[100,100,900,120])]},obs,{'one':{}},views=physical_views())
    assert not r['components']
    assert r['audit']['rejected'][0]['reason']=='moving_shelf_evidence_cannot_create_fixed_shelf'
    obs['a']['source']['evidence']='A fixed shelf, not a sliding shelf'
    obs['a']['source']['source_text']='Неподвижная полка'
    assert len(bind({'components':[physical_group('fixed_open_shelf',[100,100,900,120])]},obs,{'one':{}},views=physical_views())['components'])==1
