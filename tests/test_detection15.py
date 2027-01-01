"""Single-pass Membership controls. No live provider, reference answers or private drawings."""

from functools import partial
import re

import pytest

from agents import anthropic_adapter as adapter
from agents.detection_ordinary_membership import run_ordinary_membership
from agents.detection_page_fusion import rectangle
from agents.island_inventory import issue_ids, registry_projection
from agents.membership_decisions import MembershipCoverageError, require_coverage, resolve
from agents.membership_input import contract
from island_fixture import card, image, mock_response, run, sheet


def island(key, status="Member", *, solo=False, owners=()):
    return dict(
        group_id=key,
        finding={
            "Member": "A complete elevation." if solo else "The marked callout identifies the owner.",
            "Unrelated": "The publisher marks this as outside the item.",
            "Need Review": "Does this section show another assembly or the disputed return?",
        }[status],
        alternatives=(
            "Separate unit or shared return."
            if status == "Need Review"
            else "The other unit has a different printed mark."
            if solo
            else ""
        ),
        extra_owners=list(owners),
        status=status,
    )


def answer(covered, decisions=(), solo=(), unrelated=(), links=(), sources=(), review=()):
    owners = {}
    for link in links:
        owners.setdefault(link["source"], []).append({k: v for k, v in link.items() if k != "source"})
    keys = dict.fromkeys([*covered, *solo, *unrelated, *review, *owners])
    data = dict(pair_decisions=list(decisions), solo=[], sources=[], role_exceptions=[], extra_questions=[])
    for k in keys:
        status = "Need Review" if k in review else "Unrelated" if k in unrelated else "Member"
        data["sources" if k in sources else "solo"].append(
            island(k, status, solo=k in solo, owners=owners.get(k, []))
        )
    return data


def decision(token, a, b, outcome="same_item", **proof):
    observation = dict(
        witness_ids=[],
        criterion="Documentary Relations",
        observation=(
            "The mark on the front differs from the section call on the other view."
            if outcome == "no_direct_link"
            else "Both views bear the same item-specific label and opposed callouts."
        ),
    )
    observation.update(proof)
    return dict(pair_id=token, first=observation, other=[], verdict=outcome)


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
    d["pair_decisions"][2] = decision("X2", "a", "c", "no_direct_link")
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
            sources="r",
        ),
        pairs,
        dict(a="front_elevation", b="plan_view", r="render"),
    )
    assert r.coverage["complete"] and r.included == {"a", "b"}
    assert not r.edges and not r.render_decisions and {x["anchor"] for x in r.links} == {"a", "b"}


def test_missing_pair_never_becomes_solo_and_sections_cannot_start_products():
    names = dict(a="front_elevation", b="section")
    r = resolve_fixture(answer([], solo="ab", sources="b"), {"Q001": ("a", "b")}, names)
    assert not r.included and not r.coverage["complete"]
    assert {"member_without_owner", "missing_pair"} <= {x["reason"] for x in r.coverage["errors"]}


def test_unissued_ids_and_unsupported_measurement_do_not_join():
    names = dict.fromkeys("abc", "front_elevation")
    q = dict(Q001=("a", "b"), Q002=("b", "c"))
    rows = [decision(t, *p) for t, p in q.items()]
    rows[0]["first"]["witness_ids"] = ["Q002"]
    rows[1]["first"]["criterion"] = "Dimensional Compatibility"
    r = resolve_fixture(answer("abc", rows), q, names)
    assert not r.edges and not r.coverage["complete"]


