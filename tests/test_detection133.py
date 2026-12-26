"""Detection 13.3. Network-free boundary, transcript and geometry controls."""

import json
from copy import deepcopy
from io import BytesIO

import pytest
from island_fixture import card, image, run, sheet
from PIL import Image, ImageDraw

from agents import anthropic_adapter as aa
from agents.detection_page_fusion import _covered_lines, rectangle
from agents.detection_selection import select_working_evidence, selected_rows
from agents.island_checks import inspect_sheet
from agents.island_discovery import REVIEW_MODEL
from agents.island_inventory import build_pages, wire
from agents.ocr_reread import resolved_measurements
from config import CLAUDE_HAIKU_MODEL


def reading(ref, text, box, source="mistral_ocr", **kwargs):
    return dict(
        reading_id=ref,
        text=text,
        bbox=rectangle(box),
        page_number=1,
        source=source,
        **kwargs,
    )


def comparison(**kwargs):
    return dict(page_number=1, status="complete", **kwargs)


def test_haiku_for_discovery_and_conditional_review(monkeypatch):
    calls = []
    run(
        monkeypatch,
        [
            {"sheets": [sheet(card(), card())]},
            {
                "checks": [
                    {"z": "p1z1", "action": "no_mistake", "why": "Separate overlays"}
                ]
            },
        ],
        calls=calls,
    )
    assert REVIEW_MODEL == CLAUDE_HAIKU_MODEL
    assert [r["model"] for r in calls] == [CLAUDE_HAIKU_MODEL] * 2


def test_patch_must_still_enclose_a_linked_caption(monkeypatch):
    label = reading("s", "Elevation", (4, 2, 154, 19), fact_id="s")

    def reply(request):
        msg = json.loads(request["messages"][0]["content"][0]["text"].split("\n", 1)[1])
        return {
            "checks": [
                {
                    "z": msg["zone"]["z"],
                    "action": "correction",
                    "why": "Duplicate",
                    "patch": sheet(card(ev=["e1"])),
                    "removed": [{"index": 2, "why": "One depiction"}],
                }
            ]
        }

    _, _, report = run(
        monkeypatch,
        [{"sheets": [sheet(card(ev=["e1"]), card())]}, reply],
        facts=[label],
    )
    assert not report["verification_failures"]
    assert len(report["islands"]) == 1
    assert next(iter(report["islands"].values()))["bbox"] == [4, 2, 154, 120]


def test_shared_heading_links_only_final_python_ids(monkeypatch):
    doc = sheet(card(ev=["e1"]), card("side_elevation", (220, 20, 320, 120), ev=["e1"]))
    title = reading("h", "# Views", (60, 2, 253, 17), fact_id="h")
    _, _, report = run(monkeypatch, [{"sheets": [doc]}], facts=[title])
    indexed = report["islands"]
    heading = next(i for i, c in indexed.items() if c["t"] == "heading")
    assert set(indexed[heading]["heading_scope"]) == set(indexed) - {heading}
    assert all(c["ev"] == [] for k, c in indexed.items() if k != heading)


def test_confirmed_number_is_not_reintroduced_by_rapid_or_new_fact_ids():
    b = (30, 70, 68, 138)
    a = reading("r", "0061", b, "rapidocr")
    other = reading("r2", "0061", (130, 70, 168, 138), "rapidocr")
    m = {
        "id": "mark",
        "text": "1900",
        "bbox": rectangle(b),
        "alternatives": ["r", "g"],
        "support": ["m", "p"],
    }
    pc = comparison(marks=[m], google=[reading("g", "0061", b, "google_page")])
    ev = {
        "page_comparison": [pc],
        "numeric_labels": [a, other],
        "paired_ocr": {"readings": [dict(a, reading_id="pair"), other]},
        "literal_items": [reading("m", "1900", b)],
    }
    select_working_evidence(ev)
    frozen = deepcopy(ev)
    select_working_evidence(ev)
    assert ev == frozen
    assert ev["numeric_labels"] == [other]
    assert ev["paired_ocr"]["readings"] == [other]
    assert pc["selection"]["discarded"][1]["observation"] == a
    assert resolved_measurements([a, other], ev) == [other]
    assert selected_rows(ev, [a, other, dict(a, page_number=2)]) == [
        other,
        dict(a, page_number=2),
    ]
    rows = build_pages({"evidence": ev}, [], [], {1: {"width": 400, "height": 300}})[1]
    assert [(e[2], tuple(e[1])) for e in wire(rows)["ev"]] == [
        ("1900", b),
        ("0061", (130, 70, 168, 138)),
    ]


