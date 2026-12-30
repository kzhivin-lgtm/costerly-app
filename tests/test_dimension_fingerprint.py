"""Offline 7.1–7.3 checks at the Membership boundary, independent of the model."""

import json
from copy import deepcopy
from decimal import Decimal

import pytest

from agents import anthropic_adapter as adapter
from agents import document_scale
from agents.detection_dimension_chains import DimensionSpan, PageDimensionSpans
from agents.detection_page_fusion import rectangle
from agents.dimension_fingerprint import prepare_dimensions, read_positions
from agents.dimension_normalization import document, millimetres, parse, select
from agents.dimension_selection import apply_stamp_corrections
from agents.membership_inventory import is_membership_view

A = "sheet-1-view-1"
B = "sheet-1-view-2"
FRAME = rectangle((0, 0, 900, 600))


def group(key=A, kind="front_elevation", role="Product View", box=FRAME):
    return {
        "group_id": key,
        "bbox": box,
        "core_bbox": box,
        "page_number": 1,
        "representation_kind": kind,
        "role": role,
    }


def reading(i, text, x=40, *, ids=(A,), source="native_pdf_text", w=22, y=100):
    return {
        "fact_id": f"SF{i:05d}",
        "text": text,
        "bbox": rectangle((x, y, x + w, y + 12)),
        "page_number": 1,
        "source": source,
        "ocr_kind": "dimensions",
        "island_ids": list(ids),
    }


def candidate(
    rows, groups=None, headers=("All dimensions in mm",), reader=None, initial=None
):
    groups = groups or [group()]
    idx = {
        g["group_id"]: {
            "t": g["representation_kind"],
            "role": g["role"],
            "bbox": list(g["bbox"].values()),
            "p": 1,
        }
        for g in groups
    }
    return prepare_dimensions(
        groups,
        rows,
        idx,
        {},
        initial or {"unit": "unknown", "status": "no_explicit_document_unit"},
        document_scale.BASE,
        headers,
        {1: (1000, 600)},
        reader,
        adapter.build_detection_view_evidence_packages,
    )


def test_scale_without_selected_lengths_keeps_view_outside_unit_vote():
    view = group(B, box=rectangle((500, 0, 900, 600)))
    measured = group(box=rectangle((0, 0, 400, 600)))
    rows = [reading(1, "1 : 20", 550, ids=(B,))]
    empty = candidate(rows, [view], headers=())
    assert empty.profile["unit"] == "unknown"
    assert empty.profile["evidence_pages"] == []
    assert empty.views[0]["group_id"] == B
    assert empty.views[0]["occurrences"] == []

    baseline = candidate([reading(2, "1500")], [measured], headers=())
    mixed = candidate(rows + [reading(2, "1500")], [measured, view], headers=())
    assert mixed.profile == baseline.profile
    views = {v["group_id"]: v for v in mixed.views}
    assert views[A] == baseline.views[0]
    assert views[B] == empty.views[0]
    assert mixed.ledger == baseline.ledger


def test_stable_source_occurrences_and_page_positions():
    rows = [
        reading(1, "≈350"),
        reading(2, "35.0 cm", source="second"),
        reading(3, "350", 220),
        reading(4, "311", 220, source="second"),
        reading(5, "70", 500),
        reading(6, "0", 600),
    ]
    raw = deepcopy(rows)
    first = candidate(rows)
    second = candidate(rows[::-1])
    assert rows == raw and first.views == second.views
    obs = first.views[0]["occurrences"]
    assert [r["value_mm"] for r in obs] == ["350", "350", "311", "70"]
    assert len({v["ambiguity_key"] for v in obs}) == 3
    assert obs[0]["source_fact_ids"] == ["SF00001", "SF00002"]
    assert first.ledger["SF00001"]["qualifier"] == "≈"
    assert first.exclusions["SF00006"]["reason"] == "zero"
    new = first.project({A: rectangle((20, 50, 520, 400))}, {A: (100, 200)}, {A: 300})[
        0
    ]
    assert (
        new["pixel_outline_px"] == [100, 200] and new["pixel_horizontal_span_px"] == 300
    )
    assert new["occurrences"][0]["normalized_bbox"]["top_left_x"] == 0.04
    assert first.views == second.views
    assert [o["occurrence_id"] for o in new["occurrences"]] == [
        o["occurrence_id"] for o in obs
    ]
    json.dumps(first.ledger)


