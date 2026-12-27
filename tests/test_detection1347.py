"""Behavior of the 13.4.7 handoffs on local evidence. No network."""
from concurrent.futures import Future
import json
from types import SimpleNamespace

import numpy as np
import pytest

from agents import anthropic_adapter as adapter, detection_coordinate_ocr as rapid
from agents import island_checks as checks, island_classification as classification
from agents.island_envelopes import finish_dimensions
from agents.island_inventory import issue_ids
from island_fixture import card, image, mock_response, sheet


def test_slow_worker_does_not_expire_queue_or_drop_finished_pages(monkeypatch):
    job = rapid.CoordinateOCR()
    job.enabled = job.available = True
    slow, ready, queued = Future(), Future(), Future()
    ready.set_result(((100, 100), []))
    job.pending = {slow: 1, ready: 2, queued: 3}
    job.queued = dict.fromkeys((1, 2, 3), 0)
    job.started = {1: 10., 2: 20.}
    monkeypatch.setattr(rapid, 'time', SimpleNamespace(perf_counter=lambda: 60.))
    real_wait = rapid.wait

    def advance(tasks, timeout, **kw):
        if timeout:
            assert set(tasks) == {queued}
            queued.set_result(((100, 100), []))
        return real_wait(tasks, timeout=0, **kw)

    monkeypatch.setattr(rapid, 'wait', advance)
    _, audit = job.collect([dict(page_number=n, dimensions=dict(width=100, height=100)) for n in (1, 2, 3)])
    assert audit['pages_completed'] == [2, 3]
    assert audit['pages_unavailable'] == {1: 'timeout'}
    assert audit['timeouts'][1] == dict(state='running', reason='page_limit', queue_seconds=10., active_seconds=50.)


def test_rapid_collection_limit_records_queue_separately(monkeypatch):
    job = rapid.CoordinateOCR()
    job.enabled = job.available = True
    job.pending = {Future(): 1, Future(): 2}
    job.queued = {1: 10., 2: 10.}
    job.started = {1: 78.}
    monkeypatch.setattr(rapid, 'time', SimpleNamespace(perf_counter=lambda: 80.))
    monkeypatch.setattr(rapid, '_COLLECTION_LIMIT', 0.)
    _, audit = job.collect([])
    assert audit['timeouts'][1]['active_seconds'] == 2.
    assert audit['timeouts'][2] == dict(state='queued', reason='collection_limit', queue_seconds=70., active_seconds=0.)


def test_blank_duplicate_cannot_veto_an_edge_or_trigger_growth():
    ink = np.zeros((180, 180), dtype=bool)
    ink[20:120, 110:120] = True
    ink[25:45, 129:140] = True
    first = dict(id='a', box=[128, 25, 140, 45], text='80')
    second = dict(id='b', box=[128, 50, 140, 70], text='80')
    page = dict(cr={}, ev=[first, second])
    v = card()
    assert finish_dimensions([v], page, {0: None}, [], ink=ink)
    assert v['bbox'] == [20, 20, 140, 120] and v['core_bbox'][2] == 120
    assert v['ev'] == ['a', 'b']
    second['text'] = '81'
    assert not finish_dimensions([card()], page, {0: None}, [], ink=ink)
    page['ev'] = [second]
    assert not finish_dimensions([card()], page, {0: None}, [], ink=ink)


def test_only_one_zone_for_the_same_heading_in_a_frame():
    frame = [10, 10, 350, 80]
    ev = [dict(id='a', box=[30, 30, 120, 50])]
    signals = [('missing', ev[0]['box'], [], [])]
    assert checks._same_heading(frame, signals, dict(ev=ev))
    ev.append(dict(id='b', box=[200, 30, 270, 50]))
    assert not checks._same_heading(frame, signals, dict(ev=ev))


def test_covered_hint_overrule_only_locally_and_preserve_bad_id_rejection():
    page = dict(p=1, size=(400, 300), cr={'c1': dict(box=[15, 15, 124, 124])}, ev=[])
    target = dict(before=sheet(), cr=['c1'], evidence=[], reasons=['missing'], box=[10, 10, 130, 130])
    answer = dict(patch=sheet(card(), excluded=[dict(region_id='c1', why='padding')]))
    result = checks.checked_patch(answer, target, page, {}, [])
    assert not result['excluded'] and result['islands'][0]['cr'] == ['c1']
    answer['patch']['excluded'][0]['region_id'] = 'missing'
    with pytest.raises(ValueError, match='unknown candidate'):
        checks.checked_patch(answer, target, page, {}, [])


def test_unknown_retains_only_a_corroborated_stamp_and_its_role(monkeypatch):
    monkeypatch.setattr(adapter, 'get_anthropic_client', lambda: object())
    ev = [dict(box=[24, 30, 52, 49], text="DATE"), dict(box=[49, 60, 80, 72], text="SHEET")]
    pages = {1: dict(size=(400, 300), ev=ev)}
    report = {}
    blocks = sheet(card('title_block'), card('title_block', b=[140, 20, 235, 120]))

    def stream(client, **kw):
        numbers = [json.loads(x["text"])["n"] for x in kw['messages'][0]['content'][::2]]
        return mock_response(dict(rows=[[n, 'unknown'] for n in numbers]), kw['model'])

    indexed = issue_ids([blocks], classify=lambda rows:
                        classification.classify_islands(rows, pages, [image()], stream, report))
    first, second = indexed.values()
    assert (first['t'], first['role'], second['t']) == ('title_block', 'Document Context', 'unknown')
    assert report['classification']['kept_title_blocks'] == [next(iter(indexed))]


def test_caption_inside_tight_core_uses_the_existing_raster():
    view = card(p=1)
    ev = [dict(box=b, text=t) for b, t in (
        ([44, 100, 92, 117], 'חתך B-B'), ([49, 64, 90, 70], 'plan'),
        ([75, 110, 130, 120], 'top view'), ([24, 24, 75, 36], 'wood'))]
    item, = classification.crops({'a': view}, {1: dict(size=(400, 300), ev=ev)}, [image()])
    row = classification.numbered_crop(item, 1)
    assert json.loads(row['text'])['margin_text'] == [['חתך B-B', [24, 80, 72, 97]]]
