"""Offline controls for the Membership output gate and the durable Registry audit."""
from copy import deepcopy
import json
from unittest.mock import MagicMock

import httpx
import pytest

from agents.membership_decisions import MembershipCoverageError, require_coverage, resolve
from db.detection_audit import DetectionAuditSaveError, persist_usage_event, restore_registry_usage
from db.repositories import insert_agent_usage_events
from test_detection15 import answer, decision, resolve_fixture
from use_cases.estimation_parts_check_runtime import _source_event
from use_cases.rfq_processing import _persist_detection_audit_before_file_review


def test_full_pair_return_cannot_replace_island_accounting():
    keys = [f"view-{n}" for n in range(89)]
    names = dict.fromkeys(keys, "front_elevation")
    pairs = {f"Q{i:03}": (keys[i], keys[i+1]) for i in range(75)}
    pairs.update({f"X{i+1}": (keys[i], keys[-1-i]) for i in range(24)})
    rows = [decision(t, *p, "insufficient_evidence")
            for t, p in pairs.items()]
    data = answer([], rows)
    data["review_required"] = [dict(affected_ids=keys, pending_ids=[], source_ids=[],
                                    question="Which views belong together?", alternatives="One or many")]
    result = resolve_fixture(data, pairs, names)
    with pytest.raises(MembershipCoverageError, match="Pairs 99/99, island statuses 0/89"):
        require_coverage(result)
    assert not result.included and len(result.coverage["errors"]) == 89
    # A completed negative comparison is legal. No positive quota or inferred standalone.
    explicit = resolve_fixture(answer([], rows, unrelated=keys), pairs, names)
    require_coverage(explicit)
    assert explicit.coverage["complete"] and not explicit.included


def test_confirmed_subset_survives_scoped_review_without_double_counting_pending_notes():
    names = dict.fromkeys("abc", "front_elevation")
    pairs = dict(Q001=("a", "b"))
    data = answer("abc", [decision("Q001", "a", "b")])
    data["review_required"] = [dict(affected_ids=["b", "c", "note"], pending_ids=["c", "note"],
                                    source_ids=["b", "c"], alternatives="A section or a second product",
                                    question="Does the note apply to the second depiction?")]
    def check():
        return resolve(data, pairs=pairs,
                       catalog={k: dict(page_number=1, role="Product View", representation_kind=t)
                                for k, t in names.items()},
                       notes=[dict(annotation_id="note", administrative=False)], inventory=[], marks={})
    result = check()
    require_coverage(result)
    assert result.included == set("ab") and result.coverage["pending_islands"] == 1
    assert not result.coverage["complete"] and result.coverage["pending_ids"] == ["c", "note"]
    data["review_required"][0]["pending_ids"].append("c")
    with pytest.raises(MembershipCoverageError, match="duplicate_pending"):
        require_coverage(check())
    data["review_required"][0]["pending_ids"] = ["c"]
    with pytest.raises(MembershipCoverageError, match="missing_note"):
        require_coverage(check())
    data["review_required"][0]["pending_ids"] = ["c", "b", "note"]
    with pytest.raises(MembershipCoverageError, match="unknown_or_duplicate_island"):
        require_coverage(check())


def test_coverage_rejects_unresolved_only_missing_pairs_and_unowned_sources():
    data = answer("a")
    data["review_required"] = [dict(affected_ids=["a"], pending_ids=["a"], source_ids=["a"],
                                    question="Is this depiction complete?", alternatives="Whole or part")]
    with pytest.raises(MembershipCoverageError, match="pending_without_confirmed_item"):
        require_coverage(resolve_fixture(data, {}, dict(a="front_elevation")))
    kinds = dict(a="front_elevation", b="section")
    with pytest.raises(MembershipCoverageError, match="missing_pair"):
        require_coverage(resolve_fixture(answer([], unrelated="ab"), dict(X1=("a", "b")), kinds))
    source = dict(source="b", anchor="missing", mark="", witness="Section without a valid owner.")
    with pytest.raises(MembershipCoverageError, match="invalid_assignment"):
        require_coverage(resolve_fixture(answer("b", solo="a", links=[source]), {}, kinds))


