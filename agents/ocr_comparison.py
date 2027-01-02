"""Collect page evidence from both OCR providers for this RFQ."""

from concurrent.futures import Future, ThreadPoolExecutor, wait
from contextvars import ContextVar
from threading import BoundedSemaphore

ACTIVE_COMPARISON = ContextVar("active_paired_ocr", default=None)
from datetime import UTC, datetime
import gzip
from hashlib import sha256
from io import BytesIO
import json
from time import monotonic
from uuid import uuid4

import httpx
from PIL import Image

from observability import model_calls
from agents import google_vision_ocr as vision
from agents.ocr_adapter import get_mistral_ocr_model, get_secret, ocr_page_dimensions, run_mistral_ocr
from agents.ocr_contract import OCR_PROFILE_VIEW
from agents.ocr_reread import crop_window, reread_regions, filter_crop
from config import calculate_ocr_page_cost_usd
from db.repositories import insert_agent_usage_event
from use_cases.estimation_originals import persist_estimation_original


PRIMARY = ThreadPoolExecutor(max_workers=2, thread_name_prefix="vision-page")
MAX_CROP_PAIRS = 4
REREADS = ThreadPoolExecutor(max_workers=2 * MAX_CROP_PAIRS, thread_name_prefix="ocr-reread")
CROP_WRITES = ThreadPoolExecutor(max_workers=2 * MAX_CROP_PAIRS, thread_name_prefix="ocr-save")
# At most one additional wave of raw responses may wait for storage across RFQs.
WRITE_SLOTS = BoundedSemaphore(4 * MAX_CROP_PAIRS)
COLLECT = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ocr-comparison")
GOOGLE_UNIT_USD = 0.0015  # List estimate before the monthly free allowance.


def _error_code(exc):
    if isinstance(exc, httpx.HTTPStatusError):
        return f"http_{exc.response.status_code}"
    if isinstance(exc, ValueError) and str(exc).startswith(("missing_google_", "vision_")):
        return str(exc)
    return type(exc).__name__


