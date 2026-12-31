"""Resolve printed identifiers, projection captions and localized callouts."""

import re
import unicodedata
from collections import defaultdict
from itertools import chain, combinations
from math import dist

import cv2
import numpy as np

from agents.candidate_captions import (
    FRONT,
    LETTER,
    PLAN,
    TOP,
    aligned,
    marked_views,
    projection_links,
)
from agents.detection_cross_sheet import printed_item_marks
from agents.detection_item_review import inherited_captions
from agents.detection_page_fusion import center, rectangle, valid
from agents.detection_projections import near
from agents.projection_markers import enclosures

KEY = re.compile(
    r"(?<!\w)(?:finish\w*|mat[eé]ri\w*|legend\w*|colou?r\w*|key|графа|код|цвет\w*|материал\w*|отделк\w*|легенд\w*|מקרא|גמר|צבע|חומר\w*)(?!\w)",
    re.I,
)
DIRECTION = re.compile(
    r"^(?:item location|view direction|location|ориентация|расположение(?: изделия)?|направление вида|מיקום פריט|כיוון מבט)\s*[:\-]?\s*(?:facing|towards?|в сторону|в направлении|на|לכיוון|לכיוון ה)\s+.+?\s+([^\W\d_])\s*$",
    re.I,
)


def pair(a, b):
    return tuple(sorted((a, b)))


def one(seq):
    vals = set(seq)
    return next(iter(vals)) if len(vals) == 1 else None


def norm(text):
    # Preserve the printed token, normalize case, dash variants and surrounding punctuation only.
    raw = (
        unicodedata.normalize("NFKC", text)
        .strip(" []#-–־\t")
        .replace("–", "-")
        .replace("־", "-")
        .casefold()
    )
    return raw if re.fullmatch(r"(?:[^\W\d_]{1,3}-)?\d{1,4}[^\W\d_]?", raw) else None


def full_fields(rows):
    # Reuse exactly the old field geometry, also recover entries collapsed by the numeric parser.
    # Supply distinct numeric aliases to that function, restore the original field from the OCR ID.
    by = {r["fact_id"]: r for r in rows}
    codes = sorted(
        {norm(t["text"]) for t in rows if norm(t["text"]) and t.get("coordinate_basis") != "unlocalized"}
    )
    alias = {c: str(i) for i, c in enumerate(codes, 1)}
    safe = [
        dict(r, text=alias.get(norm(r["text"]), r["text"]))
        for r in rows
        if r.get("coordinate_basis") != "unlocalized"
    ]
    result = printed_item_marks(safe)
    return {
        p: [dict(t, mark=norm(by[t["value_ref"]]["text"]), literal=by[t["value_ref"]]["text"]) for t in arr]
        for p, arr in result.items()
    }


def resolve(m, codes):
    if not m:
        return None
    s = norm(m)
    if not s:
        return None
    if s in codes:
        return s
    # An unambiguous local alias for digit padding is permitted. Never collapse different actual page fields.
    if s.isdecimal():
        return one(t for t in codes if t.isdecimal() and int(t) == int(s))
    return None


def localized(rows, groups):
    # Preserve the existing exterior placement rule and support alphanumeric bracket codes.
    pattern = re.compile(r"\[\s*([^\]]+)\s*\]\s*$")
    subs = {}
    updated = []
    for t in rows:
        hit = pattern.search(t["text"])
        if hit and norm(hit[1]):
            subs[t["fact_id"]] = hit[1]
            t = dict(t, text=t["text"][: hit.start()] + "[1]")
        updated.append(t)
    caps = inherited_captions(updated, groups)
    for v, z in caps.items():
        if z["fact_id"] in subs:
            z["mark"] = subs[z["fact_id"]]
    return caps


def scope(pages, marks):
    return {v: {m["mark"] for m in marks.get(p, [])} for v, p in pages.items()}


def direct_captions(rows, groups, pg, fields):
    facts = {r["fact_id"]: r for r in rows}
    caps = localized(rows, groups)
    codes = scope(pg, fields)
    ids = {}
    for v, z in caps.items():
        f = facts[z["fact_id"]]
        if v not in pg or f.get("coordinate_basis") == "unlocalized" or not valid(f.get("bbox")):
            continue
        code = resolve(z.get("mark"), codes[v])
        if (
            code
            and f["page_number"] == pg[v]
            and set(f.get("island_ids") or []) == {v}
            and f.get("visual_group_id") in (None, "", v)
        ):
            ids[v] = code
    for a, b in combinations(sorted(ids), 2):
        l, r = caps[a], caps[b]
        if ids[a] != ids[b] or l["label"] == r["label"] or l["fact_id"] == r["fact_id"]:
            continue
        yield (a, b), l["mark"], [l["fact_id"], r["fact_id"]]


def fact(method, refs, source=None, target=None, label=None):
    return dict(method=method, refs=sorted(set(refs)), source=source, target=target, label=label)


