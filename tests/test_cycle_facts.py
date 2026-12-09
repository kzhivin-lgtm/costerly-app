from copy import deepcopy
from hashlib import sha256
import json

import pytest

from use_cases.cycle_facts.registry import (
    build_registry, can_refine_dimension, measurement_anchors, object_measurements,
    proof_digest, record_calculation, source_scope, text_measurements, validate_scope,
)
from use_cases.cycle_facts.storage import load_registry, publish_registry
from tools.estimation_document_components import _note_dimensions

HASH = sha256(b'original').hexdigest()
BOX = dict(top_left_x=10, top_left_y=20, bottom_right_x=40, bottom_right_y=30)


def source(ident='SF00001', text='111'):
    return dict(fact_id=ident, text=text, page_number=1, bbox=BOX, kind='literal:text', source='ocr')


def audit():
    return dict(view_evidence_packages=[dict(visual_group_id='view', source_facts=[source(), source('SF00002', 'עומק 46 ס"מ')])],
                dimension_inventory=[dict(group_id='view', occurrences=[dict(occurrence_id='view-D003', value_mm='1110',
                    original_text='111', unit_basis='cm', source_fact_ids=['SF00001'], normalized_bbox=BOX)])])


def snapshot(data=None, run='run'):
    return build_registry(company_id='company', run_id=run, source_sha256=HASH, audit=data or audit())


@pytest.mark.parametrize('text,kind,mm', [
    ('עומק 46 ס"מ', 'depth', 460), ('Глубина 0,46 м', 'depth', 460),
    ('Thickness 17 mm', 'thickness', 17), ('Radius 20 cm', 'radius', 200),
    ('Height 2.3 m', 'height', 2300), ('רוחב 111 סמ', 'width', 1110),
])
def test_shared_semantic_units_keep_literal_and_exact_physical_value(text, kind, mm):
    record, = text_measurements(text)
    assert (record['property'], record['value_mm'], record['original_text']) == (kind, mm, text)


@pytest.mark.parametrize('text', ['עומק 46 ס"ח', 'Cabinet depth 380–420 mm', 'Maximum depth 420 mm', 'Depth 46'])
def test_bad_units_and_ranges_survive_without_becoming_exact_dimensions(text):
    row, = text_measurements(text)
    assert row['value_mm'] is None and row['original_text'] == text


@pytest.mark.parametrize('text,kind,mm', [
    ('עומק המדף 20 ס"ח', 'depth', 200), ('עומק 46 ס״ח', 'depth', 460),
    ('עומק 36', 'depth', 360), ('Depth: 46', 'depth', 460),
    ('Thickness 17 mm', 'thickness', 17), ('עומק 46 ס ״ מ', 'depth', 460),
])
def test_semantic_dimensions_reuse_document_units_without_rereading_bad_lettering(text, kind, mm):
    record, = text_measurements(text, document_unit='cm')
    assert (record['property'], record['value_mm'], record['original_text']) == (kind, mm, text)
    assert record['unit_basis'] in {'explicit_source_unit', 'document_unit'}


@pytest.mark.parametrize('text', ['Cabinet depth 380–420 mm; thickness 17 mm',
                                'Cabinet depth 380–420 mm, thickness 17 mm',
                                'Maximum depth 420 mm, thickness 17 mm'])
def test_ambiguous_clause_does_not_discard_an_independent_dimension_in_the_same_block(text):
    records = text_measurements(text, document_unit='cm')
    assert any(r['property'] == 'depth' and r['value_mm'] is None for r in records)
    assert any(r['property'] == 'thickness' and r['value_mm'] == 17 for r in records)


