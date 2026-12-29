"""7.3. One source inventory per run. Later stages only change the coordinate frame."""

import itertools
import re
from collections import defaultdict
from dataclasses import dataclass
from math import hypot

from agents.detection_page_fusion import center, inside, rectangle, same, valid
from agents.dimension_geometry import bind_labels
from agents.dimension_normalization import coverage, millimetres, parse
from agents.dimension_normalization import resolve as resolve_unit
from agents.dimension_selection import select_labels, stamp_corrections
from agents.island_inventory import intersection
from use_cases.cycle_facts.references import dimension_token
from use_cases.cycle_facts.units import LENGTH_FACTORS


def norm(box, frame):
    x, y, r, b = valid(box)
    u, v, w, h = valid(frame)
    return rectangle(
        tuple(
            round(z, 6)
            for z in (
                (x - u) / (w - u),
                (y - v) / (h - v),
                (r - u) / (w - u),
                (b - v) / (h - v),
            )
        )
    )


def box_link(a, b, threshold):
    # Strong text agreement is page-local. Weak links also require a local
    # size test, actual overlap, and the candidate search window.
    A, B = a["box"], b["box"]
    if A == B:
        return (3, 1)
    if not intersection(A, B):
        return None
    ratio = coverage(A, B)
    if same(A, B):
        return (3, ratio)
    if any(
        max(A[i + 2] - A[i], B[i + 2] - B[i])
        > 3 * min(A[i + 2] - A[i], B[i + 2] - B[i])
        for i in (0, 1)
    ):
        return None
    if ratio >= 0.5 and all(
        abs(x - y) <= 0.5 * max(A[i + 2] - A[i], B[i + 2] - B[i])
        for i, (x, y) in enumerate(zip(center(A), center(B)))
    ):
        return (2, ratio)
    if (
        ratio >= 0.25
        and a["obs"]["value_mm"] == b["obs"]["value_mm"]
        and max(abs(x - y) for x, y in zip(a["pos"], b["pos"])) <= threshold
    ):
        return (1, ratio)
    return None


def resolve(v, lookup, anchors, threshold=0.02):
    cells = []
    tokens = []
    for idx, o in enumerate(v["occurrences"]):
        (sid,) = o["source_fact_ids"]
        a = anchors.get(sid)
        tokens.append(
            {
                "idx": idx,
                "obs": o,
                "sid": sid,
                "box": valid(lookup[sid]["bbox"]),
                "pos": center(valid(o["normalized_bbox"])),
                "anchor": a[1] if a else None,
                "source": lookup[sid]["source"],
            }
        )
    ordered = sorted(
        tokens,
        key=lambda r: (r["anchor"] is None, r["source"] != "native_pdf_text", r["sid"]),
    )
    for row in ordered:
        matches = []
        for i, cell in enumerate(cells):
            if row["anchor"] and cell["anchor"]:
                if row["anchor"] == cell["anchor"]:
                    matches.append(((4, 1), i))
                continue
            # Do not propagate a weak link through an OCR chain.
            if row["obs"]["value_mm"] != cell["first"]["obs"]["value_mm"]:
                continue
            evidence = box_link(row, cell["first"], threshold)
            if evidence:
                matches.append((evidence, i))
        matches.sort(reverse=True)
        if matches and (len(matches) == 1 or matches[0][0] > matches[1][0]):
            _, i = matches[0]
            cells[i]["tokens"].append(row)

        else:
            cells.append({"first": row, "anchor": row["anchor"], "tokens": [row]})
    cells = alternatives(pair_shifted_sources(cells), threshold)
    packed = []
    for slot, cell in enumerate(cells, 1):
        values = defaultdict(list)
        for tok in cell["tokens"]:
            values[tok["obs"]["value_mm"]].append(tok)
        for vals in values.values():
            ordered = sorted(vals, key=lambda r: r["idx"])
            packed.append(
                (
                    ordered[0]["idx"],
                    dict(
                        ordered[0]["obs"],
                        source_fact_ids=[r["sid"] for r in ordered],
                        ambiguity_key=f"{v['group_id']}:position:{slot}",
                    ),
                )
            )
    return dict(v, occurrences=[o for _, o in sorted(packed)])


