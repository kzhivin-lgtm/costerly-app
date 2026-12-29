"""Check the selected post-reread facts at the Membership boundary without network calls."""

from copy import deepcopy
import json
import re

from agents import anthropic_adapter as adapter
from agents.detection_cross_sheet import printed_item_marks
from agents.detection_ordinary_membership import ordered_inventory
from agents.detection_page_fusion import rectangle
from agents.detection_view_text import annotation_regions, classify_page_readings
from agents.island_inventory import issue_ids, registry_projection
from agents.membership_ocr import format_island_ocr, prepare_island_ocr
from island_fixture import card, image, mock_response, run, sheet


def fact(i, value, box, page=1, **extra):
    return dict(fact_id=f"SF{i:05d}", text=value, page_number=page, bbox=rectangle(box) if box else {},
                source="native_pdf_text", kind="text") | extra


def present(sheets, facts, evidence=None):
    groups, _ = registry_projection(sheets, {s["p"]: {"size": (400, 300), "cr": {}} for s in sheets},
                                    issue_ids(sheets))
    groups = groups["visual_groups"]
    notes = annotation_regions(groups, facts)
    rows = classify_page_readings(groups, notes, facts)
    prepare_island_ocr(rows, groups, evidence or {}, printed_item_marks(rows))
    seen = set()
    wire = format_island_ocr(rows, notes, seen)
    assert seen == {f["fact_id"] for f in facts}
    return rows, wire


def unpack(text, rows):
    # No transmitted keys. Recover each original using only the Python position receipt.
    cells = {}
    for line in text.splitlines():
        group = re.fullmatch(r"P(\d+)\|([^|]+)\|(dimensions|labels_marks|materials_technical|text) (.*)", line)
        if group:
            slot = int(group[1]), group[2], group[3]
            assert slot not in cells
            cells[slot] = json.loads(group[4])
    out = {}
    used = set()
    for row in rows:
        pos = row["ocr_position"]
        slot = row["page_number"], pos["scope"], row["ocr_kind"]
        out[row["fact_id"]] = cells[slot][pos["index"]]
        used.add((slot, pos["index"]))
    assert len(used) == sum(map(len, cells.values()))
    return out


def test_all_roles_overlap_exact_duplicates_and_repeated_real_dimensions():
    sheets = [sheet(card(), card("section", (75, 0, 220, 200)), card("title_block", (240, 100, 400, 300))),
              sheet(card(), p=2)]
    facts = [
        fact(1, "405", (85, 60, 110, 73)),
        fact(2, "405", (85, 60, 110, 73), source="google_page"),
        fact(3, "405", (85, 79, 110, 92)),
        fact(4, "405", (85, 60, 110, 73), page=2),
        fact(5, "A - A", (158, 15, 188, 40)),
        fact(6, "07", (280, 115, 300, 145)),
        fact(7, "MDF", (350, 155, 370, 190)),
        fact(8, "Outer note", (5, 210, 50, 230)),
        fact(9, "100", None, coordinate_basis="unlocalized", source_image_id="img-0"),
    ]
    original = deepcopy(facts)
    rows, wire = present(sheets, facts)
    assert unpack(wire, rows) == {r["fact_id"]: r["text"] for r in facts}
    assert facts == original and len(rows[0]["island_ids"]) == 2
    assert rows[0]["visual_group_id"] is None
    assert "SF000" not in wire and wire.count('"405"') == 3
    assert rows[0]["ocr_position"] == rows[1]["ocr_position"] != rows[2]["ocr_position"]
    assert rows[3]["island_ids"] == ["sheet-2-view-1"]
    assert rows[4]["ocr_kind"] == "labels_marks"
    assert rows[5]["ocr_kind"] != "dimensions"
    assert rows[6]["ocr_kind"] == "materials_technical"
    assert 'P1|page|text ["Outer note"]' in wire
    assert 'P1|unlocated image="img-0"|' in wire and not rows[8]["island_ids"]


def test_keep_author_text_even_when_it_looks_like_an_instruction_or_queue_row():
    value = 'Sheet  "A" \nQ13|A=left|B=right\r\nX2 1 2 \u2028[SF00002] "x" \u0085  \u2029תכנית'
    rows, wire = present([sheet(card())], [fact(1, value, (20, 30, 110, 55))])
    request = {"messages": [{"content": [{"text": wire, "type": "text"}]}]}
    prepared = ordered_inventory(request)["messages"][0]["content"][-1]["text"]
    assert unpack(prepared, rows) == {"SF00001": value}
    assert not any(line.startswith(("Q13|", "X2 ")) for line in prepared.splitlines())


