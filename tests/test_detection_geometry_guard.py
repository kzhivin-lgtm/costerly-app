from copy import deepcopy
from io import BytesIO
import json
from types import SimpleNamespace

from PIL import Image
import pytest

from agents.anthropic_adapter import (
    _normalize_registry_group_bboxes, _normalize_registry_group_core_bboxes,
    run_anthropic_detection_visual_registry_agent, DetectionVisualRegistryValidationError,
)
from agents.detection_geometry_guard import (
    DiscoveryGeometryGuard, DiscoveryGeometryError, bind_correction, correction_schema,
)


def box(x0=100, y0=100, x1=300, y1=300):
    return dict(zip(('top_left_x','top_left_y','bottom_right_x','bottom_right_y'),(x0,y0,x1,y1)))


def payload(*, bad=True):
    return {'visual_groups':[{'group_id':'front','page_number':1,
        'bbox':box(100,120,280,300) if bad else box(), 'core_bbox':box(110,110,290,280),
        'location_hint':'centre','visual_description':'cabinet','representation_kind':'elevation'}],
        'classifications':[{'group_id':'front','evidence_class':'object_evidence','classification_reason':'A complete cabinet'}],
        'candidate_region_exceptions':[], 'page_coverage':{'1':['front']}}


FRAMES={1:{'fusion_dimensions':{'width':500,'height':500}}}
SOURCE={'candidate_region_id':'CR-1','page_number':1,'basis':'mistral_graphic_region','source_fact_ids':[],'bbox':box(90,90,310,310)}


def guard():
    return DiscoveryGeometryGuard(_normalize_registry_group_bboxes,_normalize_registry_group_core_bboxes)


@pytest.mark.parametrize('phase',['single','batch','coverage','source_degraded'])
def test_valid_output_is_unchanged_and_never_calls_correction(phase):
    p=payload(bad=False);g=guard()
    def forbidden(*_):raise AssertionError('Valid Detection must not wait for a correction call')
    result=g.reconcile(p,candidates=[],frames=FRAMES,phase=phase,correct=forbidden)
    assert result==p and g.corrective_calls==0 and g.audit[0]['status']=='valid'


def test_source_supported_recovery_preserves_core_and_original_proposal():
    p=payload();original=deepcopy(p);g=guard()
    result=g.reconcile(p,candidates=[SOURCE],frames=FRAMES,phase='single')
    assert p==original
    assert result['visual_groups'][0]['bbox']==SOURCE['bbox']
    assert result['visual_groups'][0]['core_bbox']==p['visual_groups'][0]['core_bbox']
    assert result['classifications']==p['classifications'] and result['page_coverage']==p['page_coverage']
    assert g.corrective_calls==0 and g.audit[0]['source_repairs'][0]['source_candidate_id']=='CR-1'


@pytest.mark.parametrize('mode',['ambiguous','foreign_page','outside_page','neighbour','untrusted','does_not_cover_core','missing_frame'])
def test_unsafe_source_expansion_is_not_applied(mode):
    p=payload();sources=[deepcopy(SOURCE)];frames=FRAMES
    if mode=='ambiguous':sources.append({**deepcopy(SOURCE),'candidate_region_id':'CR-2'})
    elif mode=='foreign_page':sources[0]['page_number']=2
    elif mode=='outside_page':sources[0]['bbox']['bottom_right_x']=501
    elif mode=='neighbour':p['visual_groups'].append({'group_id':'other','page_number':1,'bbox':box(295,290,330,330),'core_bbox':box(295,290,330,330)})
    elif mode=='untrusted':sources[0]['basis']='ocr_text_cluster'
    elif mode=='does_not_cover_core':sources[0]['bbox']=deepcopy(p['visual_groups'][0]['bbox'])
    else:frames={}
    g=guard()
    with pytest.raises(DiscoveryGeometryError):g.reconcile(p,candidates=sources,frames=frames,phase='test')
    assert not g.audit[0]['source_repairs'] and g.corrective_calls==0



