"""One Detection input and island contract, independent of downstream settings."""
import os

VERSION = "13.4.1"
DETECTION_13 = True
# Membership and Calculation still have their own deployed compatibility settings.
DETECTION_1121 = os.environ.get("COSTERLY_DETECTION_VERSION") == VERSION
DETECTION_1120 = DETECTION_1117 = DETECTION_1121
