"""Detection 13.4.3. Printed gaps, foreign content, scale labels and review receipts."""

from copy import deepcopy

import numpy as np
import pytest
from island_fixture import card, sheet

from agents import island_checks as checks
from agents.island_discovery import envelope_coverage
from agents.island_envelopes import finish_split, grow_envelopes
from agents.island_inventory import contract, locate, response_schema


def page(*rows):
    return dict(
        p=1,
        size=(500, 500),
        vectors=[],
        cr={},
        ev=[dict(id=f"e{i}", box=box, text=text) for i, (text, box) in enumerate(rows)],
    )


def raster(*rects):
    ink = np.zeros((500, 500), dtype=bool)
    for x, y, r, d in rects:
        ink[y:d, x:r] = True
    return ink


@pytest.mark.parametrize("side", range(4))
def test_grow_across_two_forty_pixel_gutters_but_stop_at_41(side):
    def rect(x, y, r, d):
        if side < 2:
            x, r = 500 - r, 500 - x
        return [y, x, d, r] if side % 2 else [x, y, r, d]

    core = rect(100, 120, 240, 290)
    boxes = [rect(280, 172, 300, 202), rect(340, 172, 360, 202), rect(401, 172, 421, 202)]
    pg = page(*[(str(i + 1), q) for i, q in enumerate(boxes)])
    c = card(b=core)
    fixes, ambiguous, _ = grow_envelopes([c], pg, [], raster(core, *boxes))
    assert not ambiguous and fixes
    assert c["core_bbox"] == core and c["bbox"] == rect(100, 120, 360, 290)
    assert c["ev"] == ["e0", "e1"]


def test_no_bridge_via_empty_corners_or_ocr_padding():
    core = [50, 50, 200, 200]
    c = card(b=core)
    pg = page(("32", [218, 204, 235, 220]), ("80", [215, 80, 248, 100]))
    ink = raster(core, [218, 204, 235, 220], [241, 81, 248, 99])
    assert not grow_envelopes([c], pg, [], ink)[0]
    assert c["bbox"] == core


def test_scale_row_is_stronger_than_the_closer_next_row():
    left = card(b=[30, 10, 220, 140])
    right = card(b=[280, 10, 480, 140])
    lower = card("render", b=[90, 280, 270, 455])
    labels = [
        ("Front", [148, 204, 210, 224]),
        ("1:25", [141, 235, 183, 253]),
        ("מבט", [419, 204, 470, 224]),
        ("1:25", [398, 235, 440, 253]),
    ]
    pg = page(*labels)
    views = [left, right, lower]
    ink = raster(*(v["bbox"] for v in views), *(b for _, b in labels))
    fixes, pending, _ = grow_envelopes(views, pg, [], ink)
    assert not pending and len(fixes) == 2
    assert left["ev"] == ["e0", "e1"] and right["ev"] == ["e2", "e3"]
    assert lower["bbox"] == lower["core_bbox"]


def test_lone_sheet_code_and_giant_number_are_not_growth_anchors():
    core = [30, 20, 200, 140]
    c = card(b=core)
    pg = page(
        ("14", [65, 90, 88, 102]),
        ("N52", [70, 172, 121, 191]),
        ("11", [92, 30, 310, 290]),
        ("1/2 1/2 1/2 1/2", [140, 142, 200, 166]),
        ("99", None),
    )
    ink = raster(core, [133, 142, 164, 166])
    _, _, suspect = grow_envelopes([c], pg, [], ink)
    assert [r["id"] for r in suspect] == ["e2", "e3"]
    assert c["bbox"] == core
    assert envelope_coverage([c], pg) == dict(full=1, outside=["e1", "e3"], partial=["e2"], unlocated=["e4"])


@pytest.mark.parametrize("extra", [False, True])
def test_text_hint_duplicate_never_loses_an_independent_mark(extra):
    pg = page(("20", [112, 212, 140, 232]))
    pg["cr"] = {
        "c1": dict(box=[80, 202, 293, 324], sources=[["fusion_text_cluster", "one"]]),
        "c2": dict(box=[91, 90, 158, 240], sources=[["pdf", "two"]]),
        "c3": dict(box=[221, 90, 359, 240], sources=[["pdf", "three"]]),
    }
    cards = [card(b=[90, 90, 360, 260]), card(b=[80, 202, 293, 324], mods=["detail"])]
    gray = np.full((500, 500), 255, np.uint8)
    gray[210:227, 109:137] = 0
    if extra:
        gray[285:297, 202:263] = 0
    locate(cards, pg)
    checks._text_copies(cards, pg, gray, [])
    assert len(cards) == 1 + int(extra)
    assert cards[0]["ev"] == ["e0"]


