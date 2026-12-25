"""Collect page evidence from both OCR providers for this RFQ."""

from agents.detection_version import DETECTION_1117, DETECTION_13
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar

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

from agents import google_vision_ocr as vision
from agents.ocr_adapter import get_mistral_ocr_model, get_secret, ocr_page_dimensions, run_mistral_ocr
from agents.ocr_contract import OCR_PROFILE_VIEW
from agents.ocr_reread import crop_window, targeted_region
from config import calculate_ocr_page_cost_usd
from db.repositories import insert_agent_usage_event
from use_cases.estimation_originals import persist_estimation_original


PRIMARY = ThreadPoolExecutor(max_workers=2, thread_name_prefix="vision-page")
REREADS = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ocr-reread")
COLLECT = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ocr-comparison")
MAX_REREADS = 4
GOOGLE_UNIT_USD = .0015  # List estimate before the monthly free allowance.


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
        self.fusion = None
        self.primary_rows = None
        self.primary_ready = False
        if not DETECTION_1117:
            self.coordinates = None

    if not DETECTION_1117:
        def defer_coordinates(self, job, frames):
            self.coordinates = job, frames
            return job.collect(frames, ready_only=True, final=False)

        def refresh_coordinates(self, package, *, final=False):
            if self.coordinates is None:
                return
            job, frames = self.coordinates
            labels, audit = job.collect(frames, ready_only=True, final=final)
            package.setdefault("evidence", {})["numeric_labels"] = labels
            if not final:
                audit["reread_pages_ready"] = audit.get("pages_completed", [])
            elif "reread_pages_ready" in package.get("coordinate_ocr", {}):
                audit["reread_pages_ready"] = package["coordinate_ocr"]["reread_pages_ready"]
            package["coordinate_ocr"] = audit
            if final:
                self.coordinates = None

    def _event(self, operation, model, metadata, status, cost=None):
        event = {"company_id": self.company_id, "run_id": self.run_id, "file_name": self.file_name,
                 "agent_name": "ocr_comparison", "operation": operation, "model": model,
                 "prompt_version": "detection_13_primary_ocr" if DETECTION_13 else "detection_v10_1_fused_ocr", "status": status,
                 "input_tokens": 0, "output_tokens": 0, "total_cost_usd": cost,
                 "raw_usage": {"source_sha256": self.digest, "cost_category": "detection", **metadata}}
        insert_agent_usage_event(self.client, event)

    def _read(self, provider, stage, number, data, queued_at, region=None):
        start = monotonic()
        model = vision.MODEL if provider == "google" else get_mistral_ocr_model()
        meta = {"page_number": number, "image_sha256": sha256(data).hexdigest(),
                "queue_seconds": round(start - queued_at, 3), "started_at": datetime.now(UTC).isoformat(),
                "stage": stage, "provider": provider, "attempt": 1}
        if region:
            meta["region"] = region
        cost, readings, response = None, [], None
        try:
            with Image.open(BytesIO(data)) as image:
                meta["raster_size"] = image.size
            if provider == "google":
                if DETECTION_13:
                    response, readings, count, failed = vision.read_page(data, self.key, meta["raster_size"])
                    meta.update(requests=count, failed_tiles=failed,
                                word_count=sum(not r.get('derived_line') for r in readings))
                    cost = (count - failed)*GOOGLE_UNIT_USD
                else:
                    response = vision.read_image(data, self.key)
                    cost = GOOGLE_UNIT_USD
                    readings = list(vision.words(response))
                    meta["word_count"] = len(readings)
                    readings.extend(vision.caption_lines(response))
                meta["cost_basis"] = "list_estimate_before_monthly_allowance"
            else:
                response = run_mistral_ocr(file_name="crop.png", file_bytes=data, profile=OCR_PROFILE_VIEW)
                pages = response.get("pages") or []
                dims = pages[0].get("dimensions", {}) if pages else {}
                readings = [{**item,"reading_size":(dims["width"],dims["height"])}
                            for item in (response.get("evidence") or {}).get("literal_items", ())
                            if dims.get("width") and dims.get("height")]
                units = int(response.get("usage", {}).get("pages_processed", 0))
                cost = calculate_ocr_page_cost_usd(model=model, pages_processed=units,
                                                   annotated_pages=units)["total_cost_usd"]
            meta["provider_status"] = "partial" if meta.get("failed_tiles") else "succeeded"
        except Exception as exc:
            meta.update(provider_status="failed", error=_error_code(exc))
        meta["api_seconds"] = round(monotonic() - start, 3)
        meta["finished_at"] = datetime.now(UTC).isoformat()
        if not DETECTION_1117:
            started = monotonic()
        if response is not None:
            try:
                blob = gzip.compress(json.dumps(response, ensure_ascii=False).encode(), mtime=0)
                stored = persist_estimation_original(client=self.client, company_id=self.company_id,
                                                     file_name="ocr.json.gz", file_bytes=blob)
                meta["response_ref"] = stored.storage_ref
            except Exception as exc:
                meta["storage_error"] = _error_code(exc)
        if not DETECTION_1117:
            meta["storage_seconds"] = round(monotonic() - started, 4)
            ledger_start = monotonic()
        ok = meta["provider_status"] == "succeeded" and "response_ref" in meta
        try:
            self._event(f"ocr_comparison_{stage}_{provider}", model, meta, "succeeded" if ok else "failed", cost)
        except Exception as exc:
            meta["ledger_error"] = _error_code(exc)
            print(f"[OCR comparison] {self.run_id} page {number} ledger: {meta['ledger_error']}")
        if not DETECTION_1117:
            meta["ledger_seconds"] = round(monotonic() - ledger_start, 4)
        return meta, readings

    def submit_page(self, number, data):
        if number in self.inputs:
            return
        self.inputs[number] = (data, PRIMARY.submit(self._read, "google", "page", number, data, monotonic()))

    def prepare_primary(self, package):
        if DETECTION_13 and self.primary_rows is None:
            from agents.detection_coverage import primary_inputs
            self.primary_rows = primary_inputs(self,package)
            self.primary_ready = package["primary_ocr"]["ready_to_save"]

    def enrich(self, package, groups, base_facts):
        if self.fusion is None:
            from agents.ocr_pair_fusion import merge_readings
            views = [{**g,"visual_group_id":g["group_id"]} for g in groups if g["evidence_class"] == "object_evidence"]
            rows = []
            # Freeze a snapshot only after the primary providers are ready.
            if not DETECTION_1117:
                for _, future in self.inputs.values():
                    future.result()
                self.refresh_coordinates(package)
            # Use Detection's page frames, including local renders for missing Mistral pages.
            if DETECTION_13:
                self.prepare_primary(package)
            self._finish(package.get("pages", []), package.get("evidence") or {},
                         package.get("ocr_delivery") or {}, views, rows,
                         page_dimensions=ocr_page_dimensions(package))
            if DETECTION_13 and (package.get("evidence") or {}).get("page_comparison"):
                from agents.anthropic_adapter import build_detection_page_evidence_inventory
                base_facts = build_detection_page_evidence_inventory(package, include_paired=False)
            self.fusion = merge_readings(rows,base_facts)
        package.setdefault("evidence", {})["paired_ocr"] = self.fusion

    def finish(self, package, usage_events):
        if not DETECTION_1117:
            self.refresh_coordinates(package, final=True)
        if self.fusion is not None:
            package.setdefault("evidence", {})["paired_ocr"] = self.fusion
            return

        views = next(((e.get("raw_usage") or {}).get("view_evidence_packages", []) for e in usage_events
                      if e.get("operation") == "rfq_detection_visual_registry"), [])
        # Read only stable source sections. Later runtime stages add other evidence to the package.
        return COLLECT.submit(self._finish, package.get("pages", []), package.get("evidence") or {},
                              package.get("ocr_delivery") or {}, views)

    def _finish(self, pages, evidence, delivery, views, rows=None, *, page_dimensions=None):
        from agents.ocr_pair_fusion import project_readings
        summary = {"expected_pages": self.page_count, "rendered_pages": sorted(self.inputs),
                   "mistral_delivery_outcome": delivery.get("outcome"), "pages": [], "rereads": []}
        try:
            by_page = {p["page_number"]: p for p in pages}
            attempts = {}
            for attempt in delivery.get("attempts", []):
                for receipt in attempt.get("pages", []):
                    attempts.setdefault(receipt["page_number"], []).append(
                        {k: receipt.get(k) for k in ("attempt", "outcome", "profile", "image_sha256", "elapsed_seconds")})
            candidates = []
            for number, (data, future) in sorted(self.inputs.items()):
                google, readings = future.result()
                page = by_page.get(number)
                row = {"page_number": number, "google": google, "mistral_attempts": attempts.get(number, []),
                       "mistral_page_present": page is not None}
                successes = [r for r in row["mistral_attempts"] if r["outcome"] == "succeeded"]
                row["identical_primary_pixels"] = any(r["image_sha256"] == google["image_sha256"] for r in successes)
                row["annotation_profile_delivered"] = any(r["profile"] == "annotated_page_evidence" for r in successes)
                summary["pages"].append(row)
                if rows is not None and DETECTION_13:
                    rows.extend((self.primary_rows or {}).get(number, ()))
                elif rows is not None and google.get("raster_size"):
                    size = (page_dimensions or {}).get(number)
                    if size:
                        rows.extend(project_readings("google","page",number,readings,size,google["raster_size"]))
                    else:
                        rows.extend(dict(page_number=number,text=r["text"],bbox=None,source="google_page",
                                         coordinate_basis="unlocalized") for r in readings if r.get("text"))
                if page and google.get("raster_size"):
                    region = targeted_region(page, evidence, views, readings, google["raster_size"])
                    if region:
                        window = crop_window(region["bbox"], page.get("dimensions") or {}, google["raster_size"])
                        if window:
                            region = {**region, "page_pixels": window, "page_sha256": google["image_sha256"]}
                            row["reread_candidate"] = region
                            candidates.append((region["reason"] != "regular_dimension_sequence", number, region))
            futures = []
            for _, number, region in sorted(candidates)[:MAX_REREADS]:
                with Image.open(BytesIO(self.inputs[number][0])) as image:
                    output = BytesIO()
                    image.crop(region["page_pixels"]).save(output, "PNG")
                crop = output.getvalue()
                for provider in ("google", "mistral"):
                    futures.append(REREADS.submit(self._read, provider, "crop", number, crop, monotonic(), region))
            for future in futures:
                receipt, readings = future.result()
                summary["rereads"].append(receipt)
                if rows is not None and readings:
                    number = receipt["page_number"]
                    dims = by_page[number]["dimensions"]
                    size = summary["pages"][sorted(self.inputs).index(number)]["google"]["raster_size"]
                    rows.extend(project_readings(receipt["provider"],"crop",number,readings,
                                (dims["width"],dims["height"]),size,receipt["region"]["page_pixels"]))
            summary["deferred_reread_pages"] = [n for _, n, _ in sorted(candidates)[MAX_REREADS:]]
            summary["missing_rendered_pages"] = sorted(set(range(1, (self.page_count or len(pages)) + 1)) - self.inputs.keys())
            receipts = [row["google"] for row in summary["pages"]] + summary["rereads"]
            complete = ((not DETECTION_13 or self.primary_ready) and bool(receipts)
                        and not summary["missing_rendered_pages"] and
                        all(row["mistral_page_present"] and row["identical_primary_pixels"] for row in summary["pages"]) and
                        all(receipt.get("response_ref") and not receipt.get("ledger_error") for receipt in receipts))
            self._event("ocr_comparison_manifest", "paired-ocr", summary, "succeeded" if complete else "failed")
        except Exception as exc:
            summary["error"] = _error_code(exc)
            print(f"[OCR comparison] {self.run_id} manifest: {summary['error']}")
            try:
                self._event("ocr_comparison_manifest", "paired-ocr", summary, "failed")
            except Exception as ledger_exc:
                print(f"[OCR comparison] {self.run_id} manifest persistence: {_error_code(ledger_exc)}")
        finally:
            self.inputs.clear()
