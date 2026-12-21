"""Document identity, shared supports and partial coverage on independent synthetic inputs."""
from copy import deepcopy
from io import BytesIO
from unittest.mock import Mock

import numpy as np
from PIL import Image
import pytest

from tests.test_labor91_preview import sample
from use_cases import labor10
from use_cases.labor10 import supports
from use_cases.labor9 import runtime92 as rt


def _card():
    return dict(scope=dict(user="who", file="ref"), pack=dict(evidence=dict(quantity=2)),
                meta=dict(company="co", run="r", ocr_event_id="ocr", registry_sha256="reg",
                          source_sha256="source"))


def test_document_keeps_identity_and_rejects_foreign_scope():
    card = _card()
    assert labor10._scope(card,"desk","co",document=True) == dict(
        user="who", file="ref", company="co", run="r", item="desk", quantity=2)
    assert card["scope"] == dict(user="who",file="ref")
    for field in ("item","company","run","quantity"):
        with pytest.raises(ValueError, match="foreign replay scope"):
            labor10._scope(dict(card, scope=dict(card["scope"],**{field:"other"})),
                           "desk","co",document=True)


@pytest.mark.parametrize("key,value", [("user","other"), ("user",""), ("ocr_event_id",""),
                                     ("registry_sha256","other"), ("ocr_event_id","other"),
                                     ("run","other"), ("source_sha256","other")])
def test_document_rejects_incompatible_inputs_before_geometry(key, value):
    batch = {k:_card() for k in ("left","right")}
    batch["left"]["scope" if key=="user" else "meta"][key] = value
    rows = [dict(input_payload=dict(object=dict(object_id=k))) for k in batch]
    with pytest.raises(ValueError, match="mixed|missing"):
        labor10.resolve_to_parts(None, rows, batch, "co")


def test_document_rebinds_only_the_finished_packets(monkeypatch):
    cards = {i:dict(native={},front_ai={}) for i in ("a","b")}
    compiled = {i:(dict(sha256="draft"),dict(packet="draft", id=i)) for i in cards}
    monkeypatch.setattr(rt.projection,"bind",Mock())
    def finish(packets, *_args, **_kwargs):
        return {i:dict(sha256="final."+i) for i in cards}, {i:{} for i in cards}
    def bind(index, packet):
        index["packet"] = packet["sha256"]
        return index
    monkeypatch.setattr(rt.cross_card,"bind",bind)
    def reconcile(batch):
        for i,c in batch.items():
            assert c["result"]["index"]["packet"] == c["result"]["stages"]["packet"]["sha256"] == "final."+i
        return {}
    monkeypatch.setattr(rt.document_blocks,"reconcile",reconcile)
    rt._resolve(None, [], cards, compiled, {}, "co", staged_resolution=finish)
    assert all(index["packet"] == "draft" for _,index in compiled.values())


def _drawings():
    packet = dict(elements={}, spatial=dict(projection_intervals=[],vertical_bands=[]),
                  views={"plan":dict(projection="Top view")}, dimensions={}, assumptions={})
    measured = dict(blocks={})
    images = {}
    sheets = {"plan":dict(scale=.1)}
    for view, axis, roles in [("main","x",["east","west"]), ("end","y",["middle"])]:
        packet["views"][view] = dict(projection="Side view" if axis=="y" else "Front elevation")
        sheet = dict(scale=.1, ticks=[], spans=[])
        sheets[view] = sheet
        slots = []
        for i, role in enumerate(roles):
            eid = "item."+role
            packet["elements"][eid] = dict(role=role, scope="make")
            measured["blocks"][role] = dict(family="display_cabinet",roots=[eid])
            packet["dimensions"][role+".width"] = dict(element=eid,status="confirmed",mm=1000)
            l = 10 + i*120
            slots.append(dict(zone=role,start=l,end=l+100))
            sheet["ticks"].extend([(l,10,200),(l+100,10,200)])
        packet["spatial"]["projection_intervals"].extend([
            dict(view=view,axis="x",unit="package_pixels",intervals=slots),
            dict(view="plan",axis=axis,unit="package_pixels",intervals=deepcopy(slots))])
        for level in (450,930):
            packet["spatial"]["vertical_bands"].append(
                dict(view=view,upper_mm=level,members=roles,status="relative_from_common_datum"))
        right = slots[-1]["end"]
        ink = np.full((240,260),255,np.uint8)
        ink[[200,210],10:right] = 0
        ink[200:211,[12,right-2]] = 0
        buf = BytesIO()
        Image.fromarray(ink).save(buf,format="PNG")
        images[view] = buf.getvalue()
    sheets["end"]["spans"].append(dict(axis=1,mm=2000,lo=10,hi=210,mid="outside"))
    packet["dimensions"]["middle.height"] = dict(status="confirmed",origin="explicit",mm=2000,
                                                 element="item.middle", refs=["outside"])
    return packet, sheets, measured, images


def test_outer_height_is_shared_but_each_closed_base_is_issued_once():
    p,s,m,images = _drawings()
    original = deepcopy(p["dimensions"])
    supports.register(p,s,m,images)
    assert p["dimensions"] == original
    a = p["assumptions"]
    assert "middle.height" not in a
    assert a["east.height"]["working"] == a["west.height"]["working"] == 2000
    bases = [d for k,d in a.items() if k.endswith(".base_height")]
    assert [b["working"] for b in bases] == [100]*3
    assert sorted(b["details"]["length"] for b in bases if b["details"]["issue_run"]) == [960,2160]
    first = deepcopy(a)
    supports.register(p,s,m,images)
    assert first == a


