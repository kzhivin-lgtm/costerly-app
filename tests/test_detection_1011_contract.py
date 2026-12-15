from copy import deepcopy

import pytest

from agents.detection_page_receipts import decode_sheet_inventory, sheet_inventory_schema
from agents.detection_membership_wire import isolate_invalid_hypothesis_evidence
from agents.anthropic_adapter import detection_v5_discovery_json_schema
from agents.naming_lab import validate_locked_name_mapping
from use_cases.rfq_processing import _calculation_source_receipt, _discovery_review_pages
from use_cases.estimation_detection_context_v7 import build_context
from use_cases.estimation_dimension_graph import _views
from use_cases.estimation_evidence import _page_refs


def view(left, right, role="object_evidence"):
    box = dict(top_left_x=left, top_left_y=1, bottom_right_x=right, bottom_right_y=30)
    return dict(bbox=box, core_bbox=box, evidence_class=role, classification_reason="drawing",
                visual_description="elevation", representation_kind="elevation", location_hint="centre")


def test_sheet_wire_owns_references_over_order_batch_and_empty_pages():
    rows = [{"page_number":5, "views":[view(12,20),view(1,8)]},{"page_number":3,"views":[]}]
    result, issues = decode_sheet_inventory({"sheets":rows}, [3,5])
    reversed_rows = deepcopy(rows[::-1])
    reversed_rows[-1]["views"].reverse()
    assert (result,issues) == decode_sheet_inventory({"sheets":reversed_rows},[3,5])
    assert not issues
    assert result["page_coverage"][0] == {"page_number":3,"visual_group_ids":[]}
    assert result["visual_groups"] == decode_sheet_inventory({"sheets":[rows[0]]},[5])[0]["visual_groups"]
    assert [g["group_id"] for g in result["visual_groups"]] == [c["group_id"] for c in result["classifications"]]
    base = detection_v5_discovery_json_schema(include_document_scope=False)
    schema = sheet_inventory_schema(base, list(range(1,61)))
    import json
    assert json.dumps(schema).count('"classification_reason"') == 2
    card = schema["properties"]["sheets"]["items"]["properties"]["views"]["items"]
    assert not {"group_id","page_number"}.intersection(card["properties"])


def test_bad_card_and_unsupplied_sheet_do_not_drop_valid_views():
    data={"sheets":[{"page_number":3,"views":[view(1,8),{"evidence_class":"mistyped"}]},
                    {"page_number":5,"views":[view(10,20)]},{"page_number":99,"views":[view(2,9)]}]}
    result, issues = decode_sheet_inventory(data,[3,5])
    assert [i["page_number"] for i in result["visual_groups"]]==[3,5]
    assert [row["page_number"] for row in result["page_coverage"]]==[5]
    assert {i["reason"] for i in issues}=={"invalid_sheet_card","unexpected_sheet"}


def test_local_proof_cannot_take_another_objects_view_or_fact():
    proof=lambda refs: {"source_fact_ids":refs}
    payload={"object_hypotheses":[{"group_ids":["A","B"],"evidence":[proof(["registry_view:C"]),proof(["F4"]),proof(["registry_view:A","registry_view:B"])]}]}
    issues=isolate_invalid_hypothesis_evidence(payload,{},view_pages={"A":1,"B":2,"C":4},facts={"F4":{"page_number":4}})
    assert len(issues[0]["issues"])==2
    assert len(payload["object_hypotheses"][0]["evidence"])==1
    payload["object_hypotheses"][0]["evidence"]=[{**proof(["F4"]), "structural_witness":{"witness_view_id":"C"}}]
    assert not isolate_invalid_hypothesis_evidence(payload,{},view_pages={"A":1,"B":2,"C":4},facts={"F4":{"page_number":4}})


def test_named_rows_bind_by_identity_and_duplicates_still_fail():
    locked=[{"object_id":i, "object_index":""} for i in ("A","B")]
    payload={"names":[{"object_id":"B","name_en":"Door","name_original":""},
                      {"object_id":"A","name_en":"Shelf","name_original":""}]}
    validate_locked_name_mapping(locked,payload)
    assert [v["name_en"] for v in payload["names"]]==["Shelf","Door"]
    with pytest.raises(ValueError):
        validate_locked_name_mapping(locked,{"names":[payload["names"][0]]*2})