def test_resolved_unit_flows_through_registry_and_owned_ocr_binding():
    data = audit()
    data['view_evidence_packages'][0]['source_facts'][1]['text'] = 'עומק 46 ס"ח'
    data['dimension_graph_audit'] = {'effective_document_dimension_unit':'cm'}
    shared = snapshot(data)
    records = object_measurements(shared, {'object_id':'owner','islands':[{'island_id':'view'}],
        'source_fact_mapping':{'SF00001':'ocr:dimension','SF00002':'ocr:depth'}})
    anchors = measurement_anchors(records)
    observed = {'obs':{'object_id':'owner','source':{'view_id':'view'}}}
    dimensions, rejected = _note_dimensions([{'axis':'width','source_ref':'ocr:depth',
        'quote':'עומק 46 ס"ח','number':460,'unit':'mm'}], 'owner', ['obs'], observed,
        {'owner':{'ocr:depth':'עומק 46 ס"ח'}}, anchors)
    assert not rejected and dimensions['width']['mm'] == 460


@pytest.mark.parametrize('text', ['Depth 10 inches', 'Depth 46%', 'Maximum depth 46', 'Depth 40–60'])
def test_document_unit_does_not_overwrite_other_units_or_qualifiers(text):
    records = text_measurements(text, document_unit='cm')
    assert all(r['value_mm'] is None for r in records)


def test_conflicting_document_units_keep_ambiguous_claim_and_independent_explicit_dimension():
    data=audit()
    data['document_dimension_unit_profile']={'unit':'unknown','status':'conflicting_explicit_document_units'}
    data['dimension_graph_audit']={'effective_document_dimension_unit':'cm'}
    data['view_evidence_packages'][0]['source_facts'][1]['text']='Depth 46 ס"ח; thickness 17 mm'
    rows=snapshot(data)['measurements']
    assert any(r['property']=='depth' and r['value_mm'] is None for r in rows)
    assert any(r['property']=='thickness' and r['value_mm']==17 for r in rows)


def test_typographic_quote_variants_reuse_owned_anchor_without_loosening_reference_or_value():
    from use_cases.cycle_facts.references import resolve_measurement_reference
    anchors=measurement_anchors(records())
    anchor=resolve_measurement_reference('ocr:depth','עומק  46 ס״מ',460,'owner',anchors)
    assert anchor and anchor['value_mm']==460
    assert resolve_measurement_reference('invented','עומק 46 ס״מ',460,'owner',anchors) is None
    assert resolve_measurement_reference('ocr:depth','עומק 46 ס״מ',460,'other',anchors) is None
    assert resolve_measurement_reference('ocr:depth','עומק 46 ס״מ',4600,'owner',anchors) is None


def test_measurement_survives_unbound_and_registry_does_not_reuse_another_cycle():
    first = snapshot(); second = snapshot(run='other')
    assert len(first['observations']) == 2
    assert any(r['value_mm'] == 1110 and r['status'] == 'unbound' for r in first['measurements'])
    assert {r['id'] for r in first['measurements']}.isdisjoint(r['id'] for r in second['measurements'])
    with pytest.raises(ValueError, match='another company, run'):
        validate_scope(first, company_id='company', run_id='other', source_sha256=HASH)


def test_local_dimension_alias_collisions_do_not_overwrite_measurements():
    data = audit()
    data['coordinate_dimension_audit'] = dict(view_readings={'view':[source('COCR01', '60')]}, view_fingerprints=[
        dict(group_id='view', occurrences=[dict(occurrence_id='view-D003', value_mm=600, original_text='60',
             unit_basis='cm', source_fact_ids=['COCR01'])])])
    rows = [r for r in snapshot(data)['measurements'] if 'view-D003' in r['aliases']]
    assert sorted(r['value_mm'] for r in rows) == [600, 1110]
    assert len({r['id'] for r in rows}) == 2


