"""14.7: scoped transport, recovery and diagnostics. No remote requests."""
import json
from types import SimpleNamespace

import jsonschema
import pymupdf
import pytest

from agents import anthropic_adapter, compact_json, detection_coverage, detection_version
from agents import detection_membership_v11 as membership
from agents import pdf_page_inspection as pdf
from agents.detection_shared_sources import add_link_schema
from agents.ocr_comparison import OCRComparison
from test_pdf_page_inspection import _sample_pdf, _start_worker_with_stall


def test_resume_only_unfinished_page_and_keep_native_evidence(monkeypatch):
    job = _start_worker_with_stall(monkeypatch, """
original = pdf_page_inspection._native_text_blocks_for_page
def interrupt(page, *, page_number, **kw):
    import os
    if not resume and page_number == 2:
        os._exit(19)
    if resume and page_number == 1:
        os._exit(20)
    return original(page, page_number=page_number, **kw)
pdf_page_inspection._native_text_blocks_for_page = interrupt
""", ocr_marks=True)
    packets = {}
    result = job.collect(dimension_pages=packets)
    assert set(packets) == {1, 2} and all(packets.values())
    assert "dimension_paths" not in result
    expected = pdf.inspect_native_pdf_pages(_sample_pdf(), dpi=200)
    assert result["sources"]["status"] == "succeeded"
    for key in ("text_blocks", "graphic_regions", "vector_line_segments"):
        assert result[key] == expected[key]
    attempts = result["worker_telemetry"]["attempts"]
    assert [(r["worker_exit_code"],r["received_pages"]) for r in attempts] == [(19,1),(0,1)]
    assert result["worker_telemetry"]["completed_pages"] == [1,2]


def test_inactivity_stops_only_the_failed_attempt(monkeypatch):
    job = _start_worker_with_stall(monkeypatch, """
original = pdf_page_inspection._native_text_blocks_for_page
def stall(page, *, page_number, **kw):
    if not resume and page_number == 2:
        time.sleep(30)
    return original(page, page_number=page_number, **kw)
pdf_page_inspection._native_text_blocks_for_page = stall
""")
    result = job.collect(timeout_seconds=2, total_seconds=8)
    info = result["worker_telemetry"]
    assert result["sources"]["status"] == "succeeded"
    assert info["completed_pages"] == [1, 2]
    assert [a["received_pages"] for a in info["attempts"]] == [1, 1]
    assert info["attempts"][0]["timeout_reason"] == "no_page_progress"


def test_missing_final_receipt_cannot_discard_complete_pages(monkeypatch):
    job = _start_worker_with_stall(monkeypatch, """
original = pdf_page_inspection.inspect_native_pdf_pages
def fail_final(*args, **kwargs):
    import os
    original(*args, **kwargs)
    os._exit(21)
pdf_page_inspection.inspect_native_pdf_pages = fail_final
""")
    result = job.collect()
    info = result["worker_telemetry"]
    assert len(info["attempts"]) == 1 and info["worker_exit_code"] == 21
    assert info["error"] and info["completed_pages"] == [1,2]
    assert result["sources"]["status"] == "succeeded"
    assert len(result["text_blocks"]) == len(result["graphic_regions"]) == 1


def test_permanent_failure_is_bounded_and_preserves_other_sheets(monkeypatch):
    job = _start_worker_with_stall(monkeypatch, """
original = pdf_page_inspection._native_text_blocks_for_page
def reject(page, *, page_number, **kw):
    if page_number == 1:
        import os
        os._exit(25)
    return original(page, page_number=page_number, **kw)
pdf_page_inspection._native_text_blocks_for_page = reject
""")
    result = job.collect()
    info = result["worker_telemetry"]
    assert result["sources"]["status"] == "partial"
    assert len(info["attempts"]) == 2 and info["missing_pages"] == [1]
    assert [p["page_number"] for p in result["page_profiles"]] == [2]
    assert len(result["graphic_regions"]) == 1


