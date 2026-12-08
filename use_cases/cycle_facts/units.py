"""Existing exact length-unit primitives, independent of physical ownership."""
from decimal import Decimal
import re

LENGTH_FACTORS = {"mm": 1, "cm": 10, "m": 1000}
DEPTH_UNITS = {"mm": 1, "cm": 10, "m": 1000, "мм": 1, "см": 10, "м": 1000,
               "ממ": 1, "סמ": 10, "מ": 1000}
LENGTH = re.compile(r"(?<![\w.,])(?P<value>\d+(?:[.,]\d+)?)\s*"
                    r"(?P<unit>mm|cm|m|мм|см|м|ממ|סמ|מ)(?!\w)", re.I)


def decimal_length_factors():
    return {unit: Decimal(str(factor)) for unit, factor in LENGTH_FACTORS.items()}