def test_section_owns_its_label_without_starting_an_item():
    g = group(box=rectangle((0, 0, 400, 400)))
    sec = group(B, "section", "Supporting Evidence", rectangle((405, 30, 520, 180)))
    inv = candidate([reading(1, "320", 406, ids=[B])], [g, sec])
    assert not is_membership_view(sec)
    assert [len(v["occurrences"]) for v in inv.views] == [0, 1]


def test_nearest_core_must_be_unique_and_service_labels_are_excluded():
    left, right = group(), group(B)
    left["core_bbox"] = rectangle((0, 0, 200, 300))
    right["core_bbox"] = rectangle((600, 0, 800, 300))
    rows = [
        reading(i, t, x, ids=(A, B))
        for i, t, x in [
            (1, "45", 560),
            (2, "01", 700),
            (3, "VEN-01", 699),
            (4, "55", 389),
        ]
    ]
    inv = candidate(rows, [left, right])
    assert [len(v["occurrences"]) for v in inv.views] == [0, 1]
    assert inv.views[1]["occurrences"][0]["value_mm"] == "45"
    assert inv.exclusions["SF00002"]["reason"] == "mark"


def test_standalone_text_needs_independent_stamp_evidence():
    from agents.dimension_selection import stamp_corrections

    stamp = group(B, "title_block", "Document Context")
    items = {
        A: {
            "p": 1,
            "t": "front_elevation",
            "role": "Product View",
            "bbox": [0, 0, 200, 100],
            "vector_indices": [0, 1, 2, 3],
        },
        B: {
            "p": 1,
            "t": "title_block",
            "role": "Document Context",
            "bbox": [0, 0, 400, 200],
        },
    }
    rows = [reading(1, "Project Client", ids=[A, B])]
    lines = [
        {"start": {"x": x, "y": y}, "end": {"x": u, "y": v}}
        for x, y, u, v in [
            (0, 0, 0, 100),
            (50, 0, 50, 100),
            (0, 0, 200, 0),
            (0, 50, 200, 50),
        ]
    ]
    groups = [group(), stamp]
    assert not stamp_corrections(items, [], groups, rows, {})
    changed = stamp_corrections(items, lines, groups, rows, {})
    assert list(changed) == [A]
    assert not stamp_corrections(
        items, lines, groups, rows + [reading(2, "500")], {"SF00002": True}
    )
    payload = {
        "visual_groups": groups,
        "classifications": [{"group_id": A}, {"group_id": B}],
    }
    apply_stamp_corrections(changed, payload, {"islands": items})
    assert groups[0]["role"] == items[A]["role"] == "Document Context"
    assert items[A]["t"] == groups[0]["representation_kind"] == "title_block"


@pytest.mark.parametrize(
    "text,units", [("≈350", "mm"), ("35.0", "cm"), ("∼0,35", "m"), ("~35 см", "mm")]
)
def test_exact_mm(text, units):
    number, local = parse(text, document_scale.BASE)
    assert millimetres(number, local or units) == "350"


@pytest.mark.parametrize("length,unit", [("1500", "mm"), ("150", "cm"), ("1.5", "m")])
def test_local_unit_does_not_choose_the_unit_for_bare_values(length, unit):
    first = {
        "unit": "mm",
        "status": "one_explicit_document_unit",
        "evidence_pages": [1],
    }
    inv = candidate(
        [reading(1, length), reading(2, "18 mm", 220)], headers=(), initial=first
    )
    assert inv.profile["unit"] == unit
    assert [r["value_mm"] for r in inv.views[0]["occurrences"]] == ["1500", "18"]


