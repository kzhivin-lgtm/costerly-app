"""Evidence-bound solid timber recipes, purchases and active person-hours.

Owner V5.2 contract: dry purchased boards, separate manufacture and coating,
compatible batch setups once, clamping per panel, one 1.25 planning allowance.
Reference timings are estimating defaults, not measured machine cycle times.
"""
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
import hashlib
import json
import re

VERSION = 'solid_wood_v1'
FAMILY = 'timber_solid_wood_panel'
PACE = Decimal('1.25')
STOCK_THICKNESSES = (25, 32, 38, 50, 63, 75, 100)
DEFAULT_BUTCHER_BLOCK_THICKNESS_MM = 40
PANEL_PROJECTION_TOLERANCE_MM = 4
_BUTCHER_BLOCK = re.compile(r"\bbutcher[ -]+block\b|בוצ[׳']?ר|бучер|бутчер", re.I)
_LAMINATED_WOOD = re.compile(
    r"\bedge[ -]+glued\b|\bfinger[ -]+jointed\b|\bglue[ -]+laminated\b|"
    r"кле[её]н\w*\s+(?:мебельн\w*\s+)?щит|לאמי", re.I,
)
_WOOD_SUBSTANCE = re.compile(
    r"\b(?:wood|timber|oak|ash|beech|maple|walnut|pine|birch)\b|"
    r"дуб|массив|дерев|орех|сосн|ясен|бук|кл[её]н|עץ|אלון|אגוז|אורן", re.I,
)
_PANEL_THICKNESS_NOTE = re.compile(
    r"(?:\bthickness\b|\bthk\b|толщин\w*|עובי)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*"
    r"(mm|cm|мм|см|מ[״\"]?מ|ס[״\"]?מ)\b", re.I,
)


def purchased_solid_panel(text):
    return bool(_BUTCHER_BLOCK.search(text) or (_LAMINATED_WOOD.search(text) and _WOOD_SUBSTANCE.search(text)))


def purchased_panel_thickness(measurement, text, source_refs=()):
    """Use the owned measurement or explicit material parameter before stock defaults."""
    basis = str(measurement.get('basis') or '')
    measured = positive(measurement.get('mm'))
    if measured and basis != 'scaled_projection' and 'assumption' not in basis and 'default' not in basis:
        return measurement
    if match := _PANEL_THICKNESS_NOTE.search(text):
        mm = float(match[1].replace(',', '.')) * (10 if match[2].casefold()[0] in 'cсס' else 1)
        return {'mm': mm, 'basis': 'ocr_material_note', 'refs': list(source_refs), 'source_quote': match[0]}
    if measured and measurement.get('shared_stock_requirement_id'):
        return measurement
    if basis == 'scaled_projection' and measured:
        if purchased_solid_panel(text):
            nearest = min((20, 30, 40), key=lambda nominal: abs(nominal - measured))
            if abs(nearest - measured) <= PANEL_PROJECTION_TOLERANCE_MM:
                return {**measurement, 'mm': nearest, 'basis': 'construction_assumption',
                        'reason': 'Nominal stock thickness estimated from the native panel edge.',
                        'measured_mm': float(measured)}
        return measurement
    if purchased_solid_panel(text):
        return {'mm': DEFAULT_BUTCHER_BLOCK_THICKNESS_MM, 'basis': 'construction_assumption',
                'refs': [], 'reason': 'Standard purchased solid wood panel thickness for estimating.'}
    return measurement


def positive(value):
    try:
        number = Decimal(str(value))
        return number if number.is_finite() and number > 0 and not isinstance(value, bool) else None
    except Exception:
        return None


def source_text(source, material=None):
    note = source.get('material_note') or {}
    values = note.get('source_text') or []
    if isinstance(values, str):
        values = [values]
    spec = (material or {}).get('specification') or {}
    return ' '.join(map(str, [*values, (material or {}).get('source_name', ''),
                             spec.get('finish', ''), spec.get('coating', ''), spec.get('surface', ''),
                             *[r.get('quote', '') + ' ' + r.get('value', '') for r in source.get('manufacturing_requirements', ())
                               if r.get('polarity') == 'required']]))


