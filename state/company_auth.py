from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
import html
import json
import re
import secrets
import time
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID

import streamlit as st
from supabase import create_client
from supabase.lib.client_options import SyncClientOptions
from supabase_auth.errors import AuthApiError, AuthError
from postgrest.exceptions import APIError

from config import get_optional_secret
from db.supabase_client import get_supabase_client
from styles.auth import (
    apply_auth_css,
    install_auth_form_interactions,
    render_auth_email_input,
    render_auth_field_marker,
    render_auth_form_feedback,
    show_company_creation_started,
)
from use_cases.invite_links import (
    DEFAULT_PUBLIC_APP_URL,
    invite_token_hash,
    invite_url,
    new_invite_token,
    public_app_url,
    valid_invite_token,
)
from use_cases.email_addresses import (
    EMAIL_ADDRESS_FORMAT_ERROR,
    email_address_validation_error,
    is_valid_email_address,
)
from ui.app_header import render_account_header_controls
from ui.browser_session import (
    browser_session_exchange,
    clear_recovery_browser_route,
    write_fast_resume_cookie,
)
from state.session_resume import restore_resume_session, seal_resume_session
from state.company_credentials import (
    CONTACT_EMAIL_CLAIM,
    MAX_SIGNUP_CODE_LENGTH,
    MIN_SIGNUP_CODE_LENGTH,
    SCOPED_AUTH_DOMAIN,
    SIGNUP_CODE_LENGTH_CLAIM,
    company_accounts_for_email,
    company_mail_configured,
    provision_company_credentials,
    record_signup_code_format,
    reserve_company_mail,
    renew_company_signup_code,
    send_company_confirmation,
    send_company_recovery,
)
from state.member_logout import (
    consume_removed_session,
    kick_out_member_sessions,
    session_was_removed,
)
from state.legal_consent import (
    LegalDocumentSet,
    SUPPORT_EMAIL,
    TERMS_CHECKBOX_TEXT,
    current_legal_documents,
    legal_consent_enabled,
    pending_registration_for_invitation,
    pending_registration_for_user,
    record_current_terms_acceptance,
    record_pending_registration,
    terms_acceptance_required,
    terms_disclosure_content,
)


@dataclass(frozen=True)
class CompanyAccess:
    user_id: str
    email: str
    company_id: str | None
    role: str | None
    access_token: str


@dataclass(frozen=True)
class InvitationContext:
    kind: str  # "create" or "join"
    token: str


@dataclass(frozen=True)
class SignupConfirmation:
    attempt: str
    invite_hash: str
    user_id: str
    login_email: str
    contact_email: str
    organization_name: str | None
    code_length: int = MIN_SIGNUP_CODE_LENGTH


class ExistingLoginPasswordError(ValueError):
    """An invited signup used an existing email with a different password."""


EXISTING_EMAIL_REGISTRATION_MESSAGE = (
    "This email already has a login. Sign in or use another email"
)


_LOCAL_REGISTRATION_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _request_uses_localhost(request_url: str | None) -> bool:
    """Identify only explicit local browser origins; test/unknown URLs stay neutral."""
    if not request_url:
        return False
    return (urlsplit(str(request_url)).hostname or "").lower() in _LOCAL_REGISTRATION_HOSTS


def require_public_invitation_request() -> None:
    """Prevent an invitation from creating accounts or companies via localhost."""
    try:
        request_url = str(st.context.url or "")
    except Exception:
        request_url = ""
    if _request_uses_localhost(request_url):
        raise PermissionError(
            "Open this invitation through the public Costerly AI application. "
            "Company accounts cannot be created on localhost."
        )


def _render_auth_heading(title: str, subtitle: str | None = None) -> None:
    apply_auth_css()
    st.markdown('<div class="auth-screen-active" style="display:none"></div>', unsafe_allow_html=True)
    variant = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    html = (
        f'<div class="auth-brand auth-brand-{variant}">'
        f'<h1>{title}</h1>'
        + (f'<p>{subtitle}</p>' if subtitle else '')
        + '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def validate_registration(
    email: str,
    password: str,
    password_confirm: str,
    company_name: str | None = None,
    terms_accepted: bool | None = None,
) -> None:
    errors = registration_validation_errors(
        email,
        password,
        password_confirm,
        company_name,
        terms_accepted,
    )
    if errors:
        raise ValueError(next(iter(errors.values())))


def registration_validation_errors(
    email: str,
    password: str,
    password_confirm: str,
    company_name: str | None = None,
    terms_accepted: bool | None = None,
) -> dict[str, str]:
    """Return every invalid registration field so one submit marks them all."""
    errors: dict[str, str] = {}
    if company_name is not None and not company_name.strip():
        errors["company"] = "Enter your company name"
    email_error = email_address_validation_error(email)
    if email_error:
        errors["email"] = email_error
    if len(password) < 8 or not re.search(r"[a-z]", password) or not re.search(r"[A-Z]", password) or not re.search(r"[0-9]", password):
        errors["password"] = "Password needs at least 8 characters, an uppercase letter, a lowercase letter and a number"
    if not password_confirm:
        errors["confirm"] = "Confirm your password"
    elif password != password_confirm:
        errors["confirm"] = "Passwords do not match"
    if terms_accepted is False:
        errors["terms"] = "Agree to the Terms of Service to continue"
    return errors


def _set_registration_form_errors(
    state_key: str,
    errors: dict[str, str],
) -> None:
    """Store form errors with a new render identity for every submit result."""
    revision_key = f"{state_key}_revision"
    st.session_state[revision_key] = int(
        st.session_state.get(revision_key) or 0
    ) + 1
    st.session_state[state_key] = errors


def _first_auth_form_error(
    errors: dict[str, str],
    fields: tuple[str, ...],
) -> str | None:
    """Return the first actionable message in the form's visual field order."""
    return next((str(errors[field]) for field in fields if errors.get(field)), None)


def password_validation_errors(password: str, password_confirm: str) -> dict[str, str]:
    """Apply the registration password policy without requiring an email."""
    errors: dict[str, str] = {}
    if len(password) < 8 or not re.search(r"[a-z]", password) or not re.search(r"[A-Z]", password) or not re.search(r"[0-9]", password):
        errors["password"] = "Password needs at least 8 characters, an uppercase letter, a lowercase letter and a number"
        return errors
    if not password_confirm:
        errors["confirm"] = "Confirm your password"
    elif password != password_confirm:
        errors["confirm"] = "Passwords do not match"
    return errors


def company_auth_enabled() -> bool:
    """Opt-in until the DB migration and browser policy switch deploy together."""
    return str(get_optional_secret("COMPANY_AUTH_ENABLED", "false")).lower() in {
        "1", "true", "yes", "on",
    }


def _auth_client():
    url = get_optional_secret("SUPABASE_URL")
    key = get_optional_secret("SUPABASE_ANON_KEY")
    if not url or not key:
        raise RuntimeError("Company auth requires SUPABASE_URL and SUPABASE_ANON_KEY.")
    # Do not share an auth client across Streamlit users: its session is mutable.
    # Streamlit owns the session. A short-lived SDK client must not rotate its
    # refresh token in a background timer without updating browser persistence.
    return create_client(url, key, options=SyncClientOptions(
        auto_refresh_token=False, persist_session=False,
    ))


def _server_client():
    if not get_optional_secret("SUPABASE_SERVICE_ROLE_KEY"):
        raise RuntimeError("Company auth requires a server-side service role key.")
    return get_supabase_client()


def invalidate_company_access() -> None:
    st.session_state.pop("_company_access_cache", None)


def _store_auth_session(session: object) -> None:
    if session is None:
        raise RuntimeError("Supabase did not return a sign-in session.")
    invalidate_company_access()
    st.session_state.auth_access_token = session.access_token
    st.session_state.auth_refresh_token = session.refresh_token
    st.session_state.auth_expires_at = int(session.expires_at or 0)
    resume_blob = seal_resume_session(
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        expires_at=int(session.expires_at or 0),
    )
    st.session_state._browser_auth_pending = {
        "action": "store",
        "issued_at": str(time.time_ns()),
        "request_id": secrets.token_urlsafe(12),
        "session": {
            "access_token": session.access_token,
            "refresh_token": session.refresh_token,
            "expires_at": int(session.expires_at or 0),
        },
        "resume_blob": resume_blob,
    }
    # Also carry the latest write into the ready component. It commits to
    # browser storage synchronously before any deployment reload is announced.
    st.session_state._browser_auth_latest_write = dict(st.session_state._browser_auth_pending)


