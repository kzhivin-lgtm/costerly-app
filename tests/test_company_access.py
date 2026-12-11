from __future__ import annotations

import base64
from concurrent.futures import Future
from contextlib import contextmanager
import inspect
import json
from pathlib import Path
import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest
from postgrest.exceptions import APIError
from streamlit.testing.v1 import AppTest

from db.company_access import assert_company_owner, assert_estimate_owned, assert_run_owned
from state import company_auth
from screens import company_profile
from ui import company_metrics_view
from use_cases import machinery, overhead_engine
from use_cases.invite_links import (
    DEFAULT_PUBLIC_APP_URL,
    create_one_company_link,
    invite_token_hash,
    invite_url,
    new_invite_token,
    public_app_url,
)
from use_cases.email_addresses import EMAIL_ADDRESS_FORMAT_ERROR, is_valid_email_address
from use_cases.rfq_processing import assign_server_run_id


@pytest.fixture(autouse=True)
def _keep_company_access_regressions_on_the_rollback_path(monkeypatch):
    """3.11.1 active-flow scenarios live in test_legal_consent.py."""
    company_profile._clear_price_lists_snapshot()
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: False)
    yield
    company_profile._clear_price_lists_snapshot()


class _Query:
    def __init__(self, rows):
        self.rows = rows

    def select(self, *_args):
        return self

    def eq(self, *_args):
        return self

    def limit(self, *_args):
        return self

    def execute(self):
        return type("Response", (), {"data": self.rows})()


class _Client:
    def __init__(self, rows):
        self.rows = rows
        self.table_name = None

    def table(self, name):
        self.table_name = name
        return _Query(self.rows)


@pytest.mark.parametrize("guard,table", [
    (assert_run_owned, "rfq_runs"),
    (assert_estimate_owned, "rfq_estimates"),
])
def test_company_record_guard_accepts_only_own_company(guard, table):
    client = _Client([{"company_id": "company-a"}])
    guard(client, "record-1", "company-a")
    assert client.table_name == table
    with pytest.raises(PermissionError):
        guard(client, "record-1", "company-b")
    with pytest.raises(PermissionError):
        guard(_Client([]), "missing", "company-a")


def test_company_auth_is_opt_in_until_database_switch(monkeypatch):
    monkeypatch.setattr(company_auth, "get_optional_secret", lambda name, default=None: default)
    assert company_auth.company_auth_enabled() is False
    monkeypatch.setattr(company_auth, "get_optional_secret", lambda name, default=None: "true")
    assert company_auth.company_auth_enabled() is True


def test_browser_session_restores_and_persists_tab_tokens(monkeypatch):
    st = company_auth.st
    st.session_state.clear()
    st.session_state._browser_auth_read_request = "read-1"
    monkeypatch.setattr(
        company_auth,
        "browser_session_exchange",
        lambda **_kwargs: {
            "status": "ready",
            "requestId": "read-1",
            "session": {
                "access_token": "access-1",
                "refresh_token": "refresh-1",
                "expires_at": 123,
            },
        },
    )
    promoted = []
    monkeypatch.setattr(company_auth, "write_fast_resume_cookie", promoted.append)
    monkeypatch.setattr(company_auth, "seal_resume_session", lambda **_kwargs: "sealed")

    assert company_auth.sync_browser_auth_session() is True
    assert st.session_state.auth_access_token == "access-1"
    assert st.session_state.auth_refresh_token == "refresh-1"
    assert st.session_state.auth_expires_at == 123
    assert st.session_state._browser_auth_initialized is True
    assert st.session_state._browser_auth_sync_outcome == "browser_session_restored"
    assert st.session_state._fast_resume_outcome == "promoted_from_browser"
    assert promoted == ["sealed"]

    class Session:
        access_token = "access-2"
        refresh_token = "refresh-2"
        expires_at = 456

    company_auth._store_auth_session(Session())
    pending = st.session_state._browser_auth_pending
    assert pending["action"] == "store"
    assert pending["session"] == {
        "access_token": "access-2",
        "refresh_token": "refresh-2",
        "expires_at": 456,
    }


def test_browser_session_does_not_render_component_after_bootstrap(monkeypatch):
    st = company_auth.st
    st.session_state.clear()
    st.session_state._browser_auth_initialized = True

    def unexpected_exchange(**_kwargs):
        raise AssertionError("Initialized sessions must not render the browser component")

    monkeypatch.setattr(company_auth, "browser_session_exchange", unexpected_exchange)

    assert company_auth.sync_browser_auth_session() is True


@pytest.mark.parametrize("action", ["store", "clear"])
def test_browser_session_write_commands_do_not_wait_for_callback(monkeypatch, action):
    st = company_auth.st
    st.session_state.clear()
    st.session_state._browser_auth_pending = {
        "action": action,
        "request_id": f"{action}-1",
        "session": {"access_token": "a", "refresh_token": "r"}
        if action == "store"
        else None,
    }
    calls = []
    monkeypatch.setattr(
        company_auth,
        "browser_session_exchange",
        lambda **kwargs: calls.append(kwargs),
    )

    assert company_auth.sync_browser_auth_session() is True
    assert calls[0]["action"] == action
    assert "_browser_auth_pending" not in st.session_state
    assert st.session_state._browser_auth_initialized is True


def test_browser_session_uses_session_storage_and_hidden_sidebar_transport():
    root = Path(__file__).parents[1]
    component_html = (root / "ui/browser_session_component/index.html").read_text()

    assert "window.sessionStorage" in component_html
    assert "window.localStorage" not in component_html
    assert 'if (args.action === "read")' in component_html
    assert "__Host-costerly-resume-v1" in component_html
    assert "SameSite=None; Partitioned" in component_html
    assert "Max-Age=0" in component_html


def test_fast_resume_skips_browser_component(monkeypatch):
    st = company_auth.st
    st.session_state.clear()
    monkeypatch.setattr(
        company_auth,
        "restore_resume_session",
        lambda _cookies: (
            "restored",
            {
                "access_token": "access-fast",
                "refresh_token": "refresh-fast",
                "expires_at": 789,
            },
        ),
    )
    monkeypatch.setattr(
        company_auth,
        "browser_session_exchange",
        lambda **_kwargs: (_ for _ in ()).throw(
            AssertionError("Fast Resume must skip the browser component")
        ),
    )

    assert company_auth.sync_browser_auth_session() is True
    assert st.session_state.auth_access_token == "access-fast"
    assert st.session_state.auth_refresh_token == "refresh-fast"
    assert st.session_state._browser_auth_initialized is True
    assert st.session_state._browser_auth_sync_outcome == "fast_resume_restored"
    assert st.session_state._fast_resume_outcome == "restored"


def test_rejected_cookie_recovers_newer_tab_session_without_discarding_work(monkeypatch):
    st = company_auth.st
    st.session_state.clear()
    st.session_state.update({
        "auth_access_token": "stale-access", "auth_refresh_token": "used-refresh",
        "auth_expires_at": 0, "_browser_auth_initialized": True,
        "_browser_auth_sync_outcome": "fast_resume_restored",
        "screen": "object_detail", "unsaved_draft": {"hours": 42},
    })
    attempts = []
    def reject(token):
        attempts.append(token)
        raise company_auth.AuthApiError("synthetic used cookie", 400, "refresh_token_already_used")
    monkeypatch.setattr(company_auth, "_auth_client", lambda: SimpleNamespace(auth=SimpleNamespace(refresh_session=reject)))
    class RetryBootstrap(BaseException):
        pass
    monkeypatch.setattr(st, "rerun", lambda: (_ for _ in ()).throw(RetryBootstrap()))
    with pytest.raises(RetryBootstrap):
        company_auth.current_company_access()
    assert st.session_state.screen == "object_detail"
    assert st.session_state.unsaved_draft == {"hours": 42}
    assert "_browser_auth_pending" not in st.session_state
    monkeypatch.setattr(company_auth, "restore_resume_session", lambda _cookies: (_ for _ in ()).throw(AssertionError("Rejected cookie must not be retried")))
    st.session_state._browser_auth_read_request = "tab-recovery"
    monkeypatch.setattr(company_auth, "browser_session_exchange", lambda **_kwargs: {
        "requestId": "tab-recovery", "session": {
            "access_token": "new-access", "refresh_token": "new-refresh",
            "expires_at": int(time.time()) + 3600,
        },
    })
    monkeypatch.setattr(company_auth, "seal_resume_session", lambda **_kwargs: None)
    assert company_auth.sync_browser_auth_session()
    access = company_auth.CompanyAccess("user", "fixture@example.invalid", "company", "owner", "new-access")
    monkeypatch.setattr(company_auth, "_company_access_via_rls", lambda token, **_kwargs: access if token == "new-access" else None)
    assert company_auth.current_company_access() == access
    assert attempts == ["used-refresh"]


def test_rejected_browser_recovery_still_logs_out_without_retry_loop(monkeypatch):
    st = company_auth.st
    st.session_state.clear()
    st.session_state.update({
        "auth_access_token": "rejected-access", "auth_refresh_token": "rejected-refresh",
        "auth_expires_at": 0, "_browser_auth_cookie_retry": True,
        "_browser_auth_sync_outcome": "browser_session_restored",
    })
    def reject(_token):
        raise company_auth.AuthApiError("synthetic revoked session", 400, "refresh_token_already_used")
    monkeypatch.setattr(company_auth, "_auth_client", lambda: SimpleNamespace(auth=SimpleNamespace(refresh_session=reject)))
    monkeypatch.setattr(st, "rerun", lambda: (_ for _ in ()).throw(AssertionError("No repeated recovery")))
    assert company_auth.current_company_access() is None
    assert st.session_state._browser_auth_pending["action"] == "clear"
    assert "auth_access_token" not in st.session_state


def test_browser_session_component_executes_inside_sidebar(monkeypatch):
    from ui import browser_session

    class Sidebar:
        active = False

        def __enter__(self):
            self.active = True

        def __exit__(self, *_args):
            self.active = False

    sidebar = Sidebar()

    def component(**_kwargs):
        assert sidebar.active is True
        return '{"status":"ready","requestId":"read-1","session":null}'

    monkeypatch.setattr(browser_session.st, "sidebar", sidebar)
    monkeypatch.setattr(browser_session, "_SESSION_COMPONENT", component)

    result = browser_session.browser_session_exchange(
        action="read", request_id="read-1"
    )
    assert result == {
        "status": "ready",
        "requestId": "read-1",
        "session": None,
    }


def _render_login_test():
    from state import company_auth

    company_auth.render_login_or_signup(None)


def _render_join_registration_test():
    from state import company_auth
    from use_cases.invite_links import new_invite_token

    company_auth.render_login_or_signup(
        company_auth.InvitationContext("join", new_invite_token())
    )


def _render_password_reset_test():
    from state import company_auth

    company_auth.render_password_reset()


def test_sign_in_submit_uses_native_pre_render_callback(monkeypatch):
    calls = []
    monkeypatch.setattr(
        company_auth,
        "sign_in",
        lambda email, password: calls.append((email, password)),
    )
    monkeypatch.setattr(
        company_auth,
        "current_company_access",
        lambda: SimpleNamespace(company_id="company-1"),
    )

    app = AppTest.from_function(_render_login_test).run()
    app.text_input(key="login_email").set_value("owner@example.com")
    app.text_input(key="login_password").set_value("Password123")
    next(button for button in app.button if button.label == "Sign in").click().run()

    assert calls == [("owner@example.com", "Password123")]
    assert not app.exception


def test_sign_in_rejects_valid_credentials_without_company_access(monkeypatch):
    signed_out = []
    monkeypatch.setattr(company_auth, "sign_in", lambda *_args: None)
    monkeypatch.setattr(
        company_auth,
        "current_company_access",
        lambda: SimpleNamespace(company_id=None),
    )
    monkeypatch.setattr(company_auth, "sign_out", lambda: signed_out.append(True))

    app = AppTest.from_function(_render_login_test).run()
    app.text_input(key="login_email").set_value("removed@example.com")
    app.text_input(key="login_password").set_value("Correct123")
    next(button for button in app.button if button.label == "Sign in").click().run()

    markup = "".join(item.value for item in app.markdown)
    assert signed_out == [True]
    assert "Check your email and password" in markup
    assert 'data-auth-field="email"' in markup
    assert 'data-auth-field="password"' in markup
    assert not app.exception


def test_sign_in_callback_returns_failure_to_login_form(monkeypatch):
    monkeypatch.setattr(
        company_auth,
        "sign_in",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("unavailable")),
    )

    app = AppTest.from_function(_render_login_test).run()
    app.text_input(key="login_email").set_value("owner@example.com")
    app.text_input(key="login_password").set_value("wrong")
    next(button for button in app.button if button.label == "Sign in").click().run()

    assert [error.value for error in app.error] == []
    assert "Check your email and password" in "".join(
        item.value for item in app.markdown
    )
    assert not app.exception


def test_forgot_password_uses_neutral_response_and_existing_auth_layout(monkeypatch):
    requested = []
    monkeypatch.setattr(
        company_auth,
        "request_password_recovery",
        lambda email: requested.append(email),
    )
    app = AppTest.from_function(_render_login_test).run()
    assert [field.label for field in app.text_input] == ["Email", "Password"]
    assert [button.label for button in app.button] == [
        "Forgot password?", "Sign in",
    ]
    app.text_input(key="login_email").set_value("owner@example.com")
    next(button for button in app.button if button.label == "Forgot password?").click().run()
    assert requested == ["owner@example.com"]
    markup = "".join(item.value for item in app.markdown)
    assert 'class="auth-recovery-sent"' in markup
    assert not any(button.label == "Forgot password?" for button in app.button)
    assert not any(button.label == "Reset link sent" for button in app.button)
    assert "If an account exists for this email, we sent a password reset link" in markup
    assert "auth-form-feedback-notice" in markup
    assert "auth-form-feedback-notice auth-form-feedback-dismissible" not in markup
    assert any("Sign in" in item.value for item in app.markdown)
    assert not app.exception


def test_sign_in_with_empty_fields_shows_email_format_message(monkeypatch):
    monkeypatch.setattr(
        company_auth,
        "sign_in",
        lambda *_args: (_ for _ in ()).throw(ValueError("missing credentials")),
    )
    app = AppTest.from_function(_render_login_test).run()
    next(button for button in app.button if button.label == "Sign in").click().run()

    markup = "".join(item.value for item in app.markdown)
    assert EMAIL_ADDRESS_FORMAT_ERROR in markup
    assert "Check your email and password" not in markup
    assert "data-auth-feedback-id=" in markup
    assert 'data-auth-field="email"' in markup
    assert 'data-auth-field="password"' in markup
    assert not app.exception


def test_sign_in_with_password_only_marks_only_the_missing_email(monkeypatch):
    calls = []
    monkeypatch.setattr(
        company_auth,
        "sign_in",
        lambda *_args: calls.append("called"),
    )
    app = AppTest.from_function(_render_login_test).run()
    app.text_input(key="login_password").set_value("anything")
    next(button for button in app.button if button.label == "Sign in").click().run()

    markup = "".join(item.value for item in app.markdown)
    assert calls == []
    assert EMAIL_ADDRESS_FORMAT_ERROR in markup
    assert "Check your email and password" not in markup
    assert 'data-auth-field="email"' in markup
    assert 'data-auth-field="password"' not in markup
    assert not app.exception


def test_successful_recovery_request_clears_stale_login_field_errors(monkeypatch):
    requested = []
    monkeypatch.setattr(
        company_auth,
        "sign_in",
        lambda *_args: (_ for _ in ()).throw(ValueError("wrong credentials")),
    )
    monkeypatch.setattr(
        company_auth,
        "request_password_recovery",
        lambda email: requested.append(email),
    )
    app = AppTest.from_function(_render_login_test).run()
    app.text_input(key="login_email").set_value("owner@example.com")
    app.text_input(key="login_password").set_value("anything")
    next(button for button in app.button if button.label == "Sign in").click().run()
    next(button for button in app.button if button.label == "Forgot password?").click().run()

    markup = "".join(item.value for item in app.markdown)
    assert requested == ["owner@example.com"]
    assert '<span class="auth-field-error-marker"' not in markup
    assert "If an account exists for this email, we sent a password reset link" in markup
    assert not app.exception


def test_reset_password_reuses_auth_form_and_displays_recovery_email():
    app = AppTest.from_function(_render_password_reset_test)
    app.session_state.auth_recovery_mode = True
    app.session_state.auth_recovery_email = "owner@example.com"
    app.run()
    assert [field.label for field in app.text_input] == [
        "Email", "New password", "Confirm password",
    ]
    assert app.text_input(key="recovery_email").value == "owner@example.com"
    assert app.text_input(key="recovery_email").disabled is True
    assert any(button.label == "Reset password" for button in app.button)
    assert not app.exception


def test_reset_password_mismatch_shows_text_feedback():
    app = AppTest.from_function(_render_password_reset_test)
    app.session_state.auth_recovery_mode = True
    app.session_state.auth_recovery_email = "owner@example.com"
    app.run()
    app.text_input(key="recovery_password").set_value("Strong123")
    app.text_input(key="recovery_password_confirm").set_value("Different123")
    next(button for button in app.button if button.label == "Reset password").click().run()

    markup = "".join(item.value for item in app.markdown)
    assert "Passwords do not match" in markup
    assert "auth-form-feedback-dismissible" in markup
    assert not app.exception


def test_reset_password_reports_policy_before_mismatch_and_hides_policy_caption():
    app = AppTest.from_function(_render_password_reset_test)
    app.session_state.auth_recovery_mode = True
    app.session_state.auth_recovery_email = "owner@example.com"
    app.run()
    app.text_input(key="recovery_password").set_value("lowercase")
    app.text_input(key="recovery_password_confirm").set_value("different")
    next(button for button in app.button if button.label == "Reset password").click().run()

    markup = "".join(item.value for item in app.markdown)
    assert "Password needs at least 8 characters" in markup
    assert "Passwords do not match" not in markup
    assert not app.caption
    assert not app.exception


def test_auth_loading_restores_only_the_trigger_button():
    interactions = Path("styles/auth.py").read_text()
    assert "button[data-costerly-original-label]" in interactions
    assert "button.dataset.costerlyOriginalLabel || 'Create Company Account'" not in interactions
    assert ".auth-recovery-sent" in interactions
    assert "form?.querySelectorAll('.auth-form-feedback-dismissible')" in interactions
    assert ".auth-recovery-sent, .auth-form-feedback" in interactions
    assert "costerlyDismissedFeedbackId" in interactions
    assert "container.style.removeProperty('display')" in interactions
    assert "button.dataset.costerlyOriginalLabel === 'Forgot password?'" in interactions
    assert "Reset link sent" not in interactions
    assert "auth-form-feedback-notice').forEach" not in interactions


def test_forgot_password_requires_email_without_leaving_sign_in(monkeypatch):
    monkeypatch.setattr(
        company_auth,
        "request_password_recovery",
        lambda _email: (_ for _ in ()).throw(
            AssertionError("Invalid email must not call the provider")
        ),
    )
    app = AppTest.from_function(_render_login_test).run()
    next(button for button in app.button if button.label == "Forgot password?").click().run()
    assert [field.label for field in app.text_input] == ["Email", "Password"]
    assert any("Sign in" in item.value for item in app.markdown)
    assert 'data-auth-field="email"' in "".join(
        item.value for item in app.markdown
    )
    assert EMAIL_ADDRESS_FORMAT_ERROR in "".join(
        item.value for item in app.markdown
    )
    assert 'class="auth-form-feedback auth-form-feedback-error auth-form-feedback-dismissible"' in "".join(
        item.value for item in app.markdown
    )
    assert [error.value for error in app.error] == []
    assert not app.exception

    source = Path("state/company_auth.py").read_text()
    styles = Path("styles/auth.py").read_text()
    assert "[0.7, 0.3]" in source
    assert "gap=None" in source
    assert "column-gap: 12px !important" in styles
    assert ".auth-password-row-marker" in styles
    assert ".auth-form-feedback" in styles
    assert "flex: 1 1 auto !important" in styles
    assert "Enter your email to reset your password." not in source


def test_enter_in_login_password_targets_sign_in_not_password_recovery():
    interactions = Path("styles/auth.py").read_text()
    auth_state = Path("state/company_auth.py").read_text()
    assert "function bindSignInEnter()" in interactions
    assert "formHasAction(node, 'Sign in')" in interactions
    assert "submit.click();" in interactions
    assert 'st.form("company_login", enter_to_submit=False)' in auth_state


