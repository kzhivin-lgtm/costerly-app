"""Assign a measured use once and preserve an independent question on a second region."""

from .contract import GEO, MEDIA
from .joint import edge, unique
from .lettering import box, caption, tracing
from .local_images import (
    corners,
    foreground,
    lines,
    panel_matches,
    perspective_match,
    repeated_face,
    shelf_target,
    tier_match,
    triangles,
)
from .observations import measured_panels
from .recover import SECTION


def measure_image(gray):
    seg = lines(gray)
    tier = tier_match(seg, gray.shape)
    return {
        "shelves": tier,
        "foreground": foreground(seg, tier, gray.shape[1]) if tier else None,
        "detail": perspective_match(seg, gray.shape, triangles(seg, min(gray.shape))),
        "corners": list(corners(seg, gray.shape)),
    }


def describe(scope, ctx, base, media, rd, pages, pdf):
    cat = ctx["catalog"]
    ev = ctx["provisional"]
    dims = ev.doc["q"]

    gray = media.gray
    by_sheet = {cat[s]["page_number"] for s in scope}
    targets = sorted(
        u
        for u in base.owners
        if cat[u]["page_number"] in by_sheet
        and u in dims
        and u in media
        and gray(u) is not None
    )
    templates = {}
    for t in targets:
        templates[t] = {
            "shelves": shelf_target(gray(t), dims[t]),
            "face": repeated_face(dims[t]),
            "pattern": measured_panels(dims[t]),
        }
    facts = {}
    for s in sorted(scope):
        sheet = cat[s]["page_number"]
        typ = cat[s]["representation_kind"]
        if typ in SECTION:
            paths = pdf.paths(sheet)
            if not paths:
                continue
            shapes = caption(paths, box(s, cat))
            facts[s] = {
                "calls": {
                    t: p
                    for t in targets
                    if t in pages[sheet]
                    and (p := tracing(paths, shapes, box(t, cat), rd[t], dims[t]))
                }
            }
        elif s in media and typ in MEDIA | {"material_sample"} and gray(s) is not None:
            facts[s] = measure_image(gray(s))
    return facts, templates


def question(s, anchor, other, face, region):
    fractions = region["visible_divisions"]
    count = len(face["cells"])
    if len(fractions) == count - 1 or not fractions:
        return
    return {
        "affected_ids": [s],
        "source_ids": [s, anchor, other],
        "question": f"Does the foreground counter in {s} also depict {other}? Visible interior divisions beneath the top occur at {', '.join(f'{v:.0%}' for v in fractions)} of its width. The elevation shows {count} equal bays.",
        "alternatives": f"Keep the rear shelves with {anchor}. If the front agrees, also attach the foreground to {other}. Otherwise leave the front region as scene context. Do not merge these products.",
    }


