"""Single-pass Membership controls. No live provider, reference answers or private drawings."""

from functools import partial
import re

import pytest

from agents import anthropic_adapter as adapter
from agents.detection_ordinary_membership import run_ordinary_membership
from agents.detection_page_fusion import rectangle
from agents.island_inventory import issue_ids, registry_projection
from agents.membership_decisions import resolve
from agents.membership_input import contract
from island_fixture import card, image, mock_response, run, sheet


def answer(covered, decisions=(), solo=(), unrelated=(), links=()):
    return dict(
        pair_decisions=list(decisions),
        unused_sources=[],
        source_ownership=dict(source_links=list(links), unassigned_notes=[]),
        island_actions=[
            *[
                dict(
                    group_id=k,
                    if_unassigned="unrelated",
                    reason="Dependent view only.",
                    alternatives_excluded="",
                )
                for k in covered
            ],
            *[
                dict(
                    group_id=k,
                    if_unassigned="standalone",
                    reason="A complete elevation.",
                    alternatives_excluded="Distinct printed item.",
                )
                for k in solo
            ],
            *[
                dict(
                    group_id=k,
                    if_unassigned="unrelated",
                    reason="Outside the item.",
                    alternatives_excluded="",
                )
                for k in unrelated
            ],
        ],
        role_exceptions=[],
        review_required=[],
    )


def decision(token, a, b, outcome="same_item", **proof):
    observation = dict(
        source_ids=[a, b],
        criterion="Documentary Relations",
        observation="Both views bear the same item-specific label and opposed callouts.",
    )
    observation.update(proof)
    return dict(
        pair_id=token,
        verdict=outcome,
        observations=[] if outcome in {"confirm", "insufficient_evidence"} else [observation],
    )


def resolve_fixture(data, pairs, kinds, notes=()):
    catalog = {
        k: dict(page_number=i + 1, role="Product View", representation_kind=t)
        for i, (k, t) in enumerate(kinds.items())
    }
    return resolve(data, pairs=pairs, catalog=catalog, notes=notes, inventory=[], marks={})


def test_explicit_pair_scope_and_no_transitive_negative_or_missing_answers():
    names = dict.fromkeys("abcd", "front_elevation")
    pairs = dict(Q001=("a", "b"), X1=("b", "c"), X2=("a", "c"))
    d = answer("abc", [decision(t, *p) for t, p in pairs.items()], unrelated="d")
    d["pair_decisions"][2] = decision("X2", "a", "c", "insufficient_evidence")
    x = resolve_fixture(d, pairs, names)
    assert len(x.edges) == 2 and x.included == set("abc") and x.coverage["complete"]
    assert x.cross["X2"]["response_status"] == "answered"
    d["pair_decisions"][2] = decision("X2", "a", "c", "incompatible")
    x = resolve_fixture(d, pairs, names)
    assert not x.edges and not x.coverage["complete"]
    d["pair_decisions"].pop()
    d["pair_decisions"].append(decision("Q001", "a", "b"))
    x = resolve_fixture(d, pairs, names)
    assert not x.coverage["complete"] and x.coverage["answered_pairs"] == 1
    assert x.cross["X2"]["response_status"] == "missing"


def test_ownership_is_not_an_identity_bridge():
    pairs = dict(Q001=("a", "r"), Q002=("r", "b"))
    r = resolve_fixture(
        answer(
            "r",
            [decision("Q001", "a", "r", "b_supports_a"), decision("Q002", "r", "b", "a_supports_b")],
            solo="ab",
        ),
        pairs,
        dict(a="front_elevation", b="plan_view", r="render"),
    )
    assert r.coverage["complete"] and r.included == {"a", "b"}
    assert not r.edges and not r.render_decisions and {x["anchor"] for x in r.links} == {"a", "b"}


def test_missing_pair_never_becomes_solo_and_sections_cannot_start_products():
    names = dict(a="front_elevation", b="section")
    r = resolve_fixture(answer([], solo="ab"), {"Q001": ("a", "b")}, names)
    assert not r.included and not r.coverage["complete"]
    assert {"invalid_standalone", "missing_pair"} <= {x["reason"] for x in r.coverage["errors"]}


def test_unissued_ids_and_unsupported_measurement_do_not_join():
    names = dict.fromkeys("abc", "front_elevation")
    q = dict(Q001=("a", "b"), Q002=("b", "c"))
    rows = [decision(t, *p) for t, p in q.items()]
    rows[0]["observations"][0]["source_ids"] = ["Q002"]
    rows[1]["observations"][0]["criterion"] = "Dimensional Compatibility"
    r = resolve_fixture(answer("abc", rows), q, names)
    assert not r.edges and not r.coverage["complete"]


