"""Bounded RFQ OCR requests and transport diagnostics, without document contents."""

from __future__ import annotations

import asyncio
import base64
import json
from contextlib import nullcontext
from concurrent.futures import Future
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from threading import Thread
from time import perf_counter
from typing import Any

import httpx

from agents.ocr_adapter import (
    MISTRAL_OCR_URL,
    _mime_type,
    _raise_ocr_error,
    get_mistral_ocr_model,
    get_secret,
    normalize_mistral_ocr_response,
)
from agents.ocr_contract import (
    OCR_PROFILE_ANNOTATED_PAGE,
    build_mistral_ocr_request,
)


_SINGLE_PAGE_FIRST_ATTEMPT_SECONDS = 12
# Production HSL06 page 3 completed in 34.8s from Railway. The same
# annotated request was cancelled by the old 20s first-attempt deadline.
_MULTIPAGE_FIRST_ATTEMPT_SECONDS = 60
_PAGE_RETRY_SECONDS = 14
_HEADER_HEDGE_SECONDS = 10
_RETRYABLE_HTTP_STATUSES = {408, 500, 502, 503, 504}

_TRANSPORT_PHASES = {
    "connect_tcp": "tcp_connect",
    "start_tls": "tls",
    "send_request_headers": "request_headers",
    "send_request_body": "request_body",
    "receive_response_headers": "response_headers",
    "receive_response_body": "response_body",
}
_TRACE_STATES = {"started", "complete", "failed"}
_DIAGNOSTIC_HEADERS = (
    "x-request-id", "request-id", "x-mistral-request-id", "cf-ray",
    "retry-after", "x-ratelimit-limit-req-minute", "x-ratelimit-remaining-req-minute",
    "x-ratelimit-reset-req-minute", "x-envoy-upstream-service-time",
    "content-length", "content-encoding",
)


class MistralOCRDeliveryError(RuntimeError):
    def __init__(self, message: str, delivery: dict[str, Any]):
        super().__init__(message)
        self.delivery = delivery


@dataclass(frozen=True)
class _OCRPage:
    index: int
    name: str
    data: bytes
    profile: str


@dataclass(frozen=True)
class _PageResult:
    package: dict[str, Any] | None
    audit: dict[str, Any]
    retryable: bool = False