def local_candidates(rows, groups, eligible, technical, markers, printed, known_plans=()):
    """Resolve direct references as evidence. No implied link between destinations of a common source."""
    by_page = defaultdict(list)
    sheets = defaultdict(dict)
    for v in eligible:
        sheets[groups[v]["page_number"]][v] = groups[v]
    for t in rows:
        if t.get("coordinate_basis") != "unlocalized" and valid(t.get("bbox")):
            by_page[t["page_number"]].append(t)
    found = defaultdict(list)
    ambiguous = []
    profiles = {}
    for p, gs in sheets.items():
        cores = {v: valid(g.get("core_bbox") or g["bbox"]) for v, g in gs.items()}
        outer = {v: valid(g["bbox"]) for v, g in gs.items()}
        codes = {s["mark"] for s in printed.get(p, [])}
        caps = defaultdict(list)
        calls = defaultdict(lambda: defaultdict(set))
        plans = set(known_plans).intersection(gs)

        def places(t, caption=False):
            for loc in (cores, outer):
                hits = {
                    v
                    for v, bb in loc.items()
                    if v in technical and (aligned(t, bb) if caption else near(bb, t))
                }
                if hits:
                    return hits
            return set()

        for t in by_page[p]:
            sid = t["fact_id"]
            text = t["text"].strip()
            m = re.search(r"\[\s*([^\]]+)\s*\]$", text)
            head = text[: m.start()].strip() if m else text
            cap = FRONT.fullmatch(head)
            if cap and (len(cap[1]) == 1 or cap[1].isdecimal()):
                label = cap[1].casefold()
                hits = places(t, True) & technical
                mark = resolve(m[1], codes) if m else None
                if m and codes and not mark:
                    ambiguous.append([p, label, "caption/field conflict"])
                    caps[label].append((None, sid, None))
                    continue
                caps[label].append((one(hits), sid, mark))
            elif PLAN.search(head) or TOP.fullmatch(head):
                v = one(places(t, True))
                if v:
                    plans.add(v)
            elif (sid in markers or LETTER.fullmatch(text)) and not t.get("dimension_chain"):
                v = one(places(t))
                if v and v in technical:
                    calls[v][text.casefold()].add(sid)
        resolved = {}
        for label, items in caps.items():
            v = one(t[0] for t in items)
            marks = {t[2] for t in items if t[2]}
            if not v or len(marks) > 1:
                ambiguous.append([p, label, "caption ambiguity"])
                continue
            resolved[label] = (v, {t[1] for t in items}, one(marks))
        profiles[p] = (codes, plans, calls, resolved, set(caps))
        for a, values in calls.items():
            possible = {l for l in values.keys() & resolved.keys() if resolved[l][0] != a}
            independent = len({resolved[l][0] for l in possible}) >= 2
            for l in sorted(possible):
                b, captions, code = resolved[l]
                # If two views expose the same letter, only a uniquely located plan or graphical mark can resolve the source.
                unique = {u for u, m in calls.items() if l in m and u != b}
                graphic = values[l] & markers.keys()
                if not graphic and (not (a in plans or independent) or len(unique) != 1):
                    continue
                refs = values[l] | captions
                if code:
                    refs.update(
                        z[field]
                        for z in printed[p]
                        if z["mark"] == code
                        for field in ("label_ref", "value_ref")
                    )
                if values[l] & captions:
                    continue
                found[pair(a, b)].append(
                    fact("local_graphic" if graphic else "local_projection", refs, a, b, l)
                )
    # For X require one identical explicit item code, no alternative local destination
    # and one uniquely identified remote caption within that item's scope.
    scope_index = defaultdict(set)
    for p, (codes, *_) in profiles.items():
        for code in codes:
            scope_index[code].add(p)
    candidates = defaultdict(list)
    for p, (codes, plans, calls, resolved, labels) in profiles.items():
        if len(codes) != 1:
            continue
        code = one(codes)
        for a, values in calls.items():
            for l, sids in values.items():
                if l in labels or (a not in plans and not sids.intersection(markers)):
                    continue
                remote = [q for q in scope_index[code] - {p} if l in profiles[q][4]]
                q = one(remote)
                if q is None or l not in profiles[q][3] or profiles[q][0] != codes:
                    continue
                b, cap, _ = profiles[q][3][l]
                refs = (
                    sids
                    | cap
                    | {m[f] for page in [p, q] for m in printed[page] for f in ("label_ref", "value_ref")}
                )
                candidates[b, l].append((a, refs))
    for (b, l), options in candidates.items():
        if len(options) == 1:
            a, refs = options[0]
            found[pair(a, b)].append(fact("cross_projection", refs, a, b, l))
    return found, ambiguous


def predict(r, rows, marks):
    groups = {g["group_id"]: g for g in r["groups"]}
    pool = set(map(tuple, r["q"] + r["x"]))
    if len(pool) != len(r["q"]) + len(r["x"]):
        raise ValueError("Duplicate Membership comparison")
    nodes = {v for t in pool for v in t}
    tech = set(r["technical"])
    pg = {v: groups[v]["page_number"] for v in nodes}
    techpg = {v: groups[v]["page_number"] for v in tech}
    table = defaultdict(list)
    marks_by_view = scope(pg, marks)
    for a, b, label, caption, call in r["strong"]:
        table[pair(a, b)].append(fact("strong_projection", [caption, call], a, b, label))
    remote = projection_links([groups[u] for u in sorted(tech)], rows, marks, r["markers"])
    for e, t in remote.items():
        refs = (
            t["caption_refs"]
            + t["call_refs"]
            + [
                m[z]
                for v in e
                for m in marks[techpg[v]]
                if m["mark"] == t["number"]
                for z in ("label_ref", "value_ref")
            ]
        )
        table[e].append(fact("item_projection", refs, t["source"], t["target"], t["label"]))
    for e, mark, refs in marked_views(rows, techpg):
        table[e].append(fact("marked_views", refs, label=mark))
    for e, mark, refs in direct_captions(rows, r["groups"], pg, marks):
        table[e].append(fact("caption_pair", refs, label=mark))
    different = {
        e
        for e in pool
        if all(marks_by_view[v] for v in e) and not set.intersection(*(marks_by_view[v] for v in e))
    }
    for e in different:
        table.pop(e, None)

    plans = {t["source"] for e, t in remote.items() if e in pool}
    extra, _ = local_candidates(rows, groups, nodes, tech, r["markers"], marks, plans)
    result = {e: v for e, v in table.items() if e in pool}
    for e, z in extra.items():
        if e in pool:
            result.setdefault(e, []).extend(z)
    return result


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def size(b):
    return b[2] - b[0], b[3] - b[1]


def gap(a, b):
    return [max(a[i] - b[i + 2], b[i] - a[i + 2], 0) for i in (0, 1)]


def box(g):
    return valid(g.get("core_bbox") or g["bbox"])


def located(t):
    return t.get("coordinate_basis") != "unlocalized" and valid(t.get("bbox"))


def near_key(x, y):
    a, b = valid(x["bbox"]), valid(y["bbox"])
    scale = max(size(a))
    if not 0.35 * scale <= min(size(b)) <= 2.5 * scale:
        return False
    gaps = gap(a, b)
    return min(gaps) == 0 and max(gaps) <= max(scale, min(size(b)))


def same_line(x, y):
    # A detached letter at a normal interword gap still belongs to a text line.
    a, b = valid(x["bbox"]), valid(y["bbox"])
    i = int(size(b)[1] > size(b)[0])
    j = 1 - i
    s = max(size(a))
    h = size(b)[j]
    if not 0.6 * s <= h <= 1.65 * s:
        return False
    if abs(center(a)[j] - center(b)[j]) > 0.35 * h:
        return False
    return 0 < gap(a, b)[i] < h and any(c.isalpha() for c in y["text"])


def competing(rows, markers, *, context=True):
    labels = defaultdict(list)
    words = defaultdict(list)
    for t in rows:
        if not located(t) or not 1 < len(t["text"]) <= 96:
            continue
        if KEY.search(fold(t["text"]) if context else t["text"]):
            labels[t["page_number"]].append(t)
        if context and any(c.isalpha() for c in t["text"]):
            words[t["page_number"]].append(t)
    banned = {}
    for t in rows:
        if not located(t) or not LETTER.fullmatch(t["text"].strip()) or t["fact_id"] in markers:
            continue
        reasons = [l["fact_id"] for l in labels[t["page_number"]] if near_key(t, l)]
        reasons.extend(l["fact_id"] for l in words[t["page_number"]] if same_line(t, l))
        if reasons:
            banned[t["fact_id"]] = sorted(set(reasons))
    return banned


def points(ink):
    return [pt for line in ink for pt in line]


