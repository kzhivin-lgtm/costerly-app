from copy import deepcopy
import pytest
from jsonschema import validate,ValidationError
from agents.anthropic_adapter import strip_schema_for_claude
from tools.estimation_understanding_contract import response_schema,canonical_projection


def contract():
    return response_schema({"front":{},"plan":{}},{"one":[],"two":[]},
        {"Front elevation","Top view","Axonometric view"},{"tabletop","door_front"},24,finishes=True)


def body():
    obj={"name":"Cabinet","description":"One physical item","characteristics":[],
         "source_requirements":[],"worktop_cutouts":[],"finish_surfaces":[],"wood_grain":[]}
    return {"islands":{"front":"Front elevation","plan":"Top view"},"understanding":{"one":deepcopy(obj),"two":deepcopy(obj)}}


def test_wire_schema_requires_every_exact_object_and_view_identity():
    validate(body(),strip_schema_for_claude(contract()))
    for missing in ("one","two"):
        data=body();data['understanding'].pop(missing)
        with pytest.raises(ValidationError):validate(data,strip_schema_for_claude(contract()))
    data=body();data['islands'].pop('plan')
    with pytest.raises(ValidationError):validate(data,strip_schema_for_claude(contract()))


def test_wire_enum_blocks_projection_alias_but_legacy_normalizer_accepts_unambiguous_short_form():
    data=body();data['islands']['front']='Axonometric'
    with pytest.raises(ValidationError):validate(data,strip_schema_for_claude(contract()))
    data['islands']['front']=canonical_projection(data['islands']['front'],{'Axonometric view'})
    validate(data,strip_schema_for_claude(contract()))
    with pytest.raises(ValueError):canonical_projection('unknown perspective',{'Axonometric view'})


def test_wire_cannot_create_a_new_commercial_object_for_a_component():
    data=body();data['understanding']['one-worktop']=data['understanding'].pop('one')
    with pytest.raises(ValidationError):validate(data,strip_schema_for_claude(contract()))
