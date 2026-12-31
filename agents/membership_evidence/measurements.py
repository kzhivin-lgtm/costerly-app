"""Locate dimension lines and decompose independent contiguous chains."""

from collections import defaultdict
from decimal import Decimal as D
from itertools import combinations


def center(b, a):
    return (b[a] + b[a + 2]) * 0.5


def span(b, a):
    return b[a + 2] - b[a]


def unit(o):
    return max(6, min(span(o["b"], 0), span(o["b"], 1)))


def options(ll, rr):
    for l in ll:
        x = D(l["z"])
        for r in rr:
            y = D(r["z"])
            if x > 0 and y > 0 and abs(x - y) <= max(x, y) * D(".02"):
                yield (abs(x - y), l["id"], r["id"]), l, r


def independent(a, b):
    return not set(a["s"]).intersection(b["s"])


def record(l, r, reason):
    return dict(z=[l["z"], r["z"]], ids=[[l["id"]], [r["id"]]], s=[l["s"], r["s"]], why=reason)


def reserve(edges):
    used = [set(), set()]
    out = []
    for _, l, r, why in sorted(edges, key=lambda p: p[0]):
        if any(o["slot"] in used[i] or o["id"] in used[i] for i, o in enumerate((l, r))):
            continue
        for i, o in enumerate((l, r)):
            used[i].update((o["slot"], o["id"]))
        out.append(record(l, r, why))
    return out


def issued_chain(ls, rs, chain, a):
    if not chain:
        return []
    total = chain["total_mm"]
    sources = set(chain["source_fact_ids"])
    ids = []
    ss = []
    for l in (ls, rs):
        seq = [o for o in l if sources.intersection(o["s"])]
        ids.append(sorted(set(o["id"] for o in seq)))
        ss.append(sorted(sources.intersection(s for o in seq for s in o["s"])))
    if not all(ss) or set(ss[0]).intersection(ss[1]) or set.union(*map(set, ss)) != sources:
        return []
    return [
        dict(
            z=[total, total],
            ids=ids,
            s=ss,
            why="7.5 chain",
            parts=chain["values_mm"],
            source=int(chain["chain_view"] != a),
        )
    ]


def locate(o, strokes, vectors):
    # The mark and its text must both be localized before registering a dimension.
    if not o.get("b"):
        return None
    # The direction belongs to the dimension line, not necessarily the text.
    if vectors and len(o.get("vec", ())) == 1:
        return [*o["vec"][0], "vector"]
    b = o["b"]
    u = unit(o)

    def rank(row):
        a, l, h, t = row
        off = (t - center(b, 1 - a)) / u
        # Prefer an adjacent line over a cross-stroke through the numbers.
        return (abs(abs(off) - 0.65) + (0.55 if abs(off) < 0.22 else 0), -min((h - l) / u, 5), a, l, h, t)

    cand = [
        v
        for v in strokes
        if abs(v[3] - center(b, 1 - v[0])) <= 1.65 * u
        and v[2] - v[1] >= u
        and not (b[1 - v[0]] < v[3] < b[3 - v[0]] and v[2] - v[1] < span(b, 1 - v[0]))
    ]
    if not cand:
        return None
    first = min(cand, key=rank)
    return [*first, "raster"]


def prepare(r, pix, vectors):
    inv = {}
    for sc in ("q", "x"):
        if sc == "x" and r["x"] is r["q"]:
            inv["x"] = inv["q"]
            continue
        inv[sc] = {}
        for uid, rows in r[sc].items():
            readings = []
            pg = pix.get(r["doc"] + str(r["groups"][uid]["p"]), {})
            for o in rows:
                lines = pg.get(",".join(map(str, o["b"])), []) if o.get("b") else []
                m = locate(o, lines, vectors)
                readings.append({**{k: v for k, v in o.items() if k != "vec"}, "m": m, "lines": lines})
            inv[sc][uid] = readings
    return inv