def stock_recipe(source, material=None):
    """One stock interpretation shared by material purchasing and Labor."""
    text = source_text(source, material)
    spec = (material or {}).get('specification') or {}
    dims = source.get('measurements') or source.get('dimensions') or {}
    values = [positive((dims.get(k) or {}).get('mm')) for k in ('length', 'width', 'thickness')]
    if not all(values):
        return None
    length, width, thickness = values
    finished = bool(re.search(r'\b(?:prefinished|finished component|finished tabletop)\b|готов(?:ая|ую) столешниц|מצופה', text, re.I))
    panel = (finished or purchased_solid_panel(text) or
             bool(re.search(r'\b(?:ready[ -]?panel|purchased[ -]?panel|glued[ -]?panel|lamella panel)\b|готов\w*\s+щит|покупн\w*\s+щит', text, re.I)))
    stock_form = 'finished_component' if finished else 'ready_panel' if panel else 'boards'
    raw = positive(spec.get('rough_thickness_mm'))
    explicit = re.search(r'(?:dry\s+boards?|rough\s+(?:stock|boards?)|boards?|доск\w*|заготовк\w*)[^\n,;]{0,35}?(\d+(?:[.,]\d+)?)\s*(?:mm|мм)\b', text, re.I)
    if explicit:
        raw = positive(explicit[1].replace(',', '.'))
    if stock_form != 'boards':
        raw = thickness
    elif raw is None:
        raw = next((Decimal(t) for t in STOCK_THICKNESSES if Decimal(t) >= thickness + 3), thickness + 5)
    if raw < thickness:
        return None
    strips = (1 if width <= 95 else int(((width + 45) / 95).to_integral_value(rounding=ROUND_CEILING)))
    raw_width = min(Decimal(110), width + 15) if strips == 1 else Decimal(110)
    volume = (length + 200) * raw_width * raw * strips if stock_form == 'boards' else length * width * thickness
    species = str(spec.get('species') or '').strip()
    explicit_species = (('american white oak', r'white oak|белый дуб'), ('red oak', r'red oak|красный дуб'),
                        ('european oak', r'european oak|европейск\w* дуб'),
                        ('american walnut', r'american walnut|американск\w* орех'),
                        ('european walnut', r'european walnut|европейск\w* орех'))
    for name, pattern in explicit_species:
        if re.search(pattern, text, re.I):
            species = name
            break
    if not species:
        for name, pattern in (('oak', r'\boak\b|дуб|אלון'), ('walnut', r'\bwalnut\b|орех|אגוז'),
                              ('beech', r'\bbeech\b|\bбук\b|בוק'), ('ash', r'\bash\b|ясень|אשא'),
                              ('pine', r'\bpine\b|сосн|אורן'), ('maple', r'\bmaple\b|кл[её]н|מייפל')):
            if re.search(pattern, text, re.I):
                species = name
                break
    estimated_oak = stock_form == 'ready_panel' and not species and purchased_solid_panel(text)
    if estimated_oak:
        species = 'oak'
    grade = str(spec.get('grade') or '').strip().casefold()
    if not grade:
        grade = ('premium clear' if re.search(r'premium clear|clear grade|без сучков|чистосорт', text, re.I) else
                 'utility' if re.search(r'utility grade|rustic|рустик', text, re.I) else 'select')
    oil = bool(re.search(r'\b(?:oil|oiled|hardwax)\b|масл|שמן', text, re.I))
    uncoated = finished or bool(re.search(r'\b(?:uncoated|no finish|without coating)\b|без\s+покрытия', text, re.I))
    return {'stock_form': stock_form, 'length_mm': str(length), 'width_mm': str(width),
            'finished_thickness_mm': str(thickness), 'rough_thickness_mm': str(raw),
            'strip_count': strips, 'raw_strip_width_mm': str(raw_width),
            'glue_length_mm': str(length + 100), 'volume_per_part_mm3': str(volume),
            'species': species, 'grade': grade, 'finish': None if uncoated else 'oil' if oil else 'lacquer',
            'finish_basis': 'source' if oil or uncoated or re.search(r'lacquer|varnish|лак|לכה', text, re.I) else 'wood_lacquer_default',
            'profile': bool(re.search(r'\bchamfer|edge[^.;]{0,12}radius|radius[^.;]{0,12}edge|\bR\s*\d+|רדיוס|מעוגל|עיגול|rounded|פאזה|фаск|скруглен\w*\s+кром', text, re.I)),
            'groove': bool(re.search(r'\bgroove\b|חריץ|паз', text, re.I)),
            'unsupported_geometry': source.get('shape') not in (None, '', 'rectangle', 'rectangular') or any(
                source.get(flag) for flag in ('worktop_cutouts', 'has_freeform_contours', 'has_internal_cutouts', 'cutouts')
            ),
            'assumptions': (['Dry rough stock estimating recipe; purchased blank allowances included once.']
                            if stock_form == 'boards' else
                            ['Oak estimating default for a purchased solid wood panel with unspecified species.']
                            if estimated_oak else [])}


