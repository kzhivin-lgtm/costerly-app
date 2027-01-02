"""Page and document location references. A plan index never decides ownership."""

from collections import defaultdict
import re
import unicodedata

from agents.detection_page_fusion import valid


def code(text):
    """Preserve the written order, prefixes, suffixes, separators and leading zeroes."""
    value = re.sub(r"[\s\u200e\u200f]+", "", unicodedata.normalize("NFC", text)).casefold()
    return re.sub("[‐‑־–]", "-", value)


def _candidate(text):
    # A complete short label or damaged code, never a number mined from a sentence.
    token = code(text)
    if not any(c.isdigit() for c in token):
        return False
    return bool(re.fullmatch(r"(?:[^\W\d_]+[-./]?\d+[\w.-]*|\d+[-./]?[^\W\d_]+|\d+-|-\d+)", token))


def _endpoints(view, lines):
    # Read only linework linked to this island in the original page frame.
    for i in view.get("vector_indices", ()):
        if not isinstance(i, int) or not 0 <= i < len(lines):
            continue
        line = lines[i]
        if line.get("page_number") != view["p"]:
            continue
        a, b = line.get("start") or {}, line.get("end") or {}
        if all(isinstance(pt.get(k), (float, int)) for pt in (a, b) for k in ("x", "y")):
            yield (a["x"], a["y"]), (b["x"], b["y"])


def _tips(segments, box, bounds):
    """End of a segment starting at the label. A candidate, never the label centre."""
    if not box:
        return []
    l, t, r, b = box
    x, y, u, v = bounds
    pad = min(r - l, b - t) / 2
    tips = set()
    for start, end in segments:
        for a, z in ((start, end), (end, start)):
            if (l-pad <= a[0] <= r+pad and t-pad <= a[1] <= b+pad
                    and x <= z[0] <= u and y <= z[1] <= v
                    and not (l-pad <= z[0] <= r+pad and t-pad <= z[1] <= b+pad)):
                tips.add(z)
    return [list(tip) for tip in sorted(tips)]


def index_plans(pages, islands, readings, lines):
    """Build a source-linked index, including detached notes without guessed locations."""
    by_page = defaultdict(list)
    references = defaultdict(set)
    for page in pages:
        label = (page.get("stamp_match") or {}).get("text")
        if label:
            references[code(label)].add(page["page"])
    for row in readings:
        text = row.get("text", "")
        if not text.strip() or not row.get("fact_id"):
            continue
        by_page[row["page_number"]].append(row)
        if _candidate(text):
            references[code(text)].add(row["page_number"])
    for page in pages:
        p = page["page"]
        plans = [uid for uid in page["islands"] if islands[uid]["t"] == "floor_plan"]
        if not plans:
            continue
        notes = {uid for uid in page["islands"] if islands[uid]["t"] in {
            "legend", "text_notes", "specification_table", "heading", "sheet_index"}}
        for uid in plans:
            view = islands[uid]
            segments = list(_endpoints(view, lines))
            entries, context = [], []
            for row in by_page[p]:
                linked = set(row.get("island_ids") or ())
                label = row["text"].strip()
                token = code(label)
                on_plan = uid in linked
                if not on_plan and linked and not linked & notes:
                    continue
                if not on_plan:
                    context.append(row["fact_id"])
                if token not in references or (len(label.split()) > 1 and not (references[token] - {p})):
                    continue
                box = valid(row.get("bbox"))
                entries.append(dict(fact_id=row["fact_id"], printed=label, box=box,
                                    source_ids=sorted(linked), on_plan=on_plan,
                                    possible_endpoints=_tips(segments, box, view["bbox"]) if on_plan else [],
                                    matching_pages=sorted(references[token] - {p})))
            page.setdefault("location_plans", []).append(
                dict(source=uid, labels=entries, context_facts=context))
