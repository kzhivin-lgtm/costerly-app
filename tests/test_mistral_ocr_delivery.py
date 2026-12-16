import asyncio
import json
from collections import Counter
from threading import Event
from time import perf_counter

import httpx
import pytest

from agents import mistral_ocr_delivery as delivery


def ocr_response():
    return httpx.Response(200, json={
        "model": "mistral-ocr-4-1",
        "pages": [{"index": 0, "markdown": "drawing"}],
        "usage_info": {"pages_processed": 1},
    })


def install_mock(monkeypatch, handler):
    client = httpx.AsyncClient
    monkeypatch.setattr(
        delivery.httpx, "AsyncClient",
        lambda **kwargs: client(transport=httpx.MockTransport(handler), **kwargs),
    )
    monkeypatch.setattr(
        delivery, "get_secret",
        lambda name, default=None: "test-api-key" if name == "MISTRAL_API_KEY" else default,
    )


@pytest.mark.parametrize('pages, override, budgets', [
    (1, None, (12, 14)), (15, None, (60, 14)), (15, 60, (60,)),
])
def test_deadlines_keep_single_page_and_retry_policy(monkeypatch, pages, override, budgets):
    install_mock(monkeypatch, lambda request: ocr_response())
    with delivery.MistralOCRStage(pages, 4, single_attempt_seconds=override) as stage:
        assert stage.budgets == budgets
        assert stage.workers == min(4, pages)


def test_success_on_second_attempt_reuses_completed_pages(monkeypatch):
    calls = Counter()

    async def request_handler(request):
        document = json.loads(request.content)["document"]["image_url"]
        calls[document] += 1
        if document.endswith(",YmV0YQ==") and calls[document] == 1:
            raise httpx.ReadTimeout("The read operation timed out")
        return ocr_response()

    install_mock(monkeypatch, request_handler)
    with delivery.MistralOCRStage(2, 4) as stage:
        stage.submit(0, "page-1.png", b"alpha", "evidence")
        stage.submit(1, "page-2.png", b"beta", "evidence")
        assert [index for index, _ in stage.collect()] == [0, 1]

    audit = stage.delivery
    assert sorted(calls.values()) == [1, 2]
    assert audit["successful_attempt"] == 2
    assert audit["recovered_pages"] == {2: 2}
    assert audit["request_count"] == 3
    assert [attempt["page_timeout_seconds"] for attempt in audit["attempts"]] == [60, 14]
    assert [p["page_number"] for p in audit["attempts"][1]["pages"]] == [2]
    serialized = json.dumps(audit)
    assert "test-api-key" not in serialized and "data:image" not in serialized


def test_optional_drawing_crop_keeps_completed_sibling_without_retry(monkeypatch):
    async def request_handler(request):
        payload = json.loads(request.content)
        assert "bbox_annotation_format" in payload
        if payload["document"]["image_url"].endswith(",YmV0YQ=="):
            raise httpx.ReadTimeout("The read operation timed out")
        return ocr_response()

    install_mock(monkeypatch, request_handler)
    with delivery.MistralOCRStage(2, 2, single_attempt_seconds=1) as stage:
        stage.submit(0, "view.jpg", b"alpha", "view_literals")
        stage.submit(1, "view.jpg", b"beta", "view_literals")
        assert [index for index, _ in stage.collect(allow_partial=True)] == [0]

    assert stage.delivery["attempt_count"] == 1
    assert stage.delivery["completed_pages"] == [1]
    assert stage.delivery["missing_pages"] == [2]
    assert stage.delivery["request_count"] == 2


def test_single_retry_distinguishes_timeouts_before_and_after_headers(monkeypatch):
    class StalledBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'{"pages": ['
            raise httpx.ReadTimeout("The read operation timed out")

    calls = 0

    async def request_handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadTimeout("The read operation timed out")
        return httpx.Response(200, headers={"x-request-id": "provider-id"}, stream=StalledBody())

    install_mock(monkeypatch, request_handler)
    with delivery.MistralOCRStage(1, 4) as stage:
        stage.submit(0, "page.png", b"source", "evidence")
        assert stage.collect(allow_partial=True) == []

    assert calls == 2
    assert stage.delivery["successful_attempt"] is None
    assert stage.delivery["missing_pages"] == [1]
    first, second = (a["pages"][0] for a in stage.delivery["attempts"])
    assert (first["timeout_seconds"], second["timeout_seconds"]) == (12, 14)
    assert not first["response_headers_received"]
    assert second["response_headers_received"] and second["response_bytes"] > 0
    assert second["headers"]["x-request-id"] == "provider-id"
    assert second["http_status"] == 200
    assert second["outcome"] == "timeout"
    assert first["request_sha256"] == second["request_sha256"]


