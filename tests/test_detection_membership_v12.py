from copy import deepcopy

import pytest

from agents import detection_membership_v12 as m


def sample():
    data = dict(
        objects={
            "a": [1, "front_elevation"],
            "b": [1, "section"],
            "c": [1, "plan_view"],
            "d": [2, "front_elevation"],
        },
        context_plans=["plan"],
        candidates=dict(projection_sets=[], same_sheet_scores=[], printed_mark_alternatives={}),
    )
    request = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "PDF page 1 full-page context."},
                    {"type": "image"},
                    {"type": "text", "text": "PDF page 2 full-page context."},
                    {"type": "image"},
                    {"type": "text", "text": "unused"},
                ],
            }
        ]
    }
    return data, request


def row(*views, mark=""):
    return dict(views=list(views), mark=mark, witness="Matching asymmetric divider")


def answer(*rows):
    return dict(items=list(rows), references=[], unresolved=[])


def test_neutral_discovery_keeps_dimensions_and_quotes():
    text = "A|P1|K=plan_view|D=wrong guess|SRC=foo 123\nP1|x|floor_plan|wrong guess\nA [SF1] text 200"
    cleaned = m._neutral_text(text)
    assert "wrong guess" not in cleaned
    assert "foo 123" in cleaned and "A [SF1] text 200" in cleaned


def test_coverage_requires_every_key_without_enumerating_all_pairs():
    data, _ = sample()
    data["objects"] = {f"v{i}": [1, "section"] for i in range(64)}
    spec = m.coverage_contract({}, data)["output_config"]["format"]["schema"]
    assert spec == m.coverage_contract({}, sample()[0])["output_config"]["format"]["schema"]
    assert all(k not in str(spec) for k in data["objects"])
    with pytest.raises(ValueError):
        m.decode(data, answer(row("v1")))


def test_same_group_preserved_with_no_direct_pair_score():
    data, _ = sample()
    raw = dict(
        assignments=dict(a="a", b="a", c="@", d="d"),
        items=[dict(anchor=k, mark="", witness="plan and cut") for k in ("a", "d")],
        references=[dict(source="c", owners=["a", "d"], witness="two callouts")],
        unresolved=[],
    )
    raw["assignments"] = [dict(view=v, anchor=a) for v, a in raw["assignments"].items()]
    decoded = m.decode(data, raw)
    assert decoded["items"][0]["views"] == ["a", "b"]
    assert not m.inspect_answer(data, decoded)
    assert m.clarification({}, data, decoded) is None


@pytest.mark.parametrize("value", ["absent", "c", "?", "@"])
def test_unknown_indirect_or_unexplained_owners_rejected(value):
    data, _ = sample()
    raw = dict(
        assignments=dict(a="a", b=value, c="a", d="d"),
        items=[dict(anchor=k, mark="", witness="x") for k in ("a", "d")],
        references=[],
        unresolved=[],
    )
    raw["assignments"] = [dict(view=v, anchor=a) for v, a in raw["assignments"].items()]
    with pytest.raises(ValueError):
        m.decode(data, raw)


def test_numeric_index_is_preserved_and_ambiguous_owners_rejected():
    data, _ = sample()
    data["candidates"]["printed_mark_alternatives"] = {"5": ["a", "b"], "6": ["a", "b"]}
    reply = answer(row("a", "b", mark="05"), row("a", "b", mark="06"), row("c", "d"))
    before = deepcopy(reply)
    assert not m.inspect_answer(data, reply)
    assert before == reply
    reply["items"][0]["mark"] = "נ-05"
    assert m.inspect_answer(data, reply)
    reply["items"][0]["mark"] = "6"
    assert m.inspect_answer(data, reply)


def test_only_local_repair_cannot_split_accepted_group():
    data, request = sample()
    reply = answer(row("a", "b"), row("d"))
    focused, apply = m.clarification(request, data, reply)
    assert "PDF page 2" not in str(focused)
    assert apply(answer(row("b", "c"), row("a"))) == reply
    assert apply(answer(row("a", "b", "c")))["items"] == [row("d"), row("a", "b", "c")]
    assert m.clarification(request, data, answer(row("a", "b"))) is None


def test_authored_pair_is_reviewed_only_when_contradicted():
    data, request = sample()
    data["candidates"]["paired_captions"] = [dict(group_id_a="a", group_id_b="b")]
    reply = answer(row("a"), row("b"), row("c"), row("d"))
    _, apply = m.clarification(request, data, reply)
    assert not m.inspect_answer(data, apply(answer(row("a", "b"), row("c"))))
    assert apply(answer(row("a", "b", "c"))) == reply