def sync_browser_auth_session(
    *,
    trace_id: str | None = None,
    run_id: str | None = None,
    run_sequence: int | None = None,
    server_elapsed_before_component_ms: float | None = None,
    recovery_requested: bool = False,
    confirmation_requested: bool = False,
) -> bool:
    """Restore or persist the tab-scoped Supabase session.

    Reads browser storage only while bootstrapping a new Streamlit session.
    Store and clear commands are fire-and-forget so their component render
    cannot schedule a rerun that consumes the next user interaction.
    """
    if consume_removed_session():
        clear_auth_session()
        st.session_state._browser_auth_pending = {
            "action": "clear",
            "issued_at": str(time.time_ns()),
            "request_id": secrets.token_urlsafe(12),
            "session": None,
        }
        st.session_state._browser_auth_latest_write = dict(st.session_state._browser_auth_pending)
    pending = st.session_state.get("_browser_auth_pending")
    has_memory_session = bool(
        st.session_state.get("auth_access_token")
        and st.session_state.get("auth_refresh_token")
    )
    if (
        confirmation_requested
        and has_memory_session
        and st.session_state.get("auth_confirmation_complete")
    ):
        st.session_state._browser_auth_initialized = True
        st.session_state._browser_auth_sync_outcome = "confirmation_already_restored"
        return True
    if (
        not isinstance(pending, dict)
        and not st.session_state.get("_browser_auth_initialized")
        and not has_memory_session
        and not st.session_state.get("_browser_auth_cookie_retry")
        and not recovery_requested
        and not confirmation_requested
    ):
        outcome, restored = restore_resume_session(st.context.cookies)
        st.session_state._fast_resume_outcome = outcome
        if restored is not None:
            st.session_state.auth_access_token = restored["access_token"]
            st.session_state.auth_refresh_token = restored["refresh_token"]
            st.session_state.auth_expires_at = restored["expires_at"]
            st.session_state._browser_auth_initialized = True
            st.session_state._browser_auth_sync_outcome = "fast_resume_restored"
            return True
    elif "_fast_resume_outcome" not in st.session_state:
        st.session_state._fast_resume_outcome = "not_attempted"

    if isinstance(pending, dict):
        action = str(pending.get("action") or "read")
        request_id = str(pending.get("request_id") or "")
        session = pending.get("session") if isinstance(pending.get("session"), dict) else None
        resume_blob = (
            str(pending.get("resume_blob")) if pending.get("resume_blob") else None
        )
    elif (
        st.session_state.get("_browser_auth_initialized")
        and not recovery_requested
        and not confirmation_requested
    ):
        st.session_state._browser_auth_sync_outcome = "already_initialized"
        return True
    else:
        request_id = st.session_state.setdefault(
            "_browser_auth_read_request", secrets.token_urlsafe(12)
        )
        action = "read"
        session = None
        resume_blob = None

    result = browser_session_exchange(
        action=action,
        request_id=request_id,
        issued_at=str(pending.get("issued_at") or "0") if isinstance(pending, dict) else "0",
        session=session,
        resume_blob=resume_blob,
        trace_id=trace_id,
        run_id=run_id,
        run_sequence=run_sequence,
        server_elapsed_before_component_ms=server_elapsed_before_component_ms,
        recovery_requested=recovery_requested,
        confirmation_requested=confirmation_requested,
    )
    if action in {"store", "clear"}:
        st.session_state.pop("_browser_auth_pending", None)
        st.session_state._browser_auth_initialized = True
        st.session_state._browser_auth_sync_outcome = f"{action}_dispatched"
        return True

    if not result or result.get("requestId") != request_id:
        st.session_state._browser_auth_sync_outcome = (
            "memory_session" if has_memory_session else "waiting_for_browser"
        )
        return has_memory_session

    if isinstance(pending, dict):
        st.session_state.pop("_browser_auth_pending", None)

    stored = result.get("session")
    is_recovery = bool(result.get("recovery"))
    is_confirmation = bool(result.get("confirmation"))
    if not has_memory_session and isinstance(stored, dict):
        access_token = stored.get("access_token")
        refresh_token = stored.get("refresh_token")
        if isinstance(access_token, str) and isinstance(refresh_token, str):
            st.session_state.auth_access_token = access_token
            st.session_state.auth_refresh_token = refresh_token
            expires_at = int(stored.get("expires_at") or 0)
            st.session_state.auth_expires_at = expires_at
            if is_recovery:
                st.session_state.auth_recovery_mode = True
                st.session_state.auth_recovery_email = _token_email_claim(
                    access_token
                )
                st.session_state._fast_resume_outcome = "recovery_session"
            elif is_confirmation:
                st.session_state.auth_confirmation_complete = True
                resume_blob = seal_resume_session(
                    access_token=access_token,
                    refresh_token=refresh_token,
                    expires_at=expires_at,
                )
                if resume_blob:
                    write_fast_resume_cookie(resume_blob)
                    st.session_state._fast_resume_outcome = "confirmation_session"
            else:
                resume_blob = seal_resume_session(
                    access_token=access_token,
                    refresh_token=refresh_token,
                    expires_at=expires_at,
                )
                if resume_blob:
                    write_fast_resume_cookie(resume_blob)
                    st.session_state._fast_resume_outcome = "promoted_from_browser"
    if recovery_requested and not is_recovery:
        st.session_state.auth_recovery_error = True
        st.session_state.auth_recovery_mode = True
    if confirmation_requested and not is_confirmation:
        st.session_state.auth_confirmation_error = True
    st.session_state._browser_auth_initialized = True
    st.session_state._browser_auth_sync_outcome = (
        "browser_session_restored"
        if not has_memory_session and isinstance(stored, dict)
        else "browser_session_empty"
    )
    return True


def password_recovery_url() -> str:
    """Return the exact public recovery route allowed by Supabase Auth."""
    base = public_app_url(
        get_optional_secret("COSTERLY_PUBLIC_URL") or DEFAULT_PUBLIC_APP_URL
    )
    parts = urlsplit(base)
    return urlunsplit((parts.scheme, parts.netloc, "/recover", "", ""))


def request_password_recovery(email: str) -> None:
    """Send an expiring recovery link for each company account."""
    if not is_valid_email_address(email):
        raise ValueError(EMAIL_ADDRESS_FORMAT_ERROR)
    started_at = time.perf_counter()
    status = "ok"
    try:
        if company_mail_configured():
            server = _server_client()
            accounts = company_accounts_for_email(server, email.strip())
            if any(account["scoped"] for account in accounts):
                send_company_recovery(server, email, accounts, password_recovery_url())
                return
        _auth_client().auth.reset_password_for_email(
            email.strip(),
            {"redirect_to": password_recovery_url()},
        )
    except Exception:
        status = "error"
        raise
    finally:
        st.session_state._runtime_completed_action = {
            "action": "auth_password_recovery_requested",
            "status": status,
            "duration_ms": (time.perf_counter() - started_at) * 1000,
        }


def update_recovered_password(password: str, password_confirm: str) -> None:
    """Update the password only through the verified Supabase recovery session."""
    errors = password_validation_errors(password, password_confirm)
    if errors:
        raise ValueError(next(iter(errors.values())))
    if not st.session_state.get("auth_recovery_mode"):
        raise PermissionError("Open a valid password recovery link first")
    access_token = str(st.session_state.get("auth_access_token") or "")
    refresh_token = str(st.session_state.get("auth_refresh_token") or "")
    if not access_token or not refresh_token:
        raise PermissionError("This password recovery link is no longer valid")
    started_at = time.perf_counter()
    status = "ok"
    error_type = ""
    error_code = ""
    try:
        client = _auth_client()
        client.auth.set_session(access_token, refresh_token)
        client.auth.update_user({"password": password})
    except Exception as exc:
        status = "error"
        error_type = type(exc).__name__
        error_code = str(getattr(exc, "code", "") or "unknown")
        raise
    finally:
        st.session_state._runtime_completed_action = {
            "action": "auth_password_updated",
            "status": status,
            "duration_ms": (time.perf_counter() - started_at) * 1000,
        }
        if error_type:
            st.session_state._runtime_completed_action.update({
                "error_type": error_type,
                "error_code": error_code,
            })


def _password_update_error_message(exc: AuthError) -> str:
    """Return actionable recovery copy without exposing provider details."""
    code = str(getattr(exc, "code", "") or "")
    if code == "weak_password":
        return "Use a stronger password that meets every requirement shown above"
    if code == "same_password":
        return "Choose a password different from your current password"
    if code in {"reauthentication_needed", "reauthentication_not_valid"}:
        return "Request a new password reset link and try again"
    if code in {"invalid_jwt", "session_not_found", "otp_expired"}:
        return "This password recovery link is no longer valid. Request a new one"
    return "We couldn't update your password. Request a new recovery link and try again"


