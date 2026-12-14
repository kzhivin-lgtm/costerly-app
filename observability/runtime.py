from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
import json
import logging
import queue
import re
import threading
import time
from typing import Any
from uuid import UUID, uuid4

import httpx


logger = logging.getLogger("costerly.runtime")
logger.setLevel(logging.INFO)

OBSERVABILITY_SCHEMA_VERSION = "runtime_v1"
DEFAULT_BUILD_VERSION = "3.2.3"
LABOR_BUILD_VERSION = "detection-v11.13-b20261214152107-membership-progress"
_QUEUE: queue.Queue[dict[str, object]] = queue.Queue(maxsize=1000)
_SINK_LOCK = threading.Lock()
_SINK_URL: str | None = None
_SINK_KEY: str | None = None
_WORKER_THREAD: threading.Thread | None = None
_BLOCKED_KEY_WORDS = {"token", "password", "secret", "email", "file", "filename", "content"}
_SAFE_TECHNICAL_KEYS = {"dom_content_loaded_ms"}
_SAFE_NAME = re.compile(r"^[a-z0-9_.:-]{1,80}$")
_WORKFLOW_ID = re.compile(r"^[A-Za-z0-9_-]{1,160}$")
_PERSIST_ATTEMPTS = 3


def configure_runtime_sink(url: str | None, service_role_key: str | None) -> None:
    """Configure the durable sink once without making the render path wait on it."""
    global _SINK_URL, _SINK_KEY
    if not url or not service_role_key:
        return
    with _SINK_LOCK:
        _SINK_URL = url.rstrip("/") + "/rest/v1/app_runtime_events"
        _SINK_KEY = service_role_key
        _start_worker_locked()


def valid_trace_id(value: object) -> str | None:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError, AttributeError):
        return None


def _safe_name(value: object, fallback: str) -> str:
    text = str(value or "").strip().lower()
    return text if _SAFE_NAME.fullmatch(text) else fallback


def _safe_metadata(metadata: Mapping[str, object] | None) -> dict[str, object]:
    safe: dict[str, object] = {}
    for raw_key, value in (metadata or {}).items():
        key = str(raw_key)[:80]
        normalized_key = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key).lower()
        key_words = set(re.findall(r"[a-z0-9]+", normalized_key))
        if key.lower() not in _SAFE_TECHNICAL_KEYS and key_words & _BLOCKED_KEY_WORDS:
            safe[key] = "[redacted]"
        elif value is None or isinstance(value, (bool, int, float)):
            safe[key] = value
        elif isinstance(value, str):
            safe[key] = value[:300]
        else:
            safe[key] = str(value)[:300]
    return safe


def _ocr_delivery_metadata(delivery: Mapping[str, Any]) -> dict[str, object]:
    """Keep transport evidence in the early journal without storing the document or response text."""
    page_fields = (
        "page_number", "attempt", "outcome", "phase", "error_type", "retryable", "started_at",
        "worker_acquired_seconds", "request_started_at", "timeout_seconds", "elapsed_seconds",
        "request_elapsed_seconds", "request_dispatched", "response_headers_received",
        "response_headers_seconds", "first_body_bytes_seconds", "response_body_seconds",
        "http_status", "response_bytes", "request_sha256",
    )
    attempts = []
    for attempt in delivery.get("attempts", []):
        pages = []
        for page in attempt["pages"]:
            headers = page.get("headers", {})
            pages.append({
                **_safe_metadata({key: page[key] for key in page_fields if key in page}),
                "phases": {key: _safe_metadata(value) for key, value in page.get("phases", {}).items()},
                "provider_request_id": next((headers[key] for key in (
                    "x-request-id", "request-id", "x-mistral-request-id",
                ) if key in headers), None),
            })
        attempts.append({
            **_safe_metadata({key: value for key, value in attempt.items() if key != "pages"}),
            "pages": pages,
        })
    return {
        **_safe_metadata({key: delivery.get(key) for key in ("policy", "outcome", "request_count", "attempt_count")}),
        "completed_pages": delivery.get("completed_pages", []),
        "missing_pages": delivery.get("missing_pages", []),
        "attempts": attempts,
    }


def _start_worker_locked() -> None:
    global _WORKER_THREAD
    if _WORKER_THREAD is not None and _WORKER_THREAD.is_alive():
        return
    _WORKER_THREAD = threading.Thread(
        target=_runtime_worker,
        name="costerly-runtime-events",
        daemon=True,
    )
    _WORKER_THREAD.start()