class OCRComparison:
    @classmethod
    def for_document(cls, data, company_id, file_name, page_count, client):
        return cls(sha256(data).hexdigest(), company_id, file_name, page_count, client)

    def __init__(self, digest, company_id, file_name, page_count, client):
        self.digest = digest
        self.company_id = company_id
        self.file_name = file_name
        self.page_count = page_count if file_name.lower().endswith(".pdf") else 1
        self.client = client
        self.run_id = f"run_{uuid4().hex}"
        self.key = get_secret("GOOGLE_VISION_API_KEY")
        self.inputs = {}
        self.vector_pages = {}
        # 7.1 consumes these after rereading has released the OCR mark index.
        self.dimension_pages = {}
        self.fusion = None
        self.primary_rows = None
        self.primary_ready = False
        self.primary_receipt = None
        self.validation_timings = {}

    def _event(self, operation, model, metadata, status, cost=None):
        event = {
            "company_id": self.company_id,
            "run_id": self.run_id,
            "file_name": self.file_name,
            "agent_name": "ocr_comparison",
            "operation": operation,
            "model": model,
            "prompt_version": ("detection_14_primary_ocr"),
            "status": status,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_cost_usd": cost,
            "raw_usage": {"source_sha256": self.digest, "cost_category": "detection", **metadata},
        }
        insert_agent_usage_event(self.client, event)

    def _read(self, provider, stage, number, data, queued_at, region=None):
        start = monotonic()
        model = vision.MODEL if provider == "google" else get_mistral_ocr_model()
        meta = {
            "page_number": number,
            "image_sha256": sha256(data).hexdigest(),
            "queue_seconds": round(start - queued_at, 3),
            "started_at": datetime.now(UTC).isoformat(),
            "stage": stage,
            "provider": provider,
            "attempt": 1,
        }
        if region:
            meta["region"] = region
        cost, readings, response = None, [], None
        try:
            with Image.open(BytesIO(data)) as image:
                meta["raster_size"] = image.size
            if provider == "google":
                response, readings, count, failed = vision.read_page(data, self.key, meta["raster_size"])
                meta.update(
                    requests=count,
                    failed_tiles=failed,
                    word_count=sum(not r.get("derived_line") for r in readings),
                )
                cost = (count - failed) * GOOGLE_UNIT_USD
                meta["cost_basis"] = "list_estimate_before_monthly_allowance"
            else:
                response = run_mistral_ocr(file_name="crop.png", file_bytes=data, profile=OCR_PROFILE_VIEW)
                pages = response.get("pages") or []
                dims = pages[0].get("dimensions", {}) if pages else {}
                observed = response.get("evidence") or {}
                readings = [
                    {**item, "reading_size": (dims["width"], dims["height"])}
                    for item in (*observed.get("literal_items", ()), *observed.get("text_blocks", ()))
                    if dims.get("width") and dims.get("height")
                ]
                units = int(response.get("usage", {}).get("pages_processed", 0))
                cost = calculate_ocr_page_cost_usd(
                    model=model, pages_processed=units, annotated_pages=units
                )["total_cost_usd"]
            meta["provider_status"] = "partial" if meta.get("failed_tiles") else "succeeded"
        except Exception as exc:
            meta.update(provider_status="failed", error=_error_code(exc))
        meta["api_seconds"] = round(monotonic() - start, 3)
        meta["finished_at"] = datetime.now(UTC).isoformat()
        if stage == "crop":
            queued = monotonic()
            WRITE_SLOTS.acquire()
            try:
                saved = CROP_WRITES.submit(self._save_response, meta, model, response, cost, queued)
            except BaseException:
                WRITE_SLOTS.release()
                raise
            saved.add_done_callback(lambda _: WRITE_SLOTS.release())
            return saved, readings
        return self._save_response(meta, model, response, cost), readings

    def _save_response(self, meta, model, response, cost, queued=None):
        stage, provider, number = meta["stage"], meta["provider"], meta["page_number"]
        store_started = monotonic()
        if queued is not None:
            meta["write_queue_seconds"] = round(store_started - queued, 5)
        if response is not None:
            try:
                blob = gzip.compress(json.dumps(response, ensure_ascii=False).encode(), mtime=0)
                stored = persist_estimation_original(
                    client=self.client, company_id=self.company_id, file_name="ocr.json.gz", file_bytes=blob
                )
                meta["response_ref"] = stored.storage_ref
            except Exception as exc:
                meta["storage_error"] = _error_code(exc)
        meta["storage_seconds"] = round(monotonic() - store_started, 5)
        ledger_started = monotonic()
        ok = meta["provider_status"] == "succeeded" and "response_ref" in meta
        try:
            self._event(
                f"ocr_comparison_{stage}_{provider}", model, meta, "succeeded" if ok else "failed", cost
            )
        except Exception as exc:
            meta["ledger_error"] = _error_code(exc)
            print(f"[OCR comparison] {self.run_id} page {number} ledger: {meta['ledger_error']}")
        meta["ledger_seconds"] = round(monotonic() - ledger_started, 5)
        if not ok or "ledger_error" in meta:
            model_calls.event("ocr_error", error=True, rfq_run_id=self.run_id, model=model,
                              provider_error=meta.get("error"),
                              **{k: meta[k] for k in ("provider", "stage", "page_number", "attempt",
                                 "queue_seconds", "api_seconds", "failed_tiles", "storage_error",
                                 "ledger_error", "provider_status") if k in meta})
        return meta

    def submit_page(self, number, data):
        if number in self.inputs:
            return
        self.inputs[number] = (
            data,
            PRIMARY.submit(self._read, "google", "page", number, data, monotonic()),
        )

    def prepare_primary(self, package):
        if self.primary_rows is None:
            from agents.detection_coverage import primary_inputs

            self.primary_rows = primary_inputs(self, package)
            self.primary_ready = package["primary_ocr"]["ready_to_save"]
            if self.client is not None:
                self.primary_receipt = CROP_WRITES.submit(
                    self._write_primary_receipt, self._primary_diagnostics(package), self.primary_ready,
                )

    @staticmethod
    def _primary_diagnostics(package):
        """One independent receipt without source text, images, boxes or provider responses."""
        primary = package["primary_ocr"]
        rapid = package.get("coordinate_ocr") or {}
        native = package.get("native_pdf_inspection") or {}
        return {
            "detection_version": primary.get("detection_version"),
            "ready_to_save": primary["ready_to_save"],
            "pages": [
                {k: status[k] for k in ("page_number", "sources", "compared", "ready_to_save") if k in status}
                for status in primary.get("pages", ())
            ],
            "timings": dict(package.get("timings") or {}),
            "rendering": package.get("rendering", {}),
            "native_pdf_inspection": {k: native[k] for k in (
                "status", "profile_count", "extraction_seconds", "timings_seconds", "worker_telemetry"
            ) if k in native},
            "coordinate_ocr": {k: rapid[k] for k in (
                "status", "engine", "pages_completed", "pages_unavailable", "timeouts", "page_timings",
                "join_seconds", "last_finish_vs_collect_seconds", "collection_seconds", "wait_seconds"
            ) if k in rapid},
        }

    def _write_primary_receipt(self, diagnostics, ready):
        try:
            self._event("ocr_primary_diagnostics", "local", diagnostics, "succeeded" if ready else "failed")
        except Exception as exc:
            # A missing receipt must not invalidate successful readings.
            model_calls.event("ocr_primary_diagnostics_failed", error=True, rfq_run_id=self.run_id,
                              error_type=type(exc).__name__)

    def enrich(self, package, groups, base_facts):
        refreshed = None
        if self.fusion is None:
            from agents.ocr_pair_fusion import merge_readings

            views = [{**g, "visual_group_id": g["group_id"]} for g in groups]
            rows = []
            # Freeze a snapshot only after the primary providers are ready.
            # Use Detection's page frames, including local renders for missing Mistral pages.
            prepared_late = self.primary_rows is None
            self.prepare_primary(package)
            self._finish(
                package.get("pages", []),
                package.get("evidence") or {},
                package.get("ocr_delivery") or {},
                views,
                rows,
                page_dimensions=ocr_page_dimensions(package),
            )
            evidence = package.get("evidence") or {}
            if prepared_late or any("recovered_box" in d for d in evidence.get("reread_decisions", ())):
                from agents.anthropic_adapter import _primary_page_inventory

                refreshed = _primary_page_inventory(evidence)
                base_facts = refreshed.primary
            from agents.detection_selection import selected_rows

            self.fusion = merge_readings(selected_rows(package.get("evidence") or {},rows), base_facts)
        package.setdefault("evidence", {})["paired_ocr"] = self.fusion
        return refreshed

    def finish(self, package, usage_events):
        if self.fusion is not None:
            package.setdefault("evidence", {})["paired_ocr"] = self.fusion
            return

        views = next(
            (
                (e.get("raw_usage") or {}).get("view_evidence_packages", [])
                for e in usage_events
                if e.get("operation") == "rfq_detection_visual_registry"
            ),
            [],
        )
        # Read only stable source sections. Later runtime stages add other evidence to the package.
        return COLLECT.submit(
            self._finish,
            package.get("pages", []),
            package.get("evidence") or {},
            package.get("ocr_delivery") or {},
            views,
        )

    def _finish(self, pages, evidence, delivery, views, rows=None, *, page_dimensions=None):
        from collections import defaultdict, deque
        from agents.ocr_pair_fusion import project_readings

        summary = {
            "expected_pages": self.page_count,
            "rendered_pages": sorted(self.inputs),
            "primary_ready": self.primary_ready,
            "validation_timings": self.validation_timings,
            "mistral_delivery_outcome": delivery.get("outcome"),
            "pages": [],
            "rereads": [],
        }
        try:
            by_page = {p["page_number"]: p for p in pages}
            attempts = {}
            for attempt in delivery.get("attempts", []):
                for receipt in attempt.get("pages", []):
                    attempts.setdefault(receipt["page_number"], []).append(
                        {
                            k: receipt.get(k)
                            for k in ("attempt", "outcome", "profile", "image_sha256", "elapsed_seconds")
                        }
                    )
            candidates = []
            vectors = defaultdict(list)
            for line in evidence.get("vector_line_segments", ()):
                if line.get("start") and line.get("end"):
                    vectors[line["page_number"]].append(tuple(
                        line[k][axis] for k in ("start", "end") for axis in ("x", "y")
                    ))
            for number, (data, future) in sorted(self.inputs.items()):
                google, readings = future.result()
                page = by_page.get(number)
                row = {
                    "page_number": number,
                    "google": google,
                    "mistral_attempts": attempts.get(number, []),
                    "mistral_page_present": page is not None,
                }
                successes = [r for r in row["mistral_attempts"] if r["outcome"] == "succeeded"]
                row["identical_primary_pixels"] = any(
                    r["image_sha256"] == google["image_sha256"] for r in successes
                )
                row["annotation_profile_delivered"] = any(
                    r["profile"] == "annotated_page_evidence" for r in successes
                )
                summary["pages"].append(row)
                if rows is not None:
                    rows.extend((self.primary_rows or {}).get(number, ()))
                size = google.get("raster_size")
                dims = (page_dimensions or {}).get(number) or (page or {}).get("dimensions")
                if not (size and dims):
                    continue
                if isinstance(dims, (tuple, list)):
                    dims = {"width": dims[0], "height": dims[1]}
                for region in reread_regions(page or {"page_number": number}, evidence, views,
                                             vectors=vectors[number]):
                    window = crop_window(region["bbox"], dims, size)
                    if window:
                        region = {
                            **region,
                            "page_pixels": window,
                            "page_sha256": google.get("image_sha256"),
                        }
                        row.setdefault("reread_candidates", []).append(region)
                        candidates.append((number, region, dims, size))
            comparisons = {v["page_number"]: v for v in evidence.get("page_comparison", ())}
            evidence["reread_decisions"] = []
            # Each window is read once per provider, even for multiple conflicts.
            # Bound in-flight pairs and apply the decisions in source order.
            from agents.ocr_reread import reading_index, reconcile_crop, recover_label
            from agents.ocr_conflicts import local_readings
            from agents.ocr_dimension_chain import chain_decision, vector_decision

            labels = evidence.get("literal_items", ())
            by_id = {row["reading_id"]: row for row in labels if row.get("reading_id")}
            windows = {}
            for number, region, dims, size in candidates:
                key = (number, tuple(region["page_pixels"]))
                windows.setdefault(key, []).append((region, dims, size))

            # The cache belongs to this run and each provider's fixed OCR profile.
            # Share pixels, never decisions or coordinates, across page frames.
            crops = {}
            indexes = {}
            summary["local_chains"] = []
            summary["reused_windows"] = []
            summary["screened"] = {
                p: pc["reread_screen"] for p, pc in comparisons.items() if pc.get("reread_screen")
            }

            def resolve_chain(number, region, readings, dims, sheet, *, local):
                if region.get("conflict_kind") == "item_mark":
                    return False
                decision = chain_decision(number, region, readings, sheet, dims,
                                          comparisons.get(number, {}), vectors[number])
                geometry = self.vector_pages.get(number)
                if not decision and local and geometry is not None and not isinstance(geometry, dict):
                    decision = vector_decision(number, region, readings, geometry, comparisons[number])
                if not decision:
                    return False
                if rows is not None:
                    rows.extend(decision["observations"][i] for i in decision["accepted"])
                evidence["reread_decisions"].append(decision)
                summary["local_chains"].append(dict(page_number=number, bbox=region["bbox"],
                                                     before_crop=local))
                return True

            def collect(number, batch, futures, sheet):
                first, dims, size = batch[0]
                observed = []
                for provider, future in futures.items():
                    _, readings = future.result()
                    observed.extend(project_readings(
                        provider, "crop", number, readings,
                        (dims["width"], dims["height"]), size, first["page_pixels"],
                    ))
                for region, _, _ in batch:
                    local = filter_crop(observed, region, comparisons.get(number, {}))
                    if region["reason"] == "unlocated_label":
                        label = by_id[region["refs"][0]]
                        recovered = recover_label(label, local, labels)
                        decision = dict(page_number=number, region=region, observations=[], accepted=[],
                                        status="confirmed" if recovered else "unlocated")
                        if recovered:
                            decision["recovered_box"] = label["bbox"]
                    else:
                        if resolve_chain(number, region, local, dims, sheet, local=False):
                            continue
                        primary = local_readings(region, indexes[number])
                        eligible, decision = reconcile_crop(number, region, local, primary=primary)
                        if rows is not None:
                            rows.extend(eligible)
                    evidence["reread_decisions"].append(decision)

            pending = deque()
            image = None
            current = None
            # Pending windows may span pages. Keep each decoded raster alive
            # only until its last in-flight window has been reconciled.
            images = {}

            def consume():
                item = pending.popleft()
                collect(*item)
                n = item[0]
                if n != current and (not pending or pending[0][0] != n):
                    images.pop(n).close()

            crop_start = monotonic()
            try:
                for (number, window), batch in windows.items():
                    if len(pending) == MAX_CROP_PAIRS:
                        consume()
                    if current != number:
                        if image is not None and (not pending or pending[-1][0] != current):
                            images.pop(current).close()
                        image = images[number] = Image.open(BytesIO(self.inputs[number][0]))
                        current = number
                        indexes[number] = reading_index(number, evidence, comparisons.get(number, {}))
                    batch = [(region, dims, size) for region, dims, size in batch
                             if not resolve_chain(number, region, local_readings(region, indexes[number]),
                                                  dims, image, local=True)]
                    if not batch:
                        continue
                    output = BytesIO()
                    image.crop(window).save(output, "PNG")
                    crop = output.getvalue()
                    key = sha256(crop).hexdigest()
                    # Only Google can independently locate an unplaced Mistral
                    # label. A mixed window still needs both providers.
                    providers = ("google",) if all(r["reason"] == "unlocated_label" for r, _, _ in batch) else (
                        "google", "mistral"
                    )
                    if all((key, pr) in crops for pr in providers):
                        summary["reused_windows"].append(dict(
                            page_number=number, page_pixels=window, image_sha256=key,
                        ))
                    for provider in providers:
                        if (key, provider) not in crops:
                            crops[key, provider] = REREADS.submit(
                                self._read, provider, "crop", number, crop, monotonic(), batch[0][0]
                            )
                    pending.append((number, batch, {pr: crops[key, pr] for pr in providers}, image))
                while pending:
                    consume()
            finally:
                for image in images.values():
                    image.close()
                # Do not block the next crop on a receipt. Join every write
                # before publishing the manifest, including on reconciliation errors.
                tail = monotonic()
                wait(crops.values())
                receipts = [job.result()[0] for job in crops.values() if job.exception() is None]
                wait([r for r in receipts if isinstance(r, Future)])
                summary["rereads"] = [r.result() if isinstance(r, Future) else r for r in receipts]
                summary["crop_seconds"] = round(monotonic() - crop_start, 4)
                summary["write_tail_seconds"] = round(monotonic() - tail, 4)
            summary["deferred_reread_pages"] = []
            summary["missing_rendered_pages"] = sorted(
                set(range(1, (self.page_count or len(pages)) + 1)) - self.inputs.keys()
            )
            receipts = [row["google"] for row in summary["pages"]] + summary["rereads"]
            complete = (
                self.primary_ready
                and bool(receipts)
                and (not summary["missing_rendered_pages"])
                and all(
                    (
                        row["mistral_page_present"] and row["identical_primary_pixels"]
                        for row in summary["pages"]
                    )
                )
                and all(
                    (
                        receipt.get("response_ref") and (not receipt.get("ledger_error"))
                        for receipt in receipts
                    )
                )
            )
            self._event(
                "ocr_comparison_manifest", "paired-ocr", summary, "succeeded" if complete else "failed"
            )
        except Exception as exc:
            summary["error"] = _error_code(exc)
            evidence["reread_error"] = summary["error"]
            print(f"[OCR comparison] {self.run_id} manifest: {summary['error']}")
            try:
                self._event("ocr_comparison_manifest", "paired-ocr", summary, "failed")
            except Exception as ledger_exc:
                print(f"[OCR comparison] {self.run_id} manifest persistence: {_error_code(ledger_exc)}")
            if rows is not None:
                raise
        finally:
            self.inputs.clear()
            self.vector_pages.clear()
