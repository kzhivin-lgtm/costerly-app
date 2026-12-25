import pytest
from island_fixture import card,sheet,run
from agents.detection_page_fusion import rectangle


def region(key,b):
    return dict(page_number=1,bbox=rectangle(b),basis="graphic",candidate_region_id=key)


@pytest.mark.parametrize("reason",["","     "])
def test_exclusion_needs_reason(monkeypatch,reason):
    with pytest.raises(ValueError):
        run(monkeypatch,[dict(sheets=[sheet(excluded=[dict(cr="c1",why=reason)])])]*2,
            regions=[region("fig",[1,1,50,60])])


@pytest.mark.parametrize("flaw",["duplicate","foreign","both"])
def test_every_candidate_has_an_unambiguous_disposition(monkeypatch,flaw):
    row=dict(cr="c2" if flaw=="foreign" else "c1",why="blank")
    result=sheet(card(cr=["c1"] if flaw=="both" else []),excluded=[row]*(2 if flaw=="duplicate" else 1))
    with pytest.raises(ValueError):run(monkeypatch,[dict(sheets=[result])]*2,regions=[region("A",[22,22,90,90])])


def test_uncovered_candidate_requires_explicit_investigation(monkeypatch):
    _,_,report=run(monkeypatch,[dict(sheets=[sheet()]),dict(checks=[
        dict(z="p1z1",action="correction",why="independent image",patch=sheet(card(cr=["c1"])))])],
        regions=[region("A",[22,22,90,90])])
    assert report["targets"][0]["reasons"]==["missing"] and report["unassigned_candidates"]=={1:[]}
    assert len(report["islands"])==1


def test_same_location_stores_both_sources_but_one_region(monkeypatch):
    _,_,report=run(monkeypatch,[dict(sheets=[sheet(card(cr=["c1"]))])],
        regions=[region(k,[22,22,90,90]) for k in ("A","B")])
    assert report["candidates"][1]["c1"]["sources"]==[["graphic","A"],["graphic","B"]]
