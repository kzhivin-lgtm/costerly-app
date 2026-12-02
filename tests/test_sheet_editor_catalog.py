from types import SimpleNamespace
from concurrent.futures import Future
from use_cases import sheet_editor_catalog as catalog


def test_prepared_catalog_cache_is_company_scoped_and_fresh_read_is_explicit():
    catalog._read.clear();calls=[]
    class Client:
        def rpc(self,name,args):
            calls.append((name,args['p_company_id']))
            return SimpleNamespace(execute=lambda:SimpleNamespace(data={'company_id':args['p_company_id'],'rules':[{'active':True}]}))
    client=Client()
    assert catalog.load_sheet_editor_catalog(client,'a')['company_id']=='a'
    catalog.load_sheet_editor_catalog(client,'a')
    assert catalog.load_sheet_editor_catalog(client,'b')['company_id']=='b'
    assert len(calls)==2
    catalog.load_sheet_editor_catalog(client,'a',fresh=True)
    assert len(calls)==3
    catalog._read.clear();catalog._warm_jobs.clear()


def test_catalog_preparation_is_deduplicated_and_does_not_wait_for_io(monkeypatch):
    from use_cases import estimation_runtime
    catalog._warm_jobs.clear();queued=[];pending=Future()
    class Pool:
        def submit(self,*args):queued.append(args);return pending
    monkeypatch.setattr(estimation_runtime,'_MATERIAL_PLAN_EXECUTOR',Pool())
    client=SimpleNamespace(rpc=lambda *a:None)
    assert catalog.warm_sheet_editor_catalog(client,'test-prewarm') is pending
    assert catalog.warm_sheet_editor_catalog(client,'test-prewarm') is pending
    assert not pending.done() and len(queued)==1
    assert catalog.warm_sheet_editor_catalog(client,'test-prewarm-two') is pending
    assert catalog.warm_sheet_editor_catalog(client,'test-prewarm-three') is None
    assert len(queued)==2
    catalog._warm_jobs.clear()
