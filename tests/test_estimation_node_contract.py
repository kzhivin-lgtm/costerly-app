"""Cross-stage node identity, composition and geometry, without provider calls."""
from copy import deepcopy
import pytest
from use_cases.estimation_node_contract import issue_part_references, part_reference, critical_axes
from use_cases.estimation_cb_parts_coverage import audit_cb_parts_coverage
from use_cases.estimation_cb_geometry_parts import dimension
from tools.probe_estimation_v8_native_blocks import labelled_bank_blocks
from tools.estimation_node_geometry import bind_node_projections
from tools.estimation_casework_geometry import critical_geometry_requests, finalize_critical_geometry
from use_cases.preparation_packing import packing_units


def rectangle(ident,box):
    a,b,c,d=box
    return {"id":ident,"bbox":box,"area":(c-a)*(d-b),"polygon":[[a,b],[c,b],[c,d],[a,d]]}


def test_once_issued_part_ids_survive_ordering_and_insertions_and_reject_collision():
    rows=[{"owner_id":"B01","role":"mirror_glass"},{"owner_id":"B01","role":"mirror_glass"}]
    issue_part_references(rows)
    before=[r["part_id"] for r in rows]
    added={"owner_id":"B01","role":"mirror_glass"}
    issue_part_references([added,*reversed(rows)])
    assert [r["part_id"] for r in rows]==before
    assert added["part_id"] not in before
    assert part_reference(rows[0],"B01",999,object_id="one")=="one:"+before[0]
    with pytest.raises(ValueError,match="Duplicate"):issue_part_references([rows[0],deepcopy(rows[0])])
    with pytest.raises(ValueError,match="foreign"):part_reference(rows[0],"foreign",1)


def test_real_mirror_part_name_satisfies_semantic_front_coverage():
    a={"source_audit_sha256":"same","objects":{"one":{"planner":{"blocks":[{
        "id":"B01","basis":"mirror_upright","appearances":{"V1":["C1"]}}]},
        "front":{"faces":[{"role":"mirror","view_id":"V1","candidate_id":"C1"}]}}}}
    p={"source_audit_sha256":"same","objects":{"one":{"blocks":[{"block_id":"B01","parts":[{
        "role":"mirror_glass","instance_ref":"V1:C1","dimensions":{k:dimension(v,"source")
        for k,v in [("length",1000),("width",500),("thickness",4)]}}]}],"shared_parts":[]}}}
    assert audit_cb_parts_coverage(a,p)["objects"]["one"]["components"][0]["status"]=="represented"


def test_labelled_pullouts_survive_with_or_without_drawers_and_mirrors():
    view={"view_id":"V1","candidates":[rectangle("D",[0,30,100,50]),rectangle("P",[0,0,100,10]),rectangle("M",[150,0,170,100])]}
    for roles in [[("P","pull_out_shelf")],[("D","drawer"),("P","pull_out_shelf"),("M","mirror")]]:
        faces=[{"candidate_id":cid,"role":role} for cid,role in roles]
        plan=labelled_bank_blocks(view=view,faces=faces)
        assert not plan["unresolved"]
        owners=[cid for b in plan["blocks"] for cid in b["members"]]
        assert sorted(owners)==sorted(cid for cid,_ in roles)
        assert len(owners)==len(set(owners))


@pytest.mark.parametrize("basis",["visible_front_band","shared_drawer_frame","source_labelled_drawer_bank",
    "drawer_and_pull_out_bay","return_door_band","assumed_lower_frame_split","mirror_upright"])
def test_every_supported_node_reaches_nonblocking_critical_geometry(basis):
    block={"id":"B01","basis":basis,"appearances":{"V1":["C1"]}}
    a={"objects":{"one":{"planner":{"blocks":[block]}}}}
    g={"objects":{"one":{"blocks":[{"block_id":"B01","measurements":{}}]}}}
    assert critical_geometry_requests(a,g)[0]["missing_axes"]==list(critical_axes(block))
    assert finalize_critical_geometry(a,g)==[("one","B01")]
    assert all(g["objects"]["one"]["blocks"][0]["measurements"][k]["value_mm"]>0 for k in critical_axes(block))


