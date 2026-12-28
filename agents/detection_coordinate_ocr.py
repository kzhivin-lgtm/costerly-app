"""Read tight numeric label boxes on the same rasters sent to Mistral."""

from __future__ import annotations

import hashlib
import logging
import os
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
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
_MAX_WAIT_SECONDS = 12.0  # longest interval between progress checks
_PAGE_LIMIT = 45.0  # active time per page, including any retry
_COLLECTION_LIMIT = 90.0  # additional wait once the other sources finish
_WORKERS = 2
_BBOX_KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
_POOL = ThreadPoolExecutor(max_workers=_WORKERS, thread_name_prefix="detection-coordinate-ocr")
_WORKER = threading.local()
_ENGINE_SETUP_LOCK = threading.Lock()
_engine_setup_complete = False
_WARMUP_LOCK = threading.Lock()
_warmup_jobs: tuple[Future, ...] = ()
_LOG = logging.getLogger(__name__)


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


def _warm_worker(directory: Path, ready: threading.Barrier) -> None:
    """Occupy distinct pool threads, using only local assets and synthetic pixels."""
    from PIL import ImageDraw

    started = time.perf_counter()
    try:
        ready.wait(timeout=5)
        image = Image.new("RGB", (180, 60), "white")
        ImageDraw.Draw(image).text((16, 8), "12345", font_size=36, fill="black")
        _engine(directory)(image, text_score=0.0)
    except Exception as exc:
        # Leave the ordinary per-page load and retry path available.
        _WORKER.model_dir = None
        _WORKER.engine = None
        _LOG.warning("RapidOCR warmup failed on %s (%s)", threading.current_thread().name, type(exc).__name__)
        raise
    _WORKER.warmed_directory = directory
    _WORKER.warmup_seconds = round(time.perf_counter() - started, 5)
    _LOG.info("RapidOCR ready on %s in %.3fs", threading.current_thread().name, _WORKER.warmup_seconds)


def start_warmup() -> tuple[Future, ...]:
    """Once per server process. Never wait for models on the request or UI thread."""
    global _warmup_jobs
    with _WARMUP_LOCK:
        if not _warmup_jobs:
            source = CoordinateOCR()
            if source.enabled and source.available:
                ready = threading.Barrier(_WORKERS)
                _warmup_jobs = tuple(_POOL.submit(_warm_worker, source.directory, ready) for _ in range(_WORKERS))
        return _warmup_jobs


