"""No database, customer files, provider credentials or network required."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pymupdf
import pytest

from agents import anthropic_adapter as adapter
from db import repositories
from use_cases.labor9 import preview, preview_enabled
from use_cases.labor9.overlay import draw
from use_cases.platform_admin import PlatformAccess


@pytest.fixture
def sample(monkeypatch):
    for k, value in dict(RAILWAY_ENVIRONMENT_NAME="qa", RAILWAY_SERVICE_NAME="costerly-qa",
                         RAILWAY_GIT_BRANCH="staging", COSTERLY_PUBLIC_URL="https://staging.costerly.ai/").items():
        monkeypatch.setenv(k, value)
    with pymupdf.open() as doc:
        page = doc.new_page(width=500, height=300)
        page.draw_rect((30, 40, 190, 270))
        page.insert_text((50, 65), "Cabinet")
        page.insert_text((320, 140), "Other")
        blob = doc.tobytes()
    scope = dict(company="company", run="run", user="user", item="one", file="drawing.pdf",
                 name="Cabinet", quantity=2)
    card = dict(company_id="company", run_id="run", object_id="one", object_name="Detection name",
                quantity=1, evidence_page_refs=[dict(page_number=1, source_view_ids=["v1"])])
    def box(x, y, r, b):
        return dict(top_left_x=x, top_left_y=y, bottom_right_x=r, bottom_right_y=b)
    facts = dict(company_id="company", run_id="run", contract_version="cycle_facts_v1",
                 unit_context=dict(effective_unit="mm"), source_sha256=preview.lab.digest(blob),
                 coordinate_frames=[dict(page_number=1, fusion_dimensions=dict(width=500, height=300))],
                 views=[dict(page_number=1, visual_group_id="v1", bbox=box(0, 0, 230, 300)),
                        dict(page_number=1, visual_group_id="v2", bbox=box(270, 0, 500, 300))],
                 observations=[dict(id="a", page_number=1, text="Cabinet", view_ids=["v1"], bbox=box(45, 50, 100, 65)),
                               dict(id="b", page_number=1, text="OTHER_LABEL", view_ids=["v2"], bbox=box(310, 110, 398, 140)),
                               dict(id="c", page_number=1, text="600", view_ids=["v1"], bbox=box(55, 80, 85, 90))],
                 measurements=[dict(id="source1", view_ids=["v1"], source_ids=["c"],
                                    original_text="600", value_mm=600)])
    client = MagicMock()
    client.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value.data = [card]
    monkeypatch.setattr("use_cases.platform_admin.require_platform_access", lambda *_: PlatformAccess("user", "platform_admin"))
    monkeypatch.setattr("db.company_access.assert_run_owned", lambda *_: None)
    monkeypatch.setattr(repositories, "fetch_latest_ocr_result",
                        lambda *a, **kw: dict(ocr_event_id="ocr", ocr_result=dict(evidence=dict(cycle_facts=facts))))
    raw = dict(product="Cabinet", category="cabinet", brief="Sample",
               views=[dict(view="v1", projection="elevation", content="cabinet")],
               elements=[dict(id="E1", name="Cabinet", kind="cabinet", scope="make", evidence="sample",
                              regions=[dict(view="v1", box=[100, 100, 900, 900])])],
               measurements=[dict(id="M01", element="?", role="unknown", status="unresolved", basis="sample")],
               requirements=[], uncertainties=[])
    provider = MagicMock()
    provider.with_options.return_value = provider
    provider.messages.create.return_value = SimpleNamespace(
        model=preview.lab.MODEL, stop_reason="end_turn", usage=SimpleNamespace(input_tokens=100, output_tokens=50),
        content=[SimpleNamespace(type="text", text=json.dumps(raw))])
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: provider)
    usage = []
    monkeypatch.setattr(repositories, "insert_agent_usage_event", lambda _, event: usage.append(event))
    return client, scope, blob, facts, provider, usage


def test_one_object_through_blocks(sample):
    client, scope, blob, _, provider, usage = sample
    prepared = preview.prepare(client, scope, blob)
    provider.messages.create.assert_not_called()
    body = prepared["body"]
    assert "OTHER_LABEL" not in str(body)
    assert prepared["pack"]["evidence"]["quantity"] == 2
    assert [m["view"] for m in prepared["pack"]["media"]] == ["v1"]
    assert sum(c["type"] == "image" for c in body["messages"][0]["content"]) == 2
    result = preview.run_once(client, scope, blob, prepared)
    assert not result["error"], result
    assert result["recorded"] and float(result["cost"]) > 0 and len(usage) == 1
    assert usage[0]["operation"] == "labor91_understanding_preview"
    assert "base64" not in str(usage)
    assert set(result["stages"]) == {"packet", "understanding", "front", "blocks"}
    for layer in ("Front", "Interior", "Blocks"):
        image, _ = draw(prepared["pack"]["media"][0], result["stages"], layer)
        assert image.startswith(b"\x89PNG")
    with pytest.raises(KeyError):
        preview.run_once(client, scope, blob, prepared)
    provider.with_options.assert_called_once_with(max_retries=0, timeout=480)
    provider.messages.create.assert_called_once()


@pytest.mark.parametrize("key", ["RAILWAY_ENVIRONMENT_NAME", "RAILWAY_SERVICE_NAME",
                                  "RAILWAY_GIT_BRANCH", "COSTERLY_PUBLIC_URL"])
def test_closed_outside_qa(sample, monkeypatch, key):
    monkeypatch.delenv(key)
    assert not preview_enabled()
    with pytest.raises(PermissionError):
        preview.prepare(*sample[:3])
    sample[0].table.assert_not_called()


@pytest.mark.parametrize("change", ["user", "company", "item", "quantity", "blob", "registry", "body", "role"])
def test_recheck_before_send(sample, monkeypatch, change):
    client, scope, blob, facts, provider, usage = sample
    prepared = preview.prepare(client, scope, blob)
    if change == "blob":
        blob += b"foreign"
    elif change == "registry":
        facts["revision"] = "changed"
    elif change == "body":
        prepared["body"]["system"] = "changed"
    elif change == "role":
        monkeypatch.setattr("use_cases.platform_admin.require_platform_access",
                            lambda *_: PlatformAccess("user", "platform_viewer"))
    else:
        scope[change] = "other"
    with pytest.raises((PermissionError, ValueError)):
        preview.run_once(client, scope, blob, prepared)
    provider.messages.create.assert_not_called()
    assert not usage


def test_partial_answer_is_charged_but_never_passed_on(sample):
    client, scope, blob, _, provider, usage = sample
    prepared = preview.prepare(client, scope, blob)
    provider.messages.create.return_value.stop_reason = "max_tokens"
    result = preview.run_once(client, scope, blob, prepared)
    assert result["error"] and "stages" not in result and float(result["cost"]) > 0
    assert len(usage) == 1 and usage[0]["status"] == "failed"
    assert "body" not in prepared


def test_timeout_has_unknown_cost(sample):
    client, scope, blob, _, provider, usage = sample
    prepared = preview.prepare(client, scope, blob)
    provider.messages.create.side_effect = TimeoutError
    result = preview.run_once(client, scope, blob, prepared)
    assert result["error"] and "stages" not in result and result["cost"] is None
    provider.messages.create.assert_called_once()
    assert "body" not in prepared and not usage



@pytest.fixture
def pilot(monkeypatch):
    from hashlib import sha256

    monkeypatch.setattr("use_cases.labor9._PILOT_OWNER", sha256(b"labor91:company:user").hexdigest())
    monkeypatch.setattr("use_cases.platform_admin.require_platform_access", MagicMock(side_effect=PermissionError))
    check = MagicMock()
    monkeypatch.setattr("db.company_access.assert_company_owner", check)
    return check


def test_pilot_is_scoped_and_rechecked_before_provider(sample, pilot, monkeypatch):
    client, scope, blob, _, provider, usage = sample
    for field in ("user", "company"):
        with pytest.raises(PermissionError):
            preview.prepare(client, dict(scope, **{field: "other"}), blob)
    pilot.assert_not_called()
    prepared = preview.prepare(client, scope, blob)
    pilot.assert_called_once_with(client, "user", "company")
    pilot.side_effect = PermissionError
    with pytest.raises(PermissionError):
        preview.run_once(client, scope, blob, prepared)
    assert pilot.call_count == 2
    provider.messages.create.assert_not_called()
    assert not usage
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "staging")
    pilot.side_effect = None
    with pytest.raises(PermissionError):
        preview.prepare(client, scope, blob)
    assert pilot.call_count == 2


def test_pilot_panel_without_platform_role(sample, pilot, monkeypatch):
    from streamlit.testing.v1 import AppTest

    client, _, blob, _, provider, usage = sample
    owner = SimpleNamespace(user_id="user", company_id="company", role="member")
    monkeypatch.setattr("state.company_auth.current_company_access", lambda: owner)
    monkeypatch.setattr("screens.labor9_preview.get_company_id", lambda: "company")
    monkeypatch.setattr("db.supabase_client.get_supabase_client", lambda: client)
    app = AppTest.from_string("""