@pytest.mark.parametrize("reply", ["complete", "incomplete", "truncated", "empty", "regions", "review", "misclassified", "reuse"])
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
        assert "Raw OCR readings are candidates." in text
        assert "A specific call or junction can link views." in text
        assert "never proof by themselves" not in text
        assert "None alone proves ownership" not in text
        labels = re.findall(
            r"^P\d+\|[^|]+\|(?:dimensions|labels_marks|materials_technical|text) ", text, re.M
        )
        assert len(labels) == len(set(labels))
        assert "Page,kind,islands,notes" not in text and "SF000" not in text
        assert text.count('"Q001"') == 1 and text.count('"Grain"') == 1
        prompt = request["system"][0]["text"]
        assert "Read all 1 queue rows" in prompt and "For refs, expand" not in text
        schema = request["output_config"]["format"]["schema"]
        assert set(schema["properties"]) == {"pair_decisions", "items", "unrelated", "review_required"}
        assert schema["$defs"]["island_id"] == {"type": "string"}
        assert schema["properties"]["pair_decisions"]["type"] == "array"
        assert '["Q001","1.1","1.2"]' in text and not any(x in text for x in issued)
        assert re.search(r"^1\.3\|", text, re.M)
        if reply == "empty":
            return mock_response(None, request["model"], "max_tokens")
        if reply == "truncated":
            result, diagnostics = mock_response({}, request["model"], "max_tokens")
            result.content[0].text = '{"pair_decisions": ['
            return result, diagnostics
        decision = dict(pair_id="Q001", verdict="same_item", criteria=["G","S"],
                        basis="The top joins the stepped return along its upper edge.", refs=[])
        item = dict(item_id="I01", technical_views=["1.1","1.2"], pair_refs=["Q001"],
                    supporting_evidence=[], basis="The face and its return form one unit.",
                    annotations=[dict(source_id="1.3", scope="item", basis="Grain note points to lower edge.")])
        if reply == "regions":
            halves = [{**item,"item_id":f"I0{i+1}", "technical_views":[
                dict(source_id="1.1",scope="region",region=box)],
                "pair_refs":[], "annotations":[{**item["annotations"][0],"scope":"shared"}]}
                for i,box in enumerate(([0,0,475,1000],[525,0,1000,1000]))]
            return mock_response(dict(pair_decisions=[{**decision,"verdict":"no_direct_link"}],
                items=halves,unrelated=[dict(source_id="1.2",reason="Only context.")],review_required=[]),request["model"])
        if reply == "misclassified":
            extra=dict(item_id="I02",technical_views=["1.3"],pair_refs=[],supporting_evidence=[],
                annotations=[],basis="Despite the text label, this is a separately marked complete view.")
            item["annotations"]=[]
            return mock_response(dict(pair_decisions=[decision],items=[item,extra],
                                      unrelated=[],review_required=[]),request["model"])
        if reply == "review":
            return mock_response(dict(pair_decisions=[decision],items=[item],unrelated=[],
                review_required=[dict(affected_ids=["1.3"],question="Does the lower note also apply across sheets?",
                                      alternatives=["One item", "Both items"])]),request["model"])
        if reply == "reuse":
            first_item={**item,"technical_views":["1.1"],"pair_refs":[]}
            other={**item,"item_id":"I02","technical_views":["1.2"],"pair_refs":[],"annotations":[],
                   "supporting_evidence":[dict(source_id="1.1",scope="region",region=[350,250,700,750],
                                               basis="Detail on separate view.")]}
            return mock_response(dict(pair_decisions=[{**decision,"verdict":"no_direct_link"}],
                items=[first_item,other],unrelated=[],review_required=[]),request["model"])
        if reply == "incomplete":
            item["annotations"] = []
        return mock_response(dict(pair_decisions=[decision],items=[item],unrelated=[],
                                  review_required=[]),request["model"])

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
        membership_variant="A",  # Frozen one-request 16.0 transport control.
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
            adapter.DetectionVisualRegistryValidationError, match="membership review contract"
        ) as err:
            run_ordinary_membership(registry, file_bytes=b"", ocr_package=package, stage_callback=None)
        usage = err.value.usage_event
        raw = usage["raw_usage"]
        assert sent == ["primary"] and usage["status"] == "failed"
        check_receipt(raw)
        assert raw["validation_stage"] == "membership_review_contract"
        assert "unaccounted_source" in raw["membership_failure_detail"] and "1.3" in raw["membership_failure_detail"]
        assert [d["pair_id"] for d in raw["membership_observations"]["pair_decisions"]] == ["Q001"]
        return
    visual, output, usage = run_ordinary_membership(
        registry, file_bytes=b"", ocr_package=package, stage_callback=None
    )
    raw = usage["raw_usage"]
    check_receipt(raw)
    assert sent == ["primary"] and not raw["shared_source_review"]
    assert not raw["membership_evidence"]["provisional"] and not raw["membership_evidence"]["ownership"]
    result=raw["membership_output"]
    if reply=="review":
        assert not raw["membership_coverage"]["complete"] and result["island_statuses"][note]=="Member"
        assert result["coverage"]["questions"]==1 and result["coverage"]["pending"]==0
        assert raw["drawing_text"]["annotation_bindings"][0]["object_ids"]==["object-001"]
        return
    assert raw["membership_coverage"]["complete"], raw["membership_coverage"]
    if reply=="regions":
        assert len(output["objects"])==2 and result["shared_sources"][first]==["I01","I02"]
        parts = raw["membership_assembly"]["technical_regions"]
        assert {o["visual_group_ids"][0] for o in output["objects"]}==set(parts)
        assert set(issued).isdisjoint(parts) and all(v["source_id"]==first for v in parts.values())
        assert len(raw["drawing_text"]["annotation_bindings"][0]["object_ids"])==2
        return
    if reply=="misclassified":
        assert result["original_labels"][note]["type"]=="text_notes"
        assert {frozenset(o["visual_group_ids"]) for o in output["objects"]}=={frozenset([first,second]),frozenset([note])}
        return
    if reply=="reuse":
        from agents.detection_shared_sources import publish_zones
        zones=raw["source_zones"]
        publish_zones(zones,output,visual)
        assert len(zones["zones"])==1 and not zones["unresolved"] and not zones["replaced_sources"]
        assert set(o["visual_group_ids"][0] for o in output["objects"])=={first,second}
        return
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
    payload = answer([], [decision("Q001", "a", "b", "no_direct_link")], review="ab")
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
        "p",
        solo="ab",
        sources="p",
        links=[dict(source="p", anchor=k, mark="", witness="Callout " + k) for k in "ab"],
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
    assert not validator.is_valid(response)
    from agents.membership_input import decision_validator
    validator = decision_validator()
    validator.validate(response)
    assert parse_answer(json.dumps(response)) == response
    with pytest.raises(json.JSONDecodeError, match="Duplicate Membership"):
        parse_answer('{"pair_decisions":[{"verdict":"confirm","verdict":"no_direct_link"}]}')
    assert not validator.is_valid({**response, "island_statuses": {"member": ["a"]}})
    assert not validator.is_valid({**response, "pair_decisions": {"decisions": [], "observations": []}})
    response["solo"][0]["status"] = "Standalone"
    assert not validator.is_valid(response)


