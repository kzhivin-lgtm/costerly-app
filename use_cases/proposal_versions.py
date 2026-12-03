"""Presentation numbering, independent of immutable version row identity."""
from __future__ import annotations
import re


def version_number_text(value):
    text = str(value or "1")
    if not re.fullmatch(r"[1-9][0-9]*(?:\.[1-9][0-9]*)?", text):
        raise ValueError("Invalid proposal version number")
    return text


def version_display_number(version):
    return version_number_text(version.get("version_display_number") or version.get("version_number"))


def version_sort_key(version):
    parts = version_display_number(version).split(".")
    return (int(parts[0]), int(parts[1]) if len(parts)>1 else 0)
