"""Resolve registered technical relationships against frozen groups."""

import re
from collections import defaultdict
from itertools import combinations

from agents.membership_evidence.assembly import parts, pattern
from agents.membership_evidence.measurements import band
from agents.membership_evidence.ownership import ADMIN, claims_from
from agents.membership_evidence.solo import classify
from agents.membership_evidence.structure import edge
from agents.membership_input import work_order
from agents.membership_inventory import is_membership_view
from agents.schemas.detection_registry_schema import requires_technical_attachment

DIM = "Dimensional Compatibility"


def independent(sp):
    return any(
        pattern([x, y])
        and all(set(x["ids"][i]).isdisjoint(y["ids"][i]) for i in (0, 1))
        for x, y in combinations(sp, 2)
    )


def options(ctx, fields, conflicts, rows):
    r = ctx["routing"]
    ev = ctx["provisional"]
    g = ev.graph
    cat = ctx["catalog"]
    tech = {
        u
        for u, t in cat.items()
        if is_membership_view(t)
        and not requires_technical_attachment(t["representation_kind"])
    }
    hard = {p for p, row in ev.rows.items() if row["partition"]}
    holds = (
        set(g["common_layout"])
        | set(g["held_before_group"])
        | {edge(a, b) for a, b, _ in g["review"]}
    )
    forbidden = hard | holds | conflicts
    plans = {s for s, t in r.support}
    eligible = tech - plans
    solo = r.delivery.solo
    # Evaluate single-view proofs before trying to attach loose views.
    prior = classify(ev, cat, tech, r.local, set(r.support), solo, hard)
    separate = {u for u in solo if prior[u]["solo"]}
    solitary = {}
    if len(eligible) == 1:
        for u in (eligible & solo & rows.keys()) - separate:
            facts = rows[u]["facts"]
            complete = next(
                (f["observation"] for f in facts if f["kind"] == "completeness"), None
            )
            alternatives = next(
                (f["observation"] for f in facts if f["kind"] == "alternative"), None
            )
            if (
                complete
                and alternatives
                and complete != alternatives
                and not any(f["kind"] == "contradiction" for f in facts)
                and re.search(
                    r"\b(?:complete|entire|whole|full)\b", complete, re.IGNORECASE
                )
                and not re.search(
                    r"\b(?:no|not|incomplete|part|fragment|partial|detail|section)\b",
                    complete,
                    re.IGNORECASE,
                )
            ):
                solitary[u] = (complete, alternatives)
                separate.add(u)
    group = parts(tech, r.core)  # no propagation through weak joins
    fixed = parts(tech, r.local)
    patterns = {}
    why = {}
    joins = {}
    candidates = defaultdict(list)
    usage = {}
    for k, row in fields.items():
        p = r.pair_map[k]
        a, b = p
        v = ev.rows[p]
        mm = [m for m in v["dims"] if all(m["s"]) and all(m["ids"])]
        patterns[k] = sorted({str(z) for x in mm for z in x["z"]})
        if p in forbidden:
            why[k] = "partition" if p in hard else "held"
            continue
        # A scoped call is authoritative only for its actual direction.
        directions = [
            (s, t)
            for s, t in (p, p[::-1])
            if (s, t) in r.support
            and any(
                (o["source"], o["target"]) == (s, t)
                and o["method"]
                in {"scoped_pointer", "local_graphic", "strong_projection"}
                and len(set(o.get("refs", ()))) >= 2
                for o in v["docs"]
            )
        ]
        if len(directions) == 1:
            usage[k] = directions[0]
            why[k] = "addressed source"
            continue
        if set(p) & plans:
            why[k] = "source, no identity bridge"
            continue
        if not set(p) <= eligible:
            why[k] = "no verified technical or directed proof"
            continue
        if fixed[a] == fixed[b]:
            why[k] = "already connected"
            continue
        if set(p) & separate:
            why[k] = "independently scoped single view"
            continue
        if r.profiles.get(a) and r.profiles[a] == r.profiles.get(b):
            why[k] = "identical profiles"
            continue
        # The observation contract distinguishes actual correspondence
        # from a comparison or a source use. Never let a weak link chain.
        positive = [
            f
            for f in rows[k]["facts"]
            if f["kind"] == "correspondence" and "source_id" not in f
        ]
        criteria = {f["criterion"] for f in positive}
        if (
            set(p) <= solo
            and {"Structural Continuity", "Geometric & Visual Compatibility"}
            <= criteria
            and len({f["observation"].strip().casefold() for f in positive}) >= 2
        ):
            joins[k] = "same_item_combined"
            why[k] = "localized geometry and physical continuity"
            continue
        if not independent(mm):
            why[k] = "no independent registered pattern in the available facts"
            continue
        if p in g["links"] and p in r.proofs and r.proofs[p][0] == "same_item":
            joins[k] = "same_item"
            why[k] = "registered pattern with existing proposal"
            continue
        # One checked observation may support one leaf in a frozen group.
        if len(set(p) & solo) != 1 or not (set(p) & r.members):
            why[k] = "no single established owner"
            continue
        leaf, anchor = (a, b) if a in solo else (b, a)
        owner = group[anchor]
        if (
            len(owner) < 2
            or not fixed[anchor].isdisjoint(solo)
            or any(edge(leaf, u) in forbidden for u in fixed[anchor])
        ):
            why[k] = "blocked or dependent owner"
            continue
        if band(ev.doc["groups"][leaf], ev.doc["groups"][anchor]) is None:
            why[k] = "no row or column alignment"
            continue
        candidates[leaf].append((owner, k))
    for leaf, choices in candidates.items():
        competing = {parent for parent, k in choices}
        for parent, k in choices:
            why[k] = "competing groups"
            if len(competing) == 1:
                joins[k] = "same_item_group"
                why[k] = "unique frozen owner with aligned registered pattern"
    # Only established technical members can receive support. Dependent
    # attachments cannot turn into anchors of further identity joins.
    known = (
        {v for p in r.local for v in p}
        | separate
        | {v for k in joins for v in r.pair_map[k]}
    )
    for k, (s, t) in usage.items():
        if t in known and s not in known:
            joins[k] = "a_supports_b" if (s, t) == r.pair_map[k] else "b_supports_a"
        else:
            why[k] = "owner not established"
    # Keep the saved observation immutable. Build the validator input with
    # the actual basis of the Python choice, including the call direction.
    result = []
    for k, row in fields.items():
        p = r.pair_map[k]
        a, b = p
        kind = joins.get(
            k, "incompatible" if p in hard or p in conflicts else "no_direct_link"
        )
        fact = row["first"]
        extra = row["other"]
        if kind in {"a_supports_b", "b_supports_a"}:
            s, t = usage[k]
            doc = next(
                o
                for o in ev.rows[p]["docs"]
                if (o["source"], o["target"]) == (s, t)
                and o["method"]
                in {"scoped_pointer", "local_graphic", "strong_projection"}
                and len(set(o.get("refs", ()))) >= 2
            )
            fact = {
                "criterion": "Documentary Relations",
                "observation": f"{doc['method']} {doc['label']} from {s} to {t} at {', '.join(doc['refs'])}.",
                "witness_ids": [],
            }
            extra = []
        elif kind == "same_item_combined":
            proofs = [
                {
                    "criterion": f["criterion"],
                    "observation": f["observation"],
                    "witness_ids": [u for u in f["refs"] if u in cat and u not in p],
                }
                for f in rows[k]["facts"]
                if f["kind"] == "correspondence" and "source_id" not in f
            ]
            fact, extra = proofs[0], proofs[1:]
        elif kind in {"same_item", "same_item_group"}:
            fact = {
                "criterion": DIM,
                "observation": f"{a} and {b} have independently registered spans in mm {', '.join(patterns[k])}. Basis: {why[k]}.",
                "witness_ids": [],
            }
            extra = []
        elif kind == "incompatible" and p in hard:
            fact = {
                "criterion": "Geometric & Visual Compatibility",
                "observation": f"An established drawing partition separates {a} from {b}.",
                "witness_ids": [],
            }
            extra = []
        result.append({"pair_id": k, "first": fact, "other": extra, "verdict": kind})
    return {
        "rows": result,
        "accepted": joins,
        "why": why,
        "mm": patterns,
        "solo": separate,
        "solitary": solitary,
        "proofs": prior,
        "tech": tech,
        "usage": {k: x for k, x in usage.items() if k in joins},
        "hard": hard | conflicts,
    }


