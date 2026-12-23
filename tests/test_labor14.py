"""Offline release controls. The saved Front scope is authoritative even if empty."""
import json

import pytest

from use_cases.estimation_parts_check_runtime import PartsCheckRequestError
from use_cases.labor13 import geometry, parts, router
from use_cases.labor14 import requests, runtime
from use_cases.labor14.structure import inventory
from tests.test_labor13 import obs, counts


def node(ref, kind, parent="", source="body", qty=1, flags=(), form="rect"):
    return dict(ref=ref, kind=kind, parent=parent, source=source, qty=qty, features=list(flags), form=form)


def measure(ref, **axes):
    return [dict(ref=ref, axis=axis, start="", end="", mm=n, reading="") for axis, n in axes.items()]


def setup(material="mdf"):
    brief = dict(product="cabinet", description="One drawer and a rear surface", views=[],
                 members=[dict(ref="C", parent="", kind="case", stock="body")],
                 stocks=[dict(key="body", material=material, base="", finish="oak",
                              specification="", origin="specified")])
    model = dict(members=[node("C", "case")], placements=[], spans=measure("C", w=1000, h=2100, d=550),
                 appearances=[], links=[], shared=[])
    return brief, model


PACK = dict(card={"object_id": "x"}, evidence={"views": [], "readings": []},
            media=[], contexts={}, zooms=[], references=[])


def solve(brief, model, observations=()):
    hint = router.select(brief["product"], brief["members"])
    front = None if observations is None else dict(observations=observations)
    bill = inventory(brief, front, model, PACK, hint)
    return parts.issue(geometry.solve(bill, [], hint, PACK, {}), bill)


def sizes(item, role):
    return [tuple(d["mm"] for d in p["dimensions"].values()) for p in item["parts"] if p["role"] == role]


@pytest.mark.parametrize("mentioned,found", [(False, 3), (True, 3), (True, 0), (False, 0)])
def test_successful_front_is_authoritative(mentioned, found):
    brief, model = setup()
    if mentioned:
        brief["members"].append(dict(ref="D", parent="C", kind="drawer", stock="body"))
        model["members"].append(node("D", "drawer", "C"))
    else:
        brief["description"] = "Case only"
    observations = [obs("F", "drawer", "C", qty=found, view=v) for v in ("v1", "v2")] if found else []
    model["placements"] = [dict(ref="F", parent="C", source="body")]
    result = counts(solve(brief, model, observations))
    assert result["drawer_front"] == found
    assert result["drawer_slide"] == 2 * found
    assert result["carcass_back"] == 1


def test_independent_search_receives_context_and_unavailable_is_distinct():
    brief, model = setup()
    calls = []
    def invoke(stage, request, decode):
        calls.append(stage)
        if stage.startswith("labor14_understanding"):
            assert "sizes" not in request["output_config"]["format"]["schema"]["properties"]
            return decode(brief)
        assert brief["description"] in json.dumps(request["messages"])
        if stage.startswith("labor14_front"):
            raise PartsCheckRequestError(stage, "http_400", usage_unavailable=True)
        assert "unavailable" in str(request["messages"])
        model["members"].append(node("D", "drawer", "C"))
        return decode(model)

    doc, _, front, warnings, unknown = runtime.interpret(PACK, invoke)
    assert front is None and warnings and unknown
    assert calls == ["labor14_understanding:x", "labor14_front:x", "labor14_geometry:x"]
    assert any(m["kind"] == "drawer" for m in doc["members"])
    assert "drawer" not in requests.STRUCTURE


def test_tiers_and_accessories_are_counted_once_per_physical_group():
    brief, model = setup()
    brief["members"].append(dict(ref="tier", kind="row", parent="C", stock="body"))
    f = [dict(obs("D", "door", "tier", qty=2, motion="hinged"), features=["handle"]),
         obs("H", "handle", "D", qty=2)]
    model["spans"] += measure("D", h=1900)
    item = solve(brief, model, f)
    assert sizes(item, "door_front") == [(500, 1900, 18)]
    assert counts(item)["handle"] == 2
    assert counts(item)["hinge"] == 8
    assert not item["inventory_issues"]


