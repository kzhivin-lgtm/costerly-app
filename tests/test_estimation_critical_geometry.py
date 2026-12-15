"""Critical geometry remains physical, scoped, shared and non-blocking."""
from copy import deepcopy
import jsonschema
import pytest

from tools.estimation_casework_geometry import critical_geometry_requests, finalize_critical_geometry
from tools.estimation_document_components import bind_critical_dimensions
from use_cases.estimation_cb_geometry_parts import dimension, geometry_dimension, finalize_part_dimensions
from use_cases.estimation_structural_bom import _slide_depth_mm


def case():
    block = {"id": "B01", "basis": "visible_front_band", "positions": [["a"], ["b"]],
             "appearances": [{"view_id": "front", "bbox": [0, 0, 124, 76]}]}
    analyze = {"objects": {"one": {"planner": {"blocks": [block]}}}}
    known = {"value_mm": 1240, "method": "printed_dimension", "sources": [{"source_id": "width-source"}]}
    geometry = {"objects": {"one": {"blocks": [{"block_id": "B01", "measurements": {
        "width": known, "height": {"value_mm": 760, "method": "printed_dimension", "sources": []},
        "depth": {"value_mm": None, "method": "unresolved", "reason": "No uniquely owned depth"}}}]}}}
    return analyze, geometry


@pytest.mark.parametrize("width,expected", [(124, 470), (130, 600)])
def test_mixed_caption_only_fills_compatible_missing_casework_axis(width, expected):
    analyze, geometry = case()
    caption = dict(kind="material", scope="all_cabinets", polarity="required", roles=["carcass_side"],
                   source_ref="header", quote=f"Plywood cabinet W{width} × H76 × D47 cm")
    analyze["understanding"] = {"one": {"source_requirements": [caption]}}
    before = deepcopy(analyze)
    finalize_critical_geometry(analyze, geometry)
    sizes = geometry["objects"]["one"]["blocks"][0]["measurements"]
    assert analyze == before
    assert sizes["width"]["value_mm"] == 1240 and sizes["width"]["method"] == "printed_dimension"
    assert sizes["depth"]["value_mm"] == expected
    if width == 124:
        assert sizes["depth"]["sources"] == [{"source_id": "header"}]
    else:
        assert sizes["depth"]["method"] == "construction_assumption"


def test_missing_depth_continues_from_one_envelope_without_rewriting_source_or_known_axes():
    analyze, geometry = case()
    prior = deepcopy(geometry)
    requested = critical_geometry_requests(analyze, geometry)
    assert requested[0]["missing_axes"] == ["depth"]
    assert finalize_critical_geometry(analyze, geometry) == [("one", "B01")]
    sizes = geometry["objects"]["one"]["blocks"][0]["measurements"]
    assert sizes["width"] == prior["objects"]["one"]["blocks"][0]["measurements"]["width"]
    assert sizes["depth"]["value_mm"] == 600
    accepted = geometry_dimension(sizes["depth"])
    assert accepted["basis"] == "construction_assumption" and accepted["unresolved_source"]["value_mm"] is None
    assert accepted["owner"] == {"object_id": "one", "block_id": "B01", "axis": "depth"}
    assert _slide_depth_mm(accepted["mm"]) == 500
    assert critical_geometry_requests(analyze, geometry)[0]["missing_axes"] == ["depth"]
    assert finalize_critical_geometry(analyze, geometry) == []


@pytest.mark.parametrize(("count", "nominal"), [(2, 600), (3, 400), (4, 300)])
def test_nominal_bay_width_uses_the_printed_span_of_equal_contiguous_bays(count, nominal):
    from tools.estimation_casework_part_geometry import _equal_bay_width

    view = {"view_id": "elevation"}
    width = {"view_id": "elevation", "axis": "x", "method": "printed_dimension",
             "value_mm": 1200, "sources": [{"source_id": "opening-width"}]}
    row = [{"id": f"bay-{index}", "bbox": [index * 100, 0, (index + 1) * 100, 20]}
           for index in range(count)]
    bounds = [0, 0, count * 100, 20]
    size = _equal_bay_width(view, width, row, bounds)
    assert size["mm"] == nominal
    assert size["basis"] == "construction_assumption"
    assert size["refs"] == ["opening-width", *(f"elevation:bay-{index}" for index in range(count))]
    assert _equal_bay_width(view, {**width, "view_id": "other"}, row, bounds) is None
    assert _equal_bay_width(view, {**width, "method": "scaled_projection"}, row, bounds) is None


