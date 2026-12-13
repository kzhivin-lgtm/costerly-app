"""Bounded printed-item requests, separate evidence and durable prior decisions."""
import json
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator

from agents import detection_item_review as review
from agents import detection_ordinary_membership as membership
from observability.runtime import MembershipRequestRejected


def row(fact, role="depiction"):
    return dict(role=role, fact=fact, feature="recessed panels")


def slots(n, count=2):
    return {f"view-{i:03d}": [f"SF{i:02d}{j:03d}" for j in range(count)] for i in range(n)}


@pytest.mark.parametrize("n", range(1, 7))
def test_local_citations_only_and_fixed_size(n):
    facts = slots(n, 41)
    schema = review.owner_schema(list(facts), facts)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    answer = {v: row(ids[-1]) for v, ids in reversed(list(facts.items()))}
    assert validator.is_valid(answer)
    assert not validator.is_valid({})
    assert not validator.is_valid(dict(answer, extra=row("unknown")))
    assert set(schema["properties"]) == set(schema["required"]) == facts.keys()
    assert not schema["additionalProperties"]
    for v, fields in schema["properties"].items():
        assert set(fields["required"]) == fields["properties"].keys() == {"role", "fact", "feature"}
        assert not fields["additionalProperties"]
        assert set(fields["properties"]["fact"]["enum"]) == {"", *facts[v]}
    rows, receipt = review.decode_owner_answer(json.dumps(answer), schema)
    assert receipt == {"status": "end_turn"}
    assert {r["view"]: r["fact"] for r in rows} == {v: refs[-1] for v, refs in facts.items()}
    if n > 1:
        answer["view-000"]["fact"] = facts["view-001"][0]
        assert not validator.is_valid(answer)
        rows, receipt = review.decode_owner_answer(json.dumps(answer), schema)
        assert len(rows) == n-1 and receipt["invalid_views"] == ["view-000"]


@pytest.mark.parametrize("count", [39, 40, 41])
def test_bounded_local_facts_plus_one_adjacent_caption(count):
    facts = [dict(fact_id=str(i), text=str(i), bbox=dict(top_left_x=i, top_left_y=0,
                  bottom_right_x=i+1, bottom_right_y=1)) for i in range(count)]
    local = review.view_facts(dict(source_facts=facts))
    assert len(local) == min(count, 40)
    local["adjacent"] = {}
    schema = review.owner_schema(["v"], {"v": local})
    assert len(schema["properties"]["v"]["properties"]["fact"]["enum"]) == min(count, 40)+2


def test_bad_slots_never_overwrite_other_views():
    refs = dict(a=["sa"], b=["sb"], c=[])
    schema = review.owner_schema(list(refs), refs)
    good = json.dumps(row("sa"))
    raw = '{"a":' + good + ',"a":' + good + ',"b":' + json.dumps(row("sb")) + ',"x":{}}'
    rows, receipt = review.decode_owner_answer(raw, schema)
    assert rows == [dict(row("sb"), view="b")]
    assert receipt["invalid_views"] == ["a", "c"] and receipt["extra_view_count"] == 1
    for invalid in (row("sb"), row(""), row("sa", "unknown"), dict(row("sa"), feature=None),
                    dict(row("sa"), view="b"), {}, None):
        answer = dict(a=invalid, b=row("sb"), c=row("", "uncertain"))
        rows, receipt = review.decode_owner_answer(json.dumps(answer), schema)
        assert receipt["invalid_views"] == ["a"]
        assert [r["view"] for r in rows] == ["b", "c"]


@pytest.mark.parametrize("stops", [
    ("end_turn",), ("max_tokens", "end_turn"), ("max_tokens", "max_tokens"),
    ("refusal",), ("max_tokens", "refusal"), ("rejected",), ("max_tokens", "rejected"),
])
def test_review_output_budget_and_local_rejection(monkeypatch, stops):
    calls, audit = [], []
    def stream(client, **kwargs):
        stop = stops[len(calls)]
        calls.append(kwargs)
        if stop == "rejected":
            raise MembershipRequestRejected("HTTP 400", {"http_status": 400}, {})
        return SimpleNamespace(id="test", stop_reason=stop), {}
    def text(response):
        assert response.stop_reason == "end_turn"
        return json.dumps({"a": row("sa")})
    adapter = membership.adapter
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: None)
    monkeypatch.setattr(adapter, "create_claude_message_streamed", stream)
    monkeypatch.setattr(adapter, "extract_text_from_claude_response", text)
    monkeypatch.setattr(adapter, "summarize_detection_provider_call", lambda **kw: {"output_tokens": 123})
    schema = review.owner_schema(["a"], {"a": ["sa"]})
    rows, receipt = membership.read_item_views({"model": "stub"}, [], "same question", [4], schema, audit.append)
    assert [c.pop("max_tokens") for c in calls] == [4096, 8192][:len(stops)]
    assert calls[0] == calls[-1] and all(c["membership_stage"] == "printed_item_review" for c in calls)
    assert [r["stop_reason"] for r in audit] == [s for s in stops if s != "rejected"]
    assert all(r["attempt"] == i+1 and r["output_tokens"] == 123 for i, r in enumerate(audit))
    assert receipt["attempts"] == len(stops)
    if stops[-1] == "rejected":
        assert receipt["membership_request"]["http_status"] == 400
    assert bool(rows) == (stops[-1] == "end_turn")


def test_recheck_only_selects_disputed_slots_and_preserves_other_proof():
    def fact(key, text, x):
        return dict(fact_id=key, text=text, page_number=1, bbox=dict(
            top_left_x=x, top_left_y=10, bottom_right_x=x+20, bottom_right_y=20))
    views = dict.fromkeys("abc", (1, "elevation"))
    blocks = [b for v in views for b in ({"text":f"Object View {v}, PDF page 1"},{"type":"image"})]
    usage = dict(cross_sheet_review={"pairs":[]}, dimension_inventory=[],
                 drawing_text={"page_readings":[fact("title","Item number:",1),fact("mark","7",26)]},
                 proof_graph_components=[{"visual_group_ids":[v]} for v in views],
                 view_evidence_packages=[dict(visual_group_id=v, source_facts=[fact("s"+v,"Elevation "+v,1)])
                                         for v in views])
    calls = []
    def read(images, handoff, pages, schema):
        calls.append(schema["required"])
        if len(calls) == 1:
            return review.decode_owner_answer(json.dumps(dict(a=row("sa"), b=row("sb"),
                                              c=row("sc", "other"))), schema)
        assert all('"s'+v+'"' in handoff for v in views)
        assert schema["properties"]["c"]["properties"]["fact"]["enum"] == ["", "sc"]
        return review.decode_owner_answer(json.dumps(dict(c=row("sa"))), schema)
    edges, audit = review.review_split_items(usage=usage, request={"messages":[{"content":blocks+[{}]}]},
                     views=views, canonical={v:v for v in views}, call=read)
    assert calls == [["a", "b", "c"], ["c"]]
    assert len(edges) == 1 and audit[0]["accepted_pairs"] == [["a", "b"]]
    assert audit[0]["views"]["c"]["role"] == "other"
