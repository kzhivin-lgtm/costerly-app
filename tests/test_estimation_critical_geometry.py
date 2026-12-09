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


def test_missing_depth_continues_from_one_envelope_without_rewriting_source_or_known_axes():
    analyze, geometry = case()
    prior = deepcopy(geometry)
    requested = critical_geometry_requests(analyze, geometry)
    assert requested[0]["missing_axes"] == ["depth"]
    assert finalize_critical_geometry(analyze, geometry) == [("one", "B01")]
    sizes = geometry["objects"]["one"]["blocks"][0]["measurements"]
    assert sizes["width"] == prior["objects"]["one"]["blocks"][0]["measurements"]["width"]
    assert sizes["depth"]["value_mm"] == 450
    accepted = geometry_dimension(sizes["depth"])
    assert accepted["basis"] == "construction_assumption" and accepted["unresolved_source"]["value_mm"] is None
    assert accepted["owner"] == {"object_id": "one", "block_id": "B01", "axis": "depth"}
    assert _slide_depth_mm(accepted["mm"]) == 300
    assert critical_geometry_requests(analyze, geometry)[0]["missing_axes"] == ["depth"]
    assert finalize_critical_geometry(analyze, geometry) == []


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
