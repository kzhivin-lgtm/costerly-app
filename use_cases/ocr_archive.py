"""Private, run-bound OCR evidence with a small usage ledger entry."""
import gzip
import json
from time import perf_counter

from use_cases.estimation_originals import (
    load_estimation_original, stored_original_from_metadata, stored_original_metadata,
)


def archive_usage(client, event, receipt, *, store):
    raw = event["raw_usage"]
    receipt["stage"] = "encode"
    start = perf_counter()
    payload = {"run_id": event["run_id"], "company_id": event["company_id"], "usage": raw}
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    blob = gzip.compress(data, compresslevel=1, mtime=0)
    receipt.update(raw_bytes=len(data), gzip_bytes=len(blob),
                   encode_seconds=round(perf_counter()-start, 4), stage="storage")
    del data
    start = perf_counter()
    try:
        stored = store(client=client, company_id=event["company_id"],
                       file_name="document_ocr.json.gz", file_bytes=blob)
    finally:
        receipt["storage_seconds"] = round(perf_counter()-start, 4)
    ref = {**stored_original_metadata(stored), "format": "ocr-json-gzip-v1"}
    # Keep recovery possible via the cycle receipt if only the ledger insert fails.
    receipt.update(ocr_archive=ref, stage="ledger")
    return {**event, "raw_usage": {
        "ocr_archive": ref,
        "provider_usage": raw.get("provider_usage", {}),
        "cost_category": raw.get("cost_category"),
    }}


def restore_usage(client, raw, *, company_id, run_id):
    """Read old inline events or verify a private archive before returning its contents."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return {}
    if not isinstance(raw, dict):
        return {}
    if "ocr_archive" not in raw:
        return raw
    ref = raw["ocr_archive"]
    stored = stored_original_from_metadata(ref)
    if not stored or ref.get("format") != "ocr-json-gzip-v1":
        raise ValueError("Invalid OCR archive reference.")
    blob = load_estimation_original(client=client, company_id=company_id, stored=stored)
    payload = json.loads(gzip.decompress(blob))
    if payload["company_id"] != company_id or payload["run_id"] != run_id:
        raise ValueError("The OCR archive belongs to another RFQ.")
    if not isinstance(payload["usage"].get("ocr_result"), dict):
        raise ValueError("Missing OCR result in archive.")
    return payload["usage"]