def collect_parts(plan, *, object_id=None, source_lines=()):
    """Use saved Parts-derived material evidence; never classify by colour."""
    found = {}
    for oid, checked in (plan.get('parts_check') or {}).items():
        if object_id is not None and str(oid) != str(object_id):
            continue
        for material in checked.get('materials', ()):
            if material.get('family') != FAMILY:
                continue
            for source in material.get('part_sources', ()):
                found[str(oid), source['part_id'], (source.get('surface') or {}).get('id', '')] = (material, source)
    for line in source_lines:
        raw = line.get('raw_agent_json')
        facts = raw.get('facts') if isinstance(raw, dict) else None
        if not facts or facts.get('family') != FAMILY:
            continue
        oid = str(object_id or line.get('object_id') or '')
        for source in facts.get('part_sources', ()):
            found.setdefault((oid, source['part_id'], (source.get('surface') or {}).get('id', '')), (facts, source))
    from use_cases.estimation_front_panels import front_panel_controls
    replaced = {(str(oid), part_id) for oid in {key[0] for key in found}
                for group in front_panel_controls(plan, source_lines, oid) if group['choice'] != 'source'
                for part_id in group['part_ids']}
    rows = []
    for (oid, part_id, surface_id), (material, source) in sorted(found.items()):
        if (oid, part_id) in replaced:
            continue
        count = positive(source.get('source_quantity', source.get('quantity')))
        scope = positive(source.get('scope_quantity', 1))
        copies = positive((plan.get('object_quantities') or {}).get(oid, 1))
        count = count * scope * copies if count and scope and copies else None
        surface_dims = (source.get('surface') or {}).get('dimensions')
        if surface_dims:
            # Older saved worktops carry an aggregate rectangle on the parent,
            # but already retain the correct dimensions on each physical surface.
            source = {**source, 'measurements': {**(source.get('measurements') or source.get('dimensions') or {}), **surface_dims}}
        recipe = stock_recipe(source, material) if surface_dims else source.get('solid_wood_recipe') or stock_recipe(source, material)
        rows.append({'object_id': oid, 'part_id': part_id + (':' + surface_id if surface_id and not part_id.endswith(':' + surface_id) else ''), 'quantity': count,
                     'recipe': recipe, 'source': source, 'material': material})
    return rows


def calculate_solid_wood(plan, *, object_id, machinery=None):
    groups = defaultdict(list)
    issues = []
    parts = collect_parts(plan)
    for part in parts:
        recipe, qty = part['recipe'], part['quantity']
        if recipe is None or qty is None:
            if part['object_id'] == str(object_id):
                issues.append({'part_id': part['part_id'], 'issue': 'solid_wood_geometry_unresolved'})
            continue
        key = (recipe['stock_form'], recipe['species'], str(Decimal(recipe['rough_thickness_mm']).normalize()), str(Decimal(recipe['finished_thickness_mm']).normalize()),
               json.dumps({k: str(Decimal(str(v)).normalize()) if isinstance(v, (float, int)) and not isinstance(v, bool) else v for k, v in (part['material'].get('specification') or {}).items()
                           if k not in {'finish', 'coating'}}, sort_keys=True), recipe.get('groove', False), recipe['profile'])
        groups[key].append(part)
    operations, quantity_batches = [], []
    for key, batch in sorted(groups.items(), key=lambda pair: str(pair[0])):
        own = [p for p in batch if p['object_id'] == str(object_id)]
        if not own or key[0] == 'finished_component':
            continue
        total_count = sum(p['quantity'] for p in batch)
        own_count = sum(p['quantity'] for p in own)
        share = own_count / total_count
        quantities = defaultdict(Decimal)
        for part in own:
            r, n = part['recipe'], part['quantity']
            length, width = Decimal(r['length_mm']), Decimal(r['width_mm'])
            source = part['source']
            outline = source.get('surface') or (source.get('shelf_outline') or {}).get('outer') or {}
            area = positive(outline.get('area_m2')) or length * width / 1000000
            quantities['count'] += n
            quantities['area'] += area * n
            quantities['feed'] += Decimal(r['glue_length_mm']) / 1000 * r['strip_count'] * n
            quantities['crosscuts'] += 2 * r['strip_count'] * n
            if r['strip_count'] > 1:
                quantities['joints'] += (r['strip_count'] - 1) * Decimal(r['glue_length_mm']) / 1000 * n
                quantities['layups'] += n
            quantities['perimeter'] += 2 * (length + width) / 1000 * n
            if r['unsupported_geometry']:
                issues.append({'part_id': part['part_id'], 'issue': 'solid_wood_special_geometry'})
        q = quantities
        rows = [('selection-control', 'Stock selection and control', 0, q['count'] * 20)]
        if key[0] == 'boards':
            rows += [('crosscut', 'Rough crosscutting', 6, q['crosscuts'] * Decimal('.65')),
                     ('rip', 'Ripping', 8, q['feed'] * Decimal('.55')),
                     ('joint-plane', 'Jointing and thicknessing', 10, q['feed'] * Decimal('.9')),
                     ('glue', 'Panel glue-up', 0, q['layups'] * 12 + q['joints'] * Decimal('2.2')),
                     ('release', 'Press release', 0, q['layups'] * 10),
                     ('calibrate', 'Panel calibration', 0, q['area'] * Decimal('12.5'))]
            availability = (machinery or {}).get('availability') or {}
            for code in ('wood_solid_preparation', 'wood_wide_belt_sander'):
                if availability.get(code) in ('not_in_house', 'subcontractor'):
                    issues.append({'issue': 'solid_wood_external_route', 'machine': code})
        rows += [('size', 'Final sizing', 8, q['count'] * Decimal('5.6')),
                 ('helper', 'Handling assistance', 0, q['area'] * 5)]
        if key[-2]:
            rows += [('groove', 'Specified lighting groove', 10, q['count'] * 4 + q['area'] * Decimal('2'))]
        if key[-1]:
            rows += [('profile', 'Specified edge profile', 14, q['perimeter'] * Decimal('1.15'))]
        quantity_batches.append({'own_count': str(own_count), 'other_count': str(total_count - own_count),
                                 'setup_minutes': str(sum(Decimal(row[2]) for row in rows) * PACE),
                                 'variable_minutes': str(sum((row[3] for row in rows), Decimal(0)) * PACE)})
        for operation, label, setup, variable in rows:
            active = Decimal(setup) * share + variable
            if active:
                operations.append({'operation': operation, 'label': label, 'batch_key': list(key),
                                   'setup_minutes': str(Decimal(setup) * share), 'active_minutes': str(active),
                                   'planned_minutes': str(active * PACE)})
    minutes = sum((Decimal(r['planned_minutes']) for r in operations), Decimal(0))
    audit = {'version': VERSION, 'parts': [{'part_id': p['part_id'], 'quantity': str(p['quantity']) if p['quantity'] else None,
                                          'recipe': p['recipe']} for p in parts if p['object_id'] == str(object_id)],
             'operations': operations, 'quantity_batches': quantity_batches,
             'assumptions': ['Planning route assumes in-house machinery unless explicitly marked external.'],
             'planned_minutes': str(minutes), 'hours': str(minutes / 60),
             'partial': bool(issues), 'issues': issues, 'time_allowance': str(PACE),
             'quantity_basis': 'physical_configuration_included', 'norm_basis': 'owner-planning-v0'}
    audit['basis_sha256'] = hashlib.sha256(json.dumps(audit, sort_keys=True).encode()).hexdigest()
    return audit


