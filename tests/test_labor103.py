"""Source conservation through the public Calculation boundaries."""
from copy import deepcopy
import pytest

from use_cases.labor9 import lab, group_review


def sample():
    data = dict(views=[dict(view="a"), dict(view="b")], readings=[["M1"], ["M2"], ["M3"]])
    raw = dict(views=[dict(view=v, projection="Side view", content="Interior") for v in "ab"],
               elements=[dict(id=k, regions=[], parent="") for k in "AB"], requirements=[],
               measurements=[dict(ids=["M1", "M2"], element="A", role="width", status="usable", basis=""),
                             dict(ids=["M3"], element="B", role="height", status="usable", basis="")])
    return data, raw


@pytest.mark.parametrize("change", [dict(element="B"), dict(role="height"), dict(status="rejected")])
def test_dispute_only_affects_disputed_mark(change):
    data, raw = sample()
    raw["measurements"].append(dict(raw["measurements"][0], ids=["M2"], **change))
    before = deepcopy(raw)
    result = lab.expand(raw, data)
    assert raw == before
    assert [(r["id"], r["element"], r["status"]) for r in result["measurements"]] == [
        ("M1", "A", "usable"), ("M2", "?", "unresolved"), ("M3", "B", "usable")]
    assert lab.expand(result, data) == result
    raw["measurements"].reverse()
    assert result == lab.expand(raw, data)


def test_repeated_duplicate_is_not_a_second_measurement():
    data, raw = sample()
    raw["measurements"].insert(0, dict(raw["measurements"][0], ids=["M1", "M2"], status="duplicate", role="repeat"))
    raw["measurements"].append(dict(raw["measurements"][1], ids=["foreign"]))
    result = lab.expand(raw, data)
    assert [r["id"] for r in result["measurements"]] == ["M1","M2","M3"]
    assert all(r["status"] == "usable" for r in result["measurements"])
    assert result["uncertainties"]


def test_orphan_and_missing_view_are_local():
    data, raw = sample()
    raw["views"].pop()
    raw["requirements"].append(dict(element="missing", requirement="oak", evidence=""))
    raw["measurements"][1]["element"] = "missing"
    result = lab.expand(raw, data)
    assert result["views"][1]["content"] == "Unknown"
    assert result["requirements"][0]["element"] == "?"
    assert result["measurements"][2]["status"] == "unresolved"
    assert result["measurements"][0]["status"] == "usable"


def test_missing_alone_is_never_a_model_conflict():
    p = dict(readings={}, elements={"A":dict(proposal=dict(scope="make"),source_observations=["v"])})
    entry = dict(result=dict(stages=dict(packet=p)))
    item = dict(parts=[], labor10_resolution=dict(questions=[dict(reason="unbound_candidate",refs=["m"])]),
                composition_check=dict(gaps=[dict(reason="missing_part"),dict(reason="unresolved_component",element="A")]))
    assert not group_review.needs_review(entry, item)
    item["labor10_resolution"]["questions"].append(dict(reason="depth_conflict", refs=["x", "y"]))
    assert group_review.needs_review(entry, item)


def test_plain_dimensions_are_not_offsets_or_a_second_proof():
    from use_cases.labor9.element_resolution import declarations
    ev = dict(readings=[[k, ["a"], "550", 550, [], None] for k in ("M1", "M2", "M3")])
    raw = dict(elements=[dict(id="A", regions=[])],
               measurements=[dict(id=k, element="A", role=r, status="usable")
                             for k,r in zip(("M1","M2","M3"), ("depth","shelf width","height offset"))])
    z=dict(measurements={row[0]:dict(status="unresolved") for row in ev["readings"]})
    records = {"A":dict(declared=[])}
    declarations(ev, raw, z, records)
    assert records["A"]["declared"] == [dict(axis="depth", mm=550, refs=["M1"], status="explicit")]


