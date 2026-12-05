from copy import deepcopy
import json

import pytest

from use_cases.estimation_requirements import (
    MAX_QUOTE, MAX_REQUIREMENTS, MAX_VALUE, bind_requirements, bind_understanding,
    source_ledger, requirement_schema, requirement_prompt, apply_source_requirements, aggregate_unpriced_rows,
)
from use_cases.manufacturing_lexicon import lookup, reference, normalize_hebrew


def req(**changes):
    return {"kind":"quantity", "scope":"all_cabinets", "polarity":"required",
            "roles":["fixed_open_shelf"], "source_ref":"source:1",
            "quote":"בתוך כל הארונות: 2 מדפים בגבהים זהים.", "value":"Two shelves per cabinet",
            "quantity":2, "thickness_mm":None, **changes}


def test_reference_is_broad_versioned_and_has_unique_ids():
    data=reference()
    assert data["version"] == "manufacturing_he_v1"
    assert len(data["terms"]) >= 400
    assert len({r["id"] for r in data["terms"]}) == len(data["terms"])
    assert {"material","species","finish","part","assembly","hardware","operation","dimension","qualifier","document","brand","color"} <= {r["category"] for r in data["terms"]}
    assert "unknown" in data["policy"] and "ambiguous" in data["policy"]


@pytest.mark.parametrize("text",["בוצ'ר","בוצ׳ר","בוצר","בּוּצ׳ר"])
def test_butcher_orthography_is_preserved_as_one_reference_concept(text):
    assert "material.butcher_block" in {r["id"] for r in lookup(text)}


def test_reference_keeps_contextual_polysemy_and_unknown_terms():
    concepts={r["id"] for r in lookup("פנים הארונות: פשתן. בד פשתן לריפוד")}
    assert {"finish.linen_decor","material.linen_fabric"} <= concepts
    assert lookup("ZXQ_יצרן_חדש_לאמוכר") == []
    assert normalize_hebrew("\u200fס״מ\u202c") == normalize_hebrew('ס"מ')


def test_ledger_preserves_unfamiliar_entire_source_clauses():
    text="חומר חדש ZXQ123\nלמעט מדף עליון.\nהערה לא מוכרת"
    rows=[{"input_payload":{"object":{"object_id":"one"},"evidence":{"ocr_blocks":[{"block_ref":"source:1","text":text}]}}}]
    ledger=source_ledger(rows,["one"])
    assert ledger == {"one":{"source:1":text}}
    understanding={"one":{"name":"Cabinet"}}
    bind_understanding(understanding,ledger)
    assert understanding["one"]["requirement_audit"]["source_refs"] == ["source:1"]
    assert understanding["one"]["requirement_audit"]["extraction"] == "legacy_missing"


@pytest.mark.parametrize("n",[MAX_REQUIREMENTS-1,MAX_REQUIREMENTS])
def test_requirement_count_accepts_below_and_exact_shared_limit(n):
    rows=[req(value="Shelves " + str(i)) for i in range(n)]
    assert len(bind_requirements(rows,{"source:1":rows[0]["quote"]})) == n
    assert requirement_schema()["maxItems"] == MAX_REQUIREMENTS
    assert str(MAX_REQUIREMENTS) in requirement_prompt()


def test_requirement_count_over_limit_rejects_without_silent_truncation():
    rows=[req(value=str(i)) for i in range(MAX_REQUIREMENTS+1)]
    with pytest.raises(ValueError):bind_requirements(rows,{"source:1":rows[0]["quote"]})


@pytest.mark.parametrize("n",[MAX_QUOTE-1,MAX_QUOTE])
def test_quote_limits_are_shared(n):
    row=req(quote="א"*n,quantity=None)
    assert bind_requirements([row],{"source:1":row["quote"]})[0]["quote"] == row["quote"]
    assert requirement_schema()["items"]["properties"]["quote"]["maxLength"] == MAX_QUOTE


@pytest.mark.parametrize("changes",[
    {"quote":"א"*(MAX_QUOTE+1)}, {"value":"a"*(MAX_VALUE+1)},
    {"source_ref":"another company"}, {"quote":"A plausible translation"},
    {"roles":["price_from_catalog"]}, {"quantity":True}, {"thickness_mm":float("nan")},
    {"scope":"all_company_objects"}, {"kind":"catalog_selection"},
])
def test_invalid_or_invented_requirements_cannot_become_source_facts(changes):
    row=req(**changes)
    with pytest.raises(ValueError):bind_requirements([row],{"source:1":req()["quote"]})


def test_numeric_interpretation_requires_printed_numeric_evidence():
    row=req(quantity=3)
    result=bind_requirements([row],{"source:1":row["quote"]})[0]
    assert result["quantity"] is None and result["numeric_binding"] == "unresolved"


