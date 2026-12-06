import json

import pymupdf
import pytest

from tools.estimation_native_islands import extract_islands


def _extract(pdf_path, output, bbox=None):
    island = {
        "island_id": "front", "page_number": 1,
        "coordinate_frame_pixels": [1000, 1000],
        "bbox": bbox or {"top_left_x": 0, "top_left_y": 0,
                         "bottom_right_x": 1000, "bottom_right_y": 1000},
    }
    extract_islands(pdf_path, {"objects": [{"object_id": "cabinet", "islands": [island]}]}, output, "drawing")
    packet = json.loads((output / "estimation-offline-all-islands-evidence.json").read_text())
    return packet["documents"]["drawing"][0]


@pytest.mark.parametrize("stroke_width", [0, .01, .24, .36, .48, .65, 1.68])
@pytest.mark.parametrize("page_scale", [1, 2])
def test_same_panel_boundaries_survive_cad_pen_weights_and_page_scales(tmp_path, stroke_width, page_scale):
    """Pen weight is presentation; it must not remove closed cabinet geometry."""
    panels = [(40, 40, 120, 80), (40, 80, 120, 120), (40, 120, 120, 160),
              (40, 160, 120, 200), (160, 40, 240, 200), (240, 40, 320, 200)]
    source = tmp_path / "cabinet.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=400 * page_scale, height=400 * page_scale)
        for panel in panels:
            page.draw_rect(pymupdf.Rect(*(v * page_scale for v in panel)),
                           color=(0, 0, 0), width=stroke_width)
        if stroke_width == 0:
            # draw_rect(width=0) omits the PDF operator and leaves the default 1pt.
            # Write a real PDF hairline so this case verifies its native admission.
            for xref in page.get_contents():
                document.update_stream(xref, b"0 w\n" + document.xref_stream(xref))
        assert all(path["width"] == pytest.approx(stroke_width) for path in page.get_drawings())
        document.save(source)
    view = _extract(source, tmp_path / "geometry")
    actual = sorted(tuple(round(v, 3) for v in row["bbox"]) for row in view["candidates"])
    expected = sorted(tuple(v * 2.75 for v in panel) for panel in panels)
    assert actual == expected


def test_closed_geometry_still_requires_black_strokes_and_minimum_area(tmp_path):
    source = tmp_path / "dimensions.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=400, height=400)
        page.draw_rect(pymupdf.Rect(40, 40, 120, 200), color=(0, 0, 0), width=.24)
        # Open dimension/extension lines must not become closed panel candidates.
        for start, end in [((160, 40), (160, 200)), ((160, 200), (240, 200)),
                           ((240, 200), (240, 40))]:
            page.draw_line(start, end, color=(0, 0, 0), width=.24)
        page.draw_rect(pymupdf.Rect(280, 40, 360, 200), color=(1, 0, 0), width=.24)
        page.draw_rect(pymupdf.Rect(40, 240, 42, 242), color=(0, 0, 0), width=.24)
        document.save(source)
    view = _extract(source, tmp_path / "geometry")
    assert len(view["candidates"]) == 1
    assert view["candidates"][0]["bbox"] == pytest.approx([110, 110, 330, 550])


@pytest.mark.parametrize(("left", "expected"), [(98, 2), (100, 2), (101, 2), (102, 2), (103, 1)])
def test_native_outline_respects_source_pixel_margin_in_upscaled_island(tmp_path, left, expected):
    source = tmp_path / "panels.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=400, height=400)
        page.draw_rect(pymupdf.Rect(40, 40, 80, 200), color=(0, 0, 0), width=.24)
        page.draw_rect(pymupdf.Rect(90, 40, 130, 200), color=(0, 0, 0), width=.24)
        document.save(source)

    bbox = {"top_left_x": left, "top_left_y": 0, "bottom_right_x": 500, "bottom_right_y": 600}
    view = _extract(source, tmp_path / "geometry", bbox)
    assert view["bbox_normalized"] == [left / 1000, 0, .5, .6]
    assert view["edge_margin_px"]["x"] >= 5
    assert len(view["candidates"]) == expected
