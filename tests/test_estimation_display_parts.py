import unittest

from use_cases.estimation_cb_geometry_parts import dimension
from use_cases.estimation_display_parts import (
    _coils, _lighting, _stock_notes, add_source_casework_parts, add_source_display_glass_parts,
    glass_box_parts, power_supply_watts,
)
from use_cases.estimation_cb_material_demand import build_cb_material_demand
from use_cases.estimation_v9_inventory import lighting_temperature_readings


class TestDisplayParts(unittest.TestCase):
    def test_bound_material_note_and_stock_roles_flow_into_demand(self):
        obj_id, block_a, block_b = "fixture", "left", "right"
        callout = {"view_id": "elevation", "annotation_id": "A8",
                   "source_text": "Stained plywood with polyurethane lacquer",
                   "tips": [{"contours": ["panel"]}]}
        plan = {"front": {"faces": [], "material_callouts": [callout]},
                "planner": {"blocks": [
                    {"id": block_a, "basis": "mirror_upright", "appearances": {"elevation": ["panel", "glass"]}},
                    {"id": block_b, "basis": "mirror_upright", "appearances": {"elevation": ["hidden"]}},
                ]}}
        dims = {"width": {"value_mm": 600, "method": "printed_dimension"},
                "height": {"value_mm": 900, "method": "printed_dimension"},
                "depth": {"value_mm": 25, "method": "scaled_projection", "from": "rear face of mounting panel"}}
        inventory = {"objects": {obj_id: {"items": [
            {"id": block_a, "kind": "block", "children": [{"id": "mirror", "role": "mirror", "quantity": 1,
             "source_refs": [{"view_id": "elevation", "candidate_id": "glass"}]}]},
            {"id": block_b, "kind": "block", "children": []},
            {"id": "toe-kick", "kind": "standalone", "role": "plinth"},
        ]}}}
        inputs = {"input_id": "i", "input_payload": {"run_id": "r", "company_id": "c",
                  "object": {"object_id": obj_id, "quantity": 1},
                  "evidence": {"ocr_blocks": [{"block_ref": "schedule", "text":
                    "Carcass material: MDF 19 mm\nFacade material: Plywood 21 mm, stain and polyurethane"}]}}}

        def compute():
            parts = {"objects": {obj_id: {"blocks": [{"block_id": i, "parts": []} for i in (block_a, block_b)],
                     "shared_parts": [{"id": "toe-kick", "parts": [{"role": "plinth_front", "quantity": 1,
                     "material_hint": "plinth", "dimensions": {"length": dimension(1200, "measured"),
                       "width": dimension(90, "measured"), "thickness": dimension(17, "default")}}]}]}}}
            add_source_casework_parts(parts, inventory, {"objects": {obj_id: plan}},
                {"objects": {obj_id: {"blocks": [{"block_id": i, "measurements": dims} for i in (block_a, block_b)]}}},
                input_rows=[inputs], detection={"objects": [{"object_id": obj_id, "input_id": "i"}]})
            scopes = parts["objects"][obj_id]
            rows = [{**p, "owner_id": s.get("block_id") or s["id"]}
                    for s in [*scopes["blocks"], *scopes["shared_parts"]]
                    for p in s["parts"] if p["role"] != "mirror_glass"]
            facts = build_cb_material_demand(parts_report={"stage": "Parts Check", "objects": {obj_id: {"parts": rows}}},
                input_row=inputs, allowed_material_families={"plywood", "mdf_hdf", "melamine_faced_particleboard"})
            return rows, facts["materials"]

        rows, materials = compute()
        self.assertEqual([(m["family"], m["specification"]["thickness_mm"]) for m in materials],
                         [("plywood", 21), ("mdf_hdf", 19), ("plywood", 21)])
        self.assertEqual(rows[0]["material_note"]["refs"], ["elevation:A8", "elevation:panel"])
        self.assertEqual(rows[0]["dimensions"]["thickness"]["basis"], "inherited_facade_stock")
        self.assertEqual(rows[-1]["material_basis"], "inherited_facade_stock")

        callout["source_text"] = "Plywood 24 mm, stain and polyurethane"
        self.assertEqual(compute()[1][0]["specification"]["thickness_mm"], 24)
        callout["tips"][0]["contours"] = ["glass"]
        rows, materials = compute()
        self.assertEqual(rows[0]["material_basis"], "inherited_carcass_stock")
        self.assertEqual(materials[0]["family"], "mdf_hdf")

    def test_stock_notes_keep_explicit_measurements_and_reject_conflicts(self):
        row = {"input_id": "i", "input_payload": {
            "object": {"object_id": "o"},
            "evidence": {"ocr_blocks": [{"block_ref": "note", "text":
                "1. Kapnychbui Mamepuan: Phanepe 16 MM.\n"
                "2. Фасадны мамершал: Фанера 18 мм.\n"
                "3. Front offset: 5 mm.\n"
                "4. Carcass material: 200 x 300 x 17 mm."}]}}}
        sources = {"o": {"input_id": "i"}}
        notes = _stock_notes([row], sources)["o"]
        self.assertEqual({role: value["mm"] for role, value in notes.items()}, {"carcass": 16, "facade": 18})
        self.assertEqual(notes["carcass"]["refs"], ["note"])
        row["input_payload"]["evidence"]["ocr_blocks"].append(
            {"block_ref": "other", "text": "Carcass material: 19 mm plywood."})
        self.assertNotIn("carcass", _stock_notes([row], sources)["o"])
        self.assertFalse(_stock_notes([row], {"o": {"input_id": "another"}}))

    def test_stock_role_ocr_variants_at_and_around_the_accepted_boundary(self):
        for label, accepted in (
            ("KapnycHbI", True),  # Saved Ada OCR: the 16 mm value is present.
            ("KapnycH", True),    # Exactly the owner-approved 0.75 boundary.
            ("KapnycHl", False),  # Below the boundary, not a stock-role match.
            ("Каркасный", False),
        ):
            with self.subTest(label=label):
                row = {"input_id": "i", "input_payload": {
                    "object": {"object_id": "o"},
                    "evidence": {"ocr_blocks": [{"block_ref": "note", "text":
                        f"1. {label} Mamepuan: Phanepe 6epe3oBa 16 MM. (Macno)\n"
                        "2. Фасадны мамершал: Фанера 18 мм."}]}}}
                notes = _stock_notes([row], {"o": {"input_id": "i"}})["o"]
                self.assertEqual("carcass" in notes, accepted)
                self.assertEqual(notes["facade"]["mm"], 18)
                if accepted:
                    self.assertEqual(notes["carcass"]["mm"], 16)
                    self.assertEqual(notes["carcass"]["refs"], ["note"])

    def test_glass_box_above_pull_out_shelf_has_lid_and_four_walls(self):
        width, depth, height, thickness = (
            dimension(value, "test") for value in (544, 300, 123, 4)
        )
        rows = glass_box_parts(width, depth, height, thickness, scope_id="box", ref="V1:C1",
                               planes=("front", "back", "left", "right", "top"))
        self.assertEqual({row["role"]: row["quantity"] for row in rows},
                         {"glass_box_lid": 1, "glass_box_long_wall": 2, "glass_box_end_wall": 2})
        self.assertEqual([[d["mm"] for d in row["dimensions"].values()] for row in rows],
                         [[544, 119, 4], [292, 119, 4], [544, 300, 4]])
        self.assertTrue(all(row["inventory_item_id"] == "box" for row in rows))

    def test_source_display_glass_requires_distinct_shelves_for_each_arrow(self):
        zone = {"id": "zone", "role": "glass_box", "quantity": None, "source_refs": [{
            "view_id": "V1", "annotation_id": "A1", "source_text": "Витрина / Стекло",
            "tips": [{"xy_px": [15, 18]}, {"xy_px": [25, 18]}],
        }]}
        block = {"kind": "block", "id": "B1", "children": [zone]}
        inventory = {"objects": {"o": {"items": [block]}}}
        scope = {"block_id": "B1", "parts": []}
        parts = {"objects": {"o": {"blocks": [scope]}}}
        faces = [{"role": "pull_out_shelf", "view_id": "V1", "candidate_id": cid,
                  "bbox_px": box} for cid, box in [("C1", [10, 20, 30, 30]), ("C2", [40, 20, 60, 30])]]
        analyze = {"objects": {"o": {"front": {"faces": faces},
                                     "planner": {"blocks": [{"id": "B1", "members": ["C1", "C2"]}]}}}}
        add_source_display_glass_parts(parts, inventory, analyze)
        self.assertEqual(scope["parts"], [])
        zone["source_refs"][0]["tips"][1]["xy_px"] = [45, 18]
        reviewed = {
            "o:B1:V1:C1": {"form": "box", "planes": ["front", "back", "left", "right"]},
            "o:B1:V1:C2": {"form": "box", "planes": ["front", "back", "left", "right", "top", "bottom"]},
        }
        add_source_display_glass_parts(parts, inventory, analyze, reviewed=reviewed)
        add_source_display_glass_parts(parts, inventory, analyze, reviewed=reviewed)
        self.assertEqual(zone["quantity"], 2)
        self.assertTrue(scope["construction_pending"])
        self.assertEqual(sum(row["quantity"] for row in scope["parts"] if row["instance_ref"] == "V1:C1"), 4)
        self.assertEqual(sum(row["quantity"] for row in scope["parts"] if row["instance_ref"] == "V1:C2"), 6)
        self.assertEqual(sum(row.get("assembly_quantity") or 0 for row in scope["parts"]), 2)
        self.assertEqual({row["instance_ref"] for row in scope["parts"]}, {"V1:C1", "V1:C2"})
        self.assertTrue(all(row["dimensions"]["length"]["mm"] is None for row in scope["parts"]))

    def test_glass_footprint_uses_only_its_own_measured_shelf(self):
        zone = {"id": "zone", "role": "glass_box", "quantity": None, "source_refs": [{
            "view_id": "V1", "annotation_id": "A1", "source_text": "Витрина / Стекло",
            "tips": [{"xy_px": [15, 18]}],
        }]}
        inventory = {"objects": {"o": {"items": [{"kind": "block", "id": "B1", "children": [zone]}]}}}
        scope = {"block_id": "B1", "parts": [{"role": "pull_out_shelf", "instance_ref": "V1:C1",
                 "dimensions": {"length": dimension(544, "scaled_projection", ["width-note"]),
                                "width": dimension(300, "scaled_projection", ["depth-note"])}}]}
        parts = {"objects": {"o": {"blocks": [scope]}}}
        analyze = {"objects": {"o": {
            "front": {"faces": [{"role": "pull_out_shelf", "view_id": "V1", "candidate_id": "C1",
                                 "bbox_px": [10, 20, 30, 30]}]},
            "planner": {"blocks": [{"id": "B1", "members": ["C1"]}]},
        }}}
        add_source_display_glass_parts(parts, inventory, analyze, reviewed={
            "o:B1:V1:C1": {"form": "box", "planes": ["front", "back", "left", "right", "top"]},
        })
        shelf, long_wall, end_wall, lid = scope["parts"]
        self.assertEqual((shelf["role"], lid["role"]), ("pull_out_shelf", "glass_box_lid"))
        self.assertEqual(lid["instance_ref"], shelf["instance_ref"])
        self.assertEqual([d["mm"] for d in lid["dimensions"].values()], [544, 300, 4])
        self.assertEqual(lid["dimensions"]["length"]["basis"], "construction_assumption")
        self.assertEqual(lid["dimensions"]["width"]["refs"], ["depth-note"])
        self.assertIsNone(long_wall["dimensions"]["width"]["mm"])
        self.assertIsNone(end_wall["dimensions"]["width"]["mm"])

    def test_power_supply_uses_headroom_and_steps_up_over_five_metres(self):
        self.assertEqual([power_supply_watts(length, 6) for length in (1000, 5000, 5001, 6000, 7000)],
                         [40, 40, 50, 50, 60])
        self.assertEqual(power_supply_watts(5000, 12), 80)

    def test_compatible_circuits_share_coils_with_real_cut_lengths(self):
        circuits = [
            {"kelvin": k, "watts_per_m": 6, "segment_length_mm": n, "segments": 1, "circuit_id": ident}
            for k, n, ident in [(3000, 2000, "a"), (3000, 3000, "b"), (4000, 1000, "c")]
        ]
        warm, neutral = _coils(circuits)
        self.assertEqual((warm["quantity"], warm["remaining_mm_by_coil"]), (1, [0]))
        self.assertEqual((neutral["quantity"], neutral["remaining_mm_by_coil"]), (1, [4000]))
        pieces = [{**circuits[0], "segment_length_mm": 3000, "segments": 3}]
        self.assertEqual(_coils(pieces)[0]["quantity"], 3)

    def test_lighting_temperature_follows_source_and_conflicts_stay_open(self):
        readings = lighting_temperature_readings({"source_refs": [
            {"page": 1, "view_id": "V1", "annotation_id": "A1", "source_text": "Подсветка LED 3000"},
            {"page": 1, "view_id": "V1", "annotation_id": "A2", "source_text": "LED 4000 K"},
            {"page": 2, "view_id": "V2", "source_text": None, "evidence": "Assume 'LED 5000'"},
            {"page": 2, "view_id": "V2", "source_text": "LED 3000 lm"},
            {"page": 3, "view_id": "V3", "evidence": "Printed 'LED 2700' near the edge."},
        ]})
        self.assertEqual([row["kelvin_values"] for row in readings], [[3000], [4000], [2700]])
        self.assertEqual(readings[-1]["basis"], "archived_callout_transcription")
        circuits = [
            {"id": "a", "temperature_source_views": ["V1"], "temperature_source_annotation": "A2"},
            {"id": "b", "temperature_source_views": ["V1"]},
            {"id": "c", "temperature_source_views": ["V2"]},
        ]
        for circuit in circuits:
            circuit.update(mirror_id="m", refs=[], passes=1)
        rows, lengths = _lighting(circuits, {"m": {"height": dimension(1500, "test")}}, {}, 6, "o", readings)
        strips = [row for row in rows if row["role"] == "led_strip_run"]
        self.assertEqual([row["colour_temperature_k"] for row in strips], [4000, None, None])
        self.assertEqual([row["colour_temperature_status"] for row in strips],
                         ["source_reading", "temperature_conflict", "temperature_pending"])
        self.assertEqual([row["kelvin"] for row in _coils(lengths)], [4000])