def _submit_password_recovery_request() -> None:
    """Send recovery from Sign in without introducing another auth screen."""
    email = str(st.session_state.get("login_email") or "")
    st.session_state.auth_feedback_id = secrets.token_urlsafe(8)
    st.session_state.pop("company_login_error", None)
    st.session_state.pop("company_login_email_error", None)
    st.session_state.pop("company_login_invalid_fields", None)
    st.session_state.pop("password_recovery_request_error", None)
    st.session_state.pop("password_recovery_request_complete", None)
    email_error = email_address_validation_error(email)
    if email_error:
        st.session_state.password_recovery_request_error = email_error
        return
    try:
        request_password_recovery(email)
    except Exception:
        # Keep the response neutral. Neither account existence nor delivery
        # provider state should be exposed from the Sign in screen.
        pass
    st.session_state.password_recovery_request_complete = True


def _clear_password_recovery(*, updated: bool) -> None:
    """Clear the short-lived recovery session and return to normal Sign in."""
    completed_action = st.session_state.get("_runtime_completed_action")
    clear_auth_session()
    if completed_action:
        st.session_state._runtime_completed_action = completed_action
    st.session_state._browser_auth_pending = {
        "action": "clear",
        "issued_at": str(time.time_ns()),
        "request_id": secrets.token_urlsafe(12),
        "session": None,
    }
    st.session_state.auth_view = "sign_in"
    st.session_state.clear_recovery_browser_route = True
    if updated:
        st.session_state.password_recovery_complete = True
        st.session_state.auth_feedback_id = secrets.token_urlsafe(8)
    if "auth_flow" in st.query_params:
        del st.query_params["auth_flow"]


def _finish_password_recovery() -> None:
    _clear_password_recovery(updated=True)


def _abandon_password_recovery() -> None:
    _clear_password_recovery(updated=False)


def clear_auth_session() -> None:
    profile_reads = st.session_state.get("company_profile_preload")
    if isinstance(profile_reads, dict):
        for entry in profile_reads.get("entries", {}).values():
            entry["future"].cancel()
    for key in list(st.session_state.keys()):
        if key not in {
            "_app_boot_id",
            "_runtime_session_id",
            "_runtime_trace_id",
            "_runtime_run_sequence",
        }:
            del st.session_state[key]


def _password_sign_in(email: str, password: str):
    auth = _auth_client().auth
    try:
        return auth.sign_in_with_password({"email": email, "password": password})
    except AuthApiError as original_error:
        if original_error.code not in {"invalid_credentials", "email_not_confirmed", "email_not_verified"}:
            raise
        for account in company_accounts_for_email(_server_client(), email):
            if not account["scoped"]:
                continue
            try:
                return auth.sign_in_with_password({"email": account["login_email"], "password": password})
            except AuthApiError as scoped_error:
                if scoped_error.code != "invalid_credentials":
                    raise
        raise


def sign_in(email: str, password: str) -> None:
    started_at = time.perf_counter()
    try:
        response = _password_sign_in(email.strip(), password)
    except Exception:
        st.session_state._runtime_completed_action = {
            "action": "auth_sign_in",
            "status": "error",
            "duration_ms": (time.perf_counter() - started_at) * 1000,
        }
        raise
    clear_auth_session()
    _store_auth_session(response.session)
    st.session_state._runtime_completed_action = {
        "action": "auth_sign_in",
        "status": "ok",
        "duration_ms": (time.perf_counter() - started_at) * 1000,
    }


def sign_up(email: str, password: str, invitation: InvitationContext) -> None:
    """Create an invited account without changing project-wide mail settings."""
    require_public_invitation_request()
    if not valid_invite_token(invitation.token) or invitation_from_url() != invitation:
        raise PermissionError("A valid invitation link is required.")
    validate_registration(email, password, password)
    # Admin create_user is server-only and sends no confirmation email.
    # The pilot deliberately accepts unverified email identifiers. The key is
    # never passed to client-side JavaScript.
    _server_client().auth.admin.create_user({
        "email": email.strip(),
        "password": password,
        "email_confirm": True,
    })
    sign_in(email, password)


def begin_verified_sign_up(
    email: str,
    password: str,
    invitation: InvitationContext,
    *,
    organization_name: str | None = None,
    documents: LegalDocumentSet | None = None,
) -> None:
    """Create an inactive account and preserve its legal registration context."""
    require_public_invitation_request()
    if not valid_invite_token(invitation.token) or invitation_from_url() != invitation:
        raise PermissionError("A valid invitation link is required.")
    if not company_mail_configured():
        raise RuntimeError("Signup code delivery is unavailable")
    server = _server_client()
    if documents is None:
        documents = current_legal_documents(server)
    contact_email = email.strip()
    if contact_email.lower().endswith(f"@{SCOPED_AUTH_DOMAIN}"):
        raise ValueError("Enter your contact email address")
    token_hash = invite_token_hash(invitation.token)
    if not reserve_company_mail(server, "company_signup", token_hash):
        raise ValueError("Wait a minute before trying registration again")
    # Each invitation uses its own Auth identity. A new attempt cannot change
    # the password or confirmation token for a different company account.
    user_id, login_email, code = provision_company_credentials(server, contact_email, password)
    attempt = record_pending_registration(
        server,
        user_id=user_id,
        email=login_email,
        invitation_kind=invitation.kind,
        invitation_token=invitation.token,
        organization_name=organization_name,
        documents=documents,
    )
    st.session_state.signup_confirmation = SignupConfirmation(
        attempt, token_hash, user_id, login_email, contact_email, organization_name, len(code),
    )
    st.query_params["signup_attempt"] = attempt
    try:
        send_company_confirmation(contact_email, organization_name, code)
    except Exception:
        st.session_state.signup_confirmation_error = "We couldn't send the code. Request a new one in a moment"


def _signup_confirmation(invitation: InvitationContext | None) -> SignupConfirmation | None:
    if invitation is None:
        st.session_state.pop("signup_confirmation", None)
        return None
    token_hash = invite_token_hash(invitation.token)
    signup = st.session_state.get("signup_confirmation")
    if isinstance(signup, SignupConfirmation) and signup.invite_hash == token_hash:
        return signup
    st.session_state.pop("signup_confirmation", None)
    raw_attempt = str(st.query_params.get("signup_attempt") or "")
    if not raw_attempt:
        return None
    try:
        attempt = str(UUID(raw_attempt))
    except ValueError:
        return None
    server = _server_client()
    pending = pending_registration_for_invitation(server, attempt, token_hash)
    if pending is None:
        return None
    user_id = str(pending["user_id"])
    user = server.auth.admin.get_user_by_id(user_id).user
    login_email = str(pending["email"])
    metadata = getattr(user, "app_metadata", None) or {}
    contact_email = metadata.get(CONTACT_EMAIL_CLAIM)
    if not contact_email or str(getattr(user, "email", "")).casefold() != login_email.casefold():
        return None
    code_length = metadata.get(SIGNUP_CODE_LENGTH_CLAIM)
    if not isinstance(code_length, int) or not MIN_SIGNUP_CODE_LENGTH <= code_length <= MAX_SIGNUP_CODE_LENGTH:
        code_length = MIN_SIGNUP_CODE_LENGTH
    signup = SignupConfirmation(
        attempt, token_hash, user_id, login_email, contact_email,
        pending.get("represented_organization_name"), code_length,
    )
    st.session_state.signup_confirmation = signup
    return signup


def _submit_signup_code() -> None:
    signup = st.session_state.get("signup_confirmation")
    if not isinstance(signup, SignupConfirmation):
        return
    st.session_state.pop("signup_confirmation_error", None)
    st.session_state.pop("signup_confirmation_notice", None)
    st.session_state.signup_confirmation_feedback_id = secrets.token_urlsafe(8)
    code = str(st.session_state.get("signup_verification_code") or "").strip()
    if len(code) != signup.code_length or not re.fullmatch(r"[0-9]+", code):
        st.session_state.signup_confirmation_error = f"Enter the {signup.code_length}-digit code from your email"
        return
    try:
        response = _auth_client().auth.verify_otp({
            "email": signup.login_email,
            "token": code,
            "type": "email",
        })
        if response.session is None or response.user is None or str(response.user.id) != signup.user_id:
            raise RuntimeError("Verified session did not match the registration")
    except AuthApiError as exc:
        if exc.code in {"otp_expired", "invalid_otp"}:
            st.session_state.signup_confirmation_error = "That code is invalid or expired. Try again or request a new one"
        elif exc.code in {"over_request_rate_limit", "too_many_requests"}:
            st.session_state.signup_confirmation_error = "Too many attempts. Try again in a moment"
        else:
            st.session_state.signup_confirmation_error = "We couldn't verify the code. Try again in a moment"
        return
    except Exception:
        st.session_state.signup_confirmation_error = "We couldn't verify the code. Try again in a moment"
        return
    clear_auth_session()
    _store_auth_session(response.session)
    st.session_state.screen = "account"
    if "signup_attempt" in st.query_params:
        del st.query_params["signup_attempt"]


