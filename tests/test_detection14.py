"""Detection 14. Local evidence must not invent a value or change the scan fallback."""
from io import BytesIO
import json

import numpy as np
from PIL import Image
import pymupdf
import pytest

from agents.detection_dimensions import DimensionPage
from agents.detection_page_fusion import compare_page, rectangle
from agents.ocr_dimension_chain import vector_decision
from agents.ocr_rendering import iter_rendered_pdf_pages
from agents.pdf_page_inspection import start_native_pdf_pages_isolated


def sheet(runs=(), lines=()):
    return DimensionPage(dict(runs=dict(enumerate(runs)), ends={},
                              strokes=np.asarray(lines, dtype=np.float32).tobytes()))


def row(value, box, ref="p1:n0", lane="native"):
    return dict(text=value, bbox=rectangle(box), direction_degrees=0, page_number=1,
                reading_id=ref, lane=lane, source="native_pdf_text")


def test_process_render_preserves_page_identity_and_one_page_path():
    for turns in [(90,), (0,90,180,270)]:
        with pymupdf.open() as doc:
            for i,deg in enumerate(turns):
                page = doc.new_page(width=150+i,height=80)
                page.insert_text((11,36), str(910+i))
                page.set_rotation(deg)
            data = doc.tobytes()
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            expected = {i:p.get_pixmap(dpi=200,alpha=False).tobytes("png") for i,p in enumerate(doc)}
        metrics = {}
        stream = list(iter_rendered_pdf_pages(data,render_metrics=metrics))
        assert len(stream)==len(expected) and dict(stream) == expected
        from agents.pdf_page_inspection import measure_rendered_page_visual_coverage
        for i, png in stream:
            assert metrics[i + 1]["coverage"] == measure_rendered_page_visual_coverage(png)
        assert set(metrics)==set(range(1,len(turns)+1))
        result = start_native_pdf_pages_isolated(data, dpi=200, ocr_marks=True).collect()
        assert result["sources"]["status"] == "succeeded"
        marks = result.pop("_vector_pages")
        assert set(marks)==set(metrics)
        for i,rotation in enumerate(turns,1):
            geometry = DimensionPage(marks[i])
            run, = geometry.runs.values()
            assert run.turn == rotation and run.text == str(909+i)
        json.dumps(result)


def test_missing_geometry_keeps_current_ocr_and_serializable_receipt():
    img = BytesIO()
    Image.new("RGB", (150,80), "white").save(img, "PNG")
    native = row("234",(10,20,52,40))
    google = row("234",(10,20,52,40),"p1:g1","google")
    for geometry in (None,sheet()):
        _, result = compare_page(1,img.getvalue(),(150,80),{"text_blocks":[dict(native)]},
                                 [dict(google)],[],geometry=geometry)
        assert result["marks"][0]["text"] == "234"
        assert result["local_model_calls"] == 0
        json.dumps(result)


def pair(ticks=True):
    runs = [("2",(x,0,x+12,16),0,16,(x+2,2,x+10,14)) for x in (2,8)]
    lines = [(5,14,11,14),(11,14,17,14)]
    if ticks:
        lines.extend((x-2,12,x+2,16) for x in (5,11,17))
    o = sheet(runs,lines)
    o.scale = 3
    return o


def test_split_does_not_collapse_again_or_duplicate_a_vote():
    o=pair()
    source = row("22",(2,0,20,16))
    original = {"p1:n0":source}
    splits = {}
    rows = o.expand([source],original,splits)
    assert [r["text"] for r in rows]==["2","2"]
    assert source["text"]=="22" and len(set(splits["p1:n0"]))==2
    groups = o.preserve_partitions([rows])
    assert len(groups)==2
    assert all(o.corroborate(g[0])=="ordered_interval" for g in groups)
    assert pair(False).split(source) is None
    assert o.split(dict(source,text="2.2")) is None
    assert o.split(dict(source,text="≈22")) is None
    assert o.split(dict(source,text="2 200")) is None


def test_trim_preserves_outlines_and_abstains_without_ink():
    o=pair()
    o.link["a"]=o.runs[0]
    target=row("2",(0,0,19,16),"a")
    # The visible ink ends at 12, two pixels into the next outline.
    assert o.trim([target],0,(0,0,19,16))==(0,0,12,16)
    assert o.trim([target],90,(0,0,19,16))==(0,0,19,16)
    noink=sheet([("2",(2,0,14,16),0,16,None)])
    noink.link["a"]=noink.runs[0]
    assert noink.trim([target],0,(0,0,19,16))==(0,0,19,16)


@pytest.mark.parametrize("peer,dash,ok", [("ABC-03",True,True),("ABC-04",True,False),
                                          ("DEF-03",True,False),("ABC-03",False,False)])
def test_whole_tag_requires_independent_digits_and_position(peer,dash,ok):
    o=sheet(lines=[(21,10,30,10)] if dash else [])
    words=[row("ABC",(0,0,20,20),"p1:g1"),row("03",(31,0,48,20),"p1:g2")]
    line=dict(row("ABC 03",(0,0,48,20),"p1:g3"),word_refs=["p1:g1","p1:g2"])
    matches=list(o.codes([*words,line],[row(peer,(0,0,48,20))],[],set()))
    assert bool(matches)==ok
    if ok:
        assert matches[0]["text"]=="ABC-03"
    assert not list(o.codes([*words,line],[row(peer,(80,0,128,20))],[],set()))


def test_uncertain_chain_stays_on_crop_path():
    q=dict(reason="conflicting_readings",conflict_kind="dimension",bbox=(2,0,20,16),refs=[])
    rows=[row("22",q["bbox"]),row("2",q["bbox"],"p1:g1","google")]
    assert vector_decision(1,q,rows,pair(False),{}) is None
    assert vector_decision(1,dict(q,conflict_kind="material"),rows,pair(),{}) is None
    assert vector_decision(1,q,rows[:1],pair(),{}) is None
