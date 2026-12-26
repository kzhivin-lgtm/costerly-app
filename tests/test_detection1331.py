"""Discovery output and its consumers through the selective OCR reread."""

import json
from copy import deepcopy

import pytest
from island_fixture import card, run, sheet

from agents import document_scale
from agents.detection_page_fusion import rectangle
from agents.island_inventory import contract, locate, reply_sheet, role
from agents.ocr_reread import reread_regions
from tools import check_detection_gate as gate


def test_sheet_coverage(monkeypatch):
    bad = sheet(card(kv=[]), p=2)
    _, coverage, audit = run(
        monkeypatch,
        [
            dict(sheets=[sheet(card(), card(b=(210, 40, 275, 150))), bad]),
            dict(sheets=[sheet(p=2)]),
        ],
        n=2,
    )
    assert [x["page_numbers"] for x in audit["calls"]] == [[1, 2], [2]]
    assert audit["delivery_errors"][0]["pages"] == [2]
    assert coverage[0]["visual_group_ids"] == ["sheet-1-view-1", "sheet-1-view-2"]
    assert not coverage[1]["visual_group_ids"]


def test_bounds():
    a = card(b=(20, 20, 60, 90), bbox=[10, 10, 100, 120])
    b = card(b=(90, 20, 160, 90), bbox=[70, 10, 180, 120])
    page = dict(
        ev=[
            dict(id="dimension", box=[70, 34, 96, 54]),
            dict(id="title", box=[4, 36, 12, 42]),
            dict(id="sibling", box=[108, 67, 155, 85]),
            dict(id="unlocated", box=None),
        ],
        cr={"c1": dict(box=[40, 95, 55, 117]), "c2": dict(box=[178, 42, 245, 80])},
        vectors=[[30, 1, 30, 135], [1, 60, 200, 60], [300, 100, 340, 120]],
        vector_ids=[5, 8, 12],
    )
    original = deepcopy(page)
    locate([a, b], page, final=True)
    assert a["ev"] == ["dimension"] and b["ev"] == ["dimension", "sibling"]
    assert a["cr"] == ["c1"] and not b["cr"]
    assert a["edge_readings"] == ["title"] and b["edge_regions"] == ["c2"]
    assert a["vector_indices"] == [5, 8] and b["vector_indices"] == [8]
    assert page == original
    assert all(
        set(v) == {"t", "core_bbox", "bbox"}
        for v in reply_sheet(sheet(a, b))["islands"]
    )


def test_types():
    prompt, schema, validator = contract()
    fields = schema["$defs"]["island"]["properties"]
    kinds = fields["t"]["enum"]
    assert len(kinds) == len(set(kinds)) == 23
    for kind in kinds:
        assert "\n" + kind + "\n" in prompt
        assert validator.is_valid(dict(sheets=[sheet(card(kind))]))
    assert role(card()) == "Product View"
    assert role(card("title_block")) == "Document Context"
    assert role(card("unknown")) == "Supporting Evidence"
    for mod in ("detail", "reference"):
        v = card(mods=[mod])
        assert role(v) == "Supporting Evidence" and v["t"] == "front_elevation"
        assert not validator.is_valid(dict(sheets=[sheet(card(mods=[mod, mod]))]))


def test_unit(monkeypatch):
    for verify, need in ((False, False), (False, True), (True, False), (True, True)):
        prompt, schema, _ = contract(verify, need)
        enabled = need and not verify
        assert ("[H]" in prompt) == ("dimension_unit" in schema["required"]) == enabled
        assert ("dimension_unit" in schema["properties"]) == enabled
    plain = dict(sheets=[sheet()])
    assert not contract(False, True)[2].is_valid(plain)
    assert not contract()[2].is_valid(dict(plain, dimension_unit="cm"))
    assert not contract(False, True)[2].is_valid(dict(plain, dimension_unit="1:10"))
    _, _, report = run(monkeypatch, [dict(plain, dimension_unit="cm")], units=True)
    assert (
        document_scale.finish_profile(dict(unit="unknown"), report["votes"])["unit"]
        == "cm"
    )


def test_exclusions(monkeypatch):
    reason = "Empty frame with no independent content"
    region = dict(
        page_number=1,
        candidate_region_id="source-9",
        bbox=rectangle([230, 10, 360, 90]),
    )
    doc = sheet(card(), excluded=[dict(region_id="c1", why=reason)])
    result, _, report = run(monkeypatch, [dict(sheets=[doc])], regions=[region])
    assert report["sheets"] == [doc]
    assert result["candidate_region_exceptions"] == [
        dict(candidate_region_id="source-9", reason=reason)
    ]
    assert not report["unassigned_candidates"][1]
    for bad in ({"why": "Unknown"}, {"region_id": "c1"}, {"cr": "c1", "why": "Blank"}):
        assert not contract()[2].is_valid(dict(sheets=[sheet(excluded=[bad])]))


