"""Reconcile item-specific proof with the frozen technical owners. A use never joins two items."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from agents.membership_decisions import MembershipCoverageError

from .measurements import independent
from .structure import edge


@dataclass(frozen=True)
class Claim:
    source: str
    target: str
    kind: str
    label: str = ""
    refs: tuple = ()
    why: str = ""


ADMIN = {"title_block", "heading", "sheet_index", "legend"}


def claims_from(ev, catalog, solo, proofs):
    """Keep the origin of each observation. Do not promote a generic ID citation."""
    doc = ev.doc
    claims = set()
    records = [(t, True) for values in ev.outside.values() for t in values]
    records.extend((t, False) for row in ev.rows.values() for t in row["docs"])
    route = defaultdict(set)
    for r, outside in records:
        if r["method"] not in {"scoped_pointer", "local_graphic", "indexed_call", "direction_field"}:
            continue
        s, t = r["source"], r["target"]
        if not r.get("label") or len(set(r.get("refs", []))) < 2:
            continue
        label = str(r["label"]).strip().casefold()
        if not label:
            continue
        route[s, t, label].add((r["method"], tuple(sorted(set(r["refs"]))), outside))
    candidates = set()
    measured = set()
    for t, info in proofs.items():
        if t not in solo:
            continue
        rec = info["proof"]
        if not rec:
            continue
        s = rec["source"]
        if rec["kind"] in (
            "separately addressed measured run",
            "addressed projection with a measured projection set",
        ):
            candidates.add((s, t))
        for v in info.get("near", []):
            a = v["source"]
            is_parent = catalog[a].get("detail_parent") == t
            in_set = any({a, t} <= set(tri) for tri in doc["tri"])
            if not (is_parent or in_set):
                continue
            # Recheck the four source tokens by provenance. The registered interval test
            # itself is consumed from the prior stage, never rerendered or inferred from distance.
            items = {o["id"]: o for u in (t, a) for o in doc["q"].get(u, [])}
            ids = v["facts"]
            ok = (
                len(ids) == len(set(ids)) == 4
                and all(i in items and items[i].get("s") and items[i].get("vec") for i in ids)
                and all(independent(items[i], items[j]) for i, j in combinations(ids, 2))
                and all(len({v for v in ids if v in {o["id"] for o in doc["q"][u]}}) == 2 for u in (a, t))
            )
            if not ok:
                raise MembershipCoverageError("Registered source is missing its original measurements")
            claims.add(
                Claim(
                    a,
                    t,
                    "interval",
                    refs=tuple(ids),
                    why="Independent registered divisions "
                    + str(v["extent"])
                    + " mm in the measured projection set"
                    if in_set
                    else "Confirmed parent with registered divisions",
                )
            )
            measured.add((a, t))
        if rec["kind"] == "local support with registered divisions" and (s, t) not in measured:
            raise MembershipCoverageError("Missing measured source for a solo proof")
    observed = set()
    destinations = defaultdict(set)
    for s, t, label in route:
        destinations[s, label].add(t)
    for (s, t, label), entries in route.items():
        methods = {r[0] for r in entries}
        outside = any(r[2] for r in entries)
        # Localized calls are extracted once. Two encodings of one call still count once.
        scoped = bool(methods & {"scoped_pointer", "local_graphic"})
        if (s, t) in candidates and scoped:
            kind = "solo call"
            observed.add((s, t))
        elif outside and (scoped or "direction_field" in methods):
            kind = "addressed call"
        elif outside and "indexed_call" in methods:
            kind = "check scope"
        else:
            continue
        if len(destinations[s, label]) > 1:
            kind = "ambiguous call"
        refs = tuple(sorted({r for _, rr, _ in entries for r in rr}))
        claims.add(Claim(s, t, kind, label, refs, "Addressed projection " + label))
    if candidates - observed:
        raise MembershipCoverageError("Missing documentary proof for a solo assignment")
    return sorted(claims, key=lambda r: (r.source, r.target, r.kind, r.label, r.refs))


def decisions(claims, groups, statuses, queue, prior, pending, blocked, excluded, admin, parents, disputed):
    """Resolve uses, never identities. This is a single pass over immutable owners."""
    buckets = defaultdict(list)
    hold = defaultdict(list)
    labels = defaultdict(set)
    roles = defaultdict(set)

    def question(f, reason):
        hold[f.source, reason].append(f)

    for f in claims:
        if f.source not in statuses.keys() | pending or f.target not in statuses.keys() | pending:
            raise MembershipCoverageError("Unknown claim ID")
        if f.kind in ("context", "proximity", "structural witness"):
            continue
        if not f.refs or f.source == f.target:
            raise MembershipCoverageError("Invalid claim origin")
        if f.label:
            labels[f.source, f.label].add(f.target)
        if f.kind == "interval":
            roles[f.source].add(groups.get(f.target, f.target))
    for f in claims:
        s, t = f.source, f.target
        if f.kind in ("context", "proximity", "structural witness"):
            continue
        if s in admin:
            if f.kind in ("solo call", "interval"):
                raise MembershipCoverageError("Administrative witness cannot justify solo ownership")
            continue
        owner = groups.get(t)
        pair = edge(s, t)
        if owner and (s in owner or (s, owner) in prior):
            if pair in blocked:
                question(f, "existing assignment conflicts with the cited comparison")
            continue
        if f.kind == "ambiguous call":
            question(f, "the same call addresses competing views")
        elif f.kind == "check scope":
            question(f, "the call is indexed but its placement is not independently scoped")
        elif t in pending:
            question(f, "the destination has no settled owner yet")
        elif not owner:
            question(f, "the called view lacks an established owner")
        elif s in pending or s in disputed:
            question(f, "the source scope is already disputed")
        elif s in groups:
            question(f, "the technical view is already part of a different item")
        elif pair in blocked or s in excluded:
            question(f, "positive evidence conflicts with a recorded exclusion")
        elif parents.get(s) and parents[s] not in owner:
            question(f, "the existing parent points elsewhere")
        elif f.label and len(labels[s, f.label]) != 1:
            question(f, "the same call addresses competing views")
        elif f.kind == "interval" and len(roles[s]) > 1:
            question(f, "registered intervals fit competing items")
        elif any(edge(s, v) in queue for v in owner):
            question(f, "an issued comparison did not confirm this assignment")
        else:
            buckets[s, owner].append(f)
    # An unresolved alternative for the same use must not duplicate or override a confirmed use.
    for rows in hold.values():
        for f in rows:
            owner = groups.get(f.target)
            if owner:
                buckets.pop((f.source, owner), None)
    return buckets, hold


def project(ev, catalog, notes, claims, owner, st, pending, proposed, blocked, exclusions, disputed, reviews):
    existing = {(r["source"], owner[r["anchor"]]) for r in proposed if r["anchor"] in owner}
    parents = {u: v["detail_parent"] for u, v in catalog.items() if v.get("detail_parent")}
    administrative = {u for u, v in catalog.items() if v["representation_kind"] in ADMIN}
    administrative.update(x["annotation_id"] for x in notes if x.get("administrative"))
    blocked = blocked | {p for p, r in ev.rows.items() if r["partition"]}
    for question in reviews:
        disputed.update(u for u in question["affected_ids"] if u in catalog and st.get(u) == "Unrelated")
    accept, hold = decisions(
        claims,
        owner,
        st,
        set(ev.rows),
        existing,
        pending,
        blocked,
        exclusions,
        administrative,
        parents,
        disputed,
    )
    added = set()
    for (s, group), facts in sorted(accept.items(), key=lambda i: (i[0][0], sorted(i[0][1]))):
        # Pick a representative only after the destinations are proved to be in one component.
        t = min(f.target for f in facts)
        why = " | ".join(sorted({f.why + " at " + f.target for f in facts}))
        proposed.append(dict(source=s, anchor=t, mark="", witness=why))
        added.add(s)
    for (s, reason), facts in sorted(hold.items()):
        facts = [
            f
            for f in facts
            if not any(
                {s, f.target} <= set(r["source_ids"]) & set(r["affected_ids"])
                and all(st.get(v) != "Unrelated" or v in pending for v in (s, f.target))
                for r in reviews
            )
        ]
        if not facts:
            continue
        targets = {f.target for f in facts}
        citations = sorted({s} | targets)
        existing_rows = [r for r in reviews if set(r["pending_ids"]) & set(citations)]
        labels = ", ".join(sorted({(f.label.upper() + " to " if f.label else "") + f.target for f in facts}))
        question = "Which item uses " + s + " (" + labels + ") given that " + reason + "?"
        other = "Keep existing assignments. Confirm the additional use with a scoped reference or exclude the disputed use."
        if reason == "the called view lacks an established owner":
            question = (
                "Does "
                + s
                + " ("
                + labels
                + ") identify another view of its existing item or a distinct item?"
            )
            other = "Attach the called depiction to the established item or assess a separate scope. Verify its Role and the missing comparisons before counting."
        elif reason == "the destination has no settled owner yet":
            question = (
                "Does "
                + s
                + " ("
                + labels
                + ") show one continuous installation or separate runs sharing this source?"
            )
            other = "Preserve each labelled use. Count one assembly only if the runs connect, otherwise assign the shared source separately."
        if existing_rows:
            for r in existing_rows:
                r["affected_ids"] = sorted(set(r["affected_ids"]) | set(citations))
                r["source_ids"] = sorted(set(r["source_ids"]) | set(citations))
                r["question"] += " " + question
                r["alternatives"] += " " + other
        else:
            r = dict(
                affected_ids=citations,
                source_ids=citations,
                question=question,
                alternatives=other,
                pending_ids=[],
            )
            reviews.append(r)
            existing_rows = [r]
        # An established source stays Member even if one additional use is disputed.
        for u in citations:
            if st.get(u) == "Unrelated" and u not in pending and u not in added:
                existing_rows[0]["pending_ids"] = sorted(set(existing_rows[0]["pending_ids"]) | {u})
                pending.add(u)

    return added, administrative


def require_scope(claims, groups, assigned, states, reviews, administrative):
    """Coverage by ID alone misses a source silently excluded from its intended item."""
    uses = {(s, groups[r["anchor"]]) for s, links in assigned.items() for r in links if r["anchor"] in groups}
    for f in claims:
        if f.kind in ("context", "proximity", "structural witness") or f.source in administrative:
            continue
        s, t = f.source, f.target
        g = groups.get(t)
        if g and (s in g or (s, g) in uses) and states.get(s) in {"Member", "Standalone"}:
            continue
        if (
            any(
                {s, t} <= set(r["affected_ids"])
                and {s, t} <= set(r["source_ids"])
                and r["alternatives"].strip()
                and r["question"].strip()
                for r in reviews
            )
            and states.get(s) != "Unrelated"
            and states.get(t) != "Unrelated"
        ):
            continue
        raise MembershipCoverageError(f"Unaccounted item-specific scope {s} {t}")