@pytest.mark.parametrize("reply", ["complete", "incomplete", "truncated", "empty"])
def test_joint_transport_uses_one_ocr_group_and_one_primary_call(monkeypatch, reply):
    drawings = [
        sheet(card(b=(5, 1, 120, 88)), card(b=(145, 1, 260, 88)), card("text_notes", (1, 94, 390, 180)))
    ]
    _, _, report = run(monkeypatch, [dict(sheets=[sheet(card())])])
    issued = issue_ids(drawings)
    projection, coverage = registry_projection(drawings, {1: {"size": (400, 300), "cr": {}}}, issued)
    report.update(islands=issued, sheets=drawings)
    first, second, note = list(issued)
    facts = [
        dict(page_number=1, source="native_pdf_text", text=t, bbox=rectangle(box))
        for t, box in [
            ("Lower edge", (10, 7, 90, 17)),
            ("Top", (145, 4, 175, 19)),
            ("Upper edge", (15, 24, 91, 35)),
            ("Grain", (21, 103, 156, 126)),
        ]
    ]
    package = dict(evidence=dict(text_blocks=facts))
    sent, seals = [], []

    def stream(client, **request):
        sent.append(request["membership_stage"])
        seals.append(request["expected_membership_sha256"])
        text = request["messages"][0]["content"][-1]["text"]
        assert text.count("ISLAND OCR (") == text.count("DOCUMENT CONTEXT (") == 1
        labels = re.findall(
            r"^P\d+\|[^|]+\|(?:dimensions|labels_marks|materials_technical|text) ", text, re.M
        )
        assert len(labels) == len(set(labels))
        assert "Page,kind,islands,notes" not in text and "SF000" not in text
        assert text.count('"Q001"') == 1 and text.count('"Grain"') == 1
        assert request["system"][0]["text"] == contract()[0]
        assert "pair_decisions" in request["output_config"]["format"]["schema"]["properties"]
        assert "SOLO 2, SOURCE 1." in text
        assert re.search(rf"^{note}\|.*\|SOURCE$", text, re.M)
        if reply == "empty":
            return mock_response(None, request["model"], "max_tokens")
        if reply == "truncated":
            result, diagnostics = mock_response({}, request["model"], "max_tokens")
            result.content[0].text = '{"pair_decisions": ['
            return result, diagnostics
        if reply == "incomplete":
            return mock_response(
                answer([], [decision("Q001", first, second, "insufficient_evidence")]), request["model"]
            )
        return mock_response(
            answer(
                [first, second],
                [decision("Q001", first, second)],
                links=[dict(source=note, anchor=first, mark="", witness="Grain note points at the edge.")],
            ),
            request["model"],
        )

    monkeypatch.setattr(adapter, "create_claude_message_streamed", stream)
    registry = partial(
        adapter.run_anthropic_detection_visual_registry_agent,
        file_name="fixture.png",
        company_id="test",
        file_bytes=image(),
        page_images=[image()],
        regions=[],
        ocr_package=package,
        joint_membership=True,
        verified_inventory={"result": (projection, coverage, report)},
    )
    def check_receipt(raw):
        receipt = raw["v6_41_review_context_transport"]["delivery"]
        assert seals == [receipt["request_sha256"]]
        assert receipt["evidence_sha256"] == raw["membership_input"]["evidence_sha256"]
        assert set(receipt["image_sha256"]) == {"page-1", first, second, note}

    if reply in ("empty", "truncated"):
        with pytest.raises(adapter.DetectionVisualRegistryValidationError) as err:
            run_ordinary_membership(registry, file_bytes=b"", ocr_package=package, stage_callback=None)
        raw = err.value.usage_event["raw_usage"]
        assert sent == ["primary"] and raw["validation_stage"] == "v5_9_review_json"
        assert (raw["response_character_count"] == 0) == (reply == "empty")
        assert set(raw["membership_input"]["pairs"]) == {"Q001"}
        check_receipt(raw)
        return
    if reply == "incomplete":
        with pytest.raises(
            adapter.DetectionVisualRegistryValidationError, match="island statuses 0/3"
        ) as err:
            run_ordinary_membership(registry, file_bytes=b"", ocr_package=package, stage_callback=None)
        usage = err.value.usage_event
        raw = usage["raw_usage"]
        assert sent == ["primary"] and usage["status"] == "failed"
        check_receipt(raw)
        assert raw["validation_stage"] == "membership_coverage"
        assert raw["membership_coverage"]["answered_pairs"] == 1
        assert raw["membership_decisions"]["pair_decisions"][0]["pair_id"] == "Q001"
        return
    _, output, usage = run_ordinary_membership(
        registry, file_bytes=b"", ocr_package=package, stage_callback=None
    )
    raw = usage["raw_usage"]
    check_receipt(raw)
    assert sent == ["primary"] and not raw["shared_source_review"]
    assert raw["membership_coverage"]["complete"], raw["membership_coverage"]
    assert raw["membership_contract"] == "joint_membership"
    assert raw["membership_input"]["ocr_records"] == len(facts)
    assert set(raw["membership_evidence"]["by_pair"]) == {"Q001"}
    assert raw["drawing_text"]["annotation_bindings"][0]["object_ids"] == ["object-001"]
    assert [set(obj["visual_group_ids"]) for obj in output["objects"]] == [{first, second}]


