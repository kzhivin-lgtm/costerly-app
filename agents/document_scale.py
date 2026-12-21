"""Resolve drawing units once on page evidence, before any crop or batch."""
import logging
import re
from functools import lru_cache
from time import monotonic
from use_cases.cycle_facts.units import (
    DEPTH_UNITS, LENGTH_FACTORS, normalize_measurement_text, dimension_digits,
)

AXIS = (r"(?:[whd]|(?:overall|total|full)\s+(?:width|height|depth)|width|height|depth|"
        r"ширин[аы]|высот[аы]|глубин[аы]|רוחב|גובה|עומק|מידות|dimensions?|размеры|габариты)")
AXIS_END = re.compile(r"(?<!\w)"+AXIS+r"(?:\s*\([^)]{0,45}\))?\s*[:=]?\s*$", re.I)
BASE = {key: next(k for k, v in LENGTH_FACTORS.items() if v == factor)
        for key, factor in DEPTH_UNITS.items()}


def aliases(client):
    """Read the existing global length vocabulary, not material/packaging units."""
    now = monotonic()
    if _vocabulary[0] > now:
        return _vocabulary[1]
    try:
        rows = client.table("reference_measurement_unit_aliases").select(
            "alias_key,unit_code,conversion_factor").eq("active", True).eq("dimension_code","length").execute().data
        result = dict(BASE)
        for row in rows:
            factor = LENGTH_FACTORS.get(row['unit_code'], 0) * float(row['conversion_factor'])
            key = normalize_measurement_text(row['alias_key']).casefold().strip(".")
            unit = next((k for k, v in LENGTH_FACTORS.items() if v == factor), None)
            if unit and key and len(key) <= 32 and not any(ch.isdigit() for ch in key):
                result[key] = unit
        _vocabulary[:] = [now + 900, result]
        return result
    except Exception as exc:
        logging.getLogger(__name__).warning("Length aliases unavailable (%s)", type(exc).__name__)
        return BASE


_vocabulary = [0, BASE]


@lru_cache(maxsize=16)
def _length_pattern(keys):
    names = "|".join(map(re.escape, sorted(keys, key=len, reverse=True)))
    return re.compile(r"(?<![\w.,])(?P<number>\d+(?:[.,]\d+)?)\s*(?P<unit>"+names+r")(?!\w)", re.I)


def explicit_units(text, vocabulary):
    text = dimension_digits(str(text or "")).casefold()
    for match in _length_pattern(tuple(vocabulary)).finditer(text):
        before = text[:match.start()].strip()
        # A material thickness or other local note must not choose the document unit.
        if AXIS_END.search(before) or (not before and not text[match.end():].strip(" .;")):
            yield vocabulary[match['unit']]


def printed_reading(text, vocabulary):
    text = dimension_digits(text).casefold()
    text = re.sub(r"^[a-z]+\s*=\s*", "", text)
    if re.fullmatch(r"\d+(?:[.,]\d+)?", text):
        return text, ""
    match = _length_pattern(tuple(vocabulary)).fullmatch(text.rstrip("."))
    if match:
        return match["number"], vocabulary[match["unit"]]
    return None


def page_profile(profile, facts, vocabulary, infer):
    if profile["status"] != "no_explicit_document_unit":
        return profile
    readings = []
    for f in facts:
        value = printed_reading(f.get("text", ""), vocabulary)
        if not value or value[1] or not f.get('bbox') or f.get('coordinate_basis') == 'unlocalized':
            continue
        readings.append({**f, "text":value[0]})
    unit, reason = infer([{"source_facts": readings}], document_unit="unknown")
    return dict(profile, unit=unit, status="page_statistics" if unit != "unknown" else profile["status"],
                reason=reason)


def request_scale(profile):
    return profile["unit"] == "unknown" and not profile.get("explicit_units")


def finish_profile(profile, votes):
    if not request_scale(profile):
        return profile
    valid = {v for v in votes if v in LENGTH_FACTORS}
    if len(valid) == 1:
        return dict(profile, unit=valid.pop(), status="discovery_context", reason="discovery_context")
    return dict(profile, reason="conflicting_discovery_scales" if valid else "unknown")
