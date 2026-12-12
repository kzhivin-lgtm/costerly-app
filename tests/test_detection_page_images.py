import base64
from io import BytesIO

from PIL import Image

from agents.anthropic_adapter import (
    build_detection_content_blocks,
    build_detection_user_text,
)
from agents.detection_page_images import (
    DEFAULT_PAGE_IMAGE_DPI,
    DEFAULT_INLINE_PDF_REQUEST_MAX_BYTES,
    _natural_page_number,
    estimated_inline_pdf_bytes,
    render_detection_pdf_pages,
    should_use_detection_page_images,
)
from pathlib import Path
import re
from use_cases import rfq_processing


def test_large_pdf_router_uses_estimated_base64_size():
    small_pdf = b"x" * 1_000
    large_pdf = b"x" * ((DEFAULT_INLINE_PDF_REQUEST_MAX_BYTES * 3 // 4) + 1)

    assert estimated_inline_pdf_bytes(small_pdf) < DEFAULT_INLINE_PDF_REQUEST_MAX_BYTES
    assert should_use_detection_page_images(
        file_name="small.pdf", file_bytes=small_pdf
    ) is False
    assert should_use_detection_page_images(
        file_name="large.pdf", file_bytes=large_pdf
    ) is True
    assert should_use_detection_page_images(
        file_name="large.jpg", file_bytes=large_pdf
    ) is False


def test_fallback_renderer_sorts_page_numbers_naturally():
    assert _natural_page_number(Path("page-10.jpg")) == 10
    assert _natural_page_number(Path("page-2.jpg")) == 2


def test_render_diagnostics_record_the_actual_frame_at_default_dpi(monkeypatch):
    output = BytesIO()
    Image.new("RGB", (321, 123), "white").save(output, format="JPEG")
    monkeypatch.setattr(
        "agents.detection_page_images._render_with_pymupdf",
        lambda *_args, **_kwargs: [output.getvalue()],
    )

    pages, diagnostics = render_detection_pdf_pages(b"pdf")

    assert pages == [output.getvalue()]
    assert diagnostics["route"] == f"jpeg_pages_{DEFAULT_PAGE_IMAGE_DPI}dpi"
    assert diagnostics["requested_dpi"] == DEFAULT_PAGE_IMAGE_DPI
    assert diagnostics["page_frames"] == [
        {"page_number": 1, "width": 321, "height": 123},
    ]


def test_detection_request_combines_jpeg_pages_without_index_anchor():
    text = build_detection_user_text("drawing.pdf", "001", None)
    blocks = build_detection_content_blocks(
        file_name="drawing.pdf",
        file_bytes=b"original-pdf",
        user_text=text,
        page_images=[b"jpeg-one", b"jpeg-two"],
    )

    assert [block["type"] for block in blocks] == [
        "text",
        "image",
        "text",
        "image",
        "text",
    ]
    assert base64.b64decode(blocks[1]["source"]["data"]) == b"jpeg-one"
    assert "COMPACT PACKAGE-LEVEL INDEX EVIDENCE" not in blocks[-1]["text"]
    assert all(block["type"] != "document" for block in blocks)


def test_large_route_uses_paired_ocr_and_keeps_page_images(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        rfq_processing, "should_use_detection_page_images", lambda **_kwargs: True
    )
    monkeypatch.setattr(
        rfq_processing,
        "render_detection_pdf_pages",
        lambda _bytes: ([b"page-1"], {"page_count": 1, "render_seconds": 0.3}),
    )
    monkeypatch.setattr(
        rfq_processing,
        "_run_optional_ocr",
        lambda **kw: ({"pages": []}, {"pages": [], "paired_run": kw["comparison"].run_id}),
    )

    def fake_detection(**kwargs):
        captured.update(kwargs)
        return {
            "rfq_run": {"run_id": "run-001"},
            "detected_objects": [],
            "_agent_usage": {"agent_name": "detection"},
        }

    monkeypatch.setattr(rfq_processing, "run_detection_agent", fake_detection)
    monkeypatch.setattr(rfq_processing, "detection_naming_split_enabled", lambda: False)
    monkeypatch.setattr(rfq_processing, "get_supabase_client", object)
    monkeypatch.setattr(rfq_processing, "insert_agent_usage_event", lambda *_args: None)
    monkeypatch.setattr(rfq_processing, "upsert_rfq_detection_result", lambda *_args: None)
    monkeypatch.setattr(
        rfq_processing._DIAGNOSTICS_EXECUTOR,
        "submit",
        lambda *_args, **_kwargs: None,
    )

    result = rfq_processing.process_uploaded_rfq(
        file_name="large.pdf", file_bytes=b"pdf", company_id="001"
    )

    assert captured["page_images"] == [b"page-1"]
    assert captured["ocr_package"]["paired_run"].startswith("run_")
    assert captured["model"] is None
    assert result["timings"]["ocr_seconds"] == 0.0
    assert result["timings"]["document_route"] == "jpeg_pages_200dpi_haiku_4_5"


def test_first_file_review_reuses_normalized_detection_payload():
    data = rfq_processing.build_file_review_data(
        {
            "rfq_run": {
                "run_id": "run-001",
                "project_name": "Cafe",
                "design_partner": "Studio",
                "client": "Owner",
                "file_quality_label": "detailed_drawings",
                "status": "completed",
            },
            "detected_objects": [{
                "object_id": "object-001",
                "object_name": "Counter",
                "quantity": 2,
                "review_required": False,
            }],
        },
        timings={"detection_seconds": 12.5, "total_seconds": 14.0},
    )

    assert data["run"]["run_id"] == "run-001"
    assert data["run"]["partner"] == "Studio"
    assert data["objects"] == [{
        "object_id": "object-001",
        "name": "Counter",
        "quantity": "2",
        "review_required": False,
    }]
    assert data["timings"]["detection_seconds"] == 12.5


def test_processing_uses_only_bounded_browser_handshake_after_complete_marker():
    source = Path("screens/processing.py").read_text()
    complete_tail = source.split('processing_phase="complete"', 1)[1]
    sleeps = re.findall(r"time\.sleep\(([^)]+)\)", complete_tail)

    assert len(sleeps) == 1
    assert 0 < float(sleeps[0]) <= 0.25
    assert 'st.session_state.screen = "file_review"' in complete_tail
    assert complete_tail.rstrip().endswith("st.rerun()")