def registry_event():
    return dict(company_id="demo", run_id="run-1", operation="rfq_detection_visual_registry",
                status="succeeded", total_cost_usd=0.125, duration_seconds=4.25, raw_usage=dict(
                    view_evidence_packages=[{"text": "בדיקה / проверка"}],
                    discovery_coverage_gaps={"review_pages": [4, 2, 4]},
                    drawing_text={"lines": ["private evidence"] * 10000},
                    membership_coverage=dict(issued_pairs=1, answered_pairs=1, issued_islands=2,
                                             statuses={"a": "Member", "b": "Member"}, complete=True,
                                             pending_islands=0, errors=[])))


def test_registry_archive_round_trip_owner_integrity_legacy_and_projection():
    client = MagicMock()
    event = registry_event()
    original = deepcopy(event)
    key = persist_usage_event(client, event)
    table = client.table.return_value
    row = table.upsert.call_args.args[0]
    summary = row["raw_usage"]
    bucket = client.storage.from_.return_value
    bucket.download.assert_not_called()
    assert row["id"] == key and row["total_cost_usd"] == event["total_cost_usd"] and event == original
    assert "private evidence" not in json.dumps(row) and len(json.dumps(summary)) < 1500
    assert summary["file_review_has_views"] and summary["duration_seconds"] == 4.25
    assert summary["discovery_coverage_gaps"]["review_pages"] == [2, 4]
    assert summary["membership_coverage"]["status_count"] == 2
    blob = bucket.upload.call_args.args[1]
    bucket.download.return_value = blob
    with pytest.raises(PermissionError):
        restore_registry_usage(client, summary, company_id="another", run_id="run-1")
    bucket.download.assert_not_called()
    with pytest.raises(ValueError, match="another RFQ"):
        restore_registry_usage(client, summary, company_id="demo", run_id="run-2")
    raw = {**event["raw_usage"], "file_review_has_views": True, "duration_seconds": 4.25}
    for method in ("select", "eq", "limit", "lte", "order"):
        getattr(table, method).return_value = table
    for stored in (summary, json.dumps(summary), raw, json.dumps(raw)):
        table.execute.return_value.data = [dict(row, raw_usage=stored)]
        assert _source_event(client, "demo", "run-1", before="now")["raw_usage"] == raw
    bucket.download.return_value = blob[:-1]
    table.execute.return_value.data = [row, dict(row, raw_usage=raw)]
    with pytest.raises(RuntimeError, match="integrity"):
        _source_event(client, "demo", "run-1", before="now")
    with pytest.raises(ValueError, match="reference"):
        restore_registry_usage(client, {"registry_archive": {}}, company_id="demo", run_id="run-1")


def test_registry_archive_failure_cannot_publish_or_fall_back_to_inline_sql():
    client = MagicMock()
    bucket = client.storage.from_.return_value
    bucket.upload.side_effect = httpx.ReadTimeout("no ACK")
    bucket.download.side_effect = httpx.ReadTimeout("unavailable")
    with pytest.raises(DetectionAuditSaveError) as failed:
        _persist_detection_audit_before_file_review(client=client, usage_events=[registry_event()])
    assert failed.value.diagnostics["stage"] == "rfq_processing.audit_storage"
    assert failed.value.diagnostics["write_attempts"] == bucket.upload.call_count == 2
    assert bucket.upload.call_args_list[0] == bucket.upload.call_args_list[1]
    client.table.assert_not_called()
    with pytest.raises(DetectionAuditSaveError) as bad:
        persist_usage_event(client, dict(registry_event(), run_id=None))
    assert bad.value.diagnostics["stage"] == "rfq_processing.audit_encode"
    assert bucket.upload.call_count == 2
    client.table.assert_not_called()


def test_archive_upload_lost_ack_requires_matching_bytes_and_preserves_failed_diagnostics():
    client = MagicMock()
    bucket = client.storage.from_.return_value
    event = dict(registry_event(), status="failed")
    raw = event["raw_usage"]
    raw["validation_stage"] = "membership_coverage"
    raw["membership_coverage"].update(complete=False, statuses={}, errors=[{"reason": "missing_island"}])
    bucket.upload.side_effect = httpx.ReadTimeout("lost")
    bucket.download.side_effect = lambda path: bucket.upload.call_args.args[1]
    insert_agent_usage_events(client, [event])
    row = client.table.return_value.insert.call_args.args[0][0]
    assert row["status"] == "failed" and row["raw_usage"]["membership_coverage"]["error_count"] == 1
    assert bucket.upload.call_count == 1
    restored = restore_registry_usage(client, row["raw_usage"], company_id="demo", run_id="run-1")
    assert restored["membership_coverage"] == raw["membership_coverage"]
    assert restored["validation_stage"] == "membership_coverage"
