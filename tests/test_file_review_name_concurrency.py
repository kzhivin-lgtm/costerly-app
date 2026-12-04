import pytest

from use_cases.rfq_processing import FileReviewNameConflict, save_file_review_object_name


def test_file_review_name_save_requires_the_observed_prior_name(monkeypatch):
    updates = []
    audits = []
    client = object()
    monkeypatch.setattr("use_cases.rfq_processing.get_supabase_client", lambda: client)
    monkeypatch.setattr(
        "use_cases.rfq_processing.rename_file_review_object_if_unchanged",
        lambda actual_client, **kwargs: updates.append((actual_client, kwargs)) or True,
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing._queue_object_name_write_audit",
        lambda **kwargs: audits.append(kwargs),
    )

    saved_name = save_file_review_object_name(
        run_id="run-001",
        object_id="object-001",
        object_name="  Reception desk  ",
        expected_name="Object 1",
    )

    assert saved_name == "Reception desk"
    assert updates == [(
        client,
        {
            "company_id": "001",
            "run_id": "run-001",
            "object_id": "object-001",
            "expected_name": "Object 1",
            "object_name": "Reception desk",
        },
    )]
    assert audits == [{
        "company_id": "001",
        "run_id": "run-001",
        "object_id": "object-001",
        "expected_name": "Object 1",
        "requested_name": "Reception desk",
        "write_source": "file_review_inline",
    }]


def test_file_review_name_rejects_a_stale_placeholder(monkeypatch):
    client = object()
    monkeypatch.setattr("use_cases.rfq_processing.get_supabase_client", lambda: client)
    monkeypatch.setattr(
        "use_cases.rfq_processing.rename_file_review_object_if_unchanged",
        lambda *_args, **_kwargs: False,
    )
    monkeypatch.setattr(
        "use_cases.rfq_processing.fetch_rfq_detected_object_names",
        lambda *_args, **_kwargs: [{"object_id": "object-001", "object_name": "Storage bench"}],
    )

    with pytest.raises(FileReviewNameConflict) as failure:
        save_file_review_object_name(
            run_id="run-001",
            object_id="object-001",
            object_name="Object 4",
            expected_name="Object 4",
        )

    assert failure.value.current_name == "Storage bench"


def test_file_review_blocks_a_saved_run_with_unverified_pages(monkeypatch):
    from types import SimpleNamespace

    from screens import file_review

    errors = []
    monkeypatch.setattr(file_review, "st", SimpleNamespace(
        session_state={"current_run_id": "partial"}, error=errors.append,
    ))
    monkeypatch.setattr(file_review, "apply_file_review_css", lambda: None)
    monkeypatch.setattr(file_review, "_render_file_review_header_only", lambda _controls: None)
    monkeypatch.setattr(file_review, "_back_to_upload_button", lambda: None)
    monkeypatch.setattr(file_review, "_consume_prepared_file_review_navigation", lambda **_kwargs: {
        "run": {"detection_coverage_warning": "Detection could not review page 3"},
    })

    file_review.render_file_review_screen("company")

    assert errors == ["Detection could not verify every page of the PDF. Upload the PDF again"]


def test_successful_name_projection_revokes_only_the_affected_draft_and_ready_handoff(monkeypatch):
    from copy import deepcopy
    from screens import file_review
    old={'object_key':'object-1','name':'Old name'}
    session={'current_run_id':'run-1','current_estimate_id':'estimate-1',
      'objects_estimation_data_cache':{'estimate-1':{'run_id':'run-1','rows':[deepcopy(old)]}},
      'objects_navigation_ready':{'run_id':'run-1','estimate_id':'estimate-1','data':{'rows':[deepcopy(old)]}},
      'objects_set_price_basis':{'estimate-1':'confirmed','other':'other'},
      'proposal_pdf_urls_by_estimate':{'estimate-1':'v1.pdf','other':'other.pdf'}}
    issued=deepcopy(old)
    monkeypatch.setattr(file_review.st,'session_state',session)
    file_review._accept_object_name_projection('run-1','object-1','New name')
    assert session['objects_estimation_data_cache']['estimate-1']['rows'][0]['name']=='New name'
    assert session['objects_navigation_ready']['data']['rows'][0]['name']=='New name'
    assert session['proposal_pdf_urls_by_estimate']['estimate-1'] is None
    assert session['proposal_pdf_urls_by_estimate']['other']=='other.pdf'
    assert issued==old


