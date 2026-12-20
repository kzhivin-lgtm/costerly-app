"""Document-level contracts shared by new estimates and saved-input replays."""
import pytest
from use_cases.labor9 import artifacts, production, group_review


def observation(role="door_front", finish="wood_grain"):
    return dict(element="root", view="front", role=role, box=[0,0,490,990],
                group="natural", evidence="visible strip", source="", finish=finish)


def scope(rows):
    g = dict(attributes=dict(production=rows), elements={"root":dict(scope="make")},
             view_roles={"front":"Top view"}, evidence=dict(labels=[]),
             frames={"front":dict(width=200,height=150)}, fields={
                k:dict(placement=[x,0,x+98,150],evidence=dict(view="front")) for k,x in [("a",0),("b",100)]})
    parts = [dict(part_id=k,role="door_front",field_id=k,owner_id="A",instance_ref="front:"+k,
                  dimensions=dict(thickness=dict(mm=18,basis="construction_assumption")))
             for k in ("a","b")]
    obj = dict(shared_parts=[],blocks=[dict(block_id="A",roots=["root"],construction="cabinet",parts=parts)])
    return g,obj,parts


def test_finish_is_scoped_and_never_replaces_a_specification():
    g,obj,parts = scope([observation(),observation("wall_mount","unclear")])
    assert production.attach(g,obj)["matched"] == [0,1]
    assert obj["blocks"][0]["wall_mount"]["view_id"]=="front"
    assert parts[0]["visual_stock"]["material"] == production.cb.VENEERED_MDF
    assert "visual_stock" not in parts[1]
    g,obj,parts = scope([observation()])
    parts[0]["material_note"] = {"original_text":["birch plywood"]}
    production.attach(g,obj)
    assert "visual_stock" not in parts[0] and parts[0]["finish_surfaces"]
    g,obj,parts = scope([observation(finish="solid_wood")])
    assert production.attach(g,obj)["pending"]==[0]


def test_one_physical_hole_and_no_duplicate_purchase():
    g,obj,parts = scope([observation("sink","unclear")]*2)
    parts[0]["worktop_outline"] = dict(width=1000)
    assert production.attach(g,obj)["pending"]
    assert len(parts[0]["worktop_cutouts"])==1


@pytest.mark.parametrize("delta",[-1,0,1])
def test_production_limit(delta):
    rows = [observation()]*(production.LIMIT+delta)
    if delta>0:
        with pytest.raises(ValueError):
            production.validate(rows,["root"],["front"])
    else:
        production.validate(rows,["root"],["front"])


def test_overlay_matches_original_orientation():
    frame,view = dict(width=300,height=100),dict(width=100,height=300)
    assert artifacts._box([0,0,150,50],frame,dict(rotate=90),view)==[0,150,50,300]


def test_unresolved_evidence_has_review_priority():
    images = {"obj":dict.fromkeys("abcdefgh")}
    e = dict(readings=[["m",["h"]]],labels=[])
    p = dict(readings={"m":dict(decision=dict(status="unresolved"))})
    chosen = group_review._views("obj",list(range(5)),images,e,p)
    assert chosen[0]=="h" and len(chosen)*5<=group_review.MAX_VIEWS


def test_assumed_panel_is_laid_out_without_changing_its_material_identity():
    from use_cases.estimation_labor_v1 import _sheet_lines
    row = dict(selection_key="assumption:owner:material:sheet", purchase_kind="sheet",
               allocations=[dict(material_requirement_id="req")])
    assert not _sheet_lines(dict(lines=[row]))
    sheet = dict(row,assumed_panel_layout=True)
    assert _sheet_lines(dict(lines=[sheet])) == [sheet]
    assert not _sheet_lines(dict(lines=[dict(sheet,purchase_kind="piece")]))


def test_edit_cannot_claim_revalidation_of_initial_cost():
    from use_cases.estimation_runtime import _mark_edited_calculation
    audit = dict(complete=True)
    changed = dict(calculation_version="labor9.4",labor92_check=audit)
    _mark_edited_calculation(changed)
    assert changed["labor92_check"]["scope"]=="original_calculation" and "scope" not in audit
