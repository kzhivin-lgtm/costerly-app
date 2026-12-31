"""Membership 8.3 through 8.8. Validate issued references before forming provisional items."""

from collections import Counter, defaultdict, deque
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


def resolve(payload, *, pairs, catalog, notes, inventory, marks, provisional=None):
    """A missing answer is a coverage gap. Never manufacture a negative or a singleton."""
    errors = []

    def issue(code, key):
        errors.append({"reason": code, "id": key})

    ids = set(catalog)
    products = {k for k, g in catalog.items() if is_membership_view(g)}
    renders = {k for k in products if requires_technical_attachment(catalog[k]["representation_kind"])}
    technical = products - renders
    eligible = {
        k for k in technical if catalog[k]["representation_kind"] not in {"section", "cross_section"}
    }
    annotations = {x["annotation_id"]: x for x in notes}
    independent = set(annotations) - ids
    occ = {
        o["occurrence_id"]: v["group_id"]
        for v in inventory
        for o in v["occurrences"]
        if o.get("value_mm") is not None
    }
    sources = ids | independent | set(occ)
    profiles = {
        v["group_id"]: sorted(o["value_mm"] for o in v["occurrences"] if o.get("value_mm") is not None)
        for v in inventory
    }
    decisions = payload["pair_decisions"]
    status = payload["island_statuses"]
    ownership = payload["source_ownership"]
    pending = set()
    for question in payload["review_required"]:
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
    stated = [(k, "Member") for k in status["member"]]
    solo = set()
    for row in status["standalone"]:
        key = row["group_id"]
        stated.append((key, "Standalone"))
        if key in eligible and row["item_basis"].strip() and row["alternatives_excluded"].strip():
            solo.add(key)
        else:
            issue("invalid_standalone", key)
    for row in status["unrelated"]:
        stated.append((row["group_id"], "Unrelated"))
        if not row["reason"].strip():
            issue("unexplained_exclusion", row["group_id"])
    counts = Counter(k for k, _ in stated)
    counts.update(pending & ids)
    for key in sorted(ids | counts.keys()):
        if key not in ids or counts[key] != 1:
            issue("unknown_or_duplicate_island" if counts[key] else "missing_island", key)
    resolved = {k: state for k, state in stated if k in ids and counts[k] == 1}
    for exception in status["role_exceptions"]:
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

    answers = decisions["decisions"]
    returned = Counter(row["pair_id"] for row in answers)
    incomplete = set()
    for key in sorted(returned.keys() | pairs.keys()):
        if key not in pairs or returned[key] != 1:
            issue("unknown_or_duplicate_pair" if returned[key] else "missing_pair", key)
            incomplete.update(pairs.get(key, ()))
    supplemental = defaultdict(list)
    for obs in decisions["observations"]:
        if (
            not set(obs["pair_ids"]) <= pairs.keys()
            or not set(obs["view_ids"]) <= ids
            or not obs["source_ids"]
            or not set(obs["source_ids"]) <= sources
            or not obs["observation"].strip()
            or not (obs["pair_ids"] or obs["view_ids"])
        ):
            issue("invalid_observation", obs["pair_ids"])
            continue
        for token in set(obs["pair_ids"]):
            if obs["view_ids"] and not set(pairs[token]) <= set(obs["view_ids"]):
                issue("incorrect_observation_scope", token)
            else:
                supplemental[token].append(obs)

    # Localized joins can distinguish otherwise identical measurement profiles.
    # Suggestions never create an answer, replace a refusal or bypass proof and status checks.
    graph = provisional.graph if provisional else {}
    localized = set(graph.get("opposed_profiles", ())) | {
        (a, b) for a, b, evidence in graph.get("localization", ()) if evidence
    }
    localized.intersection_update(graph.get("links", ()))
    support_only = {tuple(sorted((a, b))) for a, b, _ in graph.get("sources", ())}
    support_only.update(graph.get("common_layout", ()))
    if provisional:
        support_only.update(
            tuple(sorted((u, v))) for u, claim in provisional.ownership.items() for v in claim["direct"]
        )
    review = {(a, b) for a, b, _ in graph.get("review", ())}
    identity, conflicts, cross, dependent = {}, set(), {}, {}
    directed = []
    valid = set()
    for row in answers:
        token, verdict = row["pair_id"], row["verdict"]
        if token not in pairs or returned[token] != 1:
            continue
        u, v = pair = pairs[token]
        witness = row["observation"].strip()
        if not set(row["source_ids"]) <= sources or (
            verdict != "insufficient_evidence"
            and (not witness or not row["source_ids"] or row["criterion"] == "none")
        ):
            issue("missing_or_invalid_evidence", token)
            incomplete.update(pair)
            continue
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
        if verdict == "incompatible":
            conflicts.add(pair)
        elif verdict == "same_item":
            if not set(pair) <= technical or any(resolved.get(k) != "Member" for k in pair):
                issue("identity_status_conflict", token)
                incomplete.update(pair)
                continue
            obs = [row, *supplemental[token]]
            criteria = {x["criterion"] for x in obs}
            if any(occ[k] not in pair for claim in obs for k in claim["source_ids"] if k in occ):
                issue("foreign_dimension", token)
                continue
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
            if row["basis"] == "none" or (
                row["basis"] == "combined"
                and (len(criteria) < 2 or len({x["observation"].strip() for x in obs}) < 2)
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
                and row["basis"] != "group"
                and not _registered_pattern(pair, obs, provisional)
            ):
                issue("measurements_alone", token)
                continue
            target = dependent if row["basis"] == "group" else identity
            target[pair] = dict(pair_id=token, observations=obs)
        elif verdict in ("a_supports_b", "b_supports_a"):
            source, anchor = pair if verdict == "a_supports_b" else pair[::-1]
            directed.append(dict(source=source, anchor=anchor, mark="", witness=witness))
    for token in pairs.keys() - valid:
        if token.startswith("X"):
            cross[token] = dict(verdict="unresolved", response_status="missing", witness="coverage error")

    # A support assignment never acts as an identity bridge, including a shared technical plan.
    proposed = directed + ownership["source_links"]
    supporting = {item["source"] for item in proposed if item["source"] in ids}
    for edges in (identity, dependent):
        for pair in list(edges):
            if supporting.intersection(pair):
                issue("source_also_claims_identity", edges.pop(pair)["pair_id"])
    separate_conflicts(identity, conflicts, issue)
    expand_once(identity, dependent, eligible, issue)
    separate_conflicts(identity, conflicts, issue)
    included = set()
    for key in solo:
        if (
            key not in eligible
            or key in incomplete
            or key in supporting
            or resolved.get(key) != "Standalone"
        ):
            issue("unproved_standalone", key)
        else:
            included.add(key)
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
            or (s in ids and resolved.get(s) != "Member")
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
    for key, state in resolved.items():
        if state == "Member" and key not in included and key not in assigned:
            issue("member_without_owner", key)
    coverage = dict(
        issued_pairs=len(pairs),
        answered_pairs=len(valid),
        issued_islands=len(ids),
        statuses=resolved,
        pending_islands=len(pending & ids),
        pending_ids=sorted(pending),
        errors=errors,
        complete=not errors and not pending,
        review_required=payload["review_required"],
    )
    return Membership(edges, render_rows, links, note_rows, included, cross, coverage)