def test_page_packet_preserves_marks_rotation_and_page_order():
    with pymupdf.open() as doc:
        for r in [90,180,0]:
            page = doc.new_page(width=250, height=100)
            page.insert_text((15,40), str(100+r))
            page.draw_line((15,50),(100,50))
            page.set_rotation(r)
        data = doc.tobytes()
    expected = pdf.inspect_native_pdf_pages(data,dpi=200,ocr_marks=True)
    result = pdf.start_native_pdf_pages_isolated(data,dpi=200,ocr_marks=True).collect()
    for key in ("text_blocks","graphic_regions","vector_line_segments","_vector_pages"):
        assert result[key] == expected[key]
    assert result["worker_telemetry"]["missing_pages"] == []


def test_diagnostics_survive_before_discovery_without_storing_text(monkeypatch):
    comparison = OCRComparison("source", "company", "case.pdf", 2, object())
    saved = []
    monkeypatch.setattr(comparison, "_event", lambda *args: saved.append(args))
    monkeypatch.setattr(detection_coverage, "primary_inputs", lambda *args: {})
    package = dict(
        primary_ocr=dict(ready_to_save=False, pages=[
            dict(page_number=2, sources={"pdf_text":"failed"}, ready_to_save=False)]),
        native_pdf_inspection=dict(worker_telemetry={"missing_pages":[2]}),
        coordinate_ocr=dict(readings=[{"text":"sensitive"}], timeouts={2:{"reason":"workers_busy"}}),
    )
    comparison.prepare_primary(package)
    comparison.prepare_primary(package)
    comparison.primary_receipt.result(timeout=5)
    (op, label, audit, status), = saved
    assert op == "ocr_primary_diagnostics" and status == "failed"
    assert audit["pages"][0]["sources"]["pdf_text"] == "failed"
    assert audit["coordinate_ocr"]["timeouts"][2]["reason"] == "workers_busy"
    assert "sensitive" not in json.dumps(audit)


@pytest.mark.parametrize("invalid", [["a"]*3, ["b"]*5, {"source":"x"}, None])
def test_ownership_uses_named_links_and_retains_other_assignments(monkeypatch, invalid):
    monkeypatch.setattr(detection_version, "DETECTION_1120", True)
    monkeypatch.setattr(anthropic_adapter, "summarize_detection_provider_call", lambda **kw: {})
    schema = dict(type="object",properties={},required=[],additionalProperties=False)
    add_link_schema(schema,True,[],[])
    schema["properties"]["annotation_assignments"] = dict(type="array",items=dict(
        type="object",properties={"id":dict(type="string")},required=["id"]))
    schema["required"].append("annotation_assignments")
    request = dict(model="test", messages=[dict(content=[dict(type="text",text="inventory")])],
                   system=[dict(type="text",text="ownership")],
                   output_config={"format":{"type":"json_schema","schema":schema}})
    wire, inverse = compact_json.prepare(request)
    fmt = wire["output_config"]["format"]["schema"]
    assert fmt["properties"]["source_links"]["items"]["type"] == "object"
    good = dict(source="main",anchor="item",mark="M1",witness="leader")
    row = {"source_links":[good], "annotation_assignments":[["a"]]}
    jsonschema.validate(row,fmt)
    jsonschema.validate({**row,"source_links":[]},fmt)
    row["source_links"].append(invalid)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(row,fmt)
    response = SimpleNamespace(stop_reason="end_turn",content=[
        SimpleNamespace(type="text",text=json.dumps(row))])
    def stream(*args, **kw):
        return compact_json.restore(response,inverse),{}
    assignments, audit = membership.collect_ownership(request,stream=stream,client=None)
    assert assignments == {"source_links":[good],"annotation_assignments":[{"id":"a"}]}
    assert audit["status"] == "incomplete" and audit["invalid_source_links"] == 1
