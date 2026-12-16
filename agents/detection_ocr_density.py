"""Local OCR plausibility checks. No comparisons between different drawing regions."""
from collections import Counter, defaultdict
from io import BytesIO
import re
from statistics import median

import numpy as np
from PIL import Image

from agents.detection_shared_sources import rectangle
from use_cases.manufacturing_lexicon import manufacturing_signal

_WORD = re.compile(r"[^\W_]+(?:[./-][^\W_]+)*")
_ZERO_TAIL = re.compile(r"\s*([1-9]\d+)(?:\s+0){3,}\s*")
_FRACTIONS = re.compile(r"(?:\d+/\d+\s+){7,}\d+/\d+")
_CODE = re.compile(r"(?<!\w)[A-ZА-Я]{1,6}\s*[-–]?\s*\d+[A-ZА-Я]?(?!\w)")
_LAYOUT = re.compile(r"\b(?:rowspan|colspan)=\d+")
_UNITS = re.compile(r"\d\s*(?:mm|cm|м[м]?|см|מ[״\"]?מ)\b", re.I)


def _tokens(text):
    return _WORD.findall(_LAYOUT.sub(" ", text).casefold())


def _lines_and_capacity(image, box, frame, glyph_height):
    # Map page pixels onto the image actually used by Discovery. Ignore ruling
    # lines. Density is supporting evidence only, never a stand-alone veto.
    w, h = frame["width"], frame["height"]
    x, y, u, v = (round(a*b/c) for a, b, c in zip(
        box, image.size*2, (w, h)*2))
    if not (0 <= x < u <= image.width and 0 <= y < v <= image.height):
        return None
    ink = np.asarray(image.crop((x, y, u, v)).convert("L")) < 190
    ink[:, ink.mean(axis=0) > .76] = False
    used = ink.mean(axis=1)
    active = (used > 0) & (used < .76)
    if not active.any():
        return None
    bands = int(np.count_nonzero(np.diff(np.r_[False, active].astype(int)) == 1))
    char_width = max(1., glyph_height * image.width / w * .42)
    return bands, max(1, int((u-x) / char_width)) * bands


def _covered_scale_caption(match, other, image, box, frame):
    """Quarantine a zero loop only if the glyphs belong to a scale and its caption."""
    if not any(re.fullmatch(r"1\s*:\s*[1-9]\d*", p["text"].strip()) for p in other):
        return
    if not any(sum(c.isalpha() for c in p["text"]) >= 2 for p in other):
        return
    if any(match[1] in p["text"] for p in other):
        return
    sx, sy = image.width / frame["width"], image.height / frame["height"]
    x, y, u, v = (round(a*s) for a,s in zip(box, (sx,sy,sx,sy)))
    if not (0 <= x < u <= image.width and 0 <= y < v <= image.height):
        return
    ink = np.asarray(image.crop((x,y,u,v)).convert("L")) < 190
    ink[ink.mean(axis=1) > .76, :] = False
    total = int(ink.sum())
    if not total:
        return
    for peer in other:
        left, top, right, bottom = rectangle(peer["bbox"])
        if left < box[0]-3 or right > box[2]+3 or top < box[1]-3 or bottom > box[3]+3:
            continue
        ink[max(0, round(top*sy)-y-2):round(bottom*sy)-y+2,
            max(0, round(left*sx)-x-2):round(right*sx)-x+2] = False
    remaining = int(ink.sum())
    if not remaining:
        return dict(reason="unsupported_scale_loop", ink_pixels=total, residual_pixels=remaining,
                    alternatives=[p["fact_id"] for p in other])