def test_group_support_cannot_chain_or_bridge_independent_groups():
    pairs = dict(Q001=("a", "b"), Q002=("b", "c"), Q003=("c", "d"), Q004=("e", "f"))
    rows = [decision(t, *p) for t, p in pairs.items()]
    rows[1]["verdict"] = rows[2]["verdict"] = "same_item_group"
    names = dict.fromkeys("abcdef", "front_elevation")
    x = resolve_fixture(answer(names, rows), pairs, names)
    assert x.included == set("abcef")
    pairs["X1"] = ("c", "e")
    rows.append(decision("X1", "c", "e", "same_item_group"))
    for order in (rows, rows[::-1]):
        x = resolve_fixture(answer(names, order), pairs, names)
        assert x.included == set("abef")
        assert any(e["reason"] == "competing_owners" for e in x.coverage["errors"])


def test_lookalike_views_and_review_status():
    names = {k: dict(page_number=1, role="Product View", representation_kind="front_elevation") for k in "ab"}
    pairs = dict(Q001=("a", "b"))
    payload = answer("ab", [decision("Q001", "a", "b", criterion="Geometric & Visual Compatibility")])
    inventory = [
        dict(group_id=k, occurrences=[dict(value_mm="520", occurrence_id=k + "-D001")]) for k in names
    ]
    a = resolve(payload, pairs=pairs, catalog=names, notes=[], inventory=inventory, marks={})
    assert not a.edges and a.coverage["errors"][0]["reason"] == "indistinguishable_profiles"
    payload = answer("ab", [decision("Q001", "a", "b", "insufficient_evidence")])
    payload["review_required"] = [
        dict(
            affected_ids=["a", "b", "Q001"],
            pending_ids=["a", "b"],
            source_ids=["a", "b"],
            alternatives="Two copies or two views",
            question="Do these callouts identify the same physical item?",
        )
    ]
    b = resolve(payload, pairs=pairs, catalog=names, notes=[], inventory=inventory, marks={})
    assert not b.included and not b.coverage["errors"]
    assert b.coverage["pending_ids"] == ["a", "b"]


def test_shared_plan_handoff_keeps_both_items_and_own_ids():
    from agents.detection_shared_sources import freeze_source_links, publish_zones

    catalog = {
        k: dict(
            group_id=k,
            page_number=1,
            role="Product View" if k != "p" else "Document Context",
            bbox=rectangle((0, 0, 100, 100)),
            representation_kind="front_elevation" if k != "p" else "floor_plan",
        )
        for k in "abp"
    }
    payload = answer(
        "p", solo="ab", links=[dict(source="p", anchor=k, mark="", witness="Callout " + k) for k in "ab"]
    )
    result = resolve(payload, pairs={}, catalog=catalog, notes=[], inventory=[], marks={})
    assert result.coverage["complete"] and result.included == set("ab") and not result.edges
    frozen = freeze_source_links(catalog, result.links, {}, dict(a="a", b="b"))
    registry = {
        "objects": [dict(object_id=k, visual_group_ids=[k], estimation_evidence_pages=[1]) for k in "ab"]
    }
    publish_zones(frozen, registry, {})
    assert [x["visual_group_ids"] for x in registry["objects"]] == [["a"], ["b"]]
    assert {(z["object_id"], z["source_id"]) for z in frozen["zones"]} == {("a", "p"), ("b", "p")}