def test_deadline_actually_cancels_inflight_work_on_large_document(monkeypatch):
    cancelled = asyncio.Event()

    async def request_handler(request):
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    install_mock(monkeypatch, request_handler)
    started = perf_counter()
    with delivery.MistralOCRStage(7, 4, single_attempt_seconds=0.1) as stage:
        stage.submit(0, "page.png", b"source", "evidence")
        with pytest.raises(delivery.MistralOCRDeliveryError) as error:
            stage.collect()

    assert cancelled.is_set()
    assert perf_counter() - started < 2
    assert error.value.delivery["attempt_count"] == 1
    assert error.value.delivery["successful_attempt"] is None
    assert error.value.delivery["missing_pages"] == [1]


def test_queued_page_gets_full_timeout_after_waiting_for_slot(monkeypatch):
    async def request_handler(request):
        document = json.loads(request.content)["document"]["image_url"]
        if document.endswith(",YWxwaGE="):
            await asyncio.Event().wait()
        return ocr_response()

    install_mock(monkeypatch, request_handler)
    with delivery.MistralOCRStage(2, 1, single_attempt_seconds=0.1) as stage:
        stage.submit(0, "page-1.png", b"alpha", "evidence")
        stage.submit(1, "page-2.png", b"beta", "evidence")
        assert [index for index, _ in stage.collect(allow_partial=True)] == [1]

    stalled, queued = stage.delivery["attempts"][0]["pages"]
    assert stalled["outcome"] == "timeout"
    assert queued["worker_acquired_seconds"] >= 0.05
    assert queued["timeout_seconds"] == 0.1
    assert queued["request_dispatched"] and queued["response_headers_received"]


def test_permanent_page_failure_does_not_cancel_sibling_retry(monkeypatch):
    calls = Counter()

    async def request_handler(request):
        image = json.loads(request.content)["document"]["image_url"]
        calls[image] += 1
        if image.endswith(",YWxwaGE="):
            return httpx.Response(400)
        if calls[image] == 1:
            raise httpx.ConnectError("Connection closed")
        return ocr_response()

    install_mock(monkeypatch, request_handler)
    with delivery.MistralOCRStage(2, 4) as stage:
        stage.submit(0, "page-1.png", b"alpha", "evidence")
        stage.submit(1, "page-2.png", b"beta", "evidence")
        assert [index for index, _ in stage.collect(allow_partial=True)] == [1]

    assert sorted(calls.values()) == [1, 2]
    assert stage.delivery["outcome"] == "partial"
    assert stage.delivery["recovered_pages"] == {2: 2}


def test_http_authentication_failure_has_no_retry(monkeypatch):
    install_mock(monkeypatch, lambda _request: httpx.Response(401))
    with delivery.MistralOCRStage(1, 1) as stage:
        stage.submit(0, "page.png", b"source", "evidence")
        with pytest.raises(delivery.MistralOCRDeliveryError):
            stage.collect()
    assert stage.delivery["attempt_count"] == 1
    assert stage.delivery["attempts"][0]["pages"][0]["http_status"] == 401


def test_failed_delivery_survives_ocr_fallback(monkeypatch):
    from use_cases.rfq_processing import _run_optional_ocr, _ocr_storage_usage

    audit = {"outcome": "failed", "attempt_count": 3, "missing_pages": [1]}

    def fail(**kwargs):
        assert kwargs["bounded_delivery"]
        assert kwargs["expected_page_count"] == 1
        raise delivery.MistralOCRDeliveryError("Timed out", audit)

    monkeypatch.setattr("use_cases.rfq_processing.run_mistral_document_evidence_ocr", fail)
    stored, for_detection = _run_optional_ocr(
        file_name="source.pdf", file_bytes=b"fixture", expected_page_count=1,
    )
    assert for_detection is None
    persisted = _ocr_storage_usage(stored)["ocr_result"]["ocr_delivery"]
    assert {key: persisted[key] for key in audit} == audit
    assert persisted["source_bytes"] == len(b"fixture")
    assert len(persisted["source_sha256"]) == 64


