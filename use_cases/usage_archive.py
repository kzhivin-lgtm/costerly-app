"""Private, immutable usage payloads. Only the receipt belongs in the SQL ledger."""
import gzip
import json
from time import perf_counter

from use_cases.estimation_originals import (
    load_estimation_original, stored_original_from_metadata, stored_original_metadata,
)


def write_archive(client, event, receipt, *, kind, file_name, store):
    receipt["stage"] = "encode"
    start = perf_counter()
    if not event.get("run_id") or not event.get("company_id") or not isinstance(event["raw_usage"], dict):
        raise ValueError("An archive needs the RFQ identity and usage.")
    fmt = f"{kind}-json-gzip-v1"
    payload = {"run_id": event["run_id"], "company_id": event["company_id"], "usage": event["raw_usage"]}
    if kind != "ocr":  # Preserve the existing byte format for OCR.
        payload["format"] = fmt
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    blob = gzip.compress(data, compresslevel=1, mtime=0)
    receipt.update(raw_bytes=len(data), gzip_bytes=len(blob),
                   encode_seconds=round(perf_counter()-start, 4), stage="storage")
    del data
    start = perf_counter()
    try:
        stored = store(client=client, company_id=event["company_id"], file_name=file_name, file_bytes=blob)
    finally:
        receipt["storage_seconds"] = round(perf_counter()-start, 4)
    ref = {**stored_original_metadata(stored), "format": fmt}
    receipt.update({f"{kind}_archive": ref}, stage="ledger")
    return ref


def read_archive(client, raw, *, company_id, run_id, kind):
    """Accept historical inline JSON. Fail closed for an invalid or misplaced reference."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return {}
    if not isinstance(raw, dict):
        return {}
    key = f"{kind}_archive"
    if key not in raw:
        return raw
    ref = raw[key]
    stored = stored_original_from_metadata(ref)
    fmt = f"{kind}-json-gzip-v1"
    if not stored or ref.get("format") != fmt:
        raise ValueError(f"Invalid {kind} archive reference.")
    blob = load_estimation_original(client=client, company_id=company_id, stored=stored)
    payload = json.loads(gzip.decompress(blob))
    if not isinstance(payload, dict) or not isinstance(payload.get("usage"), dict):
        raise ValueError("Missing archived usage.")
    if payload.get("format", "ocr-json-gzip-v1") != fmt:
        raise ValueError("Wrong archive format.")
    if not company_id or not run_id or payload.get("company_id") != company_id or payload.get("run_id") != run_id:
        raise ValueError(f"The {kind} archive belongs to another RFQ.")
    if kind == "ocr" and not isinstance(payload["usage"].get("ocr_result"), dict):
        raise ValueError("Missing OCR result in archive.")
    return payload["usage"]
