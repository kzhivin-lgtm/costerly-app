"""Release invariants for the observations-only request and its single Python assembly."""

from copy import deepcopy
from types import SimpleNamespace

import pytest
from island_fixture import fact, observation

from agents import compact_json
from agents import membership_observations as assembly
from agents.detection_ordinary_membership import kind_of
from agents.membership_decisions import MembershipCoverageError
from agents.membership_input import contract, parse_answer
from agents.membership_observations.contract import Tasks, audit
from agents.membership_observations.native import evidence


def issued():
    pairs = {"Q001": ("image", "view")}
    tasks = Tasks(
        pairs,
        ("view",),
        ("image", "note"),
        frozenset({"image", "view", "note", "other"}),
        frozenset({"view", "other"}),
        {"view-D001": "view", "other-D001": "other"},
        pairs,
    )
    reply = {
        "answers": [
            observation(
                "Q001",
                fact(
                    "correspondence",
                    "The shelf steps down on the left.",
                    source_id="image",
                    target_id="view",
                ),
            ),
            observation(
                "view",
                fact("completeness", "Entire elevation bounded by side panels."),
                fact("alternative", "The mirrored run is identified separately."),
            ),
            observation("image", pairs=["Q001"]),
            observation(
                "note",
                fact(
                    "scope",
                    "The grain arrow points to the elevation.",
                    "Documentary Relations",
                    source_id="note",
                    target_id="view",
                ),
            ),
        ],
        "issues": [],
    }
    assert audit(reply, tasks) == []
    return tasks, reply


def test_provider_schema_is_never_discovery_or_legacy_grammar():
    _, schema = contract()
    assert compact_json.membership_observation_schema(schema)
    assert kind_of({"output_config": {"format": {"schema": schema}}}) == "membership"
    assert not compact_json.membership_observation_schema(
        {"properties": {"answers": {}, "issues": {}}}
    )
    with pytest.raises(ValueError, match="Duplicate Membership"):
        parse_answer('{"answers":[{"task_id":"a","task_id":"b"}],"issues":[]}')


@pytest.mark.parametrize(
    "reason",
    [
        "unissued_task",
        "duplicate_task",
        "task_order",
        "missing_task",
        "partial_direction",
        "missing_alternatives",
        "foreign_measurement",
        "repeated_queued_use",
        "missing_competitor",
        "empty_observation",
        "foreign_pair_ref",
    ],
)
def test_broken_replies_are_never_treated_as_completed_evidence(reason):
    ts, payload = issued()
    rows = payload["answers"]
    f = rows[0]["facts"][0]
    if reason == "unissued_task":
        rows[3]["task_id"] = "new"
    elif reason == "duplicate_task":
        rows.append(deepcopy(rows[3]))
    elif reason == "task_order":
        rows.reverse()
    elif reason == "missing_task":
        rows.pop()
    elif reason == "partial_direction":
        del f["target_id"]
    elif reason == "missing_alternatives":
        rows[1]["facts"].pop()
    elif reason == "foreign_measurement":
        f["refs"] = ["other-D001"]
    elif reason == "repeated_queued_use":
        rows[2]["facts"] = [deepcopy(f)]
    elif reason == "missing_competitor":
        payload["issues"] = [
            {
                "kind": "ambiguity",
                "affected_ids": ["image"],
                "alternatives": ["one", "one"],
                "evidence": "Two overlapping regions.",
                "consequence": "May affect quantity.",
            }
        ]
    elif reason == "empty_observation":
        f["observation"] = "Insufficient evidence."
    elif reason == "foreign_pair_ref":
        rows[2]["pair_refs"] = ["X555"]
    assert reason in {p["reason"] for p in audit(payload, ts)}


