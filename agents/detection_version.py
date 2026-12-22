"""Select once before starting Streamlit, never per user or per thread."""
import os

# 11.18 updates units. 11.19 also bounds same-sheet comparisons after grammar rejection.
VERSION = os.environ.get("COSTERLY_DETECTION_VERSION")
DETECTION_1120 = VERSION == "11.20"
DETECTION_1117 = VERSION in ("11.17", "11.18", "11.19", "11.20")
