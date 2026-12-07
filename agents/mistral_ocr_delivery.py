"""Bounded RFQ OCR requests and transport diagnostics, without document contents."""

from __future__ import annotations

import asyncio
import base64
import json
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
from agents.ocr_contract import build_mistral_ocr_request


RETRY_BUDGET_SECONDS = 45
MAX_ATTEMPTS = 3
RETRY_RESERVE_SECONDS = 2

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


def mistral_ocr_attempt_seconds(page_count: int) -> tuple[int, ...]:
    """Budget the document's first round and any retries within the old limit."""
    if page_count < 1:
        raise ValueError("OCR deadline requires at least one page")
    first = max(12, 2 * page_count + 8)
    budgets = [first]
    for attempt in range(1, MAX_ATTEMPTS):
        next_budget = first + RETRY_RESERVE_SECONDS * attempt
        if sum(budgets) + next_budget > RETRY_BUDGET_SECONDS:
            break
        budgets.append(next_budget)
    return tuple(budgets)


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
    """Keep page OCR concurrent with rendering, with a cancellable round deadline."""

    def __init__(self, page_count: int, workers: int, *, single_attempt_seconds: int | None = None):
        self.page_count = page_count
        self.budgets = (single_attempt_seconds,) if single_attempt_seconds else mistral_ocr_attempt_seconds(page_count)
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
            timeout=None,  # The shared document deadline below bounds every HTTP phase.
            limits=httpx.Limits(max_connections=self.workers, max_keepalive_connections=self.workers),
        )
        self._slots = asyncio.Semaphore(self.workers)

    def submit(self, index: int, name: str, data: bytes, profile: str) -> None:
        if self._round_started is None:
            self._round_started = perf_counter()
        page = _OCRPage(index, name, data, profile)
        if len(self.budgets) > 1:
            self._retry_input[index] = page
        self._submitted[index] = self._launch(
            self._read_page(page, self._round_started + self.budgets[0], 1),
        )

    async def _read_page(self, page: _OCRPage, deadline: float, attempt: int) -> _PageResult:
        started = perf_counter()
        started_at = datetime.now(UTC).isoformat()
        audit: dict[str, Any] = {
            "page_number": page.index + 1,
            "attempt": attempt,
            "started_at": started_at,
            "deadline_seconds_remaining": round(max(0, deadline - started), 3),
            "host": "api.mistral.ai",
            "model": self._model,
            "page_bytes": len(page.data),
            "phase": "waiting_for_worker",
            "phases": {},
            "request_dispatched": False,
            "response_headers_received": False,
            "response_bytes": 0,
        }

        def elapsed() -> float:
            return round(perf_counter() - started, 3)

        async def trace(name: str, _info: dict) -> None:
            protocol, _, state = name.rpartition(".")
            phase = _TRANSPORT_PHASES.get(protocol.rsplit(".", 1)[-1])
            if phase and state in _TRACE_STATES:
                audit["phase"] = phase
                audit["phases"].setdefault(phase, {})[state] = elapsed()

        try:
            if not self._api_key:
                raise RuntimeError("MISTRAL_API_KEY is missing. Add it to Streamlit secrets.")
            if started >= deadline:
                raise TimeoutError("Mistral OCR deadline expired before page dispatch")
            async with asyncio.timeout(deadline - perf_counter()):
                async with self._slots:
                    audit["worker_acquired_seconds"] = elapsed()
                    audit["phase"] = "request_encoding"
                    encoded = base64.standard_b64encode(page.data).decode("ascii")
                    document_url = f"data:{_mime_type(page.name)};base64,{encoded}"
                    request = self._client.build_request(
                        "POST", MISTRAL_OCR_URL,
                        headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
                        json=build_mistral_ocr_request(
                            model=self._model, document_url=document_url, profile=page.profile,
                        ),
                        extensions={"trace": trace},
                    )
                    audit["request_bytes"] = len(request.content)
                    audit["request_sha256"] = sha256(request.content).hexdigest()
                    if perf_counter() >= deadline:
                        raise TimeoutError("Mistral OCR deadline expired before HTTP request")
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
                elapsed_seconds=perf_counter() - started, profile=page.profile,
                started_at=started_at, finished_at=datetime.now(UTC).isoformat(),
            )
            if not package["pages"]:
                raise ValueError("Mistral OCR returned no pages")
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
            audit["retryable"] = timeout
            return _PageResult(None, audit, timeout)
        else:
            audit["outcome"] = "succeeded"
            audit["pages_processed"] = package.get("usage", {}).get("pages_processed")
            return _PageResult(package, audit)
        finally:
            audit["elapsed_seconds"] = elapsed()

    def collect(self, *, allow_partial: bool = False) -> list[tuple[int, dict[str, Any]]]:
        """Keep completed pages and retry only pages with transient timeouts."""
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
                "deadline_seconds": budget,
                "elapsed_seconds": round(perf_counter() - round_started, 3),
                "pages": page_audits,
            })
            if not retry_indices or attempt == len(self.budgets):
                break
            # A permanent failure already prevents this document from getting
            # a complete OCR package. Extra attempts cannot recover that page.
            if any(not result.package and not result.retryable for result in terminal.values()):
                break
            self._launch(self._replace_client()).result()
            round_started = perf_counter()
            deadline = round_started + self.budgets[attempt]
            self._submitted = {
                index: self._launch(self._read_page(self._retry_input[index], deadline, attempt + 1))
                for index in retry_indices
            }
        missing = [index + 1 for index, result in terminal.items() if result.package is None]
        self._retry_input.clear()
        self._submitted.clear()
        self.delivery = {
            "policy": "rfq_mistral_deadline_v1",
            "page_count": self.page_count,
            "planned_attempt_seconds": list(self.budgets),
            "attempt_count": len(attempts),
            "outcome": "failed" if missing else "recovered" if recovered else "succeeded",
            "successful_attempt": len(attempts) if attempts and not missing else None,
            "recovered_pages": recovered,
            "missing_pages": missing,
            "completed_pages": [index + 1 for index in sorted(recognized)],
            "request_count": sum(page["request_dispatched"] for row in attempts for page in row["pages"]),
            "attempts": attempts,
        }
        if missing and not allow_partial:
            first_failure = terminal[missing[0] - 1]
            raise MistralOCRDeliveryError(first_failure.audit["error"], self.delivery)
        return sorted(recognized.items())