def test_recovery_request_uses_exact_public_callback(monkeypatch):
    calls = []

    class Auth:
        def reset_password_for_email(self, email, options):
            calls.append((email, options))

    class Client:
        auth = Auth()

    monkeypatch.setattr(company_auth, "_auth_client", lambda: Client())
    monkeypatch.setattr(
        company_auth,
        "get_optional_secret",
        lambda name, default=None: "https://app.costerly.ai/"
        if name == "COSTERLY_PUBLIC_URL"
        else default,
    )
    company_auth.st.session_state.clear()
    company_auth.request_password_recovery(" owner@example.com ")
    assert calls == [(
        "owner@example.com",
        {"redirect_to": "https://app.costerly.ai/recover"},
    )]
    assert company_auth.st.session_state._runtime_completed_action["status"] == "ok"


def test_recovery_bootstrap_bypasses_fast_resume_and_marks_recovery(monkeypatch):
    st = company_auth.st
    st.session_state.clear()
    monkeypatch.setattr(
        company_auth,
        "restore_resume_session",
        lambda _cookies: (_ for _ in ()).throw(
            AssertionError("Recovery must not restore the previous signed-in user")
        ),
    )
    monkeypatch.setattr(
        company_auth,
        "browser_session_exchange",
        lambda **kwargs: {
            "status": "ready",
            "requestId": kwargs["request_id"],
            "session": {
                "access_token": "recovery-access",
                "refresh_token": "recovery-refresh",
                "expires_at": 123,
            },
            "recovery": True,
        },
    )
    assert company_auth.sync_browser_auth_session(recovery_requested=True) is True
    assert st.session_state.auth_access_token == "recovery-access"
    assert st.session_state.auth_recovery_mode is True
    assert st.session_state.auth_recovery_email == ""
    assert st.session_state._fast_resume_outcome == "recovery_session"


def test_confirmation_rerun_reuses_restored_memory_without_overwriting_success(
    monkeypatch,
):
    st = company_auth.st
    st.session_state.clear()
    st.session_state.auth_access_token = "confirmed-access"
    st.session_state.auth_refresh_token = "confirmed-refresh"
    st.session_state.auth_confirmation_complete = True
    monkeypatch.setattr(
        company_auth,
        "browser_session_exchange",
        lambda **_kwargs: (_ for _ in ()).throw(
            AssertionError("A consumed confirmation fragment must not be read again")
        ),
    )

    assert company_auth.sync_browser_auth_session(confirmation_requested=True) is True
    assert st.session_state._browser_auth_sync_outcome == "confirmation_already_restored"


def test_recovered_password_uses_verified_session_and_registration_policy(monkeypatch):
    calls = []

    class Auth:
        def set_session(self, access_token, refresh_token):
            calls.append(("session", access_token, refresh_token))

        def update_user(self, values):
            calls.append(("update", values))

    class Client:
        auth = Auth()

    monkeypatch.setattr(company_auth, "_auth_client", lambda: Client())
    company_auth.st.session_state.clear()
    company_auth.st.session_state.auth_recovery_mode = True
    company_auth.st.session_state.auth_access_token = "access"
    company_auth.st.session_state.auth_refresh_token = "refresh"
    with pytest.raises(ValueError, match="uppercase"):
        company_auth.update_recovered_password("weakpass", "weakpass")
    company_auth.update_recovered_password("Strong123", "Strong123")
    assert calls == [
        ("session", "access", "refresh"),
        ("update", {"password": "Strong123"}),
    ]


def test_recovered_password_records_safe_provider_error_details(monkeypatch):
    class Auth:
        def set_session(self, _access_token, _refresh_token):
            return None

        def update_user(self, _values):
            raise company_auth.AuthApiError(
                "private provider message",
                422,
                "weak_password",
            )

    class Client:
        auth = Auth()

    monkeypatch.setattr(company_auth, "_auth_client", lambda: Client())
    company_auth.st.session_state.clear()
    company_auth.st.session_state.auth_recovery_mode = True
    company_auth.st.session_state.auth_access_token = "access"
    company_auth.st.session_state.auth_refresh_token = "refresh"

    with pytest.raises(company_auth.AuthApiError):
        company_auth.update_recovered_password("Strong123", "Strong123")

    completed = company_auth.st.session_state._runtime_completed_action
    assert completed["status"] == "error"
    assert completed["error_type"] == "AuthApiError"
    assert completed["error_code"] == "weak_password"
    assert "private provider message" not in str(completed)
    assert "access" not in str(completed)
    assert "refresh" not in str(completed)
    assert "Strong123" not in str(completed)


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("weak_password", "Use a stronger password that meets every requirement shown above"),
        ("same_password", "Choose a password different from your current password"),
        ("invalid_jwt", "This password recovery link is no longer valid. Request a new one"),
        ("unexpected", "We couldn't update your password. Request a new recovery link and try again"),
    ],
)
def test_password_update_error_message_is_safe_and_actionable(code, expected):
    exc = company_auth.AuthApiError("private provider detail", 400, code)
    assert company_auth._password_update_error_message(exc) == expected
    assert not expected.endswith(".")


def test_join_registration_reuses_sign_in_layout_and_loading_contract():
    app = AppTest.from_function(_render_join_registration_test).run()
    markup = "".join(item.value for item in app.markdown)
    source = Path("state/company_auth.py").read_text()
    interactions = Path("styles/auth.py").read_text()

    assert "Join your company" in markup
    assert "Create your own login to work with your team." not in markup
    assert [field.label for field in app.text_input] == [
        "Email", "Password", "Confirm password",
    ]
    assert any(button.label == "Create account" for button in app.button)
    join_source = source.split('invitation.kind == "join"', 1)[1].split(
        "return", 1
    )[0]
    assert "use_container_width=True" in join_source
    assert "bindMemberCreation" in interactions
    assert "Creating account..." in interactions
    assert "'Sign in'," in interactions
    assert "'Create account'," in interactions
    assert ".auth-brand-join-your-company" in interactions


def test_join_registration_uses_shared_email_format_feedback():
    app = AppTest.from_function(_render_join_registration_test).run()
    app.text_input(key="signup_email").set_value("name@company..com")
    app.text_input(key="signup_password").set_value("Strong123")
    app.text_input(key="signup_password_confirm").set_value("Strong123")
    next(button for button in app.button if button.label == "Create account").click().run()

    markup = "".join(item.value for item in app.markdown)
    assert EMAIL_ADDRESS_FORMAT_ERROR in markup
    assert 'data-auth-field="email"' in markup
    assert not app.exception


def test_browser_policy_migration_removes_anonymous_cost_access():
    sql = (Path(__file__).parents[1] / "db/sql/2026_09_15_company_access_foundation.sql").read_text()
    assert "drop policy if exists rfq_estimate_pricing_overrides_anon_update" in sql
    assert "revoke all on public.rfq_estimate_pricing_overrides from anon" in sql
    assert "with (security_invoker = true)" in sql
    assert "revoke all on public.rfq_object_estimate_progress_public from anon" in sql
    assert "create table if not exists public.company_creation_invites" in sql
    assert "create table if not exists public.company_join_links" in sql
    assert "where token_hash = p_token_hash and used_at is null" in sql
    assert "for update" in sql  # One-use creation is atomic.
    assert "where l.join_token = p_join_token" in sql  # Company link is reusable.
    assert "expires_at" not in sql
    assert "p_email" not in sql
    assert "insert into public.companies(company_id, company_name)" in sql
    assert "insert into public.companies(company_id, display_name)" not in sql
    assert "company_members_one_owner_idx" in sql
    assert "where role = 'owner'" in sql
    assert "values (p_user_id, p_company_id, 'owner')" in sql
    assert "values (p_user_id, v_company_id, 'member')" in sql


def test_first_sql_stage_only_adds_isolated_objects():
    sql = (Path(__file__).parents[1] / "db/sql/2026_09_15_company_access_stage1_strict_additive.sql").read_text().lower()
    assert "create table public.company_members" in sql
    assert "create table public.company_creation_invites" in sql
    assert "create table public.company_join_links" in sql
    assert "to_regclass('public.company_members') is not null" in sql
    assert "alter table public.companies" not in sql
    assert "public.rfq_" not in sql
    for operation in ("drop ", "revoke ", "create or replace", "delete ", "cascade"):
        assert operation not in sql


def test_second_sql_stage_creates_locked_down_invite_functions_only():
    sql = (Path(__file__).parents[1] / "db/sql/2026_09_15_company_access_stage2_invite_rpcs.sql").read_text().lower()
    assert "to_regprocedure('public.create_company_from_invite(text,uuid,text,text)')" in sql
    assert "to_regprocedure('public.join_company_by_link(text,uuid)')" in sql
    assert "security invoker" in sql
    assert "where token_hash = p_token_hash and used_at is null" in sql
    assert "for update" in sql
    assert "values (p_user_id, p_company_id, 'owner')" in sql
    assert "values (p_user_id, v_company_id, 'member')" in sql
    assert "grant execute on function public.join_company_by_link" in sql
    assert "create or replace" not in sql
    assert "alter table public.rfq_" not in sql


def test_only_creator_role_can_edit_company_wide_settings():
    assert_company_owner(_Client([{"company_id": "company-a", "role": "owner"}]), "user-1", "company-a")
    with pytest.raises(PermissionError):
        assert_company_owner(_Client([{"company_id": "company-a", "role": "member"}]), "user-2", "company-a")
    with pytest.raises(PermissionError):
        assert_company_owner(_Client([{"company_id": "company-b", "role": "owner"}]), "user-3", "company-a")


@pytest.mark.parametrize("existing_company", [None, "003"])
def test_company_creation_uses_three_digit_ids_and_retries_unique_collision(monkeypatch, existing_company):
    access = company_auth.CompanyAccess("user-1", "owner@example.com", existing_company, "owner", "token")
    monkeypatch.setattr(company_auth, "current_company_access", lambda: access)
    generated = iter([0, 1])
    monkeypatch.setattr(company_auth.secrets, "randbelow", lambda _n: next(generated))
    sent = []

    class Query:
        def __init__(self, values):
            sent.append(values)

        def execute(self):
            if len(sent) == 1:
                raise APIError({"code": "23505", "message": "duplicate key value violates unique constraint companies_pkey"})
            return type("Response", (), {"data": sent[-1]["p_company_id"]})()

    class Client:
        def rpc(self, name, values):
            assert name == "create_company_from_invite"
            return Query(values)

    monkeypatch.setattr(company_auth, "_server_client", lambda: Client())
    result = company_auth.create_company_for_user(access, "Workshop", new_invite_token())
    assert result == "002"
    assert [values["p_company_id"] for values in sent] == ["001", "002"]
    assert all(len(values["p_company_id"]) == 3 for values in sent)


def test_company_creation_does_not_retry_noncollision_database_error(monkeypatch):
    access = company_auth.CompanyAccess("user-1", "owner@example.com", None, None, "token")
    monkeypatch.setattr(company_auth, "current_company_access", lambda: access)

    class Query:
        def execute(self):
            raise APIError({"code": "23514", "message": "unexpected check constraint"})

    class Client:
        def rpc(self, *_args):
            return Query()

    monkeypatch.setattr(company_auth, "_server_client", lambda: Client())
    with pytest.raises(APIError):
        company_auth.create_company_for_user(access, "Workshop", new_invite_token())


def test_profile_contacts_save_only_for_owner(monkeypatch):
    access = company_auth.CompanyAccess("user-1", "owner@example.com", "company-a", "owner", "token")
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    writes = []
    stored_role = ["owner"]

    class Query:
        def __init__(self, table):
            self.table = table

        def select(self, *_args):
            return self

        def eq(self, *_args):
            return self

        def limit(self, *_args):
            return self

        def update(self, values):
            writes.append((self.table, values))
            return self

        def execute(self):
            rows = ([{"company_id": "company-a", "role": stored_role[0]}]
                    if self.table == "company_members" else [{"company_id": "company-a"}])
            return type("Response", (), {"data": rows})()

    class Client:
        def table(self, name):
            return Query(name)

    monkeypatch.setattr(company_profile, "get_supabase_client", lambda: Client())
    company_profile.save_company_contacts(access, " Workshop ", " hello@example.com ", " +972 53 425 4735 ")
    assert writes == [("companies", {"company_name": "Workshop", "public_email": "hello@example.com", "public_phone": "+972534254735"})]

    stored_role[0] = "member"
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: company_auth.CompanyAccess("user-1", "owner@example.com", "company-a", "member", "token"))
    with pytest.raises(PermissionError):
        company_profile.save_company_contacts(access, "Changed", "", "")
    assert len(writes) == 1


def test_member_cannot_get_company_join_link():
    member = company_auth.CompanyAccess("user-2", "member@example.com", "company-a", "member", "token")
    with pytest.raises(PermissionError):
        company_auth.create_company_join_url(member)


def test_company_account_traces_lazy_profile_import_and_render(monkeypatch):
    events = []

    class Trace:
        @contextmanager
        def span(self, name):
            events.append(("start", name))
            yield
            events.append(("end", name))

    rendered = []
    monkeypatch.setattr(
        company_profile,
        "render_company_profile",
        lambda access, *, platform_access=None, trace=None: rendered.append(
            (access, platform_access, trace)
        ),
    )
    access = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-a", "owner", "token"
    )
    trace = Trace()

    company_auth.render_company_account(access, trace=trace)

    assert events == [
        ("start", "server.company_profile_import"),
        ("end", "server.company_profile_import"),
        ("start", "server.company_profile_render"),
        ("end", "server.company_profile_render"),
    ]
    assert rendered == [(access, None, trace)]


def test_owner_join_link_uses_public_application_not_localhost(monkeypatch):
    owner = company_auth.CompanyAccess("user-1", "owner@example.com", "002", "owner", "token")
    inserted = []

    class InsertQuery:
        def insert(self, values):
            inserted.append(values)
            return self

        def execute(self):
            return type("Response", (), {"data": inserted})()

    class InsertClient:
        def table(self, name):
            assert name == "company_member_invites"
            return InsertQuery()

    monkeypatch.setattr(company_auth, "current_company_access", lambda: owner)
    monkeypatch.setattr(company_auth, "_server_client", lambda: InsertClient())
    monkeypatch.setattr(company_auth, "get_optional_secret", lambda *_args: None)
    url = company_auth.create_company_join_url(owner)
    assert url.startswith(f"{DEFAULT_PUBLIC_APP_URL}join/")
    assert "localhost" not in url and "127.0.0.1" not in url
    raw_token = urlsplit(url).path.rsplit("/", 1)[-1]
    assert inserted[0]["token_hash"] == invite_token_hash(raw_token)
    assert inserted[0]["company_id"] == "002"
    assert inserted[0]["created_by"] == "user-1"


def test_one_time_member_invite_migration_is_atomic_and_expires():
    sql = (
        Path(__file__).parents[1]
        / "db/sql/2026_09_22_one_time_company_member_invites.sql"
    ).read_text().lower()
    assert "create table if not exists public.company_member_invites" in sql
    assert "expires_at timestamptz not null" in sql
    assert "expires_at <= created_at + interval '24 hours'" in sql
    assert "join_company_by_one_time_invite" in sql
    assert "i.used_at is null" in sql
    assert "i.expires_at > now()" in sql
    assert "for update" in sql
    assert "set used_at = now(), used_by = p_user_id" in sql
    assert "remove_company_member_access" in sql
    assert "the company owner cannot be removed" in sql


@pytest.mark.parametrize("existing_company", [None, "company-b"])
def test_join_company_consumes_hashed_one_time_invite(monkeypatch, existing_company):
    access = company_auth.CompanyAccess(
        "user-2", "member@example.com", existing_company, "member", "token"
    )
    token = new_invite_token()
    calls = []

    class RpcQuery:
        def execute(self):
            return type("Response", (), {"data": "company-a"})()

    class RpcClient:
        def rpc(self, name, values):
            calls.append((name, values))
            return RpcQuery()

    monkeypatch.setattr(company_auth, "require_public_invitation_request", lambda: None)
    monkeypatch.setattr(company_auth, "current_company_access", lambda: access)
    monkeypatch.setattr(company_auth, "_server_client", lambda: RpcClient())

    assert company_auth.join_company_for_user(access, token) == "company-a"
    assert calls == [(
        "join_company_by_one_time_invite",
        {"p_token_hash": invite_token_hash(token), "p_user_id": "user-2"},
    )]


def test_owner_can_remove_member_but_not_self(monkeypatch):
    owner = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-a", "owner", "token"
    )
    calls = []

    class RpcQuery:
        def execute(self):
            return type("Response", (), {"data": "user-2"})()

    class RpcClient:
        def rpc(self, name, values):
            calls.append((name, values))
            return RpcQuery()

    monkeypatch.setattr(company_auth, "current_company_access", lambda: owner)
    monkeypatch.setattr(company_auth, "_server_client", lambda: RpcClient())
    kicks = []
    monkeypatch.setattr(company_auth, "kick_out_member_sessions", lambda **kw: kicks.append(kw))
    company_auth.remove_company_member(owner, "user-2")
    assert kicks == [{"user_id": "user-2", "company_id": "company-a"}]
    assert calls == [(
        "remove_company_member_access",
        {
            "p_company_id": "company-a",
            "p_owner_id": "user-1",
            "p_member_id": "user-2",
        },
    )]
    with pytest.raises(PermissionError, match="owner cannot be removed"):
        company_auth.remove_company_member(owner, "user-1")


def _render_profile_test():
    import streamlit as st
    from screens.company_profile import render_company_profile
    from state.company_auth import CompanyAccess

    role = st.session_state["test_profile_role"]
    render_company_profile(CompanyAccess("user-1", "owner@example.com", "company-a", role, "token"))


def _render_price_catalog_test():
    from types import SimpleNamespace
    from screens.company_profile import _render_price_catalog

    _render_price_catalog(
        SimpleNamespace(role="owner", company_id="company-a", user_id="user-1"),
        [
            {
                "source_id": "12345678-aaaa-bbbb-cccc-123456789012",
                "source_row_id": "row-1",
                "department": "Wood",
                "material_type": "Wood Sheets",
                "canonical_name": "Birch plywood 10 mm",
                "original_name": "10 mm plywood birch",
                "supplier_name": "Supplier Ltd",
                "source_name": "invoice-22.pdf",
                "source_url": "https://supplier.example/products/very-long-path",
                "normalized_price": 1200,
                "normalized_unit": "sheet",
                "currency": "ILS",
                "updated_at": "2026-09-24T10:30:00Z",
            }
        ],
        [
            {
                "source_id": "12345678-aaaa-bbbb-cccc-123456789012",
                "source_name": "invoice-22.pdf",
                "source_kind": "url",
                "source_url": "https://supplier.example/prices",
            }
        ],
    )


def _render_price_lists_test():
    from types import SimpleNamespace

    from screens.company_profile import _render_price_lists

    _render_price_lists(
        SimpleNamespace(role="owner", company_id="company-a", user_id="user-1")
    )


def _wait_for_price_lists_projections(app: AppTest) -> AppTest:
    """Advance the independent projection fragment without relying on timing."""
    for _ in range(10):
        time.sleep(0.01)
        app.run()
        state = app.session_state["_price_lists_projection_state"]
        if all(name in state["results"] or name in state["errors"] for name in state["futures"]):
            return app
    pytest.fail("Price Lists projections did not finish in the test window")


def _open_price_test_group(app: AppTest, name: str) -> AppTest:
    # AppTest's expander element has no toggle API. Browser Prices suite covers
    # real pointer disclosure; here set the same public widget/intent state.
    key = "price_group_company-a_user-1_" + name
    app.session_state[key] = True
    app.session_state[key + "_open_intent"] = True
    return app.run()


def _render_url_price_source_details_test():
    from types import SimpleNamespace

    from screens.company_profile import _render_price_source_details

    _render_price_source_details(
        SimpleNamespace(role="owner", company_id="company-a", user_id="user-1"),
        {
            "source_id": "source-1",
            "source_name": "https://supplier.example/prices",
            "source_kind": "url",
            "source_url": "https://supplier.example/prices",
            "storage_path": "storage://company-price-sources/company-a/source-1.html",
            "category": "Mixed",
            "document_date": "2026-09-25",
            "currency": "ILS",
            "processing_summary": {
                "ready": 1,
                "unresolved": 0,
                "excluded": 0,
                "document_number": "INV-204",
                "price_context": "customer_transaction",
                "document_subtotal": 100,
                "document_vat_amount": 18,
                "document_total": 118,
                "material_types": ["Wood Sheets", "Metal Profiles"],
                "agent_duration_seconds": 12.4,
                "token_cost": 0.042,
            },
            "company_suppliers": {"supplier_name": "Supplier Ltd"},
        },
    )


def _render_upload_header_controls_test():
    import streamlit as st

    from ui.app_header import render_account_header_controls

    def open_profile():
        st.session_state["header_profile_opened"] = True

    render_account_header_controls(
        on_profile=open_profile,
        on_sign_out=lambda: None,
        on_projects=lambda: None,
        show_projects=True,
        show_new_estimate=False,
        show_last_estimate=True,
    )


