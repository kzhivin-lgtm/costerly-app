"""Offline integration guard for local evidence, parts and cost reconciliation."""
from copy import deepcopy

import numpy as np
import pytest

from tests.test_labor91_geometry import add_block, field, sample_input, signed
from tools.replay_labor941 import check_stage
from use_cases.labor9 import casework_vectors, measured_case, source_requirements
from use_cases.labor9.labor91 import geometry_input, parts_check


@pytest.mark.parametrize("text", [
    'עומק הארון 20 ס"מ כולל דלתות',
    "Глубина шкафа 20 см включая двери",
    "Cabinet depth 20 cm including doors",
])
def test_cabinet_depth_is_not_a_door_dimension(text):
    assert source_requirements.target(text) == ("matching", "cabinet_depth")
    row = measured_case.depth_note(["p2 "+text, "p1 Cabinet depth 450 mm"], {2})
    assert row["value_mm"] == 200 and row["includes_fronts"]
    assert measured_case.depth_note(["p2 "+text, "p2 Cabinet depth 450 mm"], {2}) is None


@pytest.mark.parametrize("text", ["Cabinet depth 400", "Cabinet depth up to 400 mm", "Door depth 40 mm"])
def test_no_implicit_cabinet_depth(text):
    assert measured_case.depth_note(["p3 "+text], {3}) is None


def test_diagonal_requires_an_aligned_stroke():
    lines = [(2, 10, 2, 30), (10, 6, 40, 6)]
    marks = set()
    casework_vectors._register_slashes([(2, 9.65), (40.3, 6), (2, 31), (12, 12)], lines, marks)
    assert marks == {(2, 9.65), (40.3, 6)}
    assert lines == [(2, 9.65, 2, 30), (10, 6, 40.3, 6)]


def test_dangling_part_on_an_otherwise_valid_owner():
    item = dict(parts=[dict(role="carcass_side", part_id="a", quantity=2)],
                element_links={"unit": dict(scope="make", role="storage", status="linked", part_ids=["a","b"])})
    assert parts_check.composition_check(item)["gaps"] == [
        dict(element="unit", part_ids=["b"], reason="dangling_part_link")]
    assert not parts_check.composition_check(dict(parts=[]))["complete"]


@pytest.mark.parametrize("mode,roles", [
    ("cabinet", ["hinge", "door_front", "carcass_back"]),
    ("drawers", ["drawer_bay_divider", "drawer_front"]),
    ("niche", ["hinge", "cabinet_shelf", "fixed_panel", "door_front"]),
])
def test_loss_before_ids_reaches_the_cost_audit(monkeypatch, mode, roles):
    data = sample_input()
    data["source"].update(run="run", document="pdf", package="packet")
    data["evidence"]["labels"] = []
    data["views"]["v"] = dict(page=1)
    data["feature_links"] = {}
    add_block(data, "case", "cabinet", width=800, height=750, depth=480)
    data["blocks"]["case"]["basis"] = "registered_run"
    if mode=="niche":
        data["assumptions"]["case.depth"] = dict(working=480, unit="mm", basis="caption",
            details=dict(recipe="shelved_niche", shelves=None, refs_for_parts=["note"]))
    elif mode=="drawers":
        for i in range(2):
            field(data, "case", str(i), "drawer", [i*100,0,(i+1)*100,80], motion="pull_out")
    else:
        field(data, "case", "front", "door", [0,0,180,200], motion="hinged")
    monkeypatch.setattr(geometry_input, "build", lambda x: signed(deepcopy(x)))
    tape = dict(reference_position_id="edge", family_id="tape", family_code="edge_banding",
                canonical_name="PVC edge band, 0.8 mm, up to 24 mm wide",display_label="PVC Edge Banding",
                specifications=dict(width=24,thickness=0.8,width_thickness=dict(width_mm=24,thickness_mm=0.8)),
                supply_formats=[dict(supply_format_id="roll",purchase_unit="roll",minimum_purchase_quantity=1,
                    purchasable_dimensions=dict(width_mm=24,length_mm=50000,thickness_mm=.8))],
                prices=[dict(effective_from="2020-01-01",status="active",model_price_id="price",material_id="edge",market_code="IL",currency="ILS",
                             price_typical=1,price_low=.5,price_high=2,unit="m",price_scope="material_only")])
    pricing = dict(catalog=dict(company_id="company", families=["plywood","hardware_hinge","edge_banding"],
                                catalogs=dict(reference_positions=[tape],
                                    material_families=[dict(family_id="tape",family_code="edge_banding",active=True)],
                                    material_pricing_policies=[dict(family_id="tape",active=True,
                                        purchase_format_policy="not_required",
                                        pricing_key_attribute_codes=["width_thickness"])])), settings=dict(production_monthly_hours=160, vat_percent=18),
                   monthly={}, machinery={}, hourly_rate=100)
    base, changes = check_stage(data, {}, company="company", pricing=pricing, roles=roles)
    assert not base["incomplete"] and set(changes)==set(roles)


