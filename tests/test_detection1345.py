"""Conflict scope and post-Discovery evidence on synthetic, page-local inputs."""

from concurrent.futures import Future
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from agents import ocr_comparison as comparison
from agents.detection_page_fusion import rectangle, valid
from agents.ocr_conflicts import value_key
from agents.ocr_dimension_chain import chain_split
from agents.ocr_reread import reconcile_crop, reread_regions, resolved_measurements

BOX = (60, 60, 150, 80)


def reading(text, source, box=BOX, **extra):
    return dict(page_number=1, text=text, source=source, bbox=rectangle(box), **extra)


def view(kind="front_elevation", page=1):
    return dict(
        page_number=page,
        representation_kind=kind,
        bbox=rectangle((0, 0, 220, 160)),
        core_bbox=rectangle((40, 90, 180, 145)),
    )


def conflict(*values, views=None, vectors=()):
    sources = ("google_page", "mistral_ocr", "native_pdf_text", "rapidocr")
    rows = [
        reading(t, sources[i], reading_id=str(i), confidence=0.97)
        for i, t in enumerate(values)
    ]
    pc = dict(
        page_number=1, google=rows[:1], unresolved=[[r["reading_id"] for r in rows]]
    )
    ev = dict(page_comparison=[pc], literal_items=rows[1:])
    regions = reread_regions(
        dict(page_number=1), ev, views or [view()], vectors=vectors
    )
    return regions, ev, rows


@pytest.mark.parametrize("kind", ["title_block", "legend"])
def test_administrative_skip_retains_original_and_protects_overlapping_views(kind):
    regions, ev, rows = conflict("A-12", "A-13", views=[view(kind), view(page=2)])
    assert (
        not regions
        and ev["page_comparison"][0]["reread_screen"][0]["reason"] == "administrative"
    )
    assert ev["literal_items"] == rows[1:]
    assert conflict("30 mm", "80 mm", views=[view(kind), view()])[0]


def test_meaningful_disagreement_requires_context_or_an_explicit_value():
    assert not conflict("description", "descriptlon")[0]
    assert not conflict("TITLE", "TITIE")[0]
    assert not conflict("Panel 30 mm wide", "PaneI 30ММ wide")[0]
    assert not conflict("Install AB-12 here", "lnstall AB-12 here")[0]
    assert not conflict("Oak", "Ash")[0]
    for kind in ("material_sample", "schedule", "specification_table"):
        assert (
            conflict("Oak", "Ash", views=[view(kind)])[0][0]["conflict_kind"]
            == "material"
        )
    assert conflict("Oak", "Ash", vectors=[(72, 72, 85, 130)])[0]
    assert not conflict("Oak", "Ash", vectors=[(72, 72, 75, 75)])[0]
    for x, y in (
        ("ЖБ - 07", "ЖБ-7"),
        ("ד-04", "ד-01"),
        ("AB 01", "AB-01"),
        ("-30 mm", "30 mm"),
        ("30 mm", "30 cm"),
        ("Panel 30 mm wide", "Panel 30 cm wide"),
        ("Panel 30 mm wide", "Panel 35 mm wide"),
        ("Install AB-12 here", "Install AB-13 here"),
        ("MDF", "HDF"),
        ("finish oak", "finish ash"),
    ):
        assert value_key(x) != value_key(y) and conflict(x, y)[0]
    for x, y in (("xn - 07", "XN-07"), ("ЖБ ‑ 007", "ЖБ-007"), ("30 ММ", "30mm")):
        assert value_key(x) == value_key(y) and not conflict(x, y)[0]


def test_authority_is_per_provider_and_per_printed_occurrence():
    regions, ev, rows = conflict("A-12", "A-13", "A-12")
    other = reading("A-13", "mistral_ocr", (10, 10, 40, 26))
    assert not regions and resolved_measurements(rows + [other], ev) == [
        rows[0],
        rows[2],
        other,
    ]
    assert conflict("100", "100", "200")[
        0
    ]  # optical votes cannot override a PDF discrepancy
    region = conflict("A-12", "A-13")[0][0]
    google = reading("A-12", "google_crop")
    assert not reconcile_crop(1, region, [google], primary=rows[:2])[0]
    assert reconcile_crop(1, region, [google], primary=rows)[0] == [google]
    assert not reconcile_crop(
        1, region, [google], primary=[rows[2] | {"bbox": other["bbox"]}]
    )[0]
    ev["reread_decisions"] = [reconcile_crop(1, region, [google])[1]]
    assert resolved_measurements(rows + [other], ev) == [other]


def test_only_complete_coincident_codes_can_vote():
    region = conflict("A-15", "A-18")[0][0]
    fragment = reading("A", "google_crop", (60, 60, 79, 80), word_number=4)
    full = reading("A - 15", "google_crop", derived_line=True, word_numbers=[4, 5, 6])
    alternative = reading("A-15", "mistral_crop")
    eligible, vote = reconcile_crop(1, region, [fragment, full, alternative])
    assert vote["accepted"] == [1, 2] and eligible == [full, alternative]
    assert vote["status"] == "confirmed" and vote["observations"][0] == fragment
    assert not reconcile_crop(
        1, region, [fragment, full | {"text": "A 15"}, alternative]
    )[0]
    assert not reconcile_crop(
        1, region, [fragment, full, alternative | {"text": "A-18"}]
    )[0]


