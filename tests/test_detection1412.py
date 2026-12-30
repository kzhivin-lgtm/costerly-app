"""Keep projection evidence independent of item eligibility and protect previous document votes."""

from copy import deepcopy

import pymupdf
import pytest

from agents.anthropic_adapter import build_detection_view_evidence_packages
from agents.detection_dimension_chains import native_dimension_span_reader
from agents.detection_page_fusion import rectangle
from agents.detection_projections import comparison_sets, supported_triangle
from agents.detection_vectors import read_vectors
from agents.detection_view_text import annotation_regions, classify_page_readings
from agents.dimension_fingerprint import prepare_dimensions
from agents.dimension_paths import Capture
from agents.island_inventory import role
from agents.membership_ocr import prepare_island_ocr
from agents import document_scale


def check(monkeypatch, types, *, noise=None, vector=False, reverse=False):
    boxes = [
        (80, 90, 530, 305),
        (70, 485, 530, 801),
        (700, 485, 905, 801),
        (78, 320, 530, 475),
    ]
    text = [
        [("1200", 300, 268), ("430", 510, 190), ("1", 245, 275), ("2", 460, 190)],
        [("1200", 300, 790), ("780", 92, 650)],
        [("430", 792, 790), ("780", 871, 650)],
        [("1200", 300, 445), ("430", 510, 390)],
    ]
    if noise == "tie":
        text[3].extend([("1", 245, 425), ("2", 460, 375)])
    if noise == "stamp":
        text[0].extend(
            [("Client project number", 205, 130), ("Architect name", 305, 150)]
        )
    if noise == "duplicate":
        text[0].append(text[0][0])
    if noise == "shared":
        boxes[3] = boxes[0]
        text[3] = []
    readings = []

    def label(t, x, y):
        readings.append(
            dict(
                page_number=1,
                fact_id=f"SF{len(readings) + 1:05d}",
                text=t,
                kind="text",
                source="google_page",
                bbox=rectangle((x - 6, y - 6, x + 6, y + 6)),
            )
        )

    groups = []
    inventory = {}
    for n, kind in enumerate(types):
        gid = f"sheet-1-view-{n + 1}"
        box = boxes[n]
        item = dict(t=kind, p=1, bbox=box, core_bbox=box)
        item["role"] = role(item)
        inventory[gid] = item
        groups.append(
            dict(
                group_id=gid,
                representation_kind=kind,
                page_number=1,
                role=item["role"],
                bbox=rectangle(box),
                core_bbox=rectangle(box),
            )
        )
        for v in text[n]:
            label(*v)
    label("Elevation 1", 250, 810)
    label("Фасад 2", 750, 810)
    if reverse:
        groups.reverse()
        readings.reverse()
    before = deepcopy((groups, readings))
    evidence = {"island_inventory": inventory}
    rows = classify_page_readings(
        groups, annotation_regions(groups, readings), readings
    )
    prepare_island_ocr(rows, groups, evidence, {})
    reader = None
    if vector:
        with pymupdf.open() as doc:
            page = doc.new_page(width=1000, height=1000)
            for x, y in [(245, 275), (460, 190)]:
                for a, b in [
                    ((-19, 8), (19, 8)),
                    ((19, 8), (0, -9)),
                    ((0, -9), (-19, 8)),
                ]:
                    page.draw_line((x + a[0], y + a[1]), (x + b[0], y + b[1]))
            for a, b in [
                ((100, 268), (500, 268)),
                ((510, 120), (510, 260)),
                ((100, 790), (500, 790)),
                ((92, 520), (92, 780)),
                ((720, 790), (864, 790)),
                ((871, 520), (871, 780)),
            ]:
                page.draw_line(a, b)
                for x, y in (a, b):
                    page.draw_line((x - 1, y - 1), (x + 1, y + 1))
            pdf = doc.tobytes()
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            page = doc[0]
            packet = Capture(page)
            read_vectors(page, 1, 200, capture=packet)
        reader = native_dimension_span_reader(pdf, packets={1: packet.finish()})
        assert reader(1) == native_dimension_span_reader(pdf)(1)
    monkeypatch.setattr(
        "agents.dimension_fingerprint.resolve_unit", lambda *args: {"unit": "mm"}
    )
    dim = prepare_dimensions(
        groups,
        rows,
        inventory,
        evidence,
        {},
        document_scale.BASE,
        [],
        {1: (1000, 1000)},
        reader,
        build_detection_view_evidence_packages,
    )
    owners = {g["group_id"] for g in groups if g["role"] == "Product View"}
    primary = [v for v in dim.views if v["group_id"] in owners]
    snapshot = deepcopy((dim.views, dim.ledger, dim.weights))
    hints = comparison_sets(primary, groups, rows, dimensions=dim)
    assert (dim.views, dim.ledger, dim.weights) == snapshot
    assert (groups, readings) == before
    for h in hints:
        assert set(h.get("evidence_only", ())) == set(h["views"]) - owners
        if h.get("evidence_only"):
            assert not supported_triangle(h)
    assert not comparison_sets(
        primary, groups, rows, dimensions=dim, item_marks={1: [{}, {}]}
    )
    return dim, hints


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("vector", [False, True])
@pytest.mark.parametrize(
    "top", ["top_view", "front_elevation", "section", "unknown", "architectural_plan"]
)
def test_compare_without_promoting_sources(monkeypatch, top, vector, reverse):
    d, hints = check(
        monkeypatch,
        [top, "front_elevation", "side_elevation"],
        vector=vector,
        reverse=reverse,
    )
    (h,) = hints
    assert h["grade"] == ("strong" if vector else "candidate")
    assert supported_triangle(h) == (vector and top in ("top_view", "front_elevation"))
    assert len(d.projection_marks) == (2 if vector else 0)
    if vector:
        assert d.weights.total == 6
        assert set(h["calls"]) == {"sheet-1-view-2", "sheet-1-view-3"}


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("alternative", ["unknown", "section"])
def test_unlabelled_competing_section_cannot_hide_two_captioned_views(
    monkeypatch, reverse, alternative
):
    types = ["unknown"] * 3 + [alternative]
    _, hints = check(monkeypatch, types, reverse=reverse)
    (h,) = hints
    assert h["views"] == [f"sheet-1-view-{i}" for i in (1, 2, 3)]
    assert h["grade"] == "candidate" and not h["calls"]
    _, hints = check(monkeypatch, types, reverse=reverse, noise="tie")
    assert not hints


@pytest.mark.parametrize("noise", ["stamp", "shared"])
def test_metadata_and_shared_numbers_never_supply_a_projection(monkeypatch, noise):
    _, hints = check(
        monkeypatch,
        ["unknown", "front_elevation", "side_elevation", "unknown"],
        noise=noise,
    )
    if noise == "stamp":
        (h,) = hints
        assert h["views"] == [f"sheet-1-view-{n}" for n in (2, 3, 4)]
        assert h["evidence_only"] == ["sheet-1-view-4"]
        _, alone = check(
            monkeypatch, ["unknown", "front_elevation", "side_elevation"], noise="stamp"
        )
        assert not alone
    else:
        assert not hints


def test_duplicate_reading_does_not_add_a_second_document_vote(monkeypatch):
    kinds = ["unknown", "front_elevation", "side_elevation"]
    clean, ref = check(monkeypatch, kinds)
    repeated, result = check(monkeypatch, kinds, noise="duplicate")
    assert clean.weights.frequency == repeated.weights.frequency
    assert ref == result
