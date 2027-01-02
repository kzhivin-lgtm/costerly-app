"""Offline pixel contract across Detection. Model outputs are in the images' own pixels."""

import json
from base64 import b64decode
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace

import pymupdf
import pytest
from island_fixture import near_duplicate, card, image, mock_response, run, sheet
from PIL import Image, ImageDraw

from agents import anthropic_adapter as aa
from agents import detection_agent, detection_coordinate_ocr
from agents.detection_coordinates import PixelMap, model_size, visual_tokens
from agents.detection_item_review import view_facts
from agents.detection_page_fusion import align_mistral_pages, rectangle, valid
from agents.detection_page_images import (
    render_detection_pdf_pages,
    render_detection_pdf_view_crops,
)
from agents.document_identity import (
    _document_input,
    build_document_identity_title_block_crops,
)
from agents.island_discovery import model_input, project_sheet
from agents.ocr_adapter import _pixel_bbox
from agents.ocr_pair_fusion import project_readings
from agents.ocr_reread import crop_window
from agents.pdf_page_inspection import inspect_native_pdf_pages
from use_cases.cycle_facts.registry import build_registry
from use_cases.detection_previews import normalize_preview_bbox
from use_cases.evidence_preview import crop_ocr_region_to_webp


def decode(block):
    return json.loads(block["text"].split("\n", 1)[1])


def pixels(block):
    return Image.open(BytesIO(b64decode(block["source"]["data"])))


def dims(w, h):
    return {"width": w, "height": h}


