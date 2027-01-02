"""6.2 keeps the issued inventory and the original page frame across image budgets."""

from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageStat

from agents import anthropic_adapter as adapter
from agents import membership_images as images
from agents.detection_page_fusion import rectangle
from agents.island_inventory import issue_ids, registry_projection
from agents.ocr_comparison import ACTIVE_COMPARISON
from island_fixture import card, image, mock_response, run, sheet


def inputs(size, *cards):
    sheets = [sheet(*cards)]
    islands = issue_ids(sheets)
    projection, _ = registry_projection(sheets, {1: {"size": size, "cr": {}}}, islands)
    return dict(page_images=[image(size)], originals={}, source_facts=[], islands=islands,
                visual_groups=projection["visual_groups"],
                coordinate_frames={1: {"fusion_dimensions": {"width": size[0], "height": size[1]}}})


def test_all_roles_one_decode_exact_bbox_even_on_overlap_and_at_edges(monkeypatch):
    args = inputs((200, 100), card("front_elevation", (0, 0, 90, 100), core_bbox=[10, 10, 75, 80]),
                  card("section", (75, 50, 119, 100)), card("title_block", (121, 30, 200, 100)))
    snapshot = deepcopy(args)
    calls = []
    original = images._page_image

    def traced(*params):
        calls.append(params[0])
        return original(*params)

    monkeypatch.setattr(images, "_page_image", traced)
    for mode in ("fixed_768", "fixed_1536", "adaptive"):
        crops, audit = images.build_island_images(**args, resolution=mode)
        assert [r["group_id"] for r in crops] == list(args["islands"])
        assert {args["islands"][c["group_id"]]["t"]: Image.open(BytesIO(c["bytes"])).size for c in crops} == {
            "front_elevation": (90, 100), "section": (44, 50), "title_block": (79, 70),
        }
        for row, group in zip(audit, args["visual_groups"], strict=True):
            assert row["source_bbox"] == row["page_crop_bbox"] == row["crop_bbox"] == group["bbox"]
    assert calls == [1, 1, 1]
    assert args == snapshot


def test_adaptive_protects_local_labels_and_dense_linework_without_upscaling():
    args = inputs((1800, 450), *(card("section", (0, y, 1800, y + 100)) for y in (0, 150, 300)))
    args["source_facts"] = [
        dict(page_number=1, bbox=rectangle((1, 20, 24, 29)), text="318"),
        dict(page_number=1, bbox=rectangle((1, 320, 24, 329)), text="400", coordinate_basis="unlocalized"),
    ]
    args["islands"]["sheet-1-view-2"]["vector_indices"] = list(range(300))
    for mode, widths in (("fixed_768", [768, 768, 768]), ("fixed_1536", [1536] * 3),
                         ("adaptive", [1536, 1536, 768])):
        _, audit = images.build_island_images(**args, resolution=mode)
        assert [r["crop_dimensions"]["width"] for r in audit] == widths
        assert all(abs(r["crop_dimensions"]["height"] - w / 18) <= 1 for r, w in zip(audit, widths))


def test_mismatched_ocr_falls_back_to_oriented_review_and_rounds_outward():
    args = inputs((200, 100), card("section", (3, 1, 199, 99)))
    args["originals"] = {1: image((100, 200))}
    review = Image.new("RGB", (50, 100), "white")
    exif = review.getexif()
    exif[274] = 6
    out = BytesIO()
    review.save(out, format="JPEG", exif=exif)
    args["page_images"] = [out.getvalue()]
    crops, (row,) = images.build_island_images(**args)
    assert row["raster"] == "review" and row["raster_size"] == [100, 50]
    assert row["crop_bbox"] == rectangle((1, 0, 100, 50))
    assert row["source_bbox"] == rectangle((3, 1, 199, 99))
    assert Image.open(BytesIO(crops[0]["bytes"])).size == (99, 50)


def test_incomplete_inventory_cannot_silently_lose_an_image():
    args = inputs((300, 200), card(), card("legend", (170, 0, 295, 90)))
    groups = args["visual_groups"]
    for rows in (groups[:1], [groups[0], groups[0]]):
        with pytest.raises(ValueError, match="each issued island"):
            images.build_island_images(**{**args, "visual_groups": rows})


