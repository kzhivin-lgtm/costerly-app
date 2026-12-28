"""Transient geometry for numeric labels in the isolated PDF reader.

Nothing here is a vote. Keep the printed text, its painted box and the actual
stroke coordinates separate. Do not import the server from this subprocess.
"""
from math import atan2, degrees

import fitz


def _fonts(page):
    result = {}
    for ref, extension, _, name, _, encoding, *_ in page.get_fonts():
        if not ref or extension not in {"ttf", "otf"} or encoding != "Identity-H":
            continue
        key = name.split("+")[-1]
        result[key] = ref if key not in result else None
    return result


def _outline(font, glyph):
    mupdf = fitz.mupdf
    path = mupdf.fz_outline_glyph(font.this, glyph, mupdf.FzMatrix(1, 0, 0, 1, 0, 0))
    if path:
        box = mupdf.fz_bound_path(path, mupdf.FzStrokeState(None), mupdf.FzMatrix(1, 0, 0, 1, 0, 0))
        if box.x0 < box.x1 and box.y0 < box.y1:
            return (box.x0, box.y0, box.x1, box.y1)


def _ink(trace, origins, size, turn, font, paths):
    if not font or trace["type"] != 0 or trace["opacity"] < 1:
        return None
    points = []
    for (code, glyph, *_), (x, y) in zip(trace["chars"], origins, strict=True):
        if font.has_glyph(code) != glyph:
            return None
        key = (trace["font"], glyph)
        if key not in paths:
            paths[key] = _outline(font, glyph)
        if not paths[key]:
            return None
        a, b, c, d = paths[key]
        for u, v in ((a * size, -b * size), (c * size, -d * size)):
            for _ in range(turn // 90):
                u, v = -v, u
            points.append((x + u, y + v))
    xx, yy = zip(*points)
    return min(xx), min(yy), max(xx), max(yy)


def page_marks(page, dpi, strokes, *, fills=None):
    scale = dpi / 72
    matrix = page.rotation_matrix
    font_ids = _fonts(page)
    fonts, paths, runs = {}, {}, {}
    ambiguous = set()
    text_steps = set()
    for trace in page.get_texttrace():
        # Even nonnumeric and invisible text breaks an ordered pair of ticks.
        text_steps.add(trace["seqno"])
        chars = trace["chars"]
        if not chars or trace["type"] not in (0, 1) or trace["opacity"] <= 0:
            continue
        text = "".join(chr(c[0]) if 0 <= c[0] <= 0x10ffff else "?" for c in chars).strip()
        if not text.isdecimal() or len(text) > 12:
            continue
        dx, dy = trace["dir"]
        angle = degrees(atan2(matrix.b * dx + matrix.d * dy, matrix.a * dx + matrix.c * dy))
        turn = 90 * round(angle / 90)
        if abs(angle - turn) > .5:
            continue
        turn %= 360
        seq = trace["seqno"]
        if seq in runs:
            ambiguous.add(seq)
            continue
        box = fitz.Rect()
        for ch in chars:
            box |= fitz.Rect(ch[3])
        rect = tuple(round(v * scale, 3) for v in box * matrix)
        size = round(trace["size"] * scale, 2)
        if size <= 0 or rect[0] >= rect[2] or rect[1] >= rect[3]:
            continue
        ink = None
        ref = font_ids.get(trace["font"])
        if ref:
            try:
                if ref not in fonts:
                    fonts[ref] = fitz.Font(fontbuffer=page.parent.extract_font(ref)[-1])
                origins = [tuple(round(v * scale, 3) for v in fitz.Point(ch[2]) * matrix) for ch in chars]
                ink = _ink(trace, origins, size, turn, fonts[ref], paths)
            except (AttributeError, RuntimeError, ValueError, TypeError, OSError):
                fonts[ref] = None
        runs[seq] = (text, rect, turn, size, ink)
    for seq in ambiguous:
        runs.pop(seq)
    # Ordered, filled end marks distinguish coincident zeros and repeated labels.
    # Keep just the two nearest marks on each side, stopping at any other text.
    ends = {}
    if strokes and runs:
        if fills is None or None in fills or not text_steps.isdisjoint(fills):
            log = page.get_bboxlog()
            text_steps = {i for i, row in enumerate(log) if row[0].endswith("text")}
            fills = {i: row[1] for i, row in enumerate(log) if row[0] == "fill-path"}
        for seq in runs:
            neighbors = []
            for step in (-1, 1):
                pair = []
                for distance in range(1, 13):
                    j = seq + step * distance
                    if j < 0 or j in text_steps:
                        break
                    if j in fills:
                        pair.append((j, tuple(v * scale for v in fitz.Rect(fills[j]) * matrix)))
                        if len(pair) == 2:
                            break
                neighbors.append(pair)
            if any(len(pair) == 2 for pair in neighbors):
                ends[seq] = neighbors
    return dict(runs=runs, ends=ends, strokes=strokes.tobytes(), dpi=dpi)
