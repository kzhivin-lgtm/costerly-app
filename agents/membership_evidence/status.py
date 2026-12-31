"""Conditional island decisions after identity. Keep unsettled scope separate from exclusions."""

from collections import defaultdict
from dataclasses import asdict
from itertools import combinations

from agents.detection_page_fusion import valid

from .assembly import directions, parts
from .documentary import norm
from .ownership import claims_from, project
from .solo import AUX, classify, third
from .structure import edge


def scope(s, targets, calls, cat, groups, fields, readings):
    pages = {cat[v]["page_number"] for v in {s, *targets}}
    if len(pages) < 2 or len(targets) < 2 or any(len(fields.get(p, [])) != 1 for p in pages):
        return
    labels = {t: calls.get((s, t)) for t in targets}
    if not all(labels.values()) or len(set(labels.values())) != len(targets):
        return
    if any(a != s and t in targets for a, t in calls):
        return
    marks = {fields[p][0]["mark"] for p in pages}
    if len(marks) != 1 or None in marks:
        return
    mark = next(iter(marks))
    refs = {fields[p][0][key] for p in pages for key in ("label_ref", "value_ref")}
    if len(refs) != len(pages) * 2:
        return
    page = cat[s]["page_number"]
    known = {v["mark"] for rows in fields.values() for v in rows}
    x, y, r, b = groups[s]["box"]
    local = []
    for o in readings:
        if o["fact_id"] in refs or o["page_number"] != page or o.get("coordinate_basis") == "unlocalized":
            continue
        bbox = valid(o.get("bbox"))
        if not bbox or not (x <= bbox[0] < bbox[2] <= r and y <= bbox[1] < bbox[3] <= b):
            continue
        code = norm(o["text"])
        if code in known:
            local.append((code, o["fact_id"]))
    if len(local) != 1 or local[0][0] != mark:
        return
    return dict(source=s, mark=mark, fields=sorted(refs), body=local[0][1], labels=labels)


def scoped_question(ids, dependents):
    ids = sorted(ids)
    issue = sorted(set(ids) | set(dependents))
    paired = len(ids) > 1
    return dict(
        affected_ids=issue,
        source_ids=issue,
        pending_ids=issue,
        question=(
            f"Do the depictions {', '.join(ids)} establish one assembly or independent items?"
            if paired
            else f"Is {ids[0]} a separate item or does it depict part of another assembly?"
        ),
        alternatives=(
            "Keep a shared item or count distinct items. Check the primary views and common source scope."
            if paired
            else "Separate primary depiction or dependent view. Confirm the item boundary before counting."
        ),
    )


def scoped_hold(catalog, pairs, open_ids, uses):
    # Batch one dispute only when the views are paired on the same sheet or share a witness.
    src = defaultdict(set)
    for s, t in uses:
        src[t].add(s)
    relation = []
    for a, b in pairs.values():
        if a in open_ids and b in open_ids and catalog[a]["page_number"] == catalog[b]["page_number"]:
            relation.append((a, b))
    for a, b in combinations(sorted(open_ids), 2):
        if src[a] & src[b]:
            relation.append((a, b))
    return sorted(set(parts(open_ids, relation).values()), key=sorted)


def review(ev, catalog, technical, identity, disputes, available, conflicts, routing, questions, pending):
    """Try one supported projection against two established peers. Headers only inform review."""
    g = ev.graph
    doc = ev.doc
    groups = parts(technical, identity)
    eligible = {u for u in technical if catalog[u]["representation_kind"] not in AUX}
    calls = directions(ev.rows, ev.outside, technical)
    external = {
        (t["source"], t["target"])
        for values in ev.outside.values()
        for t in values
        if t.get("source") and t.get("target")
    }
    claims = set(routing.support) | external | set(calls)
    forbidden = (
        conflicts
        | {p for p, r in ev.rows.items() if r["partition"]}
        | set(g["common_layout"])
        | set(g["held_before_group"])
        | {edge(a, b) for a, b, _ in g["review"]}
    )
    for q in questions:
        if q["pending_ids"]:
            continue
        affected = set(q["affected_ids"])
        for token, p in routing.pair_map.items():
            if token in affected or affected.intersection(p):
                forbidden.add(p)
    single = []
    for q in questions:
        ids = set(q["pending_ids"])
        if len(ids) != 1 or not ids <= disputes:
            continue
        record = third(
            next(iter(ids)), doc["tri"], groups, eligible, catalog, available, forbidden, claims, doc
        )
        if record:
            single.append(record)
    disputed_scope = disputes | pending
    bysource = defaultdict(set)
    for r in ev.rows.values():
        for t in r["docs"]:
            if t["method"] in ("local_projection", "item_projection", "cross_projection"):
                bysource[t["source"]].add(t["target"])
    for s, ts in sorted(bysource.items()):
        if s not in disputed_scope or not ts <= disputed_scope or len(ts) < 2:
            continue
        if any(s in x or ts.intersection(x) for x in external):
            continue
        meta = scope(s, ts, calls, catalog, doc["groups"], ev.item_fields, ev.readings)
        if not meta:
            continue
        ids = ts | {s}
        caption = ", ".join(f"{label.upper()} at {v}" for v, label in sorted(meta["labels"].items()))
        for q in questions:
            if not ids.intersection(q["pending_ids"]):
                continue
            q["source_ids"] = sorted(set(q["source_ids"]) | ids)
            q["affected_ids"] = sorted(set(q["affected_ids"]) | ids)
            if pending.intersection(q["pending_ids"]):
                q["question"] += f" Item {meta['mark']} on the plan and headers addresses {caption}."
                continue
            q["question"] = (
                f"Item {meta['mark']} on the plan and headers addresses {caption}. Which runs form one physical item and which require separate counts for {', '.join(q['pending_ids'])}?"
            )
            q["alternatives"] = (
                "Keep the shared plan across independent runs or verify a continuous assembly from the addressed views."
            )
    return single