def dimension_sheet(symbol):
    im = Image.new("L", (220, 160), 255)
    pen = ImageDraw.Draw(im)
    paths = []
    for y, ends in ((80, [60, 80, 110, 150]), (120, [60, 150])):
        pen.line([(ends[0], y), (ends[-1], y)], 0)
        for x in ends:
            if symbol == "slash":
                pen.line((x - 4, y + 4, x + 4, y - 4), 0)
            if symbol == "dot":
                pen.ellipse((x - 3, y - 3, x + 3, y + 3), fill=0)
            if symbol == "box":
                pen.rectangle((x - 3, y - 3, x + 3, y + 3), fill=0)
            if symbol == "extension":
                pen.line((x, y - 7, x, y + 7), 0)
            if symbol in {"open", "closed", "reverse"}:
                q = 4 if symbol != "reverse" else -4
                pts = [(x - q, y - 4), (x, y), (x - q, y + 4)]
                if symbol == "closed":
                    pen.polygon(pts, 0)
                else:
                    pen.line(pts, 0)
        if symbol == "vector":
            paths.extend((l, y, r, y) for l, r in zip(ends, ends[1:]))
    return im, paths


def total():
    return reading("9", "google_page", (98, 91, 112, 109), method="agreement")


@pytest.mark.parametrize(
    "symbol",
    ["vector", "slash", "extension", "dot", "box", "open", "closed", "reverse"],
)
@pytest.mark.parametrize("vertical", [False, True])
def test_chain_needs_physical_intervals_printed_digits_and_independent_total(
    symbol, vertical
):
    im, paths = dimension_sheet(symbol)
    group = reading("234", "google_crop")
    mark = total()
    if vertical:
        im = im.transpose(Image.Transpose.TRANSPOSE)
        paths = [(b, a, d, c) for a, b, c, d in paths]
        for r in (group, mark):
            a, b, c, d = valid(r["bbox"])
            r["bbox"] = rectangle((b, a, d, c))
    parts, number = chain_split(im, im.size, [group], [mark], paths)
    assert number == 9 and [p["text"] for p in parts] == ["2", "3", "4"]
    assert not chain_split(im, im.size, [group], [], paths)
    assert not chain_split(im, im.size, [group], [mark | {"text": "8"}], paths)
    assert not chain_split(im, im.size, [group | {"text": "244"}], [mark], paths)
    assert not chain_split(
        im, im.size, [group], [mark | {"method": "local_reread"}], paths
    )


def runner(monkeypatch, image, count, read):
    monkeypatch.setattr(comparison, "get_secret", lambda k: "test")
    run = comparison.OCRComparison.for_document(
        b"fixture", "test", "test.pdf", count, None
    )
    events = []
    monkeypatch.setattr(
        run, "_event", lambda op, model, meta, *args: events.append(meta)
    )
    monkeypatch.setattr(run, "_read", read)
    data = BytesIO()
    image.save(data, "PNG")
    for p in range(1, count + 1):
        result = Future()
        result.set_result(
            (
                dict(
                    raster_size=image.size, image_sha256="image", response_ref="saved"
                ),
                [],
            )
        )
        run.inputs[p] = (data.getvalue(), result)
    run.primary_rows = {}
    run.primary_ready = True
    return run, events


def test_identical_crops_reuse_calls_but_reproject_each_occurrence(monkeypatch):
    calls = []

    def read(provider, stage, page, data, start, region):
        calls.append((provider, stage))
        x, y, _, _ = region["page_pixels"]
        return dict(provider=provider, response_ref="saved"), [
            dict(text="230", bbox=rectangle((60 - x, 60 - y, 150 - x, 80 - y)))
        ]

    im = Image.new("L", (220, 160), 255)
    run, events = runner(monkeypatch, im, 6, read)
    boxes = [(60, 60 + i, 150, 80 + i) for i in range(6)]
    ev = dict(
        missing_readings=[
            dict(page_number=p, bbox=rectangle(b)) for p, b in enumerate(boxes, 1)
        ]
    )
    pages = [dict(page_number=p, dimensions=im.size) for p in run.inputs]
    run._finish(pages, ev, {}, [], [])
    assert sorted(calls) == [("google", "crop"), ("mistral", "crop")]
    assert len(events[0]["reused_windows"]) == 5
    assert [
        (r["page_number"], valid(r["observations"][0]["bbox"]))
        for r in ev["reread_decisions"]
    ] == list(enumerate(boxes, 1))


@pytest.mark.parametrize("after_crop", [False, True])
def test_chain_decision_suppresses_glued_value_only_here(monkeypatch, after_crop):
    im, _ = dimension_sheet("extension")
    calls = []

    def read(provider, stage, page, data, start, region):
        calls.append(provider)
        x, y, _, _ = region["page_pixels"]
        return dict(provider=provider, response_ref="saved"), [
            dict(text="234", bbox=rectangle((60 - x, 60 - y, 150 - x, 80 - y)))
        ]

    run, events = runner(monkeypatch, im, 1, read)
    _, ev, primary = conflict("284" if after_crop else "234", "224")
    ev["page_comparison"][0]["marks"] = [total()]
    out = []
    run._finish([dict(page_number=1, dimensions=im.size)], ev, {}, [view()], out)
    assert len(calls) == (2 if after_crop else 0)
    assert events[0]["local_chains"][0]["before_crop"] is not after_crop
    other = reading("234", "google_page", (60, 15, 150, 35))
    assert [r["text"] for r in out] == ["2", "3", "4"]
    assert resolved_measurements(primary + out + [other], ev) == out + [other]
