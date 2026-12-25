"""Ordinary Membership coverage, locally replayed provider and coordinator."""

from copy import deepcopy
from unittest.mock import MagicMock
import json

from anthropic.types import Message, TextBlock
from jsonschema import Draft202012Validator
import pytest

from agents import detection_membership_coverage as c
from agents import detection_ordinary_membership as m
from agents import detection_item_review
from test_detection_11_7 import primary_request


def answer(standalone=(), uncertain=(), groups=()):
    return dict(
        object_hypotheses=list(groups),
        standalone_view_ids=list(standalone),
        uncertain_view_ids=list(uncertain),
    )


def test_real_schema_has_constant_receipt_cost_and_accepts_independent_items():
    request, _ = primary_request(True)
    schema = request["output_config"]["format"]["schema"]
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    assert not validator.is_valid({"object_hypotheses": []})
    validator.validate(answer(["V7-001", "V7-002"], ["V7-003"]))
    for key in c.FIELDS:
        assert schema["properties"][key] == {"type": "array", "items": {"type": "string"}}
    assert "Omit standalone Views" not in request["system"][0]["text"]
    assert m.is_technical_request(request)


VIEWS = {k: (1 if k in "abr" else 2, "presentation_render" if k == "r" else "elevation") for k in "abcdr"}
IDS = {k: k.upper() for k in VIEWS}


def test_empty_reply_cannot_discard_owned_views_or_create_independent_items():
    report = c.classify(VIEWS, IDS, [["A", "B"], ["C"], ["D"]], answer())
    assert report["status"] == dict(a="grouped", b="grouped", c="missing", d="missing")
    assert not c.nominate(
        report["status"],
        {1: {("a", "b"): "proof"}},
        {"dimension_graph_audit": {"dimension_similarity_candidates": []}},
        IDS,
        VIEWS,
    )


def test_duplicates_unknown_ids_and_unsupported_proposals_are_isolated():
    payload = answer(
        ["a", "a", "b", "other", "r", None], ["c"], [{"group_ids": ["d", "a"], "evidence": [{}]}]
    )
    report = c.classify(VIEWS, IDS, [], payload)
    assert report["invalid_ids"] == 3
    assert report["status"] == dict(a="conflict", b="standalone", c="uncertain", d="unsupported")
    assert report["conflicts"] == ["a"]


def test_cannot_split_or_bridge_existing_groups():
    old = [["A", "B"], ["C"], ["D", "E"]]
    assert c.safe_extension(old, [["A", "B", "C"], ["D", "E"]], {"C"})
    for result in ([["A"], ["B", "C"], ["D", "E"]], [["A", "B", "C", "D", "E"]], [["A", "B"], ["D", "E"]]):
        assert not c.safe_extension(old, result, {"C"})


def test_coverage_uses_one_subset_and_keeps_whole_context_groups():
    content = []
    for v, (page, _) in VIEWS.items():
        content.extend([dict(type="text", text=f"Object View {v}, PDF page {page}"), dict(type="image")])
    content.append(dict(type="text", text="Q1|A=a|B=c\nQ2|A=a|B=d"))
    request = dict(messages=[dict(content=content)], system=[dict(text=c.RULE + "a,b,c,d")])
    before = deepcopy(request)
    subset, scope, pages = c.recovery_request(
        request, [("a", "c")], VIEWS, IDS, [["A", "B"], ["C"], ["D"]], {"c"}
    )
    assert request == before
    assert scope == set("abc") and pages == [1, 2]
    assert len(subset["messages"][0]["content"]) == 7
    assert "Q2|" not in str(subset) and "Object View r" not in str(subset)
    assert subset["system"][0]["text"].endswith("Technical IDs: c")
    linked = dict(group_ids=["a", "c"], evidence=[{}])
    rejected = [dict(group_ids=p, evidence=[{}]) for p in (["a", "b"], ["a", "c", "d"], ["b", "c"])]
    result = c.supplement(
        answer(["d"]), answer(["a"], groups=[linked, *rejected]), {"c"}, scope, [("a", "c")]
    )
    assert result == answer(["d"], groups=[linked])