def test_conflicting_depth_is_not_replaced_by_generic_depth():
    from use_cases.labor9.labor91.geometry import _envelope
    dims = {"a."+axis:dict(element="A",role=axis,mm=value,status="confirmed",refs=[axis])
            for axis,value in (("width",1100),("height",2000))}
    g = dict(elements={"A":dict(role="a",declared=[dict(axis="depth", mm=mm, status="conflicting")
                                                  for mm in (500,850)])},blocks={"block":{}},
             dimensions=dims, assumptions={},confirmed_bindings=set(dims))
    issues=[]
    res=_envelope(g,dict(family="cabinet",roots=["A"]),{}, {},issues)
    assert set(res)=={"width","height"}
    assert "conflicting_depth" in issues


def test_front_does_not_require_caption_or_second_textual_evidence():
    from use_cases.labor9 import front_ai
    boxes={"a":[0,0,50,40], "b":[0,40,50,90]}
    frames={"v":dict(boxes=boxes,labels=set())}
    obs=[dict(view="v",role="fixed_panel",layer="Exterior",motion="fixed",label="",cue="",
              contour=key,box=[]) for key in boxes]
    result=front_ai.validate(dict(observations=obs),frames)
    assert not result["rejected"] and len(result["observations"])==2
    assert result["panel_contours"]["v"]["boxes"]==boxes
    assert "panel_contours" not in front_ai.validate(dict(observations=obs[:1]),frames)


def test_conflict_cannot_partially_mutate_geometry():
    from use_cases.labor10 import resolution
    p=dict(elements={"A":{"evidence":{}}}, observations={}, views={"v":dict(page=1)},
           resolution=dict(questions=[],decisions={}), pending=dict(claims=["A"]),
           readings={"M":dict(source_mm=500,decision=dict(status="unresolved"))},
           dimensions={"cabinet.A.depth":dict(mm=850)})
    before=deepcopy(p)
    resolution._attach(p,"A",dict(kind="cabinet",view="v",box=[0,0,20,50],depth=500,notes=["M"]))
    assert p["resolution"]["questions"].pop()["reason"]=="conflicting_envelope"
    assert p==before


def test_unambiguous_correction_requires_both_owner_and_role():
    data, raw=sample()
    raw["measurements"].append(dict(raw["measurements"][0],ids=["M2"],element="B"))
    first=lab.expand(raw,data)
    change=dict(target="M2",view="a",kind="owner",value="A",reason="right side")
    second=group_review.apply(first,data,[change])
    assert second["measurements"][1]["status"]=="unresolved"
    third=group_review.apply(second,data,[dict(change,kind="role",value="width")])
    assert third["measurements"][1]["status"]=="usable"


@pytest.mark.parametrize("title,expected", [("Open shelving","pending"), ("Base unit","added")])
def test_uncaptioned_leaf_conflicts_only_with_an_explicit_open_section(title,expected):
    from use_cases.labor9.labor91.front_resolution import integrate
    data=dict(source={"package":"p"}, repeats=[],routing=dict(scenarios={"cabinet":{"roots":["A"]}}),
              evidence=dict(labels=[]), elements={"A":dict(role="cabinet",scope="make",existence="confirmed",
                  possible_same_as=[],proposal=dict(name=title,kind="cabinet",scope="make"))},
              front_regions={"A":["r"]}, observations={"r":dict(view="v",box=[0,0,80,80],unit="package_pixels")},
              islands={"v":"Front elevation"},view_content={"v":"Exterior"})
    reading=dict(package="p",observations=[dict(index=1,view="v",layer="Exterior",box=[0,0,80,80],
                 contour="",motion="hinged",role="door",label="",cue="")])
    added=[]
    result=integrate(data,{"v":dict(width=100,height=100)}, {},
                     lambda *a,**kw:added.append(a),[],reading,{})
    row,=result["observations"]
    assert row["status"]==expected
    assert len(added)==int(expected=="added")
    if expected=="pending":
        assert row["reason"]=="conflicting_interpretation"
