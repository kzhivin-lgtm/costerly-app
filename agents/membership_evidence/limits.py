"""Confirm dimension boundaries against local pixel observations."""

from collections import defaultdict
from decimal import Decimal as D
from itertools import accumulate

import cv2
import numpy as np

from .measurements import (
    band,
    center,
    independent,
    options,
    record,
    unique,
    unit,
)
from .registration import (
    axis,
    bounds,
    distance,
    full,
    intervals,
    precision,
    width,
)


def chunks(mask):
    x = np.flatnonzero(mask)
    return np.split(x, 1 + np.flatnonzero(np.diff(x) > 1)) if len(x) else []


def measure(frame, box, axis):
    f = frame.T if axis else frame
    u = max(6, min(box[2] - box[0], box[3] - box[1]))
    x, y = round(center(box, axis)), round(center(box, 1 - axis))
    size = round(u * 1.65)
    d = max(3, round(u * 0.25))
    radius = max(2, round(u * 0.18))
    low = max(d + 2, y - size)
    high = min(f.shape[0] - d - 2, y + size + 1)
    if low >= high or x < u or x + u >= f.shape[1]:
        return []
    local = f[low - d : high + d, x - u : x + u + 1].astype("int16")
    delta = np.median(local, axis=0) - local[d:-d]
    cov = np.maximum((delta > 14).mean(axis=1), (delta < -14).mean(axis=1))
    out = []
    for g in chunks(cov >= 0.75):
        if len(g) > d:
            continue
        # Prefer the centre of a thin continuous ruler over the adjacent filled area.
        t = low + int(g[np.argmax(np.abs(np.median(delta[g], axis=1)))])
        if abs(y - t) < 0.22 * u:
            continue
        # Local background subtraction stops a dimension extension at a dark wall.
        strip = f[t - d - 1 : t + d + 2, :].astype("int16")
        bg = np.median(strip, axis=0)
        polarity = 1 if np.median(delta[t - low]) > 0 else -1
        ink = (bg - strip[d + 1]) * polarity > 14
        # Close only narrow interruptions at crossing marks.
        indices = np.flatnonzero(ink)
        if len(indices) < u:
            continue
        start = indices[1:][np.diff(indices) > d + 1]
        end = indices[:-1][np.diff(indices) > d + 1]
        l = int(max([indices[0], *start[start <= x]]))
        h = int(min([indices[-1], *end[end >= x]]))
        if not l < x < h or min(x - l, h - x) < u * 0.5 or h - l < u:
            continue
        if ink[l : h + 1].mean() < 0.8:
            continue
        # Look across each side of the line for transverse contrast. A diagonal,
        # circle, dot or arrow can cross at different columns above and below.
        start = max(0, l - d)
        end = min(f.shape[1], h + d + 1)

        def lateral(rows):
            a = rows[:, start:end]
            baseline = np.median(a, axis=1, keepdims=True)
            return np.flatnonzero((np.abs(a - baseline) > 14).any(axis=0)) + start

        up = lateral(strip[d + 1 - radius : d + 1])
        down = lateral(strip[d + 2 : d + 2 + radius])

        # Keep only local marks, not extended walls or filled bands.
        def runs(cols):
            groups = np.split(cols, 1 + np.flatnonzero(np.diff(cols) > 1)) if len(cols) else []
            return [[int(g[0]), int(g[-1])] for g in groups if len(g) <= u]

        out.append(dict(axis=axis, l=l, h=h, t=t, up=runs(up), down=runs(down), res=d))
    return out


