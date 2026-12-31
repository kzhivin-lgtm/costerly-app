"""Translate the exact 8.2 observation worklist into one internal Membership graph."""

from dataclasses import dataclass, field

from agents.membership_decisions import MembershipCoverageError, resolve
from agents.membership_evidence.assembly import parts
from agents.membership_evidence.structure import edge

from . import corner, joint, recover, regions
from .contract import audit, tasks_from
from .feature_probe import make_probe
from .graph import build_islands, options
from .native import evidence
from .uses import supported_uses


@dataclass
class Assembly:
    decisions: dict
    owners: dict
    open_sources: set
    hard: set
    links: list = field(default_factory=list)

    @property
    def pending(self):
        return {
            x["group_id"]
            for k in ("solo", "sources")
            for x in self.decisions[k]
            if x["status"] == "Need Review"
        }

    def track_uses(self):
        self.links = [
            {"source": x["group_id"], "anchor": y["anchor"]}
            for name in ("solo", "sources")
            for x in self.decisions[name]
            for y in x["extra_owners"]
            if y["anchor"]
        ]


def _observe(ts, data, ctx, log):
    rows = {x["task_id"]: x for x in data["answers"] if x["task_id"] in ts.order}
    fields = {}
    conflicts = set()
    for k, p in ts.pairs.items():
        if k not in rows:
            continue
        obs = [
            {
                "criterion": f["criterion"],
                "observation": f["observation"],
                "witness_ids": [w for w in f["refs"] if w in ts.ids],
            }
            for f in rows[k]["facts"]
        ]
        if any(f["kind"] == "contradiction" for f in rows[k]["facts"]):
            conflicts.add(p)
        fields[k] = {"first": obs[0], "other": obs[1:]}
    trial = options(ctx, fields, conflicts, rows)
    findings = {}
    for u in (*ts.solo, *ts.sources):
        if u not in rows:
            continue
        texts = [f["observation"] for f in rows[u]["facts"]]
        texts.extend(
            f["observation"]
            for k in rows[u]["pair_refs"]
            for f in rows[k]["facts"]
            if f.get("source_id") == u
        )
        findings[u] = " ".join(texts)
    decisions, unresolved, basis = build_islands(ctx, trial, findings)
    # Independent notes have no catalog row. Keep them in the same directed
    # ownership pass and never promote an omitted or unscoped note.
    administrative = {
        n["annotation_id"] for n in ctx["notes"] if n.get("administrative")
    }
    for u in ts.sources:
        if u in ctx["catalog"] or u not in rows:
            continue
        facts = rows[u]["facts"]
        directed = any("source_id" in f for f in facts)
        if u in administrative and directed:
            raise MembershipCoverageError("Administrative note claimed an owner: " + u)
        if not directed and (
            u in administrative or all(f["kind"] == "scope" for f in facts)
        ):
            decisions["sources"].append(
                {
                    "group_id": u,
                    "status": "Unrelated",
                    "finding": findings[u],
                    "alternatives": "",
                    "extra_owners": [],
                }
            )
            basis[u] = "explicit note scope"
        else:
            unresolved[u] = "independent note requires owner or explicit scope"
    links = set(ctx["routing"].local) | {
        ts.pairs[k] for k, v in trial["accepted"].items() if v.startswith("same_item")
    }
    owners = parts(
        {u for p in links for u in p} | (trial["solo"] & findings.keys()), links
    )
    draft = Assembly(decisions, owners, set(unresolved), trial["hard"])
    log.update(pair_basis=trial["why"], island_basis=basis)
    return rows, draft


def _directed(rows, ts, draft, ctx, log):
    proposed, checks = supported_uses(
        rows,
        ts,
        ctx,
        draft.owners,
        {x for p in ts.all_pairs.values() for x in p},
        draft.open_sources,
    )
    log["directed_checks"] = checks
    pairs = {v["pair_id"]: v for v in draft.decisions["pair_decisions"]}
    for s, uses in proposed.items():
        if s not in rows or any(edge(s, t) in draft.hard for t, _, _ in uses):
            continue
        anchors = []
        for t, k, text in uses:
            if k in ts.pairs:
                if (
                    set(ts.pairs[k]) != {s, t}
                    or pairs[k]["verdict"] != "no_direct_link"
                ):
                    raise MembershipCoverageError(
                        "Conflicting directed evidence at " + k
                    )
                pairs[k].update(
                    verdict="a_supports_b" if ts.pairs[k][0] == s else "b_supports_a"
                )
            else:
                if frozenset([s, t]) in ts.by_edge:
                    raise MembershipCoverageError("Repeated pair use")
                anchors.append({"anchor": t, "mark": "", "witness": text})
        draft.decisions[ts.island_task(s)].append(
            {
                "group_id": s,
                "status": "Member",
                "alternatives": "",
                "finding": " ".join(x[2] for x in uses),
                "extra_owners": anchors,
            }
        )
        draft.open_sources.remove(s)
        log["island_basis"][s] = "corroborated source"
    draft.track_uses()