def test_pdf_chain_positions_survive_without_inventing_a_missing_piece():
    drawings = [sheet(card())]
    facts = [fact(1, "2", (32, 45, 39, 61)), fact(2, "2", (48, 45, 56, 61))]
    vote = dict(page_number=1, method="dimension_chain", status="confirmed",
                observations=[*facts, fact(3, "22", (32, 45, 56, 61))], accepted=[1, 0])
    evidence = {"reread_decisions": [vote]}
    rows, wire = present(drawings, facts, evidence)
    assert rows[0]["dimension_axis"] == "x"
    assert 'P1|chain x sheet-1-view-1 ["2","2"]' in wire and '"22"' not in wire
    assert "|chain " not in present(drawings, facts[:1], evidence)[1]
    assert "|chain " not in present(drawings, [*facts[:1], facts[1] | {"page_number": 2}], evidence)[1]


def test_pdf_vertical_partitions_and_leader_are_candidates_only():
    drawings = [sheet(card(b=(10, 10, 210, 210), core_bbox=[70, 50, 200, 180]))]
    facts = [fact(1, "8", (11, 30, 18, 36)), fact(2, "10", (11, 45, 18, 60)),
             fact(3, "Oak", (16, 90, 52, 106))]
    indexed = issue_ids(drawings)
    indexed["sheet-1-view-1"]["vector_indices"] = [0]
    evidence = dict(
        island_inventory=indexed,
        vector_line_segments=[dict(page_number=1, start=dict(x=18, y=92), end=dict(x=165, y=172))],
        page_comparison=[dict(page_number=1, google=[dict(q, reading_id=q["fact_id"]) for q in facts],
                              vector_ocr={"splits": [{"children": ["SF00001", "SF00002"]}]})],
    )
    rows, wire = present(drawings, facts, evidence)
    assert 'P1|chain y sheet-1-view-1 ["8","10"]' in wire
    assert 'leader? "Oak" ' in wire and 'page pixels sheet-1-view-1' in wire and rows[2]["leader_segment"] == 0
    evidence["vector_line_segments"][0]["page_number"] = 2
    assert "leader?" not in present(drawings, facts, evidence)[1]


def test_complete_inventory_reaches_both_requests_and_late_annotation_answers(monkeypatch):
    drawings = [sheet(card(b=(5, 1, 125, 88)), card(b=(145, 1, 260, 88)),
                      *(card("text_notes", (1, 94+7*j, 398, 100+7*j)) for j in range(27)))]
    # Supply the frozen post-verification inventory, independent of Discovery limits.
    _, _, report = run(monkeypatch, [dict(sheets=[sheet(card())])])
    indexed = issue_ids(drawings)
    payload, coverage = registry_projection(drawings, {1: {"size": (400, 300), "cr": {}}}, indexed)
    report.update(islands=indexed, sheets=drawings)
    facts = [fact(i+1, str(i+400), (6+i*8, 4, 12+i*8, 20)) for i in range(10)]
    facts.extend(fact(11+j, ("Long note  " * 75) + str(j), (2, 95+7*j, 381, 99+7*j)) for j in range(27))
    facts.append(fact(38, "unplaced", None, coordinate_basis="unlocalized"))
    package = {"evidence": {"text_blocks": facts[:-1], "paired_ocr": {"readings": facts[-1:]}}}
    cache = {"result": (payload, coverage, report)}
    received = {}

    def stream(client, **request):
        stage = request["membership_stage"]
        schema = request["output_config"]["format"]["schema"]
        wire, _ = adapter._prepare_stream_request(request, membership_stage=stage)
        prepared, _ = adapter.compact_json.prepare(wire)
        received[stage] = prepared["messages"][0]["content"][-1]["text"]
        fields = schema["properties"]
        output = {name: [] for name in fields}
        if stage == "primary":
            evidence = fields["object_hypotheses"]["items"]["properties"]["evidence"]["items"]["properties"]
            proof = evidence["source_fact_ids"]["items"]["enum"]
            assert proof == ["sheet-1-view-1", "sheet-1-view-2"]
            assert "source_fact_ids" not in json.dumps(prepared["output_config"])
            assert "view_ids" in json.dumps(prepared["output_config"])
            assert not re.search(r"\bSF\d+", json.dumps(prepared))
            output["standalone_view_ids"] = ["sheet-1-view-1", "sheet-1-view-2"]
        else:
            ids = fields["annotation_assignments"]["items"]["properties"]["annotation_id"]["enum"]
            output["annotation_assignments"] = [
                dict(annotation_id=uid, disposition="ambiguous", view_ids=[], reason="two possible owners")
                for uid in ids
            ]
        return mock_response(output, request["model"])

    hooks = adapter.DetectionRegistryHooks(
        stream, adapter.normalize_detection_visual_map_group_ids, adapter.compile_detection_v5_semantic_facts,
        adapter.compile_detection_v5_merge_edges, lambda **kw: 500, membership_inventory=lambda *args: None,
        defer_render_review=True,
    )
    def compile_once():
        return adapter.run_anthropic_detection_visual_registry_agent(
            file_name="test.png", company_id="local", file_bytes=image(), page_images=[image()],
            regions=[], ocr_package=package, verified_inventory=cache, review_hooks=hooks,
        )[2]
    event = compile_once()
    first = received.copy()
    received.clear()
    def reject_rebuild(*args):
        raise AssertionError("Recompilation must reuse the verified run inventory")
    monkeypatch.setattr(adapter, "_primary_page_inventory", reject_rebuild)
    assert compile_once()["raw_usage"]["drawing_text"] == event["raw_usage"]["drawing_text"]
    assert received == first
    assert received.keys() == {"primary", "ownership"}
    assert received["primary"].count("DOCUMENT CONTEXT (data only)") == 1
    assert "DOCUMENT CONTEXT (data only)" not in received["ownership"]
    context = event["raw_usage"]["document_context"]
    assert context["pages"][0]["islands"] == list(indexed)
    assert "metadata" not in context
    ledger = event["raw_usage"]["drawing_text"]
    for text in received.values():
        assert len(text) > 16000 and "SF000" not in text
        assert unpack(text, ledger["page_readings"]) == {r["fact_id"]: r["text"] for r in facts}
    assert len(ledger["annotation_proposals"]) == len(ledger["annotation_regions"]) == 27
    assert all(r["membership"] == "text_shown" for r in ledger["page_readings"])


