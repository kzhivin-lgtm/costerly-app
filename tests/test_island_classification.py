"""The final type pass may change a label and its role, never an island or its ownership."""
import base64
from io import BytesIO
import json

import pytest
from PIL import Image, ImageChops

from agents import anthropic_adapter as adapter, compact_json, island_discovery as discovery
from agents.detection_ordinary_membership import kind_of
from agents.island_classification import classify_islands, decode, stamp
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
        meta = [json.loads(item["text"]) for item in wire["messages"][0]["content"][::2]]
        return reply(request["model"], meta)

    _, _, report = discovery.discover(
        {}, [], [], {p["p"]: dict(width=400, height=300) for p in pages},
        [image()] * count, stream, None if stages is None else stages.append, False,
        classifier=classify_islands,
    )
    return report


def test_reordered_reply_changes_only_type_and_role(monkeypatch):
    calls, stages = [], []

    def reply(model, meta):
        return mock_response({"rows": [{"id": m["id"], "t": t} for m, t in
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
        assert json.loads(content[2*i]["text"]) == dict(id=key, crop_size=[100, 100], core_in_crop=[0, 0, 100, 100])
        data = base64.b64decode(content[2*i+1]["source"]["data"])
        with Image.open(BytesIO(data)) as tile:
            assert tile.height == 132 and tile.crop((0, 100, tile.width, 132)).getextrema()[0][0] < 100


def test_strip_never_covers_or_moves_the_smallest_crop():
    photo = image((3, 2))
    stamped, size = stamp(photo, "sheet-1234-view-999")
    with Image.open(BytesIO(stamped)) as tile:
        assert tile.size == size and size[0] > 3 and size[1] == 34
        assert ImageChops.difference(tile.crop((0, 0, 3, 2)), Image.open(BytesIO(photo))).getbbox() is None
        assert tile.getpixel((0, 4)) == (247, 247, 247)


@pytest.mark.parametrize("bad", [
    [], [{"id": "a", "t": "section"}] * 2,
    [{"id": "a", "t": "section"}, {"id": "foreign", "t": "section"}],
    [{"id": "a", "t": "unsupported"}], [{"id": "a", "t": "section", "bbox": []}],
    [{"id": 1, "t": "section"}],
])
def test_invalid_rows_never_become_island_ids(bad):
    with pytest.raises(ValueError):
        decode(pack(dict(rows=bad)), {"a", "b"})
    with pytest.raises(ValueError):
        decode('{"rows":[{"id":"other","id":"a","t":"section"}]}', {"a"})


@pytest.mark.parametrize("failure", [None, "missing_id", "incomplete_response", "timeout"])
def test_overflow_splits_and_partial_delivery_keeps_every_original_type(monkeypatch, failure):
    monkeypatch.setattr(discovery, "IMAGE_LIMIT", 1)
    calls = []

    def reply(model, meta):
        key = meta[0]["id"]
        if key == "sheet-2-view-1" and failure:
            if failure == "timeout":
                raise TimeoutError("private document")
            if failure == "missing_id":
                return mock_response({"rows": []}, model)
            return mock_response({"rows": [{"id": key, "t": "section"}]}, model, reason="max_tokens")
        return mock_response({"rows": [{"id": key, "t": "section"}]}, model)

    report = exercise(monkeypatch, reply, calls=calls)
    assert len(calls) == 2
    assert len(report["classification_calls"]) == (1 if failure == "timeout" else 2)
    assert report["classification"]["status"] == ("fallback" if failure else "applied")
    assert {v["t"] for v in report["islands"].values()} == ({"front_elevation"} if failure else {"section"})
    assert "private document" not in pack(report["classification"])


def test_detection_counts_classification_once_including_fallback(monkeypatch):
    from types import SimpleNamespace

    from agents.detection_agent import run_detection_agent

    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: object())
    monkeypatch.setattr(adapter, "_v641_count_input_tokens", lambda **kw: 245)
    source = image()
    for labels in ([dict(id="sheet-1-view-1", t="side_elevation")], []):
        calls = []
        stages = []

        def provider(client, **request):
            kind = kind_of(request)
            calls.append(kind)
            payload = {
                "discovery": {"sheets": [sheet(card())], "dimension_unit": "unknown"},
                "island_classification": {"rows": labels},
                "membership": {"object_hypotheses": [], "presentation_render_decisions": []},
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