class MistralOCRStage:
    """Keep page OCR concurrent with rendering and bound each request independently."""

    def __init__(self, page_count: int, workers: int, *, single_attempt_seconds: float | None = None):
        if page_count < 1:
            raise ValueError("OCR delivery requires at least one page")
        self.page_count = page_count
        if single_attempt_seconds is not None:
            self.budgets = (single_attempt_seconds,)
        else:
            first_attempt_seconds = (
                _MULTIPAGE_FIRST_ATTEMPT_SECONDS if page_count > 1 else _SINGLE_PAGE_FIRST_ATTEMPT_SECONDS
            )
            self.budgets = (first_attempt_seconds, _PAGE_RETRY_SECONDS)
        self.workers = max(1, min(workers, page_count))
        self._loop = asyncio.new_event_loop()
        self._thread = Thread(target=self._loop.run_forever, name="mistral-ocr", daemon=True)
        self._client: httpx.AsyncClient | None = None
        self._slots: asyncio.Semaphore | None = None
        self._submitted: dict[int, Future[_PageResult]] = {}
        self._retry_input: dict[int, _OCRPage] = {}
        self._round_started: float | None = None
        self._model = get_mistral_ocr_model()
        self._api_key = get_secret("MISTRAL_API_KEY")
        self.delivery: dict[str, Any] = {}

    def __enter__(self) -> MistralOCRStage:
        self._thread.start()
        try:
            self._launch(self._replace_client()).result()
        except Exception:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_exc: object) -> None:
        try:
            self._launch(self._shutdown()).result()
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join()
            self._loop.close()

    def _launch(self, coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, self._loop)

    async def _shutdown(self) -> None:
        pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        if self._client is not None:
            await self._client.aclose()

    async def _replace_client(self) -> None:
        # A retry gets a fresh pool, so a connection from the failed round
        # cannot be reused. Pages within a round share this one client.
        if self._client is not None:
            await self._client.aclose()
        self._client = httpx.AsyncClient(
            timeout=None,  # Each page attempt has one budget across all HTTP phases.
            limits=httpx.Limits(max_connections=self.workers + 1, max_keepalive_connections=self.workers),
        )
        self._slots = asyncio.Semaphore(self.workers)
        self._hedge_slot = asyncio.Semaphore(1)

    def submit(self, index: int, name: str, data: bytes, profile: str) -> None:
        queued_at = perf_counter()
        if self._round_started is None:
            self._round_started = queued_at
        page = _OCRPage(index, name, data, profile)
        if len(self.budgets) > 1:
            self._retry_input[index] = page
        self._submitted[index] = self._launch(
            self._first_read(page, queued_at),
        )

    async def _first_read(self, page: _OCRPage, queued_at: float) -> _PageResult:
        budget = self.budgets[0]
        if page.profile != OCR_PROFILE_ANNOTATED_PAGE or len(self.budgets) == 1:
            return await self._read_page(page, queued_at, budget, 1)
        sent = asyncio.Event()
        primary_audit, hedge_audit = {}, {}
        primary = asyncio.create_task(self._read_page(page, queued_at, budget, 1, audit=primary_audit, sent=sent))

        async def hedge_if_stalled():
            await sent.wait()
            await asyncio.sleep(_HEADER_HEDGE_SECONDS)
            async with self._hedge_slot:
                if primary.done() or primary_audit["response_headers_received"]:
                    return None
                return await self._read_page(page, perf_counter(), _PAGE_RETRY_SECONDS, 1,
                                             audit=hedge_audit, speculative=True)

        hedge = asyncio.create_task(hedge_if_stalled())
        try:
            pending = {primary, hedge}
            winner = None
            while pending:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                for task in (primary, hedge):
                    if task not in done:
                        continue
                    result = task.result()
                    if result and result.package is not None:
                        winner = result
                        break
                if winner or (primary in done and (not hedge_audit or not primary.result().retryable)):
                    break
            result = winner or primary.result()
        finally:
            for task in (primary, hedge):
                if not task.done():
                    task.cancel()
            await asyncio.gather(primary, hedge, return_exceptions=True)
        if hedge_audit:
            other = primary_audit if result.audit is hedge_audit else hedge_audit
            result.audit["hedge"] = {"winner": ("duplicate" if result.audit is hedge_audit else
                                                "primary") if result.package is not None else None,
                                     "other_request": other, "after_seconds": _HEADER_HEDGE_SECONDS}
        return result

    async def _read_page(self, page: _OCRPage, queued_at: float, timeout_seconds: float, attempt: int,
                         *, audit=None, sent=None, speculative=False) -> _PageResult:
        if audit is None:
            audit = {}
        audit.update({
            "page_number": page.index + 1,
            "attempt": attempt,
            "profile": page.profile,
            "started_at": datetime.now(UTC).isoformat(),
            "timeout_seconds": timeout_seconds,
            "host": "api.mistral.ai",
            "model": self._model,
            "page_bytes": len(page.data),
            "image_sha256": sha256(page.data).hexdigest(),
            "phase": "waiting_for_worker",
            "phases": {},
            "request_dispatched": False,
            "response_headers_received": False,
            "response_bytes": 0,
        })
        request_started: float | None = None

        def elapsed() -> float:
            return round(perf_counter() - queued_at, 3)

        async def trace(name: str, _info: dict) -> None:
            protocol, _, state = name.rpartition(".")
            phase = _TRANSPORT_PHASES.get(protocol.rsplit(".", 1)[-1])
            if phase and state in _TRACE_STATES:
                audit["phase"] = phase
                audit["phases"].setdefault(phase, {})[state] = elapsed()
                # Start the response grace period after the upload, not while
                # competing for bandwidth. The overall HTTP deadline is unchanged.
                if sent is not None and phase == "request_body" and state == "complete":
                    sent.set()

        try:
            if not self._api_key:
                raise RuntimeError("MISTRAL_API_KEY is missing. Add it to Streamlit secrets.")
            async with (nullcontext() if speculative else self._slots):
                audit["worker_acquired_seconds"] = elapsed()
                encoding_started = perf_counter()
                audit["queue_seconds"] = audit["worker_acquired_seconds"]
                audit["phase"] = "request_encoding"
                encoded = base64.standard_b64encode(page.data).decode("ascii")
                document_url = f"data:{_mime_type(page.name)};base64,{encoded}"
                payload = build_mistral_ocr_request(
                    model=self._model, document_url=document_url, profile=page.profile,
                )
                if (page.profile not in {OCR_PROFILE_ANNOTATED_PAGE, 'view_literals'} or not payload.get('bbox_annotation_format')):
                    raise ValueError("missing_primary_annotation_schema")
                request = self._client.build_request(
                    "POST", MISTRAL_OCR_URL,
                    headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
                    json=payload,
                    extensions={"trace": trace},
                )
                audit["encoding_seconds"] = round(perf_counter()-encoding_started, 5)
                audit["request_bytes"] = len(request.content)
                audit["request_sha256"] = sha256(request.content).hexdigest()
                audit["request_started_at"] = datetime.now(UTC).isoformat()
                request_started = perf_counter()
                async with asyncio.timeout(timeout_seconds):
                    audit["phase"] = "waiting_for_connection"
                    audit["request_dispatched"] = True
                    response = await self._client.send(request, stream=True)
                    try:
                        audit["response_headers_received"] = True
                        audit["response_headers_seconds"] = elapsed()
                        audit["http_status"] = response.status_code
                        audit["http_version"] = response.http_version
                        audit["headers"] = {
                            key: value[:160]
                            for key in _DIAGNOSTIC_HEADERS
                            if (value := response.headers.get(key))
                        }
                        response.raise_for_status()
                        audit["phase"] = "response_body"
                        body = bytearray()
                        async for chunk in response.aiter_bytes():
                            if not body:
                                audit["first_body_bytes_seconds"] = elapsed()
                            body.extend(chunk)
                            audit["response_bytes"] = len(body)
                        audit["response_body_seconds"] = elapsed()
                    finally:
                        await response.aclose()
            audit["phase"] = "decode_response"
            package = normalize_mistral_ocr_response(
                json.loads(body),
                file_name=page.name, file_bytes=page.data, model=self._model,
                elapsed_seconds=elapsed(), profile=page.profile,
                started_at=audit["request_started_at"], finished_at=datetime.now(UTC).isoformat(),
            )
            if not package["pages"]:
                raise ValueError("Mistral OCR returned no pages")
        except asyncio.CancelledError:
            audit["outcome"] = "cancelled"
            raise
        except Exception as exc:
            audit["error_type"] = type(exc).__name__
            timeout = isinstance(exc, (TimeoutError, httpx.TimeoutException))
            if timeout:
                audit["error"] = f"Mistral OCR request timed out during {audit['phase']}"
            elif isinstance(exc, httpx.HTTPError):
                try:
                    _raise_ocr_error(exc)
                except RuntimeError as error:
                    audit["error"] = str(error)[:400]
            elif not self._api_key:
                audit["error"] = "MISTRAL_API_KEY is missing"
            else:
                audit["error"] = f"Mistral OCR failed during {audit['phase']} ({type(exc).__name__})"
            audit["outcome"] = "timeout" if timeout else "failed"
            retryable = (
                timeout
                or isinstance(exc, (httpx.NetworkError, httpx.RemoteProtocolError))
                or audit.get("http_status") in _RETRYABLE_HTTP_STATUSES
            )
            audit["retryable"] = retryable
            return _PageResult(None, audit, retryable)
        else:
            audit["outcome"] = "succeeded"
            audit["pages_processed"] = package.get("usage", {}).get("pages_processed")
            return _PageResult(package, audit)
        finally:
            audit["elapsed_seconds"] = elapsed()
            phases = audit.get("phases", {})
            body = phases.get("request_body", {})
            if "complete" in body and "started" in body:
                audit["upload_seconds"] = round(body["complete"] - body["started"], 4)
            if "response_headers_seconds" in audit and "complete" in body:
                audit["headers_wait_seconds"] = round(audit["response_headers_seconds"] - body["complete"], 4)
            if "response_body_seconds" in audit and "response_headers_seconds" in audit:
                audit["body_read_seconds"] = round(audit["response_body_seconds"] - audit["response_headers_seconds"], 4)
            if request_started is not None:
                audit["request_elapsed_seconds"] = round(perf_counter() - request_started, 3)

    def collect(self, *, allow_partial: bool = False) -> list[tuple[int, dict[str, Any]]]:
        """Keep completed pages and retry only pages with transient failures."""
        recognized: dict[int, dict[str, Any]] = {}
        terminal: dict[int, _PageResult] = {}
        attempts: list[dict[str, Any]] = []
        recovered: dict[int, int] = {}
        round_started = self._round_started
        for attempt, budget in enumerate(self.budgets, 1):
            if not self._submitted:
                break
            retry_indices = []
            page_audits = []
            for index, future in sorted(self._submitted.items()):
                result = future.result()
                terminal[index] = result
                page_audits.append(result.audit)
                if result.package is not None:
                    recognized[index] = result.package
                    if attempt > 1:
                        recovered[index + 1] = attempt
                elif result.retryable:
                    retry_indices.append(index)
            attempts.append({
                "attempt": attempt,
                "page_timeout_seconds": budget,
                "elapsed_seconds": round(perf_counter() - round_started, 3),
                "pages": page_audits,
            })
            if not retry_indices or attempt == len(self.budgets):
                break
            self._launch(self._replace_client()).result()
            round_started = perf_counter()
            self._submitted = {}
            for index in retry_indices:
                page = self._retry_input[index]
                self._submitted[index] = self._launch(
                    self._read_page(page, round_started, self.budgets[attempt], attempt + 1),
                )
        missing = [index + 1 for index, result in terminal.items() if result.package is None]
        self._retry_input.clear()
        self._submitted.clear()
        self.delivery = {
            "policy": "rfq_mistral_page_deadline_v2",
            "page_count": self.page_count,
            "planned_attempt_seconds": list(self.budgets),
            "attempt_count": len(attempts),
            "outcome": ("partial" if recognized else "failed") if missing else "recovered" if recovered else "succeeded",
            "successful_attempt": len(attempts) if attempts and not missing else None,
            "recovered_pages": recovered,
            "missing_pages": missing,
            "completed_pages": [index + 1 for index in sorted(recognized)],
            "request_count": sum(int(page["request_dispatched"]) + int(page.get("hedge", {}).get("other_request", {}).get("request_dispatched", False))
                                 for row in attempts for page in row["pages"]),
            "attempts": attempts,
        }
        if missing and not allow_partial:
            first_failure = terminal[missing[0] - 1]
            raise MistralOCRDeliveryError(first_failure.audit["error"], self.delivery)
        return sorted(recognized.items())
