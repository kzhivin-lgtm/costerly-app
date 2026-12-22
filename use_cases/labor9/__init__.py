"""Staging-only evidence preview and document calculation versions. Keep imports lazy on File Review."""
import hashlib
import os


# Existing estimates keep their original version on reopen. These families
# describe the persisted material-plan checks introduced with each version.
from use_cases.estimation_inventory_versions import INVENTORY_VERSIONS, CURRENT as PILOT_VERSION
RECHECK_VERSIONS = ("labor9.4", "labor9.4.1", "labor9.4.2", "labor9.5", "labor9.5.1", "labor9.5.2", "labor10", "labor10.1", "labor10.2", "labor10.2.1", "labor10.2.3", "labor10.3", "labor11", "labor11.1", *INVENTORY_VERSIONS)
REVIEW_VERSIONS = ("labor9.3", *RECHECK_VERSIONS)
DOCUMENT_VERSIONS = ("labor9.2", *REVIEW_VERSIONS)


# Temporary staging pilot only. Remove this binding when the owner ends the
# experiment. Pin the verified company/user pair, never a reusable contact email.
_PILOT_OWNER = "19cd2ba69778d6e9fd1800c8504636ccf5185abd51df7d7b1e69d51dc33956d2"


def pilot_owner(user, company):
    if not user or not company or not preview_enabled():
        return False
    return hashlib.sha256(f"labor91:{company}:{user}".encode()).hexdigest() == _PILOT_OWNER


def preview_enabled():
    return (os.getenv("RAILWAY_ENVIRONMENT_NAME") == "qa"
            and os.getenv("RAILWAY_SERVICE_NAME") == "costerly-qa"
            and os.getenv("RAILWAY_GIT_BRANCH") == "staging"
            and os.getenv("COSTERLY_PUBLIC_URL", "").rstrip("/") == "https://staging.costerly.ai")


def authorize(client, scope):
    from db.company_access import assert_company_owner, assert_run_owned
    from use_cases.platform_admin import require_platform_access

    if not preview_enabled() or not all(scope.get(k) for k in ("user", "company", "run", "item")):
        raise PermissionError("Preview unavailable")
    if pilot_owner(scope["user"], scope["company"]):
        assert_company_owner(client, scope["user"], scope["company"])
    else:
        access = require_platform_access(client, scope["user"])
        if access.role != "platform_admin" or access.user_id != scope["user"]:
            raise PermissionError("Preview unavailable")
    assert_run_owned(client, scope["run"], scope["company"])
