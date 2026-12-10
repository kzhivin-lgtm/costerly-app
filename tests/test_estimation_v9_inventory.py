import unittest

from use_cases.estimation_object_inventory import build_object_inventory, reconcile_object_inventory
from use_cases.estimation_v9_inventory import (
    apply_source_findings, bind_native_components, check_inventory, check_parts, include_standalone_parts_scopes,
)


def source(page, box, *, role="lighting", scope="standalone", stage="inventory_check"):
    return {"stage": stage, "role": role, "scope": scope,
            "source": {"page": page, "bbox_normalized": box, "evidence": "drawing evidence"}}


class TestEstimation9Inventory(unittest.TestCase):
    def setUp(self):
        self.views = [
            {"view_id": "V1", "object_id": "o", "page": 1, "bbox_normalized": [.1, .1, .9, .9]},
            {"view_id": "V2", "object_id": "o", "page": 2, "bbox_normalized": [.1, .1, .9, .9]},
        ]
        self.analyze = {"source_audit_sha256": "test", "islands": {"V1": "Front elevation", "V2": "Top view"},
                        "objects": {"o": {"front": {"faces": []}, "planner": {"blocks": []}}}}
        self.draft = build_object_inventory(self.analyze, self.views, page_count=2)

    def test_review_attaches_same_target_and_keeps_cross_view_identity_open(self):
        box = [.25, .3, .55, .4]
        apply_source_findings(self.draft, self.views, [source(1, box, role="mirror", stage="front")])
        checked = check_inventory(self.draft, self.views, [
            {"page": 1, "status": "reviewed", "findings": [
                source(1, [.26, .3, .55, .4], role="mirror"),
                source(1, [.3, .5, .6, .6], role="worktop"),
            ]},
            {"page": 2, "status": "reviewed", "findings": [
                source(2, box, role="mirror"),
                source(2, [.91, .2, .98, .3], role="mirror"),
            ]},
        ])
        self.assertEqual([row["role"] for row in checked["objects"]["o"]["items"]], ["mirror", "worktop"])
        self.assertEqual(len(checked["objects"]["o"]["items"][0]["source_refs"]), 2)
        self.assertEqual(len(self.draft["objects"]["o"]["items"]), 1)
        self.assertEqual([row["status"] for row in checked["objects"]["o"]["source_review_findings"]],
                         ["assigned", "assigned", "assigned", "identity_pending"])
        self.assertEqual(checked["unassigned_source_findings"][0]["status"], "view_ownership_pending")
        self.assertEqual(checked["source_coverage"], "reviewed_with_open_findings")

    def test_plinth_and_lighting_keep_object_level_sources(self):
        for role in ("plinth", "lighting"):
            apply_source_findings(self.draft, self.views, [
                source(1, [.2, .2, .4, .4], role=role), source(2, [.4, .4, .6, .6], role=role),
            ])
        plinth, lighting = self.draft["objects"]["o"]["items"]
        self.assertEqual(plinth["quantity"], 1)
        self.assertEqual(plinth["unit"], "set")
        self.assertIsNone(lighting["quantity"])
        self.assertEqual([len(item["source_refs"]) for item in (plinth, lighting)], [2, 2])

    def test_located_plinth_at_the_cabinet_base_is_one_object_level_kit(self):
        apply_source_findings(self.draft, self.views, [
            source(1, None, role="plinth", scope="block_member", stage="front"),
            source(1, [.2, .7, .8, .8], role="plinth", scope="block_member", stage="front"),
            source(2, [.22, .68, .75, .82], role="plinth", scope="block_member", stage="front"),
        ])
        obj = self.draft["objects"]["o"]
        plinth, = obj["items"]
        self.assertEqual((plinth["id"], plinth["quantity"], plinth["unit"]), ("plinth-kit", 1, "set"))
        self.assertEqual(len(plinth["source_refs"]), 2)

    def test_plinth_with_invalid_coordinates_keeps_its_owned_view(self):
        owned = source(1, None, role="plinth", scope="block_member", stage="front")
        owned["source"].update(view_id="V1", localization_issue="invalid_source_target_coordinates")
        foreign = source(1, None, role="plinth", scope="block_member", stage="front")
        foreign["source"]["view_id"] = "other"
        apply_source_findings(self.draft, self.views, [owned, foreign])
        item, = self.draft["objects"]["o"]["items"]
        self.assertEqual(item["id"], "plinth-kit")
        self.assertEqual(item["source_refs"], [owned["source"]])
        self.assertEqual(len(self.draft["unassigned_source_findings"]), 1)

    def test_native_hook_recovery_requires_a_named_row(self):
        import pymupdf
        from use_cases.estimation_native_casework import recover_named_coat_hooks

        with pymupdf.open() as pdf:
            page = pdf.new_page(width=200, height=300)
            for x in (65, 80, 95):
                page.draw_circle((x, 110), 4)
                page.draw_circle((x, 110), 1.5)
            views = {view["view_id"]: view for view in self.views[:1]}
            recover_named_coat_hooks(self.draft, views, pdf)
            self.assertEqual(self.draft["objects"]["o"]["items"], [])
            finding = source(1, None, role="other_component", scope="block_member", stage="front")
            finding["source"].update(view_id="V1", source_text="וו תלייה למעילים")
            apply_source_findings(self.draft, views.values(), [finding])
            recover_named_coat_hooks(self.draft, views, pdf)
            recover_named_coat_hooks(self.draft, views, pdf)
            self.assertEqual([(item["role"], item["quantity"]) for item in self.draft["objects"]["o"]["items"]],
                             [("coat_hook", 1)] * 3)

    def test_distinct_native_plan_runs_allow_two_worktops(self):
        view = self.views[1]
        view.update(width=100, height=100, candidates=[
            {"id": "C1", "bbox": [10, 20, 40, 40]}, {"id": "C2", "bbox": [60, 20, 90, 40]},
        ])
        apply_source_findings(self.draft, self.views, [
            source(2, [.18, .26, .42, .42], role="worktop"),
            source(2, [.58, .26, .82, .42], role="worktop"),
        ])
        self.assertEqual([item["role"] for item in self.draft["objects"]["o"]["items"]],
                         ["worktop", "worktop"])

    def test_coat_hooks_are_counted_once_from_individual_observations(self):
        first = [.20, .20, .21, .21]
        findings = [
            source(1, first, role="coat_hook", scope="block_member", stage="front"),
            source(1, first, role="coat_hook", scope="block_member"),
            source(1, [.22, .20, .23, .21], role="coat_hook", scope="block_member"),
            source(2, first, role="coat_hook", scope="block_member"),
            source(1, None, role="coat_hook", scope="unclear"),
        ]
        apply_source_findings(self.draft, self.views, findings)
        obj = self.draft["objects"]["o"]
        self.assertEqual([(item["role"], item["quantity"]) for item in obj["items"]],
                         [("coat_hook", 1), ("coat_hook", 1)])
        self.assertEqual(obj["source_review_findings"][-1]["status"], "identity_pending")
        self.assertEqual(self.draft["unassigned_source_findings"][0]["status"], "view_ownership_pending")

        from use_cases.estimation_cb_material_demand import calculate_cb_materials
        from use_cases.estimation_display_parts import add_source_casework_parts

        parts = {"stage": "CB Parts", "source_audit_sha256": "test", "objects": {"o": {
            "blocks": [], "shared_parts": [],
        }}}
        include_standalone_parts_scopes(parts, self.draft)
        add_source_casework_parts(parts, self.draft, self.analyze, {"objects": {"o": {"blocks": []}}})
        family = "hardware_storage_system"
        catalog = {"company_id": "workshop", "families": [family], "catalogs": {
            "material_families": [{"family_id": family, "family_code": family, "active": True}],
            "material_pricing_policies": [{"family_id": family, "pricing_key_attribute_codes": [],
                                           "purchase_format_policy": "not_required", "active": True}],
            "reference_positions": [
                {"reference_position_id": ident, "family_code": family, "canonical_name": name,
                 "specifications": specs, "prices": [{"model_price_id": ident, "status": "active",
                    "currency": "ILS", "price_scope": "retail_package", "unit": "ea", "price_typical": price}]}
                for ident, name, specs, price in (
                    ("coat-hook", "Coat hook", {"model_series": "coat hook"}, 15),
                    ("rail", "Wardrobe rail", {}, 10),
                )
            ],
        }}
        input_row = {"input_id": "input-1", "input_payload": {
            "company_id": "workshop", "run_id": "run-1", "object": {"object_id": "o", "quantity": 1},
        }}
        inventory_with_parts = reconcile_object_inventory(self.draft, parts)
        report = check_parts(self.analyze, inventory_with_parts, parts)
        result = calculate_cb_materials(parts_report=report, input_rows=[input_row], catalog_context=catalog)
        line, = result["material_plan"]["lines"]
        self.assertEqual((line["display_name"], line["authority"], line["purchase_quantity"], line["total_cost"]),
                         ("Coat hook", "israel_reference", 2, 30))

    def test_two_native_glass_boxes_stay_inside_their_block(self):
        view = self.views[0]
        view.update(width=100, height=100, candidates=[
            {"id": "C1", "bbox": [10, 20, 40, 40]}, {"id": "C2", "bbox": [60, 20, 90, 40]},
        ])
        self.analyze["objects"]["o"]["planner"]["blocks"] = [
            {"id": "B1", "basis": "display", "appearances": {"V1": ["C1", "C2"]}},
        ]
        draft = build_object_inventory(self.analyze, self.views, page_count=2)
        apply_source_findings(draft, self.views, [
            source(1, [.18, .26, .42, .42], role="glass_box", scope="block_member"),
            source(1, [.58, .26, .82, .42], role="glass_box", scope="block_member"),
            source(2, [.18, .26, .42, .42], role="glass_box", scope="block_member"),
        ])
        obj = draft["objects"]["o"]
        block, = obj["items"]
        self.assertEqual([item["id"] for item in block["children"]], ["glass-box:V1:C1", "glass-box:V1:C2"])
        self.assertEqual(obj["source_review_findings"][-1]["status"], "ownership_pending")

    def test_mirror_and_glazing_are_nested_in_the_block(self):
        obj = self.analyze["objects"]["o"]
        obj["front"]["faces"] = [{"role": "mirror", "view_id": "V1", "candidate_id": "C1"}]
        obj["planner"]["blocks"] = [{"id": "B1", "basis": "test", "appearances": {"V1": ["C1"]},
            "envelopes": {"V1": {"polygons_px": [[[0, 0], [10, 0], [10, 10], [0, 10]]]}}}]
        obj["planner"]["component_callouts"] = [
            {"id": "V1:A1", "annotation_id": "A1", "view_id": "V1", "role": "glazed_zone",
             "tips": [{"xy_px": [4, 4]}, {"xy_px": [6, 5]}]},
            {"id": "V1:A2", "annotation_id": "A2", "view_id": "V1", "role": "glazed_zone",
             "tips": [{"xy_px": [4, 4]}, {"xy_px": [14, 5]}]},
        ]
        draft = build_object_inventory(self.analyze, self.views, page_count=2)
        bind_native_components(draft, self.analyze)
        block, = draft["objects"]["o"]["items"]
        mirror, glazing, partial_glazing = block["children"]
        self.assertEqual(mirror["attached_block_ids"], ["B1"])
        self.assertEqual(mirror["quantity"], 1)
        self.assertEqual(glazing["id"], "glazing:V1:A1")
        self.assertIsNone(glazing["quantity"])
        self.assertEqual(partial_glazing["id"], "glazing:V1:A2")
        self.assertEqual(partial_glazing["source_refs"][0]["tips"], [{"xy_px": [4, 4]}])
        self.assertEqual(draft["objects"]["o"]["observations"][-1]["status"], "ownership_pending")
        bind_native_components(draft, self.analyze)
        self.assertEqual(len(block["children"]), 3)

    def test_glazing_callout_keeps_resolved_tips_with_their_distinct_owners(self):
        def frame(left, right):
            return {"V1": {"polygons_px": [[[left, 0], [right, 0], [right, 10], [left, 10]]]}}

        planner = self.analyze["objects"]["o"]["planner"]
        planner["blocks"] = [{"id": bid, "basis": "test", "envelopes": frame(left, right)}
                             for bid, left, right in (("B1", 0, 10), ("B2", 20, 30))]
        planner["component_callouts"] = [{
            "id": "V1:A1", "annotation_id": "A1", "view_id": "V1", "role": "glazed_zone",
            "tips": [{"xy_px": [4, 4]}, {"xy_px": [24, 4]}, {"xy_px": [40, 4]}],
        }]
        draft = build_object_inventory(self.analyze, self.views, page_count=2)
        bind_native_components(draft, self.analyze)
        first, second = draft["objects"]["o"]["items"]
        for block, x in ((first, 4), (second, 24)):
            child, = block["children"]
            self.assertEqual(child["id"], f"glazing:V1:A1:{block['id']}")
            self.assertEqual(child["source_refs"][0]["tips"], [{"xy_px": [x, 4]}])
        observation = draft["objects"]["o"]["observations"][-1]
        self.assertEqual(observation["status"], "ownership_pending")
        self.assertEqual(len(observation["source"]["tips"]), 3)

    def test_lighting_ownership_requires_a_continuous_contour_to_span_blocks(self):
        from use_cases.estimation_lighting_ownership import resolve_lighting_ownership

        def rectangle(left, right):
            return [[left, 0], [right, 0], [right, 100], [left, 100]]

        blocks = [{"id": block, "basis": "display", "envelopes": {"V1": {"polygons_px": [rectangle(a, b)]}}}
                  for block, a, b in (("B1", 0, 48), ("B2", 52, 100))]
        self.analyze["objects"]["o"]["planner"]["blocks"] = blocks
        view_index = {view["view_id"]: {**view, "width": 100, "height": 100, "candidates": []}
                      for view in self.views}
        geometry = {"objects": {"o": {"blocks": [
            {"block_id": row["id"], "measurements": {}} for row in blocks
        ]}}}
        for continuous in (False, True):
            with self.subTest(continuous=continuous):
                planner = self.analyze["objects"]["o"]["planner"]
                planner["component_callouts"] = [{
                    "id": "V1:A1", "view_id": "V1", "annotation_id": "A1", "role": "lighting",
                    "source_text": "LED 4000",
                    "tips": [{"xy_px": [x, 50], "contours": ["strip"] if continuous else []} for x in (25, 75)],
                }]
                view_index["V1"]["candidates"] = [{"id": "strip", "bbox": [20, 49, 80, 51]}] if continuous else []
                draft = build_object_inventory(self.analyze, self.views, page_count=2)
                bind_native_components(draft, self.analyze)
                apply_source_findings(draft, view_index.values(), [])
                resolve_lighting_ownership(draft, self.analyze, geometry, view_index)
                obj = draft["objects"]["o"]
                if continuous:
                    shared, = [item for item in obj["items"] if item["role"] == "lighting"]
                    self.assertEqual(shared["attached_block_ids"], ["B1", "B2"])
                    self.assertEqual(shared["continuous_contour_id"], "strip")
                    self.assertEqual(shared["quantity"], 1)
                    self.assertTrue(all(not item["children"] for item in obj["items"]))
                else:
                    self.assertEqual([item["id"] for item in obj["items"]], ["B1", "B2"])
                    self.assertEqual([item["children"][0]["kelvin_values"] for item in obj["items"]], [[4000], [4000]])
                self.assertEqual(obj["observations"][0]["status"], "assigned")

    def test_lighting_with_distinct_physical_target_is_kept_separate_at_same_temperature(self):
        from use_cases.estimation_lighting_ownership import resolve_lighting_ownership

        blocks = [{"id": name, "basis": "display", "envelopes": {
            view: {"polygons_px": [[[a, 0], [b, 0], [b, 95], [a, 95]]]} for view in ("V1", "V2")}}
            for name, a, b in (("A", 0, 45), ("B", 55, 100))]
        planned = self.analyze["objects"]["o"]["planner"]
        planned["blocks"] = blocks
        planned["component_callouts"] = [
            {"id": "V1:A1", "annotation_id": "A1", "view_id": "V1", "role": "lighting",
             "source_text": "LED 3500", "tips": [{"xy_px": [20, 30]}]},
            {"id": "V2:A2", "annotation_id": "A2", "view_id": "V2", "role": "lighting",
             "source_text": "LED 3500 along top panel", "tips": [{"xy_px": [15, 40]}, {"xy_px": [75, 40]}]},
        ]
        draft = build_object_inventory(self.analyze, self.views, page_count=2)
        bind_native_components(draft, self.analyze)
        views = {v["view_id"]: {**v, "width": 100, "height": 100, "candidates": []} for v in self.views}
        apply_source_findings(draft, views.values(), [])
        geometry = {"objects": {"o": {"blocks": [{"block_id": b["id"], "measurements": {}} for b in blocks]}}}
        resolve_lighting_ownership(draft, self.analyze, geometry, views)
        a, b = draft["objects"]["o"]["items"]
        self.assertEqual(len(a["children"]), 2)
        self.assertEqual(len(b["children"]), 1)
        for block, x in ((a, 15), (b, 75)):
            run, = [row for row in block["children"] if row.get("route_target") == "top_panel"]
            self.assertEqual(run["source_refs"][0]["tips"], [{"xy_px": [x, 40]}])

    def test_failed_page_and_missing_standalone_parts_remain_open(self):
        checked = check_inventory(self.draft, self.views, [
            {"page": 1, "status": "reviewed", "findings": [source(1, [.25, .3, .55, .4])]},
            {"page": 2, "status": "review_failed", "error": "unavailable", "findings": []},
        ])
        self.assertEqual(checked["source_coverage"], "incomplete_page_review")
        parts = {"source_audit_sha256": "test", "objects": {"o": {"blocks": [], "shared_parts": []}}}
        include_standalone_parts_scopes(parts, checked)
        report = check_parts(self.analyze, reconcile_object_inventory(checked, parts), parts)
        self.assertEqual(len(parts["objects"]["o"]["shared_parts"]), 1)
        self.assertEqual(report["objects"]["o"]["status"], "gaps_found")
        self.assertEqual({item["reason"] for item in report["objects"]["o"]["inventory_issues"]},
                         {"pending_decomposition", "quantity_pending"})

    def test_omitted_page_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "one review record"):
            check_inventory(self.draft, self.views, [{"page": 1, "status": "reviewed", "findings": []}])

    def test_review_reads_every_original_sheet_and_retains_unlocalized_evidence(self):
        import pymupdf
        from tools.estimation_v9_source_review import review_original_sheets

        called = []

        def invoke(stage, params, bind):
            called.append(stage)
            self.assertEqual(params["output_config"]["format"]["type"], "json_schema")
            schema = params["output_config"]["format"]["schema"]
            self.assertIn("source_text", schema["properties"]["findings"]["items"]["required"])
            self.assertEqual(len(params["messages"][0]["content"]), 2)
            if stage.endswith("002"):
                raise RuntimeError("unavailable")
            return bind({"findings": [
                {"role": "lighting", "scope": "block_member", "bbox": [0, 0, 1200, 50],
                 "evidence": "LED callout with uncertain location", "source_text": "LED 3000"},
            ]})

        def request(system, content, *, max_tokens):
            return {"messages": [{"content": content}], "output_config": {}}

        with pymupdf.open() as doc:
            doc.new_page()
            doc.new_page()
            reviews = review_original_sheets(doc, invoke, request, lambda x: x, lambda png: png)
        self.assertEqual(called, ["v9-inventory-page-001", "v9-inventory-page-002"])
        self.assertEqual([row["status"] for row in reviews], ["reviewed", "review_failed"])
        result = check_inventory(self.draft, self.views, reviews)
        unresolved, = result["unassigned_source_findings"]
        self.assertEqual(unresolved["source"]["localization_issue"], "invalid_source_target_coordinates")
        self.assertEqual(unresolved["source"]["source_text"], "LED 3000")
        self.assertEqual(unresolved["source"]["page"], 1)

    def test_parts_check_flags_same_physical_reference_across_scopes(self):
        block_rows = [{"id": ident, "basis": "test", "appearances": {}} for ident in ("B1", "B2")]
        self.analyze["objects"]["o"]["planner"]["blocks"] = block_rows
        draft = build_object_inventory(self.analyze, self.views, page_count=2)
        checked = check_inventory(draft, self.views, [
            {"page": page, "status": "reviewed", "findings": []} for page in (1, 2)
        ])
        row = {"role": "drawer_front", "instance_ref": "V1:C01", "dimensions": {}}
        envelope = {
            "width": {"mm": 1200, "basis": "printed_dimension", "refs": ["V1-D01"]},
            "depth": {"mm": None, "basis": "unresolved", "refs": []},
        }
        parts = {"source_audit_sha256": "test", "objects": {"o": {
            "blocks": [{"block_id": block["id"], "parts": [row]} for block in block_rows], "shared_parts": [],
        }}}
        parts["objects"]["o"]["blocks"][0]["envelope"] = envelope
        parts["objects"]["o"]["blocks"][0]["quantity"] = 2
        report = check_parts(self.analyze, reconcile_object_inventory(checked, parts), parts)
        self.assertEqual(report["objects"]["o"]["blocks"][0]["envelope"], envelope)
        self.assertNotIn("envelope", report["objects"]["o"]["blocks"][1])
        first, second = report["objects"]["o"]["parts"]
        self.assertEqual(first["scope_quantity"], 2)
        self.assertNotIn("scope_quantity", second)
        self.assertEqual(report["objects"]["o"]["inventory_issues"], [
            {"role": "drawer_front", "source_ref": "V1:C01", "reason": "duplicate_part_evidence"},
        ])


    def test_represented_carcass_does_not_hide_missing_recognized_front_part(self):
        obj = self.analyze["objects"]["o"]
        obj["front"]["faces"] = [{"view_id":"V1", "candidate_id":"shelf", "role":"pull_out_shelf"}]
        obj["planner"]["blocks"] = [{"id":"B1", "basis":"test", "appearances":{"V1":["shelf"]}}]
        draft = build_object_inventory(self.analyze, self.views, page_count=2)
        checked = check_inventory(draft,self.views,[{"page":p,"status":"reviewed","findings":[]} for p in (1,2)])
        parts = {"source_audit_sha256":"test", "objects":{"o":{
            "blocks":[{"block_id":"B1", "parts":[{"role":"carcass_side", "dimensions":{}}]}],"shared_parts":[]}}}
        report = check_parts(self.analyze,reconcile_object_inventory(checked,parts),parts)["objects"]["o"]
        self.assertIn({"source_ref":"V1:shelf", "role":"pull_out_shelf", "reason":"front_part_pending_decomposition", "scope_ids":["B1"]},report["inventory_issues"])
        self.assertEqual(report["front_part_dispositions"][0]["status"],"pending_decomposition")