def test_drawer_stack_does_not_define_vertical_bay_partitions():
    from use_cases.estimation_display_parts import _visible_bay_count
    assert _visible_bay_count([{"bbox_px":[10,y,100,y+15]} for y in (0,20,40,60)])==1
    assert _visible_bay_count([{"bbox_px":[x,0,x+20,100]} for x in (0,25,50,75)])==4


def test_glazing_caption_partition_does_not_create_box_walls():
    from use_cases.estimation_display_parts import add_source_display_glass_parts
    def compile(groups):
        faces=[{"role":"pull_out_shelf","view_id":"V1","candidate_id":cid,"bbox_px":box}
               for cid,box in [("C1",[10,20,30,30]),("C2",[40,20,60,30])]]
        zones=[{"id":"zone"+str(i),"role":"glazed_zone","source_refs":[{"view_id":"V1","annotation_id":"A"+str(i),
                "tips":[{"xy_px":xy} for xy in tips]}]} for i,tips in enumerate(groups)]
        inventory={"objects":{"one":{"items":[{"id":"B1","kind":"block","children":zones}]}}}
        scope={"block_id":"B1","parts":[]}
        parts={"objects":{"one":{"blocks":[scope]}}}
        analyze={"objects":{"one":{"front":{"faces":faces},"planner":{"blocks":[{"id":"B1","members":["C1","C2"]}]}}}}
        reviewed={"one:B1:V1:"+cid:{"form":"panel"} for cid in ("C1","C2")}
        add_source_display_glass_parts(parts,inventory,analyze,reviewed=reviewed)
        return sorted((p["role"],p["quantity"],p["instance_ref"]) for p in scope["parts"])
    a=compile([[[15,18],[45,18]]]);b=compile([[[15,18]],[[45,18]]])
    assert a==b==[("glass_panel",1,"V1:C1"),("glass_panel",1,"V1:C2")]


