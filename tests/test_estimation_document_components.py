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
    ("required", "all_matching_parts", 1),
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
