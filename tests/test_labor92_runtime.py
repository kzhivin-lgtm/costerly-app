"""Labor 10 staging launch, immutable evidence and versioned reopening, without providers."""
import json
from concurrent.futures import Future
from copy import deepcopy
from unittest.mock import MagicMock

import pytest

from tests.test_labor91_preview import sample
from use_cases import estimation, estimation_parts_check_runtime as pc, estimation_runtime as rt
from use_cases.labor9 import runtime92
from use_cases.labor12 import runtime as runtime12
from use_cases.labor13 import runtime as runtime13
from use_cases.labor14 import runtime as runtime14


def test_one_explicit_launch_and_no_implicit_reopen(sample,monkeypatch):
    from streamlit.testing.v1 import AppTest
    from screens import objects, labor9_preview

    _,_,blob,_,provider,_ = sample
    submitted = []
    monkeypatch.setattr(labor9_preview,"get_company_id",lambda:"company")
    monkeypatch.setattr(objects,"get_company_id",lambda:"company")
    monkeypatch.setattr(objects,"submit_prepared_estimation_job",lambda **kw:submitted.append(kw) or Future())
    app = AppTest.from_string("""
import streamlit as st
from screens.labor9_preview import render_preview
from screens.objects import _start_prepared_estimation_launch
from use_cases.platform_admin import PlatformAccess
ss = st.session_state
ss.auth_user_id = ss._platform_access_user_id = 'user'
ss._platform_access = PlatformAccess('user','platform_admin')
ss.current_run_id = ss.file_review_object_edits_run_id = 'run'
if ss.get("screen") == "objects":
    _start_prepared_estimation_launch()
else:
    from screens.file_review import _continue_to_objects_estimation
    st.button("Continue to Project",on_click=_continue_to_objects_estimation,
              kwargs=dict(company_id="company", run_id="run"))
    render_preview("company","run",dict(run=dict(file_name="drawing.pdf"),
        objects=[dict(object_id="one",name="Cabinet",quantity=2)]))
""",default_timeout=20)
    app.session_state["uploaded_file_bytes"] = blob
    plan = dict(run_id="run",company_id="company",estimate_id="estimate",file_bytes=blob,
                file_name="drawing.pdf",screen_state={},seed_rows=[dict(object_key="one")])
    app.session_state["objects_estimation_launch_plan"] = dict(plan,reuse_existing_estimate=True)
    app.run()
    assert not app.exception and not any("9.2" in b.label for b in app.button)
    app.session_state["objects_estimation_launch_plan"] = plan
    app.run()
    assert not submitted
    assert [b.label for b in app.button] == ["Continue to Project","Prepare evidence"]
    button = app.button[0]
    button.click().run()
    app.run()
    assert not app.exception and len(submitted) == 1
    assert submitted[0]["labor92"] == ("user",("one",))
    assert submitted[0]["estimate_id"] == "estimate" and submitted[0]["create_shell"]
    provider.messages.create.assert_not_called()


def _input(facts):
    ref = dict(company_id="company",run_id="run",source_sha256=facts["source_sha256"])
    obj = dict(object_id="one",quantity=2,object_name="Cabinet",
               evidence_pages=[dict(page_number=1,source_view_ids=["v1"])])
    return dict(input_id="revision",input_payload=dict(company_id="company",run_id="run",
                object=obj,evidence=dict(cycle_facts_ref=ref)))


@pytest.mark.parametrize("case",["duplicate","foreign","disabled","unknown_last_view"])
@pytest.mark.parametrize("runner",[runtime92, runtime12, runtime13, runtime14])
def test_invalid_batch_stops_before_any_request(sample,case,monkeypatch,tmp_path,runner):
    _,_,blob,facts,_,_ = sample
    pdf = tmp_path/"drawing.pdf"
    pdf.write_bytes(blob)
    row = _input(facts)
    inputs = [row]
    if case == "duplicate":
        inputs.append(deepcopy(row))
    elif case == "unknown_last_view":
        other = deepcopy(row)
        other["input_id"] = "second"
        other["input_payload"]["object"].update(object_id="two",evidence_pages=[
            dict(page_number=1,source_view_ids=["unpublished"])])
        inputs.append(other)
    elif case == "foreign":
        row["input_payload"]["company_id"] = "other"
    else:
        monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME","production")
    invoke = MagicMock()
    with pytest.raises(ValueError):
        runner.build_report(pdf=pdf,registry=facts,inputs=inputs,company="company",run="run",
                               user="user",event_id="event",invoke=invoke)
    invoke.assert_not_called()


