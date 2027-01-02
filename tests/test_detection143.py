"""Detection 14.3. Native geometry may replace work only with local physical evidence."""
from array import array
from unittest.mock import Mock, patch

import numpy as np
import pymupdf
import pytest

from agents import island_classification as types
from agents.detection_dimensions import DimensionPage, orient
from agents.detection_page_fusion import rectangle
from agents.detection_pdf_marks import page_marks
from agents.detection_vectors import read_vectors
from agents.island_geometry import _endpoint_lookup
from agents.island_vector_edges import complete_views, native_linework, rail_box
from agents.ocr_dimension_chain import vector_decision


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_sparse_paint_order_matches_full_log_and_stops_at_text(rotation):
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.draw_line((10, 30), (60, 30))
        for x in (10, 60):
            page.draw_rect((x-2, 28, x+2, 32), fill=(0, 0, 0))
        page.insert_text((30, 26), "50")
        page.insert_text((80, 26), "A")
        page.insert_text((120, 26), "42")
        page.set_rotation(rotation)
        strokes, fills = array("f"), {}
        read_vectors(page, 1, 200, strokes=strokes, fills=fills)
        baseline = page_marks(page, 200, strokes)
        assert len(baseline["runs"]) == 2 and len(baseline["ends"]) == 1
        with patch.object(page, "get_bboxlog", wraps=page.get_bboxlog) as full:
            assert page_marks(page, 200, strokes, fills=fills) == baseline
            full.assert_not_called()
            assert page_marks(page, 200, strokes, fills={None: None}) == baseline
            full.assert_called_once()


def test_lookup_includes_endpoints_on_both_edges_only():
    lines = [(10, 20, 90, 30), (0, 50, 40, 50), (0, 30, 90, 30), (11, 55, 35, 90)]
    assert _endpoint_lookup(lines)((10, 20, 40, 50)) == lines[:2]


def test_native_linework_needs_both_axes_in_each_view_and_no_mixed_content():
    view = dict(t="top_view", core_bbox=[0, 0, 100, 100])
    other = dict(t="section", core_bbox=[150, 0, 250, 100])
    sheet = dict(islands=[view])
    page = dict(vectors=[], cr={})
    assert not native_linework(sheet, page, [])
    page["vectors"] = [(0, y, 100, y) for y in (10, 90)]
    assert not native_linework(sheet, page, [])
    page["vectors"].extend((x, 0, x, 100) for x in (20, 80))
    assert native_linework(sheet, page, [])
    assert not native_linework(dict(islands=[view, other]), page, [])
    assert not native_linework(dict(islands=[view, dict(t="unknown")]), page, [])
    page["cr"]["image"] = dict(sources=[("pdf", "r")], box=[200, 200, 210, 210])
    assert not native_linework(sheet, page, [])
    page["cr"]["image"]["margin_asset"] = True
    assert native_linework(sheet, page, [])
    page["cr"]["image"]["box"] = [0, 0, 100, 75]
    assert not native_linework(sheet, page, [])


def clipped(vertical=False):
    def turn(box):
        return list(orient(box, vertical))
    core = turn([100, 410, 500, 480])
    cards = [dict(t="front_elevation", core_bbox=core, bbox=core, cr=["g"])]
    region = dict(box=turn([90, 90, 520, 490]), sources=[("mistral_graphic_region", "r")])
    ev = [dict(id=str(y), box=turn([180, y, 209, y+15]), text=str(y)) for y in (210, 240)]
    vectors = [turn([100, y, 500, y]) for y in (100, 120, 420, 470)]
    vectors.extend(turn([x, 150, x, 460]) for x in (130, 160))
    return cards, dict(cr={"g": region}, ev=ev, vectors=vectors)


@pytest.mark.parametrize("vertical", [False, True])
def test_only_connected_view_recovers_with_external_labels(vertical):
    cards, page = clipped(vertical)
    issue = Mock()
    assert complete_views(cards, page, [], issue)
    assert cards[0]["core_bbox"] == list(orient([100, 100, 500, 470], vertical))
    assert cards[0]["bbox"] == page["cr"]["g"]["box"]
    assert cards[0]["ev"] == ["210", "240"]
    issue.assert_not_called()


def test_unconnected_borders_trigger_one_review_without_moving_core():
    cards, page = clipped()
    page["vectors"].pop()
    issue = Mock()
    assert not complete_views(cards, page, [], issue)
    issue.assert_called_once_with("clipped", (90, 90, 520, 490), [0], ["g"])
    assert cards[0]["bbox"] == [100, 410, 500, 480]


@pytest.mark.parametrize("obstacle", ["neighbor", "gap", "suspect", "no_strokes", "no_source"])
def test_partial_view_does_not_steal_a_neighbor_or_trust_graphics_alone(obstacle):
    cards, page = clipped()
    boundary = [90, 100, 600, 125]
    if obstacle == "neighbor":
        cards.append(dict(t="legend", core_bbox=boundary))
    if obstacle == "suspect":
        page["ev"][0]["suspect"] = True
    if obstacle == "no_strokes":
        page["vectors"] = []
    if obstacle == "no_source":
        page["cr"]["g"].pop("sources")
        assert not native_linework(dict(islands=cards), page, [])
    assert not complete_views(cards, page, [boundary] if obstacle == "gap" else [], Mock())
    assert cards[0]["bbox"] == [100, 410, 500, 480]