def test_upload_dashboard_has_compact_centered_navigation_and_preserves_logo():
    app = AppTest.from_function(_render_upload_header_controls_test).run()

    assert not app.exception
    assert [button.label for button in app.button] == [
        "Last Estimate", "All Projects", "Profile", "Sign out"
    ]
    assert app.button[1].disabled is False

    app.button[2].click().run()
    assert app.session_state["header_profile_opened"] is True

    css = (Path(__file__).parents[1] / "styles/upload.py").read_text()
    assert "top: calc(var(--app-header-top) - var(--app-content-top) - 16px);" in css
    assert "order: 10 !important;" in css
    assert "order: 20 !important;" in css
    assert "order: 30 !important;" in css
    assert "width: fit-content !important;" in css
    assert "max-width: calc(100vw - 32px);" in css
    assert "margin: 48px auto 32px !important;" in css
    assert "margin-top: 23px;" in css
    assert "left: 50vw;" in css
    assert "width: 100vw !important;" in css
    assert "transform: translateX(-50%);" in css
    assert "height: 32px !important;" in css
    assert "padding: 0 9px !important;" in css
    assert '[data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] [class*="st-key-costerly_header_controls"])' in css
    assert "gap: 0 !important;" in css
    base_css = (Path(__file__).parents[1] / "styles/base.py").read_text()
    assert "font-size: 24px;" in base_css
    assert ".stApp [class*=\"st-key-costerly_header_controls\"] div[data-testid=\"stButton\"] button" in base_css


def test_upload_to_profile_navigation_runs_before_render_without_explicit_rerun():
    header_source = Path("ui/app_header.py").read_text()
    auth_source = Path("state/company_auth.py").read_text()
    control_source = auth_source.split("def render_account_control", 1)[1].split(
        "def render_company_account", 1
    )[0]

    assert '("Profile", "open_company_account", on_profile, False, None)' in header_source
    assert "on_click=callback" in header_source
    assert "on_profile=_open_company_account" in control_source
    assert "st.rerun" not in control_source


def test_projects_header_omits_current_projects_action():
    source = Path("state/company_auth.py").read_text()
    control_source = source.split("def render_account_control", 1)[1].split(
        "def render_company_account", 1
    )[0]

    assert 'show_projects=active_screen != "projects"' in control_source
    assert 'show_profile=active_screen != "account"' in control_source


@pytest.mark.parametrize("role", ["owner", "member"])
def test_company_profile_has_pricing_tab_and_owner_only_controls(monkeypatch, role):
    calls = {"profile": 0, "members": 0, "metrics": 0, "employees": 0}

    def load_profile(_access):
        calls["profile"] += 1
        return {"company_name": "Workshop", "public_email": "", "public_phone": ""}

    def load_members(_access):
        calls["members"] += 1
        return [{"Email": "owner@example.com", "Role": "Company Admin"}]

    def load_metrics(_access):
        calls["metrics"] += 1
        return {"vat_percent": 18}, {}

    def load_employees(_access):
        calls["employees"] += 1
        return []

    monkeypatch.setattr(company_profile, "load_company_profile", load_profile)
    monkeypatch.setattr(company_profile, "load_company_members", load_members)
    monkeypatch.setattr(
        company_profile,
        "load_company_metrics",
        load_metrics,
    )
    monkeypatch.setattr(company_profile, "load_company_employees", load_employees)
    monkeypatch.setattr(company_auth, "create_company_join_url", lambda _access: "https://example.com/join/token")
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = role
    app.session_state["screen"] = "account"
    app.run()
    assert not app.exception
    assert [tab.label for tab in app.get("tab")] == [
        "Overhead Expenses", "Labor Costs", "Pricing Cost", "Machinery", "Price Lists", "Contacts", "Bank Details", "Users",
    ]
    assert not any(
        button.label in {"All Projects", "New Estimate", "Last Estimate", "Sign out"}
        for button in app.button
    )
    assert not any(
        button.label in {"Save Contacts", "Save Bank Details"}
        for button in app.button
    )
    assert calls == {"profile": 0, "members": 0, "metrics": 1, "employees": 0}
    metrics_markup = "".join(item.value for item in app.markdown)
    assert ('data-company-metrics-save="true"' in metrics_markup) is (role == "owner")
    assert "Project Reserves" not in metrics_markup
    assert not app.text_input

    app.session_state["company_profile_tab"] = "Pricing Cost"
    app.run()
    pricing_markup = "".join(item.value for item in app.markdown)
    assert not app.text_input
    assert pricing_markup.count("company-pricing-input") == 12
    assert 'data-field="delivery_minimum"' in pricing_markup
    assert 'data-field="installation_minimum"' in pricing_markup
    assert pricing_markup.count('contenteditable="true"') == (12 if role == "owner" else 0)
    assert ("SAVE PRICING COST" in pricing_markup) is (role == "owner")

    app.session_state["company_profile_tab"] = "Labor Costs"
    app.run()
    if role == "owner":
        assert calls["employees"] == 1
        assert any(button.label == "Add Worker" for button in app.button)
        assert [item.label for item in app.selectbox] == [
            "Department", "Position", "Pay type",
        ]
    else:
        assert calls["employees"] == 0
        assert not any(button.label == "Add Worker" for button in app.button)
        assert "available only to the company owner" in " ".join(
            item.value for item in app.info
        )

    app.session_state["company_profile_tab"] = "Contacts"
    app.run()
    assert calls == {
        "profile": 1,
        "members": 0,
        "metrics": 2,
        "employees": 1 if role == "owner" else 0,
    }
    if role == "owner":
        labels = [field.label for field in app.text_input]
        assert any(button.label == "Save Contacts" for button in app.button)
        assert "House Number" in labels
        assert "Number" not in labels
        assert labels.index("Facebook") < labels.index("LinkedIn") < labels.index("Instagram")

    app.session_state["company_profile_tab"] = "Bank Details"
    app.run()
    assert calls == {
        "profile": 2,
        "members": 0,
        "metrics": 2,
        "employees": 1 if role == "owner" else 0,
    }
    if role == "owner":
        labels = [field.label for field in app.text_input]
        assert any(button.label == "Save Bank Details" for button in app.button)
        assert labels[:4] == [
            "Company name",
            "Company registration number (ח.פ. / ע.פ. / ע.מ.)",
            "Company legal name (Hebrew)",
            "Company legal name (English)",
        ]
        assert labels.count("Company legal name (Hebrew)") == 1
        assert labels.count("Company legal name (English)") == 1
        assert "BIC" in labels
        assert "SWIFT / BIC" not in labels
    assert "VAT file number" not in [field.label for field in app.text_input]
    assert "Country" not in [field.label for field in app.text_input]

    app.session_state["company_profile_tab"] = "Users"
    app.run()
    assert calls == {
        "profile": 2,
        "members": 1,
        "metrics": 2,
        "employees": 1 if role == "owner" else 0,
    }
    assert not app.subheader
    assert not app.code
    users_markup = "".join(item.value for item in app.markdown)
    assert any(button.label == "Generate Invitation Link" for button in app.button) is (
        role == "owner"
    )
    assert "Team Invitation Link" not in users_markup
    assert "https://example.com/join/token" not in users_markup
    if role == "owner":
        next(
            button for button in app.button
            if button.label == "Generate Invitation Link"
        ).click()
        app.run()
        assert app.session_state["screen"] == "account"
        assert app.session_state["company_profile_tab"] == "Users"
        users_markup = "".join(item.value for item in app.markdown)
        assert 'class="company-profile-users company-profile-invite"' in users_markup
        assert "Invitation Link · Valid for 24 Hours" in users_markup
        assert "https://example.com/join/token" in users_markup
        assert "company-profile-invite-link" not in users_markup
        assert "data-company-invite-copy" in users_markup
        assert 'data-invite-url="https://example.com/join/token"' in users_markup


@pytest.mark.parametrize("role", ["owner", "member"])
def test_machinery_tab_empty_state_is_role_safe(monkeypatch, role):
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = role
    app.session_state["screen"] = "account"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    assert not app.exception
    if role == "owner":
        groups = app.get("button_group")
        assert len(groups) == len(company_profile.PROFILE_MACHINE_SPECS)
        assert all(item.value == "Not answered" for item in groups)
        assert any(button.label == "Save" for button in app.button)
    else:
        assert "Machinery has not been configured yet" in " ".join(
            item.value for item in app.info
        )
        assert not any(button.label == "Save" for button in app.button)


def test_machinery_draft_persists_across_tabs_without_database_writes(monkeypatch):
    reads = {"machinery": 0, "suppliers": 0, "services": 0}
    writes = []

    def read(key):
        reads[key] += 1
        return []

    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: read("machinery"))
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: read("suppliers"))
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: read("services"))
    monkeypatch.setattr(company_profile, "save_company_machinery", lambda *_args, **kwargs: writes.append(kwargs))
    monkeypatch.setattr(company_profile, "load_company_metrics", lambda _access: ({"vat_percent": 18}, {}))

    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()
    app.get("button_group")[1].set_value("Yes")
    app.run()

    assert writes == []
    assert reads == {"machinery": 1, "suppliers": 1, "services": 1}

    app.session_state["company_profile_tab"] = "Pricing"
    app.run()
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    assert app.get("button_group")[1].value == "Yes"
    assert writes == []
    assert reads == {"machinery": 1, "suppliers": 1, "services": 1}


def test_machinery_cnc_form_rejects_partial_then_saves_valid_values(monkeypatch):
    saved = []
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])

    def save_machine(_access, **values):
        values["capabilities"] = machinery._validate_capabilities(
            values["machine_code"], values["capabilities"]
        )
        values["pricing_method"], values["pricing"] = machinery._validate_pricing(
            values["pricing_method"], values["pricing"]
        )
        saved.append(values)
        return values

    monkeypatch.setattr(company_profile, "save_company_machinery", save_machine)
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["screen"] = "account"
    app.session_state["company_profile_tab"] = "Machinery"
    identity = ("company-a", "run-a", "estimate-a", "object-a")
    app.session_state["labor_v1_comparisons"] = {identity: {}}
    app.run()

    app.get("button_group")[0].set_value("Yes")
    app.run()
    assert "Costing method" not in [field.label for field in app.selectbox]
    assert [field.label for field in app.slider] == [
        "Estimate reserve :gray[Standard reserve]"
    ]
    operator_rate = next(
        field for field in app.text_input
        if field.label == "Operator rate / hour (ILS)"
    )
    assert operator_rate.value == ""
    next(button for button in app.button if button.label == "Save").click()
    app.run()
    assert not saved
    assert "Complete the required fields" in " ".join(item.value for item in app.error)

    next(field for field in app.text_input if field.label == "Working length (m) *").set_value("2,5")
    next(field for field in app.text_input if field.label == "Working width (m) *").set_value("1.3")
    next(field for field in app.checkbox if field.label == "Solid wood").check()
    next(field for field in app.checkbox if field.label == "Horizontal drilling").check()
    operator_rate = next(
        field for field in app.text_input
        if field.label == "Operator rate / hour (ILS)"
    )
    operator_rate.set_value("80")
    next(button for button in app.button if button.label == "Save").click()
    app.run()

    assert saved[0]["machine_code"] == "wood_cnc_router"
    assert saved[0]["availability_status"] == "in_house"
    assert saved[0]["capabilities"]["work_area_x_mm"] == 2500
    assert saved[0]["capabilities"]["solid_wood"] is True
    assert saved[0]["capabilities"]["horizontal_drilling"] is True
    assert saved[0]["pricing_method"] == "hourly"
    assert saved[0]["pricing"]["rate"] == 80
    assert saved[0]["pricing"]["currency"] == "ILS"
    assert saved[0]["pricing"]["rate_kind"] == "operator_wage"
    assert saved[0]["estimate_level"] is None
    assert identity not in app.session_state["labor_v1_comparisons"]


def test_grouped_number_input_formats_whole_and_decimal_thousands():
    assert company_profile._labor_form_number(1200, grouped=True) == "1\u202f200"
    assert company_profile._labor_form_number(1200.5, grouped=True) == "1\u202f200.5"


def test_price_catalog_formats_ils_without_mislabeling_foreign_currency():
    ils = company_profile._price_catalog_value(
        {"currency": "ILS", "normalized_price": 1200, "normalized_unit": "m2"}
    )
    usd = company_profile._price_catalog_value(
        {"currency": "USD", "normalized_price": 1200.5, "normalized_unit": "sheet"}
    )

    assert ils == "₪1\u202f200 / m2"
    assert usd == "USD 1\u202f201 / sheet"
    assert "₪" not in usd


def test_price_source_categories_use_clear_user_facing_labels():
    assert company_profile._price_source_category_label("Hardware") == "Hardware"
    assert company_profile._price_source_category_label("Metal Profiles") == "Metal Profiles"
    assert company_profile._price_source_category_label("Finishes and Coatings") == "Paints & Coatings"


def test_internal_estimate_source_does_not_create_a_fake_supplier_label():
    source = {
        "processing_summary": {"source_origin": "company_internal"},
        "company_suppliers": None,
    }

    assert company_profile._price_source_supplier(source) == "Internal estimate"


def test_price_source_metadata_uses_user_date_and_internal_tc_formats():
    assert company_profile._price_source_document_date("2026-09-25") == "09/25/26"
    assert company_profile._price_source_tc(0.0421) == "TC 0.042"
    assert company_profile._price_source_tc(None) == "TC unavailable"
    assert "$" not in company_profile._price_source_tc(0.0421)


def test_price_source_notice_exposes_all_rows_status_time_and_tc():
    notice = company_profile._price_source_notice_text(
        {
            "processing_summary": {
                "total": 10,
                "ready": 8,
                "new": 2,
                "updated": 1,
                "unchanged": 5,
                "merged": 3,
                "unresolved": 2,
                "excluded": 0,
                "agent_duration_seconds": 13.836,
                "token_cost": "0.015169",
            }
        }
    )

    assert notice == (
        "10 rows extracted · 2 recorded · 1 updated · 3 merged · 5 already in catalog · "
        "2 review · Agent 13.8 s · TC 0.015"
    )


def test_price_source_notice_counts_rows_excluded_before_persistence():
    notice = company_profile._price_source_notice_text(
        {
            "processing_summary": {
                "total": 21,
                "ready": 5,
                "new": 5,
                "updated": 0,
                "unchanged": 0,
                "merged": 0,
                "unresolved": 1,
                "excluded": 15,
                "discarded_consumables": 14,
                "discarded_non_candidates": 1,
                "agent_duration_seconds": 10.0,
                "token_cost": 0.0,
            }
        }
    )

    assert notice == (
        "21 rows extracted · 5 recorded · 0 updated · 0 merged · "
        "0 already in catalog · 1 review · 15 excluded · Agent 10.0 s · TC 0.000"
    )


def test_exact_duplicate_notice_reports_cached_unchanged_result_without_agent_cost():
    notice = company_profile._price_source_notice_text(
        {
            "summary": {
                "total": 10,
                "ready": 10,
                "new": 0,
                "updated": 0,
                "unchanged": 10,
                "unresolved": 0,
                "excluded": 0,
                "exact_duplicate": True,
                "agent_duration_seconds": 0.0,
                "token_cost": 0.0,
            }
        }
    )

    assert notice == "Already processed · 10 unchanged · Agent 0.0 s · TC 0.000"


def test_exact_duplicate_notice_omits_zero_unchanged_count():
    notice = company_profile._price_source_notice_text(
        {
            "summary": {
                "exact_duplicate": True,
                "unchanged": 0,
                "unresolved": 62,
                "agent_duration_seconds": 0.0,
                "token_cost": 0.0,
            }
        }
    )

    assert notice == "Already processed · 62 unresolved · Agent 0.0 s · TC 0.000"


def test_price_source_notice_exposes_full_user_cycle_duration():
    notice = company_profile._price_source_notice_text(
        {
            "summary": {
                "total": 1,
                "ready": 1,
                "agent_duration_seconds": 13.836,
                "full_cycle_duration_seconds": 17.25,
                "token_cost": 0.015169,
            }
        }
    )

    assert notice == "1 row extracted · 1 recorded · 0 review · Agent 13.8 s · Full cycle 17.2 s · TC 0.015"


def test_price_source_result_notice_persists_until_selection_or_next_job():
    source = inspect.getsource(company_profile._render_price_lists)
    queue_source = inspect.getsource(company_profile._queue_price_source_processing)
    file_change_source = inspect.getsource(company_profile._synchronize_price_source_file_selection)
    selection_source = inspect.getsource(company_profile._begin_price_source_selection)

    assert 'st.session_state.get("_price_source_notice")' in source
    assert "cycle_result=cycle_result" in source
    assert 'st.session_state.pop("_price_source_notice", None)' not in source
    assert 'pop("_price_source_notice", None)' in queue_source
    assert "_begin_price_source_selection()" in file_change_source
    assert 'pop("_price_source_notice", None)' in selection_source


def test_price_source_result_client_guard_clears_on_source_selection():
    screen_source = Path("screens/company_profile.py").read_text()
    guard_source = Path("ui/js_guards.py").read_text()

    assert "clearTerminalResultForNewSelection" in guard_source
    assert 'addEventListener("change", clearTerminalResultForNewSelection, true)' in guard_source
    assert 'addEventListener("input", clearTerminalResultForNewSelection, true)' in guard_source
    assert 'card.querySelectorAll(".price-source-cycle-result")' not in guard_source
    assert "sessionStorage.removeItem(TERMINAL_RESULT_KEY)" in guard_source
    assert "def _begin_price_source_selection" in screen_source
    assert "_price_source_selection_cycle" in screen_source


def test_price_source_terminal_result_is_owned_by_server_render_state():
    guard_source = Path("ui/js_guards.py").read_text()
    screen_source = Path("screens/company_profile.py").read_text()

    assert 'const TERMINAL_RESULT_KEY = "__costerlyPriceSourceTerminalResult"' in guard_source
    assert "function syncTerminalResult(card)" in guard_source
    assert "sessionStorage.setItem" in guard_source
    assert "sessionStorage.getItem(TERMINAL_RESULT_KEY)" not in guard_source
    assert "function keepLatestTerminalResult(card)" in guard_source
    assert "function currentSelectionCycle(card)" in guard_source
    assert "replaceChildren(restored)" not in guard_source
    assert 'data-processing-cycle="{processing_cycle}"' in screen_source
    assert 'data-selection-cycle="{selection_cycle}"' in screen_source


def test_price_source_markers_keep_extract_position_stable_without_client_dom_removal():
    screen_source = Path("screens/company_profile.py").read_text()
    style_source = Path("styles/company_profile.py").read_text()
    guard_source = Path("ui/js_guards.py").read_text()

    assert ".price-source-processing-complete-marker" in style_source
    assert "result.remove()" not in guard_source
    assert "replaceChildren(restored)" not in guard_source


def test_confirmed_review_save_refreshes_only_changed_catalog_projections():
    source = inspect.getsource(company_profile._render_price_lists)

    assert "_process_pending_price_source_row_saves(access, trace=trace)" in source
    assert 'if _process_pending_price_source_row_saves():' not in source
    assert 'st.rerun(scope="app")' not in source


def test_price_catalog_row_controls_are_compact_and_remove_has_no_tooltip():
    screen_source = Path("screens/company_profile.py").read_text()
    css = Path("styles/company_profile.py").read_text()

    assert 'key=f"catalog_remove_{row_id}", help=' not in screen_source
    assert 'key=f"review_remove_{row_id}", help=' not in screen_source
    assert '[class*="st-key-catalog_remove_"]' in css
    assert 'width: 30px !important;' in css
    assert '[class*="st-key-catalog_edit_"]' in css
    assert 'height: 32px !important;' in css
    assert '\n        div[role="tooltip"] {' not in css
    assert 'transform: translateX(-8px);' in css


def test_slider_keeps_native_geometry_and_help_tooltips_visible():
    base_css = Path("styles/base.py").read_text()
    profile_css = Path("styles/company_profile.py").read_text()

    assert '.stApp [data-testid="stSlider"]' not in base_css
    assert "--costerly-slider-progress" not in base_css
    assert "function syncSlider(control)" not in base_css
    assert "filter: hue-rotate" not in profile_css
    assert "--cnc-estimate-progress" not in profile_css
    assert '\n        div[role="tooltip"] {' not in profile_css


def test_cnc_estimate_reserve_copy_is_plain_and_directional():
    source = Path("screens/company_profile.py").read_text()

    assert company_profile.CNC_ESTIMATE_LEVEL_COMMENTS == {
        1: "Minimum reserve",
        2: "Low reserve",
        3: "Standard reserve",
        4: "High reserve",
        5: "Maximum reserve",
    }
    assert '"Estimate reserve "' in source
    assert "Level 1 gives the lowest estimate with the least reserve" in source
    assert "Level 5 gives the highest estimate with the most reserve" in source
    assert "Level 3 is the standard setting" in source