def test_immutable_storage_reloads_without_provider_and_rejects_damage(sample,monkeypatch,tmp_path):
    from use_cases.cycle_facts import storage
    client,_,blob,facts,provider,_ = sample
    from use_cases import estimation_overlay_runtime as overlays
    from use_cases.estimation_overlay_pdf import build_overlay_pdfs
    from ui.object_detail_view import overlay_controls_html
    from pathlib import Path
    published = {}
    def publish(directory, **kw):
        root = Path(directory.name)
        result = json.loads((root/"output/result.json").read_text())
        views = json.loads((root/"output/geometry/estimation-offline-all-islands-evidence.json").read_text())
        for oid,layer,pdf in build_overlay_pdfs((root/"source.pdf").read_bytes(),result,views["documents"]["document"]):
            published[kw["revision"],oid,layer] = pdf
        directory.cleanup()
    monkeypatch.setattr(overlays,"queue_overlay_pdfs",publish)
    events, requests = [], []
    artifact = tmp_path/"saved"
    mark = dict(view="v1",box=[10,20,980,980],contour="",points=[])
    raw = dict(product="cabinet", description="One wall case", views=[],
               stocks=[dict(key="body", material="plywood", base="", finish="",
                            specification="plywood 17 mm", origin="specified")],
               members=[dict(ref="A", parent="", kind="case", stock="body")])
    shape = dict(members=[dict(ref="A", parent="", kind="case", source="body", qty=1, form="rect", features=[]),
                          dict(ref="D", parent="A", kind="front", source="body", qty=1, form="rect", features=[])],
                 placements=[dict(ref="D", parent="A", source="body")], links=[], shared=[], spans=[dict(ref="A", axis=ax, mm=n, start="", end="", reading="")
                                             for ax,n in zip("whdt", [900,1200,400,17])],
                 appearances=[dict(ref="A", **mark)])
    def invoke(stage,body,validate):
        requests.append(stage)
        assert "OTHER_LABEL" not in str(body)
        if "front:" in stage:
            return validate(dict(observations=[dict(ref="D",parent="A",role="door",qty=1,
                                                   motion="hinged",features=[],**mark)]))
        return validate(shape if "geometry:" in stage else raw)
    monkeypatch.setattr(pc,"_request_provider",lambda *a,**kw:invoke)
    monkeypatch.setattr(pc,"_reports",lambda *a:events[-1:])
    monkeypatch.setattr(pc,"_source_event",lambda *a:dict(id="event"))
    monkeypatch.setattr(storage,"load_registry",lambda **kw:facts)
    monkeypatch.setattr(pc,"_upload_immutable_artifact",lambda **kw:artifact.write_bytes(kw["payload"]))
    monkeypatch.setattr(pc,"download_evidence_artifact",lambda **kw:artifact.read_bytes())
    monkeypatch.setattr(pc,"insert_agent_usage_event",lambda _,e:events.append(e))
    monkeypatch.setattr(pc,"insert_agent_usage_events",lambda *a:None)
    key = dict(client=client,estimate_id="estimate",company_id="company",run_id="run")
    args = dict(key,inputs=[_input(facts)],file_name="drawing.pdf",file_bytes=blob,
                ocr_package={},labor92_user="user",prepare_sheet_layout=lambda report:{"groups":[],"issues":[]})
    report = pc.run_parts_check_for_estimate(**args)
    assert report["estimation_version"] == "labor14" and report["enforce_material_constraints"]
    assert report["estimate_id"] == "estimate" and report["input_ids"] == ["revision"]
    assert "local_replay" not in report and report["overlay_revision"]
    assert events[0]["prompt_version"] == "labor14"
    client.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value.data = [{"estimate_id":"estimate"}]
    restored = json.loads(pc.load_parts_check(**key)["payload"])
    assert restored == json.loads(json.dumps(report))
    item = restored["objects"]["one"]
    assert item["physical_inventory"]["understanding"] == raw and "labor10_resolution" not in item
    assert item["physical_inventory"]["interpretation"] == shape
    assert len(item["element_links"]["A"]["part_ids"]) == 4
    controls = overlay_controls_html(restored["overlay_revision"],"one")
    for layer in ("front","block"):
        assert f'data-overlay-layer="{layer}"' in controls
        assert published[restored["overlay_revision"],"one",layer].startswith(b"%PDF")
    assert pc.run_parts_check_for_estimate(**args) == restored
    with pc._running_report(("company","run","estimate")):
        with pytest.raises(RuntimeError,match="already being calculated"):
            pc.run_parts_check_for_estimate(**args)
    with pytest.raises(ValueError,match="another calculation version"):
        pc.run_parts_check_for_estimate(**dict(args,labor92_user=None))
    assert json.loads(pc.load_parts_check(**key)["payload"]) == restored
    assert requests==["labor14_understanding:one","labor14_front:one","labor14_geometry:one"] and len(events)==1
    artifact.write_bytes(b"{}")
    with pytest.raises(ValueError,match="changed"):
        pc.load_parts_check(**key)
    provider.messages.create.assert_not_called()