def _resend_signup_code() -> None:
    signup = st.session_state.get("signup_confirmation")
    if not isinstance(signup, SignupConfirmation):
        return
    st.session_state.pop("signup_confirmation_error", None)
    st.session_state.pop("signup_confirmation_notice", None)
    st.session_state.signup_confirmation_feedback_id = secrets.token_urlsafe(8)
    try:
        server = _server_client()
        if not reserve_company_mail(server, "company_signup", signup.invite_hash):
            st.session_state.signup_confirmation_error = "Wait a minute before requesting another code"
            return
        code = renew_company_signup_code(server, signup.user_id, signup.login_email)
        if len(code) != signup.code_length:
            record_signup_code_format(server, signup.user_id, signup.contact_email, code)
            st.session_state.signup_confirmation = replace(signup, code_length=len(code))
        send_company_confirmation(signup.contact_email, signup.organization_name, code)
    except Exception:
        st.session_state.signup_confirmation_error = "We couldn't send a new code. Try again in a moment"
        return
    st.session_state.signup_verification_code = ""
    st.session_state.signup_confirmation_notice = "We sent a new verification code"


def _render_registration_terms(documents, *, key: str) -> bool:
    preview, full_terms = terms_disclosure_content()
    st.markdown(
        '<div class="auth-terms-disclosure">'
        '<details>'
        '<summary>'
        '<span class="auth-terms-chevron" aria-hidden="true"></span>'
        f'<span class="auth-terms-preview">{html.escape(preview)}</span>'
        '</summary>'
        f'<div class="auth-terms-full">{full_terms}</div>'
        '</details>'
        '</div>',
        unsafe_allow_html=True,
    )
    accepted = st.checkbox(TERMS_CHECKBOX_TEXT, key=key)
    return bool(accepted)