@pytest.mark.parametrize(("kind", "overflow", "recovered"), [
    ("presentation_render", 1, True),
    ("table", 2, True),
    ("presentation_render", 3, False),
    ("elevation", 1, False),
])
def test_bounded_context_envelope_preserves_core(kind, overflow, recovered):
    p = payload(bad=False)
    p["visual_groups"][0].update(representation_kind=kind, core_bbox=box(110, 110, 300 + overflow, 290))
    g = guard()
    if not recovered:
        with pytest.raises(DiscoveryGeometryError):
            g.reconcile(p, candidates=[], frames=FRAMES, phase="test")
        return
    result = g.reconcile(p, candidates=[], frames=FRAMES, phase="test")
    repaired_view = result["visual_groups"][0]
    assert repaired_view["bbox"]["bottom_right_x"] == 300 + overflow
    assert repaired_view["core_bbox"] == p["visual_groups"][0]["core_bbox"]
    assert result["classifications"] == p["classifications"]
    assert g.corrective_calls == 0


def test_bounded_context_envelope_does_not_claim_neighbour():
    p = payload(bad=False)
    p["visual_groups"][0].update(representation_kind="table", core_bbox=box(110, 110, 302, 290))
    neighbour = box(301, 105, 330, 295)
    p["visual_groups"].append({"group_id": "next", "page_number": 1, "bbox": neighbour, "core_bbox": neighbour})
    with pytest.raises(DiscoveryGeometryError):
        guard().reconcile(p, candidates=[], frames=FRAMES, phase="test")


def repaired(p,issues,schema):
    assert schema['properties']['repairs']['maxItems']==len(issues)
    return {'repairs':[{'group_id':i['group_id'],'bbox':box(),'core_bbox':box(110,110,290,280)} for i in issues]}


def test_one_corrective_call_is_shared_across_phases_and_all_repaired_fields_are_scoped():
    g=guard();p=payload();result=g.reconcile(p,candidates=[],frames=FRAMES,phase='single',correct=repaired)
    assert g.corrective_calls==1 and result['classifications']==p['classifications']
    with pytest.raises(DiscoveryGeometryError,match='budget'):g.reconcile(p,candidates=[],frames=FRAMES,phase='coverage',correct=repaired)
    assert g.corrective_calls==1


def test_repeated_invalid_answer_stops_without_a_third_call():
    g=guard();calls=[];p=payload()
    def repeat(*args):
        calls.append(args)
        return {'repairs':[{k:p['visual_groups'][0][k] for k in ('group_id','bbox','core_bbox')}]}
    with pytest.raises(DiscoveryGeometryError,match='single corrective'):g.reconcile(p,candidates=[],frames=FRAMES,phase='single',correct=repeat)
    assert len(calls)==1 and g.corrective_calls==1 and g.audit[0]['final_issues']


@pytest.mark.parametrize('raw',[
    {'repairs':[]}, {'repairs':[{'group_id':'foreign','bbox':box(),'core_bbox':box()}]},
    {'repairs':[{'group_id':'front','bbox':box(),'core_bbox':box(),'classification':'document_context'}]},
    {'repairs':[{'group_id':'front','bbox':box(),'core_bbox':box()}],'new_objects':[]},
])
def test_correction_cannot_omit_identity_or_change_scope(raw):
    with pytest.raises(DiscoveryGeometryError):bind_correction(raw,payload(),['front'])


def test_many_invalid_groups_use_the_same_shared_count_contract():
    p=payload();p['visual_groups'].append({**deepcopy(p['visual_groups'][0]),'group_id':'second'})
    result=guard().reconcile(p,candidates=[],frames=FRAMES,phase='batch',correct=repaired)
    assert len(result['visual_groups'])==2
    assert correction_schema(['front','second'])['properties']['repairs']['minItems']==2
    duplicate={'repairs':[{'group_id':'front','bbox':box(),'core_bbox':box()}]*2}
    with pytest.raises(DiscoveryGeometryError):bind_correction(duplicate,p,['front','second'])


