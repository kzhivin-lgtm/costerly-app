"""A drawing label is free text. The dimensions and the assembly must survive its renaming."""
from copy import deepcopy

import pytest

from use_cases.labor9 import lab, element_resolution, general_resolution, drawing_evidence


def sample():
    ev = dict(item="obj", quantity=1, views=[dict(view="v", page=1)], labels=[], sheet_text=[],
              readings=[[f"M{i}", ["v"], str(n), n, [0,0,1,1], "ocr"]
                        for i,n in enumerate((2200, 800, 800, 400, 600, 30, 42),1)])
    def item(ref, kind, parent="", scope="make"):
        i = int(ref[-1])
        return dict(ref=ref, kind=kind, name="unrelated", parent=parent, scope=scope,
                    evidence="", regions=[dict(view="v", box=[i*50,5,i*50+40,800])])
    raw = dict(views=[dict(view="v",projection="Front elevation",content="Exterior")],
               elements=[item("k1","cabinet"),item("k2","drawer_module","k1"),
                         item("k3","drawer_module","k1"),item("k4","appliance","k1","host")],
               requirements=[dict(element="k2", requirement="oak", evidence="")],
               production=[dict(element="k2",view="v",box=[100,5,140,800],role="wall_mount",
                                finish="unclear",group="",source="",evidence="")],
               measurements=[dict(ids=[f"M{i}"],element=f"k{n}",axis=a,purpose=p,status="usable",basis="")
                            for i,(n,a,p) in enumerate([
                                (1,"width","overall"),(2,"width","overall"),(3,"width","overall"),
                                (2,"height","overall"),(1,"width","section"),(1,"height","clearance"),
                                (1,"height","level")],1)])
    return ev,raw


def test_response_contract_uses_controlled_fields():
    fields=lab.schema()["properties"]
    item=fields["elements"]["items"]["properties"]
    size=fields["measurements"]["items"]["properties"]
    assert "drawer_module" in item["kind"]["enum"]
    assert "height" in size["axis"]["enum"] and "section" in size["purpose"]["enum"]
    assert "role" not in size


def resolve(ev, raw):
    result=lab.expand(raw,ev)
    rev=dict(roles={"v":"elevation"}, actions={}, held=[])
    pack=dict(evidence=ev,media=[])
    z=general_resolution.initial(pack,result,rev)
    element_resolution.resolve(pack,result,rev,z)
    drawing_evidence.Evidence(pack,result,z).direct_assignments()
    return result,z


def test_identity_and_sizes_are_independent_of_words():
    ev,raw=sample()
    before=deepcopy(raw)
    result,z=resolve(ev,raw)
    assert raw==before and lab.expand(result,ev)==result
    assert result["production"][0]["element"]==result["requirements"][0]["element"]=="E2"
    assert z["source_scope"]==dict(E1="make", E2="make", E3="make", E4="host")
    e=z["effective"]
    assert e["parents"]=={"drawers.E2":"cabinet.E1","drawers.E3":"cabinet.E1"}
    sizes={k:r["mm"] for k,r in e["dimensions"].items()}
    assert sizes=={"cabinet.E1.width":2200,"drawers.E2.width":800,
                   "drawers.E3.width":800,"drawers.E2.height":400}
    for row in raw["elements"]:
        row.update(name="drawer unit height",evidence="drawer unit height")
    assert resolve(ev,raw)[1]["effective"]["dimensions"]==e["dimensions"]


def test_plan_and_caption_cannot_replace_the_registered_parent_graph():
    ev,raw=sample()
    ev["views"].append(dict(view="p",page=1))
    raw["views"].append(dict(view="p",projection="Top view",content="Exterior"))
    raw["elements"][0].update(name="Cabinet with drawer, not an appliance",kind="wardrobe")
    raw["elements"][0]["regions"].append(dict(view="p",box=[0,0,900,500]))
    result=lab.expand(raw,ev)
    assert result["elements"][0]["source_name"]==raw["elements"][0]["name"]
    pack=dict(evidence=ev,media=[])
    rev=dict(roles={"v":"elevation","p":"plan_view"}, actions={}, held=[])
    z=general_resolution.initial(pack,result,rev)
    assert "assembly" not in z
    assert z["effective"]["parents"]["drawers.E2"]=="wardrobe.E1"
    assert set(z["effective"]["parents"].values())<=z["effective"]["elements"].keys()


