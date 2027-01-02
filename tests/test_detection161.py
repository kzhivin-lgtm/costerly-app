"""Offline controls for the two-stage 16.4 contract. No project-specific labels."""

import base64
import json
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image

from agents import compact_json
from agents.membership16.contract import schema_for
from agents.membership16.handoff import assemble
from agents.membership16.output import Compiler
from agents.membership16.request import digest
from agents.membership16.staged import Assembly


def example(*, page_readings=()):
    ids = ["2.1", "2.2", "2.3", "2.10"]
    inv = {u: "sheet-2-view-" + u.split(".")[1] for u in ids}
    index = {"islands": ids, "notes": [], "pairs": {"Q001": ids[:2]}}
    addresses = {
        "inverse": inv,
        "frames": {u: [10, 20, 110, 220] for u in ids},
        "readings": {u: [] for u in ids},
    }
    a, b, c, d = inv.values()
    compiler = Compiler(index, schema_for(index), addresses)
    packet = SimpleNamespace(
        aliases={v: k for k, v in inv.items()}, compiler=compiler, index=index, pairs={"Q001": (a, b)}
    )
    catalog = {
        k: {
            "role": "Product View" if k in (a, b) else "Supporting Evidence",
            "representation_kind": typ,
            "page_number": 2,
        }
        for k, typ in zip((a, b, c, d), ("front_elevation", "side_elevation", "render", "text_notes"))
    }
    graph = {
        "links": [],
        "common_layout": [],
        "review": [],
        "opposed_profiles": [],
        "localization": [],
        "held_before_group": [],
        "status": [(a, b, "not linked")],
    }
    obs = SimpleNamespace(
        graph=graph,
        rows={
            (a, b): {"partition": False, "dims": [], "docs": [], "struct": [], "visual": False, "scope": "q"}
        },
        ownership={},
        outside={},
        readings=list(page_readings),
        doc={"tri": []},
    )
    buf = BytesIO()
    Image.new("RGB", (18, 18), "white").save(buf, "JPEG")
    img = {
        "type": "image",
        "source": {
            "data": base64.b64encode(buf.getvalue()).decode(),
            "type": "base64",
            "media_type": "image/jpeg",
        },
    }
    content = [{"type": "text", "text": "PDF page 2 overview"}, img]
    for key, u in inv.items():
        content.extend([{"type": "text", "text": catalog[u]["role"] + " " + key + ", PDF page 2"}, img])
    frames = {2: {"fusion_dimensions": {"width": 1000, "height": 1000}}} if page_readings else {}
    return Assembly(packet, catalog, [], obs, {"pages": [{"page": 2}]}, [], content, frames, "mm")


def group(views, options=()):
    return {
        "regions": [],
        "views": list(views),
        "options": list(options),
        "criteria": ["G"],
        "witnesses": [],
        "basis": "Corresponding stepped edge.",
    }


def technical(*items):
    return {"orders": {"S2": [dict(mark="-", caption="-", source=g["views"][0], **g) for g in items]},
            "support_only": [], "uncertain": []}


def owner(s, i, kind="evidence", **kw):
    return dict(source=s, owners=i, kind=kind, basis="Matching edge.", **kw)


def finish(asm, assignments, issues=()):
    reply = {"assignments": assignments, "uncertain": list(issues)}
    payload = asm.payload(reply)
    audit = asm.reports
    m = assemble(
        payload, packet=asm.packet, catalog=asm.context["catalog"], diagnostics=audit, assemblies=asm.groups
    )
    return m, audit


def both():
    a = example()
    a.group(technical(group(["2.2"]), group(["2.1"])))
    task = a.ownership()
    assert task.targets == ["2.3", "2.10"]
    return a


