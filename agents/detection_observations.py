"""Preserve provider observations. Only deduplicate in page-local working evidence."""

from __future__ import annotations

from collections import defaultdict
import re
import unicodedata

# Never span a newline, XML tag, or a table cell. A match signals review only.
_COUNT = re.compile(
    r"(?<!\w)\d{1,5}(?:(?:[ \t\xa0\u2009\u202f]*[/,;|][ \t\xa0\u2009\u202f]*|[ \t\xa0\u2009\u202f]+)\d{1,5}){31,}(?!\w)"
)
_MIXED = re.compile(r"[^\W\d_]{4,}", re.UNICODE)


def counting(text):
    for match in _COUNT.finditer(text):
        seq = [int(s) for s in re.findall(r"\d+", match[0])]
        if sum(b == a + 1 for a, b in zip(seq, seq[1:])) >= 0.95 * (len(seq) - 1):
            yield match


def screen(rows, *, source="mistral_ocr", field="text"):
    """Leave original strings on the saved record, not in the working transcript."""
    pending = []
    for row in rows:
        if row.get("source", source) != source:
            continue
        raw = row.get(field)
        if not isinstance(raw, str) or len(raw) < 63:
            continue
        matches = list(counting(raw))
        if not matches:
            continue
        row.setdefault("original_" + field, raw)
        for hit in reversed(matches):
            raw = raw[: hit.start()] + " " + raw[hit.end() :]
        row[field] = raw.strip()
        pending.append(
            {
                "page_number": row.get("page_number"),
                "bbox": row.get("bbox"),
                "source_image_id": row.get("source_image_id"),
                "reason": "counting_sequence",
                "runs": len(matches),
            }
        )
    return pending


def suspicious(text):
    return (
        any(re.search("[а-яё]", w, re.I) and re.search("[a-z]", w, re.I) for w in _MIXED.findall(text))
        or "\ufffd" in text
    )


def text_key(text):
    text = unicodedata.normalize("NFC", text).casefold()
    text = re.sub(r"(?m)^[ \t]*#{1,6}[ \t]+", "", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"(?<=[^\W\d])\s+[–—-]\s+(?=[^\W\d])", " ", text)
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    # A label can end at a word boundary or include its punctuation.
    if re.fullmatch(r"[^\W\d_]{2,}[:,]", text.strip()):
        text = text.strip()[:-1]
    # A tag has a letter prefix followed by a hyphen and digits.
    if re.fullmatch(r"[^\W\d_]+\s*[-‐‑]\s*\d+", text.strip()):
        text = re.sub(r"\s*[-‐‑]\s*", "-", text)
    return " ".join(text.split())


def separate_word_and_punctuation(a, b):
    """Two atomic tokens in the same provider paragraph can have overlapping boxes."""
    if (not a.get("source") or a.get("paragraph") is None
            or any(a.get(k) != b.get(k) for k in ("source", "page_number", "tile", "paragraph"))
            or a.get("derived_line") or b.get("derived_line")
            or a.get("word_number") is None or b.get("word_number") is None
            or a["word_number"] == b["word_number"]):
        return False
    x, y = a["text"].strip(), b["text"].strip()
    # Keep signs, units, operators, codes and standalone letter references comparable.
    punctuation = "()[]{}.,:;!?«»。，：、（）"
    return ((len(x) == 1 and x in punctuation and len(y) >= 2 and y.isalpha())
            or (len(y) == 1 and y in punctuation and len(x) >= 2 and x.isalpha()))


def comparable(a, b):
    """A token inside a phrase is not a competing transcription."""
    if a.get("cell_id") and b.get("cell_id") and a["cell_id"] != b["cell_id"]:
        return False
    if any(a.get(k) is not None and b.get(k) is not None and a[k] != b[k] for k in ("tile", "paragraph")):
        return False
    from agents.detection_page_fusion import measurement

    x, y = a["text"], b["text"]
    if separate_word_and_punctuation(a, b):
        return False
    if measurement(x) and measurement(y):
        return True
    if measurement(x) != measurement(y):
        return False
    return (len(text_key(x).split()) > 1) == (len(text_key(y).split()) > 1)


def combine(package, facts):
    """Short aliases are page scoped. Keep a complete typed reverse index."""
    from agents.detection_page_fusion import valid, same, reading_key, measurement, center

    evidence = package.get("evidence", {})
    by_page = defaultdict(list)
    for f in facts:
        by_page[f["page_number"]].append(dict(f, ref=f["fact_id"]))
    for pc in evidence.get("page_comparison", []):
        p = pc["page_number"]
        for r in pc.get("marks", []):
            if r.get("bbox") and r.get("text"):
                by_page[p].append(dict(r, source="confirmed", ref=r["id"]))
    for i, r in enumerate(evidence.get("numeric_labels", [])):
        if measurement(r["text"]):
            by_page[r["page_number"]].append(dict(r, source="rapidocr", ref=r.get("reading_id", f"r{i}")))
    for i, r in enumerate(evidence.get("document_identity_sources", [])):
        if r.get("text"):
            by_page[r["page"]].append(dict(r, source="identity", ref=r.get("ref", f"i{i}")))
    result = {}
    for page, items in by_page.items():
        cells = defaultdict(list)
        by_suspicion = defaultdict(list)
        merged = []
        for row in items:
            b = valid(row.get("bbox"))
            text = row["text"]
            key = reading_key(text) if measurement(text) else text_key(text)
            if not key:
                continue
            refs = list(
                dict.fromkeys([row["ref"], *row.get("support", ()), *row.get("drawing_support", ())])
            )
            neighbors = []
            if b:
                x, y = (int(n // 64) for n in center(b))
                nearby = [(i, j) for i in range(x - 1, x + 2) for j in range(y - 1, y + 2)]
                neighbors = [r for cell in nearby for r in cells.get((cell, key), ()) if same(r["box"], b)]
            matches = [
                r
                for r in neighbors
                if r["key"] == key and (r.get("cell_id") or row.get("cell_id")) in (None, r.get("cell_id"))
            ]
            if len(matches) == 1:
                r = matches[0]
                if row["source"] == "confirmed":
                    r.update(text=text, box=b)
                r["refs"] = list(dict.fromkeys(r["refs"] + refs))
                continue
            r = dict(
                id=f"e{len(merged) + 1}", key=key, text=text, box=b, refs=refs, cell_id=row.get("cell_id")
            )
            if b:
                odd = suspicious(text)
                for cell in nearby:
                    for other in by_suspicion.get((cell, not odd), ()):
                        if same(other["box"], b) and comparable(r, other):
                            (r if odd else other)["suspect"] = True
                by_suspicion[((x, y), odd)].append(r)
                cells[((x, y), key)].append(r)
            merged.append(r)
        result[page] = merged
    return result
