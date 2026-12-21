"""Existing exact length-unit primitives, independent of physical ownership."""
from decimal import Decimal
import re
import unicodedata

LENGTH_FACTORS = {"mm": 1, "cm": 10, "m": 1000}
DEPTH_UNITS = {"mm": 1, "cm": 10, "m": 1000, "мм": 1, "см": 10, "м": 1000,
               "ממ": 1, "סמ": 10, "מ": 1000}
LENGTH = re.compile(r"(?<![\w.,])(?P<value>\d+(?:[.,]\d+)?)\s*"
                    r"(?P<unit>mm|cm|m|мм|см|м|ממ|סמ|מ)(?!\w)", re.I)


def normalize_measurement_text(text):
    """Canonical typography only. Keep digits and doubtful OCR lettering intact."""
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r"['\"׳״‘’“”]", '', text)
    text = re.sub(r'[‐‑‒–−]', '-', text)
    text = re.sub(r'[^\S\n]+', ' ', text).strip()
    # OCR may split the two-letter Hebrew abbreviations around a quote.
    return re.sub(r'(?<!\w)(ס|מ)\s+מ(?!\w)', r'\1מ', text)


def same_measurement_text(left, right):
    return isinstance(left, str) and isinstance(right, str) and (
        normalize_measurement_text(left).casefold() == normalize_measurement_text(right).casefold())


def decimal_length_factors():
    return {unit: Decimal(str(factor)) for unit, factor in LENGTH_FACTORS.items()}


def dimension_digits(text):
    """Join grouped thousands in measurement contexts, never across lines."""
    text = normalize_measurement_text(text)
    return re.sub(r"(?<![\w.,])([1-9]\d?) (?=\d{3}(?!\d))", r"\1", text)