def test_conflicting_headers_preserve_unresolved_and_explicit_labels():
    inv = candidate(
        [reading(1, "300"), reading(2, "18 mm", 200)],
        headers=["All dimensions in cm", "Все размеры в мм"],
    )
    assert inv.profile["unit"] == "unknown"
    assert inv.views[0]["excluded"] == [
        {"fact_id": "SF00001", "reason": "unresolved_unit"}
    ]
    assert inv.views[0]["occurrences"][0]["value_mm"] == "18"


def test_page_vote_is_independent_of_view_density():
    maxima = {1: 1500, 2: 1500, **{i: 150 for i in range(3, 12)}}
    votes = document(maxima, {}, {i: min(i, 3) for i in maxima})
    assert votes["unit"] == "mm"
    assert document({1: 1500, 2: 150}, {}, {1: 1, 2: 2})["unit"] == "unknown"


@pytest.mark.parametrize("majority,minority", [(97, 3), (4, 1)])
@pytest.mark.parametrize("one_sheet", [False, True])
def test_unit_majority_survives_corroborated_outliers(majority, minority, one_sheet):
    units = ["cm"] * minority + ["mm"] * majority
    pages = {i: 1 if one_sheet else i + 1 for i in range(len(units))}
    maxima = {i: 150 if u == "cm" else 1500 for i, u in enumerate(units)}
    views = {i: {"verified": [u]} for i, u in enumerate(units)}
    assert document(maxima, views, pages)["unit"] == "mm"
    assert document(maxima, dict(reversed(views.items())), pages)["unit"] == "mm"


def test_outlier_sheet_inherits_the_same_unit_even_with_a_conflicting_hint():
    groups, rows = [], []
    for page, text in enumerate(["150", "1500", "1500", "1500", "1500"], 1):
        key = f"sheet-{page}-view-1"
        groups.append(dict(group(key), page_number=page))
        rows.append(dict(reading(page, text, ids=(key,)), page_number=page))
    initial = {
        "unit": "cm",
        "status": "one_explicit_document_unit",
        "evidence_pages": [1],
    }
    inv = candidate(rows, groups, headers=(), initial=initial)
    assert inv.profile["unit"] == "mm"
    assert {e["unit_basis"] for e in inv.ledger.values()} == {"mm"}
    assert [v["occurrences"][0]["value_mm"] for v in inv.views] == [
        "150", "1500", "1500", "1500", "1500"
    ]


def test_repeated_declarations_on_one_sheet_get_one_vote():
    cm = "All dimensions in cm"
    mm = "Все размеры в мм"
    inv = candidate([reading(1, "1500")], headers=["\n".join([cm] * 12)] + [mm] * 4)
    assert inv.profile["unit"] == "mm"
    assert inv.views[0]["occurrences"][0]["value_mm"] == "1500"


def test_repeated_print_scale_error_cannot_overrule_explicit_document_profile():
    # All three sheets went through the same incorrect print reduction.
    # Two printed intervals per sheet now suggest mm, but sizes do not.
    maxima = {1: 400, 2: 400, 3: 230}
    rows = {
        p: [(f"{p}-a", Decimal(v)), (f"{p}-b", Decimal(150))]
        for p, v in maxima.items()
    }
    q = {
        "initial": {
            "unit": "cm",
            "status": "one_explicit_document_unit",
            "evidence_pages": [1],
        },
        "ff": [],
        "groups": {},
        "maxima": maxima,
        "scales": {p: 10 for p in rows},
        "pages": {p: p for p in rows},
        "rows": rows,
        "anchors": {
            sid: ("tick", DimensionSpan(0, (0, j), (float(v) * 72 / 254, j)))
            for values in rows.values()
            for j, (sid, v) in enumerate(values)
        },
    }
    assert select(q, [], document_scale.BASE)["unit"] == "cm"


