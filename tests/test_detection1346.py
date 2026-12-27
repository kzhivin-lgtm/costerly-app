"""Local Detection 13.4.6 checks. No model calls, network or database."""
from concurrent.futures import Future
from copy import deepcopy
from io import BytesIO
import json
from threading import Event
from types import SimpleNamespace
from unittest.mock import MagicMock

from PIL import Image
import pytest

from agents import ocr_comparison as comparison
from agents.detection_page_fusion import rectangle
from agents.island_layout import improved_sheet
from db.repositories import fetch_latest_ocr_result
from island_fixture import card, sheet
from use_cases.ocr_archive import archive_usage, restore_usage
from use_cases.rfq_processing import _save_original


def test_archive_round_trip_rejects_corruption_and_wrong_owner_or_run():
    client = MagicMock()
    bucket = client.storage.from_.return_value
    raw = dict(ocr_result={"evidence": {"lines": [1, 2], "text": "קיר / стена"}},
               detection_context="chosen", candidate_ocr_context="candidate", provider_usage={"pages": 1})
    event = dict(company_id="company", run_id="r", raw_usage=raw)
    receipt = {}
    archived = archive_usage(client, event, receipt, store=_save_original)
    blob = bucket.upload.call_args.args[1]
    assert receipt["gzip_bytes"] == len(blob)
    bucket.download.return_value = blob
    ref = archived["raw_usage"]
    assert "ocr_result" not in ref and "candidate_ocr_context" not in ref
    assert restore_usage(client, ref, company_id="company", run_id="r") == raw
    assert event["raw_usage"] == raw
    query = client.table.return_value
    for method in ("select", "eq", "order", "limit", "lte"):
        getattr(query, method).return_value = query
    for stored in (raw, json.dumps(raw), ref):
        query.execute.return_value.data = [dict(company_id="company", id="ocr", raw_usage=stored)]
        expected = dict(ocr_event_id="ocr", ocr_result=raw["ocr_result"], detection_context="chosen")
        assert fetch_latest_ocr_result(client, "r") == expected
        assert fetch_latest_ocr_result(client, "r", company_id="company", before="now") == expected
    bucket.download.reset_mock()
    with pytest.raises(PermissionError):
        restore_usage(client, ref, company_id="other", run_id="r")
    bucket.download.assert_not_called()
    with pytest.raises(ValueError, match="another RFQ"):
        restore_usage(client, ref, company_id="company", run_id="another")
    bucket.download.return_value = bytes([blob[0] ^ 1]) + blob[1:]
    with pytest.raises(RuntimeError, match="integrity"):
        restore_usage(client, ref, company_id="company", run_id="r")


def test_failed_upload_has_no_ledger_reference():
    client = MagicMock()
    bucket = client.storage.from_.return_value
    bucket.upload.side_effect = TimeoutError
    bucket.download.return_value = b"unexpected"
    receipt = {}
    with pytest.raises(TimeoutError):
        archive_usage(client, dict(run_id="r", company_id="co", raw_usage={"ocr_result": {}}),
                      receipt, store=_save_original)
    assert receipt["stage"] == "storage" and "ocr_archive" not in receipt
    assert bucket.upload.call_count == 2


def test_clipped_retry_needs_graphics_and_ocr_without_lost_neighbours():
    core = [20, 10, 102, 150]
    missed = [300, 5, 410, 100]
    old = sheet(card(b=(52, 12, 123, 122)), card("title_block", b=(410, 180, 480, 210)))
    new = sheet(card(b=core), card(b=missed))
    original = deepcopy((old, new))
    outline = [dict(box=missed, basis="measured_outline")]
    page = dict(cr={"c1": dict(box=core, sources=[["pdf", "v"]])},
                ev=[dict(box=[21, 16, 45, 28], text="400")])
    got = improved_sheet(old, new, outline, page)
    assert got == sheet(new["islands"][0], old["islands"][1], new["islands"][1])
    assert original == (old, new)
    protected = sheet(*old["islands"], new["islands"][1])
    for change in (
        dict(cr={}), dict(ev=[]),
        dict(ev=page["ev"] + [dict(box=[95, 30, 119, 38], text="20")]),
        dict(cr={"c1": dict(box=core, sources=[["fusion_text_cluster", "v"]])}),
    ):
        assert improved_sheet(old, new, outline, page | change) == protected
    close = sheet(*old["islands"], card(b=(24, 50, 40, 68)))
    assert improved_sheet(close, new, outline, page) == sheet(*close["islands"], new["islands"][1])
    assert improved_sheet(old, dict(new, p=2), outline, page) is None


