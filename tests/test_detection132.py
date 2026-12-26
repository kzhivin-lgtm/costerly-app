import json
from functools import partial
import pytest
from agents import anthropic_adapter as aa
from agents.island_discovery import REVIEW_MODEL
from agents.island_inventory import contract
from agents.detection_ordinary_membership import run_ordinary_membership
from island_fixture import near_duplicate, run, sheet, card, image, mock_response


def test_handoff(monkeypatch):
    calls = []

    def provide(client, **req):
        fields = req.get("output_config", {}).get("format", {}).get("schema", {}).get("properties", {})
        calls.append((req["model"], list(fields)))
        if "sheets" in fields:
            result = {"sheets": [sheet(card())]}
            if "dimension_unit" in fields:
                result["dimension_unit"] = "mm"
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
                dict(z=body["zone"]["z"], action="correction", why="same view twice", patch=sheet(card()),
                     removed=[dict(index=2, why="Same drawing and location as the first view")])
            ]
        )

    _, _, report = run(monkeypatch, [dict(sheets=[sheet(card(), near_duplicate())]), answer], calls=calls)
    assert len(calls) == 2 and calls[-1]["model"] == REVIEW_MODEL
    assert len(report["islands"]) == 1 and report["targets"][0]["reasons"] == ["duplicate"]


@pytest.mark.parametrize("verify", [False, True])
@pytest.mark.parametrize("units", [False, True])
def test_discovery_and_verification_share_three_tasks_without_prose(verify, units):
    prompt, schema, _ = contract(verify, units)
    assert all(part in prompt for part in ("[B] FIND ISLANDS", "[C] DETERMINE BOUNDARIES", "[D] CLASSIFY ISLANDS"))
    assert "[F] EXCLUSIONS" in prompt and "[E] MODIFIERS" in prompt
    assert "visual_description" not in prompt + json.dumps(schema)
    assert "Describe each island" not in prompt
    assert set(schema["$defs"]["island"]["required"]) == {"t", "core_bbox", "bbox"}


def test_island_handoff_without_descriptions(monkeypatch):
    calls = []
    page = sheet(card(), card(t="material_sample", b=(190, 15, 240, 50)))
    payload, _, report = run(monkeypatch, [dict(sheets=[page])], calls=calls)
    assert len(calls) == 1 and not report["delivery_errors"]
    assert "visual_description" not in json.dumps([payload, report, calls])
    groups = aa._validate_and_apply_visual_registry_classifications(payload)[0]["visual_groups"]
    handoff = aa.format_detection_v5_membership_handoff(visual_groups=groups, source_facts=[])
    assert "K=front_elevation|SRC=" in handoff and "material_sample" in handoff
    assert "|D=" not in handoff
    assert aa.build_detection_v5_registry_visual_sources(groups)[0]["text"] == "front_elevation"
    saved = aa._visual_map_from_registry_groups(groups)["visual_groups"]
    assert all(v["visual_description"] == v["representation_kind"] for v in saved)
    assert all("visual_description" not in v for v in groups)


def test_verified_correction_keeps_unknown_without_descriptions(monkeypatch):
    patch = sheet(card(t="unknown"))
    reply = dict(checks=[dict(z="p1z1", action="correction", why="Duplicate", patch=patch,
                             removed=[dict(index=2, why="Duplicate of the first view")])])
    _, _, report = run(monkeypatch, [dict(sheets=[sheet(card(), near_duplicate())]), reply])
    assert report["sheets"] == [patch]
    assert report["islands"]["sheet-1-view-1"]["t"] == "unknown"


def test_failed_delivery_identifies_both_attempts_without_recording_the_reply(monkeypatch):
    answers = iter([card(ev=["private-id"]), card(core_bbox=[0, 1, 2])])

    def respond(client, **req):
        fields = req["output_config"]["format"]["schema"]["properties"]
        result = dict(sheets=[sheet(next(answers))])
        if "dimension_unit" in fields:
            result["dimension_unit"] = "unknown"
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
        dict(pages=[1], attempt=1, error="schema", rule="additionalProperties", path=["sheets", 0, "islands", 0]),
        dict(pages=[1], attempt=2, error="schema", rule="minItems",
             path=["sheets", 0, "islands", 0, "core_bbox"]),
    ]
    assert "private-id" not in json.dumps(raw)