def _decision(raw, peers, image, box, frame, plain):
    other = [p for p in peers if p["text"].strip()]
    if not other:
        return
    if match := _ZERO_TAIL.fullmatch(raw):
        return _covered_scale_caption(match, other, image, box, frame)
    text = plain(raw)
    words = _tokens(text)
    if len(words) < 7:
        return
    counts = Counter(words)
    peer_text = " ".join(p["text"] for p in other)
    evidence = Counter(_tokens(peer_text))
    if not evidence:
        return
    common = sum((counts & evidence).values())
    if len(counts) == 1 and common:
        return
    # A corroborated repeated schedule, including individual dimensions, stays.
    if common >= .5*len(words) or any(plain(p["text"]) == text for p in other):
        return
    fraction = bool(_FRACTIONS.fullmatch(text))
    if fraction and any("/" in s and s in evidence for s in words):
        return
    repeated = sum(n for w,n in counts.items() if n >= 4 and n > 3*evidence[w])
    # Extremely repetitive prose can fill most of a box even when
    # the competing source has large numbers of word-level entries.
    loop = repeated >= .45*len(words)
    runaway = repeated >= .80*len(words) and len(words) >= 32
    table = bool(re.search(r"<(?:tr|td|table)\b", raw, re.I))
    # Do not suppress mixed production notes, units or an item mark with a
    # spurious tail. Such cases still go through the existing span cleaner.
    # Split table cells before looking for production markers. Flattening
    # their separators turns a column heading plus a date into a false code.
    semantic = re.sub(r"(?<!\w)\d+(?:[./]\d+)+(?!\w)", " ", _LAYOUT.sub(" ", text))
    semantic = re.sub(r"(?<!\w)\d+\s*[.:](?=\s)", " ", semantic)
    cells = re.split(r"[|;\n]", semantic)
    if _UNITS.search(text) or any(_CODE.search(s) or manufacturing_signal(s) for s in cells if s.strip()):
        return
    heights = [b[3]-b[1] for p in other if (b := rectangle(p["bbox"])) and b[2]-b[0] >= b[3]-b[1]]
    if not heights:
        return
    visual = _lines_and_capacity(image, box, frame, median(heights))
    if not visual:
        return
    bands, capacity = visual
    n = sum(map(len, words))
    peer_chars = sum(len(w)*k for w,k in evidence.items())
    dense = n > capacity * 1.35
    rows = max(len(re.findall(r"<tr\b", raw, re.I)), len(raw.splitlines()))
    too_many_lines = rows > 2*bands + 2
    unrelated = common < .18*len(words)
    overlong = n > 2.4*peer_chars
    # Unrelated text without an extreme repetition needs evidence of a
    # physical mismatch as well. A single bad read must not erase a label.
    if fraction and unrelated and (dense or overlong):
        reason = "fraction_run"
    elif loop and (dense or overlong or too_many_lines or ((table or runaway) and unrelated and len(other)>=4)):
        reason = "unsupported_repetition"
    elif unrelated and overlong and (dense or too_many_lines) and len(other)>=2:
        reason = "density_mismatch"
    else:
        return
    return dict(reason=reason, observed_lines=bands, estimated_capacity=capacity,
                rows=rows, chars=n, other_chars=peer_chars,
                alternatives=[p["fact_id"] for p in other])


def inspect_density(facts, images, frames, plain):
    """Return suspect IDs with independent local witnesses. Retain raw sources."""
    peers, candidates = defaultdict(list), defaultdict(list)
    for row in facts:
        b = rectangle(row.get("bbox"))
        if not b or row.get("coordinate_basis") == "unlocalized":
            continue
        page = row["page_number"]
        if row["source"] in {"google_page", "google_crop", "native_pdf_text"}:
            peers[page].append((row, b))
        elif row["source"] == "mistral_ocr" and (len(row["text"]) >= 40 or _ZERO_TAIL.fullmatch(row["text"])):
            candidates[page].append((row,b))
    audit = {}
    for page, entries in candidates.items():
        frame = frames.get(page,{}).get("fusion_dimensions") or {}
        if not (peers[page] and 1 <= page <= len(images) and frame.get("width") and frame.get("height")):
            continue
        with Image.open(BytesIO(images[page-1])) as image:
            for row, box in entries:
                x,y,u,v = box
                nearby = [r for r,b in peers[page] if x <= (b[0]+b[2])/2 <= u and y <= (b[1]+b[3])/2 <= v]
                finding = _decision(row["text"], nearby, image, box, frame, plain)
                if finding:
                    audit[row["fact_id"]] = finding
    return audit
