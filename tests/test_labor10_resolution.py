"""Offline tests of the two boundaries with synthetic evidence only."""
from copy import deepcopy
import json

import pytest

from tests.test_labor91_preview import sample
from tests.test_labor92_runtime import _input
from use_cases.labor9 import lab, preview
from use_cases.labor10 import resolve_to_parts, resolution as rs
from use_cases.labor10.witnesses import _tiles, single_value, cabinets


def test_two_passes_preserve_input_and_require_no_provider(sample, tmp_path):
    client,scope,blob,facts,provider,_ = sample
    prepared = preview.prepare(client,scope,blob)
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(blob)
    pack, meta = prepared["pack"],prepared["meta"]
    answer = json.loads(provider.messages.create.return_value.content[0].text)
    front = dict(package=meta["package_sha256"],observations=[],rejected=[])
    batch = {"one":dict(pack=pack,meta=meta,answer=answer,request_hash=lab.snapshot_digest(prepared["body"]),
                         front_ai=front)}
    before = deepcopy(batch)
    result = resolve_to_parts(pdf,[_input(facts)],batch,"company")["one"]
    packet = result["stages"]["packet"]
    assert batch == before
    assert result["version"] == "labor10.2.3"
    assert packet["resolution"]["phase"] == "final"
    assert packet["resolution"]["preliminary"] != packet["sha256"]
    assert set(packet["resolution"]["initial"]) == set(packet["elements"])
    assert packet["readings"]["M01"]["proposal"] == answer["measurements"][0]
    provider.messages.create.assert_not_called()
    with pytest.raises(ValueError, match="mixed or missing items"):
        resolve_to_parts(pdf, [_input(facts)] * 2, batch, "company")
    front["package"] = "other"
    with pytest.raises(ValueError,match="foreign evidence"):
        resolve_to_parts(pdf,[_input(facts)],batch,"company")


def test_same_roles_distinct_instances_and_ambiguity():
    p = {"resolution":{"questions":[]}}
    options = [(key,dict(view="v",box=box)) for key,box in
               [("left",[0,0,200,40]),("right",[200,0,400,40])]]
    assert set(dict(rs._unique(p,options,{"blocks":{}}))) == {"left","right"}
    assert not list(rs._unique(p,[options[0],("another",options[0][1])],{"blocks":{}}))
    assert len(p["resolution"]["questions"]) == 2
    assert single_value([{"mm":450},{"mm":460}]) is None


def test_spatial_case_never_counts_a_stack_and_its_children():
    foot = [10,120,130,140]
    cells = [[10,20,70,70],[10,70,70,120],[70,20,130,120]]
    quads = cells + [foot,[10,20,70,120]]
    assert _tiles(quads,foot) == cells
    assert _tiles(cells[:-1],foot) == []
    assert _tiles(quads+[[20,30,110,120]],foot) == []


@pytest.mark.parametrize("term",["Drawer","מגירה","Ящик"])
def test_remote_drawer_label_never_overrides_neighbour(term):
    cells = [[20,20,90,100],[90,20,160,100]]
    foot = [20,100,160,130]
    sheet = dict(frame=dict(width=1000,height=1000),view="v",quads=cells+[foot])
    observed = [dict(role="plinth" if i==2 else "drawer",view="v",contour=str(i),box=box,
                     layer="Exterior",index=i) for i,box in enumerate(cells+[foot])]
    result, = cabinets(sheet,observed,{"foo":("v",[30,45,60,65],term)})
    assert [r["role"] for r in result["cells"]] == ["drawer","unresolved_front"]


@pytest.mark.parametrize("text",["Depth 25 cm","עומק 25 ס״מ","Глубина 25 см"])
def test_printed_depth_is_not_a_radius(text):
    assert rs.DEPTH.search(text)
    assert not rs.DEPTH.search("R=25")


def test_equal_values_do_not_merge_distinct_marks():
    def row(view,source=None):
        return dict(source_mm=100,views=[view],decision={"status":"duplicate","source":source}
                    if source else {"status":"unresolved"})
    p = dict(readings={"a":row("v"),"b":row("v","a"),"c":row("w","a"),"d":row("v")})
    assert rs._sources(p,["b"]) == ["b","a"]
    assert rs._sources(p,["c"]) == ["c"]
    assert rs._sources(p,["d"]) == ["d"]


def test_plan_can_fill_missing_width_without_overriding_a_conflict():
    sheet = dict(quads=[], spans=[dict(axis=1, lo=0, hi=100, mm=1000)])
    plans = [dict(scale=.1, quads=[[0,0,80,30]],
                  spans=[dict(axis=0, lo=0, hi=80, mm=800)])]
    group = dict(box=[0,0,80,100], base=1, cells=[])
    candidate = dict(depth=300, notes=["D"])
    assert rs._case(sheet, plans, group, candidate)["width"]["mm"] == 800
    sheet["spans"].extend(dict(axis=0, lo=0, hi=80, mm=mm) for mm in (800, 810))
    assert rs._case(sheet, plans, group, candidate) is None


def test_explicit_measured_envelope_cannot_be_replaced():
    p = {"resolution":{"questions":[]}}
    measured = {"blocks":{"body":{"roots":["a"],"envelope":{
        "depth":{"mm":400,"basis":"printed_dimension"}}}}}
    proposed = [("a", dict(view="v", box=[0,0,50,50], depth=320))]
    assert not list(rs._unique(p, proposed, measured))
    assert p["resolution"]["questions"] == [dict(element="a", reason="conflicting_envelope")]


def test_both_part_checks_require_registered_ownership_for_shared_worktops():
    from use_cases.labor9.labor91 import front_resolution
    row = dict(role="worktop", index=2, owner="top", status="component", label="cut",
               shared_surface=True, basis="registered_instance")
    front = dict(independent=dict(observations=[row], rejected=[]), fields={})
    part = dict(part_id="plate", role="shared_worktop", quantity=1)
    item = dict(parts=[part], element_links={"top":dict(part_ids=["plate"])})
    item["labor95_front"] = front_resolution.audit(front, item)
    reading, = item["labor95_front"]["observations"]
    assert reading["part_ids"] == ["plate"]
    assert not list(front_resolution.component_gaps(item, {"plate":part}))
    reading.pop("shared_surface")
    gap, = front_resolution.component_gaps(item, {"plate":part})
    assert gap["reason"] == "invalid_front_component"
