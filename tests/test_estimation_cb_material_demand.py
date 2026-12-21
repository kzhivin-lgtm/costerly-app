from decimal import Decimal

import pandas as pd
import pytest

from use_cases.estimation_cb_material_demand import build_cb_material_demand, calculate_cb_materials
from tests.test_finished_glass_pricing import glass_catalog


def _input(quantity=1):
    return {"input_id": "input-1", "input_payload": {
        "run_id": "run-1", "company_id": "company-1",
        "object": {"object_id": "object-1", "quantity": quantity},
    }}


def _part(role, **fields):
    return {"role": role, "owner_id": "B01", "quantity": 2,
            "dimensions": {key: {"mm": value, "refs": ["view-1:D01"]}
                           for key, value in (("length", 780), ("width", 600), ("thickness", 17))},
            **fields}


def _build(rows, families, *, quantity=1, issues=(), name=None, requirements=()):
    source = _input(quantity)
    if name:
        source["input_payload"]["object"]["object_name"] = name
    return build_cb_material_demand(
        parts_report={"stage": "Parts Check", "run_id": "run-1",
                      "objects": {"object-1": {"parts": rows, "inventory_issues": list(issues),
                                               "source_requirements": list(requirements)}}},
        input_row=source, allowed_material_families=families,
    )


def _finish(quote, *, scope="all_matching_parts", citation="F01"):
    return {"id": citation, "source_ref": citation, "scope": scope, "kind": "finish",
            "polarity": "required", "quote": quote, "value": quote}


def test_measured_panel_keeps_its_specified_stock_when_opening_is_unknown():
    finish=_finish("Acrylic finish for fronts")
    finish["roles"]=["door_front","unresolved_front"]
    face=_part("unresolved_front",quantity=1,field_id="f",instance_ref="a:f",
               manufacturing_requirements=[finish])
    facts=_build([face],{"mdf_hdf","plywood"},requirements=[finish])
    selected=[m for m in facts["materials"] if m["specification"].get("surface")=="acrylic_one_sided"]
    assert len(selected)==1
    assert [p["role"] for p in selected[0]["part_sources"]]==["unresolved_front"]


def test_unsized_plinth_stays_in_review_without_a_sheet_purchase():
    plinth = _part("plinth_kit", quantity=1, unit="set", owner_id="base")
    for axis in ("length", "width"):
        plinth["dimensions"][axis]["mm"] = None
    shelf = _part("fixed_open_shelf", quantity=1, shelf_mounting="casework")
    facts = _build([plinth, shelf], {"plywood"})

    material, = facts["materials"]
    assert [source["role"] for source in material["part_sources"]] == ["fixed_open_shelf"]
    assert facts["review_items"][0]["role"] == "plinth_kit"
    assert facts["review_items"][0]["missing_dimensions"] == ["length", "width"]


def test_exterior_acrylic_follows_exposure_and_local_exceptions_without_changing_part_roles():
    general = _finish("Cabinetry finish: light acrylic")
    other_finish = _finish("Walnut veneer on this fixed panel", scope="located_feature", citation="F02")
    plinth_finish = {**_finish("Black plinth", citation="F03"), "roles": ["plinth_front"]}
    rows = [
        _part("door_front", quantity=1),
        _part("fixed_panel", quantity=1, instance_ref="view-1:C11",
              visual_stock={"surface": "wood_grain", "refs": ["view-1"]}),
        _part("fixed_panel", quantity=1),
        _part("plinth_visible_run", quantity=1, visual_stock={"surface": "wood_grain", "refs": ["view-1"]}),
        _part("plinth_front", quantity=1, manufacturing_requirements=[plinth_finish]),
        _part("plinth_return", quantity=2, manufacturing_requirements=[general]),
        _part("carcass_side", quantity=2, manufacturing_requirements=[general]),
        _part("carcass_side", quantity=1, finish_surfaces=[{"finish": "plain"}]),
        _part("fixed_panel", quantity=1, manufacturing_requirements=[other_finish],
              visual_stock={"surface": "wood_grain", "refs": ["view-2"]}),
        _part("cabinet_shelf", quantity=1),
    ]
    facts = _build(rows, {"mdf_hdf", "plywood"}, requirements=[general])
    finished = [material for material in facts["materials"]
                if material["specification"].get("surface") == "acrylic_one_sided"]
    roles = sorted(source["role"] for material in finished for source in material["part_sources"])
    assert roles == ["carcass_side", "door_front", "fixed_panel"]
    assert len({material["finish_group"] for material in finished}) == 1
    assert all(source["exterior_finish"]["requirement_id"] == "F01"
               for material in finished for source in material["part_sources"])
    assert not any(p.get("exterior_surface") for m in facts["materials"] for p in m["part_sources"]
                   if p["role"] == "fixed_panel" and not p.get("instance_ref"))
    assert any(m["specification"].get("surface") == "veneer_two_sided" for m in facts["materials"])
    plinth = [m for m in facts["materials"] if any(p["role"].startswith("plinth_") for p in m["part_sources"])]
    assert plinth and all(m["specification"].get("surface") == "laminated_two_sided" for m in plinth)


def test_one_exposed_carcass_side_assigns_the_same_stock_to_the_grouped_pair():
    general = _finish("Cabinetry finish: light acrylic")
    pair = _part("carcass_side", finish_surfaces=[
        {"finish": "plain", "contour_ref": "view-1:C09"},
        {"finish": "plain", "contour_ref": "another-view:C99"},
    ])
    pair["dimensions"]["width"]["refs"] = ["view-1:C09"]
    facts = _build([pair], {"mdf_hdf", "plywood"}, requirements=[general])
    part, = facts["parts"]
    assert (part["part_id"], part["quantity"]) == ("B01:carcass_side:001", 2)
    material, = facts["materials"]
    assert (material["family"], material["specification"]["surface"]) == ("mdf_hdf", "acrylic_one_sided")


def test_general_acrylic_finish_cannot_spread_to_carcass_interior():
    finish = {**_finish("גימור הארון אקרילי"), "roles": ["door_front", "carcass_side", "carcass_top", "carcass_bottom"]}
    rows = [_part("door_front", quantity=1), _part("carcass_side", manufacturing_requirements=[finish])]
    rows += [_part(role, quantity=1, manufacturing_requirements=[finish], finish_surfaces=[{"finish": "plain"}])
             for role in ("carcass_top", "carcass_bottom", "carcass_divider", "cabinet_shelf")]
    facts = _build(rows, {"mdf_hdf", "plywood"}, requirements=[finish])
    material_by_role = {p["role"]: m["family"] for m in facts["materials"] for p in m["part_sources"]}
    assert material_by_role == {
        "door_front": "mdf_hdf", "carcass_side": "mdf_hdf", "carcass_top": "plywood",
        "carcass_bottom": "plywood", "carcass_divider": "plywood", "cabinet_shelf": "plywood",
    }


