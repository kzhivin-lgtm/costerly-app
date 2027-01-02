"""The final type pass may change a label and its role, never an island or its ownership."""
import base64
from io import BytesIO
import json

import pytest
from PIL import Image

from agents import anthropic_adapter as adapter, compact_json, island_discovery as discovery
from agents.detection_ordinary_membership import kind_of
from agents.island_classification import classify_islands, crops, decode, classification_pages, numbered_page
from agents.island_inventory import pack
from island_fixture import card, image, mock_response, sheet


def exercise(monkeypatch, reply, *, calls, count=2, stages=None):
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: object())
    pages = [sheet(card(), p=i) for i in range(1, count + 1)]

    def stream(client, **request):
        if kind_of(request) == "discovery":
            names = request["output_config"]["format"]["schema"]["properties"]["sheets"]["required"]
            supplied = [page for page in pages if f"p{page['p']}" in names]
            return mock_response({"sheets": supplied}, request["model"])
        assert kind_of(request) == "island_classification"
        wire, inverse = compact_json.prepare(request)
        assert inverse is None and wire == request
        calls.append(wire)
        meta = [dict(t, sheet=page["sheet"]) for item in wire["messages"][0]["content"][::2]
                for page in [json.loads(item["text"])] for t in page["targets"]]
        return reply(request["model"], meta)

    _, _, report = discovery.discover(
        {}, [], [], {p["p"]: dict(width=400, height=300) for p in pages},
        [image()] * count, stream, None if stages is None else stages.append,
        classifier=classify_islands,
    )
    return report


def test_reordered_reply_changes_only_type_and_role(monkeypatch):
    calls, stages = [], []

    def reply(model, meta):
        return mock_response({"rows": [[m["n"], t] for m, t in
                                       zip(reversed(meta), ("title_block", "section"), strict=True)]}, model)

    report = exercise(monkeypatch, reply, calls=calls, stages=stages)
    assert len(calls) == len(report["classification_calls"]) == stages.count("Island Classification") == 1
    assert report["classification_calls"][0]["input_tokens"] == 11
    assert report["classification"]["status"] == "applied"
    assert report["classification"]["changed"] == 2
    assert report["classification"]["duration_ms"] >= report["classification"]["prepare_ms"]
    content = calls[0]["messages"][0]["content"]
    assert len(content) == 4
    for i, (kind, role) in enumerate((("section", "Supporting Evidence"), ("title_block", "Document Context"))):
        key = f"sheet-{i+1}-view-1"
        row = report["islands"][key]
        assert row["bbox"] == row["core_bbox"] == [20, 20, 120, 120]
        assert row["t"] == report["sheets"][i]["islands"][0]["t"] == kind
        assert row["role"] == role and row["p"] == i+1
        assert json.loads(content[2*i]["text"]) == dict(
            sheet=i+1, size=[400, 300], targets=[dict(n=i+1, hint="front_elevation",
                                                       core=[20,20,120,120], bounds=[20,20,120,120])],
        )
        data = base64.b64decode(content[2*i+1]["source"]["data"])
        with Image.open(BytesIO(data)) as tile:
            assert tile.size == (400, 300) and tile.crop((20, 0, 55, 20)).getextrema()[0][0] < 150