def render_email_verification_pending() -> None:
    install_auth_form_interactions()
    _render_auth_heading("Check your email to verify your account")
    st.markdown(
        '<div class="auth-message-card">'
        f'<div class="auth-verification-support">Didn\'t receive the email? '
        f'<a href="mailto:{SUPPORT_EMAIL}">Contact support</a></div>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_signup_confirmation(signup: SignupConfirmation) -> None:
    _render_auth_heading("Confirm Your Email")
    with st.form("signup_confirmation_code", enter_to_submit=False):
        delivery, resend = st.columns([3, 1], gap="small", vertical_alignment="center")
        with delivery:
            st.caption(f"Enter the code sent to {signup.contact_email}")
        with resend:
            st.form_submit_button("send a new code", on_click=_resend_signup_code)
        st.markdown(f'<span data-signup-code-length="{signup.code_length}" hidden></span>', unsafe_allow_html=True)
        st.text_input(
            "Verification code",
            key="signup_verification_code",
            max_chars=signup.code_length,
            autocomplete="one-time-code",
            label_visibility="collapsed",
        )
        error = st.session_state.get("signup_confirmation_error")
        notice = st.session_state.get("signup_confirmation_notice")
        if error or notice:
            render_auth_form_feedback(
                error or notice,
                kind="error" if error else "notice",
                feedback_id=st.session_state.get("signup_confirmation_feedback_id"),
            )
        st.form_submit_button(
            "Confirm Email", type="primary", use_container_width=True,
            on_click=_submit_signup_code,
        )


def render_email_confirmation_error() -> None:
    install_auth_form_interactions()
    _render_auth_heading("This verification link is invalid or has expired")
    sign_in_url = html.escape(
        public_app_url(
            get_optional_secret("COSTERLY_PUBLIC_URL") or DEFAULT_PUBLIC_APP_URL
        ),
        quote=True,
    )
    st.markdown(
        '<div class="auth-message-card">'
        f'<div class="auth-verification-support">'
        f'<a href="{sign_in_url}" target="_top">Return to sign in</a> · '
        f'<a href="mailto:{SUPPORT_EMAIL}">Contact support</a></div>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_terms_acceptance(access: CompanyAccess) -> None:
    """Block application data until this authenticated user accepts current Terms."""
    install_auth_form_interactions()
    server_client = _server_client()
    documents = current_legal_documents(server_client)
    _render_auth_heading("Updated Terms of Service")
    error = str(st.session_state.get("terms_acceptance_error") or "")
    with st.form("current_terms_acceptance"):
        accepted = _render_registration_terms(documents, key="current_terms_accepted")
        if error:
            render_auth_field_marker("terms")
        render_auth_form_feedback(error or None)
        submit = st.form_submit_button(
            "Continue",
            type="primary",
            use_container_width=True,
        )
    st.button(
        "Sign out",
        key="terms_gate_sign_out",
        use_container_width=True,
        on_click=sign_out,
    )
    install_auth_form_interactions()
    if not submit:
        return
    st.session_state.pop("terms_acceptance_error", None)
    if not accepted:
        st.session_state.terms_acceptance_error = (
            "To continue using Costerly AI, please agree to the updated Terms of Service"
        )
        st.rerun()
    try:
        record_current_terms_acceptance(
            _server_client(),
            user_id=access.user_id,
            company_id=str(access.company_id or ""),
            email=access.email,
        )
    except Exception:
        st.session_state.terms_acceptance_error = (
            "We couldn't record your agreement. Try again in a moment"
        )
        st.rerun()
    st.session_state.pop("current_terms_accepted", None)
    st.rerun()


def authenticate_invited_creator(email: str, password: str, invitation: InvitationContext) -> None:
    """Finish an interrupted signup without offering a second registration path."""
    try:
        sign_in(email, password)
        return
    except AuthApiError as exc:
        if exc.code != "invalid_credentials":
            raise
    try:
        sign_up(email, password, invitation)
    except AuthApiError as exc:
        if exc.code in {"email_exists", "user_already_exists"}:
            raise ExistingLoginPasswordError(
                EXISTING_EMAIL_REGISTRATION_MESSAGE
            ) from exc
        raise


def _submit_company_creation(
    invitation: InvitationContext,
    legal_documents: LegalDocumentSet | None,
) -> None:
    """Process company registration before the click-triggered render begins."""
    email = str(st.session_state.get("signup_email") or "")
    password = str(st.session_state.get("signup_password") or "")
    confirm = str(st.session_state.get("signup_password_confirm") or "")
    company_name = str(st.session_state.get("signup_company_name") or "")
    terms_accepted = (
        bool(st.session_state.get("company_creation_terms_accepted"))
        if legal_documents is not None
        else None
    )
    st.session_state.pop("company_creation_error", None)
    validation_errors = registration_validation_errors(
        email,
        password,
        confirm,
        company_name,
        terms_accepted,
    )
    if validation_errors:
        _set_registration_form_errors("company_creation_error", validation_errors)
        return
    try:
        if legal_documents is not None:
            begin_verified_sign_up(
                email,
                password,
                invitation,
                organization_name=company_name,
                documents=legal_documents,
            )
            return
        authenticate_invited_creator(email, password, invitation)
        access = current_company_access()
        if access is None:
            raise RuntimeError("Sign-in session was not returned.")
        if access.company_id is not None:
            raise ExistingLoginPasswordError(EXISTING_EMAIL_REGISTRATION_MESSAGE)
    except ExistingLoginPasswordError:
        _set_registration_form_errors(
            "company_creation_error",
            {"email": EXISTING_EMAIL_REGISTRATION_MESSAGE},
        )
        return
    except PermissionError as exc:
        _set_registration_form_errors(
            "company_creation_error",
            {"service": str(exc)},
        )
        return
    except ValueError as exc:
        _set_registration_form_errors(
            "company_creation_error",
            {"service": str(exc)},
        )
        return
    except AuthApiError as exc:
        message = (
            EXISTING_EMAIL_REGISTRATION_MESSAGE
            if exc.code in {"email_exists", "user_already_exists"}
            else "We couldn't create your login. Check your email and try again."
        )
        field = (
            "email"
            if exc.code in {"email_exists", "user_already_exists"}
            else "service"
        )
        _set_registration_form_errors("company_creation_error", {field: message})
        return
    except Exception:
        _set_registration_form_errors(
            "company_creation_error",
            {"service": "We couldn't create your login. Try again in a moment."},
        )
        return
    try:
        show_company_creation_started()
        create_company_for_user(access, company_name, invitation.token)
        st.session_state.screen = "account"
        if "invite" in st.query_params:
            del st.query_params["invite"]
    except Exception:
        st.session_state.pending_company_name = company_name.strip()
        st.session_state.company_setup_error = (
            "Your login was created, but company setup did not finish. "
            "Use this link to try again."
        )


def _submit_company_join(
    invitation: InvitationContext,
    legal_documents: LegalDocumentSet | None,
) -> None:
    """Process member registration before the click-triggered render begins."""
    email = str(st.session_state.get("signup_email") or "")
    password = str(st.session_state.get("signup_password") or "")
    confirm = str(st.session_state.get("signup_password_confirm") or "")
    terms_accepted = (
        bool(st.session_state.get("company_join_terms_accepted"))
        if legal_documents is not None
        else None
    )
    st.session_state.pop("company_join_error", None)
    validation_errors = registration_validation_errors(
        email,
        password,
        confirm,
        terms_accepted=terms_accepted,
    )
    if validation_errors:
        _set_registration_form_errors("company_join_error", validation_errors)
        return
    try:
        if legal_documents is not None:
            begin_verified_sign_up(
                email,
                password,
                invitation,
                documents=legal_documents,
            )
            return
        sign_up(email, password, invitation)
        access = current_company_access()
        if access is None:
            raise RuntimeError("Sign-in session was not returned.")
        join_company_for_user(access, invitation.token)
        if "invite" in st.query_params:
            del st.query_params["invite"]
    except ExistingLoginPasswordError:
        _set_registration_form_errors(
            "company_join_error",
            {"email": EXISTING_EMAIL_REGISTRATION_MESSAGE},
        )
    except PermissionError as exc:
        _set_registration_form_errors(
            "company_join_error",
            {"service": str(exc)},
        )
    except AuthApiError as exc:
        message = (
            EXISTING_EMAIL_REGISTRATION_MESSAGE
            if exc.code in {"email_exists", "user_already_exists"}
            else "We couldn't create your login. Check your email and try again."
        )
        field = (
            "email"
            if exc.code in {"email_exists", "user_already_exists"}
            else "service"
        )
        _set_registration_form_errors("company_join_error", {field: message})
    except Exception:
        _set_registration_form_errors(
            "company_join_error",
            {"service": (
                "We couldn't finish joining this company. If your login was "
                "created, sign in using the same link."
            )},
        )


def sign_out() -> None:
    started_at = time.perf_counter()
    network_status = "ok"
    access_token = st.session_state.get("auth_access_token")
    refresh_token = st.session_state.get("auth_refresh_token")
    if access_token and refresh_token:
        try:
            client = _auth_client()
            client.auth.set_session(access_token, refresh_token)
            client.auth.sign_out()
        except Exception:
            network_status = "error"  # Local logout must still complete.
    clear_auth_session()
    st.session_state._browser_auth_pending = {
        "action": "clear",
        "issued_at": str(time.time_ns()),
        "request_id": secrets.token_urlsafe(12),
        "session": None,
    }
    st.session_state._runtime_completed_action = {
        "action": "auth_sign_out",
        "status": network_status,
        "duration_ms": (time.perf_counter() - started_at) * 1000,
    }


def _submit_login() -> None:
    """Authenticate before Streamlit renders the post-submit script run."""
    submitted_at = time.perf_counter()
    email = str(st.session_state.get("login_email") or "")
    password = str(st.session_state.get("login_password") or "")
    st.session_state.auth_feedback_id = secrets.token_urlsafe(8)
    st.session_state.pop("company_login_error", None)
    st.session_state.pop("company_login_email_error", None)
    st.session_state.pop("company_login_invalid_fields", None)
    st.session_state.pop("password_recovery_request_error", None)
    st.session_state.pop("password_recovery_request_complete", None)
    invalid_fields: list[str] = []
    email_error = email_address_validation_error(email)
    if email_error:
        invalid_fields.append("email")
    if not password:
        invalid_fields.append("password")
    if invalid_fields:
        st.session_state.company_login_invalid_fields = invalid_fields
        if email_error:
            st.session_state.company_login_email_error = email_error
        elif "password" in invalid_fields:
            st.session_state.company_login_error = "Check your email and password"
        return
    terms_executor = None
    try:
        sign_in(email, password)
        password_auth_ms = float(
            (st.session_state.get("_runtime_completed_action") or {}).get(
                "duration_ms", 0.0
            )
        )
        access_token = str(st.session_state.get("auth_access_token") or "")
        user_id = ""
        if access_token:
            user_id, _ = _verified_token_identity(access_token)
        terms_future = None
        if legal_consent_enabled() and user_id:
            # The password grant has already been accepted by Supabase. Start
            # the independent Terms read while the established membership gate
            # runs, then retain the result for the following app run. The app
            # still waits for both gates before showing authenticated content.
            terms_executor = ThreadPoolExecutor(max_workers=1)
            terms_future = terms_executor.submit(
                lambda: terms_acceptance_required(get_supabase_client(), user_id)
            )
        access = current_company_access()
        pending_registration = None
        if legal_consent_enabled() and access is not None and access.company_id is None:
            pending_registration = pending_registration_for_user(
                _server_client(),
                access.user_id,
            )
        if access is None or (
            access.company_id is None and pending_registration is None
        ):
            sign_out()
            raise PermissionError("Company access is required")
        terms_check_ms = None
        if terms_future is not None:
            try:
                needs_terms = bool(terms_future.result())
            except Exception:
                # A fresh Sign in must not bypass the one mandatory legal
                # check. Mark the following app run so it stops visibly rather
                # than treating this as an authenticated session resume.
                st.session_state["_post_sign_in_terms_check"] = {
                    "user_id": access.user_id,
                    "error": True,
                }
            else:
                terms_check_ms = (time.perf_counter() - submitted_at) * 1000
                st.session_state["_post_sign_in_terms_check"] = {
                    "user_id": access.user_id,
                    "needs_terms": needs_terms,
                }
        completed_action = st.session_state.get("_runtime_completed_action")
        if isinstance(completed_action, dict):
            completed_action["duration_ms"] = (
                time.perf_counter() - submitted_at
            ) * 1000
            completed_action["phase_durations_ms"] = {
                "password_auth_ms": password_auth_ms,
                "post_auth_gate_ms": max(
                    0.0,
                    (time.perf_counter() - submitted_at) * 1000 - password_auth_ms,
                ),
            }
            if terms_check_ms is not None:
                completed_action["phase_durations_ms"]["terms_gate_ready_ms"] = (
                    terms_check_ms
                )
    except AuthApiError as exc:
        if str(getattr(exc, "code", "")) in {
            "email_not_confirmed",
            "email_not_verified",
        }:
            st.session_state.pending_verification_email = email.strip()
            return
        st.session_state.company_login_invalid_fields = ["email", "password"]
        st.session_state.company_login_error = "Check your email and password"
    except Exception:
        st.session_state.company_login_invalid_fields = ["email", "password"]
        st.session_state.company_login_error = "Check your email and password"
    finally:
        if terms_executor is not None:
            terms_executor.shutdown(wait=False, cancel_futures=True)


def _verified_token_identity(access_token: str) -> tuple[str, str]:
    """Read identity claims only after Supabase has accepted the token."""
    parts = access_token.split(".")
    if len(parts) != 3:
        raise ValueError("Access token is not a JWT.")
    payload = parts[1] + "=" * (-len(parts[1]) % 4)
    claims = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
    user_id = claims.get("sub") if isinstance(claims, dict) else None
    email = claims.get("email") if isinstance(claims, dict) else None
    if not isinstance(user_id, str) or not user_id:
        raise ValueError("Verified access token has no subject.")
    return user_id, email if isinstance(email, str) else ""


def _token_email_claim(access_token: str) -> str:
    """Read the recovery email for display only, never for authorization."""
    try:
        parts = access_token.split(".")
        if len(parts) != 3:
            return ""
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
        if not isinstance(claims, dict):
            return ""
        metadata = claims.get("app_metadata")
        email = metadata.get(CONTACT_EMAIL_CLAIM) if isinstance(metadata, dict) else None
        email = email or claims.get("email")
        return email if isinstance(email, str) else ""
    except (ValueError, TypeError, json.JSONDecodeError):
        return ""


def _company_access_via_rls(access_token: str, *, trace=None) -> CompanyAccess:
    """Validate the JWT and read its own membership in one PostgREST request."""
    if trace is None:
        client = _auth_client()
    else:
        with trace.span("server.auth.rls_client_create"):
            client = _auth_client()
    client.postgrest.auth(access_token)
    if trace is None:
        rows = (
            client.table("company_members")
            .select("user_id,company_id,role")
            .limit(1)
            .execute()
        ).data or []
        user_id, email = _verified_token_identity(access_token)
    else:
        with trace.span("server.auth.rls_membership_lookup"):
            rows = (
                client.table("company_members")
                .select("user_id,company_id,role")
                .limit(1)
                .execute()
            ).data or []
        with trace.span("server.auth.token_claim_parse"):
            user_id, email = _verified_token_identity(access_token)
    membership = rows[0] if rows else {}
    member_user_id = membership.get("user_id")
    if member_user_id is not None and str(member_user_id) != user_id:
        raise PermissionError("Company membership identity does not match the session.")
    return CompanyAccess(
        user_id=user_id,
        email=email,
        company_id=(
            str(membership["company_id"])
            if membership.get("company_id") is not None
            else None
        ),
        role=(
            str(membership["role"])
            if membership.get("role") is not None
            else None
        ),
        access_token=access_token,
    )


def current_company_access(*, trace=None) -> CompanyAccess | None:
    if session_was_removed():
        return None
    access_token = st.session_state.get("auth_access_token")
    refresh_token = st.session_state.get("auth_refresh_token")
    if not access_token or not refresh_token:
        return None

    try:
        expires_at = int(st.session_state.get("auth_expires_at") or 0)
        if expires_at > time.time() + 60:
            if trace is None:
                cached_access = st.session_state.get("_company_access_cache")
            else:
                with trace.span("server.auth.access_cache_lookup"):
                    cached_access = st.session_state.get("_company_access_cache")
            if (
                isinstance(cached_access, CompanyAccess)
                and cached_access.access_token == str(access_token)
            ):
                if trace is not None:
                    trace.event("server.auth.access_cache_hit")
                return cached_access
        if trace is None:
            client = _auth_client()
        else:
            with trace.span("server.auth.fallback_client_create"):
                client = _auth_client()
        if expires_at <= time.time() + 60:
            if trace is None:
                refreshed = client.auth.refresh_session(refresh_token)
            else:
                with trace.span("server.auth.session_refresh"):
                    refreshed = client.auth.refresh_session(refresh_token)
            _store_auth_session(refreshed.session)
            access_token = st.session_state.auth_access_token
        try:
            if trace is None:
                access = _company_access_via_rls(str(access_token))
            else:
                with trace.span("server.auth.rls_access"):
                    access = _company_access_via_rls(str(access_token), trace=trace)
        except (APIError, AttributeError, UnicodeError, ValueError):
            # Compatibility fallback preserves the established auth path if the
            # installed client or production schema cannot use the RLS shortcut.
            pass
        else:
            st.session_state["_company_access_cache"] = access
            return access
        if trace is None:
            response = client.auth.get_user(access_token)
        else:
            with trace.span("server.auth.get_user"):
                response = client.auth.get_user(access_token)
        user = response.user if response else None
        if user is None:
            clear_auth_session()
            return None
    except AuthApiError as exc:
        if trace is not None:
            code = str(getattr(exc, "code", "") or "")
            trace.event("server.auth.session_rejected", status="error", metadata={
                "auth_error_code": code if re.fullmatch(r"[a-z0-9_]{1,80}", code) else "unknown",
                "http_status": getattr(exc, "status", None),
            })
        if (
            st.session_state.get("_browser_auth_sync_outcome") == "fast_resume_restored"
            and not st.session_state.get("_browser_auth_cookie_retry")
        ):
            # A cookie is shared across tabs; this tab can hold a newer session.
            # Retry the existing browser bootstrap once before clearing it.
            # Keep workflow state and validate the recovered tokens normally.
            for key in (
                "auth_access_token", "auth_refresh_token", "auth_expires_at",
                "_company_access_cache", "_browser_auth_initialized",
                "_browser_auth_read_request", "_browser_auth_pending",
                "_browser_auth_latest_write",
            ):
                st.session_state.pop(key, None)
            st.session_state._browser_auth_cookie_retry = True
            st.session_state._fast_resume_outcome = "rejected_cookie"
            st.session_state._browser_auth_sync_outcome = "retrying_tab_session"
            if trace is not None:
                trace.event("server.auth.cookie_browser_retry", status="unknown")
            st.rerun()
            return None
        clear_auth_session()
        st.session_state._browser_auth_pending = {
            "action": "clear",
            "issued_at": str(time.time_ns()),
            "request_id": secrets.token_urlsafe(12),
            "session": None,
        }
        return None

    if trace is None:
        members = (
            _server_client().table("company_members")
            .select("company_id,role")
            .eq("user_id", str(user.id))
            .limit(1)
            .execute()
        )
    else:
        with trace.span("server.auth.membership_fallback_lookup"):
            members = (
                _server_client().table("company_members")
                .select("company_id,role")
                .eq("user_id", str(user.id))
                .limit(1)
                .execute()
            )
    company_id = str(members.data[0]["company_id"]) if members.data else None
    role = str(members.data[0]["role"]) if members.data else None
    return CompanyAccess(
        user_id=str(user.id),
        email=str(user.email or ""),
        company_id=company_id,
        role=role,
        access_token=str(access_token),
    )


def invitation_from_url() -> InvitationContext | None:
    token = str(st.query_params.get("invite") or "")
    if not valid_invite_token(token):
        return None
    token_hash = invite_token_hash(token)
    creation = (
        _server_client().table("company_creation_invites")
        .select("used_at")
        .eq("token_hash", token_hash)
        .limit(1)
        .execute()
    ).data or []
    if creation and creation[0].get("used_at") is None:
        return InvitationContext("create", token)
    member_invites = (
        _server_client().table("company_member_invites")
        .select("expires_at,used_at")
        .eq("token_hash", token_hash)
        .limit(1)
        .execute()
    ).data or []
    if not member_invites or member_invites[0].get("used_at") is not None:
        return None
    expires_at = str(member_invites[0].get("expires_at") or "")
    try:
        expires = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    if expires <= datetime.now(timezone.utc):
        return None
    return InvitationContext("join", token)


def create_company_for_user(
    access: CompanyAccess, display_name: str, invite_token: str
) -> str:
    require_public_invitation_request()
    name = display_name.strip()
    if not name:
        raise ValueError("Company name is required.")
    if access.company_id is not None:
        raise ValueError("This user already belongs to a company.")
    # Revalidate the user and membership before privileged writes.
    fresh = current_company_access()
    if fresh is None or fresh.user_id != access.user_id or fresh.company_id:
        raise PermissionError("Company access changed. Please sign in again.")
    # The existing companies table accepts exactly three numeric characters.
    # RPC creation is transactional; a duplicate company ID leaves the invite
    # unused, so a concurrent signup can safely retry with another ID.
    attempted_ids: set[str] = set()
    for _ in range(12):
        company_id = f"{secrets.randbelow(999) + 1:03d}"
        if company_id in attempted_ids:
            continue
        attempted_ids.add(company_id)
        try:
            result = _server_client().rpc("create_company_from_invite", {
                "p_token_hash": invite_token_hash(invite_token),
                "p_user_id": fresh.user_id,
                "p_company_id": company_id,
                "p_display_name": name,
            }).execute()
            return str(result.data)
        except APIError as exc:
            if exc.code != "23505":
                raise
    raise RuntimeError("No available company ID was allocated. Contact support.")


def join_company_for_user(access: CompanyAccess, invite_token: str) -> str:
    require_public_invitation_request()
    if access.company_id is not None:
        raise PermissionError("This user already belongs to a company.")
    fresh = current_company_access()
    if fresh is None or fresh.user_id != access.user_id or fresh.company_id is not None:
        raise PermissionError("Company access changed. Please sign in again.")
    if not valid_invite_token(invite_token):
        raise ValueError("Invalid company link.")
    result = _server_client().rpc("join_company_by_one_time_invite", {
        "p_token_hash": invite_token_hash(invite_token),
        "p_user_id": fresh.user_id,
    }).execute()
    return str(result.data)


def create_company_join_url(access: CompanyAccess) -> str:
    """Create one bearer invitation that expires in 24 hours."""
    if access.company_id is None or access.role != "owner":
        raise PermissionError("Only the company owner can create an invitation.")
    fresh = current_company_access()
    if fresh is None or fresh.user_id != access.user_id or fresh.company_id != access.company_id or fresh.role != "owner":
        raise PermissionError("Company access changed. Please sign in again.")
    token = new_invite_token()
    now = datetime.now(timezone.utc)
    _server_client().table("company_member_invites").insert({
        "token_hash": invite_token_hash(token),
        "company_id": fresh.company_id,
        "created_by": fresh.user_id,
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=24)).isoformat(),
    }).execute()
    base_url = public_app_url(
        get_optional_secret("COSTERLY_PUBLIC_URL") or DEFAULT_PUBLIC_APP_URL
    )
    return invite_url(base_url, token, "join")