@pytest.mark.parametrize("reused", [False, True])
def test_immediate_continue_captures_latest_widget_without_persistence(monkeypatch, reused):
    from copy import deepcopy
    from screens import file_review as f
    from types import SimpleNamespace
    class State(dict):
        def __getattr__(self,key): return self.get(key)
        def __setattr__(self,key,value): self[key]=value
    oid='object-001';rid='run-1';eid='estimate-1'
    edit={'name':'Base cabinet','expected_name':'Base cabinet','quantity':'1'}
    row={'object_key':oid,'name':'Base cabinet'}
    plan={'company_id':'080','run_id':rid,'estimate_id':eid,'reuse_existing_estimate':reused,
          'object_edits':{oid:deepcopy(edit)},'seed_rows':[deepcopy(row)],'screen_state':{'data':{'rows':[deepcopy(row)]}}}
    state=State(current_run_id=rid,screen='file_review',file_review_object_edits={oid:deepcopy(edit)},
                objects_estimation_launch_plan=plan,objects_estimation_seed_rows=[deepcopy(row)])
    state['file_review_object_edits.'+oid+'.name']='Kitchen cabinet'
    monkeypatch.setattr(f,'st',SimpleNamespace(session_state=state))
    monkeypatch.setattr(f,'_mark_estimation_batch_started',lambda _:None)
    monkeypatch.setattr(f,'_mark_objects_estimation_cache_dirty',lambda _:None)
    monkeypatch.setattr(f,'_matching_estimation_launch_is_pending',lambda **_:False)
    monkeypatch.setattr(f,'save_file_review_object_name',lambda **_:pytest.fail('Continue cannot wait for IO'))
    f._continue_to_objects_estimation(company_id='080',run_id=rid)
    assert state.objects_navigation_ready['data']['rows'][0]['name']=='Kitchen cabinet'
    assert state.objects_estimation_seed_rows[0]['name']=='Kitchen cabinet'
    if reused:
        assert state.objects_manual_name_request['object_edits'][oid]=={'name':'Kitchen cabinet','expected_name':'Base cabinet'}
        assert state.objects_estimation_launch_request is None
    else:
        launch=state.objects_estimation_launch_request
        assert launch['object_edits'][oid]['name']=='Kitchen cabinet' and launch['edits_changed']
        assert not state.get('objects_manual_name_request')


def test_late_automatic_naming_does_not_replace_queued_manual_name(monkeypatch):
    from screens import file_review as f
    from types import SimpleNamespace
    class State(dict):
        def __getattr__(self,key):return self.get(key)
        def __setattr__(self,key,value):self[key]=value
    state=State(current_run_id='r',file_review_object_edits={'o':{'name':'Kitchen cabinet','expected_name':'Base cabinet'}},
        objects_estimation_seed_rows=[{'object_key':'o','name':'Kitchen cabinet'}],
        file_review_data_cache={'r':{'objects':[{'object_id':'o','name':'Base cabinet'}]}})
    monkeypatch.setattr(f,'st',SimpleNamespace(session_state=state))
    f._publish_persisted_naming('r',{'status':'succeeded','names':{'o':'Base cabinet'}},allow_refresh=True)
    assert state.file_review_object_edits['o']['name']=='Kitchen cabinet'
    assert state.objects_estimation_seed_rows[0]['name']=='Kitchen cabinet'


def test_continue_duplicate_name_commit_is_idempotent(monkeypatch):
    from use_cases import rfq_processing as r
    monkeypatch.setattr(r,'get_supabase_client',lambda:object())
    monkeypatch.setattr('state.company_auth.company_auth_enabled',lambda:False)
    monkeypatch.setattr(r,'rename_file_review_object_if_unchanged',lambda *a,**kw:False)
    monkeypatch.setattr(r,'fetch_rfq_detected_object_names',lambda *a:[{'object_id':'o','object_name':'Kitchen cabinet'}])
    monkeypatch.setattr(r,'_queue_object_name_write_audit',lambda **_:None)
    assert r.apply_file_review_edits(run_id='r',company_id='080',object_edits={'o':{'name':'Kitchen cabinet','expected_name':'Base cabinet'}})==set()


def test_name_only_worker_preserves_order_and_does_not_create_estimates(monkeypatch):
    from concurrent.futures import Future
    from use_cases import rfq_processing as r
    calls=[]
    monkeypatch.setattr(r,'get_supabase_client',lambda:object())
    monkeypatch.setattr(r,'assert_run_owned',lambda *a:None)
    monkeypatch.setattr(r,'apply_file_review_edits',lambda **kw:calls.append(kw))
    prior=Future();prior.set_result({'status':'succeeded','names':{'o':'Kitchen cabinet'},'expected_names':{'o':'Base cabinet'}})
    result=r.submit_file_review_name_writes(company_id='080',run_id='r',object_edits={'o':{'name':'Kitchen with shelf','expected_name':'Base cabinet'}},previous=prior).result(timeout=3)
    assert result['status']=='succeeded' and result['names']=={'o':'Kitchen with shelf'}
    assert calls[0]['object_edits']['o']['expected_name']=='Kitchen cabinet'


def test_name_only_worker_returns_authoritative_names_on_failure(monkeypatch):
    from use_cases import rfq_processing as r
    monkeypatch.setattr(r,'get_supabase_client',lambda:object())
    monkeypatch.setattr(r,'assert_run_owned',lambda *a:None)
    monkeypatch.setattr(r,'apply_file_review_edits',lambda **kw:(_ for _ in ()).throw(RuntimeError('write unavailable')))
    monkeypatch.setattr(r,'fetch_rfq_detected_object_names',lambda *a:[{'object_id':'o','object_name':'Canonical newer name'}])
    result=r.submit_file_review_name_writes(company_id='080',run_id='r',object_edits={'o':{'name':'Kitchen cabinet','expected_name':'Base cabinet'}}).result(timeout=3)
    assert result['status']=='failed' and result['names']=={'o':'Canonical newer name'}


def test_empty_widget_echo_on_project_return_cannot_erase_canonical_name(monkeypatch):
    from types import SimpleNamespace
    from screens import file_review
    state={"file_review_object_edits":{"one":{"name":"Kitchen cabinet","expected_name":"Kitchen cabinet"}},
           "file_review_object_edits.one.name":""}
    monkeypatch.setattr(file_review,"st",SimpleNamespace(session_state=state))
    file_review._sync_object_edits_from_widget_values([{"object_id":"one","name":"Kitchen cabinet"}])
    assert state["file_review_object_edits"]["one"]["name"]=="Kitchen cabinet"