@pytest.mark.parametrize('coordinate_values', [('76', '4'), ('4', '76')])
def test_new_coordinate_ids_remain_unique_through_detection_registry_and_owned_binding(coordinate_values):
    """Different OCR order must not reassign another inventory's dimension ID."""
    from agents.anthropic_adapter import build_detection_v5_dimension_fingerprints
    from agents.detection_agent import _audit_coordinate_fingerprints
    from use_cases.estimation_detection_context_v7 import _coordinate_measurements
    from use_cases.cycle_facts.references import resolve_measurement_reference

    view_box = dict(top_left_x=0, top_left_y=0, bottom_right_x=100, bottom_right_y=100)
    boxes = [dict(top_left_x=x, top_left_y=20, bottom_right_x=x+8, bottom_right_y=28) for x in (10, 60)]
    sources = [dict(source(f'SF{i:05d}', text), bbox=box)
               for i, (text, box) in enumerate(zip(('4', '76'), boxes), 1)]
    package = dict(visual_group_id='view', page_number=1, bbox=view_box, source_facts=sources)
    primary = build_detection_v5_dimension_fingerprints(
        [package], document_unit='cm', inventory_namespace='source',
    )
    coordinate = _audit_coordinate_fingerprints(
        ocr_package={'evidence': {'numeric_labels': [dict(page_number=1, text=text, bbox=box)
                       for text, box in zip(coordinate_values, boxes)]}},
        visual_map={'_registry_owned_evidence': [dict(group_id='view', page_number=1, bbox=view_box)]},
        page_images=[], use_review_frame=False, existing_unit='cm',
    )
    data = dict(view_evidence_packages=[package], dimension_inventory=primary,
                coordinate_dimension_audit=coordinate)
    main_ids = {r['occurrence_id'] for r in primary[0]['occurrences']}
    coord_rows = coordinate['view_fingerprints'][0]['occurrences']
    coord_ids = {r['occurrence_id'] for r in coord_rows}
    assert main_ids == {'view-D001', 'view-D002'}
    assert len(coord_rows) == 2 and main_ids.isdisjoint(coord_ids)
    shared = snapshot(data)
    scoped = object_measurements(shared, dict(object_id='owner', islands=[{'island_id':'view'}],
        source_fact_mapping={r['id']:r['id'] for r in shared['observations']}))
    aliases = [alias for row in scoped for alias in row['aliases']]
    assert len(aliases) == len(set(aliases)) == 4
    anchors = measurement_anchors(scoped)
    for row in (*primary[0]['occurrences'], *coord_rows):
        bound = resolve_measurement_reference(row['occurrence_id'], row['original_text'],
                                              float(row['value_mm']), 'owner', anchors)
        assert bound and bound['source_refs'] == row['source_fact_ids']
        assert resolve_measurement_reference(row['occurrence_id'], row['original_text'],
                                               float(row['value_mm']), 'foreign', anchors) is None
    assert resolve_measurement_reference('view-D001', '76', 760, 'owner', anchors) is None
    exported = _coordinate_measurements(data, [{'island_id':'view', 'bbox':view_box, 'page_number':1}], 'event')
    assert {r['occurrence_id'] for r in exported['view']} == coord_ids


def test_dimension_namespace_must_be_issued_by_code_without_a_reference_count_ceiling():
    from use_cases.cycle_facts.references import dimension_token
    source_ids = {dimension_token('view', i, namespace='source') for i in range(1, 1002)}
    coordinate_ids = {dimension_token('view', i, namespace='coordinate') for i in range(1, 1002)}
    assert len(source_ids | coordinate_ids) == 2002
    with pytest.raises(ValueError, match='namespace'):
        dimension_token('view', 1, namespace='model-chosen')


def test_unknown_and_conflicting_sources_are_retained_but_not_promoted():
    data=audit();data['dimension_inventory'][0]['occurrences'][0]['source_fact_ids']=['invented']
    row=next(r for r in snapshot(data)['measurements'] if r.get('lane'))
    assert row['status']=='source_unresolved' and row['reason']['references']==['invented']
    data=audit();data['drawing_text']={'page_readings':[source(text='120')]}
    result=snapshot(data)
    assert result['issues'][0]['code']=='conflicting_source_identity'
    assert next(r for r in result['measurements'] if r.get('lane'))['status']=='source_unresolved'