@pytest.mark.parametrize("mode", ["empty", "timeout", "positive", "standalone", "independent", "confirmed"])
def test_coordinator_single_optional_read_and_no_mutation_of_confirmed_groups(monkeypatch, mode):
    run_coordinator(monkeypatch, mode, focused=False)


@pytest.mark.parametrize("mode", ["timeout", "empty", "positive", "standalone", "local_timeout"])
def test_existing_plan_question_survives_until_proved(monkeypatch, mode):
    run_coordinator(monkeypatch, mode, focused=True)


def run_coordinator(monkeypatch, mode, *, focused):
    a = m.adapter
    views = {"a": (1, "elevation"), "b": (1, "section")}
    content = []
    for vid in views:
        content.extend(
            [
                dict(type="text", text=f"Object View {vid}, PDF page 1"),
                dict(type="image", source={"data": "YQ=="}),
            ]
        )
    content.append(dict(type="text", text="Q1|A=a|B=b"))
    request = dict(
        model="claude-haiku-5-5",
        system=[dict(text="group")],
        messages=[dict(content=content)],
        output_config={
            "format": {
                "schema": {"properties": {"object_hypotheses": {}}, "required": ["object_hypotheses"]}
            }
        },
    )
    if focused:
        request["output_config"]["format"]["schema"]["properties"]["object_hypotheses"] = {
            "items": {
                "properties": {
                    "group_ids": {"items": {"enum": ["a", "b"]}},
                    "evidence": {
                        "items": {
                            "properties": {
                                "source_fact_ids": {
                                    "items": {"enum": ["registry_view:a", "registry_view:b"]}
                                }
                            }
                        }
                    },
                }
            }
        }
    c.add_contract(request, views)
    calls = []

    def stream(client, **req):
        calls.append(req)
        if len(calls) == 1:
            data = answer(["a", "b"]) if mode == "independent" else answer()
        elif len(calls) == 3:
            assert focused and set(req["output_config"]["format"]["schema"]["properties"]) == {"P1"}
            if mode == "local_timeout":
                raise TimeoutError("local reader unavailable")
            data = {
                "P1": dict(
                    verdict="reference", both_visible=True, topology="section A on plan", geometry=""
                )
            }
        elif mode == "timeout":
            raise TimeoutError("offline")
        elif mode == "positive":
            data = answer(groups=[dict(group_ids=["a", "b"], evidence=[{"observation": "joint"}])])
        elif mode == "standalone":
            data = answer(["a", "b"])
        else:
            data = answer()
        return Message.model_construct(
            id="test", content=[TextBlock(type="text", text=json.dumps(data))], stop_reason="end_turn"
        ), {}

    def registry(*, stage_callback, review_hooks):
        review_hooks.membership_inventory(views, {frozenset(views)}, "")
        reply, _ = review_hooks.stream_message(None, **request)
        grouped = mode == "confirmed" or bool(json.loads(reply.content[0].text)["object_hypotheses"])
        comps = [["A", "B"]] if grouped else [["A"], ["B"]]
        usage = dict(
            v5_9_total_provider_duration_seconds=0,
            membership_view_labels={"A": "a", "B": "b"},
            proof_graph_components=[dict(visual_group_ids=g) for g in comps],
            accepted_merge_edges=[],
            view_evidence_packages=[],
            dimension_graph_audit={
                "dimension_similarity_candidates": [
                    dict(group_id_a="A", group_id_b="B", dimension_similarity_score=100, page_a=1, page_b=1)
                ]
            },
        )
        return {}, {}, dict(raw_usage=usage, input_tokens=1, output_tokens=1)

    monkeypatch.setattr(a, "get_anthropic_client", MagicMock())
    monkeypatch.setattr(a, "create_claude_message_streamed", stream)
    monkeypatch.setattr(
        a,
        "summarize_detection_provider_call",
        lambda **kw: dict(
            input_tokens=3, output_tokens=2, input_cost_usd=0, output_cost_usd=0, total_cost_usd=0
        ),
    )
    monkeypatch.setattr(m, "dimension_recovery_edges", lambda *args: ([], []))
    monkeypatch.setattr(detection_item_review, "review_split_items", lambda **kw: ([], []))
    monkeypatch.setattr(m, "focused_page_questions", lambda *args: {})
    if focused:
        from agents import detection_membership_v11 as v11

        monkeypatch.setattr(
            v11, "targeted_questions", lambda *args: ({1: {("a", "b"): "plan callout"}}, [])
        )
        monkeypatch.setattr(m, "dimensional_review_context", lambda *args: "")
        monkeypatch.setattr(m, "improve_local_crops", lambda *args: None)
    # The real registry assigns canonical IDs before emitting the inventory.
    monkeypatch.setattr(a, "normalize_detection_visual_map_group_ids", lambda x: x)

    def wrapped(*, stage_callback, review_hooks):
        review_hooks.normalize_visual_map({"visual_groups": [{"group_id": "A"}, {"group_id": "B"}]})
        return registry(stage_callback=stage_callback, review_hooks=review_hooks)

    from agents import detection_membership_followup as f

    monkeypatch.setattr(f, "select_split_candidates", lambda *args, **kw: ([], []))
    output = m.run_ordinary_membership(wrapped, file_bytes=b"", ocr_package={}, stage_callback=None)
    audit = output[2]["raw_usage"]["membership_coverage"]
    if focused:
        raw = output[2]["raw_usage"]["ordinary_haiku_membership_recovery"]
        assert len(calls) == (2 if mode == "positive" else 3)
        if mode == "positive":
            assert audit["retained_questions"] == [] and not raw["focused_decisions"]
        else:
            assert audit["retained_questions"] == [("a", "b")]
            (decision,) = raw["focused_decisions"]
            if mode == "local_timeout":
                assert any(r["error_type"] == "TimeoutError" for r in raw["failures"])
            else:
                assert decision["status"] == "answered" and decision["verdict"] == "reference"
        return
    assert len(calls) == (1 if mode in ("independent", "confirmed") else 2)
    status = audit["final"]["status"]
    expected = {
        "empty": "missing",
        "timeout": "missing",
        "positive": "grouped",
        "confirmed": "grouped",
        "standalone": "standalone",
        "independent": "standalone",
    }[mode]
    assert set(status.values()) == {expected}
    assert audit["complete"] == (expected != "missing")
    assert output[2]["input_tokens"] == (4 if mode in ("empty", "positive", "standalone") else 1)