def test_redundant_derived_number_never_vetoes_the_winning_value():
    bounds = (20, 20, 80, 42)
    google = [
        reading("left", "3", (20, 20, 34, 42), "google_page"),
        reading("right", "600", (39, 20, 80, 42), "google_page"),
        reading("line", "3 600", bounds, "google_page", derived_line=True),
    ]
    mark = {
        "id": "m",
        "method": "agreement",
        "text": "3600",
        "bbox": rectangle(bounds),
        "alternatives": ["right"],
        "support": ["pdf", "left+right"],
    }
    assert _covered_lines(google, [mark]) == {"left", "line"}
    assert set(mark["alternatives"]) == {"left", "right"}
    # Replaying an older receipt must leave the final inventory just as complete.
    mark["alternatives"].append("line")
    pc = comparison(marks=[mark], google=google)
    ev = {
        "page_comparison": [pc],
        "literal_items": [reading("pdf", "3600", bounds)],
        "paired_ocr": {"readings": deepcopy(google)},
        "reread_decisions": [],
    }
    select_working_evidence(ev)
    final = aa.build_detection_page_evidence_inventory({"evidence": ev})
    assert [f["text"] for f in final] == ["3600"]


def test_unresolved_rapid_value_and_supported_group_member_survive_for_reread():
    labels = [reading("a", "98", (1, 2, 30, 32)), reading("b", "62", (32, 2, 58, 32))]
    pc = comparison(
        marks=[{"alternatives": ["a"]}, {"support": ["a"]}], unresolved=[["b", "d"]]
    )
    ev = {"page_comparison": [pc], "numeric_labels": list(labels)}
    select_working_evidence(ev)
    assert ev["numeric_labels"] == labels


@pytest.mark.parametrize(
    "fault",
    ["missing", "other_number", "two_matches", "unlocated", "other_code", "complete"],
)
def test_line_repairs_are_all_or_nothing(fault):
    old = reading("m", "Пoлкa M8\nШпoн 40 мм", (10, 20, 210, 80))
    a = reading("g1", "Полка M8", (12, 21, 201, 47), "google_page", derived_line=True)
    b = reading("g2", "Шпон 40 мм", (12, 52, 186, 77), "google_page", derived_line=True)
    g = [a, b]
    if fault == "missing":
        g.pop()
    if fault == "other_number":
        b["text"] = "Шпон 50 мм"
    if fault == "other_code":
        a["text"] = "Полка M9"
    if fault == "two_matches":
        g.append(dict(b, reading_id="g3"))
    if fault == "unlocated":
        b["bbox"] = None
    pc = comparison(google=g, discovery_google=g)
    ev = {"page_comparison": [pc], "text_blocks": [old]}
    select_working_evidence(ev)
    if fault != "complete":
        assert ev["text_blocks"] == [old]
        return
    assert [r["text"] for r in ev["text_blocks"]] == ["Полка M8", "Шпон 40 мм"]
    assert pc["selection"]["substitutions"][0]["observation"] == old
    package = {"evidence": ev}
    facts = aa.discovery_input_facts(
        package, aa.build_detection_page_evidence_inventory(package)
    )
    pages = build_pages(package, facts, [], {1: {"width": 400, "height": 300}})
    assert len(pages[1]["ev"]) == 2
    view = card("text_notes", (5, 12, 225, 96))
    inspect_sheet(sheet(view), pages[1], {1: {"width": 400, "height": 300}}, image())
    assert view["ev"] == ["e1", "e2"]


@pytest.mark.parametrize("offset", [0, 90])
def test_stamp_requires_independent_agreement_at_the_same_place(offset):
    table = (10, 10, 310, 210)
    value = (60, 40, 160, 68)
    n = reading("n", "Anna Hertz", value, "native_pdf_text")
    g = [
        reading("g1", "Anna", (60, 40 + offset, 100, 68 + offset), "google_page"),
        reading("g2", "Hertz", (104, 40 + offset, 160, 68 + offset), "google_page"),
    ]
    html = "<table><tr><td>Anna Hertx</td></tr></table>"
    source = reading("m", html, table)
    cell = {
        "table": "T",
        "row": 1,
        "text": "Anna Hertx",
        "table_bbox": rectangle(table),
        "cell_bbox": rectangle(value),
    }
    ev = {
        "text_blocks": [n, source],
        "page_comparison": [comparison(google=g, table_cells=[cell])],
        "document_identity_sources": [
            {"page": 1, "ref": "x", "text": html, "bbox": rectangle(table)}
        ],
    }
    select_working_evidence(ev)
    wanted = "Anna Hertz" if not offset else "Anna Hertx"
    assert cell["text"] == wanted
    assert wanted in ev["text_blocks"][1]["text"]
    assert wanted in ev["document_identity_sources"][0]["text"]
    assert source["text"] == html