def test_stalled_rail_requires_distinct_values_a_consistent_scale_and_clear_edge():
    box = [0, 0, 300, 100]
    parts = [(10, 50), (50, 110), (110, 190)]
    lines = [(x, 120, u, 120) for x, u in parts]
    rows = [dict(text=str((u-x)//2), box=[(u+x)//2-7, 103, (u+x)//2+7, 117]) for x, u in parts]
    fragment = dict(box=[25, 105, 34, 115])
    assert rail_box(box, rows, [fragment], lines) == [0, 0, 300, 120]
    assert not rail_box(box, rows, [dict(box=[98, 104, 110, 115])], lines)
    assert not rail_box(box, rows, [], lines[:2])
    rows[1]["text"] = "31"
    assert not rail_box(box, rows, [], lines)


@pytest.mark.parametrize("original,second,expected", [
    ("title_block", "Date", "title_block"), ("title_block", "Client", "section"),
    ("legend", "Date", "section"),
])
def test_stamp_protection_does_not_promote_other_types_or_use_outside_fields(original, second, expected):
    cards = {"a": dict(t=original, p=1, bbox=[0, 0, 100, 100])}
    labels = [dict(box=[0, y, 40, y+10], text=t) for y, t in ((0, "Client"), (11, second), (95, "Project"))]
    with patch.object(types, "plan", return_value=[[{"local": [{"key": "a", "text": "{}"}]}]]), patch.object(types, "send", return_value={"a": "section"}):
        assert types.classify_islands(cards, {1: dict(ev=labels)}, [], None, {}) == {"a": expected}


def local_chain(values=("3", "4"), vertical=False, missing=None):
    def tr(box):
        return orient(box, vertical)
    runs, ends, strokes = {}, {}, []
    for i, (x, u) in enumerate(((20, 50), (50, 90))):
        center = (x+u)/2
        q = tr((center-4, 86, center+4, 98))
        runs[i] = values[i], q, 90 if vertical else 0, 14, q
        marks = [(2*i+j, tr((a-2, 98, a+2, 102))) for j, a in enumerate((x, u))]
        ends[i] = [marks, []]
        if not (i and missing == "rail"):
            strokes.append(tr((x-5, 100, u+5, 100)))
    for x in (20, 50, 90):
        if x != 50 or missing != "witness":
            strokes.append(tr((x, 90, x, 110)))
        if x != 50 or missing != "tick":
            strokes.append(tr((x-2, 98, x+2, 102)))
    geometry = DimensionPage(dict(runs=runs, ends=ends, strokes=np.array(strokes, np.float32).tobytes()))
    geometry.scale = 2
    bbox = tr((20, 83, 90, 100))
    region = dict(bbox=bbox, reason="conflicting_readings", conflict_kind="dimension", refs=["g", "r"])
    readings = [dict(text="".join(values), source="google_page", bbox=rectangle(bbox)),
                dict(text="98", source="rapidocr_ppocrv6_tiny", bbox=rectangle(bbox))]
    return region, readings, geometry, {}


@pytest.mark.parametrize("vertical", [False, True])
def test_detail_scale_preserves_each_printed_label_without_computing_values(vertical):
    v = vector_decision(1, *local_chain(vertical=vertical))
    assert [v["observations"][i]["text"] for i in v["accepted"]] == ["3", "4"]
    assert v["intervals"][0]["span"][2] == v["intervals"][1]["span"][0]


@pytest.mark.parametrize("fault", [
    "tick", "witness", "rail", "wrong_ratio", "leading_zero", "only_one_number",
    "same_mark", "no_second_source", "different_digits", "missing_end", "wrong_location",
    "two_rails", "same_scale", "number_without_ink",
])
def test_detail_scale_abstains_on_missing_or_ambiguous_evidence(fault):
    values = {"wrong_ratio": ("3", "5"), "leading_zero": ("03", "4")}.get(fault, ("3", "4"))
    region, rows, geometry, comparison = local_chain(values=values, missing=fault)
    if fault == "only_one_number":
        geometry.cells.clear()
        geometry.cells[0, 0].append(geometry.runs[0])
    if fault == "same_mark":
        geometry.ends[1][0][0] = geometry.ends[0][0][1]
    if fault == "no_second_source":
        rows[0]["source"] = "native_pdf_text"
    if fault == "different_digits":
        rows[0]["text"] = "3.4"
    if fault == "wrong_location":
        rows[0]["bbox"] = rectangle((200, 300, 230, 310))
    if fault == "missing_end":
        geometry.ends[1][0] = []
    if fault == "same_scale":
        geometry.scale = 10
    if fault == "number_without_ink":
        geometry = DimensionPage(dict(runs={i: (r.text, r.box, r.turn, r.size, None)
                                            for i, r in geometry.runs.items()},
                                      ends=geometry.ends, strokes=geometry.lines.tobytes()))
        geometry.scale = 2
    if fault == "two_rails":
        for side in geometry.ends.values():
            side[1] = [(n+10, (x, y-3, u, v-3)) for n, (x, y, u, v) in side[0]]
        lines = np.vstack((geometry.lines, geometry.lines - [0, 3, 0, 3]))
        geometry = DimensionPage(dict(runs={i: (r.text, r.box, r.turn, r.size, r.ink)
                                            for i, r in geometry.runs.items()},
                                      ends=geometry.ends, strokes=lines.astype(np.float32).tobytes()))
        geometry.scale = 2
    assert vector_decision(1, region, rows, geometry, comparison) is None
