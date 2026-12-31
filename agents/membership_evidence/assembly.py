"""Build provisional item groups, preserving source ownership and ambiguous identities."""

import re
from collections import defaultdict
from decimal import Decimal
from itertools import chain, combinations, product

import cv2
import numpy as np

from agents.detection_page_fusion import valid

from .measurements import band
from .structure import barrier, center, edge, linework, select, span


def parts(nodes, links):
    peers = defaultdict(set)
    for a, b in links:
        peers[a].add(b)
        peers[b].add(a)
    owners = {}
    for v in nodes:
        if v in owners:
            continue
        seen = {v}
        todo = [v]
        while todo:
            fresh = peers[todo.pop()] - seen
            todo.extend(fresh)
            seen.update(fresh)
        owner = frozenset(seen)
        owners.update(dict.fromkeys(seen, owner))
    return owners


def measurement(t):
    return dict(why=t["why"], z=t["z"], s=t["s"], ids=t["ids"])


def separate(left, right):
    return bool(left and right) and not set(left).intersection(right)


def pattern(values):
    # Test distinct measurements in the two original drawings. Duplicated OCR readings add nothing.
    return any(
        all(x["z"][i] != y["z"][i] and separate(x["s"][i], y["s"][i]) for i in (0, 1))
        for x, y in combinations(values, 2)
    )


def signal(q):
    return "".join(tag for tag, f in zip("DMVS", ("docs", "dims", "visual", "struct")) if q[f])


def multiview(tech, roles, rows, tri, external):
    targets = defaultdict(set)
    for e, row in [*((p, q["docs"]) for p, q in rows.items()), *external.items()]:
        for t in row:
            if t["target"] in tech and t["method"] != "marked_caption_pair":
                targets[t["source"]].add(t["target"])
    protected = {k for k, v in targets.items() if len(v) > 1}
    seed = set()
    reasons = {}
    near = defaultdict(dict)
    for p, x in rows.items():
        a, b = p
        s = signal(x)
        if not set(p) <= tech:
            reasons[p] = "inspect attachment"
            continue
        if not s:
            reasons[p] = "no direct signal"
            continue
        if set(p) & protected:
            reasons[p] = "check scope of shared source"
            continue
        if x["partition"] and not (x["docs"] or x["struct"]):
            reasons[p] = "drawing partition"
            continue
        if x["docs"]:
            why = "scoped reference"
        elif x["struct"]:
            why = "physical join candidate"
        elif x["visual"] and x["dims"]:
            why = "shape and measured extent"
        elif pattern(x["dims"]) and (x["scope"] == "x" or any({a, b} <= t for t in tri)):
            why = "registered pattern with projection"
        else:
            reasons[p] = "check one family of evidence"
            for u, v in (p, p[::-1]):
                near[u][v] = [[d["z"][p.index(u)], d["s"][p.index(u)]] for d in x["dims"]]
            continue
        seed.add(p)
        reasons[p] = why
    # One parallel pass against immutable components. Never use a pending admission to anchor another.
    groups = parts(tech, seed)
    promote = set()
    questions = {}
    pending = {}
    for u, candidates in near.items():
        if len(groups[u]) > 1:
            continue
        owners = {groups[v] for v in candidates if len(groups[v]) > 1 and candidates[v]}
        if len(owners) > 1:
            questions[u] = sorted(sorted(z) for z in owners)
            continue
        if not owners:
            continue
        owner = next(iter(owners))
        arms = {v: obs for v, obs in candidates.items() if v in owner and obs}
        if any(edge(u, v) in rows and reasons[edge(u, v)] == "drawing partition" for v in owner):
            continue
        ok = set()
        for (a, aa), (b, bb) in combinations(arms.items(), 2):
            if any(x != y and separate(c, d) for (x, c), (y, d) in product(aa, bb)) or any(
                {a, b, u} <= tr for tr in tri
            ):
                ok.update((a, b))
        if ok:
            pending[u] = (owner, ok)
    for u, (owner, ok) in pending.items():
        for v in ok:
            promote.add(edge(u, v))
    final = seed | promote
    at = parts(tech, final)
    if any(len({groups[u] for u in c if len(groups[u]) > 1}) > 1 for c in set(at.values())):
        raise ValueError("A dependent observation cannot bridge established items")
    endpoints = set(u for p in rows for u in p)
    islands = {}
    for u, r in roles.items():
        if u in protected:
            task = "source ownership"
        elif u not in tech:
            task = "document scope" if r == "Document Context" else "supporting source"
        elif len(at[u]) > 1:
            task = "tentative member"
        elif u in questions:
            task = "competing owners"
        elif u in near:
            task = "specific candidate to inspect"
        else:
            task = "inspect content and independence"
        islands[u] = dict(role=r, task=task, in_queue=u in endpoints, targets=sorted(targets.get(u, [])))
    details = []
    for p, x in sorted(rows.items()):
        a, b = p
        details.append(
            dict(
                a=a,
                b=b,
                scope=x["scope"],
                criteria=signal(x),
                reason=reasons[p],
                one_pass=p in promote,
                structural_witnesses=sorted({w for m, w in x["struct"]}),
                technical=set(p) <= tech,
            )
        )
    return dict(
        islands=islands,
        queue=details,
        seeds=sorted(seed),
        links=sorted(final),
    )


