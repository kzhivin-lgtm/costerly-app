import json
from unittest import TestCase
from unittest.mock import patch

from screens.estimation_labor_v1 import _comparison_html
from use_cases.estimation_labor_v1 import CncFilePreparationParameters, build_sheet_layout, calculate_labor_v1
from use_cases.sheet_processing import calculate_sheet_processing


def _part(role, *, owner="B01", quantity=1):
    return {"role": role, "owner_id": owner, "quantity": quantity, "dimensions": {}}


def _allocation(part, *, quantity=1, length=500, width=300):
    return {
        "object_id": "object-001", "material_requirement_id": "sheet-001",
        "demand_id": f"object-001:{part}", "length_mm": length, "width_mm": width, "quantity": quantity,
    }


def _plan(allocations, *, family="melamine_faced_particleboard", thickness=17, length=2400):
    return {
        "object_quantities": {"object-001": 1},
        "lines": [{
            "selection_key": f"{family}|thickness={thickness}", "candidate_id": "stock",
            "purchase_kind": "sheet", "currency": "ILS", "display_name": "Stock",
            "price_per_purchase_unit": 180,
            "purchasable_dimensions": {"length_mm": length, "width_mm": 1220},
            "allocations": allocations,
        }],
    }


class LaborV1Test(TestCase):
    def test_sheet_processing_keeps_selected_route_and_machinery_breakdown(self):
        oid = "object-001"
        report = {"objects": {oid: {"parts": [_part("fixed_panel")]}}}
        plan = _plan([_allocation("B01:fixed_panel:001")])
        plan["edge_runs_by_object"] = {oid: [{"tape_kind": "melamine", "tape_width_mm": 24, "metres": 2, "sides": 3}]}
        layout = build_sheet_layout(report, plan)
        machinery = {"availability": {"wood_cnc_router": "not_in_house", "wood_panel_saw": "in_house",
                                      "wood_edge_bander": "not_in_house"}}
        manual = calculate_sheet_processing(report, layout, plan, object_id=oid, machinery=machinery)
        self.assertEqual(manual["in_house_route"], "panel_saw")
        self.assertEqual(manual["panel_saw"]["volume"]["cuts"], 4)
        self.assertEqual(manual["panel_saw"]["edging"]["minutes"], 17.5)
        self.assertEqual(sum(manual["panel_saw"]["drilling"].values()), 25)
        html = _comparison_html(manual)
        self.assertIn("Sheet Processing", html)
        self.assertNotIn("Confirm iron-on tape", html)
        self.assertNotIn("Operation minutes", html)
        from screens.estimation_labor_v1 import _labor_html
        full = _labor_html({'status':'ready', 'result':manual}, overlay_revision='revision', object_id=oid)
        self.assertIn('Panel Saw and Manual Work', full)
        self.assertIn('data-cost-band="panel-saw"', full)
        self.assertIn('data-line-id="sheet-processing"', full)
        self.assertEqual(html.count('data-sheet-processing-route'), 2)
        self.assertNotIn('Subcontractor sheet rates', html)

        machinery["availability"].update(wood_cnc_router="in_house", wood_edge_bander="in_house")
        cnc = calculate_sheet_processing(report, layout, plan, object_id=oid, machinery=machinery)
        self.assertEqual(cnc["in_house_route"], "cnc")
        self.assertIsNone(cnc["panel_saw"])
        self.assertNotIn("Panel saw and manual drilling", _comparison_html(cnc))
        self.assertAlmostEqual(cnc["cnc_edging"]["minutes"], 10.886 / .85)
        self.assertEqual(cnc["subcontractor"], manual["subcontractor"])

        machinery["availability"].update(wood_cnc_router="not_in_house", wood_panel_saw="not_in_house")
        supplier = calculate_sheet_processing(report, layout, plan, object_id=oid, machinery=machinery)
        self.assertIsNone(supplier["in_house_route"])
        self.assertIsNone(supplier["panel_saw"])
        self.assertIn('value="in_house" disabled', _comparison_html(supplier))
        self.assertIn('data-sheet-route-saved="subcontractor"', _comparison_html(supplier))

    def test_sheet_processing_flags_cutouts_and_keeps_zero_edge_time(self):
        oid = "object-001"
        report = {"objects": {oid: {"parts": [{**_part("fixed_panel"), "has_internal_cutouts": True}]}}}
        plan = _plan([_allocation("B01:fixed_panel:001")])
        layout = build_sheet_layout(report, plan)
        machinery = {"availability": {"wood_cnc_router": "not_in_house", "wood_panel_saw": "in_house"}}
        result = calculate_sheet_processing(report, layout, plan, object_id=oid, machinery=machinery)
        self.assertIsNone(result["in_house_route"])
        self.assertTrue(result["panel_saw"]["geometry_review"])
        self.assertEqual(result["panel_saw"]["edging"]["minutes"], 0)
        self.assertIn('data-sheet-route-saved="subcontractor"', _comparison_html(result))

    def test_item_totals_share_saved_stock_and_show_only_its_issues(self):
        report = {"objects": {
            "object-001": {"parts": [_part("door_front"), _part("door_front")]},
            "object-002": {"parts": [_part("door_front")]},
        }}
        plan = _plan([
            _allocation("B01:door_front:001"),
            _allocation("B01:door_front:002", length=None),
            {**_allocation("B01:door_front:001"),
             "object_id": "object-002", "demand_id": "object-002:B01:door_front:001"},
        ])
        plan["object_quantities"]["object-002"] = 1
        layout = build_sheet_layout(report, plan)
        estimate = calculate_labor_v1(layout, plan)
        first = calculate_labor_v1(layout, plan, object_id="object-001")
        second = calculate_labor_v1(layout, plan, object_id="object-002")
        self.assertEqual(len(first["issues"]), 1)
        self.assertEqual(second["issues"], [])
        for result in (first, second):
            self.assertEqual(result["work"]["sheet_count"], 0.5)
            self.assertEqual(result["work"]["blank_count"], 1)
            self.assertEqual(result["in_house"]["materials"][0]["stock_ex_vat"], 90)
            self.assertEqual(result["subcontractor"]["bundle_ex_vat"], 122.5)
            self.assertEqual(result["subcontractor"]["machining_ex_vat"], 12)
            self.assertEqual(result["file_preparation"]["position_count"], 1)
        self.assertAlmostEqual(
            first["file_preparation"]["minutes"] + second["file_preparation"]["minutes"],
            estimate["file_preparation"]["minutes"],
        )
        for key in ("cut_m", "machine_minutes", "setup_minutes"):
            self.assertAlmostEqual(first["work"][key] + second["work"][key], estimate["work"][key])

    def test_both_routes_reuse_saved_coordinates_and_price_sheet_once(self):
        report = {"objects": {"object-001": {"parts": [
            _part("door_front", quantity=2), _part("fixed_panel", owner="common")
        ]}}}
        plan = _plan([_allocation("B01:door_front:001", quantity=2), _allocation("common:fixed_panel:001")])
        layout = json.loads(json.dumps(build_sheet_layout(report, plan)))
        positions = layout["groups"][0]["layout"]["placements"]
        self.assertEqual(len(positions), 3)
        self.assertIn("object-001:common:fixed_panel:001", {p["part_id"] for p in positions})
        with patch("use_cases.wood_cnc_calculation._layout", side_effect=AssertionError("Repacked in Calculation")):
            result = calculate_labor_v1(layout, plan, machine_rate=60)
        self.assertEqual(result["in_house"]["materials"][0]["stock_ex_vat"], 180)
        self.assertEqual(result["subcontractor"]["bundle_ex_vat"], 245)
        self.assertEqual(result["subcontractor"]["machining_ex_vat"], 36)
        self.assertEqual(result["in_house"]["operator_hours"], 1)
        self.assertEqual(result["in_house"]["operator_ex_vat"], 68.75)
        self.assertEqual(result["in_house"]["machine_ex_vat"], round(result["work"]["machine_minutes"], 2))
        configured = calculate_labor_v1(layout, plan, operator_gross_rate=80)
        self.assertEqual(configured["in_house"]["operator_ex_vat"], 100)
        self.assertIsNone(configured["in_house"]["machine_ex_vat"])
        self.assertEqual(configured["subcontractor"], result["subcontractor"])
        prep = result["file_preparation"]
        self.assertEqual(prep["position_count"], 2)
        self.assertAlmostEqual(prep["minutes"], 120 / 85)
        self.assertEqual(prep["operator_ex_vat"], 1.62)
        self.assertEqual(configured["file_preparation"]["operator_ex_vat"], 2.35)
        html = _comparison_html(configured)
        self.assertIn('data-labor-detail="cnc"', html)
        self.assertIn('File Preparation', html)
        self.assertNotIn('Subcontractor sheet rates', html)
        # Supplier preparation inclusion remains part of pricing, not another
        # visible comparison column. The selected route is the sole breakdown.
        bundled = calculate_labor_v1(layout, plan,
            file_preparation_parameters=CncFilePreparationParameters(supplier_includes_preparation=True))
        self.assertTrue(bundled['file_preparation']['supplier_includes_preparation'])
        self.assertEqual(bundled['subcontractor']['bundle_ex_vat'], result['subcontractor']['bundle_ex_vat'])

    def test_oversize_back_and_visible_front_are_joined_if_only_standard_stock_is_selected(self):
        report = {"objects": {"object-001": {"parts": [_part("carcass_back"), _part("door_front")]}}}
        plan = _plan([
            _allocation("B01:carcass_back:001", length=2600),
            _allocation("B01:door_front:002", length=2600),
        ])
        layout = build_sheet_layout(report, plan)
        row = layout["groups"][0]["layout"]
        self.assertEqual(row["splits"][0]["pieces_per_part"], 2)
        self.assertEqual(row["splits"][1]["pieces_per_part"], 2)
        self.assertEqual(row["unplaced"], {})
        result = calculate_labor_v1(layout, plan)
        self.assertEqual(result["work"]["drilled_part_count"], 1)
        self.assertEqual(result["subcontractor"]["bundle_ex_vat"], 490)
        self.assertEqual(result["unplaced_blanks"], 0)
        self.assertEqual(len(result["joined_parts"]), 2)
        self.assertEqual(result["work"]["blank_count"], 4)
        self.assertEqual(result["file_preparation"]["position_count"], 2)

    def test_supplier_allowance_covers_same_mixed_stock_without_inventing_machine_rate(self):
        report = {"objects": {"object-001": {"parts": [
            _part("door_front"), _part("fixed_panel"), _part("carcass_back"),
        ]}}}
        plan = _plan([_allocation("B01:door_front:001")])
        plan["lines"] += _plan([_allocation("B01:fixed_panel:002")], family="mdf_hdf", thickness=20)["lines"]
        plan["lines"] += _plan([_allocation("B01:carcass_back:003")], family="fibreboard_hardboard", thickness=6)["lines"]
        layout = build_sheet_layout(report, plan)
        # Existing Parts snapshots can contain the old supplier-only subset.
        # Calculation must use the shared layout even when that field exists.
        for group in layout["groups"]:
            group["supplier_layout"] = None
        result = calculate_labor_v1(layout, plan)
        self.assertEqual(result["work"]["sheet_count"], 3)
        self.assertEqual(result["work"]["drilled_part_count"], 2)
        self.assertEqual(result["subcontractor"]["bundle_ex_vat"], 450.42)
        self.assertEqual(result["subcontractor"]["unpriced_sheets"], 1)
        self.assertEqual(result["subcontractor"]["machining_ex_vat"], 24)
        self.assertIsNone(result["in_house"]["machine_rate"])
        self.assertIsNone(result["in_house"]["machine_ex_vat"])
        plan["object_quantities"]["object-001"] = 2
        with self.assertRaisesRegex(ValueError, "different quantities"):
            calculate_labor_v1(layout, plan)

    def test_supplier_prices_thin_hdf_and_melamine_at_the_actual_sheet_format(self):
        report = {"objects": {"object-001": {"parts": [
            _part("fixed_panel"), _part("fixed_panel"), _part("carcass_back"), _part("carcass_side"),
        ]}}}
        plan = _plan([_allocation("B01:fixed_panel:001")])
        plan["lines"] += _plan([_allocation("B01:fixed_panel:002")], thickness=28)["lines"]
        plan["lines"] += _plan([_allocation("B01:carcass_back:003")], family="mdf_hdf", thickness=6)["lines"]
        plan["lines"][2].update(
            label_specifications={"board_type": "hdf", "surface": "raw"},
            price_per_purchase_unit=104.91,
        )
        wide = _plan([_allocation("B01:carcass_side:004", length=2535)], length=2800)["lines"][0]
        wide["selection_key"] += "|cnc_stock=wide"
        wide["purchasable_dimensions"]["width_mm"] = 2070
        plan["lines"].append(wide)
        result = calculate_labor_v1(build_sheet_layout(report, plan), plan, object_id="object-001")
        supplier = result["subcontractor"]
        self.assertEqual([row["rate_ex_vat"] for row in supplier["materials"]], [245, 340, 130.33, 640])
        self.assertEqual(supplier["bundle_ex_vat"], 1355.33)
        self.assertEqual(supplier["unpriced_sheets"], 0)
        html = _comparison_html(result)
        self.assertIn('data-sheet-route-saved="in_house"', html)
        self.assertNotIn("Subcontractor sheet rates", html)
        self.assertNotIn("Subcontractor sheet rates", html)
        self.assertNotIn("Subcontractor sheet rates", html)

    def test_veneered_mdf_estimate_uses_resolved_thickness_without_pricing_an_unknown_sheet(self):
        report = {"objects": {"object-001": {"parts": [_part("door_front"), _part("door_front")]}}}
        plan = _plan([_allocation("B01:door_front:001")], family="mdf_hdf", thickness=28)
        plan["lines"][0].update(label_specifications={"board_type": "mdf", "surface": "veneer_two_sided"})
        unknown = _plan([_allocation("B01:door_front:002")], family="mdf_hdf", thickness=37)["lines"][0]
        unknown.update(authority="assumption", label_specifications={"board_type": "mdf", "surface": "veneer_two_sided"})
        plan["lines"].append(unknown)
        result = calculate_labor_v1(build_sheet_layout(report, plan), plan, object_id="object-001")
        rows = result["subcontractor"]["materials"]
        self.assertEqual([(row["rate_ex_vat"], row["basis"]) for row in rows], [(447.03, "veneer_estimate"), (None, "quote_required")])

    def test_recent_material_plan_prices_tape_once_and_keeps_supplier_bundle_intact(self):
        report = {"objects": {"object-001": {"parts": [_part("fixed_panel")]}}}
        plan = _plan([_allocation("B01:fixed_panel:001")])
        plan["edge_runs_by_object"] = {
            "object-001": [
                {"tape_kind": "melamine", "tape_width_mm": 24, "metres": 5, "sides": 4},
                {"tape_kind": "veneer", "tape_width_mm": 24, "metres": 10, "sides": 6},
            ],
            "object-002": [{"tape_kind": "melamine", "tape_width_mm": 24, "metres": 30, "sides": 20}],
        }
        requirement_ids = ("cb-edge-tape-melamine-24", "cb-edge-tape-veneer-24")
        plan["parts_check"] = {"object-001": {
            "materials": [{"requirement_id": req, "material_role": "edge_banding"} for req in requirement_ids],
        }}
        for index, (tape, req, cost) in enumerate(zip(("melamine", "veneer"), requirement_ids, (34, 36.8))):
            plan["lines"].append({
                "selection_key": f"edge_banding|width_thickness=24|variant={tape}",
                "purchase_kind": "linear_stock" if index == 0 else "linear_cut", "currency": "ILS",
                "allocations": [{"object_id": "object-001", "material_requirement_id": req}],
            })
            plan.setdefault("object_material_costs", []).append({
                "object_id": "object-001", "material_requirement_id": req, "cost_ex_vat": cost,
            })
        result = calculate_labor_v1(build_sheet_layout(report, plan), plan, object_id="object-001")
        edge = result["edge_banding"]
        self.assertEqual((edge["metres"], edge["minutes"], edge["in_house_ex_vat"]), (15, 14.143, 14.73))
        self.assertEqual(edge["supplier_ex_vat"], 125)
        self.assertTrue(edge["supplier_includes_tape"])
        self.assertEqual(edge["tape_stock_ex_vat"], 70.8)
        self.assertTrue(edge["tape_stock_complete"])
        html = _comparison_html(result)
        self.assertIn('data-sheet-route-saved="in_house"', html)
        self.assertNotIn('Subcontractor sheet rates', html)
        result['selected_route']='subcontractor'
        external_html=_comparison_html(result)
        self.assertIn('data-sheet-route-saved="subcontractor"', external_html)
        self.assertNotIn('Stock and cutting', external_html)
        self.assertNotIn('object-detail-sheet-supplier', external_html)
        self.assertEqual(result['edge_banding']['supplier_ex_vat'], 125)
        self.assertNotIn('data-labor-detail="cnc"', external_html)

    def test_unpriced_assumption_sheet_keeps_its_workload_and_needs_a_stock_price(self):
        report = {"objects": {"object-001": {"parts": [_part("fixed_panel")]}}}
        plan = _plan([_allocation("B01:fixed_panel:001")], family="mdf_hdf", thickness=17)
        plan["lines"][0].update(
            authority="assumption",
            selection_key="mdf_hdf|assumption_sheet=shared",
            label_specifications={"thickness_mm": 17},
            price_per_purchase_unit=200,
        )
        result = calculate_labor_v1(build_sheet_layout(report, plan), plan, object_id="object-001")
        self.assertIsNone(result["in_house"]["materials"][0]["stock_ex_vat"])
        self.assertEqual(result["work"]["sheet_count"], 1)
        self.assertEqual(result["work"]["blank_count"], 1)
        self.assertIsNone(result["subcontractor"]["bundle_ex_vat"])
        self.assertEqual(result["subcontractor"]["unpriced_sheets"], 1)

    def test_supplier_uses_the_finished_backing_bundle_once_with_separate_in_house_stock(self):
        report = {"objects": {"object-001": {"parts": [_part("carcass_back")]}}}
        plan = _plan([_allocation("B01:carcass_back:001")], family="plywood_special", thickness=5)
        plan["lines"][0].update(
            selection_key="plywood_special|thickness=5|variant=white",
            display_name="Plywood, 5 mm, HPL-faced, white",
            price_per_purchase_unit=150.62,
        )
        result = calculate_labor_v1(build_sheet_layout(report, plan), plan, object_id="object-001")
        self.assertEqual(result["in_house"]["materials"][0]["stock_ex_vat"], 150.62)
        self.assertEqual(result["subcontractor"]["bundle_ex_vat"], 130)
        self.assertEqual(result["subcontractor"]["materials"][0]["basis"], "published_reference")
        self.assertEqual(result["subcontractor"]["unpriced_sheets"], 0)
