"""Offline controls for covered evidence, application outcomes and SDK retries."""

import gzip
import json
from pathlib import Path

import anthropic
import httpx
import pytest
from island_fixture import card

from agents import anthropic_adapter as adapter
from agents.island_checks import merge_duplicates
from agents.island_envelopes import finish_dimensions
from observability import model_archive, model_calls, runtime


@pytest.mark.parametrize(
    "fragment,expected", [(", 15", True), ("15", True), (", 51", False), ("B15", False)]
)
def test_only_nested_numbers_in_same_position_can_pass_a_growth_barrier(
    fragment, expected
):
    view = card()
    line = dict(id="a", box=[130, 42, 198, 60], text="120 15")
    piece = dict(id="b", box=[162, 42, 198, 60], text=fragment)
    rows = [line, piece]
    page = dict(ev=rows, cr={})
    finish_dimensions([view], page, {0: None}, [], labels=rows)
    assert (view["bbox"][2] == 198) is expected
    if expected:
        assert view["ev"] == ["a", "b"]


def test_duplicate_needs_matching_facts_core_and_envelope():
    page = dict(ev=[dict(id="t", box=[50, 50, 70, 70], text="Project")], cr={})
    cards = [card("title_block"), card("title_block", b=(21, 20, 121, 120))]
    assert merge_duplicates(cards, page)
    assert len(cards) == 1 and cards[0]["bbox"] == [20, 20, 121, 120]
    assert cards[0]["ev"] == ["t"]
    for second in (
        card(),
        card("title_block", bbox=[13, 20, 120, 120]),
        card("title_block", b=(30, 20, 120, 120)),
    ):
        assert not merge_duplicates([cards[0], second], page)
    page["ev"].append(dict(id="t2", box=[119, 30, 121, 40], text="Different"))
    assert not merge_duplicates(
        [card("title_block"), card("title_block", b=(18, 20, 118, 120))], page
    )


def _client(send, retries=0):
    return anthropic.Anthropic(
        base_url="https://offline.invalid",
        api_key="never-persist-this",
        max_retries=retries,
        http_client=httpx.Client(
            transport=httpx.MockTransport(send),
            event_hooks={
                "request": [model_calls.http_request],
                "response": [model_calls.http_response],
            },
        ),
    )


def _request():
    return dict(
        model=adapter.CLAUDE_HAIKU_MODEL,
        messages=[dict(role="user", content="private drawing")],
        system="private instructions",
        output_config={},
    )


def test_failed_attempts_do_not_generate_usage_or_leak_content(monkeypatch):
    events = []
    monkeypatch.setattr(runtime, "_enqueue", events.append)
    monkeypatch.setattr(model_archive, "enabled", lambda: False)

    def reject(request):
        return httpx.Response(
            400,
            headers={"request-id": "req_rejected"},
            json={
                "type": "error",
                "error": {
                    "type": "invalid_request_error",
                    "message": "private error data",
                },
            },
        )

    with _client(reject) as client:
        with pytest.raises(RuntimeError):
            adapter.create_claude_message_streamed(client, max_tokens=50, **_request())
        assert adapter._v641_count_input_tokens(client=client, **_request()) is None
    done = [v["metadata"] for v in events if v["event_name"] == "server.model.finished"]
    assert [e["outcome"] for e in done] == ["failed", "local_estimate"]
    assert all(
        e["http_status"] == 400
        and e["request_id"] == "req_rejected"
        and e["provider_error"] == "invalid_request_error"
        and e["total_cost_usd"] is None
        for e in done
    )
    assert "private" not in json.dumps(events) and "never-persist" not in json.dumps(
        events
    )


def test_sdk_retry_is_separate_from_the_final_call(monkeypatch):
    events, requests = [], []
    monkeypatch.setattr(runtime, "_enqueue", events.append)
    monkeypatch.setattr(model_archive, "enabled", lambda: False)

    def send(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(
                429,
                headers={"request-id": "req_retry", "retry-after-ms": "1"},
                json={
                    "type": "error",
                    "error": {"message": "retry", "type": "rate_limit_error"},
                },
            )
        return httpx.Response(
            200,
            headers={"request-id": "req_ok"},
            json={
                "model": adapter.CLAUDE_HAIKU_MODEL,
                "id": "msg_mock",
                "type": "message",
                "role": "assistant",
                "content": [{"type": "text", "text": "{}"}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 10, "output_tokens": 4},
            },
        )

    with _client(send, retries=1) as client:
        adapter.create_claude_message(client, max_tokens=20, **_request())
    statuses = [
        e["metadata"]["http_status"]
        for e in events
        if e["event_name"] == "server.model.http_response"
    ]
    assert statuses == [429, 200]
    (final,) = [
        e["metadata"] for e in events if e["event_name"] == "server.model.finished"
    ]
    assert (
        final["http_attempt"] == 2
        and final["input_tokens"] == 10
        and final["request_id"] == "req_ok"
    )
    assert len({e["metadata"]["call_id"] for e in events}) == 1


def test_archive_is_ephemeral_private_and_qa_only(monkeypatch, tmp_path):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "qa")
    monkeypatch.setenv("RAILWAY_SERVICE_NAME", "costerly-qa")
    monkeypatch.setenv("COSTERLY_PUBLIC_URL", "https://app.costerly.ai/")
    assert not model_archive.enabled()
    monkeypatch.setenv("COSTERLY_PUBLIC_URL", "https://staging.costerly.ai/")
    assert model_archive.enabled()
    root = Path(tmp_path) / "private"
    monkeypatch.setattr(model_archive, "_ROOT", root)
    model_archive._write("a" * 32, {"request": {"system": "drawing"}})
    (item,) = root.iterdir()
    assert not item.stat().st_mode & 0o077
    assert (
        json.loads(gzip.decompress(item.read_bytes()))["request"]["system"] == "drawing"
    )
    monkeypatch.setattr(
        model_archive, "time", lambda: item.stat().st_mtime + 7 * 86400 + 10
    )
    model_archive._clean()
    assert not item.exists()