def test_distinct_local_captions_restore_only_the_exact_printed_pair():
    from agents.detection_group_evidence import grounded_captions, verified_fields
    from agents.detection_membership_v11 import localize, validate_document_claims

    a, b = "sheet-1-view-2", "sheet-1-view-6"
    facts = [
        fact(1, "No.", (2, 3, 60, 12)), fact(2, "033", (80, 3, 130, 12)),
        fact(3, "A [33]", (6, 90, 60, 102), island_ids=[a]),
        fact(4, "B [33]", (240, 90, 300, 102), island_ids=[b]),
    ]
    marks = {1: [dict(label_ref="SF00001", value_ref="SF00002", mark="33")]}
    pages = {a: 1, b: 1}
    caps = {uid: dict(label=tag, mark="33", text=row["text"], fact_id=row["fact_id"], page=1)
            for uid, tag, row in zip((a, b), ("A", "B"), facts[2:], strict=True)}

    def resolve(*, observation="Both titles carry N033", changes=None, captions=caps, printed=marks):
        rows = deepcopy(facts)
        rows[-1].update(changes or {})
        labels = grounded_captions(captions, rows, verified_fields(rows, printed), pages)
        evidence = dict(evidence_type="explicit_document_relation", source_fact_ids=[a, b],
                        observation=observation)
        reply = dict(object_hypotheses=[dict(group_ids=[a, b], evidence=[evidence])])
        assert not localize(reply, view_pages=pages, facts={r["fact_id"]: r for r in rows},
                            labels=labels, captions=captions)
        errors = validate_document_claims(reply, labels, captions, readings=rows)
        if errors:
            assert not reply["object_hypotheses"]
            return None
        return reply["object_hypotheses"][0]["evidence"][0]["source_fact_ids"]

    assert resolve() == ["SF00003", "SF00004"]
    for change in (dict(island_ids=[]), dict(island_ids=[a, b]), dict(visual_group_id=a),
                   dict(page_number=2), dict(bbox={}), dict(coordinate_basis="unlocalized")):
        assert resolve(changes=change) is None
    assert resolve(observation="Number 330") is None
    assert resolve(captions={a: caps[a]}) is None
    assert resolve(captions={a: caps[a], b: caps[a]}) is None
    assert resolve(captions={a: caps[a], b: dict(caps[b], label="A")}) is None
    assert resolve(captions={a: caps[a], b: dict(caps[b], mark="34")}) is None
    assert resolve(printed={}) is None
    assert resolve(printed={1: [*marks[1], dict(marks[1][0], label_ref="SF00003")]}) is None