def read_page_labels(page_bytes: bytes, directory: Path) -> tuple[tuple[int, int], list[dict[str, Any]]]:
    """Return standalone numeric readings and tight boxes in original raster pixels."""
    from agents.detection_coordinates import PixelMap, fit_reading
    prepared_at = time.perf_counter()
    with Image.open(BytesIO(page_bytes)) as source:
        ImageOps.exif_transpose(source, in_place=True)
        width, height = source.size
        source.thumbnail((_MAX_SIDE, _MAX_SIDE), Image.Resampling.LANCZOS)
        image = source.convert("RGB")
    to_page = PixelMap(image.size, (width, height))
    started = time.perf_counter()
    times = getattr(_WORKER, "attempt", None)
    if times is not None:
        times["prepare_seconds"] = round(started - prepared_at, 5)
        times["engine_cached"] = getattr(_WORKER, "model_dir", None) == directory
        times["prewarmed"] = times["engine_cached"] and getattr(_WORKER, "warmed_directory", None) == directory
        if times["prewarmed"]:
            times["warmup_seconds"] = _WORKER.warmup_seconds
    engine = _engine(directory)
    inference = time.perf_counter()
    if times is not None:
        times["initialization_seconds"] = round(inference - started, 5)
    result = engine(image, text_score=0.0)
    if times is not None:
        times["inference_seconds"] = round(time.perf_counter() - inference, 5)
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
            local = fit_reading((min(xx), min(yy), max(xx), max(yy)), *image.size)
            if local:
                bounds = dict(zip(_BBOX_KEYS, to_page.box(local), strict=True))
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
        self.queued = {}
        self.started = {}
        self.finished = {}
        self.closed = threading.Event()

    def submit(self, page_number: int, page_bytes: bytes) -> None:
        if not self.enabled or not self.available:
            return
        if page_number in self.pending.values():
            return
        # Queue references on the existing bounded worker pool. Do not block dispatch.
        queued = self.queued[page_number] = time.perf_counter()
        attempts = self.timings[page_number] = []
        def read_with_retry():
            from agents import detection_cpu
            if self.closed.is_set():
                raise TimeoutError("collection ended before page start")
            self.started[page_number] = time.perf_counter()
            for attempt in (1, 2):
                started = time.perf_counter()
                self.attempts[page_number] = attempt
                item = {"attempt":attempt,"queue_seconds":round(started-queued,5) if attempt==1 else 0.0}
                _WORKER.attempt = item
                counters = detection_cpu.sample()
                try:
                    result = read_page_labels(page_bytes, self.directory)
                    item["outcome"] = "complete"
                    return result
                except Exception as exc:
                    item["outcome"] = type(exc).__name__
                    if (attempt == 2 or self.closed.is_set()
                            or time.perf_counter() - self.started[page_number] >= _PAGE_LIMIT):
                        raise
                finally:
                    item["cpu"] = detection_cpu.interval(counters)
                    end = self.finished[page_number] = time.perf_counter()
                    item["elapsed_seconds"] = round(end-started,5)
                    attempts.append(item)
                    _WORKER.attempt = None
        self.pending[_POOL.submit(read_with_retry)] = page_number
        return

    def _wait_for_pages(self, start):
        """A progress check can wake up without a result. Only real deadlines expire work."""
        done, pending = wait(self.pending, timeout=0)
        expired = set()
        timeouts = {}
        limit = start + _COLLECTION_LIMIT
        while pending:
            now = time.perf_counter()
            deadline = min(limit, now + _MAX_WAIT_SECONDS)
            for job in tuple(pending):
                page = self.pending[job]
                began = self.started.get(page)
                if job.done():
                    done.add(job)
                    pending.remove(job)
                elif began is not None and now - began >= _PAGE_LIMIT:
                    pending.remove(job)
                    expired.add(job)
                    timeouts[page] = self._timeout(page, now, "page_limit")
                elif began is not None:
                    deadline = min(deadline, began + _PAGE_LIMIT)
            # A timed-out native worker still owns its slot until it returns.
            # Let the other worker continue to drain this document's queue.
            blocked = sum(not job.done() for job in expired) >= _WORKERS
            if not pending or deadline <= now or blocked:
                for job in pending:
                    page = self.pending[job]
                    timeouts[page] = self._timeout(page, now, "workers_busy" if blocked else "collection_limit")
                break
            ready, pending = wait(pending, timeout=deadline-now, return_when=FIRST_COMPLETED)
            done.update(ready)
        self.closed.set()
        # No extra wait for expired jobs. A native worker may have returned
        # while its peer was draining the queue. Keep that evidence too.
        for job in expired:
            if job.done() and not job.cancelled() and job.exception() is None:
                done.add(job)
                del timeouts[self.pending[job]]
        return done, timeouts

    def collect(self, pages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        start = time.perf_counter()
        if not self.enabled or not self.available:
            return [], {"status": "disabled" if not self.enabled else "models_unavailable"}
        frames = {page["page_number"]: page.get("dimensions") or {} for page in pages}
        done, timeouts = self._wait_for_pages(start)
        missing = dict.fromkeys(timeouts, "timeout")
        labels: list[dict[str, Any]] = []
        originals = []
        completed: list[int] = []
        collection_start = time.perf_counter()
        last = max((self.finished.get(self.pending[job], 0) for job in done), default=0)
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
            from agents.detection_coordinates import PixelMap
            from agents.detection_page_fusion import measurement, valid
            transform = PixelMap((width, height), (frame_width, frame_height))
            for index, row in enumerate(rows):
                box = valid(row.get("bbox"))
                bbox = transform.named_box(row["bbox"]) if box else None
                item = dict(row, page_number=page, bbox=bbox if box else None, reading_id=f"p{page}:r{index}")
                originals.append(item)
                if box and measurement(row["text"]):
                    labels.append({k:item[k] for k in ("page_number","source","text","bbox","confidence","reading_id") if k in item})
            completed.append(page)
        return labels, {
            "readings": originals,
            "attempts": dict(self.attempts),
            "page_timings": {k: list(v) for k, v in self.timings.items()},
            "join_seconds": round(collection_start - start, 5),
            "last_finish_vs_collect_seconds": round(last - start, 5) if last and not timeouts else None,
            "collection_seconds": round(time.perf_counter() - collection_start, 5),
            "engine": _ENGINE_NAME,
            "status": "partial" if missing else "complete",
            "pages_completed": completed,
            "pages_unavailable": dict(sorted(missing.items())),
            "timeouts": timeouts,
            "label_count": len(labels),
            "wait_seconds": round(time.perf_counter() - start, 3),
        }

    def _timeout(self, page, now, reason):
        began = self.started.get(page)
        return dict(reason=reason, state="queued" if began is None else "running",
                    queue_seconds=round((now if began is None else began) - self.queued.get(page, now), 5),
                    active_seconds=0.0 if began is None else round(now - began, 5))

    def cancel(self) -> None:
        self.closed.set()
        for future in self.pending:
            future.cancel()


if __name__ == "__main__":
    prefetch_models(Path(sys.argv[1]))
