"""Open an immutable issued version as a separate, retry-safe working estimate."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import re
from uuid import UUID

from db.supabase_client import get_supabase_client
from use_cases.detection_previews import saved_presentation_preview_ref


def _copy_preview(client, source, destination):
    bucket=client.storage.from_('rfq-estimation-evidence')
    try:
        bucket.copy(source,destination)
    except Exception:
        # A replay may find its content-addressed copy already present. A failed
        # request is not success unless the existing bytes match the source.
        if bucket.download(source)!=bucket.download(destination):
            raise RuntimeError('The restored preview does not match its saved source')


def restore_project_version(*, company_id, version_id, request_id):
    version_id=str(UUID(str(version_id)))
    if not re.fullmatch(r'[0-9a-f]{32}',str(request_id)):
        raise ValueError('Invalid saved version request')
    client=get_supabase_client()
    rows=(client.table('project_versions').select('version_id,run_id,snapshot,deleted_at')
          .eq('company_id',str(company_id)).eq('version_id',version_id).limit(1).execute().data or [])
    if not rows or rows[0].get('deleted_at'):
        raise PermissionError('Saved version is not available to this company')
    version=rows[0];snapshot=version.get('snapshot') or {};calculation=snapshot.get('calculation') or {}
    if not calculation.get('estimate') or not calculation.get('objects') or not isinstance(calculation.get('lines'),list):
        raise ValueError('This historical version has no restorable calculation snapshot')
    source_run_id=str(version['run_id']);run_id='run_revision_'+request_id
    objects=(snapshot.get('file_review') or {}).get('objects')
    if not isinstance(objects,list):
        objects=(client.table('rfq_detected_objects').select('object_id,evidence_page_refs')
                 .eq('company_id',str(company_id)).eq('run_id',source_run_id).execute().data or [])
    frozen_previews=(snapshot.get('document') or {}).get('previews') or {}
    previews={};copies=[]
    for obj in objects:
        oid=str(obj.get('object_id') or '')
        ref=frozen_previews.get(oid) or saved_presentation_preview_ref(obj)
        if not ref:
            continue
        prefix=f'storage://rfq-estimation-evidence/{company_id}/{source_run_id}/{oid}/'
        if not str(ref).startswith(prefix) or '..' in str(ref).split('/') or '/' in oid:
            raise ValueError('Saved preview is not available to this company and object')
        source=str(ref).removeprefix('storage://rfq-estimation-evidence/')
        destination=f'{company_id}/{run_id}/{oid}/'+source.rsplit('/',1)[-1]
        previews[oid]='storage://rfq-estimation-evidence/'+destination
        copies.append((source,destination))
    # Only the selected version's immutable presentation crops are copied.
    # Opening does not enqueue Detection, Naming, Parts Check or Estimation.
    if copies:
        with ThreadPoolExecutor(max_workers=min(4,len(copies)),thread_name_prefix='version-preview-copy') as executor:
            futures=[executor.submit(_copy_preview,client,source,target) for source,target in copies]
            for future in futures:
                future.result()
    response=client.rpc('restore_project_version',{
        'p_company_id':str(company_id),'p_version_id':version_id,
        'p_request_id':request_id,'p_previews':previews,
    }).execute().data
    if isinstance(response,list):
        response=response[0] if response else None
    if not isinstance(response,dict) or response.get('run_id')!=run_id or not response.get('estimate_id'):
        raise RuntimeError('Saved version did not return a working calculation')
    return response


def restored_calculation_context(client, *, company_id, run_id):
    if not str(run_id).startswith('run_revision_'):
        return None
    rows=(client.table('agent_usage_events').select('raw_usage')
          .eq('company_id',str(company_id)).eq('run_id',str(run_id))
          .eq('operation','project_version_restore').limit(1).execute().data or [])
    return rows[0].get('raw_usage') if rows else None


def issued_project_pricing(client, *, company_id, version_id):
    rows = (
        client.table("project_versions")
        .select("summary,rows:snapshot->rows,project_costs:snapshot->project_costs,"
                "pricing_overrides:snapshot->calculation->pricing_overrides,"
                "production_time_working_days:snapshot->production_time_working_days,"
                "architectural_percent:snapshot->architectural_percent,"
                "advance_payment_percent:snapshot->advance_payment_percent")
        .eq("company_id", str(company_id))
        .eq("version_id", str(version_id))
        .limit(1)
        .execute()
    ).data or []
    return rows[0] if rows else {}


def restored_calculation_unchanged(context, *, estimate_id, objects, plan_row):
    """Read-only opening must not apply today's norms to an issued calculation."""
    from decimal import Decimal
    from datetime import datetime
    if not context or context.get('estimate_id')!=estimate_id:
        return False
    baseline={str(o['object_id']):o for o in context.get('object_basis') or []}
    if set(baseline)!={str(o['object_id']) for o in objects}:
        return False
    numeric=('quantity','self_cost_ex_vat','vat_amount','self_cost_total')
    for obj in objects:
        old=baseline[str(obj['object_id'])]
        for key in numeric:
            a,b=obj.get(key),old.get(key)
            if a is None or b is None:
                if a is not b:return False
            elif Decimal(str(a))!=Decimal(str(b)):
                return False
        if any(obj.get(key)!=old.get(key) for key in ('approved','status')):
            return False
    def stamp(value):
        return datetime.fromisoformat(str(value).replace('Z','+00:00')) if value else None
    return stamp((plan_row or {}).get('updated_at'))==stamp(context.get('material_plan_updated_at'))


def restored_parts_check(*,client,company_id,run_id,estimate_id,include_payload=True):
    """Reuse the selected version's hash-verified report with new draft IDs."""
    import json
    context=restored_calculation_context(client,company_id=company_id,run_id=run_id)
    if not context or context.get('estimate_id')!=estimate_id:
        return None
    reference=context.get('parts_reference') or {};details=reference.get('details') or {}
    if not details.get('report_sha256'):
        return None
    owner=(client.table('rfq_estimates').select('estimate_id').eq('company_id',company_id)
           .eq('run_id',reference['run_id']).eq('estimate_id',reference['estimate_id']).limit(1).execute().data or [])
    if not owner:
        raise PermissionError('Saved Parts Check is not available to this company')
    aliases=context.get('input_id_map') or {}
    inputs=[aliases[key] for key in details.get('input_ids') or []]
    result={'status':'ready','part_rows':details['part_rows'],'input_ids':inputs,
            'report_sha256':details['report_sha256'],'restored_from_version_id':context['version_id']}
    if include_payload:
        from use_cases.estimation_parts_check_runtime import _read_report_payload
        original=_read_report_payload(client,company_id=company_id,run_id=reference['run_id'],
                                      estimate_id=reference['estimate_id'],digest=details['report_sha256'])
        report=json.loads(original)
        report.update(run_id=run_id,estimate_id=estimate_id,input_ids=[aliases[key] for key in report['input_ids']])
        result['payload']=json.dumps(report,ensure_ascii=False,allow_nan=False).encode()
    return result
