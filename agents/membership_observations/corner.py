"""A confirmed joint can settle the group. Each source still needs proof."""

import cv2
import numpy as np

from .contract import MEDIA
from .joint import unique, valid
from .observations import (
    drawn_strip,
    local_instruction,
    measured_panels,
    panel_bank,
    schedule,
    strip_image,
)


def assess(ctx, ts, prior, readings, headings, groups, case, images, page_paths):
    cat = ctx["catalog"]
    evidence = {}
    actions = {}

    def add(s, target, why, refs):
        if s in prior and prior[s]["issued_answer"]:
            actions[s] = {
                "target": target,
                "rule": why,
                "refs": refs,
                "issued_answer": True,
            }

    # A local instruction can cite a remote example before Python knows
    # whether the example consists of one or several manufactured items.
    for s, hold in prior.items():
        if not hold["issued_answer"] or hold["rule"] != "printed reference":
            continue
        g = cat[s]
        if g["representation_kind"] == "text_notes":
            remote = unique(
                list({cat[t]["page_number"] for t in hold["refs"] if t in cat})
            )
            if remote not in headings or remote == g["page_number"]:
                continue
            mark = headings[remote][0]
            item = local_instruction(s, readings, cat, headings, groups, mark)
            if item:
                anchor, local, refs = item
                add(
                    s,
                    anchor,
                    "Local framed mirror instruction. Reference only to "
                    + mark.upper(),
                    refs,
                )
                evidence[s] = {
                    "local_mark": local,
                    "reference_mark": mark,
                    "refs": refs,
                }
    if not case:
        return actions, evidence
    page = case["page"]
    peers = case["views"]
    mark = case["mark"]
    specs = []
    for s, hold in prior.items():
        g = cat[s]
        if (
            hold["issued_answer"]
            and hold["rule"] == "printed reference"
            and g["page_number"] == page
            and g["representation_kind"] == "specification_table"
            and (entry := schedule(readings[s], mark))
        ):
            counts, ref = entry
            for u in peers:
                found = drawn_strip(page_paths, valid(cat[u]["bbox"]), counts)
                if found:
                    specs.append((s, u, found, counts, ref))
    strip = unique(specs)
    if strip:
        s, u, features, counts, ref = strip
        signature = "".join(x[1] for x in features)
        evidence[s] = {
            "counts": counts,
            "order": signature,
            "paths": [x[2] for x in features],
            "reading": ref,
        }
        add(
            s,
            u,
            "Unique matching decoration schedule for " + mark.upper(),
            [ref, signature],
        )
    templates = [
        (v, p) for v in peers if (p := measured_panels(ctx["provisional"].doc["q"][v]))
    ]
    for s, hold in prior.items():
        if (
            not hold["issued_answer"]
            or hold["rule"] != "pending views"
            or s not in images
            or cat[s]["representation_kind"] not in MEDIA
        ):
            continue
        if cat[s]["page_number"] != page or set(hold["refs"]) != set(peers):
            continue
        if not all(frozenset((s, t)) in ts.by_edge for t in peers):
            continue
        img = cv2.imdecode(np.frombuffer(images[s], np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            continue
        matches = []
        if strip and (coords := strip_image(img, signature)):
            matches.append(
                (
                    strip[1],
                    "Ordered decorative strip",
                    [signature],
                    {"column_xyy": coords},
                )
            )
        for t, (pattern, refs) in templates:
            if measured := panel_bank(img, pattern):
                matches.append(
                    (
                        t,
                        "Unequal reflective bays over repeated cabinet fronts",
                        refs,
                        measured,
                    )
                )
        if len(matches) == 1:
            anchor, why, refs, m = matches[0]
            evidence[s] = m
            add(s, anchor, why, refs)
    return actions, evidence


def apply_joint(answer, case):
    left, right = case["views"]
    plan = case["plan"]
    q = unique([r for r in answer["pair_decisions"] if r["pair_id"] == case["pair"]])
    if not q or q["verdict"] != "no_direct_link":
        raise ValueError("Cannot override a conflicting or missing comparison")
    # Use the measured Python proof without changing original observations.
    q.update(
        verdict="same_item_combined",
        first={
            "criterion": "Structural Continuity",
            "observation": f"The run ends on an inclined return in {plan} at {case['contact_pdf_pt']} on native paths {case['paths']}.",
            "witness_ids": [plan],
        },
        other=[
            {
                "criterion": "Dimensional Compatibility",
                "observation": f"Plan spans {case['widths']} in document units and the end depth {case['depth']} agree with the localized views.",
                "witness_ids": [plan],
            },
            {
                "criterion": "Documentary Relations",
                "observation": f"Plan calls {case['arrows']} point to these elevations under {case['mark']}.",
                "witness_ids": [plan],
            },
        ],
    )
    # A shared plan still has two directed pieces of evidence. Keep one
    # source-to-owner use once the two views belong to one group.
    changed = set()
    for record in answer["solo"] + answer["sources"]:
        key = record["group_id"]
        if key in {left, right, plan}:
            if record["status"] != "Need Review" or record["extra_owners"]:
                raise ValueError("Conflicting prior owner")
            record.update(
                status="Member",
                alternatives="",
                finding="Registered corner with two named elevations.",
            )
            if key == plan:
                record["extra_owners"] = [
                    {
                        "anchor": left,
                        "mark": "",
                        "witness": f"Distinct projection calls to {left} and {right} on one measured corner. {case['arrows']}",
                    }
                ]
            changed.add(key)
    if changed != {left, right, plan}:
        raise ValueError("Missing corner participant")
