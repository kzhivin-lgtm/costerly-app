"""Owned, catalog-priced extra purchases. They never create manufacturing parts."""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from uuid import UUID
import streamlit as st
from use_cases.material_price_resolver import _canonical_unit
from use_cases.material_engine_adapter import (
    company_supply_candidates, israel_reference_supply_candidates,
    material_pricing_selection_key, pricing_policy_by_family_code,
    build_material_plan, material_plan_snapshot, settle_material_purchases,
)

PREFIX = 'additional-material-'
UNIT = {'sheet':'m2','area_direct':'m2','volume_direct':'m3','linear_stock':'m','linear_cut':'m','piece':'ea'}
DISPLAY_UNIT = {'m2':'m²','m3':'m³','ea':'pc','m':'m'}


# Navigation groups only. Resolver identities, purchasing and row categories stay intact.
ADDITION_GROUPS = (
    ('sheets','Sheet Materials',('mdf_hdf','melamine_faced_particleboard','particleboard','plywood','plywood_special',
        'fibreboard_hardboard','osb','lightweight_sandwich_panel','composite_sandwich_panel','gypsum_board')),
    ('surfaces','Veneer & Laminates',('wood_veneer','hpl_cpl','compact_laminate','edge_banding','decorative_film_foil','vinyl_film')),
    ('wood','Solid Wood',('timber_solid_wood_panel',)),
    ('glass','Glass & Mirrors',('glass','mirror')),
    ('metal','Metal',('sheet_metal','metal_tube','metal_flat_bar','aluminium_composite_panel','angle','flat_bar',
        'metal_profile_angle_channel','metal_round_bar_rod_wire','rectangular_tube','round_tube','square_tube')),
    ('plastics','Plastics',('acrylic_pmma','polycarbonate_petg_pvc_abs','sheet_plastic')),
    ('stone','Stone & Solid Surface',('natural_stone_slab','engineered_quartz_mineral_hybrid','porcelain_ceramic_slab',
        'sintered_ultra_compact_surface','solid_surface','terrazzo_engineered_agglomerate')),
    ('finishes','Finishes & Consumables',('paint_lacquer_stain','primer','powder_coating','packaging_material','filler_hardener_thinner')),
    ('hardware','Hardware & Components',('hardware_connector','hardware_door_system','hardware_drawer_slide',
        'hardware_drawer_system','hardware_electrical_component','hardware_fastener','hardware_furniture_system',
        'hardware_handle','hardware_hinge','hardware_leg_caster','hardware_lift_system','hardware_lock_latch',
        'hardware_mounting_part','hardware_storage_system','purchased_fabricated_component')),
)
ADDITION_FAMILY_GROUP = {family:code for code,_,families in ADDITION_GROUPS for family in families}


def addition_id(value):
    value=str(value).removeprefix(PREFIX)
    try: return PREFIX+str(UUID(value))
    except (ValueError,TypeError,AttributeError): raise ValueError('This additional material is not available') from None


@st.cache_data(ttl=60,max_entries=8,show_spinner=False)
def _choices(company_id, revision, _catalog):
    c=_catalog['catalogs'];policies=pricing_policy_by_family_code(c['material_pricing_policies'],families=c['material_families'])
    records={}
    def add(family,spec,name,company=None,position=None):
        args=dict(material_family=family,specifications=spec,material_pricing_policies=c['material_pricing_policies'],material_families=c['material_families'])
        if company is not None:
            key,candidates=company_supply_candidates(requirement_name=name,company_material_items=[company],company_offers=c.get('offers', ()),**args)
        else:
            key,candidates=israel_reference_supply_candidates(reference_positions=[position],**args)
        candidates=tuple(v for v in candidates if v.purchase_kind in UNIT)
        if not key or not candidates:return
        units={UNIT[v.purchase_kind] for v in candidates}
        if len(units)!=1:return
        display_unit=DISPLAY_UNIT[next(iter(units))]
        if all(v.purchase_kind=='piece' for v in candidates):
            if company is not None:
                source_units={_canonical_unit(str(o.get('normalized_unit') or '')) for o in c.get('offers',())
                              if o.get('offer_id') in {v.offer_id for v in candidates}}
            else:
                ids={v.reference_price_id for v in candidates}
                source_units={_canonical_unit(str(p.get('unit') or '')) for p in position['prices']
                              if not ids-{None} or p.get('model_price_id') in ids}
            if len(source_units)==1:
                native=source_units.pop()
                display_unit={'sqm':'m²','m2':'m²','l':'L','liter':'L','kg':'kg','lm':'m','m':'m',
                    'ea':'pc','piece':'pc','set':'set','pair':'pc','dozen':'pc'}.get(native,native)
        token=sha256(key.encode()).hexdigest()[:24]
        if token in records and company is None:return
        records[token]={'id':token,'family':family,'values':dict(v.split('=',1) for v in key.split('|')[1:]),
                        'unit':next(iter(units)),'display_unit':display_unit,'specification':spec,'name':name,'selection_key':key}
    for p in c['reference_positions']:add(p['family_code'],p.get('specifications') or {},p['canonical_name'],position=p)
    for p in c.get('items', ()):
        spec=p.get('specifications') or {};family=spec.get('material_family')
        if family in policies:add(family,spec,p.get('canonical_name') or family,company=p)
    return records


