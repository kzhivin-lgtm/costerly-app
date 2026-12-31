"""Verify the issued request and the conditional response separately. No live inference."""

from copy import deepcopy
from types import SimpleNamespace as NS

import pytest
from test_detection15 import answer
from test_membership_resolution import planned, scene, vrow

from agents.detection_page_fusion import rectangle
from agents.membership_decisions import (
    MembershipCoverageError,
    require_coverage,
    resolve,
)
from agents.membership_delivery import Delivery, dim_ok, prepare_delivery
from agents.membership_input import fingerprint_lines
from agents.membership_ocr import format_island_ocr, index_readings
from agents.membership_titles import convert_stamp


def reading(fid, text, group="T", kind="text"):
    return dict(
        fact_id=fid,
        text=text,
        page_number=1,
        bbox=rectangle((10, 10, 70, 30)),
        island_ids=[group],
        annotation_ids=[],
        ocr_kind=kind,
    )


def test_local_stamp_keeps_mixed_technical_text_and_conflicts():
    rows = [
        reading(str(i), x) for i, x in enumerate(["Date", "Client", "Item number: 07", "Sheet number: 12"])
    ]
    rows.append(reading("x", "H=60", kind="dimensions"))
    fields, omit = convert_stamp(rows, "12")
    assert fields == {"item_number": "07", "sheet_number": "12"}
    assert "x" not in omit
    assert convert_stamp(rows[:1], None) is None
    assert convert_stamp(rows, "13") is None
    assert convert_stamp(rows + [reading("b", "Item number: 08")], "12") is None


@pytest.mark.parametrize(
    "extra",
    [
        dict(approximate=True),
        dict(disputed=True),
        dict(conflict=True),
        dict(ambiguous=True),
    ],
)
def test_only_exact_measurements_can_replace_printed_values(extra):
    row = reading("a", "60", "V", "dimensions")
    index_readings([row])
    occurrence = dict(value_mm="600", unit_basis="cm", original_text="60")
    assert dim_ok(row, [("V", occurrence)], "cm")
    assert not dim_ok(row, [("V", dict(occurrence, **extra))], "cm")
    assert not dim_ok(dict(row, dimension_chain=["a", "b"]), [("V", occurrence)], "cm")
    assert not dim_ok(row, [("W", occurrence)], "cm")
    assert not dim_ok(row, [("V", occurrence)] * 2, "cm")
    assert not dim_ok(row, [("V", occurrence)], "mm")


def test_shared_positions_require_all_aliases_and_keep_source_indices():
    rows = [reading("a", "60"), reading("b", "60"), reading("c", "61")]
    shown = set()
    text = format_island_ocr(rows, [], shown, omit={"a"})
    assert text.count('"60"') == 1 and shown == {"a", "b", "c"}
    shown = set()
    text = format_island_ocr(rows, [], shown, omit={"a", "b"})
    assert '"60"' not in text and shown == {"c"}
    assert rows[2]["ocr_position"] == dict(scope="T", index=1, request_index=0)


def test_occurrences_are_scoped_only_on_the_wire():
    o = dict(occurrence_id="A-D009", value_mm="600", source_fact_ids=[])
    view = dict(group_id="A", occurrences=[o])

    def packet():
        return list(fingerprint_lines([view], {"values": []}, "mm", [], {}))[-1]

    assert '"D009"' in packet() and o["occurrence_id"] == "A-D009"
    view["occurrences"].append(o)
    with pytest.raises(ValueError):
        packet()
    view["occurrences"] = [dict(o, occurrence_id="B-D009")]
    with pytest.raises(ValueError):
        packet()


@pytest.mark.parametrize(
    "retain",
    [
        "closed",
        "missing overview",
        "projection",
        "owner",
        "note",
        "parent",
        "witness",
        "shared OCR",
    ],
)
def test_fixed_views_are_still_available_for_open_tasks(retain):
    cat = {u: vrow(u, "front_elevation", "Product View") for u in "ABCD"}
    cat["A"]["page_number"] = 2
    cat["D"]["page_number"] = 3
    pair = ("B", "C")
    ev = NS(rows={pair: {}}, graph={}, details={}, outside={}, ownership={}, item_fields={})
    routing = NS(members={"A", "B"}, support={}, sources=set(), local={("A", "B")})
    if retain == "parent":
        cat["C"]["detail_parent"] = "A"
    if retain == "owner":
        ev.ownership["C"] = [{"anchor": "A"}]
    rows = [dict(reading("t", "value"), island_ids=["A", "C"])] if retain == "shared OCR" else []
    plan, _, _, _ = prepare_delivery(
        cat=cat,
        notes=[dict(annotation_id="x", page_number=2)] if retain == "note" else [],
        indexed=index_readings(rows),
        inventory=[],
        unit="mm",
        context={"pages": []},
        ev=ev,
        routing=routing,
        open_pairs={"Q001": pair},
        queue=NS(pairs={pair: {}}),
        observations={"Q001": {"witness_ids": ["A"]} if retain == "witness" else {}},
        overview={1, 3} if retain == "missing overview" else {1, 2, 3},
        references=[],
        projections=[dict(views=["A", "D"])] if retain == "projection" else [],
        adjacent={},
        marks={},
    )
    assert plan.solo == {"C", "D"}
    assert plan.full == (set("BCD") if retain == "closed" else set("ABCD"))


def test_source_exclusion_is_required_only_for_an_unused_source():
    c, _ = scene()
    c.update(inventory=[], pairs={}, marks={}, notes=[])
    r = planned(c)
    r.delivery = Delivery(frozenset("V"), frozenset("WP"), frozenset(), frozenset("VWP"))
    payload = answer([], unrelated="V")
    exclusions = [dict(group_id=u, reason="No established owner.", alternatives_excluded="") for u in "WP"]
    payload["unused_sources"] = exclusions
    result = resolve(payload, **c, routing=r)
    require_coverage(result)
    assert result.coverage["statuses"] == {
        "V": "Standalone",
        "W": "Member",
        "P": "Unrelated",
    }
    for wrong in [
        exclusions[:1],
        exclusions * 2,
        [dict(exclusions[0], reason=" "), exclusions[1]],
        [*exclusions, dict(exclusions[1], group_id="V")],
    ]:
        with pytest.raises(MembershipCoverageError):
            require_coverage(resolve(dict(payload, unused_sources=wrong), **c, routing=r))
    missing = deepcopy(payload)
    missing["island_actions"].clear()
    with pytest.raises(MembershipCoverageError):
        require_coverage(resolve(missing, **c, routing=r))
