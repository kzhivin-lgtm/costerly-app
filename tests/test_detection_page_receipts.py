import pytest
from island_fixture import card,sheet,run
from agents.island_inventory import issue_ids
from agents.detection_page_receipts import review_pages


@pytest.mark.parametrize("issue",["missing","foreign","duplicate","reference","geometry","retired_field"])
def test_invalid_receipt_is_recovered_once_or_stops(monkeypatch,issue):
    bad={"missing":[], "foreign":[sheet(p=9)],"duplicate":[sheet(),sheet()],
          "reference":[sheet(card(ev=["z"]))],"geometry":[sheet(card(b=(2,2,1,2)))],
          "retired_field":[sheet(card(visual_description="Obsolete prose."))]}[issue]
    with pytest.raises(ValueError): run(monkeypatch,[dict(sheets=bad)]*2)
    _,_,report=run(monkeypatch,[dict(sheets=bad),dict(sheets=[sheet(card())])])
    assert len(report["calls"])==2 and len(report["islands"])==1


def test_ids_independent_of_batch_and_return_order():
    a=card()
    b=card(b=(210,20,320,140))
    assert issue_ids([sheet(a,b),sheet(p=2)])==issue_ids([sheet(p=2),sheet(b,a)])


def test_saved_needs_review_flags_still_readable():
    assert review_pages(dict(discovery_coverage_gaps=dict(review_pages=[3,2,3,0,True])))==[2,3]