def projection_case():
    view={"view_id":"front","object_id":"one","page":1,"projection":"Front elevation",
          "width":1000,"height":1000,"candidates":[rectangle("C1",[100,200,700,800])]}
    printed={"front":[{"source_id":"D1","axis":"x","bounds":[100,700],"value_mm":1200},
                      {"source_id":"D2","axis":"y","bounds":[200,800],"value_mm":1200}]}
    row={"view_id":"front","contour_ids":["C1"],"bbox_px":None,"horizontal_axis":"width"}
    return {"front":view},printed,row


def test_critical_projection_measures_code_owned_contours_not_model_numbers():
    views,printed,row=projection_case();prior=deepcopy((views,printed))
    sizes,rejected=bind_node_projections([row],{"missing_axes":["width","height","depth"]},views,printed,
        object_id="one",block_id="B01",claimed={})
    assert not rejected and {k:d["mm"] for k,d in sizes.items()}=={"width":1200,"height":1200}
    assert all(d["basis"]=="construction_assumption" for d in sizes.values())
    assert (views,printed)==prior
    assert sizes["width"]["projection_measurement"]["contour_ids"]==["C1"]
    for invalid, owner in ((row, "foreign"), ({**row, "contour_ids": ["invented"]}, "one")):
        sizes, rejected = bind_node_projections([invalid], {"missing_axes": ["width"]}, views, printed,
            object_id=owner, block_id="B01", claimed={})
        assert not sizes and rejected[0]["reason"] == "invalid_node_projection"
    claimed = {}
    bind_node_projections([row], {"missing_axes": ["width"]}, views, printed,
        object_id="one", block_id="B01", claimed=claimed)
    sizes, rejected = bind_node_projections([row], {"missing_axes": ["width"]}, views, printed,
        object_id="one", block_id="B02", claimed=claimed)
    assert not sizes and rejected[0]["reason"] == "node_projection_has_multiple_owners"


def test_ambiguous_projection_rejects_all_claimants_and_preserves_independent_geometry():
    from tools.estimation_document_components import bind_critical_dimensions
    views, printed, row = projection_case()
    views["front"]["candidates"].append(rectangle("C2", [750, 200, 950, 800]))
    nodes = {("one", bid): {"missing_axes": ["width"], "object_casework_count": 3} for bid in ("B1", "B2", "B3")}
    rows = [{"node_ref": "one:" + bid, "dimension_notes": [], "projection_bindings": [projection]}
            for bid, projection in (("B1", row), ("B2", row), ("B3", {**row, "contour_ids": ["C2"]}))]
    geometry = {"objects": {"one": {"printed_dimensions": printed}}}
    for ordered in (rows, list(reversed(rows))):
        result = bind_critical_dimensions(ordered, nodes, {}, {}, {}, views, {}, geometry=geometry)
        by_id = {r["block_id"]: r for r in result}
        for bid in ("B1", "B2"):
            assert not by_id[bid]["dimensions"]
            assert by_id[bid]["rejected"][0]["reason"] == "node_projection_has_multiple_owners"
        assert by_id["B3"]["dimensions"]["width"]["mm"] > 0


def test_nonorthographic_image_never_becomes_an_isotropic_size_fact():
    views,printed,row=projection_case();views["front"]["projection"]="Axonometric view"
    sizes,rejected=bind_node_projections([row],{"missing_axes":["width"]},views,printed,
        object_id="one",block_id="B01",claimed={})
    assert sizes=={} and rejected[0]["reason"]=="node_projection_is_not_orthographic"


def test_linear_lighting_does_not_remove_the_known_shelf_packing_envelope():
    shelf={"owner_id":"loose","role":"fixed_open_shelf","quantity":1,
           "dimensions":{k:dimension(v,"source") for k,v in [("length",1000),("width",250),("thickness",20)]}}
    led={"owner_id":"loose","role":"led_strip_run","quantity":1,"dimensions":{"length":dimension(1000,"source")}}
    assert packing_units({"blocks":[],"parts":[shelf]})==packing_units({"blocks":[],"parts":[shelf,led]})
