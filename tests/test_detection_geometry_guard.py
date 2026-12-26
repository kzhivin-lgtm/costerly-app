import pytest
from copy import deepcopy
from island_fixture import card, sheet, run, image
from agents.island_checks import inspect_sheet, REASONS
from agents.island_inventory import build_pages

frames = {1: dict(width=400, height=300)}
empty = build_pages({}, [], [], frames)[1]


@pytest.mark.parametrize(
    "box",
    [
        (0, 1, 0, 2),
        (-1, 0, 10, 20),
        (1, 1, 401, 2),
        (1, 2, 3, 301),
        (3, 5, 1, 1),
        (1, 2, 3),
        (1, 2, 3, 4, 5),
        (1.2, 2, 3, 4),
        (True, 1, 2, 3),
    ],
)
@pytest.mark.parametrize("field", ["bbox", "core_bbox"])
def test_corrupt_geometry_cannot_reach_membership(monkeypatch, box, field):
    v = card()
    v[field] = list(box)
    calls = []
    with pytest.raises(ValueError):
        run(monkeypatch, [dict(sheets=[sheet(v)])] * 2, calls=calls)
    assert len(calls) == 2


def test_minor_envelope_underflow_repaired_without_model(monkeypatch):
    _, _, r = run(monkeypatch, [dict(sheets=[sheet(card(bbox=[21, 20, 120, 118]))])])
    assert not r["targets"] and len(r["repairs"]) == 1
    assert r["sheets"][0]["islands"][0]["bbox"] == [20, 20, 120, 120]


@pytest.mark.parametrize("answer", ["no_mistake", "correction"])
def test_only_authorized_zone_changes(monkeypatch, answer):
    other = card(b=(220, 125, 320, 225))
    original = sheet(card(), card(), other)
    first = deepcopy(original)
    check = dict(z="p1z1", why="visible division", action=answer)
    if answer == "correction":
        check["patch"] = sheet(card())
        check["removed"] = [dict(index=2, why="Second view duplicates the first")]
    _, _, r = run(monkeypatch, [dict(sheets=[first]), dict(checks=[check])])
    assert r["sheets"][0] == (original if answer == "no_mistake" else sheet(other, card()))
    assert len(r["verification_calls"]) == 1


@pytest.mark.parametrize(
    "fault",
    [
        "page",
        "foreign",
        "neighbor",
        "empty",
        "event",
        "duplicate",
        "shift",
        "core",
        "evidence",
        "candidate",
        "omitted",
    ],
)
def test_invalid_correction_preserves_checked_original_and_flags_page(monkeypatch, fault):
    other = card(b=(220, 125, 320, 225))
    patch = sheet(card())
    change = dict(z="p1z1", why="visible division", action="correction", patch=patch)
    change["removed"] = [dict(index=2, why="Duplicate of the first")]
    v = patch["islands"][0]
    if fault == "page":
        patch["p"] = 2
    if fault == "foreign":
        change["z"] = "p2z1"
    if fault == "neighbor":
        patch["islands"] = [other]
    if fault == "empty":
        patch["islands"] = []
    if fault == "event":
        change["action"] = "no_mistake"
    if fault == "shift":
        v["core_bbox"] = v["bbox"] = [140, 20, 200, 40]
    if fault == "core":
        v["bbox"] = [20, 20, 65, 70]
    if fault == "evidence":
        v["ev"] = ["e1"]
    if fault == "candidate":
        v["cr"] = ["c1"]
    original = sheet(card(), card(), other)
    _, _, report = run(
        monkeypatch,
        [
            dict(sheets=[deepcopy(original)]),
            dict(checks=[change] * (2 if fault == "duplicate" else 0 if fault == "omitted" else 1)),
        ],
    )
    assert report["sheets"] == [original]
    assert report["review_pages"] == [1]
    assert report["verification_failures"][0]["z"] == "p1z1"


def test_partial_overlap_is_not_duplicate():
    s = sheet(card(), card(b=(105, 105, 210, 220)))
    assert inspect_sheet(s, empty, frames, image())[0] == []


def test_every_reason_has_a_concrete_detector():
    def evidence(*labels):
        return [dict(id=f"e{i + 1}", text=t, box=[x, 40, x + 10, 51]) for i, (t, x) in enumerate(labels)]

    card()
    cases = [
        (sheet(), dict(empty, cr={"c1": {"box": [30, 30, 80, 80]}})),
        (
            sheet(card(cr=["a", "b"])),
            dict(
                empty,
                cr={"a": {"box": [20, 20, 55, 110]}, "b": {"box": [80, 20, 120, 110]}},
                ev=evidence(("40", 21), ("120", 89)),
            ),
        ),
        (
            sheet(card(), card(b=(121, 20, 210, 120))),
            dict(empty, vectors=[[30, 40, 195, 40], [30, 60, 195, 60]]),
        ),
        (sheet(card(), card()), empty),
        (sheet(card(bbox=[200, 10, 320, 100])), empty),
        (sheet(card()), dict(empty, ev=evidence(("Client", 35), ("Дата", 51), ("פרויקט", 84)))),
        (
            sheet(card(ev=["e1"]), card(b=(90, 20, 185, 130), ev=["e1"])),
            dict(empty, ev=evidence(("120", 96))),
        ),
    ]
    found = set()
    for s, page in cases:
        signals, _, _ = inspect_sheet(s, page, frames, image())
        found.update(x[0] for x in signals)
    assert found == REASONS


@pytest.mark.parametrize("shape", [(1, 1, 4), (1, 4)])
def test_dimension_line_crosses_an_unassigned_label_outside_the_core(monkeypatch, shape):
    import cv2
    import numpy as np
    from types import SimpleNamespace

    line = np.array([131, 39, 131, 82], dtype=float).reshape(shape)
    monkeypatch.setattr(
        cv2, "createLineSegmentDetector", lambda *_: SimpleNamespace(detect=lambda _: (line,))
    )
    page = dict(empty, ev=[dict(id="e1", text="230mm", box=(128, 48, 184, 72))])
    signals, _, _ = inspect_sheet(sheet(card()), page, frames, image())
    assert any(reason == "clipped" and owners == {0} for reason, _, owners, _ in signals)
