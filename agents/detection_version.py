"""Select once before starting Streamlit, never per user or per thread."""
import os

DETECTION_1117 = os.environ.get("COSTERLY_DETECTION_VERSION") == "11.17"
