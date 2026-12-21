"""Deterministic source facts for one processing cycle, never a cross-run cache.

A measurement exists independently of its geometric/physical binding. Raw
observations and unsuccessful interpretations remain available with reasons.
"""
from copy import deepcopy
from hashlib import sha256
from math import isfinite
import json
import re

from use_cases.cycle_facts.units import LENGTH, DEPTH_UNITS, LENGTH_FACTORS, normalize_measurement_text

VERSION = "cycle_facts_v1"
_PROPERTIES = re.compile(r"(?P<depth>depth|глубин\w*|עומק)|(?P<thickness>thick\w*|толщин\w*|עובי)|"
                         r"(?P<radius>radius|радиус\w*|רדיוס)|(?P<diameter>diameter|диаметр\w*|קוטר)|"
                         r"(?P<length>length|длин\w*|אורך)|(?P<width>width|ширин\w*|רוחב)|(?P<height>height|высот\w*|גובה)", re.I)


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def snapshot_digest(snapshot):
    return sha256(canonical_bytes(snapshot)).hexdigest()


def _id(kind, value):
    return kind + "-" + sha256(canonical_bytes(value)).hexdigest()[:24]


def text_measurements(text, *, document_unit='unknown'):
    """Normalize once using resolved units; retain ambiguous clauses independently."""
    from use_cases.cycle_facts.units import dimension_digits
    normalized = dimension_digits(text)
    result = []
    properties = list(_PROPERTIES.finditer(normalized))
    for index, prop in enumerate(properties):
        end = properties[index + 1].start() if index + 1 < len(properties) else len(normalized)
        clause = normalized[prop.end():end]
        numbers = list(re.finditer(r'(?<![\w.,])\d+(?:[.,]\d+)?', clause))
        if not numbers:
            continue
        record = dict(property=prop.lastgroup, value_mm=None, unit_basis='unresolved',
                      original_text=text, normalized_text=normalized, text_offset=prop.start(), status='unit_unresolved')
        prefix = re.split(r'[;\n.!?]', normalized[:prop.start()])[-1]
        qualifier = r'(?:up to|at least|maximum|minimum|не более|не менее|עד|לפחות)'
        qualified = (re.search(r'[<>≤≥]|\d\s*-\s*\d|\b' + qualifier + r'\b', clause, re.I)
                     or re.search(r'\b' + qualifier + r'\s*$', prefix, re.I))
        if qualified:
            result.append({**record, 'normalization_reason':'qualified_or_range_dimension'})
            continue
        explicit = list(LENGTH.finditer(clause))
        if explicit:
            for match in explicit:
                factor = DEPTH_UNITS[match['unit'].casefold()]
                value = float(match['value'].replace(',', '.')) * factor
                if isfinite(value) and 0 < value <= 100000:
                    result.append({**record, 'value_mm':value, 'status':'unbound',
                                   'unit_basis':'explicit_source_unit', 'unit':{1:'mm',10:'cm',1000:'m'}[factor],
                                   'text_offset':prop.end()+match.start()})
            continue
        # A damaged/missing unit token inherits the already established scope.
        # Other actual units and non-exact quantities cannot become exact lengths.
        other_unit = re.search(r'%|°|²|\b(?:inches?|inch|in|feet|foot|ft|kg|lbs?|cm2|mm2|m2)\b', clause, re.I)
        if document_unit in LENGTH_FACTORS and len(numbers) == 1 and not other_unit:
            number = numbers[0]
            value = float(number.group().replace(',', '.')) * LENGTH_FACTORS[document_unit]
            if isfinite(value) and 0 < value <= 100000:
                record.update(value_mm=value, status='unbound', unit_basis='document_unit', unit=document_unit,
                              text_offset=prop.end()+number.start(), normalization_reason='inherited_resolved_document_unit')
        result.append(record)
    return result