def test_bay_width_is_not_equalized_when_geometry_is_unequal_or_incomplete():
    from tools.estimation_casework_part_geometry import _equal_bay_width

    view = {"view_id": "elevation"}
    width = {"view_id": "elevation", "axis": "x", "method": "printed_dimension", "value_mm": 1200}
    bounds = [0, 0, 200, 30]
    for boundary, second_left, second_right in [(80, 80, 200), (90, 110, 200), (60, 60, 120)]:
        row = [{"id": "left", "bbox": [0, 0, boundary, 30]},
               {"id": "right", "bbox": [second_left, 0, second_right, 30]}]
        assert _equal_bay_width(view, width, row, bounds) is None


def test_owning_worktop_proxy_and_corrective_proof_take_priority_over_norm():
    analyze, geometry = case()
    sizes = geometry["objects"]["one"]["blocks"][0]["measurements"]
    sizes["depth_proxy"] = {"value_mm": 460, "method": "scaled_projection", "sources": [{"source_id": "worktop"}]}
    finalize_critical_geometry(analyze, geometry)
    assert sizes["depth"]["value_mm"] == 440
    assert geometry_dimension(sizes["depth"])["refs"] == ["worktop"]
    analyze, geometry = case()
    proof = {"object_id": "one", "block_id": "B01", "dimensions": {
        "depth": {**dimension(470, "source_note_dimension", ["depth-source"]), "source_quote": "depth 47 cm"}}}
    finalize_critical_geometry(analyze, geometry, resolved=[proof])
    accepted = geometry_dimension(geometry["objects"]["one"]["blocks"][0]["measurements"]["depth"])
    assert accepted["mm"] == 470 and accepted["dimension_proof"]["source_quote"] == "depth 47 cm"
    with pytest.raises(ValueError, match="foreign node"):
        finalize_critical_geometry(analyze, geometry, resolved=[{**proof, "object_id": "other"}])


def test_historical_missing_slide_never_borrows_the_cabinet_width():
    slide = {"role": "drawer_slide", "dimensions": {"length": dimension(None, "unresolved")}}
    body = {"role": "carcass_top", "dimensions": {"length": dimension(1206, "printed_dimension"),
                                                  "width": dimension(450, "printed_dimension")}}
    parts = {"objects": {"one": {"blocks": [{"block_id": "B01", "parts": [slide, body],
        "envelope": {"width": dimension(1240, "printed_dimension")}}], "shared_parts": []}}}
    finalize_part_dimensions(parts)
    assert slide["dimensions"]["length"]["mm"] is None
    assert body["dimensions"]["width"]["mm"] == 450


def test_corrective_dimension_is_bound_to_exact_issued_node_and_source():
    from test_estimation_document_components import observed, physical_views, note
    nodes = {("one", "B01"): {"missing_axes": ["depth"], "object_casework_count": 1}}
    reading = {"object_id": "one", "block_id": "B01", "dimension_notes": [note(axis="depth")]}
    result = bind_critical_dimensions([reading], nodes, observed(), {"one": {}}, {}, physical_views(), {})
    assert result[0]["dimensions"]["depth"]["mm"] == 200
    invalid = deepcopy(reading)
    invalid["dimension_notes"][0]["source_ref"] = "image:foreign"
    assert not bind_critical_dimensions([invalid], nodes, observed(), {"one": {}}, {}, physical_views(), {})[0]["dimensions"]
    with pytest.raises(ValueError, match="foreign node"):
        bind_critical_dimensions([{**reading, "block_id": "B99"}], nodes, observed(), {"one": {}}, {}, physical_views(), {})
    nodes[("one", "B01")]["object_casework_count"] = 2
    assigned = bind_critical_dimensions([reading], nodes, observed(), {"one": {}}, {}, physical_views(), {})[0]["dimensions"]["depth"]
    assert assigned["mm"] == 200 and assigned["basis"] == "construction_assumption"
    assert assigned["owner"]["block_id"] == "B01"