def allocate(tech, components, rows, inventory):
    assigned = {}
    compete = {}
    for source, x in inventory.items():
        targets = set(x["targets"])
        if len(targets) < 2:
            continue
        owners = set(components[v] for v in targets)
        issued = set()
        for e in rows:
            if "D" in e["criteria"] and source in (e["a"], e["b"]):
                issued.update({e["a"], e["b"]} & targets)
        # No out-of-queue edge starts a component. Preserve its scope as separate source information.
        if len(owners) == 1 and issued and source in tech:
            owner = next(iter(owners))
            if components[source] == frozenset({source}) and len(owner) > 1:
                assigned[source] = dict(owner=sorted(owner), direct=sorted(issued))
        else:
            compete[source] = sorted(sorted(o) for o in owners)
    return assigned, compete


def axis(m, native):
    if native and len(m.get("vec", [])) == 1:
        return m["vec"][0][0]
    b = m.get("b", [])
    if b and span(b, 0) != span(b, 1):
        return int(span(b, 0) < span(b, 1))
    return None


def size(m):
    return Decimal(m["z"])


def profile(ms, native):
    result = {}
    for a in (0, 1):
        mm = [m for m in ms if axis(m, native) == a and m.get("s")]
        if mm:
            result[a] = max(size(m) for m in mm)
    return result


def numbered(s):
    return re.sub(r"^0+(?=[0-9])", "", str(s).strip().casefold())


def common_faces(values):
    return {Decimal(m["z"][0]) for m in values if m["z"][0] == m["z"][1] and m["why"] == "registered"}


def directions(rows, outside, tech):
    # Require a scoped call. A source can address several targets, but a printed label must be unique within it.
    claims = defaultdict(set)
    labels = defaultdict(set)
    for p, d in [*((p, x["docs"]) for p, x in rows.items()), *outside.items()]:
        for t in d:
            a, b = t["source"], t["target"]
            mark = numbered(t["label"])
            if b not in tech or not mark or not t["refs"]:
                continue
            if t["method"] not in {
                "indexed_call",
                "scoped_pointer",
                "strong_projection",
                "item_projection",
                "cross_projection",
                "local_projection",
                "direction_field",
            }:
                continue
            claims[a, mark].add(b)
    for (a, z), target in claims.items():
        if len(target) == 1:
            labels[a, next(iter(target))].add(z)
    return {p: next(iter(z)) for p, z in labels.items() if len(z) == 1}


def scope_index(labels):
    targets = defaultdict(set)
    sources = defaultdict(set)
    for (w, u), z in labels.items():
        targets[w].add(u)
        sources[u].add(w)
    return targets, sources


def correlated(ms, other, values, band_axis, native):
    # Consecutive intervals on the common projected axis. Both physical comparisons were already registered.
    if not native or band_axis is None:
        return False
    common = common_faces(values)
    if len(common) < 2 or not pattern(values):
        return False
    for i, m in enumerate((ms, other)):
        own = {q["id"]: q for q in m}
        lines = []
        for x in values:
            if x["why"] != "registered" or Decimal(x["z"][i]) not in common or len(x["ids"][i]) != 1:
                continue
            q = own.get(x["ids"][i][0])
            if not q or len(q["vec"]) != 1:
                continue
            a, l, h, t = q["vec"][0]
            if a == band_axis:
                lines.append((size(q), l, h, t, q["s"]))
        for x, y in combinations(lines, 2):
            if x[0] == y[0] or not separate(x[-1], y[-1]):
                continue
            if abs(x[3] - y[3]) <= 3 and min(abs(x[1] - y[2]), abs(x[2] - y[1])) <= 3:
                return True
    return False