def pair_shifted_sources(cells):
    # The earlier implementation missed non-overlapping copies with a
    # displaced OCR baseline. Use the label size, not the island extent.
    # Only allow reciprocal, unambiguous nearest partners of the same value.
    # Alternatives, repeated sources and conflicting intervals cannot join.
    buckets = defaultdict(list)
    for i, c in enumerate(cells):
        values = {t["obs"]["value_mm"] for t in c["tokens"]}
        if len(values) == 1:
            buckets[next(iter(values))].append(i)
    candidate = defaultdict(list)
    for ids in buckets.values():
        for i, j in itertools.combinations(ids, 2):
            a, b = cells[i], cells[j]
            if a["anchor"] is not None and b["anchor"] is not None:
                continue
            if {v["source"] for v in a["tokens"]} & {v["source"] for v in b["tokens"]}:
                continue
            x, y = a["first"]["box"], b["first"]["box"]
            lengths = [max(q[2] - q[0], q[3] - q[1]) for q in (x, y)]
            if max(lengths) > 2 * min(lengths):
                continue
            dx, dy = (abs(u - v) for u, v in zip(center(x), center(y)))
            radius = max(lengths)
            if min(dx, dy) > 0.5 * min(lengths) or max(dx, dy) > 1.5 * radius:
                continue
            metric = hypot(dx, dy)
            candidate[i].append((metric, j))
            candidate[j].append((metric, i))
    partner = {}
    for i, choices in candidate.items():
        choices.sort()
        if len(choices) == 1 or choices[0][0] < choices[1][0]:
            partner[i] = choices[0][1]
    removed = set()
    for i, j in partner.items():
        if i < j and partner.get(j) == i:
            cells[i]["tokens"].extend(cells[j]["tokens"])

            removed.add(j)
    return [c for i, c in enumerate(cells) if i not in removed]


def alternatives(cells, threshold):
    # Anchor the slot at the original interval, or at the first text box.
    # A displaced secondary OCR box may not consume a neighbouring label.
    out = []
    for c in cells:
        x = c["first"]
        matches = []
        for i, v in enumerate(out):
            if c["anchor"] and v["anchor"]:
                continue
            y = v["first"]
            if y["obs"]["value_mm"] == x["obs"]["value_mm"]:
                continue
            evidence = box_link(x, y, threshold)
            if evidence:
                matches.append((evidence, i))
        matches.sort(reverse=True)
        if matches and (len(matches) == 1 or matches[0][0] > matches[1][0]):
            out[matches[0][1]]["tokens"].extend(c["tokens"])
        else:
            out.append(c)
    return out


def suspects(inventory, log, anchors):
    """Candidates must be unique to one pair of distinct positions in the
    same view. Keep independent sources and the original OCR record."""
    found = {}
    for g in inventory:
        labels = []
        broad = []
        for obs in g["occurrences"]:
            refs = obs["source_fact_ids"]
            if len(refs) == 1:
                sid = refs[0]
                m = log[sid]
                split = re.fullmatch(r"(\d+)[,.](\d+)", m["original_text"].strip())
                if (
                    split
                    and m["source"] != "native_pdf_text"
                    and m["origin"] == "profile"
                ):
                    broad.append((sid, m, split.groups()))
            # Two independent providers must support both parts. Do not
            # count an additional box from the same provider as a new vote.
            groups = defaultdict(list)
            for i in refs:
                label = log[i]["original_text"].strip()
                if label.isdecimal():
                    groups[label].append(i)
            for label, ids in groups.items():
                if len({log[j]["source"] for j in ids}) >= 2:
                    labels.append((label, ids, obs["ambiguity_key"]))
        for sid, m, pair in broad:
            bb = valid(m["bbox"])
            candidates = []
            for label, ids, pos in labels:
                if label not in pair:
                    continue
                covered = [
                    i
                    for i in ids
                    if log[i]["page"] == m["page"]
                    and inside(center(valid(log[i]["bbox"])), bb)
                ]
                if len({log[i]["source"] for i in covered}) < 2:
                    continue
                candidates.append((label, covered, pos))
            if len(candidates) != 2:
                continue
            (x, A, pa), (y, B, pb) = candidates
            if sorted((x, y)) != sorted(pair) or pa == pb:
                continue
            if any(
                intersection(valid(log[i]["bbox"]), valid(log[j]["bbox"])) > 0
                for i in A
                for j in B
            ):
                continue

            def bound(ids):
                spans = {anchors[i][1] for i in ids if anchors.get(i)}
                return next(iter(spans)) if len(spans) == 1 else None

            a, b = bound(A), bound(B)
            adjacent = bool(
                a
                and b
                and a != b
                and a.axis == b.axis
                and (a.end == b.start or b.end == a.start)
            )
            if adjacent:
                found[sid] = [A, B]
    return found


