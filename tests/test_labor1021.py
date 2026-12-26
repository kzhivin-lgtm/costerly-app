"""Scoped dimensions, local failures and the last handoff before procurement."""
from copy import deepcopy
from pathlib import Path
import runpy

import pytest

from agents import document_scale
from agents.anthropic_adapter import extract_detection_document_dimension_unit_profile, infer_detection_v5_bare_dimension_unit
from use_cases.labor9 import drawing_evidence as de, general_resolution, lab, runtime92
from use_cases.labor9.source_requirements import tray_specification
from use_cases.labor9.labor91 import expectations, composition


def test_staging_selects_existing_discovery_and_new_units(monkeypatch):
    monkeypatch.setenv("COSTERLY_DETECTION_VERSION", "13.4.2")
    assert runpy.run_path(str(Path("agents/detection_version.py")))["DETECTION_1117"]
    assert document_scale.printed_reading("2 470", document_scale.BASE) == ("2470", "")
    assert document_scale.printed_reading("35 ס״מ", document_scale.BASE) == ("35", "cm")
    assert not document_scale.printed_reading("1\n240", document_scale.BASE)
    profile = extract_detection_document_dimension_unit_profile({
        "pages": [dict(page_number=1, markdown="Общая ширина: 1 380 миллиметров\nМатериал толщиной 2 см")],
        "length_aliases": {**document_scale.BASE, "миллиметров": "mm"}})
    assert profile["unit"] == "mm"
    assert document_scale.finish_profile(profile, ["cm"]) == profile


def test_page_measurements_before_crop_and_conflicting_votes():
    blank = dict(unit="unknown", status="no_explicit_document_unit")
    facts = [dict(text=t, page_number=1, fact_id=str(i), bbox=dict(top_left_x=i*15, top_left_y=1,
                  bottom_right_x=i*15+10, bottom_right_y=10)) for i,t in enumerate(["125", "1 400", "2250"])]
    assert document_scale.page_profile(blank, facts, document_scale.BASE, infer_detection_v5_bare_dimension_unit)["unit"] == "mm"
    assert document_scale.finish_profile(blank, ["mm", "cm"])["unit"] == "unknown"
    assert document_scale.finish_profile(blank, ["cm"])["unit"] == "cm"


TOTAL = "p1 Cabinet. Width 1 500 mm; Height 210 cm; Depth 500 mm"
BOTH = ("p2 Cabinet. Width 150 cm; Height 2100 mm; Depth 50 cm; "
        "Main section width 1100 mm; Side section width 500 mm, depth 400 mm")


def evidence(notes, names):
    item = de.Evidence.__new__(de.Evidence)
    item.ev = dict(sheet_text=notes, readings=[])
    item.elements = {k:dict(kind="cabinet", name=n) for k,n in names.items()}
    item.records = {k:dict(family="cabinet", scope="review", hold=None, possible_same_as=[],
                           evidence=dict(outlines=[dict(view="view-"+k)])) for k in names}
    item.ids = {}
    item.e = dict(dimensions={}, observed_elements={}, elements=item.ids)
    item.ledger = {}
    item.z = dict(source_scope={}, effective=item.e, measurements=item.ledger)
    item.proposals = {}
    item.read = {}
    item.schedule()
    return item


def test_one_signed_body_does_not_require_any_numeric_view_confirmation():
    item = evidence([TOTAL, TOTAL], {"b":"Body"})
    assert {k:d["mm"] for k,d in item.e["dimensions"].items()} == {
        "cabinet.width":1500, "cabinet.height":2100, "cabinet.depth":500}
    assert item.e["dimensions"]["cabinet.height"]["refs"] == ["sheet.0", "sheet.1"]
    general_resolution.sources(item.z, item.ev)


@pytest.mark.parametrize("notes", [[BOTH], [BOTH, TOTAL], [TOTAL, BOTH, BOTH]])
def test_split_can_use_two_different_views_and_the_text_alone(notes):
    item = evidence(notes, {"S":"Return unit", "M":"Main unit"})
    assert item.ids == {"cabinet.S":"S", "cabinet":"M"}
    sizes = item.e["dimensions"]
    assert {k:d["mm"] for k,d in sizes.items()} == {
        "cabinet.width":1100, "cabinet.height":2100, "cabinet.depth":500,
        "cabinet.S.width":500, "cabinet.S.height":2100, "cabinet.S.depth":400}
    general_resolution.sources(item.z, item.ev)
    sizes["cabinet.width"]["mm"] = 1500
    with pytest.raises(ValueError, match="unsupported specification"):
        general_resolution.sources(item.z, item.ev)


@pytest.mark.parametrize("notes,names", [
    ([TOTAL, TOTAL.replace("500 mm;", "600 mm;")], {"x":"Body"}),
    ([TOTAL], {"v":"A","u":"B"}),
    ([BOTH], {"v":"A","u":"B"}),
    ([BOTH], {"v":"Main", "u":"Main"}),
    ([BOTH, BOTH.replace("1100", "1200")], {"v":"Main", "u":"Return"}),
    ([BOTH.replace("400 mm", "300 mm")], {"v":"Main", "u":"Return"}),
])
def test_no_first_wins_or_full_width_twice(notes, names):
    item = evidence(notes, names)
    assert not item.ids and not item.e["dimensions"]