def test_pdf_production_route_keeps_rendering_overlapped_and_reports_retry(monkeypatch):
    from agents.ocr_rendering import run_mistral_document_evidence_ocr

    request_started = Event()
    calls = Counter()

    async def request_handler(request):
        page = json.loads(request.content)["document"]["image_url"]
        calls[page] += 1
        request_started.set()
        if page.endswith(",YmV0YQ==") and calls[page] == 1:
            raise httpx.ReadTimeout("The read operation timed out")
        return ocr_response()

    def page_streamer(*_args, **_kwargs):
        yield 0, b"alpha"
        assert request_started.wait(timeout=2), "OCR should start during rendering"
        yield 1, b"beta"

    install_mock(monkeypatch, request_handler)
    package = run_mistral_document_evidence_ocr(
        file_name="drawing.pdf", file_bytes=b"fixture",
        page_streamer=page_streamer, bounded_delivery=True, expected_page_count=2,
        native_page_inspector=lambda *_args, **_kwargs: {"sources": {"status": "succeeded"}},
        native_embedding_preloader=lambda _regions: {},
    )
    assert [page["page_number"] for page in package["pages"]] == [1, 2]
    assert package["transport"]["request_count"] == 3
    assert package["usage"]["pages_processed"] == 2
    assert package["ocr_delivery"]["successful_attempt"] == 2
    assert package["ocr_delivery"]["recovered_pages"] == {2: 2}


def test_annotated_page_profile_keeps_successful_pages_and_raw_source_indices(monkeypatch):
    from agents.ocr_rendering import run_mistral_document_evidence_ocr

    requests = Counter()

    async def request_handler(request):
        payload = json.loads(request.content)
        failed_page = payload["document"]["image_url"].endswith(",YWxwaGE=")
        assert payload["include_blocks"]
        requests[(failed_page, "bbox_annotation_format" in payload)] += 1
        if failed_page:
            raise httpx.ReadTimeout("Timeout before headers")
        return ocr_response()

    install_mock(monkeypatch, request_handler)
    package = run_mistral_document_evidence_ocr(
        file_name="drawing.pdf", file_bytes=b"fixture",
        page_streamer=lambda *_args, **_kw: iter([(0, b"alpha"), (1, b"beta")]),
        bounded_delivery=True, expected_page_count=2, annotate_page_images=True,
        native_page_inspector=lambda *_args, **_kw: {"sources": {"status": "succeeded"}},
        native_embedding_preloader=lambda _regions: {},
    )
    assert [page["page_number"] for page in package["pages"]] == [2]
    assert package["usage"]["pages_processed"] == 1
    assert package["raw_response"]["source_page_indices"] == [1]
    assert package["ocr_delivery"]["missing_pages"] == [1]
    assert package["ocr_delivery"]["planned_attempt_seconds"] == [60, 14]
    assert requests == {(True, True): 1, (True, False): 1, (False, True): 1}


def test_complete_provider_failure_keeps_native_facts_and_local_page_frame(monkeypatch):
    from io import BytesIO

    from PIL import Image

    from agents.ocr_rendering import run_mistral_document_evidence_ocr
    from agents.anthropic_adapter import _source_dimensions_by_page

    page = BytesIO()
    Image.new("RGB", (1180, 820), "white").save(page, format="PNG")
    dimensions_seen = []

    class LocalNumbers:
        def submit(self, page_number, image):
            assert page_number == 1
            assert image == page.getvalue()

        def collect(self, frames):
            dimensions_seen.extend(frames)
            return [{"page_number": 1, "text": "430", "source": "local_reader"}], {"status": "complete"}

    async def timeout(_request):
        raise httpx.ReadTimeout("Timeout before headers")

    install_mock(monkeypatch, timeout)
    monkeypatch.setattr("agents.ocr_rendering.CoordinateOCR", LocalNumbers)
    package = run_mistral_document_evidence_ocr(
        file_name="drawing.pdf", file_bytes=b"fixture",
        page_streamer=lambda *_args, **_kw: iter([(0, page.getvalue())]),
        bounded_delivery=True, expected_page_count=1, annotate_page_images=True,
        native_page_inspector=lambda *_args, **_kw: {
            "text_blocks": [{"page_number": 1, "text": "Panel", "bbox": {
                "top_left_x": 10, "top_left_y": 40, "bottom_right_x": 50, "bottom_right_y": 60,
            }}],
            "sources": {"status": "succeeded"},
        },
        native_embedding_preloader=lambda _regions: {},
    )
    assert package["status"] == "failed"
    assert package["pages"] == []
    assert package["ocr_delivery"]["missing_pages"] == [1]
    assert dimensions_seen == [{"page_number": 1, "dimensions": {"width": 1180, "height": 820}}]
    assert _source_dimensions_by_page(package) == {1: (1180, 820)}
    assert package["evidence"]["numeric_labels"][0]["text"] == "430"
    assert package["evidence"]["text_blocks"][0]["text"] == "Panel"


