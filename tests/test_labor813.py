"""Offline regression cases for Calculation. No site, catalog writes or model calls."""
import pytest

from tools.probe_estimation_v8_3 import review_elevations
from tools.probe_estimation_v8_grounded_front import review_front_roles
from tools.probe_estimation_v8_native_blocks import register_casework_views
from tools.probe_cb_block_boundaries import compose_v11
from use_cases.estimation_envelope import read_envelope
from use_cases.estimation_purchase_audit import purchase_audit
from use_cases.estimation_parts_check_runtime import PartsCheckRequestError
from use_cases.manufacturing_lexicon import lookup


def note(quote):
    return dict(quote=quote, kind="dimension", polarity="required", roles=["carcass_side"],
                source_ref="ocr", id="req", scope="located_feature")


def test_mixed_quote_does_not_lose_the_body_or_promote_shelf_dimensions():
    req = note("Ширина 1200 мм; Высота 2400 мм\nГлубина шкафа 560 мм\nГлубина полки 300 мм; глубина открытых полок 310 мм")
    envelope = read_envelope([req])
    assert {k: r["mm"] for k, r in envelope["axes"].items()} == dict(width=1200, height=2400, depth=560)
    assert read_envelope([req, note("Ширина 1300 мм")])["conflicts"] == {"width": [1200, 1300]}
    assert not read_envelope([note("Полки:\nглубина 300 мм")])["axes"]


def test_no_review_without_positive_conflict():
    views = {"v": {"object_id": "o"}}
    faces = [dict(view_id="v", candidate_id=str(i), role=role, bbox_px=[0,0,10,40])
             for i, role in enumerate(("hinged_door", "lift_up", "unresolved_front"))]
    changes, _ = review_elevations(lambda *_: pytest.fail("redundant review"), views, views, {},
                                   {"v":"Front elevation"}, faces, set(), [], audit=[])
    assert review_front_roles(faces, changes)["faces"] == faces


@pytest.mark.parametrize("error", [ValueError(), PartsCheckRequestError("front-role-review","timeout")])
def test_single_conflict_failure_retains_original_and_trace(error):
    views = {"v": {"object_id": "o"}}
    faces = [dict(view_id="v", candidate_id=cid, role="hinged_door", bbox_px=[0,0,10,40])
             for cid in ("A", "B")]
    audit = []
    def invoke(stage, params, bind):
        assert stage == "front-role-review"
        schema = params["output_config"]["format"]["schema"]
        assert schema["properties"]["review"]["items"]["properties"]["id"]["enum"] == ["v:B"]
        raise error
    changes, _ = review_elevations(invoke, views, views, {"v":[]}, {"v":"Front elevation"},
                                   faces, set(), [], audit=audit, fixed_sources={
                                       ("v","B"):dict(source_text="fixed", evidence="own leader")})
    assert review_front_roles(faces, changes)["faces"] == faces
    assert len(audit) == 1 and audit[0]["candidate_id"] == "B"
    assert audit[0]["error"] in {"timeout", "ValueError"}
    assert audit[0]["retained_role"] == "hinged_door"


@pytest.mark.parametrize("variant", ["repeat", "independent", "no_body", "same_page", "conflict", "split"])
def test_single_owner_requires_matching_projections(variant):
    def block(vid, slots):
        return dict(view_id=vid, basis="visible_front_band", positions=slots, bbox=[0,0,100,200])
    groups = [block("main", [["a","b"],["c","d"]]), block("other", [["e"],["f"]])]
    views = {"main":dict(page=1, candidates=[dict(id=k, bbox=box) for k,box in zip("abcd",
                     [[0,0,60,40],[0,40,60,200],[60,0,100,40],[60,40,100,200]])])}
    split = 45 if variant == "independent" else 60
    views["other"] = dict(page=1 if variant=="same_page" else 2, candidates=[
        dict(id="e",bbox=[0,0,split,200]),dict(id="f",bbox=[split,0,100,200])])
    report = dict(blocks=groups)
    faces = [dict(view_id=vid, candidate_id=c["id"], role="hinged_door")
             for vid,view in views.items() for c in view["candidates"]]
    reqs = [note("ширина 1000 мм\nвысота 2000 мм\nглубина 400 мм")]
    if variant == "conflict":
        reqs.append(note("ширина 1200 мм"))
    info = dict(source_requirements=reqs, view_content={"main":"Exterior","other":"Exterior"})
    bodies = [dict(role="floor_casework",source=dict(view_id="main",quantity=1))]
    if variant == "split":
        bodies.append(dict(role="floor_casework",source=dict(view_id="other",quantity=1)))
    register_casework_views(report,views,faces,info,[] if variant=="no_body" else bodies)
    if variant=="repeat":
        owner, = report["blocks"]
        assert owner["repeat_projections"] == [dict(view_id="other", positions=[["e"],["f"]])]
    else:
        assert len(report["blocks"]) == 2


def test_body_is_separate_from_motion(monkeypatch):
    import tools.probe_cb_block_boundaries as module
    monkeypatch.setattr(module,"structural_candidates",lambda *_a,**_k: [])
    monkeypatch.setattr(module,"attach_supported_top",lambda *_a,**_k: None)
    block = dict(basis="visible_front_band", view_id="v", bbox=[0,0,10,20], positions=[["a"]])
    def run():
        return compose_v11(dict(object_id="o",elevation_ids=["v"],blocks=[block]),{"v":{}},
                           [dict(view_id="v",candidate_id="a",role="unresolved_front")], {},
                           {"objects":[dict(object_id="o",accepted_observations=[])]})
    assert not run()["blocks"]
    block["observed_casework"] = True
    assert len(run()["blocks"]) == 1


def test_missing_body_and_fitting_in_dimension_note_are_visible():
    req = dict(note("wardrobe rail"), concepts=["hardware.wardrobe_rail"])
    report = {"objects":{"o":dict(source_requirements=[req])}}
    issues = purchase_audit(report,{"o":dict(parts=[],materials=[])},[],{})["issues"]
    assert {i["reason"] for i in issues} == {"fitting_without_purchase","casework_without_body_parts"}
    assert any(m["id"]=="hardware.handle" for m in lookup("Дверцы с ручками", calculation=True))
    assert not lookup("с ручками")


@pytest.mark.parametrize("quote, count", [("Распашные дверцы с ручками (без push-pull).", 1),
                                         ("Распашные дверцы без ручек.", 0)])
def test_operation_note_is_bound_once_to_its_moving_front(quote, count):
    from tests.test_estimation_requirements import req, parts, dims
    from use_cases.estimation_requirements import apply_source_requirements, bind_requirements

    p = parts()
    scope = p["objects"]["one"]["blocks"][0]
    scope["parts"] += [dict(role=role, quantity=1, instance_ref=ref, dimensions=dims())
                       for role, ref in [("door_front","d"), ("fixed_panel","p")]]
    row = req(kind="operation",roles=["door_front"],quote=quote,quantity=None)
    bound = bind_requirements([row], {"source:1": quote})
    info = {"understanding":{"one":{"source_requirements":bound}}}
    for _ in range(2):
        apply_source_requirements(p, info)
    assert [x["instance_ref"] for x in scope["parts"] if x["role"]=="handle"] == ["d"]*count
