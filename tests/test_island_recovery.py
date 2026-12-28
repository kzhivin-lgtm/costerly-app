"""Offline controls for local recovery between Discovery and a layout retry."""

from copy import deepcopy
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from agents import island_discovery as discovery
from agents.island_recovery import recover_sheet


def drawing():
    image = Image.new("L", (200, 200), "white")
    page = dict(p=1, size=image.size, titles=set(), vector_ids=[], vectors=[
        (10, 20, 110, 20), (10, 60, 110, 60),
        (10, 70, 50, 70), (50, 70, 110, 70), (10, 85, 110, 85),
    ], cr={"c1": dict(box=(8, 18, 114, 67), sources=[["pdf", "g"]])}, ev=[
        dict(id="e1", text="400", box=(23, 64, 37, 68)),
        dict(id="e2", text="600", box=(73, 64, 87, 68)),
        dict(id="e3", text="1000", box=(52, 77, 68, 83)),
    ])
    draw = ImageDraw.Draw(image)
    for segment in page["vectors"]:
        draw.line(segment, fill=0)
    data = BytesIO()
    image.save(data, "PNG")
    gap = (20, 25, 99, 53)
    layout = dict(initial_gaps=[gap], outlines=[dict(box=gap, basis="separate_outline")])
    return page, dict(p=1, islands=[], excluded=[]), layout, data.getvalue()


def test_atomic_recovery_keeps_labels_outside_the_core_and_preserves_notes(monkeypatch):
    page, sheet, layout, image = drawing()
    frame = (11, 71, 46, 81)
    page["ev"].extend([dict(id="s1", text="local", box=(13, 72, 26, 78)),
                       dict(id="s2", text="note", box=(28, 72, 43, 78))])
    monkeypatch.setattr("agents.island_recovery.trace_edges",
                        lambda *args, note_frames: note_frames.append(frame))
    before = deepcopy(sheet)
    trial = recover_sheet(page, sheet, layout, image)
    assert sheet == before
    view, note = trial["islands"]
    assert view == dict(t="unknown", core_bbox=[10, 20, 110, 60], bbox=[8, 18, 114, 85])
    assert note == dict(t="text_notes", bbox=list(frame), core_bbox=list(frame))
    assert layout["local_recovery"]["proposals"][0]["chains"][0]["refs"] == ["e1", "e2", "e3"]
    assert recover_sheet(page, trial, layout, image) is None


@pytest.mark.parametrize("reason", [
    "no_vectors", "excluded", "competition", "text", "shared", "one_path",
    "no_total", "wrong_sum", "wrong_scale", "suspect", "ambiguous_interval",
    "dimension_band", "neighbor", "second_gap",
])
def test_ambiguous_recovery_defers_the_entire_sheet(reason):
    page, sheet, layout, image = drawing()
    if reason == "no_vectors":
        page["vectors"] = []
    elif reason == "excluded":
        sheet["excluded"] = [dict(region_id="c1", why="fragment")]
    elif reason == "competition":
        page["cr"]["c2"] = deepcopy(page["cr"]["c1"])
    elif reason == "text":
        page["cr"]["c1"]["sources"] = [["fusion_text_cluster", "a"]]
    elif reason == "shared":
        layout["initial_gaps"].append((22, 24, 101, 54))
    elif reason == "one_path":
        page["vectors"].pop(0)
    elif reason == "no_total":
        page["vectors"].pop()
    elif reason == "wrong_sum":
        page["ev"][2]["text"] = "1001"
    elif reason == "wrong_scale":
        page["ev"][0]["text"] = page["ev"][1]["text"] = "500"
    elif reason == "suspect":
        page["ev"][0]["suspect"] = True
    elif reason == "ambiguous_interval":
        page["vectors"].append((12, 70, 48, 70))
    elif reason == "dimension_band":
        layout["outlines"][0]["basis"] = reason
    elif reason == "neighbor":
        box = [98, 72, 160, 93]
        sheet["islands"].append(dict(t="unknown", core_bbox=box, bbox=box))
    elif reason == "second_gap":
        gap = (125, 30, 150, 67)
        page["cr"]["c2"] = dict(box=gap, sources=[["pdf", "other"]])
        layout["initial_gaps"].append(gap)
        layout["outlines"].append(dict(box=gap, basis="separate_outline"))
    original = deepcopy(sheet)
    assert recover_sheet(page, sheet, layout, image) is None
    assert original == sheet


@pytest.mark.parametrize("complete", [True, False])
def test_only_complete_recovery_skips_the_single_page_retry(monkeypatch, complete):
    page, sheet, layout, image = drawing()
    if not complete:
        page["ev"].pop()
    pages = {1: page, 2: dict(page, p=2, cr={}, ev=[], vectors=[])}
    report = dict(calls=[], delivery_errors=[], candidate_issues=[], votes=[])
    retries = []

    def deliver(batches, *args):
        assert len(batches) == 1
        yield batches[0], dict(sheets=[deepcopy(sheet), dict(sheet, p=2)])

    def repeat(batch, *args, **kwargs):
        retries.extend(row["p"] for row in batch)
        return dict(sheets=[deepcopy(sheet)])

    monkeypatch.setattr(discovery, "page_outlines", lambda pg, _: layout["outlines"] if pg["p"] == 1 else [])
    monkeypatch.setattr(discovery, "request_batches", deliver)
    monkeypatch.setattr(discovery, "send", repeat)
    result = discovery.read_sheets(pages, [image, image], None, report, False, None)
    audit = report["layout_checks"][1]
    assert not report["delivery_errors"]
    assert audit["local_recovery"]["applied"] == complete
    assert bool(audit["uncovered"]) != complete
    assert bool(result[0]["islands"]) == complete
    assert retries == ([] if complete else [1])
    assert result[1]["islands"] == []