def remove_company_member(access: CompanyAccess, member_user_id: str) -> None:
    if access.company_id is None or access.role != "owner":
        raise PermissionError("Only the company owner can remove access.")
    fresh = current_company_access()
    if (
        fresh is None
        or fresh.user_id != access.user_id
        or fresh.company_id != access.company_id
        or fresh.role != "owner"
    ):
        raise PermissionError("Company access changed. Please sign in again.")
    target = str(member_user_id or "").strip()
    if not target:
        raise ValueError("Company member is required.")
    if target == fresh.user_id:
        raise PermissionError("The company owner cannot be removed.")
    _server_client().rpc("remove_company_member_access", {
        "p_company_id": fresh.company_id,
        "p_owner_id": fresh.user_id,
        "p_member_id": target,
    }).execute()
    kick_out_member_sessions(user_id=target, company_id=fresh.company_id)


def render_login_or_signup(invitation: InvitationContext | None) -> None:
    install_auth_form_interactions()
    if st.session_state.get("signup_confirmation") or st.query_params.get("signup_attempt"):
        try:
            signup = _signup_confirmation(invitation)
        except Exception:
            _render_auth_heading("Confirm your email")
            st.error("We couldn't load your registration. Reload the page and try again")
            return
        if signup is not None:
            render_signup_confirmation(signup)
            return
    if st.session_state.get("pending_verification_email"):
        render_email_verification_pending()
        return
    if st.session_state.get("auth_confirmation_error"):
        render_email_confirmation_error()
        return
    if invitation is not None and invitation.kind == "create":
        _render_auth_heading("Create Your Company Account")
        legal_documents = None
        if legal_consent_enabled():
            try:
                legal_documents = current_legal_documents(_server_client())
            except Exception:
                st.error("Registration is temporarily unavailable. Try again later")
                st.stop()
        raw_creation_error = st.session_state.get("company_creation_error") or {}
        creation_errors = (
            {raw_creation_error[0]: raw_creation_error[1]}
            if isinstance(raw_creation_error, tuple)
            else raw_creation_error
        )
        creation_error_revision = int(
            st.session_state.get("company_creation_error_revision") or 0
        )
        with st.form("company_creation_registration"):
            st.text_input("Your company name", key="signup_company_name", placeholder="Company name")
            if "company" in creation_errors:
                render_auth_field_marker("company")
            render_auth_email_input(
                key="signup_email",
                invalid="email" in creation_errors,
            )
            st.text_input("Password", type="password", key="signup_password")
            st.text_input("Confirm Password", type="password", key="signup_password_confirm")
            if "password" in creation_errors:
                render_auth_field_marker("password")
            if "confirm" in creation_errors:
                render_auth_field_marker("confirm")
            st.caption("Use at least 8 characters with an uppercase letter, a lowercase letter and a number")
            if legal_documents is not None:
                _render_registration_terms(
                    legal_documents,
                    key="company_creation_terms_accepted",
                )
                if "terms" in creation_errors:
                    render_auth_field_marker("terms")
            render_auth_form_feedback(
                _first_auth_form_error(
                    creation_errors,
                    ("company", "email", "password", "confirm", "terms", "service"),
                ),
                feedback_id=f"company-form-{creation_error_revision}",
            )
            st.form_submit_button(
                "Create Company Account",
                type="primary",
                use_container_width=True,
                on_click=_submit_company_creation,
                args=(invitation, legal_documents),
            )
        install_auth_form_interactions()
        return

    if invitation is not None and invitation.kind == "join":
        _render_auth_heading("Join your company")
        legal_documents = None
        if legal_consent_enabled():
            try:
                legal_documents = current_legal_documents(_server_client())
            except Exception:
                st.error("Registration is temporarily unavailable. Try again later")
                st.stop()
        raw_join_error = st.session_state.get("company_join_error") or {}
        join_errors = (
            {raw_join_error[0]: raw_join_error[1]}
            if isinstance(raw_join_error, tuple)
            else raw_join_error
        )
        join_error_revision = int(
            st.session_state.get("company_join_error_revision") or 0
        )
        with st.form("company_join_registration"):
            render_auth_email_input(
                key="signup_email",
                invalid="email" in join_errors,
            )
            st.text_input("Password", type="password", key="signup_password")
            st.text_input("Confirm password", type="password", key="signup_password_confirm")
            if "password" in join_errors:
                render_auth_field_marker("password")
            if "confirm" in join_errors:
                render_auth_field_marker("confirm")
            st.caption("At least 8 characters, one uppercase letter, one lowercase letter and one number")
            if legal_documents is not None:
                _render_registration_terms(
                    legal_documents,
                    key="company_join_terms_accepted",
                )
                if "terms" in join_errors:
                    render_auth_field_marker("terms")
            render_auth_form_feedback(
                _first_auth_form_error(
                    join_errors,
                    ("email", "password", "confirm", "terms", "service"),
                ),
                feedback_id=f"join-form-{join_error_revision}",
            )
            st.form_submit_button(
                "Create account",
                type="primary",
                use_container_width=True,
                on_click=_submit_company_join,
                args=(invitation, legal_documents),
            )
        install_auth_form_interactions()
        return

    _render_auth_heading("Sign in")
    login_error = st.session_state.get("company_login_error")
    login_email_error = st.session_state.get("company_login_email_error")
    login_invalid_fields = set(
        st.session_state.get("company_login_invalid_fields") or []
    )
    recovery_request_error = st.session_state.get("password_recovery_request_error")
    recovery_request_complete = st.session_state.get(
        "password_recovery_request_complete", False
    )
    recovery_complete = st.session_state.pop("password_recovery_complete", False)
    if st.session_state.pop("clear_recovery_browser_route", False):
        clear_recovery_browser_route()
    # The form contains two submit actions. Disable Streamlit's native Enter
    # submitter selection so it can never choose password recovery by position.
    # The guarded client handler explicitly routes Enter in Password to Sign in.
    with st.form("company_login", enter_to_submit=False):
        auth_feedback_id = str(
            st.session_state.get("auth_feedback_id") or "auth-feedback"
        )
        render_auth_email_input(
            key="login_email",
            invalid=(
                "email" in login_invalid_fields
                or bool(recovery_request_error)
                or bool(login_email_error)
            ),
        )
        password_label, recovery_action = st.columns(
            [0.7, 0.3],
            gap=None,
            vertical_alignment="center",
        )
        with password_label:
            st.markdown(
                '<span class="auth-password-row-marker">Password</span>',
                unsafe_allow_html=True,
            )
        with recovery_action:
            if not recovery_request_complete:
                st.form_submit_button(
                    "forgot password?",
                    on_click=_submit_password_recovery_request,
                )
        st.text_input(
            "Password",
            type="password",
            key="login_password",
            label_visibility="collapsed",
        )
        if "password" in login_invalid_fields:
            render_auth_field_marker("password")
        feedback_message = str(recovery_request_error or login_email_error or "")
        feedback_kind = "error" if feedback_message else ""
        if not feedback_message and login_error:
            feedback_message = "Check your email and password"
            feedback_kind = "error"
        elif not feedback_message and recovery_request_complete:
            feedback_message = (
                "If an account exists for this email, we sent a password reset link"
            )
            feedback_kind = "notice"
        elif not feedback_message and recovery_complete:
            feedback_message = (
                "Your password has been updated. Sign in with your new password"
            )
            feedback_kind = "success"
        render_auth_form_feedback(
            feedback_message or None,
            kind=feedback_kind or "error",
            feedback_id=auth_feedback_id,
        )
        if recovery_request_complete:
            st.markdown(
                '<span class="auth-recovery-sent" role="status"></span>',
                unsafe_allow_html=True,
            )
        st.form_submit_button(
            "Sign in",
            type="primary",
            use_container_width=True,
            on_click=_submit_login,
        )
    install_auth_form_interactions()