def reference_stock_context(material, specifications, positions):
    """Bound the existing species-only catalog key to dry rough lumber/grade.

    Company offers retain their own exact species. A generic oak/walnut/maple
    reference uses an explicit, audited estimating variant, never a retail
    glued-panel conversion. No price is invented here.
    """
    recipes = [source.get('solid_wood_recipe') for source in material.get('part_sources', ())]
    boards = [recipe for recipe in recipes if recipe and recipe['stock_form'] == 'boards']
    if not boards:
        if any(recipe and recipe['stock_form'] == 'finished_component' for recipe in recipes):
            return dict(specifications), [], None  # A finished component needs its own company/supplier quote.
        if any(recipe and recipe['stock_form'] == 'ready_panel' for recipe in recipes):
            thickness = positive(specifications.get('thickness_mm'))
            positions = [position for position in positions
                         if positive((position.get('specifications') or {}).get('thickness_mm',
                              (position.get('specifications') or {}).get('thickness'))) == thickness
                         and any(price.get('unit') not in {'m3', 'm³'} for price in position.get('prices', ()))]
            positions = [
                {**position, 'supply_formats': [fmt for fmt in position['supply_formats']
                                               if fmt.get('purchase_unit') == 'sheet']}
                if position.get('supply_formats') else position for position in positions
            ]
        return dict(specifications), positions, None
    spec = dict(specifications)
    species = str(spec.get('species') or '').casefold()
    grade = boards[0]['grade']
    reference_species = {'oak': 'european oak', 'walnut': 'american walnut', 'maple': 'hard maple'}.get(species, species)
    spec['species'] = reference_species
    filtered = [position for position in positions
                if 'rough sawn lumber' in str(position.get('canonical_name') or '').casefold()
                and f"{grade} grade" in str(position.get('canonical_name') or '').casefold()
                and any(price.get('unit') in {'m3', 'm³'} for price in position.get('prices', ()))]
    trace = {'reason': 'solid_wood_rough_stock_reference', 'source_species': species,
             'reference_species': reference_species, 'grade': grade, 'stock_form': 'dry_rough_boards',
             'price_basis': 'existing_israel_reference_model_not_supplier_quote'}
    return spec, filtered, trace
