import base64
from concurrent.futures import Future
import gzip
from hashlib import sha256
from io import BytesIO
import json
from types import SimpleNamespace

from PIL import Image
import pytest

from agents import google_vision_ocr as vision, ocr_comparison as paired
from agents.ocr_reread import repeated_region, targeted_region
from agents.detection_view_text import format_supplemental_membership
from config import calculate_ocr_page_cost_usd


def png():
    data = BytesIO()
    Image.new("RGB", (150, 100), "white").save(data, "PNG")
    return data.getvalue()


def box(left, top, right, bottom):
    return dict(top_left_x=left, top_left_y=top, bottom_right_x=right, bottom_right_y=bottom)


def test_vision_reads_word_polygon_and_provider_level_error():
    payload = png()

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"responses": [{"error": {"code": 7, "message": "provider detail"}}]}

    def post(url, *, headers, timeout, json):
        assert headers == {"X-Goog-Api-Key": "fixture"}
        request, = json["requests"]
        assert base64.b64decode(request["image"]["content"]) == payload
        assert request["features"] == [{"type": "DOCUMENT_TEXT_DETECTION"}]
        return Response()

    with pytest.raises(ValueError, match="vision_provider_code_7"):
        vision.read_image(payload, "fixture", post)
    words = [{"symbols": [{"text": "5"}, {"text": "0"}], "confidence": .9,
              "boundingBox": {"vertices": [{}, {"x": 5}, {"x": 5, "y": 3}, {"y": 3}]}},
             {"symbols": [{"text": "?"}]}]
    api = {"fullTextAnnotation": {"pages": [{"blocks": [{"paragraphs": [{"words": words}]}]}]}}
    first, second = vision.words(api)
    assert first["text"] == "50" and first["polygon"][0] == (0, 0)
    assert second["polygon"] == []


def test_comparison_persists_late_partial_pages_and_identical_crops(monkeypatch):
    data = png()
    doc = b"test PDF bytes"
    digest = sha256(doc).hexdigest()
    monkeypatch.setenv("GOOGLE_VISION_COMPARISON_SHA256", digest)
    monkeypatch.setenv("GOOGLE_VISION_API_KEY", "fixture")
    assert paired.OCRComparison.for_document(b"other bytes", "co", "same.pdf", 2, None).digest != digest
    run = paired.OCRComparison.for_document(doc, "co", "renamed.pdf", 2, None)
    events, blobs, images = [], [], {}
    monkeypatch.setattr(paired, "insert_agent_usage_event", lambda _, event: events.append(event))

    def store(**kwargs):
        blobs.append(json.loads(gzip.decompress(kwargs["file_bytes"])))
        return SimpleNamespace(storage_ref="storage://fixture/blob")

    monkeypatch.setattr(paired, "persist_estimation_original", store)

    def google(data, key):
        if data == original2:
            raise ValueError("vision_provider_code_7")
        images.setdefault("google", []).append(data)
        return {"fullTextAnnotation": {"text": "50", "pages": []}}

    def mistral(*, file_bytes, **kwargs):
        images["mistral"] = file_bytes
        return {"usage": {"pages_processed": 1}}

    monkeypatch.setattr(vision, "read_image", google)
    monkeypatch.setattr(paired, "run_mistral_ocr", mistral)
    original2 = data + b"extra"
    run.submit_page(2, original2)
    run.submit_page(1, data)
    run.submit_page(1, data)
    raw = [{"category": "dimension", "text": "50", "bbox_1000": {"x1": i*10, "y1": i*10}}
           for i in range(8)]
    page = {"page_number": 1, "dimensions": {"width": 300, "height": 200},
            "images": [{**box(30, 20, 160, 130), "id": "area", "image_annotation": {"literal_items": raw}}]}
    delivery = {"attempts": [{"pages": [{"page_number": 1, "outcome": "succeeded", "attempt": 1,
                                         "profile": "evidence", "image_sha256": sha256(data).hexdigest()}]}]}
    run.finish({"pages": [page], "ocr_delivery": delivery}, []).result(5)
    manifest, = [e for e in events if e["operation"] == "ocr_comparison_manifest"]
    assert manifest["status"] == "failed"
    assert {e["run_id"] for e in events} == {run.run_id}
    summary = manifest["raw_usage"]
    a, b = summary["pages"]
    assert a["identical_primary_pixels"] and not a["annotation_profile_delivered"]
    assert b["google"]["error"] == "vision_provider_code_7" and not b["mistral_page_present"]
    google_crop, mistral_crop = summary["rereads"]
    assert google_crop["image_sha256"] == mistral_crop["image_sha256"]
    assert images["mistral"] in images["google"] and images["mistral"] != data
    assert len(blobs) == 3
    assert sorted(float(e["total_cost_usd"]) for e in events if e["total_cost_usd"]) == [.0015, .0015, .005]


