"""Catalog-backed finished glass/mirror rates, using the existing Resolver bridge.

The owner treats the compatible catalog rate as finished-part purchasing cost.
Original source scope is retained; this does not assert supplier inclusions.
"""
from decimal import Decimal, InvalidOperation
import re

VERSION = 'finished_glass_catalog_v1'


def glass_kind(text, *, family):
    text = str(text or '').casefold()
    if family == 'mirror':
        if re.search(r'bronze|tint|antique|smok|low.iron|gold|grey|gray|copper|rose|ברונזה|ברונז|бронз|тонир|антик', text):
            return None
        return 'silver' if re.search(r'mirror|silver|מראה|זеркал', text) else None
    if re.search(r'mirror|מראה|зеркал|finish.?mirror', text):
        return None
    types = [name for name, pattern in (
        ('extra_clear', r'extra.clear|low.iron|opt[iy]white|осветл|ультрапрозрач'),
        ('laminated', r'laminat|triplex|триплекс|многослой|רבודה'),
        ('tempered', r'temper|закал|מחוסמ'),
        ('tinted', r'tint|smok|тонир|бронз'),
        ('etched', r'etch|frost|acid|матов|сатин'),
        ('painted', r'back.paint|окрашен|крашен'),
    ) if re.search(pattern, text)]
    if types:
        return '_'.join(types)
    if re.search(r'clear|float|glass|стекл|זכוכית', text):
        return 'clear'
    return None


def _thickness(spec):
    try:
        value = Decimal(str(spec.get('thickness_mm', spec.get('thickness', 0))))
        return value if value.is_finite() and value > 0 else None
    except (InvalidOperation, TypeError, ValueError):
        return None


def catalog_rate(catalogs, *, family, thickness, kind):
    """Resolve exact thickness/type, company first then Israel, never A."""
    from use_cases.material_engine_adapter import company_supply_candidates, israel_reference_supply_candidates
    if not catalogs or kind is None:
        return None
    thickness = _thickness({'thickness_mm': thickness})
    if thickness is None:
        return None
    items = []
    for item in catalogs.get('items', ()):
        spec = dict(item.get('specifications') or {})
        source_family = spec.get('material_family')
        mirror_stock = source_family == 'glass' and str(spec.get('finish') or '').casefold() == 'mirror'
        if source_family != family and not (family == 'mirror' and mirror_stock):
            continue
        text = ' '.join(str(v) for v in [item.get('canonical_name', ''), spec.get('source_description_key', ''),
                                        spec.get('finish', ''), spec.get('glass_type', ''), spec.get('grade', '')])
        if glass_kind(text, family=family) != kind:
            continue
        if _thickness(spec) != thickness:
            continue
        # Some company invoices store explicit mirror stock under glass.
        # Scope the correction to this proven finish, without editing catalog data.
        items.append({**item, 'specifications': {**spec, 'material_family': family}})
    positions = [row for row in catalogs.get('reference_positions', ())
                 if row.get('family_code') == family
                 and glass_kind(row.get('canonical_name'), family=family) == kind
                 and _thickness(row.get('specifications') or {}) == thickness]
    args = dict(material_family=family, specifications={'thickness_mm': float(thickness)},
                material_pricing_policies=catalogs.get('material_pricing_policies') or (),
                material_families=catalogs.get('material_families') or ())
    _, company = company_supply_candidates(requirement_name=f'{kind} {family}', company_material_items=items,
                    company_offers=catalogs.get('offers') or (), **args)
    _, reference = israel_reference_supply_candidates(reference_positions=positions, **args)
    rows = [row for row in company if row.purchase_kind == 'area_direct'] or [
        row for row in reference if row.purchase_kind == 'area_direct']
    if not rows:
        return None
    choice = min(rows, key=lambda row: (row.price_per_purchase_unit, row.candidate_id))
    original = next((row for row in catalogs.get('offers', ()) if row.get('offer_id') == choice.offer_id), None)
    if original is None:
        original = next((price for row in positions for price in row.get('prices', ())
                         if price.get('model_price_id') == choice.reference_price_id), {})
    return {'authority': choice.authority, 'candidate_id': choice.candidate_id,
            'name': choice.display_name, 'rate_ils_m2': str(choice.price_per_purchase_unit),
            'source_price_scope': original.get('price_scope'),
            'purchase_coverage': 'owner_approved_finished_part', 'version': VERSION}


def set_authority(parts):
    values = {part.get('authority') for part in parts if part.get('total') is not None}
    if not values or values - {'company', 'israel_reference'}:
        return None
    # A finished basket containing an Israel fallback remains in that lane,
    # with the complete per-part provenance retained for the C/I display.
    return 'israel_reference' if 'israel_reference' in values else 'company'


def source_labels(parts):
    return sorted({part.get('authority') for part in parts if part.get('authority') in {'company', 'israel_reference'}})
