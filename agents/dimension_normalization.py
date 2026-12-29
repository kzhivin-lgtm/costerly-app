"""7.2. Decide one document unit from supported readings and physical references."""

import math
import re
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from statistics import median

from agents import document_scale as ds
from agents.detection_page_fusion import valid
from agents.island_inventory import area, intersection
from use_cases.cycle_facts.units import LENGTH_FACTORS as FACTORS

NO = "unknown"
TOLERANCE = 0.05


def coverage(a, b):
    return intersection(a, b) / min(area(a), area(b))


PREFIX = re.compile(r"^((?:[a-z]+\s*=\s*)?)[≈~∼]\s*(?=\d)", re.IGNORECASE)


def exact_form(text):
    return PREFIX.sub(r"\1", str(text).strip(), count=1)


def printed_length(text, vocabulary):
    return ds.printed_reading(exact_form(text), vocabulary)


def parse(text, vocabulary):
    result = printed_length(str(text or ""), vocabulary)
    if result is None:
        return None
    value = Decimal(result[0].replace(",", "."))
    return (value, result[1]) if value > 0 else None


def millimetres(value, unit):
    with localcontext() as ctx:
        ctx.prec = max(ctx.prec, len(value.as_tuple().digits) + 4)
        text = format(value * FACTORS[unit], "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def score(length):
    return (
        100 * 2 ** (-(math.log(length / 1500, 3) ** 2))
        if length / 1500 > 0 and math.isfinite(length)
        else 0
    )


def plausibility(maxima):
    scores = (
        {
            u: median(score(float(v) * factor) for v in maxima.values())
            for u, factor in FACTORS.items()
        }
        if maxima
        else {}
    )
    ranked = sorted(scores, key=scores.get, reverse=True)
    if not ranked or not scores[ranked[0]] or scores[ranked[0]] < 2 * scores[ranked[1]]:
        return "unknown", scores
    return ranked[0], scores


def inventory(groups, readings, labels, parsed):
    """Common input for both candidates. A maximal supported reading is
    a proxy for the longest overall length, not proof that it spans the view.
    A native PDF label or another matching source at the same location
    supports a value. The separate OCR labels can corroborate, never vote.
    """
    locations = defaultdict(list)
    for r in readings + labels:
        b = valid(r.get("bbox"))
        val = parsed.get(r["fact_id"])
        if b and val and not val[1]:
            locations[r["page_number"], val[0]].append((r["source"], b))
    byid = {r["fact_id"]: r for r in readings}
    candidates = {}
    maxima = {}
    disputed = []
    for gid, members in groups.items():
        rows = []
        for i in members:
            f = byid[i]
            pair = parsed.get(i)
            box = valid(f.get("bbox"))
            if not pair or not box or pair[1]:
                continue
            value = pair[0]
            support = {
                src
                for src, b in locations[f["page_number"], value]
                if coverage(box, b) >= 0.5
            }
            if "native_pdf_text" not in support and len(support) < 2:
                continue
            rows.append((i, value))
        if rows:
            # A provider vote cannot settle a conflict with another supported
            # number at the same location. Retain such readings as evidence.
            ambiguous = {
                i
                for i, v in rows
                if any(
                    w != v
                    and coverage(valid(byid[i]["bbox"]), valid(byid[j]["bbox"])) >= 0.5
                    for j, w in rows
                )
            }
            disputed.extend(sorted(ambiguous))
            rows = [(i, v) for i, v in rows if i not in ambiguous]
        candidates[gid] = rows
        if rows:
            maxima[gid] = max(v for i, v in rows)
    return maxima, candidates, disputed


def local_scales(groups, readings):
    result = {}
    for gid in groups:
        matches = set()
        for row in readings:
            if gid not in row["island_ids"]:
                continue
            m = re.fullmatch(r"\s*1\s*:\s*([1-9]\d*(?:[.,]\d+)?)\s*", row["text"])
            if not m or not valid(row.get("bbox")):
                continue
            matches.add(float(m[1].replace(",", ".")))
        if len(matches) == 1:
            result[gid] = matches.pop()
    return result


def geometric_votes(rows, annotations, anchors, tolerance):
    """A scale must be explicit on the view. Compare absolute lengths in
    PDF points. Count each span once and never let a lone match decide.
    Ignore spans with conflicting values. Unknown if verified views disagree.
    """
    views = {}
    evidence = set()
    for gid, readings in rows.items():
        if gid not in annotations:
            continue
        parts = defaultdict(set)
        for i, value in readings:
            if anchors.get(i):
                parts[anchors[i][1]].add(value)
        votes = Counter()
        for span, vals in parts.items():
            if len(vals) != 1:
                continue
            displayed = math.dist(span.start, span.end) * 25.4 / 72 * annotations[gid]
            if displayed <= 0:
                continue
            raw = float(next(iter(vals)))
            for unit, multiplier in FACTORS.items():
                if raw > 0 and abs(displayed / (raw * multiplier) - 1) <= tolerance:
                    votes[unit] += 1
        reliable = {unit for unit, count in votes.items() if count >= 2}
        evidence.update(reliable)
        views[gid] = {
            "scale": annotations[gid],
            "distinct_intervals": len(parts),
            "votes": dict(votes),
            "verified": sorted(reliable),
        }
    return evidence, views


def document(maxima, views, pages):
    """Within a sheet use median plausibility, and at most one vector unit.
    Keep the prior twofold lead, with explicit conflict handling. All size
    estimates are scores, not calibrated probabilities."""
    grouped = defaultdict(dict)
    for gid, m in maxima.items():
        grouped[pages[gid]][gid] = m
    supported = defaultdict(set)
    for gid, item in views.items():
        supported[pages[gid]].update(item["verified"])
    ballots = {}
    votes = Counter()
    conflicts = []
    both = set()
    for p in sorted(set(grouped) | set(supported)):
        guess, scores = plausibility(grouped[p])
        vect = supported[p]
        if len(vect) > 1:
            conflicts.append(p)
            vote = NO
        elif vect:
            vote = next(iter(vect))
            if guess == vote:
                both.add(vote)
        else:
            vote = guess
        if vote != NO:
            votes[vote] += 1
        ballots[p] = {
            "sizes": guess,
            "scores": scores,
            "geometry": sorted(vect),
            "vote": vote,
        }
    if len(both) > 1:
        # Two units each independently corroborated by BOTH the stated
        # local scale and a decisive shape score are a genuine conflict.
        unit = NO
        why = "corroborated_conflict"
    elif votes:
        leader, number = votes.most_common(1)[0]
        opposition = sum(votes.values()) - number + len(conflicts)
        # One decisive size-only sheet in a multipage file needs another
        # independent sheet. A corroborated local scale can stand on its own.
        backed = any(d["geometry"] == [leader] for d in ballots.values())
        sufficient = backed or number >= 2 or len(set(pages.values())) == 1
        unit = leader if sufficient and number >= 2 * opposition else NO
        why = (
            "document_support"
            if unit != NO
            else ("insufficient_lead" if sufficient else "only_one_size_vote")
        )
    else:
        unit = NO
        why = "no_consensus"
    return {"unit": unit, "why": why, "ballots": ballots}


def unit_set(texts, vocabulary):
    """Explicit general declarations. A length with a suffix is not one.
    Use the shared vocabulary for the declared unit."""
    result = set()
    declaration = re.compile(
        r"(?im)^\s*(?:all\s+dimensions(?:\s+are)?\s+in|(?:все\s+)?размеры(?:\s+указаны)?\s+в|כל\s+המידות\s*ב)\s*[:=]?\s*([^\W\d_]+)\s*[.;]?\s*$"
    )
    for text in texts:
        for m in declaration.finditer(ds.dimension_digits(text).casefold()):
            key = m[1].casefold()
            if key in vocabulary:
                result.add(vocabulary[key])
    return result


def traced_to_lengths(q):
    """Only discount a prior profile when each indicated unit and page
    can be traced to localized measurement readings. Keep unresolved
    document-level cues in the old path, including explicit conflicts."""
    profile = q["initial"]
    units = set(profile.get("explicit_units") or (profile["unit"],))
    pages = set(profile.get("evidence_pages", ()))
    found = set()
    located = set()
    for f in q["ff"]:
        if not valid(f.get("bbox")) or f.get("coordinate_basis") == "unlocalized":
            continue
        if f["page_number"] not in pages:
            continue
        item = q["parsed"].get(f["fact_id"])
        if item and item[1] in units:
            found.add(item[1])
            located.add(f["page_number"])
    return bool(pages and found == units and located == pages)


def vector_data(q):
    return geometric_votes(q["rows"], q["scales"], q["anchors"], TOLERANCE)[1]


def calibrated(q):
    """Where possible measure mm per PDF point directly, per view.
    A local suffix still applies only to the label carrying it. Two
    different, corroborated spans must give consistent physical scales.
    Do not propagate calibration from a different view or assert that
    declared units of local lengths must equal the bare unit."""
    probes = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    raw = {r["fact_id"]: r for r in q["ff"]}
    for g, ids in q["groups"].items():
        for i in ids:
            f = raw[i]
            p = q["parsed"].get(i)
            if not p or not p[1] or not q["anchors"].get(i):
                continue
            span = q["anchors"][i][1]
            if span.start == span.end:
                continue
            val = p[0] * FACTORS[p[1]]
            probes[g][span][val].add(f["source"])
    corrections = {}
    disputed = []
    for g, observed in probes.items():
        ratios = []
        for span, values in observed.items():
            if len(values) != 1:
                continue
            val, providers = next(iter(values.items()))
            if "native_pdf_text" not in providers and len(providers) < 2:
                continue
            ratios.append(float(val) / math.dist(span.start, span.end))
        if len(ratios) < 2:
            continue
        scale = median(ratios)
        if min(ratios) <= 0 or max(ratios) / min(ratios) - 1 > TOLERANCE:
            disputed.append(g)
            continue
        # Only disjoint unmarked spans can confirm the default.
        rows = [
            (i, num)
            for i, num in q["rows"][g]
            if q["anchors"].get(i) and q["anchors"][i][1] not in observed
        ]
        effective = scale * 72 / 25.4
        units, records = geometric_votes(
            {g: rows}, {g: effective}, q["anchors"], TOLERANCE
        )
        if len(units) == 1:
            corrections[g] = {
                "known": len(ratios),
                "unit": next(iter(units)),
                "effective": round(effective, 4),
                "indicated": q["scales"].get(g),
                "matched": records[g],
            }
    return corrections, disputed


def select(q, headers, vocabulary):
    declaration = unit_set(headers, vocabulary)
    if declaration:
        unit = next(iter(declaration)) if len(declaration) == 1 else NO
        return {"unit": unit, "path": "general_declaration"}
    if q["initial"]["status"] != "no_explicit_document_unit" and not traced_to_lengths(
        q
    ):
        return {"unit": q["initial"]["unit"], "path": "prior_profile"}
    views = vector_data(q)
    corrected, disputed = calibrated(q)
    for g in disputed:
        views.pop(g, None)
    for g, proof in corrected.items():
        views[g] = proof["matched"]
    x = document(q["maxima"], views, q["pages"])
    unit = x["unit"]
    path = x["why"]
    sizes = Counter(z["sizes"] for z in x["ballots"].values() if z["sizes"] != NO)
    geo = Counter(
        z["geometry"][0] for z in x["ballots"].values() if len(z["geometry"]) == 1
    )
    # A shared printing error can repeat on any number of pages. Several
    # dimensions on the same sheet still amount to at most one size vote.
    direct = Counter(z["unit"] for z in corrected.values())
    if len(direct) > 1 or (direct and unit != NO and unit not in direct):
        unit = NO
        path = "conflicting_physical_references"
    elif unit != NO and direct[unit]:
        path = "anchored_by_labelled_spans"
    elif (
        unit != NO
        and geo[unit]
        and not sizes[unit]
        and max(sizes.values(), default=0) >= 2
    ):
        unit = NO
        path = "shared_scale_disagreement"
    return {
        "unit": unit,
        "path": path,
        "geometry": dict(geo),
        "size": dict(sizes),
        "anchored": corrected,
        "disputed": disputed,
    }


def resolve(profile, groups, facts, labels, parsed, anchors, headers, vocabulary):
    # Coordinate OCR can corroborate a label. It never casts a separate vote.
    support = dict(parsed)
    labels = [
        dict(t, fact_id=f"coordinate-{i}")
        for i, t in enumerate(labels)
        if isinstance(t, dict) and valid(t.get("bbox")) and t.get("text")
    ]
    for t in labels:
        support[t["fact_id"]] = parse(t["text"], vocabulary)
    maxima, rows, disputed = inventory(groups, facts, labels, support)
    pages = {f["fact_id"]: f["page_number"] for f in facts}
    args = {
        "initial": profile,
        "groups": groups,
        "ff": facts,
        "parsed": parsed,
        "maxima": maxima,
        "rows": rows,
        "scales": local_scales(groups, facts),
        "anchors": anchors,
        "pages": {k: pages[ids[0]] for k, ids in groups.items() if ids},
    }
    decision = select(args, headers, vocabulary)
    if decision["path"] == "prior_profile":
        return profile
    return {
        "unit": decision["unit"],
        "status": "document_consensus",
        "reason": decision["path"],
        "evidence_pages": sorted(set(args["pages"].values())),
        "support": decision,
        "disputed_readings": disputed,
    }