def same_symbol(a, b):
    # Same vector glyph under translation and quarter turns at the same drawing scale.
    if not a["ink"] or list(map(len, a["ink"])) != list(map(len, b["ink"])):
        return False
    if sum(map(len, a["ink"])) < 6:
        return False
    if max(abs(i - j) for i, j in zip(sorted(size(a["box"])), sorted(size(b["box"])))) > 1:
        return False

    def offset(z):
        data = points(z["ink"])
        x, y = data[0]
        return [(u - x, v - y) for u, v in data]

    X, Y = offset(a), offset(b)
    for i in range(4):
        if all(dist(u, v) <= 1 for u, v in zip(X, Y)):
            return True
        X = [(-v, u) for u, v in X]
    return False


def symbols(rows, marks, vec, *, copy=True):
    # An exact same-document seed must have had a 7.1 mark. Never copy from a copied callout.
    by = {t["fact_id"]: t for t in rows}
    seeds = []
    for sid, (kind, bb) in marks.items():
        if kind != "triangle" or sid not in by:
            continue
        t = by[sid]
        for z in vec.get(str(t["page_number"]), []):
            if z["ink"] and max(abs(u - v) for u, v in zip(z["box"], bb)) <= 0.6:
                seeds.append((t["text"].strip().casefold(), z, sid))
    letters = defaultdict(list)
    captions = defaultdict(set)
    for t in rows:
        if not located(t) or t.get("dimension_chain"):
            continue
        p = t["page_number"]
        text = t["text"].strip()
        if LETTER.fullmatch(text):
            letters[p].append(t)
        if tag := FRONT.fullmatch(text):
            captions[p].add(tag[1].casefold())
    found = dict(marks)
    saved = {}
    new = []
    seen = defaultdict(list)
    for sid, (kind, bb) in marks.items():
        if sid in by:
            seen[by[sid]["page_number"]].append(bb)
    for key, items in vec.items():
        p = int(key)
        if not copy or not captions[p]:
            continue
        for i, z in enumerate(items):
            bb = z["box"]
            if not z["ink"] or any(max(abs(u - v) for u, v in zip(bb, b)) < 0.6 for b in seen[p]):
                continue
            witnesses = [(l, sid) for l, orig, sid in seeds if same_symbol(z, orig)]
            tag = one(l for l, sid in witnesses)
            if tag is None or tag not in captions[p]:
                continue
            sid = "path/%s/%s" % (p, i)
            new.append(
                dict(fact_id=sid, page_number=p, bbox=rectangle(bb), source="vector_repeat", text=tag)
            )
            saved[sid] = dict(kind="repeat", box=bb, from_facts=sorted(s for _, s in witnesses), label=tag)
            found[sid] = ["triangle", bb]
    # Letter and triangle may be adjacent. Demand centering on the short axis and close spacing.
    for p, ts in letters.items():
        for t in ts:
            sid = t["fact_id"]
            if sid in marks:
                continue
            tbox = valid(t["bbox"])
            h = max(size(tbox))
            ctr = center(tbox)
            options = []
            for z in vec.get(str(p), []):
                bb = z["box"]
                w = size(bb)
                c = center(bb)
                axis = int(w[1] > w[0])
                if not (0.6 * h <= min(w) <= 3 * h and h <= max(w) <= 7 * h):
                    continue
                if abs(c[axis] - ctr[axis]) > 0.35 * h or max(gap(bb, tbox)) > 0.8 * h:
                    continue
                if z["ink"] and max(gap(bb, tbox)) > 0:
                    continue
                options.append(z)
            if len(options) == 1:
                z = options[0]
                found[sid] = ["triangle", z["box"]]
                saved[sid] = dict(kind="adjacent", box=z["box"], subpixel=z.get("gap", False))
    return rows + new, found, saved


def headings(rows, markers):
    # Preserve the full original text and fact_id. Only a witnessed label can use an extended caption.
    by = {t["fact_id"]: t for t in rows}
    heads = defaultdict(set)
    labels = defaultdict(set)
    for sid in markers:
        t = by[sid]
        labels[t["page_number"]].add(t["text"].strip().casefold())
    for t in rows:
        if not located(t):
            continue
        if m := FRONT.fullmatch(t["text"].strip()):
            heads[t["page_number"]].add(t["text"].strip().split()[0].casefold())
    adjusted = []
    changes = {}
    for t in rows:
        text = t["text"].strip()
        p = t["page_number"]
        m = re.fullmatch(r"([^\W\d_]+)\s+([^\W_])(?:\s*[-–—]\s*.+)?", text)
        if m and not FRONT.fullmatch(text) and m[2].casefold() in labels[p] and located(t):
            auth = m[1].casefold()
            candidates = [
                s
                for s in heads[p]
                if len(s) >= 4
                and len(s) == len(auth) + 1
                and any(s[:i] + s[i + 1 :] == auth for i in range(1, len(s) - 1))
            ]
            prefix = auth if FRONT.fullmatch(auth + " " + m[2]) else one(candidates)
            if prefix:
                changed = prefix + " " + m[2]
                changes[t["fact_id"]] = [text, changed]
                t = dict(t, text=changed)
        adjusted.append(t)
    return adjusted, changes


def source_of(t, gs):
    for b in (box, lambda g: valid(g["bbox"])):
        options = [u for u, g in gs.items() if near(b(g), t)]
        if options:
            return one(options)
    return None


def directional(rows, stores, groups, fields, tech):
    """Require mutually corroborating field, distinct marked directions and unique counterpart per sheet."""
    bypage = defaultdict(list)
    index = defaultdict(set)
    profiles = {}
    result = defaultdict(list)
    for t in rows:
        if located(t):
            bypage[t["page_number"]].append(t)
    for p, values in fields.items():
        for v in values:
            index[v["mark"]].add(p)
        if len(values) != 1:
            continue
        gs = {u: g for u, g in groups.items() if g["page_number"] == p and u in tech}
        if len(gs) != 2:
            continue
        headings = defaultdict(set)
        pointers = defaultdict(lambda: defaultdict(set))
        conflict = False
        for t in bypage[p]:
            text = t["text"].strip()
            sid = t["fact_id"]
            if FRONT.fullmatch(text):
                conflict = True
            if m := DIRECTION.fullmatch(text):
                if any(near(box(g), t) for g in gs.values()):
                    continue
                headings[m[1].casefold()].add(sid)
            if sid in stores and LETTER.fullmatch(text) and not t.get("dimension_chain"):
                u = source_of(t, gs)
                if u:
                    pointers[u][text.casefold()].add(sid)
        if conflict or len(headings) != 1 or len(pointers) != 1:
            continue
        a = one(pointers)
        b = one(set(gs) - {a})
        label = one(headings)
        if label not in pointers[a] or len(pointers[a]) < 2:
            continue
        refs = headings[label] | {values[0][s] for s in ("label_ref", "value_ref")}
        profiles[p] = (a, b, label, refs, pointers[a])
    for code, pages in index.items():
        if len(pages) < 2 or not pages <= set(profiles):
            continue
        labels = {profiles[p][2] for p in pages}
        if len(labels) != len(pages) or any(set(profiles[p][4]) != labels for p in pages):
            continue
        for p in pages:
            a, _, _, src, calls = profiles[p]
            for q in pages:
                _, b, label, dst, _ = profiles[q]
                evidence = calls[label] | src | dst
                result[pair(a, b)].append(fact("direction_field", evidence, a, b, label))
    return result