def test_membership_uses_original_pixels_after_reread_and_reuses_the_plan(monkeypatch):
    drawings = [sheet(card("front_elevation"), card("section", (125, 20, 220, 140)),
                      card("architectural_plan", (240, 15, 380, 255)))]
    cache = {"result": run(monkeypatch, [dict(sheets=drawings)])}
    pending = {1: (image(), None)}
    comparison = SimpleNamespace(inputs=pending, enrich=lambda *args: pending.clear())
    requests = []

    def stream(client, **request):
        requests.append(request)
        keys = request["output_config"]["format"]["schema"]["properties"]
        return mock_response({key: [] for key in keys}, request["model"])

    hooks = adapter.DetectionRegistryHooks(
        stream, adapter.normalize_detection_visual_map_group_ids, adapter.compile_detection_v5_semantic_facts,
        adapter.compile_detection_v5_merge_edges, lambda **kw: 500, membership_inventory=lambda *args: None,
        defer_render_review=True,
    )
    token = ACTIVE_COMPARISON.set(comparison)
    try:
        _, _, event = adapter.run_anthropic_detection_visual_registry_agent(
            file_name="test.png", company_id="local", file_bytes=image(), page_images=[image()],
            regions=[], ocr_package={"evidence": {}}, verified_inventory=cache, review_hooks=hooks,
        )
    finally:
        ACTIVE_COMPARISON.reset(token)
    assert not pending
    audit = event["raw_usage"]["island_images"]
    assert len(audit) == 3 and all(r["raster"] == "ocr" for r in audit)
    labels = [b["text"] for b in requests[0]["messages"][0]["content"][:-1] if b["type"] == "text"]
    ids = {item["t"]: uid for uid, item in cache["result"][2]["islands"].items()}
    assert sum("Reference plan " + ids["architectural_plan"] in s for s in labels) == 1
    assert sum("Supporting Evidence " + ids["section"] in s for s in labels) == 1
    assert sum("Object View " + ids["front_elevation"] in s for s in labels) == 1
    assert not any("Object View " + ids["section"] in s for s in labels)
    assert event["raw_usage"]["v6_41_review_context_transport"]["primary_crop_labels"] == {
        ids["front_elevation"]: "Object View", ids["section"]: "Supporting Evidence",
        ids["architectural_plan"]: "Reference plan",
    }
    assert {r["group_id"] for r in event["raw_usage"]["v5_9_review_crop_audit"]} == {ids["front_elevation"]}


def test_overview_jpeg_shows_short_id_including_trailing_zero():
    from agents.membership16.request import alias

    uid = "sheet-1-view-10"
    group = dict(group_id=uid, page_number=1, role="Product View",
                 representation_kind="front_elevation", bbox=rectangle((360, 1, 399, 95)))
    params = dict(page_images=[image()], visual_groups=[group])
    pages, records = adapter.build_detection_v5_review_page_context_images(
        **params, overlay_labels_by_group_id={uid: alias(uid)}
    )
    entry = records[0]["overlays"][0]
    assert (entry["group_id"], entry["label"]) == (uid, "1.10")
    x, y, right, bottom = entry["label_bbox"]
    with Image.open(BytesIO(pages[0]["bytes"])) as page:
        pixels = page.crop((x, y, right + 1, bottom + 1)).convert("L")

    def error(label):
        reference = Image.new("RGB", pixels.size, entry["colour"])
        ImageDraw.Draw(reference).text((2, 1), label, fill="white")
        return ImageStat.Stat(ImageChops.difference(pixels, reference.convert("L"))).mean[0]

    assert error("1.10") < min(error("1.1"), error(uid), error(""))
    _, legacy = adapter.build_detection_v5_review_page_context_images(**params)
    assert legacy[0]["overlays"][0]["label"] == uid


def test_page_context_is_selective_and_keeps_all_eligible_overlays_on_one_image():
    def view(page, identifier, kind, role, mods=()):
        return dict(group_id=f"sheet-{page}-view-{identifier}", page_number=page, role=role,
                    representation_kind=kind, bbox=rectangle((56*identifier, 20, 56*identifier+52, 95)),
                    mods=list(mods))

    inventory = [
        view(1, 1, "architectural_plan", "Document Context"),
        view(1, 2, "title_block", "Document Context"),
        view(2, 1, "front_elevation", "Product View"),
        view(2, 2, "side_elevation", "Product View"),
        view(2, 3, "section", "Supporting Evidence"),
        view(3, 1, "photograph", "Supporting Evidence", ["reference"]),
        view(4, 1, "render", "Supporting Evidence"),
    ]
    images, audits = adapter.build_detection_v5_review_page_context_images(
        page_images=[image((2048, 1024))] * 4, visual_groups=inventory,
    )
    assert [page["page_number"] for page in images] == [2, 4]
    assert [row["overview_size"] for row in audits] == [(1024, 512), (1024, 512)]
    assert [[o["group_id"] for o in row["overlays"]] for row in audits] == [
        ["sheet-2-view-1", "sheet-2-view-2"], ["sheet-4-view-1"],
    ]
    assert audits[0]["overlays"][0]["overlay_bbox"] == rectangle((28, 10, 54, 48))

    # 16.4 must render sheets without an eligible primary view as well.
    from agents.membership16.request import alias
    labels = {g["group_id"]: alias(g["group_id"]) for g in inventory}
    images, audits = adapter.build_detection_v5_review_page_context_images(
        page_images=[image((2048, 1024))] * 4, visual_groups=inventory,
        include_all_islands=True, overlay_labels_by_group_id=labels,
    )
    assert [p["page_number"] for p in images] == [1, 2, 3, 4]
    assert {r["group_id"]: r["label"] for p in audits for r in p["overlays"]} == labels
