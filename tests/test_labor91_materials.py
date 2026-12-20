"""Deterministic material routing and identity checks for the Labor 9.1 handoff."""
from dataclasses import dataclass

import pytest

from use_cases.estimation_requirements import append_front_handle
from use_cases.labor9.labor91.parts import front_requirements
from use_cases.material_constraints import constraints_for, match, prefer_compatible


@dataclass
class Stock:
    candidate_id: str
    display_name: str
    label_specifications: dict
    selection_key: str = "stock"


@pytest.mark.parametrize("text", ["Birch plywood", "Фанера берёзовая", "לביד ליבנה"])
def test_specific_stock_can_only_generalize(text):
    wanted = constraints_for({}, "plywood", [text])
    assert wanted == {"species":"birch"}
    wanted["thickness_mm"] = 18
    options = [Stock("pine", "Pine plywood", {"thickness":18}),
               Stock("parent", "Plywood, 18 mm, raw", {"thickness":18}),
               Stock("wrong", "Birch", {"thickness_mm":16}),
               Stock("birch", "All-birch", {"thickness":18})]
    for choices, expected in [(options,["birch"]),(options[:3],["parent"]),(options[:1],[])]:
        key, selected = prefer_compatible(choices,wanted,"stock")
        assert [s.candidate_id.split("|")[0] for s in selected] == expected
        assert all(s.selection_key == key for s in selected)
    assert match(wanted,"Plywood",{"thickness":18}) == ["species"]
    assert match(wanted,"Plywood",{"thickness":18,"species":"other"}) is None
    assert match(wanted,"Plywood",{"thickness":"unknown"}) is None
    assert match(wanted,"Plywood 18 mm",{}) is None


@pytest.mark.parametrize("text", ["concealed soft-close", "скрытые с доводчиком", "נסתרת טריקה שקטה"])
def test_drawer_and_shelf_runners_have_separate_keys(text):
    wanted = constraints_for({"role":"drawer_slide","material_hint":text}, None, ["Blum"])
    assert wanted == {"mount":"undermount","closing":"soft","brand":"blum"}
    runner = Stock("hidden","Undermount soft-close runner",{})
    side = Stock("side","Side-mount roller runner",{})
    key, selected = prefer_compatible([side,runner],wanted,"runner")
    assert key != "runner" and [s.display_name for s in selected] == [runner.display_name]
    assert match(wanted,runner.display_name,{}) == ["brand"]
    assert match(wanted,runner.display_name,{"brand":"Hettich"}) is None
    assert match(wanted,"Undermount non-soft-close",{}) is None


@pytest.mark.parametrize("text,accepted", [
    ("Acrylic by X or equivalent",True),("Акрил или аналог",True),("אקרילי או שווה ערך",True),
    ("Acrylic paint or equivalent",False),("Acrylic or veneer or equivalent",False)])
def test_equivalent_is_not_an_alternative_finish(text,accepted):
    r = dict(kinds=["finish"],refs=["s"],terms=["qualifier.equivalent"],selector="item",
             polarity="alternative",status="review",quote=text)
    notes = front_requirements({"source_requirements":{"id":r}})
    assert bool(notes) == accepted
    if accepted:
        assert set(notes[0]["roles"]) == {"door_front","drawer_front","lift_up_front"}


def test_edge_handle_is_grounded_once():
    r = dict(kinds=["hardware"],refs=["s"],terms=["hardware.handle","hardware.edge_handle"],
             selector="handle", polarity="required",status="selector",quote="edge handle")
    g = {"source_requirements":{"id":r}}
    note, = front_requirements(g)
    rows = []
    for ref in ("A","A",None,"B"):
        append_front_handle(rows,dict(instance_ref=ref,quantity=1),note)
    assert [p["instance_ref"] for p in rows] == ["A","B"]
    r["polarity"] = "excluded"
    assert not front_requirements(g)


def test_shared_requirements_connect_stock_formats_only_once():
    from use_cases.labor9.labor91.cost_audit import _allocation_groups
    purchases = dict(small=dict(planned=100, requirements=["a","b"]),
                     large=dict(planned=225, requirements=["a","c"]),
                     hinge=dict(planned=175, requirements=["d"]))
    assert list(_allocation_groups(purchases)) == [
        ("small", {"a","b","c"},325), ("hinge", {"d"},175)]