@pytest.mark.parametrize("left,right", [(18, 18), (16, 22), (22, 22)])
@pytest.mark.parametrize("reverse", [True, False])
def test_physical_limits_precede_arithmetic(left, right, reverse):
    brief, model = setup()
    model["members"] += [node("L", "side", "C"), node("R", "side", "C"), node("S", "shelf", "C")]
    model["spans"] += measure("L", t=left) + measure("R", t=right) + measure("S", t=18)
    model["spans"].append(dict(ref="S", axis="w", start="L", end="R", reading="", mm=0))
    if reverse:
        model["spans"].reverse()
    assert sizes(solve(brief, model), "cabinet_shelf") == [(1000-left-right, 550, 18)]


@pytest.mark.parametrize("material", ["sandwich", "veneered_mdf", "mdf"])
@pytest.mark.parametrize("explicit", [False, True])
def test_back_has_its_own_stock_scope(material, explicit):
    brief, model = setup(material)
    model["spans"] += measure("body", t=19)
    if explicit:
        model["members"].append(node("B", "back", "C"))
    assert sizes(solve(brief, model), "carcass_back")[0][-1] == 6
    if explicit:
        model["spans"] += measure("B", t=9)
        assert sizes(solve(brief, model), "carcass_back")[0][-1] == 9


@pytest.mark.parametrize("nested", [False, True])
def test_shared_divider_is_a_member_not_an_extra_inferred_from_layout(nested):
    brief, model = setup()
    model["members"].append(node("D", "divider", "C"))
    if nested:
        model["members"].append(node("run", "run", "C"))
    for n in ("A", "B"):
        model["members"] += [node(n, "zone", "run" if nested else "C"), node("s"+n, "shelf", n)]
    result = solve(brief, model)
    assert sizes(result, "carcass_divider") == [(550, 2064, 18)]
    assert sizes(result, "cabinet_shelf") == [(473, 550, 18)]*2
    model["members"].pop(1)
    assert not counts(solve(brief, model))["carcass_divider"]


def test_open_front_is_not_a_through_opening():
    brief, model = setup()
    model["members"][0]["features"] = ["no_back", "no_bottom", "wall_hung"]
    assert counts(solve(brief, model))["carcass_back"] == 1
    model["members"].append(node("V", "opening", "C", flags=["through_back"]))
    result = solve(brief, model)
    assert not counts(result)["carcass_back"] and counts(result)["carcass_bottom"] == 1
    model["spans"] += measure("V", w=400, h=1000)
    rear, = [p for p in solve(brief, model)["parts"] if p["role"] == "carcass_back"]
    assert rear["finished_area_m2"] == pytest.approx(1.7)


def test_repeated_measurement_and_shape_do_not_depend_on_row_order():
    brief, model = setup()
    model["spans"] += measure("C", w=600)
    model["members"].append(node("S", "shelf", "C", form="outline"))
    model["appearances"].append(dict(ref="S", view="v1", box=[], contour="",
                                    points=[0,0,1000,0,1000,500,500,500,500,1000,0,1000]))
    a = solve(brief, model)
    model["spans"].reverse()
    b = solve(brief, model)
    assert a["parts"] == b["parts"]
    assert next(p for p in a["parts"] if p["role"] == "cabinet_shelf")["finished_area_m2"] == pytest.approx(.964*.55*.75)


@pytest.mark.parametrize("stated,expected", [({}, 964), ({"w": 1000}, 964), ({"w": 830}, 830), ({"l": 980}, 980)])
def test_internal_rail_uses_clear_opening_unless_cut_specified(stated, expected):
    brief, model = setup()
    model["placements"] = [dict(ref="R", parent="C", source="body")]
    model["spans"] += measure("R", **stated)
    item = solve(brief, model, [obs("R", "rail", "C")])
    assert sizes(item, "wardrobe_rail") == [(expected,)]