def _references(ts, ctx, data, draft, media, pdf, log):
    context = recover.grade_context(ctx, draft)
    readings, pages, *_ = context
    proposals = recover.compute(data, ts, ctx, draft, context, make_probe(media))
    heads = joint.titles(ctx["catalog"], readings)
    proofs = joint.ownership_case(ctx, ts, draft, readings, heads, pdf)
    log["corner_proofs"] = proofs
    log["source_proofs"] = {}
    for case in proofs or [None]:
        if case:
            if not {case["plan"], *case["views"]} <= draft.pending:
                continue
            corner.apply_joint(draft.decisions, case)
        actions, proof = corner.assess(
            ctx,
            ts,
            proposals,
            readings,
            heads,
            draft.owners,
            case,
            media,
            pdf.paths(case["page"]) if case else (),
        )
        proposals.update(actions)
        log["source_proofs"].update(proof)
    for s, v in proposals.items():
        if (
            v["issued_answer"]
            and v["target"]
            and edge(s, v["target"]) not in draft.hard
        ):
            draft.links.append({"source": s, "anchor": v["target"]})
    scope = (draft.open_sources & ctx["catalog"].keys()) - proposals.keys()
    if scope:
        observed = regions.describe(scope, ctx, draft, media, readings, pages, pdf)
        extra = regions.decide(observed, ctx, ts, draft, data)
        regions.record_regions(ts, draft.decisions, extra, proposals)
        log["source_proofs"].update({s: x["evidence"] for s, x in extra.items()})
    safe = {
        s: op
        for s, op in proposals.items()
        if not op["target"] or edge(s, op["target"]) not in draft.hard
    }
    added = recover.assign(ts, draft.decisions, safe)
    draft.open_sources.difference_update(added)
    log["island_basis"].update(added)
    log["native_paths"] = pdf.reads


def _issues(data, ts, draft):
    # An issue never substitutes for a missing task. Only a concrete
    # ambiguity with competing outcomes can open a question.
    answer = draft.decisions
    by_id = {
        row["group_id"]: row for name in ("solo", "sources") for row in answer[name]
    }
    answered = {x["task_id"] for x in data["answers"]}
    for item in data["issues"]:
        if item["kind"] in {"input_gap", "missing_comparison"}:
            # audit() has already recorded an unresolved input. A missing
            # comparison or image is never a review disposition.
            continue
        ids = sorted(
            {
                u
                for a in item["affected_ids"]
                for u in ts.pairs.get(a, (a,))
                if u in ts.ids
            }
        )
        question = item["evidence"] + " " + item["consequence"]
        alternatives = " | ".join(item["alternatives"])
        if item["kind"] in {"role_conflict", "type_conflict"}:
            # The schema forbids model-authored alternatives for a label
            # conflict. Preserve the original label and the cited observation.
            label = "Role" if item["kind"] == "role_conflict" else "Type"
            question = f"Check the supplied {label}. " + question
            alternatives = f"Retain the supplied {label} | Reassess it against the cited drawing evidence."
        unknown = [s for s in ids if s not in by_id and s in ts.solo + ts.sources]
        if unknown:
            for s in unknown:
                if s not in answered or s in by_id:
                    continue
                answer[ts.island_task(s)].append(
                    {
                        "group_id": s,
                        "status": "Need Review",
                        "finding": question,
                        "alternatives": alternatives,
                        "extra_owners": [],
                    }
                )
                by_id[s] = True
                draft.open_sources.discard(s)
        elif not set(ids) & draft.pending:
            answer["extra_questions"].append(
                {
                    "affected_ids": ids,
                    "source_ids": ids,
                    "question": question,
                    "alternatives": alternatives,
                }
            )
    for kind, order in (("solo", ts.solo), ("sources", ts.sources)):
        answer[kind].sort(key=lambda x: order.index(x["group_id"]))


def assemble(data, *, ctx, crops, content, frames, diagnostics):
    """Retain partial diagnostic evidence on failure. Publication always requires 8.8."""
    ts = tasks_from(ctx)
    errors = audit(data, ts)
    diagnostics.update(
        worklist_errors=errors,
        task_counts={
            "pairs": len(ts.pairs),
            "single": len(ts.solo),
            "sources": len(ts.sources),
        },
    )
    unsafe = [
        p
        for p in errors
        if p["reason"]
        not in {
            "missing_task",
            "unissued_task",
            "missing_alternatives",
            "missing_completeness",
            "task_order",
            "unresolved_input",
        }
    ]
    if unsafe:
        raise MembershipCoverageError(
            "Invalid Membership observations: " + str(unsafe[:3])
        )
    rows, draft = _observe(ts, data, ctx, diagnostics)
    _directed(rows, ts, draft, ctx, diagnostics)
    with evidence(content, frames, crops) as (media, pdf):
        _references(ts, ctx, data, draft, media, pdf, diagnostics)
    _issues(data, ts, draft)
    diagnostics.update(unresolved=sorted(draft.open_sources), decisions=draft.decisions)
    m = resolve(draft.decisions, **ctx)
    if errors:
        m.coverage["errors"].extend(
            {"reason": "observations_" + p["reason"], "id": p["task"]} for p in errors
        )
        m.coverage["complete"] = False
    return m