import streamlit as st
from screens.labor9_preview import render_preview
ss = st.session_state
ss.auth_user_id = "user"
ss.current_run_id = ss.file_review_object_edits_run_id = "run"
render_preview("company", "run", {"run":{"file_name":"drawing.pdf"},
    "objects":[{"object_id":"one","name":"Cabinet","quantity":"2"}]})
""", default_timeout=20)
    app.session_state["uploaded_file_bytes"] = blob
    app.run()
    assert not app.exception and not app.button
    owner.role = "owner"
    app.run()
    assert not app.exception and [b.label for b in app.button] == ["Prepare evidence"]
    client.table.assert_not_called()
    app.button[0].click().run()
    assert not app.exception and not app.error and app.button[1].label == "Run Understanding"
    owner.role = "member"
    app.run()
    assert not app.exception and not app.button and "_labor91_preview" not in app.session_state
    provider.messages.create.assert_not_called()
    assert not usage


def test_file_review_preview_no_implicit_calls(sample, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from screens import labor9_preview

    client, _, blob, _, provider, usage = sample
    monkeypatch.setattr(labor9_preview, "get_company_id", lambda: "company")
    monkeypatch.setattr("db.supabase_client.get_supabase_client", lambda: client)
    app = AppTest.from_string("""
import streamlit as st
from use_cases.platform_admin import PlatformAccess
from screens.labor9_preview import render_preview
ss = st.session_state
ss.auth_user_id = ss._platform_access_user_id = 'user'
ss._platform_access = PlatformAccess("user", ss.role)
ss.current_run_id = ss.file_review_object_edits_run_id = "run"
ss.file_review_object_edits = {"two": {"ignored": True}}
render_preview("company", "run", {"run":{"file_name":"drawing.pdf"}, "objects":[
    {"object_id":"one","name":"Cabinet","quantity":"2"},
    {"object_id":"two","name":"Other","quantity":"1"}]})