def test_nested_model_references_are_closed_even_for_a_thousand_ledger_rows(monkeypatch):
    from tools import estimation_document_components as components
    from test_estimation_document_components import resolver_case, measured_group
    from agents.anthropic_adapter import _prepare_claude_request
    ledger = {f"SF{i:05d}": f"source line {i}" for i in range(1, 1001)}
    monkeypatch.setattr(components, "source_ledger", lambda *_: {"one": ledger})
    schemas = []
    def invoke(stage, request, validate):
        effective = _prepare_claude_request(deepcopy(request))
        schema = effective["output_config"]["format"]["schema"]
        surface = schema["$defs"]["source_surface"]["properties"]
        refs = schema["$defs"]["issued_source_ref"]
        assert surface["dimension_notes"]["items"]["properties"]["source_ref"] == {"$ref": "#/$defs/issued_source_ref"}
        jsonschema.Draft202012Validator.check_schema(schema)
        assert set(ledger) <= set(refs["enum"])
        jsonschema.validate("SF01000", refs)
        for invalid in ("V7-001 SF00086", "SF99999", "image:foreign"):
            with pytest.raises(jsonschema.ValidationError):jsonschema.validate(invalid, refs)
        assert surface["plan_source"] == {"type": "null"}
        assert surface["physical_source"]["properties"]["candidate_ids"] == {"type": "null"}
        schemas.append(schema)
        return validate({"components": [measured_group([100, 100, 900, 120])]})
    resolver_case(invoke)
    assert schemas


def test_fixed_front_gap_cannot_remove_plan_registration_of_other_cabinets():
    from tools.estimation_orthographic_geometry import front_envelopes, calibrated_owned_routes
    from test_estimation_orthographic_blocks import rectangle
    views = {"front": {"view_id": "front", "width": 100, "height": 100, "candidates": []}}
    plan_view = {"view_id": "plan", "width": 800, "height": 300, "candidates": [
        rectangle("left-body", [0, 0, 400, 300]), rectangle("right-body", [500, 0, 800, 200])]}
    plan = {"blocks": [{"id": bid, "basis": "visible_front_band", "positions": [[bid]],
        "appearances": [{"view_id": "front", "bbox": box}]} for bid, box in (
            ("B01", [0, 0, 25, 40]), ("B02", [50, 0, 60, 40]), ("B03", [70, 0, 80, 40]))],
        "object_parts": [{"role": "plinth", "appearances": [
            {"view_id": "front", "bbox": [50, 40, 80, 44], "contour_id": "owned-plinth"}]}]}
    before = deepcopy(plan)
    printed = {"front": [{"axis": "x", "bounds": [0, 1000], "value_mm": 1000}],
               "plan": [{"axis": "x", "bounds": [0, 1000], "value_mm": 800},
                        {"axis": "y", "bounds": [0, 1000], "value_mm": 300}]}
    records = front_envelopes(plan, views)
    no_plinth = deepcopy(records)
    for row in no_plinth.values():row["registration_spans"] = []
    assert not calibrated_owned_routes(views, plan_view, no_plinth, printed, {"front"})
    routes = calibrated_owned_routes(views, plan_view, records, printed, {"front"})
    assert set(routes) == {"front"}
    assert routes["front"][:4] == (0, 500, 10, 50)
    assert plan == before  # Registration neither reclassifies nor merges fronts.