def read_positions(packs, unit, parsed, anchors):
    result = []
    ledger = {}
    for pkg in packs:
        gid = pkg["visual_group_id"]
        view = {"group_id": gid, "occurrences": [], "excluded": []}
        lookup = {r["fact_id"]: r for r in pkg["source_facts"]}
        for sid, f in sorted(
            lookup.items(), key=lambda p: int(p[0].removeprefix("SF"))
        ):
            value, local = parsed[sid]
            basis = local or unit
            if basis not in LENGTH_FACTORS:
                view["excluded"].append({"fact_id": sid, "reason": "unresolved_unit"})
                continue
            if value * LENGTH_FACTORS[basis] > 100000:
                view["excluded"].append(
                    {"fact_id": sid, "reason": "implausible_object_span"}
                )
                continue
            if not valid(f.get("bbox")) or not valid(pkg.get("bbox")):
                view["excluded"].append({"fact_id": sid, "reason": "invalid_fact_bbox"})
                continue
            if sid in ledger:
                raise ValueError("Duplicate physical dimension source")
            mm = millimetres(value, basis)
            text = f["text"]
            view["occurrences"].append(
                {
                    "value_mm": mm,
                    "unit_basis": basis,
                    "original_text": text,
                    "source_fact_ids": [sid],
                    "normalized_bbox": norm(f["bbox"], pkg["bbox"]),
                }
            )
            entry = ledger[sid] = {
                "page": f["page_number"],
                "bbox": f["bbox"],
                "original_text": text,
                "unit_basis": basis,
                "source": f["source"],
                "origin": "explicit" if local else "profile",
            }
            if qualifier := next((c for c in text if c in "≈~∼"), None):
                entry["qualifier"] = qualifier
            if anchors.get(sid):
                kind, span = anchors[sid]
                entry["span"] = {
                    "kind": kind,
                    "axis": span.axis,
                    "start": span.start,
                    "end": span.end,
                }
        result.append(resolve(view, lookup, anchors))
    joined = suspects(result, ledger, anchors)
    for row in result:
        kept = []
        for o in row["occurrences"]:
            sid = o["source_fact_ids"][0]
            if sid in joined:
                row["excluded"].append(
                    {"fact_id": sid, "reason": "joined_labels", "parts": joined[sid]}
                )
                continue
            kept.append(
                dict(
                    o,
                    occurrence_id=dimension_token(
                        row["group_id"], len(kept) + 1, namespace="source"
                    ),
                )
            )
        row["occurrences"] = kept
    return result, ledger


@dataclass(frozen=True)
class DimensionInventory:
    views: list
    locations: dict
    ledger: dict
    profile: dict
    corrections: dict
    exclusions: dict

    def project(self, frames, outlines, widths):
        result = []
        for original in self.views:
            key = original["group_id"]
            row = dict(original)
            if key in frames and frames[key] != self.locations[key]:
                row["occurrences"] = [
                    dict(
                        o,
                        normalized_bbox=norm(
                            self.ledger[o["source_fact_ids"][0]]["bbox"], frames[key]
                        ),
                    )
                    for o in original["occurrences"]
                ]
            if key in outlines:
                row["pixel_outline_px"] = list(outlines[key])
            if key in widths:
                row["pixel_horizontal_span_px"] = widths[key]
            result.append(row)
        return result


def prepare_dimensions(
    groups,
    facts,
    islands,
    evidence,
    initial,
    vocabulary,
    headers,
    sizes,
    read,
    package_builder,
):
    """Freeze eligible positions and all supporting sources before Membership."""
    parsed = {
        f["fact_id"]: pair for f in facts if (pair := parse(f["text"], vocabulary))
    }
    anchors, markers = bind_labels(
        (f for f in facts if f["fact_id"] in parsed), sizes, read
    )
    corrections = stamp_corrections(
        islands, evidence.get("vector_line_segments") or (), groups, facts, anchors
    )
    active = [g for g in groups if g["group_id"] not in corrections]
    packs, pv, clean, blocked = select_labels(
        active, facts, parsed, anchors, markers, package_builder
    )
    per_view = {
        p["visual_group_id"]: [r["fact_id"] for r in p["source_facts"]]
        for p in packs
        if p["visual_group_id"] in pv
    }
    profile = resolve_unit(
        initial,
        per_view,
        facts,
        evidence.get("numeric_labels") or (),
        parsed,
        anchors,
        headers,
        vocabulary,
    )
    views, ledger = read_positions(packs, profile["unit"], parsed, clean)
    return DimensionInventory(
        views,
        {p["visual_group_id"]: p["bbox"] for p in packs},
        ledger,
        profile,
        corrections,
        blocked,
    )