def test_price_review_editor_keeps_only_the_compact_material_fields():
    screen_source = Path("screens/company_profile.py").read_text()

    assert '"Estimation unit"' in screen_source
    assert '"VAT :red[*]" if "vat_basis_unknown"' not in screen_source
    assert '"Estimation units per purchase unit' not in screen_source
    assert 'class="price-source-editor-title"' not in screen_source
    assert '"Edit active price"' not in screen_source


def test_catalog_displays_vat_for_partial_invoice_with_no_total_block():
    excluding, including = company_profile._price_source_amounts(
        {
            "normalized_price": 100,
            "normalized_unit": "sheet",
            "currency": "ILS",
            "vat_included": False,
        },
        value_key="normalized_price",
        unit_key="normalized_unit",
        source={
            "document_date": "2024-05-30",
            "processing_summary": {
                "document_subtotal": 0,
                "document_vat_amount": 0,
            },
        },
    )

    assert excluding == "₪100 / sheet"
    assert including == "₪117 / sheet"


def test_catalog_source_and_library_view_use_direct_source_links():
    screen_source = Path("screens/company_profile.py").read_text()
    price_source_use_case = Path("use_cases/price_sources.py").read_text()

    assert "source_url = _price_source_direct_url(access, source)" in screen_source
    assert "create_price_source_download_url" in screen_source
    assert "create_signed_url(" in price_source_use_case
    assert "_price_source_view_id" not in screen_source
    assert 'source_row = row.get("source_row")' in screen_source
    assert '"source_row": source_row' in price_source_use_case


def test_needs_review_is_paginated_to_keep_actions_responsive():
    screen_source = Path("screens/company_profile.py").read_text()

    assert "page_size = 5" in screen_source
    assert "visible_review_rows = review_rows[" in screen_source


def test_price_catalog_renders_material_first_grouped_table():
    app = AppTest.from_function(_render_price_catalog_test).run()
    assert "Birch plywood 10 mm" not in "\n".join(item.value for item in app.markdown)
    app = _open_price_test_group(app, "Wood")
    markup = "\n".join(item.value for item in app.markdown)

    assert not app.exception
    assert "Wood · 1 price" in [item.proto.label for item in app.expander]
    assert "Birch plywood 10 mm" in markup
    assert "10 mm plywood birch" in markup
    assert "Supplier Ltd" in markup
    assert "₪1\u202f200 / sheet" in markup
    assert 'class="price-catalog-type"' not in markup
    assert "Wood Sheets</span>" in markup
    assert any(button.label == "Edit" for button in app.button)
    assert any(button.label == "×" for button in app.button)
    assert "SRC-12345678" not in markup


def test_empty_catalog_and_material_jobs_do_not_render_sections():
    screen_source = Path("screens/company_profile.py").read_text()

    assert 'if not catalog:\n        return' in screen_source
    assert 'if not jobs:\n        return' in screen_source
    assert "elif catalog:\n                    _render_price_catalog" in screen_source
    assert "elif material_jobs:\n                    _render_material_jobs" in screen_source
    assert 'if st.session_state.get("_price_source_purge_refresh_pending")' in screen_source


def test_supplier_operations_uses_shared_single_price_column():
    screen_source = Path("screens/company_profile.py").read_text()
    start = screen_source.index("def _render_material_jobs")
    end = screen_source.index("\ndef _render_price_source_details", start)
    material_jobs_source = screen_source[start:end]

    assert "price_col, date_col, source_col, _ = _price_catalog_grid_columns()" in material_jobs_source
    assert "_price_source_amount_markup(net_price, gross_price)" in material_jobs_source
    assert "net_price_col, gross_price_col" not in material_jobs_source


def test_price_catalog_edit_opens_row_level_price_and_unit_form(monkeypatch):
    monkeypatch.setattr(
        company_profile,
        "load_price_source_rows",
        lambda *_args: [
            {
                "row_id": "row-1",
                "raw_description": "10 mm plywood birch",
                "normalized_name": "Birch plywood 10 mm",
                "raw_price": 1200,
                "raw_currency": "ILS",
                "raw_unit": "sheet",
                "purchase_unit": "sheet",
                "calculation_unit": "sheet",
                "conversion_factor": 1,
                "raw_vat_included": False,
                "result_status": "new",
                "evidence": {"material_type": "Wood Sheets"},
            }
        ],
    )
    app = AppTest.from_function(_render_price_catalog_test).run()
    app = _open_price_test_group(app, "Wood")
    next(button for button in app.button if button.label == "Edit").click()
    app.run()

    assert not app.exception
    assert any(field.label == "Source price (ex VAT)" for field in app.text_input)
    assert not any(field.label == "Source price (ex VAT)" for field in app.number_input)
    assert any(field.label == "Estimation unit" for field in app.selectbox)
    assert not any(field.label == "Source unit" for field in app.text_input)
    assert not any(field.label == "Currency" for field in app.text_input)
    assert not any(field.label == "VAT" for field in app.selectbox)