def test_side_pair_finish_does_not_spread_to_an_enclosed_neighbour():
    general = _finish("Cabinetry finish: light acrylic")
    rows = [
        _part("carcass_side", quantity=1, finish_surfaces=[{"finish": "plain"}]),
        _part("carcass_side", quantity=1),
        _part("carcass_side", quantity=2, owner_id="B02"),
    ]
    facts = _build(rows, {"mdf_hdf", "plywood"}, requirements=[general])
    assert {material["family"]: [(p["scope_id"], p["quantity"]) for p in material["part_sources"]]
            for material in facts["materials"]} == {
        "mdf_hdf": [("B01", 1), ("B01", 1)], "plywood": [("B02", 2)],
    }


def test_exposed_side_pair_respects_a_different_finish_on_its_other_side():
    general = _finish("Cabinetry finish: light acrylic")
    other = _finish("Oak veneer on the other side", scope="located_feature", citation="F02")
    rows = [
        _part("carcass_side", quantity=1, finish_surfaces=[{"finish": "plain"}]),
        _part("carcass_side", quantity=1, manufacturing_requirements=[other],
              visual_stock={"surface": "wood_grain", "refs": ["view-2"]}),
    ]
    facts = _build(rows, {"mdf_hdf", "plywood"}, requirements=[general])
    assert [material["specification"]["surface"] for material in facts["materials"]] == [
        "acrylic_one_sided", "veneer_two_sided",
    ]
    assert all(p["exterior_surface"] for material in facts["materials"] for p in material["part_sources"])


def test_named_mdf_double_acrylic_uses_two_sided_stock_and_explicit_plywood_keeps_its_base():
    finish = _finish("Double-sided acrylic", scope="located_feature")
    acrylic = _part("door_front", manufacturing_requirements=[finish])
    plywood = _part("fixed_panel", manufacturing_requirements=[finish], material_note={
        "basis": "ocr_material_note", "source_text": "Plywood 17 mm", "refs": ["view-1:M1"],
    })
    facts = _build([acrylic, plywood], {"mdf_hdf", "plywood"})
    assert [(m["family"], m["specification"].get("surface")) for m in facts["materials"]] == [
        ("mdf_hdf", "acrylic_two_sided"), ("plywood", "acrylic_faced"),
    ]


def test_acrylic_paint_does_not_select_prefinished_acrylic_sheet():
    finish = _finish("Cabinetry finish: acrylic paint")
    facts = _build([_part("door_front")], {"mdf_hdf", "plywood"}, requirements=[finish])
    assert not any("acrylic" in m["specification"].get("surface", "") for m in facts["materials"])


@pytest.mark.parametrize("families", [{"plywood", "hardware_mounting_part"}, {"plywood"}])
def test_wall_and_legacy_shelf_kits_preserve_quantity_but_casework_never_gets_wall_mounts(families):
    missing_depth = _part("fixed_open_shelf", quantity=2, shelf_mounting="wall", owner_id="wall-1")
    missing_depth["dimensions"]["width"] = {"mm": None, "basis": "unresolved"}
    rows = [missing_depth, _part("fixed_open_shelf", quantity=1, shelf_mounting="wall", owner_id="wall-2"),
            _part("fixed_open_shelf", quantity=4, shelf_mounting="casework", owner_id="casework"),
            _part("fixed_open_shelf", quantity=1, shelf_mounting="unknown", owner_id="untyped",
                  source_component_binding={"id": "untyped"}),
            _part("fixed_open_shelf", quantity=1, owner_id="no-mounting-field"),
            _part("cabinet_shelf", quantity=2, owner_id="internal")]
    facts = _build(rows, families, quantity=2)
    kit, = (m for m in facts["materials"] if m.get("material_role") == "wall_mounting_kit")
    assert (kit["unit"], kit["quantity"]) == ("set", 10)
    assert [p["owner_id"] for p in kit["part_sources"]] == [
        "wall-1", "wall-2", "untyped", "no-mounting-field",
    ]


def test_one_wall_mounting_item_counts_each_hanging_block_and_shelf_once():
    from tools.probe_estimation_v8_3 import bind_wall_hung_casework
    from use_cases.estimation_cb_parts_coverage import audit_cb_parts_coverage

    def block(key, box, basis="visible_front_band"):
        return {"id": key, "basis": basis, "appearances": [{"view_id": "v", "bbox": box}]}

    plan = {"blocks": [block("left", [0, 0, 400, 300]), block("right", [400, 0, 800, 300]),
                       block("floor", [0, 620, 800, 980]), block("supported", [800, 0, 950, 300]),
                       block("mirror", [100, 0, 500, 300], "mirror_upright")],
            "object_parts": [{"id": "base", "role": "plinth", "attached_block_ids": ["supported"]}]}
    views = {"v": {"width": 1000, "height": 1000, "object_id": "object-1"}}
    upper = {"view_id": "v", "bbox_crop_1000": [0, 0, 950, 310], "evidence": "Clear space above counter"}
    bind_wall_hung_casework(plan, views, "foreign", [upper])
    bind_wall_hung_casework(plan, views, "object-1", [{**upper, "evidence": ""},
        {**upper, "view_id": "unknown"}, {**upper, "bbox_crop_1000": [0, 0, 1000, 1000]}])
    assert not any(b.get("wall_mount") for b in plan["blocks"])
    bind_wall_hung_casework(plan, views, "object-1", [upper, upper])
    assert [b["id"] for b in plan["blocks"] if b.get("wall_mount")] == ["left", "right"]
    plan["blocks"][1]["quantity"] = 2
    analyze = {"source_audit_sha256": "test", "objects": {"object-1": {
        "front": {"faces": []}, "planner": plan}}}
    parts = {"source_audit_sha256": "test", "objects": {"object-1": {"blocks": [], "shared_parts": []}}}
    report = audit_cb_parts_coverage(analyze, parts)
    report.update(stage="Parts Check", run_id="run-1")
    report["objects"]["object-1"]["parts"] = [
        _part("drawer_front", owner_id="left", quantity=6),
        _part("door_front", owner_id="right", quantity=2),
        _part("fixed_open_shelf", owner_id="shelf", shelf_mounting="wall", quantity=1)]
    facts = build_cb_material_demand(parts_report=report, input_row=_input(2),
                                    allowed_material_families={"plywood", "hardware_mounting_part"})
    kits = {m["material_role"]: m for m in facts["materials"] if m["family"] == "hardware_mounting_part"}
    assert set(kits) == {"wall_mounting_kit"}
    kit = kits["wall_mounting_kit"]
    assert (kit["source_name"], kit["quantity"], kit["unit"]) == ("Wall mounting kit", 8, "set")
    assert [p["owner_id"] for p in kit["part_sources"]] == ["left", "right", "shelf"]


def test_wall_mount_on_labelled_drawers_uses_its_own_view_and_preserves_catalog_identity():
    from tools.probe_estimation_v8_3 import bind_wall_hung_casework
    from use_cases.material_normalization import material_catalog_display_label

    views = {"v": {"object_id": "o", "width": 500, "height": 500, "candidates": [
        {"id": "x", "bbox": [0, 0, 250, 200]}, {"id": "y", "bbox": [250, 0, 500, 200]}]}}
    bank = {"basis": "source_labelled_drawer_bank", "id": "B01", "appearances": {"v": ["x", "y"]}}
    bind_wall_hung_casework({"blocks": [bank]}, views, "o", [
        {"view_id": "v", "bbox_crop_1000": [0, 0, 1000, 400], "evidence": "Suspended unit"}])
    assert bank["wall_mount"]["view_id"] == "v"
    assert material_catalog_display_label("Floating shelf mounting kit") == "Wall mounting kit"


