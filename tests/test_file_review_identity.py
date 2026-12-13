from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from copy import deepcopy
from threading import Event

import pytest
import streamlit as st

from agents.document_boilerplate import is_document_boilerplate, project_name_from_objects
from agents.document_identity import derive_document_identity_from_ocr, unknown_document_identity, validate_document_identity
from agents.naming_lab import validate_locked_name_mapping
from screens import file_review
from use_cases import rfq_processing


@pytest.mark.parametrize('notice', [
    'SOLIDWORKS Educational Product. For Instructional Use Only.',
    'solidworks\nEDUCATIONAL PRODUCT',
    'SolidWorks® Student Edition',
    'For<br>Instructional Use Only',
    'PRODUCED BY AN AUTODESK STUDENT VERSION',
    'Produced by an Autodesk Educational Product',
    'VECTORWORKS EDUCATIONAL VERSION',
    'ArchiCAD Educational Version',
    'SketchUp - For Non-Commercial Use Only',
    'GSPublisherVersion 0.97.100.100',
    'GSEducationalVersion',
    'PDF-XChange Editor Evaluation Copy',
    'Click to BUY NOW!',
    'Copyright 2026 Acme Ltd. All rights reserved.',
    '© 2026 Acme Design',
    '(c) 2026 Design Studio',
    'SolidWorks. Только для учебных целей.',
])
def test_notice_variants_are_not_automatic_identity(notice):
    assert is_document_boilerplate(notice)
    identity = unknown_document_identity()
    identity['project_name'] = {'value': notice, 'source_page': 1, 'source_corner': 'bottom_right', 'source_label': 'Project'}
    assert validate_document_identity(identity, allowed_pages={1}, allowed_corners={'bottom_right'})['project_name']['value'] == 'unknown'


@pytest.mark.parametrize('value', [
    'SOLIDWORKS', 'Autodesk Workshop', 'SketchUp Studio', 'Student Centre',
    'Educational furniture', '(C) Cabinet', 'Bench with backrest', 'Acme Design Ltd',
])
def test_real_names_are_not_vendor_or_education_blacklisted(value):
    assert not is_document_boilerplate(value)


def test_split_stamp_does_not_leave_the_bare_vendor_as_project():
    ocr = {'evidence': {'text_blocks': [
        {'page_number': 1, 'text': 'SOLIDWORKS', 'bbox': {'top_left_x': 800, 'top_left_y': 930, 'bottom_right_x': 1300, 'bottom_right_y': 950}},
        {'page_number': 1, 'text': 'Educational Product. For Instructional Use Only.', 'bbox': {'top_left_x': 800, 'top_left_y': 955, 'bottom_right_x': 1550, 'bottom_right_y': 980}},
    ]}}
    original = deepcopy(ocr)
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == 'unknown'
    assert ocr == original, 'Original OCR remains intact for dimensions and evidence'


def test_solidworks_footer_cannot_outrank_real_title():
    ocr = {'evidence': {'text_blocks': [
        {'page_number': 1, 'text': 'Bench with backrest', 'bbox': {'top_left_x': 900, 'top_left_y': 820, 'bottom_right_x': 1400, 'bottom_right_y': 850}},
        {'page_number': 1, 'text': 'SOLIDWORKS Educational Product. For Instructional Use Only.', 'bbox': {'top_left_x': 50, 'top_left_y': 970, 'bottom_right_x': 1550, 'bottom_right_y': 995}},
    ]}}
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == 'Bench with backrest'


def test_explicit_boilerplate_cell_is_not_a_project():
    ocr = {'evidence': {'text_blocks': [{'page_number': 1, 'text': 'Project | SOLIDWORKS Educational Product. For Instructional Use Only.'}]}}
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == 'unknown'


@pytest.mark.parametrize(('names', 'expected'), [
    (['Bench with backrest'], 'Bench with backrest'),
    (['Bench', 'Display cabinet'], 'Bench, Display cabinet'),
    (['N57A Cabinet', 'N57B Cabinet', 'N58 Bench', 'N59 Shelving unit'], 'Cabinet, Bench +1'),
    (['Object 3', 'unknown', 'For Instructional Use Only.', 'SOLIDWORKS'], 'unknown'),
    ([], 'unknown'),
])
def test_project_fallback_is_short_and_never_a_transport_or_notice(names, expected):
    assert project_name_from_objects(names) == expected


def _worker(monkeypatch, *, project='unknown', source_label='', future=None, objects=None, saved='unknown'):
    identity = unknown_document_identity()
    identity['project_name'].update(value=project, source_label=source_label)
    monkeypatch.setattr(rfq_processing, 'run_document_identity_call', lambda **_: {
        'identity': identity, 'model': 'test', 'duration_seconds': 0, 'input_tokens': 0, 'output_tokens': 0, 'crop_audit': [],
    })
    state = {'project_name': saved}
    writes, events = [], []
    def cas(_client, **kwargs):
        writes.append(kwargs)
        if state[kwargs['field']] != kwargs['expected_value']:
            return False
        state[kwargs['field']] = kwargs['value']
        return True
    monkeypatch.setattr(rfq_processing, 'update_rfq_run_field_if_unchanged', cas)
    monkeypatch.setattr(rfq_processing, 'insert_agent_usage_event', lambda _, event: events.append(event))
    result = rfq_processing._run_deferred_document_identity(
        client=object(), company_id='company', run_id='run', file_name='drawing.pdf',
        ocr_package={}, detected_objects=objects, naming_future=future,
    )
    return result, state, writes, events