def test_prompt_schema_and_delivery_coincide():
    a = example()
    first = a.technical()
    a.group(technical(group(["2.1", "2.2"])))
    second = a.ownership()
    for t, sha, fields in [
        (
            first,
            "53a21947a24692978be2bc19e2d5d595f7d9c92d79a1027c3b1155069570a561",
            "orders mark caption source views regions view region criteria basis witnesses options support_only uncertain affected_ids question alternatives",
        ),
        (
            second,
            "3830b486484b877c0f553fd4a8c5c4c0e1699ee11da54ef1b62163909c8a6fee",
            "assignments source owners kind basis region uncertain affected_ids question alternatives",
        ),
    ]:
        assert digest(t.prompt) == sha
        keys = set()

        def visit(schema, keys=keys):
            if "properties" in schema:
                assert not schema["additionalProperties"]
                keys.update(k for k in schema["properties"] if k != "S2")
                assert set(schema["properties"]) - set(schema["required"]) <= {"region"}
                for row in schema["properties"].values():
                    visit(row)
            for definition in schema.get("$defs", {}).values():
                visit(definition)
            for branch in schema.get("anyOf", []):
                visit(branch)
            if "items" in schema:
                visit(schema["items"])

        visit(t.schema)
        if t.stage == "technical_groups":
            assert set(t.schema["properties"]["orders"]["properties"]) == {"S2"}
            assert "S2 Sheet 2" in t.blocks[-1]["text"]
        assert keys == set(fields.split())
        assert all(k in t.prompt for k in keys)
        assert "pair_decisions" not in t.prompt and "pair_decisions" not in t.blocks[-1]["text"]
        assert compact_json.membership_observation_schema(t.schema)
        sent = t.request("offline")
        sent["output_config"]["effort"] = "low"
        assert t.check(sent)["targets"] == t.targets
        for field in ("system", "schema", "data"):
            bad = deepcopy(sent)
            if field == "schema":
                bad["output_config"]["format"]["schema"]["properties"].clear()
            elif field == "system":
                bad["system"][0]["text"] += " Return IDs again."
            else:
                bad["messages"][0]["content"][-1]["text"] += "2.11"
            with pytest.raises(ValueError, match="delivery changed"):
                t.check(bad)


def test_scoped_ocr_keeps_complete_readings_in_source_order():
    a = example()
    note = " ".join(["instruction"] * 20)
    expected = "A1 / " + note + " / דלת"
    for u in ("2.1", "2.10"):
        a.addr["readings"][u] = [
            ("A1", "a"), (note, "b"), ("  A1 ", "c"), ("74", "d"), ("דלת", "e"),
        ]
    a.dims["2.1"] = ["740"]
    first = a.technical().request("offline")["messages"][0]["content"][-1]["text"]
    assert "2.1 | front_elevation | mm 740 | " + expected in first
    assert first.count(expected) == 2
    a.group(technical(group(["2.1", "2.2"])))
    second = a.ownership().request("offline")["messages"][0]["content"][-1]["text"]
    assert "2.10 | text_notes | " + expected in second
    assert second.count(expected) == 2


def test_page_text_is_not_gated_by_length_or_vertical_position():
    def reading(text, y):
        return dict(page_number=2, island_ids=[], text=text, fact_id=f"f{y}",
                    bbox=dict(top_left_x=100, top_left_y=y, bottom_right_x=300, bottom_right_y=y + 10))

    long_text = "complete drawing note " * 8 + "end"
    a = example(page_readings=[reading("א", 10), reading(long_text, 80), reading("Option A", 950)])
    for c in a.catalog.values():
        c["bbox"] = {"top_left_x": 0, "bottom_right_x": 100}
    text = a.technical().blocks[-1]["text"]
    assert all(f'[20,{y},"{value}"]' in text for y, value in [(2, "א"), (8, long_text), (96, "Option A")])
    assert not a.option_layouts


def test_page_headings_keep_distinct_short_labels_and_all_positions():
    a = example()
    a.frames[2] = {"fusion_dimensions": {"width": 1000}}
    for c in a.catalog.values():
        c["bbox"] = {"top_left_x": 0, "bottom_right_x": 100}
    a.headings[2] = [(i, f"Panel {i}", str(i)) for i in range(15)]
    a.headings[2] += [(0, "Panel", "short"), (0, "Panel", "repeat")]
    text = a.technical().blocks[-1]["text"]
    assert text.count('[0,"Panel"]') == 1
    for i in range(15):
        assert f'[{i},"Panel {i}"]' in text