@pytest.mark.parametrize("mode", ["directed", "administrative", "omitted", "forbidden"])
def test_independent_note_reaches_only_the_correct_owner_or_scope(monkeypatch, mode):
    ts, payload = issued()
    if mode == "administrative":
        payload["answers"][-1] = observation(
            "note", fact("scope", "Project revision number.")
        )
    elif mode == "omitted":
        payload["answers"].pop()
    ctx = {
        "routing": SimpleNamespace(local=set()),
        "catalog": {"image": {"representation_kind": "render"}, "view": {}},
        "notes": [
            {
                "annotation_id": "note",
                "administrative": mode in ("administrative", "forbidden"),
            }
        ],
    }
    monkeypatch.setattr(
        assembly,
        "options",
        lambda *args: {"accepted": {}, "why": {}, "solo": {"view"}, "hard": set()},
    )
    monkeypatch.setattr(
        assembly,
        "build_islands",
        lambda *args: (
            {
                "solo": [],
                "sources": [],
                "pair_decisions": [{"pair_id": "Q001", "verdict": "no_direct_link"}],
            },
            {"image": ""},
            {},
        ),
    )
    if mode == "forbidden":
        with pytest.raises(MembershipCoverageError, match="Administrative"):
            assembly._observe(ts, payload, ctx, {})
        return
    log = {}
    rows, draft = assembly._observe(ts, payload, ctx, log)
    assembly._directed(rows, ts, draft, ctx, log)
    by_id = {v["group_id"]: v for v in draft.decisions["sources"]}
    assert draft.decisions["pair_decisions"][0]["verdict"] == "a_supports_b"
    assert not by_id["image"]["extra_owners"]
    if mode == "directed":
        assert [o["anchor"] for o in by_id["note"]["extra_owners"]] == ["view"]
    elif mode == "administrative":
        assert by_id["note"]["status"] == "Unrelated"
    else:
        assert "note" not in by_id
        assert {"reason": "missing_task", "task": "note"} in audit(payload, ts)


def test_images_without_native_pdf_cannot_create_a_vector_link():
    with evidence(b"", {}, {}) as (images, pages):
        assert not pages.paths(1)
        assert images.gray("absent") is None


@pytest.mark.parametrize(
    "kind,extent",
    [
        ("addressed projection with a measured projection set", None),
        ("separately addressed measured run", [455, 1200]),
        ("local support with registered divisions", [375, 700]),
    ],
)
def test_single_view_proofs_keep_their_original_measurement_scope(kind, extent):
    from agents.membership_observations.graph import single_view_proof

    proof = {"kind": kind, "source": "view"}
    if extent:
        proof["extent"] = extent
    finding, alternatives = single_view_proof(proof)
    assert kind in finding and "view" in finding and alternatives
    if extent is not None:
        assert str(extent) + " mm" in finding
    else:
        assert " mm" not in finding and "detail" not in alternatives


def test_potential_single_view_proved_to_be_support_keeps_its_issued_slot():
    from agents.membership_observations.recover import assign

    ts, _ = issued()
    payload = {"sources": [], "solo": [], "pair_decisions": []}
    op = {
        "rule": "measured triple",
        "refs": ["view-D001"],
        "target": "other",
        "issued_answer": True,
    }
    assign(ts, payload, {"view": op})
    assert not payload["sources"]
    assert payload["solo"][0]["extra_owners"][0]["anchor"] == "other"
    with pytest.raises(ValueError, match="Unissued"):
        ts.island_task("invented")


def test_missing_ocr_category_does_not_create_a_measurement():
    from agents.membership_observations.recover import projected

    ev = SimpleNamespace(doc={"tri": [("plan", "left", "right")], "q": {}})
    readings = {
        "plan": [{"text": "30", "source": "native_pdf_text", "fact_id": "source"}]
    }
    group = frozenset({"left", "right"})
    owners = {u: group for u in group}
    assert projected("plan", ev, readings, owners, {}, group) is None


@pytest.mark.parametrize(
    "kind", ["type_conflict", "role_conflict", "missing_comparison", "input_gap"]
)
def test_explicit_label_conflict_preserves_confirmed_use_and_missing_input_still_fails(
    kind,
):
    ts, data = issued()
    data["issues"] = [
        {
            "kind": kind,
            "affected_ids": ["image"],
            "alternatives": [],
            "evidence": "The crop has dimension leaders around the lower shelf.",
            "consequence": "This changes how the second panel is counted.",
        }
    ]
    decisions = {
        "solo": [],
        "sources": [{"group_id": "image", "status": "Member"}],
        "extra_questions": [],
    }
    draft = assembly.Assembly(decisions, {}, set(), set())
    errors = audit(data, ts)
    assembly._issues(data, ts, draft)
    assert decisions["sources"][0]["status"] == "Member"
    if kind in {"input_gap", "missing_comparison"}:
        assert errors and not decisions["extra_questions"]
    else:
        assert not errors
        assert len(decisions["extra_questions"]) == 1
        assert decisions["extra_questions"][0]["affected_ids"] == ["image"]