def test_legacy_111_inventory_is_read_without_migrating_or_rerunning(sample,monkeypatch,tmp_path):
    from hashlib import sha256

    client,_,blob,registry,provider,_ = sample
    pdf = tmp_path/"source.pdf"
    pdf.write_bytes(blob)
    raw = json.loads(provider.messages.create.return_value.content[0].text)
    requests = []
    def archived(stage,body,validate):
        requests.append(stage)
        assert "OTHER_LABEL" not in str(body)
        if "front:" in stage:
            return validate({"observations":[]})
        return validate({"corrections":[]}) if "review" in stage else validate(raw)
    rows = [_input(registry)]
    report = runtime92.build_report(pdf=pdf,registry=registry,inputs=rows,company="company",
                                    run="run",user="user",event_id="event",invoke=archived)
    assert report["estimation_version"]=="labor11.1" and report["enforce_material_constraints"]
    audit = report["objects"]["one"]["labor10_resolution"]
    assert audit["phase"]=="final" and audit["preliminary"]!=audit["final"]
    assert sorted(requests)==["labor93_understanding:one","labor95_front:one"]
    report["estimate_id"] = "estimate"
    data = json.dumps(report).encode()
    usage = dict(input_ids=["revision"],source_pdf_sha256=sha256(blob).hexdigest(),
                 report_sha256=sha256(data).hexdigest())
    monkeypatch.setattr(pc,"_reports",lambda *a:[dict(status="succeeded",raw_usage=usage,prompt_version="labor11.1")])
    monkeypatch.setattr(pc,"download_evidence_artifact",lambda **kw:data)
    monkeypatch.setattr(pc,"_request_provider",lambda *a,**kw:pytest.fail("Paid call on reopen"))
    saved = pc.run_parts_check_for_estimate(client=client,company_id="company",run_id="run",
                estimate_id="estimate",inputs=rows,file_name="source.pdf",file_bytes=blob,
                ocr_package={},labor92_user="user")
    assert saved==json.loads(data)
    provider.messages.create.assert_not_called()


def test_stale_preview_access_cannot_create_shell(sample,monkeypatch):
    monkeypatch.setenv("RAILWAY_GIT_BRANCH","main")
    write = MagicMock()
    monkeypatch.setattr(rt,"get_supabase_client",lambda:sample[0])
    monkeypatch.setattr(rt,"save_file_review_run_metadata",write)
    with pytest.raises(PermissionError):
        rt._persist_prepared_launch_and_run(company_id="company",estimate_id="e",run_id="run",file_name="x.pdf",
             file_bytes=sample[2],object_edits={},metadata_values={},edits_changed=False,
             ignored_object_ids=set(),create_shell=True,labor92=("user",("one",)))
    write.assert_not_called()


def test_unpriced_item_cannot_turn_into_zero_on_reopen():
    assert estimation._recalculate_object_estimate_totals(
        None,estimate_id="e",object_id="empty",plan_snapshot=dict(uncosted_items=["empty"])) is None

def test_document_plan_publishes_only_with_all_priced_receipts(monkeypatch):
    import pandas as pd
    from tests.test_labor91_geometry import _checked_example
    from use_cases.labor9.labor91 import document, parts_check, wardrobe

    g, resolved, bill, row = _checked_example(monkeypatch)
    item = parts_check.build(g, resolved, bill, row)
    report, rows = document.combine([(item, row)], object_order=list(item["objects"]), company_id="company")
    report.update(estimation_version=runtime92.VERSION, enforce_material_constraints=True, estimate_id="estimate")
    catalog = dict(company_id="company", families=["plywood", "hardware_hinge", "edge_banding"], catalogs={})
    baseline = wardrobe.price_batch(deepcopy(report), rows, catalog=catalog, settings=dict(
        production_monthly_hours=160, vat_percent=18), monthly={}, machinery={}, hourly_rate=100)
    monkeypatch.setattr(rt, "build_estimation_material_context", lambda *a, **kw: catalog)
    monkeypatch.setattr(rt, "fetch_rfq_estimate_material_norm_overrides", lambda *a: pd.DataFrame())
    monkeypatch.setattr(rt, "fetch_rfq_estimate_material_purchase_overrides", lambda *a: pd.DataFrame())
    monkeypatch.setattr(rt, "_publish_material_demand_lines", lambda *a, **kw: None)
    monkeypatch.setattr(rt, "persist_material_assumption_fallbacks", lambda **kw: 0)
    save = MagicMock()
    monkeypatch.setattr(rt, "upsert_rfq_estimate_material_plan", save)
    args = dict(client=None, estimate_id="estimate", company_id="company", parts_report=report, input_rows=rows)
    calculation = rt._calculate_material_plan(**args, review_order=())
    report["sheet_layout"] = rt.build_sheet_layout(report, calculation["material_plan"])
    monkeypatch.setattr(estimation, "apply_material_plan_allocations", lambda *a, **kw: {})
    with pytest.raises(ValueError, match="every priced item"):
        rt._build_and_persist_material_plan(**args, calculation=calculation)
    save.assert_not_called()
    monkeypatch.setattr(estimation, "apply_material_plan_allocations",
                        lambda *a, saved_summaries, **kw: saved_summaries.update(baseline["summaries"]))
    rt._build_and_persist_material_plan(**args, calculation=calculation)
    save.assert_called_once()
    restored = json.loads(json.dumps(save.call_args.kwargs["plan_payload"], allow_nan=False))
    assert restored["calculation_version"] == runtime92.VERSION
    assert restored["object_material_costs"] == baseline["plan"]["object_material_costs"]
    assert restored["labor92_check"]["complete"] and not restored["uncosted_items"]
    assert restored["labor92_check"]["partial"] and restored["status"] == "needs_review"
