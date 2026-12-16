from copy import deepcopy
from io import BytesIO
from PIL import Image, ImageDraw
import pytest
from agents.detection_ocr_density import inspect_density
from agents.detection_membership_text import plain_table, context_rows
from agents.detection_view_text import format_supplemental_membership


def frame(blank=False):
    image = Image.new("RGB", (240,80), "white")
    if not blank:
        ImageDraw.Draw(image).text((4, 3), "Section A  1000", fill="black")
    data = BytesIO()
    image.save(data, "PNG")
    return data.getvalue()


def fact(index, text, source="mistral_ocr", x=0, page=1):
    return dict(fact_id=f"SF{index:05d}", source=source, page_number=page, text=text,
                kind="text", visual_group_id=None, location="outside_views", annotation_ids=[],
                bbox=dict(top_left_x=x, top_left_y=0, bottom_right_x=x+100,bottom_right_y=20))


FRAMES = {p: {"fusion_dimensions": {"width":240,"height":80}} for p in (1,2)}
RUN = "1000 " * 81
FRACTIONS = "1/1 1/2 1/4 1/8 1/16 1/32 1/64 1/128 1/256 1/512"


def inspect(rows,blank=False):
    return inspect_density(rows,[frame(blank),frame()],FRAMES,plain_table)


def test_independent_local_evidence_required():
    candidate = fact(1,RUN)
    assert not inspect([candidate, fact(2,"Other", "google_page",x=120),fact(3,"Other", "google_page",page=2)])
    assert not inspect([candidate, fact(2,"1000","google_page")])
    rows = [candidate, fact(2,"Steel and glass","google_page")]
    assert not inspect(rows, blank=True)
    initial = deepcopy(rows)
    finding = inspect(rows)["SF00001"]
    assert rows == initial
    assert finding["alternatives"] == ["SF00002"]
    assert finding["reason"] == "unsupported_repetition"
    assert finding["observed_lines"] >= 1 and finding["estimated_capacity"] < finding["chars"]


def test_fraction_loop_in_caption():
    a = fact(1,FRACTIONS)
    assert inspect([a,fact(2,"Section A","google_page")])["SF00001"]["reason"] == "fraction_run"
    assert not inspect([a,fact(2,FRACTIONS,"native_pdf_text")])


@pytest.mark.parametrize("caption",["VEN-01", "Plywood 18 mm", "монтаж", "ארון", "N41B"])
def test_keep_mixed_production_and_code(caption):
    assert not inspect([fact(1,caption + " " + RUN), fact(2,"unrelated","google_page")])


def test_distinct_drawings_and_labels_are_not_deduplicated():
    rows = [dict(fact(i,"1000",x=x),visual_group_id=g,location="inside_view")
            for i,x,g in [(1,0,"A"), (2,120,"B")]]
    rows.extend([fact(3,"VEN-01"),fact(4,"VEN-01",page=2),fact(5,"Site 18 mm, +123456789")])
    assert not inspect(rows)
    visible,audit=context_rows(rows,[frame(),frame()],FRAMES)
    assert len(visible)==5 and not audit["repeated_from"]


def test_context_labels_and_compact_references():
    rows = [fact(1,"TEL"),fact(2,"File name"),fact(3,"Phone: 555 1234567"),
            fact(4,"Section"),fact(5,"Section",page=2),fact(6,"Check mounting at site")]
    visible,audit=context_rows(rows,[frame(),frame()],FRAMES)
    assert set(audit["excluded"])=={"SF00001","SF00002","SF00003"}
    assert audit["repeated_from"]=={"SF00005":"SF00004"}
    shown=set()
    wire=format_supplemental_membership(visible,[],shown_fact_ids=shown,compact=True)
    assert 'P2 text SF00005=@SF00004' in wire and 'Check mounting at site' in wire
    assert shown=={'SF00004','SF00005','SF00006'}


def test_zero_loop_requires_scale_word_and_pixel_coverage():
    candidate = fact(1, "2400 0 0 0")
    scale = fact(2, "1:50", "google_page")
    label = fact(3, "Section", "google_page")
    scale["bbox"]["bottom_right_x"] = 24
    label["bbox"]["top_left_x"] = 24
    assert inspect([candidate, scale, label])["SF00001"]["reason"] == "unsupported_scale_loop"
    assert not inspect([candidate, scale, label], blank=True)
    assert not inspect([candidate, label])
    assert not inspect([candidate, scale])
    assert not inspect([fact(1, "2400"), scale, label])
    assert not inspect([candidate, scale, label, fact(4, "2400", "native_pdf_text")])
    label["bbox"]["bottom_right_x"] = 34
    assert not inspect([candidate, scale, label])
