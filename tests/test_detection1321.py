"""Discovery and island verification regression controls. No external services."""

import json
from copy import deepcopy

import pytest
from island_fixture import near_duplicate, card, run, sheet

from agents.detection_page_fusion import rectangle
from agents.island_checks import zones
from agents.island_inventory import build_pages, reconcile_candidates, validate


def duplicate_fix(z, view, **fields):
    return dict(z=z, action="correction", why="Two copies of one view", patch=sheet(view), **fields)


def test_shared_page_region_and_intersecting_boxes_do_not_expand_edit_rights():
    frames = {1: dict(width=400, height=300)}
    package = {"evidence": {"graphic_regions": [dict(page_number=1, bbox=rectangle([0, 0, 400, 300]))]}}
    page = build_pages(package, [], [], frames)[1]
    views = [card(b=(i * 20, 5, i * 20 + 36, 60), cr=["c1"]) for i in range(13)]
    signals = [("clipped", views[i]["bbox"], {i}, set()) for i in (3, 4)]
    scopes = list(zones(sheet(*views), page, signals))
    assert [x["indices"] for x in scopes] == [[3], [4]]
    assert all(x["cr"] == ["c1"] and len(x["before"]["islands"]) == 1 for x in scopes)


@pytest.mark.parametrize(
    "removed",
    [
        [],
        [dict(index=2, why=" ")],
        [dict(index=3, why="Outside scope")],
        [dict(index=1, why="Reason"), dict(index=1, why="Again")],
    ],
)
def test_every_removal_needs_a_distinct_local_index_and_reason(monkeypatch, removed):
    original = sheet(card(), near_duplicate())
    answer = duplicate_fix("p1z1", card(), removed=removed)
    _, _, report = run(monkeypatch, [dict(sheets=[deepcopy(original)]), dict(checks=[answer]), dict(checks=[answer])])
    assert report["sheets"] == [original]
    assert report["review_pages"] == [1] and len(report["verification_failures"]) == 1


def test_only_invalid_zone_rolls_back_even_when_the_two_share_a_candidate(monkeypatch):
    region = dict(candidate_region_id="sheet", page_number=1, bbox=rectangle([0, 0, 400, 300]))
    a = card()
    b = card(b=(200, 10, 310, 90))
    # The cores agree but the envelopes differ by more than 5 percent.
    # Otherwise Python resolves both copies before a model correction is possible.
    a2 = dict(near_duplicate(a), bbox=[20, 20, 140, 120])
    b2 = dict(near_duplicate(b), bbox=[200, 10, 330, 90])
    source = sheet(a, a2, b, b2)
    checks = [
        duplicate_fix("p1z1", a, removed=[dict(index=2, why="Same front view")]),
        duplicate_fix("p1z2", b),
    ]
    _, _, report = run(monkeypatch, [dict(sheets=[source]), dict(checks=checks), dict(checks=checks[1:])], regions=[region])
    assert report["sheets"] == [sheet(b, b2, a)]
    assert report["verification_failures"] == [
        dict(p=1, z="p1z2", reason="island removed without explanation")
    ]
    assert len(report["calls"]) == 1
    assert [x["zones"] for x in report["verification_calls"]] == [["p1z1", "p1z2"], ["p1z2"]]


def test_invalid_verification_schema_is_local_to_one_page(monkeypatch):
    a, b = sheet(card(), near_duplicate()), sheet(card(), near_duplicate(), p=2)
    checks = [
        duplicate_fix("p1z1", card(), removed=[dict(index=2, why="Same view")]),
        dict(z="p2z1", action="correction", why="Patch missing"),
    ]
    _, _, report = run(monkeypatch, [dict(sheets=[a, b]), dict(checks=checks), dict(checks=checks[1:])], n=2)
    assert report["sheets"] == [sheet(card()), b]
    assert report["review_pages"] == [2]
    assert report["verification_failures"][0]["reason"] == "invalid patch schema"


def test_timeout_preserves_input_and_does_not_log_provider_text(monkeypatch):
    original = sheet(card(), near_duplicate())

    def timeout(req):
        raise TimeoutError("private response text")

    _, _, r = run(monkeypatch, [dict(sheets=[deepcopy(original)]), timeout, timeout])
    assert r["sheets"] == [original] and r["review_pages"] == [1]
    assert r["verification_failures"] == [dict(p=1, z="p1z1", reason="TimeoutError")]
    assert "private response text" not in json.dumps(r)


def test_graphic_reconciliation_does_not_sanitize_ocr_or_geometry():
    from agents.island_inventory import contract
    page = dict(p=1, ev=[], cr={"c1": {"box": [20, 20, 30, 30]}}, size=(400, 300))
    baseline = sheet(card(), excluded=[dict(region_id="private-id", why="blank")])
    issues = reconcile_candidates(baseline, page)
    assert [r["reason"] for r in issues] == ["unknown_exclusion"]
    assert "private-id" not in json.dumps(issues)
    assert baseline == sheet(card())
    for change in (dict(ev=["missing"]), dict(cr=["c1"])):
        invalid = sheet(card(**change))
        reconcile_candidates(invalid, page)
        assert not contract()[2].is_valid(dict(sheets=[invalid]))
    with pytest.raises(ValueError):
        validate(sheet(card(core_bbox=[0, 0, 500, 30])), page, {1: page})


def test_accepted_removal_cannot_drop_linked_reading(monkeypatch):
    facts = [
        dict(
            fact_id="label",
            page_number=1,
            text="Oak",
            source="native_pdf_text",
            bbox=rectangle([40, 40, 55, 56]),
        )
    ]
    base = sheet(card(), dict(near_duplicate(), bbox=[20, 20, 140, 120]))
    change = duplicate_fix("p1z1", card(b=(60,20,120,120)), removed=[dict(index=2, why="Same drawing")])
    _, _, report = run(monkeypatch, [dict(sheets=[deepcopy(base)]), dict(checks=[change]), dict(checks=[change])], facts=facts)
    assert report["sheets"] == [base]
    assert report["verification_failures"][0]["reason"] == "correction loses linked evidence"
