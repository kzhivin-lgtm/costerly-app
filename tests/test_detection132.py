import json
from functools import partial
import pytest
from agents import anthropic_adapter as aa
from agents.island_discovery import REVIEW_MODEL
from agents.island_inventory import contract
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


@pytest.mark.parametrize("verify", [False, True])
@pytest.mark.parametrize("units", [False, True])
def test_description_instruction_is_shared(verify, units):
    prompt, _, _ = contract(verify, units)
    assert "at most two short English sentences" in prompt
    assert "10 to 25" not in prompt


@pytest.mark.parametrize("description", [
    "Oak veneer.",
    "Side elevation with two shelves and an upper panel.",
    "The front elevation shows a cabinet with three framed doors, two shelves and a recessed base. "
    "A dimension line extends across the entire cabinet above the doors.",
])
def test_description_length_does_not_trigger_a_second_request(monkeypatch, description):
    calls = []
    view = card(visual_description=description)
    payload, _, report = run(monkeypatch, [dict(sheets=[sheet(view)])], calls=calls)
    assert len(calls) == 1 and not report["delivery_errors"]
    assert payload["visual_groups"][0]["visual_description"] == description


def test_short_description_in_verified_correction(monkeypatch):
    patch = sheet(card(visual_description="Oak veneer."))
    reply = dict(checks=[dict(z="p1z1", action="correction", why="Duplicate", patch=patch)])
    _, _, report = run(monkeypatch, [dict(sheets=[sheet(card(), card())]), reply])
    assert report["sheets"] == [patch]


def test_blank_description_still_rejected(monkeypatch):
    with pytest.raises(ValueError):
        run(monkeypatch, [dict(sheets=[sheet(card(visual_description="  "))])] * 2)


def test_failed_delivery_identifies_both_attempts_without_recording_the_reply(monkeypatch):
    answers = iter([card(ev=["private-id"]), card(core_bbox=[0, 1, 2])])

    def respond(client, **req):
        fields = req["output_config"]["format"]["schema"]["properties"]
        result = dict(sheets=[sheet(next(answers))])
        if "drawing_scale" in fields:
            result["drawing_scale"] = "unknown"
        return mock_response(result, req["model"])

    monkeypatch.setattr(aa, "get_anthropic_client", lambda: object())
    monkeypatch.setattr(aa, "create_claude_message_streamed", respond)
    data = image()
    with pytest.raises(aa.DetectionVisualRegistryValidationError) as failure:
        aa.run_anthropic_detection_visual_registry_agent(
            file_name="page.png", company_id="c", file_bytes=data, page_images=[data], regions=[],
            ocr_package={"pages": [dict(page_number=1, dimensions=dict(width=400, height=300))],
                         "evidence": {}}, model=REVIEW_MODEL,
        )
    raw = failure.value.usage_event["raw_usage"]
    assert raw["delivery_errors"] == [
        dict(pages=[1], attempt=1, error="unknown evidence ID"),
        dict(pages=[1], attempt=2, error="schema", rule="minItems",
             path=["sheets", 0, "islands", 0, "core_bbox"]),
    ]
    assert "private-id" not in json.dumps(raw)
