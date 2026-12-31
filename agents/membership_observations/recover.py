"""Recover directed uses from scoped readings and registered features."""

import re
from collections import defaultdict

from agents.detection_page_fusion import valid
from agents.membership_evidence.structure import edge

from .contract import GEO, MEDIA

SECTION = {"section", "cross_section", "detail"}
PLAN = {"floor_plan", "architectural_plan", "top_view", "plan"}
LABEL = re.compile(r"(?<!\w)([^\W\d_])\s*[-–־]\s*\1(?!\w)", re.IGNORECASE)
TOKEN = re.compile(r"([^\W\d_]{1,3})\s*(\d{1,4}[^\W\d_]?)", re.IGNORECASE)


def printed(text):
    m = TOKEN.fullmatch(text.strip())
    return "".join(m.groups()).casefold() if m else None


def same_area(a, b):
    return a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3]


def two_marks(labels):
    # Require two real positions along one axis. Duplicated OCR is one position.
    hits = {}
    for r in labels:
        box = valid(r["bbox"])
        if box and r["source"] == "native_pdf_text":
            hits[tuple(box)] = r["fact_id"]
    if len(hits) != 2:
        return None
    a, b = hits
    along = lambda i: min(a[i + 2], b[i + 2]) > max(a[i], b[i])
    apart = lambda i: (
        max(a[i], b[i]) - min(a[i + 2], b[i + 2])
        > max(a[i + 2] - a[i], b[i + 2] - b[i])
    )
    if any(along(i) and apart(1 - i) for i in (0, 1)):
        return list(hits.values())


def section(s, here, readings, technical, owner):
    labels = defaultdict(list)
    for r in readings[s]:
        for x in LABEL.findall(r["text"].strip()):
            labels[x.casefold()].append(r["fact_id"])
    if len(labels) != 1:
        return
    name = next(iter(labels))
    possible = {}
    for t in here & technical:
        if t == s:
            continue
        pair = two_marks(
            [r for r in readings[t] if r["text"].strip().casefold() == name]
        )
        if pair:
            possible[t] = pair
    if len(possible) == 1:
        t = next(iter(possible))
        if t in owner:
            return t, labels[name][:1] + possible[t]


def projected(s, ev, readings, owner, attached, here):
    # A 7.6 triple can point to one established group through the other
    # two participants. Require two source readings, independently present
    # on technical targets. Never use a support-to-support chain alone.
    triples = [set(x) - {s} for x in ev.doc["tri"] if s in x]
    if len(triples) != 1 or len(triples[0]) != 2 or not triples[0] <= here:
        return
    peers = triples[0]
    targets = peers & owner.keys()
    if not targets:
        return
    groups = {owner[t] for t in targets}
    if len(groups) != 1 or any(
        attached.get(t, set()) != groups for t in peers - targets
    ):
        return
    numbers = {
        r["text"].strip(): r["fact_id"]
        for r in readings[s]
        if r["source"] == "native_pdf_text"
        and r["ocr_kind"] == "dimensions"
        and re.fullmatch(r"\d+(?:[.,]\d+)?", r["text"].strip())
    }
    by = defaultdict(dict)
    for t in sorted(targets):
        for x in ev.doc["q"].get(t, []):
            v = x["raw"].strip()
            if (
                v in numbers
                and x["s"]
                and not set(numbers.values()).intersection(x["s"])
            ):
                by[v][t] = (numbers[v], x["id"])
    if len(by) < 2 or not all(any(t in hits for hits in by.values()) for t in targets):
        return
    refs = [y for v in sorted(by) for t in sorted(by[v]) for y in by[v][t]]
    return min(targets), list(dict.fromkeys(refs))


