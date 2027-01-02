"""Full sheets, location evidence and shared use through the unmodified verifier."""
from copy import deepcopy
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from agents import detection_version
from agents.island_geometry import _edge_labels, _endpoint_lookup
from agents.island_inventory import contract
from agents.membership16.handoff import bind_review_objects, registry_views
from agents.membership16.verification import verify_membership
from agents.membership_plans import index_plans
from agents.ocr_reread import reread_regions
from test_detection161 import example, finish, group, owner, technical
from test_detection164 import positions


def box(l, t, r, b):
    return dict(top_left_x=l, top_left_y=t, bottom_right_x=r, bottom_right_y=b)


def test_same_plan_distinctions_at_all_three_boundaries():
    prompt = (Path(__file__).parents[1]/"agents/prompts/detection_island_classification.md").read_text()
    rules = prompt[prompt.index("floor_plan\n"):prompt.index("\ndiagram\n")]
    assert "top_view" in rules and "architectural_plan" in rules
    for verify in (False, True):
        text, schema, _ = contract(verify)
        assert rules in text
        assert {"floor_plan", "architectural_plan", "top_view"} <= set(
            schema["$defs"]["island"]["properties"]["t"]["enum"])
    assert "complete sheet" in prompt and "core_in_crop" not in prompt


def test_external_table_cannot_attach_as_caption_but_view_title_still_can():
    view = dict(t="top_view", bbox=[10, 10, 100, 100], core_bbox=[20, 20, 95, 85], ev=[])
    mark = dict(box=[18, 101, 88, 113], text="Plan")
    table = dict(mark, text="<TABLE><tr><td>Project</td><td>Scale</td></tr></TABLE>")
    links = _edge_labels([view], {}, {"a": table, "b": mark}, _endpoint_lookup([]))
    assert not links["a"] and links["b"] == [0]


@pytest.mark.parametrize("suffix", ["B", ""])
def test_location_index_preserves_literal_code_endpoint_detached_text_and_order(suffix):
    code = "X 007" + suffix
    rows = [dict(text=code, fact_id="m", page_number=4, island_ids=["plan"], bbox=box(5, 5, 20, 18)),
            dict(text=code, fact_id="q", page_number=4, island_ids=["legend"], bbox=box(28, 12, 45, 32)),
            dict(text="Quantity 12", fact_id="note", page_number=4, island_ids=["legend"]),
            dict(text="720", fact_id="d", page_number=4, island_ids=["plan"])]
    pages = [dict(page=4, islands=["plan", "legend"]), dict(page=1, islands=[], stamp_match={"text": "X007"+suffix}),
             dict(page=2, islands=[], stamp_match={"text": "X7"+suffix})]
    islands = {"plan": dict(t="floor_plan", p=4, bbox=[0,0,100,100], vector_indices=[0,1]),
               "legend": dict(t="legend", p=4)}
    line = dict(page_number=4, start={"x":20,"y":11}, end={"x":70,"y":62})
    index_plans(pages, islands, rows, [line, dict(line, page_number=3)])
    record, = pages[0]["location_plans"]
    mark, note = record["labels"]
    assert mark["matching_pages"] == [1] and mark["printed"] == code
    assert mark["possible_endpoints"] == [[70,62]]
    assert not note["possible_endpoints"] and not note["on_plan"]
    assert record["context_facts"] == ["q", "note"]


def test_reread_disputed_plan_comment_without_nearest_mark(monkeypatch):
    monkeypatch.setattr(detection_version, "STAGED_MEMBERSHIP", True)
    row = dict(reading_id="c", text="closet", source="google", page_number=1, bbox=box(10, 12, 40, 22))
    other = dict(row, reading_id="d", text="closed", source="mistral")
    evidence = dict(page_comparison=[dict(page_number=1, google=[row], unresolved=[["c", "d"]])],
                    literal_items=[other])
    areas = reread_regions(dict(page_number=1), evidence,
                           [dict(page_number=1, t="floor_plan", bbox=box(0, 0, 150, 100))])
    assert [z["conflict_kind"] for z in areas] == ["item_mark"]