def reconcile(
    ev,
    catalog,
    notes,
    technical,
    routing,
    identity,
    conflicts,
    available,
    proposed,
    resolved,
    pending,
    questions,
    excluded,
    disputed,
):
    """Use the same page evidence, original queue and confirmed graph throughout."""
    support = {(x["source"], x["anchor"]) for x in proposed if x["anchor"]}
    # Include an unowned support proposal in the dispute only. Never invent an owner for it.
    unassigned = {u for u in technical if resolved.get(u) == "Unrelated"}
    unbound = {(s, t) for s, t in routing.support if t in unassigned - excluded and edge(s, t) in available}
    targets = unassigned - {s for s, t in unbound}
    known_solo = {u for u, v in resolved.items() if v == "Standalone"}
    proofs = (
        classify(ev, catalog, technical, identity, support | unbound, targets | known_solo, conflicts)
        if targets or known_solo
        else {}
    )
    established = {u for u in targets if proofs[u]["solo"]}
    active = established - excluded
    for u in active:
        resolved[u] = "Standalone"
    # A positive exclusion and independent positive proof disagree. Preserve the conflict.
    opened = (targets - excluded - active) | (excluded & established)
    unbound = {(s, t) for s, t in unbound if t in opened}
    new_pending = set()
    for batch in scoped_hold(catalog, routing.pair_map, opened, unbound):
        refs = {s for s, t in unbound if t in batch}
        dependents = {
            s for s in refs if resolved.get(s) == "Unrelated" and s not in new_pending and s not in excluded
        }
        issue = scoped_question(batch, dependents)
        for key in ("source_ids", "affected_ids"):
            issue[key] = sorted(refs | set(issue[key]))
        questions.append(issue)
        new_pending.update(issue["pending_ids"])
    restorations = (
        review(
            ev,
            catalog,
            technical,
            identity,
            new_pending - excluded,
            available,
            conflicts,
            routing,
            questions,
            pending,
        )
        if new_pending or pending
        else []
    )
    closed = set()
    for record in restorations:
        source = record["source"]
        evidence = f"{record['kind']} in mm {record['mm']} identifies one established item through {', '.join(record['peers'])}."
        proposed.append(dict(source=source, anchor=record["anchor"], mark="", witness=evidence))
        closed.add(source)
    questions[:] = [q for q in questions if closed.isdisjoint(q["pending_ids"])]
    pending.update(new_pending - closed)
    solo = active | known_solo
    groups = parts({v for p in identity for v in p} | solo, identity)
    states = {**resolved, **dict.fromkeys(set(groups) - solo, "Member")}
    for entry in proposed:
        if entry["source"] in catalog:
            states[entry["source"]] = "Member"
    for v in pending:
        states.pop(v, None)
    claims = claims_from(ev, catalog, solo, proofs)
    added, admin = project(
        ev,
        catalog,
        notes,
        claims,
        groups,
        states,
        pending,
        proposed,
        conflicts,
        excluded,
        disputed,
        questions,
    )
    for u in pending | added | closed:
        resolved.pop(u, None)
    audit = dict(
        standalone={k: proofs[k]["proof"] for k in sorted(active)},
        projections=restorations,
        claims=[asdict(x) for x in claims],
        recovered_sources=sorted(added),
    )
    return claims, groups, admin, audit
