"""Request-local raster and path observations. No additional model images."""

import re
from collections import defaultdict
from functools import cache, lru_cache

import cv2
import numpy as np
import pymupdf

from agents.detection_page_fusion import valid
from agents.dimension_paths import MAX_PAGE_CONTENT_BYTES, PACKET_ERRORS, parse_bytes
from agents.membership_images import _page_image

from . import documentary, limits, measurements, registration, structure
from .pipeline import observe_tile


def projected_lines(strokes, ratios):
    result = defaultdict(list)
    for s in strokes:
        if s.get("orientation") not in ("horizontal", "vertical"):
            continue
        a = int(s["orientation"] == "vertical")
        fx, fy = ratios[s["page_number"]]
        pts = [(s[name]["x"] * fx, s[name]["y"] * fy) for name in ("start", "end")]
        lo, hi = sorted(round(t[a], 2) for t in pts)
        if hi - lo > 1:
            result[s["page_number"]].append([a, round(sum(t[1 - a] for t in pts) * 0.5, 2), lo, hi])
    return result


def ruler_frame(page, size, gray):
    """Work in the precise pixel grid of the rulers and arrowheads.

    On a PDF the rounded outer raster can differ from the physical page by
    one pixel. Resampling that raster blends fine arrowheads and shifts ticks.
    Read the monochrome drawing directly at the ruler resolution in that case.
    """
    if page is None:
        return gray
    w, h = size
    matrix = pymupdf.Matrix(w / page.rect.width, h / page.rect.height)
    img = page.get_pixmap(matrix=matrix, colorspace=pymupdf.csGRAY, alpha=False)
    pixels = np.frombuffer(img.samples, dtype=np.uint8).reshape(img.height, img.width)
    return pixels if pixels.shape == (h, w) else cv2.resize(pixels, size, interpolation=cv2.INTER_AREA)


def repeated_layout(left, right):
    """A possible rigid registration needs the same physical grid on both views.

    Use the three distinct landmarks and label precision of registration.rigid.
    This only selects the raster. It never establishes an identity or a match.
    """
    common = left.keys() & right.keys()
    if len(common) < 3:
        return False
    shifts = [(left[z], right[z], registration.shift_pair(left[z], right[z])) for z in common]
    for a, b, origin in shifts:
        count = 0
        for x, y, offset in shifts:
            if registration.distance(origin, offset) <= registration.precision(a, b, x, y):
                count += 1
                if count == 3:
                    return True
    return False


def ruler_requests(doc):
    """Identify pages that need a physical raster or a probe of existing OCR pixels."""
    pending = defaultdict(dict)
    calibrated = set()

    @cache
    def landmarks(scope, uid):
        unique = {}
        for o in doc[scope].get(uid, ()):
            if o.get("b"):
                value = o["z"]
                unique[value] = None if value in unique else o
        return {k: o for k, o in unique.items() if o is not None}

    for e in doc["pairs"]:
        a, b = e["a"], e["b"]
        p, q = doc["groups"][a]["p"], doc["groups"][b]["p"]
        scope = "q" if p == q else "x"
        values = doc[scope]
        if repeated_layout(landmarks(scope, a), landmarks(scope, b)):
            for page, uid in ((p, a), (q, b)):
                if any(o.get("b") and len(o.get("vec", ())) != 1 for o in values.get(uid, ())):
                    calibrated.add(page)
        if p != q or p in calibrated:
            continue
        for _, left, right in measurements.options(values.get(a, ()), values.get(b, ())):
            if not left.get("b") or not right.get("b") or not measurements.independent(left, right):
                continue
            # Match the label band used by measurements.close, in either orientation.
            band = measurements.label_band(left, right)
            if any(
                abs(measurements.center(left["b"], i) - measurements.center(right["b"], i)) <= band
                for i in (0, 1)
            ):
                for o in (left, right):
                    if len(o.get("vec", ())) != 1:
                        pending[p][tuple(o["b"])] = o
    return calibrated, pending