def combine(*maps):
    out = defaultdict(list)
    for m in maps:
        for e, proofs in m.items():
            for v in proofs:
                if v not in out[e]:
                    out[e].append(v)
    return dict(out)


def match_glyph(a, b):
    if len(a) != len(b) or len(a) < 6:
        return False

    def unit(s):
        x, y = s[0]
        width = max(max(v[i] for v in s) - min(v[i] for v in s) for i in (0, 1))
        if width < 1:
            return []
        return [((u - x) / width, (v - y) / width) for u, v in s]

    X, Y = unit(a), unit(b)
    if not X or not Y:
        return False
    for i in range(4):
        if max(dist(t, z) for t, z in zip(X, Y)) < 0.05:
            return True
        X = [(-v, u) for u, v in X]
    return False


def header(text, heads):
    w = text.casefold()
    if FRONT.fullmatch(w + " 1"):
        return w
    return one(
        s for s in heads if len(s) >= 4 and any(s[:i] + s[i + 1 :] == w for i in range(1, len(s) - 1))
    )


def extra_captions(rows, vec, details, marks):
    # Match only the space between an OCR heading and a separator. Never guess a missing code by elimination.
    by = {t["fact_id"]: t for t in rows}
    prototypes = defaultdict(list)
    heads = defaultdict(set)
    seps = defaultdict(list)
    stems = defaultdict(list)
    for t in rows:
        if not located(t):
            continue
        text = t["text"].strip()
        p = t["page_number"]
        if cap := re.match(r"^([^\W\d_]+)\s+[^\W_]", text):
            if FRONT.fullmatch(cap[1] + " A"):
                heads[p].add(cap[1].casefold())
        if text in ("-", "–", "—"):
            seps[p].append(t)
        if text.isalpha() and len(text) >= 3:
            stems[p].append(t)
    for sid, (kind, b) in marks.items():
        t = by[sid]
        p = t["page_number"]
        if kind != "triangle" or len(t["text"].strip()) != 1:
            continue
        for s in vec.get(str(p), []):
            if len(s["ink"]) == 1 and max(abs(x - y) for x, y in zip(s["box"], b)) < 0.6:
                prototypes[p].append((s["ink"][0], t["text"].strip().casefold(), sid))
    changes = {}
    out = []
    for t in rows:
        p = t["page_number"]
        m = re.fullmatch(r"([^\W\d_]+)\s+[-–—]\s*.+", t["text"].strip())
        if m and located(t) and prototypes[p] and (stem := header(m[1], heads[p])):
            b = valid(t["bbox"])
            u = int(size(b)[1] > size(b)[0])
            slots = [valid(a["bbox"]) for a in stems[p] if a["text"].strip() == m[1] and near(b, a)]
            borders = [valid(a["bbox"]) for a in seps[p] if near(b, a)]
            candidates = []
            if len(slots) == 1 and len(borders) == 1:
                l, r = sorted((slots[0], borders[0]), key=lambda v: v[u])
                strokes = details.get(str(p), {}).get("strokes", {}).get(",".join(map(str, b)), [])
                for stroke in strokes:
                    if not all(l[u + 2] <= pt[u] <= r[u] for pt in stroke):
                        continue
                    for seed, label, src in prototypes[p]:
                        if match_glyph(seed, stroke):
                            candidates.append((label, src, stroke))
            if label := one(t[0] for t in candidates):
                new = stem + " " + label
                changes[t["fact_id"]] = dict(
                    label=label, sources=sorted({n for l, n, s in candidates}), stroke=candidates[0][2]
                )
                t = dict(t, text=new)
        out.append(t)
    return out, changes


def ownership(t, gs, caption=False, arrow=None):
    # Use the original unique text owner if the call or caption lies inside that outer box.
    declared = set(t.get("island_ids") or [])
    if t.get("visual_group_id"):
        declared.add(t["visual_group_id"])
    if len(declared) > 1:
        return None
    owner = one(declared)
    cores = {u for u, g in gs.items() if near(box(g), t)}
    outer = {u for u, g in gs.items() if near(valid(g["bbox"]), t)}
    if owner and owner in outer and (not cores or owner in cores):
        return owner
    if owner and owner not in gs:
        return None
    if cores:
        return one(cores)
    if outer:
        return one(outer)
    if caption:
        for frame in [box, lambda g: valid(g["bbox"])]:
            options = {u for u, g in gs.items() if aligned(t, frame(g))}
            if options:
                return one(options)
    if arrow:
        axis, sign, point = arrow
        cross = 1 - axis
        bound = max(size(valid(t["bbox"])))
        hits = []
        for u, g in gs.items():
            b = valid(g["bbox"])
            delta = sign * (b[axis if sign > 0 else axis + 2] - point[axis])
            if b[cross] <= point[cross] <= b[cross + 2] and 0 <= delta <= bound:
                hits.append(u)
        return one(hits)
    return None


def indexed(rows, groups, marks, details, fields):
    # Restrict extension to actual localized callouts. Do not compare pairs of owners.
    pages = defaultdict(dict)
    caps = defaultdict(list)
    calls = defaultdict(lambda: defaultdict(set))
    for u, g in groups.items():
        pages[g["page_number"]][u] = g
    for t in rows:
        if not located(t):
            continue
        p = t["page_number"]
        sid = t["fact_id"]
        text = t["text"].strip()
        if m := FRONT.fullmatch(text):
            u = ownership(t, pages[p], True)
            caps[p, m[1].casefold()].append((u, sid))
        if sid in marks and not t.get("dimension_chain"):
            direction = None
            if t.get("source") == "vector_repeat":
                direction = details.get(str(p), {}).get("apex", {}).get(sid.split("/")[-1])
            u = ownership(t, pages[p], arrow=direction)
            if u:
                calls[p, text.casefold()][u].add(sid)
    results = defaultdict(list)
    for k, mapping in calls.items():
        b = one(v for v, _ in caps[k])
        if not b:
            continue
        for a, sources in mapping.items():
            if a == b:
                continue
            refs = sources | {sid for _, sid in caps[k]}
            results[pair(a, b)].append(fact("indexed_call", refs, a, b, k[1]))
    return results