def test_finished_glass_parts_price_one_set_and_keep_breakdown_for_quantity_edits():
    from use_cases.estimation import _element_groups, _material_rows_from_plan
    from use_cases.material_engine_adapter import replan_material_norm_snapshot

    rows = [
        _part("glass_box_bottom", quantity=1, block_id="B01", material_hint="tempered glass", dimensions={
            "length": {"mm": 544}, "width": {"mm": 300}, "thickness": {"mm": 4},
        }),
        _part("glass_box_end_wall", quantity=2, block_id="B01", material_hint="tempered glass", dimensions={
            "length": {"mm": 292}, "width": {"mm": 111}, "thickness": {"mm": 4},
        }),
    ]
    plan = calculate_cb_materials(
        parts_report={"stage": "Parts Check", "run_id": "run-1", "objects": {"object-1": {"parts": rows}}},
        input_rows=[_input()], catalog_context={"company_id": "company-1", "families": ["glass"], "catalogs": glass_catalog()},
    )["material_plan"]
    line, = plan["lines"]
    assert line["total_cost"] == 45.60
    assert plan["object_material_costs"][0]["cost_ex_vat"] == 45.60
    material, = _material_rows_from_plan(plan, object_id="object-1")
    assert material["item"] == "Tempered glass set · 4 mm"
    assert (material["required_material_value"], material["purchase_unit"], material["unit_price_display"]) == (3, "set", "Variable")
    elements, = [entry for entry in _element_groups(plan["parts_check"]["object-1"]) if entry.get("priced")]
    assert [(row["label"], row["size"], row["total"]) for row in elements["rows"]] == [
        ("Glass lid", "544 × 300 mm", 32.64), ("End glass wall", "292 × 111 mm", 12.96),
    ]
    repriced, _ = replan_material_norm_snapshot(
        plan, {}, {"object-1": 2}, {}, changed_keys={line["selection_key"]}, quantity_ratios={"object-1": Decimal(2)},
    )
    material, = _material_rows_from_plan(repriced, object_id="object-1")
    assert material["item"] == "Tempered glass set · 4 mm"
    assert (material["required_material_value"], material["purchase_quantity_value"], material["total"]) == (6, 2, 91.20)


def test_unquotable_glass_set_does_not_fall_back_to_a_square_metre_price():
    row = _part("glass_box_end_wall", material_hint="tempered glass")
    plan = calculate_cb_materials(
        parts_report={"stage": "Parts Check", "run_id": "run-1", "objects": {"object-1": {"parts": [row]}}},
        input_rows=[_input()], catalog_context={"company_id": "company-1", "families": ["glass"], "catalogs": glass_catalog()},
    )["material_plan"]
    assert plan["lines"] == []
    assert plan["parts_check"]["object-1"]["unpriced_requirements"] == ["cb-finished-glass-set"]
    assert "finished_glass_quote_required" in plan["reason_codes"]


def test_finished_mirrors_price_each_piece_and_keep_special_shapes_for_quote():
    from use_cases.estimation import _element_groups, _object_detail_material_rows
    from use_cases.material_engine_adapter import replan_material_norm_snapshot

    standard = _part("mirror_glass", quantity=1, block_id="B01", dimensions={
        "length": {"mm": 860}, "width": {"mm": 450}, "thickness": {"mm": None},
    })
    special = {**standard, "shape": "oval", "block_id": "B02"}
    missing_size = {**standard, "dimensions": {**standard["dimensions"], "width": {"mm": None}}}
    result = calculate_cb_materials(
        parts_report={"stage": "Parts Check", "run_id": "run-1",
                      "objects": {"object-1": {"parts": [standard, special, missing_size]}}},
        input_rows=[_input()], catalog_context={"company_id": "company-1", "families": ["mirror"], "catalogs": glass_catalog()},
    )
    plan = result["material_plan"]
    line, = plan["lines"]
    assert line["total_cost"] == 116.10
    priced, = plan["object_material_costs"]
    assert priced["cost_ex_vat"] == 116.10
    assert "finished_mirror_quote_required" in plan["reason_codes"]
    groups = _element_groups(plan["parts_check"]["object-1"])
    details, = [group for group in groups if group.get("priced")]
    assert len(details["rows"]) == 3
    assert [(r["unit_price"], r["thickness_estimated"]) for r in details["rows"]] == [
        (None, True), (None, True), (116.10, True),
    ]
    repriced, _ = replan_material_norm_snapshot(
        plan, {}, {"object-1": 2}, {}, changed_keys={line["selection_key"]}, quantity_ratios={"object-1": Decimal(2)},
    )
    repriced["object_quantities"] = {"object-1": 2}
    priced, quote = _object_detail_material_rows(repriced, pd.DataFrame(), "object-1")
    assert (priced["required_material_value"], priced["total"], priced["price_source"]) == (2, 232.20, "I")
    assert (quote["required_material_value"], quote["total"]) == (4, None)


def test_complete_matching_supplier_tariff_takes_priority_for_finished_mirror():
    from use_cases.estimation_mirror_parts import finished_mirror_part

    offer = {"status": "candidate", "source_currency": "ILS", "vat_mode": "included", "delivery_included": False,
             "included_services": ["cut_to_size", "flat_edge_polishing"], "supplier_name": "Test glazier",
             "conversion_basis": {"pricing_basis": "per_finished_piece_using_its_area", "thickness_mm": 4,
                                  "shape": "rectangle", "grade": "silver", "installation_included": False,
                                  "dimensions_mm": [[200, 2000], [100, 1100]], "base_gross_rate_ils_m2": 385,
                                  "min_gross_ils_per_piece": 220, "vat_percent": 18}}
    mirror = {"quantity": 2, "material_hint": "mirror glass"}
    dims = {"length": {"mm": 450}, "width": {"mm": 860}, "thickness": {"mm": 4}}
    part = finished_mirror_part(mirror, dims, multiplier=1, offers=[offer])
    assert (part["supplier"], part["unit_price"], part["total"]) == ("Test glazier", 186.44, 372.88)
    cut_only = {**offer, "included_services": ["cut_to_size"]}
    part = finished_mirror_part(mirror, dims, multiplier=1, offers=[cut_only])
    assert (part["authority"], part["unit_price"]) == (None, None)
    assert finished_mirror_part(mirror, {**dims, "thickness": {"mm": 5}}, multiplier=1, offers=[offer])["unit_price"] is None


def test_rebuilding_materials_retires_old_generated_lines_without_replacing_the_object(monkeypatch):
    from use_cases import estimation_runtime as runtime

    actions = []
    monkeypatch.setattr(runtime, "upsert_rfq_estimate_lines", lambda _, **data: actions.append(data))
    monkeypatch.setattr(runtime, "delete_stale_parts_check_material_lines", lambda _, **data: actions.append(data))
    facts = _build([_part("glass_box_lid", material_hint="tempered glass")], {"glass"})
    runtime._publish_material_demand_lines(
        object(), estimate_id="estimate-1", facts_by_object={"object-1": facts}, replace_object_lines=False,
    )
    line, = actions[0]["lines"]
    assert (line["source"], line["unit"], line["sort_order"]) == ("parts_check", "set", 10)
    assert actions[1] == {"estimate_id": "estimate-1", "object_id": "object-1", "last_sort_order": 10}