def context_scope(s, info, cat, here, readings, titles, tech, code_pages):
    # Unrelated excludes a direct item use. Document evidence is preserved.
    typ = cat[s]["representation_kind"]
    marks = {
        printed(r["text"]): r["fact_id"] for r in readings[s] if printed(r["text"])
    }
    if not here & tech:
        if (
            typ == "text_notes"
            and not marks
            and re.search(r"\b(?:cover|title)\b", info, re.IGNORECASE)
            and re.search(
                r"\b(?:context only|identification|title sheet)\b", info, re.IGNORECASE
            )
        ):
            return "cover", [r["fact_id"] for r in readings[s][:1]]
        if typ == "floor_plan":
            located = [m for m in marks if len(code_pages.get(m, ())) == 1]
            if len({p for m in located for p in code_pages[m]}) >= 2:
                return "document plan", [marks[m] for m in sorted(located)]
    if typ == "specification_table" and not marks.keys() & code_pages.keys():
        for t in sorted(here & titles):
            if (
                not same_area(valid(cat[t]["bbox"]), valid(cat[s]["bbox"]))
                or not readings[s]
                or not all(t in r["island_ids"] for r in readings[s])
            ):
                continue
            tokens = {r["text"] for r in readings[s] if len(r["text"]) > 2}
            for other in sorted(titles - here):
                match = tokens & {r["text"] for r in readings[other]}
                if len(match) >= 3 and len(match) > len(tokens) / 2:
                    return "repeated legend", [
                        t,
                        other,
                        str(len(match)),
                        str(len(tokens)),
                    ]
    return None


def pending_scope(
    s, here, readings, open_technical, code_pages, by_page, comparisons, cat
):
    # Diagnostic dependencies are not statuses. Never transfer the nearby
    # item's mark to the source or infer a review from missing data.
    named = {
        printed(r["text"]) for r in readings[s] if printed(r["text"]) in code_pages
    }
    if len(named) == 1:
        mark = named.pop()
        pages = code_pages[mark]
        if len(pages) == 1:
            target_page = next(iter(pages))
            disputed = open_technical & by_page[target_page]
            if len(disputed) > 1:
                return "printed reference", sorted(disputed)
    if (
        cat[s]["representation_kind"] in MEDIA
        and comparisons
        and comparisons <= open_technical
    ):
        return "pending views", sorted(comparisons)
    return None


def code_correspondence(text, reading):
    # English observations can name a cue and the target's actual
    # material code. A generic 'same product' or same room never qualifies.
    if not re.search(r"\bdifferent view of the same\b", text, re.IGNORECASE):
        return False
    if re.search(
        r"\b(?:not|no|conflict|uncertain|possibly|except)\b", text, re.IGNORECASE
    ):
        return False
    mentioned = set(re.findall(r"\b[A-Z]{2,}(?:-\d+)?\b", text))
    matched = {}
    for r in reading:
        code = re.fullmatch(r"([A-Z]{2,})-\d+", r["text"].strip())
        if code:
            for value in mentioned & {code[0], code[1]}:
                matched.setdefault(value, r["fact_id"])
    return (
        [matched[k] for k in sorted(mentioned)] if matched.keys() == mentioned else []
    )


def grade_context(ctx, draft):
    cat = ctx["catalog"]
    ev = ctx["provisional"]
    readings = defaultdict(list)
    pages = defaultdict(set)
    code_pages = defaultdict(set)
    titles = {s for s in cat if cat[s]["representation_kind"] == "title_block"}
    for s, v in cat.items():
        pages[v["page_number"]].add(s)
    for r in ev.readings:
        for u in r["island_ids"]:
            if (
                u not in cat
                or r["page_number"] != cat[u]["page_number"]
                or not valid(r.get("bbox"))
            ):
                continue
            readings[u].append(r)
            if u in titles and (code := printed(r["text"])):
                code_pages[code].add(r["page_number"])
    owners = draft.owners
    attached = defaultdict(set)
    for link in draft.links:
        if link["anchor"] in owners:
            attached[link["source"]].add(owners[link["anchor"]])
    return readings, pages, titles, code_pages, attached