def proof_digest(audit):
    # JSONB may round-trip 10.0 as 10. That is the same evidence, unlike a
    # changed coordinate, unit, reading or membership.
    def normalized(value):
        if isinstance(value, float) and isfinite(value) and value.is_integer():
            return int(value)
        if isinstance(value, dict):
            return {k: normalized(v) for k, v in value.items()}
        if isinstance(value, list):
            return [normalized(v) for v in value]
        return value
    proof = {k: audit.get(k) for k in (
        'view_evidence_packages', 'dimension_inventory', 'coordinate_dimension_audit',
        'v5_9_coordinate_frame_audit', 'document_dimension_unit_profile', 'dimension_graph_audit')}
    if audit.get('source_zones'):
        proof['source_zones'] = audit['source_zones']
    return snapshot_digest(normalized(proof))


def build_registry(*, company_id, run_id, source_sha256, audit):
    if not company_id or not run_id or not re.fullmatch(r"[0-9a-f]{64}", source_sha256 or ""):
        raise ValueError("Cycle facts require company, run and original content identity")
    observations = {}
    memberships = {}
    for package in audit.get("view_evidence_packages", ()):
        vid = package.get("visual_group_id")
        for fact in package.get("source_facts", ()):
            if fact.get("fact_id"):
                memberships.setdefault(fact['fact_id'], set()).update([vid] if vid else [])
    readings = list((audit.get("drawing_text") or {}).get("page_readings", ()))
    readings.extend(fact for package in audit.get("view_evidence_packages", ()) for fact in package.get("source_facts", ()))
    coordinate = audit.get("coordinate_dimension_audit") or {}
    for vid, facts in coordinate.get("view_readings", {}).items():
        for fact in facts:
            readings.append(fact)
            if fact.get('fact_id'):
                memberships.setdefault(fact['fact_id'], set()).update([vid] if vid else [])
    zones = {}
    if contract := audit.get("source_zones"):
        from agents.detection_shared_sources import zone_packages
        zones = zone_packages(contract,audit.get("view_evidence_packages", ()),
                              {f["page_number"]:f for f in audit.get("v5_9_coordinate_frame_audit",())},
                              coordinate, readings)
        for zone_id,zone in zones.items():
            for fact in zone["source_facts"]:
                memberships.setdefault(fact["fact_id"],set()).add(zone_id)
    issues = []
    for fact in readings:
        token = fact.get('fact_id')
        if not token or not isinstance(fact.get('text'), str):
            continue
        source = {k: deepcopy(fact.get(k)) for k in ('fact_id', 'page_number', 'text', 'bbox', 'kind', 'source')}
        if fact.get("coordinate_basis") == "unlocalized":
            source.update({key: deepcopy(fact[key]) for key in (
                "coordinate_basis", "source_image_id", "source_image_bbox", "location"
            ) if key in fact})
            source["context_view_id"] = fact.get("visual_group_id")
        previous = observations.get(token)
        if previous and any(previous.get(k) != source.get(k) for k in ('page_number', 'text', 'bbox')):
            issues.append(dict(code='conflicting_source_identity', source_id=token, candidate=source))
            previous['status'] = 'conflict'
            continue
        if previous:
            continue
        observations[token] = dict(id=token, **source, view_ids=sorted(memberships.get(token, set())), status='retained')
    unit_context = dict(declared=deepcopy(audit.get('document_dimension_unit_profile') or {}),
                        effective_unit=(audit.get('dimension_graph_audit') or {}).get('effective_document_dimension_unit','unknown'),
                        effective_unit_reason=(audit.get('dimension_graph_audit') or {}).get('effective_document_dimension_unit_reason'))
    document_unit = unit_context['effective_unit']
    if unit_context['declared'].get('status') == 'conflicting_explicit_document_units':
        document_unit = 'unknown'
    measurements = []
    for source in observations.values():
        if source.get("coordinate_basis") == "unlocalized":
            continue
        for claim in text_measurements(source['text'], document_unit=document_unit):
            if source['status'] == 'conflict':
                claim['status'] = 'conflict'
            measurements.append(dict(id=_id('measurement', [run_id, source['id'], claim['property'], claim['text_offset']]),
                                     source_ids=[source['id']], view_ids=source['view_ids'],
                                     aliases=[], basis='source_note_dimension', **claim))
    inventories = [(r['group_id'], r.get('occurrences', ()), 'dimension_inventory') for r in audit.get('dimension_inventory', ())]
    inventories.extend((r['group_id'], r.get('occurrences', ()), 'coordinate_dimension_inventory')
                       for r in coordinate.get('view_fingerprints', ()))
    for vid, rows, lane in inventories:
        for row in rows:
            refs = list(dict.fromkeys(row.get('source_fact_ids') or ()))
            try:
                value = float(row['value_mm'])
                valid = isfinite(value) and value > 0 and row.get('unit_basis') in {'mm', 'cm', 'm'}
            except (KeyError, ValueError, TypeError):
                value, valid = None, False
            missing = [ref for ref in refs if ref not in observations or observations[ref].get('status') == 'conflict']
            prop = 'radius' if re.match(r'^R\s*=', row.get('original_text', ''), re.I) else 'unknown'
            record = dict(id=_id('measurement', [run_id, lane, vid, refs or row.get('occurrence_id')]),
                          source_ids=refs, view_ids=[vid], aliases=[row.get('occurrence_id')],
                          original_text=row.get('original_text'), value_mm=value if valid else None,
                          unit_basis=row.get('unit_basis'), property=prop, basis='printed_dimension',
                          normalized_bbox=deepcopy(row.get('normalized_bbox')), lane=lane,
                          status='unbound' if valid and refs and not missing else 'source_unresolved')
            if missing:
                record['reason'] = dict(code='unknown_source_reference', references=missing)
            measurements.append(record)
    # Keep one canonical measurement and its aliases. The object adapter projects it
    # into the owner's crop only when all its printed sources belong to that zone.
    for record in measurements if zones else ():
        refs = record["source_ids"]
        if refs and all(ref in memberships for ref in refs):
            eligible = set.intersection(*(memberships[ref] for ref in refs))
            record["view_ids"] = sorted(set(record["view_ids"]) | (eligible & zones.keys()))
    by_id = {}
    for record in measurements:
        existing = by_id.get(record['id'])
        if existing is None:
            by_id[record['id']] = record
        elif any(existing.get(k) != record.get(k) for k in ('value_mm', 'property', 'source_ids')):
            existing.setdefault('alternatives', []).append(record)
            existing['status'] = 'conflict'
        else:
            existing['aliases'] = list(dict.fromkeys([*existing['aliases'], *record['aliases']]))
    measurements = list(by_id.values())
    return dict(contract_version=VERSION, company_id=str(company_id), run_id=run_id,
                source_sha256=source_sha256, revision=1, detection_proof_sha256=proof_digest(audit),
                coordinate_frames=deepcopy(audit.get('v5_9_coordinate_frame_audit') or []),
                views=[{k:deepcopy(p.get(k)) for k in ('visual_group_id','page_number','bbox')}
                       for p in audit.get('view_evidence_packages', ())] + [
                    {k:deepcopy(z[k]) for k in ('visual_group_id','page_number','bbox','source_id','role','object_id')}
                    for z in zones.values()],
                unit_context=unit_context,
                observations=list(observations.values()), measurements=measurements, issues=issues)