def test_twofold_tie_with_both_units_corroborated_stays_unresolved():
    maxima = {1: 1500, 2: 1500, 3: 150}
    views = {p: {"verified": ["mm" if p < 3 else "cm"]} for p in maxima}
    assert document(maxima, views, {p: p for p in maxima})["unit"] == "unknown"


def test_local_scale_corroboration_and_conflicting_size_guard():
    rows = [reading(i, str(i * 100), i * 80) for i in range(1, 5)]

    def choose(explicit):
        anchors = {
            r["fact_id"]: ("tick", DimensionSpan(0, (0, i), (i * 100 * 72 / 25.4, i)))
            for i, r in enumerate(rows, 1)
        }
        q = {
            "initial": {"status": "no_explicit_document_unit"},
            "ff": rows,
            "groups": {A: list(anchors)},
            "parsed": {
                r["fact_id"]: (Decimal(r["text"]), "mm" if explicit and i < 2 else "")
                for i, r in enumerate(rows)
            },
            "maxima": {A: 400},
            "scales": {A: 10},
            "pages": {A: 1},
            "anchors": anchors,
            "rows": {A: [(r["fact_id"], Decimal(r["text"])) for r in rows[2:]]},
        }
        return select(q, [], document_scale.BASE)

    assert choose(False)["unit"] == "cm"
    out = choose(True)
    assert out["unit"] == "mm" and out["path"] == "anchored_by_labelled_spans"


