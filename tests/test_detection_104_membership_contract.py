import pytest

from dimension_fixture import score_fixture
from agents.detection_membership_wire import compact_membership_reference_enums, validate_compact_membership_references
from agents.detection_membership_followup import review_split_candidates, select_split_candidates
from agents.document_identity import validate_document_identity, unknown_document_identity
from agents.naming_lab import compose_name_preview


def test_compact_wire_rejects_foreign_evidence_and_keeps_long_pair_allowlists():
    ids = [f"SF{i:05}" for i in range(120)]
    pairs = [f"C{i:03}" for i in range(115)]
    objects = {"type": "array", "items": {"type": "object", "properties": {
        "source_fact_ids": {"type": "array", "items": {"type": "string", "enum": ids}},
        "pair": {"type": "string", "enum": pairs},
    }}}
    original = {"type": "object", "properties": {"objects": objects}}
    wire, allowed = compact_membership_reference_enums(original)
    properties = wire["properties"]["objects"]["items"]["properties"]
    assert properties["source_fact_ids"]["items"] == {"type": "string"}
    assert properties["pair"]["enum"] == pairs
    assert objects["items"]["properties"]["source_fact_ids"]["items"]["enum"] == ids
    validate_compact_membership_references({"objects": [{"source_fact_ids": ids[:2]}]}, allowed)
    with pytest.raises(ValueError, match="objects.source_fact_ids"):
        validate_compact_membership_references({"objects": [{"source_fact_ids": ["SF00999"]}]}, allowed)


@pytest.mark.parametrize("size", [95, 96, 97])
@pytest.mark.parametrize("stage", ["primary", "focused", "ownership"])
def test_review_token_count_uses_stream_grammar_without_changing_evidence(size, stage):
    from copy import deepcopy
    from agents.anthropic_adapter import CLAUDE_HAIKU_MODEL, _prepare_stream_request

    ids = [f"SF{i:05}" for i in range(size)]
    field = {"type": "array", "items": {"type": "string", "enum": ids}}
    schema = {"type": "object", "properties": {"source_fact_ids": field}}
    call = {"model": CLAUDE_HAIKU_MODEL, "temperature": 0,
            "output_config": {"format": {"type": "json_schema", "schema": schema}}}
    original = deepcopy(call)
    wire, allowed = _prepare_stream_request(call, membership_stage=stage)
    compact = stage in {"primary", "focused"} and size >= 96
    assert call == original
    assert "temperature" not in wire and wire["output_config"]["effort"] == "low"
    sent = wire["output_config"]["format"]["schema"]["properties"]["source_fact_ids"]
    assert sent["items"].get("enum") == (None if compact else ids)
    assert bool(allowed) == compact
    if compact:
        with pytest.raises(ValueError, match="unauthorized"):
            validate_compact_membership_references({"source_fact_ids": ["SF99999"]}, allowed)


def test_admitted_split_pairs_need_a_local_witness_and_preserve_negative_links():
    crops = {key: b"jpeg" for key in ("a", "b", "c", "d")}
    row = {"group_id_a": "b", "group_id_b": "c", "same_page": False, "dimension_similarity_score": 61.25}
    owners = [["a", "b"], ["c", "d"]]
    assert select_split_candidates(owners, [row], crops, threshold=60, same_page=False)[0] == [row]
    assert not select_split_candidates(owners, [row], crops, threshold=60, same_page=False, blocked_pairs=[("a", "d")])[0]

    verdict = {"verdict": "same", "feature": "matching_topology", "visible_a": "three bays",
               "visible_b": "three bays in plan", "reason": "The same left return and span",
               "refs_a": ["registry_view:b"], "refs_b": ["registry_view:c"]}
    valid, audit, _ = review_split_candidates([row], crops, [], model="sonnet", stream=lambda **_: ({"P1": verdict}, {}))
    assert valid[0]["source_fact_ids"] == ["registry_view:b", "registry_view:c"]
    assert audit[0]["status"] == "reviewed"
    verdict["refs_b"] = ["registry_view:b"]
    invalid, audit, _ = review_split_candidates([row], crops, [], model="sonnet", stream=lambda **_: ({"P1": verdict}, {}))
    assert invalid == []
    assert audit[0]["status"] == "invalid_references"


def test_naming_keeps_the_confirmed_mark_once_and_keeps_distinct_suffixes():
    locked = [{"object_id": "a", "object_index": "N56"}, {"object_id": "b", "object_index": "N56B"}]
    result = {"names": [{"object_id": "a", "name_en": "n56 N56 Kitchen"},
                        {"object_id": "b", "name_en": "N56B Shelving unit"}]}
    assert [row["display_name"] for row in compose_name_preview(locked, result)] == ["N56 Kitchen", "N56B Shelving unit"]