def test_fallback_waits_for_canonical_naming_and_uses_existing_cas(monkeypatch):
    future = Future()
    entered = Event()
    original_result = future.result
    def wait(*args, **kwargs):
        entered.set()
        return original_result(*args, **kwargs)
    future.result = wait
    with ThreadPoolExecutor(max_workers=1) as pool:
        task = pool.submit(_worker, monkeypatch, future=future, objects=[{'object_name': 'Object 1'}])
        assert entered.wait(2)
        assert not task.done()
        future.set_result({'status': 'succeeded', 'names': {'o1': 'Bench with backrest'}})
        result, state, writes, events = task.result(timeout=2)
    assert result['status'] == 'succeeded'
    assert state['project_name'] == 'Bench with backrest'
    assert writes == [{'run_id': 'run', 'field': 'project_name', 'expected_value': 'unknown', 'value': 'Bench with backrest'}]
    assert events[0]['raw_usage']['identity']['project_name']['source_label'] == 'CANONICAL_OBJECT_NAMES_FALLBACK'


def test_real_project_does_not_wait_for_naming(monkeypatch):
    future = Future()
    future.result = lambda *_, **__: pytest.fail('Known document name must not wait for unrelated Naming')
    _, state, _, _ = _worker(monkeypatch, project='North Wing', future=future)
    assert state['project_name'] == 'North Wing'


def test_automatic_fallback_cannot_overwrite_manual_project(monkeypatch):
    _, state, writes, _ = _worker(monkeypatch, objects=[{'object_name': 'Bench'}], saved='Owner project')
    assert state['project_name'] == 'Owner project'
    assert writes[0]['expected_value'] == 'unknown'


def test_address_only_yields_to_canonical_object_name(monkeypatch):
    _, state, _, _ = _worker(monkeypatch, project='123 High Street', source_label='ADDRESS_AS_PROJECT_FALLBACK', objects=[{'object_name': 'Bench'}])
    assert state['project_name'] == 'Bench'


def test_naming_failure_does_not_publish_provisional_project(monkeypatch):
    future = Future(); future.set_result({'status': 'failed'})
    result, state, writes, _ = _worker(monkeypatch, future=future, objects=[{'object_name': 'Object 1'}])
    assert result['status'] == 'succeeded'
    assert state['project_name'] == 'unknown'
    assert not writes


@pytest.mark.parametrize('submitted', ['Unknown', ''])
@pytest.mark.parametrize('field', ['project_name','partner','client'])
def test_unknown_identity_projection_and_blank_blur_do_not_write(monkeypatch, submitted, field):
    st.session_state.clear()
    st.session_state.file_review_run_metadata = {field: 'unknown'}
    st.session_state['partner-widget'] = submitted
    monkeypatch.setattr(file_review, 'save_file_review_run_metadata', lambda **_: pytest.fail('No entity or metadata write for a display-only sentinel'))
    file_review._commit_run_metadata('run', field, 'partner-widget')
    assert st.session_state['partner-widget'] == 'Unknown'
    assert st.session_state.file_review_run_metadata[field] == 'unknown'


@pytest.mark.parametrize('name', ['GSPublisherVersion', 'SOLIDWORKS'])
def test_naming_cannot_return_an_export_notice_as_a_product(name):
    validation = validate_locked_name_mapping([{'object_id':'o1'}], {'names':[{
        'object_id':'o1', 'name_en':name, 'name_original':'',
    }]})
    assert any(row.get('reason') == 'document_boilerplate' for row in validation['violations'])


@pytest.mark.parametrize('notice', ['Формат A3', 'Формат А3', 'Format: A3', 'Paper size A3', 'Sheet format A2', 'Масштаб 1:5', 'Scale 1:10', 'Created with SketchUp', 'Exported by AutoCAD'])
def test_drawing_administration_is_not_document_identity(notice):
    assert is_document_boilerplate(notice)


def _subject_ocr(*, combined=False, subject='Adda', pages=4, views=None):
    views = views or ['Общий вид','Фронтальный вид','Вид сбоку','Вид сверху']
    blocks=[]
    for page in range(1,pages+1):
        items=[(subject,(1100,800,1160,820)),(views[page-1],(1080,830,1250,855))]
        if combined:
            items=[(f'{subject} {views[page-1]}',(1080,800,1250,855))]
        items.append(('Формат A3',(1400,970,1550,995)))
        for text,b in items:
            blocks.append({'page_number':page,'text':text,'bbox':dict(zip(('top_left_x','top_left_y','bottom_right_x','bottom_right_y'),b))})
    return {'evidence':{'text_blocks':blocks}}


