"""Replay historical restoration/finalization in transaction-local tables only."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
from uuid import uuid4


def verify(connection_file,company_id,version_id,migration):
    import psycopg
    from psycopg.types.json import Jsonb
    match=re.search(r"^SUPABASE_DB_URL='(.*)'$",Path(connection_file).read_text(),re.M)
    if not match:raise RuntimeError('Database connection is not configured')
    sql=Path(migration).read_text()
    sql=re.sub(r'^begin;\s*|^commit;\s*','',sql,flags=re.M)
    sql=sql.replace('public.','pg_temp.').replace('search_path=public','search_path=pg_temp').replace('search_path = public','search_path = pg_temp')
    assert 'public.' not in sql
    tables=['companies','company_members','organizations','projects','project_files','project_versions',
            'rfq_runs','rfq_detected_objects','rfq_estimates','rfq_object_estimates','rfq_estimate_lines',
            'rfq_estimate_material_plans','rfq_estimate_pricing_overrides','rfq_estimate_material_norm_overrides',
            'rfq_estimate_material_purchase_overrides','agent_usage_events',
            'rfq_estimation_object_inputs','rfq_estimation_object_fact_results']
    with psycopg.connect(match[1],connect_timeout=15) as c:
        try:
            c.execute("set local statement_timeout='25s'")
            for table in tables:c.execute(f'create temp table {table} (like public.{table} including all)')
            for table in tables:
                cols=c.execute("select string_agg(quote_ident(attname),',' order by attnum) from pg_attribute where attrelid=%s::regclass and attnum>0 and not attisdropped and attgenerated=''",('public.'+table,)).fetchone()[0]
                if table=='rfq_estimate_pricing_overrides':
                    condition='estimate_id in (select estimate_id from pg_temp.rfq_estimates)';args=()
                elif table=='rfq_estimation_object_fact_results':
                    condition='input_id in (select input_id from pg_temp.rfq_estimation_object_inputs)';args=()
                else:
                    condition='company_id=%s';args=(company_id,)
                c.execute(f'insert into pg_temp.{table} ({cols}) overriding system value select {cols} from public.{table} where '+condition,args)
            c.execute(sql)
            def scalar(query,args=()):return c.execute(query,args).fetchone()[0]
            def data(table,where,args=()):return scalar(f'select to_jsonb(t) from pg_temp.{table} t where '+where,args)
            def insert_json(table,row):
                cols=scalar("select string_agg(quote_ident(attname),',' order by attnum) from pg_attribute where attrelid=%s::regclass and attnum>0 and not attisdropped and attidentity='' and attgenerated=''",('pg_temp.'+table,))
                c.execute(f'insert into pg_temp.{table} ({cols}) select {cols} from jsonb_populate_record(null::pg_temp.{table},%s)',(Jsonb(row),))
            def restore(vid,request=None,owner=company_id):
                return scalar('select pg_temp.restore_project_version(%s,%s,%s,%s)',(owner,vid,request or uuid4().hex,Jsonb({})))
            original=data('project_versions','version_id=%s',(version_id,))
            assert original,'Requested issued version was not found'
            frozen=original['snapshot'];old_calc=frozen['calculation'];source_run=original['run_id']
            latest_major=scalar("select max(coalesce((snapshot->>'major_version_number')::int,version_number)) from pg_temp.project_versions where project_id=%s and source_file_id is not distinct from %s",(original['project_id'],original['source_file_id']))
            all_before=scalar('select md5(jsonb_agg(to_jsonb(t) order by version_id)::text) from pg_temp.project_versions t')
            # A newer mutable name/quantity must not replace the issued values.
            c.execute("update pg_temp.rfq_detected_objects set object_name='Later name',quantity=999 where run_id=%s",(source_run,))
            source_obj=data('rfq_detected_objects','run_id=%s limit 1',(source_run,))
            ignored_id='historically-ignored-'+uuid4().hex[:8]
            insert_json('rfq_detected_objects',{**source_obj,'object_id':ignored_id,'object_name':'Ignored source object'})
            request=uuid4().hex;opened=restore(version_id,request)
            assert opened['created'] and ignored_id in opened['ignored_object_ids']
            assert restore(version_id,request)['created'] is False
            assert scalar('select md5(jsonb_agg(to_jsonb(t) order by version_id)::text) from pg_temp.project_versions t')==all_before
            objects=scalar('select jsonb_agg(to_jsonb(t) order by object_id) from pg_temp.rfq_object_estimates t where estimate_id=%s',(opened['estimate_id'],))
            def clean(row):return {k:v for k,v in row.items() if k not in {'run_id','estimate_id'}}
            assert sorted(map(clean,objects),key=lambda x:x['object_id'])==sorted(map(clean,old_calc['objects']),key=lambda x:x['object_id'])
            for obj in old_calc['objects']:
                restored=data('rfq_detected_objects','run_id=%s and object_id=%s',(opened['run_id'],obj['object_id']))
                assert restored['object_name']==obj['object_name'] and restored['quantity']==obj['quantity']
            lines=scalar('select coalesce(jsonb_agg(to_jsonb(t) order by line_id),\'[]\'::jsonb) from pg_temp.rfq_estimate_lines t where estimate_id=%s',(opened['estimate_id'],))
            assert list(map(clean,lines))==list(map(clean,sorted(old_calc['lines'],key=lambda x:x['line_id'])))
            for table,key in [('rfq_estimate_material_plans','material_plan'),('rfq_estimate_pricing_overrides','pricing_overrides'),('rfq_estimate_material_norm_overrides','norm_overrides'),('rfq_estimate_material_purchase_overrides','purchase_overrides')]:
                rows=scalar(f'select coalesce(jsonb_agg(to_jsonb(t)),\'[]\'::jsonb) from pg_temp.{table} t where estimate_id=%s',(opened['estimate_id'],))
                expected=old_calc.get(key);expected=[expected] if isinstance(expected,dict) else expected or []
                if key=='material_plan' and expected and expected[0]['plan_payload'].get('parts_check_source'):
                    old_source=expected[0]['plan_payload']['parts_check_source'];new_source=rows[0]['plan_payload']['parts_check_source']
                    assert new_source['run_id']==opened['run_id'] and new_source['estimate_id']==opened['estimate_id']
                    assert new_source['input_ids']==[opened['input_id_map'][x] for x in old_source['input_ids']]
                    inputs=scalar('select jsonb_agg(to_jsonb(i)) from pg_temp.rfq_estimation_object_inputs i where run_id=%s',(opened['run_id'],))
                    assert set(new_source['input_ids'])=={str(i['input_id']) for i in inputs}
                    assert all(i['input_payload']['run_id']==opened['run_id'] for i in inputs)
                    assert opened['parts_reference']['details']['report_sha256']

                    rows[0]['plan_payload']['parts_check_source']=old_source
                assert sorted(json.dumps(clean(x),sort_keys=True) for x in rows)==sorted(json.dumps(clean(x),sort_keys=True) for x in expected),table
            # Exercise the actual Project loader against the restored SQL rows.
            # Deliberately different present-day policy must not reprice opening.
            import pandas as pd
            from pytest import MonkeyPatch
            from use_cases import estimation
            def frame(table,field,value):
                values=scalar(f"select coalesce(jsonb_agg(to_jsonb(t)),'[]'::jsonb) from pg_temp.{table} t where {field}=%s",(value,))
                return pd.DataFrame(values)
            with MonkeyPatch.context() as patch:
                patch.setattr(estimation,'get_supabase_client',lambda:object())
                patch.setattr(estimation,'_assert_screen_estimate_access',lambda *a,**k:None)
                patch.setattr(estimation,'fetch_rfq_object_estimates',lambda client,eid:frame('rfq_object_estimates','estimate_id',eid))
                patch.setattr(estimation,'fetch_rfq_estimate_pricing_overrides',lambda client,eid:frame('rfq_estimate_pricing_overrides','estimate_id',eid))
                patch.setattr(estimation,'fetch_rfq_estimate_material_plan',lambda client,eid:frame('rfq_estimate_material_plans','estimate_id',eid))
                patch.setattr(estimation,'fetch_rfq_run',lambda client,rid:frame('rfq_runs','run_id',rid))
                patch.setattr(estimation,'fetch_company_overhead_settings',lambda *a:pd.DataFrame([{'vat_percent':99,'sale_price_markup_percent':999,'delivery_percent':99,'installation_percent':99}]))
                patch.setattr(estimation,'_ensure_full_object_costs',lambda *a,**k:(_ for _ in ()).throw(AssertionError('Opening repriced the issued calculation')))
                from use_cases import project_version_restore as restore_case
                patch.setattr(restore_case,'restored_calculation_context',lambda *a,**k:opened)
                visible=estimation.load_objects_estimation_data(opened['estimate_id'])
                expected={row['object_key']:row for row in frozen['rows']}
                for row in visible['rows']:
                    for field in ('quantity','self_cost_unit','sale_price_unit','sale_price_total'):
                        assert row.get(field)==expected[row['object_key']].get(field),(row['object_key'],field,row.get(field),expected[row['object_key']].get(field))
                assert visible['summary']['total']==frozen['summary']['total']
            def issue(route):
                snap={k:v for k,v in frozen.items() if k not in {'calculation','file_review','base_version_id','revision_number','major_version_number','version_display_number'}}
                snap.update(versioning_contract='labor-v5.10',proposal_request_id=uuid4().hex,target_project_id=original['project_id'],estimate_id=route['estimate_id'])
                snap['document']={**snap.get('document',{}),'run_id':route['run_id']}
                result=scalar('select pg_temp.finalize_project_estimate(%s,%s,%s,%s)',(company_id,route['run_id'],route['estimate_id'],Jsonb(snap)))
                retry=scalar('select pg_temp.finalize_project_estimate(%s,%s,%s,%s)',(company_id,route['run_id'],route['estimate_id'],Jsonb(snap)))
                assert retry['version_id']==result['version_id'] and not retry['created']
                return result
            first=issue(opened)
            major=original['snapshot'].get('major_version_number') or original['version_number']
            assert first['version_display_number']==str(major)+'.1'
            second=issue(restore(first['version_id']))
            assert second['version_display_number']==str(major)+'.2'
            third=issue(restore(first['version_id']))
            assert third['version_display_number']==str(major)+'.3'
            # A fresh upload has no restore provenance, even for identical bytes.
            fresh_run='run_fresh_'+uuid4().hex;fresh_estimate=fresh_run+'_estimate'
            insert_json('rfq_runs',{**data('rfq_runs','run_id=%s',(opened['run_id'],)),'run_id':fresh_run})
            insert_json('rfq_estimates',{**data('rfq_estimates','estimate_id=%s',(opened['estimate_id'],)),'estimate_id':fresh_estimate,'run_id':fresh_run})
            for obj in objects:insert_json('rfq_object_estimates',{**obj,'estimate_id':fresh_estimate,'run_id':fresh_run})
            new=issue({'run_id':fresh_run,'estimate_id':fresh_estimate})
            assert new['version_display_number']==str(latest_major+1)
            assert data('project_versions','version_id=%s',(version_id,))==original
            before=scalar('select count(*) from pg_temp.rfq_runs')
            with c.transaction(force_rollback=True):
                try:restore(version_id,owner='foreign-company')
                except psycopg.Error:pass
                else:raise AssertionError('Cross-company restore was accepted')
            assert scalar('select count(*) from pg_temp.rfq_runs')==before
            result={'status':'passed','source_version':str(version_id),'restored_objects':len(objects),'restored_lines':len(lines),
                    'ignored_selection':True,'frozen_names_quantities':True,'costs_and_overrides_exact':True,
                    'revisions':[first['version_display_number'],second['version_display_number'],third['version_display_number']],
                    'fresh_upload':new['version_display_number'],'retry_idempotent':True,'company_isolation':True,'issued_snapshot_unchanged':True,'production_writes':0,'project_loader_preserves_frozen_prices':True}
            return result
        finally:c.rollback()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--connection-file',type=Path,required=True);p.add_argument('--company-id',required=True);p.add_argument('--version-id',required=True)
    p.add_argument('--migration',type=Path,default=Path('db/sql/2026_12_03_project_version_restore.sql'));p.add_argument('--output',type=Path)
    a=p.parse_args();result=verify(a.connection_file,a.company_id,a.version_id,a.migration)
    if a.output:a.output.write_text(json.dumps(result,indent=2))
    print(json.dumps(result))