def test_cabinet_backs_and_drawer_bottoms_use_stock_coated_plywood_without_overriding_a_note():
    back = _part("carcass_back")
    bottom = _part("drawer_box_bottom")
    specified = _part("carcass_back", material_note={
        "basis": "ocr_material_note", "source_text": "ХДФ 6 мм", "refs": ["view-1:M01"],
    })
    for row in (back, bottom, specified):
        row["dimensions"]["thickness"] = {"mm": 6, "basis": "construction_assumption", "refs": []}
    result = _build([back, bottom, specified], {"plywood_special", "mdf_hdf"})
    standard, hdf = result["materials"]
    assert standard["family"] == "plywood_special"
    assert standard["specification"]["thickness_mm"] == 5
    assert standard["purchase_variant"] == "white"
    assert {v["role"] for v in standard["part_sources"]} == {"carcass_back", "drawer_box_bottom"}
    assert hdf["family"] == "mdf_hdf"
    assert hdf["specification"] == {"board_type": "hdf", "thickness_mm": 6}
    assert hdf["basis"] == "source_evidence"


def test_edge_tape_uses_finished_panel_perimeter_and_keeps_tape_types_separate():
    rows = [
        _part("drawer_box_end"),
        _part("drawer_front", visual_stock={"surface": "wood_grain", "refs": ["view-1"]}),
        _part("drawer_box_bottom"),
        _part("carcass_back"),
    ]
    for row in rows[2:]:
        row["dimensions"]["thickness"] = {"mm": 5, "basis": "construction_assumption"}
    result = _build(rows, {"melamine_faced_particleboard", "mdf_hdf", "edge_banding", "plywood_special"}, quantity=3)
    tape = {m["purchase_variant"]: m["quantity"] for m in result["materials"] if m["family"] == "edge_banding"}
    assert tape == {"melamine": 9.36, "veneer": 16.56}
    assert [edge["sides"] for edge in result["edge_runs"]] == [12, 24]
    assert {edge["tape_width_mm"] for edge in result["edge_runs"]} == {24}


def test_melamine_edge_demand_keeps_declared_finishes_separate():
    rows = [_part("carcass_side", material_note={
        "basis": "ocr_material_note", "source_text": f"LDSP 17 mm; colour: {finish}", "refs": ["view-1:M01"],
    }) for finish in ("red", "white", "red")]
    facts = _build(rows, {"melamine_faced_particleboard", "edge_banding"})
    assert {row["edge_finish_group"]: row["quantity"] for row in facts["materials"]
            if row["family"] == "edge_banding"} == {"red": 11.04, "white": 5.52}


def test_melamine_edge_demand_does_not_split_on_render_annotations():
    visible = _part("carcass_side", finish_surfaces=[{"finish": "plain", "finish_group": "sage_green_plain"}])
    facts = _build([visible, _part("carcass_side")], {"melamine_faced_particleboard", "edge_banding"})
    tape, = [row for row in facts["materials"] if row["family"] == "edge_banding"]
    assert "edge_finish_group" not in tape
    assert tape["quantity"] == 11.04


def test_lighting_accessories_size_one_supply_per_physical_object_across_temperatures():
    strips = [_part("led_strip_run", quantity=1, unit="run", colour_temperature_k=kelvin,
                    dimensions={"length": {"mm": length, "refs": [str(kelvin)]}})
              for kelvin, length in ((3000, 4000), (4000, 6000))]
    result = _build(strips, {"hardware_electrical_component"}, quantity=2.0)
    warm, neutral, profile, supply = result["materials"]
    assert [(line["quantity"], line["purchase_variant"]) for line in (warm, neutral)] == [(8, "3000K"), (12, "4000K")]
    assert (profile["quantity"], profile["unit"]) == (20, "m")
    assert (supply["quantity"], supply["unit"], supply["lighting_capacity"]["minimum_w"]) == (2, "piece", 75)
    assert profile["linear_cuts"] == [{"length_mm": 2000, "quantity": 10}]
    assert supply["lighting_capacity"]["installed_m_per_object"] == 10


def test_unmeasured_lighting_does_not_borrow_another_route_or_price_it_as_a_piece():
    strip = _part("led_strip_run", quantity=1, unit="run", colour_temperature_k=3000,
                  dimensions={"length": {"mm": 1500, "refs": ["view-1:A1"]}})
    missing = {**strip, "dimensions": {"length": {"mm": None, "refs": ["view-1:A2"]}}}
    result = _build([strip, missing], {"hardware_electrical_component"})
    strip, profile, supply = result["materials"]
    assert strip["quantity"] == profile["quantity"] == 1.5
    assert supply["lighting_capacity"]["partial"]
    assert result["review_items"][0]["reason"] == "lighting_route_length_unresolved"


def test_checked_carcass_preserves_counts_and_does_not_price_worktop_envelope_as_area():
    side = _part("carcass_side", scope_quantity=3, count_refs=["view-1:C01"])
    top = _part("shared_worktop", owner_id="worktop", quantity=1, kitchen_worktop=True)
    result = _build([side, top], {"melamine_faced_particleboard", "engineered_quartz_mineral_hybrid"}, quantity=2)

    material, worktop = result["materials"]
    cut, = result["parts"]
    assert material["family"] == "melamine_faced_particleboard"
    assert material["basis"] == "construction_assumption"
    assert (cut["length_mm"], cut["width_mm"], cut["quantity"]) == (780, 600, 12)
    assert material["specification"]["thickness_mm"] == 17
    assert material["part_sources"][0]["evidence_refs"] == ["view-1:D01", "view-1:C01"]
    held, = result["review_items"]
    assert held["reason"] == "worktop_cut_geometry_unresolved"
    assert worktop["geometry_pending"] and worktop["quantity"] is None
    assert (worktop["family"], worktop["unit"]) == ("engineered_quartz_mineral_hybrid", "m2")
    assert worktop["specification"]["thickness_mm"] == 17
    assert held["part_source"]["dimensions"] == top["dimensions"]
    assert result["source_part_count"] == 2


@pytest.mark.parametrize("role,family,thickness", [
    ("carcass_back", "mdf_hdf", 6), ("carcass_side", "melamine_faced_particleboard", 17),
])
def test_unmeasured_sheet_part_keeps_its_stock_with_measured_parts(role, family, thickness):
    rows = [_part(role, owner_id=owner) for owner in ("B01", "B02", "B03")]
    for row in rows:
        row["dimensions"]["thickness"]["mm"] = thickness
    rows[0]["dimensions"]["length"]["mm"] = None
    rows[0]["dimensions"]["width"]["mm"] = None
    rows[2]["dimensions"]["length"]["mm"] = 1150
    rows[2]["dimensions"]["width"]["mm"] = 250
    result = _build(rows, {family})

    material, = result["materials"]
    assert material["specification"]["thickness_mm"] == thickness
    assert material["quantity"] is None and "geometry_pending" not in material
    assert len(material["part_sources"]) == 3
    assert [cut["assembly_id"] for cut in result["parts"]] == ["B02", "B03"]
    issue, = result["review_items"]
    assert issue["reason"] == "dimensions_unresolved"
    assert issue["part_source"]["owner_id"] == "B01"


