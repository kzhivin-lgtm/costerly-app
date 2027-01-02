"""Independent page evidence for the two Membership tasks. Keep the original roles intact."""

import re
from collections import defaultdict

from agents.detection_page_fusion import valid
from agents.membership_evidence.structure import edge
from agents.membership_observations import recover
from .contract import CRITERIA


OPTION_HEADING = re.compile(
    r"(option|alternative|variant|variante|alternativa|opci[oó]n|вариант|опция|אופציה|חלופה)\s+([\w]{1,2})",
    re.IGNORECASE,
)


def option_labels(readings):
    labels = defaultdict(dict)
    for x, text, source in readings:
        match = OPTION_HEADING.fullmatch(text)
        if match:
            labels[match[1].casefold()][match[2].casefold()] = (x, source)
    return labels


def _adjacent(box, caption):
    """A caption immediately beyond an edge, in the drawing's own text scale."""
    for i in (0, 1):
        j = 1 - i
        unit = caption[j + 2] - caption[j]
        if unit > caption[i + 2] - caption[i]:
            continue
        gap = max(caption[j] - box[j + 2], box[j] - caption[j + 2])
        overhang = max(caption[i] - box[i + 2], box[i] - caption[i + 2])
        if 0 <= gap <= 8 * unit and overhang <= 4 * unit:
            return True
    return False


def section_links(catalog, readings, plans):
    """Bind a unique section caption to two independent registered marks, including exterior captions."""
    by_page = defaultdict(dict)
    for uid, g in catalog.items():
        box = valid(g.get("core_bbox")) or valid(g.get("bbox"))
        if box and g["representation_kind"] != "title_block":
            by_page[g["page_number"]][uid] = box
    caps = defaultdict(dict)
    letters = defaultdict(list)
    for row in readings:
        box = valid(row.get("bbox"))
        if not box:
            continue
        p = row["page_number"]
        text = row["text"].strip()
        label = recover.LABEL.fullmatch(text)
        if label:
            caps[p, label[1].casefold()][box] = row["fact_id"]
        elif len(text) == 1 and text.isalpha():
            letters[p, text.casefold()].append(row)

    result = []
    for (p, letter), positions in caps.items():
        if len(positions) != 1:
            continue
        caption, fact = next(iter(positions.items()))
        targets = {}
        for uid, box in by_page[p].items():
            if uid not in plans:
                continue
            marks = recover.two_marks(
                [r for r in letters[p, letter] if recover.same_area(box, valid(r["bbox"]))]
            )
            if marks:
                targets[uid] = marks
        if len(targets) != 1:
            continue
        plan, marks = next(iter(targets.items()))
        candidates = {
            k: box for k, box in by_page[p].items()
            if k != plan and _adjacent(box, caption)
            and (k in plans or catalog[k]["representation_kind"] in recover.SECTION)
        }
        # A broad crop may contain two cuts. Only the unique innermost core can disambiguate it.
        nearest = [k for k, box in candidates.items() if not any(
            other != k and recover.same_area(box, bb) for other, bb in candidates.items()
        )]
        if len(nearest) == 1:
            result.append(dict(plan=plan, cut=nearest[0], label=letter.upper(), refs=[fact, *marks]))
    return result


def complementary_proof(link, dims):
    """A shared size alone cannot establish identity or overturn an option split."""
    spans = {}
    for row in dims:
        values = row.get("z", ())
        ids = row.get("ids", ())
        if (row.get("why") == "registered" and len(values) == 2 and values[0] == values[1]
                and len(ids) == 2 and all(ids)):
            spans[values[0]] = [i for side in ids for i in side]
    if len(spans) < 2:
        return []
    symbol = link["label"]
    return [
        dict(criterion=CRITERIA["D"][0], observation=f"Paired {symbol} marks and section {symbol}-{symbol}",
             source_ids=link["refs"]),
        dict(criterion=CRITERIA["M"][0], observation="Registered spans in mm: " + ", ".join(sorted(map(str, spans))),
             source_ids=[u for ids in spans.values() for u in ids]),
    ]