def check(
    *cards, labels=(), vectors=(), cr=None, titles=(), data=None, excluded=(), native=()
):
    page = {
        "p": 1,
        "cr": cr or {},
        "size": (400, 300),
        "ev": [{"id": str(i), "text": t, "box": b} for i, (t, b) in enumerate(labels)],
        "vectors": list(vectors),
        "titles": set(titles),
        "native": set(native),
    }
    out = sheet(*cards, excluded=excluded)
    signals, fixes, _ = inspect_sheet(
        out, page, {1: {"width": 400, "height": 300}}, data or image()
    )
    return out["islands"], {r[0] for r in signals}, fixes


def drawing(*boxes, fill="black"):
    im = Image.new("L", (400, 300), 255)
    for b in boxes:
        ImageDraw.Draw(im).rectangle(b, fill=fill)
    out = BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


@pytest.mark.parametrize("label", ["Section A", "45 mm", "חזית"])
def test_single_caption_or_dimension_grows_without_ratio_cap(label):
    v = card(b=(50, 100, 100, 180), ev=["0"])
    cards, signals, _ = check(v, labels=[(label, (20, 66, 170, 94))])
    assert not signals and cards[0]["bbox"] == [20, 66, 170, 180]
    assert v["core_bbox"] == [50, 100, 100, 180]


def test_ownership_survives_padding_overlap_and_ambiguous_claims_are_reviewed():
    a = card("section", ev=["0"])
    b = card("section", (184, 20, 270, 120), bbox=[120, 20, 270, 120])
    labels = [("45mm", (117, 50, 191, 80))]
    _, signals, _ = check(a, b, labels=labels, data=drawing((127, 53, 174, 78)))
    assert not signals and a["bbox"][2] == 191 and b["bbox"][0] > 174
    b["ev"] = ["0"]
    assert "association" in check(a, b, labels=labels)[1]


def test_unexplained_distant_link_needs_review_but_leader_reaches_full_label():
    labels = [("120", (295, 155, 345, 181))]
    v = card(ev=["0"])
    assert "association" in check(v, labels=labels)[1]
    assert v["bbox"] == v["core_bbox"]
    assert not check(v, labels=labels, vectors=[[70, 90, 303, 168]])[1]
    assert v["bbox"] == [20, 20, 345, 181]


def test_local_and_shared_headings_are_distinct():
    a = card(ev=["0", "1"])
    b = card("side_elevation", (180, 20, 280, 120), ev=["0"])
    labels = [("Group A", (20, 1, 280, 12)), ("Front", (20, 13, 96, 19))]
    cards, signals, _ = check(a, b, labels=labels, titles=["0", "1"])
    assert not signals and len(cards) == 3
    assert a["ev"] == ["1"] and b["ev"] == [] and a["bbox"][1] == 13
    assert cards[2]["t"] == "heading" and cards[2]["ev"] == ["0"]


def test_independent_captions_of_two_samples_are_not_a_shared_heading():
    a = card("material_sample", (10, 50, 108, 115), ev=["0", "1"])
    b = card("material_sample", (150, 50, 248, 115), ev=["2", "3"])
    labels = [
        ("Oak", (10, 30, 62, 48)),
        ("100-A", (10, 125, 78, 141)),
        ("Pine", (150, 30, 208, 48)),
        ("100-B", (150, 125, 218, 141)),
    ]
    cards, signals, _ = check(a, b, labels=labels, titles=["0", "2"])
    assert not signals and len(cards) == 2 and [v["bbox"][1] for v in cards] == [30, 30]


def test_overlapping_cores_are_valid_even_at_high_iou_with_distinct_evidence():
    a = card(ev=["0"])
    b = card(b=(21, 21, 121, 121), ev=["1"])
    assert not check(a, b, labels=[("A", (25, 25, 55, 45)), ("B", (69, 68, 95, 90))])[1]