def test_unresolved_prices_render_as_visible_row_level_review_queue(monkeypatch):
    source = {
        "source_id": "source-review",
        "source_name": "lumber.xlsx",
        "category": "Wood Sheets",
        "currency": "ILS",
        "status": "partial",
        "processing_summary": {"ready": 0, "unresolved": 1, "excluded": 0},
        "company_suppliers": {"supplier_name": "Supplier Ltd"},
    }
    review_row = {
        "row_id": "row-review",
        "source_id": "source-review",
        "raw_description": "Plywood birch 10 mm",
        "normalized_name": "Birch plywood 10 mm",
        "raw_price": 120,
        "raw_currency": "ILS",
        "raw_unit": "sheet",
        "purchase_unit": "sheet",
        "calculation_unit": "m2",
        "conversion_factor": 2.9768,
        "raw_vat_included": None,
        "result_status": "unresolved",
        "reason_codes": ["price_unverified"],
        "evidence": {"material_type": "Wood Sheets"},
        "source": source,
    }
    monkeypatch.setattr(company_profile, "list_price_sources", lambda _access: [source])
    monkeypatch.setattr(company_profile, "list_price_catalog", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_material_jobs", lambda _access: [])
    monkeypatch.setattr(
        company_profile,
        "list_unresolved_price_source_rows",
        lambda _access: [review_row],
    )

    app = _wait_for_price_lists_projections(
        AppTest.from_function(_render_price_lists_test).run()
    )
    app = _open_price_test_group(app, "review")
    markup = "\n".join(item.value for item in app.markdown)

    assert not app.exception
    assert "Needs review" in markup
    assert "Price" in markup
    assert any(button.label == "Review" for button in app.button)
    assert any(button.label == "×" for button in app.button)

    next(button for button in app.button if button.label == "Review").click()
    app.run()

    assert not app.exception
    assert not any(field.label == "Material name" for field in app.text_input)
    assert any(field.label == "Price (excl VAT)" for field in app.text_input)
    assert any(field.label == "Estimation unit" for field in app.selectbox)
    assert not any(field.label.startswith("VAT") for field in app.selectbox)


def test_price_review_pagination_reuses_the_tenant_snapshot(monkeypatch):
    calls = {"sources": 0, "catalog": 0, "review": 0}
    source = {
        "source_id": "source-review",
        "source_name": "lumber.xlsx",
        "category": "Wood Sheets",
        "currency": "ILS",
        "status": "partial",
        "processing_summary": {"ready": 0, "unresolved": 6, "excluded": 0},
        "company_suppliers": {"supplier_name": "Supplier Ltd"},
    }
    review_rows = [
        {
            "row_id": f"row-{index}",
            "source_id": "source-review",
            "raw_description": f"Review item {index}",
            "raw_price": float(index),
            "raw_currency": "ILS",
            "raw_unit": "piece",
            "result_status": "unresolved",
            "reason_codes": ["vat_basis_unknown"],
            "source": source,
        }
        for index in range(1, 7)
    ]

    def load_sources(_access):
        calls["sources"] += 1
        return [source]

    def load_catalog(_access):
        calls["catalog"] += 1
        return []

    def load_review(_access):
        calls["review"] += 1
        return review_rows

    monkeypatch.setattr(company_profile, "list_price_sources", load_sources)
    monkeypatch.setattr(company_profile, "list_price_catalog", load_catalog)
    monkeypatch.setattr(company_profile, "list_material_jobs", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_unresolved_price_source_rows", load_review)

    app = _wait_for_price_lists_projections(
        AppTest.from_function(_render_price_lists_test).run()
    )
    app = _open_price_test_group(app, "review")
    assert calls == {"sources": 1, "catalog": 1, "review": 1}
    assert "Review item 1" in "\n".join(item.value for item in app.markdown)

    next(button for button in app.button if button.label == "Next").click()
    app.run()

    assert not app.exception
    assert calls == {"sources": 1, "catalog": 1, "review": 1}
    markup = "\n".join(item.value for item in app.markdown)
    assert "Review item 6" in markup
    assert "2 / 2" in markup


def test_price_review_save_callback_uses_current_form_values(monkeypatch):
    saved = []
    source = {
        "source_id": "source-review",
        "source_name": "lumber.xlsx",
        "category": "Wood Sheets",
        "currency": "ILS",
        "status": "partial",
        "company_suppliers": {"supplier_name": "Supplier Ltd"},
    }
    review_row = {
        "row_id": "row-review",
        "source_id": "source-review",
        "raw_description": "Plywood birch 10 mm",
        "normalized_name": "Birch plywood 10 mm",
        "raw_price": 120.0,
        "raw_currency": "ILS",
        "raw_unit": "sheet",
        "purchase_unit": "sheet",
        "calculation_unit": "sheet",
        "conversion_factor": 1.0,
        "raw_vat_included": None,
        "result_status": "unresolved",
        "reason_codes": ["price_unverified"],
        "evidence": {"material_type": "Wood Sheets"},
        "source": source,
    }
    monkeypatch.setattr(company_profile, "list_price_sources", lambda _access: [source])
    monkeypatch.setattr(company_profile, "list_price_catalog", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_material_jobs", lambda _access: [])
    monkeypatch.setattr(
        company_profile,
        "list_unresolved_price_source_rows",
        lambda _access: [review_row],
    )
    def submit_review_save(**kwargs):
        saved.append(
            (
                kwargs["access"].company_id,
                kwargs["source_id"],
                kwargs["row_id"],
                kwargs["values"],
            )
        )
        future = Future()
        future.set_result({"row_id": kwargs["row_id"]})
        return future

    monkeypatch.setattr(company_profile, "submit_price_source_row_save_job", submit_review_save)

    app = _wait_for_price_lists_projections(
        AppTest.from_function(_render_price_lists_test).run()
    )
    app = _open_price_test_group(app, "review")
    next(button for button in app.button if button.label == "Review").click()
    app.run()
    next(field for field in app.text_input if field.label == "Price (excl VAT)").set_value("125")
    next(button for button in app.button if button.label == "Save").click()
    app.run()

    assert not app.exception
    assert len(saved) == 1
    company_id, source_id, row_id, values = saved[0]
    assert (company_id, source_id, row_id) == (
        "company-a",
        "source-review",
        "row-review",
    )
    assert values["normalized_name"] == "Birch plywood 10 mm"
    assert values["material_type"] == "Wood Sheets"
    assert values["raw_price"] == "125"
    assert values["vat_mode"] == "excluded"
    completion = inspect.getsource(company_profile._process_pending_price_source_row_saves)
    assert '_set_price_source_action_notice("Saved")' not in completion


def test_price_lists_starts_with_compact_upload_and_keeps_library_closed(monkeypatch):
    sources = [
        {
            "source_id": f"source-{index}",
            "source_name": f"invoice-{index}.pdf",
            "category": "Mixed" if index == 1 else "Wood Sheets",
            "status": "partial",
            "processing_summary": {
                "total": 4,
                "material_types": (
                    ["Wood Sheets", "Metal Profiles"] if index == 1 else ["Wood Sheets"]
                ),
            },
            "company_suppliers": {"supplier_name": "Supplier Ltd"},
        }
        for index in (1, 2)
    ]
    monkeypatch.setattr(company_profile, "list_price_sources", lambda _access: sources)
    monkeypatch.setattr(company_profile, "list_price_catalog", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_material_jobs", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_unresolved_price_source_rows", lambda _access: [])

    app = _wait_for_price_lists_projections(
        AppTest.from_function(_render_price_lists_test).run()
    )
    markup = "\n".join(item.value for item in app.markdown)

    assert not app.exception
    assert "Add price source" in markup
    assert "Attach files or provide a link to a pricing page" not in markup
    assert "One PDF, XLSX or CSV" not in markup
    assert "Material prices" not in markup
    expander_labels = [item.proto.label for item in app.expander]
    assert not any("· 0 prices" in label for label in expander_labels)
    assert "Material Jobs · 0 jobs" not in expander_labels
    assert 'class="price-catalog-empty-row"' not in markup
    assert any(button.label == "Extract prices" for button in app.button)
    assert not any(field.label == "Department (optional)" for field in app.selectbox)
    assert not any(field.label == "Search" for field in app.text_input)
    assert not any(field.label == "Paste supplier page URL" for field in app.text_input)
    source_library = next(item for item in app.expander if item.proto.label == "Source library · 2")
    assert source_library.proto.expanded is False
    assert "Multiple departments" not in markup
    app = _open_price_test_group(app, "source-library")
    markup = "\n".join(item.value for item in app.markdown)
    assert "Multiple departments" in markup
    assert "Document type" in markup


def test_price_lists_renders_upload_before_background_projections(monkeypatch):
    pending = {
        name: Future()
        for name in ("sources", "catalog", "review", "material_jobs")
    }
    monkeypatch.setattr(
        company_profile,
        "submit_price_lists_projection_jobs",
        lambda **_kwargs: pending,
    )

    app = AppTest.from_function(_render_price_lists_test).run()
    markup = "\n".join(item.value for item in app.markdown)

    assert not app.exception
    assert "Add price source" in markup
    assert any(button.label == "Extract prices" for button in app.button)
    assert 'Loading catalog<span class="costerly-waiting-dots">…</span>' not in markup
    assert "Wood" in [item.proto.label for item in app.expander]
    app = _open_price_test_group(app, "Wood")
    markup = "\n".join(item.value for item in app.markdown)
    assert 'Loading catalog<span class="costerly-waiting-dots">…</span>' in markup
    assert "Loading Material Jobs…" not in markup
    assert "Loading Review…" not in markup
    assert "Loading Source Library…" not in markup


def test_url_source_details_keep_original_action_in_heading_without_loading_file(monkeypatch):
    monkeypatch.setattr(
        company_profile,
        "load_price_source_rows",
        lambda *_args: [
            {
                "raw_description": "Steel profile",
                "raw_price": 40,
                "raw_currency": "ILS",
                "raw_unit": "m",
                "normalized_price": 40,
                "calculation_unit": "m",
                "purchase_unit": "m",
                "conversion_factor": 1,
                "raw_vat_included": False,
                "result_status": "new",
                "confidence": 96,
                "evidence": {"material_type": "Metal Profiles"},
            }
        ],
    )
    monkeypatch.setattr(
        company_profile,
        "load_price_source_bytes",
        lambda *_args: pytest.fail("URL details must not download stored source bytes"),
    )

    app = AppTest.from_function(_render_url_price_source_details_test).run()
    markup = "\n".join(item.value for item in app.markdown)
    rendered_text = "\n".join([markup, *(item.value for item in app.caption)])

    assert not app.exception
    assert "Supplier Ltd" in markup
    assert "Multiple departments" in markup
    assert "Mixed materials" in markup
    assert "INV-204" in rendered_text
    assert "09/25/26" in rendered_text
    assert "VAT ₪18" in rendered_text
    assert "TC 0.042" in rendered_text
    assert "Material Type" in markup
    assert "Excluded" in markup
    assert "$" not in rendered_text
    assert len(app.columns) >= 2
    assert len(app.get("link_button")) == 1


def test_machinery_subcontractor_flow_can_add_a_name(monkeypatch):
    writes = []
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    monkeypatch.setattr(
        company_profile,
        "create_or_get_supplier",
        lambda _access, name: writes.append(("supplier", name)) or {"supplier_id": "supplier-1"},
    )
    monkeypatch.setattr(
        company_profile,
        "save_company_machinery",
        lambda _access, **values: writes.append(("machine", values)),
    )
    monkeypatch.setattr(
        company_profile,
        "deactivate_supplier_services",
        lambda _access, **values: writes.append(("deactivate", values)),
    )
    monkeypatch.setattr(
        company_profile,
        "save_supplier_service",
        lambda _access, **values: writes.append(("service", values)),
    )
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    app.get("button_group")[0].set_value("No")
    app.run()
    assert not app.slider
    supplier_select = next(
        field for field in app.selectbox if field.label == "Regular subcontractor"
    )
    assert supplier_select.options == [
        "No regular subcontractor",
        "Add new subcontractor...",
    ]
    supplier_select.set_value("Add new subcontractor...")
    app.run()
    labels = [field.label for field in app.text_input]
    assert "New subcontractor name" in labels
    assert "Regular subcontractor?" not in [field.label for field in app.radio]
    assert "Supplier pricing method" not in [field.label for field in app.selectbox]
    assert "Typical lead time, days" not in [field.label for field in app.number_input]

    next(
        field for field in app.text_input
        if field.label == "New subcontractor name"
    ).set_value("Cut Co")
    next(button for button in app.button if button.label == "Save").click()
    app.run()

    assert ("supplier", "Cut Co") in writes
    service = next(value for kind, value in writes if kind == "service")
    machine = next(value for kind, value in writes if kind == "machine")
    assert machine["estimate_level"] is None
    assert service["supplier_id"] == "supplier-1"
    assert service["pricing_method"] == "quote_only"
    assert "typical_lead_time_days" not in service


def test_sheet_laser_has_exception_checkboxes_without_costing_method(monkeypatch):
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    app.get("button_group")[6].set_value("Yes")
    app.run()

    assert [field.label for field in app.checkbox] == [
        "Copper / brass",
        "Bevel cutting",
    ]
    assert "Costing method" not in [field.label for field in app.selectbox]
    assert not any(
        field.label.startswith("Operator rate / hour")
        for field in app.text_input
    )


@pytest.mark.parametrize("machine_index", [12, 13])
def test_painting_capabilities_do_not_ask_for_costing_method(
    monkeypatch,
    machine_index,
):
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    app.get("button_group")[machine_index].set_value("Yes")
    app.run()

    assert "Costing method" not in [field.label for field in app.selectbox]


def test_missing_supplier_price_does_not_add_market_pricing_copy():
    spec = machinery.MACHINE_SPEC_BY_CODE["finish_powder_booth"]

    assert company_profile._machinery_saved_summary(
        spec,
        {"availability_status": "not_in_house"},
        [],
        {},
    ) == ""


def test_machinery_subcontractor_can_be_selected_or_removed(monkeypatch):
    writes = []
    monkeypatch.setattr(
        company_profile,
        "list_company_machinery",
        lambda _access: [
            {
                "machine_code": "wood_cnc_router",
                "availability_status": "not_in_house",
                "capabilities": {},
                "pricing_method": "unknown",
                "pricing": {},
            }
        ],
    )
    monkeypatch.setattr(
        company_profile,
        "list_company_suppliers",
        lambda _access: [
            {"supplier_id": "supplier-1", "supplier_name": "Cut Co"},
            {"supplier_id": "supplier-2", "supplier_name": "Laser Co"},
        ],
    )
    monkeypatch.setattr(
        company_profile,
        "list_supplier_services",
        lambda _access: [
            {"supplier_id": "supplier-1", "machine_code": "wood_cnc_router"}
        ],
    )
    monkeypatch.setattr(
        company_profile,
        "save_company_machinery",
        lambda _access, **values: writes.append(("machine", values)),
    )
    monkeypatch.setattr(
        company_profile,
        "deactivate_supplier_services",
        lambda _access, **values: writes.append(("deactivate", values)),
    )
    monkeypatch.setattr(
        company_profile,
        "save_supplier_service",
        lambda _access, **values: writes.append(("service", values)),
    )
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    next(button for button in app.button if button.label == "⌄").click()
    app.run()
    subcontractor_level = next(
        field for field in app.slider
        if field.label.startswith("Estimate reserve")
    )
    assert subcontractor_level.value == 3
    assert subcontractor_level.label == (
        "Estimate reserve :gray[Standard reserve]"
    )
    subcontractor_level.set_value(5)
    app.run()
    subcontractor_level = next(
        field for field in app.slider
        if field.label.startswith("Estimate reserve")
    )
    assert subcontractor_level.label == (
        "Estimate reserve :gray[Maximum reserve]"
    )
    supplier_select = next(
        field for field in app.selectbox if field.label == "Regular subcontractor"
    )
    assert supplier_select.value == "Cut Co"
    assert supplier_select.options == [
        "No regular subcontractor",
        "Cut Co",
        "Laser Co",
        "Add new subcontractor...",
    ]

    supplier_select.set_value("No regular subcontractor")
    next(button for button in app.button if button.label == "Save").click()
    app.run()

    assert any(kind == "deactivate" for kind, _value in writes)
    assert not any(kind == "service" for kind, _value in writes)
    machine = next(value for kind, value in writes if kind == "machine")
    assert machine["estimate_level"] == 5


def test_saved_machinery_row_is_collapsed_with_summary_and_can_reopen(monkeypatch):
    monkeypatch.setattr(
        company_profile,
        "list_company_machinery",
        lambda _access: [
            {
                "machine_code": "wood_cnc_router",
                "availability_status": "in_house",
                "capabilities": {
                    "work_area_x_mm": 2500,
                    "work_area_y_mm": 1300,
                    "solid_wood": True,
                },
                "pricing_method": "unknown",
                "pricing": {},
            }
        ],
    )
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    assert any(button.label == "Save" for button in app.button)
    markup = " ".join(item.value for item in app.markdown)
    assert "In-house · 2.5 × 1.3 m" in markup

    next(button for button in app.button if button.label == "⌄").click()
    app.run()
    assert any(button.label == "Save" for button in app.button)
    checkbox_labels = [field.label for field in app.checkbox]
    assert checkbox_labels == [
        "Solid wood",
        "Horizontal drilling",
        "5-axis machining",
    ]


def test_internal_support_capability_does_not_ask_for_subcontractor(monkeypatch):
    saved_rows = []
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    monkeypatch.setattr(
        company_profile,
        "save_company_machinery",
        lambda _access, **values: saved_rows.append(values),
    )
    monkeypatch.setattr(
        company_profile,
        "deactivate_supplier_services",
        lambda _access, **_values: None,
    )
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    app.get("button_group")[4].set_value("No")
    app.run()

    assert "Regular subcontractor (optional)" not in [
        field.label for field in app.text_input
    ]
    next(button for button in app.button if button.label == "Save").click()
    app.run()
    assert saved_rows[-1]["machine_code"] == "wood_solid_preparation"
    assert saved_rows[-1]["availability_status"] == "not_in_house"


def test_detailed_internal_capability_saves_no_without_details(monkeypatch):
    saved_rows = []
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    monkeypatch.setattr(
        company_profile,
        "save_company_machinery",
        lambda _access, **values: saved_rows.append(values),
    )
    monkeypatch.setattr(
        company_profile,
        "deactivate_supplier_services",
        lambda _access, **_values: None,
    )
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    app.get("button_group")[3].set_value("No")
    app.run()

    next(button for button in app.button if button.label == "Save").click()
    app.run()
    assert not any(button.label in {"⌄", "⌃"} for button in app.button)
    assert saved_rows[-1]["machine_code"] == "wood_veneer_press"
    assert saved_rows[-1]["availability_status"] == "not_in_house"


@pytest.mark.parametrize(
    ("machine_index", "expected_labels"),
    [
        (
            3,
            ["Press length (m) *", "Press width (m) *", "Pressing force (t) *"],
        ),
        (
            8,
            ["Table length (m) *", "Table width (m) *", "Pressing force (t) *"],
        ),
    ],
)
def test_press_yes_asks_only_area_and_force(
    monkeypatch,
    machine_index,
    expected_labels,
):
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    app.get("button_group")[machine_index].set_value("Yes")
    app.run()

    assert [field.label for field in app.text_input] == expected_labels
    assert not app.selectbox
    assert not app.checkbox


def test_availability_only_machine_asks_no_detail_questions(monkeypatch):
    saved_rows = []
    monkeypatch.setattr(company_profile, "list_company_machinery", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_company_suppliers", lambda _access: [])
    monkeypatch.setattr(company_profile, "list_supplier_services", lambda _access: [])
    monkeypatch.setattr(
        company_profile,
        "save_company_machinery",
        lambda _access, **values: saved_rows.append(values),
    )
    monkeypatch.setattr(
        company_profile,
        "deactivate_supplier_services",
        lambda _access, **_values: None,
    )
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Machinery"
    app.run()

    app.get("button_group")[1].set_value("Yes")
    app.run()

    next(button for button in app.button if button.label == "Save").click()
    app.run()
    assert not app.text_input
    assert not app.selectbox
    assert not app.checkbox
    assert saved_rows[-1]["machine_code"] == "wood_panel_saw"
    assert saved_rows[-1]["availability_status"] == "in_house"


def test_machinery_uses_grouped_full_width_table_contract():
    source = (Path(__file__).parents[1] / "screens/company_profile.py").read_text()
    css = (Path(__file__).parents[1] / "styles/company_profile.py").read_text()
    base_css = (Path(__file__).parents[1] / "styles/base.py").read_text()

    assert 'key=f"company_machinery_group_{industry}"' in source
    assert 'f\'<span>{escape(title)}</span>\'' in source
    assert '<span>Available in-house?</span>' in source
    assert 'st.segmented_control(' in source
    assert '["Not answered", "Yes", "No"]' in source
    assert 'key=f"{row_key}_detail"' in source
    assert "st.caption(spec.description)" not in source
    assert "Tell us what is available in-house" not in source
    assert "company-machinery-table-head" in css
    assert "#FFFDF5" in css
    assert "#F7FBF8" in css
    assert "#FDF8F9" in css
    assert '"Yes": "yes"' in source
    assert '"No": "no"' in source
    assert "machinery-selected-{availability_class}" in source
    assert ":has(.machinery-selected-yes)" in css
    assert ":has(.machinery-selected-no)" in css
    assert "button:nth-of-type(2)" in css
    assert "button:nth-of-type(3)" in css
    assert "#DCE9DF" in css
    assert "#EBDCDF" in css
    assert "costerly-checkbox-checked" in base_css
    assert '[data-testid="stCheckbox"][data-selected="true"]' in base_css
    assert 'label[data-selected="true"] > div:first-of-type' in base_css
    assert "input.checked" in base_css
    assert "MutationObserver" in base_css
    assert "--primitive-interaction-blue: #4F8FCB;" in base_css
    assert "background-color: var(--color-interaction-blue) !important;" in base_css
    assert "gap: 8px !important;" in css
    assert "margin-bottom: 16px;" in css
    assert "box-sizing: border-box;" in css
    assert "margin: 0 auto;" in css
    assert "transform: translateY(8px);" in css
    assert "justify-content: center;" in css
    assert "gap: 18px !important;" in css
    assert "#E5F1FC" in css
    assert "#4F8FCB" in css
    assert "width: min(100%, 304px);" in css
    assert "st.pills(" in source
    assert 'button[data-testid="stBaseButton-pillsActive"]' in css
    assert "Regular subcontractor?" not in source
    assert "Accept external work" not in source
    assert 'st.columns([2, 1])' in source
    assert 'help="Close details"' not in source
    assert 'grid-template-columns: minmax(0, 1.45fr) minmax(330px, 1fr) minmax(36px, 0.13fr);' in css


def test_machinery_save_is_the_confirmation_for_removing_in_house_capability():
    source = (Path(__file__).parents[1] / "screens/company_profile.py").read_text()

    assert "Confirm this is no longer in-house" not in source
    assert "company_machinery_notice:" in source
    assert '"Machinery saved"' in source


def test_machinery_costing_method_labels_are_short_and_preserve_rate_semantics():
    labels = [item[0] for item in company_profile.IN_HOUSE_PRICING_OPTIONS.values()]

    assert labels == [
        "Not provided",
        "Per machine hour",
        "Per sheet",
        "Per part",
        "Per job",
        "Quote each job",
    ]
    assert all("Customer" not in label and "Internal" not in label for label in labels)
    assert not hasattr(company_profile, "MACHINE_TIME_PRICING_OPTIONS")


def test_owner_can_confirm_member_access_removal_from_users_tab(monkeypatch):
    removed = []
    monkeypatch.setattr(
        company_profile,
        "load_company_members",
        lambda _access: [
            {
                "User ID": "user-1",
                "Email": "owner@example.com",
                "Role": "Company Admin",
            },
            {
                "User ID": "user-2",
                "Email": "member@example.com",
                "Role": "Team Member",
            },
        ],
    )
    monkeypatch.setattr(
        company_auth,
        "remove_company_member",
        lambda _access, member_id: removed.append(member_id),
    )

    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Users"
    app.session_state["_company_user_remove_id"] = "user-2"
    app.run()

    markup = "".join(item.value for item in app.markdown)
    assert markup.count("data-company-user-delete") == 1
    assert 'data-member-id="user-2"' in markup
    assert "Remove access for member@example.com?" in " ".join(
        item.value for item in app.warning
    )
    next(button for button in app.button if button.label == "Remove Access").click()
    app.run()

    assert removed == ["user-2"]
    assert app.session_state["company_profile_tab"] == "Users"
    markup = "".join(item.value for item in app.markdown)
    assert 'data-profile-save-action="users_remove"' in markup
    assert 'data-profile-save-ok="true"' in markup
    assert not app.success


def test_company_metrics_reuses_object_detail_table_contract():
    html = company_metrics_view.table_html(
        (("Facility / Rent / Arnona", (
            ("rent_facilities_cost", "Rent"),
            ("arnona_facilities_cost", "Arnona"),
        )),),
        {"rent_facilities_cost": 1000, "arnona_facilities_cost": 500},
        18,
        editable=True,
    )
    assert "object-detail-table object-detail-table--cols-4 company-metrics-table" in html
    assert "object-detail-table-head-row" in html
    assert "object-detail-group-summary company-metrics-group-summary" in html
    assert html.count('contenteditable="true"') == 4
    assert html.count("company-metrics-monthly-input") == 2
    assert 'data-company-metrics-vat>—</span>' in html
    assert 'company-metrics-total-input" data-company-metrics-total' in html
    assert "Total monthly overhead expenses" in html
    assert 'data-company-metrics-grand-total>₪1\u202f680</span>' in html


def test_company_metrics_zero_clears_on_focus_but_formats_on_blur():
    source = Path("ui/js_guards.py").read_text()
    guard = source.split("def install_company_metrics_input_guard", 1)[1].split(
        "def signal_app_ready_to_embed", 1
    )[0]

    assert 'input.textContent = Number(cleaned) === 0 ? "" : cleaned;' in guard
    assert "input.textContent = formatMoney(readNumber(input.textContent));" in guard
    assert "const pricing = pricingInput(event.target);" in guard
    assert "pricing.textContent = Number(cleaned) === 0 ? \"\" : cleaned;" in guard
    assert "if (pricing) pricing.textContent = formatPercent(pricing.textContent);" in guard
    assert 'parentDoc.addEventListener("pointerdown", handlePointerDown, true);' in guard


def test_labor_position_list_uses_compact_labels_and_keeps_legacy_display():
    assert company_profile.LABOR_DEPARTMENTS == {
        "management": "Management",
        "office": "Office",
        "production": "Production",
    }
    assert ("general_worker", "Worker") in company_profile.LABOR_POSITIONS["production"]
    assert ("painter_finisher", "Painter") in company_profile.LABOR_POSITIONS["production"]
    assert ("designer_draftsperson", "Designer") in company_profile.LABOR_POSITIONS["office"]
    assert not any(
        code == "cabinetmaker_joiner"
        for code, _label in company_profile.LABOR_POSITIONS["production"]
    )
    assert not any(
        code == "purchasing_manager"
        for code, _label in company_profile.LABOR_POSITIONS["office"]
    )
    assert company_profile._labor_position_label("cabinetmaker_joiner") == "Carpenter"
    assert company_profile._labor_position_label("purchasing_manager") == "Purchasing Manager"


@pytest.mark.parametrize(
    ("pay_type", "pay_values", "expected"),
    [
        (
            "monthly_salary",
            {"gross_monthly_salary": 12_000},
            {
                "gross_monthly_salary": 12_000.0,
                "gross_hourly_rate": None,
                "monthly_hours": None,
                "employment_factor": 1.25,
                "total_hourly_cost": None,
                "total_monthly_cost": 15_000.0,
            },
        ),
        (
            "hourly_rate",
            {"gross_hourly_rate": 65, "monthly_hours": 160},
            {
                "gross_monthly_salary": None,
                "gross_hourly_rate": 65,
                "monthly_hours": 160.0,
                "employment_factor": 1.25,
                "total_hourly_cost": 81.25,
                "total_monthly_cost": 13_000.0,
            },
        ),
    ],
)
def test_add_company_employee_writes_only_selected_pay_model(
    monkeypatch, pay_type, pay_values, expected
):
    access = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-a", "owner", "token"
    )
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    inserted = []

    class Query:
        def insert(self, values):
            inserted.append(values)
            return self

        def execute(self):
            return type("Result", (), {"data": [inserted[-1]]})()

    class Client:
        def table(self, name):
            assert name == "company_employees"
            return Query()

    client = Client()
    monkeypatch.setattr(company_profile, "get_supabase_client", lambda: client)
    monkeypatch.setattr(company_profile, "assert_company_owner", lambda *_args: None)

    company_profile.add_company_employee(
        access,
        worker_name=" Guy ",
        department="production",
        position_code="general_worker",
        pay_type=pay_type,
        **pay_values,
    )

    assert inserted == [{
        "company_id": "company-a",
        "worker_name": "Guy",
        "department": "production",
        "position_code": "general_worker",
        "pay_type": pay_type,
        **expected,
    }]


def test_labor_pay_values_are_whole_and_factor_uses_two_decimals():
    payload = company_profile._company_employee_payload(
        worker_name="Worker",
        department="production",
        position_code="general_worker",
        pay_type="hourly_rate",
        gross_hourly_rate=50,
        monthly_hours=160,
        employment_factor=1.256,
    )
    assert payload["gross_hourly_rate"] == 50
    assert payload["monthly_hours"] == 160
    assert payload["employment_factor"] == 1.26
    assert payload["total_hourly_cost"] == 63.0
    assert payload["total_monthly_cost"] == 10_080.0
    with pytest.raises(ValueError, match="Hourly rate must be a whole number"):
        company_profile._company_employee_payload(
            worker_name="Worker",
            department="production",
            position_code="general_worker",
            pay_type="hourly_rate",
            gross_hourly_rate=50.5,
            monthly_hours=160,
        )
    with pytest.raises(ValueError, match="whole number"):
        company_profile._company_employee_payload(
            worker_name="Worker",
            department="production",
            position_code="general_worker",
            pay_type="hourly_rate",
            gross_hourly_rate=50,
            monthly_hours=160.5,
        )


def test_update_company_employee_is_scoped_to_company_and_worker(monkeypatch):
    access = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-a", "owner", "token"
    )
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    writes = []
    filters = []

    class Query:
        def update(self, values):
            writes.append(values)
            return self

        def eq(self, field, value):
            filters.append((field, value))
            return self

        def execute(self):
            return type("Result", (), {"data": [{
                "company_id": "company-a",
                "employee_id": "employee-1",
                **writes[-1],
            }]})()

    class Client:
        def table(self, name):
            assert name == "company_employees"
            return Query()

    monkeypatch.setattr(company_profile, "get_supabase_client", Client)
    monkeypatch.setattr(company_profile, "assert_company_owner", lambda *_args: None)

    company_profile.update_company_employee(
        access,
        "employee-1",
        worker_name="Guy",
        department="production",
        position_code="general_worker",
        pay_type="monthly_salary",
        gross_monthly_salary=9_000,
    )

    assert filters == [
        ("company_id", "company-a"),
        ("employee_id", "employee-1"),
    ]
    assert writes[-1]["gross_monthly_salary"] == 9_000


def test_archive_company_employee_retains_row_and_scopes_update(monkeypatch):
    access = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-a", "owner", "token"
    )
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    writes = []
    filters = []

    class Query:
        def update(self, values):
            writes.append(values)
            return self

        def eq(self, field, value):
            filters.append(("eq", field, value))
            return self

        def is_(self, field, value):
            filters.append(("is", field, value))
            return self

        def execute(self):
            return type("Result", (), {"data": [{
                "company_id": "company-a",
                "employee_id": "employee-1",
                **writes[-1],
            }]})()

    class Client:
        def table(self, name):
            assert name == "company_employees"
            return Query()

    monkeypatch.setattr(company_profile, "get_supabase_client", Client)
    monkeypatch.setattr(company_profile, "assert_company_owner", lambda *_args: None)

    archived = company_profile.archive_company_employee(access, "employee-1")

    assert set(writes[-1]) == {"deleted_at"}
    assert archived["deleted_at"].endswith("+00:00")
    assert filters == [
        ("eq", "company_id", "company-a"),
        ("eq", "employee_id", "employee-1"),
        ("is", "deleted_at", "null"),
    ]


def test_labor_costs_apply_factor_and_hours_only_to_hourly_workers():
    hourly = {
        "pay_type": "hourly_rate",
        "gross_hourly_rate": 50,
        "monthly_hours": 160,
        "employment_factor": 1.25,
    }
    monthly = {
        "pay_type": "monthly_salary",
        "gross_monthly_salary": 12_000,
        "employment_factor": 1.25,
    }

    assert company_profile._labor_hourly_cost(hourly) == 62.5
    assert company_profile._labor_hourly_cost(monthly) is None
    assert company_profile._labor_monthly_cost(hourly) == 10_000
    assert company_profile._labor_monthly_cost(monthly) == 15_000

    overridden = company_profile._company_employee_payload(
        worker_name="Worker",
        department="production",
        position_code="general_worker",
        pay_type="hourly_rate",
        gross_hourly_rate=50,
        monthly_hours=160,
        employment_factor=1.25,
        total_hourly_cost=70,
        total_monthly_cost=11_000,
    )
    assert overridden["total_hourly_cost"] == 70
    assert overridden["total_monthly_cost"] == 11_000


def test_company_pricing_cost_uses_compact_overhead_inputs_and_bridge(monkeypatch):
    pricing_saves = []
    monkeypatch.setattr(
        company_profile,
        "save_company_pricing",
        lambda _access, values: pricing_saves.append(values),
    )

    company_profile.st.session_state.clear()
    access = company_auth.CompanyAccess("user-1", "owner@example.com", "company-a", "owner", "token")
    snapshot = json.dumps({"nonce": "pricing-test", "settings": {field: 1 for field in company_profile.PRICING_SETTING_FIELDS}})
    assert company_profile._consume_company_pricing_snapshot(access, snapshot) == "Pricing Cost saved"
    assert pricing_saves and pricing_saves[-1]["vat_percent"] == 1
    html = company_metrics_view.pricing_table_html({}, editable=True)
    assert html.count("company-pricing-input") == (
        len(company_profile.PRICING_SETTING_FIELDS) + len(company_profile.PRICING_MINIMUM_FIELDS)
    )
    assert html.index("Delivery") < html.index("Installation") < html.index("Consumables")
    assert html.index("Consumables") < html.index("Paint consumables") < html.index("Packaging")
    assert html.index("Management buffer") < html.index("Warranty reserve")
    assert html.index("Default sale markup") < html.index("VAT rate")
    company_profile.st.session_state.clear()


def test_company_pricing_table_has_no_internal_row_rules():
    css = Path("styles/company_profile.py").read_text()

    assert ".company-pricing-row .object-detail-table-cell {\n            min-height: 51px;\n            border-bottom: 0;" in css
    assert ".company-pricing-divider { height: 18px; background: var(--color-surface); border-bottom: 0; }" in css


def test_company_pricing_tooltips_explain_each_calculation_base():
    html = company_metrics_view.pricing_table_html({}, editable=True)

    assert "sale price of all objects" in html
    assert "primary material cost" in html
    assert "coating material cost" in html
    assert "object self-cost" in html
    assert "VAT is shown separately from revenue" in html
    assert "data-tooltip=" in html
    assert "title=" not in html
    assert "company-pricing-empty" in html
    css = Path("styles/company_profile.py").read_text()
    assert ".company-pricing-empty { background: transparent; }" in css
    assert ".company-pricing-help:hover::after" in css
    assert ".company-pricing-table.object-detail-table {" in css
    assert "overflow: visible;" in css


def test_labor_input_change_synchronizes_editable_totals():
    company_profile.st.session_state.clear()
    company_profile.st.session_state.update({
        "labor_test_gross_hourly_rate": "50",
        "labor_test_monthly_hours": "160",
        "labor_test_employment_factor": "1.25",
    })

    company_profile._sync_labor_totals("labor_test", "hourly_rate")

    assert company_profile.st.session_state["labor_test_total_hourly_cost"] == "₪63"
    assert company_profile.st.session_state["labor_test_total_monthly_cost"] == "₪10\u202f000"


def test_labor_form_reset_rotates_widget_keys_and_clears_edit_mode():
    company_profile.st.session_state.clear()
    company_profile.st.session_state.update({
        "_labor_form_reset_pending": True,
        "_labor_form_version": 4,
        "_labor_edit_employee_id": "employee-1",
        "labor_form_4_new_worker_name": "Guy",
    })
    company_profile._apply_labor_form_reset()
    assert company_profile.st.session_state["_labor_form_version"] == 5
    assert company_profile.st.session_state["_labor_edit_employee_id"] == ""
    assert "labor_form_4_new_worker_name" not in company_profile.st.session_state


def test_labor_list_renders_before_editor_and_uses_profile_fonts():
    source = (Path(__file__).parents[1] / "screens/company_profile.py").read_text()
    render_source = source.split("def _render_labor_costs", 1)[1].split(
        "def _open_upload_screen", 1
    )[0]
    assert render_source.index("_render_employee_list(employees)") < render_source.index(
        'with st.container(key="company_labor_card"'
    )
    css = (Path(__file__).parents[1] / "styles/company_profile.py").read_text()
    assert ".company-profile-users th" in css
    assert "font-family: var(--font-mono) !important" in css
    assert ".company-profile-users td strong" in css
    shared_css = (Path(__file__).parents[1] / "styles/base.py").read_text()
    assert ".costerly-section-mark { transform: translateY(3px); }" in shared_css
    assert 'mark_class="company-profile-mark"' in source
    assert ".st-key-company_profile_actions {" in css
    assert "transform: translateY(10px);" in css
    assert '.st-key-company_profile_actions div[data-testid="stButton"] button {' in css
    assert "min-height: 36px !important;" in css
    assert "font-family: var(--font-sans) !important" in css


def test_company_logo_card_uses_profile_table_header_and_two_square_panels():
    screen_source = (
        Path(__file__).parents[1] / "screens/company_profile.py"
    ).read_text()
    logo_source = screen_source.split("def _render_company_logo_card", 1)[1].split(
        "def _render_owner_bank_details", 1
    )[0]
    css = (Path(__file__).parents[1] / "styles/company_profile.py").read_text()

    assert '<div class="company-logo-table-heading">Company Logo</div>' in logo_source
    assert '<h3>Company Logo</h3>' not in logo_source
    assert "converted to a standard square PNG" not in logo_source
    assert "upload_column, preview_column = st.columns(" in logo_source
    assert 'type=["png", "svg", "pdf"]' in logo_source
    assert 'body = "<span>Logo</span>"' in screen_source
    assert "else current_logo" in logo_source
    assert 'button_label = "Change Logo" if reference else "Save Logo"' in logo_source
    assert "disabled=pending_logo is None" in logo_source
    assert ".company-logo-table-heading {" in css
    assert ".st-key-company_logo_body" in css
    assert (
        ".st-key-company_logo_body {\n"
        "            padding: var(--profile-action-gap) 28px 28px;"
    ) in css
    assert "max-width: 760px;" in css
    assert "height: 220px;" in css
    assert 'content: "Drop or Upload\\\\A PNG/SVG/PDF";' in css
    assert "gap: var(--profile-action-gap) !important;" in css
    assert "margin-top: 0 !important;" in css
    assert 'button_label = "Change Logo" if reference else "Save Logo"' in logo_source
    assert "install_company_logo_picker_guard()" in logo_source
    assert "disabled=pending_logo is None and not reference" in logo_source
    base_css = (Path(__file__).parents[1] / "styles/base.py").read_text()
    assert "--profile-action-gap: var(--space-6);" in base_css
    assert "company-logo-notice-dismiss 180ms ease 5s forwards" in css


def test_labor_existing_worker_opens_prefilled_edit_form(monkeypatch):
    monkeypatch.setattr(company_profile, "load_company_employees", lambda _access: [{
        "employee_id": "employee-1",
        "company_id": "company-a",
        "worker_name": "Guy",
        "department": "production",
        "position_code": "general_worker",
        "pay_type": "hourly_rate",
        "gross_monthly_salary": None,
        "gross_hourly_rate": 50,
        "monthly_hours": 160,
        "employment_factor": 1.25,
    }])
    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Labor Costs"
    app.session_state["_labor_edit_employee_id"] = "employee-1"
    app.run()

    assert not app.exception
    fields = {field.label: field for field in app.text_input}
    assert fields["Worker name"].value == "Guy"
    assert fields["Hourly Rate"].value == "50"
    assert fields["Average Hours per Month"].value == "160"
    assert fields["Employment Factor"].value == "1.25"
    assert fields["Total Hourly Cost"].value == "₪63"
    assert fields["Total Monthly Cost"].value == "₪10\u202f000"
    assert fields["Total Hourly Cost"].disabled is False
    assert fields["Total Monthly Cost"].disabled is False
    assert any(button.label == "Save Worker" for button in app.button)
    assert any(button.label == "Cancel Edit" for button in app.button)


def test_labor_edit_request_is_consumed_once_and_rejects_invalid_payloads():
    company_profile.st.session_state.clear()

    request = '{"employeeId":"employee-1","nonce":"request-1"}'
    assert company_profile._consume_labor_edit_request(request) == "employee-1"
    assert company_profile._consume_labor_edit_request(request) is None
    assert company_profile._consume_labor_edit_request("not-json") is None
    assert company_profile._consume_labor_edit_request(
        '{"employeeId":"","nonce":"request-2"}'
    ) is None


def test_labor_worker_table_uses_pencil_bridge_without_edit_selectbox():
    root = Path(__file__).parents[1]
    source = (root / "screens/company_profile.py").read_text()
    render_source = source.split("def _render_labor_costs", 1)[1].split(
        "def _open_upload_screen", 1
    )[0]
    component = (root / "ui/company_labor_bridge_component/index.html").read_text()
    css = (root / "styles/company_profile.py").read_text()

    assert "data-company-labor-edit" in source
    assert "data-company-labor-delete" in source
    assert 'aria-label="Edit worker"' in source
    assert 'aria-label="Remove worker"' in source
    assert 'st.selectbox(\n            "Edit worker"' not in render_source
    assert '[data-company-labor-edit], [data-company-labor-delete]' in component
    assert 'send("streamlit:setComponentValue"' in component
    assert ".company-labor-edit" in css
    assert ".company-labor-delete" in css
    assert ".st-key-company_labor_bridge_host" in css


def test_labor_table_keeps_compact_columns_and_aligned_totals():
    root = Path(__file__).parents[1]
    source = (root / "screens/company_profile.py").read_text()
    css = (root / "styles/company_profile.py").read_text()

    assert '<th colspan="5">Total Monthly</th>' in source
    assert '<th>Pay Details</th><th>Monthly</th>' in source
    assert 'class="company-labor-col-actions"' in source
    assert 'class="company-labor-col-worker"' in source
    assert 'class="company-labor-col-department"' in source
    assert 'class="company-labor-col-position"' in source
    assert 'class="company-labor-col-pay-type"' in source
    assert 'class="company-labor-col-details"' in source
    assert ".company-labor-col-actions" in css
    assert "width: 38px;" in css
    assert "flex-direction: column;" in css
    assert ".company-labor-col-details" in css
    assert "width: 146px;" in css
    assert "min-width: 0;" in css
    assert 'button:not([aria-haspopup="listbox"])' in css
    assert "box-sizing: border-box;" in css
    assert "border-left: 0 !important;" in css
    assert "border-right: 0 !important;" in css
    assert "align-items: flex-end !important;" in css
    assert '[data-testid="stWidgetLabel"]' in css


def test_labor_table_uses_short_pay_types_and_omits_employment_factor():
    hourly = {
        "pay_type": "hourly_rate",
        "gross_hourly_rate": 50,
        "monthly_hours": 160,
        "employment_factor": 1.25,
    }
    monthly = {
        "pay_type": "monthly_salary",
        "gross_monthly_salary": 12_000,
        "employment_factor": 1.25,
    }

    assert company_profile._labor_table_pay_type("hourly_rate") == "Hourly"
    assert company_profile._labor_table_pay_type("monthly_salary") == "Monthly"
    assert company_profile._labor_pay_details(hourly) == "₪50/h · 160h"
    assert company_profile._labor_pay_details(monthly) == "₪12\u202f000"
    assert "1.25" not in company_profile._labor_pay_details(hourly)


def test_labor_empty_amounts_use_zero_placeholders_and_structured_factor_help():
    root = Path(__file__).parents[1]
    source = (root / "screens/company_profile.py").read_text()

    assert source.count('placeholder="0"') >= 3
    assert 'if editing else "0"' not in source
    assert '"**Includes:**\\n"' in source
    assert "Planning multiplier for employer costs" not in source
    assert '"- Employer pension\\n"' in source
    assert '"**Excludes:**\\n"' in source
    assert '"- Overtime\\n"' in source


def test_company_employee_access_is_owner_only(monkeypatch):
    member = company_auth.CompanyAccess(
        "user-2", "member@example.com", "company-a", "member", "token"
    )
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: member)
    monkeypatch.setattr(
        company_profile,
        "get_supabase_client",
        lambda: pytest.fail("member access must stop before opening a database client"),
    )
    with pytest.raises(PermissionError):
        company_profile.load_company_employees(member)


