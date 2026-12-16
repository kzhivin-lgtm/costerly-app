import json

import pytest

from agents import detection_group_review as group
from agents.detection_item_review import view_facts
from agents.detection_membership_followup import review_split_candidates


def box(x=0, y=0, w=10, h=10):
    return dict(top_left_x=x, top_left_y=y, bottom_right_x=x+w, bottom_right_y=y+h)


def package(count):
    return dict(visual_group_id="A", page_number=1, bbox=box(w=200, h=200),
                source_facts=[dict(fact_id=f"SF{i}", text=str(i), bbox=box(x=i))
                              for i in range(count)])


@pytest.mark.parametrize("count", [39, 40, 41, 129])
@pytest.mark.parametrize("size", [99, 100, 101])
def test_group_facts(count, size):
    p = package(count)
    p["source_facts"][-1]["text"] = "x"*size
    facts = view_facts(p, for_group=True)
    assert len(facts) == count and facts[f"SF{count-1}"]["text"] == "x"*size


def test_group_context_separate_from_proof():
    p = package(3)
    notes = [dict(fact_id=f"SF{i+10}", page_number=1, bbox=box(10, 202+i*10),
                  location="outside_views", text=f"Note {i}") for i in range(3)]
    notes += [dict(notes[0], fact_id="SF20", page_number=2), dict(notes[0], fact_id="SF21", bbox=box(0, 700))]
    other = dict(package(0), visual_group_id="B")
    matches = [dict(left_mm=i, right_mm=i, points=i) for i in range(6)]
    usage = dict(drawing_text=dict(page_readings=notes), view_evidence_packages=[p, other],
                 dimension_graph_audit=dict(dimension_similarity_candidates=[
                     dict(group_id_a="A", group_id_b="B", dimension_similarity_score=96, features=matches)]))
    info, _ = group.prepare(usage, {}, ["a", "b"], {"A": 1, "B": 1}, {v: frozenset([v]) for v in "AB"},
                            {"a": "A", "b": "B"}, {1: {}}, {"a": {}, "b": {}}, {})
    assert len(info["dimension_candidates"][0]["corresponding_mm"]) == 6
    for v in info["views"].values():
        assert [row["distance_px"] for row in v["adjacent_captions"]] == [2, 12, 22]
        assert not set(v["localized_facts"]) & {"SF10", "SF11", "SF12"}


def test_visual_and_multiple_citations_are_local():
    data = dict(views=dict(a=dict(role="member", owner="a", fact="SF1 SF2", feature="Recess beside corner"),
                           b=dict(role="member", owner="a", fact="registry_view:b", feature="Same corner recess")),
                groups=[dict(owner="a", evidence="Matching recessed return in plan and elevation")])
    info = dict(views=dict(a=dict(page=1, localized_facts={"SF1": {}, "SF2": {}}, image_source="registry_view:a"),
                           b=dict(page=1, localized_facts={}, image_source="registry_view:b")))

    def edges():
        return group.grounded_edges(data, info, {"a": "A", "b": "B"}, {v: frozenset([v]) for v in "AB"},
                                    [("A", "B")], set(), {}, {})

    assert [e["source_fact_ids"] for e in edges()[0]["evidence_facts"]] == [["SF1", "SF2"], ["registry_view:B"]]
    for bad in ["registry_view:a", "SF1", "", "SF777", "registry_view:b SF1"]:
        data["views"]["b"]["fact"] = bad
        assert not edges()
    data["views"]["b"].update(fact="registry_view:b", feature=" ")
    assert not edges()


@pytest.mark.parametrize("count,size", [(31, 95), (32, 96), (33, 97), (129, 240)])
def test_full_split_pair_request(count, size):
    p = package(count)
    p["source_facts"][-1]["text"] = "y"*size

    def stream(**kwargs):
        data = kwargs["messages"][0]["content"]
        sent = json.loads(data[1]["text"])["facts"]
        assert len(sent) == count and sent[f"SF{count-1}"] == "y"*size
        return {}, None

    review_split_candidates([dict(group_id_a="A", group_id_b="B")], {"A": b"a", "B": b"b"},
                            [p], model="test", stream=stream)


def test_empty_local_inventory_cannot_cite_an_adjacent_label():
    from jsonschema import Draft202012Validator
    views = {"a": dict(localized_facts={}, image_source="registry_view:a",
                       adjacent_captions=[dict(id="SF1", text="394")]),
             "b": dict(localized_facts={"SF2": {}, "SF3": {}}, image_source="registry_view:b")}
    validator = Draft202012Validator(group.schema(list(views), views))
    data = dict(views=dict(a=dict(role="member", owner="a", fact="registry_view:a", feature="L return"),
                           b=dict(role="member", owner="a", fact="SF2 SF3", feature="Corner joint")),
                groups=[dict(owner="a", evidence="Matching corner detail")])
    assert validator.is_valid(data)
    for invalid in ["SF1", "SF2", "registry_view:b"]:
        data["views"]["a"]["fact"] = invalid
        assert not validator.is_valid(data)
    data["views"]["a"].update(role="uncertain", owner="", fact="", feature="")
    assert validator.is_valid(data)
