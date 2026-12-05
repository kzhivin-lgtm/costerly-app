"""Estimate-local sheet stock controls over saved physical parts.

Fronts and other purposes have independent controls, but retain the existing
catalog identity and shared stock purchasing engine. No new physical parts.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from math import isfinite, ceil

from use_cases.estimation_front_panels import (
    ACRYLIC_PANEL_CHOICES, FRONT_PART_ROLES, FRONT_MATERIALS, FRONT_LABELS, PLINTH_MATERIAL_ROLES, visible_detail,
)
from use_cases.material_engine import allocation_part_id, MaterialEngineError

SHEET_FAMILIES = frozenset({'mdf_hdf', 'faced_mdf', 'particleboard',
    'melamine_faced_particleboard', 'plywood', 'plywood_special', 'fibreboard_hardboard'})


def choice_parts(value):
    base, separator, thickness = str(value).partition('@')
    amount = float(thickness) if separator else None
    if amount is not None and (not isfinite(amount) or not 0 < amount <= 100):
        raise ValueError('Select a valid sheet thickness')
    return base, amount


def stock_choice(family, spec):
    surface = str(spec.get("surface", ""))
    if "acrylic" in surface:
        return surface if family == "mdf_hdf" and surface in ACRYLIC_PANEL_CHOICES else "source"
    if family in {'particleboard', 'melamine_faced_particleboard'}:
        return 'ldsp'
    if family in {'plywood', 'plywood_special'}:
        return 'laminated_plywood' if spec.get('surface') == 'laminated_two_sided' else 'plywood'
    if family in {'mdf_hdf', 'faced_mdf'} and spec.get('board_type') != 'hdf':
        return 'veneered_mdf' if 'veneer' in str(spec.get('surface', '')) else 'mdf'
    return 'source'


def part_purpose(role):
    if role in FRONT_PART_ROLES:
        return 'visible panels'
    if role.startswith('carcass_') or role in {'fixed_panel', 'drawer_bay_divider'}:
        return 'carcass'
    if 'shelf' in role:
        return 'shelves'
    if role.startswith('drawer_box'):
        return 'drawers'
    if 'worktop' in role or role == 'tabletop':
        return 'worktop'
    if 'plinth' in role:
        return 'plinth'
    if 'back' in role:
        return 'back panels'
    if 'panel' in role:
        return 'panels'
    return role.replace('_', ' ').lower()


def _sources(plan, lines, object_id):
    sources = {}
    facts = {}
    for line in lines:
        raw = line.get('raw_agent_json') or {}
        fact = raw.get('facts') if isinstance(raw, dict) else None
        if not isinstance(fact, dict):
            continue
        facts[fact.get('requirement_id')] = fact
        for source in fact.get('part_sources', ()):
            sources[source['part_id']] = deepcopy(source)
    counts = Counter()
    for part in (plan.get('parts_check_source') or {}).get('objects', {}).get(object_id, {}).get('parts', ()):
        counts[part['owner_id']] += 1
        key = f"{part['owner_id']}:{part['role']}:{counts[part['owner_id']]:03d}"
        sources.setdefault(key, {**deepcopy(part), 'part_id': key,
            'measurements': deepcopy(part.get('dimensions') or {})})
    return sources, facts


def _allocation_ids(allocation, object_id, sources, facts):
    key = allocation_part_id(allocation)
    if key in sources:
        return {key}
    fact = facts.get(allocation.get('material_requirement_id')) or {}
    return {source['part_id'] for source in fact.get('part_sources', ())}


def _scope_allocation(allocation, group, object_id):
    if allocation.get('object_id') != object_id:
        return False
    if allocation_part_id(allocation) in group.get('part_ids', ()):
        return True
    if group.get('part_ids') and allocation.get('part_id'):
        return False
    # Aggregate/legacy demands can belong to an exclusive requirement scope.
    # Mixed scopes deliberately omit requirement_ids, preventing double use.
    return allocation.get('material_requirement_id') in group.get('requirement_ids', ())


def _material_scope(source):
    if source.get('role') in PLINTH_MATERIAL_ROLES:
        return 'plinth_panels'
    return 'front_panels' if visible_detail(source) else 'sheet_panels'


def sheet_panel_controls(plan, lines, object_id):
    """Partition stock by editable purpose while keeping shared purchase quantities."""
    sources, facts = _sources(plan, lines, object_id)
    saved = (plan.get('sheet_panel_groups') or {}).get(object_id)
    if saved is not None:
        groups = deepcopy(saved)
        # Repricing may replace the basket before presentation is rebuilt.
        # A scope belongs to its known parts/requirements, never an old offer key.
        for group in groups:
            purposes = {_material_scope(source) for source in group.get('part_sources', ())}
            if len(purposes) == 1:
                purpose, = purposes
                group.update(material_class=purpose, front=purpose == 'front_panels')
            ids = {object_id + ':' + pid for pid in group['part_ids']}
            matches = [line for line in plan.get('lines', ()) if any(
                _scope_allocation(a, group, object_id) for a in line['allocations'])]
            stock = next((line for line in matches if line['selection_key'] == group['selection_key']), None)
            if stock is None and len(matches) == 1:
                stock = matches[0]
            if stock:
                group['selection_key'] = stock['selection_key']
        return groups
    groups = []
    for line in plan.get('lines', ()):
        from use_cases.estimation_labor_v1 import _family
        family = _family(line)
        if line.get('purchase_kind') != 'sheet' or family not in SHEET_FAMILIES:
            continue
        allocations = [a for a in line.get('allocations', ()) if a.get('object_id') == object_id]
        ids_by_allocation = [(a, _allocation_ids(a, object_id, sources, facts)) for a in allocations]
        all_ids = set().union(*(ids for _, ids in ids_by_allocation)) if allocations else set()
        for purpose in ('sheet_panels', 'plinth_panels', 'front_panels'):
            front = purpose == 'front_panels'
            ids = {key for key in all_ids if _material_scope(sources[key]) == purpose}
            if not ids:
                continue
            selected = [a for a, keys in ids_by_allocation if keys & ids]
            requirements = {a['material_requirement_id'] for a in selected}
            exclusive = {req for req in requirements if all(keys <= ids for a, keys in ids_by_allocation
                                                            if a['material_requirement_id'] == req)}
            spec = dict(line.get('label_specifications') or {})
            first = next((facts.get(req) for req in sorted(requirements) if facts.get(req)), {})
            spec = {**first.get('specification', {}), **spec}
            base = stock_choice(family, spec)
            group_id = 'sheet-' + sha256(json.dumps(sorted(ids)).encode()).hexdigest()[:20]
            thickness = spec.get('thickness_mm', spec.get('thickness'))
            if not thickness:
                thickness = next(((sources[k].get('measurements') or sources[k].get('dimensions') or {})
                                  .get('thickness', {}).get('mm') for k in sorted(ids)
                                  if (sources[k].get('measurements') or sources[k].get('dimensions') or {})
                                  .get('thickness', {}).get('mm')), None)
            groups.append({'id': group_id, 'source_name': line.get('display_name'), 'family': family,
                'specification': spec, 'source_choice': base, 'choice': base, 'thickness_mm': thickness,
                'part_ids': sorted(ids), 'part_sources': [sources[k] for k in sorted(ids)],
                'requirement_ids': sorted(exclusive), 'source_requirement_ids': sorted(requirements),
                'source_requirement_id': first.get('requirement_id'),
                'original_part_sources': first.get('part_sources', []),
                'finish_group': first.get('finish_group'),
                'front_requirement_id': group_id, 'mixed': exclusive != requirements,
                'material_role': 'visible_sheet' if front else first.get('material_role') or 'carcass_sheet',
                'material_class': purpose,
                'front': front, 'selection_key': line['selection_key']})
    return groups


def group_usage(group, quantity=1):
    purposes = 'visible panels' if group.get('front') else ', '.join(dict.fromkeys(
        part_purpose(str(source.get('role') or 'panel')) for source in group['part_sources']))
    count = sum(float(s.get('source_quantity') or 0) * float(s.get('scope_quantity', 1))
                if 'source_quantity' in s else float(s.get('quantity') or 0)
                for s in group['part_sources']) * float(quantity)
    return purposes + ' · ' + f'{count:g}' + ' pc'


def group_material(group, choice, *, object_quantity):
    """Use the existing front patch algorithm for any known sheet-part scope."""
    from use_cases.estimation_front_material_patch import front_group_material
    base, thickness = choice_parts(choice)
    if base not in {'source', *FRONT_MATERIALS}:
        raise ValueError('This sheet material is not available')
    material, parts = front_group_material(group, base, object_quantity=object_quantity)
    material['material_role'] = group['material_role']
    material['material_class'] = group['material_class']
    if base in ACRYLIC_PANEL_CHOICES and group.get('finish_group'):
        material['finish_group'] = group['finish_group']
    if thickness is not None:
        material['specification'].pop('thickness', None)
        material['specification']['thickness_mm'] = thickness
        for source in material['part_sources']:
            dims = source.setdefault('measurements', deepcopy(source.get('dimensions') or {}))
            dims['thickness'] = {'mm': thickness, 'basis': 'user_selection', 'refs': []}
    return material, parts


def available_choices(group, contexts, *, rules=None):
    """Only existing compatible priced sheet formats, no guessed thickness price."""
    from use_cases.material_engine_adapter import company_supply_candidates, israel_reference_supply_candidates
    values = []
    keys = ('mdf', 'plywood') if all('back' in str(s.get('role', '')) for s in group['part_sources']) else tuple(FRONT_MATERIALS)
    matching = None
    if rules is not None:
        purpose = 'back' if all('back' in str(s.get('role','')) for s in group['part_sources']) else 'sheet'
        matching = [r for r in rules if r['source_family_code'] == group['family'] and r['purpose'] == purpose]
        keys = tuple(r['target_choice'] for r in matching)
        if 'mdf' in keys and purpose == 'sheet':
            keys += ACRYLIC_PANEL_CHOICES
    for key in dict.fromkeys([group.get('source_choice') or 'source', *keys]):
        from use_cases.estimation_front_panels import front_material_base
        family = group['family'] if key == 'source' or front_material_base(key) == front_material_base(group.get('source_choice')) else FRONT_MATERIALS[key][1]
        if family not in contexts:
            continue
        catalogs = contexts[family]['catalogs']
        raw_specs = [row.get('specifications') or {} for row in [*catalogs.get('items', ()),
                                                              *catalogs.get('reference_positions', ())]]
        candidates = {float(s.get('thickness_mm', s.get('thickness'))) for s in raw_specs
                      if isinstance(s.get('thickness_mm', s.get('thickness')), (int, float))}
        options = []
        for thickness in sorted(candidates):
            if not 0 < thickness <= 100:
                continue
            rule_key = 'mdf' if key in ACRYLIC_PANEL_CHOICES else key
            rule = next((r for r in matching or () if r['target_choice'] == rule_key), {})
            if float(group.get('thickness_mm') or 0) >= float(rule.get('structural_threshold_mm',12)) and thickness < float(rule.get('structural_minimum_mm',12)):
                continue
            material, _ = group_material(group, f'{key}@{thickness:g}', object_quantity=1)
            args = dict(material_family=family, specifications=material['specification'],
                material_pricing_policies=catalogs.get('material_pricing_policies') or (),
                material_families=catalogs.get('material_families') or ())
            _, company = company_supply_candidates(requirement_name=material['source_name'],
                company_material_items=catalogs.get('items') or (), company_offers=catalogs.get('offers') or (), **args)
            _, reference = israel_reference_supply_candidates(reference_positions=catalogs.get('reference_positions') or (), **args)
            if any(c.purchase_kind == 'sheet' for c in [*company, *reference]):
                options.append(thickness)
        if options:
            values.append({'value': key, 'label': FRONT_LABELS.get(key, group['source_name']), 'thicknesses': options})
    return values


def validate_choice(group, value, contexts, *, rules=None):
    base, thickness = choice_parts(value)
    options = available_choices(group, contexts, rules=rules)
    if not any(option['value'] == base and thickness in option['thicknesses'] for option in options):
        raise ValueError('No compatible catalog price is available for this material and thickness')
    return str(value)


def rebase_sheet_purchase_preferences(snapshot, *, object_ids, changed_keys, source_lines):
    """Move saved scope quantities with their parts when stock identity changes."""
    from use_cases.material_engine_adapter import object_purchase_key, settle_material_purchases
    from use_cases.estimation import _material_rows_from_plan
    preferences = snapshot.get('sheet_purchase_quantities') or {}
    if not any(preferences.get(oid) for oid in object_ids):
        return snapshot
    automatic = deepcopy(snapshot)
    automatic.pop('sheet_purchase_quantities', None)
    overrides = dict(automatic.get('review_purchase_overrides') or {})
    for oid in object_ids:
        for stock in changed_keys:
            overrides.pop(object_purchase_key(oid, stock), None)
    automatic = settle_material_purchases(automatic, changed_keys=changed_keys, overrides=overrides)
    deltas = {}
    for oid in object_ids:
        for row in sheet_rows(automatic, _material_rows_from_plan(automatic, object_id=oid), source_lines.get(oid, []), oid):
            group = row.get('sheet_scope')
            if not group or row.get('purchase_excluded') or row['sheet_stock_key'] not in changed_keys:
                continue
            if group['id'] in preferences.get(oid, {}):
                key = object_purchase_key(oid, row['sheet_stock_key'])
                deltas[key] = deltas.get(key, 0) + preferences[oid][group['id']] - row['sheet_scope_quantity']
                overrides[key] = {'purchase_quantity': max(0, row['sheet_parent_quantity'] + deltas[key])}
    return settle_material_purchases(snapshot, changed_keys=changed_keys, overrides=overrides)


def purchase_exclusion_projection(snapshot):
    """Change financial purchasing only, keeping every manufacturing allocation.

    Reuses the saved stock planner with active demands. The canonical physical
    allocations remain present for unchanged Labor, restore, and future edits.
    """
    excluded = snapshot.get('sheet_purchase_exclusions') or {}
    if not any(excluded.values()):
        return snapshot
    from use_cases.estimation_front_material_patch import _replan_line
    from use_cases.material_engine_adapter import settle_material_purchases
    original = deepcopy(snapshot)
    active = deepcopy(snapshot)
    active.pop('sheet_purchase_exclusions', None)
    owners = set()
    affected_objects = set()
    lines = []
    affected_stock = set()
    for line in active['lines']:
        selected = []
        for allocation in line.get('allocations', ()):
            oid = str(allocation['object_id'])
            part = allocation_part_id(allocation)
            settings = excluded.get(oid) or {}
            omit = any(part in value.get('part_ids', ()) or allocation['material_requirement_id'] in
                       value.get('requirement_ids', ()) for value in settings.values())
            if omit:
                affected_stock.add(line['selection_key'])
                affected_objects.add(oid)
                owners.add((oid, allocation['material_requirement_id']))
            else:
                selected.append(allocation)
        if selected:
            if len(selected) != len(line['allocations']):
                line['allocations'] = selected
                line = _replan_line(line, active)
            lines.append(line)
    active['lines'] = lines
    from use_cases.material_engine_adapter import object_purchase_key
    overrides = deepcopy(active.get('review_purchase_overrides') or {})
    for oid in affected_objects:
        for key in affected_stock:
            overrides.pop(object_purchase_key(oid, key), None)
    active['sheet_panel_groups'] = {oid: [group for group in groups if group['id'] not in (excluded.get(oid) or {})]
                                   for oid, groups in (active.get('sheet_panel_groups') or {}).items()}
    active = settle_material_purchases(active, changed_keys=affected_stock, overrides=overrides)
    # Keep active user-assigned scope quantities. Rebase their explicit delta
    # onto the remaining shared stock, without retaining an excluded scope's
    # old whole-stock override. The original overrides remain on `original`.
    preferences = original.get('sheet_purchase_quantities') or {}
    if any(preferences.get(oid) for oid in affected_objects):
        from use_cases.estimation import _material_rows_from_plan
        automatic = deepcopy(active)
        automatic.pop('sheet_purchase_quantities', None)
        deltas = {}
        for oid in affected_objects:
            for row in sheet_rows(automatic, _material_rows_from_plan(automatic, object_id=oid), [], oid):
                group = row.get('sheet_scope')
                if group and group['id'] in preferences.get(oid, {}):
                    key = object_purchase_key(oid, row['sheet_stock_key'])
                    deltas[key] = deltas.get(key, 0) + preferences[oid][group['id']] - row['sheet_scope_quantity']
                    overrides[key] = {'purchase_quantity': max(0, row['sheet_parent_quantity'] + deltas[key])}
        if deltas:
            active = settle_material_purchases(active, changed_keys=affected_stock, overrides=overrides)
    financial = {line['selection_key']: line for line in active['lines']}
    for line in original['lines']:
        if line['selection_key'] not in affected_stock:
            continue
        projected = financial.get(line['selection_key'])
        before = {key: deepcopy(line.get(key)) for key in
                  ('purchase_quantity', 'total_cost', 'object_purchases', 'cost_allocation_policy', 'cost_allocation_areas')}
        if projected:
            for field in ('purchase_quantity', 'total_cost', 'object_purchases', 'cost_allocation_policy', 'cost_allocation_areas'):
                if field in projected:
                    line[field] = deepcopy(projected[field])
            # An entirely excluded owner still has physical parts and a tombstone.
            for oid in {a['object_id'] for a in line['allocations']}:
                if not any(a['object_id'] == oid for a in projected['allocations']):
                    line.setdefault('object_purchases', {})[oid] = {'quantity': 0, 'total': 0,
                        'manual': False, 'prior_purchase_quantity': 0, 'prior_allocations': []}
        else:
            line.update(purchase_quantity=0, total_cost=0, object_purchases={
                oid: {'quantity': 0, 'total': 0, 'manual': False,
                      'prior_purchase_quantity': 0, 'prior_allocations': []}
                for oid in {a['object_id'] for a in line['allocations']}})
        line['_sheet_excluded_display'] = before
    live = {(a['object_id'], a['material_requirement_id']) for line in active['lines'] for a in line['allocations']}
    costs = {(row['object_id'], row['material_requirement_id']): row['cost_ex_vat']
             for row in active.get('object_material_costs', ())
             if (row['object_id'], row['material_requirement_id']) in live}
    for owner in owners:
        costs.setdefault(owner, 0)
    original['object_material_costs'] = [{'object_id': oid, 'material_requirement_id': req,
                                        'cost_ex_vat': value} for (oid, req), value in sorted(costs.items())]
    return original


def distribute_sheet_units(total, groups, weights):
    """Assign whole units without duplicating buying; fronts win scarce units."""
    ordered = sorted(groups, key=lambda g: (not g.get('front'), -float(weights.get(g['id'], 0)), g['id']))
    result = {g['id']: 0 for g in groups}
    remaining = max(0, int(total))
    for group in ordered:
        if remaining == 0:
            break
        result[group['id']] = 1
        remaining -= 1
    area = sum(float(weights.get(g['id'], 0)) for g in groups)
    if remaining and area > 0:
        shares = {g['id']: remaining * float(weights.get(g['id'], 0)) / area for g in groups}
        for key, value in shares.items():
            result[key] += int(value)
        residue = remaining - sum(int(value) for value in shares.values())
        order = sorted(ordered, key=lambda g: (-(shares[g['id']] % 1), not g.get('front'), g['id']))
        for group in order[:residue]:
            result[group['id']] += 1
    elif remaining and ordered:
        result[ordered[0]['id']] += remaining
    return result


def sheet_rows(plan, rows, lines, object_id):
    """Render independently editable scopes without buying the stock twice."""
    from use_cases.estimation import _required_material_volume
    groups = sheet_panel_controls(plan, lines, object_id)
    from use_cases.estimation_additions import additional_groups
    groups += additional_groups(plan, object_id)
    plans = {line['selection_key']: line for line in plan.get('lines', ())}
    result = []
    for row in rows:
        output_start = len(result)
        key = str(row.get('purchase_quantity_line_id') or '').removeprefix('__material_purchase__:')
        stock = plans.get(key)
        selected = [g for g in groups if g['selection_key'] == key]
        if stock and any(g.get('additional') for g in selected):
            covered = {req for g in selected for req in g['requirement_ids']}
            rest = sorted({a['material_requirement_id'] for a in stock['allocations']
                           if a['object_id'] == object_id and a['material_requirement_id'] not in covered})
            if rest and not any(not g.get('additional') for g in selected):
                selected.insert(0, {'id':'purchase-'+sha256(key.encode()).hexdigest()[:20],
                    'selection_key':key,'part_ids':[],'part_sources':[],'requirement_ids':rest,
                    'purchase_only':True,'front':False})
        if not stock or not selected or (row.get('purchase_kind') != 'sheet' and not any(g.get('additional') for g in selected)):
            result.append(row)
            continue
        selected.sort(key=lambda g: (bool(g.get('additional')), g['front'], g.get('order',g['id'])))
        for allocation in stock['allocations']:
            if allocation.get('object_id') != object_id:
                continue
            owners = [group for group in selected if _scope_allocation(allocation, group, object_id)]
            if len(owners) != 1:
                raise MaterialEngineError('each physical allocation must belong to exactly one sheet scope')
        exclusions = (plan.get('sheet_purchase_exclusions') or {}).get(object_id, {})
        prior = 0.0
        assigned = 0
        preferences = (plan.get('sheet_purchase_quantities') or {}).get(object_id, {})
        total_purchase = float(row['purchase_quantity_value'])
        coverage = float(row.get('stock_coverage') or 1)
        rounded = ceil if stock['purchase_kind'] in {'sheet','piece','linear_stock'} else lambda n:n
        active_groups = [g for g in selected if g['id'] not in exclusions]
        manual_total = sum(preferences[g['id']] for g in active_groups if g['id'] in preferences)
        automatic = [g for g in active_groups if g['id'] not in preferences]
        from decimal import Decimal
        from use_cases.material_engine_adapter import SHEET_COST_ALLOCATION_POLICY, _split_purchase_cost
        area_costed = stock['purchase_kind'] == 'sheet' and stock.get('cost_allocation_policy') == SHEET_COST_ALLOCATION_POLICY
        weights = {}
        if area_costed:
            for group in active_groups:
                ids = {object_id + ':' + pid for pid in group['part_ids']}
                matching = [a for a in stock['allocations'] if _scope_allocation(a, group, object_id)]
                volume, _ = _required_material_volume(matching, purchase_kind='sheet')
                weights[(object_id, group['id'])] = Decimal(str(volume))
        shares = _split_purchase_cost(Decimal(str(row.get('total') or 0)), weights) if area_costed else {}
        units = distribute_sheet_units(max(0, total_purchase - manual_total), automatic,
            {gid: value for (oid, gid), value in weights.items()}) if area_costed else None
        for group in selected:
            ids = {object_id + ':' + pid for pid in group['part_ids']}
            allocations = [a for a in stock['allocations'] if _scope_allocation(a, group, object_id)]
            required, unit = _required_material_volume(allocations, purchase_kind=stock['purchase_kind'])
            if group.get('additional') and group.get('required_unit'):unit=group['required_unit']
            excluded = group['id'] in exclusions
            if excluded:
                old = stock.get('_sheet_excluded_display') or {}
                old_purchase = (old.get('object_purchases') or {}).get(object_id) or {}
                purchase = exclusions[group['id']].get('display_purchase_quantity', preferences.get(group['id'], max(0, rounded(required / coverage))))
            elif group['id'] in preferences:
                purchase = preferences[group['id']]
            elif units is not None:
                purchase = units[group['id']]
            else:
                if group == automatic[-1]:
                    purchase = max(0, total_purchase - manual_total - assigned)
                else:
                    purchase = min(max(0, total_purchase - manual_total - assigned),
                                   max(0, rounded((prior + required) / coverage) - assigned))
                prior += required
                assigned += purchase
            allocated_unit = float(row.get('total') or 0) / total_purchase if total_purchase else float(row['purchase_unit_cost'])
            value = (exclusions[group['id']].get('display_total', purchase * float(row['purchase_unit_cost'])) if excluded else
                     float(shares.get((object_id, group['id']), 0)) if area_costed else purchase * allocated_unit)
            result.append({**row, 'required_material_value': required,
                **({'purchase_unit':unit,'purchase_quantity_unit':unit,'stock_coverage':float(stock.get('package_quantity') or 1)}
                   if group.get('additional') and stock['purchase_kind']=='piece' and unit!='pc' else {}),
                'required_material_unit': unit, 'required_material_line_id':
                    ('__additional_material__:' if group.get('additional') else '__purchase_scope__:' if group.get('purchase_only') else '__sheet_scope__:') + group['id'],
                'purchase_quantity_line_id': ('__purchase_scope__:' if group.get('purchase_only') else '__sheet_scope__:') + group['id'],
                'purchase_quantity_value': purchase, 'total': 0 if excluded else round(value, 2),
                'purchase_is_manual': group['id'] in preferences or (not preferences and bool(row.get('purchase_is_manual'))),
                'excluded_display_total': round(value, 2), 'purchase_excluded': excluded,
                ('purchase_scope' if group.get('purchase_only') else 'sheet_scope'): group,
                'scoped_purchase': True, 'material_class': group.get('material_class', row.get('material_class')),
                'material_usage': '' if group.get('purchase_only') else group_usage(group, (plan.get('object_quantities') or {}).get(object_id, 1)),
                'sheet_parent_quantity': total_purchase, 'sheet_scope_quantity': purchase, 'sheet_stock_key': key})
        # Scope rows distribute one existing purchased amount; they cannot
        # introduce a second financial result or silently discard its cost.
        projected = result[output_start:]
        expected = Decimal(str(row.get('total') or 0)).quantize(Decimal('0.01'))
        actual = sum((Decimal(str(item.get('total') or 0)) for item in projected), Decimal(0)).quantize(Decimal('0.01'))
        if actual != expected:
            raise MaterialEngineError('sheet scope allocation must conserve purchased cost')
        active_quantity = sum(float(item['purchase_quantity_value']) for item in projected
                              if not item.get('purchase_excluded'))
        if abs(active_quantity - total_purchase) > 1e-8:
            raise MaterialEngineError('sheet scope allocation must conserve purchase quantity')
    return result


def purchase_row_scopes(plan, rows, object_id):
    """Add reversible purchasing controls to all material rows, including recipes.

    Stock scopes reuse the existing active-demand purchase projection. Derived
    material/policy rows retain their manufacturing recipe and only suppress cost.
    """
    stock = {line['selection_key']: line for line in plan.get('lines', ())}
    for row in rows:
        if row.get('sheet_scope') or row.get('purchase_scope'):
            continue
        key = str(row.get('purchase_quantity_line_id') or '').removeprefix('__material_purchase__:')
        line = stock.get(key)
        identity = key if line else json.dumps([row.get('line_id'), row.get('item'),
            row.get('coating_recipe'), row.get('policy_basis')], sort_keys=True)
        if row.get('material_scope_id'):
            identity += ':' + row['material_scope_id']
        token = 'purchase-' + sha256(identity.encode()).hexdigest()[:20]
        group = {'id': token, 'purchase_only': True, 'row_only': line is None,
            'selection_key': key if line else None, 'part_ids': [],
            'requirement_ids': sorted({a['material_requirement_id'] for a in (line or {}).get('allocations', ())
                                      if a['object_id'] == object_id})}
        settings = ((plan.get('material_row_exclusions') if group['row_only'] else
                     plan.get('sheet_purchase_exclusions')) or {}).get(object_id, {})
        excluded = settings.get(token)
        row['purchase_scope'] = group
        row['purchase_excluded'] = bool(excluded)
        if excluded:
            row['excluded_display_total'] = excluded.get('display_total')
            row['total'] = 0
            if 'display_purchase_quantity' in excluded:
                row['purchase_quantity_value'] = excluded['display_purchase_quantity']
        elif row.get('total') is None and 'cost' in row:
            row['total'] = row['cost']
    return rows


def material_purchase_controls(plan, lines, object_id):
    import pandas as pd
    from use_cases.estimation import _object_detail_material_rows
    rows = _object_detail_material_rows(plan, pd.DataFrame(lines), object_id)
    return [row.get('sheet_scope') or row['purchase_scope'] for row in rows
            if row.get('sheet_scope') or row.get('purchase_scope')]
