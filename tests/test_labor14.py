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
        model["bodies"] = []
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
        model["bodies"] = []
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


@pytest.mark.parametrize("contour", ["", "S1"])
def test_nested_shelf_uses_its_actual_view_path_in_block_pdf(tmp_path, contour):
    import pymupdf
    from use_cases.estimation_overlay_pdf import build_overlay_pdfs
    from use_cases.labor13 import overlays

    # A shelf with a rounded leading corner, shown in its own top view.
    from math import cos, radians, sin
    arc = [[500 + 400*cos(radians(a)), 500 + 400*sin(radians(a))] for a in range(0, 91, 3)]
    curve = [[100, 100], [900, 100], *arc, [100, 900]]
    brief, model = setup()
    model["members"].append(node("S", "shelf", "C", form="outline"))
    mark = dict(ref="S", view="plan", contour=contour, box=[100, 100, 900, 900],
                points=[] if contour else [n for p in curve for n in p])
    model["appearances"] = [
        dict(ref="C", view="front", contour="", points=[], box=[100, 100, 470, 520]),
        mark, dict(mark), dict(mark, ref="not_a_part")]
    pack = dict(PACK, card=dict(object_id="x", object_name="Cabinet"),
                frames={v: dict(frame=(0, 0, 600, 400), source_size=(600, 400), page=page)
                        for page, v in enumerate(["front", "plan"], 1)},
                media=[dict(view="plan", front=dict(outlines={"S1": curve}))])
    hint = router.select(brief["product"], brief["members"])
    doc = inventory(brief, dict(observations=[]), model, pack, hint)
    item = parts.issue(geometry.solve(doc, [], hint, pack, {}), doc)
    item.update(physical_inventory=doc, front_observations=[])
    shelf, = [part for part in item["parts"] if part["role"] == "cabinet_shelf"]
    assert shelf["finished_area_m2"] < .964 * .55
    overlays.write(tmp_path, {"x": pack}, {"x": item})
    result = json.loads((tmp_path / "result.json").read_bytes())
    views = json.loads((tmp_path / "geometry" / "estimation-offline-all-islands-evidence.json").read_bytes())
    with pymupdf.open() as src:
        p = src.new_page(width=600, height=400)
        p.insert_text((460, 350), "Right edge")
        p = src.new_page(width=600, height=400)
        p.draw_polyline([(x*.60, y*.40) for x, y in curve], closePath=True)
        output = {k: b for _, k, b in build_overlay_pdfs(src.tobytes(), result, views["documents"]["document"])}
    with pymupdf.open(stream=output["front"], filetype="pdf") as front:
        assert len(front) == 1 and "Part Outlines" not in front[0].get_text()
    with pymupdf.open(stream=output["block"], filetype="pdf") as block:
        assert len(block) == 2 and "Right edge" in block[0].get_text()
        assert "Cabinet shelf outlines  1" in block[1].get_text()
        ring, = [d for d in block[1].get_drawings() if d["fill"] is not None and d["width"] == 2]
        assert len(ring["items"]) == len(curve)
        for segment, (x, y) in zip(ring["items"], curve, strict=True):
            assert tuple(segment[1]) == pytest.approx((27.5 + .945*x, 75 + .630*y), abs=1)


def two_bays(angle=0):
    """An unlabelled total, two unequal widths, one horizontal dimension string."""
    from agents.detection_dimension_chains import DimensionSpan, PageDimensionSpans
    from use_cases.labor14.measurements import view_graph

    dimensions = tuple(DimensionSpan(0, (a, 10), (b, 10)) for a, b in ((10, 42), (42, 92)))
    geo = PageDimensionSpans(100, 100, dimensions)
    lines = [(1, (x, 25), (x, 80)) for x in (10, 42, 92)]
    lines.extend((0, (10, y), (92, y)) for y in (25, 80))
    labels = [("a", 320, (22, 4, 30, 9)), ("b", 500, (63, 4, 71, 9))]
    return view_graph(geo, (lines, []), (0, 0, 100, 100), (labels, []), angle, 7)