@pytest.mark.parametrize("bad", ["one_datum","different_plan","wrong_anchor","existing","open",
                                 "height_conflict","multiple_plans","different_bearing","host"])
def test_do_not_extend_unverified_supports(bad):
    p,s,m,images = _drawings()
    if bad == "one_datum":
        p["spatial"]["vertical_bands"].pop()
    elif bad == "different_plan":
        s["plan"]["scale"] = .05
    elif bad == "wrong_anchor":
        s["end"]["spans"][0]["lo"] += 6
    elif bad == "existing":
        p["elements"]["base"] = dict(role="plinth",scope="context")
    elif bad == "open":
        images["main"] = images["end"]
    elif bad == "height_conflict":
        p["dimensions"]["east.height"] = dict(status="unresolved")
    elif bad == "multiple_plans":
        p["spatial"]["projection_intervals"].append(p["spatial"]["projection_intervals"][-1])
    elif bad == "different_bearing":
        s["end"]["ticks"][0] = (10,10,190)
    elif bad == "host":
        p["elements"]["item.east"]["scope"] = "context"
    supports.register(p,s,m,images)
    assert p["assumptions"] == {}


def test_question_about_a_path_does_not_duplicate_the_part():
    p = dict(elements=dict(t=dict(observations=["o"],evidence=dict(captions=[dict(view="front")]))),
             observations=dict(o=dict(view="plan",relation="uncertain")),
             views=dict(plan=dict(projection="Top view")))
    item = dict(element_links=dict(t=dict(status="linked",part_ids=["led"])),
                parts=[dict(part_id="led",role="led_strip_run",dimensions=dict(
                    length=dict(basis="construction_assumption",refs=["width"])))])
    assert [q["reason"] for q in labor10._coverage_questions(p,item)] == ["lighting_path_unconfirmed"]
    p["observations"]["o"]["repeat_of_view"] = "front"
    assert not list(labor10._coverage_questions(p,item))
    assert len(item["parts"]) == 1


def test_mirror_backing_review_is_scoped_to_one_mount():
    item = dict(element_links=dict(m=dict(status="linked",part_ids=["glass","panel"])),
                feature_instances=dict(m=[dict(kind="mirror",ref="actual",owners=["body"])]),
                parts=[dict(part_id="glass",role="mirror_glass",instance_ref="actual"),
                       dict(part_id="panel",role="mirror_mounting_panel",instance_ref="other")])
    assert [q["refs"] for q in labor10._coverage_questions({},item)] == [["actual"]]
    item["parts"][1]["instance_ref"] = "actual"
    assert not list(labor10._coverage_questions({},item))


def test_only_actionable_conflicts_and_missing_parts_trigger_review():
    entry = dict(result=dict(stages=dict(packet=dict(readings={},assumptions={"stock": 18}))))
    item = dict(labor10_resolution=dict(questions=[]), composition_check=dict(complete=True),
                labor95_front={}, production_check=dict(pending=[]))
    assert not rt.review.needs_review(entry, item)
    for change in (dict(labor10_resolution=dict(questions=[dict(reason="unbound_candidate")])),
                   dict(composition_check=dict(complete=False)), dict(labor95_front=dict(error="timeout")),
                   dict(production_check=dict(pending=[0]))):
        assert not rt.review.needs_review(entry, dict(item, **change))
    for change in (dict(labor10_resolution=dict(questions=[dict(reason="conflicting_envelope")])),
                   dict(composition_check=dict(complete=False,gaps=[dict(reason="no_linked_part")]))):
        assert rt.review.needs_review(entry, dict(item, **change))


@pytest.mark.parametrize("targets", [[], ["second"]])
def test_staging_only_reviews_targeted_objects_and_keeps_document_order(sample, monkeypatch, tmp_path, targets):
    import json
    from tests.test_labor92_runtime import _input

    _,_,blob,facts,provider,_ = sample
    pdf = tmp_path / "drawing.pdf"
    pdf.write_bytes(blob)
    rows = [_input(facts), _input(facts)]
    rows[1]["input_id"] = "other"
    rows[1]["input_payload"]["object"]["object_id"] = "second"
    monkeypatch.setattr(rt.review, "needs_review", lambda entry,obj: entry["scope"]["item"] in targets)
    reviewed = []
    def invoke(stage, body, validate):
        if "review:" in stage:
            summary = json.loads(body["messages"][0]["content"][0]["text"])
            reviewed.append(summary["object_id"])
            return validate(dict(corrections=[]))
        if "front:" in stage:
            return validate(dict(observations=[]))
        return validate(json.loads(provider.messages.create.return_value.content[0].text))
    report = rt.build_report(pdf=pdf, registry=facts, inputs=rows, company="company",
                             run="run", user="user", event_id="event", invoke=invoke)
    assert report["estimation_version"] == "labor10.2.1"
    assert reviewed == targets
    assert list(report["objects"]) == ["one","second"]
    assert report["objects"]["one"]["labor93_review"]["skipped"] == "no_actionable_conflict"
    assert report["objects"]["one"]["labor93_review"]["pending"]
    assert all(x["labor10_resolution"]["phase"] == "final" for x in report["objects"].values())