def test_common_sense_review_flags_unusual_context_without_reuniting_or_clamping_source():
    from tools.estimation_casework_geometry import critical_geometry_instructions
    analyze, geometry = case()
    analyze["understanding"] = {"one":{"description":"A kitchen with several storage sections"}}
    sizes = geometry["objects"]["one"]["blocks"][0]["measurements"]
    sizes["depth"] = {"value_mm":1500,"method":"printed_dimension","sources":[{"source_id":"explicit-depth"}]}
    sizes["height"] = {"value_mm":4000,"method":"printed_dimension","sources":[{"source_id":"explicit-height"}]}
    prior = deepcopy(geometry)
    node, = critical_geometry_requests(analyze,geometry)
    assert set(node["review_reasons"]) == {"depth","height"}
    assert node["object_context"]["description"].startswith("A kitchen")
    assert "NOT limits" in critical_geometry_instructions()
    assert finalize_critical_geometry(analyze,geometry) == []
    assert geometry == prior


def test_proof_dictionary_does_not_freeze_an_estimate_and_printed_value_stays_protected():
    from use_cases.cycle_facts.registry import select_dimension
    estimate = {**dimension(1900,"construction_assumption",["projection"]),
                "dimension_proof":{"basis":"construction_assumption"}}
    printed = dimension(460,"source_note_dimension",["depth-note"])
    chosen,issue = select_dimension(estimate,printed)
    assert chosen is printed and issue["reason"] == "estimate_refined_by_stronger_evidence"
    assert select_dimension(printed,estimate)[0] is printed
    analyze,geometry=case()
    sizes=geometry["objects"]["one"]["blocks"][0]["measurements"]
    sizes["depth"]={"value_mm":1900,"method":"construction_assumption","policy":"critical_geometry_v1",
                    "dimension_proof":{"basis":"construction_assumption"},"sources":[]}
    assert "depth" in critical_geometry_requests(analyze,geometry)[0]["missing_axes"]
    finalize_critical_geometry(analyze,geometry,resolved=[{"object_id":"one","block_id":"B01","dimensions":{"depth":printed}}])
    assert sizes["depth"]["value_mm"] == 460


def test_projection_owner_is_shared_by_initial_and_corrective_passes():
    from test_estimation_node_contract import projection_case
    views,printed,projection=projection_case()
    nodes={("one",bid):{"missing_axes":["width"],"object_casework_count":2} for bid in ("B1","B2")}
    geometry={"objects":{"one":{"printed_dimensions":printed}}}
    claims={}
    def bind(bid):
        return bind_critical_dimensions([{"node_ref":"one:"+bid,"dimension_notes":[],"projection_bindings":[projection]}],
            nodes,{}, {},{},views,{},geometry=geometry,projection_claims=claims)[0]
    assert bind("B1")["dimensions"]["width"]["mm"] == 1200
    second=bind("B2")
    assert second["dimensions"] == {}
    assert second["rejected"][0]["reason"] == "node_projection_has_multiple_owners"


def test_region_and_axis_references_cannot_silently_measure_a_different_body():
    from test_estimation_node_contract import projection_case
    from tools.estimation_node_geometry import bind_node_projections
    views,printed,projection=projection_case()
    node = {"missing_axes": ["depth", "width"]}
    sizes, issues = bind_node_projections([{**projection, "bbox_px": [100, 200, 400, 800]}],
        node, views, printed, object_id="one", block_id="B01", claimed={})
    assert not sizes and issues[0]["reason"] == "invalid_node_projection"

    wrong_axis = {**projection, "horizontal_axis": "depth"}
    sizes, issues = bind_node_projections([wrong_axis], node, views, printed,
        object_id="one", block_id="B01", claimed={})
    assert list(sizes) == ["width"] and sizes["width"]["mm"] == 1200
    assert issues[0]["reason"] == "proposed_horizontal_axis_corrected"

    views["front"]["projection"] = "Side view"
    sizes, issues = bind_node_projections([wrong_axis],
        {"missing_axes": ["depth"], "object_casework_count": 3}, views, printed,
        object_id="one", block_id="B01", claimed={})
    assert not sizes and issues[0]["reason"] == "physical_axis_correspondence_unresolved"

    # This appearance may validly show depth, if independently registered.
    sizes, issues = bind_node_projections([wrong_axis],
        {"missing_axes": ["depth"], "object_casework_count": 3,
         "measurements": {"depth": {"value_mm": 1200, "method": "printed_dimension"}}},
        views, printed, object_id="one", block_id="B01", claimed={})
    assert sizes["depth"]["mm"] == 1200 and not issues