def test_company_employees_migration_keeps_salary_data_owner_only():
    sql = (Path(__file__).parents[1] / "db/sql/2026_09_19_company_employees.sql").read_text()
    assert "create table if not exists public.company_employees" in sql
    assert "worker_name text not null" in sql
    assert "first_name" not in sql and "last_name" not in sql
    assert sql.count("and m.role = 'owner'") == 5
    assert "revoke all on public.company_employees from anon" in sql


def test_company_employee_factor_soft_delete_migration_is_non_destructive():
    sql = (
        Path(__file__).parents[1]
        / "db/sql/2026_09_20_company_employee_cost_factor_soft_delete.sql"
    ).read_text().lower()
    assert "add column if not exists employment_factor" in sql
    assert "add column if not exists deleted_at" in sql
    assert "default 1.25" in sql
    assert "where deleted_at is null" in sql
    assert "drop table" not in sql
    assert "drop column" not in sql
    assert "truncate" not in sql
    assert "delete from" not in sql


def test_company_employee_manual_totals_migration_retains_rows():
    sql = (
        Path(__file__).parents[1]
        / "db/sql/2026_09_20_company_employee_manual_totals.sql"
    ).read_text().lower()
    assert "add column if not exists total_hourly_cost" in sql
    assert "add column if not exists total_monthly_cost" in sql
    assert "where total_monthly_cost is null" in sql
    assert "drop table" not in sql
    assert "drop column" not in sql
    assert "truncate" not in sql
    assert "delete from" not in sql


def test_company_metrics_member_table_has_no_editable_cells_or_save_action():
    html = company_metrics_view.table_html(
        (("Utilities / Safety", (("electricity_cost", "Electricity"),)),),
        {"electricity_cost": 200},
        18,
        editable=False,
    )
    assert "contenteditable" not in html
    assert 'data-company-metrics-total>₪236</div>' in html


def test_other_spendings_flows_from_company_metrics_to_object_detail_pricing():
    assert company_profile.METRIC_GROUPS[-1] == (
        "Other Spendings",
        (("other_spendings_cost", "Other spendings"),),
    )
    assert overhead_engine._monthly_overhead_map()[-1] == (
        "other_spendings_cost",
        "Other spendings",
        "Other spendings",
    )
    save_html = company_metrics_view.save_action_html()
    assert "SAVE OVERHEAD EXPENSES" in save_html
    assert "<button" in save_html
    assert "href=" not in save_html


def test_company_metrics_uses_overhead_expenses_copy_everywhere(monkeypatch):
    table = company_metrics_view.table_html(
        (("Utilities / Safety", (("electricity_cost", "Electricity"),)),),
        {"electricity_cost": 200},
        18,
        editable=True,
    )
    assert "Overhead Expense" in table
    assert ">Expense<" not in table
    access = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-a", "owner", "token"
    )
    monkeypatch.setattr(company_profile, "save_company_metrics", lambda *_args: None)
    company_profile.st.session_state.clear()
    snapshot = json.dumps({"nonce": "copy-test", "settings": {}, "monthly": {}})
    assert (
        company_profile._consume_company_metrics_snapshot(access, snapshot)
        == "Overhead expenses saved"
    )


def test_company_profile_tabs_support_stateful_streamlit_dom():
    css = (Path(__file__).parents[1] / "styles/company_profile.py").read_text()
    assert '.st-key-company_profile_tab [role="tablist"]' in css
    assert '.st-key-company_profile_tab [role="tab"]' in css
    assert '[role="tab"][data-selected]' in css
    assert ".react-aria-SelectionIndicator" in css
    assert '[role="tablist"]::after' in css
    assert ".st-key-company_metrics_bridge_host" in css
    assert ':has(.st-key-company_metrics_bridge_host)' in css
    assert '[role="tab"][data-selected] p' in css
    assert '[role="tabpanel"]:has(.st-key-company_metrics_card)' in css
    assert '> [data-testid="stVerticalBlock"]' in css
    assert "padding: 0 20px;" in css


def test_company_metrics_bridge_does_not_navigate_parent_page():
    source = Path("ui/company_metrics_bridge_component/index.html").read_text()
    assert "streamlit:setComponentValue" in source
    assert "data-company-settings-save" in source
    assert "location.search" not in source
    assert "location.href" not in source


def test_company_action_bridge_copies_invitation_without_opening_it():
    source = Path("ui/company_labor_bridge_component/index.html").read_text()
    assert "data-company-invite-copy" in source
    assert "parentWindow.navigator.clipboard.writeText(value)" in source
    assert 'actionElement.textContent = "Copied"' in source
    assert "window.open" not in source


def test_only_company_metrics_save_bridge_is_fragment_scoped():
    source = Path("screens/company_profile.py").read_text()
    assert "@st.fragment\ndef _render_metrics_save" in source
    assert "@st.fragment\ndef _render_metrics(" not in source


def test_header_new_estimate_navigation_runs_before_render():
    source = Path("state/company_auth.py").read_text()
    header_source = Path("ui/app_header.py").read_text()

    assert 'set_screen("upload")' in source
    assert "reset_new_estimate_session(clear_upload_widget=True)" in source
    callback_source = source.split("def _open_new_estimate", 1)[1].split("def _open_projects", 1)[0]
    assert "st.query_params.clear()" in callback_source
    assert '("New Estimate", "header_new_estimate", on_new_estimate, False, None)' in header_source
    assert "st.rerun" not in source.split("def _open_new_estimate", 1)[1].split("def _open_last_estimate", 1)[0]


def test_last_estimate_always_reopens_through_file_review():
    source = Path("state/company_auth.py").read_text()
    callback_source = source.split("def _open_last_estimate", 1)[1].split("def render_account_control", 1)[0]

    assert 'set_screen("file_review")' in callback_source
    assert 'set_screen("objects")' not in callback_source
    assert "load_latest_estimate_route" not in callback_source


def test_company_details_saves_identity_and_bank_fields_together(monkeypatch):
    profile = {
        "company_name": "Workshop",
        "company_registration_number": "001234567",
        "legal_name_hebrew": "חברה",
        "legal_name": "Workshop Ltd",
        "bank_name": "Bank",
        "bank_number": "10",
        "branch_number": "20",
        "account_number": "30",
        "iban": "GB82WEST12345698765432",
        "swift": "DEUTDEFF",
    }
    writes = []
    monkeypatch.setattr(company_profile, "load_company_profile", lambda _access: profile)
    monkeypatch.setattr(
        company_profile,
        "save_company_profile",
        lambda _access, values: writes.append(values) or {"company_id": "company-a"},
    )
    monkeypatch.setattr(company_profile, "load_company_members", lambda _access: [])
    monkeypatch.setattr(
        company_profile,
        "load_company_metrics",
        lambda _access: ({"vat_percent": 18}, {}),
    )
    monkeypatch.setattr(company_auth, "create_company_join_url", lambda _access: "https://example.com/join/token")

    app = AppTest.from_function(_render_profile_test)
    app.session_state["test_profile_role"] = "owner"
    app.session_state["company_profile_tab"] = "Bank Details"
    app.run()
    next(button for button in app.button if button.label == "Save Bank Details").click()
    app.run()

    assert app.session_state["company_profile_tab"] == "Bank Details"
    assert any(button.label == "Save Bank Details" for button in app.button)
    assert writes[-1]["company_name"] == "Workshop"
    assert writes[-1]["legal_name_hebrew"] == "חברה"
    assert writes[-1]["legal_name"] == "Workshop Ltd"
    assert writes[-1]["iban"] == "GB82WEST12345698765432"
    assert writes[-1]["swift"] == "DEUTDEFF"


def test_save_company_metrics_updates_only_monthly_fields(monkeypatch):
    access = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-a", "owner", "token"
    )
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    writes = {}

    class Query:
        def __init__(self, table):
            self.table = table

        def update(self, values):
            writes[self.table] = values
            return self

        def eq(self, *_args):
            return self

        def execute(self):
            return type("Result", (), {"data": [{"company_id": "company-a"}]})()

    class Client:
        def table(self, name):
            return Query(name)

    monkeypatch.setattr(company_profile, "get_supabase_client", lambda: Client())
    monkeypatch.setattr(company_profile, "assert_company_owner", lambda *_args: None)

    monthly = {field: index for index, field in enumerate(company_profile.METRIC_MONTHLY_FIELDS)}
    company_profile.save_company_metrics(
        access,
        {
            "vat_percent": 18,
            "warranty_reserve_percent": 2.5,
            "management_buffer_percent": 4,
        },
        monthly,
    )

    assert "overhead_settings" not in writes
    assert set(writes["overhead_monthly"]) == {
        *company_profile.METRIC_MONTHLY_FIELDS,
    }


def test_new_company_pricing_row_includes_required_defaults(monkeypatch):
    access = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-new", "owner", "token"
    )
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    writes = []

    class Query:
        def __init__(self, table):
            self.table = table

        def update(self, values):
            writes.append(("update", self.table, values))
            return self

        def insert(self, values):
            writes.append(("insert", self.table, values))
            return self

        def eq(self, *_args):
            return self

        def execute(self):
            return type("Result", (), {"data": []})()

    class Client:
        def table(self, name):
            return Query(name)

    monkeypatch.setattr(company_profile, "get_supabase_client", lambda: Client())
    monkeypatch.setattr(company_profile, "assert_company_owner", lambda *_args: None)

    values = {field: 0 for field in company_profile.PRICING_SETTING_FIELDS}
    values.update({"vat_percent": 18, "warranty_reserve_percent": 7,
                   "management_buffer_percent": 6})
    company_profile.save_company_pricing(access, values)

    settings_insert = next(
        values for operation, table, values in writes
        if operation == "insert" and table == "overhead_settings"
    )
    assert settings_insert == {
        "company_id": "company-new",
        **company_profile.METRIC_SETTING_INSERT_DEFAULTS,
        **values,
    }


def test_company_metrics_format_whole_shekels_and_exempt_arnona_from_vat():
    assert company_profile._metric_money(10_000.49) == "₪10\u202f000"
    assert company_profile._metric_money(" ₪2,500.80 ") == "₪2\u202f501"
    assert company_profile._metric_vat("rent_facilities_cost", 10_000, 18) == 1_800
    assert company_profile._metric_vat("arnona_facilities_cost", 2_500, 18) == 0
    assert company_profile._metric_percent_text(18) == "18%"
    assert company_profile._metric_percent_text(2.5) == "2.5%"


def test_price_source_tax_invoice_uses_the_plain_invoice_label():
    assert company_profile._price_source_document_type_label("tax_invoice") == "Invoice"


@pytest.mark.parametrize(("raw", "formatted"), [
    ("0534000000", "+972 53 400 0000"),
    ("+972534000000", "+972 53 400 0000"),
    ("972 53 400 0000", "+972 53 400 0000"),
    ("0", "0"),
    ("", ""),
])
def test_company_profile_formats_israeli_phone(raw, formatted):
    assert company_profile._format_israeli_phone(raw) == formatted


def test_company_metrics_save_monthly_costs_as_whole_shekels(monkeypatch):
    access = company_auth.CompanyAccess(
        "user-1", "owner@example.com", "company-a", "owner", "token"
    )
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    writes = {}

    class Query:
        def __init__(self, table):
            self.table = table

        def update(self, values):
            writes[self.table] = values
            return self

        def eq(self, *_args):
            return self

        def execute(self):
            return type("Result", (), {"data": [{"company_id": "company-a"}]})()

    class Client:
        def table(self, name):
            return Query(name)

    monkeypatch.setattr(company_profile, "get_supabase_client", lambda: Client())
    monkeypatch.setattr(company_profile, "assert_company_owner", lambda *_args: None)

    company_profile.save_company_metrics(
        access,
        {},
        {field: 1234.6 for field in company_profile.METRIC_MONTHLY_FIELDS},
    )

    assert set(writes["overhead_monthly"].values()) == {1235}