def validate_scope(snapshot, *, company_id, run_id, source_sha256):
    if snapshot.get('contract_version') != VERSION:
        raise ValueError('Unsupported cycle facts contract')
    if any(snapshot.get(k) != value for k, value in dict(company_id=str(company_id), run_id=run_id,
                                                      source_sha256=source_sha256).items()):
        raise ValueError('Cycle facts belong to another company, run or original')
    ids = [r['id'] for r in snapshot.get('measurements', ())]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate cycle measurement identity')
    return snapshot


def source_scope(snapshot, items):
    """Bind old immutable OCR refs to existing code-issued source IDs exactly."""
    index = {}
    for source in snapshot.get('observations', ()):
        box = source.get('bbox') or {}
        key = (source.get('page_number'), source.get('text'), tuple(sorted(box.items())))
        index.setdefault(key, []).append(source['id'])
    aliases = {}
    for item in items:
        box = item.get('bbox') or {}
        key = (item.get('page_number'), item.get('text'), tuple(sorted(box.items())))
        found = index.get(key, [])
        if len(found) == 1:
            aliases.setdefault(found[0], item['block_ref'])
    return aliases


def object_measurements(snapshot, obj):
    owned = {v['island_id'] for v in obj.get('islands', ())}
    source_map = obj.get('source_fact_mapping', {})
    result = []
    islands_by_id = {i["island_id"]:i for i in obj.get("islands", ())}
    observations = {r["id"]:r for r in snapshot.get("observations", ())} if any(
        i.get("source_island_id") for i in islands_by_id.values()
    ) else {}
    for record in snapshot.get('measurements', ()):
        views = owned.intersection(record.get('view_ids', ()))
        if not views or record.get('status') not in {'unbound', 'applied'} or record.get('value_mm') is None:
            continue
        refs = [source_map[s] for s in record['source_ids'] if s in source_map]
        if len(refs) != len(record['source_ids']):
            continue
        view = sorted(views)[0]
        reading = {**deepcopy(record), 'object_id': obj['object_id'], 'view_id': view, 'source_refs': refs}
        island = islands_by_id[view]
        if island.get("source_island_id") and reading.pop("normalized_bbox", None):
            from agents.detection_shared_sources import KEYS, inside, rectangle
            box = observations.get(record["source_ids"][0],{}).get("bbox")
            if inside(box,island["bbox"]):
                x,y,r,b = rectangle(island["bbox"])
                reading["normalized_bbox"] = {k:(box[k]-origin)/size for k,origin,size in
                                               zip(KEYS,(x,y)*2,(r-x,b-y)*2,strict=True)}
        result.append(reading)
    return result


