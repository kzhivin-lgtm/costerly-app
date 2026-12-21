"""The QA dashboard should expose an early failure without waiting for peers or leaking inputs."""
import json
from concurrent.futures import Future
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from agents import anthropic_adapter as adapter, estimation_v4_1_material_facts_agent as gateway
from observability import runtime as sink
from ui.objects_pricing import cycle_metrics_html
from use_cases import estimation_parts_check_runtime as pc, estimation_progress as progress
from use_cases.estimation_diagnostics import CalculationTrace
from use_cases.labor9 import PILOT_VERSION, DOCUMENT_VERSIONS, runtime92


@pytest.fixture
def trace(monkeypatch):
    entries = []
    monkeypatch.setattr(sink, "_enqueue", entries.append)
    return CalculationTrace("estimate", "run", "company"), entries


def render(snapshot):
    return cycle_metrics_html([], elapsed=1, ready_seconds={}, running=True,
                              cost_usd=None, diagnostics=snapshot)


@pytest.mark.parametrize("reason,label", [
    ("deadline", "Time limit reached"), ("transport_timeout", "Network timeout"),
    ("connection", "Connection error"), ("http_429", "HTTP 429"),
    ("http_529", "HTTP 529"),
])
def test_error_visible_while_peer_active(monkeypatch, trace, reason, label):
    diagnostics, entries = trace
    req = httpx.Request("POST", "https://example.invalid")
    sent = []
    def send(client, *, timeout_seconds, **kwargs):
        sent.append((timeout_seconds, client.timeout, client.max_retries))
        if reason == "deadline":
            raise gateway.RequestDeadlineExceeded("private")
        try:
            if reason == "transport_timeout":
                raise anthropic.APITimeoutError(req)
            if reason == "connection":
                raise anthropic.APIConnectionError(request=req)
            raise anthropic.APIStatusError("private", response=httpx.Response(
                int(reason[-3:]), request=req), body=None)
        except anthropic.APIError as exc:
            raise RuntimeError("private") from exc

    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: SimpleNamespace(with_options=SimpleNamespace))
    monkeypatch.setattr(gateway, "_create_message_with_hard_timeout", send)
    invoke = pc._request_provider("company", "run", "estimate", "private.pdf", [],
                                  version=PILOT_VERSION, diagnostics=diagnostics)
    diagnostics.request_started("labor93_understanding:first", 180, "model")
    diagnostics.request_started("labor95_front:first", 120, "model")
    token = progress.begin_estimate_progress("estimate", ["first","second"], diagnostics=diagnostics)
    try:
        assert progress.active_diagnostics("other", "run", "estimate") is None
        assert progress.active_diagnostics("company", "other", "estimate") is None
        with pytest.raises(pc.PartsCheckRequestError) as failed:
            invoke("labor93_understanding:second", dict(model="model",messages=["private"]), dict)
        assert failed.value.reason == reason and failed.value.usage_unavailable
        assert sent == [(180,180,0)]
        snapshot = progress.active_diagnostics("company", "run", "estimate")
        assert not snapshot["finished"] and snapshot["phases"]["Front"]["running"] == 1
        assert snapshot["phases"]["Understanding"]["running"] == 1
        assert label in render(snapshot) and "Pending" in render(snapshot)
        assert "private" not in json.dumps([entries,snapshot])
        last = entries[-1]
        assert last["status"] == "error" and last["metadata"]["error_type"] == reason
        assert last["metadata"]["limit_seconds"] == 180 and last["duration_ms"] >= 0
        assert last["metadata"]["estimate_id"] == "estimate"
    finally:
        progress.finish_estimate_progress("estimate", token)
        progress.clear_estimate_progress("estimate")


def test_limits_and_reopen(monkeypatch, trace):
    diagnostics, entries = trace
    assert {"labor10", "labor10.1", "labor10.2"} <= set(DOCUMENT_VERSIONS)
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: SimpleNamespace(with_options=SimpleNamespace))
    sent = []
    def send(client, *, timeout_seconds, **kwargs):
        sent.append((client.timeout,timeout_seconds,client.max_retries))
        raise RuntimeError("private")
    monkeypatch.setattr(gateway, "_create_message_with_hard_timeout", send)
    for version, stage in [(PILOT_VERSION,"labor95_front:one"), (PILOT_VERSION,"labor93_review:1"),
                           ("labor10","labor93_understanding:one")]:
        invoke = pc._request_provider("co","r","e","f",[],version=version,diagnostics=diagnostics)
        with pytest.raises(pc.PartsCheckRequestError):
            invoke(stage,dict(model="model"),dict)
    assert sent == [(120,120,0)] * 3
    diagnostics.finish("RuntimeError")
    saved = dict(status="failed", raw_usage={"diagnostics":diagnostics.snapshot()})
    monkeypatch.setattr(pc, "_reports", lambda *a:[saved])
    cost, result = pc.saved_cycle_metrics(client=None, company_id="co", run_id="r", estimate_id="e")
    assert cost is None and "Request failed" in render(result)
    saved["raw_usage"] = dict(request_stage="labor93_understanding:one",request_error="RuntimeError")
    _, old = pc.saved_cycle_metrics(client=None, company_id="co", run_id="r", estimate_id="e")
    assert "Understanding" in render(old) and "Time limit" not in render(old)


def test_out_of_order_failure_cancels_queued_work(monkeypatch, tmp_path):
    pdf = tmp_path / "stub"
    pdf.write_bytes(b"offline")
    monkeypatch.setattr(runtime92, "_cards", lambda *a:{k:dict(quantity=1) for k in ["one","two"]})
    monkeypatch.setattr(runtime92.detection_input, "build", lambda *a,**kw:[(dict(evidence={},media=[]),{})])
    monkeypatch.setattr(runtime92.front_ai, "planes", lambda *a:[])
    monkeypatch.setattr(runtime92.detection_input, "selected_pages", lambda *a:{})
    class Pool:
        def __init__(self, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def submit(self, fn, *args):
            job = Future()
            if fn == runtime92._read_item and args[1] == "two":
                job.set_exception(RuntimeError("early"))
            else:
                # Pending jobs may be cancelled. Waiting on them would hide the known failure.
                job.result = lambda *a:pytest.fail("blocked on a pending job")
                pending.append(job)
            return job
    pending = []
    monkeypatch.setattr(runtime92, "ThreadPoolExecutor", Pool)
    with pytest.raises(RuntimeError, match="early"):
        runtime92.build_report(pdf=pdf,registry={},inputs=[],company="co",run="r",user="u",
                               event_id="event",invoke=None)
    assert pending and all(job.cancelled() for job in pending)


def test_duration_is_wall_time_and_sink_failure_is_nonfatal(monkeypatch,trace):
    from use_cases import estimation_diagnostics
    diagnostics, entries = trace
    times = iter([10,11,12,15,16,17,18])
    monkeypatch.setattr(estimation_diagnostics,"perf_counter",lambda:next(times))
    diagnostics.request_started("labor93_understanding:a",180,"model")
    diagnostics.request_started("labor93_understanding:b",180,"model")
    diagnostics.response_received("labor93_understanding:b","end_turn")
    diagnostics.request_finished("labor93_understanding:b")
    diagnostics.request_finished("labor93_understanding:a")
    assert diagnostics.snapshot()["phases"]["Understanding"]["seconds"] == 6
    assert any(e["event_name"] == "server.calculation.response_received" for e in entries)
    monkeypatch.setattr(sink,"_enqueue",lambda _: (_ for _ in ()).throw(OSError("sink")))
    diagnostics.finish()
    assert diagnostics.snapshot()["finished"] and diagnostics.failure is None