@pytest.mark.parametrize('field,value',[
    ('bbox',box(-1,0,300,300)),('core_bbox',box(100,100,100,300)),
    ('bbox',box(0,0,501,300)),('core_bbox',{'top_left_x':True,'top_left_y':100,'bottom_right_x':300,'bottom_right_y':300}),
])
def test_invalid_coordinates_do_not_enter_source_recovery(field,value):
    p=payload();p['visual_groups'][0][field]=value;g=guard()
    with pytest.raises(DiscoveryGeometryError):g.reconcile(p,candidates=[SOURCE],frames=FRAMES,phase='test')
    assert not g.audit[0]['source_repairs']


@pytest.mark.parametrize('batched',[False,True])
@pytest.mark.parametrize('outcome',['source','correction','repeated_invalid'])
def test_pipeline_reconciles_before_membership_and_accounts_for_the_bounded_call(monkeypatch,batched,outcome):
    import agents.anthropic_adapter as a
    image=BytesIO();Image.new('RGB',(500,500),'white').save(image,format='JPEG')
    p=payload();requests=[];seen=[]
    response=SimpleNamespace(usage=SimpleNamespace(input_tokens=100,output_tokens=20),model='claude-haiku-5-5')
    times={'request_started_at':'2026-12-04T08:00:00+00:00','request_finished_at':'2026-12-04T08:00:01+00:00'}
    replies=[json.dumps(p)]
    if outcome!='source':
        ident='v641-b01-001' if batched else 'front'
        replies.append(json.dumps({'repairs':[{'group_id':ident,'bbox':p['visual_groups'][0]['bbox'] if outcome=='repeated_invalid' else box(),'core_bbox':p['visual_groups'][0]['core_bbox']}]}))
    replies.append(json.dumps({'object_hypotheses':[],'presentation_render_decisions':[]}))
    def stream(*args,**kwargs):requests.append(kwargs);return response,dict(times)
    monkeypatch.setattr(a,'get_anthropic_client',lambda:object())
    monkeypatch.setattr(a,'create_claude_message_streamed',stream)
    monkeypatch.setattr(a,'extract_text_from_claude_response',lambda *_:replies.pop(0))
    monkeypatch.setattr(a,'_v641_count_input_tokens',lambda **_:1000)
    monkeypatch.setattr(a,'build_detection_fusion_candidate_regions',lambda *_:[deepcopy(SOURCE)] if outcome=='source' else [])
    monkeypatch.setattr(a,'build_detection_conflict_targets',lambda **_:[])
    monkeypatch.setattr(a,'build_detection_v641_full_page_discovery_batches',lambda **_:([{'page_numbers':[1],'estimated_tokens':100000}],200000) if batched else ([],10000))
    crop=a.build_detection_v5_membership_view_crops
    def assert_early(**kwargs):
        group=kwargs['visual_groups'][0];seen.append(deepcopy(group))
        assert group['bbox']==(SOURCE['bbox'] if outcome=='source' else box())
        assert group['core_bbox']==p['visual_groups'][0]['core_bbox']
        return crop(**kwargs)
    monkeypatch.setattr(a,'build_detection_v5_membership_view_crops',assert_early)
    args=dict(file_name='test.pdf',company_id='001',file_bytes=b'pdf',page_images=[image.getvalue()],regions=[],ocr_package=None,model='claude-haiku-5-5',document_category='ordinary_object_set')
    if outcome=='repeated_invalid':
        with pytest.raises(DetectionVisualRegistryValidationError) as exc:run_anthropic_detection_visual_registry_agent(**args)
        assert len(requests)==2 and not seen
        assert exc.value.usage_event['raw_usage']['discovery_geometry'][0]['correction_attempted']
        assert exc.value.usage_event['input_tokens']==200
    else:
        _,registry,usage=run_anthropic_detection_visual_registry_agent(**args)
        assert len(requests)==(2 if outcome=='source' else 3) and len(seen)==1
        assert len(registry['objects'])==1
        assert usage['input_tokens']==100*len(requests)
        assert len(usage['raw_usage']['geometry_provider_calls'])==(0 if outcome=='source' else 1)


