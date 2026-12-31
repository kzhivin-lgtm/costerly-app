"""Build the single Membership request from the remaining tasks and their dependencies."""

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from agents.membership_context import stamp_match
from agents.membership_evidence.assembly import parts
from agents.membership_inventory import is_membership_view
from agents.membership_titles import convert_stamp
from agents.schemas.detection_registry_schema import requires_technical_attachment


@dataclass(frozen=True)
class Delivery:
    solo: frozenset
    sources: frozenset
    context: frozenset
    full: frozenset

    def task(self, uid):
        if uid in self.solo:
            return "SOLO"
        if uid in self.sources:
            return "SOURCE"
        if uid in self.context:
            return "CONTEXT"
        return "FIXED"


def norm(s):
    return re.sub(r"[^\w]+", "", unicodedata.normalize("NFKC", s)).casefold()


def ids(data, cat):
    """Collect references in structured observations, including full occurrence IDs."""
    if isinstance(data, str):
        uid = re.sub(r"-D\d+$", "", data)
        if uid in cat:
            yield uid
    elif isinstance(data, dict):
        for k, v in data.items():
            yield from ids(k, cat)
            yield from ids(v, cat)
    elif isinstance(data, (tuple, list, set, frozenset)):
        for v in data:
            yield from ids(v, cat)


def dim_ok(r, refs, unit):
    raw = r["text"]
    if (
        r["ocr_kind"] != "dimensions"
        or r.get("dimension_chain")
        or r.get("leader_hint")
        or r.get("coordinate_basis") == "unlocalized"
    ):
        return False
    if len(refs) != 1 or not re.fullmatch(r"[1-9]\d*", raw) or unit not in ("mm", "cm", "m"):
        return False
    owner, o = refs[0]
    return (
        r["ocr_position"]["scope"] == owner
        and o.get("unit_basis") == unit
        and o.get("original_text") == raw
        and not any(o.get(k) for k in ("approximate", "disputed", "conflict", "ambiguous"))
        and Decimal(raw) * {"mm": 1, "cm": 10, "m": 1000}[unit] == Decimal(o["value_mm"])
    )


def compact_readings(cat, pages, protected, notes, indexed, inventory, unit, context):
    """Retain original positions and collect just the verifiable wire aliases."""
    refs = defaultdict(list)
    for v in inventory:
        for o in v["occurrences"]:
            if o.get("value_mm") is not None:
                for fid in o.get("source_fact_ids", ()):
                    refs[fid].append((v["group_id"], o))
    scoped = defaultdict(list)
    omit = set()
    for (_, scope, kind, _), rows in indexed.items():
        scoped[scope].extend(rows)
        if kind == "dimensions" and all(dim_ok(row, refs.get(row["fact_id"], ()), unit) for row in rows):
            omit.update(row["fact_id"] for row in rows)
    admins = {n["annotation_id"] for n in notes if n.get("administrative")}
    labels = {p["page"]: stamp_match(p) for p in context["pages"]}
    titles = defaultdict(dict)
    found = {}
    for u, v in cat.items():
        if (
            u in protected
            or u not in admins
            or v["representation_kind"] != "title_block"
            or v.get("role") != "Document Context"
        ):
            continue
        match = labels.get(pages[u], {})
        label = match.get("text") if u in match.get("islands", ()) else None
        result = convert_stamp(scoped[u], label)
        if result is not None:
            fields, hidden = result
            found[u] = titles[pages[u]][u] = fields
            omit.update(hidden - refs.keys())
    return found, titles, omit


def printed_items(ev, marks):
    items = {
        p: list(dict.fromkeys(x["literal"] for x in fields if x.get("literal")))
        for p, fields in (ev.item_fields or {}).items()
    }
    for p, candidates in marks.items():
        # Do not print an unpadded alias twice. Never infer an item number from a sheet label.
        def key(value):
            return unicodedata.normalize("NFKC", str(value)).strip(" -–־#").lstrip("0") or "0"

        seen = {key(x) for x in items.get(p, ())}
        for x in candidates:
            if key(x["mark"]) not in seen:
                items.setdefault(p, []).append(x["mark"])
                seen.add(key(x["mark"]))
    return items


def ambiguous_sheets(cat, pages, routing, found, indexed, roots, open_pages, overview):
    uncertain = set()
    fixed = routing.members
    # Keep a summary only for unambiguous sheet callouts from plans or indices.
    owners = parts({v for edge in routing.local for v in edge}, routing.local)
    anchors = defaultdict(set)
    for u, v in routing.sources:
        if v in owners:
            anchors[u].add(owners[v])
    sheet_owners = defaultdict(set)
    for u in fixed:
        sheet_owners[pages[u]].update(anchors[u] if u in anchors else {owners.get(u, frozenset([u]))})
    marks = defaultdict(set)
    for u, bag in found.items():
        mark = norm(bag.get("sheet_number", ""))
        if mark:
            marks[mark].add(pages[u])
    if not marks:
        return uncertain
    label_pattern = {
        key: re.compile(r"(?<!\w)" + r"[\s.\-]*".join(map(re.escape, key)) + r"(?!\w)", re.I)
        for key in marks
    }
    for aliases in indexed.values():
        row = aliases[0]
        pn = row["page_number"]
        scope = set(row["ocr_position"]["scope"].split(","))
        if pn not in open_pages:
            continue
        printed = re.sub("<[^>]*>", " ", row["text"])
        code = norm(printed)
        # A marker embedded in a longer instruction may point to a detail.
        # A bare number or an OCR fragment is not enough to settle its scope.
        embedded = {k for k, pat in label_pattern.items() if k != code and pat.search(printed)}
        for key in embedded:
            uncertain.update(marks[key] - {pn})
        if not code or code not in marks:
            continue
        for target in marks[code] - {pn}:
            local = scope & roots
            if (
                len(sheet_owners[target]) != 1
                or len(marks[code]) != 1
                or target not in overview
                or target in open_pages
                or not local
                or any(
                    cat[u]["representation_kind"] not in {"floor_plan", "architectural_plan", "sheet_index"}
                    for u in local
                )
            ):
                uncertain.add(target)

    return uncertain