def proposal(tech, rows, tri, outside, gs, measurements, ocr, native, old):
    labels = directions(rows, outside, tech)
    targets, sources = scope_index(labels)
    multiple = {w for w, tt in targets.items() if len(tt) >= 2}
    # Keep every source held out of the first assembly out of the identity graph.
    protected = multiple | {u for u, z in old["islands"].items() if z["task"] == "source ownership"}
    prof = {u: profile(measurements.get(u, ()), native) for u in gs}

    def has(w, dimension):
        if dimension in prof[w].values():
            return True
        return any(size(m) == dimension and m.get("s") for m in measurements.get(w, []))

    def raw(u, value):
        return {str(q["raw"]).strip() for q in measurements.get(u, ()) if size(q) == value}

    def printed(w, u, z):
        return has(w, z) or bool(ocr.get(w, set()) & raw(u, z))

    def witness(w, a, b):
        return (w, a) in labels and (w, b) in labels and labels[w, a] != labels[w, b]

    def projected(w, a, b):
        # A width and a depth must fit the same plan. Never infer this from the common vertical span alone.
        i = band(gs[a], gs[b])
        if i is None or not all(len(prof[v]) == 2 for v in (a, b)):
            return None
        u, v = (prof[t][1 - i] for t in (a, b))
        if u == v:
            return None
        ok = (printed(w, a, u), printed(w, b, v))
        if all(ok):
            if len(prof[w]) == 2 and not (has(w, u) and has(w, v)):
                return None
            return True
        if any(ok) and (len(prof[w]) == 2 or ocr.get(w)):
            return False
        return None

    def joint(a, b):
        return [w for w in sources[a] & sources[b] if witness(w, a, b)]

    base = {tuple(v) for v in old["links"]}
    external_guard = set()
    direct = defaultdict(list)
    witnesses = defaultdict(set)
    scope = set()
    reasons = {}
    sameplans = set()
    for (a, b), x in rows.items():
        p = (a, b)
        if not {a, b} <= tech or x["partition"]:
            continue
        if a in protected or b in protected:
            for w, v in ((a, b), (b, a)):
                if w not in protected:
                    continue
                if (w, v) in labels:
                    scope.add((w, v))
                    reasons[w, v] = "addressed projection"
                elif (
                    v not in protected
                    and x["visual"]
                    and pattern(x["dims"])
                    and any(t["why"] == "inset" for t in x["dims"])
                ):
                    scope.add((w, v))
                    reasons[w, v] = "local inner span and shape"
                elif v not in protected and enclosed(x):
                    scope.add((w, v))
                    reasons[w, v] = "outer and inner edges"
            if (
                a in multiple
                and b in multiple
                and targets[a] == targets[b]
                and all(labels[a, v] == labels[b, v] for v in targets[a])
                and pattern(x["dims"])
            ):
                sameplans.add(p)
            continue
        if x["scope"] != "q" or not x["dims"]:
            continue
        i = band(gs[a], gs[b])
        values = common_faces(x["dims"])
        two = pattern(x["dims"])
        if i is None or not values:
            continue
        faces = joint(a, b)
        for w in faces:
            bridge = any(t == {a, b, w} for t in tri)
            if not bridge:
                continue
            supported = projected(w, a, b)
            if supported is False and signal(x) == "M" and p in base:
                external_guard.add(p)
            if supported and prof[a].get(i) == prof[b].get(i) and prof[a].get(i) in values:
                direct[p].append("complementary scoped triple")
                witnesses[p].add(w)
        if p in base:
            continue
        if two and faces and len(prof[a]) == 2 and prof[a] == prof[b] and prof[a][i] in values:
            transverse = prof[a][1 - i]
            if any(printed(w, a, transverse) and printed(w, b, transverse) for w in faces):
                direct[p].append("shared envelope and scoped opposed views")
        if two and correlated(measurements.get(a, []), measurements.get(b, []), x["dims"], i, native):
            direct[p].append("contiguous registered intervals")
    keep = base - external_guard
    components0 = parts(tech, keep)
    # Collect anchors at the same frozen stage. Single bridge scores do not connect components.
    proposals = defaultdict(set)
    for p, x in rows.items():
        a, b = p
        if (
            not {a, b} <= tech
            or a in protected
            or b in protected
            or x["scope"] != "q"
            or x["partition"]
            or p in external_guard
        ):
            continue
        ca, cb = components0[a], components0[b]
        if ca == cb:
            continue
        i = band(gs[a], gs[b])
        if i is None:
            continue
        vals = common_faces(x["dims"])
        if (
            len(vals) >= 2
            and pattern(x["dims"])
            and prof[a].get(i) == prof[b].get(i)
            and prof[a].get(i) in vals
        ):
            proposals[frozenset((ca, cb))].add(p)
        # An inner extent alone cannot prove membership. Require separately measured returns on its own outer span.
        if not vals:
            continue
        for w in protected:
            left = rows.get(edge(w, a), {})
            right = rows.get(edge(w, b), {})
            if not left or not right or left["partition"] or right["partition"]:
                continue
            for first, second in ((left, right), (right, left)):
                if not enclosed(first):
                    continue
                common = inside(first) & inside(second) & vals
                if common and len(inside(second)) >= 2 and second["visual"] and pattern(second["dims"]):
                    direct[p].append("registered common inner span and return")
                    witnesses[p].add(w)
                    break
    for comps, links in proposals.items():
        anchors = {s for s in protected if all(any((s, v) in labels for v in group) for group in comps)}
        if not anchors:
            continue
        for p, r in combinations(links, 2):
            if set(p).isdisjoint(r) and all(any(witness(w, *pair) for pair in [p, r]) for w in anchors):
                direct[p].append("two observed complementary landings")
                direct[r].append("two observed complementary landings")
                witnesses[p].update(anchors)
                witnesses[r].update(anchors)
    candidate = {p for p in direct if p not in keep and p not in external_guard}
    peers = defaultdict(set)
    for a, b in candidate:
        ca, cb = components0[a], components0[b]
        if ca != cb:
            peers[ca].add(cb)
            peers[cb].add(ca)
    eligible = set()
    for a, b in candidate:
        ca, cb = components0[a], components0[b]
        if ca == cb or len(peers[ca]) != 1 or len(peers[cb]) != 1:
            continue
        if any(rows.get(edge(u, v), {}).get("partition") for u in ca for v in cb):
            continue
        eligible.add((a, b))
    graph = parts(tech, keep | eligible)
    # D's attachments and new references are terminal, with no propagation between independent owners.
    for w in protected & tech:
        ts = {graph[v] for v in targets[w] if v in graph}
        if len(ts) == 1 and len(next(iter(ts))) > 1:
            for v in targets[w]:
                if edge(w, v) in rows and (w, v) in labels:
                    scope.add((w, v))
                    reasons.setdefault((w, v), "confirmed target group")
    result = dict(
        links=sorted(keep | eligible),
        accepted=[(a, b, sorted(set(direct[a, b]))) for a, b in sorted(eligible)],
        corroboration=[
            (a, b, sorted(set(direct[a, b])), sorted(witnesses[a, b]))
            for a, b in sorted(eligible)
            if witnesses[a, b]
        ],
        held=sorted(candidate - eligible),
        retired=sorted(external_guard),
        sources=[(w, v, reasons[w, v]) for w, v in sorted(scope)],
        common_layout=sorted(sameplans),
    )
    return result


