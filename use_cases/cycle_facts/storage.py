"""Immutable registry snapshots using the existing private evidence storage."""
from hashlib import sha256
import json
import re
from use_cases.cycle_facts.registry import VERSION, canonical_bytes, validate_scope
from use_cases.estimation_originals import ORIGINALS_BUCKET


def publish_registry(*, client, snapshot):
    from use_cases.estimation_artifacts import _upload_immutable_artifact
    for key in ('company_id', 'run_id'):
        if not re.fullmatch(r'[A-Za-z0-9_-]+', snapshot[key]):
            raise ValueError('Invalid cycle identity')
    payload = canonical_bytes(snapshot)
    digest = sha256(payload).hexdigest()
    path = f"{snapshot['company_id']}/{snapshot['run_id']}/cycle-facts/{digest}.json"
    _upload_immutable_artifact(client=client, path=path, payload=payload, content_type='application/json', bucket=ORIGINALS_BUCKET)
    return {k: snapshot[k] for k in ('contract_version', 'company_id', 'run_id', 'source_sha256', 'revision')} | dict(
        sha256=digest, storage_ref=f'storage://{ORIGINALS_BUCKET}/{path}')


def load_registry(*, client, reference, company_id, run_id, source_sha256):
    from use_cases.estimation_artifacts import download_evidence_artifact
    validate_scope(reference, company_id=company_id, run_id=run_id, source_sha256=source_sha256)
    digest = reference.get('sha256')
    if not re.fullmatch(r'[0-9a-f]{64}', digest or ''):
        raise ValueError('Invalid cycle facts digest')
    expected = f'storage://{ORIGINALS_BUCKET}/{company_id}/{run_id}/cycle-facts/{digest}.json'
    if reference.get('storage_ref') != expected:
        raise ValueError('Foreign cycle facts storage reference')
    payload = download_evidence_artifact(client=client, storage_ref=expected, bucket=ORIGINALS_BUCKET)
    if sha256(payload).hexdigest() != digest:
        raise ValueError('Cycle facts artifact changed after publication')
    snapshot = json.loads(payload)
    return validate_scope(snapshot, company_id=company_id, run_id=run_id, source_sha256=source_sha256)