def band(g, h):
    if g["p"] != h["p"]:
        return None
    b, c = g["box"], h["box"]
    overlap = [
        (min(b[i + 2], c[i + 2]) - max(b[i], c[i])) / max(1, min(span(b, i), span(c, i))) for i in (0, 1)
    ]
    if min(overlap) < 0.1 and max(overlap) >= 0.45:
        return int(overlap[1] > overlap[0])
    return None


def mid(o):
    a, l, h, _, kind = o["m"]
    return (l + h) / 2 if kind == "vector" else center(o["b"], a)


def bounds(o):
    a, l, h, t, kind = o["m"]
    if kind == "vector":
        return (l, h)
    # A rail crossing several labels is not an individual span.
    if abs((l + h) / 2 - mid(o)) <= unit(o) * 0.6:
        return (l, h)
    return (mid(o), mid(o))


def label_band(a, b):
    return 1.6 * max(unit(a), unit(b))


def close(a, b):
    if not a.get("m") or not b.get("m") or a["m"][0] != b["m"][0]:
        return False
    if abs(mid(a) - mid(b)) > max(
        label_band(a, b), 0.02 * max(a["m"][2] - a["m"][1], b["m"][2] - b["m"][1])
    ):
        return False
    if all(v["m"][4] == "vector" for v in (a, b)):
        return max(abs(x - y) for x, y in zip(bounds(a), bounds(b))) <= max(
            unit(a), unit(b), 0.02 * (a["m"][2] - a["m"][1])
        )
    return True


def translated(l, r, opts):
    a = l["m"][0]
    if a != r["m"][0]:
        return False
    # Both measurements and a second, well-separated landmark must register after translation.
    for _, u, v in opts:
        if u["slot"] == l["slot"] or v["slot"] == r["slot"] or not independent(u, v):
            continue
        if not u.get("m") or not v.get("m") or u["m"][0] != a or v["m"][0] != a:
            continue
        dl, dr = mid(u) - mid(l), mid(v) - mid(r)
        if min(abs(dl), abs(dr)) < 2 * max(map(unit, (l, r, u, v))):
            continue
        if abs(dl - dr) <= max(0.065 * max(abs(dl), abs(dr)), min(unit(l), unit(r))):
            return True
    return False


def projection(r, inv, vectors):
    """Use validated 7.6 mappings, then the two registered axes of a drawing layout.
    No other predicted edge assigns an island to an item."""
    g = r["groups"]
    maps = {}
    aligned = defaultdict(list)
    if vectors:
        for u, v, i, j in r["strong"]:
            maps[u, v] = (i, j)
            maps[v, u] = (j, i)
    direct = {}
    for e in r["pairs"]:
        if e["scope"] != "q":
            continue
        a, b = e["a"], e["b"]
        axis = band(g[a], g[b])
        if axis is None:
            continue
        for _, l, o in options(inv["q"].get(a, []), inv["q"].get(b, [])):
            if independent(l, o) and close(l, o) and l["m"][0] == axis:
                aligned[a].append((b, axis))
                aligned[b].append((a, axis))
                break
    # The free axes of two perpendicular projections are complementary.
    for v, neighbours in aligned.items():
        for (a, i), (b, j) in combinations(neighbours, 2):
            if i == j or a == b or band(g[a], g[b]) is not None:
                continue
            direct.setdefault((a, b), set()).add((1 - i, 1 - j))
            direct.setdefault((b, a), set()).add((1 - j, 1 - i))
    return maps, {k: next(iter(axes)) for k, axes in direct.items() if len(axes) == 1}


def profile(l, seq):
    """Relative centre of a part inside a measured row or a single full extent."""
    a, left, right, t, kind = l["m"]
    if kind == "vector":
        rail = [
            i["m"]
            for i in seq
            if i.get("m") and i["m"][4] == "vector" and i["m"][0] == a and abs(i["m"][3] - t) < 2
        ]
        if rail:
            left = min(x[1] for x in rail)
            right = max(x[2] for x in rail)
    return (mid(l) - left) / max(1, right - left)