def dims():
    return {k:{"mm":v,"basis":"scaled_projection","refs":["source:geometry"]}
            for k,v in {"length":566,"width":400,"thickness":17}.items()}


def parts():
    return {"objects":{"one":{"blocks":[{"block_id":bid,"construction":"visible_front_band",
        "parts":[{"role":"carcass_side","quantity":2,"material_hint":"carcass sheet stock","dimensions":dims()},
                 {"role":"carcass_bottom","quantity":1,"material_hint":"carcass sheet stock","dimensions":dims()}]}
        for bid in ("B01","B02")],"shared_parts":[]}}}


def test_per_cabinet_shelves_apply_once_per_scope_and_replay_is_idempotent():
    row=req();bound=bind_requirements([row],{"source:1":row["quote"]})
    analyze={"understanding":{"one":{"source_requirements":bound}}}
    p=parts()
    apply_source_requirements(p,analyze);apply_source_requirements(p,analyze)
    for scope in p["objects"]["one"]["blocks"]:
        shelves=[r for r in scope["parts"] if r["role"]=="cabinet_shelf"]
        assert len(shelves)==1 and shelves[0]["quantity"]==2
        assert shelves[0]["quantity_basis"] == "source_evidence"
        assert shelves[0]["source_requirement_ids"] == [bound[0]["id"]]


@pytest.mark.parametrize("scope,polarity",[("unresolved","required"),("located_feature","required"),("all_cabinets","alternative"),("all_cabinets","excluded")])
def test_unclear_alternative_or_excluded_shelves_are_not_automatically_added(scope,polarity):
    row=req(scope=scope,polarity=polarity)
    p=parts();a={"understanding":{"one":{"source_requirements":bind_requirements([row],{"source:1":row["quote"]})}}}
    apply_source_requirements(p,a)
    assert not any(x["role"]=="fixed_open_shelf" for b in p["objects"]["one"]["blocks"] for x in b["parts"])
    assert p["objects"]["one"]["requirement_dispositions"][0]["status"] == "unresolved"


def test_unpriced_materials_group_same_physical_identity_and_retain_each_requirement():
    def row(ident,qty,thickness=17,role="carcass_sheet"):
        return {"item":"MFC / LDSP", "material_family":"melamine_faced_particleboard", "material_role":role,
                "material_specification":{"thickness_mm":thickness},"required_material_unit":"m²",
                "required_material_value":qty,"requirement_ids":[ident],"total":None}
    r=aggregate_unpriced_rows([row("a",2),row("b",3,role="internal_sheet"),row("c",1,thickness=18),row("front",4,role="front_panel")])
    assert len(r)==3
    merged=next(x for x in r if set(x["requirement_ids"])=={"a","b"})
    assert merged["required_material_value"]==5
    assert len({x["material_scope_id"] for x in r})==3
    assert all(x["total"] is None for x in r)



def test_legacy_unpriced_front_requirement_never_merges_into_body_without_part_sources():
    base={"item":"MFC / LDSP 17 mm","material_family":"melamine_faced_particleboard",
          "material_role":"visible_sheet","material_specification":{"thickness_mm":17},
          "required_material_unit":"m²","required_material_value":None,"total":None}
    rows=aggregate_unpriced_rows([{**base,"requirement_ids":["cb-material-001-body"]},
                                {**base,"requirement_ids":["cb-material-001-front"]}])
    assert len(rows)==2 and len({r['material_scope_id'] for r in rows})==2


def test_explicit_handle_role_uses_grounded_moving_fronts_once_per_front():
    p=parts();scope=p["objects"]["one"]["blocks"][0]
    scope["parts"] += [{"role":role,"quantity":1,"instance_ref":ref,"dimensions":dims()}
                       for role,ref in [("door_front","D1"),("drawer_front","F1")]]
    row=req(kind="hardware",roles=["handle"],quote="אופן פתיחה: ידית רוכבת",quantity=None)
    bound=bind_requirements([row],{"source:1":row["quote"]})
    a={"understanding":{"one":{"source_requirements":bound}}}
    apply_source_requirements(p,a);apply_source_requirements(p,a)
    handles=[x for x in scope["parts"] if x["role"]=="handle"]
    assert len(handles)==2 and {x["instance_ref"] for x in handles}=={"D1","F1"}
    assert all(x["material_note"]["canonical_name_hint"]=="Edge handle" for x in handles)


