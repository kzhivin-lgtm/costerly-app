import pytest
from island_fixture import card,sheet,run
from agents.detection_page_fusion import rectangle


def region(key,b):
    return dict(page_number=1,bbox=rectangle(b),basis="graphic",candidate_region_id=key)


@pytest.mark.parametrize("reason",["","     "])
def test_exclusion_needs_reason(monkeypatch,reason):
    check = dict(z="p1z1", action="no_mistake", why="The area is blank")
    _, _, r = run(monkeypatch, [dict(sheets=[sheet(excluded=[dict(region_id="c1",why=reason)])]),
                                dict(checks=[check])], regions=[region("fig",[1,1,50,60])])
    assert r["candidate_issues"] == [dict(p=1, cr="c1", reason="invalid_exclusion")]
    assert r["sheets"][0]["excluded"] == [dict(region_id="c1", why=check["why"])]
    assert len(r["calls"]) == 1 and not r["review_pages"]


@pytest.mark.parametrize("flaw,expected", [
    ("duplicate", "duplicate_exclusion"),
    ("foreign", "unknown_exclusion"),
    ("both", "covered_and_excluded"),
])
def test_every_candidate_has_an_unambiguous_disposition(monkeypatch,flaw,expected):
    row=dict(region_id="c2" if flaw=="foreign" else "c1",why="blank")
    result=sheet(card() if flaw=="both" else card(b=(210, 50, 280, 110)),excluded=[row]*(2 if flaw=="duplicate" else 1))
    check = dict(z="p1z1", action="no_mistake", why="No independent content")
    _,_,report=run(monkeypatch,[dict(sheets=[result]),dict(checks=[check])],
                   regions=[region("A",[22,22,90,90])])
    assert report["candidate_issues"][0]["reason"] == expected
    assert len(report["calls"]) == 1 and not report["delivery_errors"]
    assert len(report["verification_calls"]) == int(flaw == "foreign")
    if flaw == "both":
        assert not report["targets"] and any(r.get("reason") == "embedded_graphic" for r in report["repairs"])
    assert len(report["islands"]) == 1 and not report["review_pages"]
    assert len(report["sheets"][0]["excluded"]) == int(flaw != "both")


def test_uncovered_candidate_requires_explicit_investigation(monkeypatch):
    _,_,report=run(monkeypatch,[dict(sheets=[sheet()]),dict(checks=[
        dict(z="p1z1",action="correction",why="independent image",patch=sheet(card()))])],
        regions=[region("A",[22,22,90,90])])
    assert report["targets"][0]["reasons"]==["missing"] and report["unassigned_candidates"]=={1:[]}
    assert len(report["islands"])==1


def test_same_location_stores_both_sources_but_one_region(monkeypatch):
    _,_,report=run(monkeypatch,[dict(sheets=[sheet(card())])],
        regions=[region(k,[22,22,90,90]) for k in ("A","B")])
    assert report["candidates"][1]["c1"]["sources"]==[["graphic","A"],["graphic","B"]]