def test_local_measurement_overrules_global_width_before_cutting():
    brief, model = setup()
    graph = two_bays()
    assert [r[0] for r in graph["table"]] == [7, 8]
    model["members"] += [node("L", "zone", "C"), node("R", "zone", "C")]
    model["placements"] = [dict(ref="F", parent="R", source="body")]
    model["projections"] = [dict(view="v", plane="front")]
    model["members"][0]["regions"] = [7, 8]
    for k, area in [("L", 7), ("R", 8)]:
        next(m for m in model["members"] if m["ref"] == k)["regions"] = [area]
    pack = dict(PACK, mapping={}, drawings={"v": graph})
    hint = router.select(brief["product"], brief["members"])
    front = dict(observations=[obs("F", "drawer", "C")])
    bill = inventory(brief, front, model, pack, hint)
    widths = {s["ref"]: s for s in bill["sizes"] if s["axis"] == "w"}
    assert widths["C"]["mm"] == 820 and widths["C"]["measurement"]["readings"] == ["a", "b"]
    assert widths["R"]["mm"] == 500
    item = parts.issue(geometry.solve(bill, [], hint, pack, {}), bill)
    assert max(sizes(item, "drawer_box_bottom")[0][:2]) <= 500


@pytest.mark.parametrize("angle,projection,axis", [(0, "front", "w"), (0, "side", "d"), (90, "plan", "d")])
def test_measured_projection_keeps_local_axis(angle, projection, axis):
    from use_cases.labor14.measurements import assigned_extents
    graph = two_bays(angle)
    model = dict(projections=[dict(view="v", plane=projection)], placements=[dict(ref="f", regions=[7])])
    hits = assigned_extents(model, {"v": graph})
    assert hits["f", axis][0]["mm"] == 320
    assert ("f", "h") not in hits


def test_unsupported_binding_keeps_local_fallback_and_legacy_readers():
    from use_cases.estimation_inventory_versions import PHYSICAL_BILL_VERSIONS, CURRENT
    from use_cases.labor14.structure import dimensions
    assert CURRENT == "labor14.3" and {"labor14", "labor14.1"} <= set(PHYSICAL_BILL_VERSIONS)
    graph = two_bays()
    graph["records"][10] = dict(bounds=[101, 25, 133, 80], axes=(0, 1))
    def fallback(ids):
        info = dict(projections=[dict(view="v", plane="front")], members=[dict(ref="A", kind="case", regions=ids)])
        return dimensions(measure("A", w=335), dict(PACK, drawings={"v": graph}), info)[0]

    for ids in ([], [7, 10], [7, 1001]):
        rows = fallback(ids)
        assert rows[0]["mm"] == 335 and "measurement" not in rows[0]
    graph["intervals"][0].append((10, 42, 327, ["other"]))
    rows = fallback([7])
    assert rows[0]["mm"] == 335


def test_drawing_groups_do_not_create_parts_or_change_other_model_inputs():
    from use_cases.labor14.measurements import groups
    from use_cases.labor14.regions import numbered
    from use_cases.estimation_source_evidence import encode
    from PIL import Image
    graph = two_bays()
    graph["records"][9] = dict(bounds=[10, 25, 92, 80], axes=(0, 1))
    assert list(groups(graph)) == [[9, "x", [7, 8]]]
    png = encode(Image.new("RGB", (100, 100), color="white"))
    marked = numbered(png, graph["table"])
    assert marked != png
    pack = dict(PACK, drawings={"v": graph}, numbered={"v": marked})
    brief, model = setup()
    hint = router.select(brief["product"], brief["members"])
    for stage in ("understanding", "front", "geometry"):
        kwargs = dict(stage=stage, description=brief, route=hint, front={"observations": []})
        req = requests.request(pack, **kwargs)
        if stage != "geometry":
            assert req == requests.request(PACK, **kwargs)
        else:
            schema = req["output_config"]["format"]["schema"]
            assert "projections" in schema["properties"]
            assert marked in json.dumps(req["messages"])
    assert len(inventory(brief, None, model, pack, hint)["members"]) == 1


def test_caption_follows_only_a_unique_native_arrow_tip():
    from use_cases.labor14.measurements import callouts
    g = two_bays()
    # Caption beside the right bay, leader terminates in the left bay.
    ink = [((24, 47), (82, 47)), ((24, 47), (32, 52)), ((24, 47), (32, 42))]
    lines = [(a, b, 1, (0., 0., 0.), n) for n, (a, b) in enumerate(ink)]
    labels = [["id", "V", [780, 420, 940, 510], "fixture"]]
    assert callouts(lines, g, "V", labels) == [["id", "fixture", 7]]
    assert not callouts(lines, g, "other", labels)
    assert not callouts(lines[:1], g, "V", labels)
    g["records"][10] = g["records"][7]
    assert not callouts(lines, g, "V", labels)