@pytest.mark.parametrize("parent",["k2","bad","?"])
def test_bad_link_cannot_create_an_independent_box(parent):
    ev,raw=sample()
    raw["elements"][1]["parent"]=parent
    _,z=resolve(ev,raw)
    assert z["source_scope"]["E2"]=="review"
    assert z["source_scope"]["E3"]=="make"
    assert z["effective"]["dimensions"]["drawers.E3.width"]["mm"]==800


def test_only_the_disputed_axis_is_held():
    ev,raw=sample()
    raw["measurements"][4].update(element="k2",purpose="overall")
    _,z=resolve(ev,raw)
    assert "drawers.E2.width" not in z["effective"]["dimensions"]
    assert z["effective"]["dimensions"]["drawers.E2.height"]["mm"]==400
    assert z["effective"]["dimensions"]["drawers.E3.width"]["mm"]==800


def test_unknown_ref_does_not_steal_an_assigned_size():
    ev, raw = sample()
    raw["measurements"][1]["element"] = "E1"  # coincides only after ID issuance
    result, z = resolve(ev, raw)
    assert result["measurements"][1]["status"] == "unresolved"
    assert z["effective"]["dimensions"]["drawers.E3.width"]["mm"] == 800
    assert "drawers.E2.width" not in z["effective"]["dimensions"]


def test_work_on_existing_host_is_not_supply_of_the_host():
    ev,raw=sample()
    raw["elements"][1].update(kind="wall_panel",parent="k4")
    raw["elements"][3].update(kind="opening")
    result,z=resolve(ev,raw)
    assert result["elements"][1]["parent"]=="E4"
    assert z["source_scope"]["E4"]=="host"
    assert "E4" not in z["effective"]["elements"].values()
    assert "cladding.E2" not in z["effective"]["parents"]
    assert z["effective"]["dimensions"]["cladding.E2.width"]["mm"]==800


def test_review_uses_the_same_axis_vocabulary_as_understanding():
    from use_cases.labor9 import group_review
    ev,raw=sample()
    before=lab.expand(raw,ev)
    edit=dict(kind="role", target="M4", value="overall/depth", view="v", reason="section view")
    result=group_review.apply(before,ev,[edit])
    assert result["measurements"][3]["role"]=="depth"
    assert result["measurements"][3]["axis"]=="depth"
    with pytest.raises(ValueError):
        group_review.apply(before,ev,[dict(edit,value="module length")])
    assert before["measurements"][3]["axis"]=="height"


@pytest.mark.parametrize("kind", ["slab","opening","appliance","section","finish","drawer_module","other"])
def test_non_body_never_defaults_to_a_carcass(kind):
    from use_cases.labor9.labor91 import parts
    block=dict(family="standard", roots=["E"], issues=[],fields={},
               envelope={axis:dict(mm=value) for axis,value in zip(lab.AXES,(1600,600,300,20))})
    g=dict(elements={"E":dict(proposal=dict(typed=True,kind=kind))})
    assert not parts._recipe(g,block)
    assert "unsupported_construction" in block["issues"]


def test_only_overlapping_ocr_fragments_of_the_same_label_are_merged():
    from use_cases.labor9.dimension_repeats import printed_fragments
    ev=[("all",["v"],"1 600",1600,[10,50,90,75],"a"),
        ("digit",["v"],"1",1,[10,50,20,75],"b"),
        ("tail",["v"],"600",600,[30,50,90,75],"b"),
        ("other",["v"],"600",600,[130,50,190,75],"b"),
        ("next",["w"],"1.600",1.6,[10,50,90,75],"b")]
    claims={k:dict(status="usable") for k,*_ in ev}
    assert printed_fragments(ev,claims)=={"digit":"all","tail":"all"}
    assert not printed_fragments(ev[:2]+ev[3:],claims)