def test_return_footprint_identifies_neutral_bodies_without_main_ocr():
    item = evidence([BOTH], {"p":"Storage", "q":"Storage"})
    for key, eid, role, n in [("a","p","width",500), ("b","p","depth",400),
                              ("c","q","depth",500)]:
        item.ledger[key] = dict(status="unresolved")
        item.proposals[key] = dict(element=eid, role=role, status="usable")
        item.read[key] = [key, ["v"], str(n), n]
    item.schedule()
    assert item.ids == {"cabinet.p":"p", "cabinet":"q"}
    assert item.e["dimensions"]["cabinet.width"]["mm"] == 1100


@pytest.mark.parametrize("second_hit,own_dimension,linked", [
    (False, False, True), (True, False, False), (False, True, False)])
def test_signed_body_retains_nested_bank_only_with_one_owner(second_hit, own_dimension, linked):
    item = evidence([BOTH], {"a":"Main", "b":"Return"})
    item.e["parents"] = {}
    item.ids["shelving"] = "s"
    box = dict(view="front",box=[20,30,80,90])
    item.elements["b"]["regions"] = [box]
    item.elements["a"]["regions"] = [box] if second_hit else []
    item.elements["s"] = dict(parent="b",regions=[box])
    item.records["s"] = dict(scope="make",hold=None,possible_same_as=[])
    if own_dimension:
        item.e["dimensions"]["shelving.width"] = dict(owner="shelving",mm=200)
    item.section_children([("a","cabinet","main"), ("b","cabinet.b","return")])
    assert item.e["parents"] == ({"shelving":"cabinet.b"} if linked else {})


def trays(notes):
    return dict(evidence=dict(sheet_text=notes, labels=[]), observations={"r":dict(view="detail")},
                elements={"case":{}, "trays":dict(scope="review", source_observations=["r"],
                     proposal=dict(scope="make", parent="case", kind="pull_out_shelf"))})


@pytest.mark.parametrize("note", ["3 выдвижные полки, высота 180 мм", "Pull-out shelves (3 pcs.)",
                                  "3 מדפים נשלפים"])
def test_trays_with_no_local_label_use_one_physical_count(note):
    g = trays([note, note])
    spec = tray_specification(g)
    assert spec["quantity"] == 3 and spec["refs"] == ["sheet.0", "sheet.1"]
    b = dict(family="wardrobe", roots=["case"], parts=[dict(role="carcass_top")],
             envelope={k:dict(mm=v, refs=["sheet.0"], basis="printed_dimension")
                       for k,v in (("width",800), ("height",2100), ("depth",610))})
    result = []
    composition._specified_trays(g, {"b":b}, lambda bid,eid,rows,reason:result.extend(rows))
    assert sum(r["quantity"] for r in result if r["role"] == "pull_out_shelf") == 3
    assert sum(r["quantity"] for r in result if r["role"] == "pull_out_shelf_slide") == 6
    assert all(r["count_refs"] == spec["refs"] for r in result)


def test_conflicting_trays_and_ambiguous_owner_do_not_authorize_parts():
    g = trays(["2 pull-out shelves", "4 pull-out shelves"])
    assert tray_specification(g)["quantity"] is None
    g["elements"]["more"] = g["elements"]["trays"]
    assert tray_specification(g) is None
    assert tray_specification(trays(["Without pull-out shelves (2 pcs.)"])) is None
    assert tray_specification(trays(["Выдвижная полка 200 мм"])) is None
    g = trays(["3 pull-out shelves"])
    g["evidence"]["labels"] = [["a", "detail", [], "Pull-out shelf (2 pcs)"]]
    assert tray_specification(g)["quantity"] is None


def test_missing_runner_is_detected_even_when_the_shelf_was_counted():
    item = dict(expected_components=[dict(block="a", role="pull_out_shelf_slide", ref=None, quantity=4)],
                parts=[dict(block_id="a", role="pull_out_shelf", quantity=2),
                       dict(block_id="a", role="pull_out_shelf_slide", quantity=2)])
    missing, = expectations.gaps(item)
    assert missing["actual"] == 2 and missing["reason"] == "construction_quantity"


def test_local_bad_regions_and_optional_production_do_not_destroy_the_inventory():
    region = dict(view="v", box=[20, 30, 600, 900])
    bad = dict(region, box=[30, 5, 5])
    obs = dict(region, element="A", role="sink", finish="unclear", group="", source="", evidence="sink")
    raw = dict(views=[dict(view="v")], elements=[dict(id="A", regions=[bad, region])],
               production=[obs, dict(obs, view="another")], measurements=[], requirements=[])
    src = dict(views=[dict(view="v")], readings=[])
    copy = deepcopy(raw)
    accepted = lab.expand(raw, src)
    assert raw == copy and accepted["elements"][0]["regions"] == [region]
    assert accepted["production"] == [obs] and len(accepted["uncertainties"]) == 2
    assert lab.expand(accepted, src) == accepted
    with pytest.raises(ValueError, match="projection coverage"):
        lab.expand(dict(raw, views=[]), src)


def test_broken_optional_edit_preserves_the_completed_inventory():
    def broken(*args):
        raise IndexError("stale component")
    records = {"a":object()}
    checks = {"a":dict(applied=False)}
    result = runtime92._settle_changes(broken, {"a":1}, {"a":2}, records, checks)
    assert result is records and checks["a"]["pending"] and not checks["a"]["applied"]