def test_one_source_clause_can_name_two_individually_unique_physical_roles():
    p=parts();p["objects"]["one"]["shared_parts"]=[
        {"id":role,"parts":[{"role":role,"quantity":1,"dimensions":dims()}]}
        for role in ("shared_worktop","fixed_open_shelf")]
    row=req(kind="material",scope="located_feature",roles=["shared_worktop","fixed_open_shelf"],
            quote="הפלטה העליונה והמדף: בוצ'ר",quantity=None)
    a={"understanding":{"one":{"source_requirements":bind_requirements([row],{"source:1":row["quote"]})}}}
    apply_source_requirements(p,a)
    assert all(x["parts"][0]["material_note"]["source_text"]==[row["quote"]]
               for x in p["objects"]["one"]["shared_parts"])
    assert p["objects"]["one"]["requirement_dispositions"][0]["status"]=="applied"
    ambiguous=parts();ambiguous["objects"]["one"]["shared_parts"]=[
        {"id":"two shelves","parts":[{"role":"fixed_open_shelf","quantity":1,"dimensions":dims()} for _ in range(2)]}]
    apply_source_requirements(ambiguous,a)
    assert ambiguous["objects"]["one"]["requirement_dispositions"][0]["status"]=="unresolved"


@pytest.mark.parametrize("role", ["fixed_open_shelf", "carcass_top", "fixed_panel"])
def test_fragmented_lighting_requirement_uses_existing_unique_carrier_and_bound_interpretation(role):
    p=parts();p["objects"]["one"]["blocks"]=[]
    p["objects"]["one"]["shared_parts"]=[{"id":"component","parts":[{
        "role":role,"quantity":1,"dimensions":dims(),"instance_ref":"physical:one","material_hint":"panel"}]}]
    row=req(kind="operation",scope="located_feature",roles=[role,"led_strip_run"],quote="במדף יש לבצע חריץ עבור גוף",
            value="Groove for integrated lighting on the panel",quantity=None)
    row=bind_requirements([row],{"source:1":row["quote"]})[0]
    analyze={"understanding":{"one":{"source_requirements":[row]}}}
    apply_source_requirements(p,analyze)
    lighting_role = "led_strip_run" if role == "fixed_open_shelf" else "light_fixture"
    fixtures=[x for x in p["objects"]["one"]["shared_parts"][0]["parts"] if x["role"]==lighting_role]
    assert len(fixtures)==1 and fixtures[0]["instance_ref"]=="physical:one"
    if role == "fixed_open_shelf":
        assert fixtures[0]["dimensions"]["length"]["mm"] == dims()["length"]["mm"]
        assert "source:1" in fixtures[0]["count_refs"]
    else:
        assert fixtures[0]["material_note"]["refs"]==["source:1"]
    apply_source_requirements(p,analyze)
    assert sum(x["role"]==lighting_role for x in p["objects"]["one"]["shared_parts"][0]["parts"])==1


@pytest.mark.parametrize("measurement,basis,expected", [
    (41, "scaled_projection", 38), (None, "unresolved", 38),
    (26, "scaled_projection", 26), (25, "source_note_dimension", 25),
])
def test_shared_stock_keeps_source_dimension_and_uses_compatible_nominal(measurement, basis, expected):
    from use_cases.solid_wood import purchased_panel_thickness

    p=parts()
    p["objects"]["one"]["blocks"]=[]
    surface={"dimensions":{"thickness":{"mm":38,"basis":"source_note_dimension","refs":["printed:38"]}}}
    top={"role":"shared_worktop","quantity":1,"dimensions":dims(),"worktop_outline":{"surfaces":[surface]}}
    top["dimensions"]["thickness"]={"mm":None,"basis":"unresolved","refs":[]}
    shelf={"role":"fixed_open_shelf","quantity":1,"dimensions":dims()}
    shelf["dimensions"]["thickness"]={"mm":measurement,"basis":basis,"refs":["native:shelf"]}
    p["objects"]["one"]["shared_parts"]=[{"id":"top","parts":[top]}, {"id":"shelf","parts":[shelf]}]
    text="Countertop and shelf: same butcher block stock"
    row=req(kind="material",scope="located_feature",roles=[top["role"],shelf["role"]],quote=text,quantity=None)
    row=bind_requirements([row],{"source:1":text})[0]
    a={"understanding":{"one":{"source_requirements":[row]}}}
    apply_source_requirements(p,a);apply_source_requirements(p,a)
    resolved=shelf["dimensions"]["thickness"]
    assert resolved["mm"] == expected
    if expected == 38:
        assert "printed:38" in resolved["refs"]
        assert purchased_panel_thickness(resolved,text)["mm"] == 38
        assert resolved.get("measured_mm") == measurement