def render_password_reset() -> None:
    """Render the authenticated password update step for a recovery link."""
    install_auth_form_interactions()
    _render_auth_heading("Reset password")
    if st.session_state.get("auth_recovery_error"):
        st.error("This password recovery link is invalid or has expired")
        st.button(
            "Return to sign in",
            key="invalid_recovery_return",
            use_container_width=True,
            on_click=_abandon_password_recovery,
        )
        return

    raw_error = st.session_state.get("password_reset_error") or {}
    errors = raw_error if isinstance(raw_error, dict) else {"service": str(raw_error)}
    with st.form("password_recovery_update"):
        render_auth_email_input(
            value=str(st.session_state.get("auth_recovery_email") or ""),
            key="recovery_email",
            disabled=True,
            placeholder=None,
        )
        password = st.text_input(
            "New password",
            type="password",
            key="recovery_password",
        )
        confirm = st.text_input(
            "Confirm password",
            type="password",
            key="recovery_password_confirm",
        )
        if "password" in errors:
            render_auth_field_marker("password")
        if "confirm" in errors:
            render_auth_field_marker("confirm")
        if not ({"password", "confirm"} & errors.keys()):
            st.caption(
                "At least 8 characters, one uppercase letter, one lowercase letter and one number"
            )
        render_auth_form_feedback(
            _first_auth_form_error(errors, ("password", "confirm", "service"))
        )
        submit = st.form_submit_button(
            "Reset password",
            type="primary",
            use_container_width=True,
        )
    install_auth_form_interactions()
    if submit:
        st.session_state.pop("password_reset_error", None)
        validation_errors = password_validation_errors(password, confirm)
        if validation_errors:
            st.session_state.password_reset_error = validation_errors
            st.rerun()
        try:
            update_recovered_password(password, confirm)
        except PermissionError as exc:
            st.session_state.password_reset_error = {"service": str(exc)}
            st.rerun()
        except AuthError as exc:
            st.session_state.password_reset_error = {
                "service": _password_update_error_message(exc)
            }
            st.rerun()
        except Exception:
            st.session_state.password_reset_error = {
                "service": "We couldn't update your password. Request a new recovery link and try again"
            }
            st.rerun()
        _finish_password_recovery()
        st.rerun()


