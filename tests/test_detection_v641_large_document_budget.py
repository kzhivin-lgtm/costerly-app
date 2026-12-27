"""Capacity planning and complete response delivery."""

from copy import deepcopy
import pytest
from agents import island_discovery as pipeline
from island_fixture import run, card, sheet


@pytest.mark.parametrize("n", [1, 2, 4, 5, 10, 29, 100, 101, 225])
@pytest.mark.parametrize("capacity", [1, 4, 100])
def test_planner_preserves_all_inputs_in_order(monkeypatch, n, capacity):
    monkeypatch.setattr(pipeline, "IMAGE_LIMIT", capacity)
    rows = [dict(p=i, text="a" * 50, sizes=[(10, 10)], images=[b"image"]) for i in range(n)]
    before = deepcopy(rows)
    batches = list(pipeline.plan(rows, 900))
    assert all(len(b) <= capacity for b in batches)
    assert [r for b in batches for r in b] == before
    assert len(batches) == (n + capacity - 1) // capacity


@pytest.mark.parametrize("factor", ["bytes", "text", "image"])
def test_budget_uses_actual_contents(monkeypatch, factor):
    row = dict(p=1, text="a", sizes=[(100, 100)], images=[b"x"])
    if factor == "bytes":
        monkeypatch.setattr(pipeline, "REQUEST_BYTES", 8)
    if factor == "text":
        row["text"] = "x" * 115000
    if factor == "image":
        row["sizes"] = [(7000, 7000)]
    assert list(pipeline.plan([row, row], 3000)) == [[row], [row]]


def test_single_image_exceeding_transport_is_visible(monkeypatch):
    monkeypatch.setattr(pipeline, "REQUEST_BYTES", 4)
    with pytest.raises(ValueError):
        run(monkeypatch, [])


def test_split_delivery_does_not_repeat_or_renumber_views(monkeypatch):
    monkeypatch.setattr(pipeline, "IMAGE_LIMIT", 2)
    # The two workers can reach the provider in either order. Keep the
    # intentionally reversed first reply and missing fourth page.
    def answer(request):
        keys = tuple(request["output_config"]["format"]["schema"]["properties"]["sheets"]["required"])
        return {
            ("p1", "p2"): dict(sheets=[sheet(card(), p=2), sheet(card())]),
            ("p3", "p4"): dict(sheets=[sheet(card(), p=3)]),
            ("p4",): dict(sheets=[sheet(p=4)]),
            ("p5",): dict(sheets=[sheet(card(), p=5)]),
        }[keys]
    _, _, report = run(
        monkeypatch,
        [answer] * 4,
        n=5,
    )
    assert [r["page_numbers"] for r in report["calls"]] == [[1, 2], [3, 4], [4], [5]]
    assert len(report["islands"]) == 4 and len(report["sheets"]) == 5