@pytest.mark.parametrize(
    "size",
    [(1985, 1404), (1075, 1520), (9000, 3400), (3333, 3333), (712, 99), (1, 4300)],
)
@pytest.mark.parametrize("high", [True, False])
def test_real_model_limits_and_roundtrip(size, high):
    target = model_size(size, high_resolution=high)
    assert max(target) <= min(max(size), 2576 if high else 1568)
    assert visual_tokens(target) <= (4784 if high else 1568)
    if size == (1985, 1404):
        assert target == ((1985, 1404) if high else (1307, 924))
    transform = PixelMap(size, target)
    assert transform.box([0, 0, *size]) == [0, 0, *target]
    assert transform.box([size[0] - 1, size[1] - 1, *size]) == [
        target[0] - 1,
        target[1] - 1,
        *target,
    ]
    box = [size[0] // 5, size[1] // 7, max(1, 4 * size[0] // 5), size[1]]
    restored = transform.inverse().box(transform.box(box))
    for i, (original, back) in enumerate(zip(box, restored, strict=True)):
        assert abs(original - back) <= 0.5 * size[i % 2] / target[i % 2] + 0.5


def test_multiple_frames_and_independent_detail_coordinates(monkeypatch):
    frames = {1: dims(1000, 600), 2: dims(300, 1200)}
    replies = {
        "sheets": [
            sheet(
                card(
                    b=(10, 10, 50, 40),
                    mods=["detail"],
                ),
                p=2,
            ),
            sheet(card(b=(40, 20, 160, 150)), p=1),
        ]
    }
    calls = []
    _, _, report = run(
        monkeypatch,
        [replies],
        frames=frames,
        images=[image((400, 240)), image((100, 400))],
        calls=calls,
    )
    content = calls[0]["messages"][0]["content"]
    for i in (0, 2):
        assert tuple(decode(content[i])["size"]) == pixels(content[i + 1]).size
    first, second = report["initial"]
    assert first["islands"][0]["core_bbox"] == [100, 50, 400, 375]
    v = second["islands"][0]
    assert v["bbox"] == [30, 30, 150, 120]
    assert v["mods"] == ["detail"] and "detail_parent" not in v
    assert len(calls) == 1 and len(report["islands"]) == 2


def test_input_evidence_vectors_and_boxes_are_not_mutated():
    page = {
        "p": 1,
        "size": (2000, 1000),
        "ev": [
            {"id": "e", "box": (200, 200, 600, 500), "text": "A"},
            {"id": "u", "box": None, "text": "note"},
        ],
        "cr": {"c": {"box": [100, 50, 900, 800]}},
        "vectors": [[800, 200, 200, 200], [900, 0, 900, 1000]],
    }
    original = deepcopy(page)
    wire = model_input(page, PixelMap(page["size"], (900, 480)))
    assert wire["ev"] == [["e", [90, 96, 270, 240], "A"], ["u", None, "note"]]
    assert wire["cr"] == [["c", [45, 24, 405, 384]]]
    assert "vectors" not in wire
    assert page["vectors"] == [[800, 200, 200, 200], [900, 0, 900, 1000]]
    assert page == original


def test_oversize_request_uses_real_image_and_retries_invalid_source_box(monkeypatch):
    def answer(req):
        message = req["messages"][0]["content"]
        data = decode(message[0])
        w, h = pixels(message[1]).size
        assert [w, h] == data["size"] and visual_tokens((w, h)) <= 4784
        assert w < 3308 and h < 2339
        return {"sheets": [sheet(card(b=[0, 0, w + int(len(calls) == 1), h]))]}

    calls = []
    _, _, r = run(
        monkeypatch,
        [answer, answer],
        images=[image((3308, 2339))],
        frames={1: dims(3308, 2339)},
        calls=calls,
    )
    assert len(r["delivery_errors"]) == 1
    assert r["initial"][0]["islands"][0]["bbox"] == [0, 0, 3308, 2339]


@pytest.mark.parametrize("invalid", [False, True])
def test_verification_projects_whole_zone_and_restores_edits_only(monkeypatch, invalid):
    original = card(b=(260, 330, 1110, 880), core_bbox=[300, 340, 1090, 850])
    calls = []

    def answer(req):
        text, full, crop = req["messages"][0]["content"]
        data = decode(text)
        page = data["input"]
        assert pixels(full).size == tuple(page["size"]) == (1307, 924)
        assert pixels(crop).size == tuple(data["crop_size"])
        zone = data["zone"]
        before = deepcopy(zone["before"]["islands"][0])
        assert zone["box"] == before["bbox"] == [171, 217, 731, 579]
        assert data["crop_in_page"][0] < 171 and data["crop_in_page"][2] > 731
        before["bbox"][2] = 1308 if invalid else 750
        return {
            "checks": [
                {
                    "z": zone["z"],
                    "action": "correction",
                    "why": "Overlap",
                    "patch": sheet(before),
                    "removed": [{"index": 2, "why": "Duplicate drawing"}],
                }
            ]
        }

    _, _, r = run(
        monkeypatch,
        [{"sheets": [sheet(original, near_duplicate(original))]}, answer] + ([answer] if invalid else []),
        frames={1: dims(3308, 2339)},
        images=[image((1985, 1404))],
        calls=calls,
    )
    assert len(calls) == (3 if invalid else 2)
    v = r["initial"][0]["islands"][0]
    assert v["bbox"] == [433, 550, 1850, 1466]
    if invalid:
        assert (
            r["verification_failures"]
            and r["review_pages"] == [1]
            and r["sheets"] == r["initial"]
        )
    else:
        assert not r["verification_failures"] and len(r["islands"]) == 1
        corrected = r["sheets"][0]["islands"][0]
        assert corrected["bbox"][2] == round(750 * 3308 / 1307)
        assert (
            corrected["bbox"][:2] == v["bbox"][:2]
            and corrected["bbox"][3] == v["bbox"][3]
        )
        assert corrected["core_bbox"] == v["core_bbox"]


def test_authoritative_geometry_survives_noop_patch_across_two_pages():
    maps = {
        1: PixelMap((3308, 2339), (1307, 924)),
        2: PixelMap((600, 1000), (120, 200)),
    }
    for p, box, invalid in [(1, [92, 57, 873, 580], 1308), (2, [113, 331, 135, 550], 121)]:
        item = card(b=box, mods=["detail"])
        data = sheet(item, p=p)
        prompt = project_sheet(data, maps, to_page=False)
        if p == 2:
            assert prompt["islands"][0]["bbox"] == [23, 66, 27, 110]
        assert project_sheet(prompt, maps, to_page=True, retained=[item]) == data
        prompt["islands"][0]["bbox"][2] = invalid
        with pytest.raises(ValueError, match="outside"):
            project_sheet(prompt, maps, to_page=True)


def test_three_ocr_sources_and_reread_match_without_double_scaling(
    monkeypatch, tmp_path
):
    expected = rectangle([300, 140, 500, 220])
    page = {
        "page_number": 1,
        "dimensions": dims(500, 300),
        "images": [rectangle([100, 50, 300, 150])],
    }
    align_mistral_pages([page], {1: (1000, 600)})
    region = page["images"][0]
    assert (
        _pixel_bbox({"x1": 50, "y1": 20, "x2": 150, "y2": 60}, region, region)
        == expected
    )
    poly = [(150, 70), (250, 70), (250, 110), (150, 110)]
    word = {"text": "2395", "reading_size": (500, 300), "polygon": poly}
    assert (
        project_readings("google", "page", 1, [word], (1000, 600), (500, 300))[0][
            "bbox"
        ]
        == expected
    )
    monkeypatch.setattr(detection_coordinate_ocr, "_MAX_SIDE", 500)
    engine = lambda img, **kw: SimpleNamespace(
        txts=["2395"], boxes=[poly], scores=[0.94]
    )
    monkeypatch.setattr(detection_coordinate_ocr, "_engine", lambda directory: engine)
    size, rows = detection_coordinate_ocr.read_page_labels(image((1000, 600)), tmp_path)
    assert size == (1000, 600) and rows[0]["bbox"] == expected
    window = crop_window((300, 140, 500, 220), dims(1000, 600), (500, 300))
    left, top, right, bottom = window
    local = {
        "text": "2395",
        "reading_size": ((right - left) * 2, (bottom - top) * 2),
        "polygon": [((x - left) * 2, (y - top) * 2) for x, y in poly],
    }
    assert left and top
    crop = project_readings("google", "crop", 1, [local], size, (500, 300), window)[0]
    assert crop["bbox"] == expected and crop["polygon"] == [
        (2 * x, 2 * y) for x, y in poly
    ]
    local["bbox"] = rectangle([*local["polygon"][0], *local["polygon"][2]])
    del local["polygon"]
    assert (
        project_readings("mistral", "crop", 1, [local], size, (500, 300), window)[0][
            "bbox"
        ]
        == expected
    )


def marker_pdf():
    with pymupdf.open() as doc:
        for a in range(0, 360, 90):
            page = doc.new_page(width=900, height=540)
            page.insert_text((180, 328), "2395", fontsize=16)
            page.draw_line((180, 360), (270, 360), color=(0, 0, 0))
            red = BytesIO()
            Image.new("RGB", (96, 64), "red").save(red, "PNG")
            page.insert_image(pymupdf.Rect(180, 90, 360, 210), stream=red.getvalue())
            page.set_rotation(a)
        return doc.tobytes()


def test_pdf_text_vectors_graphics_membership_and_file_review_at_every_turn():
    data = marker_pdf()
    native = inspect_native_pdf_pages(data, dpi=200)
    imgs, _ = render_detection_pdf_pages(data)
    frames = {
        i: {"fusion_dimensions": dims(*((2500, 1500) if i % 2 else (1500, 2500)))}
        for i in range(1, 5)
    }
    for p, src in enumerate(imgs, 1):
        frame = frames[p]["fusion_dimensions"]
        size = frame["width"], frame["height"]
        pic = Image.open(BytesIO(src))
        trans = PixelMap(size, pic.size)

        def entry(key, number=p):
            return next(x for x in native[key] if x["page_number"] == number)

        source = entry("graphic_regions")["bbox"]
        text = entry("text_blocks")
        assert text["text"].strip() == "2395"
        assert (
            pic.crop(trans.box(valid(text["bbox"]))).convert("L").getextrema()[0] < 100
        )
        line = entry("vector_line_segments")
        xy = trans.points([(line["start"][k] + line["end"][k]) / 2 for k in ("x", "y")])
        assert pic.convert("L").getpixel(tuple(xy)) < 180
        group = {
            "group_id": "v",
            "page_number": p,
            "bbox": source,
            "evidence_class": "object_evidence",
        }
        crops, audit = aa.build_detection_v5_membership_view_crops(
            page_images=imgs, visual_groups=[group], coordinate_frames=frames
        )
        assert audit[0]["source_bbox"] == source
        assert audit[0]["page_crop_bbox"]["top_left_x"] < source["top_left_x"]
        contexts, ctx = aa.build_detection_v5_review_page_context_images(
            page_images=imgs, visual_groups=[group], coordinate_frames=frames
        )
        overview = Image.open(BytesIO(contexts[0]["bytes"]))
        expected = PixelMap(size, overview.size).named_box(source)
        assert ctx[0]["overlays"][0]["overlay_bbox"] == expected
        sharp = render_detection_pdf_view_crops(data, p, frame, {"v": source})
        preview = crop_ocr_region_to_webp(
            page_image=src, page_dimensions=frame, bbox=source
        )
        for blob in (crops[0]["bytes"], sharp["v"], preview):
            im = Image.open(BytesIO(blob))
            red, green, blue = im.getpixel((im.width // 2, im.height // 2))
            assert red > 220 and max(green, blue) < 30


@pytest.mark.parametrize(
    "turn,point", [(0, [25, 15]), (1, [15, 175]), (2, [175, 85]), (3, [85, 25])]
)
def test_rotated_fact_uses_padded_crop_in_pixels(turn, point):
    crop = {
        "page_crop_bbox": rectangle([80, 160, 880, 560]),
        "crop_dimensions": dims(200, 100),
    }
    f = {"fact_id": "sf", "text": "60", "bbox": rectangle([160, 200, 200, 240])}
    package = {"bbox": rectangle([110, 190, 850, 530]), "source_facts": [f]}
    assert view_facts(package, turn, crop=crop)["sf"] == {
        "text": "60",
        "center_in_crop_px": point,
    }


def test_exif_orientation_identity_and_one_pixel_corner(monkeypatch):
    data = BytesIO()
    im = Image.new("RGB", (300, 200), "white")
    ImageDraw.Draw(im).rectangle([0, 0, 90, 90], fill="red")
    exif = Image.Exif()
    exif[274] = 6
    im.save(data, "JPEG", exif=exif)
    raw = data.getvalue()
    frames, _ = aa.build_detection_v5_review_coordinate_frames(
        ocr_package={}, page_images=[raw]
    )
    assert frames[1]["review_dimensions"] == dims(200, 300)
    calls = []
    run(
        monkeypatch,
        [{"sheets": [sheet(card(b=(110, 0, 200, 90)))]}],
        images=[raw],
        frames=frames,
        calls=calls,
    )
    full = pixels(calls[0]["messages"][0]["content"][1])
    assert full.size == (200, 300) and full.getpixel((170, 30))[1] < 30
    crops, _ = build_document_identity_title_block_crops([raw])
    corner = next(c for c in crops if "right" in c["corner"] and "top" in c["corner"])
    assert Image.open(BytesIO(corner["bytes"])).getpixel((35, 15))[1] < 30
    area = rectangle((0, 0, 1, 1))
    assert normalize_preview_bbox(area, dims(2000, 3000)) == area
    tiny = crop_ocr_region_to_webp(
        page_image=raw, bbox=area, page_dimensions=dims(2000, 3000), padding_ratio=0
    )
    assert Image.open(BytesIO(tiny)).size == (1, 1)
    field = {
        "page": 1,
        "text": "design",
        "role": "header",
        "ref": "h",
        "bbox": rectangle([110, 0, 200, 90]),
    }
    package = {
        "rendered_page_frames": [{"page_number": 1, "dimensions": dims(200, 300)}],
        "evidence": {"document_identity_sources": [field]},
    }
    payload = _document_input(package, {1: (100, 150)})
    assert payload["document_fields"][0]["origins"][0]["bbox"] == rectangle(
        [55, 0, 100, 45]
    )
    assert field["bbox"] == rectangle([110, 0, 200, 90])


def test_offline_through_file_review_and_frozen_evidence(monkeypatch):
    from agents.detection_coordinates import indexed_crops
    from agents.detection_version import DETECTION_1121, STAGED_MEMBERSHIP
    from island_fixture import solo_membership

    models = []

    def provider(client, **req):
        fields = req["output_config"]["format"]["schema"]["properties"]
        models.append(list(fields))
        if "sheets" in fields:
            assert decode(req["messages"][0]["content"][0])["size"] == [400, 300]
            result = {"sheets": [sheet(card(b=(40, 60, 260, 240)))]}
        elif "rows" in fields:
            meta = json.loads(req["messages"][0]["content"][0]["text"])
            assert meta == {"sheet": 1, "size": [400, 300], "targets": [
                {"n": 1, "hint": "front_elevation", "bounds": [40, 60, 260, 240], "core": [40, 60, 260, 240]}]}
            result = {"rows": [[meta["targets"][0]["n"], "side_elevation"]]}
        elif DETECTION_1121:
            result = solo_membership("sheet-1-view-1")
            assert set(result) == set(fields)
        else:
            assert "object_hypotheses" in fields
            result = {k: [] for k in fields}
        return mock_response(result, req["model"])

    monkeypatch.setattr(aa, "get_anthropic_client", lambda: object())
    monkeypatch.setattr(aa, "get_secret", lambda k, default=None: default)
    monkeypatch.setattr(aa, "create_claude_message_streamed", provider)
    package = {
        "rendered_page_frames": [{"page_number": 1, "dimensions": dims(1200, 900)}],
        "pages": [],
        "evidence": {},
    }
    result = detection_agent.run_detection_agent(
        file_name="pixel.png",
        file_bytes=image((1200, 900)),
        company_id="local",
        page_images=[image()],
        ocr_package=package,
    )
    refs = result["detected_objects"][0]["evidence_page_refs"][0]
    expected = rectangle((120, 180, 780, 720))
    assert (
        refs["regions"] == [expected] and refs["presentation_preview_bbox"] == expected
    )
    audit = result["_agent_usage_events"][0]["raw_usage"]
    assert audit["view_evidence_packages"][0]["bbox"] == expected
    assert audit["view_evidence_packages"][0]["core_bbox"] == expected
    snapshot = build_registry(
        company_id="local", run_id="pixels", source_sha256="0" * 64, audit=audit
    )
    assert snapshot["views"][0]["bbox"] == expected
    assert [fields[0] for fields in models] == [
        "sheets", "rows", "orders" if STAGED_MEMBERSHIP else "pair_decisions" if DETECTION_1121 else "object_hypotheses"
    ]
    if DETECTION_1121:
        assert audit["membership_coverage"]["complete"] and not audit["shared_source_review"]
    assert audit["island_verification"]["classification"]["status"] == "applied"
    assert audit["island_verification"]["islands"]["sheet-1-view-1"]["t"] == "side_elevation"
    assert snapshot["coordinate_frames"][0]["fusion_dimensions"] == dims(1200, 900)
    gid = snapshot["views"][0]["visual_group_id"]
    assert indexed_crops(audit)[gid]["source_bbox"] == expected


def test_thin_core_stays_inside_after_rounding_and_does_not_hide_a_bad_reply():
    maps = {1: PixelMap((1000, 1000), (100, 100))}
    source = sheet(card(b=(0, 0, 90, 50), core_bbox=[89, 49, 90, 50]))
    wire = project_sheet(source, maps, to_page=False)
    assert wire["islands"][0]["core_bbox"] == [8, 4, 9, 5]
    with pytest.raises(ValueError, match="outside"):
        project_sheet(
            sheet(card(b=(0, 0, 90, 50), core_bbox=[89, 49, 101, 50])),
            maps,
            to_page=True,
        )


def test_comparison_and_restored_registry_use_one_page_frame():
    from agents.detection_page_fusion import compare_page

    box = rectangle([550, 350, 580, 370])
    reading = {"page_number": 1, "text": "123", "bbox": box}
    # Small raster and full-size OCR. The coordinate audit must not shrink the numeric box a second time.
    _, report = compare_page(1, image((400, 300)), (800, 600), {}, [], [])
    assert report["page_number"] == 1
    group = {"group_id": "v", "page_number": 1, "bbox": rectangle([500, 300, 600, 400])}
    visual, state = detection_agent._presentation_visual_map_with_backfilled_evidence(
        {"objects": [{"visual_group_ids": ["v"]}]},
        visual_map={"visual_groups": [group]},
    )
    assert state["applied"]
    audit = detection_agent._audit_coordinate_fingerprints(
        ocr_package={"evidence": {"numeric_labels": [reading]}},
        visual_map=visual,
        existing_unit="mm",
    )
    assert audit["bbox_frame"] == "ocr_page_pixels"
    assert audit["view_readings"]["v"][0]["bbox"] == box