@pytest.mark.parametrize("label", ["Door", "דלת", "Дверь"])
@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize("grouped",[False,True])
def test_same_leaf_inventory_after_body_confirmation(label, confirmed, grouped):
    import numpy as np
    from use_cases.labor9.drawing_evidence import Evidence

    boxes = {"unit":[0,0,1000,1000], "L":[0,0,500,920], "R":[500,0,1000,920]}
    dims = {"width":("unit","x",0,100), "height":("unit","y",0,200),
            "inner":("unit","y",4,184), "left":("L","x",1,50), "right":("R","x",50,99)}
    if grouped:
        boxes.pop("R")
        boxes["L"]=[0,0,1000,920]
        dims["right"]=("L","x",50,99)
        dims["subtotal"]=("L","x",1,99)
    elements = [dict(id=k, name="Cabinet" if k=="unit" else label, kind="panel",
                     scope="make", regions=[dict(view="v",box=b)]) for k,b in boxes.items()]
    spans = {k:dict(axis=a,lo=l,hi=r,mm=(r-l)*10,view="v") for k,(_,a,l,r) in dims.items()}
    measurements = [dict(id=k,element=d[0],status="usable") for k,d in dims.items()]
    z = dict(effective=dict(elements={"cabinet":"unit"}, dimensions={}, parents={}, observed_elements={}),
             element_decisions={k:dict(family="cabinet" if k=="unit" else "unknown", scope="make",
                hold=None, possible_same_as=[], evidence={}) for k in boxes},
             roles={"v":"elevation"}, vector_evidence=dict(spans=spans), source_scope={},
             measurements={k:dict(status="unresolved") for k in dims})
    evidence = dict(sheet_text=["p3 Cabinet depth 45 cm including doors"],
                    readings=[[k,["v"],str(s["mm"]),s["mm"],[],None] for k,s in spans.items()],
                    labels=[["a","v",[220,300,300,350],label],["b","v",[710,310,780,340],label]])
    obj = Evidence(dict(media=[],evidence=evidence),dict(elements=elements,measurements=measurements),z)
    obj.grays["v"] = np.zeros((200,100))
    if confirmed:
        assert obj.bind("cabinet","height",2000,["height"],"existing")
    measured_case.register(obj,{"v":dict(clip=[0,0,100,200],page=3)})
    if grouped:
        assert len(obj.facts["cells"]["door.L"])==2
        assert obj.facts["choices"]["door.L.count"]["working"]==2
        assert obj.ledger["subtotal"]["status"]=="unresolved"
        assert [obj.e["dimensions"][c["width_ref"]]["mm"] for c in obj.facts["cells"]["door.L"]]==[490,490]
        return
    assert set(obj.facts["cells"]) == {"door.L","door.R"}
    assert obj.e["dimensions"]["cabinet.depth"]["mm"] == 450
    assert obj.e["dimensions"]["door.R.front_width"]["mm"] == 490
    assert obj.facts["cells"]["door.R"][0]["motion"] == "unknown"
    if confirmed:
        assert obj.e["dimensions"]["cabinet.height"]["evidence_method"] == "existing"


def test_slash_cut_by_crop_still_requires_an_inside_dimension_line():
    pdf = casework_vectors.pdf
    with pdf.open() as doc:
        page = doc.new_page(width=200, height=100)
        for y in (20, 40):
            page.draw_polyline([(9, y+1), (10, y), (11, y-1)])
        page.draw_line((10.4,20), (160,20))
        clip = pdf.Rect(10.2, 0, 190, 100)
        png = page.get_pixmap(matrix=pdf.Matrix(1.5,1.5), clip=clip).tobytes("png")
        pack = dict(media=[dict(view="v", page=1, sha256=casework_vectors.lab.digest(png))],
                    evidence=dict(labels=[], readings=[]))
        frame = dict(frame=list(clip), source_size=[200,100], page=1, rotate=0)
        view = casework_vectors.extract(doc, pack, dict(crop_frames={"v":frame}))["v"]
        assert view["ticks"] == [(10,20)]
        assert not view["strokes"]


