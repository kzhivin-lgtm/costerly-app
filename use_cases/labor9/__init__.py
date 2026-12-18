"""Staging-only Labor 9.1 experiment. Keep imports lazy on File Review."""
import os


def preview_enabled():
    return (os.getenv("RAILWAY_ENVIRONMENT_NAME") == "qa"
            and os.getenv("RAILWAY_SERVICE_NAME") == "costerly-qa"
            and os.getenv("RAILWAY_GIT_BRANCH") == "staging"
            and os.getenv("COSTERLY_PUBLIC_URL", "").rstrip("/") == "https://staging.costerly.ai")
