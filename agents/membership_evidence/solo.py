"""Resolve conditional solo views against already registered physical evidence."""

from collections import defaultdict
from itertools import combinations, permutations, product
from math import hypot, isclose

from .assembly import parts
from .measurements import independent
from .structure import edge

AUX = {"section", "cross_section", "detail", "detail_view", "enlarged_detail"}


def same(a, b):
    # Existing 7.5 dimensional tolerance.
    return a > 0 and b > 0 and abs(a - b) <= 0.02 * max(a, b)


def axes(values):
    result = {0: [], 1: []}
    for o in values:
        if not o.get("s") or not o.get("z"):
            continue
        for a, p, q, *tail in o.get("vec", []):
            if a not in (0, 1) or p == q or float(o["z"]) <= 0:
                continue
            result[a].append(dict(id=o["id"], s=o["s"], z=float(o["z"]), x=min(p, q), y=max(p, q)))
    return result


def sized(views):
    # The main drawing needs measured extent in both directions and an internal subdivision.
    for i in (0, 1):
        for a, b in product(views[i], views[1 - i]):
            if not independent(a, b):
                continue
            if any(
                v["z"] < a["z"]
                and v["x"] >= a["x"]
                and v["y"] <= a["y"]
                and independent(v, a)
                and independent(v, b)
                for v in views[i]
            ):
                return True
    return False


def neighbors(u, v):
    # Shortest separation of the two boxes. One source is compared to all candidate facades.
    dx = max(0, u[0] - v[2], v[0] - u[2])
    dy = max(0, u[1] - v[3], v[1] - u[3])
    span = hypot(u[2] - u[0], u[3] - u[1])
    span2 = hypot(v[2] - v[0], v[3] - v[1])
    if not span or not span2 or (not dx and not dy):
        return None
    if hypot(dx, dy) > min(span, span2):
        return None
    return hypot(dx, dy) / span


def registered(left, right):
    # Match two distinct interval pairs on a shared physical axis. Normalize translation,
    # projection direction, rotation and drawing scale via the first corresponding span.
    for i, j in product((0, 1), repeat=2):
        for x, y in product(left[i], right[j]):
            if not same(x["z"], y["z"]) or not independent(x, y):
                continue
            for u, v in product(left[i], right[j]):
                if u["z"] >= x["z"] or v["z"] >= y["z"] or not same(u["z"], v["z"]):
                    continue
                if not all(independent(a, b) for a, b in combinations((x, y, u, v), 2)):
                    continue
                a = [(u[w] - x["x"]) * x["z"] / (x["y"] - x["x"]) for w in ("x", "y")]
                b = [(v[w] - y["x"]) * y["z"] / (y["y"] - y["x"]) for w in ("x", "y")]
                for f in (b, [y["z"] - b[1], y["z"] - b[0]]):
                    err = max(abs(m - n) for m, n in zip(a, f))
                    if err <= 0.02 * max(u["z"], v["z"]):
                        return dict(
                            facts=[t["id"] for t in (x, y, u, v)], extent=[x["z"], u["z"]], axes=[i, j]
                        )
    return None


def context_neighbors(catalog, groups, physical, technical, split):
    result = defaultdict(list)
    for source, row in catalog.items():
        if row["representation_kind"] not in AUX or source not in groups:
            continue
        scores = {}
        for v in technical:
            if (
                v not in groups
                or v == source
                or catalog[v]["representation_kind"] in AUX
                or row["page_number"] != catalog[v]["page_number"]
                or edge(source, v) in split
            ):
                continue
            gap = neighbors(groups[source]["box"], groups[v]["box"])
            if gap is not None:
                scores[v] = gap
        if not scores:
            continue
        nearest = min(scores.values())
        best = [v for v, d in scores.items() if isclose(d, nearest)]
        if len(best) != 1:
            continue
        v = best[0]
        if row.get("detail_parent") and row["detail_parent"] != v:
            continue
        hit = registered(physical[v], physical[source])
        if hit is None:
            continue
        # No ranking tie-break if a second owner has matching geometry as well.
        if any(registered(physical[w], physical[source]) for w in scores if w != v):
            continue
        result[v].append(dict(source=source, **hit))
    return result


