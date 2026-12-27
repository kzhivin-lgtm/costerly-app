"""Page-local decisions for disputed OCR. Keep source rows intact for diagnostics."""

import re
import unicodedata
from collections import defaultdict

from agents.detection_coordinates import near_contains
from agents.detection_page_fusion import (
    _metric_unit,
    center,
    inside,
    measurement,
    reading_key,
    same,
    valid,
)


def provider(row):
    name = row.get("lane") or row.get("source") or ""
    name = name.split("_", 1)[0].casefold()
    return "rapid" if name == "rapidocr" else name


def value_key(text):
    # Retain signs, significant zeros, letters and separators in identifiers.
    if measurement(text):
        return reading_key(text)
    text = unicodedata.normalize("NFC", text).casefold().strip()
    text = re.sub(r"(?<=\w)\s*[-‐‑]\s*(?=\w)", "-", text)
    from agents.detection_observations import text_key

    return text_key(text)


def complete_readings(rows):
    """A line and its own constituent observations get one vote at this location."""
    fragments = set()
    for line in rows:
        if not (
            line.get("word_numbers") or line.get("word_refs") or line.get("members")
        ):
            continue
        box = valid(line.get("bbox"))
        if not box:
            continue
        ids = set(line.get("word_refs") or line.get("members") or ())
        numbers = set(line.get("word_numbers") or ())
        for word in rows:
            if (
                word is line
                or provider(word) != provider(line)
                or word.get("tile") != line.get("tile")
            ):
                continue
            if not (
                word.get("reading_id") in ids or word.get("word_number") in numbers
            ):
                continue
            wb = valid(word.get("bbox"))
            if (
                wb
                and inside(center(wb), box)
                and word["text"].casefold() in line["text"].casefold()
            ):
                fragments.add(id(word))
    return [r for r in rows if id(r) not in fragments]


def support(rows):
    """Discard a conflicted provider's vote. Page and crop share one identity."""
    votes = defaultdict(set)
    for r in rows:
        name = provider(r)
        if name not in {"google", "mistral", "native", "rapid"}:
            continue
        if name == "rapid" and (
            not measurement(r["text"]) or (r.get("confidence") or 0) < 0.7
        ):
            continue
        votes[name].add(value_key(r["text"]))
    counts = defaultdict(set)
    for name, keys in votes.items():
        if len(keys) == 1:
            counts[next(iter(keys))].add(name)
    whole = {
        value_key(r["text"])
        for r in rows
        if not (r.get("members") or r.get("derived_line")) or not measurement(r["text"])
    }
    winners = [k for k, names in counts.items() if len(names) >= 2 and k in whole]
    return winners[0] if len(winners) == 1 else None


def kind(view):
    return view.get("t") or view.get("representation_kind")


def containing(box, views):
    return [v for v in views if (b := valid(v.get("bbox"))) and inside(center(box), b)]


def administrative(box, views):
    """Only suppress evidence inside a stamp or key. A drawing can overlap it."""
    owners = containing(box, views)
    return (
        bool(owners)
        and all(kind(v) in {"title_block", "legend"} for v in owners)
        and any(
            near_contains(b, box)
            for v in owners
            if (b := valid(v.get("bbox")))
        )
    )


_FIELD = re.compile(
    r"(?:\b(?:material|finish|colour|color|grade|coating|veneer|laminate|paint|"
    r"материал|отделка|цвет|покрытие|шпон|марка|חומר|גמר|צבע|פורניר|"
    r"mdf|hdf|osb|hpl|мдф|хдф|дсп|лдсп)\b)",
    re.IGNORECASE,
)
_CODE = re.compile(r"(?=.*[^\W\d_])(?=.*\d)[\w./+#‐‑-]+(?:\s*[-‐‑/]\s*[\w.]+)*$")


def technical(text):
    s = re.sub(r"\s*([-‐‑/])\s*", r"\1", text.strip())
    return bool(_CODE.fullmatch(s) or re.fullmatch(r"[^\W\d_]{1,10}\s+\d[\w./-]*", s))


def _parameters(text):
    """Compare the values inside a phrase without voting on the surrounding prose."""
    tokens = value_key(text).split()
    for i, token in enumerate(tokens):
        token = token.strip("()[]{}.,;:")
        if not any(c.isdigit() for c in token):
            continue
        if measurement(token):
            unit = (
                _metric_unit(tokens[i + 1].strip("()[]{}.,;:"))
                if i + 1 < len(tokens)
                else None
            )
            yield reading_key(token + (unit or ""))
        else:
            yield token


def conflict_kind(rows, owners, nearby, vectors=()):
    texts = [r["text"] for r in rows]
    if any(measurement(t) for t in texts):
        return "dimension"
    if any(technical(t) for t in texts):
        return "technical"
    if (
        any(
            kind(v) in {"material_sample", "schedule", "specification_table"}
            for v in owners
        )
        or any(r.get("material_field") or r.get("leader_endpoint") for r in rows)
        or any(_FIELD.search(t) for t in texts)
    ):
        return "material"
    b = valid(rows[0]["bbox"])
    h = b[3] - b[1]
    # Require a leader from the label to the drawing's core.
    for v in owners:
        core = valid(v.get("core_bbox"))
        if (
            core
            and not inside(center(b), core)
            and any(
                (inside(s[:2], b) and inside(s[2:], core) and not inside(s[2:], b))
                or (inside(s[2:], b) and inside(s[:2], core) and not inside(s[:2], b))
                for s in vectors
            )
        ):
            return "material"
    # A label must be on this row, close to the value, in the same island.
    for r in nearby:
        other = valid(r.get("bbox"))
        if not other or abs(center(other)[1] - center(b)[1]) > 0.65 * h:
            continue
        if (
            max(other[0] - b[2], b[0] - other[2]) <= 3 * h
            and _FIELD.search(r["text"])
            and containing(other, owners)
        ):
            return "material"
    if len({tuple(_parameters(t)) for t in texts}) > 1:
        return "technical"
    return None


def comparable_alternatives(a, b):
    from agents.detection_observations import comparable

    if comparable(a, b):
        return True
    # Full codes can have different word counts if a separator is disputed.
    return all(technical(r["text"]) for r in (a, b)) and all(
        a.get(k) is None or b.get(k) is None or a[k] == b[k]
        for k in ("cell_id", "tile", "paragraph")
    )


def local_readings(region, refs):
    rows = [refs[i] for i in region.get("refs", ()) if i in refs]
    return complete_readings(
        [r for r in rows if same(valid(r.get("bbox")), region["bbox"])]
    )
