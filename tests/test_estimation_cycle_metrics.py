from concurrent.futures import Future
import re
import pytest

from streamlit.testing.v1 import AppTest

from screens import objects
from ui.objects_pricing import cycle_metrics_html


@pytest.mark.parametrize("count", [1, 4, 5, 8, 12, 40])
def test_dashboard_keeps_four_readings_per_line(count):
    ready = {f"{n:02}": 92.95 + n for n in range(count)}
    rows = [{"object_key": key, "status": "completed"} for key in ready]
    html = cycle_metrics_html(rows, elapsed=92.4, ready_seconds=ready, running=False, cost_usd=.083448,
                              diagnostics={"phases": {"Front": {"seconds": 12.17}, "Understanding": {"seconds": 24.49}}})
    lines = [re.sub("<[^>]+>", "", line) for line in html.split("<br>")]
    assert lines[0] == "T:92s TC:8c U:24s F:12s"
    assert len(lines) == 1 + (count + 3) // 4
    assert all(len(line.split(" ")) == 4 for line in lines[:-1])
    assert " ".join(lines[1:]) == " ".join(f"R{i+1}:{92+i}s" for i in range(count))


@pytest.mark.parametrize("usd,expected", [(0, 0), (.00999, 0), (.01, 1), (.29, 29), (1.239, 123)])
def test_dashboard_shows_whole_cents(usd, expected):
    html = cycle_metrics_html([], elapsed=0, ready_seconds={}, running=False, cost_usd=usd)
    assert f"TC:<strong>{expected}c</strong>" in html


@pytest.mark.parametrize('failed', [False, True])
@pytest.mark.parametrize('completion', ['before_prepare', 'after_prepare'])
def test_worker_finishing_away_discards_prepared_progress_before_return(monkeypatch, failed, completion):
    """File Review can prepare seeds while the unconsumed Future is already done."""
    class Session(dict):
        __getattr__ = dict.__getitem__
        __setattr__ = dict.__setitem__

    future = Future()
    def finish():
        if failed:
            future.set_exception(RuntimeError('fixture failure'))
        else:
            future.set_result({'estimate_id': 'estimate', 'estimation': {'status': 'completed'}})
    if completion == 'before_prepare':
        finish()
    state = Session(current_estimate_id='estimate', estimation_batch_future=future,
                    objects_estimation_future_id='estimate', objects_estimation_cycles={})
    monkeypatch.setattr(objects.st, 'session_state', state)
    monkeypatch.setattr(objects, 'invalidate_object_detail_cache', lambda *_: None)
    state.objects_navigation_ready = {
        'company_id': 'company', 'run_id': 'run', 'estimate_id': 'estimate',
        **objects.prepare_objects_navigation_state(
            company_id='company', run_id='run', estimate_id='estimate',
            seed_rows=[{'object_key': 'one', 'status': 'running', 'progress_percent': 45}]),
    }
    if completion == 'after_prepare':
        finish()
    objects._consume_estimation_future()
    assert objects._consume_prepared_objects_navigation_state(
        company_id='company', run_id='run', estimate_id='estimate') is None
    if not failed:
        assert 'estimate' in state.objects_estimation_cache_dirty
    else:
        assert state.estimation_terminal_failures['estimate'] == 'fixture failure'


def _mount_objects_table():
    import streamlit as st
    from screens import objects

    st.session_state.current_estimate_id = "estimate"
    objects._start_prepared_estimation_launch()
    objects._consume_estimation_future()
    objects._render_objects_table_content(
        estimate_id="estimate",
        run_id="run",
        screen_state=objects.ObjectsScreenState(
            objects.prepared_objects_data_from_seed_rows(st.session_state.test_rows)
        ),
    )


