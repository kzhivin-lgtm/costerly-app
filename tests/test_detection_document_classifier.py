"""A document's layout changes the evidence, never the inventory contract."""
import json
import pytest
from agents.detection_page_fusion import rectangle
from agents.anthropic_adapter import CLAUDE_HAIKU_MODEL
from island_fixture import run, sheet, card

@pytest.mark.parametrize("count", [0,1,3,15,64,65,150])
@pytest.mark.parametrize("text", ["","Title","1600 mm"])
def test_same_entry_for_native_and_image_only_inputs(monkeypatch,count,text):
    regions=[dict(page_number=1,bbox=rectangle((i*2,1,i*2+1,20)),graphic_id=f"img-{i}") for i in range(count)]
    package={"evidence":{"graphic_regions":regions}}
    facts=[dict(page_number=1,source="native_pdf_text",text=text,fact_id="original",bbox=None)] if text else []
    calls=[]
    v=card(b=(0,0,350,100),cr=[f"c{i+1}" for i in range(count)])
    _,_,report=run(monkeypatch,[dict(sheets=[sheet(v)])],package=package,facts=facts,calls=calls)
    first,=calls
    assert first["model"]==CLAUDE_HAIKU_MODEL
    payload=json.loads(first["messages"][0]["content"][0]["text"].split("\n",1)[1])
    assert set(payload)=={"p","size","ev","cr","vectors"} and len(payload["cr"])==count
    assert len(payload["ev"])==int(bool(text))
    assert [row[1] for row in payload["cr"]]==[[i*2,1,i*2+1,20] for i in range(count)]
    assert len(report["islands"])==1 and not report["targets"]