def footprint(u, source, members, physical, calls, anchors):
    # One bounded, already established assembly on a shared plan and a separately
    # addressed facade of another full span in the same plan.
    if not calls.get((source, u)) or not members:
        return None
    if not any(w == source and a in members and b in members for a, b, w in anchors):
        return None
    if any(not calls.get((source, v)) or calls[source, u] & calls[source, v] for v in members):
        return None
    for i, j in product((0, 1), repeat=2):
        if any(not physical[v][i] for v in [u, *members]):
            continue
        ua = max(physical[u][i], key=lambda a: a["z"])
        others = [max(physical[v][i], key=lambda a: a["z"]) for v in members]
        if any(same(ua["z"], e["z"]) for e in others):
            continue
        if not all(same(e["z"], others[0]["z"]) for e in others):
            continue
        for x, y in product(physical[source][j], repeat=2):
            if (
                same(x["z"], ua["z"])
                and same(y["z"], others[0]["z"])
                and independent(x, y)
                and independent(x, ua)
            ):
                return dict(
                    source=source, extent=[ua["z"], others[0]["z"]], facts=[ua["id"], x["id"], y["id"]]
                )
    return None


def classify(ev, cat, technical, links, support, targets, blocked):
    doc = ev.doc
    measured = {v: axes(doc["q"].get(v, [])) for v in cat}
    groups = parts(technical, links)
    split = blocked | {p for p, row in ev.rows.items() if row["partition"]}
    optional = {u for p in ev.graph["common_layout"] for u in p}
    optional.update(v for a, b, _ in ev.graph["review"] for v in (a, b))
    optional.update(u for p in ev.graph["held_before_group"] for u in p)
    plans = {u for u, v in support}
    anchors = [
        (a, b, info["data"]["w"])
        for a, b, info in ev.graph["localization"]
        if info["reason"] == "bounded callouts"
    ]
    calls = defaultdict(set)
    for entries in list(ev.outside.values()) + [r["docs"] for r in ev.rows.values()]:
        for q in entries:
            if (
                q["method"] in ("scoped_pointer", "local_graphic")
                and q["source"] in cat
                and q.get("label")
                and len(set(q.get("refs", ()))) >= 2
                and q["target"] in cat
            ):
                calls[q["source"], q["target"]].add(q["label"])
    # A shared source has no standing as an independent facade.
    facades = {u for u in technical - plans if cat[u]["representation_kind"] not in AUX}
    near = context_neighbors(cat, doc["groups"], measured, facades, split)
    out = {}
    for u in sorted(targets):
        row = cat[u]
        other = {v for v in facades - {u} if cat[v]["page_number"] == row["page_number"]}
        triples = [set(z) for z in doc["tri"] if u in z and len(set(z)) == 3 and set(z) <= set(cat)]
        label_sources = {
            s
            for s, v in calls
            if u == v and s not in facades and len(calls[s, v]) == 1 and edge(s, v) not in split
        }
        links_in = {
            v
            for p in ev.rows
            if u in p
            and ev.rows[p]["scope"] == "x"
            and (ev.rows[p]["docs"] or ev.rows[p]["struct"] or ev.rows[p]["dims"])
            for v in p
            if v != u
        }
        proof = {}
        if not other:
            candidates = sorted(s for s in label_sources if any(s in t for t in triples))
            if candidates:
                proof = dict(kind="addressed projection with a measured projection set", source=candidates[0])
            else:
                # A second nearby drawing with matched measurements is eligible only if its scope
                # is also established by an existing projection set or a verified parent.
                for item in near.get(u, []):
                    v = item["source"]
                    if any(v in t for t in triples) or cat[v].get("detail_parent") == u:
                        proof = dict(kind="local support with registered divisions", **item)
                        break
        elif len({groups[v] for v in other}) == 1 and other <= groups[next(iter(other))] and len(other) > 1:
            for s in sorted(label_sources):
                rec = footprint(u, s, other, measured, calls, anchors)
                if rec:
                    proof = dict(kind="separately addressed measured run", **rec)
                    break
        primary = (
            u in facades
            and row["representation_kind"]
            not in (
                "top_view",
                "bottom_view",
                "architectural_plan",
                "floor_plan",
                "location_plan",
                "plan_view",
                "detail",
                "section",
                "cross_section",
            )
            and not row.get("detail_parent")
        )
        complete = sized(measured[u])
        competing = bool((other and not proof) or links_in or u in optional)
        out[u] = dict(
            solo=bool(primary and complete and proof and not competing),
            proof=proof,
            near=near.get(u, []),
        )
    return out


def separate(*facts):
    return (
        len({x["id"] for x in facts}) == len(facts)
        and all(x["s"] for x in facts)
        and all(independent(x, y) for x, y in combinations(facts, 2))
    )