@pytest.mark.parametrize("second,conflict", [("elevation",False), ("plan_view",False), ("elevation",True)])
def test_labelled_elevation_with_a_second_view(second, conflict):
    from use_cases.labor9.drawing_evidence import Evidence

    def element(key, kind, left, right):
        regions = [dict(view="outside", box=[left,0,right,1000])]
        if key=="body":
            regions.append(dict(view="inside", box=[0,0,1000,1000]))
        return dict(id=key, kind=kind, name=kind, scope="make", regions=regions)

    elements = [element("body","storage",0,1000),element("left","door",0,500),element("right","door",500,1000)]
    records = {e["id"]:dict(family=e["kind"],scope="make",hold=False,possible_same_as=False) for e in elements}
    labels = [("a","outside",[50,100,120,150],"Door"),("b","outside",[710,100,810,150],"Door")]
    if conflict:
        labels += [("c","inside",[80,100,150,150],"Door"),("d","inside",[720,100,820,150],"Door")]
    spans, proposals, readings = {}, [], []
    for key,owner,axis,lo,hi in [("w","body","x",0,100),("h","body","y",0,200),
                                  ("x","left","x",0,50),("y","right","x",50,100),
                                  ("z","body","y",10,185)]:
        v = "inside" if key=="z" else "outside"
        spans[key] = dict(view=v, axis=axis, mm=(hi-lo)*10,lo=lo,hi=hi)
        proposals.append(dict(id=key, element=owner,status="usable"))
        readings.append([key,[v],"",spans[key]["mm"]])
    data = dict(effective=dict(elements={"storage":"body"},dimensions={}),element_decisions=records,
                measurements={k:dict(status="unresolved") for k in spans},vector_evidence=dict(spans=spans),
                roles=dict(inside=second,outside="elevation"))
    ev = Evidence(dict(media=[],evidence=dict(readings=readings,labels=labels,sheet_text=[])),
                  dict(elements=elements,measurements=proposals),data)
    ev.grays["outside"] = np.zeros((200,100))
    measured_case.register(ev, {k:dict(page=1, clip=[0,0,100,200]) for k in data["roles"]})
    if conflict:
        assert not ev.e["dimensions"]
    else:
        assert ev.e["dimensions"]["storage.width"]["mm"]==1000
        assert ev.e["dimensions"]["storage.height"]["refs"]==["h"]
        assert ev.ledger["z"]["status"]=="unresolved"


@pytest.mark.parametrize("other_top,expected", [(260, ["top"]), (160, [])])
def test_inside_caption_beats_proximity_but_not_a_second_inside_claim(other_top,expected):
    import base64
    from io import BytesIO
    from PIL import Image, ImageDraw
    from use_cases.labor9 import element_resolution

    image = Image.new("L",(200,200),255)
    ImageDraw.Draw(image).rectangle((85,32,115,39),outline=0)
    png = BytesIO()
    image.save(png,"PNG")
    pack = dict(evidence=dict(labels=[("label","v",[400,140,600,220],"Shelf")],readings=[]),
                media=[dict(view="v",png=base64.b64encode(png.getvalue()))])
    elements = [dict(id=k,name="Shelf",kind="fixed shelf",scope="make",evidence="Shelf",
                     regions=[dict(view="v",box=[100,y,900,y+150])])
                for k,y in (("top",80),("bottom",other_top))]
    z = dict(effective=dict(elements={},dimensions={}),source_scope={"top":"review","bottom":"review"},
             measurements={},claims={})
    element_resolution.resolve(pack,dict(elements=elements,measurements=[]),dict(held={},roles={}),z)
    assert [k for k,r in z["element_decisions"].items() if r["evidence"]["captions"]] == expected


def test_grouped_shelves_count_distinct_levels_without_duplicate_ocr_words():
    rows = measured_case._shelf_rows([("upper",[25,50,75,90]),("upper_word",[40,55,71,80]),
                                      ("lower",[25,175,75,210]),("lower_word",[40,180,71,205])])
    assert rows==["upper","lower"]


def test_checked_quantity_for_grouped_shelves_uses_levels():
    from use_cases.labor9.labor91 import expectations
    data = sample_input()
    add_block(data,"storage","wardrobe",width=1300,height=2200,depth=470)
    bays = [{"elements":["a"]},{"elements":["b"],"levels":{"b":["top","bottom"]}}]
    data["assumptions"]["storage.shelf_bays"] = dict(details=dict(bays=bays))
    block = dict(data["blocks"]["storage"],fields={})
    rules = expectations.expected(data,dict(blocks={"unit":block}))
    assert [r["quantity"] for r in rules if r["role"]=="cabinet_shelf"]==[3]
