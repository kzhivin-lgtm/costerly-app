"""One presentation rule for the canonical saved object name.

Keep source spelling, acronyms and stable identity; do not write on display.
"""
import re


def object_display_name(value):
    text = str(value or "")
    # Capitalize the category only. Preserve a leading printed product code.
    code = re.match(r"^[^\W\d_]{1,4}(?:[-–./]|[ ]?)\d+[\w./–-]*(?=\s|$)", text)
    start = code.end() if code else 0
    return text[:start] + re.sub(
        r"[^\W\d_][^\s-]*", lambda m: m[0] if m[0].isupper() else m[0][:1].upper()+m[0][1:], text[start:]
    )
