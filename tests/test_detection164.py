"""Position coverage, scoped projections and mark recovery at the real stage boundaries."""

from copy import deepcopy

import pytest
from jsonschema import Draft202012Validator

from agents import compact_json, detection_version
from agents.membership16.handoff import bind_review_objects, registry_views
from agents.membership16.verification import scan, task, verify_membership
from agents.ocr_reread import reconcile_crop, reread_regions
from test_detection161 import example, finish, group, owner, technical


def positions(*, overlap=False):
    reply = technical()
    for key, mark, title, x, r in [("A", "J-03", "bench", 0, 500), ("B", "J-04", "wall unit", 490 if overlap else 500, 1000)]:
        portions = [dict(view=v, region=[x, 0, r, 1000]) for v in ("2.1", "2.2")]
        reply["orders"]["S2"].append(dict(group(["2.1", "2.2"]), mark=mark, caption=title,
                                           source="2.1", regions=portions))
    return reply


def test_shared_projections_keep_independent_registry_components_and_bindings():
    a = example()
    reply = positions()
    Draft202012Validator(a.technical().schema).validate(reply)
    a.group(reply)
    ownership = a.ownership()
    assert "J-04" in ownership.blocks[-1]["text"]
    initial, audit = finish(a, [owner("2.3", ["I01", "I02"]), owner("2.10", ["I02"], "item")])
    final, _, log = verify_membership(a, initial, lambda _: pytest.fail("unnecessary resolution"))
    assert final is initial and log["status"] == "skipped"
    assert len(initial.included) == 4 and not initial.edges
    assert len(audit["technical_regions"]) == 4
    ids = {v: i for i, keys in enumerate(audit["item_components"], 1) for v in keys}
    assert set(ids) == set(initial.included)
    extra = registry_views([dict(g, group_id=a.full[u]) for u, g in a.catalog.items()],
                           set(initial.included), audit["technical_regions"])
    assert len({v["bbox"]["top_left_x"] for v in extra}) == 2
    out = deepcopy(audit["output"])
    out["review_required"] = [dict(item_ids=["I02"], scope="item")]
    assert bind_review_objects(out, ids, audit["technical_regions"]) == [2]


def test_conflicting_regions_do_not_consume_a_whole_island_or_an_unrelated_group():
    a = example()
    answer = positions(overlap=True)
    answer["orders"]["S2"].extend(technical(group(["2.10"]))["orders"]["S2"])
    a.group(answer)
    assert set(a.owner) == {"2.10"}
    assert {v for q in a.questions for v in q["affected_ids"]} == {"2.1", "2.2"}


@pytest.mark.parametrize("label", ["unknown", "section", "text_notes", "detail"])
def test_visibility_and_promotion_are_independent_of_discovery_role(label):
    a = example()
    a.tech.clear()
    for g in a.catalog.values():
        g.update(role="Supporting Evidence", representation_kind=label)
    a.addr["readings"]["2.1"] = [("05- ]", "m"), ("05-1", "l"), ("דלת", "n")]
    a.centers = {"m": (17, 35), "l": (17, 35), "n": (25, 35)}
    request = a.technical()
    assert len(request.sizes) == 5 and request.targets == []
    text = request.blocks[-1]["text"]
    assert "@17,35 05- ] / @17,35 05-1 / @25,35 דלת" in text
    a.group(positions())
    assert len(a.groups) == 2


def test_missing_order_on_a_covered_sheet_cannot_be_closed_by_keep():
    a = example()
    answer = positions()
    answer["orders"]["S2"][-1].update(views=[], regions=[])
    a.group(answer)
    a.ownership()
    initial, _ = finish(a, [owner("2.3", ["I01"]), owner("2.10", ["I01"], "item")])
    draft, sources, groups = scan(a)
    assert len(groups) == 1 and groups["R1"]["reason"] == "missing_order"
    req = task(draft, sources, groups)
    assert compact_json.membership_observation_schema(req.schema)
    assert "J-04" in req.blocks[-1]["text"]
    calls = []

    def send(request):
        calls.append(request)
        return dict(group_decisions=[dict(question_id="R1", decision="keep", basis="No more proof.")])

    final, reports, audit = verify_membership(a, initial, send)
    assert final.included == initial.included and len(calls) == 1
    assert audit["held"] == {"R1": "requires_new_boundary"}
    assert reports["output"]["review_required"][0]["reason"] == "missing_order"


def test_reread_damaged_mark_and_adjacent_caption_without_a_numeric_vote(monkeypatch):
    monkeypatch.setattr(detection_version, "STAGED_MEMBERSHIP", True)

    def box(x, y, r, b):
        return dict(top_left_x=x, top_left_y=y, bottom_right_x=r, bottom_right_y=b)

    mark = dict(reading_id="m", text="03- ]", source="google", page_number=1, bbox=box(10, 12, 32, 22))
    caption = dict(mark, reading_id="c", text="closet", bbox=box(36, 12, 62, 22))
    other = dict(caption, reading_id="d", text="closed", source="mistral")
    views = [dict(page_number=1, bbox=box(0, 0, 150, 100))]
    pc = dict(page_number=1, google=[mark, caption], unresolved=[["c", "d"]])
    evidence = dict(page_comparison=[pc], literal_items=[other])
    areas = reread_regions(dict(page_number=1), evidence, views)
    assert len(areas) == 2 and all(z["conflict_kind"] == "item_mark" for z in areas)
    g = dict(mark, text="03", source="google_crop")
    rapid = dict(g, source="rapidocr", confidence=0.98)
    assert not reconcile_crop(1, areas[0], [g, rapid])[0]
    rows = [dict(g, text="E-03"), dict(g, text="E-03", source="mistral_crop")]
    assert reconcile_crop(1, areas[0], rows)[0] == rows
    assert mark["text"] == "03- ]"


