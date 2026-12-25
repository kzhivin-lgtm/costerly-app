"""Read tight numeric label boxes on the same rasters sent to Mistral."""

from __future__ import annotations

import hashlib
import os
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, wait
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.request import urlopen

from PIL import Image, ImageOps


_MODEL_URL = "https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv6"
_MODELS = {
    "det": "f42c0fbd294d95eac1a550e131b277dac97462c8025fa4b6c3cec1b7894bd3d5",
    "rec": "e16e242de5937ad92609223f19bc2aff3727ee40b095f996907c24749bad251b",
}
_ENGINE_NAME = "rapidocr_ppocrv6_tiny"
_MAX_SIDE = 2200
_MAX_WAIT_SECONDS = 12.0
_BBOX_KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="detection-coordinate-ocr")
_WORKER = threading.local()
_ENGINE_SETUP_LOCK = threading.Lock()
_engine_setup_complete = False


def _model_name(task: str) -> str:
    return f"PP-OCRv6_{task}_tiny.onnx"


def prefetch_models(directory: Path) -> None:
    """Download and verify the two pinned assets at image build time."""
    directory.mkdir(parents=True, exist_ok=True)
    for task, expected_hash in _MODELS.items():
        name = _model_name(task)
        with urlopen(f"{_MODEL_URL}/{task}/{name}", timeout=40) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != expected_hash:
            raise ValueError(f"Unexpected checksum for {name}")
        (directory / name).write_bytes(data)


def _engine(directory: Path) -> Any:
    global _engine_setup_complete
    if getattr(_WORKER, "model_dir", None) != directory:
        from rapidocr import ModelType, RapidOCR

        with _ENGINE_SETUP_LOCK:
            if not _engine_setup_complete:
                import cv2

                cv2.setNumThreads(1)
                _engine_setup_complete = True
        _WORKER.engine = RapidOCR(params={
            "Global.use_cls": False,
            "Global.text_score": 0.70,
            "Global.log_level": "warning",
            "Global.max_side_len": _MAX_SIDE,
            "Det.model_type": ModelType.TINY,
            "Det.model_path": str(directory / _model_name("det")),
            "Rec.model_type": ModelType.TINY,
            "Rec.model_path": str(directory / _model_name("rec")),
            "EngineConfig.onnxruntime.intra_op_num_threads": 2,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        })
        _WORKER.model_dir = directory
    return _WORKER.engine


def read_page_labels(page_bytes: bytes, directory: Path) -> tuple[tuple[int, int], list[dict[str, Any]]]:
    """Return standalone numeric readings and tight boxes in original raster pixels."""
    with Image.open(BytesIO(page_bytes)) as source:
        ImageOps.exif_transpose(source, in_place=True)
        width, height = source.size
        source.thumbnail((_MAX_SIDE, _MAX_SIDE), Image.Resampling.LANCZOS)
        image = source.convert("RGB")
    scale_x, scale_y = width / image.width, height / image.height
    oriented = (image)
    started = time.perf_counter()
    engine = _engine(directory)
    times = getattr(_WORKER, "attempt", None)
    if times is not None:
        times["initialization_seconds"] = round(time.perf_counter()-started, 5)
    result = engine(oriented, **(({'text_score': 0.0})))
    if times is not None:
        for key, elapsed in zip(("detection", "classification", "recognition"), getattr(result,"elapse_list",None) or ()):
            if isinstance(elapsed, (float,int)):
                times[key+"_seconds"] = round(float(elapsed), 5)
    readings: list[dict[str, Any]] = []
    import math
    for i, text in enumerate(result.txts if result.txts is not None else ()):
        if not text or not text.strip():
            continue
        vertices, bounds = [], {}
        try:
            box = result.boxes[i]
            vertices = [(float(x), float(y)) for x,y in box]
            if len(vertices) != 4 or not all(math.isfinite(v) for p in vertices for v in p):
                raise ValueError("invalid polygon")
            xx,yy = zip(*vertices)
            if 0 <= min(xx) < max(xx) <= image.width and 0 <= min(yy) < max(yy) <= image.height:
                bounds = dict(zip(_BBOX_KEYS, (round(min(xx)*scale_x), round(min(yy)*scale_y),
                                               round(max(xx)*scale_x), round(max(yy)*scale_y))))
        except (TypeError, ValueError, IndexError):
            vertices = []
        score = float(result.scores[i]) if result.scores is not None and len(result.scores)>i else None
        readings.append({"source":_ENGINE_NAME, "text":text, "bbox":bounds,
                         "confidence":score if score is not None and math.isfinite(score) else None,
                         "source_polygon":vertices, "source_size":list(image.size), "source_rotation":0})
    return (width, height), readings


