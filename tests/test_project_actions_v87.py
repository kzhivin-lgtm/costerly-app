"""Project actions must not cross company, estimate, or Calculation boundaries."""
from unittest.mock import MagicMock

import pandas as pd
import pytest

from use_cases import project_manual_items as items, project_recalculation as recalc
from use_cases.estimation import _objects_project_pricing
from use_cases.project_commercial_terms import proposal_price_rows
from use_cases.proposal_basis import pricing_signature

KEY = "manual-" + "a" * 32
SCOPE = dict(company_id="company", run_id="run", estimate_id="old")


def test_manual_is_price_only_and_uses_normal_arch_and_vat():
    item = items.commercial_item(KEY, " Shelf ", "Plywood", 2, 500)
    record = items.pricing_record(item)
    assert record == dict(object_key=KEY, field="sale_price_unit", value=500,
                          manual_item=dict(name="Shelf", materials="Plywood", quantity=2))
    assert items.manual_rows(pd.DataFrame([record])) == [item]
    assert items.manual_rows(pd.DataFrame([dict(object_key="cabinet", value=20)])) == []
    assert item["self_cost_unit"] is None and item["reviewed"]
    costs, totals = _objects_project_pricing([item], {"delivery": 0, "installation": 0},
                                             architectural_percent=10)
    data = dict(rows=[item], project_costs=costs, summary=totals)
    rows, services = proposal_price_rows(data)
    assert item["sale_price_total"] == 1000
    assert rows[0]["sale_price_total"] == 1080 and services[1]["sale_price_unit"] == 20
    assert totals["vat"] == 198 and totals["total"] == 1298
    assert pricing_signature(data) != pricing_signature(dict(data, rows=[dict(item, name="Rail")]))


@pytest.mark.parametrize("quantity,price", [(1.5, 1), (0, 1), (1, None), (1, -1), (2, "nan"), (1, 1.005)])
def test_invalid_item_does_not_write(quantity, price):
    client = MagicMock()
    with pytest.raises(ValueError):
        items.save_item(client, **SCOPE, key=KEY, name="Shelf", materials="", quantity=quantity, price=price)
    client.table.assert_not_called()


def test_manual_requires_exact_estimate_before_upsert():
    client = MagicMock()
    lookup = client.table.return_value.select.return_value
    lookup.eq.return_value = lookup
    lookup.limit.return_value.execute.return_value.data = []
    with pytest.raises(PermissionError):
        items.save_item(client, **SCOPE, key=KEY, name="Shelf", materials="", quantity=1, price=30)
    assert [call.args for call in lookup.eq.call_args_list] == list(SCOPE.items())
    client.table.return_value.upsert.assert_not_called()