def slots(rows):
    words = defaultdict(list)
    heads = defaultdict(set)
    sep = defaultdict(list)
    for t in rows:
        if not located(t):
            continue
        p = t["page_number"]
        text = t["text"].strip()
        if text.isalpha() and len(text) > 2:
            words[p].append(t)
        if text in ("–", "—", "-"):
            sep[p].append(t)
        if FRONT.fullmatch(text + " A"):
            heads[p].add(text.casefold())
        if (m := re.match(r"^(\w+)\s+[^\W_]", text)) and FRONT.fullmatch(m[1] + " A"):
            heads[p].add(m[1].casefold())
    for t in rows:
        if not located(t):
            continue
        p = t["page_number"]
        m = re.fullmatch(r"([^\W\d_]{3,})\s+[-–—]\s*.+", t["text"].strip())
        if not m or not (stem := header(m[1], heads[p])):
            continue
        b = valid(t["bbox"])
        axis = int(size(b)[1] > size(b)[0])
        a = [valid(z["bbox"]) for z in words[p] if z["text"].strip() == m[1] and near(b, z)]
        s = [valid(z["bbox"]) for z in sep[p] if near(b, z)]
        if len(a) != 1 or len(s) != 1:
            continue
        left, right = sorted([a[0], s[0]], key=lambda x: x[axis])
        coord = list(b)
        coord[axis] = left[axis + 2] + 1
        coord[axis + 2] = right[axis] - 1
        if min(size(coord)) >= 3:
            yield t, p, stem, coord


def extract(gray, region):
    x, y, w, h = region
    chunk = gray[y:h, x:w]
    if not chunk.size:
        return None
    n, labels, stats, pos = cv2.connectedComponentsWithStats((chunk < 210).astype("uint8"))
    islands = [
        i
        for i in range(1, n)
        if stats[i, 4] >= 5 and min(stats[i, 2:4]) >= 2 and max(stats[i, 2:4]) >= 0.35 * max(chunk.shape)
    ]
    if len(islands) != 1:
        return None
    i = islands[0]
    u, v, m, k, _ = stats[i]
    mask = (labels == i)[v : v + k, u : u + m]
    if min(m, k) < 3:
        return None
    return [int(m), int(k), np.packbits(mask).tobytes().hex()]


def bitmap(code):
    w, h, s = code
    return np.unpackbits(np.frombuffer(bytes.fromhex(s), np.uint8))[: w * h].reshape(h, w)


def distance(a, b):
    if not a or not b:
        return 10
    x, y = bitmap(a), bitmap(b)
    holes = lambda glyph: (
        cv2.connectedComponents((1 - np.pad(glyph, 1)).astype(np.uint8), connectivity=4)[0] - 2
    )
    if holes(x) != holes(y):
        return 10
    if (
        abs(x.shape[0] / max(x.shape) - y.shape[0] / max(y.shape)) > 0.15
        or abs(x.shape[1] / max(x.shape) - y.shape[1] / max(y.shape)) > 0.15
    ):
        return 10
    if min(max(x.shape), max(y.shape)) < 0.5 * max(max(x.shape), max(y.shape)):
        return 10
    # Average symmetric nearest-ink distance, in pixels at the original smaller size.
    h, w = np.maximum(x.shape, y.shape) * 2
    resize = lambda g: cv2.resize(g, (w, h), interpolation=cv2.INTER_NEAREST)
    x, y = resize(x), resize(y)

    def residual(x, y):
        return float(cv2.distanceTransform(1 - y, cv2.DIST_L2, 5)[x > 0].mean())

    return max(residual(x, y), residual(y, x)) * min(max(a[:2]), max(b[:2])) / max(h, w)


def select(patch, templates):
    ranks = defaultdict(list)
    for symbol, source, template in templates:
        ranks[symbol].append((distance(patch, template), source))
    possibilities = sorted((min(candidates)[0], letter) for letter, candidates in ranks.items())
    if not possibilities or possibilities[0][0] > 0.55:
        return
    error, letter = possibilities[0]
    if len(possibilities) > 1 and possibilities[1][0] - error < 0.35:
        return
    return letter, sorted(s for d, s in ranks[letter] if d <= 0.55), round(error, 3)


def recover(rows, shapes, witness, gaps):
    by = {t["fact_id"]: t for t in rows}
    templates = defaultdict(list)
    for sid, proof in witness.items():
        if sid not in by:
            continue
        t = by[sid]
        p, i = proof[:2]
        l = t["text"].strip().casefold()
        z = shapes[str(p)][i]
        if len(l) != 1 or not l.isalpha() or not z["pattern"]:
            continue
        x, y = center(valid(t["bbox"]))
        u, v, w, h = z["box"]
        if u <= x <= w and v <= y <= h:
            templates[p].append((l, sid, z["pattern"]))
    updates = {}
    for t, p, stem, b in slots(rows):
        key = ",".join(map(str, [p] + b))
        glyph = gaps.get(key)
        result = select(glyph, templates[p])
        if result:
            l, refs, err = result
            updates[t["fact_id"]] = dict(patch=key, refs=refs, error=err, text=stem + " " + l)
    return [
        dict(t, text=updates[t["fact_id"]]["text"]) if t["fact_id"] in updates else t for t in rows
    ], updates


class MissingGlyphCurve(ValueError):
    """A compact path records the curve type but not the control points of this glyph."""


def glyph(ops):
    if any(op[0] == "c" and len(op) == 1 for op in ops):
        raise MissingGlyphCurve()
    return [point for op in ops for point in op[1:]]