@pytest.mark.parametrize("annotated", [False, True])
@pytest.mark.parametrize("native_profile_count", [0, 2])
def test_pdf_mode_survives_page_profiles_and_keeps_annotation_routing_separate(
        monkeypatch, annotated, native_profile_count):
    from copy import deepcopy
    from agents.anthropic_adapter import build_detection_page_evidence_inventory
    from agents.detection_document_classifier import classify_detection_document
    from agents.detection_source_capability import assess_detection_source_capability
    from agents.ocr_rendering import run_mistral_document_evidence_ocr
    from agents.detection_view_text import plain_ocr_routing_package

    async def request_handler(request):
        payload = json.loads(request.content)
        assert ("bbox_annotation_format" in payload) is annotated
        image = {"id": "drawing", "top_left_x": 100, "top_left_y": 100,
                 "bottom_right_x": 900, "bottom_right_y": 900}
        if annotated:
            image["image_annotation"] = json.dumps({"literal_items": [{
                "text": "Shelf", "category": "text",
                "bbox_1000": {"x1": 100, "y1": 100, "x2": 300, "y2": 200}}]})
        return httpx.Response(200, json={"model": "mistral-ocr-4-1", "pages": [{
            "index": 0, "markdown": "Title", "dimensions": {"width": 1000, "height": 1000},
            "blocks": [{"type": "text", "content": "Title", "top_left_x": 10, "top_left_y": 10,
                        "bottom_right_x": 80, "bottom_right_y": 40}], "images": [image]}],
            "usage_info": {"pages_processed": 1}})

    install_mock(monkeypatch, request_handler)
    profiles = [{"page_number": i, "representation": "mixed"}
                for i in range(1, native_profile_count + 1)]
    package = run_mistral_document_evidence_ocr(
        file_name="drawing.pdf", file_bytes=b"fixture",
        page_streamer=lambda *_args, **_kw: iter([(0, b"alpha"), (1, b"beta")]),
        bounded_delivery=True, expected_page_count=2, annotate_page_images=annotated,
        native_page_inspector=lambda *_args, **_kw: {"page_profiles": profiles,
            "graphic_regions": [{"graphic_id": f"native-{i}", "page_number": i,
                "bbox": {"top_left_x": 100, "top_left_y": 100,
                         "bottom_right_x": 900, "bottom_right_y": 900}} for i in (1, 2)],
            "sources": {"status": "succeeded"}}, native_embedding_preloader=lambda _regions: {})
    assert package["profile"] == ("annotated_page_evidence" if annotated else "evidence")
    assert [p["page_number"] for p in package["evidence"]["page_profiles"]] == list(
        range(1, native_profile_count + 1))
    before = deepcopy(package)
    routed = plain_ocr_routing_package(package)
    assert len(build_detection_page_evidence_inventory(package)) == (4 if annotated else 2)
    assert len(build_detection_page_evidence_inventory(routed)) == 2
    capability = assess_detection_source_capability(
        source_facts=build_detection_page_evidence_inventory(routed), page_count=2,
        page_dimensions={1: (1000, 1000), 2: (1000, 1000)})
    route = classify_detection_document(ocr_package=routed, source_capability=capability)
    assert route["category"] == "page23_native_graphic_pack"
    assert package == before  # Routing never deletes source evidence from the full package.