def test_direct_measurement_keeps_its_local_scope_and_direction():
    from use_cases.labor14.structure import dimensions
    info = dict(projections=[dict(view="v", plane="front")], members=[dict(ref="A", kind="case", regions=[7, 8])])
    pack = dict(PACK, drawings={"v": two_bays()}, evidence=dict(readings=[["a", ["v"], "320", 320]]))
    spans = [dict(s, reading="a") for s in measure("A", w=320, d=320)]
    sizes, _ = dimensions(spans, pack, info)
    assert [(s["axis"], s["mm"]) for s in sizes] == [("w", 320)]


def test_plan_depth_requires_an_aligned_width_chain():
    from use_cases.labor14.structure import dimensions
    plan = two_bays()
    plan["records"] = {key+10: point for key, point in plan["records"].items()}
    plan["intervals"][1].append((25, 80, 550, ["depth"]))
    plan["intervals"][0] = [(10, 42, 320, ["l"]), (42, 92, 500, ["r"]), (10, 92, 820, ["l", "r"])]
    plan.update(chains=[["l", "r"]], readings=dict(l=320, r=500, depth=550))
    pack = dict(PACK, drawings={"v": two_bays(), "p": plan})
    model = dict(projections=[dict(view="v", plane="front"), dict(view="p", plane="plan")],
                 members=[dict(ref="case", kind="case", regions=[8])])
    def result():
        sizes, _ = dimensions(measure("case", d=333), pack, model)
        return {s["axis"]: s["mm"] for s in sizes}
    assert result() == {"w": 500, "d": 550}
    plan["readings"]["l"] = 321
    assert result()["d"] == 333


def test_plan_location_uses_only_drawn_endpoints_for_combined_depth():
    from use_cases.labor14.measurements import assigned_extents
    g = two_bays()
    g["intervals"][1].append((25., 80., 550, ["d1", "d2"]))
    mark = dict(ref="case", view="p", box=[100, 250, 920, 800])
    model = dict(projections=[dict(view="p", plane="plan")], appearances=[mark])
    assert assigned_extents(model, {"p": g})["case", "d"][0]["mm"] == 550
    mark["box"][1] = 340
    assert ("case", "d") not in assigned_extents(model, {"p": g})


def test_drawer_box_uses_same_local_opening_as_its_front():
    brief, model = setup()
    model["placements"] = [dict(ref=k, parent="C", source="body") for k in ("D", "E")]
    model["spans"] += measure("D", w=400, h=200) + measure("E", w=600, h=200)
    item = solve(brief, model, [obs(k, "drawer", "C") for k in ("D", "E")])
    bottoms = sizes(item, "drawer_box_bottom")
    assert len(bottoms) == 2
    assert sorted(v[1] for v in bottoms) == pytest.approx([964*.4 - 60, 964*.6 - 60])


@pytest.mark.parametrize("name", ["painted MDF", "painted_mdf", "mdf_painted"])
def test_board_identity_is_independent_of_paint_description(name):
    brief, model = setup(name)
    brief["stocks"][0]["finish"] = "matte painted"
    item = solve(brief, model)
    side = next(r for r in item["parts"] if r["role"] == "carcass_side")
    assert side["stock"] == "mdf" and side["material_hint"] == "matte painted"
    assert sizes(item, "carcass_side")[0][-1] == 18


def test_built_stone_profile_cannot_be_reduced_to_one_thin_slab_by_a_label():
    brief, model = setup("stone")
    model["members"] = [node("C", "platform", flags=["monolithic", "exposed_front"])]
    model["spans"] = measure("C", w=1700, d=450, profile=180, t=30)
    assert sizes(solve(brief, model), "stone_return") == [(1700, 180, 30)]
    model["spans"] = measure("C", w=1700, d=450, profile=180, t=180)
    assert not sizes(solve(brief, model), "stone_return")


