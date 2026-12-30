"""Run-local PDF path geometry shared by native inspection and dimension selection."""

import struct
import zlib
from struct import Struct

# MuPDF path records use single-precision points. Preserve path boundaries,
# paint type, bounds, straight segments, curve count and order of commands.
# Curve counts and closure suffice to recognize circular reference glyphs.
MAX_PAGE_CONTENT_BYTES = 8_000_000
PACKET_ERRORS = (
    KeyError,
    ValueError,
    TypeError,
    IndexError,
    ArithmeticError,
    struct.error,
    zlib.error,
)
TYPES = ("s", "f", "fs")
LINE = Struct("<B8f")
PATH = Struct("<BI4f")
COORDS = Struct("<4f")


def compact_mark(width, height):
    return 0.3 <= width <= 10 and 0.3 <= height <= 10


def axial_rail(dx, dy):
    return (dx >= 4 and dy <= 0.15) or (dy >= 4 and dx <= 0.15)


class Capture:
    def __init__(self, page):
        self.frame = (page.rect.width, page.rect.height, tuple(page.rotation_matrix))
        self.buffer = bytearray()
        self.pending = None
        self.error = False

    def add(self, path, kind):
        items = path["items"]
        rect = path["rect"]
        if len(items) == 1:
            item = items[0]
            if item[0] == "l":
                # Keep diagonal sides too. A projection arrow can be drawn
                # as three independent strokes without a compound path.
                if not compact_mark(rect[2] - rect[0], rect[3] - rect[1]):
                    dx = abs(item[1][0] - item[2][0])
                    dy = abs(item[1][1] - item[2][1])
                    if not axial_rail(dx, dy) and min(dx, dy) <= 0.15:
                        return
                self.buffer.extend(LINE.pack(kind, *rect, *item[1], *item[2]))
            # A single non-line command cannot supply a tick, line or a closed curve.
            return
        closed = path.get("closePath") or (
            len(items) >= 3 and items[0][0] == items[-1][0] == "c"
            and items[0][1] == items[-1][-1]
        )
        self.buffer.extend(PATH.pack(kind + (6 if closed else 3), len(items), *rect))
        for op in items:
            if op[0] == "l":
                self.buffer.append(1)
                self.buffer.extend(COORDS.pack(*op[1], *op[2]))
            else:
                self.buffer.append(2 if op[0] == "c" else 0)

    def record(self, path, merged):
        if self.error:
            return
        try:
            # Match list-mode MuPDF fill + stroke merging with the original fill bounds.
            if self.pending is not None:
                prev = self.pending
                self.pending = None
                if merged:
                    self.add(prev, 2)
                    return
                self.add(prev, 1)
            if path["type"] == "f":
                self.pending = path
            else:
                self.add(path, TYPES.index(path["type"]))
        except PACKET_ERRORS:
            self.error = True
            self.buffer.clear()

    def finish(self):
        if self.error:
            return None
        try:
            if self.pending is not None:
                self.add(self.pending, 1)
            return (*self.frame, zlib.compress(self.buffer, 1))
        except PACKET_ERRORS:
            return None


def parse_bytes(blob):
    data = zlib.decompress(blob)
    i = 0
    while i < len(data):
        closed = False
        if data[i] < 3:
            flag, x, y, r, b, x1, y1, x2, y2 = LINE.unpack_from(data, i)
            i += LINE.size
            items = [("l", (x1, y1), (x2, y2))]
        else:
            flag, n, x, y, r, b = PATH.unpack_from(data, i)
            closed = flag >= 6
            flag -= 6 if closed else 3
            i += PATH.size
            items = []
            for _ in range(n):
                tag = data[i]
                i += 1
                if tag == 1:
                    x1, y1, x2, y2 = COORDS.unpack_from(data, i)
                    i += COORDS.size
                    items.append(("l", (x1, y1), (x2, y2)))
                elif tag in (0, 2):
                    items.append(("c",) if tag == 2 else ("other",))
                else:
                    raise ValueError("Invalid dimension path command")
        yield {"type": TYPES[flag], "rect": (x, y, r, b), "items": items, "closePath": closed}