def test_disputed_pages_remain_diagnostic_but_valid_views_are_still_required():
    audit={"discovery_coverage_gaps":{"review_pages":[5,4]},"view_evidence_packages":[{}]}
    event={"id":"E","company_id":"C","run_id":"R","raw_usage":audit,
           "status":"succeeded","operation":"rfq_detection_visual_registry"}
    assert _calculation_source_receipt([event]) is True
    assert _discovery_review_pages([event]) == [4, 5]
    assert _calculation_source_receipt([{**event, "status": "failed"}]) is False
    no_views = {**audit, "view_evidence_packages": []}
    assert _calculation_source_receipt([{**event, "raw_usage": no_views}]) is False
    with pytest.raises(ValueError, match="normalized inventory"):
        build_context(inputs=[{"input_payload":{"company_id":"C","run_id":"R"}}],event=event)
    assert _calculation_source_receipt([{**event,"raw_usage":{"view_evidence_packages":[{}]}}]) is True


def test_saved_view_id_survives_handoff_legacy_still_supported():
    page={"page_number":1,"regions":[view(1,8)["bbox"]],"source_view_ids":["view-1"]}
    def views(p):
        refs=_page_refs({"evidence_page_refs":[p]})
        return _views({"object":{"evidence_pages":list(refs)}})
    assert views(page)[0]["source_view_id"]=="view-1"
    assert "source_view_id" not in views({k:v for k,v in page.items() if k!="source_view_ids"})[0]
    with pytest.raises(ValueError,match="source view IDs"):
        views({**page,"source_view_ids":[]})


@pytest.mark.parametrize(("role", "kind", "confirmed"), [
    ("document_context", "title_block", True),
    ("document_context", "plan", False),
    ("object_evidence", "section", False),
])
def test_bad_geometry_preserves_other_views_and_checks_technical_receipts(role, kind, confirmed):
    from agents.detection_page_receipts import isolate_geometry
    bad = {**view(20, 30, role), "representation_kind": kind}
    payload, _ = decode_sheet_inventory({"sheets": [{"page_number": 1, "views": [view(1, 8), bad]}]}, [1])
    retained, rejected = payload["visual_groups"]
    issue = {"page_number": 1, "group_id": rejected["group_id"]}
    cleaned, disputed, withheld = isolate_geometry(payload, [issue], {1})
    assert cleaned["visual_groups"] == [retained]
    assert bool(cleaned["page_coverage"]) is confirmed
    assert disputed == (set() if confirmed else {1})
    assert withheld[0]["visual_description"] == bad["visual_description"]
    assert isolate_geometry(payload, [{**issue, "page_number": 2}], {1}) is None
    assert isolate_geometry(payload, [issue, {**issue, "group_id": retained["group_id"]}], {1}) is None


def test_conflicting_candidate_exemptions_leave_the_source_candidate_available():
    from agents.detection_page_receipts import scoped_candidate_exceptions
    def row(key, reason):
        return {"candidate_region_id": key, "reason": reason}
    valid, issues = scoped_candidate_exceptions([
        row("A", "stamp"), row("A", "stamp"), row("B", "stamp"), row("B", "window"), row("foreign", "cover"),
    ], {"A", "B"})
    assert valid == [row("A", "stamp")]
    assert {issue["reason"] for issue in issues} == {"conflicting_candidate_exceptions", "invalid_candidate_exception"}


