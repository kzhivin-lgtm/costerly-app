import json
from functools import partial
from agents import anthropic_adapter as aa
from agents.island_discovery import REVIEW_MODEL
from agents.detection_ordinary_membership import run_ordinary_membership
from island_fixture import run, sheet, card, image, mock_response


def test_handoff(monkeypatch):
    calls = []

    def provide(client, **req):
        fields = req.get("output_config", {}).get("format", {}).get("schema", {}).get("properties", {})
        calls.append((req["model"], list(fields)))
        if "sheets" in fields:
            result = {"sheets": [sheet(card())]}
            if "drawing_scale" in fields:
                result["drawing_scale"] = "mm"
        elif "object_hypotheses" in fields:
            result = {k: [] for k in fields}
        else:
            raise AssertionError(calls)
        return mock_response(result, req["model"])

    monkeypatch.setattr(aa, "get_secret", lambda k, default=None: default)
    monkeypatch.setattr(aa, "get_anthropic_client", lambda: object())
    monkeypatch.setattr(aa, "create_claude_message_streamed", provide)
    data = image()
    package = {"pages": [dict(page_number=1, dimensions=dict(width=400, height=300))], "evidence": {}}
    cache = {}
    task = partial(
        aa.run_anthropic_detection_visual_registry_agent,
        file_name="ink.png",
        company_id="c",
        file_bytes=data,
        page_images=[data],
        regions=[],
        ocr_package=package,
        model=REVIEW_MODEL,
        verified_inventory=cache,
    )
    result = run_ordinary_membership(task, file_bytes=data, ocr_package=package, stage_callback=None)
    assert len(result[1]["objects"]) == 1
    assert calls[0][0] == aa.CLAUDE_HAIKU_MODEL and calls[1][0] == REVIEW_MODEL
    assert len([r for _, r in calls if "sheets" in r]) == 1
    assert (
        result[2]["raw_usage"]["island_verification"]["islands"] == package["evidence"]["island_inventory"]
    )


def test_duplicate_receives_one_conditional_check(monkeypatch):
    calls = []

    def answer(req):
        body = json.loads(req["messages"][0]["content"][0]["text"].split("\n", 1)[1])
        return dict(
            checks=[
                dict(z=body["zone"]["z"], action="correction", why="same view twice", patch=sheet(card()))
            ]
        )

    _, _, report = run(monkeypatch, [dict(sheets=[sheet(card(), card())]), answer], calls=calls)
    assert len(calls) == 2 and calls[-1]["model"] == REVIEW_MODEL
    assert len(report["islands"]) == 1 and report["targets"][0]["reasons"] == ["duplicate"]
