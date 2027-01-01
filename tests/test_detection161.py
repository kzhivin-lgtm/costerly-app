"""Offline controls for the two-stage 16.1 contract. No project-specific labels."""

import base64
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image

from agents import compact_json
from agents.membership16.contract import schema_for
from agents.membership16.handoff import assemble
from agents.membership16.output import Compiler, Violation
from agents.membership16.request import digest
from agents.membership16.staged import Assembly


def example():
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
        readings=[],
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
    return Assembly(packet, catalog, [], obs, {"pages": [{"page": 2}]}, [], content, {}, "mm")


def group(views, options=()):
    return {
        "views": list(views),
        "options": list(options),
        "criteria": ["G"],
        "witnesses": [],
        "basis": "Corresponding stepped edge.",
    }


def technical(*items):
    return {"groups": list(items), "support_only": [], "uncertain": []}


def owner(s, i, kind="evidence", **kw):
    return dict(source=s, owners=i, kind=kind, basis="Matching edge.", **kw)


def finish(asm, assignments, issues=()):
    reply = {"assignments": assignments, "uncertain": list(issues)}
    payload = asm.payload(reply)
    audit = {}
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
            "fd39a0b6ec931a3b2394aeb4e9977edb7cbba2b86d06b8ee16ad929448fbce65",
            "groups views criteria basis witnesses options support_only uncertain affected_ids question alternatives",
        ),
        (
            second,
            "0cb44ea89752e3ae269307b5ee624466c0792aafec664dda8c5d29373104318d",
            "assignments source owners kind basis region uncertain affected_ids question alternatives",
        ),
    ]:
        assert digest(t.prompt) == sha
        keys = set()

        def visit(schema, keys=keys):
            if "properties" in schema:
                assert not schema["additionalProperties"]
                keys.update(schema["properties"])
                assert set(schema["properties"]) - set(schema["required"]) <= {"region"}
                for row in schema["properties"].values():
                    visit(row)
            if "items" in schema:
                visit(schema["items"])

        visit(t.schema)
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
    with pytest.raises(Violation, match="unresolved_partition"):
        a.group(technical(group(["2.1", "2.2"])))


@pytest.mark.parametrize(
    "views,why",
    [
        (["2.1"], "missing_view"),
        (["2.1", "2.2", "2.1"], "duplicate_view"),
        (["2.1", "2.2", "2.7"], "unissued_view"),
    ],
)
def test_no_silent_group_repair(views, why):
    with pytest.raises(Violation, match=why):
        example().group(technical(group(views)))


@pytest.mark.parametrize(
    "extra,why",
    [
        ([], "missing_ownership"),
        ([owner("2.1", ["I01"])], "reply_schema"),
        ([owner("2.3", ["I01"]), owner("2.3", ["I01"])], "duplicate_use"),
        ([owner("2.3", ["I03"])], "reply_schema"),
        ([owner("2.3", ["I01"], "unrelated")], "owned_exclusion"),
        ([owner("2.3", [])], "empty_owners"),
        ([owner("2.3", ["I01"], region=[1, 1, 20, 1001])], "region_bounds"),
    ],
)
def test_ownership_must_be_issued_and_complete(extra, why):
    with pytest.raises(Violation, match=why):
        finish(both(), [owner("2.10", ["I01"], "item"), *extra])


def test_uncertainty_is_not_an_exclusion_or_an_implicit_owner():
    a = both()
    m, d = finish(
        a,
        [owner("2.10", ["I01"], "item")],
        [{"affected_ids": ["2.3"], "question": "Which edge is shown?", "alternatives": ["left", "right"]}],
    )
    assert not m.coverage["complete"] and m.coverage["pending_islands"] == 1
    assert not m.links and not d["output"]["unrelated"]