def _enqueue(event: dict[str, object]) -> None:
    level = logging.ERROR if event["status"] == "error" else logging.INFO
    logger.log(level, "runtime_event %s", json.dumps(event, separators=(",", ":"), sort_keys=True))
    with _SINK_LOCK:
        sink_configured = bool(_SINK_URL and _SINK_KEY)
    if not sink_configured:
        return
    try:
        _QUEUE.put_nowait(event)
    except queue.Full:
        logger.warning("runtime_event_dropped reason=queue_full")


def _persist_next_batch() -> None:
    first = _QUEUE.get()
    batch = [first]
    deadline = time.monotonic() + 0.15
    while len(batch) < 50:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            batch.append(_QUEUE.get(timeout=remaining))
        except queue.Empty:
            break

    try:
        with _SINK_LOCK:
            sink_url = _SINK_URL
            sink_key = _SINK_KEY
        if sink_url and sink_key:
            _post_batch_with_retry(sink_url, sink_key, batch)
    finally:
        for _event in batch:
            _QUEUE.task_done()


def _post_batch_with_retry(
    sink_url: str, sink_key: str, batch: list[dict[str, object]]
) -> None:
    last_error: Exception | None = None
    for attempt in range(1, _PERSIST_ATTEMPTS + 1):
        try:
            httpx.post(
                sink_url,
                headers={
                    "apikey": sink_key,
                    "authorization": f"Bearer {sink_key}",
                    "content-type": "application/json",
                    "prefer": "return=minimal",
                },
                json=batch,
                timeout=2.0,
            ).raise_for_status()
            if attempt > 1:
                logger.info(
                    "runtime_event_persist_recovered count=%s attempt=%s",
                    len(batch),
                    attempt,
                )
            return
        except Exception as exc:
            last_error = exc
            if attempt < _PERSIST_ATTEMPTS:
                time.sleep(0.1 * attempt)
    logger.warning(
        "runtime_event_persist_failed count=%s attempts=%s error_type=%s",
        len(batch),
        _PERSIST_ATTEMPTS,
        type(last_error).__name__ if last_error else "Unknown",
    )


def _runtime_worker() -> None:
    while True:
        try:
            _persist_next_batch()
        except Exception:
            logger.exception("runtime_event_worker_recovered")
            time.sleep(0.1)


class MembershipRequestRejected(RuntimeError):
    """A provider rejection carrying only the generated output schema and technical identifiers."""

    def __init__(self, message: str, receipt: dict[str, Any], schema: dict[str, Any]) -> None:
        super().__init__(message)
        self.receipt = receipt
        self.schema = schema


class RuntimeTrace:
    def __init__(
        self,
        *,
        trace_id: str,
        session_id: str | None,
        run_id: str,
        screen: str,
        started_at: float,
        build_version: str = DEFAULT_BUILD_VERSION,
    ) -> None:
        self.trace_id = trace_id
        self.session_id = session_id
        self.run_id = run_id
        self.screen = screen
        self.started_at = started_at
        self.build_version = build_version
        self._summary: dict[str, object] = {}

    def set_screen(self, screen: str) -> None:
        self.screen = _safe_name(screen, "unknown")

    def annotate(self, **metadata: object) -> None:
        self._summary.update(_safe_metadata(metadata))

    def summary(self) -> dict[str, object]:
        return {
            **self._summary,
            "server_elapsed_ms": round(
                (time.perf_counter() - self.started_at) * 1000,
                3,
            ),
        }

    def event(
        self,
        name: str,
        *,
        status: str = "ok",
        duration_ms: float | None = None,
        metadata: Mapping[str, object] | None = None,
        ocr_delivery: Mapping[str, Any] | None = None,
        membership_rejection: MembershipRequestRejected | None = None,
    ) -> None:
        safe_metadata = _safe_metadata(metadata)
        if ocr_delivery is not None:
            safe_metadata.update(_ocr_delivery_metadata(ocr_delivery))
        if membership_rejection is not None:
            safe_metadata["membership_request"] = membership_rejection.receipt
            safe_metadata["output_schema"] = membership_rejection.schema
        event: dict[str, object] = {
            "occurred_at": datetime.now(UTC).isoformat(),
            "schema_version": OBSERVABILITY_SCHEMA_VERSION,
            "build_version": self.build_version,
            "source": "server",
            "trace_id": self.trace_id,
            "session_id": self.session_id,
            "run_id": self.run_id,
            "event_name": _safe_name(name, "invalid_event"),
            "screen": self.screen,
            "status": _safe_name(status, "unknown"),
            "elapsed_ms": round((time.perf_counter() - self.started_at) * 1000, 3),
            "duration_ms": None,
            "metadata": safe_metadata,
        }
        if duration_ms is not None:
            rounded_duration = round(max(0.0, float(duration_ms)), 3)
            event["duration_ms"] = rounded_duration
            summary_key = name.removeprefix("server.").replace(".", "_") + "_ms"
            self._summary[_safe_name(summary_key, "phase_ms")] = rounded_duration
        _enqueue(event)

    @contextmanager
    def span(self, name: str, **metadata: object) -> Iterator[None]:
        started_at = time.perf_counter()
        try:
            yield
        except Exception as exc:
            self.event(
                name,
                status="error",
                duration_ms=(time.perf_counter() - started_at) * 1000,
                metadata={**metadata, "error_type": type(exc).__name__},
            )
            raise
        else:
            self.event(
                name,
                duration_ms=(time.perf_counter() - started_at) * 1000,
                metadata=metadata,
            )


