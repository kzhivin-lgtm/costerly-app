"""Correlate model work with runtime events. Never write to the billing ledger."""

from __future__ import annotations

import base64
import json
import re
from contextvars import ContextVar, copy_context
from functools import wraps
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from observability import model_archive, runtime

_scope = ContextVar("model_scope", default={})
_current = ContextVar("model_call", default=None)


def _guard(fn):
    @wraps(fn)
    def protected(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            runtime.logger.error(
                "model_diagnostic_failure observer=%s error=%s",
                fn.__name__,
                type(exc).__name__,
            )

    return protected


def _trace():
    return runtime.RuntimeTrace(
        trace_id=str(uuid4()),
        session_id=None,
        run_id=str(uuid4()),
        screen="model",
        started_at=perf_counter(),
        build_version=runtime.LABOR_BUILD_VERSION,
    )


def _ms(start):
    return round((perf_counter() - start) * 1000, 2)


def _code(value):
    return (
        value
        if isinstance(value, str) and re.fullmatch(r"[\w.:/-]{1,128}", value)
        else None
    )


def failure(exc):
    causes = []
    node = exc
    while node is not None and node not in causes and len(causes) < 8:
        causes.append(node)
        node = node.__cause__ or node.__context__
    data = {
        "exception": type(exc).__name__,
        "causes": " > ".join(type(x).__name__ for x in causes),
    }
    for error in causes:
        if isinstance(error, json.JSONDecodeError):
            data.update(json_line=error.lineno, json_column=error.colno)
        status = getattr(error, "status_code", None)
        if isinstance(status, int):
            data["http_status"] = status
        request_id = _code(getattr(error, "request_id", None))
        if request_id:
            data["request_id"] = request_id
        body = getattr(error, "body", None)
        if isinstance(body, dict):
            detail = body.get("error") or body
            if isinstance(detail, dict):
                data["provider_error"] = _code(detail.get("type"))
        path = getattr(error, "absolute_path", None)
        if path is not None:
            data["validation_path"] = ".".join(str(_code(str(n)) or "?") for n in path)
    tb = exc.__traceback__
    if tb:
        while tb.tb_next:
            tb = tb.tb_next
        frame = tb.tb_frame.f_code
        data["origin"] = (
            f"{Path(frame.co_filename).name}:{tb.tb_lineno}:{frame.co_name}"
        )
    return data


@_guard
def _emit(context, name, fields, *, error=False, duration=None):
    trace = context.get("_trace") or _trace()
    meta = {k: v for k, v in context.items() if not k.startswith("_")}
    trace.event(
        "server.model." + name,
        status="error" if error else "ok",
        duration_ms=duration,
        metadata={**meta, **fields},
    )


def event(name, *, error=False, **fields):
    _emit(_scope.get(), name, fields, error=error)


def bind(**fields):
    _scope.set({**_scope.get(), **fields})


def inherit(fn):
    """Take an independent context per task, including parallel map workers."""
    ctx = copy_context()
    queued = perf_counter()

    @wraps(fn)
    def work(*args, **kwargs):
        def run():
            bind(queue_ms=_ms(queued))
            return fn(*args, **kwargs)

        return ctx.copy().run(run)

    return work


def operation(name, **tags):
    """Record the caller's outcome separately from the provider's response."""

    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            context = _scope.get()
            trace = kwargs.get("runtime_trace")
            if not isinstance(trace, runtime.RuntimeTrace):
                trace = context.get("_trace") or _trace()
            start = perf_counter()
            scope = {
                **context,
                "_trace": trace,
                "operation_id": uuid4().hex,
                "stage": name,
                **tags,
            }
            if "stage" in context:
                scope["parent_stage"] = context["stage"]
            if "operation_id" in context:
                scope["parent_operation_id"] = context["operation_id"]
            for key in ("run_id", "estimate_id"):
                if _code(kwargs.get(key)):
                    scope["rfq_run_id" if key == "run_id" else key] = kwargs[key]
            reset = _scope.set(scope)
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                _emit(
                    _scope.get(),
                    "operation_failed",
                    failure(exc),
                    error=True,
                    duration=_ms(start),
                )
                raise
            else:
                _emit(_scope.get(), "operation_returned", {}, duration=_ms(start))
                return result
            finally:
                _scope.reset(reset)

        return wrapped

    return decorate


def _digest(value):
    return sha256(
        json.dumps(value, separators=(",", ":"), default=str).encode()
    ).hexdigest()


@_guard
def prepare(wire):
    call = _current.get()
    if not call:
        return
    config = wire.get("output_config") or {}
    schema = (config.get("format") or {}).get("schema")
    call["info"].update(
        model=wire.get("model"),
        max_tokens=wire.get("max_tokens"),
        prompt_sha256=_digest(wire.get("system")),
        schema_sha256=_digest(schema),
    )
    if model_archive.enabled():
        # Keep only the SDK payload. Never retain HTTP options, credentials or headers.
        keys = {
            "model",
            "messages",
            "system",
            "max_tokens",
            "output_config",
            "temperature",
            "thinking",
            "tools",
            "tool_choice",
            "stop_sequences",
            "top_k",
            "top_p",
            "metadata",
        }
        call["archive"]["request"] = {k: v for k, v in wire.items() if k in keys}
    sizes = []
    image_bytes = 0
    for message in wire.get("messages", []):
        content = message.get("content")
        if isinstance(content, list):
            for block in content:
                if not isinstance(block, dict) or block.get("type") != "image":
                    continue
                encoded = block.get("source", {}).get("data") or ""
                image_bytes += len(encoded) * 3 // 4 - encoded[-2:].count("=")
                try:
                    from PIL import Image

                    with Image.open(BytesIO(base64.b64decode(encoded[:4096]))) as photo:
                        sizes.append("%dx%d" % photo.size)
                except Exception:
                    sizes.append("?")
    call["info"].update(
        images=len(sizes), image_bytes=image_bytes, image_sizes=",".join(sizes)
    )
    _emit(call["info"], "prepared", {})


@_guard
def _transport(name, details):
    call = _current.get()
    if call and name.endswith((".complete", ".failed")):
        kind = name.split(".")[-2]
        if kind in {
            "connect_tcp",
            "start_tls",
            "send_request_body",
            "receive_response_headers",
        }:
            call["attempt"][kind + "_ms"] = _ms(call["sent"])
        if name.endswith(".failed"):
            call["attempt"]["transport_error"] = type(details.get("exception")).__name__


@_guard
def http_request(request):
    call = _current.get()
    if not call:
        return
    if call["attempt"] and not call["attempt"].get("http_status"):
        _emit(
            call["info"],
            "http_interrupted",
            call["attempt"],
            error=True,
            duration=_ms(call["sent"]),
        )
    call["sent"] = perf_counter()
    attempt = {
        "http_attempt": call["attempt"].get("http_attempt", 0) + 1,
        "sdk_retry": request.headers.get("x-stainless-retry-count"),
        "timeout_s": request.extensions.get("timeout", {}).get("read"),
    }
    call["attempt"] = attempt
    request.extensions.setdefault("trace", _transport)
    payload = request.content
    call["info"].update(
        request_bytes=len(payload), request_sha256=sha256(payload).hexdigest()
    )
    _emit(call["info"], "http_start", attempt)


@_guard
def http_response(response):
    call = _current.get()
    if call:
        attempt = call["attempt"]
        attempt.update(
            http_status=response.status_code,
            request_id=_code(response.headers.get("request-id")),
            retry_after=_code(response.headers.get("retry-after")),
        )
        _emit(
            call["info"],
            "http_response",
            attempt,
            error=response.is_error,
            duration=_ms(call["sent"]),
        )


@_guard
def progress(**fields):
    call = _current.get()
    if call:
        call["info"].update(fields)


@_guard
def delta(text):
    call = _current.get()
    if call and call["capture"]:
        call["archive"].setdefault("partial", []).append(text)


@_guard
def received(reply):
    call = _current.get()
    if not call:
        return
    info = call["info"]
    info.update(
        provider_returned=True,
        response_model=_code(getattr(reply, "model", None)),
        stop_reason=_code(getattr(reply, "stop_reason", None)),
        provider_ms=_ms(call["start"]),
    )
    if model_archive.enabled():
        call["archive"].pop("partial", None)
        call["archive"]["response"] = reply
    usage = getattr(reply, "usage", None)
    if usage is None:
        if info["endpoint"] == "count":
            info["counted_input"] = getattr(reply, "input_tokens", None)
        return
    for key in (
        "input_tokens",
        "output_tokens",
        "cache_read_input_tokens",
        "cache_creation_input_tokens",
    ):
        info[key] = getattr(usage, key, None)
    if info["input_tokens"] is not None and info["output_tokens"] is not None:
        from config import calculate_llm_cost_usd

        info.update(
            calculate_llm_cost_usd(
                model=info.get("response_model") or info.get("model"),
                input_tokens=info["input_tokens"],
                output_tokens=info["output_tokens"],
                cache_read_input_tokens=info["cache_read_input_tokens"] or 0,
                cache_creation_input_tokens=info["cache_creation_input_tokens"] or 0,
                cache_creation_1h_input_tokens=getattr(
                    getattr(usage, "cache_creation", None),
                    "ephemeral_1h_input_tokens",
                    0,
                )
                or 0,
            )
        )


@_guard
def rejected(exc, outcome="failed"):
    call = _current.get()
    if call:
        call["info"].update(failure(exc), outcome=outcome)
        if model_archive.enabled():
            cause = exc.__cause__ or exc
            # Do not serialize exception objects, request headers or SDK options.
            detail = getattr(cause, "body", None)
            if isinstance(detail, dict):
                detail = detail.get("error", detail)
            message = detail.get("message") if isinstance(detail, dict) else None
            if isinstance(message, str):
                call["archive"]["error"] = re.sub(
                    r"(?i)(?:sk-ant-|bearer\s+)\S+", "[redacted]", message[:8192]
                )
            else:
                call["archive"]["error"] = type(cause).__name__


def call_id():
    call = _current.get()
    return call["info"]["call_id"] if call else None


@_guard
def _finish(call):
    info = call["info"]
    info.update({k: v for k, v in call["attempt"].items() if v is not None})
    wait = info.pop("_deadline", None)
    if wait is not None:
        info["late"] = wait.is_set()
    if info.get("first_delta_s") is not None:
        info["generation_s"] = round(
            _ms(call["start"]) / 1000 - info["first_delta_s"], 4
        )
    _emit(
        info,
        "finished",
        {},
        error=info["outcome"] != "returned",
        duration=_ms(call["start"]),
    )
    if model_archive.enabled():

        def record(error):
            audit = {
                k: info[k]
                for k in ("_trace", "call_id", "rfq_run_id", "stage", "estimate_id")
                if k in info
            }
            _emit(audit, "qa_archive", {"storage_error": error}, error=bool(error))

        model_archive.submit(
            info["call_id"],
            {
                **call["archive"],
                "diagnostics": {k: v for k, v in info.items() if not k.startswith("_")},
            },
            record,
        )


def endpoint(kind):
    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            context = _scope.get()
            info = {
                **context,
                "_trace": context.get("_trace") or _trace(),
                "call_id": uuid4().hex,
                "endpoint": kind,
                "provider_returned": False,
                "outcome": "returned",
                "model": kwargs.get("model"),
                "parent_call_id": call_id(),
                "membership_stage": kwargs.get("membership_stage"),
                "total_cost_usd": None,
            }
            import sys

            frame = sys._getframe(1)
            info["caller"] = (
                Path(frame.f_code.co_filename).stem + "." + frame.f_code.co_name
            )
            info.setdefault("stage", info["caller"])
            del frame
            call = dict(
                info=info,
                start=perf_counter(),
                archive={},
                attempt={},
                capture=model_archive.enabled(),
            )
            reset = _current.set(call)
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                rejected(exc)
                raise
            finally:
                _finish(call)
                _current.reset(reset)

        return wrapped

    return decorate