def nested_context(catalog, readings, administrative, marks):
    """Recognize repeated title-block legends across provisional types. Preserve local references."""
    titles = {
        k: valid(g.get("core_bbox")) or valid(g.get("bbox"))
        for k, g in catalog.items()
        if k in administrative and g["representation_kind"] == "title_block"
    }

    def tokens(uid):
        return {r["text"].strip().casefold() for r in readings[uid] if len(r["text"].strip()) > 2}

    known = {t: tokens(t) for t in titles}
    result = {}
    for uid, g in catalog.items():
        if uid in administrative or g.get("detail_parent"):
            continue
        box = valid(g.get("core_bbox")) or valid(g.get("bbox"))
        if not box:
            continue
        parents = [k for k, bb in titles.items() if catalog[k]["page_number"] == g["page_number"]
                   and bb and bb != box and recover.same_area(bb, box)]
        if len(parents) != 1:
            continue
        parent = parents[0]
        facts = readings[uid]
        if not facts or any(parent not in r["island_ids"] for r in facts):
            continue
        values = tokens(uid)
        if any(recover.printed(r["text"]) in marks for r in facts):
            continue
        # A repeated legend does not license excluding a distinct line of local instructions.
        other = [k for k in titles if catalog[k]["page_number"] != g["page_number"]]
        if not other:
            continue
        peer = max(other, key=lambda t: (len(values & known[t]), t))
        count = len(values & known[peer])
        if count < 3 or count * 2 <= len(values):
            continue
        # OCR providers can emit both a serialized table and individual readings.
        # Keep unfamiliar instructions and named uses out of automatic exclusions.
        other_words = {word for t in other for line in known[t] for word in re.findall(r"\w{2,}", line)}
        local = [set(re.findall(r"\w{2,}", text)) for text in values if "<table" not in text]
        if any(len(words) >= 4 and 2 * len(words & other_words) < len(words) for words in local):
            continue
        result[uid] = dict(rule="repeated title-block legend", refs=[parent, peer, str(count), str(len(values))], target="")
    return result


def regroup_options(assembly, groups):
    """Recover an explicit single-option-per-group encoding only with independent support.

    Keep any model question on the item. Parallel geometry or a shared witness
    alone cannot turn separately ordered items into alternatives.
    """
    for layout in assembly.option_layouts:
        members = {v for part in layout for v in part}
        page = assembly.pages[layout[0][0]]
        stamp = (assembly.pages_meta.get(page, {}).get("stamp_match") or {}).get("text")
        if not stamp or not recover.printed(stamp):
            continue
        candidates = [g for g in groups if members.intersection(g["views"])]
        if any(g.get("regions") for g in candidates) or len({g.get("order_key") for g in candidates}) > 1:
            continue
        if len(candidates) != len(layout) or any(
            len(g["options"]) != 1 or sorted(g["options"][0]) != sorted(g["views"])
            for g in candidates
        ):
            continue
        if {frozenset(g["views"]) for g in candidates} != set(map(frozenset, layout)):
            continue
        common = set.intersection(*(set(g["witnesses"]) for g in candidates)) - members
        media = [v for v in common if assembly.pages[v] == page
                 and assembly.catalog[v]["representation_kind"] in recover.MEDIA]
        if not media:
            continue
        # A conflicting mark on the sheet overrides the inferred layout.
        seen = {recover.printed(r["text"]) for r in assembly.ev.readings if r["page_number"] == page}
        if seen & assembly.product_marks != {recover.printed(stamp)}:
            continue
        witnesses = assembly.order_views({s for g in candidates for s in g["witnesses"]} - members)
        groups = [g for g in groups if g not in candidates]
        groups.append(dict(
            views=assembly.order_views(members), options=layout, witnesses=witnesses,
            order_key=candidates[0].get("order_key", "-"), regions=[],
            criteria=list(dict.fromkeys(["D", *(c for g in candidates for c in g["criteria"])])),
            basis="One drawing mark, distinct option headings, corresponding projection sets and a common visual reference.",
        ))
        assembly.reports.setdefault("regrouped_options", []).append(
            dict(mark=stamp, shared=assembly.order_views(media), proposals=candidates)
        )
    return groups


def drawing_marks(titles, catalog, readings, pages):
    """Use a registered mark on the physical title block even without an English field label."""
    marks = {page: title[0] for page, title in titles.items()}
    for uid, g in catalog.items():
        page = g["page_number"]
        if page in titles or g["representation_kind"] != "title_block":
            continue
        stamp = (pages.get(page, {}).get("stamp_match") or {}).get("text")
        mark = recover.printed(stamp or "")
        if mark and any(recover.printed(row["text"]) == mark for row in readings.get(uid, ())):
            marks[page] = mark
    return marks


def disputed_set(a, views):
    """Keep an evidenced but contested order addressable. Never assert a direct pair identity."""
    if not views or not set(views) <= set(a.tech):
        return None
    page = a.pages[views[0]]
    if set(views) != {v for v in a.tech if a.pages[v] == page}:
        return None
    mark = recover.printed((a.pages_meta.get(page, {}).get("stamp_match") or {}).get("text") or "")
    if not mark or any(len(labels) > 1 for labels in option_labels(a.headings[page]).values()):
        return None
    # Corroborate the title in an independent schedule. Distinct product marks
    # or several possible local orders preclude this provisional grouping.
    readings = {u: {recover.printed(t) for t, _ in a.addr["readings"].get(u, ())} & a.product_marks
                for u in a.order[page] if u not in a.admin}
    schedules = [u for u, marks in readings.items() if marks == {mark}
                 and a.catalog.get(u, {}).get("representation_kind") == "specification_table"]
    if not schedules or any(marks - {mark} for marks in readings.values()):
        return None
    graph = defaultdict(set)
    for k, pair in a.idx["pairs"].items():
        if not set(pair) <= set(views):
            continue
        if k in a.reported_lines:
            return None
        u, v = pair
        dims = a.ev.rows[edge(a.full[u], a.full[v])]["dims"]
        spans = {r["z"][0] for r in dims if r.get("why") == "registered" and len(r.get("z", [])) == 2
                 and r["z"][0] == r["z"][1] and r["z"][0]}
        if len(spans) >= 2:
            graph[u].add(v)
            graph[v].add(u)
    seen, stack = set(), [views[0]]
    while stack:
        u = stack.pop()
        seen.add(u)
        stack.extend(graph[u] - seen)
    if seen != set(views) or len(seen) < 2:
        return None
    return dict(views=a.order_views(views), criteria=["D", "M"], options=[], witnesses=schedules,
                basis="Provisional order. Matching title and local schedule with registered spans. Boundary under review.")