def single_view_proof(proof):
    """A labelled projection references a measured set, not a numeric extent of its own."""
    kind = proof["kind"]
    reason = f"{kind} through {proof['source']}"
    if kind == "addressed projection with a measured projection set":
        return (
            reason + ".",
            "No competing facade or cross-sheet explanation for the addressed projection.",
        )
    measured = f"{reason}, measurements {proof['extent']} mm."
    if kind == "separately addressed measured run":
        return measured, "Measured run distinct from the other anchored footprint."
    return (
        measured,
        "No competing technical facade or inter-sheet match in the checked set. The adjoining detail supports this view.",
    )


def build_islands(ctx, trial, findings):
    """From the catalog, private evidence and findings only. Never use a predicted status or owner."""
    from agents.membership_evidence.solo import axes, registered

    r = ctx["routing"]
    ev = ctx["provisional"]
    cat = ctx["catalog"]
    solo, sources = work_order(cat, r.delivery, [])
    technical = trial["tech"]
    idp = r.local | {
        r.pair_map[k] for k, v in trial["accepted"].items() if v.startswith("same_item")
    }
    single = trial["solo"] & findings.keys()
    owner = parts({u for p in idp for u in p} | single, idp)
    plans = {s for s, t in trial["usage"].values()}
    disputed = set(solo) - set(owner) - plans
    claims = claims_from(ev, cat, single, trial["proofs"])
    known = defaultdict(list)
    for c in claims:
        if c.kind in ("solo call", "interval", "addressed call") and c.refs:
            known[c.source].append(c)
    output = {
        "pair_decisions": trial["rows"],
        "solo": [],
        "sources": [],
        "role_exceptions": [],
        "extra_questions": [],
    }
    unresolved = {}
    basis = {}

    def record(u, status, why, finding="", alternatives="", anchors=()):
        output["solo" if u in solo else "sources"].append(
            {
                "group_id": u,
                "status": status,
                "finding": finding or findings.get(u, ""),
                "alternatives": alternatives,
                "extra_owners": list(anchors),
            }
        )
        basis[u] = why

    # A scoped plan can link to two depictions without proving one item.
    questions = {}
    for src, claims in known.items():
        dest = {c.target for c in claims}
        if len(dest) > 1 and dest <= disputed and all(c.label for c in claims):
            for a, b in combinations(sorted(dest), 2):
                if edge(a, b) in trial["hard"] or not independent(
                    ev.rows.get(edge(a, b), {}).get("dims", [])
                ):
                    continue
                q = f"{src} calls out {a} and {b} separately. The registered spans agree, but no joint is proved."
                questions[a] = [
                    q + " Does the first run continue into the second?",
                    f"Count {a} separately or combine it with {b} if the return is continuous.",
                ]
                questions[b] = [
                    q + " Is the second depiction a separate billable run?",
                    f"Use the existing assembly or count {b} as a separate unit.",
                ]
                questions[src] = [
                    q + " Does this plan have one owner or two?",
                    "Assign it to both independent runs or only to the confirmed combined assembly.",
                ]
    for u in solo:
        if u not in findings:
            continue
        if u in trial["solitary"]:
            record(u, "Member", "single eligible view", *trial["solitary"][u])
            continue
        if u in single:
            pr = trial["proofs"][u]["proof"]
            record(
                u,
                "Member",
                "independent single view",
                *single_view_proof(pr),
            )
        elif u in owner or u in plans:
            record(u, "Member", "graph")
        elif u in questions:
            record(u, "Need Review", "disputed quantity", *questions[u])
        else:
            unresolved[u] = "no direct proof, exclusion or specific dispute"
    admin = {n["annotation_id"] for n in ctx["notes"] if n.get("administrative")}
    for u in sources:
        if u not in findings:
            continue
        page = cat[u]["page_number"]
        kind = cat[u]["representation_kind"]
        if u in admin or kind in ADMIN:
            record(u, "Unrelated", "administrative")
            continue
        if u in questions:
            record(u, "Need Review", "shared plan dispute", *questions[u])
            continue
        candidates = defaultdict(list)
        for c in known.get(u, []):
            if c.target in owner:
                candidates[owner[c.target]].append((c.target, c.why))
        # Only an unambiguous owner may use a section's vector interval matches.
        if not candidates and kind in {"section", "cross_section", "detail"}:
            sa = axes(ev.doc["q"].get(u, []))
            for v in owner:
                if cat[v]["page_number"] != page or edge(u, v) in trial["hard"]:
                    continue
                match = registered(sa, axes(ev.doc["q"].get(v, [])))
                if match and len(set(match["facts"])) == 4:
                    candidates[owner[v]].append(
                        (v, "Two registered intervals " + str(match["facts"]))
                    )
            if len(candidates) > 1:
                candidates.clear()
        if candidates:
            anchors = []
            for group, items in candidates.items():
                if any(edge(u, v) in ev.rows for v in group):
                    continue
                anchors.append(
                    {
                        "anchor": min(v for v, w in items),
                        "mark": "",
                        "witness": " | ".join(w for v, w in items),
                    }
                )
            if len(anchors) == len(candidates):
                record(u, "Member", "outside ownership", anchors=anchors)
                continue
        if re.search(
            r"\b(?:document-wide|date stamp|carpentry title|revision index|administrative|company logo)\b",
            findings.get(u, ""),
            re.IGNORECASE,
        ):
            record(u, "Unrelated", "explicit document scope")
            continue
        if (
            kind == "floor_plan"
            and not any(cat[v]["page_number"] == page for v in technical)
            and "context" in findings.get(u, "").casefold()
        ):
            record(u, "Unrelated", "document overview")
            continue
        unresolved[u] = "finding lacks a verified item anchor or definite exclusion"
    return output, unresolved, basis
