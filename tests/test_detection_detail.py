"""A detail is classified in Discovery. Parent resolution requires issued IDs later."""

import pytest
from island_fixture import card, sheet, run
from agents.island_inventory import issue_ids, contract


@pytest.mark.parametrize("p", [1, 2])
def test_detail_retains_own_python_id_without_a_model_parent(p):
    detail = card("section", b=(170, 160, 210, 200), mods=["detail"])
    pages = [sheet(card(), detail)] if p == 1 else [sheet(detail), sheet(card(), p=2)]
    result = issue_ids(pages)
    assert result[f"sheet-{p}-view-1"]["role"] == "Product View"
    item = result["sheet-1-view-2" if p == 1 else "sheet-1-view-1"]
    assert item["mods"] == ["detail"] and item["role"] == "Supporting Evidence"
    assert "detail_parent" not in item


@pytest.mark.parametrize("parents", [[], [card(), card(b=(15, 20, 71, 63))]])
def test_ambiguous_or_missing_parent_keeps_detail_without_guess(parents):
    detail = card("section", b=(170, 160, 210, 200), mods=["detail"])
    out = issue_ids([sheet(*parents, detail)])
    assert len(out) == len(parents)+1 and all("detail_parent" not in v for v in out.values())


def test_model_cannot_create_parent_cycle():
    a = card(mods=["detail"], detail_parent="sheet-1-view-2")
    b = card(mods=["detail"], detail_parent="sheet-1-view-1")
    assert not contract()[2].is_valid(dict(sheets=[sheet(a, b)]))


@pytest.mark.parametrize("proof", [
    {"p": 1, "area": [21,25,45,48], "feature": "same profile", "adds": "joint section"},
    {"p": 1}, {"area": [20,20,30,30]}, {"feature": "wall"}, {"adds": "joint"}, "sheet-1-view-1",
])
def test_retired_parent_proof_cannot_enter_handoff(monkeypatch, proof):
    v = card("section", mods=["detail"], detail_parent=proof)
    with pytest.raises(ValueError):
        run(monkeypatch, [dict(sheets=[sheet(card(), v)])] * 2)
