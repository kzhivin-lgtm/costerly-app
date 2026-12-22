"""Calculation 13 contracts. No provider, project writes or customer-specific decisions."""
from collections import Counter
from copy import deepcopy
import base64
from io import BytesIO
import json
import math

import pytest
from PIL import Image
from agents import compact_json
from tests.test_labor91_preview import sample
from tests.test_labor92_runtime import _input
from tests.test_labor12 import _area_catalog
from use_cases import estimation_cb_material_demand as pricing
from use_cases import estimation_parts_check_runtime as pc
from use_cases.labor13 import VERSION, runtime, geometry, parts, router, demand, requests
from use_cases.labor13.shapes import measure


def stock(key="body", material="mdf", t=0, finish=""):
    return dict(key=key, material=material, base="", finish=finish, thickness=t, origin="specified")


def member(ref, kind="panel", parent="", qty=1, stock="inherit", plane="xy", form="rect", flags=(), **sizes):
    return (dict(ref=ref, parent=parent, kind=kind, qty=qty, stock=stock, plane=plane,
                 form=form, features=list(flags)),
            [dict(ref=ref, axis=axis, mm=value, reading="") for axis, value in sizes.items()])


def doc(*rows, product="standard:custom", stocks=None, links=(), appearances=()):
    return dict(product=product, views=[], stocks=stocks or [stock()], members=[m for m, _ in rows],
                sizes=[s for _, sizes in rows for s in sizes], shared=[], links=list(links),
                appearances=list(appearances))


def obs(ref, role, parent="", qty=1, motion="", **kwargs):
    return dict(ref=ref, parent=parent, role=role, qty=qty, motion=motion, features=[],
                **dict(dict(view="v1", contour="", box=[], points=[]), **kwargs))


def solve(raw, front=(), oid="one", shared=None, pack=None):
    original = deepcopy(raw)
    route = router.select(raw["product"], raw["members"])
    info = pack or dict(card={"object_id": oid}, media=[], evidence={"readings": []})
    result = parts.issue(geometry.solve(requests.decode(raw, requests.DESCRIPTION), front, route, info,
                                        shared or {}), raw)
    assert original == raw
    return result


def report(item, n=1):
    row = _input(dict(source_sha256="source"))
    row["input_payload"]["object"]["quantity"] = n
    return (dict(company_id="company", run_id="run", input_ids=["revision"], stage="Parts Check",
                 estimation_version=VERSION, objects={"one": item}, estimate_id="estimate",
                 item_sources={"one": dict(input_id="revision", quantity=n)}), row)


def facts(item, n=1):
    rep, row = report(item, n)
    allowed = {x[1] for x in [*demand.BOARDS.values(), *demand.ACCESSORIES.values()]} | {"edge_banding"}
    return pricing.build_cb_material_facts(parts_report=rep, input_rows=[row],
        catalog_context=dict(company_id="company", families=allowed, catalogs={}))["one"]


def counts(item):
    c = Counter()
    for p in item["parts"]:
        c[p["role"]] += p["quantity"]
    return c


def dim(item, role, axis):
    return next(p["dimensions"][axis]["mm"] for p in item["parts"] if p["role"] == role)


def _png(w, h):
    stream = BytesIO()
    Image.new("RGB", (w, h), "white").save(stream, "PNG")
    return base64.b64encode(stream.getvalue()).decode()


@pytest.mark.parametrize("front", [False, True])
@pytest.mark.parametrize("total,edge,expected", [(20, 8000, 8000), (20, 8400, 8000),
                                                (21, 3000, 3000), (21, 4200, 3000)])