def test_no_unrequested_cross_sheet_comparisons_or_weak_pairs():
    states = {"a": "missing", "b": "standalone", "c": "missing", "d": "standalone"}
    usage = {
        "dimension_graph_audit": {
            "dimension_similarity_candidates": [
                dict(group_id_a="A", group_id_b="B", dimension_similarity_score=94),
                dict(group_id_a="A", group_id_b="C", dimension_similarity_score=100),
                dict(group_id_a="C", group_id_b="D", dimension_similarity_score=95),
            ]
        }
    }
    assert c.nominate(states, {}, usage, IDS, VIEWS) == [("c", "d")]
    usage["cross_sheet_review"] = {"pairs": [dict(a="A", b="C", response_status="missing")]}
    assert c.nominate(states, {}, usage, IDS, VIEWS) == [("a", "c"), ("c", "d")]


def test_empty_followup_preserves_uncertainty():
    original = answer(["b"], ["a"])
    assert c.supplement(original, answer(), {"a"}, {"a", "b"}, [("a", "b")]) == original


def test_no_proof_is_a_gap_only_with_an_independent_comparison():
    views = {k: (1, "elevation") for k in "abcd"}
    states = dict.fromkeys(views, "unsupported")
    usage = {"dimension_graph_audit": {"dimension_similarity_candidates": []}}
    assert not c.nominate(states, {}, usage, IDS, views)
    hypotheses = [dict(group_ids=list(group), evidence=[{}]) for group in ("abc", "cd")]
    pairs = c.nominate(states, {1: {("a", "b"): "independent witness"}}, usage, IDS, views)
    assert c.target_ids(states, pairs, hypotheses, views) == set("abc")
    states["c"] = "grouped"
    assert c.target_ids(states, pairs, hypotheses, views) == set("ab")