def test_native_route_must_not_enter_ordinary_membership():
    with pytest.raises(ValueError, match="Specialized"):
        m.prepare(
            {},
            groups=[],
            facts=[],
            category="page23_native_graphic_pack",
            marks={},
            projections=[],
            cross={},
            unit="mm",
        )


@pytest.mark.parametrize("bad", ["duplicate", "omitted", "invented"])
def test_dynamic_inventory_is_validated_without_provider_enums(bad):
    data, _ = sample()
    records = [dict(view=k, anchor="a") for k in data["objects"]]
    raw = dict(
        assignments=records, items=[dict(anchor="a", mark="", witness="x")], references=[], unresolved=[]
    )
    assert not m.inspect_answer(data, m.decode(data, raw))
    if bad == "duplicate":
        records.append(records[0])
    elif bad == "omitted":
        records.pop()
    else:
        records[-1]["view"] = "foreign"
    with pytest.raises(ValueError):
        m.decode(data, raw)


def test_unresolved_render_may_attach_to_whole_same_mark_sets_only():
    data, request = sample()
    data["objects"]["c"] = [1, "presentation_render"]
    data["objects"]["e"] = [1, "section"]
    reply = answer(row("a", mark="B12"), row("b", mark="B12"), row("e", mark="B13"), row("d"))
    reply["unresolved"] = [dict(view="c", conflict="two owner options")]
    _, apply = m.clarification(request, data, reply)
    correct = answer(row("a", "b", "c", mark="B12"), row("e", mark="B13"))
    assert apply(correct)["items"] == [row("d"), *correct["items"]]
    assert apply(answer(row("a", "b", "c", "e", mark="B12"))) == reply
    # Repetition alone never triggers a second look.
    reply["items"][0]["views"].append("c")
    reply["unresolved"] = []
    assert m.clarification(request, data, reply) is None


def test_incomplete_stream_never_publishes_partial_registry():
    from types import SimpleNamespace
    from agents import anthropic_adapter as adapter

    data, req = sample()

    def stream(*args, **kwargs):
        return (
            SimpleNamespace(stop_reason="max_tokens", content=[]),
            {"request_finished_at": "2026-01-01T12:00:02+00:00"},
        )

    with pytest.raises(adapter.DetectionVisualRegistryValidationError) as exc:
        m.run(
            dict(req, model="claude-sonnet-4-6", max_tokens=6144),
            packet=data,
            stream=stream,
            client=None,
            groups=[],
            facts=[],
            aliases={},
            file_name="test.pdf",
            company_id="001",
            started="2026-01-01T12:00:00+00:00",
            provider_calls=[{"provider": None}, {"provider": {"input_tokens": 13, "output_tokens": 5}}],
            readings=[],
            annotations=[],
            captions={},
            receipts=[],
            marks={},
            frame_audit=[],
            discovery=[],
        )
    audit = exc.value.usage_event["raw_usage"]["membership_12"]
    assert audit["stop_reason"] == "max_tokens"
    assert audit["missing_provider_receipts"] == 1
    assert exc.value.usage_event["input_tokens"] == 13
    assert exc.value.usage_event["output_tokens"] == 5


def test_published_dimensions_use_final_ids_and_original_units():
    box = dict(top_left_x=0, top_left_y=0, bottom_right_x=100, bottom_right_y=100)
    group = dict(group_id="A", page_number=1, representation_kind="section", bbox=box,
                 evidence_class="object_evidence", core_bbox=box)
    fact = dict(fact_id="SF01", text="80", page_number=1, visual_group_id="A",
                bbox=dict(top_left_x=5, top_left_y=5, bottom_right_x=20, bottom_right_y=20))
    data = dict(objects={"A": [1, "section"]}, context_plans=[], candidates={})
    _, registry, meta = m.materialize(data, answer(row("A")), groups=[group],
                                      facts=[fact], unit_profile={"unit": "cm"})
    dimension = meta["dimension_inventory"][0]
    assert registry["objects"][0]["visual_group_ids"] == [dimension["group_id"]] == ["view-001"]
    assert meta["dimension_graph_audit"]["effective_document_dimension_unit"] == "cm"
    assert dimension["occurrences"][0]["source_fact_ids"] == ["SF01"]
    assert float(dimension["occurrences"][0]["value_mm"]) == 800