def measurement_anchors(records):
    """Expose retained values without claiming a PDF line was geometrically bound."""
    return {"measurement:" + row['id']: dict(
        source_id="measurement:" + row['id'], label=row['original_text'], value_mm=row['value_mm'],
        object_id=row['object_id'], view_id=row['view_id'], property=row['property'], binding='unbound',
        unit_basis=row.get('unit', row['unit_basis']), source_refs=row['source_refs'],
        aliases=[*row.get('aliases', ()), *row['source_refs'], *row['source_ids']],
        **({'normalized_bbox': deepcopy(row['normalized_bbox'])} if row.get('normalized_bbox') else {}),
    ) for row in records}


def dimension_strength(value):
    """Evidence quality, not presence of an arbitrary proof dictionary."""
    basis = value.get('basis', value.get('method'))
    refs = value.get('refs') or [s.get('source_id') for s in value.get('sources', ()) if s.get('source_id')]
    if not value.get('mm', value.get('value_mm')):
        return 0
    if basis in {'source_note_dimension', 'printed_dimension', 'ocr_material_note', 'source'} and refs:
        return 3
    if basis == 'scaled_projection' and refs:
        return 1
    if basis in {'scaled_projection', 'construction_assumption'}:
        proof=value.get('dimension_proof',{})
        literal=value if value.get('source_quote') else proof
        if refs and literal.get('source_quote') and (literal.get('axis_binding') or literal.get('normalized_dimension_anchor') or literal.get('literal_source')):
            return 2  # Value is sourced; physical ownership may still be contextual.
        return 1 if any(v.get('projection_binding') or v.get('projection_measurement') for v in (value,proof)) else 0
    return 2 if refs else 0


def select_dimension(before, after):
    """Keep proved values; refine an estimate only with stronger evidence.

    Equal-strength disagreement is a conflict for the existing corrective pass,
    never a silent last-writer replacement. Source observations stay untouched.
    """
    if not before or not before.get('mm'):
        return after, None
    if not after or not after.get('mm'):
        return before, None
    if abs(before['mm'] - after['mm']) <= 0.001:
        return (after if dimension_strength(after) > dimension_strength(before) else before), None
    if dimension_strength(after) > dimension_strength(before):
        return after, {'reason':'estimate_refined_by_stronger_evidence', 'before':before, 'after':after}
    return before, {'reason':'dimension_evidence_conflict', 'before':before, 'after':after}