def test_keep_only_open_original_questions_across_pages():
    questions = {1: {("a", "b"): "resolved", ("b", "c"): "open"}, 2: {("d", "e"): "unknown"}}
    canonical = {v: v.upper() for v in "abcde"}
    pending = c.retain_open_questions(questions, [["A", "B"], ["C"]], canonical)
    assert pending == {1: {("b", "c"): "open"}, 2: {("d", "e"): "unknown"}}
    assert ("a", "b") in questions[1]


@pytest.mark.parametrize(
    "values, reason",
    [
        ({}, "no_answer"),
        ({"L1": ""}, "unreadable"),
        ({"L1": "נ-09 A חזית"}, "no_exact_match"),
        ({"L1": "נ-08 B חזית"}, "no_exact_match"),
        ({"L1": "נ-08 A חזית"}, None),
    ],
)
def test_caption_receipt_preserves_authored_number_and_letter(values, reason):
    from agents.ocr_reread import reconcile_crop
    from agents.detection_page_fusion import rectangle

    box = rectangle((10, 15, 66, 30))
    rows = [dict(text="נ-08 A חזית", source="google_crop", bbox=box)]
    if values.get("L1"):
        rows.append(dict(text=values["L1"], source="mistral_crop", bbox=box))
    accepted, receipt = reconcile_crop(4, dict(bbox=box), rows)
    assert receipt["observations"] == rows
    if reason == "no_exact_match":
        assert not accepted
    elif reason is None:
        assert {v["text"] for v in accepted} == {"נ-08 A חזית"}
    else:
        assert all(r["source"] == "google_crop" for r in accepted)


def test_only_strong_queued_independent_set_is_reopened_with_its_local_context():
    views = {v: (1 if v in "abcr" else 2, "elevation") for v in "abcdefr"}
    views["r"] = (1, "presentation_render")
    ids = {v: v.upper() for v in views}
    groups = [[v] for v in "ABCDEF"]
    status = c.classify(views, ids, groups, answer("abcdef"))["status"]

    def plan(score, queue, hypotheses=()):
        usage = {
            "dimension_graph_audit": {
                "dimension_similarity_candidates": [
                    dict(group_id_a="A", group_id_b="B", dimension_similarity_score=score)
                ]
            }
        }
        return c.recovery_plan(status, {}, usage, ids, views, queue, hypotheses, groups)

    queue = {frozenset("ab")}
    assert plan(95, queue) == (set("ab"), [([("a", "b")], set("abc"))])
    assert plan(94, queue) == (set(), [])
    assert plan(100, set()) == (set(), [])
    assert plan(100, queue, [dict(group_ids=["a", "c"], evidence=[{}])]) == (set(), [])
    assert set(status.values()) == {"standalone"}


