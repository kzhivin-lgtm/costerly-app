from concurrent.futures import Future
from types import SimpleNamespace

import pytest
import streamlit as st

from screens import company_profile
from state.company_auth import clear_auth_session


@pytest.fixture(autouse=True)
def clear_profile_session():
    st.session_state.clear()
    yield
    clear_auth_session()


def access(role="owner", company="company-a"):
    return SimpleNamespace(company_id=company, user_id="user-1", role=role)


def test_pricing_reopen_reads_saved_minimums_instead_of_default_zero(monkeypatch):
    class Query:
        def __init__(self, data): self.data=data
        def select(self, fields): self.fields=fields.split(','); return self
        def eq(self,*_): return self
        def limit(self,*_): return self
        def execute(self): return SimpleNamespace(data=[{k:v for k,v in self.data.items() if k in self.fields}])
    saved={'company_id':'minimum-test','delivery_minimum':600,'installation_minimum':0,'sale_price_markup_percent':80}
    client=SimpleNamespace(table=lambda name: Query(saved if name=='overhead_settings' else {}))
    monkeypatch.setattr(company_profile,'get_supabase_client',lambda:client)
    monkeypatch.setattr('db.repositories.fetch_company_management_payroll',lambda *_:0)
    company_profile._load_company_metrics_by_id.clear()
    settings,_=company_profile._load_company_metrics_by_id('minimum-test')
    assert settings['delivery_minimum']==600
    assert settings['installation_minimum']==0
    assert settings['sale_price_markup_percent']==80
    company_profile._load_company_metrics_by_id.clear()


@pytest.mark.parametrize("role, expected", [("owner", 4), ("member", 3)])
def test_preload_queues_once_without_running_readers_on_the_ui_thread(monkeypatch, role, expected):
    submitted = []

    def submit(loader):
        future = Future()
        submitted.append((loader, future))
        return future

    monkeypatch.setattr(company_profile, "_PROFILE_READ_EXECUTOR", SimpleNamespace(submit=submit))
    monkeypatch.setattr(company_profile, "_price_lists_projection_state", lambda _: {"futures": {}})
    owner = access(role)

    company_profile._start_post_overhead_warmup(owner)
    company_profile._start_post_overhead_warmup(owner)

    assert len(submitted) == expected
    assert all(not future.done() for _, future in submitted)
    state = company_profile._profile_preload_state(owner)
    assert ("employees" in state["entries"]) is (role == "owner")


def test_invalidating_a_running_read_prevents_old_values_after_save():
    owner = access()
    old = Future()
    old.set_running_or_notify_cancel()
    company_profile._profile_preload_state(owner)["entries"]["company"] = {
        "future": old, "started_at": company_profile.time.monotonic(),
    }

    company_profile._invalidate_profile_read(owner, "company")
    assert company_profile._profile_prepared_read(
        owner, "company", lambda: {"company_name": "Saved"},
    ) == {"company_name": "Saved"}
    old.set_result({"company_name": "Before save"})

    assert company_profile._profile_prepared_read(
        owner, "company", lambda: pytest.fail("The saved snapshot must be reused"),
    ) == {"company_name": "Saved"}


@pytest.mark.parametrize("next_access", [access("member"), access(company="company-b")])
def test_identity_change_discards_prepared_reads(next_access):
    pending = Future()
    company_profile._profile_preload_state(access())["entries"]["company"] = {
        "future": pending, "started_at": company_profile.time.monotonic(),
    }

    assert company_profile._profile_preload_state(next_access)["entries"] == {}
    assert pending.cancelled()


def test_prepared_data_is_copied_and_expires(monkeypatch):
    owner = access()
    clock = [100]
    monkeypatch.setattr(company_profile.time, "monotonic", lambda: clock[0])
    value = company_profile._profile_prepared_read(owner, "company", lambda: {"name": "Original"})
    value["name"] = "UI edit"
    assert company_profile._profile_prepared_read(owner, "company", lambda: None) == {"name": "Original"}

    clock[0] += company_profile._PROFILE_READ_TTL_SECONDS + 1
    assert company_profile._profile_prepared_read(owner, "company", lambda: {"name": "Refreshed"}) == {
        "name": "Refreshed",
    }


def test_sign_out_cancels_queued_reads():
    pending = Future()
    company_profile._profile_preload_state(access())["entries"]["members"] = {
        "future": pending, "started_at": company_profile.time.monotonic(),
    }

    clear_auth_session()

    assert pending.cancelled()
    assert st.session_state.get("company_profile_preload") is None


@pytest.mark.parametrize('field,url', [
    ('google_maps_url','https://maps.app.goo.gl/CompanyPlace'),
    ('google_maps_url','https://www.google.com/maps/search/?api=1&query=Tel+Aviv'),
    ('google_maps_url','https://maps.google.com/?q=32.08,34.78'),
    ('waze_url','https://waze.com/ul?ll=32.08,34.78&navigate=yes'),
])
def test_v512_map_contacts_preserve_location_and_validate_both_services(field,url):
    from use_cases.company_contact_links import contact_link
    normalized=company_profile.normalize_company_contact_values({field:url})[field]
    assert contact_link(field,normalized)==contact_link(field,url)
    assert not company_profile.company_contact_validation_errors({field:url})
    for invalid in ['https://evil.invalid/ul','javascript:alert(1)','https://waze.com.evil.invalid/ul',
                    'https://user@waze.com/ul','https://www.google.com/search?q=test']:
        assert field in company_profile.company_contact_validation_errors({field:invalid})