def test_rerun_denies_non_admin_before_data_access(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(recalc, "require_platform_access", MagicMock(side_effect=PermissionError))
    with pytest.raises(PermissionError):
        recalc.load_recalculation(client, **SCOPE, user_id="member")
    with pytest.raises(PermissionError):
        recalc.reserve_recalculation(client, user_id="member", plan={}, source_id="old", request_id="id")
    assert not client.mock_calls


def test_recalculation_keeps_page_diagnostics_and_requires_saved_ocr(monkeypatch):
    client = MagicMock()
    query = MagicMock()
    for method in ("select", "eq", "in_", "order", "limit"):
        getattr(query, method).return_value = query
    client.table.return_value = query
    monkeypatch.setattr(recalc, "_reports", lambda *a: [{"raw_usage": {"input_ids": ["i"]}}])
    monkeypatch.setattr(recalc, "_source_event", lambda *a: {"id": "registry"})
    monkeypatch.setattr(recalc, "load_estimation_original", lambda **kw: b"pdf")
    row = dict(input_id="i", object_id="chair", original_file_ref="original", original_content_sha256="a"*64,
               original_mime_type="application/pdf", original_size_bytes=3, ocr_event_id="ocr",
               input_payload=dict(company_id="company", run_id="run", object=dict(object_id="chair")))
    objects = [dict(object_id="chair", status="review_required")]
    package = {"evidence": {"discovery_review_pages": [1]}, "pages": [{"page_number": 1}]}

    def result(data):
        return MagicMock(data=data)

    query.execute.side_effect = [result([row]), result([{"raw_usage": {"ocr_result": package}}]),
                                 result([{"file_name": "test.pdf"}]), result([row]), result([])]
    plan = recalc._read_reviewed_inputs(client, "company", "run", "old", objects)
    assert plan["saved_inputs"] == [row] and plan["saved_ocr"] == package
    with pytest.raises(ValueError, match="drawing evidence is incomplete"):
        recalc._read_reviewed_inputs(client, "company", "run", "old", objects)
    client.rpc.assert_not_called()


def test_rerun_requires_saved_membership(monkeypatch):
    client = MagicMock()
    monkeypatch.setattr(recalc, "require_platform_access", MagicMock())
    owned = MagicMock()
    monkeypatch.setattr(recalc, "assert_run_owned", owned)
    monkeypatch.setattr(recalc, "project_estimate", lambda *a: [dict(object_id="chair", status="failed")])
    monkeypatch.setattr(recalc, "_reports", lambda *a: [dict(raw_usage=dict(input_ids=[]))])
    with pytest.raises(ValueError, match="File Review"):
        recalc.load_recalculation(client, **SCOPE, user_id="admin")
    owned.assert_called_once_with(client, "run", "company")
    client.rpc.assert_not_called()


def test_new_estimate_only_receives_reviewed_objects(monkeypatch):
    client = MagicMock()
    admin = MagicMock()
    monkeypatch.setattr(recalc, "require_platform_access", admin)
    client.rpc.return_value.execute.return_value.data = "run_estimate_123"
    obj = dict(object_id="chair", object_name="Chair", quantity=3)
    plan = dict(run_id="run", company_id="company", saved_inputs=[
        dict(object_id="chair", input_payload=dict(object=obj))],
        rows=[items.commercial_item(KEY, "Shelf", "", 1, 100)])
    new, rows = recalc.reserve_recalculation(client, user_id="admin", plan=plan,
                                            source_id="old", request_id="123")
    admin.assert_called_once_with(client, "admin")
    assert new == "run_estimate_123" and rows == [obj]
    client.rpc.assert_called_once_with("start_project_recalculation_v87", dict(
        p_company_id="company", p_run_id="run", p_source="old", p_target=new, p_objects=[obj]))


def test_project_item_appears_in_client_pdf():
    import pymupdf
    from use_cases.proposal_pdf import build_proposal_pdf

    rows = [items.commercial_item(KEY, "Kitchen Shelf", "Plywood", 2, 500)]
    costs, summary = _objects_project_pricing(rows, architectural_percent=10)
    pdf = build_proposal_pdf(profile={}, project_name="Shelf", partner_name="", client_name="",
                             snapshot=dict(rows=rows, project_costs=costs, summary=summary))
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        text = " ".join(page.get_text() for page in document).lower()
    assert "kitchen shelf" in text and "plywood" in text and "self cost" not in text


def test_saved_inputs_resume_at_parts_check(monkeypatch):
    from use_cases import estimation_runtime as runtime
    check = MagicMock(return_value={"parts": []})
    plan = MagicMock(return_value={"status": "planned"})
    for name, mock in [("run_parts_check_for_estimate", check),
                       ("_build_and_persist_material_plan", plan), ("_set_object_progress", MagicMock())]:
        monkeypatch.setattr(runtime, name, mock)
    inputs = [dict(input_id="i", input_payload=dict(object=dict(object_id="o")))]
    result = runtime.calculate_saved_inputs(client=object(), company_id="company", run_id="run",
        estimate_id="new", file_name="file.pdf", file_bytes=b"saved", saved_inputs=inputs,
        saved_ocr={"words": ["text"]}, shell={"object_count": 1})
    assert result["estimation"]["estimated_objects"] == 1
    assert check.call_count == 1 and check.call_args.kwargs["inputs"] is inputs
    assert check.call_args.kwargs["ocr_package"] == {"words": ["text"]}
    assert plan.call_args.kwargs["estimate_id"] == "new"


@pytest.mark.parametrize("value", ["", "2.5", "2,5", "-1", "1e3", "1 000", "1000000000"])
def test_object_editor_rejects_non_integer_or_out_of_range_input(value):
    from screens.project_actions import _whole_number
    with pytest.raises(ValueError):
        _whole_number(value, "Price", 9)
    assert _whole_number("1000", "Price", 9) == 1000
    assert _whole_number("1\u202f000", "Price", 9) == 1000
    with pytest.raises(ValueError):
        _whole_number("12\u202f00", "Price", 9)


def test_confirmed_item_is_visible_while_worker_runs_without_changing_review_seed(monkeypatch):
    from concurrent.futures import Future
    from types import SimpleNamespace
    from screens import objects, project_actions
    seed = [{"object_key": "cabinet", "status": "running", "quantity": 1, "name": "Cabinet"}]
    future = Future()
    state = dict(objects_estimation_future_id="active", estimation_batch_future=future,
                 objects_estimation_seed_rows=seed)
    monkeypatch.setattr(objects, "st", SimpleNamespace(session_state=state))
    row = items.commercial_item(KEY, "Shelf", "", 2, 500)
    project_actions._include_saved_item(state, "other", row)
    assert state["objects_estimation_seed_rows"] == seed
    project_actions._include_saved_item(state, "active", row)
    assert len(seed) == 1
    assert objects._current_objects_state("active").data["rows"][-1] == row
    updated = items.commercial_item(KEY, "Shelf", "Plywood", 3, 500)
    project_actions._include_saved_item(state, "active", updated)
    assert objects._persisted_objects_state("active").data["rows"] == [*seed, updated]
    assert not future.done()
