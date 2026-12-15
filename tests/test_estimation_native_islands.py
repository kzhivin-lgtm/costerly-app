import json

import pymupdf
import pytest

from tools.estimation_native_islands import extract_islands


def _extract(pdf_path, output, bbox=None, *, allow_raster=False):
    island = {
        "island_id": "front", "page_number": 1,
        "coordinate_frame_pixels": [1000, 1000],
        "bbox": bbox or {"top_left_x": 0, "top_left_y": 0,
                         "bottom_right_x": 1000, "bottom_right_y": 1000},
    }
    extract_islands(pdf_path, {"objects": [{"object_id": "cabinet", "islands": [island]}]}, output, "drawing", allow_raster=allow_raster)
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


def _bitmap_pdf(path, *, vector=False, broken=False):
    from io import BytesIO
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (1100, 800), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((100, 100, 1000, 700), outline="black", width=3)
    draw.line((550, 100, 550, 700), fill="black", width=3)
    draw.line((100, 340, 1000, 340), fill="black", width=3)
    if broken:
        # A dimension line with a break for the label is not a door separator.
        draw.line((100, 620, 500, 620), fill="black", width=3)
        draw.line((610, 620, 1000, 620), fill="black", width=3)
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")
    with pymupdf.open() as document:
        page = document.new_page(width=1100, height=800)
        page.insert_image(page.rect, stream=image_bytes.getvalue())
        if vector:
            page.draw_rect((120, 120, 450, 300), color=(0, 0, 0), width=1)
        document.save(path)


def test_bitmap_only_grid_enters_front_in_the_original_crop_frame(tmp_path):
    from tools.probe_estimation_v7_4_visual_front import prepare

    path = tmp_path / "image.pdf"
    _bitmap_pdf(path, broken=True)
    before = _extract(path, tmp_path / "native")
    assert before["candidates"] == []
    folder = tmp_path / "raster"
    after = _extract(path, folder, allow_raster=True)
    assert {**after, "candidates": []} == before
    assert (folder / "full/drawing-01.png").read_bytes() == (tmp_path / "native/full/drawing-01.png").read_bytes()
    _, frames, _ = prepare(folder, "drawing", source_review=True)
    cells = after["candidates"]
    assert len(cells) == 4 and all(cell["source"] == "raster_cell" for cell in cells)
    assert frames["front"]["contours"] == {c["id"]: c["bbox"] for c in cells}
    assert [c["id"] for c in cells] == ["C01", "C02", "C03", "C04"]
    assert max(c["bbox"][3] for c in cells) > 680


def test_mixed_source_keeps_all_native_evidence_unchanged(tmp_path):
    path = tmp_path / "mixed.pdf"
    _bitmap_pdf(path, vector=True)
    before = _extract(path, tmp_path / "native")
    assert before["candidates"]
    assert before == _extract(path, tmp_path / "mixed", allow_raster=True)


def test_raster_input_does_not_invent_a_grid_from_one_outline_or_blank_pixels():
    from use_cases.cycle_facts.raster_contours import raster_cells

    with pymupdf.open() as document:
        page = document.new_page(width=1100, height=800)
        assert not raster_cells(page.get_pixmap())
        page.draw_rect((100, 100, 750, 650), width=3)
        assert not raster_cells(page.get_pixmap())