@pytest.mark.parametrize("top_depth,bottom_depth,expected", [
    (417, 417, 417), (519, 519, 519), (417, 422, None), (417, None, None),
])
def test_missing_internal_shelf_depth_follows_its_cabinet(top_depth, bottom_depth, expected):
    top = _part("carcass_top")
    top["dimensions"]["width"] = {"mm": top_depth, "refs": ["top-depth"]}
    bottom = _part("carcass_bottom")
    bottom["dimensions"]["width"] = {"mm": bottom_depth, "refs": ["bottom-depth"]}
    shelf = _part("cabinet_shelf")
    shelf["dimensions"]["width"] = {"mm": None, "basis": "unresolved", "refs": []}
    other_cabinet = _part("cabinet_shelf", owner_id="N17")

    result = _build([top, bottom, shelf, other_cabinet], {"plywood"})

    local = [blank for blank in result["parts"] if blank["part_id"].startswith("B01:cabinet_shelf:")]
    assert shelf["dimensions"]["width"]["mm"] is None
    if expected is None:
        assert not local
        assert any(issue["role"] == "cabinet_shelf" and issue["reason"] == "dimensions_unresolved"
                   for issue in result["review_items"])
    else:
        blank, = local
        assert (blank["width_mm"], blank["quantity"]) == (expected, 2)
        source, = [source for m in result["materials"] for source in m["part_sources"]
                   if source["part_id"] == blank["part_id"]]
        depth = source["measurements"]["width"]
        assert depth["basis"] == "construction_assumption"
        assert depth["refs"] == ["top-depth", "bottom-depth"]


def test_pending_stock_is_explicitly_unpriced_and_quartz_cutout_stays_a_service():
    quartz = "engineered_quartz_mineral_hybrid"
    back = _part("carcass_back")
    back["dimensions"] = {"length": {"mm": None}, "width": {"mm": None}, "thickness": {"mm": 6}}
    top = _part("shared_worktop", owner_id="worktop", quantity=1, kitchen_worktop=True, worktop_cutouts=[
        {"id": "V02:C01", "view_id": "V02", "surface": "main_worktop"},
    ])
    catalog = {"company_id": "company-1", "families": {quartz, "mdf_hdf"}, "catalogs": {
        "operations": [{"operation_id": "op-1", "operation_code": "stone_cutout", "active": True}],
        "israel_operation_prices": [{
            "operation_service_price_id": "p1", "operation_id": "op-1", "market_code": "IL",
            "status": "active", "material_family_code": quartz, "price_ex_vat": 400,
            "currency": "ILS", "unit": "piece", "source_id": "s1",
        }],
    }}
    result = calculate_cb_materials(
        parts_report={"stage": "Parts Check", "objects": {"object-1": {"parts": [back, top]}}},
        input_rows=[_input()], catalog_context=catalog,
    )
    hdf, worktop, cutout = result["facts_by_object"]["object-1"]["materials"]
    assert hdf["specification"]["thickness_mm"] == 6
    assert worktop["family"] == quartz
    assert worktop["quantity"] is None and worktop["unit"] == "m2"
    assert cutout["operation_code"] == "stone_cutout"
    plan = result["material_plan"]
    assert set(plan["parts_check"]["object-1"]["unpriced_requirements"]) == {
        hdf["requirement_id"], worktop["requirement_id"],
    }
    assert not plan["assumption_fallbacks"]
    line, = plan["lines"]
    assert (line["purchase_quantity"], line["price_per_purchase_unit"]) == (1, 400)


def test_source_stock_note_overrides_family_assumption_with_original_evidence():
    face = _part("door_front", visual_stock={"surface": "wood_grain", "refs": ["view-1"]})
    face["dimensions"]["thickness"] = {
        "mm": 18, "basis": "ocr_material_note", "refs": ["ocr:18"],
        "source_text": ["Фанера 18 мм"],
    }
    result = _build([face], {"plywood", "mdf_hdf", "melamine_faced_particleboard"}, name="Kitchen")

    material, = result["materials"]
    assert material["family"] == "plywood"
    assert material["basis"] == "source_evidence"
    assert material["evidence_refs"] == ["ocr:18"]
    assert material["specification"]["thickness_mm"] == 18


def test_unspecified_kitchen_panels_use_melamine_even_with_a_grain_cue():
    panel = _part("fixed_panel", visual_stock={
        "surface": "wood_grain", "material": "veneered_mdf", "refs": ["view-1"],
    })
    result = _build([panel], {"mdf_hdf", "melamine_faced_particleboard"}, name="Kitchen")
    material, = result["materials"]
    assert material["family"] == "melamine_faced_particleboard"
    assert material["specification"]["thickness_mm"] == 17
    assert material["basis"] == "construction_assumption"


def test_compatible_visible_wood_grain_parts_share_one_veneered_mdf_demand():
    finish = {"surface": "wood_grain", "refs": ["view-1"], "material": "veneered_mdf"}
    seat = _part("seat_cover", visual_stock=finish)
    rail = _part("frame_side", owner_id="B02", visual_stock=finish)
    material, = _build([seat, rail], {"mdf_hdf", "melamine_faced_particleboard"})["materials"]
    assert material["source_name"] == "Veneered MDF"
    assert material["specification"] == {"board_type": "mdf", "surface": "veneer_two_sided", "thickness_mm": 17}
    assert material["basis"] == "construction_assumption"
    assert material["evidence_refs"] == ["view-1"]
    assert [source["role"] for source in material["part_sources"]] == ["seat_cover", "frame_side"]


def test_supported_worktop_substrate_defaults_to_raw_mdf_and_keeps_its_cut():
    underlayer = _part("tabletop_underlayer", quantity=1)
    underlayer["dimensions"]["thickness"]["mm"] = 40
    demand = _build([underlayer], {"melamine_faced_particleboard", "mdf_hdf"})
    material, = demand["materials"]
    cut, = demand["parts"]
    assert material["family"] == "mdf_hdf"
    assert material["specification"] == {"board_type": "mdf", "surface": "raw", "thickness_mm": 40}
    assert material["basis"] == "construction_assumption"
    assert (cut["length_mm"], cut["width_mm"], cut["quantity"]) == (780, 600, 1)


def test_veneered_layup_keeps_finished_part_and_combines_material_cuts():
    visual = {"surface": "wood_grain", "refs": ["view-1"], "material": "veneered_mdf"}
    seat = _part("seat_cover", visual_stock=visual, sheet_layup={"finished_mm": 40, "layer_mm": 20, "layer_count": 2})
    seat["dimensions"]["thickness"]["mm"] = 40
    face = _part("drawer_front", visual_stock=visual)
    face["dimensions"]["thickness"]["mm"] = 20
    result = _build([seat, face], {"mdf_hdf"})
    material, = result["materials"]
    assert material["specification"]["thickness_mm"] == 20
    assert [part["quantity"] for part in result["parts"]] == [4, 2]
    assert result["source_part_count"] == 2
    assert material["part_sources"][0]["dimensions"]["thickness"]["mm"] == 40
    assert material["part_sources"][0]["source_quantity"] == 2


