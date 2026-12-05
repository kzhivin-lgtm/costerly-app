from copy import deepcopy

from tools.estimation_v83_locator import ground_native_shell_proposal


def face(cid, box):
    x, y, u, v = box
    return {"id": cid, "bbox": box, "area": (u - x) * (v - y),
            "polygon": [(x, y), (u, y), (u, v), (x, v)]}


def source(extra):
    view = {"view_id": "v", "candidates": [face("display", [0, 20, 100, 80]),
            face("door", [200, 20, 250, 80]), extra]}
    plan = {"blocks": [
        {"id": "display", "basis": "drawer_and_pull_out_bay", "appearances": {"v": ["display"]}},
        {"id": "return", "basis": "return_door_band", "appearances": {"v": ["door"]}, "positions": [["door"]]},
    ], "object_parts": []}
    proposal = {"add": {"display": [], "return": [extra["id"]]}, "plinth": [], "unresolved": []}
    return view, plan, proposal


def test_unsupported_claim_cannot_occupy_another_cabinets_native_plane():
    view, plan, proposal = source(face("cap", [0, 0, 100, 20])); before = deepcopy(proposal)
    result = ground_native_shell_proposal(plan, view, proposal)
    assert "cap" not in result["add"]["return"]
    assert "cap" in result["add"]["display"]
    assert result["grounding_review"][0]["claimed_block_id"] == "return"
    assert result["grounding_review"][0]["grounded_block_ids"] == ["display"]
    assert proposal == before


def test_positive_native_side_contact_is_kept_even_outside_the_face_band():
    view, plan, proposal = source(face("side", [250, 20, 255, 80]))
    result = ground_native_shell_proposal(plan, view, proposal)
    assert "side" in result["add"]["return"]
    assert result["grounding_review"] == []


def owner_fixture():
    from use_cases.estimation_block_locator_v8 import typed_front_ownership
    candidates=[];blocks=[];front=[]
    for bid,x in [('left',0),('right',200)]:
        seed=bid+'-drawer'
        candidates.extend([face(seed,[x,180,x+100,200]),
                           face(bid+'-side-a',[x-2,0,x+2,200]),face(bid+'-side-b',[x+98,0,x+102,200])])
        blocks.append({'id':bid,'basis':'source_labelled_drawer_bank','members':[seed],
                       'appearances':{'v':[seed]}})
        front.append({'view_id':'v','candidate_id':seed,'role':'drawer'})
    candidates.append(face('pull-out',[5,30,95,35]))
    front.append({'view_id':'v','candidate_id':'pull-out','role':'pull_out_shelf'})
    return {'view_id':'v','candidates':candidates},{'blocks':blocks,'object_parts':[]},front


def test_typed_thin_shelf_cannot_be_dropped_as_a_cap_or_stolen_by_model_claim():
    from use_cases.estimation_block_locator_v8 import typed_front_ownership,apply_typed_front_ownership,complete_native_assemblies
    from tools.probe_estimation_v8_native_blocks import resolve_locator_contours
    view,plan,front=owner_fixture();prior=deepcopy(plan)
    dispositions=typed_front_ownership(plan,view,front)
    shelf=next(r for r in dispositions if r['role']=='pull_out_shelf')
    assert shelf['owner_id']=='left' and shelf['basis']=='source_front_plane'
    assert all(shelf['proof']['left']['side_contours'])
    ids={f['candidate_id'] for f in front}
    proposal={'add':{'left':[],'right':['pull-out']},'plinth':['pull-out'],'unresolved':[]}
    resolved=resolve_locator_contours(plan,view,proposal,front_ids=ids)
    resolved=apply_typed_front_ownership(plan,view,dispositions,resolved)
    result=complete_native_assemblies(plan,view,front_ids=ids,**resolved)
    assert 'pull-out' in result['blocks'][0]['members']
    assert 'pull-out' not in result['blocks'][1]['members']
    assert not result['object_parts']
    assert plan==prior


def test_no_owner_is_guessed_when_body_sides_are_absent():
    from use_cases.estimation_block_locator_v8 import typed_front_ownership
    view,plan,front=owner_fixture();view['candidates']=[c for c in view['candidates'] if 'side' not in c['id']]
    row=next(r for r in typed_front_ownership(plan,view,front) if r['role']=='pull_out_shelf')
    assert row['owner_id'] is None and row['status']=='ownership_pending'


def test_stacked_competing_seed_bands_remain_explicitly_ambiguous():
    from use_cases.estimation_block_locator_v8 import typed_front_ownership
    view,plan,front=owner_fixture()
    view['candidates'].append(face('other-drawer',[0,150,100,170]))
    plan['blocks'].append({'id':'stacked','basis':'source_labelled_drawer_bank','members':['other-drawer'],
                           'appearances':{'v':['other-drawer']}})
    front.append({'view_id':'v','candidate_id':'other-drawer','role':'drawer'})
    row=next(r for r in typed_front_ownership(plan,view,front) if r['role']=='pull_out_shelf')
    assert row['owner_id'] is None and row['status']=='ownership_conflict'
    assert set(row['candidate_owner_ids'])=={'left','stacked'}


def test_a_target_on_an_incompatible_projected_plane_is_not_assigned():
    from use_cases.estimation_block_locator_v8 import typed_front_ownership
    view,plan,front=owner_fixture()
    target=next(c for c in view['candidates'] if c['id']=='pull-out')
    target['polygon']=[(5,30),(95,75),(95,80),(5,35)]
    target['bbox']=[5,30,95,80]
    row=next(r for r in typed_front_ownership(plan,view,front) if r['role']=='pull_out_shelf')
    assert row['owner_id'] is None


def test_existing_typed_front_seed_is_never_removed_by_a_prior_plinth_guess():
    from use_cases.estimation_block_locator_v8 import complete_native_assemblies
    view,plan,front=owner_fixture();plan['object_parts']=[{'role':'plinth','source_view_id':'v','contour_ids':['left-drawer']}]
    result=complete_native_assemblies(plan,view,additions={'left':[],'right':[]},plinth_ids=[],
                                       front_ids={f['candidate_id'] for f in front})
    assert 'left-drawer' in result['blocks'][0]['members']
    assert not result['object_parts']
    assert result['locator_issues']