def test_linked_and_single_view_items_have_the_same_member_status():
    names = dict.fromkeys("abcde", "front_elevation")
    pairs = {"Q001": ("a", "b"), "X1": ("b", "c")}
    data = answer("abc", [decision(t, *p) for t, p in pairs.items()], solo="d", unrelated="e")
    got = resolve_fixture(data, pairs, names)
    assert got.coverage["complete"] and got.included == set("abcd")
    assert got.coverage["statuses"] == dict(a="Member", b="Member", c="Member", d="Member", e="Unrelated")
    assert got.coverage["single_view_ids"] == ["d"]
    data["pair_decisions"][1] = decision("X1", "b", "c", "no_direct_link")
    got = resolve_fixture(data, pairs, names)
    assert not got.coverage["complete"]
    data["solo"][2] = island("c", solo=True)
    got = resolve_fixture(data, pairs, names)
    assert got.coverage["complete"] and got.coverage["single_view_ids"] == ["c", "d"]
    data["solo"][-1] = data["solo"][0]
    got = resolve_fixture(data, pairs, names)
    assert {e["reason"] for e in got.coverage["errors"]} == {"missing_island", "unknown_or_duplicate_island"}


def test_inline_combined_evidence_is_scoped_to_a_single_decision():
    names = dict.fromkeys("abc", "front_elevation")
    pairs = {"Q001": ("a", "b"), "X1": ("b", "c")}
    data = answer("abc", [decision(t, *p, "same_item_combined") for t, p in pairs.items()])
    proof = data["pair_decisions"][0]["other"]
    proof.append(
        dict(
            criterion="Geometric & Visual Compatibility",
            witness_ids=[],
            observation="The offset opening returns at the clipped corner.",
        )
    )
    got = resolve_fixture(data, pairs, names)
    assert [row["pair_id"] for row in got.edges] == ["Q001"]
    assert dict(reason="insufficient_independent_proof", id="X1") in got.coverage["errors"]
    proof[0]["observation"] = data["pair_decisions"][0]["first"]["observation"].upper()
    assert not resolve_fixture(data, pairs, names).edges


def test_confirmation_cannot_create_a_proposal_or_steal_another_pairs_evidence():
    pairs = {"Q001": ("a", "b")}
    row = decision("Q001", "a", "b", "confirm")
    data = answer("ab", [row])
    for text in (row["first"]["observation"], ""):
        row["first"]["observation"] = text
        got = resolve_fixture(data, pairs, dict.fromkeys("ab", "front_elevation"))
        assert not got.edges and not got.coverage["complete"]
        assert got.coverage["errors"][0]["reason"] == "missing_or_invalid_evidence"


@pytest.mark.parametrize(
    "defect",
    ["old verdict", "old ledger", "absent finding", "missing first", "invented status", "missing other"],
)
def test_new_contract_rejects_old_or_partial_replies_before_assembly(defect):
    row = decision("Q001", "a", "b", "no_direct_link")
    data = answer([], [row], unrelated="ab")
    if defect == "old verdict":
        row["verdict"] = "insufficient_evidence"
    elif defect == "old ledger":
        data["island_actions"] = data.pop("solo")
    elif defect == "absent finding":
        del data["solo"][0]["finding"]
    elif defect == "missing first":
        del row["first"]
    elif defect == "invented status":
        data["solo"][0]["status"] = "Standalone"
    else:
        del row["other"]
    with pytest.raises(MembershipCoverageError, match="schema mismatch"):
        resolve_fixture(data, {"Q001": ("a", "b")}, dict.fromkeys("ab", "front_elevation"))