def test_same_issued_ids_bind_a_bare_dimension_in_both_passes():
    from tools import estimation_document_components as components
    from test_estimation_node_contract import projection_case

    views, printed, projection = projection_case()
    views["front"]["bbox_normalized"] = [0, 0, 1, 1]
    printed["front"][0].update(label="1200", view_id="front", property=None)
    node = {"object_id": "one", "block_id": "B01", "missing_axes": ["width", "height", "depth"],
            "object_casework_count": 1, "node_ref": "obsolete display spelling"}
    schemas = []

    def invoke(stage, request, validate):
        schema = request["output_config"]["format"]["schema"]
        fields = schema["properties"]["critical_dimensions"]["items"]["properties"]
        ref, = fields["node_ref"]["enum"]
        ctx = request["context"]
        assert ref == ctx["critical_geometry_nodes"][0]["node_ref"] == "one:B01"
        refs = schema["$defs"]["issued_source_ref"]["enum"]
        assert set(ctx["normalized_dimension_anchors"]) <= set(refs)
        assert "dimension:D1" in refs and "D1" not in refs
        assert "source_id" not in ctx["normalized_dimension_anchors"]["dimension:D1"]
        if stage.endswith("correction"):
            depth_issues = [issue for issue in ctx["validation_issues"]
                            if issue.get("block_id") == "B01" and issue.get("axis") == "depth"]
            assert depth_issues and all(issue["node_ref"] == ref for issue in depth_issues)
        schemas.append((ref, refs))
        raw = {"node_ref": ref, "dimension_notes": [{
            "axis": "width", "source_ref": "dimension:D1", "quote": "1200",
            "number": 1200, "unit": "mm", "bbox_px": None}], "projection_bindings": [projection]}
        if stage.endswith("correction"):
            # A foreign selection is isolated from the valid row.
            return validate({"components": [], "critical_dimensions": [
                {**raw, "node_ref": "another:B01"}, raw]})
        # Trigger the existing corrective pass without discarding the bound width.
        return validate({"components": [], "critical_dimensions": [
            {**raw, "node_ref": "B01"}, raw]})

    result = components.resolve(
        invoke, [], {"islands": {"front": "Front elevation"}},
        {"objects": {"one": {"source_review_findings": [], "items": []}}, "sheets": []},
        views, {"front": []},
        {"objects": {"one": {"printed_dimensions": printed}}},
        lambda system, content, **kw: {"context": content[0], "output_config": {}},
        lambda context: context, critical_nodes=[node])
    assert len(schemas) == 2 and schemas[0] == schemas[1]
    row, = result["critical_dimensions"]
    assert row["dimensions"]["width"]["axis_binding"]["method"] == "normalized_dimension_line_on_owned_region"
    assert row["dimensions"]["width"]["mm"] == 1200
    assert result["audit"]["corrective_calls"] == 1
    assert any(issue.get("code") == "critical_dimension_row_rejected" for issue in result["audit"]["rejected"])