def candidates(page, boxes):
    """Find sparse straight lines that cross a reading's midpoint close to the label."""
    out = defaultdict(list)
    for a in (0, 1):
        pix = page.T if a else page
        h, w = pix.shape
        # Both morphology kernels work along a single row. Only a row
        # through a label's search band can supply a ruler. Keep the original
        # image for the transverse checks outside those bands.
        bands = []
        requested = np.zeros(h, dtype=bool)
        for b in boxes:
            x, y = (b[a] + b[a + 2]) // 2, (b[1 - a] + b[3 - a]) // 2
            unit = max(6, min(b[2] - b[0], b[3] - b[1]))
            if 0 <= x < w and 0 <= y < h:
                low, high = max(0, y - 3 * unit), min(h, y + 3 * unit + 1)
                requested[low:high] = True
                bands.append((b, x, low, high, unit))
        if not bands:
            continue
        indices = np.flatnonzero(requested)
        offsets = np.zeros(h, dtype=np.intp)
        offsets[indices] = np.arange(len(indices))
        ink = (pix[indices] < 241).astype("uint8")
        mask = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((1, 3), np.uint8))
        long = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1, 23), np.uint8))
        for b, x, low, high, unit in bands:
            first = offsets[low]
            hits = low + np.flatnonzero(long[first : first + high - low, x])
            for rows in np.split(hits, 1 + np.flatnonzero(np.diff(hits) > 1)):
                if not len(rows) or len(rows) > max(5, unit // 5):
                    continue
                t = int(rows[len(rows) // 2])
                if t < 5 or t >= h - 5:
                    continue
                left = np.flatnonzero(long[offsets[t], :x] == 0)
                right = np.flatnonzero(long[offsets[t], x:] == 0)
                l = int(left[-1] + 1) if len(left) else 0
                r = int(right[0] + x - 1) if len(right) else w - 1
                if min(x - l, r - x) < unit * 0.25 or r - l < unit * 0.85:
                    continue
                m = max(3, min(8, unit // 5))
                if t < m or t + m >= h:
                    continue
                if min((pix[j, l : r + 1] < 241).mean() for j in (t - m, t + m)) > 0.45:
                    continue
                out[b].append([a, l, r, t])
    return out


def confirms(line, x):
    # A printed termination suffices. An interior stop needs local transverse ink on both sides.
    d = line["res"]
    if min(abs(x - line[k]) for k in ("l", "h")) <= d:
        return "end"
    if all(any(a - d <= x <= b + d for a, b in line[side]) for side in ("up", "down")):
        return "mark"
    return None


def lines(book, r, u, o, a):
    if not o.get("b") or o.get("m") and o["m"][0] != a:
        return []
    return book.get(r, u, o, a)


def support(row, lo, hi):
    d = row["res"]
    if lo < row["l"] - d or hi > row["h"] + d or hi - lo <= 2 * d:
        return
    proof = [confirms(row, x) for x in (lo, hi)]
    if all(proof):
        return dict(line=[row["axis"], row["l"], row["h"], row["t"]], stops=proof, limits=[lo, hi])


def complete(book, r, u, o, a, seq):
    out = []
    cx = center(o["b"], a)
    cy = center(o["b"], 1 - a)
    size = unit(o)
    for m in lines(book, r, u, o, a):
        lo, hi = m["l"], m["h"]
        if abs(0.5 * (lo + hi) - cx) > 0.6 * size:
            continue
        if hi - lo < o["b"][a + 2] - o["b"][a]:
            continue
        # Do not reinterpret a multiple-label row as one standalone interval.
        if any(
            z["slot"] != o["slot"]
            and z.get("b")
            and lo < center(z["b"], a) < hi
            and abs(center(z["b"], 1 - a) - cy) < min(unit(z), size) * 0.5
            for z in seq
        ):
            continue
        if o["m"] and o["m"][-1] == "vector" and distance(bounds(o), (lo, hi)) > precision(o):
            continue
        checked = support(m, lo, hi)
        if checked:
            out.append(checked)
    return out


def aligned(book, r, u, v, left, right, i):
    for _, l, q in options(left, right):
        if not l.get("b") or not q.get("b") or l["m"] and q["m"] or not independent(l, q):
            continue
        tol = precision(l, q)
        if abs(center(l["b"], i) - center(q["b"], i)) > tol:
            continue
        if any(o["m"] and axis(o) != i for o in [l, q]):
            continue
        A = complete(book, r, u, l, i, left)
        B = complete(book, r, v, q, i, right)
        good = [(x, y) for x in A for y in B if distance(x["limits"], y["limits"]) <= tol]
        if not good:
            continue
        # Parallel lines with the same ends describe the same interval. Distinct extents compete.
        if any(distance(g[j]["limits"], good[0][j]["limits"]) > tol for g in good for j in (0, 1)):
            continue

        def local(pair):
            return sum(
                abs(abs(c["line"][3] - center(o["b"], 1 - i)) / unit(o) - 0.65)
                for c, o in zip(pair, (l, q))
            )

        a, b = min(good, key=local)
        yield dict(record(l, q, "raster registration"), pixel_limits=[a, b])


def chain_hit(s, o, direction, why, info):
    h = dict(
        z=[s["z"], o["z"]],
        ids=[s["ids"], [o["id"]]],
        s=[s["s"], o["s"]],
        parts=s["parts"],
        source=direction,
        hull=s["hull"],
        hull_s=s["hull_s"],
        why=why,
        checks=info,
    )
    if direction:
        h["ids"].reverse()
        h["s"].reverse()
        h["z"].reverse()
    return h


def insets(book, r, e, u, v, left, right, direction, ax, pr, chains):
    force, turn = [m.get((u, v)) for m in pr]
    for c in chains:
        if any(D(c["z"]) in map(D, h["z"]) for h in e["specific"]):
            continue
        targets = [
            o
            for o in right
            if D(o["z"]) == D(c["z"]) and o["b"] and not (o["m"] and o["m"][-1] == "vector")
        ]
        if not targets:
            continue
        for s in intervals(c, left):
            i = s["axis"]
            for o in targets:
                if not independent(s, o) or set(s["hull_s"]).intersection(o["s"]):
                    continue
                j = axis(o) if o["m"] else i
                if force and force != (i, j):
                    continue
                w = s["hi"] - s["lo"]
                mid = center(o["b"], j)
                direct = i == j == ax
                if direct:
                    lo, hi = s["lo"], s["hi"]
                elif (i, j) in (force, turn):
                    # The outer span must already be linked to this exact view on the mapped axis.
                    outer = s["origin"]
                    peerids = {
                        p
                        for h in e["specific"]
                        if outer["id"] in h["ids"][direction]
                        for p in h["ids"][1 - direction]
                    }
                    peers = [p for p in right if p["id"] in peerids and p["m"] and axis(p) == j and full(p)]
                    if len(peers) != 1:
                        continue
                    peer = peers[0]
                    if abs(width(outer) - width(peer)) > precision(outer, peer):
                        continue
                    lo, hi = mid - w * 0.5, mid + w * 0.5
                    if lo < bounds(peer)[0] - precision(o) or hi > bounds(peer)[1] + precision(o):
                        continue
                    rel = (s["hi"] + s["lo"] - sum(bounds(outer))) / 2
                    if abs(abs(mid - sum(bounds(peer)) / 2) - abs(rel)) > precision(o, outer):
                        continue
                else:
                    continue
                if abs(mid - (lo + hi) / 2) > precision(o):
                    continue
                candidates = [t for line in lines(book, r, v, o, j) if (t := support(line, lo, hi))]
                if not candidates:
                    continue
                witness = min(candidates, key=lambda p: abs(center(o["b"], 1 - j) - p["line"][3]))
                yield chain_hit(
                    s,
                    o,
                    direction,
                    "raster inset",
                    dict(source_limits=[i, s["lo"], s["hi"]], target=witness, registered=direct),
                )


def edge_sequences(seq, i):
    # One complete labelled partition only. A contiguous prefix or suffix may be a total in another view.
    rows = defaultdict(list)
    for o in seq:
        if o["m"] and axis(o) == i:
            rows[round(o["m"][3])].append(o)
    for whole in seq:
        if not whole["m"] or axis(whole) != i or not full(whole) or D(whole["z"]) <= 0:
            continue
        start, end = bounds(whole)
        size = unit(whole)
        for y, items in rows.items():
            gap = abs(y - whole["m"][3])
            if not 0.75 * size <= gap <= 8 * size:
                continue
            cells = sorted(
                [o for o in items if start <= center(o["b"], i) <= end], key=lambda o: center(o["b"], i)
            )
            if len(cells) < 3 or not unique([whole, *cells]):
                continue
            sums = list(accumulate([D(o["z"]) for o in cells], initial=D(0)))
            if sums[-1] != D(whole["z"]) or any(a >= b for a, b in zip(sums, sums[1:])):
                continue
            ticks = [start + (end - start) * float(s / sums[-1]) for s in sums]
            if any(
                abs(center(o["b"], i) - (l + h) / 2) > 0.6 * unit(o)
                for l, h, o in zip(ticks, ticks[1:], cells)
            ):
                continue
            if any(
                o["m"][-1] == "vector" and distance(bounds(o), [l, h]) > precision(o)
                for l, h, o in zip(ticks, ticks[1:], cells)
            ):
                continue
            for length in range(2, len(cells)):
                for l, h in [(0, length), (len(cells) - length, len(cells))]:
                    yield str(sums[h] - sums[l]), ticks, l, h, cells, whole, y


def edges(book, r, e, u, v, left, right, direction, i, patterns):
    for z, ticks, l, h, cells, whole, y in patterns:
        if any(D(z) in map(D, p["z"]) for p in e["specific"]):
            continue
        parts = cells[l:h]
        rest = [whole, *cells[:l], *cells[h:]]
        lo, hi = ticks[l], ticks[h]
        for o in right:
            if D(o["z"]) != D(z) or not o.get("b") or not unique([o, whole, *cells]):
                continue
            if abs(center(o["b"], i) - (lo + hi) / 2) > precision(o):
                continue
            targets = [
                t
                for t in complete(book, r, v, o, i, right)
                if distance([lo, hi], t["limits"]) <= precision(o, whole)
            ]
            if not targets:
                continue
            full_proof = [
                p
                for p in complete(book, r, u, whole, i, left)
                if distance(p["limits"], [ticks[0], ticks[-1]]) <= precision(whole)
            ]
            if not full_proof:
                continue
            proof = []
            for index, c in enumerate(cells):
                obs = [
                    s
                    for m in lines(book, r, u, c, i)
                    if abs(m["t"] - y) <= precision(c)
                    if (s := support(m, ticks[index], ticks[index + 1]))
                ]
                if not obs:
                    break
                proof.append(obs[0])
            if len(proof) != len(cells):
                continue
            row = dict(
                z=z,
                ids=[c["id"] for c in parts],
                s=sum([c["s"] for c in parts], []),
                parts=[c["z"] for c in parts],
                hull=[c["id"] for c in rest],
                hull_s=sum([c["s"] for c in rest], []),
            )
            yield chain_hit(
                row,
                o,
                direction,
                "raster edge",
                dict(
                    source_limits=[i, lo, hi],
                    target=targets[0],
                    total=full_proof[0],
                    ticks=ticks,
                    cells=proof,
                ),
            )


def propose(r, prior, book, inv, pr, chains):
    q = inv["q"]
    patterns = {}
    out = {}
    for e in prior:
        a, b = e["a"], e["b"]
        if e["scope"] != "q" or not q.get(a) or not q.get(b):
            continue
        i = band(r["groups"][a], r["groups"][b])
        force = pr[0].get((a, b))
        allow = i is not None and (not force or force == (i, i))
        hits = list(aligned(book, r, a, b, q[a], q[b], i)) if allow else []
        for pos, (u, v) in enumerate([(a, b), (b, a)]):
            hits.extend(insets(book, r, e, u, v, q[u], q[v], pos, i, pr, chains[u]))
            if allow:
                if (u, i) not in patterns:
                    patterns[u, i] = list(edge_sequences(q[u], i))
                hits.extend(edges(book, r, e, u, v, q[u], q[v], pos, i, patterns[u, i]))
        if hits:
            out[a, b] = hits
    return out


def anchors(h):
    if "parts" in h:
        i = h["source"]
        lo, hi = h["checks"]["source_limits"][1:]
        bounds1 = [lo, hi]
        bounds2 = h["checks"]["target"]["limits"]
        return [bounds2, bounds1] if i else [bounds1, bounds2]
    return [p["limits"] for p in h["pixel_limits"]]


def select(e, extra):
    """One witness per unambiguous physical interval. A subchain never adds a second vote for the same span."""
    by_value = defaultdict(list)
    for h in extra:
        if h["ids"][0] == h["ids"][1] or set(h["s"][0]) & set(h["s"][1]):
            continue
        if set(sum(h["s"], [])) & set(h.get("hull_s", [])):
            continue
        if any(h["ids"] == old["ids"] for old in e["specific"]):
            continue
        if "parts" in h and sum(map(D, h["parts"])) != D(h["z"][0]):
            continue
        by_value[tuple(map(D, h["z"]))].append(h)
    out = []
    for key, group in sorted(by_value.items()):
        if len(group) > 1:
            # Distinct measured occurrences or distinct boundaries compete. Never pick one arbitrarily.
            if not all(t["why"] == "raster edge" for t in group):
                continue
            i = group[0]["source"]
            if any(h["source"] != i or h["ids"][1 - i] != group[0]["ids"][1 - i] for h in group):
                continue
            if any(
                distance(anchors(group[0])[side], anchors(t)[side]) > 2 for t in group for side in (0, 1)
            ):
                continue
        # Prefer the simplest complete row. Retain alternative decompositions in the test trace.
        size = min(len(t.get("parts", [])) for t in group)
        choices = [t for t in group if len(t.get("parts", [])) == size]
        if len(choices) != 1:
            continue
        chosen = choices[0]
        used = {s for t in e["specific"] for side in t["s"] for s in side}
        shared = sorted(used.intersection(sum(chosen["s"], [])))
        out.append(dict(chosen, reused_source_refs=shared, support_only=bool(shared)))
    return out