def test_pending_annotation_is_not_autoassigned_to_sole_item():
    from agents.detection_view_text import bind_sheet_annotations

    note = dict(annotation_id="ocr-note-1", administrative=False, page_number=1, source_facts=[])
    result = resolve_fixture(answer([], solo=["a"]), {}, dict(a="plan_view"), [note])
    assert not result.coverage["complete"]
    bound = bind_sheet_annotations(
        [note],
        result.annotations,
        dict(objects=[dict(object_id="obj", visual_group_ids=["a"])]),
        [dict(group_id="a", page_number=1)],
    )
    assert not bound[0]["object_ids"] and bound[0]["reason"] == "pending_membership_scope"


def test_joint_schema_preserves_literal_proof_fields_and_rejects_ambiguous_replies():
    import json
    from jsonschema import Draft202012Validator
    from agents import compact_json
    from agents.membership_input import parse_answer

    prompt, schema = contract()
    Draft202012Validator.check_schema(schema)
    request = dict(system=prompt, output_config=dict(format=dict(type="json_schema", schema=schema)))
    wire, inverse = compact_json.prepare(request)
    assert inverse is None and wire == request
    validator = Draft202012Validator(schema)
    response = answer("ab", [decision("Q001", "a", "b")], solo="c", unrelated="d")
    validator.validate(response)
    assert parse_answer(json.dumps(response)) == response
    with pytest.raises(json.JSONDecodeError, match="Duplicate Membership"):
        parse_answer('{"pair_decisions":[{"verdict":"confirm","verdict":"insufficient_evidence"}]}')
    assert not validator.is_valid({**response, "island_statuses": {"member": ["a"]}})
    assert not validator.is_valid({**response, "pair_decisions": {"decisions": [], "observations": []}})
    response["island_actions"][0]["if_unassigned"] = "member"
    assert not validator.is_valid(response)


def test_only_the_remaining_islands_use_their_conditional_dispositions():
    names = dict.fromkeys("abcde", "front_elevation")
    pairs = {"Q001": ("a", "b"), "X1": ("b", "c")}
    data = answer([], [decision(t, *p) for t, p in pairs.items()], solo="abcd", unrelated="e")
    got = resolve_fixture(data, pairs, names)
    assert got.coverage["complete"] and got.included == set("abcd")
    assert got.coverage["statuses"] == dict(a="Member", b="Member", c="Member", d="Standalone", e="Unrelated")
    data["pair_decisions"][1] = decision("X1", "b", "c", "insufficient_evidence")
    got = resolve_fixture(data, pairs, names)
    assert got.coverage["complete"] and got.coverage["statuses"]["c"] == "Standalone"
    data["island_actions"][-1] = data["island_actions"][0]
    got = resolve_fixture(data, pairs, names)
    assert {e["reason"] for e in got.coverage["errors"]} == {"missing_island", "unknown_or_duplicate_island"}


def test_inline_combined_evidence_is_scoped_to_a_single_decision():
    names = dict.fromkeys("abc", "front_elevation")
    pairs = {"Q001": ("a", "b"), "X1": ("b", "c")}
    data = answer("abc", [decision(t, *p, "same_item_combined") for t, p in pairs.items()])
    proof = data["pair_decisions"][0]["observations"]
    proof.append(
        dict(
            criterion="Geometric & Visual Compatibility",
            source_ids=["a", "b"],
            observation="The offset opening returns at the clipped corner.",
        )
    )
    got = resolve_fixture(data, pairs, names)
    assert [row["pair_id"] for row in got.edges] == ["Q001"]
    assert got.coverage["errors"] == [dict(reason="insufficient_independent_proof", id="X1")]
    proof[1]["observation"] = proof[0]["observation"].upper()
    assert not resolve_fixture(data, pairs, names).edges


def test_confirmation_cannot_create_a_proposal_or_steal_another_pairs_evidence():
    pairs = {"Q001": ("a", "b")}
    row = decision("Q001", "a", "b", "confirm")
    data = answer("ab", [row])
    for case in ("missing_or_invalid_evidence", "ambiguous_confirmation"):
        got = resolve_fixture(data, pairs, dict.fromkeys("ab", "front_elevation"))
        assert not got.edges and not got.coverage["complete"]
        assert got.coverage["errors"][0]["reason"] == case
        row["observations"] = decision("Q001", "a", "b")["observations"]
