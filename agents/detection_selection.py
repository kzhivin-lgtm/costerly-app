"""Select a working transcript once. Provider observations stay available for audit."""

import re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from html import escape, unescape

from agents.detection_observations import suspicious, text_key
from agents.detection_page_fusion import (
    center,
    inside,
    measurement,
    reading_key,
    same,
    valid,
)


def _words(text):
    return re.findall(r"\w+", text_key(text))


def _lines(block, options):
    """Compare one line to one line. Never discard a partially covered paragraph."""
    box = valid(block.get("bbox"))
    lines = [v for v in block["text"].splitlines() if v.strip()]
    if not box or not lines:
        return []
    x, y, r, b = box
    height = (b - y) / len(lines)
    selected = []
    for i, line in enumerate(lines):
        band = (x, y + i * height, r, y + (i + 1) * height)
        matches = []
        for row in options:
            other = valid(row.get("bbox"))
            if not other or not inside(center(other), band) or not same(band, other):
                continue
            if suspicious(row["text"]) or measurement(row["text"]):
                continue
            if len(lines) > 1 and not row.get("derived_line"):
                continue
            if not 0.55 <= len(row["text"]) / len(line) <= 1.7:
                continue
            # A mixed-script paragraph can also contain entirely transliterated
            # lines. Require the same script shift and geometry on those lines.
            shift = (
                len(lines) > 1
                and suspicious(block["text"])
                and len(re.findall("[a-z]", line, re.IGNORECASE)) > len(line) / 2
                and len(re.findall("[а-яё]", row["text"], re.IGNORECASE))
                > len(row["text"]) / 2
            )
            if (
                not shift
                and not suspicious(line)
                and _words(line) != _words(row["text"])
            ):
                continue
            # A code or a real dimension cannot disappear in a text repair.
            if re.findall(r"\d{2,}|\b\d|\d\b", line) != re.findall(
                r"\d{2,}|\b\d|\d\b", row["text"]
            ):
                continue
            matches.append(row)
        if len(matches) != 1:
            return []
        selected.append(matches[0])
    return selected if len({r["reading_id"] for r in selected}) == len(lines) else []


def _corroborated(native, google):
    """Require the complete native span to be printed at the same location."""
    words = sorted(
        (center(box)[1], i, center(box)[0], r)
        for i, r in enumerate(google)
        if not r.get("derived_line")
        and not r.get("members")
        and (box := valid(r.get("bbox")))
    )
    ys = [w[0] for w in words]
    for span in native:
        box = valid(span.get("bbox"))
        tokens = _words(span["text"])
        if not box or not tokens or suspicious(span["text"]):
            continue
        strip = words[bisect_left(ys, box[1]) : bisect_right(ys, box[3])]
        parts = [
            r
            for _, r in sorted((i, r) for _, i, x, r in strip if box[0] <= x <= box[2])
        ]
        if parts and [w for r in parts for w in _words(r["text"])] == tokens:
            yield span, parts


def _table_edits(pc, pairs):
    """Trust two independent readers only within one located cell or anchored row."""
    cells = pc.get("table_cells", ())
    edits = defaultdict(dict)
    if not pairs:
        return edits
    counts = Counter((c["table"], c["text"].strip()) for c in cells)
    known = {(c["table"], tuple(_words(c["text"]))) for c in cells}
    by_row = defaultdict(list)
    for c in cells:
        if pos := valid(c.get("bbox")):
            by_row[c["table"], c["row"]].append(pos)
    for cell in cells:
        text = cell["text"].strip()
        table = valid(cell.get("table_bbox"))
        if not table or not text or cell.get("support") or measurement(text):
            continue
        if counts[cell["table"], text] != 1:
            continue
        siblings = by_row[cell["table"], cell["row"]]
        loc = valid(cell.get("cell_bbox"))
        matches = []
        for span, parts in pairs:
            pos = valid(span["bbox"])
            if not inside(center(pos), loc or table):
                continue
            if not loc and not any(
                s and min(s[3], pos[3]) > max(s[1], pos[1]) for s in siblings
            ):
                continue
            if (cell["table"], tuple(_words(span["text"]))) in known:
                continue
            if re.findall(r"\d+", span["text"]) != re.findall(r"\d+", text):
                continue
            if (
                SequenceMatcher(None, text_key(text), text_key(span["text"])).ratio()
                >= 0.72
            ):
                matches.append((span, parts))
        if len(matches) == 1:
            span, parts = matches[0]
            edits[table][text] = span["text"]
            cell.update(
                original_text=text,
                text=span["text"],
                bbox=span["bbox"],
                support=[span["reading_id"], *(r["reading_id"] for r in parts)],
            )
    return edits


def _rewrite_table(row, edits):
    corrections = edits.get(valid(row.get("bbox")))
    if not corrections:
        return

    def change(match):
        key = unescape(match[2]).strip()
        if key not in corrections:
            return match[0]
        return match[1] + escape(corrections[key]) + match[3]

    updated = re.sub(
        r"(<t[dh]\b[^>]*>)([^<>]*)(</t[dh]>)", change, row["text"], flags=re.IGNORECASE
    )
    if updated != row["text"]:
        row["text"] = updated