def test_ownership_printed_numbers_are_complete_only_without_normalized_values():
    a = example()
    readings = [(str(i), str(i)) for i in range(100, 124)]
    for u in ("2.3", "2.10"):
        a.catalog[u]["bbox"] = dict(top_left_x=0, top_left_y=0, bottom_right_x=100, bottom_right_y=100)
        a.addr["readings"][u] = readings + readings[:1]
    a.dims["2.3"] = ["220"]
    a.group(technical(group(["2.1", "2.2"])))
    text = a.ownership().blocks[-1]["text"]
    label = "Printed readings in original units "
    numbers = [json.loads(line.removeprefix(label)) for line in text.splitlines() if line.startswith(label)]
    assert numbers == [[t for t, _ in readings]]


def test_shared_crops_and_note_have_distinct_owners_outside_queue():
    a = both()
    m, d = finish(
        a,
        [
            owner("2.3", ["I01"], region=[0, 0, 500, 1000]),
            owner("2.3", ["I02"], region=[500, 0, 1000, 1000]),
            owner("2.10", ["I01", "I02"], "shared"),
        ],
    )
    assert m.coverage["complete"] and not m.edges and len(m.links) == len(m.annotations) == 2
    assert m.links[0]["location"]["page_box"] == [10, 20, 60, 220]
    assert len(d["output"]["shared_sources"]) == 2
    assert len(d["item_components"]) == 2


def test_separate_options_are_never_direct_identity_edges():
    a = example()
    a.limits.add("Q001")
    a.headings = {2: []}
    a.group(technical(group(["2.1", "2.2"], [["2.1"], ["2.2"]])))
    a.ownership()
    m, d = finish(a, [owner("2.3", ["I01"]), owner("2.10", ["I01"], "item")])
    assert not m.edges and len(d["item_components"]) == 1
    assert len(d["output"]["items"][0]["options"]) == 2
    assert a.reports["pair_scope"] == {"Q001": "different_options"}
    a.group(technical(group(["2.1", "2.2"])))
    a.ownership()
    m, d = finish(a, [owner("2.3", ["I01"]), owner("2.10", ["I01"], "item")])
    assert not m.edges and not m.coverage["complete"]
    assert m.coverage["pending_items"] == ["I01"]
    issue, = m.coverage["review_required"]
    assert issue["reason"] == "unresolved_partition" and issue["pair_ids"] == ["Q001"]
    assert d["output"]["items"][0]["options"] == []


@pytest.mark.parametrize(
    "views,why",
    [
        (["2.1"], "missing_view"),
        (["2.1", "2.2", "2.1"], "duplicate_view"),
        (["2.1", "2.2", "2.7"], "unissued_view"),
    ],
)
def test_no_silent_group_repair(views, why):
    a = example()
    a.group(technical(group(views)))
    a.ownership()
    m, _ = finish(a, [owner("2.3", ["I01"]), owner("2.10", ["I01"], "item")])
    assert not m.coverage["complete"]
    assert [q["reason"] for q in m.coverage["review_required"]] == [why]
    assert m.included <= set(a.full.values()) and len(m.included) == len(set(views) & a.full.keys())


@pytest.mark.parametrize(
    "extra,why",
    [
        ([], "missing_ownership"),
        ([owner("2.1", ["I01"])], "unexpected_assignment"),
        ([owner("2.3", ["I01"]), owner("2.3", ["I01"])], "duplicate_use"),
        ([owner("2.3", ["I03"])], "invalid_assignment"),
        ([owner("2.3", ["I01"], "unrelated")], "owned_exclusion"),
        ([owner("2.3", [])], "empty_owners"),
        ([owner("2.3", ["I01"], region=[1, 1, 20, 1001])], "region_bounds"),
    ],
)
def test_ownership_must_be_issued_and_complete(extra, why):
    a = both()
    m, d = finish(a, [owner("2.10", ["I01"], "item"), *extra])
    assert not m.coverage["complete"] and m.coverage["pending_ids"] == [a.full["2.3"]]
    assert why in {q["reason"] for q in m.coverage["review_required"]}
    assert not m.links and not d["output"]["unrelated"]
    assert len(m.annotations) == 1 and len(m.included) == 2


def test_uncertainty_is_not_an_exclusion_or_an_implicit_owner():
    a = both()
    m, d = finish(
        a,
        [owner("2.10", ["I01"], "item")],
        [{"affected_ids": ["2.3"], "question": "Which edge is shown?", "alternatives": ["left", "right"]}],
    )
    assert not m.coverage["complete"] and m.coverage["pending_islands"] == 1
    assert not m.links and not d["output"]["unrelated"]