def choices(catalog):
    return _choices(catalog['company_id'],catalog['revision'],catalog)


def additional_catalog(catalog):
    records=choices(catalog);families=[]
    for family in sorted(catalog['catalogs']['material_families'],key=lambda f:f.get('family_name') or f['family_code']):
        rows=[r for r in records.values() if r['family']==family['family_code']]
        if not rows:continue
        codes=list(dict.fromkeys(k for r in rows for k in r['values']))
        # A constant fact is already determined by the family, not another click.
        codes=[k for k in codes if len({r['values'].get(k) for r in rows})>1]
        codes=[k for k in codes if k not in {'thickness','thickness_mm'}]+[k for k in codes if k in {'thickness','thickness_mm'}]
        families.append({'code':family['family_code'],'label':family.get('family_name') or family['family_code'],
                         'group':ADDITION_FAMILY_GROUP[family['family_code']],'attributes':codes})
    return {'groups':[{'code':code,'label':label} for code,label,_ in ADDITION_GROUPS
                      if any(f['group']==code for f in families)],'families':families,'choices':[{'id':r['id'],'family':r['family'],'values':r['values'],
        'unit':r['display_unit']} for r in records.values()]}


def validate_addition(catalog, payload):
    if not isinstance(payload,dict):raise ValueError('Select a catalog material and quantity')
    row=choices(catalog).get(str(payload.get('choice_id') or ''))
    try:q=Decimal(str(payload.get('quantity')))
    except Exception:raise ValueError('Enter a positive material quantity') from None
    if row is None:raise ValueError('This catalog material is no longer available')
    if not q.is_finite() or not 0<q<=1000000 or q!=q.quantize(Decimal('.0001')):
        raise ValueError('Enter a positive quantity with up to four decimal places')
    return row,q


def patch_additions(previous, edits, *, object_id, object_quantity, catalog):
    """Merge exact net demand with existing baskets and round common purchases once."""
    from use_cases.estimation_front_material_patch import _replan_line, _line_costs
    snapshot=deepcopy(previous);changed=set();affected=set()
    metadata=snapshot.setdefault('additional_materials',{}).setdefault(object_id,{})
    by_key={line['selection_key']:line for line in snapshot['lines']}
    for raw_id,payload in edits.items():
        req=addition_id(raw_id);row,quantity=validate_addition(catalog,payload)
        material={'requirement_id':req,'source_name':row['name'],'family':row['family'],
                  'specification':row['specification'],'quantity':float(quantity),'unit':row['unit'],'part_sources':[]}
        for key,line in list(by_key.items()):
            removed=[a for a in line['allocations'] if a['object_id']==object_id and a['material_requirement_id']==req]
            if removed:
                line['allocations']=[a for a in line['allocations'] if a not in removed];changed.add(key)
                if not line['allocations']:del by_key[key]
        result=build_material_plan(facts_by_object={object_id:{'company_id':catalog['company_id'],'object_id':object_id,
            'quantity':object_quantity,'materials':[material],'parts':[]}},catalogs=catalog['catalogs'],
            material_norm_overrides={(object_id,req):{'unit':row['unit'],'quantity_per_item':float(quantity/Decimal(str(object_quantity)))}},
            allow_estimator_allowance=False)
        patch=material_plan_snapshot(result)
        if patch['unresolved_requirement_ids'] or not patch['lines']:raise ValueError('This material cannot be purchased in the selected unit')
        for line in patch['lines']:
            key=line['selection_key'];changed.add(key)
            if key in by_key:by_key[key]['allocations'].extend(line['allocations'])
            else:by_key[key]=line
        metadata[req]={**payload,'quantity':float(quantity),'display_unit':row['display_unit'],'material':material}
        affected.add((object_id,req))
    costs={(r['object_id'],r['material_requirement_id']):Decimal(str(r['cost_ex_vat'])) for r in previous['object_material_costs']}
    for line in previous['lines']:
        if line['selection_key'] in changed:
            for owner,cost in _line_costs(line).items():costs[owner]=costs.get(owner,Decimal(0))-cost
    for key,line in list(by_key.items()):
        if key in changed:
            line=by_key[key]=_replan_line(line,snapshot)
            for owner,cost in _line_costs(line).items():costs[owner]=costs.get(owner,Decimal(0))+cost;affected.add(owner)
    live={(a['object_id'],a['material_requirement_id']) for line in by_key.values() for a in line['allocations']}
    snapshot.update(lines=list(by_key.values()),input_fingerprint=None,object_material_costs=[
        {'object_id':oid,'material_requirement_id':req,'cost_ex_vat':float(cost)} for (oid,req),cost in costs.items() if (oid,req) in live])
    snapshot=settle_material_purchases(snapshot,changed_keys=changed)
    return snapshot,affected


def additional_groups(plan,object_id):
    groups=[]
    for index,(req,meta) in enumerate((plan.get('additional_materials') or {}).get(object_id,{}).items()):
        stock=next((line for line in plan.get('lines',()) if any(a['object_id']==object_id and a['material_requirement_id']==req for a in line['allocations'])),None)
        if stock:groups.append({'id':req,'selection_key':stock['selection_key'],'part_ids':[],
            'part_sources':[],'requirement_ids':[req],'purchase_only':True,'additional':True,'order':index,'front':False,'required_unit':meta.get('display_unit')})
    return groups
