"""Per-page inspection of native PDF structure.

The inspection is deliberately evidence-only.  It exposes what the PDF makes
available before Detection decides what a drawing depicts.  In particular, a
Form XObject, a vector cluster, or an image placement is never an object.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass, field
import threading
from itertools import chain
from multiprocessing.connection import Connection, Pipe
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryFile
import time
from typing import Any, BinaryIO

PDF_PAGE_INSPECTION_CONTRACT_VERSION = "pdf_page_inspection_v1"
_TEXT_LAYER_SPARSE_MAX_SPANS = 3
# ``get_cdrawings()`` materializes every path item. Large construction sheets
# can contain hundreds of thousands of them, so detail extraction is bounded
# by the uncompressed page content stream, not by an after-the-fact list size.
_VECTOR_DETAIL_CONTENT_BYTES_LIMIT = (8000000)
_VECTOR_PATH_START_RE = re.compile(rb"(?<![A-Za-z])(?:m|re)(?![A-Za-z])")
_PROFILE_KEYS = (
    "page_number",
    "representation",
    "text_layer",
    "structural_anchors",
    "coordinate_evidence",
    "eligible_mechanisms",
    "page_size_points",
    "rendered_page",
    "raw_metrics",
    "sources",
)


def _rect_bbox(rect: object) -> dict[str, float] | None:
    try:
        if (isinstance(rect, (tuple, list))):
            left, top, right, bottom = map(float, rect)
        else:
            left, top, right, bottom = float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)
    except (AttributeError, TypeError, ValueError):
        return None
    if right <= left or bottom <= top:
        return None
    return {
        "top_left_x": round(left, 6),
        "top_left_y": round(top, 6),
        "bottom_right_x": round(right, 6),
        "bottom_right_y": round(bottom, 6),
    }


def _area_ratio(rectangles: list[dict[str, float]], *, width: float, height: float) -> float:
    """Return a bounded, overlap-tolerant coverage estimate.

    Exact polygon union is unnecessary for a page profile.  Summing placement
    rectangles and capping at the page area makes the metric cheap and keeps
    it explicitly raw, rather than pretending it is object coverage.
    """
    page_area = width * height
    if page_area <= 0:
        return 0.0
    total = sum(
        max(0.0, box["bottom_right_x"] - box["top_left_x"])
        * max(0.0, box["bottom_right_y"] - box["top_left_y"])
        for box in rectangles
    )
    return round(min(1.0, total / page_area), 6)


def _text_layer(span_count: int) -> str:
    if span_count <= 0:
        return "absent"
    if span_count <= _TEXT_LAYER_SPARSE_MAX_SPANS:
        return "sparse"
    return "substantive"


def _profile_classification(
    *,
    text_span_count: int,
    image_placement_count: int,
    form_xobject_count: int,
    has_vector: bool,
) -> tuple[str, str, str, list[str]]:
    has_raster = image_placement_count > 0
    has_vector = form_xobject_count > 0 or has_vector
    has_text = text_span_count > 0
    if has_raster and has_vector:
        representation = "mixed"
    elif has_raster:
        representation = "raster"
    elif has_vector:
        representation = "vector"
    elif has_text:
        representation = "text_only"
    else:
        representation = "empty"

    anchor_kinds = [
        kind
        for kind, present in (
            ("image", has_raster),
            ("form", form_xobject_count > 0),
            ("vector", has_vector),
        )
        if present
    ]
    structural_anchors = (
        "none" if not anchor_kinds
        else anchor_kinds[0] if len(anchor_kinds) == 1
        else "several"
    )
    coordinate_evidence = (
        "absent" if not has_text
        else "partial" if text_span_count <= _TEXT_LAYER_SPARSE_MAX_SPANS
        else "usable"
    )
    mechanisms = ["ocr", "visual_detection"]
    if has_text:
        mechanisms.append("text_fusion")
    if has_raster or form_xobject_count:
        mechanisms.append("native_anchor_recall")
    if has_vector:
        mechanisms.append("vector_cluster_recall")
    return representation, structural_anchors, coordinate_evidence, mechanisms


def _native_text_blocks_for_page(page: Any, *, page_number: int, dpi: int, textpage=None) -> list[dict[str, Any]]:
    import fitz

    scale = dpi / 72
    blocks: list[dict[str, Any]] = []
    matrix = page.rotation_matrix
    data = page.get_text("dict", textpage=textpage) if textpage else page.get_text("dict")
    if textpage:
        bounds = page.rect * page.derotation_matrix
        if any(b["type"] == 0 and not bounds.contains(fitz.Rect(b["bbox"])) for b in data.get("blocks", ())):
            data = page.get_text("dict")
    glyphs = None
    def split_merged_spans(spans):
        """Recover separate PDF text runs when bidi reordering crosses a large gap."""
        nonlocal glyphs
        import unicodedata
        for span in spans:
            value = str(span.get("text") or "")
            if (not any((unicodedata.bidirectional(c) == 'AN' for c in value))):
                yield span
                continue
            if glyphs is None:
                glyphs = page.get_texttrace()
            frame = fitz.Rect(span["bbox"])
            parts = []
            for trace in glyphs:
                if not frame.contains(fitz.Rect(trace["bbox"]).tl + (fitz.Rect(trace["bbox"]).br -
                        fitz.Rect(trace["bbox"]).tl)*.5):
                    continue
                chars = "".join(chr(c[0]) for c in trace["chars"] if 0 <= c[0] <= 0x10ffff)
                if chars.strip():
                    parts.append(dict(text=chars,bbox=trace["bbox"],source_span=value))
            # Reordering can't invent or discard a single character.
            if (len(parts)>1 and Counter("".join(p["text"] for p in parts))==Counter(value)
                    and any(a["bbox"][2]+frame.height < b["bbox"][0]
                            for a,b in zip(parts,parts[1:]))):
                yield from parts
            else:
                yield span

    for source_block in data.get("blocks") or []:
        for line in source_block.get("lines") or []:
            orientation = {}
            if (line.get('dir')):
                from math import atan2, degrees
                dx, dy = line["dir"]
                m = matrix
                vx, vy = m.a * dx + m.c * dy, m.b * dx + m.d * dy
                if vx or vy:
                    orientation = {"direction_degrees": round(degrees(atan2(vy, vx)), 5) % 360}
            for span in split_merged_spans(line.get("spans") or []):
                text = str(span.get("text") or "").strip()
                source_bbox = span.get("bbox")
                if not text or not isinstance(source_bbox, (list, tuple)) or len(source_bbox) != 4:
                    continue
                rendered_bbox = fitz.Rect(source_bbox) * matrix
                blocks.append({
                    "page_number": page_number,
                    "text": text,
                    **orientation,
                    **({"source_span":span["source_span"]} if "source_span" in span else {}),
                    **(({'source_bbox_points': list(source_bbox), 'coordinate_basis': 'page_pixels'})),
                    "bbox": {
                        "top_left_x": round(rendered_bbox.x0 * scale),
                        "top_left_y": round(rendered_bbox.y0 * scale),
                        "bottom_right_x": round(rendered_bbox.x1 * scale),
                        "bottom_right_y": round(rendered_bbox.y1 * scale),
                    },
                })
    return blocks


def _native_image_regions_for_page(page: Any, *, page_number: int, dpi: int) -> list[dict[str, Any]]:
    scale = dpi / 72
    rotated_page = page.rect
    seen_placements: set[tuple[int, float, float, float, float]] = set()
    regions: list[dict[str, Any]] = []
    for image_index, image in enumerate(page.get_images(full=True), start=1):
        xref = int(image[0])
        image_width = int(image[2])
        image_height = int(image[3])
        for placement_index, source_rect in enumerate(
            page.get_image_rects(xref, transform=False), start=1,
        ):
            rendered_rect = source_rect * page.rotation_matrix
            if rendered_rect.width <= 0 or rendered_rect.height <= 0:
                continue
            placement_key = (
                xref,
                round(rendered_rect.x0, 6), round(rendered_rect.y0, 6),
                round(rendered_rect.x1, 6), round(rendered_rect.y1, 6),
            )
            if placement_key in seen_placements:
                continue
            seen_placements.add(placement_key)
            regions.append({
                "graphic_id": (
                    f"NPIG-P{page_number:03d}-X{xref}-I{image_index:03d}-R{placement_index:03d}"
                ),
                "page_number": page_number,
                "bbox": {
                    "top_left_x": round(rendered_rect.x0 * scale),
                    "top_left_y": round(rendered_rect.y0 * scale),
                    "bottom_right_x": round(rendered_rect.x1 * scale),
                    "bottom_right_y": round(rendered_rect.y1 * scale),
                },
                "source_bbox_points": {
                    "top_left_x": round(rendered_rect.x0, 6),
                    "top_left_y": round(rendered_rect.y0, 6),
                    "bottom_right_x": round(rendered_rect.x1, 6),
                    "bottom_right_y": round(rendered_rect.y1, 6),
                },
                "source_page_width_points": round(rotated_page.width, 6),
                "source_page_height_points": round(rotated_page.height, 6),
                "image_width": image_width,
                "image_height": image_height,
            })
    return regions


def _vector_line_segments_for_page(
    drawings: list[dict[str, Any]], *, page: Any, page_number: int, dpi: int,
) -> list[dict[str, Any]]:
    """Return bounded native straight-line candidates, not drawing semantics.

    TU Wien's reconstruction work begins by associating numbers, dimension
    lines and views.  The inspection layer only preserves the first source
    ingredient. It deliberately does not decide that a line is a dimension
    line, infer an axis, or assign it to an object.
    """
    scale = dpi / 72
    from pymupdf import Point
    result: list[dict[str, Any]] = []
    for drawing in drawings:
        for item in drawing.get("items") or []:
            if not isinstance(item, (tuple, list)) or len(item) < 3 or item[0] != "l":
                continue
            first, second = item[1], item[2]
            try:
                first, second = Point(first), Point(second)
                first_point = first * page.rotation_matrix
                second_point = second * page.rotation_matrix
                x1, y1 = float(first_point.x) * scale, float(first_point.y) * scale
                x2, y2 = float(second_point.x) * scale, float(second_point.y) * scale
            except (AttributeError, TypeError, ValueError):
                continue
            dx, dy = abs(x2 - x1), abs(y2 - y1)
            if max(dx, dy) < 8 or (dx > 2 and dy > 2):
                continue
            result.append({
                "segment_id": f"vector:p{page_number}:l{len(result) + 1:05d}",
                "page_number": page_number,
                "orientation": "horizontal" if dx >= dy else "vertical",
                "start": {"x": round(x1, 3), "y": round(y1, 3)},
                "end": {"x": round(x2, 3), "y": round(y2, 3)},
                "coordinate_basis": "native_pdf_vector_rendered_pixels",
            })
    return result


def _form_xobject_inventory(raw_xobjects: list[Any]) -> tuple[list[dict[str, Any]], int]:
    """Return the inventory of Form XObject placements, not objects."""
    inventory: list[dict[str, Any]] = []
    entries = (raw_xobjects)
    for position, xobject in enumerate(entries, start=1):
        if not isinstance(xobject, (tuple, list)):
            continue
        entry: dict[str, Any] = {"position": position}
        if xobject:
            entry["xref"] = xobject[0]
        if len(xobject) > 1:
            entry["name"] = str(xobject[1])
        if len(xobject) > 2:
            entry["invoker_xref"] = xobject[2]
        if len(xobject) > 3 and (bbox := _rect_bbox(xobject[3])) is not None:
            entry["bbox_points"] = bbox
        inventory.append(entry)
    return inventory, max(0, len(raw_xobjects) - len(inventory))


def _assemble_native_pages(pages):
    """Rebuild the public arrays in physical order, even after a resumed read."""
    result = {"contract_version": PDF_PAGE_INSPECTION_CONTRACT_VERSION, "page_profiles": [],
              "text_blocks": [], "graphic_regions": [], "vector_line_segments": []}
    for number in sorted(pages):
        page = pages[number]
        result["page_profiles"].append(page["profile"])
        for key in ("text_blocks", "graphic_regions", "vector_line_segments"):
            result[key].extend(page[key])
        if page["marks"] is not None:
            result.setdefault("_vector_pages", {})[number] = page["marks"]
    return result


def inspect_native_pdf_pages(
    file_bytes: bytes,
    *,
    dpi: int,
    progress: Callable[..., None] | None = None,
    page_sink: Callable[[dict[str, Any]], None] | None = None,
    resume_at: int = 0,
    ocr_marks: bool = False,
) -> dict[str, Any]:
    """Inspect every PDF page once and return only compact structural facts."""

    def mark(phase: str, stage: str, **details: Any) -> None:
        if progress is not None:
            progress(phase, stage, **details)

    try:
        import fitz
    except (ImportError, ModuleNotFoundError) as exc:
        return {
            "contract_version": PDF_PAGE_INSPECTION_CONTRACT_VERSION,
            "text_blocks": [],
            "graphic_regions": [],
            "page_profiles": [],
            "sources": {"status": "unavailable", "error": str(exc)},
        }

    started = time.perf_counter()
    source_seconds = {"native_text": 0.0, "image_xobjects": 0.0, "form_xobjects": 0.0, "vector_summary": 0.0}
    pages = {}
    span_count = 0
    mark("launch", "opening_pdf")
    try:
        document = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        return {
            "contract_version": PDF_PAGE_INSPECTION_CONTRACT_VERSION,
            "text_blocks": [],
            "graphic_regions": [],
            "page_profiles": [],
            "sources": {
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}",
                "extraction_seconds": round(time.perf_counter() - started, 6),
            },
        }
    try:
        page_count = len(document)
        mark("launch", "pdf_opened", page_count=page_count)
        order = range(1, page_count + 1)
        if resume_at:
            order = chain(range(resume_at + 1, page_count + 1), [resume_at])
        for page_index in order:
            mark("read", "loading_page", page_number=page_index)
            page = document[page_index - 1]
            page_rect = page.rect
            page_width, page_height = float(page_rect.width), float(page_rect.height)

            page_sources: dict[str, dict[str, Any]] = {}
            mark("read", "native_text", page_number=page_index)
            started_source = time.perf_counter()
            textpage = None
            try:
                textpage = page.get_textpage(flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_MEDIABOX_CLIP)
                page_text_blocks = _native_text_blocks_for_page(
                    page, page_number=page_index, dpi=dpi, **({"textpage":textpage} if textpage else {}),
                )
                page_sources["native_text"] = {"status": "succeeded"}
            except Exception as exc:
                page_text_blocks = []
                page_sources["native_text"] = {
                    "status": "failed", "error": f"{type(exc).__name__}: {exc}",
                }
            text_seconds = time.perf_counter() - started_source
            source_seconds["native_text"] += text_seconds
            page_sources["native_text"]["seconds"] = round(text_seconds, 6)

            mark(
                "read", "image_xobjects", page_number=page_index,
                text_span_count=span_count + len(page_text_blocks),
            )
            started_source = time.perf_counter()
            try:
                page_graphics = _native_image_regions_for_page(
                    page, page_number=page_index, dpi=dpi,
                )
                image_info_count = len(textpage.extractIMGINFO() if textpage else page.get_image_info())
                textpage = None
                page_sources["image_xobjects"] = {"status": "succeeded"}
            except Exception as exc:
                page_graphics = []
                image_info_count = 0
                page_sources["image_xobjects"] = {
                    "status": "failed", "error": f"{type(exc).__name__}: {exc}",
                }
            image_seconds = time.perf_counter() - started_source
            source_seconds["image_xobjects"] += image_seconds
            page_sources["image_xobjects"]["seconds"] = round(image_seconds, 6)

            mark("read", "form_xobjects", page_number=page_index)
            started_source = time.perf_counter()
            try:
                raw_xobjects = page.get_xobjects()
                form_inventory, form_inventory_truncated_count = _form_xobject_inventory(raw_xobjects)
                if (form_inventory):
                    transform = page.transformation_matrix * page.rotation_matrix * fitz.Matrix(dpi/72, dpi/72)
                    for entry, source in zip(form_inventory, raw_xobjects):
                        if entry.get("bbox_points") and entry.get("invoker_xref") == 0:
                            entry["bbox"] = _rect_bbox(fitz.Rect(source[3]) * transform)
                            entry["coordinate_basis"] = "page_pixels"
                        else:
                            entry["coordinate_basis"] = "parent_form"
                page_sources["form_xobjects"] = {"status": "succeeded"}
            except Exception as exc:
                raw_xobjects = []
                form_inventory = []
                form_inventory_truncated_count = 0
                page_sources["form_xobjects"] = {
                    "status": "failed", "error": f"{type(exc).__name__}: {exc}",
                }
            form_seconds = time.perf_counter() - started_source
            source_seconds["form_xobjects"] += form_seconds
            page_sources["form_xobjects"]["seconds"] = round(form_seconds, 6)

            mark("read", "vector_summary", page_number=page_index)
            started_source = time.perf_counter()
            content_stream = b""
            vector_stream_error: str | None = None
            try:
                content_stream = b"".join(
                    document.xref_stream(xref) for xref in page.get_contents()
                )
            except Exception as exc:
                # The remaining sources stay useful if a malformed content
                # stream cannot be inspected.
                vector_stream_error = f"{type(exc).__name__}: {exc}"
            content_bytes = len(content_stream)
            if (content_bytes > _VECTOR_DETAIL_CONTENT_BYTES_LIMIT):
                # The threshold controls memory use only. Never skip path extraction.
                approximate_path_count = sum(1 for _ in _VECTOR_PATH_START_RE.finditer(content_stream))
            else:
                approximate_path_count = len(_VECTOR_PATH_START_RE.findall(content_stream))
            del content_stream
            vector_item_count: int | None = approximate_path_count
            vector_path_count: int | None = None
            cluster_count: int | None = None
            if __package__:
                from agents.detection_vectors import read_vectors
            else:
                from detection_vectors import read_vectors
            from array import array
            lines = []
            marks = None
            strokes = array("f") if ocr_marks and dpi == 200 else None
            fills = {} if strokes is not None else None
            try:
                (vector_path_count,vector_item_count,lines,area,
                 cluster_count,cluster_status) = read_vectors(page, page_index, dpi, strokes=strokes, fills=fills)
                vector_status = "exact"
            except Exception as exc:
                vector_stream_error = f"{type(exc).__name__}: {exc}"
                vector_status = "approximate_after_detail_failure"
                cluster_status = "failed_detail"
            if strokes is not None and vector_status == "exact":
                try:
                    if __package__:
                        from agents.detection_pdf_marks import page_marks
                    else:
                        from detection_pdf_marks import page_marks
                    marks = page_marks(page, dpi, strokes, fills=fills)
                except Exception as exc:
                    # A malformed font or trace cannot invalidate the original transcript.
                    marks = {"error": type(exc).__name__}
            vector_seconds = time.perf_counter() - started_source
            source_seconds["vector_summary"] += vector_seconds
            page_sources["vector_summary"] = {
                "status": "failed" if vector_stream_error else "succeeded",
                "seconds": round(vector_seconds, 6),
            }
            if vector_stream_error:
                page_sources["vector_summary"]["error"] = vector_stream_error

            representation, anchors, coordinate_evidence, mechanisms = _profile_classification(
                text_span_count=len(page_text_blocks),
                image_placement_count=len(page_graphics),
                form_xobject_count=len(raw_xobjects),
                has_vector=bool(vector_path_count or approximate_path_count),
            )
            profile = {
                "page_number": page_index,
                "representation": representation,
                "text_layer": _text_layer(len(page_text_blocks)),
                "structural_anchors": anchors,
                "coordinate_evidence": coordinate_evidence,
                "eligible_mechanisms": mechanisms,
                "page_size_points": {
                    "width": round(page_width, 6), "height": round(page_height, 6),
                },
                **(({'pdf_to_page': [v * dpi / 72 for v in page.rotation_matrix]})),
                "raw_metrics": {
                    "native_text_span_count": len(page_text_blocks),
                    "image_xobject_placement_count": len(page_graphics),
                    "image_info_count": image_info_count,
                    "image_placement_area_ratio": _area_ratio(
                        [region["source_bbox_points"] for region in page_graphics],
                        width=page_width, height=page_height,
                    ),
                    "form_xobject_count": len(raw_xobjects),
                    "form_xobject_inventory": form_inventory,
                    "form_xobject_inventory_truncated_count": form_inventory_truncated_count,
                    "vector_path_count": vector_path_count,
                    "vector_primitive_count": vector_item_count,
                    "vector_path_count_estimate": approximate_path_count,
                    "vector_content_stream_bytes": content_bytes,
                    **(({'vector_route': 'heavy' if content_bytes > _VECTOR_DETAIL_CONTENT_BYTES_LIMIT else 'standard'})),
                    "vector_summary_status": vector_status,
                    "vector_cluster_count": cluster_count,
                    "vector_cluster_status": cluster_status,
                    "vector_path_area_ratio": (
                        ((round(min(1.0, area / (page_width * page_height)), 6)))
                        if vector_status == "exact" else None
                    ),
                },
                "sources": page_sources,
            }
            packet = dict(profile=profile, text_blocks=page_text_blocks, graphic_regions=page_graphics,
                          vector_line_segments=lines, marks=marks)
            if page_sink is None:
                pages[page_index] = packet
            else:
                page_sink(packet)
            span_count += len(page_text_blocks)
            mark(
                "read", "page_completed", page_number=page_index,
                last_completed_page=page_index, text_span_count=span_count,
            )
        mark("read", "closing_pdf", page_number=page_count)
    finally:
        document.close()

    return {
        **_assemble_native_pages(pages),
        "sources": {
            "status": "succeeded",
            "extraction_seconds": round(time.perf_counter() - started, 6),
            "timings_seconds": {key: round(value, 6) for key, value in source_seconds.items()},
        },
    }


def compact_page_profile_audit(ocr_package: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return the passive page profile passed through Fusion diagnostics.

    No Registry prompt, candidate region, route, object boundary or quantity
    consumes this audit in V6.1.  Keeping it compact makes a finished run
    inspectable without loading its full provider ledger.
    """
    evidence = (ocr_package or {}).get("evidence") or {}
    profiles = evidence.get("page_profiles") or []
    return [
        {key: deepcopy(profile[key]) for key in _PROFILE_KEYS if key in profile}
        for profile in profiles
        if isinstance(profile, dict) and isinstance(profile.get("page_number"), int)
    ]