def test_profile_partial_update_preserves_hidden_vat_and_country(monkeypatch):
    access = company_auth.CompanyAccess("user-1", "owner@example.com", "company-a", "owner", "token")
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    writes = []

    class Query:
        def __init__(self, table):
            self.table = table

        def select(self, *_args):
            return self

        def eq(self, *_args):
            return self

        def limit(self, *_args):
            return self

        def update(self, values):
            writes.append(values)
            return self

        def execute(self):
            if self.table == "company_members":
                return type("Response", (), {"data": [{"company_id": "company-a", "role": "owner"}]})()
            return type("Response", (), {"data": [{"company_id": "company-a"}]})()

    class Client:
        def table(self, name):
            return Query(name)

    monkeypatch.setattr(company_profile, "get_supabase_client", lambda: Client())
    company_profile.save_company_profile(access, {
        "company_name": " Workshop ",
        "legal_name": "Workshop Ltd",
    })
    assert writes == [{"company_name": "Workshop", "legal_name": "Workshop Ltd"}]
    assert "vat_file_number" not in writes[0]
    assert "address_country" not in writes[0]


def test_company_profile_reuses_auth_input_contract():
    css = (Path(__file__).parents[1] / "styles/company_profile.py").read_text()
    assert '[data-testid="InputInstructions"]' in css
    assert '[data-testid="stTextInputRootElement"]' in css
    assert '[data-testid="stTextInput"]:focus-within' in css
    assert "border: 1px solid #CEC5D1 !important" in css
    assert '.react-aria-ComboBox [role="group"]' in css
    assert '[role="group"][data-focus-within="true"]' in css
    assert '.react-aria-ComboBox input[role="combobox"]' in css
    assert '[role="option"][aria-selected="true"] [data-item-hl]' in css


def test_empty_price_catalog_uses_complete_card_geometry():
    css = (Path(__file__).parents[1] / "styles/company_profile.py").read_text()
    catalog_expander_rule = css.split(
        '.st-key-price_catalog_section [data-testid="stExpander"] {', 1
    )[1].split("}", 1)[0]
    source_library_rule = css.split(
        '.st-key-price_source_library_section [data-testid="stExpander"] {', 1
    )[1].split("}", 1)[0]

    assert ".price-catalog-empty-row {" in css
    assert "width: 100%;" in css
    assert 'border: 1px solid var(--color-border-soft) !important;' in catalog_expander_rule
    assert 'border: 1px solid var(--color-border-soft) !important;' in source_library_rule
    assert '+ [data-testid="stExpander"] {' in css
    assert "border-radius: 0 0 18px 18px !important;" in css
    assert '[data-testid="stExpander"] > details {' in css
    assert "border-radius: 0 0 17px 17px !important;" in css
    assert "justify-content: flex-start;" in css
    assert "text-align: left;" in css
    assert "background: transparent;" in css
    assert '[data-testid="stMarkdown"],' in css
    assert '[data-testid="stMarkdown"] > div,' in css
    assert '[data-testid="stMarkdownContainer"] {' in css
    assert "margin-bottom: 0 !important;" in css
    assert '[data-testid="stExpanderDetails"] > [data-testid="stVerticalBlock"] {' in css
    assert "min-height: 52px;\n            padding: 0 !important;" in css
    assert "box-shadow: 0 0 0 1px var(--color-border-soft)" not in catalog_expander_rule
    assert "box-shadow: 0 0 0 1px var(--color-border-soft)" not in source_library_rule


def test_shared_header_keeps_action_labels_visible_without_clipping():
    source = (Path(__file__).parents[1] / "ui/app_header.py").read_text()
    css = (Path(__file__).parents[1] / "styles/base.py").read_text()

    assert '("Admin", "open_platform_admin", on_admin, False, None)' in source
    assert '("All Projects", "open_projects", on_projects, False, None)' in source
    assert '("New Estimate", "header_new_estimate", on_new_estimate, False, None)' in source
    assert '("Last Estimate", "header_last_estimate", on_last_estimate, False, None)' in source
    assert "right: max(28px, calc((100vw - var(--post-upload-width)) / 2));" in css
    assert "flex: 0 0 auto !important;" in css
    assert "font-size: 10px !important;" in css
    assert "flex: 0 0 14px;" in css
    assert "height: 14px !important;" in css


def test_labor_card_spacing_and_disabled_select_placeholder_contract():
    css = (Path(__file__).parents[1] / "styles/company_profile.py").read_text()
    assert ".st-key-company_labor_card {\n            margin-top: 0;" in css
    assert '[data-testid="stTextInput"] input:disabled' in css
    assert ".st-key-company_labor_card input:disabled" not in css


def test_server_run_id_replaces_model_id_on_all_objects():
    result = {
        "rfq_run": {"run_id": "unknown_project_run_001"},
        "detected_objects": [
            {"run_id": "unknown_project_run_001", "object_id": "object-001"},
            {"run_id": "unknown_project_run_001", "object_id": "object-002"},
        ],
    }
    run_id = assign_server_run_id(result)
    assert run_id.startswith("run_")
    assert run_id != "unknown_project_run_001"
    assert result["rfq_run"]["run_id"] == run_id
    assert all(item["run_id"] == run_id for item in result["detected_objects"])


def test_one_creation_link_stores_only_hash_and_no_email_or_company_id():
    writes = []

    class InviteQuery:
        def insert(self, values):
            writes.append(values)
            return self

        def execute(self):
            return None

    class InviteClient:
        def table(self, name):
            assert name == "company_creation_invites"
            return InviteQuery()

    url = create_one_company_link(InviteClient(), "https://example.com", "Pilot company 1")
    parts = urlsplit(url)
    assert parts.path.startswith("/start/")
    token = parts.path.rsplit("/", 1)[-1]
    assert len(writes) == 1
    assert writes[0]["token_hash"] == invite_token_hash(token)
    assert writes[0]["label"] == "Pilot company 1"
    assert len(writes[0]["join_token"]) == 43
    assert writes[0]["join_token"] != token
    assert token not in str(writes)
    assert "company_id" not in url and "email" not in url


def test_live_schema_migration_precreates_staff_link_without_dropping_old_rpc():
    sql = (Path(__file__).parents[1] / "db/sql/2026_09_16_precreate_company_join_link.sql").read_text().lower()
    assert "add column if not exists join_token text" in sql
    assert "gen_random_bytes(32)" in sql
    assert "drop function" not in sql
    assert "drop table" not in sql
    assert "delete from" not in sql
    assert "truncate" not in sql
    assert "create function public.create_company_from_invite(" in sql
    assert "values (p_company_id, v_join_token)" in sql


def test_security_cutover_changes_access_only_and_preserves_rows():
    sql = (Path(__file__).parents[1] / "db/sql/2026_09_16_company_access_security_cutover.sql").read_text().lower()
    assert "revoke all privileges" in sql
    assert "rfq_estimate_pricing_overrides_anon_select" in sql
    assert "with (security_invoker = true)" in sql
    assert "create policy company_members_self_read" in sql
    assert "create policy company_member_read" in sql
    assert "create policy pricing_overrides_company_member" in sql
    assert "grant select, insert, update" in sql
    for forbidden in (
        "delete from", "truncate", "drop table", "drop view",
        "alter table public.companies add", "update public.", "insert into",
    ):
        assert forbidden not in sql


def test_company_join_url_has_only_random_token():
    token = new_invite_token()
    url = invite_url("https://example.com/?embed=true", token, "join")
    assert urlsplit(url).path == f"/join/{token}"
    assert parse_qs(urlsplit(url).query) == {"embed": ["true"]}
    wrapper = (Path(__file__).parents[1] / "cloudflare/index.html").read_text()
    redirects = (Path(__file__).parents[1] / "cloudflare/_redirects").read_text()
    assert "(?:start|join)" in wrapper
    assert 'appUrl.searchParams.set("invite", inviteToken)' in wrapper
    assert "/start/*  /index.html  200" in redirects
    assert "/join/*   /index.html  200" in redirects


def test_password_recovery_route_forwards_only_fragment_session_to_app():
    wrapper = (Path(__file__).parents[1] / "cloudflare/index.html").read_text()
    redirects = (Path(__file__).parents[1] / "cloudflare/_redirects").read_text()
    component = (
        Path(__file__).parents[1] / "ui/browser_session_component/index.html"
    ).read_text()
    assert 'appUrl.searchParams.set("auth_flow", "recovery")' in wrapper
    assert "appUrl.hash = window.location.hash" in wrapper
    assert 'recoveryFragment.get("type") === "recovery"' in wrapper
    assert "costerly:recovery-fragment-consumed" in wrapper
    assert "costerly:recovery-complete" in wrapper
    assert "/recover  /index.html  200" in redirects
    assert 'params.get("type") === "recovery"' in component
    assert 'params.get("access_token")' in component
    assert 'params.get("refresh_token")' in component
    assert 'window.sessionStorage.setItem(\n                  recoveryStorageKey' in component
    assert 'window.sessionStorage.getItem(recoveryStorageKey)' in component
    assert "host.sessionStorage.removeItem(key + ':recovery')" in (Path(__file__).parents[1] / 'ui/browser_session_component/session_storage.js').read_text()
    assert "window.sessionStorage.removeItem(storageKey)" in component


def test_shared_invites_use_public_https_application_only():
    assert public_app_url() == DEFAULT_PUBLIC_APP_URL
    assert public_app_url("https://app.costerly.ai/") == "https://app.costerly.ai/"
    for local_url in (
        "http://127.0.0.1:8580",
        "https://localhost:8580",
        "http://[::1]:8580",
    ):
        with pytest.raises(ValueError, match="local address|public https"):
            public_app_url(local_url)


def test_creation_link_rejects_local_url_before_database_write():
    class Client:
        def table(self, _name):
            raise AssertionError("A local invitation must not touch the database")

    with pytest.raises(ValueError, match="public https"):
        create_one_company_link(Client(), "http://127.0.0.1:8580", "Local")


@pytest.mark.parametrize("request_url", [
    "http://127.0.0.1:8580/?invite=token",
    "http://localhost:8501/?invite=token",
    "http://[::1]:8501/?invite=token",
])
def test_registration_rejects_explicit_local_browser_origins(monkeypatch, request_url):
    monkeypatch.setattr(
        company_auth.st,
        "context",
        type("Context", (), {"url": request_url})(),
    )
    with pytest.raises(PermissionError, match="public Costerly AI application"):
        company_auth.require_public_invitation_request()


@pytest.mark.parametrize("request_url", [
    "https://app.costerly.ai/start/token",
    "https://costerly-app.streamlit.app/?embed=true&invite=token",
    "http://testserver/",
    "",
])
def test_registration_allows_public_or_test_browser_origins(monkeypatch, request_url):
    monkeypatch.setattr(
        company_auth.st,
        "context",
        type("Context", (), {"url": request_url})(),
    )
    company_auth.require_public_invitation_request()


def _render_invitation_signup():
    from state import company_auth
    from use_cases.invite_links import new_invite_token

    company_auth.render_login_or_signup(
        company_auth.InvitationContext("create", new_invite_token())
    )


def test_invited_visitor_sees_registration_form():
    app = AppTest.from_function(_render_invitation_signup).run()
    assert not app.exception
    assert len(app.tabs) == 0
    assert any(button.label == "Create Company Account" for button in app.button)
    assert any(input_.key == "signup_email" for input_ in app.text_input)
    assert any(input_.key == "signup_company_name" for input_ in app.text_input)
    assert any(input_.key == "signup_password_confirm" for input_ in app.text_input)
    assert [button.label for button in app.button] == ["Create Company Account"]


def test_interrupted_creation_uses_existing_login_without_recreating_user(monkeypatch):
    calls = []
    monkeypatch.setattr(company_auth, "sign_in", lambda *_args: calls.append("signed in"))
    monkeypatch.setattr(company_auth, "sign_up", lambda *_args: calls.append("signed up"))
    company_auth.authenticate_invited_creator("owner@example.com", "Strong123", company_auth.InvitationContext("create", new_invite_token()))
    assert calls == ["signed in"]


def test_new_creator_signs_up_only_after_invalid_credentials(monkeypatch):
    calls = []

    def not_existing(*_args):
        calls.append("sign in attempted")
        raise company_auth.AuthApiError("Invalid login credentials", 400, "invalid_credentials")

    monkeypatch.setattr(company_auth, "sign_in", not_existing)
    monkeypatch.setattr(company_auth, "sign_up", lambda *_args: calls.append("signed up"))
    company_auth.authenticate_invited_creator("new@example.com", "Strong123", company_auth.InvitationContext("create", new_invite_token()))
    assert calls == ["sign in attempted", "signed up"]


def test_existing_email_with_wrong_password_gets_actionable_error(monkeypatch):
    monkeypatch.setattr(company_auth, "sign_in", lambda *_args: (_ for _ in ()).throw(
        company_auth.AuthApiError("Invalid login credentials", 400, "invalid_credentials")
    ))
    monkeypatch.setattr(company_auth, "sign_up", lambda *_args: (_ for _ in ()).throw(
        company_auth.AuthApiError("A user with this email address has already been registered", 422, "email_exists")
    ))
    with pytest.raises(company_auth.ExistingLoginPasswordError, match="already has a login"):
        company_auth.authenticate_invited_creator("owner@example.com", "Wrong123", company_auth.InvitationContext("create", new_invite_token()))


def test_existing_login_error_is_shown_at_password_without_extra_button(monkeypatch):
    def wrong_existing_password(*_args):
        raise company_auth.ExistingLoginPasswordError(
            "This email already has a login. Enter the password from your first attempt."
        )

    monkeypatch.setattr(company_auth, "authenticate_invited_creator", wrong_existing_password)
    app = AppTest.from_function(_render_invitation_signup).run()
    app.text_input(key="signup_company_name").set_value("Workshop")
    app.text_input(key="signup_email").set_value("owner@example.com")
    app.text_input(key="signup_password").set_value("Wrong123")
    app.text_input(key="signup_password_confirm").set_value("Wrong123")
    next(button for button in app.button if button.label == "Create Company Account").click().run()
    rendered = "\n".join(item.value for item in app.markdown)
    assert company_auth.EXISTING_EMAIL_REGISTRATION_MESSAGE in rendered
    assert 'data-auth-feedback-id="company-form-1"' in rendered
    assert any('data-auth-field="password"' in item.value for item in app.markdown)
    assert not any('data-auth-field="email"' in item.value for item in app.markdown)
    assert [button.label for button in app.button] == ["Create Company Account"]


@pytest.mark.parametrize("password", ["Current123", "legacy"])
def test_verified_invitation_creates_company_with_existing_login_in_one_submit(monkeypatch, password):
    documents = object()
    access = company_auth.CompanyAccess("user-1", "owner@example.invalid", "001", "owner", "test-token")
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    monkeypatch.setattr(company_auth, "current_legal_documents", lambda _: documents)
    monkeypatch.setattr(company_auth, "_server_client", object)
    monkeypatch.setattr(company_auth, "current_company_access", lambda: access)
    monkeypatch.setattr(company_auth, "invitation_from_url", lambda: invitation)
    calls = []

    def existing_email(*_args, **_kwargs):
        calls.append("signup")
        raise company_auth.ExistingLoginPasswordError(company_auth.EXISTING_EMAIL_REGISTRATION_MESSAGE)

    def sign_in(email, entered_password, *, invitation_documents):
        assert (email, entered_password, invitation_documents) == (access.email, password, documents)
        company_auth.clear_auth_session()
        calls.append("sign-in")

    def create_company(owner, name, token):
        assert (owner, name, token) == (access, "Second Workshop", invitation.token)
        calls.append("create")
        return "002"

    monkeypatch.setattr(company_auth, "begin_verified_sign_up", existing_email)
    monkeypatch.setattr(company_auth, "sign_in", sign_in)
    monkeypatch.setattr(company_auth, "create_company_for_user", create_company)
    monkeypatch.setattr(company_auth, "show_company_creation_started", lambda: None)
    monkeypatch.setattr(company_auth, "activate_company", lambda company: calls.append(company))

    def render():
        from state import company_auth
        company_auth.render_login_or_signup(company_auth.InvitationContext("create", "A" * 43))

    invitation = company_auth.InvitationContext("create", "A" * 43)
    app = AppTest.from_function(render).run()
    app.text_input(key="signup_company_name").set_value("Second Workshop")
    app.text_input(key="signup_email").set_value(access.email)
    app.text_input(key="signup_password").set_value(password)
    app.text_input(key="signup_password_confirm").set_value(password)
    app.checkbox(key="company_creation_terms_accepted").check()
    app.button[0].click().run()
    assert not app.exception
    expected_auth = ["signup", "sign-in"] if password == "Current123" else ["sign-in"]
    assert calls == [*expected_auth, "create", "002"]


def test_invited_sign_in_checks_terms_before_storing_the_session(monkeypatch):
    documents = object()
    session = SimpleNamespace(access_token="verified-test-token")
    access = company_auth.CompanyAccess("user-1", "owner@example.invalid", "001", "owner", session.access_token)
    client = SimpleNamespace(auth=SimpleNamespace(sign_in_with_password=lambda _params: SimpleNamespace(session=session)))
    events = []
    monkeypatch.setattr(company_auth, "_auth_client", lambda: client)
    monkeypatch.setattr(company_auth, "_company_access_via_rls", lambda token: access if token == session.access_token else None)
    monkeypatch.setattr(company_auth, "clear_auth_session", lambda: events.append("clear"))
    monkeypatch.setattr(company_auth, "_store_auth_session", lambda stored: events.append(stored))

    def record_terms(confirmed_access, accepted_documents):
        assert confirmed_access == access and accepted_documents is documents
        events.append("terms")
        if events == ["terms"]:
            raise ValueError("The Terms of Service have changed.")

    monkeypatch.setattr(company_auth, "_record_invitation_terms", record_terms)
    with pytest.raises(ValueError, match="Terms of Service have changed"):
        company_auth.sign_in(access.email, "Current123", invitation_documents=documents)
    assert events == ["terms"]
    company_auth.sign_in(access.email, "Current123", invitation_documents=documents)
    assert events == ["terms", "terms", "clear", session]


def test_obvious_email_error_marks_field_and_shows_actionable_text():
    app = AppTest.from_function(_render_invitation_signup).run()
    app.text_input(key="signup_company_name").set_value("Workshop")
    app.text_input(key="signup_email").set_value("name@company..com")
    app.text_input(key="signup_password").set_value("Strong123")
    app.text_input(key="signup_password_confirm").set_value("Strong123")
    next(button for button in app.button if button.label == "Create Company Account").click().run()
    assert not app.error
    rendered = "\n".join(item.value for item in app.markdown)
    assert 'data-auth-field="email"' in rendered
    assert "Enter an email address like name@company.com" in rendered
    assert not any("23514" in error.value or "companies_id_format" in error.value for error in app.error)


def test_submit_marks_every_invalid_registration_field_and_uses_one_feedback_slot():
    app = AppTest.from_function(_render_invitation_signup).run()
    app.text_input(key="signup_company_name").set_value("Workshop")
    next(button for button in app.button if button.label == "Create Company Account").click().run()
    markers = "\n".join(item.value for item in app.markdown)
    assert 'data-auth-field="company"' not in markers
    assert 'data-auth-field="email"' in markers
    assert 'data-auth-field="password"' in markers
    assert 'data-auth-field="confirm"' in markers
    assert "Enter an email address like name@company.com" in markers
    assert markers.count('<div class="auth-form-feedback-slot">') == 1
    assert not app.error


def test_company_registration_uses_stable_loading_shell_and_versioned_feedback():
    interactions = (Path(__file__).parents[1] / "styles/auth.py").read_text()

    assert "'Create Company Account'," in interactions
    assert 'data-auth-feedback-id="{safe_feedback_id}"' in interactions


def test_auth_screens_share_one_email_input_component():
    auth_source = Path("state/company_auth.py").read_text()
    auth_styles = Path("styles/auth.py").read_text()

    assert 'st.text_input("Email"' not in auth_source
    assert auth_source.count("render_auth_email_input(") == 4
    assert auth_styles.count('st.text_input("Email"') == 1


@pytest.mark.parametrize("email,password,confirm,company", [
    ("bad-email", "Strong123", "Strong123", "Workshop"),
    ("owner@example.com", "password1", "password1", "Workshop"),
    ("owner@example.com", "PASSWORD1", "PASSWORD1", "Workshop"),
    ("owner@example.com", "Password", "Password", "Workshop"),
    ("owner@example.com", "Strong123", "Different123", "Workshop"),
    ("owner@example.com", "Strong123", "Strong123", " "),
])
def test_company_registration_rejects_invalid_credentials(email, password, confirm, company):
    with pytest.raises(ValueError):
        company_auth.validate_registration(email, password, confirm, company)


