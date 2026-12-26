"""Coverage and authority of the five sources on partially observed sheets."""
from copy import deepcopy
import pytest
from agents.detection_page_fusion import rectangle
from agents.detection_observations import combine, screen
from agents.island_inventory import build_pages,wire
from agents.anthropic_adapter import discovery_input_facts


@pytest.mark.parametrize("native",[True,False])
@pytest.mark.parametrize("graphic",[True,False])
@pytest.mark.parametrize("mistral",[True,False])
@pytest.mark.parametrize("google",[True,False])
@pytest.mark.parametrize("rapid",[True,False])
def test_independent_sources_survive_partial_delivery(native,graphic,mistral,google,rapid):
    b=rectangle((10,5,35,26))
    row=dict(page_number=1,bbox=b)
    package=dict(evidence={})
    ev=package["evidence"]
    facts=[]
    regions=[]
    if native: facts.append(dict(row,source="native_pdf_text",fact_id="N",text="Door"))
    if graphic:
        ev.update(graphic_regions=[dict(row,graphic_id="pdf")],
                  vector_line_segments=[dict(page_number=1,start=dict(x=0,y=10),end=dict(x=42,y=10))])
    if mistral:
        facts.append(dict(row,source="mistral_ocr",fact_id="M",text="door"))
        regions.append(dict(row,candidate_region_id="image"))
    if google:ev.update(page_comparison=[dict(page_number=1,discovery_google=[dict(row,reading_id="G",text="DOOR")])])
    if rapid:ev.update(numeric_labels=[dict(row,text="30mm"),dict(row,text="Fake")])
    before=deepcopy(package)
    pages=build_pages(package,discovery_input_facts(package,facts),regions,{1:dict(width=400,height=300)})
    target=wire(pages[1])
    assert "vectors" not in target
    assert pages[1]["vectors"]==([[0,10,42,10]] if graphic else [])
    assert len(target["cr"])==int(graphic or mistral)
    assert len(target["ev"])==int(native or google or mistral)+int(rapid)
    assert sum(len(r["refs"]) for r in pages[1]["ev"])==sum([native,mistral,google,rapid])
    assert all(r[1]==(10,5,35,26) and r[2]!="Fake" for r in target["ev"])
    assert package==before


@pytest.mark.parametrize("text",["30MM","30 мм","30Mm","30\u202fмм","30 mm"])
@pytest.mark.parametrize("x",[10,160])
def test_equivalence_is_local_to_one_occurrence(text,x):
    def obs(ref,val,loc):
        return dict(fact_id=ref,page_number=1,source="pdf",text=val,bbox=rectangle((loc,20,loc+30,45)))
    result=combine({},[obs("first","30 mm",10),obs("another",text,x)])
    assert len(result[1])==1+(x!=10)


@pytest.mark.parametrize("sep",[" ",", "," / ",";","|","\u202f"])
def test_quarantine_retains_original_and_surrounding_note(sep):
    run=sep.join(map(str,range(1,1001)))
    raw=f"hinge {run} oak"
    rows=[dict(source="mistral_ocr",text=raw,page_number=1,bbox=rectangle((2,2,90,90)))]
    anomalies=screen(rows)
    assert len(anomalies)==1 and rows[0]["original_text"]==raw
    assert rows[0]["text"].split()==["hinge","oak"] and anomalies[0]["bbox"]==rows[0]["bbox"]


def test_real_dimension_list_is_preserved():
    text=" ".join(["320 480 1110 1980 2090"]*20)
    row=dict(text=text,source="mistral_ocr",page_number=1)
    assert not screen([row]) and row["text"]==text
