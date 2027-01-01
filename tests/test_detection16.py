"""Fixed mechanical controls. These are not labels for scoring Floor 06 or prompts for Haiku."""

import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents import compact_json, detection_version
from agents.membership16.contract import build, provider_schema
from agents.membership16.handoff import annotation_bindings, assemble, source_zones
from agents.membership16.output import Compiler, Violation
from agents.membership16.request import scope_ids

ROOT = Path(__file__).resolve().parent


def encode(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def decision(
    verdict="no_direct_link",
    codes=(),
    basis="Control only. No specific match.",
    refs=(),
):
    return dict(verdict=verdict, criteria=list(codes), basis=basis, refs=list(refs))


def n33():
    return {
        "pair_decisions": {
            "Q054": decision(
                "same_item",
                "MS",
                "The common return and matching levels meet at the plan corner.",
                ["9.2"],
            ),
            "Q055": decision(
                "b_supports_a",
                "G",
                "Unequal mirror bays above repeated fronts match the corner render.",
            ),
            "Q057": decision(
                "b_supports_a",
                "G",
                "The lower fronts match despite a different visible door count.",
            ),
            "Q059": decision(
                "b_supports_a", "G", "The entrance strip follows the same jamb pattern."
            ),
        },
        "items": [
            {
                "item_id": "I01",
                "technical_views": ["9.3", "9.4"],
                "pair_refs": ["Q054"],
                "supporting_evidence": [
                    {"pair_id": "Q055"},
                    {"pair_id": "Q059"},
                    {"pair_id": "Q057"},
                    {
                        "source_id": "9.2",
                        "basis": "Plan calls 1 and 2 identify both elevations.",
                    },
                    {"source_id": "9.8", "basis": "The schedule identifies N33."},
                ],
                "annotations": [],
                "basis": "Two perpendicular elevations form one corner assembly.",
            }
        ],
    }


def decision_rows(decisions):
    return [dict(pair_id=k, **value) for k, value in decisions.items()]


def by_id(reply):
    return {row["pair_id"]: row for row in reply["pair_decisions"]}


def full_control(index):
    # An explicitly artificial disposition for every other source, solely for omission tests.
    decisions = {k: decision() for k in index["pairs"]}
    part = n33()
    decisions.update(part["pair_decisions"])
    unused = [
        u
        for u in index["islands"] + index["notes"]
        if u not in {f"9.{i}" for i in range(2, 9)}
    ]
    return dict(
        pair_decisions=decision_rows(decisions),
        items=part["items"],
        unrelated=[
            dict(source_id=u, reason="Synthetic exclusion for coverage testing only.")
            for u in unused
        ],
        review_required=[],
    )


def engineered():
    # Same sheet and cross-sheet, visible leading/trailing digits, two owners, one outside note.
    index = dict(
        islands=["1.1", "1.10", "2.1", "1.4", "1.5", "1.6", "1.7", "1.8", "1.9"],
        notes=["N001"],
        pairs={
            "Q001": ["1.1", "1.10"],
            "Q002": ["1.5", "1.1"],
            "Q003": ["1.4", "1.5"],
            "Q004": ["1.1", "1.4"],
            "Q005": ["1.10", "1.5"],
            "X1": ["1.10", "2.1"],
            "X2": ["1.1", "2.1"],
        },
    )
    addr = dict(
        inverse={u: "sheet-" + u.replace(".", "-view-") for u in index["islands"]},
        frames={u: [100, 200, 500, 800] for u in index["islands"]},
        readings={u: [] for u in index["islands"] + index["notes"]},
    )
    addr["inverse"]["N001"] = "independent-note-7"
    addr["readings"]["1.7"] = [
        ("Use oak throughout", "SF007"),
        ("Use iron on returns", "SF008"),
    ]
    addr["readings"]["N001"] = [("Veneer frame as for N33", "SF009")]
    d = {
        "Q001": decision(
            "same_item",
            "M",
            "Both left returns carry the sole 2423 mm span between the same posts.",
        ),
        "Q002": decision(
            "a_supports_b", "G", "The rear slots follow the cabinet grille."
        ),
        "Q003": decision(
            "b_supports_a", "G", "The foreground handle has the same turn."
        ),
        "Q004": decision(
            "incompatible", "D", "Distinct item marks locate separate products."
        ),
        "Q005": decision(
            "b_supports_a", "G", "The rear slots are visible in the side return."
        ),
        "X1": decision(
            "same_item", "GS", "A blue band turns at the same profiled joint.", ["1.9"]
        ),
        "X2": decision("no_direct_link", [], "The oblique view hides both ends."),
    }
    data = dict(
        pair_decisions=decision_rows(d),
        items=[
            dict(
                item_id="I01",
                technical_views=["1.1", "1.10", "2.1"],
                pair_refs=["Q001", "X1"],
                supporting_evidence=[
                    dict(pair_id="Q002", scope="region", region=[0, 0, 500, 600]),
                    dict(
                        source_id="1.9",
                        basis="The return and jamb identify the parent.",
                    ),
                ],
                annotations=[
                    dict(
                        source_id="1.7",
                        basis="The finish covers both cabinets.",
                        scope="shared",
                        region="Use oak",
                    ),
                    dict(
                        source_id="1.7",
                        basis="Only the returns are iron.",
                        scope="item",
                        region="Use iron",
                    ),
                    dict(
                        source_id="N001",
                        basis="The note addresses this frame. N33 is an example.",
                        scope="item",
                    ),
                ],
                basis="Three views show a continuous cabinet.",
            ),
            dict(
                item_id="I02",
                technical_views=["1.4"],
                pair_refs=[],
                supporting_evidence=[
                    dict(pair_id="Q003", scope="region", region=[500, 200, 1000, 1000])
                ],
                annotations=[
                    dict(
                        source_id="1.7",
                        scope="shared",
                        region="Use oak",
                        basis="Both cabinets share this finish.",
                    )
                ],
                basis="The freestanding counter has closed ends and a distinct mark from the cabinet.",
            ),
        ],
        unrelated=[dict(source_id="1.8", reason="Administrative note.")],
        review_required=[
            dict(
                affected_ids=["1.6", "1.5"],
                question="Is the obscured side strip the separate return?",
                alternatives=[
                    "Use the strip as the return.",
                    "Keep the strip as scene context.",
                ],
            )
        ],
    )
    return index, addr, data


def consumer_controls(index, schema, addr):
    checks = []

    def passed(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    def reject(engine, name, candidate, code):
        try:
            engine.compile(
                candidate if isinstance(candidate, str) else encode(candidate)
            )
        except Violation as e:
            passed(name, e.code == code or (type(code) == tuple and e.code in code))
        else:
            raise AssertionError("unexpectedly accepted " + name)

    gate = Compiler(index, schema, addr)
    whole = full_control(index)
    output = gate.compile(encode(whole))
    passed(
        "full mechanical coverage",
        output["coverage"]
        == dict(
            expected_pairs=116,
            answered_pairs=116,
            islands=89,
            independent_notes=0,
            accounted=89,
            pending=0,
            questions=0,
            review_sources=0,
        ),
    )
    passed(
        "N33 pair and three directed plus two off-queue sources",
        [v["source_id"] for v in output["items"][0]["technical_views"]]
        == ["sheet-9-view-3", "sheet-9-view-4"]
        and [v["source_id"] for v in output["items"][0]["supporting_evidence"]]
        == [f"sheet-9-view-{i}" for i in [5, 6, 7, 2, 8]],
    )
    passed(
        "witness never auto-assigns",
        len(output["items"][0]["supporting_evidence"]) == 5
        and output["shared_sources"] == {},
    )
    for i, k in enumerate(index["pairs"]):
        bad = deepcopy(whole)
        del bad["pair_decisions"][i]
        reject(gate, "missing comparison " + k, bad, "pair_coverage")
        repeated = deepcopy(whole)
        repeated["pair_decisions"].append(deepcopy(repeated["pair_decisions"][i]))
        reject(gate, "duplicate comparison " + k, repeated, "duplicate_pair_id")
    for k in index["islands"]:
        bad = deepcopy(whole)
        bad["unrelated"] = [row for row in bad["unrelated"] if row["source_id"] != k]
        if k in ("9.3", "9.4"):
            bad["items"][0]["technical_views"].remove(k)
        elif k in ("9.2", "9.8", "9.5", "9.6", "9.7"):
            i = {"9.2": 3, "9.8": 4, "9.5": 0, "9.6": 2, "9.7": 1}[k]
            del bad["items"][0]["supporting_evidence"][i]
        reject(
            gate,
            "missing disposition " + k,
            bad,
            ("unaccounted_source", "identity_target", "missing_direct_use"),
        )
    # Unknown or duplicate key, bad name, omitted field, empty proof and contradictory owner.
    reject(
        gate,
        "duplicate raw pair",
        encode(whole).replace('"pair_id":', '"pair_id":"Q054","pair_id":', 1),
        "duplicate_key",
    )
    reject(gate, "truncated reply", encode(whole)[:-3], "json")
    for label, body in (
        ("root", whole),
        ("decision", by_id(whole)["Q054"]),
        ("item", whole["items"][0]),
    ):
        for field in list(body) + ["confidence"]:
            bad = deepcopy(whole)
            target = {
                "root": bad,
                "decision": by_id(bad)["Q054"],
                "item": bad["items"][0],
            }[label]
            if field in target:
                del target[field]
            else:
                target[field] = 1
            reject(gate, label + " field " + field, bad, "schema")
    mini, mini_addr, example = engineered()
    engine = Compiler(mini, build(mini)[1], mini_addr)
    complete = engine.compile(encode(example))
    aliases = mini_addr["inverse"]
    passed(
        "89 roster includes genuine multi-digit indices",
        "3.1" in index["islands"] and "3.10" in index["islands"],
    )
    passed(
        "short string IDs round trip independently",
        [v["source_id"] for v in complete["items"][0]["technical_views"]]
        == [aliases[u] for u in ("1.1", "1.10", "2.1")],
    )
    passed(
        "transitive neutral",
        complete["pair_decisions"]["X2"]["verdict"] == "no_direct_link",
    )
    passed(
        "multi-criterion single explanation",
        complete["pair_decisions"]["X1"]["criteria"] == ["G", "S"]
        and len(complete["pair_decisions"]["X1"]) == 5,
    )
    passed("single-view owner", complete["single_view_ids"] == [aliases["1.4"]])
    passed(
        "shared photo and common note",
        complete["shared_sources"]
        == {aliases[k]: ["I01", "I02"] for k in ["1.5", "1.7"]},
    )
    passed(
        "review isolates the unresolved use",
        complete["island_statuses"][aliases["1.5"]] == "Member"
        and complete["island_statuses"][aliases["1.6"]] == "Need Review"
        and complete["coverage"]["pending"] == 1
        and complete["coverage"]["review_sources"] == 2,
    )
    passed(
        "context-only disposition",
        complete["island_statuses"][aliases["1.8"]] == "Unrelated",
    )
    passed(
        "box restores page location",
        complete["items"][0]["supporting_evidence"][0]["location"]["page_box"]
        == [100, 200, 300, 560],
    )
    passed(
        "two fragment references",
        [u["location"]["fact_ids"] for u in complete["items"][0]["annotations"][:2]]
        == [["SF007"], ["SF008"]],
    )
    passed(
        "independent note",
        complete["note_statuses"] == {"independent-note-7": "Member"},
    )
    passed(
        "one source two supporting pairs counted once",
        len(complete["items"][0]["supporting_evidence"]) == 2,
    )
    for scope in ("page", "document"):
        cand = deepcopy(example)
        for item in cand["items"]:
            item["annotations"][0]["scope"] = scope
        check_out = engine.compile(encode(cand))
        passed(
            "annotation scope " + scope,
            all(row["annotations"][0]["scope"] == scope for row in check_out["items"]),
        )
    for code in "DMGS":
        cand = deepcopy(example)
        by_id(cand)["Q001"]["criteria"] = [code]
        passed(
            "single decisive " + code,
            engine.compile(encode(cand))["pair_decisions"]["Q001"]["criteria"]
            == [code],
        )
    cand = deepcopy(example)
    cand["items"][0]["supporting_evidence"][1].update(
        scope="region", region=[1, 3, 20, 405]
    )
    passed(
        "partial unqueued support",
        engine.compile(encode(cand))["items"][0]["supporting_evidence"][1]["location"][
            "region"
        ]
        == [1, 3, 20, 405],
    )
    cand = deepcopy(example)
    part = cand["items"][0]["supporting_evidence"].pop(0)
    cand["items"][0]["annotations"].append(dict(part, scope="item"))
    passed(
        "directed note use",
        engine.compile(encode(cand))["items"][0]["annotations"][-1]["pair_id"]
        == "Q002",
    )
    cand = deepcopy(example)
    cand["items"][1]["technical_views"] = [
        dict(source_id="1.4", scope="region", region=[0, 0, 350, 600])
    ]
    cand["items"].append(
        dict(
            item_id="I03",
            technical_views=[
                dict(source_id="1.4", scope="region", region=[600, 0, 950, 600])
            ],
            pair_refs=[],
            supporting_evidence=[],
            annotations=[],
            basis="Separate labelled product to the right of the gap.",
        )
    )
    passed(
        "distinct technical regions",
        engine.compile(encode(cand))["shared_sources"][aliases["1.4"]]
        == ["I02", "I03"],
    )

    def negative(name, code, mut):
        candidate = deepcopy(example)
        mut(
            candidate,
            by_id(candidate),
            candidate["items"][0],
            candidate["items"][1],
        )
        reject(engine, name, candidate, code)

    negative("unknown pair", "schema", lambda r, p, a, b: p["Q001"].update(pair_id="Q999"))
    negative(
        "wrong verdict",
        "schema",
        lambda r, p, a, b: p["Q001"].update(verdict="confirm"),
    )
    negative(
        "wrong criterion", "schema", lambda r, p, a, b: p["Q001"].update(criteria=["Z"])
    )
    negative(
        "unissued witness", "schema", lambda r, p, a, b: p["Q001"].update(refs=["9.7"])
    )
    negative(
        "endpoint as witness",
        "endpoint_as_witness",
        lambda r, p, a, b: p["Q001"].update(refs=["1.1"]),
    )
    negative(
        "duplicate criterion",
        "duplicate_criterion",
        lambda r, p, a, b: p["Q001"].update(criteria=["G", "G"]),
    )
    negative(
        "missing basis", "empty_string", lambda r, p, a, b: p["Q001"].update(basis=" ")
    )
    negative(
        "absent criterion",
        "missing_criterion",
        lambda r, p, a, b: p["Q001"].update(criteria=[]),
    )
    negative(
        "incompatible indirect conflict",
        "conflicting_group",
        lambda r, p, a, b: p["X2"].update(verdict="incompatible", criteria=["D"]),
    )
    negative(
        "reversed support",
        "support_target",
        lambda r, p, a, b: p["Q002"].update(verdict="b_supports_a"),
    )
    negative(
        "unrelated pair for identity",
        "wrong_identity_verdict",
        lambda r, p, a, b: a["pair_refs"].append("X2"),
    )
    negative(
        "unsupported group",
        "unproven_group",
        lambda r, p, a, b: a["pair_refs"].remove("X1"),
    )
    negative(
        "no evidence for group",
        "unproven_group",
        lambda r, p, a, b: a.update(pair_refs=[]),
    )
    negative(
        "empty item", "empty_item", lambda r, p, a, b: b.update(technical_views=[])
    )
    negative(
        "duplicate item", "duplicate_item", lambda r, p, a, b: b.update(item_id="I01")
    )
    negative("unrelated item ID", "item_id", lambda r, p, a, b: b.update(item_id="N33"))
    negative(
        "numeric island", "schema", lambda r, p, a, b: b.update(technical_views=[1.4])
    )
    negative(
        "unknown island", "schema", lambda r, p, a, b: b.update(technical_views=["9.1"])
    )
    negative(
        "long island",
        "schema",
        lambda r, p, a, b: b.update(technical_views=["sheet-1-view-4"]),
    )
    negative(
        "missing independent note",
        "unaccounted_source",
        lambda r, p, a, b: a["annotations"].pop(),
    )
    negative(
        "copy across owners without scope",
        "duplicate_technical_owner",
        lambda r, p, a, b: b.update(technical_views=["1.1"]),
    )
    negative(
        "omitted review",
        "unaccounted_source",
        lambda r, p, a, b: r.update(review_required=[]),
    )
    negative(
        "one alternative",
        "alternatives",
        lambda r, p, a, b: r["review_required"][0].update(alternatives=["Yes"]),
    )
    negative(
        "question without target",
        "review_scope",
        lambda r, p, a, b: r["review_required"][0].update(affected_ids=[]),
    )
    negative(
        "extra exclusion",
        "overlapping_exclusion",
        lambda r, p, a, b: r["unrelated"].append(dict(source_id="1.1", reason="wrong")),
    )
    negative(
        "duplicate use",
        "duplicate_use",
        lambda r, p, a, b: a["supporting_evidence"].append(a["supporting_evidence"][1]),
    )
    negative(
        "reverse owner",
        "wrong_support_direction_or_owner",
        lambda r, p, a, b: b["supporting_evidence"][0].update(pair_id="Q005"),
    )
    negative(
        "two representations",
        "schema",
        lambda r, p, a, b: b["supporting_evidence"][0].update(
            source_id="1.5", basis="x"
        ),
    )
    negative(
        "repeat direct proof",
        "repeat_direct_evidence",
        lambda r, p, a, b: b.update(
            supporting_evidence=[dict(source_id="1.5", basis="x")]
        ),
    )
    negative(
        "scope without box",
        "schema",
        lambda r, p, a, b: b["supporting_evidence"][0].pop("region"),
    )
    negative(
        "bad box length",
        "region_shape",
        lambda r, p, a, b: b["supporting_evidence"][0].update(region=[0, 1, 2]),
    )
    negative(
        "box overflow",
        "region_bounds",
        lambda r, p, a, b: b["supporting_evidence"][0].update(region=[0, 1, 2000, 340]),
    )
    negative(
        "negative box",
        "region_bounds",
        lambda r, p, a, b: b["supporting_evidence"][0].update(region=[760, 5, 30, 80]),
    )
    negative(
        "shared scope without other owner",
        "shared_without_other_owner",
        lambda r, p, a, b: b.update(annotations=[]),
    )
    negative(
        "unseen OCR",
        "unavailable_text_fragment",
        lambda r, p, a, b: a["annotations"][1].update(region="No such text"),
    )
    negative(
        "ambiguous OCR",
        "ambiguous_text_fragment",
        lambda r, p, a, b: a["annotations"][1].update(region="Use"),
    )
    negative(
        "whole and same partial use",
        "whole_partial_overlap",
        lambda r, p, a, b: a["supporting_evidence"].append(dict(pair_id="Q005")),
    )
    cand = deepcopy(example)
    cand["items"][0]["annotations"].append(
        dict(pair_id="Q002", scope="item", region=[510, 0, 900, 150])
    )
    passed(
        "second distinct fragment from directed source",
        len(engine.compile(encode(cand))["items"][0]["annotations"]) == 4,
    )
    cand = deepcopy(example)
    cand["items"][0]["basis"] = (
        "1.1 shows a complete cabinet front despite its Supporting Evidence label."
    )
    hypothetical = deepcopy(mini_addr)
    hypothetical["labels"] = {"1.1": ("section", "Supporting Evidence")}
    retained = Compiler(mini, build(mini)[1], hypothetical).compile(encode(cand))
    passed(
        "role hint does not exclude view or erase original label",
        retained["original_labels"][aliases["1.1"]]["role"] == "Supporting Evidence"
        and retained["items"][0]["technical_views"][0]["source_id"] == aliases["1.1"],
    )
    cand = deepcopy(example)
    by_id(cand)["Q003"].update(decision())
    cand["items"][1]["supporting_evidence"] = []
    retained = engine.compile(encode(cand))
    passed(
        "confirmed rear, disputed second use",
        retained["island_statuses"][aliases["1.5"]] == "Member"
        and aliases["1.5"] not in retained["shared_sources"]
        and aliases["1.5"] in retained["review_required"][0]["affected_ids"],
    )
    negative(
        "duplicated direct key in item",
        "duplicate_pair_ref",
        lambda r, p, a, b: a["pair_refs"].append("Q001"),
    )
    negative(
        "identity used as support",
        "wrong_support_verdict",
        lambda r, p, a, b: b["supporting_evidence"][0].update(pair_id="Q001"),
    )
    negative(
        "two whole uses of same pair",
        "duplicate_use",
        lambda r, p, a, b: b["supporting_evidence"].append(b["supporting_evidence"][0]),
    )
    negative(
        "source incompatible with one owner view",
        "conflicting_use",
        lambda r, p, a, b: p["Q005"].update(verdict="incompatible"),
    )
    negative(
        "mixed annotation scopes",
        "mixed_annotation_scopes",
        lambda r, p, a, b: b["annotations"][0].update(scope="item"),
    )
    negative(
        "duplicate review",
        "duplicate_review",
        lambda r, p, a, b: r["review_required"].append(r["review_required"][0]),
    )
    negative(
        "duplicate item number",
        "duplicate_item_number",
        lambda r, p, a, b: b.update(item_id="I001"),
    )
    negative(
        "foreign note as technical view",
        "schema",
        lambda r, p, a, b: b.update(technical_views=["N001"]),
    )
    negative(
        "same alternative twice",
        "alternatives",
        lambda r, p, a, b: r["review_required"][0].update(
            alternatives=["Left", " left "]
        ),
    )
    negative(
        "exclusion and open question",
        "review_scope",
        lambda r, p, a, b: r["review_required"][0]["affected_ids"].append("1.8"),
    )
    negative(
        "criterion essay surplus",
        "schema",
        lambda r, p, a, b: p["X1"].update(
            criterion_explanations={"G": "blue", "S": "joint"}
        ),
    )
    negative(
        "confidence on use",
        "schema",
        lambda r, p, a, b: b["supporting_evidence"][0].update(confidence=0.8),
    )
    negative(
        "undeclared text scope",
        "schema",
        lambda r, p, a, b: b["annotations"][0].update(scope="general"),
    )
    negative(
        "missing annotation scope",
        "schema",
        lambda r, p, a, b: b["annotations"][0].pop("scope"),
    )
    negative(
        "independent note pixel coordinates",
        "no_source_frame",
        lambda r, p, a, b: a["annotations"][-1].update(region=[1, 1, 300, 300]),
    )
    negative(
        "witness without disposition",
        "unaccounted_source",
        lambda r, p, a, b: a["supporting_evidence"].pop(),
    )
    cand = deepcopy(example)
    by_id(cand)["Q005"].update(decision())
    by_id(cand)["Q002"].update(decision())
    cand["items"][0]["supporting_evidence"][0] = dict(
        source_id="1.5",
        basis="The photo locates the outlet.",
        scope="region",
        region=[0, 0, 500, 600],
    )
    passed(
        "shared owner without directed comparison",
        engine.compile(encode(cand))["shared_sources"][aliases["1.5"]]
        == ["I01", "I02"],
    )
    return checks, whole


REVIEW = {
    "prompt": "4d6415a5e463a501695eabfe15badc5e8970774d70d6ac0d85365c2b88669302",
    "schema": "51a791f39c02935e9c2a539dcc34ad381845b3dd3ff096210b7455f6bd4c873a",
    "index": "70e32db88c040743af5ee8e89fd2df254f1b2e8e8a866e9d10e44bb80105fb18",
}


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def check(ok, message):
    assert ok, message


def grammar(idx, prompt, schema):
    """Independent allowlist, including allowed combinations and both directions."""
    d = schema["$defs"]
    declared = set()

    def fields(node, required, optional=""):
        req = required.split()
        check(
            node["type"] == "object" and node["additionalProperties"] is False,
            "open object",
        )
        check(set(node["properties"]) == set(req + optional.split()), "field set")
        check(
            set(node["required"]) == set(req) and len(node["required"]) == len(req),
            "required",
        )
        for name in node["properties"]:
            check(name in prompt, "undocumented field")
        declared.update(node["properties"])

    fields(schema, "pair_decisions items unrelated review_required")
    fields(d["decision"], "pair_id verdict criteria basis refs")
    fields(
        d["item"],
        "item_id technical_views pair_refs supporting_evidence annotations basis",
    )
    fields(d["exclusion"], "source_id reason")
    fields(d["question"], "affected_ids question alternatives")
    fields(d["technical"]["anyOf"][1], "source_id scope region")
    for branch, names in zip(
        d["support"]["anyOf"],
        [
            "pair_id",
            "source_id basis",
            "pair_id scope region",
            "source_id basis scope region",
        ],
        strict=True,
    ):
        fields(branch, names)
    for branch, names in zip(
        d["annotation"]["anyOf"],
        ["pair_id scope", "source_id basis scope"],
        strict=True,
    ):
        fields(branch, names, "region")
        check(
            branch["properties"]["scope"]["enum"]
            == ["item", "shared", "page", "document"],
            "annotation scope",
        )
    pair = schema["properties"]["pair_decisions"]
    check(pair == {"type": "array", "items": {"$ref": "#/$defs/decision"}}, "decision array")
    check(d["decision"]["properties"]["pair_id"] == {"$ref": "#/$defs/pair_id"}, "ID type")
    check(d["pair_id"]["enum"] == list(idx["pairs"]), "pair keys")
    check(f'Return exactly {len(idx["pairs"])} records in pair_decisions.' in prompt, "count")
    check("keyed object" not in prompt and "One property per" not in prompt, "obsolete format")
    check(d["island_id"]["enum"] == idx["islands"], "island domain")
    check(
        d["decision"]["properties"]["verdict"]["enum"]
        == [
            "same_item",
            "a_supports_b",
            "b_supports_a",
            "incompatible",
            "no_direct_link",
        ],
        "verdict vocabulary",
    )
    check(
        d["decision"]["properties"]["criteria"]["items"]["enum"] == list("DMGS"),
        "criterion vocabulary",
    )
    visited = set()

    def walk(n):
        if isinstance(n, dict):
            if "$ref" in n:
                name = n["$ref"].removeprefix("#/$defs/")
                if name not in visited:
                    visited.add(name)
                    walk(d[name])
            for key, v in n.items():
                if key != "$defs":
                    walk(v)
        if isinstance(n, list):
            for v in n:
                walk(v)

    walk(schema)
    check(visited == set(d), "unused definition")
    verdicts = d["decision"]["properties"]["verdict"]["enum"]
    check(re.findall(r"^- `([a-z_]+)` ", prompt, re.M) == [*schema["properties"], *verdicts],
          "missing or extra section or verdict")
    check(re.findall(r"^- \*\*([A-Z]) · ", prompt, re.M) == list("DMGS"), "criterion instructions")
    # scope and region are documented inline in the object shapes below.
    check(set(re.findall(r"`([a-z_]+)`", prompt)) == (declared - {"scope", "region"}) | set(verdicts),
          "unmapped output vocabulary")
    for key, slot in (("support", "supporting_evidence"), ("annotation", "annotations")):
        shapes = [
            "{" + ", ".join(name if name in branch["required"] else name + "?"
                            for name in branch["properties"]) + "}"
            for branch in d[key]["anyOf"]
        ]
        check(f"For {slot} use {' or '.join(shapes)}." in prompt, f"{slot} shapes")
    check('use {source_id, scope: "region", region} with a box' in prompt, "technical portion")
    check("including material counterevidence" in prompt, "counterevidence")
    check("same short island ID in the inventory, crop captions and overview labels" in prompt,
          "consistent island aliases")
    check("report each independent" not in prompt.lower(), "old reporting instruction")
    check(digest(prompt) == REVIEW["prompt"], "unreviewed wording")
    check(digest(encode(schema)) == REVIEW["schema"], "unreviewed schema")
    check(digest(encode(idx)) == REVIEW["index"], "unreviewed index")


def roster():
    return json.loads((ROOT / "detection16_queue.json").read_text())


def test_approved_contract_with_every_omission():
    idx = roster()
    prompt, schema, sections = build(idx)
    grammar(idx, prompt, schema)
    assert set(sections) == set(
        "task shape queue verdict evidence criteria strength group uses notes finish".split()
    )
    addresses = {
        "inverse": {u: "sheet-" + u.replace(".", "-view-") for u in idx["islands"]}
    }
    cases, _ = consumer_controls(idx, schema, addresses)
    assert len(cases) == 422
    remote = provider_schema(schema)
    assert digest(encode(remote)) == "42e8d11443b553f7e47960a1480d649359f067f17fcc9fee06fce80d74bc12d7"
    assert all(remote["$defs"][k] == {"type": "string"} for k in ("pair_id", "island_id"))
    assert schema["$defs"]["pair_id"]["enum"] == list(idx["pairs"])
    wire = {
        "system": [{"type": "text", "text": prompt}],
        "output_config": {"format": {"type": "json_schema", "schema": remote}},
    }
    literal, inverse = compact_json.prepare(wire)
    assert literal == wire and inverse is None


def test_array_identity_coverage_is_by_id_not_length_or_order():
    idx = roster()
    _, schema, _ = build(idx)
    gate = Compiler(idx, schema, {"inverse": {u: u for u in idx["islands"]}})
    expected = full_control(idx)
    ordered = gate.compile_payload(expected)
    raw = deepcopy(expected)
    raw["pair_decisions"].reverse()
    saved = encode(raw)
    assert gate.compile_payload(raw) == ordered
    assert encode(raw) == saved
    assert list(ordered["pair_decisions"]) == list(idx["pairs"])
    rows = raw["pair_decisions"]
    rows[0]["pair_id"] = rows[-1]["pair_id"]
    assert len(rows) == len(idx["pairs"])
    with pytest.raises(Violation, match="duplicate_pair_id Q001"):
        gate.compile_payload(raw)
    rows[0]["pair_id"] = "Q999"
    with pytest.raises(Violation, match="schema"):
        gate.compile_payload(raw)
    raw["pair_decisions"] = by_id(expected)
    with pytest.raises(Violation, match="schema"):
        gate.compile_payload(raw)


def test_provider_schema_keeps_vocabulary_and_python_enforces_all_id_domains():
    idx, addr, payload = engineered()
    _, local, _ = build(idx)
    wire = provider_schema(local)
    for domain in ("pair_id", "island_id", "source_id"):
        assert wire["$defs"][domain] == {"type": "string"}
        assert local["$defs"][domain]["enum"]
        wire["$defs"][domain]["enum"] = local["$defs"][domain]["enum"]
    assert wire == local
    payload["items"][0]["annotations"][-1]["source_id"] = "N999"
    with pytest.raises(Violation, match="schema"):
        Compiler(idx, local, addr).compile_payload(payload)


def test_excess_or_missing_instructions_and_schema_are_caught():
    idx = roster()
    prompt, schema, _ = build(idx)
    for bad in [
        prompt + "Report each independent finding separately.",
        prompt + " Return confidence.",
        prompt.replace("including material counterevidence", ""),
        prompt.replace("region?", "region"),
        prompt.replace("a_supports_b", "b_supports_a"),
        prompt.replace("For supporting_evidence use {pair_id}", "For supporting_evidence use {pair_id, basis}"),
        prompt.replace("Use [] only for no_direct_link with no relevant cue.", ""),
    ]:
        assert bad != prompt
        with pytest.raises(AssertionError):
            grammar(idx, bad, schema)
    for edit in [
        lambda z: z["$defs"]["decision"]["properties"].pop("refs"),
        lambda z: z["$defs"]["item"]["properties"].update(
            confidence={"type": "number"}
        ),
        lambda z: z["$defs"]["decision"]["required"].remove("basis"),
        lambda z: z["$defs"].update(score={"type": "integer"}),
        lambda z: z["$defs"]["decision"]["properties"]["verdict"]["enum"].append(
            "maybe"
        ),
        lambda z: z["$defs"]["decision"]["properties"]["verdict"]["enum"].reverse(),
        lambda z: z["$defs"]["decision"]["required"].remove("pair_id"),
        lambda z: z["properties"]["pair_decisions"].update(type="object"),
    ]:
        bad = deepcopy(schema)
        edit(bad)
        with pytest.raises(AssertionError):
            grammar(idx, prompt, bad)


def test_empty_queue_no_phantom_keys_or_unknown_arm(monkeypatch):
    monkeypatch.delenv("COSTERLY_MEMBERSHIP_VARIANT", raising=False)
    assert detection_version.membership_variant() == "A"
    monkeypatch.setenv("COSTERLY_MEMBERSHIP_VARIANT", "C")
    assert detection_version.membership_variant() == "C"
    with pytest.raises(ValueError):
        detection_version.membership_variant("B")
    idx = dict(islands=["2.10", "2.1"], notes=["N001"], pairs={})
    prompt, schema, _ = build(idx)
    assert (
        "pair_decisions as []" in prompt
        and "pair_id" not in prompt
        and "same_item" not in prompt
    )
    assert "pair_id" not in schema["$defs"] and "decision" not in schema["$defs"]
    addr = dict(inverse={"2.10": "u", "2.1": "v", "N001": "a"})
    engine = Compiler(idx, schema, addr)
    response = dict(
        pair_decisions=[],
        items=[
            dict(
                item_id="I01",
                technical_views=["2.10"],
                pair_refs=[],
                supporting_evidence=[
                    dict(source_id="2.1", basis="Matching elevation.")
                ],
                annotations=[dict(source_id="N001", basis="A leader.", scope="item")],
                basis="Whole elevation.",
            )
        ],
        unrelated=[],
        review_required=[],
    )
    assert engine.compile_payload(response)["single_view_ids"] == ["u"]
    with pytest.raises(Violation, match="pair_coverage"):
        engine.compile_payload(dict(response, pair_decisions=["Q001"]))
    response["items"][0]["pair_refs"].append("Q001")
    with pytest.raises(Violation, match="wrong_identity_verdict"):
        engine.compile_payload(response)


def test_scope_aliases_do_not_change_text_and_page_heading():
    uid = "sheet-1-view-10"
    row = dict(island_ids=[uid], annotation_ids=["note"], text=uid, leader_hint=uid)
    heading = dict(group_id=uid, heading_scope="page")
    data = dict(
        rows=[row],
        catalog={uid: heading},
        notes=[dict(annotation_id="note")],
        inventory=[],
        context=dict(pages=[], templates={}),
    )
    scope_ids(data, {uid: "1.10", "note": "N001"})
    assert heading["heading_scope"] == "page" and row == dict(
        island_ids=["1.10"], annotation_ids=["N001"], text=uid, leader_hint="1.10"
    )


def test_registry_uses_only_proven_components_and_explicit_note_fragments():
    idx, addr, payload = engineered()
    catalog = {
        uid: dict(page_number=int(k.partition(".")[0]), bbox={})
        for k, uid in addr["inverse"].items()
        if k in idx["islands"]
    }
    packet = SimpleNamespace(
        index=idx,
        schema=build(idx)[1],
        compiler=Compiler(idx, build(idx)[1], addr),
        pairs=idx["pairs"],
    )
    audit = {}
    membership = assemble(payload, packet=packet, catalog=catalog, diagnostics=audit)
    out = audit["output"]
    assert [e["pair_id"] for e in membership.edges] == ["Q001", "X1"]
    assert (
        not membership.render_decisions
        and membership.cross["X1"]["verdict"] == "same_item"
    )
    zones = source_zones(catalog, membership.links)
    fragments = [
        z for z in zones["proposals"] if z["source_id"] == addr["inverse"]["1.5"]
    ]
    assert len(fragments) == 2 and len({z["anchor"] for z in fragments}) == 2
    assert list(fragments[0]["bbox"].values()) == [100, 200, 300, 560]
    notes = [
        dict(
            annotation_id=addr["inverse"]["1.7"],
            source_facts=[
                dict(text=text, fact_id=fid) for text, fid in addr["readings"]["1.7"]
            ],
        )
    ]
    notes.append(
        dict(
            annotation_id=addr["inverse"]["N001"],
            source_facts=[dict(text=t, fact_id=f) for t, f in addr["readings"]["N001"]],
        )
    )
    registry = {
        "objects": [
            dict(
                object_id=row["item_id"],
                visual_group_ids=[v["source_id"] for v in row["technical_views"]],
            )
            for row in out["items"]
        ]
    }
    bindings = annotation_bindings(
        notes, membership.annotations, registry, out, catalog=catalog, readings=[]
    )
    assert [(b["source_facts"][0]["text"], b["object_ids"]) for b in bindings] == [
        ("Use oak", ["I01", "I02"]),
        ("Use iron", ["I01"]),
        ("Veneer frame as for N33", ["I01"]),
    ]


def test_embedded_annotations_preserve_the_recipient_and_limit_the_readings():
    from agents.detection_shared_sources import KEYS

    uid = "sheet-1-view-3"
    page = dict(zip(KEYS, [0, 0, 100, 100], strict=True))
    catalog = {uid: dict(page_number=1, bbox=page)}
    readings = [
        dict(
            fact_id=f"f{i}",
            island_ids=[uid],
            text=word,
            bbox=dict(zip(KEYS, coords, strict=True)),
        )
        for i, (word, coords) in enumerate(
            [("oak", [2, 4, 18, 7]), ("steel", [62, 3, 90, 8])]
        )
    ]
    proposals = [
        dict(
            annotation_id=uid,
            view_ids=["recipient"],
            reason="Adjacent mark.",
            scope="item",
            location={"page_box": [0, 0, 40, 100], "region": [0, 0, 400, 1000]},
        )
    ]
    registry = dict(
        objects=[
            dict(object_id="O01", visual_group_ids=[uid]),
            dict(object_id="O02", visual_group_ids=["recipient"]),
        ]
    )
    (note,) = annotation_bindings(
        [], proposals, registry, {}, catalog=catalog, readings=readings
    )
    assert note["object_ids"] == ["O02"] and note["source_facts"] == [readings[0]]
    assert (
        note["bbox"]["bottom_right_x"] == 40
        and catalog[uid]["bbox"]["bottom_right_x"] == 100
    )


def test_duplicate_or_invalid_tokens_use_the_same_parser_as_the_adapter():
    from agents.membership16.output import parse, resolve_region
    from agents.membership_input import parse_answer

    for source, code in [
        ('{"items":[],"items":[]}', "duplicate_key"),
        ('{"x":NaN}', "invalid_number"),
    ]:
        with pytest.raises(json.JSONDecodeError):
            parse_answer(source)
        with pytest.raises(Violation, match=code):
            parse(source)
    with pytest.raises(Violation, match="ambiguous_text_fragment"):
        resolve_region("1.1", "22", {"readings": {"1.1": [("222", "SF001")]}})