def test_confirmed_whole_view_updates_sheet_and_membership(monkeypatch):
    from agents import island_classification_evidence as evidence
    from agents.island_inventory import issue_ids, registry_projection
    from agents.membership_inventory import validate_inventory

    face, plan = "sheet-1-view-1", "sheet-1-view-2"
    sheets = [dict(p=1, excluded=[], islands=[
        dict(t="front_elevation", bbox=[40, 20, 260, 132], core_bbox=[42, 25, 258, 127], ev=[]),
        dict(t="front_elevation", bbox=[40, 150, 260, 263], core_bbox=[42, 155, 258, 212],
             ev=[], mods=["detail"], detail_parent=face),
    ])]
    pages = {1: dict(size=(400, 300), ev=[dict(text="Plan", box=[117, 217, 148, 225])])}
    report = {}
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: None)
    monkeypatch.setattr(evidence, "native_spans", lambda *args: {
        face: dict(x={1750}, y={800}), plan: dict(x={1750}, y={390}),
    })

    def stream(client, **request):
        return mock_response({"rows": [[1, "front_elevation"], [2, "front_elevation"]]}, request["model"])

    from agents.ocr_comparison import ACTIVE_COMPARISON
    from types import SimpleNamespace
    token = ACTIVE_COMPARISON.set(SimpleNamespace(vector_pages={1: {"strokes": b""}}))
    try:
        indexed = issue_ids(sheets, pages, classify=lambda idx: classify_islands(idx, pages, [image()], stream, report))
    finally:
        ACTIVE_COMPARISON.reset(token)
    assert report["classification"]["evidence_corrections"] == [
        dict(id=plan, before="front_elevation", after="top_view", why="plan_title_and_aligned_width",
             removed_detail="plan_title_and_aligned_width")
    ]
    assert indexed[plan]["role"] == "Product View"
    payload, _ = registry_projection(sheets, pages, indexed)
    validate_inventory(payload["visual_groups"], indexed)
    for view in (sheets[0]["islands"][1], indexed[plan], payload["visual_groups"][1]):
        assert "mods" not in view and "detail_parent" not in view
        assert view.get("t", view.get("representation_kind")) == "top_view"


def test_margin_captions_follow_the_same_pixel_maps_as_the_core():
    view = card(b=(45, 35, 90, 70), bbox=[30, 20, 110, 90], p=1)
    readings = [
        dict(text="B - B", box=[50, 80, 75, 90]),
        dict(text="B  -  B", box=[50, 80, 75, 90]),
        dict(text="מבט צד", box=[32, 30, 38, 64]),
        dict(text="A-A", box=[40, 65, 60, 75]),  # Crosses the core edge.
        dict(text="Other view", box=[92, 81, 111, 90]),
        dict(text="Inside", box=[50, 40, 70, 50]),
        dict(text="Unplaced", box=None),
        dict(text="2000", box=[40, 70, 80, 80]),
        dict(text="noise" * 200, box=[40, 70, 80, 80]),
    ]
    pages = {1: dict(size=(200, 100), ev=readings)}
    source = [image((400, 300))]
    _, meta, photo = next(crops({"view": view}, pages, source))
    _, plain, clean_photo = next(crops({"view": view}, {1: dict(size=(200, 100))}, source))
    assert photo == clean_photo
    assert meta.pop("margin_text") == [
        ["מבט צד", [4, 30, 16, 132]], ["A-A", [20, 135, 60, 165]], ["B - B", [40, 180, 90, 210]],
    ]
    assert meta == plain
    assert meta["core_in_crop"] == [30, 45, 120, 150]
    assert readings[1]["text"] == "B  -  B"


def test_no_margin_text_for_stamps_or_empty_margins():
    inset = card(t="title_block", b=(35, 35, 70, 70), bbox=[10, 10, 80, 80], p=1)
    views = {"stamp": inset, "tight": card(p=1)}
    page = dict(size=(400, 300), ev=[dict(text="Name", box=[22, 22, 64, 32])])
    for _, meta, _ in crops(views, {1: page}, [image()]):
        assert "margin_text" not in meta


def test_one_whole_sheet_even_for_tiny_targets():
    views = {"left": card(p=1, b=(0, 0, 3, 2)), "right": card(p=1, b=(395, 296, 400, 300))}
    original = image()
    row = numbered_page(next(classification_pages(views, {1: dict(size=(400, 300))}, [original])), 1)
    assert len(row["images"]) == 1
    assert Image.open(BytesIO(row["images"][0])).size == (400, 300)
    assert [t["core"] for t in json.loads(row["text"])["targets"]] == [[0,0,3,2], [395,296,400,300]]
    assert [t["n"] for t in json.loads(row["text"])["targets"]] == [1,2]
    assert Image.open(BytesIO(row["local"][0]["images"][0])).size == (3,2)