def test_cycle_reports_first_active_review_per_object_and_total_cost(monkeypatch):
    from html.parser import HTMLParser
    from urllib.parse import urlsplit, parse_qs
    def active_reviews(markup):
        class Links(HTMLParser):
            def __init__(self):super().__init__();self.links=[]
            def handle_starttag(self,tag,attrs):
                attrs=dict(attrs)
                if tag=='a' and 'objects-pricing-review-button' in attrs.get('class','').split():
                    self.links.append(attrs)
        parsed=Links();parsed.feed(markup)
        for link in parsed.links:
            url=urlsplit(link['href'])
            assert url.scheme=='https' and url.netloc
            assert parse_qs(url.query)['screen']==['object_detail']
            assert link['target']=='_top'
        return parsed.links
    tick = [101.0]
    future = Future()
    monkeypatch.setattr(objects, "perf_counter", lambda: tick[0])
    monkeypatch.setattr(objects, "submit_prepared_estimation_job", lambda **_: future)
    monkeypatch.setattr(objects, "submit_object_detail_prefetch", lambda **_: Future())
    # This test injects prepared presentation snapshots independently of the
    # synthetic worker. Real terminal invalidation has separate cache tests.
    monkeypatch.setattr(objects, "invalidate_object_detail_cache", lambda *_: None)
    app = AppTest.from_function(_mount_objects_table)
    app.session_state.objects_estimation_launch_request = {
        "estimate_id": "estimate", "run_id": "run", "company_id": "company",
        "file_name": "drawing.pdf", "file_bytes": b"pdf", "cycle_started_at": 100.0,
    }
    a = {"object_key": "a", "name": "Base & drawers", "status": "running", "quantity": 1}
    b = {"object_key": "b", "name": "Tall cabinet", "status": "pending", "quantity": 1}
    app.session_state["test_rows"] = [b, a]

    def render():
        app.run()
        assert not app.exception
        return next(item.value for item in app.markdown if 'aria-label="Estimation cycle"' in item.value)

    html = render()
    assert "T:<strong>1s" in html and "TC:<strong>Pending" in html
    assert "R1:<strong>—" in html
    assert "R2:<strong>—" in html
    assert not active_reviews(html)

    tick[0] = 107.25
    a["status"] = "review_required"
    app.session_state["test_rows"] = [a, b]
    waiting = render()
    assert "R1:<strong>7s" in waiting and len(active_reviews(waiting)) == 1
    assert "Estimating" not in waiting.split("Base &amp; drawers", 1)[-1].split("Tall cabinet", 1)[0]
    app.session_state["object_detail_data_cache"] = {("estimate", "a"): {"quantity": 1}}
    html = render()
    assert "R1:<strong>7s" in html
    assert "R2:<strong>—" in html
    assert len(active_reviews(html)) == 1

    tick[0] = 115.5
    b["status"] = "completed"
    app.session_state["object_detail_data_cache"] = {
        ("estimate", "a"): {"quantity": 1}, ("estimate", "b"): {"quantity": 1},
    }
    app.session_state["test_rows"] = [a, b]
    future.set_result({"estimate_id": "estimate", "estimation": {"status": "completed"}, "cost_usd": 0.2119})
    html = render()
    assert "T:<strong>15s" in html and "TC:<strong>21c</strong>" in html
    assert "R1:<strong>7s" in html
    assert "R2:<strong>15s" in html
    assert len(active_reviews(html)) == 2

    tick[0] = 200.0
    assert render() == html

    # A ready receipt must not survive a later active row in the real view.
    tick[0] = 205.0
    a['status'] = 'running'
    app.session_state['test_rows'] = [a, b]
    html = render()
    assert 'T:<strong>105s' in html
    assert 'R1:<strong>—' in html and 'R2:<strong>15s' in html
    tick[0] = 210.0
    a['status'] = 'completed'
    app.session_state['test_rows'] = [a, b]
    html = render()
    assert 'T:<strong>110s' in html and 'R1:<strong>110s' in html


def test_missing_usage_and_failed_object_are_not_reported_as_zero_or_ready():
    html = cycle_metrics_html(
        [{"object_key": "a", "name": "Base", "status": "failed"},
         {"object_key": "delivery", "name": "Delivery", "status": "completed"}],
        elapsed=4, ready_seconds={}, cost_usd=None, running=False,
    )
    assert "TC:<strong>—" in html
    assert "R1:<strong>Failed" in html
    assert "Delivery" not in html


def test_cycle_reopens_timing_when_a_later_render_resumes_work():
    from use_cases.estimation_progress import EstimationCycle
    cycle = EstimationCycle(started_at=100, worker_finished=True)
    assert cycle.observe(110, ready_ids=['a'], all_terminal=True) == 10
    assert cycle.observe(120, ready_ids=[], all_terminal=False) == 20
    assert cycle.total_seconds is None and cycle.ready_seconds == {}
    assert cycle.observe(135, ready_ids=['a'], all_terminal=True) == 35
    assert cycle.ready_seconds == {'a': 35}
    assert cycle.observe(200, ready_ids=['a'], all_terminal=True) == 35


def test_active_row_cannot_display_a_remembered_ready_time_and_labels_are_unbounded():
    rows = [{'object_key': f'{i:02}', 'name': f'Long object name {i}', 'status': 'completed'} for i in range(1, 13)]
    rows[0]['status'] = 'running'
    html = cycle_metrics_html(rows, elapsed=20, ready_seconds={'01': 10, '12': 19}, cost_usd=.2, running=True)
    assert 'R1:<strong>—</strong>' in html
    assert 'R12:<strong>19s</strong>' in html
    assert 'Long object name' not in html