def test_provider_limit_uses_all_images_and_preserves_source(front, total, edge, expected):
    small = _png(32, 24)
    tall, wide = _png(edge // 10, edge), _png(edge, edge // 10)
    frame = dict(png=tall, overlay=wide, size=(edge // 10, edge), outlines={"A": [0, 1, 2]})
    media = [dict(view="v", png=tall, front=frame)]
    media.extend(dict(view=f"s{i}", png=small) for i in range(total - (2 if front else 4)))
    pack = dict(evidence={}, media=media, zooms=[("v", [1, 2, 3, 4], small)],
                contexts={1: ([], small), 2: ([], None)})
    saved = deepcopy(pack)
    kw = dict(description=doc(), route={"cues": []}) if front else {}
    body = requests.request(pack, **kw)
    blocks = body["messages"][0]["content"]
    images = [b["source"]["data"] for b in blocks if b["type"] == "image"]
    assert len(images) == total and images[2:] == [small] * (total - 2)
    assert blocks[1]["text"] == "v" and blocks[3]["text"] == "v same view, contour labels"
    for val, size in zip(images[:2], [(expected // 10, expected), (expected, expected // 10)]):
        with Image.open(BytesIO(base64.b64decode(val))) as im:
            assert im.size == size
            im.verify()
    if edge == expected:
        assert images[:2] == [tall, wide]
    assert pack == saved


def test_only_understanding_can_exclude_an_open_rear():
    raw = doc(member("cab", "case", w=850, d=320, h=1250),
              member("s", "shelf", "cab", plane="xz", qty=2),
              stocks=[stock(material="veneered_mdf", finish="walnut")])
    front = [dict(obs("cab", "frame"), features=["no_back", "wall_hung"])]
    item = solve(raw, front)
    back, = [p for p in item["parts"] if p["role"] == "carcass_back"]
    assert back["material_hint"] == "walnut" and back["stock_surface"] == "veneer_one_sided"
    assert dim(item, "carcass_back", "thickness") == 6
    assert counts(item)["mounting_kit"] == 1
    raw["members"][0]["features"] = ["no_back"]
    assert not counts(solve(raw, front))["carcass_back"]
    assert not counts(solve(doc(member("loose", "shelf", w=900, d=300))))["carcass_back"]


def test_visible_zone_backs_share_one_finished_panel_and_front_cannot_remove_bottom():
    raw = doc(member("box", "case", w=1800, h=1200, d=400),
              member("left", "zone", "box", w=600), member("right", "zone", "box", w=1200),
              member("l", "back", "left", plane="xz", stock="alternate"),
              stocks=[stock(material="veneered_mdf", finish="ash"), stock("alternate", "mdf", 10)])
    front = [dict(obs("box", "frame"), features=["no_bottom"]), obs("r", "back", "right")]
    item = solve(raw, front)
    rear, = [p for p in item["parts"] if p["role"] == "carcass_back"]
    assert rear["finished_area_m2"] == 2.16 and rear["material_hint"] == "ash"
    assert rear["dimensions"]["thickness"]["mm"] == 6
    assert counts(item)["carcass_bottom"] == 1
    assert all(item["element_links"][key]["part_ids"] == [rear["part_id"]] for key in ("l", "r"))
    raw["members"][0]["features"].append("no_bottom")
    assert counts(solve(raw, front))["carcass_bottom"] == 0


def test_measured_partial_back_and_drawer_back_remain_independent():
    item = solve(doc(member("c", "case", w=1500, d=470, h=1250),
                     member("z", "zone", "c", w=700),
                     member("b", "back", "z", w=680, h=740, t=9),
                     member("tray", "drawer", "z", h=200),
                     member("end", "back", "tray", w=600, h=150)))
    assert counts(item)["carcass_back"] == 1 and counts(item)["drawer_box_end"] == 2
    assert dim(item, "carcass_back", "length") == 680 and dim(item, "carcass_back", "thickness") == 9


@pytest.mark.parametrize("from_front", [True, False])
def test_door_restores_only_the_enclosing_shell_back(from_front):
    doors = [] if from_front else [member("leaf", "door", "tier")]
    raw = doc(member("a", "case", w=900, d=400, h=1200, flags=["no_back"]),
              member("zone", "zone", "a"), member("tier", "stack", "zone"),
              member("b", "case", w=700, d=320, h=1050, flags=["no_back"]),
              member("p", "fixed_panel", "b"), *doors)
    item = solve(raw, [obs("leaf", "door", "tier", motion="sliding")] if from_front else [])
    assert [p["element_id"] for p in item["parts"] if p["role"] == "carcass_back"] == ["a"]
    assert counts(item)["door_front"] == 1


def test_continuous_shell_owns_its_back_dividers_and_suspension_once():
    raw = doc(member("cab", "case", w=1800, d=380, h=1400, flags=["partitioned", "wall_hung"]),
              *(member(z, "zone", "cab", w=600) for z in "abc"),
              *(member("s"+z, "shelf", z, plane="xz") for z in "abc"))
    front = [dict(obs(z, "frame", "cab"), features=["wall_hung"]) for z in "abc"]
    item = solve(raw, front)
    assert counts(item) == dict(carcass_side=2, carcass_top=1, carcass_bottom=1, carcass_back=1,
                                carcass_divider=2, cabinet_shelf=3, mounting_kit=1)
    assert next(p for p in item["parts"] if p["role"] == "carcass_back")["finished_area_m2"] == 2.52
    separate = doc(*(member(c, "case", w=600, d=380, h=1400, flags=["wall_hung"]) for c in "abc"))
    independent = counts(solve(separate))
    assert independent["carcass_back"] == independent["mounting_kit"] == 3


@pytest.mark.parametrize("version", ["labor13", "labor13.1", "labor13.2"])
def test_explicit_back_replaces_default_and_saved_labor13_uses_same_demand(version):
    raw = doc(member("cab", "case", w=1300, d=480, h=900), member("d", "door", "cab"),
              member("rear", "back", "cab", stock="back", w=1300, h=900),
              stocks=[stock(), stock("back", "plywood", 9)])
    item = solve(raw)
    assert counts(item)["carcass_back"] == 1 and dim(item, "carcass_back", "thickness") == 9
    rep, row = report(item)
    assert VERSION == "labor13.3"
    rep["estimation_version"] = version
    allowed = {x[1] for x in [*demand.BOARDS.values(), *demand.ACCESSORIES.values()]} | {"edge_banding"}
    restored = pricing.build_cb_material_facts(parts_report=rep, input_rows=[row],
        catalog_context=dict(company_id="company", families=allowed, catalogs={}))["one"]
    assert restored["net_demand"] == facts(item)["net_demand"]


@pytest.mark.parametrize("name", [*router.ROUTES, "standard:folding_screen"])
def test_standard_always_runs(name):
    assert len(router.ROUTES) == 14
    raw = doc(member("a", qty=3, w=500, h=1900, t=18), product=name)
    chosen = router.select(name, raw["members"])
    assert chosen["names"][0] == "standard"
    assert chosen["names"] == (["standard"] if name.startswith("standard") else ["standard", name])
    item = solve(raw)
    assert not item["blocks"] and counts(item) == {"panel": 3}
    f = facts(item)
    assert f["net_demand"][0]["area_m2"] == 2.85 and len(f["materials"]) == 1


@pytest.mark.parametrize("reverse", [True, False])
def test_supports_precede_sizes_and_continuous_shelf(reverse):
    rows = [member("case", "case", stock="body", w=1000, h=2100, d=550),
            member("sides", "side", "case", qty=2, plane="yz", t=22),
            member("door", "door", "case", qty=2), member("shelf", "shelf", "case", plane="xz")]
    item = solve(doc(*(rows[::-1] if reverse else rows), product="wardrobe", stocks=[stock(material="veneered_mdf")]))
    assert not counts(item)["carcass_divider"]
    assert dim(item, "cabinet_shelf", "length") == dim(item, "carcass_top", "length") == 956
    assert dim(item, "door_front", "length") == 500
    assert dim(item, "cabinet_shelf", "thickness") == 22 and dim(item, "carcass_back", "thickness") == 6
    assert not item["inventory_issues"]


def test_adjoining_bodies_do_not_merge_and_stated_quantities_are_local():
    item = solve(doc(member("shell", "case", w=1200, d=600, h=1900),
                     member("a", "door", "shell", flags=["handle"]), member("b", "door", "shell"),
                     member("q", "hinge", "a", qty=2), member("r", "hinge", "b", qty=0)),
                 [obs("a", "door", "shell"), obs("a", "door", "shell", view="v2")])
    assert counts(item)["door_front"] == 2 and counts(item)["hinge"] == 6
    assert counts(item)["handle"] == 1


def test_front_only_additions_and_fitting_scope():
    item = solve(doc(member("s", "case", w=900, h=2000, d=450)),
               [obs("d", "drawer", "s", qty=2), obs("t", "tray", "s"), obs("r", "rail", "s")])
    c = counts(item)
    assert (c["drawer_front"], c["drawer_slide"], c["pull_out_shelf_slide"], c["wardrobe_rail"]) == (2, 4, 2, 1)
    req = next(g for g in facts(item, 3)["materials"] if g["material_role"] == "drawer_slide")
    assert req["purchase_package_quantity"] == 2 and req["quantity"] == 12


def test_point_of_installation_and_optional_kit():
    item = solve(doc(member("s", "case", w=1200, d=500, h=1500, flags=["wall_hung"]),
                   member("a", "door", "s", qty=2, flags=["sliding"]),
                   member("b", "door", "s", flags=["lift_up"]), member("h", "handle", "b"),
                   member("e", "mount", "s"), member("d", "drawer", "s", flags=["purchased", "includes_slides"])))
    c = counts(item)
    assert (c["sliding_track"], c["hinge"], c["gas_lift"], c["mounting_kit"]) == (1, 2, 2, 1)
    assert c["drawer_kit"] == 1 and not c["drawer_slide"] and not c["drawer_box_side"]


L = [0, 0, 1000, 0, 1000, 300, 500, 300, 500, 1000, 0, 1000]


def test_path_survives_whole_order_and_physical_bill():
    raw = doc(member("s", form="outline", w=2000, h=1200, t=18),
            appearances=[dict(ref="s", view="v", contour="", box=[], points=L)])
    item = solve(raw)
    per = facts(item)
    assert per["net_demand"][0]["unit_area_m2"] == 1.56
    assert "finished_area_m2" not in per["parts"][0]
    view = demand.presentation(item, per, [], False)
    revised = demand.whole_order(view, 3, 3)
    assert revised["net_demand"][0]["area_m2"] == 4.68
    assert revised["net_demand"] == facts(item, 3)["net_demand"]
    assert per["parts"][0]["length_mm"] == 2000 and per["parts"][0]["width_mm"] == 1200


def test_layered_stock_has_different_cut_and_finished_counts():
    item = solve(doc(member("p", qty=2, l=780, b=600, t=40, flags=["layers:2"])))
    f = facts(item)
    assert f["parts"][0]["quantity"] == 4 and f["materials"][0]["specification"]["thickness_mm"] == 20
    assert f["net_demand"][0]["quantity"] == 2 and f["net_demand"][0]["thickness_mm"] == 40


def test_natural_stone_measure_and_rate():
    item = solve(doc(member("s", "shelf", w=1000, d=300, t=30, plane="xz"),
                   member("p", "slab", w=2000, d=400, profile=200, plane="xz", flags=["exposed_front"]),
                   stocks=[stock(material="marble")]))
    rep, row = report(item)
    assert {p["dimensions"]["thickness"]["mm"] for p in item["parts"]} == {30}
    plan = pricing.calculate_cb_materials(parts_report=rep, input_rows=[row], catalog_context=_area_catalog(),
                                      material_review_order=["one"], size_all_sheets=True)["material_plan"]
    line, = plan["lines"]
    assert line["purchase_kind"] == "area_direct"
    assert line["purchase_quantity"] == 1.5 and line["price_per_purchase_unit"] == 1800


def test_late_detections_inherit_planes_material_and_width_without_reclassifying_cuts():
    raw = doc(member("body", "case", w=1240, h=1900, d=470),
              member("panel", "panel", "body", w=420, h=380, d=720, plane="xy"),
              stocks=[stock(t=20), stock("face", "acrylic_one_sided")])
    front = [obs("panel", "shelf", "body"), obs("s", "shelf", "body", qty=2),
             obs("door", "door", "body")]
    before = deepcopy(front)
    item = solve(raw, front)
    assert front == before
    p = {r["element_id"]: r for r in item["parts"] if r["unit"] == "panel"}
    assert p["panel"]["geometry"]["width_mm"] == 380
    assert p["s"]["geometry"]["width_mm"] == 470 and p["s"]["geometry"]["length_mm"] == 1200
    assert p["door"]["stock"] == "acrylic_one_sided"
    assert p["door"]["geometry"]["width_mm"] == 1900
    assert not item["inventory_issues"]


def test_shared_divider_between_drawer_banks_and_explicit_joint():
    item = solve(doc(member("case", "case", w=1200, h=1200, d=500, t=20),
                   member("left", "stack", "case"), member("right", "stack", "case"),
                   member("a", "drawer", "left", qty=3), member("b", "drawer", "right", qty=3)))
    assert counts(item)["carcass_divider"] == 1 and counts(item)["drawer_front"] == 6
    assert dim(item, "drawer_box_end", "length") == 510
    assert dim(item, "drawer_front", "length") == 400
    assert dim(item, "drawer_front", "width") == 600
    d = doc(member("a", "door", w=380, h=1900), member("p", w=350, h=1900),
          member("stated", "hinge", "a", qty=2),
          links=[dict(ref="a", target="p", relation="hinged_to", qty=2)])
    assert counts(solve(d))["hinge"] == 2


def test_novel_product_hinged_panels_and_known_material_without_front():
    raw = doc(member("l", w=400, h=1900), member("r", w=400, h=1900), member("c", w=400, h=1900),
            member("left_hinges", "hinge", "l", qty=2), member("right_hinges", "hinge", "r", qty=2),
            links=[dict(ref=x, target="c", relation="hinged_to", qty=2) for x in ["l", "r"]])
    item = solve(raw)
    assert counts(item) == {"hinge": 4, "panel": 3}
    assert len(facts(item)["net_demand"]) == 5


def test_purchased_tray_includes_runners_and_keeps_its_own_purchase():
    raw = doc(member("s", "case", w=1200, h=1400, d=440), member("r", "rail", "s"),
            member("t", "tray", "s", qty=2, stock="kit", flags=["purchased", "includes_slides"]),
            stocks=[stock(), stock("kit", "hardware")])
    item = solve(raw)
    t = next(p for p in item["parts"] if p["role"] == "pull_out_shelf")
    assert t["includes"] == {"pull_out_shelf_slide": 2}
    assert not counts(item)["pull_out_shelf_slide"]
    assert item["assembly_counts"][t["owner_id"]]["pull_out_shelf_slide"] == 4
    f = facts(item)
    assert {g.get("identity_hint"): g["quantity"] for g in f["materials"]
            if g["family"] == "hardware_storage_system"} == {"Pull-out shelf kit": 2, "Wardrobe rail": 1}


def test_one_common_shell_across_selected_cards():
    from use_cases.labor13.members import common_bodies
    docs = {key: doc(member("c", "case", w=1000, d=400, h=1050),
                    member("d", "door", "c")) for key in ("one", "two")}
    packs = {k: dict(card=dict(quantity=1)) for k in docs}
    assert not common_bodies(packs, docs)
    docs["two"]["shared"] = [dict(ref="c", cards=["one"])]
    shared = common_bodies(packs, docs)
    a, b = [solve(d, oid=k, shared=shared[k]) for k, d in docs.items()]
    assert counts(a)["carcass_side"] == 2 and not counts(b)["carcass_side"]
    assert counts(a)["door_front"] == counts(b)["door_front"] == 1


def test_stone_stock_and_built_profile_are_independent():
    raw = doc(member("p", "slab", plane="xz", stock="p", w=1300, d=320, h=125, flags=["exposed_front"]),
            member("s", "shelf", plane="xz", stock="s", w=880, d=340),
            stocks=[stock("p", "stone", 125), stock("s", "stone", 30)])
    item = solve(raw)
    assert dim(item, "tabletop", "thickness") == 30
    assert dim(item, "stone_return", "width") == 125
    assert all(x["thickness_mm"] == 30 for x in facts(item)["net_demand"])


def test_shape_measures_blank_edges_fractional_stock_and_cutout():
    raw = doc(member("p", w=1250, h=800, t=0.5), member("void", "opening", "p", form="disk", dia=200),
            links=[dict(ref="p", relation="cutout", target="void", qty=1)])
    p, = solve(raw)["parts"]
    assert p["dimensions"]["thickness"]["mm"] == 0.5
    assert p["geometry"]["area_m2"] == pytest.approx(1 - math.pi*.01)
    assert p["geometry"]["edge_m"] == pytest.approx(4.1 + math.pi*.2)
    assert measure("ring", dict(r=500, ri=300), 0, 0)["area_m2"] == pytest.approx(.16*math.pi)
    assert measure("sector", dict(r=500, angle=90), 0, 0)["area_m2"] == pytest.approx(math.pi / 16)
    assert measure("arc", dict(r=500, angle=180), 0, 100)["length_mm"] == pytest.approx(math.pi*500)


def test_technical_errors_remain_distinct_from_local_gaps():
    raw = doc(member("p", l=1300), member("q", w=460, h=610))
    item = solve(raw)
    assert item["status"] == "gaps_found" and counts(item)["panel"] == 2
    assert facts(item)["net_demand"][1]["area_m2"] == .2806
    raw["sizes"][0]["mm"] = "1300"
    with pytest.raises(ValueError):
        requests.decode(raw, requests.DESCRIPTION)


@pytest.mark.parametrize("outcome", ["empty", "unavailable", "observed"])
def test_real_worker_to_renderers_without_previous_cycles(sample, tmp_path, monkeypatch, outcome):
    import pymupdf
    from use_cases import estimation_overlay_pdf as pdf, labor10
    from use_cases.labor9 import runtime92, scenario_router
    from use_cases.labor12 import runtime as old, inventory, demand as old_demand

    def forbidden(*args, **kwargs):
        pytest.fail("previous construction path was invoked")
    for mod, func in [(runtime92, "build_report"), (scenario_router, "select"), (labor10, "resolve_to_parts"),
                     (old, "build_report"), (inventory, "inventory"), (old_demand, "build_facts"),
                     (pricing, "build_cb_material_demand")]:
        monkeypatch.setattr(mod, func, forbidden)
    monkeypatch.setattr(compact_json.detection_version, "DETECTION_1120", True)
    _, _, blob, registry, _, _ = sample
    source = tmp_path / "drawing.pdf"
    source.write_bytes(blob)
    stages = []
    raw = doc(member("p", "worktop", form="outline", w=2000, h=1200),
            appearances=[dict(ref="p", view="v1", contour="", box=[], points=L)], product="kitchen")

    def invoke(stage, body, validate):
        stages.append(stage)
        wire, inverse = compact_json.prepare(body)
        assert inverse and body != wire
        if "understanding" in stage:
            assert "OTHER_LABEL" not in str(body)
            assert wire["output_config"]["format"]["schema"]["properties"]["views"]["items"]["type"] == "object"
            return validate(raw)
        assert router.ROUTES["kitchen"].cue in str(body)
        if outcome == "unavailable":
            raise pc.PartsCheckRequestError(stage, "deadline", usage_unavailable=True)
        return validate(dict(observations=[obs("p", "worktop", points=L)] if outcome == "observed" else []))

    result = runtime.build_report(pdf=source, registry=registry, inputs=[_input(registry)], company="company",
                                  run="run", user="user", event_id="event", invoke=invoke, output=tmp_path)
    assert stages == ["labor13_understanding:one", "labor13_front:one"]
    item = result["objects"]["one"]
    assert item["front_status"] == outcome
    assert result["source_inventory_verified"] == (outcome != "unavailable")
    assert facts(item, 2)["net_demand"][0]["area_m2"] == 3.12
    if outcome == "observed":
        result_data = json.loads((tmp_path / "result.json").read_bytes())
        views = json.loads((tmp_path / "geometry/estimation-offline-all-islands-evidence.json").read_bytes())["documents"]["document"]
        frames = {v["view_id"]: v for v in views}
        for marks in [pdf._block_marks, pdf._front_marks]:
            (_, polygons, _, approximate, _), = list(marks(result_data["objects"]["one"], frames))
            assert len(polygons[0]) == 6 and not approximate
        output = pdf.build_overlay_pdfs(blob, result_data, views, parts_report=result)
        layers = set()
        for oid, layer, data in output:
            layers.add(layer)
            with pymupdf.open(stream=data, filetype="pdf") as rendered:
                assert oid == "one" and any(page.get_drawings() for page in rendered)
        assert layers == {"front", "block"}


def test_controlled_wall_description_is_sufficient_for_the_three_stocks():
    raw = doc(member("shell", "case", stock="body", w=4000, d=360, h=1600, flags=["partitioned", "wall_hung"]),
            member("a", "zone", "shell", w=1000), member("b", "zone", "shell", w=2000),
            member("c", "zone", "shell", w=1000),
            *(member(str(i), "shelf", z, stock="stone", w=width, d=355, plane="xz")
              for i, (z, width) in enumerate([("a", 964)]*3 + [("b", 1964)] + [("c", 964)]*3)),
            member("lower", "slab", stock="stone", plane="xz", w=4000, d=360, profile=200,
                   flags=["exposed_front"]), product="tv_unit",
            stocks=[stock("body", "veneered_mdf", finish="oak"), stock("stone", "stone", 30)])
    item = solve(raw)
    assert len(item["parts"]) == 15 and counts(item)["carcass_divider"] == 2
    assert counts(item)["mounting_kit"] == 1
    assert next(p for p in item["parts"] if p["role"] == "carcass_back")["material_hint"] == "oak"
    f = facts(item)
    back, = [m for m in f["materials"] if m["material_role"] == "backing_sheet"]
    assert back["specification"]["surface"] == "veneer_one_sided"
    net = f["net_demand"]
    by_stock = Counter()
    for line in net:
        if line["unit"] == "panel":
            by_stock[(line["stock"], line["thickness_mm"])] += line["area_m2"]
    assert dict(by_stock) == pytest.approx({("veneered_mdf", 18): 5.13216, ("mdf", 6): 6.4, ("stone", 30): 4.99054})


def test_controlled_two_levels_and_local_return_keep_independent_axes():
    raw = doc(member("main", "case", w=1000, h=2815, d=600),
            member("top", "zone", "main", h=450), member("low", "zone", "main", h=2365),
            member("a", "door", "top", qty=2), member("b", "door", "low"), member("c", "door", "low"),
            member("recess", "opening", "b", h=150, flags=["recess"]),
            member("bar", "rail", "main"), member("interior", "shelf", "main", d=595, plane="xz"),
            member("ret", "case", w=600, d=360, h=2815, flags=["no_back"]),
            member("s", "shelf", "ret", qty=6, plane="xz", d=355, stock="oak"),
            member("skin", "fixed_panel", "ret", plane="yz", h=450),
            member("skin2", "fixed_panel", "ret", plane="yz", h=2365),
            stocks=[stock("body", "sandwich", 18), stock("face", "acrylic_one_sided"),
                    stock("oak", "veneered_mdf", finish="oak")], product="wardrobe")
    item = solve(raw)
    net = facts(item)["net_demand"]
    assert counts(item)["hinge"] == 12
    assert dim(item, "wardrobe_rail", "length") == 964
    assert [p["length_mm"] for p in net if p["role"] == "cabinet_shelf"] == [964, 564]
    assert sum(p["area_m2"] for p in net if p["stock"] == "acrylic_one_sided") == pytest.approx(3.7534)
    assert sum(p["area_m2"] for p in net if p["stock"] == "veneered_mdf") == pytest.approx(1.20132)


@pytest.mark.parametrize("thickness,price", [(0, 1500), (12, 1410), (13, 1410), (20, 1500), (25, 1800), (30, 1800)])
def test_reference_uses_net_shape_and_keeps_actual_thickness(thickness, price):
    item = solve(doc(member("s", "slab", w=2000, h=1200, form="outline", t=thickness),
                   appearances=[dict(ref="s", view="v", contour="", box=[], points=L)],
                   stocks=[stock(material="travertine")]))
    rep, row = report(item, 2)
    plan = pricing.calculate_cb_materials(parts_report=rep, input_rows=[row], catalog_context=_area_catalog())["material_plan"]
    line, = plan["lines"]
    assert line["purchase_quantity"] == 3.12 and line["price_per_purchase_unit"] == price
    assert plan["parts_check"]["one"]["net_demand"][0]["thickness_mm"] == (thickness or 20)


def test_lighting_runs_have_their_own_lengths_and_shared_driver():
    raw = doc(member("cab", "case", w=1000, h=1800, d=320),
            member("a", "led_strip", "cab", form="path", w=1000, h=1800),
            member("b", "led_strip", "cab", l=1000),
            appearances=[dict(ref="a", view="v", contour="", box=[], points=[0, 0, 1000, 0, 1000, 1000])])
    item = solve(raw)
    assert counts(item)["led_driver"] == 1
    f = facts(item, 2)
    assert [m["quantity"] for m in f["materials"] if m["material_role"] == "led_strip_run"] == [7.6]
    profile = next(m for m in f["materials"] if m["material_role"] == "led_profile_kit")
    assert profile["linear_cuts"] == [dict(length_mm=x, quantity=2) for x in (800, 1000, 2000)]
    view = demand.presentation(item, f, [], False)
    assert demand.whole_order(view, 3, 1.5)["net_demand"] == facts(item, 3)["net_demand"]


def test_material_edit_never_reassigns_the_other_physical_supply():
    item = solve(doc(member("leaf", "door", w=500, h=1900), member("skin", "fixed_panel", w=250, h=1900)))
    rep, row = report(item)
    groups = facts(item)["front_panel_groups"]
    assert len(groups) == 1 and groups[0]["mixed"]
    catalog = dict(company_id="company", families={m[1] for m in demand.BOARDS.values()}|{"hardware_hinge"})
    edited = demand.build_facts(rep, [row], catalog, panel_choices={"one": {groups[0]["id"]: "plywood"}})["one"]
    for line in edited["net_demand"]:
        req, = [g for g in edited["materials"] if g["requirement_id"] == line["requirement_id"]]
        assert line["part_id"] in {s["part_id"] for s in req["part_sources"]}
    assert [x["stock"] for x in edited["net_demand"] if x["unit"] == "panel"] == ["plywood", "mdf"]
    assert all(p["stock"] != "plywood" for p in item["parts"])


def test_rotated_and_repeated_views_keep_one_block_and_its_native_contour(tmp_path):
    from use_cases.labor13 import overlays
    frames = {key: dict(frame=(0, 0, 600, 300), source_size=(600, 300), page=1, rotate=angle)
            for key, angle in [("v1", 0), ("v2", 90)]}
    native = [[x, y] for x, y in zip(L[::2], L[1::2])]
    marks = [dict(ref="p", view=v, box=[], points=[], contour="P") for v in frames]
    pack = dict(card=dict(object_id="one", object_name="Unit"), frames=frames, evidence={"readings": []},
              media=[dict(view=v, front=dict(outlines={"P": native})) for v in frames])
    observations = [obs("p", "worktop", view=v, contour="P") for v in frames]
    item = solve(doc(member("p", "worktop", form="outline", w=2000, h=1200), appearances=marks),
               observations, pack=pack)
    item["front_observations"] = observations
    overlays.write(tmp_path, {"one": pack}, {"one": item})
    result = json.loads((tmp_path / "result.json").read_bytes())["objects"]["one"]
    block, = result["planner"]["blocks"]
    a, = block["envelopes"]["v1"]["polygons_px"]
    b, = block["envelopes"]["v2"]["polygons_px"]
    assert len(a) == len(b) == 6
    assert a[0] == [0, 0] and b[0] == [0, 550] and b[1] == [0, 0]
    assert len(result["front"]["faces"]) == 2


@pytest.mark.parametrize("known", [True, False])
def test_tier_spans_retain_quantity_even_without_a_shared_face_path(known):
    rows = [member("total", "assembly", w=1600, h=2200, d=500),
          member("left", "case", "total", w=1200), member("right", "case", "total", w=400),
          member("upper", "zone", "left", h=400), member("lower", "zone", "left", h=1800)]
    marks = []
    for i, (x1, x2) in enumerate([(0, 375), (375, 750), (750, 1000)]):
        rows.append(member(str(i), "door", "upper"))
        marks.append(dict(ref=str(i), view="v", points=[x1, 0, x2, 0, x2, 250, x1, 250], box=[], contour=""))
    pack = dict(card=dict(object_id="one"), media=[dict(view="v", front=dict(size=(100, 100)))], evidence={"readings": []})
    item = solve(doc(*rows, appearances=marks if known else []), pack=pack)
    widths = [p["geometry"]["length_mm"] for p in item["parts"] if p["role"] == "door_front"]
    assert widths == ([600, 600, 400] if known else [400, 400, 400])
    assert counts(item)["hinge"] == 6


def test_two_levels_use_the_same_linked_widths_and_keep_a_local_recess():
    rows = [member("a", "case", w=1200, h=2000, d=500), member("b", "case", w=400, h=2000, d=500)]
    marks = [obs("a", "frame", box=[0, 0, 750, 1000]), obs("b", "frame", box=[750, 0, 1000, 1000])]
    for i, (left, right) in enumerate([(0, 375), (375, 750), (750, 1000)]):
        rows.extend([member(f"u{i}", "door", "a", **({"h": 400} if i == 0 else {})),
                     member(f"l{i}", "door", "a", **({"h": 1450} if i == 0 else {}))])
        marks.extend([obs(f"u{i}", "door", "a", box=[left, 0, right, 200]),
                      obs(f"l{i}", "door", "a", box=[left, 200, right, 925 if i == 0 else 1000])])
    pack = dict(card=dict(object_id="one"), media=[dict(view="v1", front=dict(size=(800, 1000)))],
                evidence={"readings": []})
    raw = doc(*rows, links=[dict(ref="b", relation="right_support", target="a", qty=1)])
    item = solve(raw, marks, pack=pack)
    sizes = {p["element_id"]: (p["geometry"]["length_mm"], p["geometry"]["width_mm"])
             for p in item["parts"] if p["role"] == "door_front"}
    assert sizes == {"u0": (600, 400), "u1": (600, 400), "u2": (400, 400),
                     "l0": (600, 1450), "l1": (600, 1600), "l2": (400, 1600)}
    assert counts(item)["carcass_back"] == 2


def test_independent_face_rows_honor_explicit_width_and_grouped_quantity():
    raw = doc(member("body", "case", w=1400, d=500, h=1800),
              member("a", "door", "body", w=500, h=300), member("b", "door", "body"),
              member("pair", "door", "body", qty=2))
    item = solve(raw, [obs("a", "door", box=[0, 0, 355, 170]), obs("b", "door", box=[355, 0, 1000, 170]),
                       obs("pair", "door", qty=2, box=[0, 170, 1000, 1000])])
    assert [(p["quantity"], p["geometry"]["length_mm"], p["geometry"]["width_mm"]) for p in item["parts"]
            if p["role"] == "door_front"] == [(1, 500, 300), (1, 900, 300), (2, 700, 1500)]


def test_one_unmeasured_level_cannot_divide_the_width_of_stacked_contents():
    item = solve(doc(member("box", "case", w=936, h=2400, d=500),
                     member("upper", "zone", "box", h=300), member("mid", "zone", "box", h=1500),
                     member("lower", "zone", "box"), member("p", "shelf", "upper", plane="xz"),
                     member("r", "rail", "mid"), member("t", "tray", "lower", plane="xz")))
    for role in ("cabinet_shelf", "wardrobe_rail"):
        assert dim(item, role, "length") == 900
    assert dim(item, "pull_out_shelf", "length") == 900 - 26  # Runner clearance.


def test_stock_locally_inherits_then_uses_the_product_before_a_default():
    raw = doc(member("a", "assembly", w=2200, h=1900, d=550),
            member("one", "case", "a", w=1000), member("two", "case", "a", w=1200),
            member("left", "side", "one", qty=2, t=18, plane="yz"),
            member("right", "side", "two", qty=2, t=22, plane="yz"),
            member("s1", "shelf", "one", plane="xz"), member("s2", "shelf", "two", plane="xz"))
    item = solve(raw)
    assert [(p["geometry"]["length_mm"], p["dimensions"]["thickness"]["mm"])
            for p in item["parts"] if p["role"] == "cabinet_shelf"] == [(964, 18), (1156, 22)]


def test_review_reference_is_context_with_its_numbers_without_reopening_other_items(sample, tmp_path):
    from use_cases.estimation_source_evidence import prepare
    _, _, blob, reg, _, _ = sample
    pdf = tmp_path / "original.pdf"
    pdf.write_bytes(blob)
    row = _input(reg)
    box = dict(top_left_x=30, top_left_y=50, bottom_right_x=135, bottom_right_y=87)
    reg["views"].append(dict(visual_group_id="plan", role="reference", object_id="one",
                             page_number=1, bbox=box))
    reg["views"].append(dict(visual_group_id="other-plan", role="reference", object_id="other",
                             page_number=1, bbox=reg["views"][1]["bbox"]))
    row["input_payload"]["evidence"]["sheet_annotations"] = [
        dict(page_number=1, source_facts=[dict(bbox=box, text="1287"), dict(bbox=box, text="x@example.com")]),
        dict(page_number=1, administrative=True, source_facts=[dict(text="PRIVATE")])]
    pack = prepare(pdf, reg, [row], "company", "run")["one"]
    assert list(pack["frames"]) == ["v1"] and list(pack["contexts"]) == [1]
    assert [(v, pg) for v, pg, _ in pack["references"]] == [("plan", 1)]
    request = requests.request(pack)
    payload = json.loads(request["messages"][0]["content"][0]["text"])
    assert payload["views"] == [["plan", 1], ["v1", 1]]
    assert "1287" in str(request) and "assigned reference" in str(request)
    assert all(x not in str(request) for x in ["PRIVATE", "OTHER_LABEL", "x@example.com", "other-plan"])
    with Image.open(BytesIO(base64.b64decode(pack["contexts"][1][1]))) as image:
        # The selected drawing remains visible. The neighbouring product is masked.
        assert image.crop((0, 0, image.width // 2, image.height)).getextrema()[0][0] < 255
        assert image.crop((image.width // 2, 0, image.width, image.height)).getextrema()[0][0] == 255
    front = requests.request(pack, description=doc(), route=router.select("standard", []))
    assert "assigned reference" not in str(front) and "sheet_annotations" not in str(front)


@pytest.mark.parametrize("width", [1200, 1500, 2400])
@pytest.mark.parametrize("thickness", [16, 18, 22])
@pytest.mark.parametrize("bays", [2, 3, 4])
def test_interior_run_retains_supports_once(width, thickness, bays):
    def span(wrapped):
        nodes = [member("case", "case", w=width, h=1500, d=400),
                 member("mid", "divider", "case", qty=bays-1, plane="yz")]
        if wrapped:
            nodes.append(member("row", "run", "case"))
        for i in range(bays):
            nodes.append(member(f"bay{i}", "zone", "row" if wrapped else "case"))
            nodes.append(member(f"s{i}", "shelf", f"bay{i}", plane="xz"))
        item = solve(doc(*nodes, stocks=[stock(t=thickness)]))
        assert counts(item)["carcass_divider"] == bays-1
        return [p["dimensions"]["length"]["mm"] for p in item["parts"] if p["role"] == "cabinet_shelf"]
    expected = [(width - (bays + 1)*thickness) / bays] * bays
    assert span(False) == pytest.approx(expected)
    assert span(True) == pytest.approx(expected)


def test_opening_counts_lining_without_charging_for_the_void():
    item = solve(doc(member("cut", "opening", qty=2, w=790, h=2020, d=460),
                     member("edge", "panel", "cut", qty=2, plane="yz")))
    assert item["element_links"]["cut"]["status"] == "void"
    assert counts(item) == {"panel": 4}
    assert [dim(item, "panel", x) for x in ["length", "width"]] == [460, 2020]


@pytest.mark.parametrize("qty", [0, 1, 2, 8])
@pytest.mark.parametrize("kind", ["panel", "door"])
def test_joint_quantity_never_means_hinges_per_leaf(kind, qty):
    link = dict(ref="leaf", target="side", relation="hinged_to", qty=qty)
    item = solve(doc(member("leaf", kind, qty=2, w=400, h=1900),
                     member("side", w=400, h=1900), links=[link]))
    assert counts(item)["hinge"] == 8
    assert item["assembly_counts"]["unit"]["hinge"] == 8


@pytest.mark.parametrize("specified,expected", [(0, 4), (2, 2)])
def test_explicit_hinge_member_controls_quantity_only_if_specified(specified, expected):
    item = solve(doc(member("door", "door", w=440, h=1900),
                     member("h", "hinge", "door", qty=specified)))
    assert counts(item)["hinge"] == expected
    assert item["assembly_counts"]["unit"]["hinge"] == expected


def test_unlisted_fittings_retain_separate_identities_in_demand():
    item = solve(doc(member("shelf_bracket", "fitting", qty=4), member("drawer_lock", "fitting", qty=2)))
    rep, row = report(item)
    result = demand.demand(item, row, {"hardware_furniture_system"}, {})
    assert {(m["source_name"], m["identity_hint"], m["quantity"]) for m in result["materials"]} == {
        ("shelf bracket", "shelf bracket", 4), ("drawer lock", "drawer lock", 2)}


def test_single_face_belongs_to_its_own_body_even_in_a_shared_elevation():
    raw = doc(member("whole", "assembly", w=1800, h=2000, d=500),
              member("left", "case", "whole", w=1200),
              member("right", "case", "whole", w=600),
              member("end", "fixed_panel", "right"))
    pack = dict(card={"object_id": "one"}, media=[dict(view="v1", front=dict(size=(1800, 2000)))],
                evidence={"readings": []})
    item = solve(raw, [obs("end", "fixed_panel", "right", box=[0, 0, 1000, 1000])], pack=pack)
    assert dim(item, "fixed_panel", "length") == 600
