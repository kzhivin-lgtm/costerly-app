"""Private PDF paths, primary OCR reuse and corrected-sheet handoff. No providers."""

import json
from types import SimpleNamespace

import pymupdf
import pytest

from agents import anthropic_adapter as adapter
from agents.detection_dimension_chains import native_dimension_span_reader
from agents.detection_page_fusion import rectangle
from agents.membership_ocr import refresh_stamp_pages
from agents.ocr_comparison import OCRComparison
from agents.ocr_rendering import run_mistral_document_evidence_ocr


def observation(text, x=1, page=1, source="native_pdf_text"):
    return {
        "text": text,
        "page_number": page,
        "source": source,
        "bbox": rectangle((x, 1, x + 12, 12)),
    }


def test_primary_slots_and_previously_paired_replay():
    rejected = dict(observation("41"), reading_id="drop")
    first = observation("18")
    selection = {"discarded": [{"observation": rejected}]}
    evidence = {
        "text_blocks": [rejected, first],
        "page_comparison": [{"page_number": 1, "selection": selection}],
    }
    inventory = adapter._primary_page_inventory(evidence)
    assert [r["fact_id"] for r in inventory.primary] == ["SF00002"]
    evidence["paired_ocr"] = {
        "readings": [
            rejected,
            first,
            observation("41", 61),
            observation("41", source="mistral_ocr"),
            observation("18", 51),
            observation("18", source="google_page"),
        ]
    }
    final = inventory.complete(evidence)
    assert [r["fact_id"] for r in final] == ["SF00002", "SF00003", "SF00005", "SF00006"]
    assert inventory.complete(evidence) == final
    pkg = {"evidence": evidence}
    assert adapter.build_detection_page_evidence_inventory(pkg) == final
    assert len(inventory.primary) == 1


@pytest.mark.parametrize("recovered", [True, False])
def test_pairing_reissues_primary_only_after_a_source_change(recovered):
    base = observation("18")
    evidence = {"text_blocks": [base], "page_comparison": [{"page_number": 1}]}
    inventory = adapter._primary_page_inventory(evidence)
    pkg = {"evidence": evidence}

    def finish(pages, data, delivery, views, rows, **kwargs):
        if recovered:
            base["bbox"] = observation("18", 61)["bbox"]
            data["reread_decisions"] = [
                {
                    "page_number": 1,
                    "recovered_box": base["bbox"],
                    "region": {},
                    "accepted": [],
                    "observations": [],
                }
            ]
        rows.extend([dict(base, source="google_crop"), observation("23", 90)])

    comparison = SimpleNamespace(
        fusion=None, primary_rows=[], prepare_primary=lambda _: None, _finish=finish
    )
    refresh = OCRComparison.enrich(comparison, pkg, [], inventory.primary)
    assert (refresh is not None) is recovered
    assert comparison.fusion["corroboration"] == {"SF00001": ["google_crop"]}
    final = (refresh or inventory).complete(evidence)
    assert [r["text"] for r in final] == ["18", "23"]
    assert final[0]["bbox"] == base["bbox"]
    assert OCRComparison.enrich(comparison, pkg, [], inventory.primary) is None
    assert adapter.build_detection_page_evidence_inventory(pkg) == final


def test_stamp_refresh_keeps_interleaved_order_and_skips_unaffected_sheets(monkeypatch):
    from agents import detection_view_text as text

    groups = [
        {"page_number": i, "group_id": f"g{i}", "representation_kind": "title_block"}
        for i in (1, 2, 3)
    ]
    facts = [
        dict(observation("18", page=p), fact_id=str(i))
        for i, p in enumerate((3, 2, 1, 2, 3))
    ]
    rows = [dict(r, prior=True) for r in facts]
    evidence = {
        "island_inventory": {g["group_id"]: {"p": g["page_number"]} for g in groups}
    }
    marks = {"g1": ["18"]}
    notes = [{"page_number": 2, "annotation_id": "g2"}]

    def annotations(subgroups, local):
        assert [g["page_number"] for g in subgroups] == [1, 3]
        assert [r["fact_id"] for r in local] == ["0", "2", "4"]
        return [{"page_number": p, "annotation_id": f"g{p}"} for p in (1, 3)]

    monkeypatch.setattr(text, "annotation_regions", annotations)
    monkeypatch.setattr(
        text,
        "classify_page_readings",
        lambda groups, notes, facts: [dict(r) for r in facts],
    )

    def prepare(local, groups, data, item_marks):
        assert item_marks is marks
        assert set(data["island_inventory"]) == {"g1", "g3"}

    monkeypatch.setattr("agents.membership_ocr.prepare_island_ocr", prepare)
    out, new_notes = refresh_stamp_pages(
        rows, notes, marks, {"g3", "g1"}, groups, facts, evidence
    )
    assert [r["fact_id"] for r in out] == [r["fact_id"] for r in facts]
    assert [i for i, r in enumerate(out) if r is rows[i]] == [1, 3]
    assert [n["page_number"] for n in new_notes] == [1, 2, 3]


def test_private_packets_cross_the_renderer_and_fall_back_per_sheet(monkeypatch):
    with pymupdf.open() as doc:
        for angle in (0, 90, 180, 270):
            page = doc.new_page(width=180, height=240)
            page.draw_line((20, 80), (140, 80))
            for x in (20, 70, 140):
                page.draw_line((x - 1, 79), (x + 1, 81))
            page.draw_line((20, 110), (140, 110))
            for x in (20, 140):
                page.draw_circle((x, 110), 1.1, fill=(0, 0, 0))
            page.set_rotation(angle)
        pdf = doc.tobytes()
    baseline = native_dimension_span_reader(pdf)
    expected = {i: baseline(i) for i in range(1, 5)}
    assert all(len(g.spans) == 2 for g in expected.values())
    packets, marks = {}, {}

    def page_ocr(**kwargs):
        return {
            "model": "offline",
            "pages": [{"page_number": 1, "blocks": [], "images": []}],
            "raw_response": {},
        }

    package = run_mistral_document_evidence_ocr(
        file_name="geometry.pdf",
        file_bytes=pdf,
        renderer=lambda data, dpi: [b"page"] * 4,
        page_ocr=page_ocr,
        vector_pages=marks,
        dimension_pages=packets,
    )
    assert set(packets) == set(marks) == set(expected)
    assert "dimension_paths" not in json.dumps(package)
    packets.pop(2)
    packets[3] = (*packets[3][:-1], b"truncated")
    read = native_dimension_span_reader(pdf, packets=packets)
    original = pymupdf.Page.get_cdrawings
    fallback = []

    def count(page, *args, **kwargs):
        fallback.append(page.number + 1)
        return original(page, *args, **kwargs)

    monkeypatch.setattr(pymupdf.Page, "get_cdrawings", count)
    for i, result in expected.items():
        assert read(i) == result and read(i) is read(i)
    assert not packets and fallback == [2, 3]
    assert native_dimension_span_reader(pdf, packets={1: None})(1) is None
    assert fallback == [2, 3]