def test_corrector_cannot_move_invalid_view_onto_another_physical_core():
    p=payload();p['visual_groups'].append({'group_id':'other','page_number':1,'bbox':box(350,350,450,450),'core_bbox':box(360,360,440,440)})
    g=guard()
    def claim(*_):return {'repairs':[{'group_id':'front','bbox':box(100,100,450,450),'core_bbox':box(110,110,290,280)}]}
    with pytest.raises(DiscoveryGeometryError,match='neighbouring physical core'):
        g.reconcile(p,candidates=[],frames=FRAMES,phase='single',correct=claim)
    assert g.corrective_calls==1 and g.audit[0]['new_spatial_claims']==[{'group_id':'front','neighbour_id':'other'}]


@pytest.mark.parametrize('page',[[],{},True,None])
def test_invalid_page_identity_never_consumes_a_correction_call(page):
    p=payload();p['visual_groups'][0]['page_number']=page;g=guard()
    def forbidden(*_):raise AssertionError('No declared source frame')
    with pytest.raises(DiscoveryGeometryError,match='source-page frame'):
        g.reconcile(p,candidates=[],frames=FRAMES,phase='single',correct=forbidden)
    assert g.corrective_calls==0


@pytest.mark.parametrize('outcome',['valid','correction','repeated_invalid'])
def test_source_degraded_inventory_uses_same_guard_before_pairwise_audit(monkeypatch,outcome):
    import agents.anthropic_adapter as a
    image=BytesIO();Image.new('RGB',(500,500),'white').save(image,format='JPEG')
    p=payload(bad=outcome!='valid');requests=[]
    replies=[{'visual_groups':p['visual_groups'],'page_coverage':[{'page_number':1,'visual_group_ids':['front']}]}]
    if outcome!='valid':
        replies.append({'repairs':[{'group_id':'front','bbox':p['visual_groups'][0]['bbox'] if outcome=='repeated_invalid' else box(),'core_bbox':p['visual_groups'][0]['core_bbox']}]})
    replies.append({'roles':[{'group_id':'view-001','visual_role':'assembly_view','owner_group_id':'','classification_reason':'Complete independently fabricable cabinet.'}],'pair_ledger':[]})
    times={'request_started_at':'2026-12-04T08:00:00+00:00','request_finished_at':'2026-12-04T08:00:01+00:00'}
    def stream(*args,**kwargs):
        requests.append(kwargs)
        response=SimpleNamespace(usage=SimpleNamespace(input_tokens=100,output_tokens=20),model='claude-haiku-5-5',content=[SimpleNamespace(type='text',text=json.dumps(replies.pop(0)))])
        return response,dict(times)
    monkeypatch.setattr(a,'get_anthropic_client',lambda:object())
    monkeypatch.setattr(a,'create_claude_message_streamed',stream)
    monkeypatch.setattr(a,'_v641_count_input_tokens',lambda **_:1000)
    args=dict(file_name='scanned.pdf',company_id='001',file_bytes=b'pdf',page_images=[image.getvalue()],ocr_package=None,model='claude-haiku-5-5')
    if outcome=='repeated_invalid':
        with pytest.raises(DetectionVisualRegistryValidationError) as exc:
            a.run_anthropic_detection_v5_source_degraded_pairwise_structural_admission_audit(**args)
        assert len(requests)==2 and exc.value.usage_event['input_tokens']==200
    else:
        result,usage=a.run_anthropic_detection_v5_source_degraded_pairwise_structural_admission_audit(**args)
        assert len(requests)==(2 if outcome=='valid' else 3) and usage['input_tokens']==100*len(requests)
        assert len(result['registry']['objects'])==1
        assert result['discovery_visual_groups'][0]['bbox']==box()
        assert len(usage['raw_usage']['geometry_provider_calls'])==(0 if outcome=='valid' else 1)
