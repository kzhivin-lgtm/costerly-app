from __future__ import annotations

from base64 import b64encode
from email.utils import formataddr, parseaddr
from hashlib import sha256
from html import escape
from pathlib import Path
import re
import secrets
from string import Template

import httpx
from supabase_auth.errors import AuthApiError

from config import get_optional_secret


SCOPED_AUTH_DOMAIN = "accounts.costerly.ai"
CONTACT_EMAIL_CLAIM = "costerly_contact_email"
SIGNUP_CODE_LENGTH_CLAIM = "costerly_signup_code_length"
MIN_SIGNUP_CODE_LENGTH = 6
MAX_SIGNUP_CODE_LENGTH = 10
DEFAULT_COMPANY_MAIL_FROM = "Costerly AI <no-reply@auth.costerly.ai>"
_EMAIL_ASSETS = Path(__file__).resolve().parents[1] / "assets" / "email"


def company_mail_configured() -> bool:
    return bool(_resend_key())


def _resend_key() -> str | None:
    return get_optional_secret("RESEND_API_KEY") or get_optional_secret("RESEND")


def company_accounts_for_email(client, email: str) -> list[dict]:
    return client.rpc("company_auth_accounts_for_email", {"p_email": email}).execute().data or []


def reserve_company_mail(client, kind: str, scope_hash: str) -> bool:
    return bool(client.rpc("reserve_company_auth_mail", {
        "p_kind": kind,
        "p_scope_hash": scope_hash,
    }).execute().data)


def _signup_verification_code(signup) -> str:
    code = signup.properties.email_otp
    if not isinstance(code, str) or not (
        MIN_SIGNUP_CODE_LENGTH <= len(code) <= MAX_SIGNUP_CODE_LENGTH
        and re.fullmatch(r"[0-9]+", code)
    ):
        raise RuntimeError("Supabase returned an unsupported signup code format")
    return code


def record_signup_code_format(client, user_id: str, contact_email: str, code: str) -> None:
    client.auth.admin.update_user_by_id(user_id, {
        "app_metadata": {
            CONTACT_EMAIL_CLAIM: contact_email.strip().lower(),
            SIGNUP_CODE_LENGTH_CLAIM: len(code),
        },
    })


def provision_company_credentials(client, email: str, password: str) -> tuple[str, str, str]:
    contact_email = email.strip().lower()
    if not company_accounts_for_email(client, contact_email):
        try:
            created = client.auth.admin.create_user({
                "email": contact_email,
                "password": password,
                "email_confirm": False,
                "app_metadata": {CONTACT_EMAIL_CLAIM: contact_email},
            })
        except AuthApiError as exc:
            if exc.code not in {"email_exists", "user_already_exists"}:
                raise
        else:
            user_id = str(created.user.id)
            code = renew_company_signup_code(client, user_id, contact_email)
            record_signup_code_format(client, user_id, contact_email, code)
            return user_id, contact_email, code

    login_email = f"{secrets.token_hex(24)}@{SCOPED_AUTH_DOMAIN}"
    signup = client.auth.admin.generate_link({
        "type": "signup",
        "email": login_email,
        "password": password,
    })
    code = _signup_verification_code(signup)
    user_id = str(signup.user.id)
    record_signup_code_format(client, user_id, contact_email, code)
    client.table("company_scoped_accounts").insert({
        "user_id": user_id,
        "contact_email": contact_email,
    }, returning="minimal").execute()
    return user_id, login_email, code


def renew_company_signup_code(client, user_id: str, login_email: str) -> str:
    signup = client.auth.admin.generate_link({"type": "signup", "email": login_email})
    if str(signup.user.id) != user_id:
        raise RuntimeError("Signup did not match the pending account")
    return _signup_verification_code(signup)


def _send_company_messages(messages: list[dict], *, sender_name: str | None = None) -> None:
    api_key = _resend_key()
    sender = get_optional_secret("COMPANY_AUTH_MAIL_FROM", DEFAULT_COMPANY_MAIL_FROM)
    if not api_key or not sender:
        raise RuntimeError("Company email delivery is unavailable")
    if sender_name:
        sender = formataddr((sender_name, parseaddr(sender)[1]))
    with httpx.Client(timeout=10.0) as mail:
        for offset in range(0, len(messages), 100):
            batch = [{"from": sender, **message} for message in messages[offset:offset + 100]]
            endpoint = "https://api.resend.com/emails/batch"
            payload = batch
            if len(batch) == 1 and batch[0].get("attachments"):
                endpoint = "https://api.resend.com/emails"
                payload = batch[0]
            response = mail.post(
                endpoint,
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
            if not response.is_success:
                raise RuntimeError("Company email delivery failed")


def send_company_confirmation(email: str, organization_name: str | None, code: str) -> None:
    company = (organization_name or "").strip()
    action = f"for {company}" if company else "to join your company"
    html_action = f"for <strong>{escape(company)}</strong>" if company else action
    template = Template((_EMAIL_ASSETS / "company-signup-code.html").read_text(encoding="utf-8"))
    logo = b64encode((_EMAIL_ASSETS / "costerly-mark.png").read_bytes()).decode("ascii")
    _send_company_messages([{
        "to": [email.strip()],
        "subject": "your verification code",
        "text": (
            "Confirm your email\n\nhey there,\n"
            f"here is your verification code {action} on costerly.ai\n\n{code}"
        ),
        "html": template.substitute(action=html_action, code=escape(code)),
        "attachments": [{
            "filename": "costerly-mark.png",
            "content_type": "image/png",
            "content_id": "costerly-mark",
            "content": logo,
        }],
    }], sender_name="costerly.ai")


def send_company_recovery(client, email: str, accounts: list[dict], redirect_to: str) -> None:
    contact_email = email.strip().lower()
    scope_hash = sha256(contact_email.encode()).hexdigest()
    if not reserve_company_mail(client, "company_recovery", scope_hash):
        return
    messages = []
    for account in accounts:
        link = client.auth.admin.generate_link({
            "type": "recovery",
            "email": account["login_email"],
            "options": {"redirect_to": redirect_to},
        })
        company_name = " ".join(account["company_name"].split())
        messages.append({
            "to": [contact_email],
            "subject": f"Reset your Costerly AI password for {company_name}",
            "text": (
                f"Company: {company_name}\n\n"
                f"Reset the password for this company: {link.properties.action_link}\n\n"
                "You can ignore this email if you did not request a password reset."
            ),
        })
    _send_company_messages(messages)
