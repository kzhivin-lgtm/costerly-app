"""Validation of the issued worklist, scope and provider observations."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from agents.membership_input import response_validator

GEO = "Geometric & Visual Compatibility"
MEDIA = {"render", "photograph"}


@dataclass(frozen=True)
class Tasks:
    pairs: dict
    solo: tuple
    sources: tuple
    ids: frozenset
    technical: frozenset
    occurrences: dict
    all_pairs: dict

    @property
    def order(self):
        return [*self.pairs, *self.solo, *self.sources]

    def island_task(self, uid):
        """The task list is fixed even if a potential single view proves to be support."""
        if uid in self.solo:
            return "solo"
        if uid in self.sources:
            return "sources"
        raise ValueError("Unissued island or annotation task: " + uid)

    @property
    def by_edge(self):
        return {frozenset(p): k for k, p in self.all_pairs.items()}


def audit(data, tasks):
    """Return all structural and reference defects, without inferring the truth of text."""
    problems = []

    def problem(reason, task):
        problems.append({"reason": reason, "task": task})

    for err in response_validator().iter_errors(data):
        problem("schema_" + err.validator, err.json_path)
    if problems:
        return problems

    order = tasks.order
    if len(order) != len(set(order)):
        raise ValueError("Duplicate issued task")
    edges = tasks.by_edge
    issued = set(order)
    got = [x["task_id"] for x in data["answers"]]
    counts = Counter(got)
    for key in sorted(issued - set(got)):
        problem("missing_task", key)
    for key, count in counts.items():
        if key not in issued:
            problem("unissued_task", key)
        if count > 1:
            problem("duplicate_task", key)
    if [u for u in got if u in issued and counts[u] == 1] != [
        u for u in order if counts[u] == 1
    ]:
        problem("task_order", "answers")

    # An owner is identified by direction and scope, not A/B order.
    cited_by_source = defaultdict(set)
    known = {a["task_id"]: a for a in data["answers"] if counts[a["task_id"]] == 1}
    for answer in data["answers"]:
        k = answer["task_id"]
        if k not in issued or counts[k] != 1:
            continue
        facts, refs = answer["facts"], answer["pair_refs"]
        pair = tasks.pairs.get(k)
        if pair and refs:
            problem("pair_cannot_delegate", k)
        if not facts and not (k in tasks.sources and refs):
            problem("empty_task", k)
        if len(set(refs)) != len(refs):
            problem("repeated_pair_ref", k)
        for ref in refs:
            if ref not in tasks.pairs or ref not in known or k not in tasks.pairs[ref]:
                problem("foreign_pair_ref", k)
            elif k in tasks.sources and not any(
                f.get("source_id") == k and f.get("target_id") in tasks.technical
                for f in known[ref]["facts"]
            ):
                problem("no_directed_use_in_pair", k)
        if k in tasks.solo:
            kinds = {v["kind"] for v in facts}
            if "completeness" not in kinds:
                problem("missing_completeness", k)
            if "alternative" not in kinds and not refs:
                problem("missing_alternatives", k)
        seen = set()
        for fact in facts:
            text = " ".join(fact["observation"].casefold().strip(". ").split())
            direction = (fact.get("source_id"), fact.get("target_id"))
            s, t = direction
            if text in {
                "",
                "no evidence",
                "no match",
                "unknown",
                "insufficient evidence",
                "no direct link",
            }:
                problem("empty_observation", k)
            if (text, direction) in seen:
                problem("repeated_observation", k)
            seen.add((text, direction))
            if (s is None) != (t is None):
                problem("partial_direction", k)
            if s is not None and t is not None:
                if s not in tasks.ids or t not in tasks.technical or s == t:
                    problem("invalid_direction", k)
                if fact["kind"] not in ("scope", "correspondence"):
                    problem("non_use_direction", k)
                if pair:
                    if set(pair) != {s, t}:
                        problem("foreign_direction", k)
                    cited_by_source[s].add(k)
                elif s != k:
                    problem("wrong_source", k)
                elif frozenset(direction) in edges:
                    problem("repeated_queued_use", k)
            footprint = set(pair or (k,)) | {s, t}
            witnesses = fact["refs"]
            if len(witnesses) != len(set(witnesses)):
                problem("duplicate_witness", k)
            for w in witnesses:
                if w in tasks.occurrences:
                    if tasks.occurrences[w] not in footprint:
                        problem("foreign_measurement", k)
                elif w not in tasks.ids or w in footprint:
                    problem("invalid_witness", k)

    for u, claimed in cited_by_source.items():
        if (
            u in tasks.sources
            and u in known
            and not claimed <= set(known[u]["pair_refs"])
        ):
            problem("unreferenced_pair_use", u)
    issues = set()
    for i in data["issues"]:
        affected = i["affected_ids"]
        tag = (i["kind"], tuple(sorted(affected)), i["evidence"].strip().casefold())
        if tag in issues:
            problem("duplicate_issue", i["kind"])
        issues.add(tag)
        if (
            not affected
            or len(set(affected)) != len(affected)
            or not set(affected) <= issued | tasks.ids
            or not set(affected) & issued
            or not i["evidence"].strip()
            or not i["consequence"].strip()
        ):
            problem("invalid_issue", i["kind"])
        if (
            i["kind"] == "ambiguity"
            and len({v.strip().casefold() for v in i["alternatives"] if v.strip()}) < 2
        ):
            problem("missing_competitor", i["kind"])
        if i["kind"] != "ambiguity" and i["alternatives"]:
            problem("unexpected_alternatives", i["kind"])
        if i["kind"] in ("input_gap", "missing_comparison"):
            problem("unresolved_input", i["kind"])
    return problems


def tasks_from(ctx):
    from agents.membership_input import work_order
    from agents.membership_inventory import is_membership_view
    from agents.schemas.detection_registry_schema import requires_technical_attachment

    catalog = ctx["catalog"]
    r = ctx["routing"]
    extra = [
        n["annotation_id"] for n in ctx["notes"] if n["annotation_id"] not in catalog
    ]
    solo, sources = work_order(catalog, r.delivery, extra)
    technical = frozenset(
        u
        for u, g in catalog.items()
        if is_membership_view(g)
        and not requires_technical_attachment(g["representation_kind"])
    )
    occ = {
        o["occurrence_id"]: x["group_id"]
        for x in ctx["inventory"]
        if x["group_id"] in r.delivery.full
        for o in x["occurrences"]
        if o.get("value_mm") is not None
    }
    return Tasks(
        {k: p for k, p in ctx["pairs"].items() if k in r.waiting},
        tuple(solo),
        tuple(sources),
        frozenset(catalog) | frozenset(extra),
        technical,
        occ,
        ctx["pairs"],
    )