def test_explicit_solid_wood_survives_material_demand():
    face = _part("door_front",
                 visual_stock={"surface": "wood_grain", "refs": ["view-1"], "material": "solid_wood"},
                 material_note={"basis": "ocr_material_note", "refs": ["ocr:solid"],
                                "source_text": ["Фасады: массив дуба, 17 мм."]})
    material, = _build([face], {"timber_solid_wood_panel", "mdf_hdf"})["materials"]
    assert material["family"] == "timber_solid_wood_panel"
    assert material["basis"] == "source_evidence"
    assert "ocr:solid" in material["evidence_refs"]


def test_cyrillic_stock_ocr_matches_a_shared_alias_with_original_evidence():
    face = _part("carcass_side")
    face["dimensions"]["thickness"] = {
        "mm": 16, "basis": "ocr_material_note", "refs": ["ocr:16"],
        "source_text": ["Phanepe 6epe3o8a 16 MM. (Macno)"],
    }
    report = {"stage": "Parts Check", "objects": {"object-1": {"parts": [face]}}}
    aliases = {"plywood": {"family_aliases": ["фанера"]}}
    facts = build_cb_material_demand(parts_report=report, input_row=_input(),
                                    allowed_material_families={"plywood", "mdf_hdf"}, family_alias_context=aliases)
    material, = facts["materials"]
    assert material["family"] == "plywood"
    assert material["specification"] == {"thickness_mm": 16}
    assert material["evidence_refs"] == ["ocr:16"]
    assert "assumption_reason" not in material
    aliases["mdf_hdf"] = {"family_aliases": ["фанера"]}
    facts = build_cb_material_demand(parts_report=report, input_row=_input(),
                                    allowed_material_families={"plywood", "mdf_hdf"}, family_alias_context=aliases)
    assert facts["materials"][0]["assumption_reason"] == "material_note_unresolved"


def test_duplicate_rows_keep_both_sources_without_creating_demand():
    rows = [_part("door_front", instance_ref="view-1:C01", owner_id=owner) for owner in ("B01", "B02")]
    issue = {"role": "door_front", "source_ref": "view-1:C01", "reason": "duplicate_part_evidence"}
    result = _build(rows, {"mdf_hdf"}, issues=[issue])

    assert result["materials"] == []
    assert result["parts"] == []
    held = [item for item in result["review_items"] if "part_source" in item]
    assert [item["part_source"]["owner_id"] for item in held] == ["B01", "B02"]
    assert all(item["reason"] == "duplicate_part_evidence" for item in held)


def test_unlisted_part_and_missing_dimensions_keep_a_priced_requirement():
    mirror = _part("mirror_glass", quantity=1)
    mirror["dimensions"]["thickness"] = {"mm": None}
    component = _part("new_component_kind", owner_id="B02", quantity=None,
                      material_hint="Uncatalogued component", dimensions={})
    context = {"company_id": "company-1", "families": {"mirror"}, "catalogs": glass_catalog()}
    result = calculate_cb_materials(
        parts_report={"stage": "Parts Check", "run_id": "run-1",
                      "objects": {"object-1": {"parts": [mirror, component]}}},
        input_rows=[_input()], catalog_context=context,
    )
    facts = result["facts_by_object"]["object-1"]
    assert len(facts["materials"]) == 2
    assert facts["materials"][0]["specification"] == {}
    assert facts["materials"][1]["quantity"] == 1
    plan = result["material_plan"]
    assert plan["status"] == "needs_review"
    assert plan["parts_check"]["object-1"]["unpriced_requirements"] == []
    assert {line["purchase_kind"] for line in plan["lines"]} == {"piece"}
    mirror_line, = [line for line in plan["lines"] if line["selection_key"].startswith("mirror|")]
    assert mirror_line["total_cost"] == 140.40


def test_worktop_surface_areas_are_preserved_without_inventing_end_material():
    outline = {"area_basis": "gross_plan_outline", "cutout_status": "unresolved", "kitchen_worktop": True,
               "source_refs": ["plan:C01"], "seam_source_refs": ["plan:C02"],
               "finish_evidence": {"view_id": "render"}, "surfaces": [
                   {"id": "main", "material_role": "main_worktop", "area_m2": 2.5},
                   {"id": "end", "material_role": "contrasting_end", "area_m2": .2},
               ]}
    cutout = {"id": "render:worktop-cutout-01", "view_id": "render", "bbox_px": [10, 20, 40, 50],
              "fixture_hint": "cooktop", "surface": "main_worktop"}
    row = _part("shared_worktop", quantity=1, worktop_outline=outline, worktop_cutouts=[cutout, cutout])
    result = _build([row], {"engineered_quartz_mineral_hybrid"}, quantity=2)

    main, end, service = result["materials"]
    assert (main["family"], main["quantity"], main["unit"]) == ("engineered_quartz_mineral_hybrid", 5, "m2")
    assert main["basis"] == "construction_assumption"
    assert (end["family"], end["quantity"], end["unit"]) == (None, .4, "m2")
    assert "render" in end["evidence_refs"]
    assert (service["source_name"], service["operation_code"], service["quantity"], service["unit"]) == (
        "Worktop cutout", "stone_cutout", 2, "piece",
    )
    assert service["item_kind"] == "operation_service" and service["family"] is None
    assert service["part_sources"][0]["cutout"] == cutout
    assert result["parts"] == []
    assert [issue["reason"] for issue in result["review_items"]] == [
        "worktop_material_family_unresolved",
    ]


@pytest.mark.parametrize(("pricing_basis", "reference_family", "authority", "cost"), [
    ("piece", "engineered_quartz_mineral_hybrid", "company", 200.0),
    ("square_meter", "engineered_quartz_mineral_hybrid", "israel_reference", 160.0),
    ("square_meter", "porcelain_ceramic_slab", "assumption", 400.0),
])
def test_checked_operation_uses_a_compatible_catalog_offer_or_fallback(
    pricing_basis, reference_family, authority, cost,
):
    outline = {"area_basis": "gross_plan_outline", "kitchen_worktop": True, "source_refs": ["plan:C01"],
               "surfaces": [{"id": "main", "material_role": "main_worktop", "area_m2": 2.5}]}
    cutout = {"id": "render:worktop-cutout-01", "view_id": "render", "surface": "main_worktop"}
    row = _part("shared_worktop", quantity=1, worktop_outline=outline, worktop_cutouts=[cutout])
    result = calculate_cb_materials(
        parts_report={"stage": "Parts Check", "run_id": "run-1", "input_ids": ["input-1"],
                      "objects": {"object-1": {"parts": [row]}}},
        input_rows=[_input(2)],
        catalog_context={"company_id": "company-1", "families": {"engineered_quartz_mineral_hybrid"}, "catalogs": {
            "operations": [{"operation_id": "op-1", "operation_code": "stone_cutout", "active": True}],
            "supplier_operation_offers": [{"operation_offer_id": "offer-1", "operation_id": "op-1", "status": "active",
                                           "pricing_basis": pricing_basis, "currency": "ILS", "vat_included": True,
                                           "source_price": 118}],
            "israel_operation_prices": [{"operation_service_price_id": "price-1", "operation_id": "op-1", "status": "active",
                                         "market_code": "IL", "unit": "piece", "currency": "ILS", "price_ex_vat": 80,
                                         "source_id": "source-1", "material_family_code": reference_family}],
        }},
    )
    surface, service = result["facts_by_object"]["object-1"]["materials"]
    assert (surface["quantity"], service["quantity"]) == (5, 2)
    snapshot = result["material_plan"]
    priced, = [item for item in snapshot["object_material_costs"]
               if item["material_requirement_id"] == service["requirement_id"]]
    line, = [line for line in snapshot["lines"] if any(
        item["material_requirement_id"] == service["requirement_id"] for item in line["allocations"])]
    assert (line["authority"], priced["cost_ex_vat"]) == (authority, cost)
    assert snapshot["parts_check"]["object-1"]["unpriced_requirements"] == []