def test_full_outline_joins_measured_intervals_even_when_an_unbound_caption_quotes_one_bay():
    from use_cases.labor14.structure import dimensions
    model = dict(projections=[dict(view="v", plane="front")],
                 appearances=[dict(ref="A", view="v", box=[100, 250, 920, 800])])
    pack = dict(PACK, drawings={"v": two_bays()}, evidence=dict(readings=[["x", ["v"], "320", 320]]))
    values, _ = dimensions([dict(measure("A", w=320)[0], reading="x")], pack, model)
    assert values[0]["mm"] == 820
    pack["evidence"]["readings"][0][0] = "a"
    values, _ = dimensions([dict(measure("A", w=320)[0], reading="a")], pack, model)
    assert values[0]["mm"] == 320


def test_measured_adjacent_fields_are_not_each_as_wide_as_the_whole_group():
    brief, model = setup()
    model["projections"] = [dict(view="v", plane="front")]
    model["placements"] = [dict(ref="F", parent="C", source="body", regions=[8, 7])]
    front = dict(observations=[obs("F", "fixed_facade", "C", qty=2)])
    pack = dict(PACK, mapping={}, drawings={"v": two_bays()})
    hint = router.select(brief["product"], brief["members"])
    bill = inventory(brief, front, model, pack, hint)
    result = parts.issue(geometry.solve(bill, [], hint, pack, {}), bill)
    assert sorted((r[0], r[1]) for r in sizes(result, "fixed_panel")) == [(320, 2100), (500, 2100)]


def test_drawer_zone_finish_does_not_coat_the_drawer_box():
    brief, model = setup()
    brief["stocks"].append(dict(brief["stocks"][0], material="acrylic_one_sided", key="accent"))
    model["members"].append(node("zone", "zone", "C", "accent"))
    model["placements"].append(dict(ref="D", parent="zone", source="accent"))
    item = solve(brief, model, [obs("D", "drawer", "C")])
    stocks = {r["role"]: r["stock"] for r in item["parts"]}
    assert stocks["drawer_front"] == "acrylic_one_sided"
    assert stocks["drawer_box_side"] == stocks["drawer_box_end"] == "mdf"


@pytest.mark.parametrize("material,base", [("hpl", "hpl board"), ("MDF", "mdf"), ("HPL laminate", "")])
def test_hpl_panel_keeps_decor_and_prices_the_supplied_board(material, base):
    from use_cases.estimation_stock_types import BOARDS
    brief, model = setup(material)
    brief["stocks"][0].update(base=base, finish="HPL matte green")
    row = solve(brief, model)["parts"][0]
    assert row["material_hint"] == "HPL matte green" and row["substrate"] == "mdf"
    assert row["dimensions"]["thickness"]["mm"] == 17
    _, family, spec = BOARDS[row["stock"]]
    assert family == "mdf_hdf" and spec["surface"] == "hpl_one_sided"
    model["spans"] += measure("body", t=19)
    assert solve(brief, model)["parts"][0]["dimensions"]["thickness"]["mm"] == 19


@pytest.mark.parametrize("base,note", [("plywood", "HPL"), ("", "compact HPL"), ("mdf", "two-sided HPL")])
def test_hpl_default_cannot_override_a_different_build_up(base, note):
    from use_cases.labor14.structure import stock_spec
    raw = dict(material="hpl", base=base, finish=note, specification="")
    assert stock_spec(raw)["material"] == "hpl"


def test_measurement_of_adjacent_gap_is_not_the_body_span():
    from use_cases.labor14.structure import dimensions
    graph = two_bays()
    graph["intervals"][0].append((0, 10, 100, ["outside"]))
    info = dict(projections=[dict(view="v", plane="front")],
                members=[dict(ref="P", kind="case", regions=[7, 8])])
    pack = dict(PACK, drawings={"v":graph}, evidence=dict(readings=[["outside", ["v"], "100", 100]]))
    values, _ = dimensions([dict(measure("P", w=100)[0], reading="outside")], pack, info)
    assert values[0]["mm"] == 820
    assert values[0]["measurement"]["readings"] == ["a", "b"]


def test_one_axis_region_keeps_complementary_plan_depth():
    from use_cases.labor14.measurements import assigned_extents
    graph = two_bays()
    graph["records"][9] = dict(bounds=(0, 10, 10, 80), axes=(0,))
    graph["intervals"][1].append((25, 80, 550, ["d"]))
    model = dict(projections=[dict(view="v", plane="plan")], members=[dict(ref="P", regions=[9,7,8])])
    assert assigned_extents(model, {"v": graph})["P", "d"][0]["mm"] == 550


