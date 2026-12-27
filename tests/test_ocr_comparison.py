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
from agents.ocr_reread import repeated_regions, reread_regions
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
        (request,) = json["requests"]
        assert base64.b64decode(request["image"]["content"]) == payload
        assert request["features"] == [{"type": "DOCUMENT_TEXT_DETECTION"}]
        return Response()

    with pytest.raises(ValueError, match="vision_provider_code_7"):
        vision.read_image(payload, "fixture", post)
    words = [
        {
            "symbols": [{"text": "5"}, {"text": "0"}],
            "confidence": 0.9,
            "boundingBox": {"vertices": [{}, {"x": 5}, {"x": 5, "y": 3}, {"y": 3}]},
        },
        {"symbols": [{"text": "?"}]},
    ]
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
    raw = [
        {"category": "dimension", "text": "50", "bbox_1000": {"x1": i * 10, "y1": i * 10}} for i in range(8)
    ]
    page = {
        "page_number": 1,
        "dimensions": {"width": 300, "height": 200},
        "images": [{**box(30, 20, 160, 130), "id": "area", "image_annotation": {"literal_items": raw}}],
    }
    delivery = {
        "attempts": [
            {
                "pages": [
                    {
                        "page_number": 1,
                        "outcome": "succeeded",
                        "attempt": 1,
                        "profile": "evidence",
                        "image_sha256": sha256(data).hexdigest(),
                    }
                ]
            }
        ]
    }
    run.finish({"pages": [page], "ocr_delivery": delivery}, []).result(5)
    (manifest,) = [e for e in events if e["operation"] == "ocr_comparison_manifest"]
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
    assert sorted(float(e["total_cost_usd"]) for e in events if e["total_cost_usd"]) == [
        0.0015,
        0.0015,
        0.005,
    ]


def test_prefer_local_conflict_and_require_corroboration_for_missing_dimension():
    page = {"page_number": 2, "dimensions": {"width": 100, "height": 100}}
    views = [{"page_number": 2, "visual_group_id": "p2", "bbox": box(1, 1, 95, 90)}]
    label = {
        "page_number": 2,
        "text": "55",
        "bbox": box(20, 20, 30, 30),
        "reading_id": "G1",
        "source": "google",
    }
    pc = {"page_number": 2, "google": [label], "unresolved": [["G1", "M1"]]}
    evidence = {"page_comparison": [pc]}
    assert not reread_regions(page, evidence, views)
    evidence["literal_items"] = [dict(label, text="5", reading_id="M1", source="mistral")]
    assert reread_regions(page, evidence, views)[0]["reason"] == "conflicting_readings"
    evidence["literal_items"][0]["text"] = "55"
    assert not reread_regions(page, evidence, views)
    evidence["missing_readings"] = [label]
    assert reread_regions(page, evidence, views)[0]["reason"] == "visible_unreadable"


def test_marked_captions_survive_prior_context_assignment_and_pricing_distinguishes_fallback():
    caption = dict(
        text="חזית A [08]",
        page_number=11,
        fact_id="SF8",
        bbox=box(1, 9, 22, 11),
        annotation_ids=["note"],
        visual_group_id=None,
        kind="text",
    )
    handoff = format_supplemental_membership([caption], [], shown_fact_ids={"SF8"})
    assert 'P11 [SF8] (1, 9, 22, 11) "חזית A [08]"' in handoff
    assert (
        calculate_ocr_page_cost_usd(model="mistral-ocr-4-1", pages_processed=13, annotated_pages=11)[
            "total_cost_usd"
        ]
        == "0.063000"
    )


def test_repeated_uneven_grid_is_reread_only_when_positions_repeat():
    def item(x, y):
        return {"text": "100", "category": "dimension", "bbox_1000": {"x1": x, "y1": y}}

    items = [item(x, y) for x in (1, 4, 19, 55) for y in (5, 13, 60, 80)]
    page = {"images": [{**box(1, 1, 160, 90), "image_annotation": {"literal_items": items}}]}
    assert not repeated_regions(page)
    items.extend(items[:5])
    (decision,) = repeated_regions(page)
    assert len(repeated_regions({"images": page["images"] * 2})) == 2
    assert decision["text"] == "100" and decision["count"] == 21
    assert len(items) == 21