class CoordinateOCR:
    """Overlap bounded local CPU work with the existing OCR request pipeline."""

    def __init__(self) -> None:
        # Docker runs prefetch_models before the application package is copied.

        self.directory = Path(os.getenv("DETECTION_COORDINATE_OCR_MODEL_DIR", "/opt/costerly-models/detection-ocr"))
        self.enabled = os.getenv("DETECTION_COORDINATE_OCR_ENABLED", "1") == "1"
        self.available = all((self.directory / _model_name(task)).is_file() for task in _MODELS)
        self.pending: dict[Future, int] = {}
        self.attempts = {}
        self.timings = {}

    def submit(self, page_number: int, page_bytes: bytes) -> None:
        if not self.enabled or not self.available:
            return
        if page_number in self.pending.values():
            return
        # Queue references on the existing bounded worker pool. Do not block dispatch.
        queued = time.perf_counter()
        attempts = self.timings[page_number] = []
        def read_with_retry():
            for attempt in (1, 2):
                started = time.perf_counter()
                self.attempts[page_number] = attempt
                item = {"attempt":attempt,"queue_seconds":round(started-queued,5) if attempt==1 else 0.0}
                _WORKER.attempt = item
                try:
                    result = read_page_labels(page_bytes, self.directory)
                    item["outcome"] = "complete"
                    return result
                except Exception as exc:
                    item["outcome"] = type(exc).__name__
                    if attempt == 2:
                        raise
                finally:
                    item["elapsed_seconds"] = round(time.perf_counter()-started,5)
                    attempts.append(item)
                    _WORKER.attempt = None
        self.pending[_POOL.submit(read_with_retry)] = page_number
        return

    def collect(self, pages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        start = time.perf_counter()
        if not self.enabled or not self.available:
            return [], {"status": "disabled" if not self.enabled else "models_unavailable"}
        frames = {page["page_number"]: page.get("dimensions") or {} for page in pages}
        done, pending = wait(self.pending, timeout=_MAX_WAIT_SECONDS)
        missing = {self.pending[future]: "timeout" for future in pending}
        if (pending):
            # Keep late jobs. Never submit another copy of a live task.
            from concurrent.futures import FIRST_COMPLETED
            # Sliding inactivity watchdog, independent of document length. A hung local
            # engine must not prevent the remaining four sources from reaching storage.
            while pending:
                late, pending = wait(pending, timeout=max(1.,_MAX_WAIT_SECONDS),
                                     return_when=FIRST_COMPLETED)
                if not late:
                    break
                done.update(late)
                for job in late:
                    missing.pop(self.pending[job], None)
        labels: list[dict[str, Any]] = []
        originals = []
        completed: list[int] = []
        collection_start = time.perf_counter()
        for future in sorted(done, key=self.pending.__getitem__):
            page = self.pending[future]
            try:
                (width, height), rows = future.result()
            except Exception:
                missing[page] = "reader_error"
                continue
            frame = frames.get(page, {})
            frame_width, frame_height = frame.get("width"), frame.get("height")
            if not frame_width or not frame_height:
                missing[page] = "coordinate_frame_unavailable"
                originals.extend(dict(row, page_number=page, reading_id=f"p{page}:r{i}",
                                      unprojected_bbox=row.get("bbox"), bbox=None)
                                 for i, row in enumerate(rows))
                continue
            for index, row in enumerate(rows):
                bbox = {
                    key: round(value * (frame_width / width if key.endswith("_x") else frame_height / height))
                    for key, value in row["bbox"].items()
                }
                from agents.detection_page_fusion import measurement, valid
                box = valid(bbox)
                item = dict(row, page_number=page, bbox=bbox if box else None, reading_id=f"p{page}:r{index}")
                originals.append(item)
                if box and measurement(row["text"]):
                    labels.append({k:item[k] for k in ("page_number","source","text","bbox","confidence","reading_id") if k in item})
            completed.append(page)
        return labels, {
            **(({'readings': originals, 'attempts': dict(self.attempts), 'page_timings': {k: list(v) for k, v in self.timings.items()}, 'collection_seconds': round(time.perf_counter() - collection_start, 5)})),
            "engine": _ENGINE_NAME,
            "status": "partial" if missing else "complete",
            "pages_completed": completed,
            "pages_unavailable": dict(sorted(missing.items())),
            "label_count": len(labels),
            "wait_seconds": round(time.perf_counter() - start, 3),
        }

    def cancel(self) -> None:
        for future in self.pending:
            future.cancel()


if __name__ == "__main__":
    prefetch_models(Path(sys.argv[1]))