@pytest.mark.parametrize("order", [["L","L","R"], ["R","L","L"]])
def test_local_bay_list_distributes_front_total_once(order):
    brief, model = setup()
    model["members"] += [node("L", "zone", "C"), node("R", "zone", "C")]
    model["spans"] += measure("L", w=410) + measure("R", w=590) + measure("F", w=1000, h=240)
    model["placements"] = [dict(ref="F", parent="C", source="body", bays=order)]
    model["appearances"] = [dict(ref="F", view="v1", contour="", box=[10,10,900,800], points=[])]
    item = solve(brief, model, [obs("F","drawer","C",qty=3)])
    fronts = sorted((p["quantity"], p["geometry"]["width_mm"]) for p in item["parts"] if p["role"] == "drawer_front")
    assert fronts == [(1,590), (2,410)]
    assert counts(item)["drawer_box_bottom"] == 3
    assert counts(item)["drawer_slide"] == 6


def test_stacked_front_total_and_missing_binding_do_not_discard_parts():
    for slots in ([], ["L","L"], ["L","missing"], ["L"]):
        brief, model = setup()
        model["members"] += [node("L", "zone", "C")]
        model["spans"] += measure("L", w=350)
        model["placements"] = [dict(ref="F", parent="L", source="body", bays=slots)]
        item = solve(brief, model, [obs("F","drawer","C",qty=2)])
        assert counts(item)["drawer_front"] == 2
        assert sizes(item, "drawer_front")[0][1] == 350


def test_multilevel_drawing_regions_are_not_repeated_as_a_full_width_drawer():
    brief, model = setup()
    graph = two_bays()
    graph["records"][9] = dict(graph["records"][7])
    graph["records"][10] = dict(graph["records"][8])
    model["projections"] = [dict(view="v",plane="front")]
    model["placements"] = [dict(ref="F", parent="C", source="body", regions=[7,8,9,10])]
    hint = router.select(brief["product"], brief["members"])
    pack = dict(PACK, drawings={"v": graph}, mapping={})
    bill = inventory(brief, dict(observations=[obs("F","drawer","C",qty=2)]), model, pack, hint)
    item = parts.issue(geometry.solve(bill, [], hint, pack, {}), bill)
    assert sorted(r[1] for r in sizes(item, "drawer_front")) == [320,500]
    assert sorted(r[1] for r in sizes(item, "drawer_box_bottom")) == pytest.approx([964*.32-60,964*.5-60])
    assert counts(item)["drawer_slide"] == 4


def test_identical_annotated_hardware_is_one_supply_but_independent_hardware_stays():
    brief, model = setup()
    brief["stocks"].append(dict(brief["stocks"][0], key="hw", material="hardware"))
    model["members"] += [node("mark","other","C","hw"),node("spare","other","C","hw")]
    model["placements"] = [dict(ref="F", parent="C", source="hw")]
    model["appearances"] = [dict(ref=key, view="v1", contour="", points=[],box=box)
                            for key,box in (("F",[10,20,90,30]),("mark",[10,20,90,30]),("spare",[10,60,90,70]))]
    item = solve(brief, model, [obs("F","clothes_rail","C")])
    assert counts(item)["wardrobe_rail"] == 1
    assert {p["element_id"] for p in item["parts"]} == {"C","F","spare"}


def test_physical_rows_have_named_compact_keys_with_exact_arity():
    from agents.compact_json import layout
    for schema,key,fields in [(requests.UNDERSTANDING,"members",4), (requests.UNDERSTANDING,"views",2),
                              (requests.UNDERSTANDING,"stocks",6), (requests.GEOMETRY,"links",3)]:
        wire = layout(schema)[0]["properties"][key]["items"]
        assert wire["type"] == "object" and len(wire["required"]) == fields
        assert all(len(k)==1 for k in wire["required"])
        assert wire["additionalProperties"] is False


def test_body_extent_fills_missing_axis_but_keeps_measured_ones():
    brief, model = setup()
    model.update(members=[], bodies=[dict(ref="C",parent="",source="body",qty=1,
                                         width=890, height=1200, depth=500, features=[], regions=[7,8])],
                 projections=[dict(view="v", plane="front")], spans=measure("C", d=410))
    hint = router.select(brief["product"], brief["members"])
    pack = dict(PACK, drawings={"v":two_bays()}, mapping={})
    bill = inventory(brief, dict(observations=[]), model, pack, hint)
    item = parts.issue(geometry.solve(bill, [], hint, pack, {}), bill)
    block, = item["blocks"]
    assert [block["envelope"][a]["mm"] for a in ("width","height","depth")] == [820,1200,410]
    assert counts(item)["carcass_back"] == 1
    assert sizes(item, "carcass_side")[0][:2] == (1200,410)