def selected_rows(evidence, rows):
    """Apply the same decision to separately constructed copies, including crop results."""
    rejected = defaultdict(list)
    rejected_ids = set()
    for pc in evidence.get("page_comparison", ()):
        audit = pc.get("selection", {})
        winners = defaultdict(list)
        for mark in pc.get("marks", ()):
            if mark.get("text") and (pos := valid(mark.get("bbox"))):
                winners[reading_key(mark["text"])].append(pos)
        for entry in (*audit.get("discarded", ()), *audit.get("substitutions", ())):
            original = entry.get("observation")
            if original and original.get("reading_id"):
                rejected_ids.add((pc["page_number"], original["reading_id"]))
            if original and (box := valid(original.get("bbox"))):
                key = reading_key(original["text"])
                if not any(same(pos, box) for pos in winners.get(key, ())):
                    rejected[pc["page_number"], key].append(box)
    if not rejected and not rejected_ids:
        return rows
    return [
        r
        for r in rows
        if (
            r.get("page_number", r.get("page")),
            r.get("source_reading_id", r.get("reading_id")),
        )
        not in rejected_ids
        and not any(
            same(valid(r.get("bbox")), box)
            for box in rejected.get(
                (r.get("page_number", r.get("page")), reading_key(r["text"])), ()
            )
        )
    ]


def select_working_evidence(evidence):
    """Apply page-scoped choices before issuing facts, including for saved OCR inputs."""
    by_page = {
        pc["page_number"]: pc
        for pc in evidence.get("page_comparison", ())
        if pc.get("status") == "complete" and "selection" not in pc
    }
    if not by_page:
        return
    changes = {}
    for page, pc in by_page.items():
        marks = pc.get("marks", ())
        supported = {
            ref
            for m in marks
            for k in ("support", "drawing_support")
            for ref in m.get(k, ())
        }
        rejected = {ref for m in marks for ref in m.get("alternatives", ())} - supported
        rejected.update(pc.get("suppressed_lines", ()))
        google = [
            r for r in pc.get("google", ()) if r.get("reading_id") not in rejected
        ]
        native = [
            r
            for r in evidence.get("text_blocks", ())
            if r.get("page_number") == page and r.get("source") == "native_pdf_text"
        ]
        pairs = list(_corroborated(native, google)) if native else []
        tables = _table_edits(pc, pairs)
        audit = pc["selection"] = {"discarded": [], "substitutions": []}
        audit["discarded"].extend(
            {"collection": "google", "observation": r}
            for r in pc.get("google", ())
            if r.get("reading_id") in rejected
        )
        changes[page] = (rejected, tables, pairs, audit, google)
        if "discovery_google" in pc:
            pc["discovery_google"] = [
                r for r in pc["discovery_google"] if r.get("reading_id") not in rejected
            ]
    for key in (
        "numeric_labels",
        "literal_items",
        "text_blocks",
        "document_identity_sources",
    ):
        if not evidence.get(key):
            continue
        kept = []
        for row in evidence[key]:
            p = row.get("page_number", row.get("page"))
            if p not in changes or not row.get("text"):
                kept.append(row)
                continue
            rejected, tables, pairs, audit, google = changes[p]
            if row.get("reading_id") in rejected:
                audit["discarded"].append({"collection": key, "observation": row})
                continue
            text = row["text"]
            if "<table" in text.lower():
                row = dict(row)
                _rewrite_table(row, tables)
                if text != row["text"]:
                    audit["substitutions"].append(
                        {
                            "collection": key,
                            "original": text,
                            "winners": [row.get("reading_id", row.get("ref"))],
                        }
                    )
            elif (
                row.get("source") == "mistral_ocr" or key == "document_identity_sources"
            ) and not measurement(text):
                winners = []
                if suspicious(text):
                    winners = _lines(row, google)
                if not winners and (box := valid(row.get("bbox"))):
                    agrees = [
                        s
                        for s, _ in pairs
                        if same(valid(s["bbox"]), box)
                        and _words(s["text"]) != _words(text)
                        and len(_words(s["text"])) == len(_words(text))
                        and re.findall(r"\d+", s["text"]) == re.findall(r"\d+", text)
                    ]
                    if len(agrees) == 1:
                        winners = agrees
                if winners:
                    audit["substitutions"].append(
                        {
                            "observation": row,
                            "winners": [w["reading_id"] for w in winners],
                        }
                    )
                    for w in winners:
                        if key == "document_identity_sources":
                            kept.append(
                                dict(
                                    row,
                                    text=w["text"],
                                    bbox=w["bbox"],
                                    ref=w["reading_id"],
                                )
                            )
                        elif w.get("source") != "native_pdf_text":
                            kept.append(
                                {
                                    "text": w["text"],
                                    "page_number": p,
                                    "bbox": w["bbox"],
                                    "reading_id": w["reading_id"],
                                    "source": "google_page",
                                    "block_type": "text",
                                }
                            )
                    continue
            kept.append(row)
        evidence[key] = kept
    paired = evidence.get("paired_ocr") or {}
    if "readings" in paired:
        paired["readings"] = selected_rows(evidence, paired["readings"])
