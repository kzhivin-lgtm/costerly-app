"""Verification is conditional, source-scoped and independent of document identifiers."""

from copy import deepcopy

import pytest

from agents import compact_json
from agents.detection_page_fusion import rectangle
from agents.membership16.structure import drawing_marks
from agents.membership16.verification import verify_membership
from test_detection161 import example, finish, group, owner, technical


def draft(*, split=False, held=(), setup=None):
    a = example()
    if setup:
        setup(a)
    items = [group(["2.1"]), group(["2.2"])] if split else [group(["2.1", "2.2"])]
    a.group(technical(*items))
    a.ownership()
    rows = [owner("2.3", ["I01"]), owner("2.10", ["I02" if split else "I01"], "item")]
    answer, _ = finish(a, [r for r in rows if r["source"] not in held and r["source"] in a.targets])
    return a, answer


def run(base, answer, reply):
    calls = []
    original = deepcopy(base.reports)

    def send(task):
        calls.append(task)
        assert compact_json.membership_observation_schema(task.schema)
        assert task.stage == "verification" and set(task.schema["required"]) == set(reply)
        return reply

    final, reports, audit = verify_membership(base, answer, send)
    assert len(calls) == 1 and audit["input_8_8"] == original["output"]
    assert base.reports == original
    return final, reports["output"], audit


def test_clean_exact_identity_without_provider():
    a, answer = draft()
    final, reports, audit = verify_membership(a, answer, lambda _: pytest.fail("clean input"))
    assert final is answer and reports is a.reports
    assert audit["status"] == "skipped" and (audit["checked_items"], audit["checked_sources"]) == (1, 4)


def test_verification_receives_the_complete_disputed_text():
    a, answer = draft(held=["2.3"])
    note = "long instruction " * 15
    a.addr["readings"]["2.3"] = [("B1", "a"), (note, "b"), ("סוף", "c")]

    def send(task):
        assert "B1 / " + note.strip() + " / סוף" in task.blocks[-1]["text"]
        return {"sources": [owner("2.3", ["I01"], "written_item")]}

    _, _, audit = verify_membership(a, answer, send)
    assert audit["status"] == "verified"


def test_shared_source_and_local_instruction_both_survive():
    a, answer = draft(split=True, held=["2.3", "2.10"])
    final, out, audit = run(a, answer, {"sources": [
        owner("2.3", ["I01", "I02"], "visual_evidence"), owner("2.10", ["I02"], "written_item"),
    ]})
    assert audit["status"] == "verified" and final.coverage["complete"]
    assert out["shared_sources"][a.full["2.3"]] == ["I01", "I02"]
    assert len(final.links) == 2 and len(final.annotations) == 1
    assert out["items"][1]["annotations"][0]["scope"] == "item"


@pytest.mark.parametrize("bad", [
    [], [owner("2.3", ["I99"], "visual_evidence")], [owner("2.3", ["I01"], "visual_evidence")] * 2,
    [owner("2.3", ["I01"], "unrelated")], [owner("2.3", [], "review")], [{"source": "2.3"}],
    [owner("2.3", ["I01"], "written_item")], [owner("2.3", ["I01", "I01"], "visual_evidence")],
])
def test_invalid_rows_do_not_displace_good_sources(bad):
    a, answer = draft(held=["2.3", "2.10"])
    final, out, audit = run(a, answer, {"sources": [
        *bad, owner("2.10", ["I01"], "written_item"), owner("2.2", ["I01"], "visual_evidence"),
    ]})
    assert audit["unissued"] == 1 and audit["accepted"] == ["2.10"]
    assert final.coverage["pending_ids"] == [a.full["2.3"]]
    assert len(final.annotations) == 1 and not final.links
    assert out["items"][0]["technical_views"] == audit["input_8_8"]["items"][0]["technical_views"]


def test_unflagged_wrong_pointer_detected_and_repaired():
    a, answer = draft(split=True)
    assert answer.coverage["complete"]
    a.pointers["2.3"] = {"2.2"}
    final, out, audit = run(a, answer, {"sources": [owner("2.3", ["I02"], "visual_evidence")]})
    assert audit["sources"] == {"2.3": ["conflicting_pointer"]}
    assert final.coverage["complete"] and final.links[0]["anchor"] == a.full["2.2"]
    assert not out["items"][0]["supporting_evidence"]