def test_company_registration_accepts_checked_password():
    company_auth.validate_registration("owner@example.com", "Strong123", "Strong123", "Workshop")


@pytest.mark.parametrize("email,expected", [
    ("owner@company.com", True),
    ("name+tag@company.com.ai", True),
    ("name@sub.company.co.uk", True),
    ("name@company.ai", True),
    ("name@company.рф", True),
    ("name@company", False),
    ("name@company.", False),
    ("name@company.c", False),
    ("name@company.123", False),
    ("name@company..com", False),
    ("name@-company.com", False),
    ("name@company-.com", False),
    (".name@company.com", False),
    ("name..tag@company.com", False),
    ("name@@company.com", False),
    ("name @company.com", False),
])
def test_public_email_shape(email, expected):
    assert is_valid_email_address(email) is expected


def test_registration_and_profile_use_same_email_shape(monkeypatch):
    with pytest.raises(ValueError, match="email address"):
        company_auth.validate_registration("name@company..com", "Strong123", "Strong123", "Workshop")
    access = company_auth.CompanyAccess("user-1", "owner@example.com", "company-a", "owner", "token")
    monkeypatch.setattr(company_profile, "_current_access", lambda _access: access)
    with pytest.raises(ValueError, match="official email"):
        company_profile.save_company_contacts(access, "Workshop", "name@company..com", "")


def test_company_contact_normalization_and_validation_contract():
    normalized = company_profile.normalize_company_contact_values({
        "public_email": " hello@company.co.il ",
        "public_phone": "053 425 4735",
        "website_url": "https://company.co.il/about",
        "address_postal_code": "6608089",
        "facebook_url": "https://www.facebook.com/company",
        "linkedin_url": "http://linkedin.com/company/coasterly",
        "instagram_url": "instagram.com/coasterly.ai",
    })
    assert normalized == {
        "public_email": "hello@company.co.il",
        "public_phone": "+972534254735",
        "website_url": "company.co.il/about",
        "address_postal_code": "6608089",
        "facebook_url": "facebook.com/company",
        "linkedin_url": "linkedin.com/company/coasterly",
        "instagram_url": "instagram.com/coasterly.ai",
    }

    invalid = company_profile.company_contact_validation_errors({
        "public_email": "not-an-email",
        "public_phone": "052 12",
        "website_url": "https://",
        "address_postal_code": "6608abc",
        "facebook_url": "linkedin.com/company/coasterly",
        "linkedin_url": "linkedin.com",
        "instagram_url": "instagram.com/кирилл",
    })
    assert invalid == {
        "public_email", "public_phone", "website_url", "address_postal_code",
        "facebook_url", "linkedin_url", "instagram_url",
    }


def test_company_bank_details_normalization_and_validation_contract():
    normalized = company_profile.normalize_company_bank_details({
        "company_registration_number": "001234567",
        "bank_number": "010",
        "branch_number": "002",
        "account_number": "0004567",
        "iban": "gb82 west 1234 5698 7654 32",
        "swift": "deutdeff500",
    })
    assert normalized == {
        "company_registration_number": "001234567",
        "bank_number": "010",
        "branch_number": "002",
        "account_number": "0004567",
        "iban": "GB82WEST12345698765432",
        "swift": "DEUTDEFF500",
    }
    invalid = company_profile.company_bank_details_validation_errors({
        "company_registration_number": "12345678",
        "bank_number": "12a",
        "branch_number": "א",
        "account_number": "123-4",
        "iban": "IL001234",
        "swift": "deutdeff12",
    })
    assert invalid == {
        "company_registration_number", "bank_number", "branch_number",
        "account_number", "iban", "swift",
    }


def test_bank_details_browser_guard_uses_no_input_callback_or_rerun():
    guard_source = (Path(__file__).parents[1] / "ui/js_guards.py").read_text()
    guard = guard_source.split(
        "def install_company_bank_details_input_guard", 1
    )[1].split("def signal_app_ready_to_embed", 1)[0]
    assert "company_registration_number" in guard
    assert "account_number" in guard
    assert "ibanIsValid" in guard
    assert "costerlyBankInvalid" in guard
    assert "st.rerun" not in guard


def test_mismatched_password_never_reaches_signup(monkeypatch):
    calls = []
    monkeypatch.setattr(company_auth, "sign_up", lambda *_args: calls.append("signed up"))
    app = AppTest.from_function(_render_invitation_signup).run()
    app.text_input(key="signup_company_name").set_value("Workshop")
    app.text_input(key="signup_email").set_value("owner@example.com")
    app.text_input(key="signup_password").set_value("Strong123")
    app.text_input(key="signup_password_confirm").set_value("Different123")
    app.button[0].click().run()
    assert not calls
    assert not app.error
    assert any('data-auth-field="confirm"' in item.value for item in app.markdown)


def test_auth_ui_contract_hides_framework_hints_and_reserves_red_for_validation():
    css = (Path(__file__).parents[1] / "styles/auth.py").read_text()
    guidelines = (Path(__file__).parents[1] / "notes/UI_GUIDELINES.md").read_text()
    normalized_guidelines = " ".join(guidelines.split())
    assert '[data-testid="InputInstructions"]' in css
    assert "costerly-auth-invalid:not(:focus-within)" in css
    assert '[data-testid="stElementContainer"]:has(.auth-field-error-marker)' in css
    assert "invalidFields.has(field)" in css
    assert "attributeFilter: ['data-auth-feedback-id']" in css
    assert "Focus is never an error and must never be red" in normalized_guidelines
    assert "clears immediately when the current value becomes valid" in normalized_guidelines
    assert "One submit validates every field" in normalized_guidelines
    assert "Hidden validation markers must not reserve layout space" in normalized_guidelines
    assert "A missing interaction state is a product defect" in normalized_guidelines
    assert "acknowledge pointer-down immediately" in normalized_guidelines
    assert "Never leave a spinner or a disabled control behind after an error" in normalized_guidelines
    assert "Multi-stage progress must reflect measured work" in normalized_guidelines
    assert "Repeated clicks and retries cannot duplicate persistent work" in normalized_guidelines


def test_company_creation_acknowledges_valid_submit_immediately():
    interactions = (Path(__file__).parents[1] / "styles/auth.py").read_text()
    guidelines = (Path(__file__).parents[1] / "notes/UI_GUIDELINES.md").read_text()
    normalized_guidelines = " ".join(guidelines.split())
    assert "Checking your details..." in interactions
    assert "Creating your company..." in interactions
    assert "Setting up your company. This may take a few seconds." not in interactions
    assert "const invalid = fields.filter((field) => !fieldIsValid(field, form))" in interactions
    assert "if (invalid.length > 0) return" in interactions
    assert "costerly-auth-loading" in interactions
    assert "Disable duplicate submission" in normalized_guidelines
    assert "Do not enter a loading state when local validation fails" in normalized_guidelines
    assert "advance to creation only after that check succeeds" in normalized_guidelines


def test_sign_in_keeps_the_existing_auth_screen_until_the_target_is_ready():
    interactions = (Path(__file__).parents[1] / "styles/auth.py").read_text()
    ready_signal = (Path(__file__).parents[1] / "ui/js_guards.py").read_text()
    assert "'Sign in'," in interactions
    assert "].includes(originalLabel)" in interactions
    assert "costerly-auth-sign-in-shell" in interactions
    assert "app.cloneNode(true)" in interactions
    assert "pointerEvents: 'none'" in interactions
    assert "costerly-auth-sign-in-shell" in ready_signal


def test_signup_requires_current_invite_and_uses_mail_free_admin_path(monkeypatch):
    invitation = company_auth.InvitationContext("join", new_invite_token())
    created = []
    signed_in = []

    class Admin:
        def create_user(self, values):
            created.append(values)

    class Auth:
        admin = Admin()

    class Server:
        auth = Auth()

    monkeypatch.setattr(company_auth, "invitation_from_url", lambda: invitation)
    monkeypatch.setattr(company_auth, "_server_client", lambda: Server())
    monkeypatch.setattr(company_auth, "sign_in", lambda email, password: signed_in.append((email, password)))
    company_auth.sign_up(" member@example.com ", "Secret123", invitation)
    assert created == [{
        "email": "member@example.com",
        "password": "Secret123",
        "email_confirm": True,
    }]
    assert signed_in == [(" member@example.com ", "Secret123")]

    monkeypatch.setattr(company_auth, "invitation_from_url", lambda: None)
    with pytest.raises(PermissionError):
        company_auth.sign_up("other@example.com", "Secret123", invitation)
    assert len(created) == 1


def test_authenticated_members_can_share_one_company(monkeypatch):
    state = {
        "auth_access_token": "jwt",
        "auth_refresh_token": "refresh",
        "auth_expires_at": time.time() + 3600,
    }
    monkeypatch.setattr(company_auth.st, "session_state", state)
    current_user = {"id": "user-1"}

    class Auth:
        def get_user(self, _token):
            user = type("User", (), {"id": current_user["id"], "email": "member@example.com"})()
            return type("Response", (), {"user": user})()

    class AuthClient:
        auth = Auth()

    monkeypatch.setattr(company_auth, "_auth_client", lambda: AuthClient())
    monkeypatch.setattr(company_auth, "_server_client", lambda: _Client([{"company_id": "company-a", "role": "member"}]))
    first = company_auth.current_company_access()
    current_user["id"] = "user-2"
    second = company_auth.current_company_access()
    assert first.user_id != second.user_id
    assert first.company_id == second.company_id == "company-a"


def test_company_access_uses_one_rls_request_for_valid_token(monkeypatch):
    def segment(value):
        raw = json.dumps(value, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    access_token = ".".join([
        segment({"alg": "HS256", "typ": "JWT"}),
        segment({"sub": "user-1", "email": "member@example.com"}),
        "signature",
    ])
    state = {
        "auth_access_token": access_token,
        "auth_refresh_token": "refresh",
        "auth_expires_at": time.time() + 3600,
    }
    monkeypatch.setattr(company_auth.st, "session_state", state)

    class Postgrest:
        token = None

        def auth(self, token):
            self.token = token

    class Auth:
        def get_user(self, _token):
            raise AssertionError("The successful RLS path must not call get_user")

    class Client(_Client):
        def __init__(self):
            super().__init__([{
                "user_id": "user-1",
                "company_id": "company-a",
                "role": "member",
            }])
            self.postgrest = Postgrest()
            self.auth = Auth()

    client = Client()
    monkeypatch.setattr(company_auth, "_auth_client", lambda: client)
    monkeypatch.setattr(
        company_auth,
        "_server_client",
        lambda: (_ for _ in ()).throw(
            AssertionError("The successful RLS path must not use service role")
        ),
    )

    access = company_auth.current_company_access()

    assert client.postgrest.token == access_token
    assert client.table_name == "company_members"
    assert access == company_auth.CompanyAccess(
        user_id="user-1",
        email="member@example.com",
        company_id="company-a",
        role="member",
        access_token=access_token,
        memberships=(("company-a", "member"),),
    )


@pytest.mark.parametrize(("requested_company", "expected_company", "expected_role"), [
    ("002", "002", "member"),
    ("003", "001", "owner"),
    (None, "001", "owner"),
])
def test_company_route_prefers_only_a_current_membership(monkeypatch, requested_company, expected_company, expected_role):
    monkeypatch.setattr(company_auth.st, "session_state", {})
    monkeypatch.setattr(company_auth.st, "query_params", {"company": requested_company})
    access = company_auth._company_access_for_memberships("user", "email@example.invalid", "token", [
        {"company_id": "002", "role": "member", "joined_at": "2026-12-11"},
        {"company_id": "001", "role": "owner", "joined_at": "2026-12-10"},
    ])
    assert (access.company_id, access.role) == (expected_company, expected_role)
    assert access.memberships == (("001", "owner"), ("002", "member"))


def test_company_switch_clears_workflow_and_preserves_signed_in_browser_session(monkeypatch):
    state = company_auth.st.session_state
    state.clear()
    state.update({
        "auth_user_id": "user",
        "auth_company_id": "001",
        "auth_access_token": "token",
        "auth_refresh_token": "refresh",
        "_browser_auth_initialized": True,
        "current_run_id": "old-run",
        "current_estimate_id": "old-estimate",
        "profile_contacts_draft": "old-company draft",
        "profile_company_selector": "002",
    })
    params = {"screen": "objects", "estimate_id": "old-estimate"}
    monkeypatch.setattr(company_auth.st, "query_params", params)
    access = company_auth.CompanyAccess(
        "user", "email@example.invalid", "001", "owner", "token", (("001", "owner"), ("002", "member")),
    )
    monkeypatch.setattr(company_auth, "current_company_access", lambda: access)
    try:
        company_auth._switch_company("user")
        assert state.auth_company_id == "002"
        assert state.screen == "account" and not params
        assert state.auth_access_token == "token" and state.auth_refresh_token == "refresh"
        assert state._browser_auth_initialized is True
        assert not {"current_run_id", "current_estimate_id", "profile_contacts_draft"} & set(state.keys())
        state.profile_company_selector = "003"
        company_auth._switch_company("user")
        assert state.auth_company_id == "002" and state.company_switch_error
    finally:
        state.clear()


def test_company_access_reuses_verified_rls_access_for_unchanged_session_token(monkeypatch):
    state = {
        "auth_access_token": "access-1",
        "auth_refresh_token": "refresh-1",
        "auth_expires_at": time.time() + 3600,
    }
    monkeypatch.setattr(company_auth.st, "session_state", state)
    client_creations = []
    rls_tokens = []
    monkeypatch.setattr(
        company_auth,
        "_auth_client",
        lambda: client_creations.append("created") or object(),
    )

    def rls_access(token):
        rls_tokens.append(token)
        return company_auth.CompanyAccess(
            user_id="user-1",
            email="member@example.com",
            company_id="company-a",
            role="member",
            access_token=token,
        )

    monkeypatch.setattr(company_auth, "_company_access_via_rls", rls_access)

    first = company_auth.current_company_access()
    second = company_auth.current_company_access()

    assert first == second
    assert rls_tokens == ["access-1"]
    assert client_creations == ["created"]


def test_company_access_cache_is_invalidated_by_a_new_auth_session(monkeypatch):
    class SessionState(dict):
        __getattr__ = dict.__getitem__
        __setattr__ = dict.__setitem__

    state = SessionState({
        "_company_access_cache": company_auth.CompanyAccess(
            user_id="user-1",
            email="member@example.com",
            company_id="company-a",
            role="member",
            access_token="old-access",
        ),
    })
    monkeypatch.setattr(company_auth.st, "session_state", state)
    monkeypatch.setattr(company_auth, "seal_resume_session", lambda **_kwargs: "sealed")
    session = type(
        "Session",
        (),
        {
            "access_token": "new-access",
            "refresh_token": "new-refresh",
            "expires_at": int(time.time()) + 3600,
        },
    )()

    company_auth._store_auth_session(session)

    assert "_company_access_cache" not in state


def test_server_auth_client_does_not_rotate_tokens_outside_browser_persistence(monkeypatch):
    from datetime import datetime, timezone
    import httpx
    import supabase_auth._sync.gotrue_client as sdk
    from supabase_auth.types import Session, User
    monkeypatch.setattr(company_auth, "get_optional_secret", lambda name:
                        "https://fixture.invalid" if name == "SUPABASE_URL" else "synthetic-anon")
    def unexpected(*_args, **_kwargs):
        raise AssertionError("A server auth client must not start a background refresh or network request")
    monkeypatch.setattr(sdk, "Timer", unexpected)
    monkeypatch.setattr(httpx.Client, "request", unexpected)
    client = company_auth._auth_client()
    user = User(id="00000000-0000-0000-0000-000000000001", app_metadata={},
                user_metadata={}, aud="authenticated", created_at=datetime.now(timezone.utc))
    session = Session(access_token="synthetic-access", refresh_token="synthetic-refresh",
                      expires_at=int(time.time()) + 3600, expires_in=3600,
                      token_type="bearer", user=user)
    client.auth._save_session(session)
    assert client.auth.get_session().refresh_token == "synthetic-refresh"

@pytest.mark.parametrize('advance',[None,0,70,100])
def test_optional_advance_payment_is_saved_and_cleared(monkeypatch,advance):
    access=company_auth.CompanyAccess('u','owner@example.com','c','owner','token')
    monkeypatch.setattr(company_profile,'_current_access',lambda _:access)
    monkeypatch.setattr(company_profile,'assert_company_owner',lambda *a:None)
    writes=[]
    class Query:
        def update(self,payload):writes.append(payload);return self
        def eq(self,*a):return self
        def execute(self):return type('Result',(),{'data':[{'company_id':'c'}]})()
    client=type('Client',(),{'table':lambda self,name:Query()})()
    monkeypatch.setattr(company_profile,'get_supabase_client',lambda:client)
    company_profile.save_company_pricing(access,{'advance_payment_percent':advance})
    assert writes[0]['advance_payment_percent']==advance

@pytest.mark.parametrize('advance',[-1,101,70.5,True,float('nan')])
def test_advance_payment_rejects_non_integer_or_outside_range_before_write(monkeypatch,advance):
    access=company_auth.CompanyAccess('u','owner@example.com','c','owner','token')
    monkeypatch.setattr(company_profile,'_current_access',lambda _:access)
    monkeypatch.setattr(company_profile,'assert_company_owner',lambda *a:None)
    monkeypatch.setattr(company_profile,'get_supabase_client',lambda:object())
    with pytest.raises(ValueError):company_profile.save_company_pricing(access,{'advance_payment_percent':advance})


def test_failed_member_removal_never_kicks_out_a_session(monkeypatch):
    owner = company_auth.CompanyAccess('owner', '', 'company', 'owner', 'token')
    monkeypatch.setattr(company_auth, 'current_company_access', lambda: owner)
    class Client:
        def rpc(self, *_): return self
        def execute(self): raise RuntimeError('write failed')
    monkeypatch.setattr(company_auth, '_server_client', lambda: Client())
    monkeypatch.setattr(company_auth, 'kick_out_member_sessions', lambda **_: pytest.fail('unaccepted removal'))
    with pytest.raises(RuntimeError, match='write failed'):
        company_auth.remove_company_member(owner, 'member')


def test_removed_session_cannot_reuse_cached_access_and_clears_browser_state(monkeypatch):
    state = type('State', (dict,), {'__getattr__': dict.__getitem__, '__setattr__': dict.__setitem__})()
    state.update(auth_user_id='member', auth_company_id='company', auth_access_token='token', auth_refresh_token='refresh', auth_expires_at=9999999999)
    monkeypatch.setattr(company_auth.st, 'session_state', state)
    monkeypatch.setattr(company_auth, 'session_was_removed', lambda: True)
    assert company_auth.current_company_access() is None
    monkeypatch.setattr(company_auth, 'consume_removed_session', lambda: True)
    commands=[]
    monkeypatch.setattr(company_auth, 'browser_session_exchange', lambda **kw: commands.append(kw))
    assert company_auth.sync_browser_auth_session() is True
    assert commands[0]['action']=='clear' and commands[0]['session'] is None
    assert 'auth_access_token' not in state and 'auth_company_id' not in state


def test_member_logout_dispatch_is_scoped_event_driven_and_marks_disconnected_sessions(monkeypatch):
    from state import member_logout as logout
    def info(sid, user, company, connected=True):
        calls=[]
        session=SimpleNamespace(id=sid,session_state={'auth_user_id':user,'auth_company_id':company},request_rerun=lambda state:calls.append(state))
        return SimpleNamespace(session=session,client=object() if connected else None,calls=calls)
    entries=[info('a','member','company'),info('b','member','company'),info('c','member','foreign'),info('d','other','company'),info('e','member','company',False)]
    queued=[]
    instance=SimpleNamespace(_session_mgr=SimpleNamespace(list_sessions=lambda:entries),_get_async_objs=lambda:SimpleNamespace(eventloop=SimpleNamespace(call_soon_threadsafe=lambda cb:queued.append(cb))))
    monkeypatch.setattr(logout.runtime,'exists',lambda:True)
    monkeypatch.setattr(logout.runtime,'get_instance',lambda:instance)
    monkeypatch.setattr(logout,'_REVOKED_SESSIONS',set())
    logout.kick_out_member_sessions(user_id='member',company_id='company')
    assert len(queued)==1 and all(not entry.calls for entry in entries)
    queued[0]()
    assert logout._REVOKED_SESSIONS=={'a','b','e'}
    assert [len(entry.calls) for entry in entries]==[1,1,0,0,0]
    monkeypatch.setattr(logout,'get_script_run_ctx',lambda **_:SimpleNamespace(session_id='a'))
    assert logout.session_was_removed() and logout.consume_removed_session()
    assert not logout.session_was_removed()
