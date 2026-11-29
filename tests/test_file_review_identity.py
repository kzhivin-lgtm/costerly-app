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
    monkeypatch.setattr(rfq_processing, 'derive_document_identity_from_ocr', lambda _: {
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
def test_unknown_counterparty_projection_and_blank_blur_do_not_write(monkeypatch, submitted):
    st.session_state.clear()
    st.session_state.file_review_run_metadata = {'partner': 'unknown'}
    st.session_state['partner-widget'] = submitted
    monkeypatch.setattr(file_review, 'save_file_review_run_metadata', lambda **_: pytest.fail('No entity or metadata write for a display-only sentinel'))
    file_review._commit_run_metadata('run', 'partner', 'partner-widget')
    assert st.session_state['partner-widget'] == 'Unknown'
    assert st.session_state.file_review_run_metadata['partner'] == 'unknown'


@pytest.mark.parametrize('name', ['GSPublisherVersion', 'SOLIDWORKS'])
def test_naming_cannot_return_an_export_notice_as_a_product(name):
    validation = validate_locked_name_mapping([{'object_id':'o1'}], {'names':[{
        'object_id':'o1', 'name_en':name, 'name_original':'',
    }]})
    assert any(row.get('reason') == 'document_boilerplate' for row in validation['violations'])