def prepare_delivery(
    *,
    cat,
    notes,
    indexed,
    inventory,
    unit,
    context,
    ev,
    routing,
    open_pairs,
    observations,
    queue,
    overview,
    references,
    projections,
    adjacent,
    marks,
):
    """Freeze the task partition before serialization. No answer influences selection."""
    pages = {u: z["page_number"] for u, z in cat.items()}
    fixed = routing.members
    ends = {u for pair in open_pairs.values() for u in pair}
    solo = {
        u
        for u, v in cat.items()
        if u not in fixed
        and is_membership_view(v)
        and not requires_technical_attachment(v["representation_kind"])
        and v["representation_kind"] not in {"section", "cross_section"}
    }
    witnesses = set()
    for token, pair in open_pairs.items():
        witnesses.update(
            ids(
                (
                    observations[token],
                    queue.pairs[pair],
                    ev.rows[pair],
                    ev.details.get(pair, ()),
                ),
                cat,
            )
        )
    protected = ends | fixed | solo | witnesses | {g.get("detail_parent") for g in cat.values()}
    found, titles, omit = compact_readings(cat, pages, protected, notes, indexed, inventory, unit, context)
    sources = set(cat) - solo - fixed - found.keys()
    items = printed_items(ev, marks)
    roots = ends | solo | sources
    need = roots | found.keys() | witnesses
    note_pages = {n["page_number"] for n in notes if n["annotation_id"] not in cat}
    uncertain = note_pages | {pages[u] for u in sources}
    deps = []
    for u, g in cat.items():
        if parent := g.get("detail_parent"):
            deps.append({u, parent})
        scope = g.get("heading_scope")
        if isinstance(scope, list):
            deps.append({u, *scope})
    for edge, details in ev.outside.items():
        deps.append(set(edge) | set(ids(details, cat)))
    for u, claims in ev.ownership.items():
        deps.append({u, *ids(claims, cat)})
    for u, v in routing.support:
        if (u, v) not in routing.sources:
            deps.append({u, v})
    need.update(ids(ev.graph.get("review", ()), cat))
    for x in ev.graph.get("held_before_group", ()):
        deps.append(set(ids(x, cat)))
    for x in ev.graph.get("corroboration", ()):
        if set(x[:2]) & roots:
            need.update(ids(x[3], cat))
    for u, task in (getattr(ev, "tasks", None) or {}).items():
        if u in roots:
            need.update(ids(task.get("targets", ()), cat))
    for u, v, how in references:
        if how == "parent" or (how == "aligned" and {u, v} & sources):
            deps.append({u, v})
    for z in projections:
        deps.append(set(z["views"]) | set(ids(z.get("calls", {}), cat)))
    need.update(ids(adjacent, cat))
    products = defaultdict(set)
    for pg, vals in items.items():
        for v in vals:
            if norm(v):
                products[norm(v)].add(pg)
    for u, bag in found.items():
        if bag.get("item_number"):
            products[norm(bag["item_number"])].add(pages[u])
    open_pages = {pages[u] for u in roots} | note_pages
    for cluster in products.values():
        if cluster & open_pages and len(cluster) > 1:
            uncertain.update(cluster)
    for (_, scope, _, _), rows in indexed.items():
        scopeids = set(scope.split(",")) & cat.keys()
        if len(scopeids) > 1:
            deps.append(scopeids)
        if scopeids & fixed and any(i not in cat for i in scope.split(",")):
            need.update(scopeids)
        if any(r.get("leader_hint") for r in rows):
            need.update(scopeids)
    uncertain.update(ambiguous_sheets(cat, pages, routing, found, indexed, roots, open_pages, overview))
    need.update(u for u in fixed if pages[u] in uncertain or pages[u] not in overview)
    # Propagate actual dependencies only. A confirmed membership edge is not
    # itself a reason to resend the entire item.
    previous = -1
    while previous != len(need):
        previous = len(need)
        for group in deps:
            if group & need:
                need.update(group)
    if not need <= cat.keys() or not (cat.keys() - need) <= fixed:
        raise ValueError("Membership delivery lost a required island or named a foreign ID")
    hidden = cat.keys() - need
    for (_, scope, _, _), rows in indexed.items():
        if set(scope.split(",")) <= hidden:
            omit.update(r["fact_id"] for r in rows)
    plan = Delivery(frozenset(solo), frozenset(sources), frozenset(found), frozenset(need))
    return plan, titles, items, omit
