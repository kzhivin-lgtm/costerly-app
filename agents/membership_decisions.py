"""Membership 8.3 through 8.8. Validate issued references before forming provisional items."""

from collections import Counter, defaultdict, deque
from copy import deepcopy
from dataclasses import dataclass

from agents.membership_inventory import is_membership_view
from agents.schemas.detection_registry_schema import (
    derive_detection_proof_components,
    requires_technical_attachment,
)


@dataclass
class Membership:
    edges: list
    render_decisions: list
    links: list
    annotations: list
    included: set
    cross: dict
    coverage: dict


class MembershipCoverageError(ValueError):
    """The issued worklist was not accounted for. Never publish a partial inference as complete."""


def require_coverage(membership):
    """Allow scoped review alongside confirmed items, never implicit exclusions."""
    coverage = membership.coverage
    reasons = Counter(e["reason"] for e in coverage["errors"])
    if coverage["pending_ids"] and not (membership.included or membership.links):
        reasons["pending_without_confirmed_item"] += 1
    if (
        reasons
        or coverage["answered_pairs"] != coverage["issued_pairs"]
        or len(coverage["statuses"]) + coverage["pending_islands"] != coverage["issued_islands"]
    ):
        summary = ", ".join(f"{reason}={count}" for reason, count in reasons.most_common(4))
        raise MembershipCoverageError(
            f"Membership 8.8 incomplete. Pairs {coverage['answered_pairs']}/{coverage['issued_pairs']}, "
            f"island statuses {len(coverage['statuses'])}/{coverage['issued_islands']}, "
            f"islands pending review {coverage['pending_islands']}. {summary}"
        )


def _distances(adjacency, start):
    distances = {start: 0}
    queue = deque([start])
    while queue:
        left = queue.popleft()
        for right in adjacency.get(left, ()):
            if right not in distances:
                distances[right] = distances[left] + 1
                queue.append(right)
    return distances


def separate_conflicts(identity, conflicts, issue):
    """Withhold all tied paths for a contradiction. Never choose a winner by ID order."""
    while conflicts:
        adjacency = defaultdict(set)
        for a, b in identity:
            adjacency[a].add(b)
            adjacency[b].add(a)
        contested = set()
        for a, b in conflicts:
            left = _distances(adjacency, a)
            if b not in left:
                continue
            right = _distances(adjacency, b)
            for u, v in identity:
                if u in left and min(left[u] + right[v], left[v] + right[u]) + 1 == left[b]:
                    contested.add((u, v))
        if not contested:
            break
        for pair in sorted(contested):
            issue("contradictory_path", identity.pop(pair)["pair_id"])


def expand_once(identity, questions, eligible, issue):
    """Resolve all group-dependent decisions against the same independent components."""
    edges = [dict(group_id_a=a, group_id_b=b, relationship="same_object_view") for a, b in identity]
    groups = derive_detection_proof_components(edges, visual_group_ids={v for p in identity for v in p})
    owners = {u: frozenset(g) for g in groups if eligible.intersection(g) for u in g}
    for pair in list(identity):
        if pair[0] not in owners:
            issue("no_product_view", identity.pop(pair)["pair_id"])
    additions = defaultdict(list)
    for pair, proof in questions.items():
        a, b = pair
        if a in owners and b in owners and owners[a] == owners[b]:
            continue
        if (a in owners) == (b in owners):
            issue("unestablished_or_competing_groups", proof["pair_id"])
            continue
        root, new = (a, b) if a in owners else (b, a)
        additions[new].append((owners[root], pair, proof))
    for new, votes in additions.items():
        if len({x[0] for x in votes}) != 1:
            issue("competing_owners", new)
            continue
        for _, pair, proof in votes:
            identity[pair] = proof