def _isolated_native_page_inspection_worker(
    source: BinaryIO, dpi: int, connection: Connection, *, ocr_marks=False, resume_at=0,
) -> None:
    started = time.perf_counter()
    cpu_started = time.process_time()

    def progress(phase: str, stage: str, **details: Any) -> None:
        connection.send(("progress", (phase, {
            "stage": stage,
            "worker_elapsed_seconds": round(time.perf_counter() - started, 6),
            "worker_cpu_seconds": round(time.process_time() - cpu_started, 6),
            **details,
        })))

    try:
        progress("launch", "worker_ready")
        result = inspect_native_pdf_pages(
            source.read(), dpi=dpi, progress=progress, ocr_marks=ocr_marks, resume_at=resume_at,
            page_sink=lambda page: connection.send(("page", page)),
        )
        progress("transfer", "sending_result")
        connection.send(("ok", result))
    except BrokenPipeError:
        # The parent has stopped collecting and closed its end of the pipe.
        pass
    except Exception as exc:  # pragma: no cover - child-process containment
        progress("transfer", "sending_error")
        connection.send(("error", str(exc)))
    finally:
        connection.close()


@dataclass
class NativePdfPageInspectionJob:
    """One isolated native reader. Completed pages belong to the parent."""

    source: bytes = field(repr=False)
    dpi: int
    ocr_marks: bool
    process: subprocess.Popen
    receive: Connection
    started: float = field(default_factory=time.perf_counter)
    launch_seconds: float = 0.0

    def _read_attempt(self, pages, idle_seconds, deadline):
        """Accept whole page messages only. A stalled partial pipe read must also time out."""
        marks = {
            "launch": {"stage": "parent_started", "launch_seconds": self.launch_seconds},
            "read": {"stage": "pending", "last_completed_page": 0, "text_span_count": 0},
            "transfer": {"stage": "pending"},
        }
        last_phase = "launch"
        idle_deadline = time.perf_counter() + idle_seconds
        finished = threading.Event()
        expired = None

        def stop_if_stalled():
            nonlocal expired
            # poll() alone cannot bound recv() if only a message header arrived.
            while not finished.is_set():
                remaining = min(deadline, idle_deadline) - time.perf_counter()
                if remaining > 0:
                    finished.wait(remaining)
                    continue
                expired = "total_limit" if deadline <= idle_deadline else "no_page_progress"
                self.process.kill()
                return

        watcher = threading.Thread(target=stop_if_stalled, name="pdf-inspection-timeout", daemon=True)
        watcher.start()
        before = len(pages)
        meta = {}
        error = None
        try:
            while True:
                try:
                    status, payload = self.receive.recv()
                except (EOFError, OSError):
                    error = "inspection worker exited without a result"
                    break
                now = time.perf_counter()
                elapsed = round(now - self.started, 6)
                if status == "progress":
                    last_phase, details = payload
                    mark = marks[last_phase]
                    mark.update(details, received_after_seconds=elapsed)
                    if last_phase in {"launch", "transfer"}:
                        mark[f"{details['stage']}_after_seconds"] = elapsed
                    continue
                if status == "page":
                    number = payload["profile"]["page_number"]
                    if number in pages or not 1 <= number <= marks["launch"].get("page_count", 0):
                        error = "invalid PDF page delivery"
                        break
                    pages[number] = payload
                    idle_deadline = now + idle_seconds
                    continue
                last_phase = "transfer"
                marks[last_phase].update(stage="result_received", result_received_after_seconds=elapsed)
                if status == "ok":
                    meta = payload.get("sources", {})
                    if meta.get("status") != "succeeded":
                        error = meta.get("error") or "native PDF unavailable"
                else:
                    error = str(payload)
                break
        finally:
            finished.set()
            watcher.join()
            self.receive.close()
            try:
                self.process.wait(timeout=max(0, min(2, deadline - time.perf_counter())))
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        if expired:
            error = "inspection timeout"
        audit = {
            "worker_pid": self.process.pid, "worker_exit_code": self.process.returncode,
            "elapsed_seconds": round(time.perf_counter() - self.started, 6),
            "last_phase": last_phase, "marks": marks, "received_pages": len(pages) - before,
            "timeout_reason": expired, "error": error,
        }
        return meta, audit

    def collect(self, *, timeout_seconds: float = 45.0, total_seconds: float = 90.0) -> dict[str, Any]:
        """One inactivity budget per page and one total budget across both processes."""
        deadline = self.started + total_seconds
        pages = {}
        attempts = []
        job = self
        count = 0
        for attempt in range(2):
            meta, audit = job._read_attempt(pages, timeout_seconds, deadline)
            attempts.append(audit)
            count = count or audit["marks"]["launch"].get("page_count", 0)
            if (attempt or time.perf_counter() >= deadline or (count and len(pages) == count)
                    or (not count and meta.get("status") in {"failed", "unavailable"})):
                break
            # Initial reads are in ascending order. Put the interrupted page last
            # so one bad sheet cannot starve every later sheet on the retry.
            try:
                job = start_native_pdf_pages_isolated(
                    self.source, dpi=self.dpi, ocr_marks=self.ocr_marks, resume_at=len(pages) + 1 if count else 0,
                )
            except OSError as exc:
                audit["restart_error"] = type(exc).__name__
                break

        elapsed = round(time.perf_counter() - self.started, 6)
        complete = bool(count) and len(pages) == count
        missing = [n for n in range(1, count + 1) if n not in pages]
        result = _assemble_native_pages(pages)
        totals = {}
        for profile in result["page_profiles"]:
            for key, info in profile["sources"].items():
                if "seconds" in info:
                    totals[key] = round(totals.get(key, 0) + info["seconds"], 6)
        result["sources"] = {
            "status": "succeeded" if complete else "partial" if pages else "failed",
            "extraction_seconds": meta.get("extraction_seconds", elapsed) if len(attempts) == 1 else elapsed,
            "timings_seconds": meta.get("timings_seconds", totals) if len(attempts) == 1 else totals,
        }
        if not complete:
            result["sources"]["error"] = audit["error"] or "incomplete PDF page delivery"
        result["worker_telemetry"] = {
            **audit, "elapsed_seconds": elapsed, "timeout_seconds": timeout_seconds,
            "total_limit_seconds": total_seconds, "completed_pages": sorted(pages),
            "missing_pages": missing, "attempts": attempts,
        }
        return result


