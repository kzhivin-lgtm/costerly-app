from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
import pytest
from ui import workflow_links, public_entry


def test_workflow_token_links_use_the_public_shell(monkeypatch):
    monkeypatch.setenv("COSTERLY_PUBLIC_URL", "https://app.costerly.ai/")
    assert workflow_links.public_workflow_url("object_detail", route_token="objectDetail1234") == "https://app.costerly.ai/o/objectDetail1234"
    assert workflow_links.public_workflow_url("objects", route_token="estimate1234") == "https://app.costerly.ai/e/estimate1234"


def test_legacy_workflow_url_retains_ids_and_encodes_untrusted_values(monkeypatch):
    monkeypatch.setenv("COSTERLY_PUBLIC_URL", "https://example.invalid/")
    url=workflow_links.public_workflow_url("object_detail", run_id="run", estimate_id="estimate", object_id='<x>&שלום')
    assert '<' not in url and 'שלום' not in url
    assert parse_qs(urlsplit(url).query)['object_id']==['<x>&שלום']


def test_legacy_core_entry_does_not_forward_mutating_commands(monkeypatch):
    monkeypatch.setenv("COSTERLY_PUBLIC_URL", "https://app.costerly.ai/")
    url=workflow_links.public_entry_url("https://core.costerly.ai/?screen=object_detail&route_token=objectDetail1234&od_approve_after=1&od_snapshot=[]&obs_trace=old")
    assert url=="https://app.costerly.ai/o/objectDetail1234"


@pytest.mark.parametrize('flow,path',[('recovery','recover'),('confirmation','confirm')])
def test_public_entry_preserves_auth_destinations_without_exposing_fragment(monkeypatch,flow,path):
    monkeypatch.setenv("COSTERLY_PUBLIC_URL", "https://app.costerly.ai/")
    assert workflow_links.public_entry_url('https://core.costerly.ai/?auth_flow='+flow+'#sensitive-fragment')=='https://app.costerly.ai/'+path


@pytest.mark.parametrize('configured',['http://example.invalid','https://127.0.0.1/','javascript:alert(1)'])
def test_public_destination_keeps_existing_https_validation(monkeypatch,configured):
    monkeypatch.setenv("COSTERLY_PUBLIC_URL",configured)
    with pytest.raises(ValueError):workflow_links.public_workflow_url('upload')


def test_old_core_entry_returns_before_normal_app_work(monkeypatch):
    rendered=[]
    monkeypatch.setenv("COSTERLY_PUBLIC_URL", "https://app.costerly.ai/")
    monkeypatch.setattr(public_entry.st,'context',SimpleNamespace(url='https://core.costerly.ai/?screen=projects',is_embedded=False))
    monkeypatch.setattr(public_entry.st,'query_params',SimpleNamespace(to_dict=lambda:{'screen':'projects'}))
    monkeypatch.setattr(public_entry.st,'markdown',lambda value,**kw:rendered.append(value))
    monkeypatch.setattr(public_entry.components,'html',lambda value,**kw:rendered.append(value))
    assert public_entry.redirect_core_entry() is True
    assert 'app.costerly.ai' in rendered[-1] and 'location.replace' in rendered[-1]
    assert 'screen=projects' in rendered[-1]


def test_embedded_session_and_local_tools_keep_their_existing_entry(monkeypatch):
    monkeypatch.setattr(public_entry.components,'html',lambda *a,**kw:pytest.fail('Embedded session must not redirect'))
    monkeypatch.setattr(public_entry.st,'context',SimpleNamespace(url='https://core.costerly.ai/',is_embedded=True))
    assert public_entry.redirect_core_entry() is False
    monkeypatch.setattr(public_entry.st,'context',SimpleNamespace(url='http://127.0.0.1:8789/',is_embedded=False))
    assert public_entry.redirect_core_entry() is False
