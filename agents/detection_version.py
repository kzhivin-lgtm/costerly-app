"""One Detection input and island contract, independent of downstream settings."""
import os

VERSION = "16.5"
DETECTION_13 = True
# Membership and Calculation still have their own deployed compatibility settings.
STAGED_MEMBERSHIP = os.environ.get("COSTERLY_DETECTION_VERSION") == VERSION
JOINT_MEMBERSHIP = STAGED_MEMBERSHIP or os.environ.get("COSTERLY_DETECTION_VERSION") == "16.0"
DETECTION_1121 = JOINT_MEMBERSHIP
DETECTION_1120 = DETECTION_1117 = DETECTION_1121


def membership_variant(override=None):
    """Select the input only. The output and all comparison keys stay identical."""
    variant = os.environ.get("COSTERLY_MEMBERSHIP_VARIANT", "A") if override is None else override
    if variant not in ("A", "C"):
        raise ValueError("COSTERLY_MEMBERSHIP_VARIANT must be A or C")
    return variant
