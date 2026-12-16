from concurrent.futures import Future
from types import SimpleNamespace

import pytest

from agents import ocr_comparison as oc
from agents.detection_coordinate_ocr import CoordinateOCR
from agents.detection_local_context import ownership_lines
from agents.detection_membership_coverage import supplement
from agents.schemas.detection_registry_schema import compile_detection_v5_merge_edges


def fact(text, *refs, kind="matching_topology"):
    return dict(evidence_type=kind, observation=text, source_fact_ids=list(refs))


def group(ids, *facts):
    return dict(group_ids=list(ids), hypothesis_reason="Shared opening profile", evidence=list(facts))


def test_confirmed_group_preserves_root_and_only_new_evidence():
    base = fact("Opening", "A", "B", "C", "SF1")
    original = dict(object_hypotheses=[group("ABC", base)])
    pair = fact("L-shaped returns", "A", "B", "SF2")
    repeat = fact("Same opening", "B", "A", "SF1")
    answer = dict(object_hypotheses=[group("BAC", repeat, pair, pair)])
    result = supplement(original, answer, {"A"}, set("ABC"), [("A", "B")])
    assert result["object_hypotheses"] == [group("ABC", base, pair)]
    assert original["object_hypotheses"] == [group("ABC", base)]
    # Partial overlap still goes to the normal overlap validator.
    answer["object_hypotheses"] = [group("AB", pair)]
    assert len(supplement(original, answer, {"A"}, set("ABC"), [("A", "B")])["object_hypotheses"]) == 2


def test_conflicting_repeat_does_not_reinforce():
    base = group("AB", fact("Return", "A", "B"))
    updated = group("AB", fact("Recess", "A", "B", "SF8"))
    result = supplement(dict(object_hypotheses=[base]), dict(object_hypotheses=[updated],
                        uncertain_view_ids=["B"]), {"B"}, set("AB"), [("A", "B")])
    assert result["object_hypotheses"] == [base]
    assert result["uncertain_view_ids"] == ["B"]


def edge(value, refs=(), **options):
    pair = dict(group_id_a="A", group_id_b="B")
    facts = [dict(**pair, strength="standard", **fact(str(i), "A", "B", source))
             for i, source in enumerate(["SF0", *refs])]
    return compile_detection_v5_merge_edges(
        [dict(**pair, dimension_similarity_score=value)], facts, allow_batch_confirmation=False,
        coverage_confirmations={(("A", "B"), "matching_topology", str(i+1)) for i in range(len(refs))},
        **options)[0][0]


@pytest.mark.parametrize("value,accepted", [(64.999, False), (65, True), (66.156, True)])
def test_95_boundary(value, accepted):
    assert (edge(value)["relationship"] == "same_object_view") == accepted
    assert edge(value, allow_runtime_merges=False)["relationship"] != "same_object_view"
    assert edge(value, merge_blocked_pairs={("A", "B"): "blocked"})["relationship"] != "same_object_view"


def test_repeat_retains_sources_without_changing_score_or_overriding_identity():
    for sources in (["SF0"], ["SF1"], ["SF1", "SF2"]):
        repeated = edge(60, sources)
        assert repeated["edge_score"] == 90
        assert repeated["relationship"] != "same_object_view"
        assert len(repeated["evidence_facts"]) == 1 + len(sources)
    edges, _ = compile_detection_v5_merge_edges(
        [dict(group_id_a="A", group_id_b="B", dimension_similarity_score=100,
              evidence_facts=[dict(evidence_type="dimension_transform")])], [],
        allow_batch_confirmation=False)
    assert edges[0]["relationship"] != "same_object_view"


def test_ownership_preserves_captions_references_and_specifications():
    text = '\n'.join([
        'V7-001|P1|K=plan|D=shelf|SRC=registry_view:V7-001;SF1="720";SF2="N35";SF3="888"',
        'SHEET ANNOTATIONS (context and ownership only):',
        'n1 P1 (0,0,2,2)', '  SF4="1000"', '  SF5=@SF3',
        'n2 P2 (0,0,2,2)', '  SF6="lacquer"', '  SF7="18"',
        'PAGE OCR (literal readings inside and outside Views):',
        'P1 literal:dimension SF8="920" SF9=@SF10',
        'P2 text SF10="800" SF11="монтаж" SF12="unrelated"'])
    out = '\n'.join(ownership_lines(text, {1}, {}))
    for n in [2, 3, 4, 5, 6, 7, 9, 10, 11]:
        assert f"SF{n}=" in out
    for n in [1, 8, 12]:
        assert f"SF{n}=" not in out