def test_scope_aliases_require_the_same_page_text_and_bbox():
    record={**source(), 'block_ref':'ocr:current:p1:l001'}
    assert source_scope(snapshot(), [record]) == {'SF00001':'ocr:current:p1:l001'}
    record['bbox']={**BOX,'top_left_x':11}
    assert source_scope(snapshot(), [record]) == {}


def records():
    return object_measurements(snapshot(), dict(object_id='owner', islands=[{'island_id':'view'}],
        source_fact_mapping={'SF00001':'ocr:number', 'SF00002':'ocr:depth'}))


def test_registry_scopes_observations_to_owned_views_and_provenance():
    assert len(records())==2
    assert object_measurements(snapshot(),dict(object_id='other',islands=[{'island_id':'other'}],source_fact_mapping={}))==[]


def test_existing_normalized_unbound_value_does_not_need_ocr_unit_reinterpretation():
    anchors=measurement_anchors(records())
    notes=[dict(axis='length',source_ref='ocr:number',quote='111',number=1110,unit='mm')]
    values, rejected = _note_dimensions(notes,'owner',set(),{'observation':dict(object_id='owner',source={'view_id':'view'})},
                                       {'owner':{'ocr:number':'111'}}, anchors)
    assert values['length']['mm']==1110 and rejected==[]
    assert values['length']['normalized_dimension_anchor']['binding']=='unbound'
    notes[0]['source_ref']='invented'
    assert _note_dimensions(notes,'owner',set(),{'observation':dict(object_id='owner',source={'view_id':'view'})},
                            {'owner':{'ocr:number':'111'}},anchors)[0]=={}


def test_radius_cannot_be_promoted_to_depth_by_a_valid_reference():
    rec=records()[0];rec.update(property='radius',original_text='Radius 20 cm',value_mm=200)
    anchors=measurement_anchors([rec]);ref=next(iter(anchors))
    values,rejected=_note_dimensions([dict(axis='width',source_ref=ref,quote='Radius 20 cm',number=200,unit='mm')],
        'owner',set(),{'observation':dict(object_id='owner',source={'view_id':'view'})},{'owner':{}},anchors)
    assert values=={} and rejected[0]['reason']=='dimension_property_does_not_measure_axis'


@pytest.mark.parametrize('basis,allowed',[('scaled_projection',True),('construction_assumption',True),('printed_dimension',False),('source_note_dimension',False)])
def test_precedence_improves_provisional_values_and_preserves_direct_dimensions(basis,allowed):
    assert can_refine_dimension(dict(mm=1100,basis=basis),dict(mm=1110,basis='source_note_dimension',refs=['source'])) is allowed
    assert not can_refine_dimension(dict(mm=1100,basis=basis),dict(mm=1110,basis='scaled_projection',refs=['source']))


class Storage:
    def __init__(self):self.payloads={};self.downloads=[];self.uploads=[]
    def from_(self,bucket):self.bucket=bucket;return self
    def upload(self,path,payload,file_options):
        if self.bucket=='rfq-estimation-evidence':
            assert file_options['content-type'] in {'image/webp','image/png','image/jpeg'}
        self.payloads[path]=payload;self.uploads.append(path)
    def download(self,path):self.downloads.append(path);return self.payloads[path]


class Client:
    def __init__(self):self.storage=Storage()


