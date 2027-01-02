"""One local verification pass. Geometric observations are signals, not decisions."""

import re
from collections import defaultdict
from copy import deepcopy
from itertools import combinations
from statistics import median

from agents.detection_coordinates import edge_slack, near_contains
from agents.detection_page_fusion import center, inside, measurement, rectangle, union
from agents.island_inventory import PRODUCT, area, graphic_refs, intersection, iou, locate, role, validate
from agents.island_geometry import protect_edges, refine, table_reading
from agents.island_envelopes import clear_gutter, covered, finish_split, grow_envelopes, thickness, GAP
from agents.island_layout import enclose_core, layout_gaps
from agents.island_vector_edges import complete_views, native_linework

FIELD = re.compile(
    r"(?i)\b(?:client|project|architect|designer|revision|sheet|scale|date|заказчик|дизайнер|лист|проект|масштаб|дата|подпись|לקוח|תאריך|פרויקט|גיליון|אדריכל)\b"
)
DUPLICATE_IOU = 0.95
REASONS = frozenset("missing merged split duplicate clipped association".split())


def page_layers(image, size):
    import cv2
    import numpy as np

    gray = cv2.imdecode(np.frombuffer(image, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        raise ValueError("invalid page image")
    w, h = size
    if gray.shape != (h, w):
        gray = cv2.resize(gray, (w, h))
    return gray, cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]


def sample(ink, b):
    l, t, r, d = b
    return ink[max(0, t) : d, max(0, l) : r]


def gutter(ink, a, b, *, clear=2):
    """A white gutter must separate two substantial regions, along either axis."""
    for k in (0, 1):
        left, right = sorted((a, b), key=lambda x: x[k])
        if left[k + 2] + 3 >= right[k]:
            continue
        lo, hi = max(a[1 - k], b[1 - k]), min(a[3 - k], b[3 - k])
        if hi - lo < 8:
            continue
        rect = (left[2], lo, right[0], hi) if k == 0 else (lo, left[3], hi, right[1])
        strip = sample(ink, rect)
        if strip.size and (strip.mean(axis=k) < 2).sum() >= clear:
            return True
    return False


def continuing(segments, a, b):
    """Look for actual strokes crossing both interiors, not touching rectangles."""

    def hits(s, rect):
        import cv2

        x, y, u, v = rect
        if u - x < 9 or v - y < 9:
            return False
        return cv2.clipLine((x + 3, y + 3, u - x - 6, v - y - 6), tuple(s[:2]), tuple(s[2:]))[0]

    return sum(1 for s in segments if hits(s, a) and hits(s, b)) >= 2


def linework(ink):
    import cv2

    lines = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(ink)[0]
    if lines is None:
        return []
    return [
        [round(float(v)) for v in row]
        for row in lines.reshape((-1, 4))
        if max(abs(row[2] - row[0]), abs(row[3] - row[1])) >= 18
    ]


def unresolved_labels(ink, page, views):
    """Two transverse ticks plus a long dimension stroke with no text between them."""
    import cv2

    result = []
    ticks = defaultdict(list)
    for a, b, c, d in page["vectors"]:
        if 3 <= min(abs(c-a), abs(d-b)) and max(abs(c-a), abs(d-b)) <= 24:
            for x, y in ((a, b), (c, d)):
                ticks[x // 8, y // 8].append((x, y))

    def tick_at(x, y):
        return any(
            abs(x - a) < 4 and abs(y - b) < 4
            for i in range((x - 3) // 8, (x + 3) // 8 + 1)
            for j in range((y - 3) // 8, (y + 3) // 8 + 1)
            for a, b in ticks.get((i, j), ())
        )

    for s in page["vectors"]:
        x, y, u, v = s
        if min(abs(u - x), abs(y - v)) > 2 or max(abs(x - u), abs(y - v)) < 35:
            continue
        if not any(
            inside(((x + u) / 2, (y + v) / 2), r["bbox"])
            and r["t"] not in ("title_block", "text_notes", "specification_table")
            for r in views
        ):
            continue
        if not (tick_at(x, y) and tick_at(u, v)):
            continue
        w, h = page["size"]
        pad = max(12, round(min(w, h) * 0.013))
        box = (
            max(0, min(x, u) - pad),
            max(0, min(y, v) - pad),
            min(w, max(x, u) + pad),
            min(h, max(y, v) + pad),
        )
        if any(r["box"] and intersection(box, r["box"]) for r in page["ev"]):
            continue
        crop = sample(ink, box)
        if crop.size:
            stats = cv2.connectedComponentsWithStats(crop)[2][1:]
            if sum(3 <= min(a, b) and 6 <= max(a, b) <= pad * 2 for _, _, a, b, _ in stats) >= 2:
                result.append(dict(page_number=page["p"], bbox=rectangle(box)))
    return result


def _duplicate(a, b):
    """Classify a same-sheet pair. A shared label alone never proves duplication."""
    same_type = a["t"] == b["t"]
    identical = a["core_bbox"] == b["core_bbox"] and a["bbox"] == b["bbox"]
    if not same_type and not (identical and a["t"] in PRODUCT and b["t"] in PRODUCT):
        return None
    overlap = iou(a["core_bbox"], b["core_bbox"])
    if overlap < DUPLICATE_IOU:
        return None
    if set(a.get("mods", ())) == set(b.get("mods", ())):
        if same_type and identical:
            return "exact_duplicate"
        if (iou(a["bbox"], b["bbox"]) >= DUPLICATE_IOU
                and (a.get("ev") or a.get("cr"))
                and a.get("ev") == b.get("ev") and a.get("cr") == b.get("cr")):
            return "same_content_duplicate"
    # A nearly identical core with different margins may need verification.
    return "review" if same_type and overlap > .97 else None


def _covered_container(candidate, cards, ink, signals=()):
    """None for a simple region, otherwise check the uncovered PDF raster."""
    if not any(kind == "pdf" for kind, _ in candidate.get("sources", ())):
        return None
    b = candidate["box"]
    children = [v["bbox"] for v in cards if inside(center(v["core_bbox"]), b)]
    if len(children) < 2:
        return None
    rest = sample(ink,b).copy()
    for x,y,u,d in children:
        rest[max(0,y-b[1]):max(0,d-b[1]),max(0,x-b[0]):max(0,u-b[0])] = 0
    if not rest.any():
        return True
    import cv2

    # Ignore specks left along raster edges. A connected shape in a gap
    # must still be reviewed even if the model didn't mention the backdrop.
    contours, _ = cv2.findContours(rest, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if min(w, h) < 4:
            continue
        point = (b[0] + x + w / 2, b[1] + y + h / 2)
        if not any(reason in {"association", "clipped"} and inside(point, box)
                   for reason, box, _, _ in signals):
            return False
    return True


def blank_core(gray, card):
    if card["t"] in {"material_sample", "render", "photograph"}:
        return False
    region = sample(gray, card["core_bbox"])
    return bool(region.size and region.min() >= 253)


def merge_duplicates(cards, page, protected=(), *, exact_only=False):
    """Before refinement only collapse exact copies. Later compare local evidence too."""
    if len(cards) < 2:
        return []
    if not exact_only:
        locate(cards, page)
    kept, fixes = [], []
    for i, v in enumerate(cards):
        for j, first in enumerate(kept):
            if id(first) in protected or id(v) in protected:
                continue
            reason = _duplicate(first, v)
            if reason == "exact_duplicate":
                fixes.append(dict(index=i, kept=j, reason=reason, before=v["core_bbox"]))
                break
            if exact_only or reason != "same_content_duplicate":
                continue
            box = list(union([first["bbox"], v["bbox"]]))
            # A rectangular union must not introduce a previously unrelated label.
            if any(r["box"] and inside(center(r["box"]), box) and r["id"] not in v["ev"]
                   for r in page["ev"]):
                continue
            fixes.append(dict(reason=reason, index=i, kept=j, types=[first["t"], v["t"]],
                              before=[first["bbox"], v["bbox"]], after=box))
            first["bbox"] = box
            first["core_bbox"] = list(union([first["core_bbox"], v["core_bbox"]]))
            break
        else:
            kept.append(v)
    if fixes:
        cards[:] = kept
        if not exact_only:
            locate(cards, page)
    return fixes


def _finish_label_edges(cards, ev, gaps):
    """Complete a lone edge label or several rounding overruns, without taking new evidence."""
    repairs = []
    for i, card in enumerate(cards):
        b = card["bbox"]
        partial = [k for k in card["ev"] if ev[k]["box"]
                   and intersection(ev[k]["box"], b) < area(ev[k]["box"])]
        if not partial:
            continue
        boxes = [ev[key]["box"] for key in partial]
        if len(partial) > 1 and not all(near_contains(b, q) for q in boxes):
            continue
        if not all(inside(center(q), b) for q in boxes):
            continue
        grown = list(union([b, *boxes]))

        def captures(rect, new=grown, old=b):
            return intersection(rect, new) > intersection(rect, old)

        if any(any(intersection(q, other["bbox"]) for q in boxes) or captures(other["core_bbox"])
               for other in cards if other is not card):
            continue
        if any(k not in partial and w["box"] and captures(w["box"]) for k, w in ev.items()):
            continue
        if any(captures(rect) for rect in gaps):
            continue
        repairs.append(dict(reason="label_edge", index=i, ref=partial[0], refs=partial, before=b, after=grown))
        card["bbox"] = grown
    return repairs


def _text_only(region):
    sources = region.get("sources", ())
    return bool(sources) and all(kind == "fusion_text_cluster" for kind, _ in sources)


def _resolve_candidates(sheet, page, signals, gaps, notes, repairs):
    """Route text to its existing view only when the page shows no independent marks there."""
    cards = sheet["islands"]
    excluded = {row["region_id"] for row in sheet["excluded"]}
    routed = []
    for reason, b, indices, refs in signals:
        if reason != "missing" or not refs or any(intersection(b, q) for q in (*gaps, *notes)):
            routed.append((reason, b, indices, refs))
            continue
        stamp = any(v["t"] == "title_block" and near_contains(v["core_bbox"], b)
                    for v in cards)
        text = all(_text_only(page["cr"][key]) for key in refs)
        if not stamp and not text:
            routed.append((reason, b, indices, refs))
            continue
        words = [r["box"] for r in page["ev"] if r["box"] and inside(center(r["box"]), b)]
        covered = words and all(any(intersection(q, v["bbox"]) == area(q) for v in cards) for q in words)
        owners = {i for i, v in enumerate(cards) if intersection(b, v["core_bbox"])}
        if not stamp and not covered:
            # An OCR cluster is a search hint. Its artificial padding can move its centre
            # outside the one view it touches. Preserve the signal as a boundary check.
            if owners:
                # Keep the actual readings in scope. A synthetic box around numbers
                # must not force the model to invent a view or stretch to its padding.
                for key in sorted(refs):
                    if key not in excluded and not any(key in v["cr"] for v in cards):
                        sheet["excluded"].append(dict(region_id=key, why="Text padding, readings checked with adjacent view"))
                        excluded.add(key)
                routed.append(("association", b, owners, set()))
            else:
                routed.append((reason, b, indices, refs))
            continue
        for key in sorted(refs):
            if key not in excluded and not any(key in v["cr"] for v in cards):
                sheet["excluded"].append(dict(region_id=key, why="Already represented within existing boxes"))
                excluded.add(key)
        repairs.append(dict(reason="covered_stamp" if stamp else "covered_text", refs=sorted(refs)))
    return routed


def text_scope(zone, page, gaps):
    """A text hint alone can warrant a note, not a new graphic depiction."""
    return bool(zone["cr"] and not zone["indices"]
                and all(_text_only(page["cr"][k]) for k in zone["cr"])
                and not any(intersection(zone["box"], b) for b in gaps))


def _one_gap(signals, gaps):
    """Join two missing reports only when they point to the same unique uncovered contour."""
    linked = {}
    result = []
    for signal in signals:
        reason, b, indices, refs = signal
        local = [g for g in gaps if intersection(g, b)] if reason == "missing" and not indices else []
        if len(local) == 1 and inside(center(local[0]), b):
            g = local[0]
            if g in linked:
                j = linked[g]
                _, old, _, keys = result[j]
                full = tuple(union([b, old]))
                if bool(keys) != bool(refs) and near_contains(full, g):
                    result[j] = (reason, full, set(), keys | refs)
                    continue
            linked[g] = len(result)
        result.append(signal)
    return result


def _text_copies(cards, page, gray, repairs):
    """Remove a view copied from OCR padding only after proving its print is redundant."""
    for i in reversed(range(len(cards))):
        v = cards[i]
        core, b = v["core_bbox"], v["bbox"]
        if v["t"] not in PRODUCT or "reference" in v.get("mods", ()):
            continue
        hints = [page["cr"][key] for key in v["cr"]]
        if not any(_text_only(q) and iou(core, q["box"]) >= 0.95 for q in hints):
            continue
        if any(not _text_only(q) and inside(center(q["box"]), core) for q in hints):
            continue
        for j, c in enumerate(cards):
            other = c["bbox"]
            if i == j or not intersection(b, other) or area(core) >= area(c["core_bbox"]):
                continue
            graphics = [page["cr"][k]["box"] for k in c["cr"] if not _text_only(page["cr"][k])]
            # A real detail is possible. Require a synthetic padding box
            # spanning parts of two independent, already represented views.
            if not any(
                not intersection(q, r) and intersection(core, q) and intersection(core, r)
                for q, r in combinations(graphics, 2)
            ):
                continue
            # Require actual blank paper outside a larger depiction. Never
            # suppress an inset drawing just because its rectangle is nested.
            if intersection(b, other) == area(b):
                continue
            x, y, u, d = b
            outside = gray[y:d, x:u] < 230
            l, t, r, h = other
            outside[max(0, t - y) : max(0, h - y), max(0, l - x) : max(0, r - x)] = False
            if outside.any():
                continue
            labels = [r["box"] for r in page["ev"] if r["id"] in v["ev"]]
            if not labels or any(not inside(center(q), other) for q in labels):
                continue
            new = list(union([other, *labels]))
            if max(abs(a - z) for a, z in zip(new, other)) > min(thickness(q) for q in labels):
                continue
            if any(
                intersection(new, k["core_bbox"]) > intersection(other, k["core_bbox"])
                for k in cards
                if k is not v
            ):
                continue
            c["bbox"] = new
            cards.pop(i)
            repairs.append(dict(index=i, reason="redundant_ocr_cluster", before=b, after=new))
            locate(cards, page)
            break


def _finish_leaders(cards, page, gaps, repairs):
    """Follow a printed line from the core to its endpoint just outside the envelope."""
    if not page["vectors"]:
        return
    changed = False
    for i, v in enumerate(cards):
        b, core = v["bbox"], v["core_bbox"]
        # Same-page graphics corroborate the endpoint. They do not set the edge.
        hints = [page["cr"][r]["box"] for r in v["cr"] if not _text_only(page["cr"][r])]
        if not hints or all(intersection(q, b) == area(q) for q in hints):
            continue
        protected = [t["core_bbox"] for t in cards if t is not v] + list(gaps)
        new = b
        for seg in page["vectors"]:
            a, tip = seg[:2], seg[2:]
            if not inside(a, core):
                a, tip = tip, a
            if not inside(a, core) or inside(tip, b) or not any(inside(tip, q) for q in hints):
                continue
            if any(tip[k] < b[k] - GAP or tip[k] > b[k + 2] + GAP for k in (0, 1)):
                continue
            rect = list(union([new, [*tip, *tip]]))
            if any(intersection(rect, q) > intersection(b, q) for q in protected):
                continue
            if any(
                r["box"]
                and intersection(rect, r["box"]) > intersection(b, r["box"])
                and not inside(center(r["box"]), b)
                for r in page["ev"]
            ):
                continue
            new = rect
        if new != b:
            changed = True
            v["bbox"] = new
            repairs.append(dict(index=i, reason="leader_tip", before=b, after=new))
    if changed:
        locate(cards, page)


def _visible_overrun(segment, b, q, step):
    """A stroke end inside the local rounding band is weak evidence of clipping."""
    for a, tip in ((segment[:2],segment[2:]),(segment[2:],segment[:2])):
        if inside(a,b) and inside(tip,q):
            if any(max(b[k] - tip[k], tip[k] - b[k+2]) >
                   max(step[k], edge_slack(min(b[k+2] - b[k], q[k+2] - q[k]))) for k in (0,1)):
                return True
    return False


def inspect_sheet(sheet, page, image, *, issues=None, input_size=None, outlines=(), note_frames=None, annotations=None, separators=None):
    validate(sheet, page)
    cards = sheet["islands"]
    ev = {r["id"]: r for r in page["ev"]}
    candidates = {k: v["box"] for k, v in page["cr"].items()}
    gray, ink = page_layers(image, page["size"])
    step = tuple(n / m for n,m in zip(page["size"], input_size)) if input_size else (0, 0)
    segments = page["vectors"]
    if not native_linework(sheet, page, outlines):
        segments = segments + linework(ink)
    signals = []
    merged, notes = set(), []
    repairs = merge_duplicates(cards, page, exact_only=True)
    repairs.extend(refine(cards, page, ink, segments, gray, merged=merged, note_frames=notes))
    merged_ids = {id(cards[i]) for i in merged}
    repairs.extend(merge_duplicates(cards, page, merged_ids))

    def issue(reason, b, indices=(), refs=()):
        assert reason in REASONS
        signals.append((reason, tuple(b), set(indices), set(refs)))

    # Do not let a white core keep an unrelated reading or claim a source.
    if gray.min() < 245:
        for i in reversed(range(len(cards))):
            if blank_core(gray, cards[i]):
                repairs.append(dict(index=i, reason="empty_core", before=cards[i]["core_bbox"]))
                cards.pop(i)
    gaps = layout_gaps(sheet, outlines)
    repairs.extend(complete_views(cards, page, gaps, issue))
    # Otsu on a page with photos drops fine, pale dimensions. Use the
    # grayscale image already in the page coordinate frame for growth.
    fine = gray < 230
    extensions, pending, suspect = grow_envelopes(cards, page, (*gaps, *notes), fine)
    repairs.extend(extensions)
    # Resolve crossing labels only after duplicated margins have been separated.
    edge_fixes = _finish_label_edges(cards, ev, (*gaps, *notes))
    if edge_fixes:
        repairs.extend(edge_fixes)
        locate(cards, page)
    _text_copies(cards, page, gray, repairs)
    _finish_leaders(cards, page, (*gaps,*notes), repairs)
    ignore = {r["id"] for r in suspect}
    if suspect:
        repairs.append(dict(reason="unreliable_label_geometry", refs=sorted(ignore)))
    if annotations is not None:
        annotations.extend(pending)
        ignore.update(r["id"] for _, _, group in pending for r in group)
    claimed = {k for v in cards for k in v["cr"]}

    def represented(ref):
        # Provider regions are hints. An uncovered page outline still needs a decision.
        q = candidates[ref]
        return covered(q, cards) or (
            any(near_contains(v["bbox"], q) for v in cards)
            and not any(intersection(g, q) for g in gaps)
        )

    disputed = set()
    kept = []
    for row in sheet["excluded"]:
        ref = row["region_id"]
        if ref in claimed:
            if issues is not None:
                issues.append(dict(p=page["p"], cr=ref, reason="covered_and_excluded"))
            if represented(ref):
                repairs.append(dict(reason="embedded_graphic", refs=[ref]))
                continue
            disputed.add(ref)
        else:
            kept.append(row)
    sheet["excluded"] = kept
    missing_refs = set(validate(sheet, page))
    for ref in sorted(missing_refs):
        region = page["cr"][ref]
        parent = region.get("embedded_in")
        if parent in missing_refs:
            issue("missing", candidates[parent], refs=[parent, ref])
        elif region.get("margin_asset") and any(v["t"] == "title_block" for v in cards):
            # A detached brand mark is not a second title panel. Keep its
            # source and explicit disposition without inventing a new island.
            sheet["excluded"].append(dict(region_id=ref, why="Repeated PDF margin graphic outside the title panel"))
        else:
            issue("missing", candidates[ref], refs=[ref])
    for row in sheet["excluded"]:
        ref = row["region_id"]
        b = candidates[ref]
        region = page["cr"][ref]
        if (region.get("margin_asset") and any(v["t"] == "title_block" for v in cards)
                or region.get("embedded_in") in missing_refs):
            continue
        tile = sample(ink, b)
        if (
            tile.size
            and 0.02 < tile.mean() / 255 < 0.98
            and not any(intersection(v["core_bbox"], b) > 0.7 * area(b) for v in cards)
            and not _covered_container(page["cr"][ref], cards, ink)
        ):
            issue("missing", b, refs=[ref])
    # A serialized stamp can cover a single OCR row, bypassing the field cluster below.
    # Ask the existing verification pass about any unresolved table or mixed boundary.
    for row in ev.values():
        if not (q := row["box"]) or not table_reading(row):
            continue
        if any(v["t"] in {"title_block", "specification_table", "legend"} and near_contains(v["bbox"], q)
               for v in cards):
            continue
        mixed = [i for i, v in enumerate(cards)
                 if intersection(q, v["bbox"]) and v["t"] not in {"title_block", "specification_table", "legend"}
                 and not near_contains(q, v["core_bbox"])]
        if mixed:
            issue("merged", q, mixed)
        elif not covered(q, cards) and sample(ink, q).any():
            issue("missing", q)
    fields = [(r["box"], m[0].casefold()) for r in ev.values()
              if r["box"] and (m := FIELD.search(r["text"]))]
    unstamped = [(b, name) for b, name in fields if not any(
        inside(center(b), v["bbox"]) for v in cards if v["t"] == "title_block")]
    outside = [b for b, _ in unstamped]
    # Repeated mentions of one field inside illustrated instructions
    # are not independent evidence of another title panel.
    if len(outside) >= 3 and (len({name for _,name in unstamped}) > 1
                              or not all(covered(b, cards) for b in outside)):
        cluster = union(outside)
        if (
            sum(
                intersection(cluster, (min(x, u), min(y, v), max(x, u) + 1, max(y, v) + 1)) > 0
                for x, y, u, v in segments
                if (abs(u-x) <= 2 or abs(v-y) <= 2)
                and max(abs(u-x), abs(v-y)) >= .5 * min(cluster[2]-cluster[0], cluster[3]-cluster[1])
            )
            >= 3
        ):
            stamps = [i for i, v in enumerate(cards) if v["t"] == "title_block" and
                      min(cluster[2],v["bbox"][2]) > max(cluster[0],v["bbox"][0])]
            issue("clipped" if len(stamps)==1 else "missing", cluster, stamps if len(stamps)==1 else ())
    linked = defaultdict(list)
    heights = [min(q[2] - q[0], q[3] - q[1]) for r in ev.values() if (q := r["box"])]
    gap_width = max(2, round(median(heights))) if heights else 2
    for i, card in enumerate(cards):
        b, c = card["bbox"], card["core_bbox"]
        for r in card["ev"]:
            linked[r].append(i)
        if intersection(c, b) < area(c):
            outer = union([c, b])
            if intersection(c, b):
                repairs.append(dict(index=i, before=b, after=outer))
                card["bbox"] = b = list(outer)
            else:
                issue("clipped", outer, [i])
        assigned = [candidates[x] for x in card["cr"]]
        if id(card) in merged_ids:
            issue("merged", b, [i])
        graphic = [candidates[x] for x in card["cr"] if not _text_only(page["cr"][x])]
        for left, right in combinations(graphic, 2):
            if (
                not intersection(left, right)
                and gutter(ink, left, right, clear=gap_width)
                and all(
                    any(r["box"] and inside(center(r["box"]), q) for r in ev.values())
                    for q in (left, right)
                )
            ):
                issue("merged", b, [i])
                break
        for q in assigned:
            if not intersection(q, c) or area(q) > 2 * area(c):
                continue
            if any(_visible_overrun(s, b, q, step) for s in segments
                   if inside(s[:2], c) or inside(s[2:], c)):
                issue("clipped", union([b, q]), [i])
    for r in ev.values():
        q = r["box"]
        if not q or r["id"] in ignore or covered(q, cards):
            continue
        indices = linked[r["id"]]
        if len(indices) == 1 or (len(indices) > 1 and measurement(r["text"])):
            issue("association", q, indices)
        if not indices and not measurement(r["text"]) and any(ch.isalpha() for ch in r["text"]):
            if r["id"] in page.get("titles", ()) or r["text"].startswith("# "):
                if sample(ink, q).any():
                    issue("missing", q)
            continue
        if indices or not measurement(r["text"]) or any(inside(center(q), c["bbox"]) for c in cards):
            continue
        margin = max(GAP, 2 * thickness(q))
        close = [
            i
            for i, v in enumerate(cards)
            if intersection(
                q,
                [
                    v["bbox"][0] - margin,
                    v["bbox"][1] - margin,
                    v["bbox"][2] + margin,
                    v["bbox"][3] + margin,
                ],
            )
        ]
        # The endpoints of a dimension line can both lie outside its label.
        # A partial overlap of a number and a view is itself a clipping signal.
        import cv2

        x, y, u, v = map(round, q)
        if close and (
            any(intersection(q, cards[i]["bbox"]) for i in close)
            or any(cv2.clipLine((x, y, u - x + 1, v - y + 1), tuple(s[:2]), tuple(s[2:]))[0]
                   for s in segments)
        ):
            if annotations is not None and sample(gray, q).size and sample(gray, q).min() < 230:
                annotations.append((q, close, [r]))
            else:
                issue("association" if len(close) > 1 else "clipped", q, close)
    for (i, u), (j, v) in combinations(enumerate(cards), 2):
        a, b = u["core_bbox"], v["core_bbox"]
        if _duplicate(u,v):
            issue("duplicate", union([a, b]), [i, j])
        elif (
            role(u) == role(v) == "Product View"
            and not intersection(a, b)
            and not (u["ev"] and v["ev"])
            and not gutter(ink, a, b)
            and continuing(segments, a, b)
        ):
            issue("split", union([a, b]), [i, j])
    # A number already covered by a local conflict must not trigger a second
    # verification of the entire background image.
    for ref in sorted(claimed):
        if represented(ref):
            continue
        container = _covered_container(page["cr"][ref], cards, ink, signals)
        if container is False or (ref in disputed and container is None):
            issue("missing", candidates[ref], refs=[ref])
    # A real view can have no provider ID. Reuse a pending zone when it
    # already covers the gap, otherwise restrict review to the local marks.
    signals = _resolve_candidates(sheet, page, signals, gaps, notes, repairs)
    signals = _one_gap(signals, gaps)
    for b in notes:
        if covered(b, cards):
            continue
        # A partial elevation is reviewed with its framed labels in one scope.
        if any(reason == "clipped" and indices and refs and near_contains(box, b)
               for reason, box, indices, refs in signals):
            continue
        # A heading and its surrounding frame can be reported independently.
        # Keep the tighter conflict only when it accounts for every reading.
        if _same_heading(b, signals, page):
            continue
        if not any(reason == "missing" and near_contains(b, rect)
                   for reason, rect, _, _ in signals):
            issue("missing", b)
            if note_frames is not None:
                note_frames.append(b)
    for b in gaps:
        if any(kind in {"missing", "merged"} and inside(center(b), box)
               for kind, box, _, _ in signals):
            continue
        owners = [i for i, v in enumerate(cards) if inside(center(b), v["core_bbox"])]
        issue("merged" if owners else "missing", b, owners)
    if separators is not None:
        for reason, _, indices, _ in signals:
            if reason != "merged" or len(indices)!=1:
                continue
            i=next(iter(indices))
            b=cards[i]["bbox"]
            marks=[q for q in gaps if inside(center(q),b)]
            if len(marks)==2:
                for k in (0,1):
                    strip=clear_gutter(fine,b,*marks,k)
                    if strip:
                        separators[i]=(k,strip)
                        break
    if not signals and not annotations:
        repairs.extend(protect_edges(cards, gray, input_size))
    return signals, repairs, unresolved_labels(ink, page, cards)


def _same_heading(frame, signals, page):
    boxes = [r["box"] for r in page["ev"] if r["box"] and inside(center(r["box"]), frame)]
    return bool(boxes) and any(
        reason == "missing" and not indices and not refs
        and near_contains(frame, box)
        and all(inside(center(q), box) for q in boxes)
        for reason, box, indices, refs in signals
    )


def zones(sheet, page, signals, annotations=()):
    """Only an explicit signal authorizes editing an island. Candidate IDs are context."""
    groups = []
    for reason, b, indices, refs in signals:
        group = dict(box=b, indices=set(indices), refs=set(refs), reasons={reason})
        for match in list(groups):
            if match["indices"] & group["indices"] or (
                not indices and not match["indices"] and group["refs"] & match["refs"]
            ):
                groups.remove(match)
                group["box"] = union([group["box"], match["box"]])
                for k in ("indices", "refs", "reasons"):
                    group[k].update(match[k])
        groups.append(group)
    for n, g in enumerate(groups, 1):
        indices = sorted(g["indices"])
        for i in indices:
            v = sheet["islands"][i]
            g["refs"].update(v["cr"])
            g["box"] = union([g["box"], v["bbox"]])
        scope = {
            "p": page["p"],
            "islands": [sheet["islands"][i] for i in indices],
            "excluded": [x for x in sheet["excluded"] if x["region_id"] in g["refs"]],
        }
        yield dict(
            z=f"p{page['p']}z{n}",
            p=page["p"],
            indices=indices,
            box=g["box"],
            cr=sorted(g["refs"]),
            reasons=sorted(g["reasons"]),
            before=deepcopy(scope),
        )

    for n, (box, indices, rows) in enumerate(annotations, len(groups)+1):
        if covered(box, sheet["islands"]):
            continue
        yield dict(z=f"p{page['p']}z{n}", p=page["p"], indices=indices, box=box,
                   reasons=["association"], cr=[], annotation=[r["id"] for r in rows],
                   before=dict(p=page["p"], islands=[deepcopy(sheet["islands"][i]) for i in indices],
                               excluded=[]))


def unaccounted_drawing(page, ref, cards):
    """A statement alone cannot dismiss linework with its own printed measurements."""
    region = page["cr"][ref]
    if not any(k in {"mistral_graphic_region", "pdf"} for k, _ in region["sources"]):
        return False
    b = region["box"]
    labels = {
        tuple(r["box"]) for r in page["ev"]
        if r["box"] and inside(center(r["box"]), b) and measurement(r["text"])
    }
    return len(labels) >= 2 and any(
        inside((x, y), b) and inside((u, v), b)
        and max(abs(x-u), abs(y-v)) >= .1 * min(b[2]-b[0], b[3]-b[1])
        and not any(inside(((x+u)/2, (y+v)/2), v1["core_bbox"]) for v1 in cards)
        for x, y, u, v in page.get("vectors", ())
    )


def checked_patch(answer, target, page, outside):
    before = target["before"]["islands"]
    removed = set()
    for row in answer.get("removed", ()):
        index = row["index"]
        if (
            type(index) is not int
            or not 1 <= index <= len(before)
            or index in removed
            or not row["why"].strip()
        ):
            raise ValueError("invalid removal reason or index")
        removed.add(index)
    patch = deepcopy(answer["patch"])
    patch["islands"] = [enclose_core(v) for v in patch["islands"]]
    local = dict(page, cr={k: page["cr"][k] for k in target["cr"]}, ev=target["evidence"])
    # Use the exact ownership rule used by validate and locate. A provider
    # rectangle may extend beyond an otherwise complete corrected view.
    claimed = {ref for v in patch["islands"] for ref in graphic_refs(v, local)}
    patch["excluded"] = [
        row for row in patch["excluded"] if row["region_id"] not in claimed
    ]
    validate(patch, local, correction=True)
    after = patch["islands"]
    retained = [v for i, v in enumerate(before, 1) if i not in removed]
    if "gutter" in target:
        axis=target["axis"]
        mid=center(target["gutter"])[axis]
        cores=[c["core_bbox"] for c in after]
        if not (any(c[axis+2] <= mid for c in cores) and any(c[axis]>=mid for c in cores)):
            raise ValueError("split must put distinct drawing cores on opposite sides of the visible gutter")
        if any(not any(inside(center(q),c) for c in cores) for q in target["outlines"]):
            raise ValueError("split loses a marked drawing")
        finish_split(after,before[0]["bbox"],target["gutter"],axis,target["evidence"])
        validate(patch, local, correction=True)
    locate(after, page)
    if target.get("framed_note") and not any(
        v["t"]=="text_notes" and all(inside(center(r["box"]),v["bbox"])
            for r in target["evidence"] if r["box"] and inside(center(r["box"]),target["box"]))
        for v in after):
        raise ValueError("standalone framed instruction is not represented by a text note")
    if not removed and len(before) == len(after) and all(
        a["t"] == b["t"] and a["bbox"] == b["bbox"] and a["core_bbox"] == b["core_bbox"]
        and sorted(a.get("mods", ())) == sorted(b.get("mods", ()))
        for a,b in zip(before, after)
    ) and target["before"].get("excluded", []) == patch["excluded"]:
        raise ValueError("unchanged correction, return no_mistake or address the reported conflict")
    if set(target["reasons"]) <= {"association", "clipped"}:
        if removed or len(after) != len(before):
            raise ValueError("boundary correction changes island count")
        if any(a["t"] != b["t"] or sorted(a.get("mods", [])) != sorted(b.get("mods", []))
               for a, b in zip(before, after)):
            raise ValueError("boundary correction changes type")
    if len(after) < len(retained):
        raise ValueError("island removed without explanation")
    if after and target.get("raster"):
        from io import BytesIO
        from PIL import Image
        from agents.detection_coordinates import PixelMap
        with Image.open(BytesIO(target["raster"])) as raster:
            transform = PixelMap(page["size"], raster.size)
            gray = raster.convert("L")
            if gray.getextrema()[0] < 245:
                for v in after:
                    if v["t"] in {"material_sample", "render", "photograph"}:
                        continue
                    b = transform.box(v["core_bbox"], enclosing=True)
                    if gray.crop(b).getextrema()[0] >= 253:
                        raise ValueError("empty corrected core")
    if any(unaccounted_drawing(page, row["region_id"], after + outside) for row in patch["excluded"]):
        raise ValueError("correction discards a measured drawing")
    if before and not after and not patch["excluded"]:
        raise ValueError("empty correction discards existing evidence")
    for index in removed:
        old = before[index-1]["core_bbox"]
        if not any(intersection(old, v["core_bbox"]) >= .5 * min(area(old), area(v["core_bbox"]))
                   for v in after + outside) and any(
            unaccounted_drawing(page, ref, after + outside) for ref in before[index-1].get("cr", ())
        ):
            raise ValueError("removal loses a measured drawing")
    for original, replacement in zip(retained, after):
        a, b = original["core_bbox"], replacement["core_bbox"]
        if 2 * intersection(a, b) < min(area(a), area(b)):
            raise ValueError("correction loses original location")
    if {r for v in before for r in v["ev"]} - {r for v in after for r in v["ev"]}:
        raise ValueError("correction loses linked evidence")
    if {r["region_id"] for r in patch["excluded"]} & {r for v in outside for r in v["cr"]}:
        raise ValueError("correction excludes shared candidate")
    if target.get("text_only") and any(
        v["t"] not in {"heading", "legend", "cover", "sheet_index", "specification_table",
                       "text_notes", "title_block"} for v in after
    ):
        raise ValueError("text alone cannot create a graphic view")
    if target.get("framed_note") and not any(
        inside(center(target["box"]), v["core_bbox"]) for v in after + outside
    ):
        raise ValueError("framed note still uncovered")
    for v in after:
        if not before:
            # A partial crop of an existing drawing is not a new independent view.
            if any(intersection(v["core_bbox"], other["core_bbox"]) == area(v["core_bbox"])
                   and not any(inside(center(page["cr"][k]["box"]), v["core_bbox"])
                               for k in target["cr"] if not _text_only(page["cr"][k]))
                   for other in outside):
                raise ValueError("new core already inside existing view")
        if not intersection(target["box"], v["core_bbox"]):
            raise ValueError("out of scope correction")
        if any(_duplicate(other,v) for other in outside):
            raise ValueError("correction takes a neighboring island")
    return patch


def apply_checks(sheet, page, targets, answers, failures):
    """Apply each validated zone independently. Never infer deletion from an omission."""
    by_zone = {answer["z"]: answer for answer in answers}
    kept = dict(enumerate(sheet["islands"]))
    extra = []
    excluded = {row["region_id"]: row for row in sheet["excluded"]}
    for target in sorted(targets, key=lambda z: bool(z.get("annotation"))):
        answer = by_zone.get(target["z"])
        if answer is None:  # Transport or schema failure was recorded by the caller.
            continue
        try:
            if not answer["why"].strip():
                raise ValueError("no visual reason")
            if target.get("annotation"):
                if covered(target["box"], [*kept.values(), *extra]):
                    continue
                owner = answer.get("owner")
                if type(owner) is not int or not 1 <= owner <= len(target["indices"]):
                    raise ValueError("uncovered annotation needs the index of an existing view")
                i = target["indices"][owner-1]
                if i not in kept:
                    raise ValueError("annotation candidate changed in structural review")
                view = deepcopy(kept[i])
                b = view["bbox"]
                new = list(union([b, target["box"]]))
                if any(intersection(new, c["core_bbox"]) > intersection(b, c["core_bbox"])
                       for c in [*kept.values(), *extra]):
                    raise ValueError("annotation crosses another drawing")
                view["bbox"] = new
                locate([view], page)
                kept[i] = view
                continue
            if "owner" in answer:
                raise ValueError("owner only allowed for an annotation zone")
            if answer["action"] == "no_mistake":
                if target.get("framed_note") and not any(
                    intersection(v["bbox"], target["box"]) for v in sheet["islands"]
                ):
                    raise ValueError("framed text is outside every existing bbox on this page")
                if "missing" in target["reasons"] and any(
                    unaccounted_drawing(page, ref, sheet["islands"]) for ref in target["cr"]
                ):
                    raise ValueError("measured drawing still uncovered")
                if not target["indices"]:
                    for ref in target["cr"]:
                        if not any(ref in v["cr"] for v in sheet["islands"]):
                            excluded.setdefault(ref, dict(region_id=ref, why=answer["why"]))
                continue
            outside = [v for i, v in kept.items() if i not in target["indices"]] + extra
            patch = checked_patch(answer, target, page, outside)
        except ValueError as exc:
            failures.append(dict(p=page["p"], z=target["z"], reason=str(exc)))
            continue
        for i in target["indices"]:
            del kept[i]
        for ref in target["cr"]:
            excluded.pop(ref, None)
        extra.extend(patch["islands"])
        excluded.update((row["region_id"], row) for row in patch["excluded"])
    islands = [*kept.values(), *extra]
    claimed = {ref for v in islands for ref in v.get("cr", ())}
    return dict(p=sheet["p"], islands=islands,
                excluded=[item for key, item in excluded.items() if key not in claimed])