class Pages:
    def __init__(self, frames, images, originals, strokes, native, pdf, projection_sources=None):
        self.sizes = {
            p: (f["fusion_dimensions"]["width"], f["fusion_dimensions"]["height"])
            for p, f in frames.items()
        }
        self.native = native
        self.projection_sources = projection_sources or {}
        self.images = images
        self.originals = originals
        self.source_sizes = self.sizes.copy()
        self.pdf_scales = {}
        # Fusion indexes integer pixel centers. The renderer rounds the outer
        # canvas up. Compare lengths in the nearest physical frame, as at 7.6.
        if pdf is not None:
            for p, size in self.source_sizes.items():
                if not 1 <= p <= len(pdf):
                    continue
                rect = pdf[p - 1].rect
                points = rect.width, rect.height
                resolution = round(min(n * 72 / d for n, d in zip(size, points)))
                frame = tuple(round(d * resolution / 72) for d in points)
                if min(frame) > 0 and all(abs(n - m) <= 1 for n, m in zip(size, frame)):
                    self.sizes[p] = frame
                self.pdf_scales[p] = tuple(d / n for d, n in zip(points, self.sizes[p]))
        ratios = {
            p: tuple(n / d for n, d in zip(size, self.source_sizes[p])) for p, size in self.sizes.items()
        }
        self.paths = projected_lines(strokes, ratios) if native else {}
        self.geometry = {}
        self.detail = {}
        self.patches = {}
        self.rules = {}
        self.pixels = {}
        self.boxes = {}
        self._limits = {}
        # Bound full-page memory per request. No global cache of documents or images.
        self.gray = lru_cache(maxsize=2)(self._read)

    def close(self):
        self.gray.cache_clear()
        del self.gray  # Release the bound reader and its document state immediately.
        self.images = self.originals = None

    def _read(self, page):
        size = self.sizes[page]
        image, _ = _page_image(page, self.source_sizes[page], self.images, self.originals)
        with image:
            gray = cv2.cvtColor(
                np.asarray(image if image.mode == "RGB" else image.convert("RGB")), cv2.COLOR_RGB2GRAY
            )
            if gray.shape[::-1] != size:
                gray = cv2.resize(gray, size, interpolation=cv2.INTER_AREA)
            return gray

    def tile(self, g):
        x, y, r, b = g["box"]
        return self.gray(g["p"])[y:b, x:r]

    def features(self, g):
        k = g["p"], tuple(g["box"])
        if k not in self.boxes:
            self.boxes[k] = observe_tile(
                self.tile(g), g["box"], self.paths.get(g["p"], ()), "on" if self.native else "off"
            )
        return self.boxes[k]

    def get(self, r, u, o, a):
        p = r["groups"][u]["p"]
        key = p, tuple(o["b"]), a
        if key not in self._limits:
            self._limits[key] = limits.measure(self.gray(p), o["b"], a)
        return self._limits[key]

    def projection(self, p, page, shortest, gaps):
        def inspect(paths, symbols=None):
            geometry = documentary.snapshot(page, self.sizes[p], shortest, paths, symbols)
            detail = documentary.native_details(page, self.sizes[p], paths, geometry, gaps)
            return geometry, detail

        if p in self.projection_sources:
            data, symbols = self.projection_sources[p]
            try:
                return inspect(list(parse_bytes(data)), symbols)
            except PACKET_ERRORS:
                # Includes curves that are only counted in 1.5. Read this single
                # page in full when the missing coordinates are part of a glyph.
                pass
        length = 0
        for xref in page.get_contents():
            length += len(page.parent.xref_stream(xref))
            if length > MAX_PAGE_CONTENT_BYTES:
                return [], {}
        return inspect(page.get_cdrawings())

    def prepare(self, r, readings, pdf):
        active = {u for e in r["pairs"] for u in (e["a"], e["b"])}
        views = defaultdict(list)
        boxes = defaultdict(set)
        for u in sorted(active):
            g = r["groups"][u]
            views[g["p"]].append(g)
            for sc in ("q", "x"):
                boxes[g["p"]].update(
                    tuple(o["b"])
                    for o in r[sc].get(u, ())
                    if o["b"] and (not self.native or len(o.get("vec", ())) != 1)
                )
        calibrated, pending = ruler_requests(r) if self.native and pdf is not None else (set(), {})
        gaps = defaultdict(set)
        sizes = []
        for t in readings:
            b = valid(t.get("bbox"))
            if not b:
                continue
            text = t["text"].strip()
            if len(text) == 1 and text.isalnum():
                sizes.append(min(b[2] - b[0], b[3] - b[1]))
            elif re.fullmatch(r"([^\W\d_]{3,})\s+[-–—]\s*.+", text):
                gaps[t["page_number"]].add(tuple(b))
        shortest = min(sizes, default=1) / 2
        letters = defaultdict(list)
        if not self.native:
            for _, p, _, coord in documentary.slots(readings):
                letters[p].append(coord)
        for p, vv in sorted(views.items()):
            gray = self.gray(p)
            self.rules[p] = structure.breaklines(gray)
            page = pdf[p - 1] if pdf is not None and p <= len(pdf) else None
            # Adjacent projection symbols need the exact pixel grid in bitmap mode.
            # In native mode, first try the OCR raster on unanchored paired labels.
            rulers = gray
            lines = {}
            if page is not None and (not self.native or p in calibrated):
                rulers = ruler_frame(page, self.sizes[p], gray)
            elif page is not None and pending.get(p) and self.source_sizes[p] != self.sizes[p]:
                probe = pending[p]
                lines = limits.candidates(gray, probe)
                if any(measurements.locate(o, lines.get(b, ()), False) is None for b, o in probe.items()):
                    rulers = ruler_frame(page, self.sizes[p], gray)
                    lines = {}
            if boxes[p]:
                remaining = boxes[p].difference(lines)
                if remaining:
                    lines.update(limits.candidates(rulers, remaining))
                self.pixels[r["doc"] + str(p)] = {",".join(map(str, b)): s for b, s in lines.items()}
            if self.native and page is not None:
                self.geometry[str(p)], self.detail[str(p)] = self.projection(p, page, shortest, gaps[p])
            elif not self.native:
                self.geometry[str(p)] = documentary.triangles(rulers)
                for coord in letters[p]:
                    self.patches[",".join(map(str, [p] + coord))] = documentary.extract(rulers, coord)
            for g in vv:
                self.features(g)
