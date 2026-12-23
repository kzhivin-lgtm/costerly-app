"""Stage telemetry for the QA estimate worker. No prompts, document text or exception messages."""
from threading import Lock
from time import perf_counter
from uuid import uuid4

from observability.runtime import LABOR_BUILD_VERSION, RuntimeTrace

REQUESTS = {"labor14_understanding": "Understanding", "labor14_front": "Front", "labor14_geometry": "Geometry",
            "labor13_understanding": "Understanding", "labor13_front": "Front",
            "labor12_understanding": "Understanding", "labor12_front": "Front",
            "labor93_understanding": "Understanding", "labor95_front": "Front", "labor93_review": "Review"}
STEPS = {
    "inputs_ready": "Evidence", "understanding_ready": "Resolution", "inventory_ready": "Review",
    "parts_ready": "Materials", "material_context_ready": "Material selection",
    "material_plan_ready": "Sheet layout", "materials_ready": "Save Parts",
    "parts_check_ready": "Pricing", "demand_published": "Assumptions",
    "assumptions_checked": "Allocation", "allocations_published": "Save estimate",
    "plan_published": "Complete",
}


def transport_reason(exc):
    """Only stable cause types and HTTP status, including errors wrapped by the adapter."""
    from anthropic import APIConnectionError, APIStatusError, APITimeoutError
    from agents.estimation_v4_1_material_facts_agent import RequestDeadlineExceeded

    if isinstance(exc, RequestDeadlineExceeded):
        return "deadline"
    cause = exc if isinstance(exc, (APIConnectionError, APIStatusError)) else exc.__cause__ or exc
    if isinstance(cause, APITimeoutError):
        return "transport_timeout"
    if isinstance(cause, APIStatusError):
        return f"http_{cause.status_code}"
    if isinstance(cause, APIConnectionError):
        return "connection"
    return type(exc).__name__


class CalculationTrace:
    def __init__(self, estimate_id, run_id, company_id):
        self.scope = (company_id, run_id, estimate_id)
        self.start = perf_counter()
        self.lock = Lock()
        self.calls = {}
        self.stage = "Starting"
        self.since = self.start
        self.end = None
        self.failure = None
        self.runtime = RuntimeTrace(trace_id=str(uuid4()), session_id=None, run_id=str(uuid4()),
                                    screen="objects", started_at=self.start, build_version=LABOR_BUILD_VERSION)
        self._emit("started", stage=self.stage)

    def _emit(self, name, *, duration=None, failed=False, **data):
        try:
            self.runtime.event("server.calculation." + name, status="error" if failed else "ok",
                duration_ms=None if duration is None else duration * 1000,
                metadata=dict(rfq_run_id=self.scope[1], estimate_id=self.scope[2], **data))
        except Exception:
            # A monitoring sink outage cannot change the saved estimate or trigger another call.
            pass

    def checkpoint(self, stage):
        with self.lock:
            now = perf_counter()
            self._emit("checkpoint", stage=stage, previous=self.stage, duration=now-self.since)
            self.stage = STEPS.get(stage, stage)
            if any(key.startswith(("labor14_", "labor13_", "labor12_")) for key in self.calls):
                self.stage = {"understanding_ready":"Parts", "inventory_ready":"Save inventory"}.get(stage,self.stage)
            self.since = now

    def request_started(self, key, limit, model):
        with self.lock:
            self.calls[key] = dict(start=perf_counter(), limit=limit)
            self._emit("request_started", stage=key, limit_seconds=limit, model=model)

    def response_received(self, key, stop_reason):
        with self.lock:
            self._emit("response_received", stage=key, duration=perf_counter()-self.calls[key]["start"],
                       stop_reason=stop_reason)

    def request_finished(self, key, reason=None):
        with self.lock:
            row = self.calls[key]
            row.update(end=perf_counter(), error=reason)
            self._emit("request_finished", stage=key, duration=row["end"]-row["start"],
                       limit_seconds=row["limit"], failed=bool(reason), error_type=reason)

    def finish(self, error=None):
        with self.lock:
            self.end = perf_counter()
            self.failure = error
            self._emit("finished", stage=self.stage, duration=self.end-self.start,
                       failed=bool(error), error_type=error)

    def snapshot(self):
        """Elapsed time per model phase is wall time across parallel calls, never their sum."""
        with self.lock:
            now = self.end or perf_counter()
            grouped = {}
            for key, row in self.calls.items():
                label = REQUESTS.get(key.partition(":")[0], "Model")
                grouped.setdefault(label, []).append(row)
            phases = {}
            for label, rows in grouped.items():
                elapsed = max(r.get("end",now) for r in rows) - min(r["start"] for r in rows)
                first_error = min((r for r in rows if r.get("error")), key=lambda r:r["end"], default=None)
                phases[label] = dict(seconds=round(elapsed, 3), count=len(rows),
                    running=sum("end" not in r for r in rows),
                    error=first_error["error"] if first_error else None,
                    error_seconds=round(first_error["end"]-first_error["start"],3) if first_error else None)
            return dict(stage=self.stage, seconds=round(now-self.start,3),
                        finished=self.end is not None, error=self.failure, phases=phases)