def inside(x):
    return {Decimal(t["z"][0]) for t in x["dims"] if t["why"] == "inset"}


def enclosed(x):
    lengths = common_faces(x["dims"])
    return pattern(x["dims"]) and any(
        a - b == c * 2 for a, b, c in product(lengths, inside(x), lengths) if c > 0
    )


def preserved(tech, original, step, prior):
    graph = parts(tech, step["links"])
    result = defaultdict(set)
    for a, b, _ in step["sources"]:
        result[a].add(b)
    for w, scope in prior["assigned"].items():
        for v in scope["direct"]:
            result[w].add(v)
    owners = defaultdict(set)
    for u, tt in result.items():
        for t in tt:
            owners[u].add(graph[t])

    def relation(a, b):
        if a not in tech or b not in tech:
            return "attachment assessment"
        if b in graph[a]:
            return "technical group"
        if a in result.get(b, ()) or b in result.get(a, ()):
            return "direct source"
        if (
            len(owners.get(a, ())) == 1
            and len(owners.get(b, ())) == 1
            and owners[a] == owners[b]
            and len(next(iter(owners[a]))) > 1
        ):
            return "same single owner"
        for s, t in ((a, b), (b, a)):
            if graph[t] in owners.get(s, ()) and len(graph[t]) > 1:
                return "source to existing group"
        return "not linked"

    return [(e["a"], e["b"], relation(e["a"], e["b"])) for e in original["queue"]]


def near(a, b, tol=4):
    return abs(a - b) <= tol


def cluster(vs, delta=4):
    out = []
    for z in sorted(vs):
        if not out or z - out[-1][0] > delta:
            out.append([z])
        else:
            out[-1].append(z)
    return [float(np.mean(t)) for t in out]


def segment(x):
    return x[2] - x[1]


def oriented(st, i):
    return (st[i], st[1 - i])


def rects(st, i):
    # Return only closed rectangular perimeters, requiring ink on all four sides.
    horiz, vertical = oriented(st, i)
    if not horiz or not vertical:
        return
    size = max(map(segment, horiz))
    bars = [t for t in horiz if segment(t) >= size * 0.45]
    for z, (y, l, r, _) in enumerate(bars):
        for h, u, v, _ in bars[z + 1 :]:
            if h - y < 10 or max(abs(l - u), abs(r - v)) > 5:
                continue
            if not all(
                any(near(x, t) and a <= y + 3 and b >= h - 3 for x, a, b, _ in vertical)
                for t in ((l + u) / 2, (r + v) / 2)
            ):
                continue
            yield [(l + u) / 2, y, (r + v) / 2, h]


def outline(rectangles, ratio, inside_depth, edge, st, i):
    # In source pixels, the same two equal returns must explain the shift along both axes.
    if not 0 < ratio < 1 or inside_depth <= 0:
        return None
    for a in rectangles:
        w = span(a, 0)
        if w < 1:
            continue
        margin = w * (1 - ratio) / 2
        if margin <= 3:
            continue
        for b in rectangles:
            if not all(near(b[j] - a[j], margin if j < 2 else -margin) for j in range(4)):
                continue
            if not near(span(b, 1), inside_depth * span(b, 0), 5):
                continue
            if not any(near(u, b[0]) and near(v, b[2]) for y, u, v, _ in st[0][i]):
                continue
            # Require two observed edges on the return projection separated by its actual measured depth.
            rows = [y for y, u, v, _ in st[1][i] if near(u, b[0]) and near(v, b[2])]
            if not any(near(abs(y - z), span(b, 1), 5) for y, z in combinations(rows, 2)):
                continue
            return dict(outer=a, inner=b, margin_px=margin, depth_mm=edge)


