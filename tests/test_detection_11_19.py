"""Same-page queue delivery across the verified Discovery handoff. Offline only."""

from functools import partial
from itertools import combinations
import pytest

from agents import anthropic_adapter as adapter
from agents import detection_ordinary_membership as membership
from island_fixture import card, sheet, image, mock_response


@pytest.mark.parametrize("count,expected", [(4, [6]), (5, [4, 6]), (8, [4, 6, 6, 6, 6]), (9, [6] * 6)])
@pytest.mark.parametrize("fault", [None, "missing", "foreign", "empty", "rejected"])
def test_bounded_same_page_questions_keep_every_issued_pair(monkeypatch, count, expected, fault):
    calls = []
    issued = []
    steps = []

    def focused(usage, views, canonical, queue, components):
        pairs = list(combinations(sorted(views), 2))
        issued.extend(pairs)
        return {1: dict.fromkeys(pairs, "check")}

    def stream(client, **kwargs):
        schema = kwargs["output_config"]["format"]["schema"]
        fields = schema["properties"]
        if "sheets" in fields:
            steps.append("discovery")
            answer = dict(
                sheets=[sheet(*(card(b=(10 + i * 40, 25, 42 + i * 40, 90)) for i in range(count)))]
            )
            if "dimension_unit" in fields:
                answer["dimension_unit"] = "mm"
        elif "object_hypotheses" in fields:
            steps.append("group")
            answer = {k: [] for k in fields}
            if "standalone_view_ids" in fields:
                views, _ = membership.inventory_of(kwargs)
                assert set(views) == {f"sheet-1-view-{i + 1}" for i in range(count)}
                answer["standalone_view_ids"] = list(views)
        else:
            assert all(k.startswith("P") for k in fields)
            assert set(fields) == set(schema["required"])
            calls.append(len(fields))
            if fault == "rejected":
                raise adapter.MembershipRequestRejected(
                    "invalid grammar", dict(http_status=400, stage="focused"), schema
                )
            answer = {
                k: dict(verdict="different", both_visible=True, topology="Different outlines", geometry="")
                for k in reversed(fields)
            }
            if fault == "missing":
                del answer["P1"]
            if fault == "foreign":
                answer["P999"] = answer.pop("P1")
            if fault == "empty":
                answer["P1"] = {}
        return mock_response(answer, kwargs["model"])

    monkeypatch.setattr(adapter, "get_secret", lambda k, default=None: default)
    monkeypatch.setattr(adapter, "get_anthropic_client", lambda: object())
    monkeypatch.setattr(adapter, "create_claude_message_streamed", stream)
    # Force every pair to be eligible here. Ranking is covered separately.
    monkeypatch.setattr(membership, "focused_page_questions", focused)
    monkeypatch.setattr(
        "agents.detection_membership_v11.targeted_questions", lambda questions, *args: (questions, [])
    )
    data = image()
    package = dict(pages=[dict(page_number=1, dimensions=dict(width=400, height=300))], evidence={})
    run = partial(
        adapter.run_anthropic_detection_visual_registry_agent,
        file_name="sheet.png",
        company_id="c",
        file_bytes=data,
        page_images=[data],
        regions=[],
        ocr_package=package,
        verified_inventory={},
    )
    _, registry, event = membership.run_ordinary_membership(
        run, file_bytes=data, ocr_package=package, stage_callback=None
    )
    audit = event["raw_usage"]["ordinary_haiku_membership_recovery"]
    results = audit["focused_decisions"]
    assert audit["primary_view_inventory"] == [
        dict(id=f"sheet-1-view-{i}", page=1, type="front_elevation", role="Product View")
        for i in range(1, count + 1)
    ]
    assert steps.count("discovery") == 1
    assert len(registry["objects"]) == count
    assert sorted(calls) == expected
    assert len(issued) == count * (count - 1) // 2
    assert sorted(tuple(row["views"]) for row in results) == sorted(issued)
    completed = sum(row["status"] == "answered" for row in results)
    if fault:
        assert completed < len(issued)
    else:
        assert completed == len(issued)