def test_registry_storage_roundtrip_is_content_addressed_and_tenant_run_scoped():
    client=Client();original=snapshot();ref=publish_registry(client=client,snapshot=original)
    assert ref['storage_ref'].startswith('storage://rfq-estimation-originals/')
    assert load_registry(client=client,reference=ref,company_id='company',run_id='run',source_sha256=HASH)==original
    for field,value in [('company_id','other'),('run_id','other'),('source_sha256','0'*64)]:
        params=dict(company_id='company',run_id='run',source_sha256=HASH);params[field]=value
        with pytest.raises(ValueError):load_registry(client=client,reference=ref,**params)
    assert len(client.storage.downloads)==1
    client.storage.payloads[client.storage.uploads[0]]=b'{}'
    with pytest.raises(ValueError,match='changed after publication'):
        load_registry(client=client,reference=ref,company_id='company',run_id='run',source_sha256=HASH)


def test_calculation_appends_provenance_without_rewriting_original_readings():
    original=snapshot();frozen=deepcopy(original)
    parts={'objects':{'owner':{'blocks':[],'shared_parts':[{'id':'top','parts':[dict(role='shared_worktop',dimensions={
        'width':dict(mm=460,basis='source_note_dimension',refs=['image-literal'],source_quote='עומק 46 ס"מ',
                     literal_source=dict(view_id='view',bbox_px=[10,20,40,30]))})]}]}}}
    result=record_calculation(original,parts)
    assert original==frozen and result['revision']==2
    assert result['observations'][:2]==original['observations']
    assert result['applications'][0]['value_mm']==460
    added=next(r for r in result['measurements'] if r.get('object_id')=='owner' and r['value_mm']==460)
    assert added['status']=='applied' and result['applications'][0]['measurement_ids']==[added['id']]


def test_evidence_digest_survives_jsonb_numeric_roundtrip_but_detects_real_changes():
    before=audit();after=deepcopy(before)
    after['view_evidence_packages'][0]['source_facts'][0]['bbox']['top_left_x']=10.0
    assert proof_digest(before)==proof_digest(after)
    after['view_evidence_packages'][0]['source_facts'][0]['bbox']['top_left_x']=10.1
    assert proof_digest(before)!=proof_digest(after)


def test_conflicting_semantic_source_is_never_promoted_as_an_exact_measurement():
    data=audit();data['drawing_text']={'page_readings':[source('SF00002','עומק 50 ס"מ')]}
    result=snapshot(data)
    assert any(row['status']=='conflict' and row['value_mm']==500 for row in result['measurements'])
    assert not object_measurements(result,dict(object_id='owner',islands=[{'island_id':'view'}],
                                             source_fact_mapping={'SF00002':'ocr:depth'}))