def _registered_pattern(pair, observations, provisional):
    """Accept only an independently assembled pattern whose exact spans the model cited."""
    if provisional is None or pair not in provisional.graph["links"]:
        return False
    from agents.membership_evidence.assembly import pattern

    ids = {k for claim in observations for k in claim["source_ids"]}
    matches = [m for m in provisional.rows[pair]["dims"] if all(set(side) <= ids for side in m["ids"])]
    return pattern(matches)


def _confirmed_proof(pair, provisional, support):
    """Dereference an explicit confirmation. No proposal creates a provider decision."""
    from agents.membership_evidence.assembly import pattern

    if provisional is None:
        return None, []
    graph = provisional.graph
    directions = [p for p in (pair, pair[::-1]) if p in support]
    if directions:
        if len(directions) != 1 or pair in graph["links"]:
            return None, []
        source, owner = directions[0]
        return ("a_supports_b" if directions[0] == pair else "b_supports_a"), [
            dict(
                criterion="Documentary Relations",
                source_ids=[source, owner],
                observation=support[source, owner],
            )
        ]
    if pair not in graph["links"]:
        return None, []
    row = provisional.rows[pair]
    claims = []

    def cite(criterion, observation, ids):
        claims.append(dict(criterion=criterion, observation=observation, source_ids=list(dict.fromkeys(ids))))

    for doc in row["docs"]:
        cite("Documentary Relations", f"{doc['method']} {doc['label']}", [doc["source"], doc["target"]])
    for method, witness in row["struct"]:
        cite("Structural Continuity", f"{method} in {witness}", [*pair, witness])
    if row["dims"]:
        refs = [k for m in row["dims"] for side in m["ids"] for k in side]
        spans = ", ".join(dict.fromkeys("/".join(map(str, m["z"])) for m in row["dims"]))
        cite("Dimensional Compatibility", f"Registered spans in mm: {spans}", refs)
    if row["visual"]:
        cite("Geometric & Visual Compatibility", ", ".join(provisional.details[pair]), pair)
    for a, b, info in graph.get("localization", ()):
        if pair == (a, b):
            cite("Geometric & Visual Compatibility", info["reason"], pair)
    for a, b, why, witnesses in graph.get("corroboration", ()):
        if pair == (a, b):
            criterion = (
                "Documentary Relations"
                if "complementary scoped triple" in why
                else "Geometric & Visual Compatibility"
            )
            cite(criterion, ", ".join(why), [*pair, *witnesses])
    if len({c["criterion"] for c in claims}) > 1:
        return "same_item_combined", claims
    if row["dims"] and not pattern(row["dims"]):
        return "same_item_group", claims
    return "same_item", claims


def _dispositions(rows, ids, eligible, covered, issue, explicit):
    """Apply a single conditional instruction only after the identity graph is settled."""
    stated = {}
    counts = Counter(row["group_id"] for row in rows)
    for key in sorted(counts.keys() | ids):
        if key not in ids or counts[key] > 1:
            issue("unknown_or_duplicate_island", key)
        elif not counts[key]:
            issue("missing_island", key)
    for row in rows:
        key, action = row["group_id"], row["if_unassigned"]
        reason, excluded = row["reason"].strip(), row["alternatives_excluded"].strip()
        if key not in ids or counts[key] != 1:
            continue
        if key in covered:
            continue
        if action == "standalone":
            if key in eligible and reason and excluded:
                stated[key] = "Standalone"
            else:
                issue("invalid_standalone", key)
        elif action == "unrelated":
            if reason:
                stated[key] = "Unrelated"
                if excluded:
                    explicit.add(key)
            else:
                issue("unexplained_exclusion", key)
        else:
            issue("invalid_disposition", key)
    return stated