def test_page_delivery_journal_precedes_detection_even_when_detection_fails(monkeypatch):
    from observability import runtime
    from use_cases import rfq_processing

    package = {
        "pages": [{"page_number": 2}],
        "ocr_delivery": {
            "outcome": "partial", "completed_pages": [2], "missing_pages": [1],
            "attempts": [{"attempt": 1, "pages": [{
                "page_number": 1, "outcome": "timeout", "request_dispatched": True,
                "phases": {"request_body": {"complete": 0.4}},
                "response_headers_received": False, "raw_response": "private document text",
            }]}],
        },
    }
    events = []
    progress = []
    trace = runtime.RuntimeTrace(
        trace_id="trace", session_id=None, run_id="run", screen="processing", started_at=perf_counter(),
    )

    def fail_detection(**kwargs):
        event, = events
        assert event["event_name"] == "server.ocr_delivery"
        assert event["run_id"] == trace.run_id
        journal = event["metadata"]
        assert journal["page_count"] == 2 and journal["ocr_page_count"] == 1
        assert journal["completed_pages"] == [2] and journal["missing_pages"] == [1]
        assert journal["attempts"][0]["pages"][0]["phases"] == {"request_body": {"complete": 0.4}}
        assert "private document text" not in json.dumps(event)
        assert progress[-1] == ("Fusion and route started", 2)
        assert kwargs["file_bytes"] == b"original PDF"
        assert kwargs["ocr_package"] is package
        raise RuntimeError("fixture Detection failure")

    monkeypatch.setattr(runtime, "_enqueue", events.append)
    monkeypatch.setattr(rfq_processing, "get_supabase_client", lambda: object())
    monkeypatch.setattr(rfq_processing, "record_rfq_upload", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(rfq_processing, "persist_estimation_original", lambda **_kwargs: None)
    monkeypatch.setattr(rfq_processing, "should_use_detection_page_images", lambda **_kwargs: False)
    monkeypatch.setattr(rfq_processing, "_initial_pdf_page_count", lambda **_kwargs: 2)
    monkeypatch.setattr(rfq_processing, "_run_optional_ocr", lambda **_kwargs: (package, package))
    monkeypatch.setattr(rfq_processing, "run_detection_agent", fail_detection)
    with pytest.raises(RuntimeError, match="fixture Detection failure"):
        rfq_processing.process_uploaded_rfq(
            file_name="drawing.pdf", file_bytes=b"original PDF", company_id="fixture", runtime_trace=trace,
            progress_callback=lambda label, count, _metadata: progress.append((label, count)),
        )


@pytest.mark.parametrize("slow_first", [True, False])
def test_stalled_headers_get_at_most_one_identical_annotated_request(monkeypatch, slow_first):
    bodies = []

    async def handler(request):
        bodies.append(request.content)
        await request.extensions["trace"]("http11.send_request_body.complete", {})
        if slow_first and len(bodies) == 1:
            await asyncio.sleep(1)
        return ocr_response()

    install_mock(monkeypatch, handler)
    monkeypatch.setattr(delivery, "_HEADER_HEDGE_SECONDS", 0.02)
    with delivery.MistralOCRStage(1, 1) as stage:
        stage.submit(0, "p.png", b"page", delivery.OCR_PROFILE_ANNOTATED_PAGE)
        assert len(stage.collect()) == 1
    assert len(set(bodies)) == 1
    assert stage.delivery["request_count"] == len(bodies) == (2 if slow_first else 1)
    if slow_first:
        receipt = stage.delivery["attempts"][0]["pages"][0]
        assert receipt["hedge"]["winner"] == "duplicate"
        assert receipt["hedge"]["other_request"]["outcome"] == "cancelled"
        assert receipt["profile"] == delivery.OCR_PROFILE_ANNOTATED_PAGE


def test_slow_body_after_headers_is_not_duplicated(monkeypatch):
    class SlowBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            await asyncio.sleep(.05)
            yield ocr_response().content

    install_mock(monkeypatch, lambda req: httpx.Response(200, stream=SlowBody()))
    monkeypatch.setattr(delivery, "_HEADER_HEDGE_SECONDS", .01)
    with delivery.MistralOCRStage(1, 1) as stage:
        stage.submit(0, "p.png", b"page", delivery.OCR_PROFILE_ANNOTATED_PAGE)
        assert len(stage.collect()) == 1
    assert stage.delivery["request_count"] == 1


def test_long_upload_does_not_start_a_second_upload(monkeypatch):
    async def handler(request):
        trace = request.extensions["trace"]
        await trace("http11.send_request_body.started", {})
        await asyncio.sleep(.05)
        await trace("http11.send_request_body.complete", {})
        return ocr_response()

    install_mock(monkeypatch, handler)
    monkeypatch.setattr(delivery, "_HEADER_HEDGE_SECONDS", .01)
    with delivery.MistralOCRStage(1, 1) as stage:
        stage.submit(0, "p.png", b"page", delivery.OCR_PROFILE_ANNOTATED_PAGE)
        assert len(stage.collect()) == 1
    assert stage.delivery["request_count"] == 1
