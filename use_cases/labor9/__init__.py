"""Staging-only evidence preview and Labor 9.4.2 document calculation. Keep imports lazy on File Review."""
import hashlib
import os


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