@pytest.mark.parametrize("bad", [
    [], [[1, "section"]] * 2, [[1, "section"], [1, "unknown"]],
    [[3, "section"]], [[0, "section"]], [[True, "section"]], [[1.0, "section"]],
    [["1", "section"]], [[1, "unsupported"]], [[1, "section", []]], [[1]],
    [{"id": "a", "t": "section"}],
])
def test_invalid_rows_leave_only_the_affected_type_unchanged(bad):
    rows = bad + [[2, "top_view"]]
    assert decode(pack(dict(rows=rows)), ["a", "b"], {}) == {"b": "top_view"}


def test_ambiguous_numbers_are_reported_without_shifting_other_answers():
    audit = {}
    rows = [[3, "section"], [1, "section"], [1, "unknown"], [4, "wrong"], [5, "legend"]]
    assert decode(pack(dict(rows=rows)), ["a", "b", "c", "d"], audit) == {"c": "section"}
    assert audit == dict(returned=5, duplicate_numbers=[1], missing_numbers=[2],
                         invalid_numbers=[4], unbound_rows=1)
    with pytest.raises(ValueError):
        decode('{"rows":[],"rows":[[1,"section"]]}', ["a"], {})


@pytest.mark.parametrize("failure", [None, "missing_number", "incomplete_response", "timeout"])
def test_overflow_restarts_numbering_and_isolates_failed_batches(monkeypatch, failure):
    monkeypatch.setattr(discovery, "IMAGE_LIMIT", 1)
    calls = []

    def reply(model, meta):
        assert meta[0]["n"] == 1
        if meta[0]["sheet"] == 2 and failure:
            if failure == "timeout":
                raise TimeoutError("private document")
            if failure == "missing_number":
                return mock_response({"rows": []}, model)
            return mock_response({"rows": [[1, "section"]]}, model, reason="max_tokens")
        return mock_response({"rows": [[1, "section"]]}, model)

    report = exercise(monkeypatch, reply, calls=calls)
    assert len(calls) == 2
    assert len(report["classification_calls"]) == (1 if failure == "timeout" else 2)
    assert report["classification"]["status"] == ("partial" if failure else "applied")
    assert report["classification"]["fallback_ids"] == (["sheet-2-view-1"] if failure else [])
    assert report["islands"]["sheet-1-view-1"]["t"] == "section"
    assert report["islands"]["sheet-2-view-1"]["t"] == ("front_elevation" if failure else "section")
    assert "private document" not in pack(report["classification"])


def test_detection_counts_classification_once_including_fallback(monkeypatch):
    from types import SimpleNamespace
    from agents.detection_version import DETECTION_1121
    from island_fixture import solo_membership

    from agents.detection_agent import run_detection_agent

    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: object())
    monkeypatch.setattr(adapter, "_v641_count_input_tokens", lambda **kw: 245)
    source = image()
    for labels in ([[1, "side_elevation"]], []):
        calls = []
        stages = []

        def provider(client, **request):
            kind = kind_of(request)
            calls.append(kind)
            payload = {
                "discovery": {"sheets": [sheet(card())]},
                "island_classification": {"rows": labels},
                "membership": solo_membership("sheet-1-view-1") if DETECTION_1121 else {
                    "object_hypotheses": [], "presentation_render_decisions": []
                },
            }[kind]
            response, diag = mock_response(payload, request["model"])
            response.model_copy = lambda update: SimpleNamespace(**(vars(response) | update))
            return response, diag

        monkeypatch.setattr(adapter, "create_claude_message_streamed", provider)
        result = run_detection_agent("drawing.png", file_bytes=source, page_images=[source], stage_callback=stages.append)
        assert calls == ["discovery", "island_classification", "membership"]
        assert stages.count("Island Classification") == 1
        usage, = result["_agent_usage_events"]
        assert (usage["input_tokens"], usage["output_tokens"]) == (33, 21)
        report = usage["raw_usage"]["island_verification"]
        assert report["classification"]["status"] == ("applied" if labels else "fallback")
        assert report["islands"]["sheet-1-view-1"]["t"] == ("side_elevation" if labels else "front_elevation")