def decide(inputs, ctx, ts, base, payload):
    cat = ctx["catalog"]
    rows = {r["task_id"]: r for r in payload["answers"] if r["task_id"] in ts.order}
    ev = ctx["provisional"]
    owners = base.owners
    facts, templates = inputs
    plans = {(link["source"], link["anchor"]) for link in base.links if link["anchor"]}
    actions = {}
    for s, info in facts.items():
        if (
            s not in rows
            or s not in ts.sources
            or s not in base.open_sources
            or not rows[s]["facts"]
        ):
            continue
        local = {
            t: x
            for t, x in templates.items()
            if cat[t]["page_number"] == cat[s]["page_number"] and t in owners
        }

        def allowed(t, s=s):
            token = ts.by_edge.get(frozenset([s, t]))
            if token and token not in rows:
                return False
            if any(edge(s, u) in base.hard for u in owners[t]):
                return False
            return not any(
                f["kind"] == "contradiction"
                for k in (s, token)
                if k in rows
                for f in rows[k]["facts"]
            )

        def supported(t, why, proof, s=s):
            if not allowed(t):
                return
            actions[s] = {"target": t, "rule": why, "evidence": proof, "question": None}

        if "calls" in info:
            target = unique(list(info["calls"]))
            if target in local:
                supported(
                    target,
                    "Caption outline matches the leader ending on the measured top edge",
                    info["calls"][target],
                )
            continue

        if info["shelves"] or info["detail"]:
            target = unique([u for u, k in local.items() if k["shelves"]])
            if not target:
                continue
            # Verify directly against a technical target. Never inherit from a photograph.
            if info["shelves"]:
                # A scene with another possible product cannot be marked complete
                # merely because the rear has a proof.
                front = info["foreground"]
                other = unique(
                    [
                        u
                        for u, k in local.items()
                        if k["face"] and owners[u] != owners[target]
                    ]
                )
                if not front or not other or not allowed(other):
                    continue
                if not all(
                    ts.by_edge.get(frozenset((s, u))) in rows for u in (target, other)
                ):
                    continue
                face = local[other]["face"]
                q = question(s, target, other, face, front)
                if not q:
                    continue
                supported(
                    target,
                    "Rear region only. Two tiers with repeated triangular dividers",
                    {
                        "image": info["shelves"],
                        "elevation": local[target]["shelves"],
                        "foreground": front,
                        "candidate": face,
                    },
                )
                if s in actions:
                    actions[s]["question"] = q
            elif cat[s]["representation_kind"] == "material_sample":
                supported(
                    target,
                    "Perspective shelf detail. Two adjacent triangular dividers land on the same receding rail",
                    {"image": info["detail"], "elevation": local[target]["shelves"]},
                )
            continue

        matches = []
        for c in info["corners"]:
            for u, k in local.items():
                if k["pattern"] and panel_matches(k["pattern"][0], c):
                    matches.append((u, k["pattern"], c))
        if not (candidate := unique(matches)):
            continue
        anchor, pattern, c = candidate
        # The second return is partially occluded. It must already be part
        # of a confirmed technical group supported by a separate plan.
        tri = unique(
            [
                p
                for p, t in plans
                if t in owners[anchor]
                and len(owners[anchor]) == 2
                and any(set(v) == set(owners[anchor]) | {p} for v in ev.doc["tri"])
            ]
        )
        if not tri or ts.by_edge.get(frozenset((s, anchor))) not in rows:
            continue
        supported(
            anchor,
            "Three measured openings on the front face and an adjoining return in the same plan",
            {"image": c, "pattern": pattern, "plan": tri},
        )
    return actions


def record_regions(ts, decisions, actions, proposals):
    for s, extra in actions.items():
        if extra["question"]:
            decisions["extra_questions"].append(extra["question"])
        e = extra["evidence"]
        token = ts.by_edge.get(frozenset((s, extra["target"])))
        if token:
            # Deliver just the measured witness to the resolver. The frozen
            # difference and nomination remain in the archive and audit.
            row = unique(
                [v for v in decisions["pair_decisions"] if v["pair_id"] == token]
            )
            if not row or row["verdict"] != "no_direct_link":
                raise ValueError("Conflicting region use")
            if "pattern" in e:
                bounds = [round(x) for x in e["image"]["bounds"]]
                text = f"Measured front boundaries at x={bounds} px fit the visible opening sequence {e['pattern'][0]} in document units. The right return meets both rails."
            else:
                ys = [round(r[1]) for r in e["image"]["rails"]]
                text = f"Rear shelf rails at y={ys} px frame two rows of triangular supports. The foreground is a separate question."
            row.update(
                first={"criterion": GEO, "observation": text, "witness_ids": []},
                other=[],
            )
        if "reading" in e:
            refs = [
                e["reading"],
                "paths " + str([e[k] for k in ("caption", "call", "leader", "ring")]),
                *e["top_and_span"],
            ]
        elif "plan" in e:
            refs = [e["plan"], *e["pattern"][1]]
        else:
            refs = e["elevation"]["chain"]
        proposals[s] = {
            "target": extra["target"],
            "rule": extra["rule"],
            "refs": refs,
            "issued_answer": True,
        }