def compute(data, ts, ctx, draft, context, visual):
    ev = ctx["provisional"]
    cat = ctx["catalog"]
    parent = draft.owners
    pending = set(draft.pending) & ts.technical
    rows = {v["task_id"]: v for v in data["answers"] if v["task_id"] in ts.order}
    readings, pages, titles, code_pages, attached = context
    out = {}
    for s in sorted(draft.open_sources & cat.keys()):
        here = pages[cat[s]["page_number"]]
        typ = cat[s]["representation_kind"]
        observations = [
            (k, f)
            for k in rows
            if k == s or s in ts.pairs.get(k, ())
            for f in rows[k]["facts"]
        ]
        facts = [f for k, f in observations]
        info = " ".join(f["observation"] for f in rows.get(s, {}).get("facts", ()))

        def record(rule, refs, t=None, *, s=s):
            if t is not None and (
                t not in parent or any(edge(s, a) in draft.hard for a in parent[t])
            ):
                return False
            out[s] = {
                "rule": rule,
                "refs": refs,
                "target": t or "",
                "issued_answer": s in rows,
            }
            return True

        doc = context_scope(
            s, info, cat, here, readings, titles, ts.technical, code_pages
        )
        if doc:
            record(*doc)
            continue
        comparisons = {
            x
            for p in ts.pairs.values()
            if s in p
            for x in p
            if x != s and x in ts.technical
        }
        dep = pending_scope(
            s, here, readings, pending, code_pages, pages, comparisons, cat
        )
        if dep:
            record(*dep)
            continue
        if typ in SECTION and (cut := section(s, here, readings, ts.technical, parent)):
            record("paired section", cut[1], cut[0])
            continue
        if typ in PLAN and (
            proof := projected(s, ev, readings, parent, attached, here)
        ):
            record("measured triple", proof[1], proof[0])
            continue
        nominated = {f["target_id"] for f in facts if f.get("source_id") == s}
        if (
            len(nominated) != 1
            or not nominated.issubset(parent)
            or not nominated <= here
        ):
            continue
        anchor = next(iter(nominated))
        group = parent[anchor]
        pair_rows = [
            (k, next(v for v in p if v != s))
            for k, p in ts.pairs.items()
            if s in p and set(p) & set(group)
        ]
        if any(
            f["kind"] == "contradiction" for k, t in pair_rows for f in rows[k]["facts"]
        ):
            continue
        if typ in MEDIA:
            confirmed = [
                (k, t, refs)
                for k, t in pair_rows
                for f in rows[k]["facts"]
                if f["criterion"] == GEO
                and "source_id" not in f
                and (refs := code_correspondence(f["observation"], readings[t]))
            ]
            if confirmed:
                k, t, references = confirmed[0]
                record("visual and printed code", [k, anchor, *references], t)
                continue
        if typ in MEDIA | {"material_sample"}:
            evidence = visual(s, anchor, here, parent, observations, ts.technical)
            if evidence:
                record("repeated feature", evidence, anchor)
    return out


def assign(ts, payload, proposals):
    # Never add an answer omitted by the model. Transfer only supported,
    # complete uses into the existing 8.8 adapter.

    bypair = {v["pair_id"]: v for v in payload["pair_decisions"]}
    log = {}
    for s, out in proposals.items():
        rule = out["rule"]
        if not out["issued_answer"] or rule in ("printed reference", "pending views"):
            continue
        target = out["target"]
        desc = rule + " from " + ", ".join(out["refs"])
        extras = []
        if target:
            token = ts.by_edge.get(frozenset((s, target)))
            if token:
                if token not in bypair or bypair[token]["verdict"] != "no_direct_link":
                    raise ValueError("Conflicting directed use " + token)
                record = bypair[token]
                record.update(
                    verdict="a_supports_b"
                    if ts.pairs[token][0] == s
                    else "b_supports_a"
                )
                record["other"].append(
                    {"criterion": GEO, "observation": desc, "witness_ids": []}
                )
            else:
                extras.append({"anchor": target, "mark": "", "witness": desc})
        payload["sources"].append(
            {
                "group_id": s,
                "status": "Member" if target else "Unrelated",
                "finding": desc,
                "alternatives": "",
                "extra_owners": extras,
            }
        )
        log[s] = rule
    payload["sources"].sort(key=lambda item: ts.sources.index(item["group_id"]))
    return log