@pytest.mark.parametrize('combined',[False,True])
def test_adda_common_subject_wins_over_view_captions_and_a3_footer(combined):
    ocr=_subject_ocr(combined=combined)
    before=deepcopy(ocr)
    project=derive_document_identity_from_ocr(ocr)['identity']['project_name']
    assert project['value']=='Adda'
    assert project['source_label']=='REPEATED_TITLE_BLOCK_SUBJECT'
    assert ocr==before


def test_one_sheet_view_cannot_become_a_document_project():
    result=derive_document_identity_from_ocr(_subject_ocr(combined=True,pages=1))
    assert result['identity']['project_name']['value']=='unknown'


def test_explicit_project_a3_remains_valid_and_overrides_repeated_subject():
    ocr=_subject_ocr()
    ocr['evidence']['text_blocks'].append({'page_number':1,'text':'Project | A3'})
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value']=='A3'


def test_different_view_subjects_without_majority_remain_unresolved():
    ocr=_subject_ocr()
    for block in ocr['evidence']['text_blocks']:
        if block['page_number']>2 and block['text']=='Adda':block['text']='Other model'
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value']=='unknown'


def test_view_caption_must_be_attached_to_the_subject_not_just_on_same_page():
    ocr=_subject_ocr()
    for block in ocr['evidence']['text_blocks']:
        if block['text']=='Adda':
            block['bbox']['top_left_x']=300
            block['bbox']['bottom_right_x']=400
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value']=='unknown'


def test_visual_format_role_cannot_claim_a3_as_project():
    identity=unknown_document_identity()
    identity['project_name']={'value':'A3','source_page':1,'source_corner':'bottom_right','source_label':'Format'}
    audit = {}
    result = validate_document_identity(identity, allowed_pages={1}, allowed_corners={'bottom_right'}, field_audit=audit)
    assert result['project_name'] == unknown_document_identity()['project_name']
    assert 'non-identity' in audit['project_name']['error']


def test_owner_accepted_lf1_fallback_is_unchanged():
    assert project_name_from_objects(['Bus seat','seating'])=='Bus seat, seating'


@pytest.mark.parametrize('field',['project_name','partner','client'])
def test_pending_unknown_is_capitalized_without_changing_internal_sentinel(field):
    assert file_review._metadata_display_value(field,'unknown')=='Unknown'
    assert file_review._metadata_display_value(field,'A3')=='A3'


@pytest.mark.parametrize('subject', ['Orion', 'Mira 24', 'Линия', 'ארון'])
@pytest.mark.parametrize('combined', [False, True])
def test_common_subject_rule_does_not_depend_on_any_specific_project_name(subject, combined):
    ocr = _subject_ocr(subject=subject, combined=combined,
                       views=['General view', 'Front view', 'Side view', 'Top view'])
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == subject


def test_identical_repeated_view_caption_is_not_document_wide_subject_evidence():
    ocr = _subject_ocr(subject='Orion', views=['Front view'] * 4)
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == 'unknown'


def test_uploaded_filename_cannot_supply_the_subject():
    ocr = _subject_ocr(subject='Orion')
    ocr['file_name'] = 'Unrelated customer.pdf'
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == 'Orion'


@pytest.mark.parametrize('subject', ['Orion', 'Mira 24', 'Линия', 'ארון'])
def test_common_subject_inside_ocr_html_table_cell(subject):
    ocr = _subject_ocr(subject=subject, combined=True)
    for block in ocr['evidence']['text_blocks']:
        if block['text'].startswith(subject):
            block['block_type'] = 'table'
            block['text'] = ('<table><tr><td>Лист 1</td><td rowspan="3"><b>'
                             + block['text'].replace(' ', '</b><br/><b>', 1)
                             + '</b></td><td>Масштаб</td></tr></table>')
    original = deepcopy(ocr)
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == subject
    assert ocr == original


@pytest.mark.parametrize('role', ['Копировал', 'Checked by', 'Approved by:', 'Drawn by'])
def test_empty_drafting_role_is_not_a_project_title(role):
    assert is_document_boilerplate(role)
    ocr = {'evidence': {'text_blocks': [{'page_number': 1, 'text': role,
            'bbox': {'top_left_x': 100, 'top_left_y': 900,
                     'bottom_right_x': 300, 'bottom_right_y': 950}}]}}
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == 'unknown'


def test_unlabelled_author_cell_cannot_become_a_project_from_html_expansion():
    ocr = _subject_ocr(subject='Orion', combined=True, pages=1)
    ocr['evidence']['text_blocks'][0]['text'] = ('<table><tr><td>Лист 1</td>'
            '<td>Example Person</td><td>Orion Front view</td></tr></table>')
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == 'unknown'


@pytest.mark.parametrize('title', ['Orion Front view', 'Линия Вид сбоку'])
def test_raw_html_table_is_not_a_generic_document_title(title):
    ocr = {'evidence': {'text_blocks': [{'page_number': 1,
            'text': '<table><tr><td>' + title + '</td></tr></table>',
            'bbox': {'top_left_x': 100, 'top_left_y': 900,
                     'bottom_right_x': 300, 'bottom_right_y': 950}}]}}
    assert derive_document_identity_from_ocr(ocr)['identity']['project_name']['value'] == 'unknown'