def test_native_raised_return_distinguishes_a_box_from_a_flat_shelf():
    from tools.estimation_glazing_geometry import _return_evidence, reconcile_glazing_construction

    shelf = {"bbox": [10, 40, 110, 50], "polygon": [[10, 40], [110, 40], [110, 50], [10, 50]]}
    flat = [(1, 1, ((10, 40), (110, 40))), (2, 1, ((110, 40), (80, 33)))]
    raised = flat + [(3, 1, ((110, 40), (110, 20))), (4, 1, ((110, 20), (80, 13))),
                     (5, 1, ((80, 33), (80, 13))), (6, 1, ((110, 20), (10, 20)))]
    assert _return_evidence(shelf, flat) is None
    proof = _return_evidence(shelf, raised)
    assert proof["return_height_px"] == 20

    targets = dict.fromkeys(("open", "closed", "plain", "unclear"))
    panel = {"form": "panel", "planes": []}
    closed = {"form": "box", "planes": ["front", "back", "left", "right", "top", "bottom"]}
    reviewed = {"open": panel, "closed": closed, "plain": panel}
    geometry = {target: {**proof, "view_id": "view-a"} for target in ("open", "closed")}
    result = reconcile_glazing_construction(targets, reviewed, geometry)
    assert result["open"]["planes"] == ["front", "back", "left", "right"]
    assert result["open"]["basis"] == "preliminary_open_rim_on_support"
    assert result["closed"]["planes"] == closed["planes"]
    assert result["plain"] == panel
    assert result["unclear"]["form"] == "unresolved"
