"""Select once before starting Streamlit, never per user or per thread."""
import os

# 11.18 keeps the 11.17 Discovery and Membership paths and updates unit handling.
DETECTION_1117 = os.environ.get("COSTERLY_DETECTION_VERSION") in ("11.17", "11.18")