def test_wire_separates_exclusions_evidence_and_scoped_text():
    from jsonschema import Draft202012Validator

    a = both()
    schema = a.ownership().schema
    validator = Draft202012Validator(schema)

    def accepted(row):
        return validator.is_valid({"assignments": [row], "uncertain": []})

    exclusion = {"source": "2.3", "kind": "unrelated", "basis": "Administrative label"}
    assert accepted(exclusion)
    assert not accepted(dict(exclusion, owners=[]))
    assert not accepted(dict(exclusion, owners=["I01"], region="whole"))
    assert not accepted(owner("2.3", ["I01"], region="whole"))
    assert accepted(owner("2.10", ["I01"], "item", region="match finish"))
    assert not accepted(owner("2.1", ["I01"]))
    assert not accepted(owner("2.3", ["I05"]))


def test_two_local_conflicts_keep_the_other_item_and_map_by_view():
    from agents.membership16.handoff import bind_review_objects
    from agents.membership_decisions import require_coverage

    a = example()
    first = technical(group(["2.1"], [["2.1"], ["2.1"]]), group(["2.2"]))
    before = deepcopy(first)
    a.group(first)
    a.ownership()
    rows = [owner("2.3", ["I01"], "unrelated", region="whole"), owner("2.10", ["I02"], "item")]
    copy = deepcopy(rows)
    m, audit = finish(a, rows)
    assert first == before and rows == copy
    require_coverage(m)
    output = audit["output"]
    assert len(output["items"]) == 2 and len(m.annotations) == 1
    assert not output["unrelated"] and not m.links
    assert output["island_statuses"][a.full["2.3"]] == "Need Review"
    assert m.coverage["pending_items"] == ["I01"] and not m.coverage["complete"]
    assert bind_review_objects(output, {a.full["2.1"]: "second", a.full["2.2"]: "first"}) == ["second"]
    assert {(r["scope"], r["reason"]) for r in output["review_required"]} == {
        ("item", "invalid_options"), ("island", "owned_exclusion")
    }


def test_only_valid_region_of_shared_source_reaches_registry():
    a = both()
    m, audit = finish(a, [owner("2.3", ["I01"], region=[0, 0, 500, 1000]),
                          owner("2.3", ["I02"], region=[500, 0, 1200, 1000]),
                          owner("2.10", ["I02"], "item")])
    assert not m.coverage["complete"] and m.coverage["pending_islands"] == 0
    assert len(m.links) == 1 and m.links[0]["anchor"] == a.full["2.1"]
    assert m.links[0]["location"]["page_box"] == [10, 20, 60, 220]
    assert not audit["output"]["shared_sources"]
    assert m.coverage["review_required"][0]["reason"] == "region_bounds"


@pytest.mark.parametrize("rows,code", [
    ([owner("2.3", ["I01"]), dict(source="2.3", kind="unrelated", basis="Label")], "overlapping_exclusion"),
    ([owner("2.3", ["I01", "I01"])], "duplicate_owner"),
    ([owner("2.3", ["I01"], "shared")], "shared_without_other_owner"),
    ([owner("2.3", ["I01", "I02"], "item")], "repeated_item_note"),
    ([owner("2.3", ["I01"], "item", region="absent")], "unavailable_text_fragment"),
    ([owner("2.3", ["I01"]), owner("2.3", ["I02"], region=[1, 2, 3, 4])], "whole_partial_overlap"),
    ([owner("2.3", ["I01"], region="whole")], "invalid_assignment"),
    ([owner("2.3", ["I01"], region=[1, 2])], "region_shape"),
    ([owner("2.3", ["I01"], region=[True, 0, 5, 6])], "invalid_assignment"),
])
def test_quarantined_evidence_is_neither_used_nor_excluded(rows, code):
    a = both()
    m, audit = finish(a, [*rows, owner("2.10", ["I02"], "item")])
    assert not m.links and len(m.annotations) == 1 and not audit["output"]["unrelated"]
    assert [r["reason"] for r in m.coverage["review_required"]] == [code]
    assert m.coverage["pending_ids"] == [a.full["2.3"]]


