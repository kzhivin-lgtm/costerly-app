"""Request-local use of the original 6.2 crops and native PDF paths. No image rendering."""

from contextlib import contextmanager
from functools import lru_cache

import cv2
import numpy as np
import pymupdf

from agents.dimension_paths import MAX_PAGE_CONTENT_BYTES

from .joint import PX


class Media(dict):
    def __init__(self, crops):
        super().__init__(crops)
        self.gray = lru_cache(maxsize=6)(self._gray)

    def _gray(self, u):
        if not self.get(u):
            return None
        return cv2.imdecode(np.frombuffer(self[u], np.uint8), cv2.IMREAD_GRAYSCALE)


class Paths:
    """Read paths only on pages where a disputed corner or caption needs the actual strokes."""

    def __init__(self, doc, frames):
        self.doc = doc
        self.frames = frames
        self.reads = {}
        self.paths = lru_cache(maxsize=1)(self._read)

    def _read(self, page):
        if self.doc is None or not 1 <= page <= len(self.doc):
            return ()
        pg = self.doc[page - 1]
        dim = self.frames.get(page, {}).get("fusion_dimensions", {})
        if pg.rotation or any(
            abs(dim.get(k, 0) - n * PX) > 2
            for k, n in (("width", pg.rect.width), ("height", pg.rect.height))
        ):
            self.reads[page] = "unsupported source frame"
            return ()
        try:
            if (
                sum(len(self.doc.xref_stream(i) or b"") for i in pg.get_contents())
                > MAX_PAGE_CONTENT_BYTES
            ):
                self.reads[page] = "path budget"
                return ()
            # Read native vectors without rendering a new page bitmap.
            paths = pg.get_cdrawings()
            self.reads[page] = len(paths)
            return paths
        except (RuntimeError, ValueError, OverflowError) as exc:
            self.reads[page] = type(exc).__name__
            return ()


@contextmanager
def evidence(content, frames, crops):
    media = Media(crops)
    doc = None
    if content and b"%PDF-" in content[:1024]:
        doc = pymupdf.open(stream=content, filetype="pdf")
    pages = Paths(doc, frames)
    try:
        yield media, pages
    finally:
        media.gray.cache_clear()
        pages.paths.cache_clear()
        if doc is not None:
            doc.close()
