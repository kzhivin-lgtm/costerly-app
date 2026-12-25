import pytest
from island_fixture import card,sheet,run
from agents.island_inventory import issue_ids

def detail(p=1,area=(21,25,45,48)):
    return card("section",b=(170,160,210,200),mods=["detail"],
                detail_parent=dict(p=p,area=list(area),feature="same profile",adds="joint section"))


@pytest.mark.parametrize("p",[1,2])
def test_unique_parent_uses_issued_identifier(p):
    d=detail(p)
    pages=[sheet(card(),d)] if p==1 else [sheet(d),sheet(card(),p=2)]
    result=issue_ids(pages)
    link,=[v["detail_parent"] for v in result.values() if "detail_parent" in v]
    assert link==f"sheet-{p}-view-1" and result[link]["role"]=="Product View"


@pytest.mark.parametrize("parents",[[],[card(),card(b=(15,20,71,63))]])
def test_ambiguous_or_missing_parent_keeps_detail_without_guess(parents):
    out=issue_ids([sheet(*parents,detail())])
    assert len(out)==len(parents)+1 and all("detail_parent" not in v for v in out.values())


def test_parent_cycle_is_not_materialized():
    a,b=detail(area=(171,165,190,180)),detail()
    a["core_bbox"]=a["bbox"]=[20,20,120,120]
    assert all("detail_parent" not in v for v in issue_ids([sheet(a,b)]).values())


@pytest.mark.parametrize("problem",["page","area","feature","adds","modifier"])
def test_invalid_proof_cannot_enter_handoff(monkeypatch,problem):
    v=detail()
    if problem=="modifier":v.pop("mods")
    elif problem=="page":v["detail_parent"]["p"]=2
    elif problem=="area":v["detail_parent"]["area"]=[0,2,401,5]
    else:v["detail_parent"][problem]=" "
    with pytest.raises(ValueError):run(monkeypatch,[dict(sheets=[sheet(card(),v)])]*2)
