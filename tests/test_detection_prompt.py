import pytest
from agents.island_inventory import contract
from agents.anthropic_adapter import strip_schema_for_claude
from jsonschema import Draft202012Validator
from island_fixture import sheet,card


@pytest.mark.parametrize("verify", [True,False])
@pytest.mark.parametrize("units", [True, False])
def test_shared_prompt_and_schema(verify,units):
    prompt,schema,_=contract(verify,units)
    for t in schema["$defs"]["island"]["properties"]["t"]["enum"]:
        assert t in prompt
    assert all(word in prompt for word in ("island","core_bbox","bbox","detail_parent","unknown","excluded"))
    assert set(schema["properties"])==({"checks"} if verify else ({"sheets","drawing_scale"} if units else {"sheets"}))
    Draft202012Validator.check_schema(strip_schema_for_claude(schema))


@pytest.mark.parametrize("key", ["id","group_id","role","items","quantity","ownership","confidence","parent_id","visual_description"])
def test_free_model_identity_and_ownership_not_accepted(key):
    v=card()
    v[key]="invented"
    assert not contract()[2].is_valid(dict(sheets=[sheet(v)]))


@pytest.mark.parametrize("action,patch,valid",[
    ("no_mistake",False,True),("correction",True,True),("no_mistake",True,False),
    ("correction",False,False),("unresolved",False,False)])
def test_closed_reply_grammar(action,patch,valid):
    answer=dict(action=action,z="p1z1",why="Visible geometry")
    if patch: answer["patch"]=sheet(card())
    assert contract(True)[2].is_valid(dict(checks=[answer])) is valid