def test_recovery_never_splits_shared_owners_or_cross_sheet_questions(monkeypatch):
    monkeypatch.setattr(c, "RECOVERY_VIEW_BUDGET", 3)
    views = {v: (i // 2, "plan_view") for i, v in enumerate("abcdefgh")}
    ids = {v: v.upper() for v in views}
    pairs = [("a", "b"), ("c", "d"), ("d", "e"), ("g", "h")]
    groups = [["B", "C"], ["A"], ["D"], ["E"], ["F"], ["G"], ["H"]]
    jobs = c.recovery_batches(pairs, set("adegh"), views, ids, groups)
    assert jobs == [(pairs[:3], set("ade")), (pairs[3:], set("gh"))]


@pytest.mark.parametrize("fault", [None, "timeout", "split", "same_batch_first", "same_batch_last"])
def test_two_independent_reads_preserve_earlier_result_and_cost(monkeypatch, fault):
    from agents import detection_membership_followup as f

    a = m.adapter
    views = {v: (i // 3 + 1, "section") for i, v in enumerate("abcdef")}
    data = []
    for v, (page, _) in views.items():
        data.extend(
            [
                dict(type="text", text=f"Object View {v}, PDF page {page}"),
                dict(type="image", source={"data": "YQ=="}),
            ]
        )
    data.append(dict(type="text", text="Q1|A=a|B=b\nQ2|A=d|B=e"))
    request = dict(
        model="claude-haiku-5-5",
        system=[dict(text="group")],
        messages=[dict(content=data)],
        output_config={
            "format": {
                "schema": {"properties": {"object_hypotheses": {}}, "required": ["object_hypotheses"]}
            }
        },
    )
    c.add_contract(request, views)
    packed = fault in ("same_batch_first", "same_batch_last")
    monkeypatch.setattr(c, "RECOVERY_VIEW_BUDGET", 6 if packed else 3)
    calls = []

    def stream(client, **req):
        scope = req["system"][0]["text"].split("Technical IDs: ")[-1].replace(", ", "")
        calls.append(scope)
        if len(calls) == 1:
            result = answer(uncertain=scope) if packed else answer(scope)
        elif packed:
            result = answer(
                groups=[
                    dict(group_ids=list(g), evidence=[{"observation": "joint"}]) for g in ("abc", "def")
                ]
            )
        elif scope == "def" and fault == "timeout":
            raise TimeoutError("offline")
        else:
            result = answer(groups=[dict(group_ids=list(scope), evidence=[{"observation": "joint"}])])
        return Message.model_construct(
            id="test", content=[TextBlock(type="text", text=json.dumps(result))], stop_reason="end_turn"
        ), {}

    def registry(*, stage_callback, review_hooks):
        review_hooks.normalize_visual_map({"visual_groups": [{"group_id": v.upper()} for v in views]})
        review_hooks.membership_inventory(views, {frozenset("ab"), frozenset("de")}, "")
        reply, _ = review_hooks.stream_message(None, **request)
        groups = [h["group_ids"] for h in json.loads(reply.content[0].text)["object_hypotheses"]]
        if packed and list("abc" if fault == "same_batch_first" else "def") in groups:
            raise m.RegistryReplayError("test rejected group")
        if fault == "split" and len(groups) == 2:
            groups = groups[1:]
        groups.extend([[v] for v in views if not any(v in g for g in groups)])
        usage = dict(
            v5_9_total_provider_duration_seconds=0,
            membership_view_labels={v.upper(): v for v in views},
            proof_graph_components=[dict(visual_group_ids=[v.upper() for v in g]) for g in groups],
            accepted_merge_edges=[],
            view_evidence_packages=[],
            dimension_graph_audit={
                "dimension_similarity_candidates": [
                    dict(group_id_a=x, group_id_b=y, dimension_similarity_score=100, page_a=i, page_b=i)
                    for i, (x, y) in enumerate(["AB", "DE"], 1)
                ]
            },
        )
        return {}, {}, dict(raw_usage=usage, input_tokens=1, output_tokens=1)

    monkeypatch.setattr(a, "get_anthropic_client", MagicMock())
    monkeypatch.setattr(a, "create_claude_message_streamed", stream)
    monkeypatch.setattr(a, "normalize_detection_visual_map_group_ids", lambda x: x)
    monkeypatch.setattr(
        a,
        "summarize_detection_provider_call",
        lambda **kw: dict(
            input_tokens=3, output_tokens=2, input_cost_usd=0, output_cost_usd=0, total_cost_usd=0
        ),
    )
    monkeypatch.setattr(m, "dimension_recovery_edges", lambda *args: ([], []))
    monkeypatch.setattr(m, "focused_page_questions", lambda *args: {})
    monkeypatch.setattr(detection_item_review, "review_split_items", lambda **kw: ([], []))
    monkeypatch.setattr(f, "select_split_candidates", lambda *args, **kw: ([], []))
    result = m.run_ordinary_membership(registry, file_bytes=b"", ocr_package={}, stage_callback=None)[2]
    audit = result["raw_usage"]["membership_coverage"]
    if packed:
        assert calls == ["abcdef", "abcdef"]
        assert result["input_tokens"] == 4
        assert audit["followup"] == "partial"
        (batch,) = audit["batches"]
        failed = 0 if fault == "same_batch_first" else 1
        assert batch["rejected_indices"] == [failed]
        assert batch["rejected_pages"] == [failed + 1]
        assert batch["added_proposals"] == 1
        assert batch["rejections"][-1]["reason"] == "test rejected group"
        assert batch["answer"]["object_hypotheses"][failed]["group_ids"] == list(("abc", "def")[failed])
        for i, group in enumerate(("abc", "def")):
            assert {audit["final"]["status"][v] for v in group} == (
                {"uncertain"} if i == failed else {"grouped"}
            )
        from db.detection_audit import usage_row

        row = usage_row(dict(operation="rfq_detection_visual_registry", raw_usage=result["raw_usage"]))
        assert (
            json.loads(json.dumps(row))["raw_usage"]["membership_coverage"]["batches"][0]["answer"]
            == batch["answer"]
        )
        return
    assert sorted(calls) == ["abc", "abcdef", "def"]
    assert result["input_tokens"] == (4 if fault == "timeout" else 7)
    assert audit["followup"] == ("partial" if fault else "answered")
    assert [r["pages"] for r in audit["batches"]] == [[1], [2]]
    assert all(audit["final"]["status"][v] == "grouped" for v in ("abc" if fault else "abcdef"))
    if fault:
        assert audit["batches"][1]["error_type"] == (
            "TimeoutError" if fault == "timeout" else "RegistryReplayError"
        )


def test_uncertain_set_gets_the_same_recovery_scope_as_reopened_standalones():
    views = {v: (1 if v != "f" else 2, "section") for v in "abcdef"}
    ids = {v: v.upper() for v in views}
    groups = [["A"], ["B"], ["C"], ["D", "E"], ["F"]]
    usage = {
        "dimension_graph_audit": {
            "dimension_similarity_candidates": [
                dict(group_id_a="A", group_id_b="B", dimension_similarity_score=95)
            ]
        }
    }
    for state in ("standalone", "uncertain", "missing"):
        status = dict.fromkeys(views, state)
        status.update(d="grouped", e="grouped")
        _, jobs = c.recovery_plan(status, {}, usage, ids, views, {frozenset("ab")}, [], groups)
        assert jobs == [([("a", "b")], set("abc"))]


def test_measurement_extension_can_only_use_unresolved_neighbors_of_a_target():
    old = [["A"], ["B"], ["C"], ["D"], ["E", "F"], ["G", "H"]]
    after = [["A", "B", "C", "D"], ["E", "F"], ["G", "H"]]
    pages = dict.fromkeys("ABCDEFGH", 1)
    assert c.safe_extension(old, after, set("AB"), pending=set("CD"), pages=pages)
    assert not c.safe_extension(old, after, set("AB"), pending=set(), pages=pages)
    assert not c.safe_extension(old, after, set("AB"), pending=set("CD"), pages=dict(pages, C=2, D=2))
    assert not c.safe_extension(
        old, [["A", "B"], ["C", "D"], *old[4:]], set("AB"), pending=set("CD"), pages=pages
    )
    assert not c.safe_extension(old, [list("ABCDEFGH")], set("ABCDEFGH"), pending=set("CD"), pages=pages)
    assert not c.safe_extension(old, [*old, ["A"]], {"A"})


def test_proposals_sharing_a_view_or_a_confirmed_owner_are_atomic():
    ids = dict(zip("abcdefg", "ABCDEFG"))
    groups = [dict(group_ids=list(g)) for g in ("ab", "ef", "cd", "dg")]
    assert c.independent_proposals(groups, [["A"], ["B", "C"], ["D"], ["E"], ["F"], ["G"]], ids) == [
        [0, 2, 3],
        [1],
    ]


@pytest.mark.parametrize("stop,text", [("max_tokens", "{"), ("end_turn", "{"), ("end_turn", "{}")])
def test_coverage_keeps_unusable_provider_reply_without_reissuing(stop, text):
    adapter = MagicMock()
    adapter.create_claude_message_streamed.return_value = (MagicMock(stop_reason=stop), {})
    adapter.extract_text_from_claude_response.return_value = text
    adapter.summarize_detection_provider_call.return_value = {}
    request = dict(
        model="stub", system=[dict(text="")], messages=[dict(content=[dict(text="", type="text")])]
    )
    receipt, calls = {}, []
    with pytest.raises(ValueError):
        c.read_once(adapter, request, [1], calls, receipt)
    assert receipt["stop_reason"] == stop and receipt["rejected_text"] == text and receipt["reason"]
    assert len(calls) == adapter.create_claude_message_streamed.call_count == 1


def test_strong_uncertain_pair_does_not_reopen_an_unrelated_independent_item():
    views = {v: (1, "section") for v in "abcd"}
    usage = {
        "dimension_graph_audit": {
            "dimension_similarity_candidates": [
                dict(group_id_a="A", group_id_b="B", dimension_similarity_score=100)
            ]
        }
    }
    status = dict(a="uncertain", b="uncertain", c="missing", d="standalone")
    reopened, jobs = c.recovery_plan(
        status, {}, usage, IDS, views, {frozenset("ab")}, [], [[k] for k in "ABCD"]
    )
    assert not reopened and jobs == [([("a", "b")], set("abc"))]


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("supported", 1),
        ("negative", 2),
        ("truncated", 2),
        ("misbound", 2),
        ("unknown", 2),
        ("missing", 2),
        ("timeout", 2),
        ("no_joint", 2),
        ("hard_conflict", 2),
        ("marks", 2),
        ("render", 2),
        ("shared", 2),
        ("weak", 2),
        ("oversized", 7),
        ("lost", 2),
    ],
)
def test_strong_split_group_review_coordinator(monkeypatch, mode, expected):
    """Real recompile/replay boundary, local provider and a fixed technical graph."""
    from agents import detection_membership_followup as followup
    from agents import detection_membership_v11 as v11
    from agents import detection_group_review as review

    ids = list("abcdefg" if mode == "oversized" else "ab")
    views = {v: (1, "presentation_render" if mode == "render" and v == "b" else "elevation") for v in ids}
    image = dict(type="image", source=dict(data="YQ=="))
    content = [dict(type="text", text="PDF page 1 full-page context. Overview"), image]
    packages = []
    for i, v in enumerate(ids):
        content.extend([dict(type="text", text=f"Object View {v}, PDF page 1"), image])
        packages.append(
            dict(
                visual_group_id=v.upper(),
                source_facts=[
                    dict(
                        fact_id=f"SF{i}",
                        text="147",
                        bbox=dict(top_left_x=0, top_left_y=0, bottom_right_x=1, bottom_right_y=1),
                    )
                ],
            )
        )
    content.append(dict(type="text", text="Technical IDs: " + ", ".join(ids)))
    request = dict(
        model="claude-haiku-5-5",
        system=[dict(text="primary")],
        messages=[dict(content=content)],
        output_config={"format": {"schema": {"properties": {"object_hypotheses": {}}}}},
    )
    sent = []

    def stream(client, **req):
        stop = "end_turn"
        if req.get("membership_stage") == "group_review":
            sent.append(req)
            assert req["max_tokens"] == review.MAX_TOKENS == 4096
            if mode == "timeout":
                raise TimeoutError
            if mode == "truncated":
                stop = "max_tokens"
            data = dict(
                views={
                    v: dict(role="member", owner="a", fact=f"SF{i}", feature="Notch at left end")
                    for i, v in enumerate(ids)
                },
                groups=[dict(owner="a", evidence="Two views of the same stepped return")],
            )
            Draft202012Validator(req["output_config"]["format"]["schema"]).validate(data)
            if mode == "negative":
                data["views"]["b"].update(role="independent", owner="")
            if mode == "unknown":
                data["views"]["z"] = data["views"]["b"]
            if mode == "missing":
                data["views"].pop("b")
            if mode == "misbound":
                data["views"]["a"]["fact"] = "SF1"
            if mode == "no_joint":
                data["groups"] = []
        else:
            data = dict(object_hypotheses=[])
        return Message.model_construct(
            id="test", content=[TextBlock(type="text", text=json.dumps(data))], stop_reason=stop
        ), {}

    def registry(*, stage_callback, review_hooks):
        review_hooks.normalize_visual_map({"visual_groups": [{"group_id": v.upper()} for v in ids]})
        review_hooks.membership_inventory(views, set(), "")
        review_hooks.stream_message(None, **request)
        edges, _ = review_hooks.compile_merge_edges([], [])
        groups = m.adapter.derive_detection_proof_components(
            edges, visual_group_ids={v.upper() for v in ids}
        )
        if mode == "lost" and edges:
            groups = [["A"]]
        signal = dict(
            group_id_a="A", group_id_b="B", dimension_similarity_score=94 if mode == "weak" else 95
        )
        usage = dict(
            v5_9_total_provider_duration_seconds=0,
            membership_view_labels={v.upper(): v for v in ids},
            proof_graph_components=[dict(visual_group_ids=g) for g in groups],
            accepted_merge_edges=edges,
            view_evidence_packages=packages,
            drawing_text=dict(page_readings=[]),
            dimension_graph_audit={"dimension_similarity_candidates": [signal]},
        )
        if mode == "shared":
            usage["source_zones"] = dict(zones=[dict(source_id="A")])
        if mode == "marks":
            usage["source_zones"] = dict(
                sources={v: dict(page_number=1) for v in "AB"},
                anchor_marks=[
                    dict(source_id=v, role="depiction", anchor=v, witness="Printed number", mark=mark)
                    for v, mark in zip("AB", ("02", "03"))
                ],
            )
        if mode == "hard_conflict":
            usage["v7_14_conflict_membership"] = dict(
                decisions=[dict(signal, disposition="different_objects")]
            )
        return {}, dict(objects=[]), dict(raw_usage=usage, input_tokens=1, output_tokens=1)

    monkeypatch.setattr(m.adapter, "get_anthropic_client", lambda: None)
    monkeypatch.setattr(m.adapter, "create_claude_message_streamed", stream)
    monkeypatch.setattr(m.adapter, "compile_detection_v5_merge_edges", lambda *a, **kw: ([], {}))
    monkeypatch.setattr(m.adapter, "normalize_detection_visual_map_group_ids", lambda x: x)
    monkeypatch.setattr(m, "dimension_recovery_edges", lambda *a: ([], []))
    monkeypatch.setattr(m, "focused_page_questions", lambda *a: {})
    monkeypatch.setattr(m, "local_admission_questions", lambda *a: None)
    monkeypatch.setattr(v11, "targeted_questions", lambda *a: ({}, []))
    monkeypatch.setattr(followup, "select_split_candidates", lambda *a, **kw: ([], []))
    result = m.run_ordinary_membership(registry, file_bytes=b"", ocr_package={}, stage_callback=None)
    raw = m.audit(result)
    assert len(raw["proof_graph_components"]) == expected
    assert len(sent) == (0 if mode in {"render", "shared", "weak", "oversized"} else 1)
    recovery = raw["ordinary_haiku_membership_recovery"]
    if mode == "truncated":
        assert recovery["provider_calls"][0]["stop_reason"] == "max_tokens"
    if mode == "lost":
        assert recovery["failures"][-1]["reason"] == "partition_or_proof_changed"


def test_group_review_cannot_bridge_confirmed_owners_or_ignore_part_of_an_owner():
    from agents.detection_group_review import grounded_edges

    ids = list("abcde")
    canonical = {v: v for v in ids}
    owners = {v: frozenset(g) for g in ["ab", "c", "de"] for v in g}
    info = dict(views={v: dict(page=1, localized_facts={f"SF{i}": {}}) for i, v in enumerate(ids)})

    def propose(members):
        data = dict(
            views={
                v: dict(role="member", owner="a", fact=f"SF{i}", feature="Aligned recessed panel")
                for i, v in enumerate(ids)
                if v in members
            },
            groups=[dict(owner="a", evidence="Plan, section and elevation of one cabinet")],
        )
        return grounded_edges(data, info, canonical, owners, [("a", "c")], set(), {}, {})

    assert len(propose("abc")) == 1
    assert not propose("ac")
    assert not propose("abcde")