def test_unflagged_title_fragment_and_unavailable_provider_preserve_review():
    a, answer = draft()
    a.admin.add("2.10")
    a.catalog["2.10"].update(representation_kind="title_block", bbox=rectangle([1, 1, 80, 90]))
    a.catalog["2.3"]["bbox"] = rectangle([3, 5, 78, 87])
    # Build a real administrative exclusion before scanning.
    a.group(technical(group(["2.1", "2.2"])))
    a.ownership()
    answer, _ = finish(a, [owner("2.3", ["I01"])])
    final, _, audit = run(a, answer, {"sources": [owner("2.3", [], "unrelated")]})
    assert audit["sources"] == {"2.3": ["title_block_scope"]}
    assert final.coverage["complete"] and not final.links
    calls = []

    def unavailable(task):
        calls.append(task)
        raise TimeoutError()

    final, reports, audit = verify_membership(a, answer, unavailable)
    assert len(calls) == 1 and audit["status"] == "fallback"
    assert final.links == answer.links and not final.coverage["complete"]
    assert reports["output"]["review_required"][0]["reason"] == "title_block_scope"


def test_one_failed_or_malformed_call_cannot_erase_accepted_work():
    a, answer = draft(held=["2.3"])
    for problem in [ValueError("malformed"), RuntimeError("timeout"), OSError("transport")]:
        visits = []

        def send(task):
            visits.append(task)
            raise problem

        final, reports, audit = verify_membership(a, answer, send)
        assert final is answer and reports is a.reports
        assert len(visits) == 1 and audit["status"] == "fallback" and not audit["accepted"]


@pytest.mark.parametrize("paired", [False, True])
def test_technical_join_needs_independent_proof_and_remaps_every_owner(paired):
    def setup(a):
        a.measured["Q001"] = dict(basis="Measured correspondence.", refs=[], criteria=["M"])
        if paired:
            a.complementary.add("Q001")
    a, answer = draft(split=True, setup=setup)
    final, out, audit = run(a, answer, {"group_decisions": [
        dict(question_id="R1", decision="join", basis="Matching paired section and spans."),
    ]})
    assert len(out["items"]) == (1 if paired else 2)
    assert audit["status"] == ("verified" if paired else "partial")
    assert len(final.links) == len(final.annotations) == 1
    if paired:
        assert audit["owner_remap"] == {"I02": "I01"} and out["items"][0]["annotations"]
        assert final.annotations[0]["view_ids"] == [a.full["2.1"]]
    else:
        assert out["review_required"][0]["item_ids"] == ["I01", "I02"]


def test_registered_stamp_requires_local_ocr_not_a_specific_heading_language():
    cat = {"u": dict(page_number=5, representation_kind="title_block")}
    pages = {5: {"stamp_match": {"text": "AB42"}}}
    for label in ("Название чертежа", "שם השרטוט", "Planzeichnung"):
        facts = {"u": [{"text": label}, {"text": "AB42"}]}
        assert drawing_marks({}, cat, facts, pages) == {5: "ab42"}
    assert drawing_marks({}, cat, {"u": [{"text": "CD21"}]}, pages) == {}


def test_coordinated_plan_missing_one_recipient_requires_both_uses():
    a, answer = draft(split=True)
    a.sets = [dict(plans=["2.3"], spans_mm={"2.1": ["1161"], "2.2": ["510"]})]
    a.pointers["2.3"] = {"2.1", "2.2"}
    for ids in [["I02"], ["I01", "I02"]]:
        final, out, audit = run(a, answer, {"sources": [owner("2.3", ids, "visual_evidence")]})
        assert audit["sources"] == {"2.3": ["missing_plan_recipient"]}
        assert len(final.links) == len(ids)
        if len(ids) == 1:
            assert not final.coverage["complete"] and final.links == answer.links
        else:
            assert final.coverage["complete"] and out["shared_sources"][a.full["2.3"]] == ids