@pytest.mark.parametrize("partial", [False, True])
def test_google_uses_detection_frames_when_mistral_misses_pages(monkeypatch, partial):
    monkeypatch.setattr(paired, "get_secret", lambda _: "fixture")
    events = []
    monkeypatch.setattr(paired, "insert_agent_usage_event", lambda _, event: events.append(event))
    targets = []
    monkeypatch.setattr(
        paired, "reread_regions", lambda page, *_, vectors=(): targets.append(page["page_number"]) or []
    )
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
        result.set_result(
            (
                {"raster_size": (150, 100), "image_sha256": "abc"},
                [
                    {"text": "Plan", "polygon": [(5, 10), (20, 10), (20, 30), (5, 30)], "confidence": 0.9},
                    {"text": "Plan", "polygon": [(55, 10), (70, 10), (70, 30), (55, 30)]},
                    {"text": "Outside", "polygon": [(100, 10), (160, 30)]},
                ],
            )
        )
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
            boxes = [box(x * scale, 10 * scale, (x + 15) * scale, 30 * scale) for x in (5, 55)] + [None]
        assert [r["bbox"] for r in rows] == boxes
        assert all(r["coordinate_basis"] == ("page_pixels" if r["bbox"] else "unlocalized") for r in rows)
    assert set(data["directions"]) == {"1", "2"}
    assert sorted(targets) == [1, 2]
    assert len(events) == 1 and events[0]["status"] == "failed"
    assert not events[0]["raw_usage"]["pages"][0]["mistral_page_present"]


def test_crop_handoff_all_locations_and_preserves_other_occurrences(monkeypatch):
    from agents.detection_page_fusion import rectangle, valid
    from agents.ocr_reread import resolved_measurements
    from island_fixture import image

    monkeypatch.setattr(paired, "get_secret", lambda k: "fixture")
    run = paired.OCRComparison.for_document(b"fixture", "company", "test.pdf", 1, None)
    monkeypatch.setattr(run, "_event", lambda *a: None)
    boxes = [(20, y, 52, y + 20) for y in range(12, 250, 45)]
    raw = [
        dict(page_number=1, reading_id=f"g{i}", text="1601", bbox=rectangle(b)) for i, b in enumerate(boxes)
    ]
    literals = [
        dict(page_number=1, reading_id=f"m{i}", text="1 600", bbox=rectangle(b))
        for i, b in enumerate(boxes)
    ]
    pc = dict(
        page_number=1, google=raw, marks=[], unresolved=[[f"g{i}", f"m{i}"] for i in range(len(boxes))]
    )
    evidence = dict(literal_items=literals, page_comparison=[pc])
    future = Future()
    future.set_result((dict(raster_size=(400, 300), image_sha256="page"), []))
    # Each mocked response below describes different ink at its own location.
    with Image.open(BytesIO(image())) as sheet:
        for i, b in enumerate(boxes):
            sheet.putpixel((b[0] + i, b[1] + 2), (0, 0, 0))
        rendered = BytesIO()
        sheet.save(rendered, "PNG")
    run.inputs[1] = (rendered.getvalue(), future)
    run.primary_rows = {1: []}
    run.primary_ready = True
    calls = []

    def read(provider, stage, page, data, started, region):
        assert stage == "crop"
        x, y, r, b = region["page_pixels"]
        assert Image.open(BytesIO(data)).size == (r - x, b - y)
        i = boxes.index(tuple(region["bbox"]))
        calls.append((provider, i))
        rect = rectangle(tuple(v - d for v, d in zip(boxes[i], (x, y, x, y))))
        return dict(provider=provider, response_ref="saved"), [
            dict(text="1601" if i and provider == "google" else "1600", bbox=rect)
        ]

    monkeypatch.setattr(run, "_read", read)
    package = dict(pages=[dict(page_number=1, dimensions=dict(width=400, height=300))], evidence=evidence)
    views = [dict(group_id="v", page_number=1, bbox=rectangle((0, 0, 400, 300)))]
    for _ in range(2):
        run.enrich(package, views, [])
    assert sorted(calls) == [(p, i) for p in ["google", "mistral"] for i in range(len(boxes))]
    votes = evidence["reread_decisions"]
    assert [v["status"] for v in votes] == ["confirmed"] + ["disputed"] * (len(boxes) - 1)
    assert [valid(v["observations"][0]["bbox"]) for v in votes] == boxes
    other = dict(page_number=1, text="1601", bbox=rectangle((250, 225, 320, 270)))
    assert resolved_measurements(literals + raw + [other], evidence) == [literals[0], other]
    assert len(pc["unresolved"]) == len(boxes)


def test_direction_cannot_be_confirmed_by_repeating_the_same_ambiguous_view():
    from agents.ocr_reread import reconcile_crop

    b = box(10, 10, 50, 35)
    pc = dict(
        page_number=1,
        google=[dict(text="60", bbox=b, reading_id="g")],
        unresolved=[["g"]],
        direction_conflicts=[["g"]],
    )
    (region,) = reread_regions(
        dict(page_number=1), dict(page_comparison=[pc]), [dict(page_number=1, bbox=b)]
    )
    rows = [dict(text="60", bbox=b, source=p) for p in ["google_crop", "mistral_crop"]]
    assert region["reason"] == "direction"
    assert not reconcile_crop(1, region, rows)[0]
    assert not reconcile_crop(1, region, [rows[0], rows[0]])[0]
