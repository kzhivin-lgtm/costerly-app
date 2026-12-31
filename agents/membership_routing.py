"""Assign each issued comparison to exactly one decision maker before building the request."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations, product
from typing import TYPE_CHECKING

from agents.membership_decisions import _confirmed_proof, separate_conflicts
from agents.membership_evidence import support_proposals
from agents.membership_evidence.assembly import parts, separate
from agents.membership_evidence.structure import edge
from agents.membership_inventory import is_membership_view
from agents.schemas.detection_registry_schema import requires_technical_attachment

if TYPE_CHECKING:
    from agents.membership_delivery import Delivery


@dataclass
class Route:
    core: set
    added: set
    sources: set
    pair_map: dict
    members: set
    profiles: dict
    support: dict
    proofs: dict
    delivery: "Delivery | None" = None

    @property
    def local(self):
        return self.core | self.added

    @property
    def handled(self):
        return self.local | {edge(*p) for p in self.sources}

    @property
    def waiting(self):
        handled = self.handled
        return {t for t, p in self.pair_map.items() if p not in handled}

    def receipt(self):
        waiting = self.waiting
        return {
            token: ("independent" if p in self.core else "group" if p in self.added else "support")
            for token, p in self.pair_map.items()
            if token not in waiting
        }


def disjoint_arms(new, left, px, right, py):
    # Each registered arm must be backed by different original measurements on the new view.
    a, b = left.index(new), right.index(new)
    for x, y in product(px, py):
        if (
            x["z"][a] != y["z"][b]
            and separate(x["s"][a], y["s"][b])
            and separate(x["ids"][a], y["ids"][b])
            and all(side for m in (x, y) for side in m["ids"] + m["s"])
        ):
            return True
    return False


def promote(units, existing, candidates, rows, blocked):
    # Freeze the independent graph. A pair of weak links can never join two components.
    original = parts(units, existing)
    votes = defaultdict(lambda: defaultdict(dict))
    for p in candidates:
        a, b = p
        if not rows[p]["dims"] or not set(p) <= units:
            continue
        if (len(original[a]) > 1) == (len(original[b]) > 1):
            continue
        new, u = (a, b) if len(original[a]) == 1 else (b, a)
        votes[new][original[u]][u] = p
    admitted = set()
    for new, owners in votes.items():
        if len(owners) != 1:
            continue
        parent, arms = next(iter(owners.items()))
        if any(edge(new, u) in blocked for u in parent):
            continue
        for p, q in combinations(arms.values(), 2):
            if disjoint_arms(new, p, rows[p]["dims"], q, rows[q]["dims"]):
                admitted.update((p, q))
    return admitted


def route(queue, catalog, inventory, ev):
    """Accept independent proofs first, then at most one round against those components."""
    g = ev.graph
    techset = {
        u
        for u, r in catalog.items()
        if is_membership_view(r) and not requires_technical_attachment(r["representation_kind"])
    }
    proposals = set(g["links"])
    directed = support_proposals(ev)
    if (
        len(queue) != len(ev.rows)
        or set(queue.values()) != set(ev.rows)
        or not proposals <= ev.rows.keys()
        or any(edge(*p) not in ev.rows for p in directed)
    ):
        raise ValueError("Membership evidence does not match the issued queue")
    protected = {a for a, b in directed}
    banned = {p for p, r in ev.rows.items() if r["partition"]} | set(g["common_layout"])
    held = {edge(a, b) for a, b, _ in g["review"]} | set(g["held_before_group"])
    located = set(g["opposed_profiles"]) | {(a, b) for a, b, d in g["localization"] if d}
    profiles = {
        v["group_id"]: sorted(o["value_mm"] for o in v["occurrences"] if o.get("value_mm") is not None)
        for v in inventory
    }
    eligible = {u for u in techset if catalog[u]["representation_kind"] not in ("section", "cross_section")}
    banned.update(held - located)
    proofs = {}
    independent = set()
    arms = set()
    for p in proposals:
        if p in banned or not set(p) <= techset or set(p) & protected:
            continue
        a, b = p
        row = ev.rows[p]
        kind, proof = proofs[p] = _confirmed_proof(p, ev, directed)
        criteria = {z["criterion"] for z in proof}
        if (
            profiles.get(a)
            and profiles[a] == profiles.get(b)
            and p not in located
            and not row["docs"]
            and not row["struct"]
        ):
            banned.add(p)
            continue
        if (kind == "same_item_combined" and len(criteria) >= 2) or (
            row["struct"]
            and all(
                w in catalog and m in {"bearing", "cell", "junction", "comb", "hatch"}
                for m, w in row["struct"]
            )
        ):
            independent.add(p)
        elif criteria == {"Dimensional Compatibility"}:
            arms.add(p)
    # A component cannot override a known hard split, even through an intermediate member.
    checked = {p: dict(pair_id=p) for p in independent}
    separate_conflicts(checked, banned, lambda *_: None)
    base = parts(techset, checked)
    core = {p for p in checked if base[p[0]] & eligible}
    added = promote(techset, core, arms, ev.rows, banned)
    groups = parts(techset, core | added)
    # Two additions to the same component may be contradictory to each other.
    ties = {
        k
        for a, b in banned
        if a in groups and b in groups and groups[a] == groups[b]
        for k in (a, b)
        if len(base[k]) == 1
    }
    if ties:
        added = {p for p in added if not set(p) & ties}
        groups = parts(techset, core | added)
    if any(a in groups and b in groups and groups[a] == groups[b] for a, b in banned) or any(
        len({base[v] for v in c if len(base[v]) > 1}) > 1 for c in set(groups.values())
    ):
        raise ValueError("Conflicting independent Membership groups")
    members = {u for p in core | added for u in p}
    sources = {
        (s, t)
        for s, t in directed
        if t in members and s not in members and (t, s) not in directed and edge(s, t) not in banned
    }
    return Route(core, added, sources, queue, members | {s for s, t in sources}, profiles, directed, proofs)