""", default_timeout=20)
    app.session_state["uploaded_file_bytes"] = blob
    app.session_state["role"] = "platform_viewer"
    app.run()
    assert not app.exception and not app.button
    app.session_state["role"] = "platform_admin"
    app.run()
    assert not app.exception and len(app.selectbox[0].options) == 1
    client.table.assert_not_called()
    app.button[0].click().run()
    assert not app.exception and not app.error
    provider.messages.create.assert_not_called()
    assert app.button[1].label == "Run Understanding"
    app.button[1].click().run()
    assert not app.exception and not app.error
    assert app.subheader[0].value == "Cabinet"
    app.radio[0].set_value("Blocks").run()
    assert not app.exception and not app.error
    app.radio[0].set_value("Interior").run()
    assert not app.exception and len(app.button) == 1
    assert len(usage) == 1
    provider.messages.create.assert_called_once()


@pytest.mark.parametrize("role", ["wall", "cabinet", "door_cladding"])
def test_distinct_zones_keep_identity_but_do_not_inherit_a_shared_size(role):
    from use_cases.labor9.understanding_handoff import _legacy_layers

    def region(name, left):
        return dict(id=name, regions=[dict(view="v", box=[left, 10, left+60, 90])])

    z = dict(effective=dict(wall_cladding=True, cabinet=True, clad_existing_door=True),
             source_scope={"west": role, "east": role, "other": "context"})
    raw = dict(elements=[region("east", 80), region("other", 200), region("west", 20)])
    layers, aliases = _legacy_layers(raw, z, {"v": 1})
    assert set(layers["physical_elements"]) == {"west", "east"}
    assert role not in aliases
    raw["elements"][0] = region("east", 20)
    layers, _ = _legacy_layers(raw, z, {"v": 1})
    assert not layers["physical_elements"]
    assert layers["source_claims"]["west"]["scope"] == "review"


def test_plan_support_needs_consistent_nested_spans_and_compatible_view():
    from use_cases.labor9.assumptions import plan_support

    view = dict(projection="Room plan", content="Context", description="תכנית")
    inner = dict(view="p", zone="unit", axis="x", unit="package_pixels", endpoints=[30, 90],
                 mm=300, refs=["x"])
    outer = dict(inner, zone="host", endpoints=[0, 120], mm=600, refs=["y"])
    rel = dict(view="p", relation="within_span", a="unit", b="host", refs=["x", "y"])
    p = dict(views={"p": view}, spatial=dict(relations=[rel]), boundaries=dict(measured=[inner, outer]))
    assert plan_support(p, inner)
    view["projection"] = "Other"
    assert plan_support(p, inner)
    view["projection"] = "Section"
    assert not plan_support(p, inner)
    view["projection"] = "Room plan"
    outer["mm"] = 1000
    assert not plan_support(p, inner)
    outer["mm"] = 600
    rel["view"] = "different"
    assert not plan_support(p, inner)
    view["projection"] = "Top view"
    assert plan_support(p, inner)


def test_coverage_distinguishes_unresolved_scope_from_front_and_block_loss():
    from use_cases.labor9.labor91.coverage import scope_audit

    wall = dict(scope="make", role="wall")
    data = dict(elements={"a": wall, "b": wall, "c": dict(scope="review", proposal=dict(scope="make")),
                          "d": dict(scope="make", role="fronts", quantity_status="visible_faces_only"),
                          "e": dict(scope="make", role="worktop")},
                routing=dict(feature_links={}, scenarios={"panels": dict(roots=["a", "b"], members={})},
                             pending={}, item_zones=[dict(elements=["e"])]))
    front = dict(transfer={}, fields={"f": dict(owner="a", status="registered")}, placements={"f": [1, 2, 3, 4]})
    kit = dict(roots=["a", "b"], members=[], feature_refs=[], field_refs=[], outlines={})
    result = scope_audit(data, front, {"kit": kit})
    assert result["unresolved_claims"] == ["c"]
    assert result["without_outline"] == ["kit"]
    assert [(x["element"], x["stage"]) for x in result["gaps"]] == [("a", "blocks"), ("b", "front")]
    data["routing"]["scenarios"].clear()
    assert {x["stage"] for x in scope_audit(data, front, {})["gaps"]} == {"router"}


def test_panel_group_does_not_bridge_gaps_or_count_conflicting_fields():
    from use_cases.labor9.labor91.blocks import outlines

    fields = {k: dict(owner=k, view="v", status="conflict" if k=="x" else "registered") for k in "axb"}
    positions = {k: [i, 0, i+1, 2] for i, k in enumerate("axb")}
    front = dict(fields=fields, placements=positions, layers=dict.fromkeys(fields, "Exterior"),
                 overlaps=[dict(view="v", hosts=["b"])])
    kit = dict(basis="panel_kit", roots=["a", "b"], field_refs=list(fields))
    group = outlines({}, front, kit)["v"]
    assert group["regions"] == [positions["a"], positions["b"]]
    assert group["owners"] == ["a", "b"] and group["access_refs"] == [0]


def test_assembly_names_distinguish_fitting_and_surface():
    from use_cases.labor9.role_evidence import named_family, case_component
    from use_cases.labor9.wall_zones import family
    from use_cases.labor9.wall_ensemble import family as finish

    for label in ('Pivot door', 'Pivot door, brass handle', 'Pivot door with a pull handle'):
        assert named_family(dict(kind=label, name='Door'), family) == 'door'
    assert named_family(dict(kind='Door hardware', name='Conical pull handle'), family) == 'handle'
    assert case_component(dict(kind='Mobile ladder with rail', name='סולם + מסילה')) != 'drawer_slides'
    assert finish('Mirror cladding panel') == 'mirror'
    assert finish('Corner mirror cladding') == 'corner_trim'
    assert finish('Recessed mirror cladding') == 'recessed_mirror'
    for label in ('Drawer slides', 'Направляющие для ящиков', 'מסילות למגירות'):
        assert case_component(dict(kind=label, name=label)) == 'drawer_slides'
    assert case_component(dict(kind='Drawer with slides', name='Drawer')) == 'drawers'


def test_caption_witness_needs_containment_and_same_location():
    from use_cases.labor9.role_evidence import unique_caption

    group = dict(full=([0, 2, 100, 12], 'Touch opening'), part=([0, 2, 40, 12], 'Touch'))
    assert unique_caption(group) == 'full'
    assert unique_caption(dict(group, other=([1, 2, 45, 12], 'Latch'))) is None
    assert unique_caption(dict(group, other=([0, 22, 40, 32], 'Touch'))) is None
    assert unique_caption(dict(group, other=([60, 2, 100, 12], 'opening'))) is None


def test_measured_rows_follow_cells_independent_of_proposal_count():
    from use_cases.labor9.front_grid import rows_for

    cells = [(0, 100, 49, 150), (51, 100, 100, 150),
             (0, 151, 49, 201), (51, 151, 100, 201)]
    grid = dict(clip=[0, 0, 1000, 1000], quads=cells)
    spans = dict(a=dict(lo=100, hi=150, line=42, mm=500),
                 b=dict(lo=151, hi=201, line=42, mm=500))

    def measure(groups):
        return rows_for(grid, spans, groups, [0, 80, 100, 99])

    whole = [0, 100, 100, 201]
    for proposals in (dict(group=whole), dict(top=[0, 100, 100, 150], bottom=[0, 151, 100, 201]),
                      {str(i): box for i, box in enumerate(cells)}):
        rows = measure(proposals)
        assert [row['height'] for row in rows] == ['a', 'b']
        assert [tuple(c) for row in rows for c in row['columns']] == cells
        assert {k for row in rows for k in row.get('sources', [row['id']])} == set(proposals)
    assert measure(dict(first=whole, conflict=whole)) is None
    assert measure(dict(first=whole, outside=[700, 100, 800, 201])) is None


def test_unassigned_observation_is_preserved_without_creating_a_unit():
    from use_cases.labor9.routing_evidence import Evidence

    element = dict(role='fronts', scope='review', possible_same_as=[],
                   existence='confirmed', purpose='confirmed', observations=['o'])
    key = 'scope.leaf'
    data = dict(elements={'leaf': element},
                assumptions={key: dict(working='include_zone', sources=['elements/leaf'])})
    context = SimpleNamespace(p=data, labels={})
    choices, pending = {}, {}
    link = Evidence.scope(context, choices, {}, pending)[key]
    assert not choices and key in pending
    assert link['status'] == 'unresolved' and not link['creates_unit']
    assert link['zone']['owner'] is None and link['zone']['observations'] == ['o']
    for veto in (dict(possible_same_as=['other']), dict(purpose='unknown'), dict(scope='excluded')):
        data['elements']['leaf'] = dict(element, **veto)
        assert 'zone' not in Evidence.scope(context, {}, {}, {})[key]


def test_registered_plan_survives_initial_elevation_review():
    from use_cases.labor9.understanding_handoff import _views

    raw = dict(views=[dict(view="p", projection="Elevation", content="Detail")])
    review = dict(roles={"p": "elevation"})
    analysis = dict(layers={}, review=review, resolution=dict(roles={"p": "plan_view"}))
    view = _views(raw, analysis, dict(crop_frames={"p": {}}))["p"]
    assert view["projection"] == "Top view"
    assert view["source_projection"] == "Elevation"
    assert review["roles"]["p"] == "elevation"


@pytest.fixture(name='split_evidence')
def projection_pair():
    # Three measured bays on a plan, with a divided upper unit on a separate view.
    shared = dict(company="tenant", run="run", source="document", registry="registry", local=[])
    arrow = dict(tip=[50, 50], axis=1, sign=-1, letter="D")
    spans = {str(i): dict(view="p", axis="x", lo=l, hi=r, line=20, mm=(r-l)*10)
             for i, (l, r) in enumerate([(0, 20), (20, 80), (80, 100)])}
    a = dict(page=1, rotate=0, quads=[], labels={"n": ([35, 5, 65, 12], "Upper cabinet")})
    b = dict(page=1, rotate=0, quads=[(0, 0, 20, 42), (20, 0, 80, 42), (80, 0, 100, 42),
                                      (20, 0, 50, 42), (50, 0, 80, 42)],
             labels={"left": ([25, 10, 35, 15], "Touch"), "right": ([65, 10, 75, 15], "Touch"),
                     "w": ([35, 55, 65, 65], "Worktop")})
    plan = dict(shared, item="plan", views={"p": a}, projections={"p": "Top view"},
                spans=spans, arrows={"p": [arrow]})
    face = dict(shared, item="front", views={"v": b}, projections={"v": "Front elevation"},
                spans={}, arrows={})
    return plan, face


def test_projection_match_independent_of_order_and_corroboration(split_evidence):
    from use_cases.labor9.cross_card import match

    plan, face = split_evidence
    assert not match([face])
    plan["participants"] = [dict(element="unit", view="p", refs=["n"])]
    face["participants"] = [dict(element="pair", view="v", refs=["left", "right"]),
                            dict(element="other", view="another", refs=["left"])]
    link, = match([plan, face])
    assert link["plan_elements"] == ["unit"] and link["face_elements"] == ["pair"]
    assert match([face, plan]) == [link]
    assert link["intervals_mm"] == [200, 600, 200] and link["status"] == "unique_projection"
    assert link["upper"]["fronts"] == 2 and link["upper"]["width_ref"] == "1"
    del face["views"]["v"]["labels"]["left"]
    assert match([plan, face])[0]["upper"] is None
    plan["spans"]["1"]["mm"] += 150
    assert not match([plan, face])


def test_projection_rejects_foreign_repeated_and_ambiguous_evidence(split_evidence):
    from use_cases.labor9.cross_card import match

    plan, face = split_evidence
    for key in ("company", "run", "source", "registry"):
        with pytest.raises(ValueError, match="scope"):
            match([plan, {**face, key: "different"}])
    with pytest.raises(ValueError, match="duplicate"):
        match([plan, face, face])
    rivals = match([plan, face, dict(face, item="other")])
    assert [r["status"] for r in rivals] == ["ambiguous", "ambiguous"]
    assert not match([dict(plan, mark="a"), dict(face, mark="b")])
    assert not match([dict(plan, arrows={}), face])
    assert not match([plan, dict(face, projections={"v": "Room plan"})])
    face["views"]["v"]["page"] += 1
    assert not match([plan, face])


def test_projection_never_picks_first_of_two_identical_bays(split_evidence):
    from use_cases.labor9.cross_card import match

    plan, face = split_evidence
    quads = face["views"]["v"]["quads"]
    quads.extend([(l+200, t, r+200, b) for l, t, r, b in quads])
    assert not match([plan, face])


def test_new_detection_isolates_preview_even_when_pdf_is_identical(sample, monkeypatch):
    from copy import deepcopy
    from use_cases.labor9 import preview_session as memory

    client, scope, blob, facts, provider, _ = sample
    args = ("user", "company", "run", "drawing.pdf", blob)
    choices = {"one": dict(name="Cabinet", quantity=2)}
    state = memory.activate(None, *args, choices)
    prep = preview.prepare(client, scope, blob)
    memory.prepare(state, prep)
    result = preview.run_once(client, scope, blob, prep)
    memory.finish(state, prep, result)
    assert memory.activate(state, *args, choices)["cards"]["one"] is prep
    for pos, value in enumerate(["other-user", "other-company", "new-run", "other.pdf", blob+b"x"]):
        changed = list(args)
        changed[pos] = value
        fresh = memory.activate(state, *changed, choices)
        assert not fresh["cards"] and fresh["pending"] is None
    for row in ({}, {"one": dict(name="New", quantity=2)}, {"one": dict(name="Cabinet", quantity=1)}):
        assert not memory.activate(deepcopy(state), *args, row)["cards"]
    monkeypatch.setattr(repositories, "fetch_latest_ocr_result",
                        lambda *a, **kw: dict(ocr_event_id="replaced", ocr_result=dict(evidence=dict(cycle_facts=facts))))
    next_card = preview.prepare(client, scope, blob)
    memory.prepare(state, next_card)
    assert not state["cards"] and not state["combined"]
    with pytest.raises(ValueError, match="superseded"):
        memory.finish(state, prep, result)
    assert "body" in next_card
    provider.messages.create.assert_called_once()


def test_upload_reset_drops_preview(monkeypatch):
    from state import session

    class Session(dict):
        __setattr__ = dict.__setitem__
        __getattr__ = dict.get

    state = Session(current_run_id="prior", _labor91_preview={"cards": {"a": {}}})
    monkeypatch.setattr(session.st, "session_state", state)
    session.reset_new_estimate_session(clear_upload_widget=False)
    assert "_labor91_preview" not in state


def test_linked_upper_requires_two_free_doors_in_the_measured_bay():
    from use_cases.labor9.document_blocks import _upper

    link = dict(upper=dict(box=[0, 0, 100, 200], division=50, width_ref="w", operation="touch", fronts=2),
                plan_elements=["A"], face_elements=["B"], elevation="v")
    plan = dict(index=dict(spans=dict(w=dict(mm=900))),
                stages=dict(blocks=dict(assumed_scope={"scope.A":dict(role="cabinet", status="owner_pending")})))
    ids = ["f1", "f2"]
    front = dict(fields={i:dict(view="v") for i in ids},
                 classification={i:dict(role="door", activation="touch") for i in ids},
                 frames={"v":dict(width=100, height=200, scale=1, origin=[0,0])},
                 placements=dict(f1=[0,0,49,200], f2=[51,0,100,200]))
    face = dict(stages=dict(front=front, blocks=dict(unassigned_fields=ids,
        assumed_scope={"scope.B":dict(role="fronts", field_refs=ids, status="owner_pending")})))
    assert _upper(link, plan, face)["width_mm"] == 900
    face["stages"]["blocks"]["unassigned_fields"] = ["f1"]
    assert _upper(link, plan, face) is None
    face["stages"]["blocks"]["unassigned_fields"] = ids
    front["placements"]["f2"] = [22, 10, 44, 40]
    assert _upper(link, plan, face) is None


def test_competing_projections_revoke_the_link_without_adding_pairwise_counts(split_evidence):
    from use_cases.labor9.document_blocks import reconcile

    plan, face = split_evidence
    def saved(index):
        k = index["item"]
        scope = dict(user="u", company="tenant", run="run", item=k, quantity=1)
        meta = dict(company="tenant", run="run", source_sha256="document",
                    registry_sha256="registry", ocr_event_id="event", package_sha256=k)
        packet = dict(product=dict(quantity=1), sha256=k)
        return dict(scope=scope, meta=meta, result=dict(index=dict(index, packet=k, package=k),
            stages=dict(packet=packet, blocks=dict(sha256=k, blocks={}))))
    batch = {r["item"]:saved(r) for r in (plan, face, dict(face, item="rival"))}
    result = reconcile(batch)
    for view in result.values():
        assert view["stages"]["blocks"]["blocks"] == {}
        note, = view["assumptions"]
        assert note["quantity_range"] == [1, 3] and not note["creates_unit"]
    assert "document" not in batch["front"]["result"]["stages"]["blocks"]
    batch["front"]["meta"]["ocr_event_id"] = "stale"
    with pytest.raises(ValueError, match="mixed Detection"):
        reconcile(batch)

@pytest.mark.parametrize("caption", [
    "1. Ниша с полками и дверкой 70х40х15 см",
    "Cabinet with drawers and clothes rail",
    "ארון עם דלתות ומגירות",
    "יחידה 70×40×15 ס״מ",
])
def test_caption_ownership_and_ocr_duplicates(caption):
    from use_cases.labor9.detection_input import sheet_notes

    def row(text, views=()):
        return dict(text=text, view_ids=list(views),
                    bbox=dict(top_left_x=10, top_left_y=100, bottom_right_x=450, bottom_right_y=150))
    rows = [row(caption), row(caption + " ."), row("Legend: drawers and shelves"),
            row("ארון מגירות 050-1234567"), row("Cabinet for a@example.com"),
            row("Cabinet 100x50 cm", ["other"]), row("Проект шкаф с ящиками")]
    assert sheet_notes(rows, shared=False) == [caption]
    assert sheet_notes(rows, shared=True) == []
    conflicting = [row("Door 70x40 cm"), row("Door 70x41 cm")]
    assert len(sheet_notes(conflicting, shared=False)) == 2


def test_geometry_input_preserves_scope_and_rejects_mixed_stages(sample):
    from copy import deepcopy
    from use_cases.labor9.labor91 import geometry_input

    client, scope, blob, _, _, _ = sample
    prepared = preview.prepare(client, scope, blob)
    stages = preview.run_once(client, scope, blob, prepared)["stages"]
    original = deepcopy(stages)
    data = geometry_input.build(stages)
    assert data["product"]["quantity"] == 2
    assert data["source"] == stages["packet"]["source"]
    assert data["dimensions"] == stages["packet"]["dimensions"]
    assert data["fields"].keys() == stages["front"]["fields"].keys()
    assert data["blocks"] == stages["blocks"]["blocks"]
    data["product"].clear()
    assert stages == original
    stages["blocks"]["front"] = "foreign"
    with pytest.raises(ValueError, match="modified"):
        geometry_input.build(stages)
    blocks = stages["blocks"]
    blocks.pop("sha256")
    blocks["sha256"] = preview.lab.snapshot_digest(blocks)
    with pytest.raises(ValueError, match="mixed"):
        geometry_input.build(stages)


def test_geometry_field_ownership_cannot_duplicate_or_silently_drop_fields():
    from use_cases.labor9.labor91.geometry_input import _ownership

    front = dict(fields={"A": {}, "B": {}})
    blocks = dict(blocks={"a": dict(field_refs=["A"]), "b": dict(field_refs=[])},
                  operations={"a": {"A": {}}, "b": {}}, unassigned_fields=["B"])
    assert _ownership(front, blocks) == {"A": "a", "B": None}
    blocks["unassigned_fields"].clear()
    with pytest.raises(ValueError, match="field loss"):
        _ownership(front, blocks)
    blocks["blocks"]["b"]["field_refs"].append("A")
    blocks["operations"]["b"]["A"] = {}
    with pytest.raises(ValueError, match="duplicate"):
        _ownership(front, blocks)


@pytest.mark.parametrize(("direction", "height", "split"), [
    ("vertical", 2050, False), ("horizontal", 2050, True), ("vertical", 2800, True),
])
def test_directional_face_preserves_physical_axes_and_real_stock_limits(direction, height, split):
    from use_cases.labor9.labor91.wardrobe import _orient_blank
    from use_cases.wood_cnc_calculation import Blank, StockBatch, layout_joinable_sheet

    dims = {"length": dict(mm=410, refs=["horizontal"]), "width": dict(mm=height, refs=["vertical"])}
    face = dict(role="door_front", dimensions=dims)
    _orient_blank(face, direction)
    assert face["face_axes_mm"] == {"horizontal": 410, "vertical": height}
    assert dims["length"]["refs"] == [direction]
    blank = Blank("door", dims["length"]["mm"], dims["width"]["mm"], 1, rotation_allowed=False)
    layout = layout_joinable_sheet(StockBatch("stock", "sheet", 2440, 1220, 18, (blank,)))
    assert bool(layout["splits"]) == split
    assert not layout["unplaced"]


def test_wardrobe_no_unrequested_rotation_or_foreign_view():
    from use_cases.labor9.labor91.wardrobe import _orient_blank, _view

    for role, direction in (("door_front", None), ("drawer_front", "vertical"), ("fixed_panel", "vertical")):
        row = dict(role=role, dimensions=dict(length={"mm": 450}, width={"mm": 2000}))
        _orient_blank(row, direction)
        assert row["dimensions"]["length"]["mm"] == 450
    with pytest.raises(ValueError, match="different view image"):
        _view({"evidence": {"images": {"v": "other"}}}, "v", {"v": b"wrong"})


def test_drawer_cell_ambiguity_does_not_create_an_instance():
    from use_cases.labor9.labor91.wardrobe import _single, _cells

    cell = {"id": "a", "bbox": [5, 10, 105, 80]}
    assert _single(_cells([16, 22, 92, 65], [cell]), "match") is cell
    with pytest.raises(ValueError, match="ambiguous"):
        _single(_cells([16, 22, 92, 65], [cell, dict(cell, id="b")]), "ambiguous")
    assert not list(_cells([10, 15, 12, 19], [cell]))


def test_rail_count_uses_only_registered_hanging_zones_once(monkeypatch):
    import numpy as np
    from use_cases.labor9.labor91 import wardrobe

    zone = dict(view="inner", element="H", role="hanging_zone", status="located",
                unit="relative_1000", x_span=[0, 1000])
    layout = dict(view_id="inner", shelves=[dict(bbox_px=[0, 90, 200, 95])], bbox_px=[0, 0, 200, 400])
    monkeypatch.setattr(wardrobe, "_lines", lambda *_: [(12, 30, 188, 35), (9, 90, 191, 95), (0, 130, 200, 135)])
    data = dict(contents=dict(zones=[zone, dict(zone), dict(zone, view="other")]))
    hits = wardrobe._rails(data, layout, np.zeros((400, 200)))
    assert [row["source"]["quantity"] for row in hits] == [1]