def snapshot(page, frame, shortest, paths, symbols=None):
    fx, fy = frame[0] / page.rect.width, frame[1] / page.rect.height
    m0, m1, m2, m3, m4, m5 = page.rotation_matrix

    def point(p):
        x, y = p
        return (round((m0 * x + m2 * y + m4) * fx, 3), round((m1 * x + m3 * y + m5) * fy, 3))

    # Resolve a subpixel closure gap within a single three-line stroke. Keep the 7.1 triangle test.
    gaps = []
    for z in paths:
        seg = z["items"]
        if len(seg) != 3 or not all(op[0] == "l" for op in seg):
            continue
        u, v, w = seg
        if u[2] == v[1] and v[2] == w[1] and 0 < dist(point(u[1]), point(w[2])) <= 1:
            gaps.append(dict(items=[u, v, ("l", w[1], u[1])]))
    near = {b for k, b in enclosures(gaps, point) if k == "triangle"}
    if symbols is None:
        exact = {b for k, b in enclosures(paths, point) if k == "triangle"}
    else:
        # 7.1 already rotated the symbols. Scale into the drawing frame only once.
        exact = {
            tuple(round(v * (fy if i % 2 else fx), 3) for i, v in enumerate(b))
            for k, b in symbols
            if k == "triangle"
        }
    triangles = sorted(b for b in exact | near if min(b[2] - b[0], b[3] - b[1]) >= shortest)
    if not triangles:
        return []
    # Limit ink searches on dense hatching. Bound the index for large enclosures.
    cell = 16
    grid = defaultdict(list)
    broad = []
    for i, (x, y, r, b) in enumerate(triangles):
        if max(r - x, b - y) > 32 * cell:
            broad.append(i)
            continue
        for j in range(int(x // cell), int(r // cell) + 1):
            for k in range(int(y // cell), int(b // cell) + 1):
                grid[j, k].append(i)
    ink = defaultdict(list)
    for z in paths:
        x, y, r, b = z["rect"]
        x, y = point((x, y))
        # A contained path has both corners in the enclosure at any rotation.
        possible = grid.get((int(x // cell), int(y // cell)), ())
        if not possible and not broad:
            continue
        r, b = point((r, b))
        if r < x:
            x, r = r, x
        if b < y:
            y, b = b, y
        for i in chain(possible, broad):
            X, Y, R, B = triangles[i]
            if X < x and Y < y and r < R and b < B and max(r - x, b - y) > 0:
                ops = z["items"]
                if not all(op[0] in ("l", "c") for op in ops):
                    ink[i].append(None)
                    continue
                ink[i].append([point(p) for p in glyph(ops)])
    ret = []
    for i, box in enumerate(triangles):
        lines = ink[i]
        if len(lines) > 5 or None in lines or sum(map(len, lines)) > 160:
            lines = []
        ret.append(dict(box=box, ink=lines, gap=box not in exact))
    return ret


def triangles(gray):
    hits = []
    for threshold in [120, 180, 232]:
        _, binary = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if min(w, h) < 6 or max(w, h) > min(gray.shape) * 0.12:
                continue
            if min(w, h) < 0.19 * max(w, h):
                continue
            area = cv2.contourArea(cnt)
            if not 0.28 <= area / (w * h) <= 0.68:
                continue
            poly = cv2.approxPolyDP(cnt, 0.035 * cv2.arcLength(cnt, True), True).reshape(-1, 2)
            if len(poly) != 3:
                continue
            base = max(range(3), key=lambda i: np.linalg.norm(poly[i] - poly[i - 1]))
            a, b, tip = poly[base], poly[base - 1], poly[(base + 1) % 3]
            u, v = np.linalg.norm(a - tip), np.linalg.norm(b - tip)
            if abs(u - v) > 0.19 * max(u, v):
                continue
            dx, dy = tip - (a + b) / 2
            axis = int(abs(dy) > abs(dx))
            if min(abs(dx), abs(dy)) > 0.25 * max(abs(dx), abs(dy)):
                continue
            hits.append(
                (
                    int(area),
                    [x, y, x + w, y + h],
                    poly,
                    [axis, 1 if (dx, dy)[axis] > 0 else -1, tip.tolist()],
                )
            )
    seen = {}
    results = []
    for area, b, poly, direction in sorted(hits, key=lambda item: -item[0]):
        x, y, r, s = b
        w, h = r - x, s - y
        mx, my = (x + r) / 2, (y + s) / 2
        u, v = int(mx // 16), int(my // 16)
        if any(
            abs(mx - ax) < max(0.1 * w, 3) and abs(my - ay) < max(0.1 * h, 3)
            for i in (u - 1, u, u + 1)
            for j in (v - 1, v, v + 1)
            for ax, ay in seen.get((i, j), ())
        ):
            continue
        seen.setdefault((u, v), []).append((mx, my))
        # Preserve an interior glyph patch, excluding the boundary. Used only for exact repetitions.
        mask = np.zeros((h, w), np.uint8)
        cv2.fillConvexPoly(mask, poly - np.array([x, y]), 255)
        margin = max(2, round(min(w, h) * 0.075))
        mask = cv2.erode(
            mask,
            np.ones((2 * margin + 1, 2 * margin + 1), np.uint8),
            borderType=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
        # Retain pale anti-aliased strokes at the lightest threshold used to trace the enclosing symbol.
        fg = (gray[y:s, x:r] < 232) & (mask > 0)
        if fg.any() and len(fg) > 10:
            count, components, stats, _ = cv2.connectedComponentsWithStats(fg.astype(np.uint8))
            # Edge dust from anti-aliasing should not mask the centered glyph.
            if count > 2:
                keep = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= 3]
                if len(keep) == 1:
                    fg = components == keep[0]
        yy, xx = np.where(fg)
        signature = None
        if len(xx) >= 6:
            pix = fg[yy.min() : yy.max() + 1, xx.min() : xx.max() + 1]
            m, n = pix.shape
            if min(m, n) >= 2 and max(m, n) < 0.95 * min(w, h):
                signature = [n, m, np.packbits(pix).tobytes().hex()]
        results.append(dict(box=b, arrow=direction, pattern=signature))
    return sorted(results, key=lambda z: z["box"])


def ink(p):
    w, h, bits = p
    return np.unpackbits(np.frombuffer(bytes.fromhex(bits), np.uint8))[: w * h].reshape(h, w)


def similar(x, y):
    if not x or not y or max(abs(a - b) for a, b in zip(sorted(x[:2]), sorted(y[:2]))) > 2:
        return False
    a, b = ink(x), ink(y)
    for n in range(4):
        t = np.rot90(b, n)
        if max(abs(i - j) for i, j in zip(t.shape, a.shape)) > 2:
            continue
        # Allow subpixel registration error without relaxing the shape match.
        first, second = np.pad(a, 3), np.pad(t, 3)
        height = max(first.shape[0], second.shape[0])
        width = max(first.shape[1], second.shape[1])
        pad = lambda p: np.pad(p, ((0, height - p.shape[0]), (0, width - p.shape[1])))
        first, second = pad(first), pad(second)
        # Symmetric one-pixel tolerance plus a minimum foreground overlap.
        dilate = lambda p: cv2.dilate(p, np.ones((3, 3), np.uint8))
        for i in (0, -1, 1):
            for j in (0, -1, 1):
                z = np.roll(second, (i, j), axis=(0, 1))
                if (
                    np.minimum(dilate(z), first).sum() >= 0.93 * first.sum()
                    and np.minimum(dilate(first), z).sum() >= 0.93 * z.sum()
                    and 2 * np.minimum(first, z).sum() >= 0.59 * (first.sum() + z.sum())
                ):
                    return True
    return False


def shaped(rows, geometry, *, pixels=False):
    # A marker's long side crosses the line of sight. OCR letters can lie just behind its base.
    added = {}
    captions = defaultdict(set)
    seeds = []
    bases = defaultdict(set)
    witness = {}
    fragments = defaultdict(set)
    known = defaultdict(set)
    for t in rows:
        if not located(t):
            continue
        text = t["text"].strip()
        if m := FRONT.fullmatch(text):
            captions[t["page_number"]].add(m[1].casefold())
            known[t["page_number"]].add(text.split()[0].casefold())
        if part := re.fullmatch(r"([^\W\d_]+)\s+(\d+)", text):
            fragments[t["page_number"]].add((part[1], part[2]))
    for p, choices in fragments.items():
        if not captions[p]:
            continue
        for term, l in choices:
            # The 7.1 sibling rule can be triggered by an intact caption on the same page.
            if header(term, known[p]):
                captions[p].add(l)
    for t in rows:
        if not located(t) or t.get("dimension_chain"):
            continue
        p = t["page_number"]
        l = t["text"].strip().casefold()
        sid = t["fact_id"]
        numeric = l.isdecimal()
        if numeric and not (pixels and l in captions[p]):
            continue
        if not numeric and not LETTER.fullmatch(l):
            continue
        b = valid(t["bbox"])
        x, y = center(b)
        h = max(size(b))
        ok = []
        for i, z in enumerate(geometry.get(str(p), [])):
            bb = z["box"]
            w = size(bb)
            short, long = sorted(w)
            axis = int(w[1] > w[0])
            if not (0.22 * h <= short <= 3 * h and 0.75 * h <= long <= 7 * h):
                continue
            if numeric:
                if not (short >= h and bb[0] <= x <= bb[2] and bb[1] <= y <= bb[3]):
                    continue
            else:
                if abs(center(bb)[axis] - center(b)[axis]) > 0.45 * h or max(gap(bb, b)) > 0.65 * h:
                    continue
                if short < 0.6 * h and (
                    abs(center(bb)[1 - axis] - center(b)[1 - axis]) < short / 2 or long > 1.75 * h
                ):
                    continue
            ok.append(i)
        if len(ok) != 1:
            continue
        i = ok[0]
        z = geometry[str(p)][i]
        bases[p, i].add(l)
        added[sid] = ["triangle", z["box"]]
        witness[sid] = [p, i]
        if numeric and z.get("pattern"):
            seeds.append((l, sid, z, p, i))
    added = {s: z for s, z in added.items() if len(bases[tuple(witness[s])]) == 1}
    if not pixels:
        return rows, added, {}, witness
    tips = defaultdict(lambda: dict(apex={}))
    extra = []
    for k, shapes in geometry.items():
        p = int(k)
        if not captions[p]:
            continue
        for i, z in enumerate(shapes):
            if not z.get("pattern") or (p, i) in bases:
                continue
            matches = [
                (l, sid)
                for l, sid, b, page, j in seeds
                if sid in added
                and max(abs(a - bb) for a, bb in zip(sorted(size(z["box"])), sorted(size(b["box"])))) <= 3
                and similar(z["pattern"], b["pattern"])
            ]
            l = one(l for l, s in matches)
            if not l or l not in captions[p]:
                continue
            sid = "pixel/%d/%d" % (p, i)
            extra.append(
                dict(fact_id=sid, page_number=p, bbox=rectangle(z["box"]), source="pixel_repeat", text=l)
            )
            added[sid] = ["triangle", z["box"]]
            tips[k]["apex"][str(i)] = z["arrow"]
            witness[sid] = [p, i, sorted(s for l, s in matches)]
    return rows + extra, added, dict(tips), witness


def target(t, gs, exclude=()):
    # Resolve only a unique destination. An arrow inside its own plan does not target the plan itself.
    gs = {u: g for u, g in gs.items() if u not in exclude}
    b = valid(t["bbox"])
    axis = int(size(b)[1] > size(b)[0])
    declared = set(t.get("island_ids") or [])
    if t.get("visual_group_id"):
        declared.add(t["visual_group_id"])
    if declared and not declared & gs.keys():
        return None
    if len(declared) > 1:
        # Overlapping expanded crops can share a caption. Require alignment with exactly one technical core.
        if not declared <= gs.keys() or not all(near(valid(gs[u]["bbox"]), t) for u in declared):
            return None
        choices = set()
        for u in declared & gs.keys():
            bb = box(gs[u])
            overlap = min(bb[axis + 2], b[axis + 2]) - max(bb[axis], b[axis])
            if overlap > 0 and gap(bb, b)[1 - axis] <= 6 * min(size(b)):
                choices.add(u)
        return one(choices)
    owner = ownership(t, gs, True)
    if owner:
        return owner
    if declared:
        return None
    # An exterior caption may be adjacent to two padded windows. Only accept actual contact with one edge.
    hits = {
        u
        for u, g in gs.items()
        if aligned(t, valid(g["bbox"])) and max(gap(b, valid(g["bbox"]))) <= min(size(b)) / 2
    }
    return one(hits)


def extra(r, rows, marks, tips, fields):
    bypage = defaultdict(dict)
    for g in r["groups"]:
        bypage[g["page_number"]][g["group_id"]] = g
    calls = defaultdict(lambda: defaultdict(set))
    captions = defaultdict(list)
    out = defaultdict(list)
    for t in rows:
        if not located(t):
            continue
        p = t["page_number"]
        sid = t["fact_id"]
        s = t["text"].strip()
        m = re.search(r"\[\s*([^\]]+)\s*\]$", s)
        stem = s[: m.start()].strip() if m else s
        if label := FRONT.fullmatch(stem):
            code = None
            if m:
                code = resolve(m[1], {v["mark"] for v in fields.get(p, [])})
                if not code:
                    captions[p, label[1].casefold()].append((None, None))
                    continue
            captions[p, label[1].casefold()].append((t, code))
        if sid not in marks or t.get("dimension_chain"):
            continue
        direction = (
            tips.get(str(p), {}).get("apex", {}).get(sid.split("/")[-1])
            if t.get("source") in ("pixel_repeat", "vector_repeat")
            else None
        )
        a = ownership(t, bypage[p], arrow=direction)
        if a:
            calls[p, s.casefold()][a].add(sid)
    titles = defaultdict(list)

    def parallel(t, p, l):
        if t.get("island_ids") or t.get("visual_group_id"):
            return None
        b = valid(t["bbox"])
        i = int(size(b)[1] > size(b)[0])
        j = 1 - i
        peers = set()
        for (page, label), others in captions.items():
            if page != p or label == l:
                continue
            for x, _ in others:
                if not x:
                    continue
                bb = valid(x["bbox"])
                if int(size(bb)[1] > size(bb)[0]) == i and abs(center(bb)[j] - center(b)[j]) <= size(b)[j]:
                    u = target(x, bypage[p], calls[p, label])
                    if u:
                        peers.add(u)
        if len(peers) < 2:
            return None
        candidates = set()
        for u, g in bypage[p].items():
            if u in peers or u in calls[p, l]:
                continue
            b1 = valid(g["bbox"])
            d = gap(b, b1)
            if d[i] <= size(b)[i] and d[j] <= 6 * size(b)[j]:
                candidates.add(u)
        return one(candidates)

    for (p, l), items in captions.items():
        src = calls[p, l]
        if any(t is None for t, c in items):
            continue
        codes = {c for t, c in items if c}
        if len(codes) > 1:
            continue
        b = one(target(t, bypage[p], src) or parallel(t, p, l) for t, c in items)
        if not b:
            continue
        refs = {t["fact_id"] for t, c in items}
        if codes:
            code = one(codes)
            vals = [v for v in fields[p] if v["mark"] == code]
            if len(vals) != 1:
                continue
            refs.update(vals[0][key] for key in ("label_ref", "value_ref"))
            if b in r["technical"]:
                titles[p, code].append((l, b, refs))
        for a, witness in src.items():
            if a != b:
                out[pair(a, b)].append(fact("scoped_pointer", witness | refs, a, b, l))
    # Only already queued technical pairs with distinct caption identities can use a common full mark.
    lookup = {
        u: (p, code, l, refs)
        for (p, code), values in titles.items()
        for l, u, refs in values
        if sum(b == u for group in titles.values() for _, b, _ in group) == 1
    }
    for u, v in r["q"]:
        if u not in lookup or v not in lookup:
            continue
        p, code, l, left = lookup[u]
        q, other, m, right = lookup[v]
        if (p, code) != (q, other) or l == m:
            continue
        a, b = (u, v) if l < m else (v, u)
        out[pair(a, b)].append(fact("marked_caption_pair", left | right, a, b, "mark:" + code))
    return out


def infer(source, observations, mode, geometry=None, detail=None, patches=None):
    use_vectors = mode == "vector"
    rows = observations
    r = dict(source)
    if not use_vectors:
        r.update(markers={}, strong=[])
        rows = [t for t in rows if t.get("source") != "dimension_chain"]
    shapes = geometry or {}
    detail = detail or {}
    raw = rows
    rows, derived, tips, sources = shaped(raw, shapes, pixels=mode == "bitmap")
    recovered = {}
    if mode == "bitmap":
        detail = tips
    # Only the original validated vector seeds may propagate. Local graphic witnesses never seed other pages.
    if not use_vectors:
        r["markers"] = derived
    vec = shapes if use_vectors else {}
    ext, marks, saved = symbols(rows, r["markers"], vec)
    banned = competing(ext, marks)
    filtered = [t for t in rows if t["fact_id"] not in banned]
    fields = full_fields(filtered)
    original = predict(r, filtered, fields)
    groups = {v["group_id"]: v for v in r["groups"]}
    clean = [t for t in ext if t["fact_id"] not in banned]
    heads, edits = headings(clean, marks)
    captioned, changes = extra_captions(heads, vec, detail, marks)
    pred = combine(
        original,
        indexed(captioned, groups, marks, detail, fields),
        directional(heads, marks, groups, fields, set(r["technical"])),
    )
    if derived.keys() - marks.keys():
        marks = {**derived, **marks}
        heads, edits = headings(clean, marks)
        captioned, changes = extra_captions(heads, vec, detail, marks)
    # Evaluate a newly read glyph only after all plain and extended captions are indexed together.
    if mode == "bitmap" and patches:
        captioned, recovered = recover(
            captioned, shapes, {s: v for s, v in sources.items() if s in derived}, patches
        )
    code = full_fields([t for t in raw if t["fact_id"] not in banned])
    local = extra(r, captioned, marks, detail, code)
    got = combine(pred, local)
    # An unread code before a separator may duplicate a legible one in the same caption column.
    # Withhold its apparent unique match unless the missing glyph was independently recovered.
    by = {t["fact_id"]: t for t in ext}
    uncertain = [
        t
        for t in ext
        if t["fact_id"] not in changes
        and located(t)
        and re.match(r"^[^\W\d_]{3,}\s+[-–—]\s*.+", t["text"].strip())
    ]
    unsafe = set()
    for sid in edits:
        t = by[sid]
        b = valid(t["bbox"])
        axis = int(size(b)[1] > size(b)[0])
        for other in uncertain:
            if t["page_number"] != other["page_number"]:
                continue
            if not header(other["text"].split()[0], {edits[sid][1].split()[0].casefold()}):
                continue
            b2 = valid(other["bbox"])
            if gap(b, b2)[axis] == 0 and gap(b, b2)[1 - axis] > 0:
                unsafe.add(sid)
    if unsafe:
        got = {e: [z for z in proofs if not set(z["refs"]) & unsafe] for e, proofs in got.items()}
        got = {e: p for e, p in got.items() if p}
    return got, dict(
        item_fields=code,
        witness=sources,
        derived=saved,
        edits=edits,
        matched_glyphs=changes,
        pixel_captions=recovered,
        facts={
            t["fact_id"]: t["page_number"]
            for t in ext
            if t.get("source") in ("pixel_repeat", "vector_repeat")
        },
    )


def native_details(page, frame, paths, objects, areas):
    """Index projection tips and glyphs in a caption gap in the same pass over the PDF page."""
    useful = {i: o["box"] for i, o in enumerate(objects) if o["ink"]}
    if not areas and not useful:
        return {}
    a, b, c, d, e, f = page.rotation_matrix
    w, h = frame
    width, height = page.rect.width, page.rect.height

    def point(pt):
        u, v = pt
        return (
            round((a * u + c * v + e) * w / width, 3),
            round((b * u + d * v + f) * h / height, 3),
        )

    apex = {}
    closed = defaultdict(list)
    for path_ in paths:
        ops = path_["items"]
        if not (3 <= len(ops) <= 80 and all(t[0] in ("l", "c") for t in ops)):
            continue
        u, v, s, t = path_["rect"]
        x, y = point((u, v))
        j, k = point((s, t))
        x, j = sorted((x, j))
        y, k = sorted((y, k))
        if len(ops) == 3 and all(t[0] == "l" for t in ops):
            bounds = (x, y, j, k)
            for i, z in useful.items():
                if max(abs(g - n) for g, n in zip(z, bounds)) > 0.5:
                    continue
                vertices = [point(r[1]) for r in ops]
                if dist(vertices[0], point(ops[-1][-1])) > 1:
                    continue
                side = sorted((dist(vertices[m - 1], vertices[m]), m) for m in range(3))
                a0 = side[-1][1]
                if side[-1][0] <= side[-2][0] + 1:
                    continue
                tip = vertices[(a0 + 1) % 3]
                base = [sum(t) / 2 for t in zip(vertices[a0], vertices[a0 - 1])]
                axis = int(abs(tip[1] - base[1]) > abs(tip[0] - base[0]))
                apex[str(i)] = [axis, 1 if tip[axis] > base[axis] else -1, tip]
        for area in areas:
            l, m, n, q = area
            if l <= x and j <= n and m <= y and k <= q:
                closed[",".join(map(str, area))].append([point(pt) for pt in glyph(ops)])

    return dict(apex=apex, strokes=closed)