def render_company_setup(
    access: CompanyAccess, invitation: InvitationContext | None
) -> None:
    install_auth_form_interactions()
    if invitation is None:
        _render_auth_heading("Invitation required")
        st.markdown(
            '<div class="auth-message-card">'
            'A valid invitation link is required to join or create a company'
            '</div>',
            unsafe_allow_html=True,
        )
    elif invitation.kind == "create":
        _render_auth_heading("Finish creating your company")
        with st.form("create_company"):
            st.caption("Pricing and contact details can be added later")
            setup_error = str(st.session_state.pop("company_setup_error", "") or "")
            if setup_error:
                st.error(setup_error)
            name = st.text_input(
                "Company name",
                value=st.session_state.get("pending_company_name", ""),
            )
            submit = st.form_submit_button("Continue", use_container_width=True)
        if submit:
            try:
                create_company_for_user(access, name, invitation.token)
                st.session_state.screen = "account"
                if "invite" in st.query_params:
                    del st.query_params["invite"]
                st.rerun()
            except PermissionError as exc:
                st.session_state.company_setup_error = str(exc)
                st.rerun()
            except Exception:
                st.session_state.company_setup_error = (
                    "Company setup did not finish. Try again, or contact support if it keeps failing"
                )
                st.rerun()
    else:
        _render_auth_heading("Join your company")
        with st.form("join_company"):
            st.caption("Your company is set by this link. No company selection is needed")
            join_error = str(st.session_state.pop("company_join_setup_error", "") or "")
            if join_error:
                st.error(join_error)
            join = st.form_submit_button(
                "Join company",
                type="primary",
                use_container_width=True,
            )
        if join:
            try:
                join_company_for_user(access, invitation.token)
                if "invite" in st.query_params:
                    del st.query_params["invite"]
                st.rerun()
            except PermissionError as exc:
                st.session_state.company_join_setup_error = str(exc)
                st.rerun()
            except Exception:
                st.session_state.company_join_setup_error = (
                    "This company link is no longer valid"
                )
                st.rerun()
    st.button(
        "Sign out",
        key="setup_sign_out",
        use_container_width=True,
        on_click=sign_out,
    )


def _open_company_account() -> None:
    """Set navigation state before Streamlit starts the Profile render."""
    from state.session import set_screen

    set_screen("account")


def _open_platform_admin() -> None:
    """Set navigation before Streamlit renders the Admin dashboard."""
    from state.session import set_screen

    set_screen("admin")


def _open_new_estimate() -> None:
    """Start a clean upload cycle, including when the next file is identical."""
    from state.session import reset_new_estimate_session, set_screen

    callback_started_at = time.perf_counter()
    reset_new_estimate_session(clear_upload_widget=True)
    reset_completed_at = time.perf_counter()
    # app.py restores File Review, Objects, and Object Detail from route
    # parameters during the following rerun. Clear that old workflow route
    # before changing the screen, otherwise it wins over this new upload.
    st.query_params.clear()
    set_screen("upload")
    # This receipt proves that the native Streamlit callback reached the core
    # session. It is deliberately diagnostic only: a missing receipt must not
    # cause the public wrapper to replace the still-live core iframe.
    callback_completed_at = time.perf_counter()
    st.session_state._new_estimate_callback_timing = {
        "callback_completed_epoch_ms": round(time.time() * 1000, 3),
        "reset_session_ms": round((reset_completed_at - callback_started_at) * 1000, 3),
        "callback_total_ms": round((callback_completed_at - callback_started_at) * 1000, 3),
    }


def _open_projects() -> None:
    """Open the company Projects workspace."""
    from state.session import set_screen

    set_screen("projects")


def _open_last_estimate(latest_route: dict[str, str] | None, *, company_id: str | None = None) -> None:
    """Restore the newest durable estimate at its File Review entry point."""
    from state.session import set_screen

    if latest_route is None:
        st.session_state.header_last_estimate_error = "No previous estimate is available."
        return
    st.session_state.current_run_id = latest_route["run_id"]
    st.session_state.pop("file_review_empty_estimate", None)
    estimate_id = str(latest_route.get("estimate_id") or "").strip()
    st.session_state.current_estimate_id = estimate_id or None
    st.session_state.current_estimate_run_id = latest_route["run_id"] if estimate_id else None
    st.session_state.current_object_id = None
    # Reuse the existing one-shot, tenant/run-scoped navigation receipt.
    # Only this click opts into overlapping independent restore reads.
    if company_id:
        st.session_state.file_review_navigation_ready = {
            "company_id": company_id, "run_id": latest_route["run_id"],
            "last_estimate": True,
        }
    # File Review is the one consistent entry point. Its Continue action starts
    # unfinished work or reopens an already durable Objects estimate.
    set_screen("file_review")


def render_account_control(
    access: CompanyAccess,
    *,
    platform_access=None,
    latest_route: dict[str, str] | None = None,
) -> None:
    active_screen = str(st.query_params.get("screen") or st.session_state.get("screen") or "upload")
    workflow_screens = {"file_review", "objects", "object_detail"}
    # Start the one process-wide OCR connection warm-up while the user is
    # still reviewing the current result. It is intentionally asynchronous:
    # entering Upload never waits for a network request, while a subsequent
    # file selection can reuse the ready client.
    if active_screen not in {"upload", "processing"}:
        from agents.ocr_adapter import warm_mistral_http_client_async

        warm_mistral_http_client_async()
    render_account_header_controls(
        on_profile=_open_company_account,
        on_sign_out=sign_out,
        on_admin=_open_platform_admin,
        on_new_estimate=_open_new_estimate,
        show_recalculate=bool(active_screen == "objects" and platform_access is not None
                              and st.session_state.get("current_estimate_id")
                              and not str(st.session_state.get("current_run_id")).startswith("run_combined_")),
        on_last_estimate=lambda: _open_last_estimate(latest_route, company_id=str(access.company_id)),
        on_projects=_open_projects,
        show_admin=platform_access is not None,
        show_projects=active_screen != "projects",
        show_new_estimate=active_screen not in {"upload", "processing"},
        show_last_estimate=latest_route is not None and active_screen not in workflow_screens,
        show_profile=active_screen != "account",
    )
    last_estimate_error = st.session_state.pop("header_last_estimate_error", None)
    if last_estimate_error:
        st.warning(last_estimate_error)


def render_company_account(
    access: CompanyAccess,
    *,
    platform_access=None,
    trace=None,
    render_header_controls=None,
    render_ready=None,
) -> None:
    profile_kwargs = {"platform_access": platform_access}
    if render_header_controls is not None:
        profile_kwargs["render_header_controls"] = render_header_controls
    if render_ready is not None:
        profile_kwargs["render_ready"] = render_ready

    if trace is None:
        from screens.company_profile import render_company_profile

        render_company_profile(access, **profile_kwargs)
        return

    with trace.span("server.company_profile_import"):
        from screens.company_profile import render_company_profile

    with trace.span("server.company_profile_render"):
        render_company_profile(access, trace=trace, **profile_kwargs)