def test_unknown_visible_stock_and_kitchen_worktop_end_default_to_laminated_plywood_17():
    visible = _part("door_front")
    visible["dimensions"]["thickness"] = {"mm": None}
    outline = {"area_basis": "gross_plan_outline", "kitchen_worktop": True, "source_refs": ["plan:C01"],
               "surfaces": [{"id": "main", "material_role": "main_worktop", "area_m2": 2.5},
                            {"id": "end", "material_role": "contrasting_end", "area_m2": .2}]}
    worktop = _part("shared_worktop", quantity=1, worktop_outline=outline)
    worktop["dimensions"]["thickness"] = {"mm": 30, "basis": "construction_assumption"}
    result = _build([visible, worktop], {"plywood", "mdf_hdf", "melamine_faced_particleboard", "engineered_quartz_mineral_hybrid"})
    facade, main, end = result["materials"]
    assert (facade["family"], facade["specification"]["thickness_mm"], facade["specification"]["surface"]) == ("plywood", 17, "laminated_two_sided")
    assert (main["family"], main["specification"]["thickness_mm"]) == ("engineered_quartz_mineral_hybrid", 30)
    assert (end["family"], end["specification"]["thickness_mm"], end["specification"]["surface"]) == ("plywood", 17, "laminated_two_sided")
    assert end["quantity"] == .2 and end["basis"] == "construction_assumption"


def test_runner_demand_keeps_physical_counts_and_distinguishes_purchase_packages():
    old_shelf = _part("drawer_slide", material_hint="concealed soft-close pull-out slide")
    new_shelf = _part("pull_out_shelf_slide", material_hint="pull-out shelf slide")
    drawer = _part("drawer_slide", material_hint="concealed soft-close drawer slide")
    rows = [drawer, old_shelf, new_shelf]
    materials = _build(rows, {"hardware_drawer_slide"}, quantity=2)["materials"]

    assert [(row["material_role"], row["quantity"], row["unit"], row["purchase_package_quantity"])
            for row in materials] == [("drawer_slide", 4, "piece", 2), ("pull_out_shelf_slide", 8, "piece", 2)]


@pytest.mark.parametrize("note", [None, "MDF, veneer", "шпонированный МДФ", "МДФ шпон"])
@pytest.mark.parametrize("basis,mm,expected", [
    ("construction_assumption", 17, 18), ("unresolved", None, 18),
    ("printed_dimension", 17, 17), ("ocr_material_note", 19, 19),
    ("construction_assumption", 25, 25),
])
def test_veneer_estimate_resolves_before_cut_and_edging(note, basis, mm, expected):
    from copy import deepcopy

    face = _part("drawer_front", visual_stock={"surface":"wood_grain", "material":"veneered_mdf"})
    if note:
        face["material_note"] = dict(basis="ocr_material_note", refs=["m"], source_text=[note])
    face["dimensions"]["thickness"] = dict(mm=mm, basis=basis, refs=[])
    original = deepcopy(face)
    result = _build([face], {"mdf_hdf", "edge_banding"})
    sheet, = [m for m in result["materials"] if m["family"] == "mdf_hdf"]
    assert sheet["specification"] == dict(board_type="mdf", surface="veneer_two_sided", thickness_mm=expected)
    assert sheet["part_sources"][0]["measurements"]["thickness"]["mm"] == expected
    edge, = result["edge_runs"]
    assert edge["tape_kind"] == "veneer" and edge["panel_thickness_mm"] == expected
    assert edge["metres"] == 5.52
    assert face == original


@pytest.mark.parametrize("role", ["drawer_front", "door_front", "lift_up_front"])
@pytest.mark.parametrize("text,surface", [
    ("Фанера. Тонировка.", "raw"), ("Plywood", "raw"), ("Plywood, clear lacquer", "raw"),
    ("Two-sided laminated plywood", "laminated_two_sided"),
])
def test_front_stock_carries_surface_without_changing_carcass(role, text, surface):
    from use_cases.estimation_front_panels import front_material_groups, front_material_finish

    face = _part(role, material_note=dict(basis="ocr_material_note", refs=["p"], source_text=[text]),
                 visual_stock={"surface": "wood_grain", "material": "veneered_mdf"})
    demand = _build([face, _part("carcass_side")], {"mdf_hdf", "plywood", "edge_banding"})
    group, = front_material_groups(demand["materials"])
    assert group["family"] == "plywood"
    assert group["specification"] == dict(surface=surface, thickness_mm=17)
    assert front_material_finish(group["source_choice"]) == ("lacquer" if surface=="raw" else None)
    body, = [m for m in demand["materials"] if m["material_role"] == "carcass_sheet"]
    assert body["specification"] == dict(surface="laminated_two_sided", thickness_mm=17)
    assert sum(e["tape_kind"] == "pvc" for e in demand["edge_runs"]) == (1 if surface=="raw" else 2)


@pytest.mark.parametrize("note,finish", [
    ("Plywood, oil", "oil"), ("Фанера под маслом", "oil"), ("Фанера без масла, лак", "lacquer"),
    ("Laminated plywood", None),
])
def test_explicit_plywood_finish_controls_coating(note, finish):
    from use_cases.estimation_front_panels import front_material_groups, front_material_finish

    panel = _part("door_front", material_note=dict(basis="ocr_material_note", refs=["p"], source_text=[note]))
    demand = _build([panel], {"plywood"})
    group, = front_material_groups(demand["materials"])
    assert front_material_finish(group["source_choice"]) == finish


