"""Estimate a finished glass set from the physical pieces in Parts Check."""

from decimal import Decimal, ROUND_HALF_UP
from math import isfinite

from use_cases.finished_glass_pricing import VERSION, catalog_rate, glass_kind, set_authority, source_labels


GLASS_SET_REQUIREMENT = "cb-finished-glass-set"
GLASS_SET_NAME = "Finished glass set"
_GLASS_BOX_PANES = {
    "glass_box_lid": "Glass lid",
    "glass_box_bottom": "Glass base",
    "glass_box_long_wall": "Long glass wall",
    "glass_box_end_wall": "End glass wall",
}
_CENT = Decimal("0.01")


def finished_glass_part(row, measurements, *, family, multiplier):
    role = row["role"]
    if role == "mirror_glass" or (role not in _GLASS_BOX_PANES and family != "glass"):
        return None
    name = str(row.get("material_hint") or "").strip().casefold()
    count = row.get("quantity")
    kind = glass_kind(name, family="glass")
    return {
        "label": ("Glass lid" if role == "glass_box_bottom" and not row.get("glass_box_planes")
                  else _GLASS_BOX_PANES.get(role, role.replace("_", " ").capitalize())),
        **{f"{axis}_mm": measurements.get(axis, {}).get("mm") for axis in ("length", "width", "thickness")},
        "quantity": count * multiplier if type(count) in (int, float) and isfinite(count) and count > 0 else None,
        "tempered": kind == "tempered",
        "standard_rectangle": (row.get('shape') in (None, '', 'rectangle', 'rectangular')
                               and not any(row.get(k) for k in ('holes', 'hole_count', 'cutouts', 'bevel', 'special_processing'))
                               and kind in {'clear', 'tempered'}),
    }


def finished_glass_set(parts, *, catalogs=None):
    grouped = {}
    for part in parts:
        key = tuple(part[k] for k in ("label", "length_mm", "width_mm", "thickness_mm", "tempered", "standard_rectangle"))
        if key not in grouped:
            grouped[key] = dict(part)
        else:
            count = grouped[key]["quantity"]
            grouped[key]["quantity"] = None if count is None or part["quantity"] is None else count + part["quantity"]

    rows = []
    total = Decimal(0)
    for part in grouped.values():
        length, width, thickness, count = (part[k] for k in ("length_mm", "width_mm", "thickness_mm", "quantity"))
        standard = part['standard_rectangle'] and all(type(v) in (int, float) and isfinite(v) and v > 0
                                                       for v in (length, width, thickness, count))
        quote = catalog_rate(catalogs, family='glass', thickness=thickness,
                             kind='tempered' if part['tempered'] else 'clear') if standard else None
        unit_price = line_total = None
        if quote:
            unit = Decimal(str(length)) * Decimal(str(width)) * Decimal(quote['rate_ils_m2']) / 1_000_000
            unit_price = float(unit.quantize(_CENT, rounding=ROUND_HALF_UP))
            line_total = float((unit * Decimal(str(count))).quantize(_CENT, rounding=ROUND_HALF_UP))
            total += Decimal(str(line_total))
        processing = ('Cut, polished edges' + (', tempered' if part['tempered'] else '')) if quote else 'Processing quote required'
        rows.append({**part, "processing": processing, "unit_price": unit_price, "total": line_total,
                     "authority": quote['authority'] if quote else None, 'catalog_price': quote})
    return {
        'pricing_version': VERSION, 'authority': set_authority(rows), 'catalog_authorities': source_labels(rows),
        "parts": rows,
        "piece_count": sum(row["quantity"] for row in rows) if all(row["quantity"] is not None for row in rows) else None,
        "set_price": float(total) if rows and all(row["total"] is not None for row in rows) else None,
    }