def test_same_box_different_identity_requires_issued_owner():
    from use_cases.estimation_detection_context_v7 import resolve_frozen_view
    box = view(1, 8)["bbox"]
    packages = [{"page_number": 1, "bbox": box, "visual_group_id": key} for key in ("A", "B")]
    local = {"page_number": 1, "bbox": {**box, "top_left_x": 1.00000000001}, "source_view_id": "A"}
    assert resolve_frozen_view(local, packages, ["A"]) == packages[0]
    with pytest.raises(ValueError, match="was not published"):
        resolve_frozen_view({**local, "source_view_id": "B"}, packages, ["A"])
    for wrong in ({"bbox": {**box, "top_left_x": 2}}, {"page_number": 2}):
        with pytest.raises(ValueError, match="missing/ambiguous"):
            resolve_frozen_view({**local, **wrong}, packages, ["A"])
    with pytest.raises(ValueError, match="missing/ambiguous"):
        resolve_frozen_view({"page_number": 1, "bbox": box}, packages, ["A"])


@pytest.mark.parametrize(("failures", "committed", "expected_success"), [
    ([], False, True),
    (["57014"], False, True),
    (["lost"], True, True),
    (["lost"] * 3, True, True),
    (["57014"] * 3, False, False),
    (["23514"], False, False),
])
def test_registry_write_uses_one_identity_and_never_echoes_evidence(monkeypatch, failures, committed, expected_success):
    from types import SimpleNamespace
    import json
    import httpx
    from postgrest import SyncPostgrestClient
    from db.detection_audit import DetectionAuditSaveError
    from use_cases.rfq_processing import _persist_detection_audit_before_file_review

    monkeypatch.setattr("db.detection_audit.time.sleep", lambda delay: None)
    audit = {"views": ["sample"], "value": "literal"}
    event = {"operation": "rfq_detection_visual_registry", "raw_usage": audit,
             "run_id": "test-run", "company_id": "test-company", "duration_seconds": 2.5}
    keys, saved = [], {}
    def dispatch(request):
        if request.method == "GET":
            assert request.url.params["select"] == "id"
            assert request.url.params["id"] == "eq." + keys[0]
            assert request.url.params["run_id"] == "eq.test-run"
            assert request.url.params["company_id"] == "eq.test-company"
            return httpx.Response(200, json=[{"id": k} for k in saved])
        assert request.url.params["on_conflict"] == "id"
        assert {"return=minimal", "resolution=ignore-duplicates"} <= set(request.headers["prefer"].split(","))
        row = json.loads(request.content)
        assert "duration_seconds" not in row
        assert row["raw_usage"] == {**audit, "duration_seconds": 2.5, "file_review_has_views": False}
        keys.append(row["id"])
        issue = failures[len(keys)-1] if len(keys) <= len(failures) else None
        if issue is None or (issue == "lost" and committed):
            saved.setdefault(row["id"], row)
        if issue == "lost":
            raise httpx.ReadTimeout("response unavailable")
        if issue:
            return httpx.Response(500 if issue == "57014" else 400,
                                  json={"code": issue, "message": "fixture", "details": None, "hint": None})
        return httpx.Response(201)
    with httpx.Client(base_url="https://database.invalid", transport=httpx.MockTransport(dispatch)) as http:
        pg = SyncPostgrestClient("https://database.invalid", http_client=http)
        client = SimpleNamespace(table=pg.from_)
        if expected_success:
            _persist_detection_audit_before_file_review(client=client, usage_events=[event])
            assert len(saved) == 1
        else:
            with pytest.raises(DetectionAuditSaveError) as failure:
                _persist_detection_audit_before_file_review(client=client, usage_events=[event])
            assert failure.value.diagnostics["error_code"] == failures[-1]
            assert failure.value.diagnostics["write_attempts"] == len(failures)
    assert len(set(keys)) == 1
    assert len(keys) == min(3, len(failures) + int(expected_success))
    assert event["raw_usage"] == audit


def test_usage_handoff_and_bulk_use_schema_on_first_request():
    from types import SimpleNamespace
    import json
    import httpx
    from postgrest import SyncPostgrestClient
    from db.repositories import insert_agent_usage_event_returning_id, insert_agent_usage_events

    captured = []
    def dispatch(request):
        assert "return=minimal" in request.headers["prefer"]
        captured.append(json.loads(request.content))
        return httpx.Response(201)
    with httpx.Client(base_url="https://database.invalid", transport=httpx.MockTransport(dispatch)) as http:
        pg = SyncPostgrestClient("https://database.invalid", http_client=http)
        client = SimpleNamespace(table=pg.from_)
        event = {"operation": "document_ocr", "duration_seconds": 0, "raw_usage": {"pages": ["p"]}}
        receipt = insert_agent_usage_event_returning_id(client, event)
        insert_agent_usage_events(client, [event])
    assert captured[0]["id"] == receipt
    for row in (captured[0], captured[1][0]):
        assert row["raw_usage"] == {"pages": ["p"], "duration_seconds": 0}
        assert "duration_seconds" not in row
    assert "id" not in event and event["raw_usage"] == {"pages": ["p"]}