def foreign_without_reference(a, source, item):
    """Do not export the local evidence of an unplaced product by default."""
    page = a.pages[source]
    if not any(a.pages[u] == page for u in a.held_views | a.disputed_orders):
        return False
    views = a.groups[item]["views"]
    if any(a.pages[v] == page or v in a.pointers.get(source, ()) for v in views):
        return False
    seen = {recover.printed(t) for t, _ in a.addr["readings"].get(source, ())}
    remote = {recover.printed((a.pages_meta.get(a.pages[v], {}).get("stamp_match") or {}).get("text") or "")
              for v in views}
    return not (remote & seen - {None})


def position_index(a):
    """Recover recurring incomplete codes from an independent register and local labels.

    Keep digits and leading zeros literal. Only cross-referenced fragments enter
    the checklist. Never resolve an unreadable prefix or turn a measurement into
    an identifier by stripping its units.
    """
    fragment = re.compile(r"(?:\d+\s*[-‐‑־–]|[-‐‑־–]\s*\d+)")
    found = defaultdict(lambda: defaultdict(list))
    for r in a.ev.readings:
        text = r["text"].strip()
        if not fragment.fullmatch(text):
            continue
        token = re.sub(r"\s+", "", text)
        found[r["page_number"]][token].append(r)
    # A register names several independently repeated items. Do not infer an
    # index from one shared drawing, dimensions, or a stamp without recurrence.
    recurrence = defaultdict(set)
    for p, codes in found.items():
        for code in codes:
            recurrence[code].add(p)
    registers = {}
    for p, codes in found.items():
        recurrent = {c for c in codes if len(recurrence[c]) > 1}
        if len(recurrent) >= 3 and not (a.pages_meta.get(p, {}).get("stamp_match") or {}).get("text"):
            registers[p] = recurrent
    index = {}
    for p, codes in found.items():
        if p in registers or (a.pages_meta.get(p, {}).get("stamp_match") or {}).get("text"):
            continue
        facts = {code: [r["fact_id"] for r in rows] for code, rows in codes.items()
                 if any(code in listed for listed in registers.values())}
        if facts:
            index[p] = facts
    return index, registers


def continuations(a, groups):
    """Bind separately reported sheet fragments only with independent local corroboration."""
    result = []
    prior = {}
    for group in groups:
        key = group.get("order_key")
        order = a.orders.get(key, {})
        mark = order.get("mark", "-").casefold()
        pages = {a.pages[v] for v in group["views"]}
        result.append(group)
        if mark == "-" or len(pages) != 1 or group["regions"] or group["options"] or "D" not in group["criteria"]:
            continue
        page = next(iter(pages))
        if set(a.position_index.get(page, {})) != {mark}:
            continue
        left = prior.get(mark)
        prior[mark] = group
        if not left or a.pages[left["views"][-1]] + 1 != page:
            continue
        if len([g for g in groups if pages.intersection(a.pages[v] for v in g["views"])]) != 1:
            continue
        def kinds(row):
            return {a.catalog[v]["representation_kind"] for v in row["views"]}
        def spans(row):
            return {s for v in row["views"] for s in a.dims.get(v, [])}
        left_plan, right_plan = [bool(kinds(g) & (recover.PLAN | {"plan_view"})) for g in (left, group)]
        complementary = left_plan != right_plan and any(
            k.endswith("elevation") for k in kinds(group if left_plan else left)
        )
        if not complementary and len(spans(group) & spans(left)) < 2:
            continue
        result.pop()
        prior[mark] = left
        first = left["order_key"]
        left["views"] = a.order_views(set(left["views"]) | set(group["views"]))
        left["witnesses"] = a.order_views((set(left["witnesses"]) | set(group["witnesses"])) - set(left["views"]))
        left["criteria"] = sorted(set(left["criteria"]) | set(group["criteria"]))
        left["basis"] = "Same registered position across adjacent sheets with " + (
            "complementary projections." if complementary else "corresponding spans."
        )
        a.reports.setdefault("continuations", {})[key] = first
        del a.orders[key]
    return result