def can_refine_dimension(before, after):
    if before.get('mm') == after.get('mm'):
        return True
    return (before.get('basis') in {'scaled_projection', 'construction_assumption'}
            and after.get('basis') in {'source_note_dimension', 'printed_dimension', 'ocr_material_note'}
            and bool(after.get('refs')) and bool(after.get('mm')))


def record_calculation(snapshot, parts):
    """Append accepted calculations/image readings without overwriting the source."""
    result = deepcopy(snapshot)
    result['revision'] += 1
    applications = []
    for oid, obj in parts.get('objects', {}).items():
        for scope in [*obj.get('blocks', ()), *obj.get('shared_parts', ())]:
            owner = scope.get('block_id', scope.get('id', scope.get('role')))
            for index, part in enumerate(scope.get('parts', ())):
                dims = list(part.get('dimensions', {}).items())
                for surface in part.get('worktop_outline', {}).get('surfaces', ()):
                    dims.extend((axis + ':' + surface['id'], value) for axis, value in surface['dimensions'].items())
                    dims.extend(('depth:' + region['id'], region['depth'])
                                for region in surface.get('depth_regions', ()))
                for axis, value in dims:
                    if value.get('mm') is None:
                        continue
                    applications.append(dict(id=_id('application', [oid, owner, part.get('instance_ref'), part['role'], index, axis]),
                                             object_id=oid, owner_id=owner, role=part['role'], axis=axis,
                                             value_mm=value['mm'], basis=value['basis'],
                                             source_refs=list(value.get('refs', ()))))
                    application=applications[-1]
                    anchor=value.get('normalized_dimension_anchor') or {}
                    exact_refs=set(value.get('refs', ())) | set(anchor.get('source_refs', ()))
                    if source_id := anchor.get('source_id'):
                        exact_refs.add(source_id)
                    linked=[r for r in result['measurements'] if r.get('value_mm')==value['mm']
                            and r.get('status') in {'unbound','applied'}
                            and ('measurement:'+r['id'] in exact_refs or
                                 (anchor.get('view_id') in r['view_ids'] and r['source_ids'] and
                                  all(any(ref==sid or ref.endswith(':'+sid) for ref in exact_refs) for sid in r['source_ids'])))]
                    application['measurement_ids']=[r['id'] for r in linked]
                    literal = value.get('literal_source')
                    quote = value.get('source_quote')
                    if not literal or not quote:
                        continue
                    source_id = _id('image-source', [oid, literal, quote])
                    if any(s['id'] == source_id for s in result['observations']):
                        application['measurement_ids'].extend(r['id'] for r in result['measurements']
                            if r['source_ids']==[source_id] and r.get('value_mm')==value['mm'])
                        continue
                    result['observations'].append(dict(id=source_id, text=quote, kind='accepted_image_transcription',
                                                       view_ids=[literal['view_id']], image_frame=deepcopy(literal),
                                                       status='retained', object_id=oid))
                    claims = text_measurements(quote, document_unit=result.get('unit_context', {}).get('effective_unit','unknown'))
                    if not claims:
                        claims = [dict(property=axis.split(':', 1)[0], value_mm=value['mm'],
                                       unit_basis=value.get('unit_basis', 'validated_source_note'),
                                       original_text=quote, text_offset=0, status='applied')]
                    for claim in claims:
                        if claim['value_mm']==value['mm']:
                            claim['status']='applied'
                        measurement_id=_id('measurement', [source_id, claim['property'], claim['text_offset']])
                        result['measurements'].append(dict(id=measurement_id,
                                                          source_ids=[source_id], view_ids=[literal['view_id']],
                                                          object_id=oid, aliases=list(value.get('refs', ())),
                                                          basis=value['basis'], **claim))
                        if claim['value_mm']==value['mm']:
                            application['measurement_ids'].append(measurement_id)
    result['applications'] = applications
    return result