def start_native_pdf_pages_isolated(
    file_bytes: bytes, *, dpi: int, ocr_marks: bool = False, resume_at: int = 0,
) -> NativePdfPageInspectionJob:
    """Start a fresh interpreter without copying the application's threads and locks."""
    receive, send = Pipe(duplex=False)
    started = time.perf_counter()
    try:
        with TemporaryFile() as source:
            source.write(file_bytes)
            source.seek(0)
            result_fd = send.fileno()
            process = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), str(dpi), str(result_fd), str(int(ocr_marks)),
                 *([str(resume_at)] if resume_at else [])],
                stdin=source,
                stdout=subprocess.DEVNULL,
                pass_fds=(result_fd,),
            )
    except BaseException:
        receive.close()
        raise
    finally:
        send.close()
    return NativePdfPageInspectionJob(
        process=process, receive=receive, started=started, source=file_bytes, dpi=dpi, ocr_marks=ocr_marks,
        launch_seconds=round(time.perf_counter() - started, 6),
    )


def inspect_native_pdf_pages_isolated(
    file_bytes: bytes, *, dpi: int,
) -> dict[str, Any]:
    """Contain PyMuPDF vector parsing away from threaded page rendering."""
    return start_native_pdf_pages_isolated(file_bytes, dpi=dpi).collect()


if __name__ == "__main__":
    dpi_arg, result_fd_arg, marks_arg, *resume = sys.argv[1:]
    _isolated_native_page_inspection_worker(
        sys.stdin.buffer, int(dpi_arg), Connection(int(result_fd_arg), readable=False), ocr_marks=marks_arg == "1",
        resume_at=int(resume[0]) if resume else 0,
    )