def test_grouped_hook_reading_retains_literal_count_without_native_symbol_recipe():
    from tools.estimation_v9_source_review import bind_findings,FRONT_ROLES
    view={"view_id":"V1","object_id":"one","page":1,"bbox_normalized":[0,0,1,1]}
    raw={"findings":[{"role":"coat_hook","scope":"block_member","bbox":[100,100,600,200],
        "evidence":"Repeated clothes fittings","source_text":"8 coat hooks","quantity":8,
        "quantity_basis":"printed_count"}]}
    finding,=bind_findings(raw,page=1,roles=FRONT_ROLES,stage="front",view=view)
    assert finding["source"]["quantity"]==8 and finding["source"]["source_text"]=="8 coat hooks"
    raw["findings"][0].update(bbox=None,quantity=None,quantity_basis="unresolved")
    unknown,=bind_findings(raw,page=1,roles=FRONT_ROLES,stage="front",view=view)
    assert unknown["role"]=="coat_hook" and unknown["source"]["quantity"] is None


def test_source_backed_shelf_is_not_replaced_by_native_recovery():
    from unittest.mock import patch
    import pymupdf
    from use_cases.estimation_native_casework import recover_interior_casework
    from use_cases.estimation_cb_geometry_parts import dimension
    def dims(l,w,t,basis="construction_assumption"):
        return {k:dimension(v,basis,["source-note"]) for k,v in [("length",l),("width",w),("thickness",t)]}
    shelf={"role":"cabinet_shelf","inventory_item_id":"confirmed","dimensions":dims(1010,178,17,"source_note_dimension"),
        "source_component_binding":{"surfaces":[{"observations":[{"source":{"view_id":"V1"}}]}]}}
    scope={"block_id":"B1","parts":[{"role":"carcass_side","dimensions":dims(2300,183,17)},
        {"role":"carcass_top","dimensions":dims(1580,183,17)},
        {"role":"carcass_back","dimensions":dims(1580,2266,5)},shelf]}
    parts={"objects":{"one":{"blocks":[scope],"shared_parts":[]}}}
    inventory={"unassigned_source_findings":[{"source":{"view_id":"V1","source_text":"internal shelf"}}],
        "objects":{"one":{"items":[{"id":"B1","children":[{"id":"confirmed"}]}],"source_review_findings":[]}}}
    views={"V1":{"view_id":"V1","object_id":"one","page":1,"bbox_normalized":[0,0,1,1]}}
    bays=[((0,0,300,900),[(0,100,300,110)]),((310,0,1000,900),[(310,100,1000,110),(310,200,1000,210)])]
    with patch('use_cases.estimation_native_casework._native_paths',return_value=(pymupdf.Rect(0,0,1000,1000),pymupdf.Rect(0,0,1000,1000),[])),patch('use_cases.estimation_native_casework._interior_bays',return_value=bays):
        recover_interior_casework(parts,inventory,views,None)
    assert shelf in scope["parts"] and shelf["dimensions"]["length"]["mm"]==1010
    assert scope["geometry_review_candidates"]


def test_front_wire_schema_uses_provider_adapter_and_count_is_still_strict_locally():
    from tools.estimation_v9_source_review import source_request,bind_findings,FRONT_ROLES
    def request(*args,**kwargs):return {"output_config":{}}
    wire=source_request(request,"system",[],roles=FRONT_ROLES,max_tokens=100)
    quantity=wire["output_config"]["format"]["schema"]["properties"]["findings"]["items"]["properties"]["quantity"]
    assert "minimum" not in quantity["anyOf"][0]
    for invalid in (0,-1,1.2,True):
        import pytest
        with pytest.raises(ValueError,match="quantity"):
            bind_findings({"findings":[{"role":"coat_hook","scope":"block_member","evidence":"Source fitting",
                "bbox":None,"quantity":invalid,"quantity_basis":"visible_count"}]},page=1,roles=FRONT_ROLES,stage="test")