def reason(l, r, opts, ls, rs, force, turn, axis):
    if not independent(l, r) or not l.get("m") or not r.get("m"):
        return
    i, j = l["m"][0], r["m"][0]
    if force and (i, j) != force:
        return
    if i == j and i == axis and close(l, r):
        return "registered"
    if (i, j) == force or (i, j) == turn:
        a, b = profile(l, ls), profile(r, rs)
        if min(abs(a - b), abs(a + b - 1)) <= 0.12:
            return "7.6" if force else "orthogonal"
        return
    if i != j:
        return
    if translated(l, r, opts):
        return "translated"


def checked_chain(e, ls, rs, force, axis):
    chain = e.get("chain")
    if not chain:
        return []
    ax = int(chain["axis"] == "y")
    if (force and force != (ax, ax)) or (not force and axis != ax):
        return []
    m, n = chain["chain_ticks_pdf_points"], chain["total_ticks_pdf_points"]
    width = abs(m[0][ax] - m[-1][ax])
    if width <= 0 or max(abs(x[ax] - y[ax]) for x, y in zip((m[0], m[-1]), n)) > max(2, 0.02 * width):
        return []
    part = [x[ax] for x in m]
    if any(v >= y for v, y in zip(part, part[1:])):
        return []
    if len(part) != len(chain["values_mm"]) + 1:
        return []
    if any(
        abs((y - v) * float(chain["total_mm"]) / width - float(z)) > max(2, float(z) * 0.02)
        for v, y, z in zip(part, part[1:], chain["values_mm"])
    ):
        return []
    return issued_chain(ls, rs, chain, e["a"])


def unique(rows):
    return len({o["slot"] for o in rows}) == len(rows) and len({s for o in rows for s in o["s"]}) == sum(
        len(o["s"]) for o in rows
    )


def partitions(seq):
    # A whole printed extent provides origin and scale independently from the other projection.
    rails = defaultdict(list)
    for o in seq:
        if not o["m"]:
            continue
        a, l, h, t, kind = o["m"]
        rails[a, round(t)].append(o)
    for whole in seq:
        if not whole["m"]:
            continue
        a, l, h, t, kind = whole["m"]
        width = h - l
        extent = D(whole["z"])
        if width <= 0 or abs(center(whole["b"], a) - (l + h) * 0.5) > 0.75 * unit(whole):
            continue
        for (ax, track), rows in rails.items():
            if a != ax or abs(track - t) < unit(whole) * 0.75 or abs(track - t) > unit(whole) * 8:
                continue
            line = [o for o in rows if l <= center(o["b"], a) <= h]
            if len(line) < 3 or not unique([whole, *line]):
                continue
            line.sort(key=lambda o: center(o["b"], a))
            if sum(D(o["z"]) for o in line) != extent:
                continue
            # Check both ends against the surrounding dimensions. Even tiny offsets must
            # have their own observed label. Do not fill residuals with invented numbers.
            gaps = []
            cursor = l
            ok = True
            for o in line:
                _, x, y, _, k = o["m"]
                end = cursor + width * float(D(o["z"]) / extent)
                if abs(center(o["b"], a) - (cursor + end) / 2) > max(3, 0.60 * unit(o)):
                    ok = False
                if k == "vector" and max(abs(cursor - x), abs(end - y)) > max(1.5, 0.01 * (end - cursor)):
                    ok = False
                if k == "raster" and (x > cursor + 3 or y < end - 3):
                    ok = False
                gaps.append((cursor, end))
                cursor = end
            if not ok:
                continue
            inner = line[1:-1]
            if len(inner) < 2:
                continue
            z = sum(D(o["z"]) for o in inner)
            yield dict(
                z=str(z),
                axis=a,
                lo=gaps[1][0],
                hi=gaps[-2][1],
                t=track,
                whole=whole["id"],
                parts=[o["z"] for o in inner],
                ids=[o["id"] for o in inner],
                s=[s for o in inner for s in o["s"]],
                hull=[o["id"] for o in [whole, line[0], line[-1]]],
                hull_s=[s for o in [whole, line[0], line[-1]] for s in o["s"]],
                witnesses=[o["m"][4] for o in line],
            )