def test_crops_reuse_by_provider_and_join_failed_writes(monkeypatch):
    monkeypatch.setattr(comparison, "get_secret", lambda _: "fixture")
    run = comparison.OCRComparison.for_document(b"file", "co", "file.pdf", 2, None)
    buf = BytesIO()
    size = (160, 120)
    Image.new("L", size, 255).save(buf, "PNG")
    for p in (1, 2):
        f = Future()
        f.set_result((dict(image_sha256="same", response_ref="ref", raster_size=size), []))
        run.inputs[p] = buf.getvalue(), f
    run.primary_ready = True
    run.primary_rows = {}
    events = []
    monkeypatch.setattr(run, "_event", lambda op, m, meta, status, *a: events.append((op, meta, status)))
    calls = []
    def read(*args):
        calls.append("google")
        return {"text": "100"}, [dict(text="100", bbox=rectangle((20, 10, 43, 19)))], 1, 0
    def second(**kw):
        calls.append("mistral")
        return dict(usage=dict(pages_processed=1))
    monkeypatch.setattr(comparison.vision, "read_page", read)
    monkeypatch.setattr(comparison, "run_mistral_ocr", second)
    monkeypatch.setattr(comparison, "get_mistral_ocr_model", lambda: "test")
    monkeypatch.setattr(comparison, "calculate_ocr_page_cost_usd", lambda **kw: {"total_cost_usd": 0})
    def store(**kw):
        import gzip
        if "usage" in json.loads(gzip.decompress(kw["file_bytes"])):
            raise TimeoutError
        return SimpleNamespace(storage_ref="stored")
    monkeypatch.setattr(comparison, "persist_estimation_original", store)
    bounds = rectangle((10, 10, 100, 90))
    label = dict(page_number=1, source="mistral_ocr", text="100", source_bbox_px=None,
                 source_image_bbox=bounds, reading_id="unplaced")
    ev = dict(literal_items=[label], missing_readings=[dict(page_number=2, bbox=bounds)])
    run._finish([dict(page_number=p, dimensions=size) for p in (1, 2)], ev, {}, [], [])
    assert sorted(calls) == ["google", "mistral"]
    assert events[-1][0] == "ocr_comparison_manifest" and events[-1][2] == "failed"
    google, mistral = events[-1][1]["rereads"]
    assert google["page_number"] == 1 and google["response_ref"] == "stored"
    assert mistral["page_number"] == 2 and mistral["storage_error"] == "TimeoutError"
    assert label["coordinate_basis"] == "corroborated_crop_pixels"


def test_crops_do_not_wait_for_storage_before_returning_readings(monkeypatch):
    seen, release = Event(), Event()
    monkeypatch.setattr(comparison, "get_secret", lambda _: "key")
    run = comparison.OCRComparison.for_document(b"doc", "co", "file.pdf", 1, None)
    monkeypatch.setattr(comparison.vision, "read_page", lambda *a: ({"ok": True}, [{"text":"2"}], 1, 0))
    monkeypatch.setattr(run, "_event", lambda *args: None)
    def store(**kw):
        seen.set()
        assert release.wait(4)
        return SimpleNamespace(storage_ref="stored")
    monkeypatch.setattr(comparison, "persist_estimation_original", store)
    data = BytesIO()
    Image.new("L", (40, 20), 255).save(data, "PNG")
    try:
        job, rows = run._read("google", "crop", 1, data.getvalue(), comparison.monotonic())
        assert seen.wait(3) and not job.done() and rows == [{"text": "2"}]
    finally:
        release.set()
    assert job.result(3)["response_ref"] == "stored"