def resolve(payload, *, pairs, catalog, notes, inventory, marks, provisional=None, routing=None):
    """A missing answer is a coverage gap. Never manufacture a negative or a singleton."""
    errors = []

    def issue(code, key):
        errors.append({"reason": code, "id": key})

    ids = set(catalog)
    products = {k for k, g in catalog.items() if is_membership_view(g)}
    renders = {k for k in products if requires_technical_attachment(catalog[k]["representation_kind"])}
    technical = products - renders
    eligible = {k for k in technical if catalog[k]["representation_kind"] not in {"section", "cross_section"}}
    annotations = {x["annotation_id"]: x for x in notes}
    independent = set(annotations) - ids
    occ = {
        o["occurrence_id"]: v["group_id"]
        for v in inventory
        for o in v["occurrences"]
        if o.get("value_mm") is not None
    }
    sources = ids | independent | set(occ)
    profiles = (
        routing.profiles
        if routing
        else {
            v["group_id"]: sorted(o["value_mm"] for o in v["occurrences"] if o.get("value_mm") is not None)
            for v in inventory
        }
    )
    actions = payload["island_actions"]
    ownership = payload["source_ownership"]
    pending = set()
    questions = deepcopy(payload["review_required"])
    for question in questions:
        affected = set(question["affected_ids"])
        if (
            not affected
            or not affected <= sources | pairs.keys()
            or not set(question["source_ids"]) <= sources
            or not set(question["pending_ids"]) <= affected & (ids | independent)
            or not question["question"].strip()
            or not question["alternatives"].strip()
        ):
            issue("invalid_review", question["affected_ids"])
            continue
        for key in question["pending_ids"]:
            if key in pending:
                issue("duplicate_pending", key)
            pending.add(key)
    for exception in payload["role_exceptions"]:
        key = exception["group_id"]
        if (
            key not in ids
            or not exception["reason"].strip()
            or not exception["source_ids"]
            or not set(exception["source_ids"]) <= sources
            or exception["proposed_role"] == catalog[key].get("role")
        ):
            issue("invalid_role_exception", key)
        elif exception["proposed_role"] != "Product View":
            eligible.discard(key)
            technical.discard(key)
        elif key not in eligible:
            # Keep the frozen inventory and queue. Promotion needs verification of missing comparisons.
            issue("role_requires_review", key)

    answers = payload["pair_decisions"]
    fixed = set()
    added = set()
    if routing is not None:
        if routing.pair_map != pairs or provisional is None:
            raise MembershipCoverageError("Missing/changed Membership routing")
        # Exactly one decision per original key. Duplicate or unsolicited confirmations
        # are caught by the same checks as all other decisions.
        fixed = routing.members
        added = {u for p in routing.added for u in p} - {u for p in routing.core for u in p}
        handled = routing.handled
        answers = answers + [
            dict(pair_id=token, verdict="confirm", observations=[])
            for token, p in pairs.items()
            if p in handled
        ]
    returned = Counter(row["pair_id"] for row in answers)
    incomplete = set()
    for key in sorted(returned.keys() | pairs.keys()):
        if key not in pairs or returned[key] != 1:
            issue("unknown_or_duplicate_pair" if returned[key] else "missing_pair", key)
            incomplete.update(pairs.get(key, ()))
    # Localized joins can distinguish otherwise identical measurement profiles.
    # A routed proof and an explicit provider verdict pass the same evidence and conflict checks.
    graph = provisional.graph if provisional else {}
    localized = set(graph.get("opposed_profiles", ())) | {
        (a, b) for a, b, evidence in graph.get("localization", ()) if evidence
    }
    localized.intersection_update(graph.get("links", ()))
    support = {}
    if routing:
        support = routing.support
    elif provisional:
        from agents.membership_evidence import support_proposals

        support = support_proposals(provisional)
    support_only = {tuple(sorted(p)) for p in support} | set(graph.get("common_layout", ()))
    review = {(a, b) for a, b, _ in graph.get("review", ())}
    identity, conflicts, cross, dependent = {}, set(), {}, {}
    directed = []
    available = set()
    valid = set()
    for row in answers:
        token, verdict = row["pair_id"], row["verdict"]
        if token not in pairs or returned[token] != 1:
            continue
        u, v = pair = pairs[token]
        obs = row["observations"]
        if (
            verdict == "insufficient_evidence"
            and not obs
            and (pair in graph.get("links", ()) or pair in support or pair[::-1] in support)
        ):
            issue("unexplained_rejection", token)
            incomplete.update(pair)
            continue
        if verdict == "same_item_group" and added.intersection(pair):
            issue("dependent_chain", token)
            incomplete.update(pair)
            continue
        if verdict == "confirm":
            if obs:
                issue("ambiguous_confirmation", token)
                incomplete.update(pair)
                continue
            if routing and pair in routing.proofs:
                verdict, obs = routing.proofs[pair]
            else:
                verdict, obs = _confirmed_proof(pair, provisional, support)
        if (
            verdict
            not in {
                "same_item",
                "same_item_combined",
                "same_item_group",
                "a_supports_b",
                "b_supports_a",
                "incompatible",
                "insufficient_evidence",
            }
            or (verdict != "insufficient_evidence" and not obs)
            or any(
                not x["source_ids"]
                or not set(x["source_ids"]) <= sources
                or not x["observation"].strip()
                or x["criterion"]
                not in {
                    "Documentary Relations",
                    "Dimensional Compatibility",
                    "Geometric & Visual Compatibility",
                    "Structural Continuity",
                }
                for x in obs
            )
        ):
            issue("missing_or_invalid_evidence", token)
            incomplete.update(pair)
            continue
        if any(occ[k] not in pair for claim in obs for k in claim["source_ids"] if k in occ):
            issue("foreign_dimension", token)
            incomplete.update(pair)
            continue
        witness = " ".join(x["observation"].strip() for x in obs)
        basis = {"same_item_group": "group", "same_item_combined": "combined"}.get(verdict, "direct")
        if basis != "direct":
            verdict = "same_item"
        valid.add(token)
        if token.startswith("X"):
            cross[token] = dict(
                verdict={
                    "same_item": "same",
                    "incompatible": "different",
                    "insufficient_evidence": "unresolved",
                }.get(verdict, "reference"),
                response_status="answered",
                witness=witness,
            )
        if verdict == "insufficient_evidence":
            available.add(pair)
        elif verdict == "incompatible":
            conflicts.add(pair)
        elif verdict == "same_item":
            if not set(pair) <= technical:
                issue("identity_status_conflict", token)
                incomplete.update(pair)
                continue
            criteria = {x["criterion"] for x in obs}
            if any(
                claim["criterion"] != "Dimensional Compatibility"
                and all(k in occ for k in claim["source_ids"])
                for claim in obs
            ):
                # Quoting the same occurrences under two labels supplies one measurement.
                issue("measurement_only_evidence", token)
                continue
            if pair in support_only and pair not in graph["links"]:
                issue("support_cannot_establish_identity", token)
                continue
            if basis == "combined" and (
                len(criteria) < 2 or len({" ".join(x["observation"].casefold().split()) for x in obs}) < 2
            ):
                issue("insufficient_independent_proof", token)
                continue
            if (
                (pair in review or (profiles.get(u) and profiles[u] == profiles.get(v)))
                and pair not in localized
                and criteria <= {"Dimensional Compatibility", "Geometric & Visual Compatibility"}
            ):
                issue("indistinguishable_profiles", token)
                continue
            if (
                criteria == {"Dimensional Compatibility"}
                and basis != "group"
                and not _registered_pattern(pair, obs, provisional)
            ):
                issue("measurements_alone", token)
                continue
            target = dependent if basis == "group" else identity
            target[pair] = dict(pair_id=token, observations=obs)
        elif verdict in ("a_supports_b", "b_supports_a"):
            source, anchor = pair if verdict == "a_supports_b" else pair[::-1]
            directed.append(dict(source=source, anchor=anchor, mark="", witness=witness))
    for token in pairs.keys() - valid:
        if token.startswith("X"):
            cross[token] = dict(verdict="unresolved", response_status="missing", witness="coverage error")

    # A support assignment never acts as an identity bridge, including a shared technical plan.
    proposed = directed.copy()
    queued = {(r["source"], r["anchor"]): r for r in directed}
    repeats = set()
    for r in ownership["source_links"]:
        use = r["source"], r["anchor"]
        if routing is not None and use[1] and tuple(sorted(use)) in provisional.rows:
            if use in repeats or use not in queued or r["mark"].strip() or not r["witness"].strip():
                issue("invalid_pair_assignment", use)
                continue
            repeats.add(use)
            if r["witness"].strip() != queued[use]["witness"]:
                queued[use]["witness"] += " | " + r["witness"].strip()
        else:
            proposed.append(r)
    supporting = {item["source"] for item in proposed if item["source"] in ids}
    for edges in (identity, dependent):
        for pair in list(edges):
            if supporting.intersection(pair):
                issue("source_also_claims_identity", edges.pop(pair)["pair_id"])
    separate_conflicts(identity, conflicts, issue)
    expand_once(identity, dependent, eligible, issue)
    separate_conflicts(identity, conflicts, issue)
    members = {k for pair in identity for k in pair}
    explicit = set()
    plan = routing.delivery if routing else None
    accounted = members | supporting | pending
    if plan is None:
        resolved = _dispositions(actions, ids - fixed, eligible, accounted, issue, explicit)
    else:
        if "unused_sources" not in payload:
            issue("missing_source_worklist", "unused_sources")
        disputed = {row["group_id"] for row in payload["role_exceptions"]}
        for key in sorted(plan.context & (accounted | disputed)):
            issue("disputed_context", key)
        resolved = _dispositions(actions, plan.solo, eligible, accounted, issue, explicit)
        # Only an explicit exclusion can close an unused source. Pending or
        # assigned sources have already been accounted for and cannot recur.
        exclusions = [dict(row, if_unassigned="unrelated") for row in payload.get("unused_sources", ())]
        resolved.update(_dispositions(exclusions, plan.sources - accounted, set(), set(), issue, explicit))
        resolved.update(dict.fromkeys(plan.context, "Unrelated"))
    if routing is not None and not routing.local <= identity.keys():
        from agents.membership_evidence.assembly import parts

        # A dependent arm inside an already proven component is a comparison, not another join.
        groups = parts(technical, identity)
        lost = [(a, b) for a, b in routing.local if b not in groups.get(a, ())]
        if lost:
            issue("lost_local_proof", sorted(lost))
    scope = None
    if routing is not None and not errors:
        from agents.membership_evidence.status import reconcile

        scope = reconcile(
            provisional,
            catalog,
            notes,
            technical,
            routing,
            identity,
            conflicts,
            available,
            proposed,
            resolved,
            pending,
            questions,
            explicit,
            {r["group_id"] for r in payload["role_exceptions"]},
        )
    solo = {k for k, state in resolved.items() if state == "Standalone"}
    for key in sorted(solo & incomplete):
        issue("unproved_standalone", key)
        del resolved[key]
    included = solo - incomplete
    edges = []
    for (u, v), proof in identity.items():
        facts = []
        for obs in proof["observations"]:
            facts.append(
                dict(
                    evidence_type=obs["criterion"],
                    observation=obs["observation"],
                    source_fact_ids=["registry_view:" + k for k in (u, v)],
                    evidence_pages=sorted({catalog[k]["page_number"] for k in (u, v)}),
                    source_ids=obs["source_ids"],
                )
            )
        a, b = catalog[u]["page_number"], catalog[v]["page_number"]
        edges.append(
            dict(
                group_id_a=u,
                group_id_b=v,
                relationship="same_object_view",
                page_a=a,
                page_b=b,
                same_page=a == b,
                evidence_facts=facts,
                pair_id=proof["pair_id"],
            )
        )
        included.update((u, v))

    assigned = defaultdict(list)
    seen = set()
    for entry in proposed:
        s, target = entry["source"], entry["anchor"]
        mark = entry["mark"].strip()
        if (
            s not in ids | independent
            or s in pending
            or target == s
            or not entry["witness"].strip()
            or (target and target not in included)
            or annotations.get(s, {}).get("administrative")
            or (
                not target
                and (
                    s not in ids
                    or not mark
                    or mark.lstrip("0")
                    not in {m["mark"].lstrip("0") for m in marks.get(catalog[s]["page_number"], [])}
                )
            )
        ):
            issue("invalid_assignment", s)
            continue
        key = s, target or ("mark", mark)
        if key in seen:
            issue("duplicate_owner", s)
            continue
        seen.add(key)
        assigned[s].append(entry)
    unassigned = {}
    for row in ownership["unassigned_notes"]:
        key = row["annotation_id"]
        if (
            key not in independent
            or key in unassigned
            or key in assigned
            or key in pending
            or not row["reason"].strip()
        ):
            issue("invalid_note_scope", key)
            continue
        unassigned[key] = row
    note_rows, links, render_rows = [], [], []
    for key, note in annotations.items():
        owners = assigned.get(key, [])
        if owners:
            note_rows.append(
                dict(
                    annotation_id=key,
                    view_ids=[x["anchor"] for x in owners],
                    disposition="applies",
                    reason=" ".join(x["witness"] for x in owners),
                )
            )
        elif key in unassigned or resolved.get(key) == "Unrelated" or note["administrative"]:
            note_rows.append(
                dict(
                    annotation_id=key,
                    view_ids=[],
                    disposition="unrelated",
                    reason=unassigned.get(key, {}).get("reason", "Excluded from item scope"),
                )
            )
        else:
            if key not in pending:
                issue("missing_note", key)
            note_rows.append(
                dict(
                    annotation_id=key,
                    view_ids=[],
                    disposition="pending",
                    reason="Pending source assignment",
                )
            )
    for key, entries in assigned.items():
        if key in annotations:
            continue
        if key in renders and len(entries) == 1 and entries[0]["anchor"]:
            render_rows.append(
                dict(
                    render_group_id=key,
                    disposition="attach",
                    technical_group_id=entries[0]["anchor"],
                    evidence_type="matching_topology",
                    visual_witness=entries[0]["witness"],
                )
            )
            included.add(key)
        else:
            links.extend(entries)
    for key in sorted(renders - assigned.keys()):
        render_rows.append(
            dict(
                render_group_id=key,
                disposition="no_match" if resolved.get(key) == "Unrelated" else "unresolved",
                technical_group_id="",
                evidence_type="none",
                visual_witness="",
            )
        )
    derived = members | (assigned.keys() & ids)
    for key in sorted(derived):
        if key in pending or key in resolved:
            issue("unknown_or_duplicate_island", key)
        else:
            resolved[key] = "Member"
    if any(resolved.get(k) != "Member" for k in fixed):
        issue("lost_fixed_member", sorted(k for k in fixed if resolved.get(k) != "Member"))
    if routing is not None and not routing.sources <= seen:
        issue("lost_directed_use", sorted(routing.sources - seen))
    if scope and not errors:
        from agents.membership_evidence.ownership import require_scope

        claims, groups, admin, audit = scope
        try:
            require_scope(claims, groups, assigned, resolved, questions, admin)
        except MembershipCoverageError as error:
            issue("missing_scope", str(error))
    coverage = dict(
        issued_pairs=len(pairs),
        answered_pairs=len(valid),
        issued_islands=len(ids),
        statuses=resolved,
        pending_islands=len(pending & ids),
        pending_ids=sorted(pending),
        errors=errors,
        complete=not errors and not pending,
        review_required=questions,
    )
    if scope:
        coverage["local_resolution"] = scope[3]
    return Membership(edges, render_rows, links, note_rows, included, cross, coverage)