def test_project_address_keeps_its_own_evidence_and_invalid_address_does_not_drop_identity():
    known = {"source_page": 2, "source_corner": "bottom_left", "source_label": "PROJECT", "value": "ROOMS"}
    result = {**unknown_document_identity(), "project_name": known,
              "project_address": {**known, "source_label": "Site address", "value": "Hasselelim"}}
    normalized = validate_document_identity(result, allowed_pages={2}, allowed_corners={"bottom_left"})
    assert normalized["project_name"]["value"] == "ROOMS"
    assert normalized["project_address"]["source_label"] == "Site address"

    result["project_address"]["source_page"] = 8
    fields = {}
    normalized = validate_document_identity(result, allowed_pages={2}, allowed_corners={"bottom_left"}, field_audit=fields)
    assert normalized["project_name"]["value"] == "ROOMS"
    assert fields["project_address"]["decision"] == "rejected"
    assert "project_address" not in normalized


def test_conflict_retry_reassembles_required_sections_and_keeps_the_original_allowlist(monkeypatch):
    import json
    from anthropic.types import Message, TextBlock, Usage
    from agents import anthropic_adapter as adapter
    from observability.runtime import MembershipRequestRejected

    ids = [f"SF{i:05}" for i in range(120)]
    schema = {"type": "object", "required": ["source_fact_ids", "conflict_pair_decisions"], "properties": {
        "source_fact_ids": {"type": "array", "items": {"type": "string", "enum": ids}},
        "conflict_pair_decisions": {"type": "array", "items": {"type": "string"}},
    }}
    rejection = MembershipRequestRejected("grammar rejected", {"stage": "primary"}, schema)
    wire_calls = []

    def send(client, **kwargs):
        shape = kwargs["output_config"]["format"]["schema"]
        wire_calls.append((kwargs["membership_stage"], shape))
        payload = {"source_fact_ids": [ids[0]]} if "source_fact_ids" in shape["properties"] else {"conflict_pair_decisions": ["witness"]}
        return Message(
            id="msg_test", type="message", role="assistant", model="claude-haiku-5-5",
            stop_reason="end_turn", usage=Usage(input_tokens=20, output_tokens=10),
            content=[TextBlock(type="text", text=json.dumps(payload))],
        ), {}

    monkeypatch.setattr(adapter, "create_claude_message_streamed", send)
    result, audit = adapter.retry_membership_with_smaller_grammar(
        object(), rejection, {"model": "claude-haiku-5-5",
                              "output_config": {"format": {"type": "json_schema", "schema": schema}}},
    )
    assert json.loads(result.content[0].text) == {"source_fact_ids": [ids[0]], "conflict_pair_decisions": ["witness"]}
    assert [stage for stage, _ in wire_calls] == ["primary", "conflict_pairs"]
    assert list(wire_calls[0][1]["properties"]) == ["source_fact_ids"]
    assert list(wire_calls[1][1]["properties"]) == ["conflict_pair_decisions"]
    assert audit["membership_grammar_retry"]["conflict_call"]["input_tokens"] == 20


@pytest.mark.parametrize(("left", "review", "batch"), [
    ((410, 6000, 7100), 36.729, 26.235),
    ((410,), 50, 35),
])
def test_short_fingerprint_does_not_join_a_confirmed_group_by_score_alone(left, review, batch):
    from agents.schemas.detection_registry_schema import compile_detection_v5_merge_edges

    groups = [{"group_id": view, "page_number": 1} for view in ("a", "b", "c")]
    fingerprints = [
        {"group_id": view, "occurrences": [
            {"occurrence_id": f"{view}{i}", "value_mm": value, "source_fact_ids": [f"{view}{i}"]}
            for i, value in enumerate(values)
        ]}
        for view, values in (("a", left), ("b", (410, 25000, 28000)))
    ]
    distances, _ = score_fixture(fingerprints, visual_groups=groups,
                                                       allowed_pairs={("a", "b")})
    assert distances[0]["dimension_similarity_score"] == review
    assert distances[0]["dimension_batch_score"] == batch
    confirmed = [{"group_id_a": "a", "group_id_b": "c", "evidence_type": "explicit_document_relation",
                  "strength": "direct", "observation": "Explicit author reference", "source_fact_ids": ["a0"]}]
    edges, _ = compile_detection_v5_merge_edges(distances, confirmed, visual_groups=groups)
    assert {tuple((e["group_id_a"], e["group_id_b"])) for e in edges
            if e["relationship"] == "same_object_view"} == {("a", "c")}


def test_three_independently_confirmed_views_can_form_one_component():
    from agents.detection_ordinary_membership import unambiguous_recovery_edges

    edges = [{"group_id_a": a, "group_id_b": b} for a, b in (("a", "b"), ("a", "c"), ("b", "c"))]
    assert unambiguous_recovery_edges(edges, [["a"], ["b"], ["c"]], allow_complete_clique=True) == edges
    assert not unambiguous_recovery_edges(edges, [["a"], ["b"], ["c"]])