def test_handoff_publishes_one_snapshot_and_estimation_uses_the_same_values(monkeypatch):
    from io import BytesIO
    from PIL import Image
    from use_cases import estimation_handoff as handoff
    from use_cases.estimation_originals import describe_estimation_original
    from use_cases.estimation_detection_context_v7 import build_context
    buffer=BytesIO();Image.new('RGB',(100,100),'white').save(buffer,'PNG');image=buffer.getvalue()
    original=describe_estimation_original(company_id='company',file_name='source.png',file_bytes=image)
    data=audit()
    data['view_evidence_packages'][0]['source_facts'][1]['text']='עומק 46 ס"ח'
    data['dimension_graph_audit']={'effective_document_dimension_unit':'cm'}
    data['view_evidence_packages'][0].update(page_number=1,bbox=BOX)
    data['dimension_inventory_valid']=True
    data['v5_9_coordinate_frame_audit']=[dict(page_number=1,source='mistral_page_dimensions',
                                           fusion_dimensions=dict(width=100,height=100))]
    # A second independent object shares the file snapshot, not membership.
    other_box={**BOX,'top_left_x':50,'bottom_right_x':90}
    data['view_evidence_packages'].append(dict(visual_group_id='other',page_number=1,bbox=other_box,source_facts=[]))
    facts=build_registry(company_id='company',run_id='run',source_sha256=original.content_sha256,audit=data)
    rows=[]
    monkeypatch.setattr(handoff,'next_estimation_object_input_revision',lambda *a,**k:1)
    def insert(client,**kw):
        rows.append({'input_id':f'input-{len(rows)}','original_content_sha256':original.content_sha256,**kw})
        return rows[-1]['input_id']
    monkeypatch.setattr(handoff,'insert_estimation_object_input',insert)
    client=Client()
    package=dict(contract_version='ocr_v2',pages=[dict(page_number=1,dimensions=dict(width=100,height=100))],
                 evidence=dict(text_blocks=[source(),source('SF00002','עומק 46 ס"מ')],cycle_facts=facts))
    objects=[dict(object_id=oid,object_name=oid,quantity=1,evidence_page_refs=[dict(page_number=1,regions=[box])])
             for oid,box in [('owner',BOX),('second',other_box)]]
    result=handoff.persist_estimation_inputs(client=client,run=dict(company_id='company',run_id='run',file_name='source.png'),
        objects=objects,ignored_object_ids=set(),file_name='source.png',file_bytes=image,ocr_event_id='event',
        ocr_package=package,original=original,versions={})
    assert len(result['created_inputs'])==2 and not result['skipped']
    assert len([p for p in client.storage.uploads if '/cycle-facts/' in p])==1
    reference=rows[0]['input_payload']['evidence']['cycle_facts_ref']
    from pathlib import Path
    import re
    schema=(Path(__file__).parents[1]/'db/sql/2026_10_16_detection_v4_object_evidence.sql').read_text()
    allowed=re.findall(r"'estimation_input_v\d+'",schema)
    assert all("'"+r['input_payload']['contract_version']+"'" in allowed for r in rows)
    assert all(r['input_payload']['contract_version']=='estimation_input_v4'
               and r['input_payload']['evidence']['cycle_facts_ref']==reference for r in rows)
    loaded=load_registry(client=client,reference=reference,company_id='company',run_id='run',source_sha256=original.content_sha256)
    event=dict(id='detection',company_id='company',run_id='run',raw_usage=data)
    # First launch consumes the handoff return directly, without a DB reload
    # or test-side enrichment. Persisted insert rows are not this contract.
    live_inputs=result['created_inputs']
    context=build_context(inputs=live_inputs,event=event,include_measurements=True,published_partition=True,registry_snapshot=loaded)
    assert all(r['original_content_sha256']==original.content_sha256 for r in live_inputs)
    assert context['cycle_facts']==facts
    assert facts['coordinate_frames']==data['v5_9_coordinate_frame_audit']
    assert facts['views'][0]['bbox']==BOX
    values=object_measurements(context['cycle_facts'],context['objects'][0])
    assert sorted(v['value_mm'] for v in values)==[460,1110]
    assert not object_measurements(context['cycle_facts'],context['objects'][1])
    changed=deepcopy(event);changed['raw_usage']['dimension_inventory'][0]['occurrences'][0]['value_mm']='999'
    with pytest.raises(ValueError,match='approved Detection evidence'):
        build_context(inputs=live_inputs,event=changed,include_measurements=True,published_partition=True,registry_snapshot=loaded)
    for supplied_hash, error in [(None,'no unique original identity'),('0'*64,'another company, run or original')]:
        invalid=deepcopy(live_inputs)
        for item in invalid:
            if supplied_hash is None:item.pop('original_content_sha256')
            else:item['original_content_sha256']=supplied_hash
        with pytest.raises(ValueError,match=error):
            build_context(inputs=invalid,event=event,include_measurements=True,published_partition=True,registry_snapshot=loaded)

    # Exercise the real first-run worker and its real registry/context/storage
    # boundaries. Only DB access and the model-backed computation are replaced.
    from use_cases import estimation_parts_check_runtime as runtime
    from tools import probe_estimation_v9 as pipeline
    calls=[];events=[]
    def forbidden(*a,**kw):raise AssertionError('No cached report or model call is allowed on this first launch')
    monkeypatch.setattr(runtime,'_reports',lambda *a:[])
    monkeypatch.setattr(runtime,'_source_event',lambda *a:event)
    monkeypatch.setattr(runtime,'_read_report_payload',forbidden)
    monkeypatch.setattr(runtime,'_request_provider',lambda *a:forbidden)
    monkeypatch.setattr(runtime,'insert_agent_usage_event',lambda client,event:events.append(event))
    monkeypatch.setattr(runtime,'insert_agent_usage_events',lambda client,events:None)
    def computation(**kw):
        assert kw['inputs'] is live_inputs
        assert kw['detection_context']['cycle_facts']==facts
        assert any(m['value_mm']==460 and m['unit_basis']=='document_unit'
                   for m in kw['detection_context']['cycle_facts']['measurements'])
        assert kw['pdf'].read_bytes().startswith(b'%PDF')
        calls.append(kw)
        return dict(stage='Parts Check',objects={r['object_id']:{'parts':[]}for r in live_inputs},
                    source_coverage='reviewed',cycle_facts=kw['detection_context']['cycle_facts'])
    monkeypatch.setattr(pipeline,'run_parts_check',computation)
    report=runtime.run_parts_check_for_estimate(client=client,estimate_id='first-estimate',company_id='company',
        run_id='run',file_name='source.png',file_bytes=image,inputs=live_inputs,ocr_package=package)
    assert len(calls)==1 and report['source_pdf_sha256']==original.content_sha256
    assert events[-1]['status']=='succeeded' and events[-1]['raw_usage']['request_cost_usd']==0
    assert any('/parts-check/first-estimate/' in path for path in client.storage.uploads)