def test_passage_belongs_to_run_instead_of_either_shell():
    brief, model = setup()
    model.update(members=[node("R","run"),node("void","opening","R")],
                 bodies=[dict(ref=k,parent="R",source="body",qty=1,width=w,height=1900,depth=d,features=[])
                         for k,w,d in (("a",880,580),("b",510,370))],
                 spans=measure("R",w=2200)+measure("void",w=810))
    item = solve(brief,model)
    assert sorted(sizes(item,"carcass_back")) == [(1900,510,6),(1900,880,6)]
    assert sorted(sizes(item,"carcass_bottom")) == [(474,370,18),(844,580,18)]


def test_stock_name_as_hpl_base_has_the_same_board_mapping():
    from use_cases.labor14.structure import stock_spec
    stock = dict(material="hpl",base="hpl_one_sided",finish="HPL laminate",specification="")
    assert stock_spec(stock) == stock_spec(dict(stock,base="hpl board"))


@pytest.mark.parametrize("pieces,length,width,expected", [(2,1300,700,2), (1,2350,1180,1)])
@pytest.mark.parametrize("priced", [True, False])
def test_purchase_uses_the_published_cutting_plan_once(monkeypatch,pieces,length,width,expected,priced):
    from tests.test_labor13 import report
    from tests.test_material_engine_adapter import _catalogs, _offer
    from use_cases import estimation_cb_material_demand as pricing, estimation_labor_v1 as cnc
    from use_cases.estimation_inventory_versions import CURRENT
    brief, model = setup("plywood")
    model.update(members=[node("P","panel",qty=pieces)],spans=measure("P",l=length,b=width,t=18))
    rep,row = report(solve(brief,model))
    rep["estimation_version"] = CURRENT
    ctx = dict(company_id="company",families={"plywood"},catalogs=_catalogs(_offer("ply")))
    if priced:
        ctx["catalogs"]["items"][0]["specifications"]["surface"] = "raw"
    layouts = []
    original = cnc.layout_joinable_sheet
    def record(batch):
        layouts.append(batch)
        return original(batch)
    monkeypatch.setattr(cnc, "layout_joinable_sheet", record)
    from use_cases import wood_cnc_calculation
    def no_recut(*args, **kwargs):
        pytest.fail("Procurement ran an independent layout")
    monkeypatch.setattr(wood_cnc_calculation, "layout_joinable_sheet", no_recut)
    result = pricing.calculate_cb_materials(parts_report=rep,input_rows=[row],catalog_context=ctx,
                                             material_review_order=["one"],size_all_sheets=True)
    layout, plan = result["sheet_layout"], result["material_plan"]
    assert len(layouts) == 1
    assert layout["basis_sha256"] == cnc.sheet_layout_basis(plan)
    line, = [l for l in plan["lines"] if l["purchase_kind"] == "sheet"]
    assert layout["groups"][0]["layout"]["stock_count"] == line["purchase_quantity"] == expected
    assert line["authority"] == ("company" if priced else "assumption")
    assert line["total_cost"] == (100 if priced else 200) * expected
    assert line["object_purchases"]["one"]["quantity"] == expected


def test_unscaled_layout_does_not_duplicate_explicit_shell_panels():
    brief, model = setup()
    model.update(bodies=[dict(ref="C",parent="",source="body",qty=1,width=1000,height=2100,depth=550,features=[])],
                 members=[node("group","assembly","C"),node("back","back","group"),
                          node("top","top","group"),node("left","side","group"),node("bottom","bottom","group")])
    item = solve(brief,model)
    for role, expected in (("back",1),("top",1),("bottom",1),("side",2)):
        assert counts(item)["carcass_"+role] == expected
    assert sizes(item, "carcass_back")[0][-1] == 6
    assert model["members"][1]["parent"] == "group"