def test_partial_uses_stay_scoped_and_cannot_be_replaced_by_a_whole_guess():
    a = example()
    a.group(technical(group(["2.1"]), group(["2.2"])))
    a.ownership()
    answer, _ = finish(a, [owner("2.3", ["I01"], region=[0, 0, 490, 1000]),
                           owner("2.3", ["I02"], region=[510, 0, 1000, 1000])])
    final, _, audit = run(a, answer, {"sources": [
        owner("2.3", ["I02"], "visual_evidence"), owner("2.10", ["I01"], "written_item")
    ]})
    assert audit["unissued"] == 1 and final.coverage["complete"]
    assert final.links == answer.links and len(final.links) == 2


def contested():
    a = example()
    a.catalog["2.10"]["representation_kind"] = "specification_table"
    a.pages_meta[2]["stamp_match"] = {"text": "AB43"}
    a.product_marks = {"ab43", "xy71"}
    a.addr["readings"]["2.10"] = [("AB43", "fact")]
    a.ev.rows[a.packet.pairs["Q001"]]["dims"] = [
        dict(why="registered", z=[x, x]) for x in ("1632", "740")
    ]
    proposal = technical()
    proposal["uncertain"].append(dict(affected_ids=["2.1", "2.2"], question="Adjacent or independent?",
                                        alternatives=["one order", "two orders"]))
    return a, proposal


def test_entire_contested_product_keeps_local_recipient_and_reaches_verification():
    a, proposal = contested()
    a.group(proposal)
    assert len(a.groups) == 1 and a.disputed_orders == {"2.1", "2.2"}
    a.ownership()
    answer, reports = finish(a, [owner(s, ["I01"]) for s in a.targets])
    assert reports["output"]["review_required"][0]["item_ids"] == ["I01"]
    assert not answer.edges and not answer.coverage["complete"]
    final, out, _ = run(a, answer, {"group_decisions": [
        dict(question_id="R1", decision="keep", basis="Coordinated returns.")
    ]})
    assert final.coverage["complete"] and len(out["items"]) == 1 and len(final.links) == 2


@pytest.mark.parametrize("cause", ["competing_product", "no_schedule", "repeated_span", "separator", "partial"])
def test_wrong_provisional_join_is_never_inferred_from_a_sheet_or_shared_measurement(cause):
    from agents.membership16.structure import disputed_set
    a, _ = contested()
    if cause == "competing_product":
        a.addr["readings"]["2.3"] = [("XY71", "another")]
    if cause == "no_schedule":
        a.catalog["2.10"]["representation_kind"] = "text_notes"
    if cause == "repeated_span":
        a.ev.rows[a.packet.pairs["Q001"]]["dims"] = [dict(why="registered", z=["20", "20"])] * 5
    if cause == "separator":
        a.reported_lines.add("Q001")
    if cause == "partial":
        a.tech.append("2.3")
    assert disputed_set(a, ["2.1", "2.2"]) is None


def test_unplaced_views_block_cross_sheet_leakage_but_explicit_reference_survives():
    from agents.membership16.structure import foreign_without_reference
    a, proposal = contested()
    a.group(proposal)
    a.groups["I02"] = group(["3.1"])
    a.pages["3.1"] = 3
    a.pages_meta[3] = {"stamp_match": {"text": "XY71"}}
    assert foreign_without_reference(a, "2.3", "I02")
    a.addr["readings"]["2.3"] = [("XY71", "mark")]
    assert not foreign_without_reference(a, "2.3", "I02")
    a.addr["readings"]["2.3"] = []
    a.pointers["2.3"].add("3.1")
    assert not foreign_without_reference(a, "2.3", "I02")


@pytest.mark.parametrize("bad", [None, {}, {"sources": {}}, {"sources": [], "group_decisions": []}])
def test_broken_optional_envelope_returns_the_usable_baseline(bad):
    a, answer = draft(held=["2.3"])
    final, reports, audit = verify_membership(a, answer, lambda _: bad)
    assert final is answer and reports is a.reports and audit["status"] == "fallback"
    assert final.coverage["pending_ids"] == [a.full["2.3"]] and len(final.annotations) == 1
