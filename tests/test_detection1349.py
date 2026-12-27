"""Same-page recovery, duplicate protection and bounded edge repairs. No providers."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from agents import detection_coordinate_ocr as rapid
from agents import island_checks as checks
from agents import ocr_adapter
from agents.detection_coordinates import fit_reading, near_contains
from agents.detection_coverage import _defer_disputed_edges, annotation_state
from agents.detection_page_fusion import rectangle, valid
from agents.island_discovery import envelope_coverage
from agents.island_inventory import locate
from agents.island_layout import improved_sheet
from agents.ocr_conflicts import administrative
from agents.ocr_pair_fusion import project_readings
from island_fixture import card, image, sheet


def test_only_coincident_projections_with_shared_facts_can_disagree_in_type():
    page = dict(cr={}, ev=[dict(id="e", box=[45, 30, 65, 45])])
    a, b = card(), card("side_elevation")
    for other in (card("title_block"), card("section"), dict(b, mods=["detail"]),
                  dict(b, bbox=[20, 20, 121, 120])):
        assert not checks.merge_duplicates([a, other], page)
    assert not checks.merge_duplicates([a, b], dict(ev=[], cr={}))
    assert not checks.merge_duplicates([a, b], page, {id(b)})
    cards = [a, b]
    assert not checks.merge_duplicates(cards, page, exact_only=True)
    fix, = checks.merge_duplicates(cards, page)
    assert cards == [a] and a["ev"] == ["e"]
    assert fix["types"] == ["front_elevation", "side_elevation"]


@pytest.mark.parametrize("edge,merged", [(115, True), (114, False)])
def test_edge_tolerance_does_not_change_duplicate_iou(edge, merged):
    cards = [card(), card(b=(20, 20, edge, 120))]
    page = dict(cr={}, ev=[dict(id="e", box=[30, 30, 55, 40])])
    assert bool(checks.merge_duplicates(cards, page)) is merged


def test_retry_needs_local_support_and_must_keep_old_label_in_envelope_only():
    old = sheet(card(b=(70, 15, 134, 130)))
    candidate = sheet(card(b=(20, 10, 111, 150)))
    saved = deepcopy(candidate)
    rows = [dict(box=[25, 20, 48, 36]), dict(box=[113, 85, 119, 100])]
    source = dict(box=[20, 10, 120, 150], sources=[("pdf", "vector")])
    page = dict(cr={"g": source}, ev=rows)
    outlines = [dict(box=[250, 10, 350, 150], basis="measured_path")]
    answer = improved_sheet(old, candidate, outlines, page)
    only, = answer["islands"]
    assert only["core_bbox"] == [20, 10, 111, 150]
    assert only["bbox"] == [20, 10, 119, 150] and candidate == saved
    assert improved_sheet(old, candidate, outlines, dict(page, cr={})) is None
    assert improved_sheet(old, candidate, outlines, dict(page, ev=rows[1:])) is None
    assert improved_sheet(old, sheet(*candidate["islands"] * 2), outlines, page) is None
    rows.append(dict(box=[117, 90, 130, 110]))
    assert improved_sheet(old, candidate, outlines, page) is None


@pytest.mark.parametrize("axis", [0, 1])
def test_outline_retry_accepts_only_local_rounding_and_never_absorbs_neighbor(axis):
    def rect(x, y, u, v):
        return [y, x, v, u] if axis else [x, y, u, v]
    outline = [dict(box=rect(10, 10, 110, 100), basis="measured_outline")]
    proposal = sheet(card(b=rect(13, 10, 110, 100)))
    page = dict(ev=[], cr={})
    got = improved_sheet(sheet(), proposal, outline, page)
    assert got["islands"][0]["bbox"] == outline[0]["box"]
    assert got["islands"][0]["core_bbox"] == rect(13, 10, 110, 100)
    neighbor = sheet(card(b=rect(0, 10, 12, 100)))
    assert improved_sheet(neighbor, proposal, outline, page) is None
    assert improved_sheet(sheet(), sheet(card(b=rect(14, 10, 110, 100))), outline, page) is None


def test_coverage_is_exact_and_a_shared_edge_never_steals_a_neighbor():
    cards = [card()]
    ev = [dict(id="a", box=[21, 30, 123, 45]), dict(id="b", box=[70, 60, 108, 121])]
    page = dict(cr={}, ev=ev)
    locate(cards, page)
    assert envelope_coverage(cards, page)["partial"] == ["a", "b"]
    by_id = {r["id"]: r for r in ev}
    neighbors = cards + [card(b=(121, 75, 160, 90))]
    locate(neighbors, page)
    assert not checks._finish_label_edges(neighbors, by_id, [])
    assert not checks._finish_label_edges(cards, by_id, [[121, 90, 150, 115]])
    assert checks._finish_label_edges(cards, by_id, [])
    assert cards[0]["bbox"] == [20, 20, 123, 121]
    assert cards[0]["core_bbox"] == [20, 20, 120, 120]
    assert envelope_coverage(cards, page)["full"] == 2


def test_axis_relative_slack_caps_and_does_not_rescue_empty_or_far_boxes():
    assert near_contains([0, 0, 600, 200], [0, 0, 606, 201])
    assert not near_contains([0, 0, 600, 200], [0, 0, 607, 201])
    assert not near_contains([0, 0, 600, 200], [0, 191, 602, 202])
    for invalid in [(101, 10, 102, 11), (99, 5, 101, 15), (1, 5, 0, 20),
                    (0, 0, 0, 10), (1, 2, float("nan"), 5)]:
        assert fit_reading(invalid, 100, 100) is None


def test_mistral_delivery_and_projection_use_one_edge_policy_and_keep_raw():
    frame = rectangle((20, 10, 220, 110))
    boxes = [dict(x1=100, y1=1, x2=x, y2=25) for x in (203, 204)]
    raw = deepcopy(boxes)
    img = dict(frame, image_annotation=dict(literal_items=[dict(text="30", bbox_px=b) for b in boxes]))
    invalid = []
    assert annotation_state(img, invalid) == "populated" and invalid == [1]
    assert valid(ocr_adapter._pixel_bbox(boxes[0], img, frame)) == (120, 11, 220, 35)
    assert ocr_adapter._pixel_bbox(boxes[1], img, frame) is None
    assert boxes == raw


def test_rapid_and_google_keep_raw_vertices_and_use_actual_crop_pixels(monkeypatch):
    points = [(-1, 10), (35, 10), (35, 19), (-1, 19)]
    data = SimpleNamespace(txts=["120"], boxes=[points], scores=[.9])
    monkeypatch.setattr(rapid, "_engine", lambda _: lambda *a, **kw: data)
    size, rows = rapid.read_page_labels(image((100, 50)), None)
    assert rows[0]["source_polygon"] == points
    assert valid(rows[0]["bbox"]) == (0, 10, 35, 19)
    g, = project_readings("google", "crop", 1, [dict(text="120", polygon=points)],
                          (400, 300), (200, 150), window=(40, 20, 140, 70))
    assert g["source_polygon"] == points
    assert valid(g["bbox"]) == (80, 60, 150, 78)
    assert g["polygon"][0] == (80, 60)


@pytest.mark.parametrize("other,source_right,page,defer", [
    ("80 mm", 203, 1, True), ("30 MM", 203, 1, False), ("80 mm", 200, 1, False),
    ("80 mm", 203, 2, False),
])
def test_tolerance_cannot_promote_a_disputed_image_annotation(other, source_right, page, defer):
    frame = dict(rectangle((0, 0, 200, 100)), id="a")
    raw = dict(x1=100, y1=10, x2=source_right, y2=30)
    box = rectangle((100, 10, 200, 30))
    label = dict(bbox=box, source_image_id="a", source_bbox_px=raw, text="30 mm",
                 page_number=1, source="mistral_ocr", coordinate_basis="page_pixels")
    peer = dict(page_number=page, text=other, bbox=box, source="google_page")
    _defer_disputed_edges(dict(page_number=1, images=[frame]), dict(literal_items=[label]), [peer], [])
    assert (label["bbox"] is None) is defer
    assert (label["coordinate_basis"] == "unlocalized") is defer
    assert label["text"] == "30 mm" and label["source_bbox_px"] == raw


def test_near_stamp_is_administrative_unless_a_drawing_also_claims_it():
    stamp = dict(t="title_block", bbox=rectangle((0, 0, 120, 100)))
    assert administrative([20, 10, 123, 45], [stamp])
    assert not administrative([20, 10, 124, 45], [stamp])
    assert not administrative([20, 10, 123, 45], [stamp, dict(stamp, t="front_elevation")])


def test_disputed_graphic_just_outside_bbox_is_only_a_hint():
    for spill, expected in [(1, False), (3, False), (4, True)]:
        box = [20, 20-spill, 120, 120]
        pg = dict(p=1, size=(400, 300), ev=[], vectors=[],
                  cr={"c1": dict(box=box, sources=[("mistral_graphic_region", "g")])})
        s = sheet(card(), excluded=[dict(region_id="c1", why="Represented by the drawing")])
        signals, _, _ = checks.inspect_sheet(s, pg, image())
        assert any("c1" in refs for _, _, _, refs in signals) is expected
        assert s["islands"][0]["core_bbox"] == [20, 20, 120, 120]


def test_only_a_small_clipped_core_can_be_repaired_on_a_patch():
    pg = dict(p=1, size=(400, 300), cr={}, ev=[], vectors=[])
    current = sheet(card())
    locate(current["islands"], pg)
    zone, = checks.zones(current, pg, [("clipped", [20, 20, 125, 120], {0}, set())])
    zone["evidence"] = []
    answer = dict(action="correction", patch=sheet(card(b=(20,20,125,120), bbox=[20,20,123,120])))
    view, = checks.checked_patch(answer, zone, pg, [])["islands"]
    assert view["bbox"] == view["core_bbox"] == [20, 20, 125, 120]
    assert answer["patch"]["islands"][0]["bbox"][2] == 123
    answer["patch"]["islands"][0]["bbox"][2] = 121
    with pytest.raises(ValueError, match="clips the core"):
        checks.checked_patch(answer, zone, pg, [])