def test_exposed_stone_body_is_built_from_its_visible_faces():
    brief, model = setup("stone")
    model.update(bodies=[dict(ref="C",parent="",source="body",qty=1,width=1575,height=140,depth=410,
                              features=["exposed_front","exposed_left"])],
                 members=[],spans=measure("C", t=30))
    item = solve(brief,model)
    assert sizes(item, "platform") == [(1575,410,30)]
    assert sorted(sizes(item, "stone_return")) == [(410,140,30),(1575,140,30)]
    assert not sizes(item, "carcass_back")
    model["members"].append(node("interior", "zone", "C"))
    assert sizes(solve(brief,model), "carcass_back")


def test_only_a_measured_gap_between_independent_plan_outlines_splits_the_total():
    from use_cases.labor14.measurements import assigned_extents
    graph = dict(frame=[0,0,100,100], rotation=0, readings={"a":320,"b":480,"c":550},
                 records={1:dict(kind="r",bounds=[10,10,90,50],axes=[0]),
                          2:dict(kind="g",bounds=[30,10,55,50],axes=[0,1])},
                 intervals=[[(10,90,1350,["a","b","c"]),(30,55,480,["b"]),
                             (10,30,320,["a"]),(55,90,550,["c"])],[]])
    model = dict(projections=[dict(view="v",plane="plan")], bodies=[dict(ref="C"),dict(ref="D")],
                 members=[dict(ref="C",kind="case",regions=[1]),dict(ref="D",kind="case")],
                 appearances=[dict(ref="C",view="v",box=[100,100,300,500]),
                              dict(ref="D",view="v",box=[550,100,900,500])])
    hits = assigned_extents(model, {"v":graph})
    assert [hits[k,"w"][0]["mm"] for k in ("C","D")] == [320,550]
    model["appearances"].pop()
    assert assigned_extents(model, {"v":graph})["C","w"][0]["mm"] == 1350


def test_invalid_bays_preserve_measured_width_of_the_group():
    brief, model = setup()
    model["spans"] += measure("F",w=420)
    model["placements"] = [dict(ref="F",parent="C",source="body",bays=["invalid"])]
    item = solve(brief,model,[obs("F","drawer","C")])
    assert sizes(item,"drawer_front")[0][1] == 420


@pytest.mark.parametrize("bottom, height", [(700, 1570), (600, 1200)])
def test_projection_keeps_shared_door_height_independent_of_contour_jitter(bottom, height):
    leaves = []
    for ref, x, y in (("a", 0, 700), ("b", 500, bottom)):
        leaves.append(dict(ref=ref, form="rect", qty=1, path_view="v",
                           path=[[x, 60], [x+500, y+(ref=="b")]],
                           marks=[dict(view="v", box=[x,60,x+500,y])],
                           sizes={"h":1570} if ref == "a" else {}))
    layout = geometry.face_layout(leaves, {}, {}, PACK, 1000, 1200)
    assert layout["b"] == (500, height)


@pytest.mark.parametrize("run_width, expected_parent", [(920, "C"), (1670, "")])
def test_group_uses_shell_clearance_only_when_its_span_fits_the_shell(run_width, expected_parent):
    brief, model = setup()
    model.update(bodies=[dict(ref="C", parent="", source="body", qty=1, width=920, height=2000,
                              depth=500, features=[], regions=[7])],
                 members=[dict(node("R", "run"), regions=[7])], spans=measure("R", w=run_width))
    bill = inventory(brief, dict(observations=[]), model, PACK, router.select(brief["product"], brief["members"]))
    run, = [m for m in bill["members"] if m["ref"] == "R"]
    assert run["parent"] == expected_parent


@pytest.mark.parametrize("surface, selection, finishes", [
    ("hpl_one_sided", "source", []), ("hpl_one_sided", "mdf", ["enamel"]),
    ("raw", "source", ["enamel"]), ("acrylic_one_sided", "source", []),
])
def test_finished_front_keeps_catalog_surface_through_coating(surface, selection, finishes):
    from use_cases.estimation_front_panels import front_material_groups, validate_front_choices
    from tests.test_part_coating import coating_plan, calculate
    plan = coating_plan(selection)
    group, = plan["front_panel_groups"]["o"]
    sources = group["part_sources"]
    material = dict(requirement_id="front", family="mdf_hdf", source_name="MDF",
                    specification=dict(board_type="mdf",surface=surface), part_sources=sources)
    groups = front_material_groups([material])
    plan["front_panel_groups"]["o"] = groups
    plan["front_panel_choices"]["o"] = validate_front_choices(groups, {"front":selection})
    assert [b["finish"] for b in calculate(plan)["batches"]] == finishes
