"""Private, run-bound OCR evidence with a small usage ledger entry."""
from use_cases.usage_archive import read_archive, write_archive


def archive_usage(client, event, receipt, *, store):
    raw = event["raw_usage"]
    ref = write_archive(client, event, receipt, kind="ocr", file_name="document_ocr.json.gz", store=store)
    return {**event, "raw_usage": {
        "ocr_archive": ref,
        "provider_usage": raw.get("provider_usage", {}),
        "cost_category": raw.get("cost_category"),
    }}


def restore_usage(client, raw, *, company_id, run_id):
    return read_archive(client, raw, company_id=company_id, run_id=run_id, kind="ocr")