def test_card_replacement_prunes_only_after_acknowledged_upsert():
    from types import SimpleNamespace
    import json
    import httpx
    from postgrest import SyncPostgrestClient
    from postgrest.exceptions import APIError
    from db.repositories import upsert_rfq_detection_result

    saved = {"stale", "keep"}
    fail = True
    def dispatch(request):
        if request.url.path.endswith("rfq_runs"):
            return httpx.Response(201)
        if request.method == "POST":
            if fail:
                return httpx.Response(400, json={"code":"23514","message":"invalid","hint":None,"details":None})
            saved.update(row["object_id"] for row in json.loads(request.content))
            return httpx.Response(201)
        assert request.url.params["run_id"] == "eq.run"
        if request.method == "GET":
            assert request.url.params["select"] == "object_id"
            return httpx.Response(200, json=[{"object_id": k} for k in sorted(saved)])
        assert request.method == "DELETE" and request.url.params["object_id"] == "in.(stale)"
        saved.remove("stale")
        return httpx.Response(204)
    with httpx.Client(base_url="https://database.invalid", transport=httpx.MockTransport(dispatch)) as http:
        pg = SyncPostgrestClient("https://database.invalid", http_client=http)
        client = SimpleNamespace(table=pg.from_)
        result = {"rfq_run": {"run_id":"run"}, "detected_objects": [{"object_id":"keep"},{"object_id":"new"}]}
        with pytest.raises(APIError):
            upsert_rfq_detection_result(client, result)
        assert saved == {"stale","keep"}
        fail = False
        upsert_rfq_detection_result(client, result)
        upsert_rfq_detection_result(client, result)
        assert saved == {"keep","new"}


def test_review_projection_preserves_legacy_registry_and_ocr_cost():
    import httpx
    from types import SimpleNamespace
    from postgrest import SyncPostgrestClient
    from db.repositories import fetch_agent_usage_events
    from use_cases.rfq_processing import _latest_runtime_timings
    base = {"status":"succeeded","agent_name":"detection","total_cost_usd":0}
    registry = {"operation":"rfq_detection_visual_registry", **base}
    records = [{**registry,"id":"old"}, {**registry,"id":"new","has_views":True,"review_pages":[4]},
               {**base,"id":"ocr","operation":"document_ocr","total_cost_usd":0.1},
               {**base,"id":"cycle","operation":"rfq_processing_cycle","duration_seconds":1.5}]
    calls = []
    def dispatch(request):
        params = request.url.params
        calls.append(params["select"])
        assert params["run_id"] == "eq.run"
        if params["select"] == "id,raw_usage":
            assert params["id"] == "in.(old)"
            return httpx.Response(200,json=[{"id":"old","raw_usage":{"view_evidence_packages":[{"id":"V"}]}}])
        return httpx.Response(200,json=records)
    with httpx.Client(base_url="https://database.invalid", transport=httpx.MockTransport(dispatch)) as http:
        client = SimpleNamespace(table=SyncPostgrestClient("https://database.invalid",http_client=http).from_)
        df = fetch_agent_usage_events(client,"run")
    rows = df.to_dict("records")
    assert _calculation_source_receipt(rows[:1]) is True
    assert _calculation_source_receipt(rows) is True
    assert _calculation_source_receipt(rows[1:2]) is True
    assert _discovery_review_pages(rows) == [4]
    assert _latest_runtime_timings(df)["detection_cost"] == 0.1
    assert _latest_runtime_timings(df)["total_seconds"] == 1.5
    assert len(calls) == 2 and "*" not in calls[0]
