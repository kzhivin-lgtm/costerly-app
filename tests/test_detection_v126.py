"""Reference drawings orient the reader without becoming technical owners."""
import json

import pandas as pd
import pytest

from agents.anthropic_adapter import build_detection_v5_membership_content_blocks
from agents.detection_item_review import (
    add_reference_plans, plan_continuity_questions, review_split_items,
)
from agents.detection_membership_v11 import technical_request
from agents.detection_shared_sources import CALLOUT_RULE
from use_cases.rfq_processing import _latest_runtime_timings


def box(x, y, r, b):
    return dict(top_left_x=x, top_left_y=y, bottom_right_x=r, bottom_right_y=b)


def fact(key, text, x):
    return dict(fact_id=key, page_number=1, text=text, bbox=box(x, 10, x+20, 20))


def request():
    blocks = build_detection_v5_membership_content_blocks(
        user_text="Q1|A=a|B=b",
        page_context_images=[dict(page_number=1, bytes=b"overview")],
        view_crops=[
            dict(group_id="a", page_number=1, bytes=b"fragment"),
            dict(group_id="b", page_number=1, bytes=b"facade"),
            dict(group_id="map", page_number=1, bytes=b"plan", reference_plan=True),
            dict(group_id="other", page_number=2, bytes=b"another plan", reference_plan=True),
        ],
    )
    fields = {"evidence": {"items": {"properties": {}}}}
    group = {"items": {"properties": fields}}
    return technical_request(dict(messages=[dict(content=blocks)], output_config={
        "format": {"schema": {"properties": {"object_hypotheses": group}}}}))


@pytest.mark.parametrize("role", ["other", "reference", "uncertain", "depiction"])
def test_plan_is_in_both_reviews_but_never_in_evidence_or_answer_slots(role):
    req = request()
    assert CALLOUT_RULE in req["system"][0]["text"]
    blocks = req["messages"][0]["content"]
    assert sum(b.get("text") == "Reference plan map, PDF page 1" for b in blocks) == 1
    plan = dict(group_id="map", page_number=1, bbox=box(0, 0, 100, 80),
                representation_kind="architectural_plan")
    readings = [fact("field", "Item number:", 10), fact("num", "7", 34), fact("tag", "Ж", 58)]
    usage = dict(
        registry_decision_audit=dict(visual_groups=[plan], classifications=[
            dict(group_id="map", evidence_class="document_context")]),
        cross_sheet_review={"pairs": []}, drawing_text={"page_readings": readings},
        proof_graph_components=[{"visual_group_ids": [v]} for v in "ab"],
        dimension_inventory=[], view_evidence_packages=[
            dict(visual_group_id="a", bbox=box(85, 60, 100, 145), source_facts=[fact("f1", "return", 85)]),
            dict(visual_group_id="b", bbox=box(125, 0, 220, 70), source_facts=[fact("f2", "חזית Ж", 130)]),
        ],
    )

    slots = []

    def inspect(images, handoff, pages, schema):
        assert pages == [1]
        assert [b["text"] for b in images[::2] if "Reference plan" in b["text"]] == [
            "Reference plan R1 on sheet 1, context only"]
        assert images[-1] == blocks[7]
        slots.append(set(schema["properties"]))
        assert slots[-1] == ({"b"} if "disputed_views" in handoff else {"a", "b"})
        assert "tag" not in json.dumps(schema)
        assert "R1" not in json.dumps(schema)
        assert '["a", "R1"]' in handoff
        answers = [dict(view="a", role="depiction", fact="f1", feature="angled return"),
                   dict(view="b", role=role, fact="f2", feature="mitred corner")]
        return [a for a in answers if a["view"] in slots[-1]], dict(status="end_turn")

    edges, audit = review_split_items(usage=usage, request=req, views={v:(1, "elevation") for v in "ab"},
                                      canonical={v:v for v in "ab"}, call=inspect)
    assert slots == ([{"a", "b"}] if role == "depiction" else [{"a", "b"}, {"b"}])
    assert len(edges) == int(role == "depiction")
    assert audit[0]["plan_continuity_questions"] == [["a", "R1"]]
    assert audit[0]["reference_plan_crops"] == [{"source":"map", "page":1, "slot":"R1"}]
    assert "R1" not in json.dumps(edges)


@pytest.mark.parametrize("page,kind,other,expected", [
    (1, "plan_view", box(90, 70, 110, 160), [["a", "b"]]),
    (1, "floor_plan", box(90, 80, 110, 160), []),
    (1, "plan_view", box(10, 10, 50, 60), []),
    (1, "plan_view", box(0, 0, 100, 80), []),
    (2, "plan_view", box(90, 70, 110, 160), []),
    (1, "section", box(90, 70, 110, 160), []),
    (1, "plan_view", None, []),
])
def test_continuation_is_only_a_local_visual_question(page, kind, other, expected):
    packages = {"a": {"bbox": box(0, 0, 100, 80)}, "b": {"bbox": other}}
    assert plan_continuity_questions(["a", "b"], dict(a=1,b=page), dict(a=kind,b="unknown"),
                                     packages, [], {}) == expected


def test_reference_identity_is_local_to_sheet_even_when_pixels_repeat():
    pairs = [(dict(text=f"Reference plan p, PDF page {p}"), dict(type="image")) for p in (1, 1, 2, 3)]
    blocks = []
    assert [r["page"] for r in add_reference_plans(blocks, pairs, [1, 2], {})] == [1, 2]
    assert len(blocks) == 4


def test_restored_file_review_has_same_tc2_as_first_render_even_after_estimation():
    def cost(operation, amount, agent_name):
        return dict(operation=operation, total_cost_usd=amount, status="succeeded", agent_name=agent_name)
    rows = [cost("rfq_processing_cycle", None, "runtime"), cost("document_ocr", .065, "ocr"),
            cost("rfq_detection_visual_registry", .103152, "detection"),
            cost("locked_object_naming_deferred", .01428, "naming")]
    assert _latest_runtime_timings(pd.DataFrame(rows[:-1]))["full_cost"] is None
    first = _latest_runtime_timings(pd.DataFrame(rows))
    assert first["full_cost"] == .182432
    restored = rows + [cost("ocr_comparison_page_google", .0195, "ocr_comparison"),
                       cost("ocr_comparison_crop_google", .006, "ocr_comparison"),
                       cost("ocr_comparison_crop_mistral", .020, "ocr_comparison"),
                       cost("document_identity_deferred", .002823, "document_identity"),
                       cost("rfq_estimation", .50, "estimation")]
    assert _latest_runtime_timings(pd.DataFrame(restored)) == first