def test_single_record_format_keeps_whole_notes_and_transitive_sources():
    from agents.detection_local_context import local_lines
    text = '\n'.join([
        'SHEET ANNOTATIONS (context and ownership only):',
        'note P2 (1,2,3,4)', '  [SF1] "plywood"', '  [SF2] "18"',
        'PAGE OCR (literal readings inside and outside Views):',
        'P1 [SF3] text same text as [SF4]', 'P2 [SF4] text same text as [SF5]',
        'P3 [SF5] text "studio"', 'P1 [SF6] literal:dimension "700"',
        'P2 [SF7] text "800"', 'P2 [SF8] text "900"', 'P2: 9 [SF8 SF2]',
        'V7-003 image=img-0.jpeg (context only; text position unknown) [SF9] literal:text "монтаж"',
        'P3 [SF10] unknown "label"', 'P2 [SF11] text "editor name"'])
    local = '\n'.join(local_lines(text, {1}, {"V7-003": (3, "plan")}))
    owned = '\n'.join(ownership_lines(text, {1}, {"V7-003": (3, "plan")}))
    for key in (1, 2, 3, 4, 5, 8, 9, 10):
        assert f"[SF{key}]" in local and f"[SF{key}]" in owned
    assert '[SF6]' in local and '[SF6]' not in owned
    for row in (local, owned):
        assert '[SF7]' not in row and '[SF11]' not in row


def test_no_coordinate_wait_and_late_label_is_retained(monkeypatch):
    monkeypatch.setattr(oc, "get_secret", lambda *_: "fake")
    comparison = oc.OCRComparison.for_document(b"", "test", "file.pdf", 1, None)
    job, future = CoordinateOCR(), Future()
    job.available = job.enabled = True
    job.pending = {future: 1}
    labels, audit = comparison.defer_coordinates(job, [dict(page_number=1, dimensions=dict(width=20, height=20))])
    package = dict(evidence=dict(numeric_labels=labels), coordinate_ocr=audit)
    comparison.refresh_coordinates(package)
    assert not future.cancelled() and not package["evidence"]["numeric_labels"]
    future.set_result(((10, 10), [dict(text="110", bbox=dict(top_left_x=1, top_left_y=1, bottom_right_x=4, bottom_right_y=5))]))
    comparison.refresh_coordinates(package, final=True)
    assert package["evidence"]["numeric_labels"][0]["bbox"]["bottom_right_x"] == 8
    assert package["coordinate_ocr"]["reread_pages_ready"] == []
    assert comparison.coordinates is None


def test_page_result_includes_storage_and_ledger_receipts(monkeypatch):
    from io import BytesIO
    from PIL import Image

    data = BytesIO()
    Image.new("RGB", (16, 16)).save(data, "PNG")
    events = []
    monkeypatch.setattr(oc, "get_secret", lambda *_: "fake")
    monkeypatch.setattr(oc, "persist_estimation_original", lambda **kw: SimpleNamespace(storage_ref="saved"))
    monkeypatch.setattr(oc.vision, "read_image", lambda *_: {})
    monkeypatch.setattr(oc, "insert_agent_usage_event", lambda _, event: events.append(event))
    comparison = oc.OCRComparison.for_document(b"", "test", "file.pdf", 1, None)
    comparison.submit_page(1, data.getvalue())
    meta, _ = comparison.inputs[1][1].result(timeout=5)
    assert meta["response_ref"] == "saved"
    assert meta["storage_seconds"] >= 0 and meta["ledger_seconds"] >= 0
    assert [e["operation"] for e in events] == ["ocr_comparison_page_google"]
    comparison.finish({}, []).result(timeout=5)
    assert events[-1]["operation"] == "ocr_comparison_manifest"


def test_coverage_is_measured_before_page_ocr(monkeypatch):
    from agents import ocr_rendering as render

    order = []
    original = render.measure_rendered_page_visual_coverage

    def measure(page):
        order.append("coverage")
        return original(page)

    def read(**kwargs):
        order.append("ocr")
        return dict(model="mistral-ocr-4-1", pages=[dict(page_number=1, source_page_index=0,
                    markdown="", blocks=[], images=[])], raw_response={})

    monkeypatch.setattr(render, "measure_rendered_page_visual_coverage", measure)
    monkeypatch.setenv("DETECTION_COORDINATE_OCR_ENABLED", "0")
    package = render.run_mistral_document_evidence_ocr(
        file_name="test.pdf", file_bytes=b"test", page_ocr=read,
        page_streamer=lambda *args, **kw: [(0, b"test")])
    assert order == ["coverage", "ocr"]
    timing = package["rendering"]["page_timings"][1]
    assert timing["submitted_at_seconds"] >= timing["delivered_at_seconds"]
    assert timing["coverage_seconds"] >= 0