def test_plan_is_off_queue_evidence_not_automatically_unrelated():
    a = example()
    a.frames = {2: dict(fusion_dimensions=dict(width=1000, height=1000))}
    a.catalog["2.3"]["representation_kind"] = "floor_plan"
    a.maps = {"2.3": dict(labels=[dict(printed="E-09", fact_id="f", matching_pages=[8],
                                          possible_endpoints=[[400, 550]])], context_facts=[])}
    def prior():
        a.reports["source_facts"] = {a.full["2.3"]: dict(rule="document plan", target="", refs=["f"])}
        return {}
    a.source_facts = prior
    first = a.technical()
    a.group(technical(group(["2.1", "2.2"])))
    second = a.ownership()
    assert "2.3" in second.targets and "2.3" not in a.fixed
    for task in (first, second):
        body = task.blocks[-1]["text"]
        assert 'Possible location plan 2.3' in body and '"E-09"' in body and '[40.0,55.0]' in body
    assert "overall floor map" not in second.prompt


def test_one_recipient_has_disconnected_technical_regions_through_registry():
    a = example()
    raw = positions()
    row = raw["orders"]["S2"][1]
    row["regions"][0]["region"] = [500, 0, 710, 900]
    row["regions"].append(dict(view="2.1", region=[770, 0, 990, 900]))
    Draft202012Validator(a.technical().schema).validate(raw)
    a.group(raw)
    a.ownership()
    initial, audit = finish(a, [owner("2.3", ["I01", "I02"]), owner("2.10", ["I02"], "item")])
    final, _, log = verify_membership(a, initial, lambda _: pytest.fail("unexpected model call"))
    assert final is initial and log["status"] == "skipped"
    assert [len(c) for c in audit["item_components"]] == [2,3]
    assert len(initial.included) == len(audit["technical_regions"]) == 5
    ids = {v: i for i, keys in enumerate(audit["item_components"], 1) for v in keys}
    assert set(ids) == set(initial.included)
    assert bind_review_objects(deepcopy(audit["output"]), ids, audit["technical_regions"]) == []
    regions = registry_views([dict(g, group_id=a.full[u]) for u,g in a.catalog.items()],
                             set(initial.included),audit["technical_regions"])
    assert len(regions) == 5


def test_bad_geometry_keeps_both_order_keys_and_never_expands_to_whole():
    a = example()
    raw = positions()
    for row in raw["orders"]["S2"]:
        row["criteria"] = ["D", "M"]
    raw["orders"]["S2"][0]["regions"][0]["region"] = [0, 0, 0, 0]
    a.group(raw)
    assert set(a.portion_claims["2.1"]) == {"S2.1","S2.2"}
    assert "2.1" not in a.owner
    assert a.reports["view_claims"]["2.1"]["S2.1"]["invalid"]
    assert "2.2" in a.shared_views


def test_shared_render_keeps_regions_after_change_of_role_and_partial_answer():
    a = example()
    raw = technical(group(["2.1","2.3"]), group(["2.2","2.3"]))
    for n, row in enumerate(raw["orders"]["S2"]):
        row["regions"] = [dict(view="2.3", region=[n*500, 0, (n+1)*500, 1000])]
    raw["uncertain"] = [dict(affected_ids=["2.3"], question="Is this render common?",
                              alternatives=["both units", "one unit"])]
    a.group(raw)
    second = a.ownership()
    assert "Previous claims" in second.blocks[-1]["text"]
    draft, audit = finish(a, [owner("2.3", ["I01"]), owner("2.10", ["I01"], "item")])
    assert len(audit["output"]["items"]) == 2
    assert audit["output"]["shared_sources"][a.full["2.3"]] == ["I01","I02"]
    assert [i["supporting_evidence"][0]["location"]["region"] for i in audit["output"]["items"]] == [
        [0,0,500,1000],[500,0,1000,1000]]
    assert not draft.coverage["complete"]