def test_witness_is_not_a_disposition_and_shared_view_is_not_arbitrarily_owned():
    for first, reason in [
        (technical(dict(group(["2.1"]), witnesses=["2.2"])), "missing_view"),
        (technical(group(["2.1", "2.2"]), group(["2.2"])), "conflicting_view"),
    ]:
        a = example()
        a.group(first)
        a.ownership()
        m, audit = finish(a, [owner("2.3", ["I01"]), owner("2.10", ["I01"], "item")])
        assert m.coverage["pending_ids"] == [a.full["2.2"]]
        assert m.coverage["review_required"][0]["reason"] == reason
        assert m.included == {a.full["2.1"]} and not m.edges
        assert audit["output"]["coverage"]["accounted"] == 4


def test_partition_blocks_all_identity_proofs_and_split_keeps_both_groups():
    a = example()
    a.measured["Q001"] = dict(basis="Corresponding span", criteria=["M"], refs=[])
    a.limits.add("Q001")
    a.group(technical(group(["2.1", "2.2"])))
    a.ownership()
    m, d = finish(a, [owner("2.3", ["I01"]), owner("2.10", ["I01"], "item")])
    assert not m.edges and d["pair_scope"]["Q001"] == "unresolved_partition"
    assert d["output"]["pair_decisions"]["Q001"]["verdict"] == "no_direct_link"
    b = example()
    b.measured = a.measured
    b.group(technical(group(["2.1"]), group(["2.2"])))
    b.ownership()
    m, d = finish(b, [owner("2.3", ["I01", "I02"]), owner("2.10", ["I01"], "item")])
    assert len(d["item_components"]) == 2 and not m.edges
    assert m.coverage["pending_items"] == ["I01", "I02"]
    assert m.coverage["review_required"][0]["reason"] == "measured_split"


def test_global_failures_still_stop_and_strict_compiler_rejects_an_omission():
    from agents.membership16.output import Violation, parse

    with pytest.raises(Violation, match="json"):
        parse('{"groups":')
    with pytest.raises(Violation, match="duplicate_key"):
        parse('{"groups":[],"groups":[]}')
    with pytest.raises(Violation, match="no_usable_technical_group"):
        example().group(technical(group(["99.22"])))
    with pytest.raises(Violation, match="reply_schema"):
        both().payload({"assignments": None, "uncertain": []})
    a = both()
    out = a.payload({"assignments": [], "uncertain": []})
    out["review_required"] = []
    with pytest.raises(Violation, match="unaccounted_source"):
        a.packet.compiler.compile_payload(out, assemblies=a.groups)


@pytest.mark.parametrize("split", [True, False])
def test_reserved_locations_and_cuts_follow_a_single_owner_only(split):
    a = example()
    a.sets = [dict(drawing="H47", plans=["2.3"], spans_mm={"2.1": ["333"], "2.2": ["501"]})]
    a.section_uses = {"2.10": dict(plan="2.3", label="G", refs=["m1", "m2", "cap"])}
    a.reserved = a.supports = {"2.3", "2.10"}
    proposals = [group(["2.1"]), group(["2.2"])] if split else [group(["2.1", "2.2"])]
    a.group(technical(*proposals, group(["2.3"]), group(["2.10"])))
    assert set(a.owner) == {"2.1", "2.2"}
    task = a.ownership()
    if split:
        assert len(a.groups) == 2 and not a.fixed and task.targets == ["2.3", "2.10"]
        assert "Paired section G on drawing 2.3" in task.blocks[-1]["text"]
    else:
        assert len(a.groups) == 1 and not task.targets
        assert {k: v["owners"] for k, v in a.fixed.items()} == {"2.3": ["I01"], "2.10": ["I01"]}


def test_confirmed_section_contradicting_a_model_option_is_scoped_to_the_item():
    a = example()
    a.complementary.add("Q001")
    a.group(technical(group(["2.1", "2.2"], [["2.1"], ["2.2"]])))
    a.ownership()
    m, audit = finish(a, [owner("2.3", ["I01"]), owner("2.10", ["I01"], "item")])
    question, = m.coverage["review_required"]
    assert question["reason"] == "section_across_options" and question["scope"] == "item"
    assert question["pair_ids"] == ["Q001"] and not m.edges
    assert audit["output"]["items"][0]["options"] == []
