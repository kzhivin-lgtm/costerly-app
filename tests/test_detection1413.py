"""Candidate admission, routing and provenance, independent of Membership decisions."""

from collections import Counter
from copy import deepcopy
from decimal import Decimal
from types import SimpleNamespace

import pytest

from agents import detection_cross_sheet as cross
from agents.candidate_queue import (
    CandidatePairQueue,
    finalize_detection_same_page_membership_queue,
)
from agents.detection_dimension_chains import DimensionSpan
from agents.detection_page_fusion import rectangle
from agents.dimension_fingerprint import DimensionWeights
from agents.dimension_selection import resolve_overlap


def group(uid, page, x=20, kind="unknown", role="Product View"):
    box = rectangle((x, 20, x + 190, 130))
    return dict(
        group_id=uid,
        page_number=page,
        role=role,
        representation_kind=kind,
        bbox=box,
        core_bbox=box,
    )


def select(groups, values, rows=(), ledger=None, markers=None):
    views = []
    positions = []
    for g in groups:
        uid = g["group_id"]
        occ = []
        for n, mm in enumerate(values.get(uid, ())):
            pos = uid + str(n)
            positions.append({Decimal(mm)})
            occ.append(dict(value_mm=str(mm), occurrence_id=pos, source_fact_ids=[pos]))
        views.append(dict(group_id=uid, occurrences=occ))
    return cross.cross_sheet_pairs(
        views,
        groups,
        weights=DimensionWeights.from_positions(positions, Counter()),
        ledger=ledger or {},
        readings=rows,
        item_marks=cross.printed_item_marks(rows),
        projection_marks=markers or {},
    )


def split(mark="27", distance=1):
    p = 1 + distance
    groups = [group("plan", 1), group("first", p), group("second", p, 320)]
    rows = []

    def fact(page, text, x, y, w):
        rows.append(
            dict(
                fact_id=f"f{len(rows)}",
                page_number=page,
                text=text,
                bbox=rectangle((x, y, x + w, y + 12)),
            )
        )

    for page, value in ((1, "027"), (p, mark)):
        if value:
            fact(page, "Item No.", 20, 350, 88)
            fact(page, value, 122, 350, 32)
    fact(1, "plan", 30, 144, 80)
    fact(1, "D", 60, 70, 11)
    fact(1, "F", 101, 70, 11)
    fact(p, "elevation D", 36, 142, 92)
    fact(p, "elevation F", 338, 142, 92)
    return groups, rows


@pytest.mark.parametrize("distance", [1, 6])
def test_printed_fields_and_plan_add_only_the_two_elevations(distance):
    groups, rows = split(distance=distance)
    picked, n = select(groups, {"plan": [810], "first": [400], "second": [290]}, rows)
    assert n == 2 and len(picked) == 2
    assert {r["score"] for r in picked} == {0}
    assert {r["elevation"] for r in picked} == {"D", "F"}
    for row in picked:
        assert row["reasons"] == ["item_number", "projection"]
        assert row["author_mark"] == "27" and row["plan"] == "plan"
        assert len(row["source_fact_ids"]) == 6
    assert select(
        groups[::-1], {"plan": [810], "first": [400], "second": [290]}, rows[::-1]
    ) == (picked, n)
    assert select(groups, {}, rows[:4]) == ([], 0)
    assert select(
        groups,
        {},
        rows
        + [dict(rows[2], fact_id="extra"), dict(rows[3], fact_id="extra2", text="45")],
    ) == ([], 0)


@pytest.mark.parametrize("value", [None, "68"])
def test_unconfirmed_callouts_preserve_the_independent_geometric_route(value):
    groups, rows = split(value)
    assert select(groups, {}, rows) == ([], 0)
    picks, _ = select(groups, {"plan": [710, 923], "second": [710, 923]}, rows)
    assert len(picks) == 1 and picks[0]["reasons"] == ["signature"]


def test_independent_vector_extent_and_only_explicit_comparisons(monkeypatch):
    groups = [group("a", 1), group("b", 2), group("c", 2, 340)]
    values = {"a": [800, 1400], "b": [800, 411], "c": [680]}
    assert select(groups, values) == ([], 0)
    ledger = {}
    for u in ("a", "b"):
        ledger[u + "0"] = dict(span=dict(axis=0, start=(5, 8), end=(805, 8)))
        ledger[u + "1"] = dict(span=dict(axis=1, start=(90, 1), end=(90, 301)))
    calls = []
    graph = cross.compile_detection_v5_dimension_graph

    def trace(*a, **kw):
        edges, audit = graph(*a, **kw)
        assert kw["cross_sheet_only"]
        calls.extend(
            (v["group_id_a"], v["group_id_b"])
            for v in audit["dimension_similarity_candidates"]
        )
        return edges, audit

    monkeypatch.setattr(cross, "compile_detection_v5_dimension_graph", trace)
    result, scored = select(groups, values, ledger=ledger)
    assert calls == [("a", "b")] and scored == 1
    assert result[0]["reasons"] == ["both_axial_totals"]


