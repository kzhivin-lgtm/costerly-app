"""7.8. Indexed candidates across sheets. Reuse the 7.5 scorer once per nominated pair."""

from collections import defaultdict

from agents.candidate_geometry import nominations
from agents.schemas.detection_registry_schema import (
    compile_detection_v5_dimension_graph,
)


def printed_item_marks(readings):
    """Find short item identifiers in the same title-block row as a printed item-number label."""
    import re

    from agents.detection_shared_sources import rectangle

    # Match a whole singular field. מספר פריטים is quantity, even next to a code.
    label = re.compile(
        r"^(?:(?:מספר|מס[׳'’.])\s+ה?פריט|item\s*(?:no\.?|number|#)|номер\s+(?:изделия|позиции))\s*[:#]?\s*$",
        re.I,
    )
    token = re.compile(r"[-–־#\s]*(?:[A-Za-zא-ת]{1,3}[-–־])?(\d{1,4}[A-Za-z]?)[-–־\s]*")
    numbers = defaultdict(list)
    labels = []
    for f in readings:
        box = rectangle(f.get("bbox"))
        if not box:
            continue
        text = f["text"].strip()
        if label.fullmatch(text):
            labels.append((f, box))
        elif match := token.fullmatch(text):
            numbers[f["page_number"]].append((match[1].lstrip("0") or "0", f, box))
    result = defaultdict(dict)
    for f, b in labels:
        x, y, r, h = b
        vertical = h - y > r - x
        if vertical:
            x, y, r, h = y, x, h, r
        for value, src, other in numbers[f["page_number"]]:
            ox, oy, orr, oh = other
            if vertical:
                ox, oy, orr, oh = oy, ox, oh, orr
            if (
                abs((y + h - oy - oh) / 2) <= 0.6 * (h - y)
                and max(x - orr, ox - r, 0) <= 3 * (r - x)
                and max(h - y, oh - oy) < 4 * min(h - y, oh - oy)
            ):
                result[f["page_number"]].setdefault(
                    value,
                    {
                        "mark": value,
                        "label_ref": f["fact_id"],
                        "value_ref": src["fact_id"],
                    },
                )
    return {page: list(items.values()) for page, items in result.items()}


def _rank(scores, reasons, pages):
    """Only a numeric signature competes. Either endpoint can retain a tie."""
    ranking = {}
    top = {}
    for edge, why in reasons.items():
        if why != {"signature"}:
            continue
        row = scores[edge]
        a, b = edge
        rank = (
            -abs(pages[a] - pages[b]),
            row["dimension_similarity_score"],
            len(row["features"]),
        )
        ranking[edge] = rank
        for uid in edge:
            top[uid] = max(top.get(uid, rank), rank)
    return {edge for edge, rank in ranking.items() if all(top[u] != rank for u in edge)}


def cross_sheet_pairs(
    inventory, groups, *, weights, ledger, readings, item_marks, projection_marks, matched=None
):
    """Run the accepted U selector and independent authored nominations."""
    from agents.candidate_captions import marked_views, projection_links

    pages = {g["group_id"]: g["page_number"] for g in groups}
    if len(set(pages.values())) < 2:
        return [], 0
    reasons = {}
    witnesses = {}
    for edge, why, third in nominations(inventory, pages, ledger):
        reasons[edge] = why
        if third:
            witnesses[edge] = sorted(third)
    explicit = {}
    refs = defaultdict(set)
    for edge, mark, ids in marked_views(readings, pages):
        explicit[edge] = mark
        reasons.setdefault(edge, set()).add("caption")
        refs[edge].update(ids)
    authored = projection_links(groups, readings, item_marks, projection_marks)
    # Score only nominated cross-sheet pairs, including zero-match projections.
    # A preexisting caption-only nomination does not require a geometry score.
    need = (reasons.keys() - explicit.keys()) | (authored.keys() - explicit.keys())
    scores = {}
    if need:
        active = {uid for edge in need for uid in edge}
        _, audit = compile_detection_v5_dimension_graph(
            [v for v in inventory if v["group_id"] in active],
            visual_groups=[g for g in groups if g["group_id"] in active],
            weights=weights,
            allowed_pairs=need,
            cross_sheet_only=True,
        )
        scores = {
            (s["group_id_a"], s["group_id_b"]): s
            for s in audit["dimension_similarity_candidates"]
        }
    dropped = _rank(scores, reasons, pages)
    for edge, proof in authored.items():
        reasons.setdefault(edge, set()).update(("item_number", "projection"))
        refs[edge].update(proof["caption_refs"])
        refs[edge].update(proof["call_refs"])
        for uid in edge:
            for field in item_marks[pages[uid]]:
                if field["mark"] == proof["number"]:
                    refs[edge].update((field["value_ref"], field["label_ref"]))
    result = []
    for edge in reasons.keys() - (dropped - authored.keys()):
        a, b = edge
        if matched is not None and edge in scores:
            matched[edge] = scores[edge]
        row = dict(
            a=a,
            b=b,
            score=scores.get(edge, {}).get("dimension_similarity_score"),
            reasons=sorted(reasons[edge]),
        )
        if edge in explicit:
            row["author_mark"] = explicit[edge]
        if edge in authored:
            proof = authored[edge]
            row.update(
                author_mark=proof["number"],
                plan=proof["source"],
                elevation=proof["label"].upper(),
            )
        if edge in witnesses:
            row["witness_ids"] = witnesses[edge]
        if refs.get(edge):
            row["source_fact_ids"] = sorted(refs[edge])
        result.append(row)
    return result, len(scores)