@pytest.mark.parametrize(
    "proof",
    [
        {"observation": " "},
        {"observation": "No evidence."},
        {"witness_ids": ["a"]},
        {"witness_ids": ["b"]},
        {"witness_ids": ["z"]},
        {"witness_ids": ["c", "c"]},
    ],
)
def test_even_a_negative_needs_a_comparison_and_only_additional_issued_witnesses(proof):
    row = decision("Q001", "a", "b", "no_direct_link", **proof)
    data = answer([], [row], unrelated="abc")
    got = resolve_fixture(data, {"Q001": ("a", "b")}, dict.fromkeys("abc", "front_elevation"))
    assert got.coverage["answered_pairs"] == 0
    with pytest.raises(MembershipCoverageError, match="missing_or_invalid_evidence"):
        require_coverage(got)


def test_member_requires_its_own_row_and_rejects_duplicates_and_conflicting_status():
    names = dict.fromkeys("abr", "front_elevation")
    names["r"] = "render"
    pairs = {"Q001": ("a", "b"), "Q002": ("a", "r")}
    rows = [decision("Q001", "a", "b", witness_ids=["r"]), decision("Q002", "a", "r", "b_supports_a")]
    data = answer("abr", rows, sources="r")
    result = resolve_fixture(data, pairs, names)
    require_coverage(result)
    assert result.edges[0]["evidence_facts"][0]["source_ids"] == ["a", "b", "r"]
    for change in (
        dict(solo=data["solo"][1:]),
        dict(sources=[]),
        dict(pair_decisions=rows[::-1]),
        dict(sources=[island("r", "Unrelated")]),
        dict(solo=[island("a", "Need Review"), island("b")]),
        dict(sources=[island("r", owners=[dict(anchor="a", mark="", witness="Same call.")])]),
        dict(sources=[island("r", owners=[dict(anchor="b", mark="", witness="Same object.")])]),
    ):
        with pytest.raises(MembershipCoverageError):
            require_coverage(resolve_fixture({**data, **change}, pairs, names))


def test_disputed_first_owner_and_extra_question_do_not_erase_established_members():
    names = dict.fromkeys("abc", "front_elevation")
    pairs = {"Q001": ("a", "b")}
    data = answer("ab", [decision("Q001", "a", "b")], review="c")
    extra = dict(
        affected_ids=["a"],
        source_ids=["a", "b"],
        question="Does the label apply to one run or both?",
        alternatives="One or two sets.",
    )
    data["extra_questions"] = [extra]
    got = resolve_fixture(data, pairs, names)
    require_coverage(got)
    assert got.coverage["pending_ids"] == ["c"]
    assert got.coverage["statuses"] == dict(a="Member", b="Member")
    assert len(got.coverage["review_required"]) == 2 and not got.coverage["complete"]
    data["extra_questions"].append(extra)
    with pytest.raises(MembershipCoverageError, match="invalid_review"):
        require_coverage(resolve_fixture(data, pairs, names))


def test_role_exception_does_not_edit_the_inventory_or_authorize_a_new_item():
    names = dict.fromkeys("ab", "front_elevation")
    row = dict(
        group_id="b", proposed_role="Document Context", source_ids=["b"], reason="The drawing is an index."
    )
    data = answer([], solo="a", unrelated="b")
    data["role_exceptions"] = [row]
    require_coverage(resolve_fixture(data, {}, names))
    data["solo"][1] = island("b", solo=True)
    with pytest.raises(MembershipCoverageError, match="member_without_owner"):
        require_coverage(resolve_fixture(data, {}, names))


def test_independent_notes_are_issued_and_checked_as_sources_only():
    names = dict(a="front_elevation")
    note = dict(annotation_id="n", administrative=False)
    data = answer(
        [], solo="a", sources="n", links=[dict(source="n", anchor="a", mark="", witness="Leader to A.")]
    )
    got = resolve_fixture(data, {}, names, [note])
    require_coverage(got)
    assert got.coverage["issued_islands"] == 1
    assert got.annotations[0]["view_ids"] == ["a"]
    note["administrative"] = True
    with pytest.raises(MembershipCoverageError, match="invalid_assignment"):
        require_coverage(resolve_fixture(data, {}, names, [note]))