def test_remove_dimension_band_but_preserve_detached_base_and_whole_bbox():
    v = card(b=(40, 30, 240, 200), ev=["0"])
    data = drawing((40, 30, 239, 108), (40, 135, 239, 153), (113, 175, 149, 189))
    _, signals, _ = check(v, labels=[("200", (109, 172, 154, 194))], data=data)
    assert not signals and v["core_bbox"] == [40, 30, 240, 156]
    assert v["bbox"] == [40, 30, 240, 200]


def test_no_trimming_a_drawing_without_a_separator():
    v = card(ev=["0"])
    check(v, labels=[("50", (42, 101, 81, 116))], data=drawing((20, 20, 120, 120)))
    assert v["core_bbox"] == v["bbox"]


def test_ink_on_label_edge_adds_margin_but_respects_adjacent_core():
    labels = [("Oak", (50, 150, 110, 180))]
    data = drawing((55, 155, 109, 179))
    owner = card("material_sample", (40, 40, 100, 145), ev=["0"])
    adjacent = card("material_sample", (111, 145, 179, 195))
    check(owner, adjacent, labels=labels, data=data)
    assert owner["bbox"] == [40, 40, 110, 183]
    alone = card("material_sample", (40, 40, 100, 145), ev=["0"])
    check(alone, labels=labels, data=data)
    assert alone["bbox"] == [40, 40, 113, 183]


def test_extra_title_padding_cannot_pull_in_the_last_character_of_an_adjacent_value():
    left = card("section", ev=["0"])
    right = card("section", (195, 66, 283, 195), bbox=[125, 25, 286, 195], ev=["1"])
    labels = [("35 mm", (116, 71, 198, 108)), ("Other view", (182, 24, 286, 55))]
    data = drawing((128, 82, 146, 105), (166, 82, 180, 105), (182, 28, 245, 48))
    check(left, right, labels=labels, data=data)
    assert left["bbox"][2] >= 198
    assert 180 < right["bbox"][0] <= 182


@pytest.mark.parametrize("turns", range(4))
def test_dimension_band_in_any_orientation(turns):
    def rotate(rect):
        x, y, u, v = rect
        for _ in range(turns):
            x, y, u, v = 300 - v, x, 300 - y, u
        return [x, y, u, v]

    # Raster coordinates below are half-open. PIL draws the last pixel too.
    boxes = []
    for rect in [(40, 30, 240, 109), (40, 135, 240, 154), (113, 175, 150, 190)]:
        x, y, u, v = rotate(rect)
        boxes.append((x, y, u - 1, v - 1))
    view = card(b=rotate((40, 30, 240, 200)), ev=["0"])
    check(view, labels=[("200", rotate((109, 172, 154, 194)))], data=drawing(*boxes))
    assert view["core_bbox"] == rotate((40, 30, 240, 156))


def test_low_contrast_render_edges_and_competing_neighbor():
    data = drawing((36, 61, 243, 205), fill=229)
    a = card("render", (64, 66, 237, 201))
    check(a, data=data)
    assert a["core_bbox"] == a["bbox"] == [36, 61, 244, 206]
    b = card("render", (64, 66, 237, 201))
    check(b, card("section", (30, 60, 55, 166)), data=data)
    assert b["core_bbox"] == [64, 66, 237, 201]


def test_container_does_not_suppress_a_missing_drawing():
    cr = {"b": {"box": (0, 0, 390, 260), "sources": [["pdf", "backdrop"]]}}
    options = {"cr": cr, "excluded": [{"cr": "b", "why": "Whole raster"}]}
    boxes = [(25, 25, 110, 115), (185, 25, 258, 115)]
    a, b = card(), card("diagram", (180, 20, 270, 120))
    assert not check(a, b, **options, data=drawing(*boxes))[1]
    assert (
        "missing"
        in check(a, b, **options, data=drawing(*boxes, (50, 172, 134, 226)))[1]
    )


def test_hidden_native_label_does_not_expand_title_block_along_page_border():
    v = card("title_block", (190, 208, 385, 282), ev=["0"])
    labels = [("hidden", (10, 270, 70, 290))]
    check(v, labels=labels, native=["0"], vectors=[[10, 280, 251, 280]])
    assert v["ev"] == [] and v["bbox"] == v["core_bbox"]
