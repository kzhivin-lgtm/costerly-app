from pathlib import Path
from email.utils import parseaddr
import hashlib
import inspect
from types import SimpleNamespace

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from supabase_auth.errors import AuthApiError

from state import company_auth, company_credentials, legal_consent


ROOT = Path(__file__).parents[1]


def test_signup_mail_uses_approved_light_template_and_inline_brand(monkeypatch):
    messages = []

    class Mail:
        def __init__(self, *, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def post(self, url, *, headers, json):
            messages.append((url, json))
            return SimpleNamespace(is_success=True)

    monkeypatch.setattr(company_credentials.httpx, "Client", Mail)
    monkeypatch.setattr(company_credentials, "_resend_key", lambda: "test-key")
    monkeypatch.setattr(company_credentials, "get_optional_secret", lambda name, default=None: default)
    company_credentials.send_company_confirmation("owner@example.invalid", "Oak & <Studio>", "02481639")
    url, message = messages.pop()
    assert url == "https://api.resend.com/emails"
    assert parseaddr(message["from"]) == ("costerly.ai", "no-reply@auth.costerly.ai")
    assert message["subject"] == "your verification code"
    assert 'name="color-scheme" content="light only"' in message["html"]
    assert "Oak &amp; &lt;Studio&gt;" in message["html"]
    assert "<Studio>" not in message["html"]
    assert message["html"].count("02481639") == 1
    assert message["text"].endswith("02481639")
    assert message["attachments"][0]["content_id"] == "costerly-mark"

    company_credentials.send_company_confirmation("staff@example.invalid", None, "012345")
    _, invitation = messages.pop()
    assert "to join your company" in invitation["text"]


class _Rows:
    def __init__(self, data):
        self.data = data


class _Table:
    def __init__(self, rows):
        self.rows = list(rows)
        self.filters = []

    def select(self, *_args):
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def limit(self, _value):
        return self

    def execute(self):
        rows = [
            row for row in self.rows
            if all(row.get(key) == value for key, value in self.filters)
        ]
        return _Rows(rows)


class _Client:
    def __init__(self, tables):
        self.tables = tables

    def table(self, name):
        return _Table(self.tables.get(name, []))


def _documents() -> legal_consent.LegalDocumentSet:
    return legal_consent.LegalDocumentSet(
        terms=legal_consent.LegalDocument(
            document_type="terms",
            version="1.0",
            acceptance_version="1",
            title="Terms of Service",
            effective_at="2026-09-25T00:00:00Z",
            content_sha256="a" * 64,
            public_path="/terms",
            requires_reacceptance=True,
        ),
        privacy=legal_consent.LegalDocument(
            document_type="privacy",
            version="1.0",
            acceptance_version="1",
            title="Privacy Policy",
            effective_at="2026-09-25T00:00:00Z",
            content_sha256="b" * 64,
            public_path="/privacy",
            requires_reacceptance=False,
        ),
    )


def _render_company_registration():
    from state import company_auth

    company_auth.render_login_or_signup(
        company_auth.InvitationContext("create", "A" * 43)
    )


def _render_sign_in():
    from state import company_auth

    company_auth.render_login_or_signup(None)


def _render_email_confirmation_error():
    from state import company_auth

    company_auth.render_email_confirmation_error()


def _render_member_registration():
    from state import company_auth

    company_auth.render_login_or_signup(
        company_auth.InvitationContext("join", "B" * 43)
    )


def _render_terms_gate():
    from state import company_auth

    company_auth.render_terms_acceptance(
        company_auth.CompanyAccess(
            user_id="user-1",
            email="owner@example.com",
            company_id="001",
            role="owner",
            access_token="token",
        )
    )


def _render_missing_invitation_setup():
    from state import company_auth

    company_auth.render_company_setup(
        company_auth.CompanyAccess("user-1", "owner@example.com", None, None, "token"),
        None,
    )


def _render_create_company_setup():
    from state import company_auth

    company_auth.render_company_setup(
        company_auth.CompanyAccess("user-1", "owner@example.com", None, None, "token"),
        company_auth.InvitationContext("create", "A" * 43),
    )


def _render_join_company_setup():
    from state import company_auth

    company_auth.render_company_setup(
        company_auth.CompanyAccess("user-1", "owner@example.com", None, None, "token"),
        company_auth.InvitationContext("join", "A" * 43),
    )


@pytest.mark.parametrize("kind", ["create", "join"])
def test_unavailable_terms_prevent_registration_but_return_for_embed_ready(monkeypatch, kind):
    def unavailable(_client):
        raise RuntimeError("No published documents")

    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    monkeypatch.setattr(company_auth, "_server_client", lambda: object())
    monkeypatch.setattr(company_auth, "current_legal_documents", unavailable)

    def render(invitation_kind):
        from state import company_auth
        import streamlit as st

        company_auth.render_login_or_signup(company_auth.InvitationContext(invitation_kind, "A" * 43))
        st.session_state.returned_to_caller = True

    app = AppTest.from_function(render, args=(kind,)).run()
    assert not app.exception
    assert app.session_state["returned_to_caller"]
    assert [e.value for e in app.error] == [company_auth.REGISTRATION_ERROR]
    assert not app.text_input and not app.button


def test_new_registration_shows_terms_before_the_only_submit(monkeypatch):
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    monkeypatch.setattr(company_auth, "current_legal_documents", lambda _client: _documents())
    monkeypatch.setattr(company_auth, "_server_client", lambda: object())

    app = AppTest.from_function(_render_company_registration).run()

    assert not app.exception
    assert len([b for b in app.button if b.label == "Create Company Account"]) == 1
    terms = next(
        checkbox for checkbox in app.checkbox
        if checkbox.label == legal_consent.TERMS_CHECKBOX_TEXT
    )
    assert terms.value is False
    assert not app.expander
    rendered = "\n".join(item.value for item in app.markdown)
    assert 'class="auth-terms-disclosure"' in rendered
    assert 'class="auth-terms-preview"' in rendered
    assert "These Terms of Service" in rendered
    assert "<h2>1. Service, customer and user roles</h2>" in rendered
    assert "&lt;h2&gt;" not in rendered
    assert "Terms govern professional use" not in rendered
    assert "Read the full Terms of Service" not in rendered
    assert "Privacy Policy is available" not in rendered


def test_new_registration_cannot_submit_without_terms(monkeypatch):
    calls = []
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    monkeypatch.setattr(company_auth, "current_legal_documents", lambda _client: _documents())
    monkeypatch.setattr(company_auth, "_server_client", lambda: object())
    monkeypatch.setattr(
        company_auth,
        "begin_verified_sign_up",
        lambda *_args, **_kwargs: calls.append("signup"),
    )

    app = AppTest.from_function(_render_company_registration).run()
    app.text_input(key="signup_company_name").set_value("Workshop")
    app.text_input(key="signup_email").set_value("owner@example.com")
    app.text_input(key="signup_password").set_value("Strong123")
    app.text_input(key="signup_password_confirm").set_value("Strong123")
    next(b for b in app.button if b.label == "Create Company Account").click().run()

    assert not calls
    assert any(
        "Agree to the Terms of Service" in item.value
        for item in app.markdown
    )


def test_member_invitation_requires_terms_on_its_only_submit(monkeypatch):
    calls = []
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    monkeypatch.setattr(company_auth, "current_legal_documents", lambda _client: _documents())
    monkeypatch.setattr(company_auth, "_server_client", lambda: object())
    monkeypatch.setattr(
        company_auth,
        "begin_verified_sign_up",
        lambda *_args, **_kwargs: calls.append("signup"),
    )

    app = AppTest.from_function(_render_member_registration).run()
    assert len([b for b in app.button if b.label == "Create account"]) == 1
    app.text_input(key="signup_email").set_value("member@example.com")
    app.text_input(key="signup_password").set_value("Strong123")
    app.text_input(key="signup_password_confirm").set_value("Strong123")
    next(b for b in app.button if b.label == "Create account").click().run()

    assert calls == []
    assert any(
        "Agree to the Terms of Service" in item.value
        for item in app.markdown
    )


def test_one_accepted_signup_advances_directly_to_verification(monkeypatch):
    calls = []
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    monkeypatch.setattr(company_auth, "current_legal_documents", lambda _client: _documents())
    monkeypatch.setattr(company_auth, "_server_client", lambda: object())

    def begin(*_args, **_kwargs):
        calls.append("signup")
        st.session_state.signup_confirmation = _signup_confirmation()

    monkeypatch.setattr(company_auth, "begin_verified_sign_up", begin)
    app = AppTest.from_function(_render_company_registration).run()
    app.text_input(key="signup_company_name").set_value("Workshop")
    app.text_input(key="signup_email").set_value("owner@example.com")
    app.text_input(key="signup_password").set_value("Strong123")
    app.text_input(key="signup_password_confirm").set_value("Strong123")
    app.checkbox(key="company_creation_terms_accepted").check()
    next(b for b in app.button if b.label == "Create Company Account").click().run()

    assert calls == ["signup"]
    rendered = "\n".join(item.value for item in app.markdown)
    assert "Confirm Your Email" in rendered
    assert app.text_input(key="signup_verification_code").value == ""
    assert not any(b.label == "Create Company Account" for b in app.button)


@pytest.mark.parametrize("render, button", [
    (_render_company_registration, "Create Company Account"),
    (_render_member_registration, "Create account"),
])
def test_mail_configuration_error_is_not_a_field_error(monkeypatch, render, button):
    kind, token = ("create", "A") if render == _render_company_registration else ("join", "B")
    invite = company_auth.InvitationContext(kind, token * 43)
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    monkeypatch.setattr(company_auth, "current_legal_documents", lambda client: _documents())
    monkeypatch.setattr(company_auth, "_server_client", lambda: object())
    monkeypatch.setattr(company_auth, "invitation_from_url", lambda: invite)
    monkeypatch.setattr(company_auth, "require_public_invitation_request", lambda: None)
    monkeypatch.setattr(company_auth, "company_mail_configured", lambda: False)
    app = AppTest.from_function(render).run()
    if kind == "create":
        app.text_input(key="signup_company_name").set_value("Example")
    app.text_input(key="signup_email").set_value("example@example.com")
    app.text_input(key="signup_password").set_value("Password123")
    app.text_input(key="signup_password_confirm").set_value("Password123")
    app.checkbox[0].check()
    next(b for b in app.button if b.label == button).click().run()
    assert not app.exception
    assert "Sorry, something went wrong. Please try again later" in "".join(
        item.value for item in app.markdown
    )
    key = "company_creation_error" if kind == "create" else "company_join_error"
    assert set(app.session_state[key]) == {"service"}


@pytest.mark.parametrize("code, field", [
    ("weak_password", "password"), ("email_address_invalid", "email"),
    ("over_request_rate_limit", "service"), ("email_exists", "service"),
    ("user_already_exists", "service"), ("unknown", "service"),
])
def test_verified_registration_does_not_expose_provider_errors_or_claim_email_taken(code, field):
    exc = AuthApiError("private provider message", 422, code)
    feedback = company_auth._registration_feedback(exc, verified=True)
    assert set(feedback) == {field}
    assert "private provider message" not in feedback[field]
    assert "already has a login" not in feedback[field]
    if field == "service":
        assert feedback[field] == "Sorry, something went wrong. Please try again later"


@pytest.mark.parametrize("creation, member", [
    ([], []),
    ([{"used_at": "2026-01-01"}], []),
    ([], [{"used_at": "2026-01-01", "expires_at": "2099-01-01T00:00:00Z"}]),
    ([], [{"used_at": None, "expires_at": "2020-01-01T00:00:00Z"}]),
])
def test_invalid_invitations_have_no_registration_context(monkeypatch, creation, member):
    from unittest.mock import Mock

    server = Mock()
    rows = {"company_creation_invites": creation, "company_member_invites": member}
    def table(name):
        query = Mock()
        query.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = rows[name]
        return query

    server.table.side_effect = table
    monkeypatch.setattr(company_auth, "_server_client", lambda: server)
    monkeypatch.setattr(company_auth, "st", SimpleNamespace(query_params={"invite": "A" * 43}))
    assert company_auth.invitation_from_url() is None


def test_missing_code_delivery_never_creates_a_pending_registration(monkeypatch):
    invitation = company_auth.InvitationContext("create", "A" * 43)
    pending_calls = []

    monkeypatch.setattr(company_auth, "require_public_invitation_request", lambda: None)
    monkeypatch.setattr(company_auth, "invitation_from_url", lambda: invitation)
    monkeypatch.setattr(
        company_auth,
        "current_legal_documents",
        lambda _client: (_ for _ in ()).throw(
            AssertionError("Preloaded legal documents must be reused")
        ),
    )
    monkeypatch.setattr(company_auth, "company_mail_configured", lambda: False)
    monkeypatch.setattr(
        company_auth,
        "record_pending_registration",
        lambda *_args, **_kwargs: pending_calls.append("pending"),
    )

    with pytest.raises(RuntimeError, match="Signup code delivery is unavailable"):
        company_auth.begin_verified_sign_up(
            "owner@example.com",
            "Strong123",
            invitation,
            organization_name="Workshop",
            documents=_documents(),
        )

    assert pending_calls == []
    assert "signup_confirmation" not in st.session_state


def _signup_confirmation() -> company_auth.SignupConfirmation:
    return company_auth.SignupConfirmation(
        "00000000-0000-0000-0000-000000000041", company_auth.invite_token_hash("A" * 43),
        "signup-user", "signup@accounts.costerly.ai", "owner@example.com", "Workshop",
    )


def test_confirmation_rejects_wrong_codes_and_stores_only_the_pending_users_session(monkeypatch):
    signup = _signup_confirmation()
    state = st.session_state
    state.clear()
    state.signup_confirmation = signup
    calls = []
    accepted_session = object()
    sessions = []

    def verify_otp(payload):
        calls.append(payload)
        if payload["token"] == "111111":
            raise AuthApiError("Token has expired or is invalid", 403, "otp_expired")
        user_id = signup.user_id if payload["token"] == "012345" else "different-user"
        return SimpleNamespace(user=SimpleNamespace(id=user_id), session=accepted_session)

    monkeypatch.setattr(company_auth, "_auth_client", lambda: SimpleNamespace(auth=SimpleNamespace(verify_otp=verify_otp)))
    monkeypatch.setattr(company_auth, "_store_auth_session", sessions.append)
    state.signup_verification_code = "123"
    company_auth._submit_signup_code()
    assert not calls
    assert "6-digit" in state.signup_confirmation_error
    state.signup_verification_code = "111111"
    company_auth._submit_signup_code()
    assert "invalid or expired" in state.signup_confirmation_error
    state.signup_verification_code = "222222"
    company_auth._submit_signup_code()
    assert not sessions and state.signup_confirmation == signup
    state.signup_verification_code = "012345"
    company_auth._submit_signup_code()
    assert calls[-1] == {"email": signup.login_email, "token": "012345", "type": "email"}
    assert sessions == [accepted_session]
    assert state.screen == "account" and "signup_confirmation" not in state


def test_resend_keeps_the_pending_identity_and_respects_the_cooldown(monkeypatch):
    signup = _signup_confirmation()
    state = st.session_state
    state.clear()
    state.signup_confirmation = signup
    state.signup_verification_code = "012345"
    reservations = iter([False, True])
    events = []

    def generate(payload):
        events.append(payload)
        return SimpleNamespace(user=SimpleNamespace(id=signup.user_id), properties=SimpleNamespace(email_otp="065432"))

    server = SimpleNamespace(auth=SimpleNamespace(admin=SimpleNamespace(generate_link=generate)))
    monkeypatch.setattr(company_auth, "_server_client", lambda: server)
    monkeypatch.setattr(company_auth, "reserve_company_mail", lambda _server, kind, scope: next(reservations))
    monkeypatch.setattr(company_auth, "send_company_confirmation", lambda *args: events.append(args))
    company_auth._resend_signup_code()
    assert not events and "Wait a minute" in state.signup_confirmation_error
    company_auth._resend_signup_code()
    assert events == [
        {"type": "signup", "email": signup.login_email},
        (signup.contact_email, signup.organization_name, "065432"),
    ]
    assert state.signup_confirmation == signup and state.signup_verification_code == ""
    assert state.signup_confirmation_notice == "We sent a new verification code"


@pytest.mark.parametrize("kind", ["create", "join"])
def test_existing_contact_can_register_separate_company_credentials(monkeypatch, kind):
    from state import company_credentials

    invitation = company_auth.InvitationContext(kind, "A" * 43)
    events = []
    generated_links = []

    def generate_link(payload):
        generated_links.append(payload)
        return SimpleNamespace(
            user=SimpleNamespace(id=f"new-user-{len(generated_links)}"),
            properties=SimpleNamespace(email_otp="01234567"),
        )

    def insert(row, *, returning):
        assert returning == "minimal"
        events.append(("contact", row))
        return SimpleNamespace(execute=lambda: None)

    admin = SimpleNamespace(generate_link=generate_link, update_user_by_id=lambda *_: None)
    server = SimpleNamespace(
        auth=SimpleNamespace(admin=admin),
        table=lambda _: SimpleNamespace(insert=insert),
    )
    monkeypatch.setattr(company_auth, "require_public_invitation_request", lambda: None)
    monkeypatch.setattr(company_auth, "invitation_from_url", lambda: invitation)
    monkeypatch.setattr(company_auth, "company_mail_configured", lambda: True)
    monkeypatch.setattr(company_auth, "_server_client", lambda: server)
    monkeypatch.setattr(company_auth, "reserve_company_mail", lambda *_: True)
    monkeypatch.setattr(company_credentials, "company_accounts_for_email", lambda *_: [{"company_id": "existing"}])
    monkeypatch.setattr(company_auth, "record_pending_registration", lambda _, **kw: events.append(("terms", kw)) or _signup_confirmation().attempt)
    monkeypatch.setattr(company_credentials, "_send_company_messages", lambda messages, *, sender_name: events.append(("mail", messages)))

    for new_password in ("NewCompany123", "Different456"):
        company_auth.begin_verified_sign_up(
            "Shared@example.com", new_password, invitation,
            organization_name="Workshop" if kind == "create" else None,
            documents=_documents(),
        )

    assert [link["password"] for link in generated_links] == ["NewCompany123", "Different456"]
    assert len({link["email"] for link in generated_links}) == 2
    assert [kind for kind, _ in events] == ["contact", "terms", "mail"] * 2
    for index, registration in enumerate((events[:3], events[3:])):
        (_, contact), (_, terms), (_, messages) = registration
        assert contact["contact_email"] == "shared@example.com"
        assert terms["email"] == generated_links[index]["email"]
        assert terms["user_id"] == contact["user_id"]
        assert terms["invitation_kind"] == kind
        assert messages[0]["to"] == ["Shared@example.com"]
        assert "01234567" in messages[0]["text"]
        assert "https://" not in messages[0]["text"]
    assert st.session_state.signup_confirmation.contact_email == "Shared@example.com"
    assert st.session_state.signup_confirmation.code_length == 8


def test_first_company_registration_uses_the_contact_email(monkeypatch):
    from state import company_credentials

    events = []
    user = SimpleNamespace(id="new-user")

    def create_user(payload):
        events.append(payload)
        return SimpleNamespace(user=user)

    def generate_link(payload):
        events.append(payload)
        return SimpleNamespace(user=user, properties=SimpleNamespace(email_otp="012345"))

    admin = SimpleNamespace(
        create_user=create_user,
        generate_link=generate_link,
        update_user_by_id=lambda user_id, metadata: events.append((user_id, metadata)),
    )
    server = SimpleNamespace(auth=SimpleNamespace(admin=admin))
    monkeypatch.setattr(company_credentials, "company_accounts_for_email", lambda *_: [])

    email = "owner@example.com"
    assert company_credentials.provision_company_credentials(server, "Owner@example.com", "Example123") == (
        user.id, email, "012345",
    )
    assert events == [
        {
            "email": email,
            "password": "Example123",
            "email_confirm": False,
            "app_metadata": {company_credentials.CONTACT_EMAIL_CLAIM: email},
        },
        {"type": "signup", "email": email},
        (user.id, {"app_metadata": {
            company_credentials.CONTACT_EMAIL_CLAIM: email,
            company_credentials.SIGNUP_CODE_LENGTH_CLAIM: 6,
        }}),
    ]


def test_password_selects_the_company_and_recovery_labels_each_link(monkeypatch):
    from state import company_credentials

    email = "shared@example.com"
    accounts = [
        {"login_email": email, "company_id": "041", "company_name": "Oak", "scoped": False},
        {"login_email": "other@accounts.costerly.ai", "company_id": "042", "company_name": "Elm", "scoped": True},
    ]
    sign_ins = []
    recovery_links = []
    emails = []

    def generate_recovery(payload):
        assert payload["type"] == "recovery"
        assert payload["options"]["redirect_to"].endswith("/recover")
        recovery_links.append(payload["email"])
        return SimpleNamespace(properties=SimpleNamespace(
            action_link=f"https://auth.example.com/link-{len(recovery_links)}"
        ))

    def sign_in_with_password(payload):
        sign_ins.append(payload)
        expected = {email: "OriginalCompany123", accounts[1]["login_email"]: "SecondCompany123"}
        if payload["password"] != expected[payload["email"]]:
            raise AuthApiError("Invalid login credentials", 400, "invalid_credentials")
        return SimpleNamespace(session=payload["email"])

    sessions = []
    auth = SimpleNamespace(
        admin=SimpleNamespace(generate_link=generate_recovery),
        sign_in_with_password=sign_in_with_password,
    )
    server = SimpleNamespace(auth=auth)
    monkeypatch.setattr(company_auth, "_server_client", lambda: server)
    monkeypatch.setattr(company_auth, "_auth_client", lambda: server)
    monkeypatch.setattr(company_auth, "_store_auth_session", sessions.append)
    monkeypatch.setattr(company_auth, "company_mail_configured", lambda: True)
    monkeypatch.setattr(company_auth, "company_accounts_for_email", lambda *_: accounts)
    monkeypatch.setattr(company_credentials, "_send_company_messages", emails.extend)
    monkeypatch.setattr(company_credentials, "reserve_company_mail", lambda *_: True)

    company_auth.sign_in(email, "SecondCompany123")
    company_auth.sign_in(email, "OriginalCompany123")
    assert sessions == [accounts[1]["login_email"], email]
    assert sign_ins == [
        {"email": email, "password": "SecondCompany123"},
        {"email": accounts[1]["login_email"], "password": "SecondCompany123"},
        {"email": email, "password": "OriginalCompany123"},
    ]
    with pytest.raises(AuthApiError, match="Invalid login credentials"):
        company_auth.sign_in(email, "WrongPassword123")
    assert len(sessions) == 2

    company_auth.request_password_recovery(email)
    assert recovery_links == [account["login_email"] for account in accounts]
    assert len(emails) == 2
    for index, (account, message) in enumerate(zip(accounts, emails), start=1):
        assert message["to"] == [email]
        assert account["company_name"] in message["subject"]
        assert "Company code" not in message["text"]
        assert f"https://auth.example.com/link-{index}" in message["text"]


def test_invited_registration_callbacks_avoid_post_submit_reruns():
    source = inspect.getsource(company_auth.render_login_or_signup)
    create_branch = source.split('invitation.kind == "create"', 1)[1].split(
        'invitation.kind == "join"', 1
    )[0]
    join_branch = source.split('invitation.kind == "join"', 1)[1].split(
        '_render_auth_heading("Sign in")', 1
    )[0]

    assert "on_click=_submit_company_creation" in create_branch
    assert "on_click=_submit_company_join" in join_branch
    assert "st.rerun()" not in create_branch
    assert "st.rerun()" not in join_branch


def test_existing_email_stays_on_registration_form_with_actionable_error(monkeypatch):
    documents = _documents()
    legal_loads = []
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    monkeypatch.setattr(
        company_auth,
        "current_legal_documents",
        lambda _client: legal_loads.append("load") or documents,
    )
    monkeypatch.setattr(company_auth, "_server_client", lambda: object())

    def reject_existing(*_args, **kwargs):
        assert kwargs["documents"] is documents
        raise company_auth.ExistingLoginPasswordError("existing")

    monkeypatch.setattr(company_auth, "begin_verified_sign_up", reject_existing)
    app = AppTest.from_function(_render_company_registration).run()
    app.text_input(key="signup_company_name").set_value("Workshop")
    app.text_input(key="signup_email").set_value("owner@example.com")
    app.text_input(key="signup_password").set_value("Strong123")
    app.text_input(key="signup_password_confirm").set_value("Strong123")
    app.checkbox(key="company_creation_terms_accepted").check()
    next(b for b in app.button if b.label == "Create Company Account").click().run()

    assert not app.exception
    assert any(b.label == "Create Company Account" for b in app.button)
    rendered = "\n".join(item.value for item in app.markdown)
    assert "This email already has a login. Sign in or use another email" in rendered
    assert 'data-auth-feedback-id="company-form-1"' in rendered
    assert "Check your email to verify your account" not in rendered
    assert legal_loads == ["load", "load"]

    app.text_input(key="signup_email").set_value("second@example.com")
    next(b for b in app.button if b.label == "Create Company Account").click().run()

    assert not app.exception
    rendered = "\n".join(item.value for item in app.markdown)
    assert "This email already has a login. Sign in or use another email" in rendered
    assert 'data-auth-feedback-id="company-form-2"' in rendered
    assert "Check your email to verify your account" not in rendered
    assert legal_loads == ["load", "load", "load"]


def test_returning_sign_in_never_discloses_terms_before_authentication(monkeypatch):
    monkeypatch.setattr(company_auth, "legal_consent_enabled", lambda: True)
    app = AppTest.from_function(_render_sign_in).run()

    assert not app.exception
    assert not any(
        checkbox.label == legal_consent.TERMS_CHECKBOX_TEXT
        for checkbox in app.checkbox
    )
    assert not app.expander


def test_verification_screen_is_minimal_and_has_quiet_support_route():
    app = AppTest.from_function(_render_sign_in)
    app.session_state["pending_verification_email"] = "owner@example.com"
    app.run()

    rendered = "\n".join(item.value for item in app.markdown)
    assert "Check your email to verify your account" in rendered
    assert "Contact support" in rendered
    assert "auth-message-card" in rendered
    assert not app.text_input
    assert not app.button


def test_confirmation_error_returns_through_public_app_wrapper(monkeypatch):
    monkeypatch.setattr(
        company_auth,
        "get_optional_secret",
        lambda name: "https://app.costerly.ai/" if name == "COSTERLY_PUBLIC_URL" else None,
    )

    app = AppTest.from_function(_render_email_confirmation_error).run()

    rendered = "\n".join(item.value for item in app.markdown)
    assert not app.exception
    assert 'href="https://app.costerly.ai/" target="_top"' in rendered
    assert 'href="/" target="_top"' not in rendered


def test_every_company_setup_state_uses_the_shared_auth_template():
    missing = AppTest.from_function(_render_missing_invitation_setup).run()
    create = AppTest.from_function(_render_create_company_setup).run()
    join = AppTest.from_function(_render_join_company_setup).run()

    missing_markup = "\n".join(item.value for item in missing.markdown)
    create_markup = "\n".join(item.value for item in create.markdown)
    join_markup = "\n".join(item.value for item in join.markdown)
    assert "Invitation required" in missing_markup
    assert "auth-message-card" in missing_markup
    assert "Finish creating your company" in create_markup
    assert "Join your company" in join_markup
    assert any(button.label == "Continue" for button in create.button)
    assert any(button.label == "Join company" for button in join.button)
    assert all(not app.exception for app in (missing, create, join))


def test_auth_screen_inventory_uses_one_heading_renderer():
    source = (ROOT / "state/company_auth.py").read_text()
    setup_source = source.split("def render_company_setup", 1)[1].split(
        "def _open_company_account", 1
    )[0]
    expected_headings = {
        "Sign in",
        "Create Your Company Account",
        "Join your company",
        "Check your email to verify your account",
        "This verification link is invalid or has expired",
        "Reset password",
        "Updated Terms of Service",
        "Finish creating your company",
        "Invitation required",
    }
    for heading in expected_headings:
        assert f'_render_auth_heading("{heading}")' in source
    assert "st.title(" not in setup_source


def test_terms_validation_is_part_of_the_first_registration_submit():
    errors = company_auth.registration_validation_errors(
        "owner@example.com",
        "Strong123",
        "Strong123",
        "Workshop",
        False,
    )
    assert errors == {"terms": "Agree to the Terms of Service to continue"}


def test_confirmation_and_permanent_privacy_routes_are_wired():
    wrapper = (ROOT / "cloudflare/index.html").read_text()
    component = (ROOT / "ui/browser_session_component/index.html").read_text()
    redirects = (ROOT / "cloudflare/_redirects").read_text()

    assert '["signup", "email"].includes(recoveryFragment.get("type"))' in wrapper
    assert 'appUrl.searchParams.set("auth_flow", "confirmation")' in wrapper
    assert "costerly:confirmation-fragment-consumed" in wrapper
    assert '<a href="/privacy"' in wrapper
    assert 'args.confirmationRequested' in component
    assert 'confirmation: Boolean(confirmationSession)' in component
    assert 'const confirmationStorageKey = `${storageKey}:confirmation`' in component
    assert "window.sessionStorage.getItem(confirmationStorageKey)" in component
    assert "/confirm  /index.html  200" in redirects
    assert "/terms " not in redirects
    assert "/privacy " not in redirects
    assert (ROOT / "cloudflare/terms.html").is_file()
    assert (ROOT / "cloudflare/privacy.html").is_file()


def test_updated_terms_gate_precedes_application_controls():
    app_source = (ROOT / "app.py").read_text()
    gate_position = app_source.index("server.legal_terms_gate_sign_in_result")
    controls_position = app_source.index("render_account_control(")
    assert gate_position < controls_position
    authenticated_section = app_source.split(
        'post_sign_in_terms_check = st.session_state.pop(', 1
    )[1].split("platform_user_id =", 1)[0]
    assert "terms_acceptance_required(" not in authenticated_section
    assert "server.legal_terms_gate_resume_skip" in authenticated_section

    auth_source = (ROOT / "state/company_auth.py").read_text()
    gate_source = auth_source.split("def render_terms_acceptance", 1)[1].split(
        "def authenticate_invited_creator", 1
    )[0]
    assert '"Sign out"' in gate_source
    assert "on_click=sign_out" in gate_source


def test_failed_sign_in_legal_check_stays_a_visible_gate_not_a_resume_skip():
    auth_source = (ROOT / "state/company_auth.py").read_text()
    sign_in_source = auth_source.split("def _submit_login", 1)[1].split(
        "def _verified_token_identity", 1
    )[0]
    assert '"error": True' in sign_in_source


def test_terms_gate_uses_the_minimal_updated_terms_heading(monkeypatch):
    monkeypatch.setattr(company_auth, "current_legal_documents", lambda _client: _documents())
    monkeypatch.setattr(company_auth, "_server_client", lambda: object())

    app = AppTest.from_function(_render_terms_gate).run()
    rendered = "\n".join(item.value for item in app.markdown)
    assert '<h1>Updated Terms of Service</h1>' in rendered
    assert "We updated" not in rendered
    assert "We’ve updated" not in rendered
    assert '<span class="auth-terms-title">' not in rendered


def test_terms_heading_uses_the_established_regular_weight_and_disclosure_fades():
    css = (ROOT / "styles/auth.py").read_text()

    assert ".auth-brand-terms-of-service h1" in css
    assert ".auth-brand-updated-terms-of-service h1" in css
    assert "font-size: 40px;" in css
    assert "font-weight: 400;" in css
    assert ".auth-terms-preview" in css
    assert "-webkit-line-clamp: 3;" in css
    assert "mask-image: linear-gradient" in css
    assert "details[open] .auth-terms-preview" in css


def test_terms_gate_uses_the_same_auth_geometry_as_sign_in():
    css = (ROOT / "styles/auth.py").read_text()

    assert "position: absolute;" in css
    assert "top: calc(var(--app-header-top) + 16px);" in css
    assert '[data-testid="stElementContainer"]:has(.costerly-app-header)' in css
    shared_heading_slot = css.split(".auth-brand {", 1)[1].split("}", 1)[0]
    assert "min-height: 90px;" in shared_heading_slot
    assert "margin-bottom: 24px;" in shared_heading_slot
    assert "align-items: center;" in shared_heading_slot
    assert ".auth-message-card" in css


def test_terms_gate_rejects_missing_consent_without_a_server_rerun():
    interactions = (ROOT / "styles/auth.py").read_text()
    gate_source = (ROOT / "state/company_auth.py").read_text().split(
        "def render_terms_acceptance", 1
    )[1].split("def authenticate_invited_creator", 1)[0]
    message = (
        "To continue using Costerly AI, please agree to the updated Terms of Service"
    )

    assert "function setTermsFeedback" in interactions
    assert "event.preventDefault();" in interactions
    assert "event.stopImmediatePropagation();" in interactions
    assert "}, true);" in interactions
    assert message in interactions
    assert message in gate_source


def test_current_legal_documents_identify_the_registered_exempt_dealer():
    terms = (ROOT / "cloudflare/terms.html").read_text()
    privacy = (ROOT / "cloudflare/privacy.html").read_text()

    for document in (terms, privacy):
        assert "Kirill Ginzburg" in document
        assert "קיריל גינזבורג" in document
        assert "346904519" in document
        assert "exempt dealer (osek patur)" in document
        assert "עוסק פטור" not in document


def test_version_one_publication_remains_an_immutable_audit_record():
    publication = (
        ROOT / "db/sql/2026_09_25_publish_legal_documents_v1.sql"
    ).read_text()

    assert "('terms', '1.0'), ('privacy', '1.0')" in publication
    assert "a4f970a69d10f0988b275b704f36bee297ad2a23c53b59853c85895d7bfc6fa4" in publication
    assert "437bd95ede5edef786762d9a5ec185935bf518808d517ddcf7d6a46188f7b17d" in publication


def test_version_one_one_publication_remains_an_immutable_audit_record():
    publication = (
        ROOT / "db/sql/2026_09_25_publish_legal_documents_v1_1.sql"
    ).read_text()

    assert "c57cb8acd7fc91a59d05a6c49bf0fc52b9efbf1e614500a092d59039952630c1" in publication
    assert "96fbec67a23be6b518a60ae42d988a8e86f745de1e2b718f8a32b03131b44801" in publication
    assert "('terms', '1.1'), ('privacy', '1.1')" in publication


def test_terms_one_two_contains_the_agreed_product_and_risk_contract():
    terms = (ROOT / "cloudflare/terms.html").read_text()
    privacy = (ROOT / "cloudflare/privacy.html").read_text()

    required_terms = (
        "Organization Admin",
        "A Member does not represent",
        "invitation links",
        "The Operator is not required to investigate",
        "defend, indemnify and hold harmless",
        "limited, non-exclusive license",
        "need-to-know basis",
        "not used to train or improve the provider's general-purpose models",
        "output generated from Customer Content belongs to the Customer",
        "does not automatically convert into a paid subscription",
        "automatically renews",
        "have no independent cash value",
        "future billing periods after reasonable notice",
        "may be stored indefinitely",
        "Material changes require affected users to accept a new version",
        "future Costerly AI Ltd.",
        "US$100",
        "Tel Aviv-Jaffa",
        "entire agreement",
        "Failure to enforce a provision is not a waiver",
        "events beyond reasonable control",
        "will survive termination",
    )
    for clause in required_terms:
        assert clause in terms
    assert "where configuration permits" not in terms
    assert "where their applicable service terms provide" not in terms
    assert "Coasterly" not in terms + privacy


def test_current_terms_close_customer_user_billing_ai_and_processing_gaps():
    terms = (ROOT / "cloudflare/terms.html").read_text()

    required_terms = (
        "The Customer, not an individual user or payer",
        'Organization Admins and Members are collectively "Users."',
        "authorized to create the account for the Customer, accept these Terms for the Customer",
        "A Member does not represent",
        "all acts and omissions of its Users",
        "its Users' acts or omissions",
        "clients, customers, contractors, architects, suppliers, employees, data subjects",
        "trade name, not a separate legal entity",
        "only AI-provider services, account types, contractual terms and technical configurations",
        "A paid subscription belongs to the Customer",
        "identity of the cardholder or payment-method owner does not change the Customer",
        "Customer is the controller and the Operator is the processor",
        "confirmed personal-data breach affecting Customer Content",
        "cross-border transfers needed to provide the service and permitted by applicable law",
        "separate Data Processing Agreement may supplement these Terms",
    )
    for clause in required_terms:
        assert clause in terms


def test_terms_one_two_publication_remains_an_immutable_audit_record():
    publication = (
        ROOT / "db/sql/2026_09_25_publish_legal_documents_v1_2.sql"
    ).read_text()

    assert "aadc32bc8cf8c2b30d8d8d7b4e721ee5864fd39d6c61ca54ddee30e6b00a5ec3" in publication
    assert "acceptance_version from 2 to 3" in publication
    assert "where document_type = 'terms' and version = '1.1'" in publication


def test_terms_one_three_publication_remains_an_immutable_audit_record():
    publication = (
        ROOT / "db/sql/2026_09_25_publish_terms_v1_3.sql"
    ).read_text()

    assert "346cb5ee4be1cac1b0fa4a80deb8c1a89a330e426dae8d931485b79233cc2b0d" in publication
    assert "acceptance_version from 3 to 4" in publication
    assert "where document_type = 'terms' and version = '1.2'" in publication


def test_current_terms_define_the_three_layer_customer_content_model():
    terms_path = ROOT / "cloudflare/terms.html"
    terms = terms_path.read_text()
    publication = (
        ROOT / "db/sql/2026_09_26_publish_terms_v1_4_privacy_v1_3.sql"
    ).read_text()

    assert "Version 1.4, effective September 26, 2026" in terms
    assert (
        "Each User who accepts these Terms is individually bound by the provisions "
        "that apply to Users and is responsible for that User's own actions."
    ) in terms
    assert "as reasonably necessary to provide, operate, secure, support and troubleshoot" in terms
    assert "Authorized Operator personnel may manually access, open, review and analyze" in terms
    assert "testing, evaluation and improvement of estimation agents" in terms
    assert "need-to-know restrictions" in terms
    assert 'use of the service ("Derived Data")' in terms
    assert "pricing, materials, work categories, estimation practices, market activity" in terms
    assert "retain, use, reproduce, analyze, license, commercialize" in terms
    assert "does not identify or reasonably permit identification of the Customer" in terms
    assert "does not disclose or permit reasonable reconstruction of Customer Content" in terms
    assert "generalized skills, knowledge, concepts, methods, experience, market understanding" in terms
    assert "identifiable Customer Content" in terms
    assert "registration no. 346904519" in terms
    assert "business registration and exempt dealer number" not in terms

    # This material pass preserves the accepted risk protections.
    assert "A separate Data Processing Agreement may supplement these Terms" in terms
    assert "Subject to applicable law, Customer Content may be stored indefinitely" in terms
    assert "defend, indemnify and hold harmless" in terms
    assert "its Users' acts or omissions" in terms

    published_bytes = (
        terms_path.read_bytes()
        .replace(b"<!--email_off-->", b"")
        .replace(b"<!--/email_off-->", b"")
    )
    assert hashlib.sha256(published_bytes).hexdigest() in publication
    assert "acceptance_version from 4 to 5" in publication
    assert "where document_type = 'terms' and version = '1.3'" in publication


def test_privacy_one_two_publication_remains_an_immutable_audit_record():
    publication = (
        ROOT / "db/sql/2026_09_25_publish_privacy_v1_2.sql"
    ).read_text()

    assert "baee97a79a3be012dec6b0e5610aa380abd01e753dd64930ea97ec25bf13d674" in publication
    assert "Privacy acceptance_version remains 1" in publication
    assert "where document_type = 'privacy' and version = '1.1'" in publication


def test_current_privacy_policy_matches_the_three_layer_customer_content_model():
    privacy_path = ROOT / "cloudflare/privacy.html"
    privacy = privacy_path.read_text()
    publication = (
        ROOT / "db/sql/2026_09_26_publish_terms_v1_4_privacy_v1_3.sql"
    ).read_text()

    required_privacy = (
        "Version 1.3, effective September 26, 2026",
        "trade name under which the service is operated",
        "registration no. 346904519",
        "Costerly AI is not a separate legal entity",
        "Providing account and contact information is not required by law",
        "If this information is not provided",
        "Customer Content may be used to provide, operate, support, secure and troubleshoot",
        "Authorized Operator personnel may manually access, open, review and analyze",
        "Identifiable Customer Content is not used as a separate market-intelligence corpus",
        'use of the service ("Derived Data")',
        "pricing ranges, materials, work categories, benchmarks, trends",
        "does not identify or reasonably permit identification of the Customer",
        "does not disclose or permit reasonable reconstruction of Customer Content",
        "generalized skills, knowledge, concepts, methods, experience, market understanding",
        "Operator determines an independent purpose or applicable law assigns a different role",
        "validly anonymized",
        "aggregated or de-identified information",
        "service terms, account types and technical configurations",
        "short-lived encrypted session-resume cookie",
        "tab-scoped session storage",
        "first-party browser and server usage, reliability and performance events",
        "does not currently use third-party analytics or advertising cookies or SDKs",
        "transferred from Israel",
        "safeguards required by applicable law for international transfers",
    )
    for clause in required_privacy:
        assert clause in privacy

    assert "AI provider engaged for the service must not" not in privacy
    assert "business registration and exempt dealer number" not in privacy

    published_bytes = (
        privacy_path.read_bytes()
        .replace(b"<!--email_off-->", b"")
        .replace(b"<!--/email_off-->", b"")
    )
    assert hashlib.sha256(published_bytes).hexdigest() in publication
    assert "Privacy acceptance_version remains 1" in publication
    assert "requires_reacceptance" in publication
    assert "false" in publication
    assert "where document_type = 'privacy' and version = '1.2'" in publication


def test_migration_keeps_acceptance_evidence_append_only_and_server_written():
    sql = (
        ROOT / "db/sql/2026_09_25_legal_consent_verified_registration.sql"
    ).read_text()
    assert "legal_acceptance_events_append_only" in sql
    assert "legal_acceptance_bindings_append_only" in sql
    assert "grant execute on function public.begin_verified_legal_registration" in sql
    assert "grant execute on function public.complete_verified_legal_registration" in sql
    assert "grant execute on function public.record_current_terms_acceptance" in sql
    assert "from public, anon, authenticated" in sql


def test_migration_is_additive_and_refuses_a_partial_rerun():
    sql = (
        ROOT / "db/sql/2026_09_25_legal_consent_verified_registration.sql"
    ).read_text().lower()

    assert "drop table" not in sql
    assert "drop function" not in sql
    assert "drop trigger" not in sql
    assert "truncate " not in sql
    assert "create or replace" not in sql
    assert "a 3.11.1 legal-consent object already exists" in sql
    assert "required company access tables are missing" in sql


def test_feature_flag_defaults_on_with_explicit_rollback(monkeypatch):
    monkeypatch.delenv("LEGAL_CONSENT_ENABLED", raising=False)
    monkeypatch.setattr(
        legal_consent,
        "get_optional_secret",
        lambda _name, default=None: default,
    )
    assert legal_consent.legal_consent_enabled() is True

    monkeypatch.setattr(legal_consent, "get_optional_secret", lambda *_args: "false")
    assert legal_consent.legal_consent_enabled() is False


def test_returning_user_gate_uses_authenticated_user_and_terms_acceptance_version():
    tables = {
        "legal_document_releases": [
            {"document_type": "terms", "version": "1.1"},
            {"document_type": "privacy", "version": "3.0"},
        ],
        "legal_documents": [
            {
                "document_type": "terms",
                "version": "1.1",
                "acceptance_version": "1",
                "title": "Terms of Service",
                "effective_at": "2026-09-25T00:00:00Z",
                "content_sha256": "a" * 64,
                "public_path": "/terms",
                "requires_reacceptance": False,
                "published_at": "2026-09-25T00:00:00Z",
            },
            {
                "document_type": "privacy",
                "version": "3.0",
                "acceptance_version": "3",
                "title": "Privacy Policy",
                "effective_at": "2026-09-25T00:00:00Z",
                "content_sha256": "b" * 64,
                "public_path": "/privacy",
                "requires_reacceptance": False,
                "published_at": "2026-09-25T00:00:00Z",
            },
        ],
        "legal_acceptance_events": [
            {
                "event_id": "event-1",
                "user_id": "authenticated-user",
                "terms_acceptance_version": "1",
            }
        ],
    }
    client = _Client(tables)

    assert legal_consent.terms_acceptance_required(
        client, "authenticated-user"
    ) is False
    assert legal_consent.terms_acceptance_required(client, "another-user") is True

    tables["legal_documents"][0]["acceptance_version"] = "2"
    assert legal_consent.terms_acceptance_required(
        _Client(tables), "authenticated-user"
    ) is True
    assert legal_consent.has_terms_acceptance_history(
        _Client(tables), "authenticated-user"
    ) is True
    assert legal_consent.has_terms_acceptance_history(
        _Client(tables), "another-user"
    ) is False


def test_confirmation_email_is_branded_direct_and_not_threaded():
    html = (ROOT / "notes/email_templates/confirm_signup.html").read_text()
    subject = (
        ROOT / "notes/email_templates/confirm_signup.subject.txt"
    ).read_text().strip()

    assert "Costerly AI" in html
    assert 'href="{{ .ConfirmationURL }}"' in html
    assert ">Verify email</a>" in html
    assert "costerly-ai-logo.png" in html
    assert "light only" in html
    assert "gmail-blend-difference-black" in html
    assert "{{ .TokenHash }}" in subject
