import pytest
from island_fixture import card
from agents.island_inventory import role,contract
TYPES=contract()[1]["$defs"]["island"]["properties"]["t"]["enum"]


@pytest.mark.parametrize("t",TYPES)
def test_one_type_has_one_default_role(t):
    expected=("Product View" if t in ("front_elevation","side_elevation","rear_elevation","top_view","bottom_view","technical_3d","assembly_view","exploded_view")
              else "Document Context" if t in ("title_block","legend","sheet_index","cover","floor_plan","heading","architectural_plan")
              else "Supporting Evidence")
    assert role(card(t))==expected
    assert t in contract(True)[0] and t in contract()[0]


@pytest.mark.parametrize("t",TYPES)
@pytest.mark.parametrize("mod",["detail","reference"])
def test_modifiers_cannot_introduce_products(t,mod):
    assert role(card(t,mods=[mod]))!="Product View"
