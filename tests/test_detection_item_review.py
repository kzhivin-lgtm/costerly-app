from copy import deepcopy

from agents.detection_cross_sheet import printed_item_marks
from agents.detection_item_review import repeated_plan, review_split_items


def box(x, y, w, h):
    return dict(top_left_x=x, top_left_y=y, bottom_right_x=x+w, bottom_right_y=y+h)


def fact(i, page, text, bounds):
    return dict(fact_id=i, page_number=page, text=text, bbox=bounds)


def test_rotated_field_does_not_read_the_number_in_the_next_column():
    readings = [fact("label", 1, "Item number:", box(30,10,10,60)),
                fact("owner", 1, "07-", box(30,100,10,20)),
                fact("other_field", 1, "09", box(70,100,10,20))]
    assert printed_item_marks(readings) == {
        1:[{"mark":"7","label_ref":"label","value_ref":"owner"}]}


def test_repeated_plan_needs_distinct_spatially_distributed_dimensions():
    points = [(.1,.1),(.2,.8),(.8,.2),(.8,.8)]
    dims = [dict(value_mm=str(i*10), source_fact_ids=[str(i)], normalized_bbox=box(x,y,.01,.01))
            for i,(x,y) in enumerate(points,1)]
    assert len(repeated_plan(dims,deepcopy(dims))) == 4
    rotated = deepcopy(dims)
    for _ in range(3):
        for row in rotated:
            b = row["normalized_bbox"]
            row["normalized_bbox"] = {"top_left_x":1-b["bottom_right_y"],"top_left_y":b["top_left_x"],
                                      "bottom_right_x":1-b["top_left_y"],"bottom_right_y":b["bottom_right_x"]}
        assert len(repeated_plan(dims,rotated)) == 4
    wrong_layout = deepcopy(dims)
    wrong_layout[0]["normalized_bbox"], wrong_layout[1]["normalized_bbox"] = [
        wrong_layout[i]["normalized_bbox"] for i in (1,0)]
    assert repeated_plan(dims,wrong_layout) == []
    assert repeated_plan(dims[:3],dims[:3]) == []
    line = [{**f,"normalized_bbox":box(i*.2,.5,.01,.01)} for i,f in enumerate(dims)]
    assert repeated_plan(line,line) == []


def test_item_field_alone_foreign_citations_and_another_owner_cannot_merge():
    names = ["V1","V2","V3"]
    records = [fact("label",1,"Item number:",box(20,20,80,10)),fact("value",1,"7",box(105,20,8,10))]
    usage = dict(cross_sheet_review={"pairs":[]},drawing_text={"page_readings":records},
        proof_graph_components=[{"visual_group_ids":[v]} for v in names], dimension_inventory=[],
        view_evidence_packages=[{"visual_group_id":v, "source_facts":[fact("f"+v,1,"door",box(1,1,5,5))]} for v in names])
    blocks = [b for v in names for b in ({"text":"Object View "+v+", PDF page 1"},{"type":"image"})]+[{}]
    params = dict(usage=usage, request={"messages":[{"content":blocks}]}, views={v:(1,"elevation") for v in names},
                  canonical={v:v for v in names})
    def row(view, role="depiction", citation=None):
        return dict(view=view, role=role, fact=citation or "f"+view, feature="upper door layout")
    def check(rows):
        return review_split_items(**params, call=lambda *args:(rows,{"status":"end_turn"}))[0]
    assert not check([])
    assert not check([row("V1"),row("V2",citation="fV3")])
    assert not check([row("V1"),row("V2","reference")])
    assert len(check([row("V1"),row("V2")])) == 1
    # The first ID can be a plan subsequently converted to a reference.
    usage["drawing_text"]["exterior_captions"] = {
        v: dict(fact_id="caption"+v, text="Elevation "+v) for v in ("V2", "V3")
    }
    proofs = check([row(v) for v in names])
    assert any({e["group_id_a"], e["group_id_b"]} == {"V2", "V3"} for e in proofs)
    usage["drawing_text"].pop("exterior_captions")
    usage["proof_graph_components"] = [{"visual_group_ids":["V1","V3"]},{"visual_group_ids":["V2"]}]
    assert not check([row("V1"),row("V2"),row("V3","other")])
    usage["drawing_text"]["page_readings"].append(fact("second",1,"8",box(120,20,8,10)))
    assert not check([row(v) for v in names])


def test_repeated_views_with_inconsistent_projection_labels_require_independent_owners_and_no_conflict():
    views = {"frontA": (1, "elevation"), "copyA": (1, "detail"),
             "frontB": (2, "elevation"), "copyB": (2, "technical_drawing")}
    facts = [f for page in (1, 2) for f in (
        fact(f"mark{page}", page, "Item number:", box(20, 20, 80, 10)),
        fact(f"num{page}", page, "7", box(105, 20, 8, 10)))]
    points = [(.1, .1), (.2, .8), (.8, .2), (.8, .8)]
    inventories = [{"group_id": gid, "occurrences": [
        dict(value_mm=str(i*10), source_fact_ids=[gid+str(i)], normalized_bbox=box(x, y, .01, .01))
        for i, (x, y) in enumerate(points, 1)]} for gid in ("copyA", "copyB")]
    usage = dict(cross_sheet_review={"pairs": []}, drawing_text={"page_readings": facts},
                 proof_graph_components=[{"visual_group_ids": ["front"+s, "copy"+s]} for s in "AB"],
                 dimension_inventory=inventories, view_evidence_packages=[{"visual_group_id": v} for v in views])
    def run():
        return review_split_items(usage=usage, request={"messages": [{"content": [{}]}]}, views=views,
                                  canonical={v:v for v in views}, call=lambda *_: ([], {}))
    edges, audit = run()
    assert len(edges) == 1 and audit[0]["status"] == "repeated_view"
    assert len(edges[0]["evidence_facts"][1]["source_fact_ids"]) == 8
    usage["detail_parent_checks"] = [{"view":"copyA", "status":"verified"}]
    assert run()[0] == []
    usage["detail_parent_checks"] = []
    usage["cross_sheet_review"]["pairs"] = [{"a":"copyA","b":"copyB","verdict":"different"}]
    assert run()[0] == []
    usage["cross_sheet_review"]["pairs"] = []
    facts[-1]["text"] = "8"
    assert run()[0] == []
