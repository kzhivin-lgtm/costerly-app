from copy import deepcopy

from agents.anthropic_adapter import build_detection_page_evidence_inventory
from agents.detection_text_blocks import caption_aliases, working_captions


def fact(token, text, left, right, source="native_pdf_text", page=1):
    return dict(fact_id=token, page_number=page, text=text, source=source, kind="text",
                bbox=dict(top_left_x=left, top_left_y=6, bottom_right_x=right, bottom_right_y=25))


def test_single_caption_and_independent_dimension():
    rows = [
        fact("SF1", "Шкаф с полками 60x40 см", 10, 230, "mistral_ocr"),
        fact("SF2", "Шкаф", 10, 50), fact("SF3", "с полками", 52, 132),
        fact("SF4", "60", 133, 152), fact("SF5", "х", 152, 168),
        fact("SF6", "40 см", 170, 230), fact("SF7", "400", 250, 320),
    ]
    frozen = deepcopy(rows)
    evidence = {}
    assert working_captions(rows, evidence=evidence) == [rows[0], rows[-1]]
    assert evidence["caption_aliases"] == {f"SF{i}": "SF1" for i in range(2, 7)}
    assert rows == frozen
    rows[3]["text"] = "65"
    assert working_captions(rows) == rows


def test_competing_captions_missing_bounds_and_views():
    rows = [fact("T", "Oak doors", 0, 100, "mistral_ocr"),
            fact("X", "Oak", 0, 35), fact("Y", "doors", 35, 100)]
    assert not caption_aliases([*rows, dict(rows[0], fact_id="U")])
    assert not caption_aliases(rows, [{"page_number": 1, "bbox": rows[1]["bbox"]}])
    assert not caption_aliases([rows[0], rows[1], dict(rows[2], bbox={})])
    assert not caption_aliases([rows[0], rows[1], dict(rows[2], page_number=2)])
    assert not caption_aliases([rows[0], rows[1], dict(rows[2], coordinate_basis="unlocalized")])


def test_google_rtl_order_and_stable_raw_ids():
    evidence = {"text_blocks": [fact("X", "דלת עץ", 0, 120, "mistral_ocr")],
                "paired_ocr": {"readings": [fact("Y", "דלת", 62, 120, "google_page"),
                                            fact("Z", "עץ", 0, 60, "google_page"),
                                            fact("V", "דלת עץ", 0, 120, "google_page"),
                                            fact("W", "עץ", 125, 160, "google_page")]}}
    raw = build_detection_page_evidence_inventory({"evidence": evidence})
    assert working_captions(raw, evidence=evidence) == [raw[0], raw[4]]
    assert build_detection_page_evidence_inventory({"evidence": evidence}) == raw
    assert evidence["caption_aliases"] == {r["fact_id"]:raw[0]["fact_id"] for r in raw[1:4]}


def test_never_reduce_tables_or_only_measurements():
    for value in ("<table>Oak doors</table>", "600 700"):
        a, b = value.split()
        rows = [fact("A", value, 0, 100, "mistral_ocr"),
                fact("B", a, 0, 35), fact("C", b, 36, 100)]
        assert not caption_aliases(rows)