def test_ambiguous_lighting_carriers_cannot_be_assigned_to_a_random_panel():
    p=parts();row=req(kind="operation",scope="located_feature",roles=["carcass_bottom","led_strip_run"],
        quote="תאורה",value="Integrated lighting",quantity=None)
    row=bind_requirements([row],{"source:1":row["quote"]})[0]
    apply_source_requirements(p,{"understanding":{"one":{"source_requirements":[row]}}})
    assert not any(x["role"]=="light_fixture" for b in p["objects"]["one"]["blocks"] for x in b["parts"])
    assert p["objects"]["one"]["requirement_dispositions"][0]["status"]=="unresolved"



def test_joined_ocr_clause_preserves_all_original_blocks_and_unique_owner_binding():
    evidence={'ocr:p1:b0012':'המדף מעוגל בצד ימין, בצד שמאל - צמוד לעמוד',
              'ocr:p1:b0013':'הקיים במשרד. במדף יש לבצע חריץ עבור גוף',
              'ocr:p1:b0014':'תאורה מובנה.'}
    row=req(kind='operation',scope='located_feature',roles=['fixed_open_shelf','led_strip_run'],
            source_ref='ocr:p1:b0013',quote='במדף יש לבצע חריץ עבור גוף תאורה מובנה',
            value='Groove for integrated lighting',quantity=None)
    bound=bind_requirements([row],evidence)[0]
    assert bound['source_refs']==['ocr:p1:b0013','ocr:p1:b0014']
    assert [b['source_text'] for b in bound['source_quote_binding']['blocks']]==list(evidence.values())[1:]
    # A wrong reference can be rebound only to one exact owned source phrase.
    bound=bind_requirements([dict(row,source_ref='ocr:p1:b0012')],evidence)[0]
    assert bound['source_ref']=='ocr:p1:b0013'
    for changed in [dict(row,quote=row['quote']+' oak'),dict(row,quote='20 mm'),dict(row,source_ref='foreign')]:
        with pytest.raises(ValueError):bind_requirements([changed],evidence)


def test_rebinding_rejects_duplicate_phrases_cross_page_joins_and_changed_numbers():
    row=req(quote='A panel 20 mm',source_ref='ocr:p1:b1',quantity=None)
    for evidence in [
        {'ocr:p1:b1':'unrelated','ocr:p1:b2':row['quote'],'ocr:p1:b3':row['quote']},
        {'ocr:p1:b1':'A panel','ocr:p2:b2':'20 mm'},
        {'ocr:p1:b1':'A panel 120 mm'},
        {'ocr:p1:b1':'A panel 20.5 mm'},
    ]:
        with pytest.raises(ValueError):bind_requirements([row],evidence)


@pytest.mark.parametrize("text,expected", [
    ("כיור", "equipment.sink"), ("כיריים אינדוקציה", "equipment.hob"),
    ("מקרר משרדי", "equipment.refrigerator"), ("תנור אפייה", "equipment.oven"),
    ("מדיח כלים", "equipment.dishwasher"), ("ספק כוח", "lighting.driver"),
    ("תאורה מובנית", "lighting.integrated"), ("פרופיל לד", "lighting.profile"),
    ("חפיפה", "placement.overlap"), ("משרד תיווך", "space.office"),
    ("מדף בין ארונות", "part.inter_block_shelf"),
    ("באספקת המזמין", "scope.client_supplied"),
    ("דוגמה לאישור", "document.sample_approval"),
])
def test_expanded_reference_covers_equipment_lighting_scope_and_context(text,expected):
    assert expected in {r["id"] for r in lookup(text)}


def test_generic_integrated_lighting_does_not_force_an_led_strip():
    ids={r["id"] for r in lookup("תאורה מובנית")}
    assert "lighting.integrated" in ids and "hardware.led_strip" not in ids
    assert "hardware.led_strip" in {r["id"] for r in lookup("פס לד")}


def test_short_unit_aliases_do_not_parse_cable_or_profile_as_litres():
    assert "dimension.litre" not in {r["id"] for r in lookup("חריץ כבל פרופיל דיפיוזר")}
    assert "dimension.litre" in {r["id"] for r in lookup("נפח 20 ל׳")}


def test_reference_context_keeps_unknown_source_and_separate_semantic_categories():
    from use_cases.manufacturing_lexicon import relevant_context, MAX_CONTEXT_TERMS
    ctx=relevant_context("כיור באספקת המזמין עם תאורה מובנית וכבל")
    assert {"equipment","scope","lighting"} <= set(ctx["taxonomy"])
    assert len(ctx["terms"]) <= MAX_CONTEXT_TERMS == ctx["audit"]["limit"]
    assert "unknown" in ctx["policy"] and "scope" in ctx["policy"]
    source="ZXQ חדש כיור באספקת המזמין"
    rows=[{"input_payload":{"object":{"object_id":"one"},"evidence":{"ocr_blocks":[{"block_ref":"q","text":source}]}}}]
    assert source_ledger(rows,["one"])["one"]["q"] == source
