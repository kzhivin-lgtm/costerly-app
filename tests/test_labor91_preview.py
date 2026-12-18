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
