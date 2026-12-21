"""Production seam tests. No live OCR, agent, database or catalog."""
from agents.document_scale import BASE, page_profile, finish_profile, printed_reading
from agents.anthropic_adapter import extract_detection_document_dimension_unit_profile, infer_detection_v5_bare_dimension_unit
from tools.estimation_document_components import _note_dimensions, bind
from use_cases.estimation_envelope import apply_envelopes, read_envelope
from use_cases.estimation_purchase_audit import purchase_audit
from use_cases.cycle_facts.references import _quote_tokens


def note(text, ref="one"):
    return dict(id=ref, kind="dimension", polarity="required", scope="located_feature",
                roles=["carcass_side"], quote=text, source_ref=ref)


def test_page_before_crop_and_no_vote_again():
    profile = extract_detection_document_dimension_unit_profile({"pages":[
        dict(page_number=1, markdown="Общая ширина: 1 380 миллиметров\nМатериал толщиной 2 см")] ,
        "length_aliases": {**BASE, "миллиметров":"mm"}})
    assert profile["unit"] == "mm"
    assert finish_profile(profile, ["cm"]) == profile
    assert printed_reading("35 ס״מ", BASE) == ("35", "cm")
    assert _quote_tokens("- ширина 800 мм") == _quote_tokens("ширина 800 мм")
    assert _quote_tokens("- 200 мм") != _quote_tokens("200 мм")


def test_full_page_statistics_and_conflicting_votes():
    blank = dict(unit="unknown",status="no_explicit_document_unit")
    facts = [dict(text=t, page_number=1, fact_id=str(i), bbox=dict(top_left_x=i*15,top_left_y=1,
                  bottom_right_x=i*15+10,bottom_right_y=10)) for i,t in enumerate(["125", "1 400", "2250"])]
    assert page_profile(blank, facts, BASE, infer_detection_v5_bare_dimension_unit)["unit"] == "mm"
    assert finish_profile(blank, ["mm","cm"])["unit"] == "unknown"
    assert finish_profile(blank, ["cm"])["unit"] == "cm"


def test_whole_and_return_never_multiplied():
    req = [note("общая ширина: 1 500 мм"),note("глубина шкафа: 70 см"),note("высота: 2 600 мм"),
           note("высота ниши: 185 мм"), note("глубина боковой секции: 400 мм"),
           note("ширина основной части: 1 100 мм")]
    a = {"objects":{"x":{"planner":{"blocks":[dict(id=k,basis="visible_front_band",positions=[1,2],
         appearances=[dict(view_id=k)]) for k in ("a","b")]}}}, "islands":{"a":"Front elevation","b":"Section"},
         "understanding":{"x":{"source_requirements":req}}}
    blocks = [dict(block_id=k,measurements={}) for k in ("a","b")]
    apply_envelopes(a, {"objects":{"x":{"blocks":blocks}}})
    assert {k:r["value_mm"] for k,r in blocks[0]["measurements"].items()} == dict(width=1500,height=2600,depth=700)
    assert not blocks[1]["measurements"]
    assert read_envelope(req+[note("высота: 2 800 мм")])["conflicts"] == {"height":[2600,2800]}


def test_scoped_composite_note_and_counted_group():
    q = "ширина: 600 мм, глубина: 360 мм"
    notes = [dict(source_ref="s",quote=q,axis=a,number=n,unit="mm") for a,n in [("length",600),("width",360)]]
    sizes, problems = _note_dimensions(notes, "o", [], {}, {"o":{"s":q}}, {})
    assert not problems and sizes["length"]["mm"]==600 and sizes["width"]["mm"]==360
    obs = dict(id="a", object_id="o",role="fixed_open_shelf",source=dict(view_id="front", page=1,
               quantity_basis="visible_count", quantity=5, evidence="Five fixed shelves",bbox_normalized=[.1,.2,.9,.7]))
    raw = dict(components=[dict(object_id="o",role=obs["role"],surfaces=[dict(observation_ids=["a"],dimension_notes=notes)])])
    result = bind(raw,{"a":obs},{"o":{"s":q}})
    assert result["components"][0]["quantity"]==5
    obs["source"]["evidence"]="pull-out shelf"
    assert not bind(raw,{"a":obs},{"o":{"s":q}})["components"]


def test_net_cut_split_and_reverse_stock_check():
    mat = dict(requirement_id="m",family="mdf_hdf",specification={"thickness_mm":18},part_sources=[dict(part_id="a")])
    facts = {"o":dict(materials=[mat],parts=[dict(part_id="a",material_requirement_id="m",quantity=3)])}
    rep = {"objects":{"o":{}}}
    rows=[dict(part_id="a",material_requirement_id="m",object_id="o",quantity=n) for n in (1,2)]
    lines=[dict(candidate_id="company-offer:one",allocations=rows)]
    catalogs = dict(items=[dict(company_material_id="u",specifications={"thickness_mm":18})],
                    offers=[dict(offer_id="one",company_material_id="u")])
    assert not purchase_audit(rep,facts,lines,catalogs)["issues"]
    rows[0]["quantity"]=2
    rows.append(dict(material_requirement_id="bad", object_id="o"))
    mat["specification"]["thickness_mm"]=19
    assert {i["reason"] for i in purchase_audit(rep,facts,lines,catalogs)["issues"]}=={
        "excess_cut_quantity","purchase_without_demand","stock_differs"}


def test_material_demand_keeps_shelf_count_and_explicit_finish():
    from tests.test_estimation_cb_material_demand import _build, _part, _finish
    req = dict(_finish("полки, шпон дуба"), roles=["fixed_open_shelf"])
    row = _part("fixed_open_shelf", quantity=6, shelf_mounting="casework", manufacturing_requirements=[req])
    row["dimensions"]["thickness"] = dict(mm=17, basis="construction_assumption", refs=[])
    facts = _build([row], {"mdf_hdf","plywood"}, quantity=2)
    sheet = next(m for m in facts["materials"] if m.get("family") == "mdf_hdf")
    spec = sheet["specification"]
    assert (spec["thickness_mm"], spec["species"], spec["surface"]) == (18,"oak","veneer_two_sided")
    assert facts["parts"][0]["quantity"] == 12


def test_settled_shelf_needs_no_thickness_retry():
    from tests.test_estimation_document_components import resolver_case, measured_group
    stages = []
    def invoke(stage, request, validate):
        stages.append(stage)
        return validate({"components":[measured_group([100,100,900,120])]})
    result = resolver_case(invoke)
    assert len(stages) == 1 and result["audit"]["corrective_calls"] == 0