def test_invalid_technical_region_cannot_expand_to_the_whole_view():
    a = example()
    reply = positions()
    reply["orders"]["S2"] = reply["orders"]["S2"][:1]
    reply["orders"]["S2"][0]["regions"][0]["region"] = [0, 5, 1100, 900]
    a.group(reply)
    assert "2.1" not in a.owner and "2.2" in a.owner
    assert any(q["affected_ids"] == ["2.1"] for q in a.questions)


@pytest.mark.parametrize("source, boundary", [(True, False), (False, True), (True, True)])
def test_verification_prompt_and_wire_match_exactly_the_issued_questions(source, boundary):
    from agents.membership16 import verification
    a = example()
    a.group(positions())
    a.ownership()
    questions = {"R1": dict(reason="measured_split", affected_ids=["2.1"], pair_ids=[], item_ids=["I01"])} if boundary else {}
    req = task(a, {"2.3": ["missing_ownership"]} if source else {}, questions)
    wanted = ({"sources"} if source else set()) | ({"group_decisions"} if boundary else set())
    assert set(req.schema["properties"]) == set(req.schema["required"]) == wanted
    assert (verification.SOURCES in req.prompt) is source
    assert (verification.GROUPS in req.prompt) is boundary
    for field, spec in req.schema["properties"].items():
        row = spec["items"]
        assert not row["additionalProperties"]
        assert set(row["properties"]) == set(row["required"])
        assert field in req.prompt
        for name, rule in row["properties"].items():
            assert name in req.prompt
            assert all(value in req.prompt for value in rule.get("enum", []))
    wire = req.request("unit")
    wire["output_config"]["effort"] = "low"
    req.check(wire)
    wire["messages"][0]["content"][-1]["text"] += " Return extra fields."
    with pytest.raises(ValueError, match="delivery changed"):
        req.check(wire)


def test_recurring_mark_index_uses_separate_evidence_and_preserves_zeroes():
    from agents.membership16.structure import position_index
    a = example()
    a.ev.readings = [dict(page_number=p, text=text, fact_id=str(p) + text)
                     for p, codes in [(1, ["003-", "004-", "005-", "910", "6-"]),
                                      (2, ["003-", "004-"]), (3, ["005-", "6", "910"])] for text in codes]
    codes, index = position_index(a)
    assert index == {1: {"003-", "004-", "005-"}}
    assert codes == {2: {"003-": ["2003-"], "004-": ["2004-"]}, 3: {"005-": ["3005-"]}}
    a.ev.readings = [q for q in a.ev.readings if q["page_number"] != 1]
    assert position_index(a) == ({}, {})


@pytest.mark.parametrize("other, coordinated", [("003-", True), ("03-", False), ("004-", False)])
def test_cross_sheet_continuation_needs_matching_print_and_correspondence(other, coordinated):
    from agents.membership16.structure import continuations
    a = example()
    a.pages["2.2"] = 3
    a.position_index = {2: {"003-": ["a"]}, 3: {other: ["b"]}}
    a.orders = {"left": {"mark": "003-"}, "right": {"mark": other}}
    proposals = [dict(group([v]), order_key=k, criteria=["D", "M"])
                 for v, k in [("2.1", "left"), ("2.2", "right")]]
    assert len(continuations(a, deepcopy(proposals))) == 2
    a.dims = {v: ["1938", "602"] for v in a.pages}
    result = continuations(a, proposals)
    assert len(result) == (1 if coordinated else 2)
    if coordinated:
        assert result[0]["views"] == ["2.1", "2.2"]
        assert a.reports["continuations"] == {"right": "left"}


@pytest.mark.parametrize("decision", ["valid", "overlap", "missing", "duplicate", "transport"])
def test_regional_resolution_restores_only_scoped_views_and_survives_failure(decision):
    a = example()
    reply = positions(overlap=True)
    for row in reply["orders"]["S2"]:
        row["criteria"] = ["D", "M"]
    reply["orders"]["S2"].extend(technical(group(["2.10"]))["orders"]["S2"])
    a.group(reply)
    a.ownership()
    assert a.targets == ["2.3"]
    initial, audit = finish(a, [owner("2.3", ["I01"])])
    assert len(a.groups) == 1
    calls = []

    def send(req):
        calls.append(req)
        assert set(req.schema["properties"]) == {"portions"}
        assert compact_json.membership_observation_schema(req.schema)
        assert all(k in req.prompt for k in ("portions", "parts", "region", "question_id", "order_key"))
        if decision == "transport":
            raise TimeoutError()
        parts = [dict(order_key="S2.1", region=[0, 0, 500, 1000]),
                 dict(order_key="S2.2", region=[490 if decision == "overlap" else 500, 0, 1000, 1000])]
        if decision == "missing":
            parts.pop()
        elif decision == "duplicate":
            parts.append(parts[0])
        msg = dict(portions=[dict(question_id=q, parts=parts) for q in req.targets])
        Draft202012Validator(req.schema).validate(msg)
        return msg

    final, reports, log = verify_membership(a, initial, send)
    assert len(calls) == 1 and audit["output"] == log["input_8_8"]
    assert len(a.groups) == 1 and not a.scoped
    if decision == "valid":
        assert len(final.included) == 5 and len(reports["technical_regions"]) == 4
        assert len(reports["output"]["items"]) == 3 and final.coverage["complete"]
    else:
        assert not final.coverage["complete"] and initial.included == final.included
        assert not reports["technical_regions"]