@pytest.mark.parametrize("other,explicit,expected", [(2100, 0, 2100), (1800, 0, None), (2100, 1700, 1700)])
def test_only_common_body_height_fills_unmeasured_assembly_side(other, explicit, expected):
    brief, model = setup()
    model["members"][0]["parent"] = "A"
    model["members"] += [node("A", "assembly"), node("B", "case", "A"), node("E", "end_panel", "A")]
    model["spans"] += measure("A", d=450) + measure("B", w=440, h=other, d=450)
    if explicit:
        model["spans"] += measure("E", h=explicit)
    side, = (p for p in solve(brief, model)["parts"] if p["role"] == "end_panel")
    assert bool(side["missing_dimensions"]) == (expected is None)
    if expected:
        assert expected in {d["mm"] for d in side["dimensions"].values()}


@pytest.mark.parametrize("material", ["acrylic_one_sided", "acrylic_two_sided"])
@pytest.mark.parametrize("explicit,expected", [(None, 17), (18, 18)])
def test_acrylic_gauge_precedes_cutting_and_preserves_explicit_stock(material, explicit, expected):
    brief, model = setup(material)
    if explicit:
        model["spans"] += measure("body", t=explicit)
    item = solve(brief, model)
    assert sizes(item, "carcass_top") == [(1000 - 2*expected, 550, expected)]
    assert sizes(item, "carcass_back")[0][-1] == 6


def test_shoe_kit_keeps_runners_in_assembly_but_not_in_purchases():
    from tests.test_labor13 import facts
    brief, model = setup()
    trays = [dict(obs("P", "pull_out_tray", "C", qty=2, motion="sliding"), features=["shoe_shelf_kit"])]
    item = solve(brief, model, trays)
    tray, = [p for p in item["parts"] if p["role"] == "pull_out_shelf"]
    assert tray["quantity"] == 2 and tray["includes"] == {"pull_out_shelf_slide": 2}
    assert item["assembly_counts"][tray["owner_id"]]["pull_out_shelf_slide"] == 4
    assert not counts(item)["pull_out_shelf_slide"]
    kit, = [r for r in facts(item)["materials"] if r["family"] == "hardware_storage_system"]
    assert kit["identity_hint"] == "Pull-out shoe shelf kit"
    assert kit["specification"] == {"model_series": "pull-out shoe shelf kit"}
    assert kit["unit"] == "set" and kit["quantity"] == 2


def test_other_trays_retain_their_supply_method():
    from tests.test_labor13 import facts
    brief, model = setup()
    tray = obs("T", "pull_out_tray", "C", motion="sliding")
    made = solve(brief, model, [tray])
    assert counts(made)["pull_out_shelf_slide"] == 2
    assert sizes(made, "pull_out_shelf")
    bought = solve(brief, model, [dict(tray, features=["purchased", "includes_slides"])])
    kit, = [r for r in facts(bought)["materials"] if r["family"] == "hardware_storage_system"]
    assert kit["identity_hint"] == "Pull-out shelf kit" and not kit["specification"]


def test_shoe_kit_cannot_price_an_unrelated_sliding_shelf():
    from use_cases.material_engine_adapter import israel_reference_supply_candidates

    family = "hardware_storage_system"
    shoe = {"model_series": "pull-out shoe shelf kit"}
    entry = dict(reference_position_id="shoe", family_code=family, specifications=shoe,
                 canonical_name="Pull-out shoe shelf kit", prices=[
                     dict(model_price_id="kit", status="active", currency="ILS", unit="set",
                          price_scope="retail_package", price_typical=300)])
    for requested, expected in [(shoe, [300]), ({}, []), ({"model_series": "coat hook"}, [])]:
        _, candidates = israel_reference_supply_candidates(
            material_family=family, specifications=requested, reference_positions=[entry],
            price_scope="retail_package",
            material_families=[dict(family_id="s", family_code=family, active=True)],
            material_pricing_policies=[dict(family_id="s", active=True, pricing_key_attribute_codes=[],
                                            purchase_format_policy="not_required")])
        assert [c.price_per_purchase_unit for c in candidates] == expected