def test_glued_decimal_requires_adjacent_vector_spans():
    rows = [
        reading(1, "13", 100),
        reading(2, "13", 100, source="other"),
        reading(3, "13", 150),
        reading(4, "13", 150, source="other"),
        reading(5, "13,13", 99, w=78, source="third"),
    ]
    pack = [{"visual_group_id": A, "bbox": FRAME, "source_facts": rows}]
    parsed = {f["fact_id"]: parse(f["text"], document_scale.BASE) for f in rows}

    def positions(anchors):
        return read_positions(pack, "cm", parsed, anchors)[0][0]

    assert len(positions({})["occurrences"]) == 3
    anchors = {
        rows[i]["fact_id"]: (
            "dot",
            DimensionSpan(0, (i // 2 * 50, 0), (i // 2 * 50 + 50, 0)),
        )
        for i in range(4)
    }
    out = positions(anchors)
    assert [o["value_mm"] for o in out["occurrences"]] == ["130", "130"]
    assert out["excluded"][0]["reason"] == "joined_labels"
    assert out["excluded"][0]["fact_id"] == "SF00005"


def test_vector_binding_records_the_interval_only_when_present():
    span = DimensionSpan(0, (10, 106), (92, 106))
    inv = candidate(
        [reading(1, "900")], reader=lambda p: PageDimensionSpans(1000, 600, (span,))
    )
    assert inv.ledger["SF00001"]["span"]["kind"] == "tick"
    assert "span" not in candidate([reading(1, "900")]).ledger["SF00001"]


def test_document_counts_bare_context_without_giving_it_an_owner():
    rows = [
        reading(1, "≈18"),
        reading(2, "18", source="second"),
        reading(3, "6300", 120),
        reading(4, "18", 50, ids=(), y=510),
        reading(5, "6300", 120, ids=(), y=510),
        reading(6, "6300", 220, ids=(), y=510),
        reading(7, "220", 340, ids=(), y=510),
        reading(8, "221", 340, ids=(), y=510, source="second"),
    ]
    item = candidate(rows, groups=[group(box=rectangle((0, 0, 400, 300)))])
    assert set(item.ledger) == {"SF00001", "SF00002", "SF00003"}
    assert item.weights.frequency == {18: 2, 6300: 3}
    assert item.weights.total == 5
    assert item.weights.audit["disputed_positions"] == 1
    assert item.weights.pair(18, 18) > item.weights.pair(6300, 6300)
    assert item.weights.pair(18, 6300) == item.weights.weight[6300]
    assert item.weights.pair(18, 220) == 0
    assert (
        candidate(rows[::-1], groups=[group(box=rectangle((0, 0, 400, 300)))]).weights
        == item.weights
    )


def test_rare_small_length_outranks_a_large_common_one_in_both_consumers(monkeypatch):
    from agents import detection_cross_sheet as cross
    from agents.schemas.detection_registry_schema import (
        compile_detection_v5_dimension_graph,
    )

    rows = [
        reading(
            i + 1,
            "6300" if i >= 2 else "18",
            x=20 + (i % 10) * 80,
            y=20 + (i // 10) * 80,
        )
        for i in range(50)
    ]
    weights = candidate(rows).weights
    assert weights.frequency == {18: 2, 6300: 48}
    inventory = [
        {
            "group_id": g,
            "occurrences": [
                {
                    "occurrence_id": g + str(n),
                    "value_mm": str(n),
                    "source_fact_ids": [g + str(n)],
                }
                for n in (18, 6300)
            ],
        }
        for g in ("a", "b")
    ]
    groups = [{"group_id": "a", "page_number": 1}, {"group_id": "b", "page_number": 2}]

    def recount(*args):
        pytest.fail("Document weights were already supplied")

    monkeypatch.setattr(
        "agents.dimension_fingerprint.DimensionWeights.from_positions", recount
    )
    _, audit = compile_detection_v5_dimension_graph(
        inventory, visual_groups=groups, weights=weights, allowed_pairs={("a", "b")}
    )
    (row,) = audit["dimension_similarity_candidates"]
    points = {int(f["left_mm"]): f["points"] for f in row["features"]}
    assert round(points[18], 2) == 18.31 and round(points[6300], 2) == 4.01
    # The 7.5 score stays below 25. A distinct two-position 7.8 nomination
    # now survives that threshold, using exactly the existing weights.
    assert row["dimension_similarity_score"] < 25
    pairs, scored = cross.cross_sheet_pairs(
        inventory, groups, weights=weights, ledger={}, readings=[], item_marks={}, projection_marks={}
    )
    assert scored == 1
    assert pairs == [dict(a="a", b="b", score=row["dimension_similarity_score"], reasons=["signature"])]


@pytest.mark.parametrize("other, expected", [(980, True), (979, False), (1000, True)])
def test_direct_match_keeps_original_two_percent_boundary(other, expected):
    from agents.schemas.detection_registry_schema import (
        compile_detection_v5_dimension_graph,
    )

    groups = [
        group(A, box=rectangle((0, 0, 390, 300))),
        group(B, box=rectangle((410, 0, 900, 300))),
    ]
    rows = [reading(1, "1000"), reading(2, str(other), 500, ids=(B,))]
    inventory = candidate(rows, groups=groups)
    _, audit = compile_detection_v5_dimension_graph(
        inventory.views,
        weights=inventory.weights,
        visual_groups=groups,
        allowed_pairs={(A, B)},
    )
    (match,) = audit["dimension_similarity_candidates"]
    assert bool(match["features"]) is expected


def test_dimension_counts_exclude_service_values_and_do_not_invent_segment_totals():
    rows = [
        reading(1, "220 mm"),
        reading(2, "880 mm", 140),
        reading(3, "0", 260),
        reading(4, "99999999999", 350),
        reading(5, "1:20", 480),
        reading(6, "A12", 510),
    ]
    result = candidate(rows)
    assert result.weights.frequency == {220: 1, 880: 1}
    assert result.weights.total == 2
    assert set(result.ledger) == {"SF00001", "SF00002"}
    assert [r["reason"] for r in result.views[0]["excluded"]] == [
        "implausible_object_span"
    ]