def test_fragmented_spans_use_established_scale_and_do_not_overwrite_local_aliases(monkeypatch):
    from use_cases.cycle_facts import geometry
    def span(ident,mm,end,ref):
        return dict(source_id=ident,value_mm=mm,axis='x',bounds=[0,end],source_refs=[ref],view_id='view')
    base=[span('D003',1000,500,'coordinate:one'),span('D004',800,400,'coordinate:two')]
    extra=span('D003',1110,555,'ocr:111')
    bad=span('D005',600,600,'ocr:wrong')
    def printed(page,view,rows,fragmented=False):
        return deepcopy(base if rows=='coordinate' else [extra,bad] if fragmented else [])
    monkeypatch.setattr(geometry,'printed_spans',printed)
    result,rejected=geometry.calibrated_source_spans(None,dict(view_id='view',width=1000,height=1000),
                                                    'ordinary','coordinate',lambda v,r:(r,[]))
    assert result[:2]==base and len(result)==3
    assert result[2]['value_mm']==1110 and result[2]['source_id']!='D003'
    assert result[2]['source_aliases']==['D003'] and result[2]['evidence_extension']
    assert rejected[0]['value_mm']==600


def test_primary_and_coordinate_geometry_cannot_overwrite_the_same_local_id(monkeypatch):
    from use_cases.cycle_facts import geometry
    from use_cases.cycle_facts.references import resolve_measurement_reference
    def row(mm,end,ref,label):
        return dict(source_id='D003',value_mm=mm,axis='x',bounds=[0,end],source_refs=[ref],
                    view_id='view',object_id='owner',label=label)
    primary=row(1110,555,'ocr:111','111');coordinate=row(600,300,'ocr:60','60')
    monkeypatch.setattr(geometry,'printed_spans',lambda page,view,rows,**kw:deepcopy(rows))
    result,_=geometry.calibrated_source_spans(None,dict(view_id='view',width=1000,height=1000),
        [primary],[coordinate],lambda v,r:(r,[]),local=True)
    assert len({r['source_id'] for r in result})==2 and result[0]==primary
    anchors={r['source_id']:r for r in result}
    assert resolve_measurement_reference('D003','60',600,'owner',anchors)['source_refs']==['ocr:60']
    assert resolve_measurement_reference('D003','111',1110,'owner',anchors)==primary