@pytest.mark.parametrize("ambiguous", [False, True])
def test_facade_sections_match_mirrored_views_by_width_and_independent_plan(ambiguous):
    from tools.estimation_block_geometry import bind_dimension, span
    from tools.estimation_casework_geometry import match_facade_runs, measure

    def contour(cid, x0, y0, x1, y1, tilt=0):
        return {"id": cid, "bbox": [x0, y0, x1, y1 + abs(tilt)],
                "area": (x1 - x0) * (y1 - y0),
                "polygon": [[x0, y0], [x1, y0 + tilt], [x1, y1 + tilt], [x0, y1]]}

    def view(vid, *contours, width=500, height=400):
        return {"view_id": vid, "page": 1, "width": width, "height": height, "candidates": contours}

    axono = view("axon", contour("a", 10, 40, 154, 55, -10), contour("b", 10, 60, 154, 75, -10),
                 contour("c", 170, 40, 260, 55, -6), contour("d", 170, 60, 260, 75, -6),
                 contour("e", 280, 30, 400, 50, 24), contour("f", 280, 60, 400, 80, 24))
    plan = {"blocks": [{"id": name, "appearances": {"axon": list(pair)}}
                       for name, pair in [("wide", "ab"), ("narrow", "cd"), ("turn", "ef")]]}
    front = {"faces": [{"view_id": "axon", "candidate_id": cid, "role": "drawer"} for cid in "abcdef"]}
    elevation = view("front", contour("a1", 20, 25, 70, 125), contour("a2", 70, 25, 120, 125),
                     contour("b1", 200, 25, 280, 125), contour("b2", 280, 25, 360, 125))
    side = view("side", contour("c1", 10, 20, 110, 120), contour("c2", 110, 20, 210, 120))
    footprints = [contour("flat-narrow", 20, 20, 120, 60), contour("flat-wide", 200, 20, 360, 60),
                  contour("crossing", 380, 65, 420, 265), contour("trim", 20, 15, 120, 16)]
    if ambiguous:
        footprints.append(contour("uncertain-second-narrow", 20, 90, 120, 130))
    top = view("top", *footprints)

    def anchor(frame, axis, lo, hi, ref):
        size = frame["width" if axis == "x" else "height"]
        return {"axis": axis, "bounds": [1000 * lo / size, 1000 * hi / size],
                "source_id": ref, "label": str(hi - lo), "value_mm": hi - lo}

    printed = {
        "front": [anchor(elevation, "x", 20, 120, "narrow"), anchor(elevation, "x", 200, 360, "wide")],
        "side": [anchor(side, "x", 10, 210, "turn")],
        "top": [anchor(top, "y", 20, 60, "parallel-depth"), anchor(top, "x", 380, 420, "turn-depth")],
    }
    if ambiguous:
        printed["top"].append(anchor(top, "y", 90, 130, "second-depth"))

    def read(frame, axis, ends, names, ids):
        return measure(frame, axis, ends, names, ids, printed, span, bind_dimension)

    matched = match_facade_runs(plan, front, axono, [elevation, side], [top], printed, read)
    if ambiguous:
        assert matched == {}
    else:
        assert {key: (size["width"]["value_mm"], size["depth"]["value_mm"]) for key, size in matched.items()} == {
            "wide": (160, 40), "narrow": (100, 40), "turn": (200, 40)}


def test_glass_uses_its_own_face_measurements_instead_of_its_mounting_envelope():
    from tools.estimation_casework_part_geometry import estimate_owned_face_sizes, source_mirror_geometry

    block = {"id": "panel", "basis": "mirror_upright", "appearances": {"elevation": ["glass"]}}
    face = {"view_id": "elevation", "role": "mirror", "candidate_id": "glass"}
    obj = {"planner": {"blocks": [block]}, "front": {"faces": [face]}}
    view = {"view_id": "elevation", "page": 1, "width": 1000, "height": 1000, "candidates": [
        {"id": "glass", "bbox": [200, 100, 500, 800], "area": 210000}]}
    views = {"elevation": view}
    readings = {"panel": {"width": {"value_mm": 1600, "method": "printed_dimension"},
                          "height": {"value_mm": 2400, "method": "printed_dimension"}}}
    printed = {"elevation": [
        {"axis": "x", "source_id": "glass-width", "bounds": [200, 500], "value_mm": 600},
        {"axis": "y", "source_id": "glass-height", "bounds": [100, 800], "value_mm": 1400},
    ]}
    result = source_mirror_geometry(obj, views, {"elevation": "Front elevation"}, printed, readings, None)
    assert [axis["mm"] for axis in result["elevation:glass"]] == [600, 1400]
    assert readings["panel"]["width"]["value_mm"] == 1600
    assert estimate_owned_face_sizes(block, readings["panel"], [face], views, {}) == {}
    analyze = {"objects": {"one": obj}}
    geometry = {"objects": {"one": {"mirror_faces": result, "blocks": [
        {"block_id": "panel", "measurements": readings["panel"]},
    ]}}}
    assert not critical_geometry_requests(analyze, geometry)
    assert not finalize_critical_geometry(analyze, geometry)