def correction(patch):
    return dict(
        checks=[
            dict(
                z="p1z1",
                action="correction",
                why="Read the dimension line",
                patch=patch,
            )
        ]
    )


def test_closed_replies():
    initial, verify = contract(), contract(True)
    assert initial[1]["$defs"] == verify[1]["$defs"]
    for k in ("ev", "cr", "detail_parent", "kv", "id", "role", "visual_description"):
        doc = sheet(card("title_block", **{k: []}))
        assert not initial[2].is_valid(dict(sheets=[doc]))
        assert not verify[2].is_valid(correction(doc))
    doc = sheet(card("section", mods=["detail"]))
    assert initial[2].is_valid(dict(sheets=[doc])) and verify[2].is_valid(
        correction(doc)
    )
    for k in ("objects", "count", "drawing_scale"):
        assert not initial[2].is_valid(dict(sheets=[doc], **{k: 1}))


def test_crossing_ocr_padding_triggers_one_local_check(monkeypatch):
    # Both views are candidates. Only the padding, not the label centre,
    # extends into the second view. The corrected box rescues the first.
    a, b = card("section"), card("section", (190, 20, 290, 120))
    label = dict(
        text="42 mm", page_number=1, fact_id="f", bbox=rectangle([134, 60, 196, 90])
    )
    package = {
        "evidence": {
            "graphic_regions": [dict(page_number=1, bbox=rectangle([0, 0, 400, 300]))]
        }
    }
    calls = []
    patch = sheet(dict(a, bbox=[20, 20, 196, 120]), b)
    result, _, report = run(
        monkeypatch,
        [dict(sheets=[sheet(a, b)]), correction(patch)],
        calls=calls,
        facts=[label],
        package=package,
    )
    assert len(calls) == 2 and not report["verification_failures"]
    msg = json.loads(calls[1]["messages"][0]["content"][0]["text"].split("\n", 1)[1])
    assert msg["zone"]["reasons"] == ["association"]
    assert msg["zone"]["before"] == sheet(a, b)
    assert msg["input"]["ev"] and msg["input"]["cr"]
    left, right = report["islands"].values()
    assert left["ev"] and not right["ev"] and left["ev"] == right["edge_readings"]
    assert report["sheets"] == [patch]
    evidence = dict(
        missing_readings=report["missing_readings"], island_inventory=report["islands"]
    )
    assert not reread_regions(dict(page_number=1), evidence, result["visual_groups"])


@pytest.mark.parametrize(
    "from_text,to_text",
    [
        ("Keep separate views", "Group separate views"),
        ("into region_id", "elsewhere"),
        ("Do not group islands", "Group islands"),
        ('"t", "core_bbox", "bbox"', '"t", "core_bbox"'),
        ('row["why"]', 'row["unrelated"]'),
        ("#/$defs/sheet", "#/$defs/box"),
        ("def test_bounds(", "def removed("),
    ],
)
def test_gate_rejects_disconnected_rule_even_after_a_version_change(from_text, to_text):
    def change(name):
        return gate.component(name).replace(from_text, to_text)

    assert list(gate.island_contract_errors(change))


@pytest.mark.parametrize("turns", range(4))
def test_source_pixel_border_survives_rounding_without_growing_into_neighbour(turns):
    import numpy as np
    from agents.island_geometry import protect_edges

    gray = np.full((100, 100), 255, dtype=np.uint8)
    gray[20:80, 20:82] = 30

    def rotate(box):
        x, y, u, v = box
        for _ in range(turns):
            x, y, u, v = y, 100 - u, v, 100 - x
        return [x, y, u, v]

    stamp = card("title_block", b=rotate([20, 20, 80, 80]))
    gray = np.rot90(gray, turns)
    assert not protect_edges([stamp], gray, (100, 100))
    neighbour = card(b=rotate([82, 20, 98, 80]))
    protect_edges([stamp, neighbour], gray, (50, 50))
    side = (2 - turns) % 4
    assert stamp["bbox"][side] == rotate([20, 20, 80, 80])[side]
    protect_edges([stamp], gray, (50, 50))
    expected = rotate([19, 19, 83, 81])
    assert stamp["bbox"] == stamp["core_bbox"] == expected
    assert not protect_edges([stamp], gray, (50, 50))


def test_caption_above_drawing_does_not_hide_dimension_gutter():
    import numpy as np
    from agents.island_geometry import _drawing_core

    ink = np.zeros((280, 175), dtype=np.uint8)
    ink[8:26, 4:146] = 255
    ink[40:238, 35:135] = 255
    ink[115:143, 8:20] = 255
    core = _drawing_core(ink, [0, 0, 150, 245], [[6, 110, 22, 150]], [[4, 6, 146, 28]])
    assert core == [33, 38, 150, 245]