def test_printed_codes_at_repeated_title_positions_restore_only_unambiguous_marks():
    from agents.naming_lab import source_drawing_indices_by_page

    def box(page, x, code):
        return {"page_number": page, "text": code, "source": "mistral_ocr",
                "bbox": {"top_left_x": x - 5, "top_left_y": 920, "bottom_right_x": x + 5, "bottom_right_y": 930}}

    pages = [{"page_number": n, "dimensions": {"width": 1000, "height": 1000}} for n in range(1, 6)]
    titles = [{"page_number": n, "value": c, "field_type": "drawing_sheet_code", "status": "verified"}
              for n, c in ((1, "N57"), (2, "N60"))]
    blocks = [box(1, 945, "N57"), box(2, 965, "N60"), box(3, 955, "N56"), box(4, 600, "N68"),
              box(5, 947, "N76"), box(5, 955, "N76B")]
    result = source_drawing_indices_by_page({"pages": pages, "page_title_fields": titles,
                                             "evidence": {"text_blocks": blocks}})
    assert result == {1: "N57", 2: "N60", 3: "N56"}


def test_focused_same_sheet_review_requires_a_signal_and_a_split():
    from agents.detection_ordinary_membership import focused_page_questions

    views = {"a": (1, "plan"), "b": (1, "elevation"), "c": (1, "elevation")}
    ids = {k:k for k in views}
    queue = {frozenset(p) for p in (("a","b"), ("a","c"), ("b","c"))}
    audit = {"dimension_graph_audit":{"dimension_similarity_candidates":[]}}
    groups = [["a","b"], ["c"]]
    assert not focused_page_questions(audit, views, ids, queue, groups)
    audit["cross_sheet_review"] = {"printed_item_marks":{"1":[{"mark":"M9"}]}}
    assert list(focused_page_questions(audit, views, ids, queue, groups)[1]) == [("a","c")]


def test_identity_partner_uses_explicit_designer_credit_and_preserves_brand_case():
    result = unknown_document_identity()
    result["author"] = dict(value="masha McKay", source_page=1, source_corner="bottom_right", source_label="Designer")
    def partner():
        return validate_document_identity(result, allowed_pages={1}, allowed_corners={"bottom_right"})["design_partner"]
    assert partner()["value"] == "Masha McKay"
    result["author"]["source_label"] = "Drawn by"
    assert partner()["value"] == "unknown"
    result["design_partner"] = {**result["author"], "value":"ROOMS design studio", "source_label":"Design studio"}
    assert partner()["value"] == "ROOMS Design Studio"


def test_invalid_reference_only_invalidates_its_own_pair():
    from agents.detection_membership_wire import isolate_invalid_pair_references
    allowed = {("same_page_witnesses", None, "source_fact_ids", None): {"A", "B"}}
    good = {"view_ids": ["a", "b"], "verdict": "same", "source_fact_ids": ["A", "B"]}
    bad = {"view_ids": ["a", "c"], "verdict": "same", "source_fact_ids": ["A", "invented"]}
    payload = {"same_page_witnesses": [good.copy(), bad.copy()]}
    assert isolate_invalid_pair_references(payload, allowed) == [1]
    assert payload["same_page_witnesses"][0] == good
    assert payload["same_page_witnesses"][1]["verdict"] == "unresolved"
    assert payload["same_page_witnesses"][1]["source_fact_ids"] == []


def test_naming_retry_prices_each_short_request_separately(monkeypatch):
    import config
    from use_cases.rfq_processing import _runtime_event
    monkeypatch.setattr(config, "get_optional_secret", lambda *args: None)
    attempts = [{"input_tokens": 60772, "output_tokens": n} for n in (4096, 4516)]
    event = _runtime_event(agent_name="naming", operation="naming", company_id="test", run_id="run",
        file_name="f", model=config.CLAUDE_HAIKU_MODEL, prompt_version="test", started_at="",
        finished_at="", duration_seconds=1, raw_usage={"input_tokens":121544, "output_tokens":8612,
                                                       "provider_attempts":attempts})
    assert event["total_cost_usd"] == "0.016460"


def test_primary_foreign_citation_quarantines_only_the_tainted_assertion():
    from agents.detection_membership_wire import isolate_invalid_hypothesis_evidence
    key = ("object_hypotheses", None, "evidence", None, "source_fact_ids", None)
    allowed = {key: {"registry_view:A", "registry_view:B", "SF1"}}
    valid = {"source_fact_ids":["registry_view:A", "registry_view:B"]}
    bad = {"source_fact_ids":["SF1", "foreign"]}
    independent = {"group_ids":["D","E"], "evidence":[{"source_fact_ids":["SF1"]}]}
    result = {"object_hypotheses":[{"group_ids":["A","B","C"],"evidence":[valid,bad]},
                                   {"group_ids":["B","C"],"evidence":[bad]}, independent]}
    audit = isolate_invalid_hypothesis_evidence(result, allowed)
    validate_compact_membership_references(result, allowed)
    assert result["object_hypotheses"] == [{"group_ids":["A","B"],"evidence":[valid]},independent]
    assert [row["retained_assertions"] for row in audit] == [1,0]
    assert audit[0]["issues"] == [{"evidence_index":1,"invalid_ids":["foreign"]}]
    assert isolate_invalid_hypothesis_evidence(result, allowed) == []