def test_grade_only_plywood_shares_existing_stock_but_mixed_finishes_require_raw():
    from use_cases.estimation_cb_material_demand import _plain_plywood_sizes

    graded = dict(family_code="plywood", specifications=dict(thickness=18),
                  prices=[dict(model_metadata=dict(pricing_rule_id="IL-PANEL-BIRCH-CURVE"))])
    laminated = dict(family_code="plywood", specifications=dict(thickness=18, surface="laminated_two_sided"))
    catalogs = dict(reference_positions=[graded])
    assert _plain_plywood_sizes(catalogs) == {18}
    assert not _plain_plywood_sizes(dict(reference_positions=[graded, laminated]))
    for extra in ({}, {"thickness_mm": 18}):
        company = dict(specifications=dict(extra, material_family="plywood",surface="laminated_two_sided"))
        assert not _plain_plywood_sizes(dict(catalogs,items=[company]))
    assert not _plain_plywood_sizes(dict(reference_positions=[dict(graded,prices=[])]))

    face = _part("door_front", material_note=dict(basis="ocr_material_note", refs=["m"], source_text=["Plywood"]))
    face["dimensions"]["thickness"] = dict(mm=18, basis="printed_dimension", refs=["m"])
    for stock, surface in [([graded], None), ([graded, laminated], "raw")]:
        demand = build_cb_material_demand(
            parts_report=dict(stage="Parts Check", objects={"object-1":dict(parts=[face])}),
            input_row=_input(), allowed_material_families={"plywood"}, catalogs=dict(reference_positions=stock))
        assert demand["materials"][0]["specification"].get("surface") == surface


def test_veneer_override_keeps_explicit_dimensions_and_resolves_generic_stock():
    from use_cases.estimation_cb_geometry_parts import stock

    for thickness, expected in [(stock(17),18), (dict(mm=16,basis="printed_dimension",refs=["d"]),16)]:
        panel = _part("door_front")
        panel["dimensions"]["thickness"] = thickness
        demand = build_cb_material_demand(
            parts_report=dict(stage="Parts Check", objects={"object-1":dict(parts=[panel])}),
            input_row=_input(), allowed_material_families={"mdf_hdf","plywood","edge_banding"},
            front_material_choices={"B01:door_front:001":"veneered_mdf"})
        assert demand["edge_runs"][0]["panel_thickness_mm"] == expected
        assert demand["edge_runs"][0]["tape_kind"] == "veneer"


def _panel89(role, note=None, **extra):
    panel = _part(role, **extra)
    panel["dimensions"]["thickness"] = {"mm": 17, "basis": "construction_assumption", "refs": []}
    if note:
        panel["material_note"] = dict(basis="ocr_material_note", source_text=[note], refs=["page:1"])
    return panel


def _project89(*objects):
    from use_cases.estimation_cb_material_demand import build_cb_material_facts
    rows, source = [], {}
    for i, parts in enumerate(objects, 1):
        row = _input()
        key = f"o{i}"
        row["input_payload"]["object"]["object_id"] = key
        rows.append(row)
        source[key] = {"parts": parts}
    catalogs = {"reference_positions": [
        {"family_code": "plywood", "canonical_name": "Plywood, 18 mm, All-birch  B/B, interior dry",
         "specifications": {"thickness": 18}},
        {"family_code": "plywood", "canonical_name": "Laminated plywood 17 mm two-sided",
         "specifications": {"thickness": 17, "surface": "laminated_two_sided"}},
    ]}
    facts = build_cb_material_facts(
        parts_report={"stage": "Parts Check", "run_id": "run-1", "objects": source},
        input_rows=rows, catalog_context={"company_id": "company-1", "catalogs": catalogs,
                                         "families": {"plywood", "mdf_hdf", "plywood_special"}})
    return [{s["role"]: m for m in f["materials"] for s in m["part_sources"]} for f in facts.values()]


def test_plywood_finish_follows_visible_stock_and_compatible_grain_only():
    face = _panel89("door_front", "Plywood")
    side = _panel89("carcass_side", "Plywood", finish_surfaces=[{"finish": "wood_grain"}])
    grain = _panel89("drawer_front", visual_stock={"surface": "wood_grain"})
    cabinet, drawers, niche = _project89(
        [face, side, _panel89("plinth_visible_run"), _panel89("carcass_top", "Plywood")],
        [grain, _panel89("carcass_side")], [_panel89("door_front")])
    for item in [cabinet["door_front"], cabinet["carcass_side"], cabinet["plinth_visible_run"], drawers["drawer_front"]]:
        assert item["family"] == "plywood" and item["specification"]["thickness_mm"] == 18
        assert "All-birch" in item["identity_hint"] and "B/B," in item["identity_hint"]
    for item in [cabinet["carcass_top"], drawers["carcass_side"], niche["door_front"]]:
        assert item["specification"] == {"thickness_mm": 17, "surface": "laminated_two_sided"}
    assert drawers["drawer_front"]["part_sources"][0]["project_finish_refs"] == ["page:1"]
    assert "material_note" not in grain and face["dimensions"]["thickness"]["mm"] == 17


def test_compatible_interior_plywood_uses_the_same_finished_stock():
    cabinet, = _project89([_panel89("cabinet_shelf", "Фанера"), _panel89("carcass_top"),
                           _panel89("drawer_box_side", "Plywood")])
    for part in cabinet.values():
        assert part["specification"] == {"thickness_mm": 17, "surface": "laminated_two_sided"}


def test_side_with_own_finish_receives_face_stock_without_a_visual_cue():
    finish = dict(_finish("Stained", scope="all_cabinets"), roles=["door_front", "carcass_side"])
    side = _panel89("carcass_side", "Plywood", manufacturing_requirements=[finish])
    cabinet, = _project89([side, _panel89("carcass_top", "Plywood")])
    assert cabinet["carcass_side"]["part_sources"][0]["exterior_surface"]
    assert cabinet["carcass_side"]["specification"]["thickness_mm"] == 18
    assert cabinet["carcass_top"]["specification"]["surface"] == "laminated_two_sided"


def test_inheritance_stops_at_incompatible_notes_and_specified_thickness():
    face = _panel89("door_front", "Фанера")
    face["dimensions"]["thickness"] = dict(mm=21, basis="printed_dimension", refs=["page:D21"])
    grain = _panel89("drawer_front", visual_stock={"surface": "wood_grain"})
    plain, _, other = _project89([face, _panel89("plinth_visible_run", "Two-sided laminated plywood")],
                                 [_panel89("door_front", "MDF")], [grain])
    assert plain["door_front"]["specification"]["thickness_mm"] == 21
    assert "birch" not in str(plain["door_front"].get("identity_hint"))
    assert plain["plinth_visible_run"]["specification"]["surface"] == "laminated_two_sided"
    assert other["drawer_front"]["family"] == "mdf_hdf"
    mixed, = _project89([face, _panel89("drawer_front", "MDF"), _panel89("plinth_visible_run")])
    assert mixed["plinth_visible_run"]["specification"]["surface"] == "laminated_two_sided"


def test_unfinished_five_mm_unifies_back_and_drawer_but_respects_explicit_hpl():
    back = _panel89("carcass_back", "Plywood")
    bottom = _panel89("drawer_box_bottom")
    specified = _panel89("carcass_back", "Plywood 5 mm HPL")
    for row in [back, bottom, specified]:
        row["dimensions"]["thickness"]["mm"] = 5
    stock, hpl = _project89([back, bottom], [specified])
    for material in stock.values():
        assert material["family"] == "plywood" and material["specification"] == {"thickness_mm": 5}
        assert all(source["unfinished_backing"] for source in material["part_sources"])
    assert hpl["carcass_back"]["family"] == "plywood_special"
    assert hpl["carcass_back"]["identity_hint"] == "Plywood, 5 mm, HPL-faced"
