"""The document index enriches Membership without creating products or new islands."""

from copy import deepcopy
import json

import pymupdf

from agents.membership_context import build_document_context, format_document_context, _label, _sheet_marks


def _pdf(labels):
    with pymupdf.open() as doc:
        for _ in labels:
            doc.new_page()
        doc.set_metadata({"title": "Private title", "author": "designer@studio.test",
                          "creator": "Claude", "producer": "Gemini"})
        doc.set_xml_metadata('<x:xmpmeta xmlns:x="adobe:ns:meta/" xmlns:t="urn:test">'
                             '<t:CreatorTool>App name</t:CreatorTool></x:xmpmeta>')
        doc.set_page_labels([{"startpage": i, "prefix": value} for i, value in enumerate(labels)])
        return doc.tobytes()


def _view(p, kind, role="Document Context", refs=()):
    return {"p": p, "t": kind, "role": role, "bbox": [0, 0, 100, 100], "vector_indices": refs}


def test_pages_without_product_views_and_first_class_context_keep_existing_ids_and_roles():
    content = _pdf(["Cover", "Index", "Plan", "Drawing", "Blank"])
    items = {
        "sheet-1-view-1": _view(1, "text_notes", "Supporting Evidence"),
        "sheet-2-view-1": _view(2, "sheet_index"),
        "sheet-3-view-1": _view(3, "floor_plan"),
        "sheet-4-view-1": _view(4, "architectural_plan"),
        "sheet-4-view-2": _view(4, "top_view", "Product View"),
        "sheet-4-view-3": _view(4, "specification_table", "Supporting Evidence"),
    }
    before = deepcopy(items)
    context = build_document_context(content=content, page_numbers=[5, 3, 4, 1, 2], islands=items,
                                     readings=[], lines=[], overviews={4})
    assert items == before
    assert [p["page"] for p in context["pages"]] == [1, 2, 3, 4, 5]
    assert context["pages"][0]["types"] == {"text_notes": 1}
    assert context["pages"][3]["roles"] == {"Product View": 1, "Supporting Evidence": 1, "Document Context": 1}
    assert context["pages"][4]["islands"] == []
    assert context["metadata"]["pdf_info"]["creator"] == "Claude"
    assert context["metadata"]["xmp"]["CreatorTool"] == ["App name"]
    assert context["provenance"]["source"] == {"origin": "unknown", "c2pa": "absent"}
    wire = format_document_context(context)
    for secret in ("Private title", "designer@", "Claude", "Gemini", "App name"):
        assert secret not in wire
    data = json.loads(wire.splitlines()[-1])
    assert data["role_counts"] == {"Product View": 1, "Supporting Evidence": 2, "Document Context": 3}
    assert data["type_counts"] == {v["t"]: 1 for v in items.values()}
    pages = data["pages"]
    assert [p["context"] for p in pages] == [
        ["sheet-1-view-1"], ["sheet-2-view-1"], ["sheet-3-view-1"],
        ["sheet-4-view-1", "sheet-4-view-3"], [],
    ]
    assert [p["p"] for p in pages if p["overview"]] == [4]


def test_layout_and_ocr_differences_are_evidence_only_same_page_marks_and_same_type_comparisons():
    labels = ["Job-A1", "Job-A2", "Job-A3"]
    items = {
        "sheet-1-view-1": _view(1, "title_block", refs=[0, 1]),
        "sheet-1-view-2": _view(1, "title_block"),
        "sheet-2-view-1": _view(2, "title_block", refs=[2, 99]),
        "sheet-3-view-1": _view(3, "legend", refs=[3]),
    }
    facts = [
        {"text": value, "island_ids": [uid], "page_number": p}
        for uid, p, value in [
            ("sheet-1-view-1", 1, "A1"), ("sheet-1-view-1", 1, "shared"),
            ("sheet-2-view-1", 2, "shared"), ("sheet-2-view-1", 1, "A2"),
            ("sheet-3-view-1", 3, "A3"),
        ]
    ]
    lines = [dict(page_number=p, start=dict(x=0, y=y), end=dict(x=100, y=y), orientation="horizontal")
             for p, y in [(1, 20), (3, 85), (2, 20), (3, 85)]]
    context = build_document_context(content=_pdf(labels), page_numbers=range(1, 4), islands=items,
                                     readings=facts, lines=lines, overviews=set())
    a, b, c = context["pages"]
    assert a["stamp_match"] == {"text": "A1", "islands": ["sheet-1-view-1"]}
    assert "stamp_match" not in b and "stamp_match" not in c
    assert "sheet-3-view-1" not in context["templates"]
    assert context["templates"]["sheet-1-view-1"] == {
        "layout_similarity": 1, "page_only_literals": 1, "shared_literals": 1}
    assert "layout_similarity" not in context["templates"]["sheet-1-view-2"]
    assert context["templates"]["sheet-2-view-1"]["page_only_literals"] == 0
    assert a["context"] == ["sheet-1-view-1", "sheet-1-view-2"]


def test_page_label_decoding_and_input_isolation():
    title = "ヘブライ 07"
    encoded = "<FEFF" + title.encode("utf-16-be").hex() + "0000>"
    assert _label(encoded) == title
    assert _label("ABC\\000") == "ABC"
    assert _sheet_marks({1: "[1] job-N26", 2: "[2] job-N27"}) == {1: "N26", 2: "N27"}
    assert _sheet_marks({1: "N26", 2: "N27"}) == {1: "N26", 2: "N27"}
    context = build_document_context(content=b"invalid", page_numbers=[1], islands={}, readings=[],
                                     lines=[], overviews=set())
    assert context["provenance"]["source"]["origin"] == "unknown"
    for unsafe in ("SF0001", "private/path", "user@example.org"):
        context["pages"][0]["stamp_match"] = {"text": unsafe}
        assert unsafe not in format_document_context(context)