def test_split_uses_real_gutter_and_keeps_both_captions():
    a = card(b=[50, 30, 118, 178])
    b = card(b=[216, 30, 420, 178], bbox=[46, 25, 421, 274])
    pg = page(("A", [57, 237, 103, 264]), ("B", [310, 230, 360, 262]))
    finish_split([a, b], b["bbox"], [118, 25, 216, 274], 0, pg["ev"])
    locate([a, b], pg)
    assert a["ev"] == ["e0"] and b["ev"] == ["e1"]
    assert a["bbox"][3] >= 264 and b["bbox"][0] >= 216
    assert a["core_bbox"] == [50, 30, 118, 178]


def test_one_label_decision_can_only_select_one_local_view():
    pg = page(("72", [179, 106, 201, 126]))
    views = [card(b=[22, 30, 155, 175]), card(b=[225, 30, 375, 175])]
    locate(views, pg)
    s = sheet(*views)
    (zone,) = checks.zones(s, pg, [], [([179, 106, 201, 126], [0, 1], pg["ev"])])
    wire = response_schema([zone], verify=True)
    choices = wire["$defs"]["decision"]["anyOf"]
    assert any("owner" in x["required"] for x in choices)
    good = dict(action="correction", owner=2, z=zone["z"], why="Leader to second drawing")
    assert contract(True)[2].is_valid(dict(checks=[good]))
    for bad in [dict(good, owner=3), dict(z=zone["z"], action="no_mistake", why="Unclear")]:
        errors = []
        out = checks.apply_checks(s, pg, {}, [zone], [bad], errors)
        assert out == s and errors
    errors = []
    out = checks.apply_checks(s, pg, {}, [zone], [good], errors)
    assert not errors and out["islands"][0] == views[0]
    assert out["islands"][1]["bbox"] == [179, 30, 375, 175]
    assert out["islands"][1]["core_bbox"] == views[1]["core_bbox"]
    assert views[1]["bbox"] == [225, 30, 375, 175]


def test_identical_correction_does_not_resolve_a_conflict():
    pg = page()
    s = sheet(card())
    locate(s["islands"], pg)
    (target,) = checks.zones(s, pg, [("clipped", [20, 20, 128, 120], {0}, set())])
    target["evidence"] = []
    reply = dict(z=target["z"], action="correction", why="Expanded", patch=sheet(card()))
    errors = []
    before = deepcopy(s)
    assert checks.apply_checks(s, pg, {}, [target], [reply], errors) == before
    assert "unchanged correction" in errors[0]["reason"]


def test_visible_strip_rejects_nested_split_and_keeps_the_original():
    from agents.island_envelopes import clear_gutter

    pg = page()
    s = sheet(card(b=[30, 25, 431, 280]))
    locate(s["islands"], pg)
    a, b = [41, 45, 101, 119], [181, 45, 416, 136]
    strip = clear_gutter(raster(a, b), s["islands"][0]["bbox"], a, b, 0)
    assert strip == [101, 25, 181, 280]
    (target,) = checks.zones(s, pg, [("merged", s["islands"][0]["bbox"], {0}, set())])
    target.update(axis=0, gutter=strip, outlines=[a, b], evidence=[])
    reply = dict(
        z=target["z"],
        action="correction",
        why="Split",
        removed=[dict(index=1, why="Two views")],
        patch=sheet(card(b=a), card(b=[30, 25, 431, 280])),
    )
    errors = []
    assert checks.apply_checks(s, pg, {}, [target], [reply], errors) == s
    assert len(errors) == 1 and "opposite sides" in errors[0]["reason"]
    reply["patch"] = sheet(card(b=a), card(b=b))
    errors = []
    assert len(checks.apply_checks(s, pg, {}, [target], [reply], errors)["islands"]) == 2
    assert not errors


def test_near_vector_tip_expands_only_its_outer_box():
    pg = page()
    pg["vectors"] = [[37, 60, 123, 60], [62, 45, 171, 45]]
    pg["cr"] = {"c": dict(box=[22, 21, 174, 119], sources=[["pdf", "one"]])}
    c = card()
    locate([c], pg)
    fixes = []
    checks._finish_leaders([c], pg, [], fixes)
    assert c["core_bbox"] == [20, 20, 120, 120] and c["bbox"] == [20, 20, 123, 120]
    assert len(fixes) == 1


def test_ambiguous_caption_is_not_silently_assigned():
    core = [30, 30, 210, 130]
    second = [30, 230, 210, 330]
    views = [card(b=core), card(b=second)]
    pg = page(("Elevation", [100, 160, 160, 176]), ("1:15", [98, 184, 131, 200]))
    ink = raster(core, second, *(r["box"] for r in pg["ev"]))
    repairs, pending, _ = grow_envelopes(views, pg, [], ink)
    assert len(pending) == 1 and not repairs
    assert set(pending[0][1]) == {0, 1}
