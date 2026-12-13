"""One presentation rule for the canonical saved object name.

Keep source spelling, acronyms and stable identity; do not write on display.
"""
import re


def object_display_name(value):
    return re.sub(r"[^\W\d_][^\s-]*", lambda m: m[0] if m[0].isupper() else m[0][:1].upper()+m[0][1:], str(value or ''))