def spans(values, view):
    """Direct external span, or an independently read total confirmed by a whole contiguous chain."""
    result = defaultdict(list)
    chains = defaultdict(list)
    for o in values:
        if not o.get("s") or not o.get("z"):
            continue
        for a, p, q, offset, *rest in o.get("vec", []):
            if p != q and a in view:
                chains[a, offset].append((min(p, q), max(p, q), o))
    for a, items in view.items():
        if not items:
            continue
        start = min(t["x"] for t in items)
        end = max(t["y"] for t in items)

        def whole(x, y):
            return (x - start) <= 0.02 * (end - start) and (end - y) <= 0.02 * (end - start)

        for t in items:
            if whole(t["x"], t["y"]):
                result[a].append((t, [t]))
        for (i, _), chain in chains.items():
            if i != a or len(chain) < 2:
                continue
            seq = sorted(chain, key=lambda z: z[:2])
            if not whole(seq[0][0], seq[-1][1]) or any(x[1] != y[0] for x, y in zip(seq, seq[1:])):
                continue
            facts = [c[-1] for c in seq]
            for o in values:
                if o.get("vec") or not o.get("z") or not o.get("s") or not separate(o, *facts):
                    continue
                if same(float(o["z"]), sum(float(v["z"]) for v in facts)):
                    result[a].append(
                        (dict(id=o["id"], s=o["s"], z=float(o["z"]), x=seq[0][0], y=seq[-1][1]), [o, *facts])
                    )
    return result


def correspondence(q, s, peers):
    """Two outside spans on different axes, or a whole plus a registered end division seen in all three."""
    views = {u: axes(q.get(u, [])) for u in [s, *peers]}
    ext = {u: spans(q.get(u, []), views[u]) for u in views}

    def out(k):
        return [(a, z, f) for a, arr in ext[k].items() for z, f in arr]

    def result(anchor, method, mm, facts):
        return dict(
            kind=method, source=s, anchor=anchor, peers=sorted(peers), mm=mm, facts=[o["id"] for o in facts]
        )

    for u, v in permutations(sorted(peers), 2):
        for (i, x, f), (j, y, h) in product(out(s), repeat=2):
            if i == j or same(x["z"], y["z"]):
                continue
            for (_, z, g), (_, w, b) in product(out(u), out(v)):
                if not (same(x["z"], z["z"]) and same(y["z"], w["z"])):
                    continue
                if not separate(*f, *g, *h, *b):
                    continue
                anchor = u if len(g) < len(b) or (len(g) == len(b) and z["z"] > w["z"]) else v
                return result(anchor, "perpendicular extents", [x["z"], y["z"]], f + g + h + b)

    # Compare normalized end points, allowing mirrored axes and drawing scale changes.
    def stops(t, rows):
        for r in rows:
            if r["z"] >= t["z"] or same(r["z"], t["z"]):
                continue
            span = t["y"] - t["x"]
            distance = min(abs(r["x"] - t["x"]), abs(r["y"] - t["y"])) / span
            if distance > 0.02 * r["z"] / t["z"]:
                continue
            if same((r["y"] - r["x"]) * t["z"] / span, r["z"]):
                yield r

    for u, v in permutations(sorted(peers), 2):
        for (i, x, f), (j, y, g) in product(out(s), out(u)):
            if not same(x["z"], y["z"]):
                continue
            for b, c in product(stops(x, views[s][i]), stops(y, views[u][j])):
                if not same(b["z"], c["z"]):
                    continue
                for rows in views[v].values():
                    if len(rows) < 2:
                        continue
                    env = dict(x=min(w["x"] for w in rows), y=max(w["y"] for w in rows), z=x["z"])
                    for d in stops(env, rows):
                        if not same(b["z"], d["z"]) or not same(c["z"], d["z"]):
                            continue
                        if not separate(*f, *g, b, c, d):
                            continue
                        return result(
                            u, "registered end division", [x["z"], b["z"], c["z"], d["z"]], f + g + [b, c, d]
                        )
    return None


def third(s, tri, groups, eligible, catalog, available, banned, claims, doc):
    choices = {frozenset(t) - {s} for t in tri if s in t and len(t) == len(set(t)) == 3}
    if len(choices) != 1:
        return
    peers = next(iter(choices))
    if not {s, *peers} <= eligible or len({catalog[u]["page_number"] for u in {s, *peers}}) != 1:
        return
    u, v = sorted(peers)
    if v not in groups[u] or len(groups[s]) != 1 or s in groups[u]:
        return
    if any(s in link for link in claims):
        return
    if any(catalog[a].get("representation_kind") in AUX for a in (s, u, v)):
        return
    if catalog[s].get("detail_parent") and catalog[s]["detail_parent"] not in groups[u]:
        return
    if any(edge(s, a) not in available for a in peers):
        return
    # A different otherwise eligible existing group matching the same measurements is a competitor.
    others = {v for v in eligible - groups[u] - {s} if edge(s, v) in available and edge(s, v) not in banned}
    if any(b in groups[a] and correspondence(doc["q"], s, {a, b}) for a, b in combinations(others, 2)):
        return
    if any(edge(s, a) in banned for a in groups[u]) or edge(u, v) in banned:
        return
    return correspondence(doc["q"], s, peers)