def test_prefer_local_conflict_and_require_corroboration_for_missing_dimension():
    page = {"page_number": 2, "dimensions": {"width": 100, "height": 100}}
    views = [{"page_number": 2, "visual_group_id": "p2", "bbox": box(1, 1, 95, 90)}]
    google = [{"text": "55", "polygon": [(20,20), (30,20), (30,30), (20,30)], "confidence": .92}]
    evidence = {}
    assert targeted_region(page, evidence, views, google, (100,100)) is None
    label = {"page_number": 2, "text": "55", "bbox": box(20, 20, 30, 30)}
    evidence["numeric_labels"] = [label]
    assert targeted_region(page, evidence, views, google, (100,100))["reason"] == "missing_local_dimension_candidate"
    evidence["literal_items"] = [{**label, "text": "5", "category": "dimension"}]
    assert targeted_region(page, evidence, views, google, (100,100))["reason"] == "conflicting_readings"
    evidence["literal_items"][0]["text"] = "55"
    assert targeted_region(page, evidence, views, google, (100,100)) is None


def test_marked_captions_survive_prior_context_assignment_and_pricing_distinguishes_fallback():
    caption = dict(text="חזית A [08]", page_number=11, fact_id="SF8", bbox=box(1, 9, 22, 11),
                   annotation_ids=["note"], visual_group_id=None, kind="text")
    handoff = format_supplemental_membership([caption], [], shown_fact_ids={"SF8"})
    assert 'P11 [SF8] (1, 9, 22, 11) "חזית A [08]"' in handoff
    assert calculate_ocr_page_cost_usd(model="mistral-ocr-4-1", pages_processed=13,
                                       annotated_pages=11)["total_cost_usd"] == "0.063000"

def test_repeated_uneven_grid_is_reread_only_when_positions_repeat():
    def item(x, y):
        return {"text": "100", "category": "dimension", "bbox_1000": {"x1": x, "y1": y}}

    items = [item(x, y) for x in (1, 4, 19, 55) for y in (5, 13, 60, 80)]
    page = {"images": [{**box(1, 1, 160, 90), "image_annotation": {"literal_items": items}}]}
    assert repeated_region(page) is None
    items.extend(items[:5])
    decision = repeated_region(page)
    assert decision["text"] == "100" and decision["count"] == 21
    assert len(items) == 21

@pytest.mark.parametrize("partial", [False, True])
def test_google_uses_detection_frames_when_mistral_misses_pages(monkeypatch, partial):
    monkeypatch.setattr(paired, "get_secret", lambda _: "fixture")
    events = []
    monkeypatch.setattr(paired, "insert_agent_usage_event", lambda _, event: events.append(event))
    targets = []
    monkeypatch.setattr(paired, "targeted_region", lambda page, *_: targets.append(page["page_number"]))
    run = paired.OCRComparison.for_document(b"doc", "co", "frames.pdf", 4, None)
    package = {
        "pages": [{"page_number": 2, "dimensions": {"width": 300, "height": 200}}] if partial else [],
        "rendered_page_frames": [
            {"page_number": n, "dimensions": {"width": 150 if n != 3 else 0, "height": 100}}
            for n in (3, 2, 1)
        ],
        "ocr_delivery": {"outcome": "partial" if partial else "failed"},
    }
    for number in (4, 1, 3, 2):
        result = Future()
        result.set_result(({"raster_size": (150, 100), "image_sha256": "abc"}, [
            {"text": "Plan", "polygon": [(5, 10), (20, 10), (20, 30), (5, 30)], "confidence": .9},
            {"text": "Plan", "polygon": [(55, 10), (70, 10), (70, 30), (55, 30)]},
            {"text": "Outside", "polygon": [(100, 10), (160, 30)]},
        ]))
        run.inputs[number] = (b"", result)
    run.enrich(package, [], [])
    run.enrich(package, [], [])
    data = package["evidence"]["paired_ocr"]
    assert len(data["readings"]) == 12
    for number in (1, 2, 3, 4):
        rows = [r for r in data["readings"] if r["page_number"] == number]
        assert [r["text"] for r in rows] == ["Plan", "Plan", "Outside"]
        boxes = [None, None, None]
        if number <= 2:
            scale = 2 if partial and number == 2 else 1
            boxes = [box(x*scale, 10*scale, (x+15)*scale, 30*scale) for x in (5, 55)] + [None]
        assert [r["bbox"] for r in rows] == boxes
        assert all(r["coordinate_basis"] == ("page_pixels" if r["bbox"] else "unlocalized") for r in rows)
    assert set(data["directions"]) == {"1", "2"}
    assert targets == ([2] if partial else [])
    assert len(events) == 1 and events[0]["status"] == "failed"
    assert not events[0]["raw_usage"]["pages"][0]["mistral_page_present"]