def inward(gray, b, i, target):
    # A label enclosed by a triangular pointer must narrow toward the part, in page coordinates.
    x, y, r, t = b
    w = max(r - x, t - y)
    cx = round(center(b, 0))
    cy = round(center(b, 1))
    if w <= 0:
        return False
    side = round(3 * w)
    box = gray[max(0, cy - side) : cy + side + 1, max(0, cx - side) : cx + side + 1]
    if i:
        box = box.T
    if target < center(b, 1 - i):
        box = box[::-1]
    if min(box.shape) < side * 2:
        return False
    n, ids, stats, _ = cv2.connectedComponentsWithStats((box < 225).astype(np.uint8))
    for j, (l, h, dx, dy, count) in enumerate(stats[1:], 1):
        if not (
            l < side < l + dx
            and h < side < h + dy
            and dx >= w * 1.5
            and dy >= w
            and 0.22 * dx <= dy <= 0.95 * dx
        ):
            continue
        pts = ids[h : h + dy, l : l + dx] == j
        runs = []
        for row in pts:
            z = np.flatnonzero(row)
            if len(z):
                runs.append((z[-1] - z[0] + 1) / dx)
        if len(runs) < 0.75 * dy:
            continue
        part = max(1, len(runs) // 4)
        if np.median(runs[:part]) > 0.65 and np.median(runs[-part:]) < 0.4:
            return True
    return False


def opposed(gray, st, i, la, lb, profiles):
    p, q = sorted((la, lb), key=lambda t: center(t, 1 - i))
    start, end = center(p, 1 - i), center(q, 1 - i)
    if not near(center(p, i), center(q, i), max(span(p, i), span(q, i))):
        return None
    if not (inward(gray, p, i, end) and inward(gray, q, i, start)):
        return None
    spans = []
    for b in rects(st, i):
        if not (start < b[1] < b[3] < end and b[0] < center(p, i) < b[2]):
            continue
        if span(b, 1) < 0.08 * (end - start):
            continue
        # Both participating elevations must physically span the indicated bay.
        if all(
            any(near(segment(v), span(b, 0), max(6, span(b, 0) * 0.012)) for v in view[i])
            for view in profiles
        ):
            spans.append(b)
    # Multiple nested edges are fine. Two disjoint footprints in the same direction are ambiguous.
    if not spans or any(a[3] + 4 < b[1] or b[3] + 4 < a[1] for a, b in combinations(spans, 2)):
        return None
    return dict(labels=[list(p), list(q)], footprint=max(spans, key=lambda x: span(x, 1)))


def incline(st, i):
    # Locate the outer edges of an end profile against a common baseline.
    horizontal, vertical = oriented(st, i)
    if not horizontal:
        return []
    long = max(map(segment, horizontal))
    result = []
    for y, l, r, _ in horizontal:
        if r - l < 0.55 * long:
            continue
        for sign in (-1, 1):

            def end(x):
                matches = [
                    (a if sign == -1 else b)
                    for t, a, b, _ in vertical
                    if near(t, x, 4) and near((b if sign == -1 else a), y)
                ]
                return max(matches, key=lambda v: abs(v - y)) if matches else None

            left, right = end(l), end(r)
            if left is None or right is None:
                continue
            if abs(left - right) < 6 or min(abs(y - left), abs(y - right)) < 2 * abs(left - right):
                continue
            result.append([l, r, y, left, right])
    return result


def meeting(a, b, st, i):
    # The two ends touching the intervening space must have the same height.
    if center(a, i) > center(b, i):
        return meeting(b, a, st[::-1], i)
    for x, y in product(incline(st[0], i), incline(st[1], i)):
        if not near(x[2], y[2]) or not near(x[4], y[3]) or not near(x[3], y[4]):
            continue
        return dict(left=x, right=y, sign=1 if x[4] > x[3] else -1)


def slanted(gray, box, i, lo, hi):
    # Marker row anchored to the measured span. Do not fit a shift, scale or a nearest template.
    x, y, r, t = box
    image = gray[y:t, x:r]
    if i:
        image = image.T.copy()
    if min(image.shape) < 15:
        return []
    lines = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(image)[0]
    if lines is None:
        return []
    L = hi - lo
    rows = []
    for a, b, c, d in lines.reshape(-1, 4).tolist():
        if c < a:
            a, b, c, d = c, d, a, b
        a += box[i]
        c += box[i]
        if not (
            lo <= a < c <= hi
            and 0.025 * L <= c - a <= 0.14 * L
            and 0.55 * (c - a) <= abs(d - b) <= 2.2 * (c - a)
        ):
            continue
        z = (b + d) / 2
        sgn = np.sign(d - b)
        for height, side, arr in rows:
            if abs(height - z) < 0.036 * L and sgn == side:
                arr.append((a, c))
                break
        else:
            rows.append((z, sgn, [(a, c)]))
    result = []
    for y, d, arr in rows:
        for j in (0, 1):
            centers = cluster((p[j] for p in arr), 0.012 * L)
            if 4 <= len(centers) <= 16 and max(centers) - min(centers) > 0.36 * L:
                result.append(dict(row=y + box[1 - i], side=j, centers=centers))
    return result


def landmarks(seq1, seq2, L):
    hits = []
    for a, b in product(seq1, seq2):
        # For a translated row the other end of each diagonal may appear to align by accident.
        # Check homologous endpoints before accepting any cross-end correspondence.
        if a["side"] != b["side"]:

            def offset(x, y):
                if x["side"] != y["side"] or len(x["centers"]) != len(y["centers"]):
                    return False
                d = np.subtract(x["centers"], y["centers"])
                return np.ptp(d) < 0.006 * L and np.min(abs(d)) > 0.006 * L

            if any(
                offset(x, y) for x in seq1 if x["row"] == a["row"] for y in seq2 if y["row"] == b["row"]
            ):
                continue
        short, long = sorted([a["centers"], b["centers"]], key=len)
        pair = []
        for z in short:
            t = min(long, key=lambda v: abs(v - z))
            if abs(t - z) < 0.006 * L and t not in [v for u, v in pair]:
                pair.append((z, t))
        if len(pair) < 4 or len(pair) < 0.55 * len(short):
            continue
        positions = [z for z, t in pair]
        gaps = np.diff(positions)
        if (
            positions[-1] - positions[0] < 0.4 * L
            or min(gaps) < 0.04 * L
            or max(gaps) - min(gaps) < 0.06 * L
        ):
            continue
        hits.append(dict(row_a=a["row"], row_b=b["row"], contacts=pair))
    return max(hits, key=lambda h: len(h["contacts"]), default=None)


class Source:
    def __init__(self, doc, groups, readings):
        self._regions = {}
        self.doc = doc
        self.g = groups
        self.ocr = {t["fact_id"]: t for t in readings}

    def gray(self, u):
        return self.doc.gray(self.g[u]["p"])

    def box(self, u):
        return self.g[u]["box"]

    def stroke(self, u):
        if u not in self._regions:
            self._regions[u] = region(self.doc, self.g[u]["p"], tuple(self.box(u)))
        return self._regions[u]

    def marks(self, u, refs, label):
        return [
            valid(t["bbox"])
            for x in set(refs)
            if (t := self.ocr.get(x))
            and t["page_number"] == self.g[u]["p"]
            and numbered(t["text"]) == label
            and valid(t.get("bbox"))
        ]


def region(doc, p, box):
    # Use the page context to see edge strokes, without extending ownership into a neighbouring island.
    g = doc.gray(p)
    x, y, r, t = box
    pad = 6
    q = [max(0, x - pad), max(0, y - pad), min(g.shape[1], r + pad), min(g.shape[0], t + pad)]
    pixels = linework(g[q[1] : q[3], q[0] : q[2]], q)
    return select(q, pixels)


def extra_ink(view, u, i, lo, hi):
    # Read only a context continuation of a partly clipped stroke. A separate nearby line does not count.
    a = view.box(u)
    st = view.stroke(u)
    direct = [s for s in st[i] if near(s[1], lo) and near(s[2], hi)]
    if direct:
        return st
    for y, l, r, z in st[i]:
        if r - l < 0.9 * (hi - lo) or l < lo - 4 or r > hi + 4:
            continue
        if not (
            (near(l, lo) and r >= a[i + 2] - 1 and hi > r) or (near(r, hi) and l <= a[i] + 1 and lo < l)
        ):
            continue
        im = view.gray(u)
        if i:
            im = im.T
        roi = im[round(y) - 2 : round(y) + 3, round(lo) + 2 : round(hi) - 2]
        if roi.size and np.all(np.min(roi, axis=0) < 226):
            out = [list(s) for s in st]
            out[i].append([y, lo, hi, "page"])
            return out
    return st


def framed(view, first, second, w, i, length, outer, depth):
    _a, _b = view.box(first), view.box(second)
    if not all(band(view.g[v], view.g[w]) == i for v in (first, second)):
        return None
    if any(barrier(view.g[v], view.g[w], view.rules) for v in (first, second)):
        return None
    shapes = list(rects(view.stroke(w), i))
    if not shapes:
        return None
    # Use a projection independent from the plan to locate the bounds of the long strip.
    other = view.stroke(second)
    for x in shapes:
        if not any(near(x[0], l) and near(x[2], r) for y, l, r, _ in other[i]):
            continue
        strokes = extra_ink(view, first, i, x[0], x[2])
        found = outline(
            shapes, float(length / outer), float(depth / length), str(depth), [strokes, other], i
        )
        if found:
            return dict(found, page_continuation=any(t[-1] == "page" for t in strokes[i]))


def observed_envelope(view, u, v, rows, external, refs, owners):
    if not view:
        return None
    i = band(view.g[u], view.g[v])
    if i is None:
        return None
    for w in sorted(owners[u] & owners[v], key=lambda t: tuple(view.box(t))):
        if refs[w, u] == refs[w, v]:
            continue

        def marks(a):
            p = edge(w, a)
            claims = rows[p]["docs"] if p in rows else external.get(p, [])
            ids = [sid for x in claims if x["source"] == w and x["target"] == a for sid in x["refs"]]
            return view.marks(w, ids, refs[w, a])

        for a, b in product(marks(u), marks(v)):
            z = opposed(view.gray(w), view.stroke(w), 1 - i, a, b, [view.stroke(u), view.stroke(v)])
            if z:
                return dict(z, w=w)


def span_landmarks(view, u, v, x, ms):
    if not view:
        return None
    i = band(view.g[u], view.g[v])
    if i is None:
        return None
    # A repeated drawing has no second projection. Require separately measured transverse extents.
    transverse = [profile(ms.get(t, ()), True).get(1 - i) for t in (u, v)]
    if not all(transverse) or transverse[0] == transverse[1]:
        return None
    matches = []
    for e in x["dims"]:
        if e["why"] != "registered":
            continue
        # Physical intervals were already registered. Require a different, visible feature sequence within them.
        spans = []
        for t in (u, v):
            ids = set(chain(*e["ids"]))
            spans.extend(z for q in ms.get(t, []) if q["id"] in ids for z in q["vec"] if z[0] == i)
        if not spans:
            continue
        lo = min(s[1] for s in spans)
        hi = max(s[2] for s in spans)
        if hi - lo < 0.32 * min(span(view.box(t), i) for t in (u, v)):
            continue
        a, b = [slanted(view.gray(t), view.box(t), i, lo, hi) for t in (u, v)]
        z = landmarks(a, b, hi - lo)
        if z:
            matches.append(dict(z, span=[lo, hi], transverse=list(map(str, transverse))))
    return max(matches, key=lambda x: len(x["contacts"]), default=None)


def extra_candidates(view, tech, rows, tri, gs, measurements, native, old, ref, targets, second):
    if not view:
        return {}, {}
    multi = {u for u, d in old["islands"].items() if d["task"] == "source ownership"}
    parts0 = parts(tech, second["links"])
    prof = {u: profile(measurements.get(u, []), native) for u in tech}
    additions = {}
    ambiguous = {}
    for (u, v), x in rows.items():
        if (
            x["scope"] != "q"
            or x["partition"]
            or not {u, v} <= tech
            or {u, v} & multi
            or signal(x) != "M"
            or parts0[u] == parts0[v]
        ):
            continue
        i = band(gs[u], gs[v])
        if i is None:
            continue
        common = common_faces(x["dims"])
        for a, b in ((u, v), (v, u)):
            if not prof[a].get(i) or not prof[b].get(i) or not prof[b].get(1 - i):
                continue
            outer = prof[a][i]
            length = prof[b][i]
            depth = prof[b][1 - i]
            if outer <= length or length not in common:
                continue
            sizes = {size(m) for m in measurements.get(a, ()) if m.get("s")}
            if (outer - length) / 2 not in sizes:
                continue
            candidates = []
            for w in multi:
                if w in (u, v) or gs[w]["p"] != gs[a]["p"]:
                    continue
                # Only an already scoped drawing can witness the other side. No new pair is issued.
                registered = targets.get(w, set()) & parts0[b]
                if len(registered) < 2 or len(parts0[b]) < 2:
                    continue
                if not any(
                    t.get("raw") and str(t["raw"]).strip() in view.tokens.get(w, set())
                    for t in measurements[a]
                    if size(t) == outer
                ):
                    continue
                z = framed(view, a, b, w, i, length, outer, depth)
                if z:
                    candidates.append(dict(z, w=w, projection=[a, b]))
            if len(candidates) == 1:
                additions[u, v] = dict(reason="localized inner and outer frame", data=candidates[0])
            elif len(candidates) > 1:
                ambiguous[u, v] = "competing frames"
    # An end pair is independently addressed at two different stops. A common plan is never itself an identity edge.
    held = defaultdict(list)
    for u, v in second["held"]:
        p = edge(u, v)
        x = rows[p]
        i = band(gs[u], gs[v])
        if i is None or x["partition"] or len(common_faces(x["dims"])) < 2 or not pattern(x["dims"]):
            continue
        z = meeting(gs[u]["box"], gs[v]["box"], [view.stroke(u), view.stroke(v)], 1 - i)
        if z:
            held[frozenset((parts0[u], parts0[v]))].append((p, z))
    for comps, obs in held.items():
        if len(comps) != 2:
            continue
        for (p, z), (q, h) in combinations(obs, 2):
            if not set(p).isdisjoint(q) or z["sign"] == h["sign"]:
                continue
            if common_faces(rows[p]["dims"]) != common_faces(rows[q]["dims"]):
                continue
            if not any(
                (set(p) <= tt or set(q) <= tt)
                and any(ref[w, a] != ref[w, b] for a, b in (p, q) if {a, b} <= tt)
                for w, tt in targets.items()
            ):
                continue
            for e, data in ((p, z), (q, h)):
                additions[e] = dict(reason="paired opposed end contacts", data=data)
    return additions, ambiguous


def refine(args, view, second):
    tech, rows, tri, outside, gs, ms, ocr, native, old = args
    ref = directions(rows, outside, tech)
    targets, owners = scope_index(ref)
    approved = set(map(tuple, second["links"]))
    questions = {}
    proof = {}
    for u, v, why in second["accepted"]:
        key = edge(u, v)
        if "shared envelope and scoped opposed views" in why:
            z = observed_envelope(view, u, v, rows, outside, ref, owners)
        elif "contiguous registered intervals" in why:
            z = span_landmarks(view, u, v, rows[key], ms)
        else:
            continue
        if not z:
            approved.discard(key)
            questions[key] = (
                "Which part or identified footprint independently links these two drawings, rather than two copies?"
            )
        else:
            proof[key] = dict(
                reason="bounded callouts" if "footprint" in z else "aligned physical features", data=z
            )
    holding = dict(second, links=sorted(approved))
    extras, conflicts = extra_candidates(view, tech, rows, tri, gs, ms, native, old, ref, targets, holding)
    aggregate = parts(tech, approved)
    # A component must not admit competing owners, even via different endpoints.
    choices = defaultdict(set)
    for a, b in extras:
        choices[aggregate[a]].add(aggregate[b])
        choices[aggregate[b]].add(aggregate[a])
    for (a, b), info in extras.items():
        ca, cb = aggregate[a], aggregate[b]
        if max(len(choices[ca]), len(choices[cb])) > 1 or any(
            rows.get(edge(i, j), {}).get("partition") for i in ca for j in cb
        ):
            conflicts[a, b] = "competing occurrence or drawing scope"
        elif (a, b) not in questions:
            approved.add((a, b))
            proof[a, b] = info
    for p, z in conflicts.items():
        questions.setdefault(p, z)
    return dict(
        links=sorted(approved),
        review=[(u, v, msg) for (u, v), msg in sorted(questions.items())],
        localization=[(u, v, t) for (u, v), t in sorted(proof.items())],
        corroboration=[t for t in second.get("corroboration", ()) if t[:2] in approved],
        sources=second["sources"],
        common_layout=second["common_layout"],
    )


def opposed_profiles(view, a, b):
    if view is None:
        return False
    i = band(view.g[a], view.g[b])
    if i is None:
        return False
    # The same projected span must reverse its two distinct measured ends.
    for w, z in product(incline(view.stroke(a), i), incline(view.stroke(b), i)):
        if not (near(w[0], z[0]) and near(w[1], z[1])):
            continue
        if (
            near(w[2] - w[3], z[2] - z[4])
            and near(w[2] - w[4], z[2] - z[3])
            and (w[4] - w[3]) * (z[4] - z[3]) < 0
        ):
            return True
    return False


def assemble_guarded(args, view, second=None):
    tech, rows, tri, ext, gs, ms, ocr, native, old = args
    deferred = set()
    ties = set()
    for a, b in old["links"]:
        p = edge(a, b)
        if p not in rows:
            continue  # Some fixtures stipulate an existing external group.
        r = rows[p]
        if signal(r) not in ("M", "MV"):
            continue
        u = profile(ms.get(a, ()), native)
        v = profile(ms.get(b, ()), native)
        if not u or u != v:
            continue
        if opposed_profiles(view, a, b):
            ties.add(p)
        else:
            deferred.add(p)
    if deferred:
        # Remove likeness as a seed AND as a vote for a further expansion. Keep the work list,
        # the original readings and the opportunity to prove a scoped connection.
        restricted = {p: dict(r, dims=[], visual=False) if p in deferred else r for p, r in rows.items()}
        roles = {u: t.get("role") for u, t in old["islands"].items()}
        origin = multiview(tech, roles, restricted, tri, ext)
        args = (*args[:-1], origin)
        second = proposal(*args)
    elif second is None:
        second = proposal(*args)
    result = refine(args, view, second)
    groups = parts(tech, result["links"])
    asked = {(a, b) for a, b, t in result["review"]}
    for a, b in sorted(deferred - asked):
        if b not in groups[a]:
            result["review"].append(
                (
                    a,
                    b,
                    "Which source establishes a common occurrence for two identical measurement profiles?",
                )
            )
    result.update(held_before_group=sorted(deferred), opposed_profiles=sorted(ties))
    return result
