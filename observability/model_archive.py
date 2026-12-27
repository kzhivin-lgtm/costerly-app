"""Short-lived replay data on the isolated QA service, outside all served paths."""

from __future__ import annotations

import gzip
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from queue import Empty, Queue
from threading import Lock, Thread
from time import time

# Never copy customer payloads into the shared database, stdout or telemetry.
_ROOT = Path("/tmp/costerly-qa-model-calls")
_AGE = 7 * 86400
_LIMIT = 512 * 1024**2
_QUEUE = Queue(maxsize=8)
_LOCK = Lock()
_worker = None


def enabled():
    return (
        os.getenv("RAILWAY_ENVIRONMENT_NAME") == "qa"
        and os.getenv("RAILWAY_SERVICE_NAME") == "costerly-qa"
        and os.getenv("COSTERLY_PUBLIC_URL", "").rstrip("/")
        == "https://staging.costerly.ai"
    )


def _clean():
    total = 0
    for item in _ROOT.glob("*.json.gz"):
        if not re.fullmatch(r"[a-f0-9]{32}\.json\.gz", item.name) or item.is_symlink():
            continue
        stat = item.stat()
        if stat.st_mtime < time() - _AGE:
            item.unlink()
        else:
            total += stat.st_size
    return total


def _write(key, data):
    _ROOT.mkdir(mode=0o700, exist_ok=True)
    if (
        _ROOT.is_symlink()
        or _ROOT.stat().st_mode & 0o077
        or _ROOT.stat().st_uid != os.getuid()
    ):
        raise PermissionError("private directory required")
    size = _clean()
    if not re.fullmatch("[a-f0-9]{32}", key):
        raise ValueError("invalid archive identifier")
    path = _ROOT / (key + ".json.gz")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with (
            os.fdopen(fd, "wb") as raw,
            gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=1) as output,
        ):
            with_response = data.pop("response", None)
            if with_response is not None:
                data["response"] = with_response.model_dump(mode="json")
            data["saved_at"] = datetime.now(UTC).isoformat()
            for piece in json.JSONEncoder(ensure_ascii=False).iterencode(data):
                output.write(piece.encode())
        if path.stat().st_size + size > _LIMIT:
            raise OverflowError("QA spool full")
    except Exception:
        path.unlink(missing_ok=True)
        raise


def _consume():
    while True:
        try:
            key, payload, receipt = _QUEUE.get(timeout=3600)
        except Empty:
            try:
                _clean()
            except OSError as exc:
                from observability.runtime import logger

                logger.error("qa_archive_retention_failed error=%s", type(exc).__name__)
            continue
        try:
            _write(key, payload)
        except Exception as exc:
            receipt(type(exc).__name__)
        else:
            receipt(None)
        finally:
            _QUEUE.task_done()
            del payload, receipt


def submit(key, payload, receipt):
    global _worker
    if not enabled():
        return
    try:
        with _LOCK:
            if _worker is None or not _worker.is_alive():
                _worker = Thread(target=_consume, name="qa-model-spool", daemon=True)
                _worker.start()
        _QUEUE.put_nowait((key, payload, receipt))
    except Exception as exc:
        receipt(type(exc).__name__)