@pytest.mark.parametrize("axis",["width","height"])
def test_chain_requires_a_complete_run_on_one_view(axis):
    from use_cases.labor9.dimension_lines import section_owners
    def box(a,b):
        return [a,40,b,55] if axis=="width" else [40,a,55,b]
    def unit(a,b,parent="root"):
        return dict(scope="make",kind="section",parent=parent,regions=[dict(view="v", box=box(a,b))])
    els=dict(root=unit(0,1000,""),a=unit(0,300),b=unit(300,700),c=unit(700,1000))
    claims={k:dict(status="usable",element=k,purpose="section",axis=axis) for k in "abc"}
    ledger={k:dict(status="unresolved") for k in claims}
    rows=[[k,["v"],str(n),n,box(c-10,c+10),"ocr"] for k,c,n in zip("abc",(150,500,850),(300,400,300))]
    def resolve_line(readings):
        return section_owners(dict(readings=readings), claims, els, ledger)
    inferred, totals=resolve_line(list(reversed(rows)))
    assert inferred==set("abc") and totals["root",axis]=={1000:["a","b","c"]}
    assert not resolve_line(rows[:2])[1]
    assert not resolve_line(rows[::2])[1]
    els["b"]=unit(210,750)
    inferred, totals=resolve_line(rows)
    assert inferred==set("abc") and not totals
    els["b"]=unit(0,800)
    assert "b" not in resolve_line(rows)[0]
    for claim in claims.values():
        claim.update(element="root")
    assert resolve_line(rows)[1]["root",axis]=={1000:["a","b","c"]}
    rows[1][4]=box(250,290)
    assert not resolve_line(rows)[1]


def test_detached_depth_note_only_for_the_unambiguous_object():
    from use_cases.labor9.detection_input import scoped_depth
    rows=[dict(text="Глубина конструкции — 360 мм.",view_ids=[],
               bbox=dict(top_left_x=0,top_left_y=0,bottom_right_x=800,bottom_right_y=35))]
    m=[dict(value_mm=360,view_ids=["v"])]
    assert scoped_depth(rows,m,{"v"},2)==["p2 "+rows[0]["text"]]
    assert not scoped_depth(rows,m+[dict(value_mm=360,view_ids=["w"])],{"v"},2)
    assert not scoped_depth(rows,[],{"v"},2)


def test_total_across_units_only_conflicts_with_the_wrong_axis():
    from use_cases.labor9.dimension_lines import section_owners
    els={k:dict(scope="make",kind="cabinet",parent="",regions=[dict(view="v",box=[x,0,x+w,400])])
         for k,x,w in (("a",0,300),("b",300,400),("c",700,300),("all",0,1000))}
    claims={k:dict(status="usable",element=k,purpose="section",axis="width") for k in "abc"}
    claims.update(total=dict(claims["a"],purpose="overall"),other=dict(claims["a"],purpose="overall"))
    rows=[[k,["v"],str(n),n,[c-10,y,c+10,y+10],"ocr"]
          for k,n,c,y in (("a",300,150,0),("b",400,500,0),("c",300,850,0),
                          ("total",1000,500,80),("other",995,500,100))]
    for owner in ("all","a"):
        ledger={k:dict(status="unresolved") for k in claims}
        claims["total"]["element"]=owner
        section_owners(dict(readings=rows),claims,els,ledger)
        assert {k for k,c in ledger.items() if c["status"]=="conflicting"}==({"total"} if owner=="a" else set())


def test_explicit_carcass_finish_uses_its_owner_without_spreading_to_slab():
    from use_cases.labor9.source_requirements import extract
    from use_cases.labor9.labor91 import parts
    def packet(*notes, extra_body=False):
        elements={k:dict(role=k+".E",proposal=dict(typed=True)) for k in ("cabinet","slab")}
        if extra_body:
            elements["base"]=dict(role="base.E3",proposal=dict(typed=True))
        route=dict(scenarios={"cabinet":dict(roots=elements,members={},feature_refs=[],requirement_ids=[])},item_features={})
        p=dict(elements=elements,evidence=dict(sheet_text=notes,labels=[],context=[]))
        p["source_requirements"]=extract(p,route)
        return p
    quote="Отделка конструкции — шпон дуба."
    g=packet(quote)
    _,req=parts.assembly_veneer(g)
    assert req["element_ids"]==["cabinet"]
    assert parts.registered_stock(g)["carcass"]["mm"]==18
    for ambiguous in (packet(quote,extra_body=True), packet("Шпон дуба."),
                      packet(quote,"Отделка конструкции — акрил."), packet("Отделка фасадов — шпон дуба.")):
        assert not parts.assembly_veneer(ambiguous)
        assert "carcass" not in parts.registered_stock(ambiguous)
