"""One Detection input and island contract, independent of downstream settings."""
import os

VERSION = "15.3"
DETECTION_13 = True
# Membership and Calculation still have their own deployed compatibility settings.
JOINT_MEMBERSHIP = os.environ.get("COSTERLY_DETECTION_VERSION") == VERSION
DETECTION_1121 = JOINT_MEMBERSHIP
DETECTION_1120 = DETECTION_1117 = DETECTION_1121