def report_runtime_failure(
    stage: str, error: Exception, *, trace: RuntimeTrace | None = None,
    rfq_run_id: str | None = None, estimate_id: str | None = None, object_id: str | None = None,
) -> None:
    """Persist an operational failure with correlation IDs and no exception text."""
    if trace is None:
        trace = RuntimeTrace(
            trace_id=str(uuid4()), session_id=None, run_id=str(uuid4()), screen="background",
            started_at=time.perf_counter(), build_version=LABOR_BUILD_VERSION,
        )
    from db.detection_audit import DetectionAuditSaveError
    audit_failure = isinstance(error, DetectionAuditSaveError)
    if audit_failure:
        rfq_run_id = error.run_id
    workflow = {"rfq_run_id": rfq_run_id, "estimate_id": estimate_id, "object_id": object_id}
    trace.event("server.operation_failed", status="error", **(
        {"membership_rejection": error} if isinstance(error, MembershipRequestRejected) else {}
    ), metadata={
        "stage": _safe_name(stage, "unknown"),
        "error_type": _safe_name(type(error).__name__, "Exception"),
        **(error.diagnostics if audit_failure else {}),
        **{key: value for key, value in workflow.items() if isinstance(value, str) and _WORKFLOW_ID.fullmatch(value)},
    })


def new_runtime_trace(
    *,
    session_state: Any,
    requested_trace_id: object,
    screen: str,
    started_at: float,
    build_version: str = DEFAULT_BUILD_VERSION,
) -> RuntimeTrace:
    trace_id = valid_trace_id(requested_trace_id)
    if trace_id is None:
        trace_id = valid_trace_id(session_state.get("_runtime_trace_id")) or str(uuid4())
    session_state._runtime_trace_id = trace_id
    session_id = valid_trace_id(session_state.get("_runtime_session_id")) or str(uuid4())
    session_state._runtime_session_id = session_id
    return RuntimeTrace(
        trace_id=trace_id,
        session_id=session_id,
        run_id=str(uuid4()),
        screen=_safe_name(screen, "unknown"),
        started_at=started_at,
        build_version=build_version,
    )


def emit_completed_action(session_state: Any, trace: RuntimeTrace) -> None:
    """Attach a completed action from the preceding rerun to the new trace."""
    completed = session_state.pop("_runtime_completed_action", None)
    if not isinstance(completed, dict):
        return
    action = str(completed.get("action") or "unknown")
    status = str(completed.get("status") or "unknown")
    metadata = {"action": action}
    for key in ("error_type", "error_code"):
        value = completed.get(key)
        if value:
            metadata[key] = str(value)[:120]
    phase_durations = completed.get("phase_durations_ms")
    if isinstance(phase_durations, Mapping):
        safe_durations = {
            _safe_name(key, "phase_ms"): round(max(0.0, float(value)), 3)
            for key, value in phase_durations.items()
            if isinstance(value, (int, float))
        }
        metadata.update(safe_durations)
        trace.annotate(**safe_durations)
    trace.annotate(completed_action=action, completed_action_status=status)
    trace.event(
        "server.action_completed",
        status=status,
        duration_ms=float(completed.get("duration_ms") or 0),
        metadata=metadata,
    )