def test_competing_geometry_and_unique_witness():
    groups = [group("a", 1), group("b", 2), group("c", 1, 340)]
    values = {"a": [1000, 320, 512], "b": [1000, 450, 873], "c": [320, 512, 450, 873]}
    result, _ = select(groups, values)
    both = next(r for r in result if (r["a"], r["b"]) == ("a", "b"))
    assert both["reasons"] == ["complement"] and both["witness_ids"] == ["c"]
    other, _ = select(groups + [group("d", 1, 600)], dict(values, d=values["c"]))
    assert not any((r["a"], r["b"]) == ("a", "b") for r in other)


def test_local_routes_and_repeated_cross_sheet_candidates():
    groups = [
        group("a", 1),
        group("b", 1, 290),
        group("c", 4),
        group("r", 1, 600, "render", "Supporting Evidence"),
        group("note", 1, 850, "text_notes", "Document Context"),
    ]
    q, audit = finalize_detection_same_page_membership_queue(visual_groups=groups)
    assert len(q) == 3 and audit["compared"] == dict(technical=1, context=3, support=2)
    assert (q, audit) == finalize_detection_same_page_membership_queue(
        visual_groups=[None, {}, group("invalid", None), group("a", "1"), *groups[1:]]
    )
    row = dict(a="c", b="a", score=0, reasons=["item_number"], author_mark="6")
    second = dict(
        a="a",
        b="c",
        score=None,
        reasons=["projection"],
        plan="a",
        elevation="B",
        source_fact_ids=["t1"],
    )
    items = [row, second, row]
    left = CandidatePairQueue(groups, q, items, [])
    right = CandidatePairQueue(groups[::-1], q[::-1] + q, items[::-1], [])
    assert left.local == right.local == q
    assert left.cross == right.cross and len(right.cross) == 1
    assert list(left.cross_lines()) == [
        "X1 a c fingerprint=0 mark=6 via=item_number,projection plan_to_elevation=a/B"
    ]
    assert left.cross["X1"]["source_fact_ids"] == ["t1"]
    for change in [
        dict(a="a"),
        dict(a="b"),
        dict(b="ghost"),
        dict(b="r"),
        dict(score=88),
        dict(author_mark="51"),
    ]:
        with pytest.raises(ValueError):
            CandidatePairQueue(groups, q, items + [dict(row, **change)], [])


@pytest.mark.parametrize("bad", ["", "single", "vector", "nested", "stamp"])
def test_overlap_reassigns_numeric_copy_only_with_two_axes(bad):
    src = group("s", 1)
    dst = group(
        "d",
        1,
        400,
        "detail" if bad != "stamp" else "title_block",
        "Supporting Evidence",
    )
    src["bbox"] = rectangle((10, 10, 800, 500))
    dst["bbox"] = rectangle((300 if bad != "nested" else 100, 1, 800, 400))
    rows = [
        dict(
            fact_id=str(i),
            text=str(200 + i),
            page_number=1,
            island_ids=["s", "d"],
            ocr_kind="dimensions",
            bbox=rectangle(box),
        )
        for i, box in enumerate(((420, 150, 439, 161), (610, 40, 622, 51)))
    ]
    if bad == "single":
        rows = rows[:1]
    previous = deepcopy(rows)
    anchors = (
        {"0": ("span", DimensionSpan(1, (411, 200), (411, 256)))}
        if bad == "vector"
        else {}
    )
    packs = [dict(visual_group_id="s", source_facts=list(rows))]
    scoped, _ = resolve_overlap(
        packs,
        [src, dst],
        {"s"},
        rows,
        {r["fact_id"]: (Decimal(r["text"]), None) for r in rows},
        anchors,
        {},
        {1: (800, 500)},
        {1: SimpleNamespace(width=800, height=500)},
    )
    assert rows == previous
    if bad:
        assert scoped == rows and packs[0]["source_facts"] == rows
    else:
        assert (
            all(r["island_ids"] == ["d"] for r in scoped)
            and not packs[0]["source_facts"]
        )
