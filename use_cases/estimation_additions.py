"""Owned, catalog-priced extra purchases. They never create manufacturing parts."""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from uuid import UUID
import re
import streamlit as st
from use_cases.material_price_resolver import _canonical_unit
from use_cases.material_normalization import MFC_DISPLAY_NAME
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


FAMILY_LABELS = {
    'mdf_hdf':'MDF/HDF','plywood':'Plywood','melamine_faced_particleboard':MFC_DISPLAY_NAME,
    'particleboard':'Chipboard','fibreboard_hardboard':'Hardboard','plywood_special':'Special plywood',
    'lightweight_sandwich_panel':'Lightweight panel','composite_sandwich_panel':'Sandwich panel',
    'wood_veneer':'Wood veneer','hpl_cpl':'HPL/CPL','decorative_film_foil':'Decorative film',
    'glass_extra_clear':'Extra-clear glass','hardware_gas_lift':'Gas Lifts','hardware_door_tracks':'Door Tracks',
    'hardware_hinge':'Hinges','hardware_drawer_slide':'Drawer Slides','hardware_door_system':'Door Systems',
    'hardware_lift_system':'Lifts','hardware_handle':'Handles','hardware_fastener':'Fasteners',
    'hardware_connector':'Connectors','hardware_mounting_part':'Mountings','hardware_lock_latch':'Locks',
    'hardware_leg_caster':'Legs & Castors','hardware_drawer_system':'Drawer Systems',
    'hardware_storage_system':'Storage Systems','hardware_furniture_system':'Furniture Systems',
    'hardware_electrical_component':'Electrical Parts','purchased_fabricated_component':'Components',
    'acrylic_pmma':'Acrylic','polycarbonate_petg_pvc_abs':'PC/PETG/PVC/ABS',
    'engineered_quartz_mineral_hybrid':'Quartz','natural_stone_slab':'Natural stone',
    'porcelain_ceramic_slab':'Porcelain/Ceramic','sintered_ultra_compact_surface':'Sintered surface',
    'terrazzo_engineered_agglomerate':'Terrazzo',
}
FAMILY_ORDER = ('mdf_hdf','plywood','melamine_faced_particleboard','particleboard','fibreboard_hardboard','osb',
    'plywood_special','lightweight_sandwich_panel','composite_sandwich_panel','gypsum_board',
    'wood_veneer','hpl_cpl','compact_laminate','edge_banding','decorative_film_foil','vinyl_film',
    'glass','glass_extra_clear','mirror','natural_stone_slab','engineered_quartz_mineral_hybrid','solid_surface',
    'porcelain_ceramic_slab','sintered_ultra_compact_surface','terrazzo_engineered_agglomerate',
    'paint_lacquer_stain','primer','powder_coating','packaging_material',
    'hardware_hinge','hardware_drawer_slide','hardware_door_tracks','hardware_gas_lift')
ADDITION_FAMILY_GROUP.update(glass_extra_clear='glass',hardware_gas_lift='hardware',hardware_door_tracks='hardware')


def _compact_model(value):
    value=re.sub(r'^Hardware_[a-z_]+[, ]*','',str(value),flags=re.I)
    return re.sub(r'\s+',' ',value.replace(' degree','°').replace('Standard Aluminium Track And Roller Set','Aluminium tracks + rollers')).strip(' ,')


def _variant_view(family,spec,name,values):
    text=' '.join(str(v) for v in (name,spec.get('source_description_key',''),spec.get('product_system',''))).lower()
    view=family;values=dict(values)
    if family in {'glass','mirror'}:
        kind=(str(name).split(', ',2)[-1] if str(name).count(', ')>=2 else '')
        if 'mirror' in text:view='mirror';kind=kind or 'Mirror'
        elif 'low-iron' in text or 'low iron' in text or 'extra-clear' in text:view='glass_extra_clear';kind='Extra-clear'
        elif 'tempered' in text:kind='Tempered'
        elif 'clear float' in text:kind='Clear'
        values['type']=kind or str(spec.get('glass_type') or spec.get('treatment') or 'Glass')
    elif family.startswith('hardware_'):
        if family=='hardware_lift_system' and 'gas' in text:view='hardware_gas_lift'
        if family=='hardware_door_system' and 'track' in text:view='hardware_door_tracks'
        values['type']=re.sub(r'\b\d+(?:[.]\d+)?\s*mm\b','',str(name).split(',')[0],flags=re.I).strip()
        values['model']=_compact_model(name)
    return view,values


@st.cache_data(ttl=60,max_entries=8,show_spinner=False)
def _choices(company_id, revision, _catalog):
    c=_catalog['catalogs'];policies=pricing_policy_by_family_code(c['material_pricing_policies'],families=c['material_families'])
    records={}
    def add(family,spec,name,company=None,position=None):
        if family=='hardware_drawer_slide':
            # Catalog depth denotes the sold runner length, not a carcass depth.
            spec={**spec,'nominal_length_mm':spec.get('nominal_length_mm') or spec.get('nominal_length') or spec.get('length_mm') or spec.get('length') or spec.get('depth_mm')}
            spec.pop('depth_mm',None)
            if company is not None:company={**company,'specifications':spec}
            if position is not None:position={**position,'specifications':spec}
        args=dict(material_family=family,specifications=spec,material_pricing_policies=c['material_pricing_policies'],material_families=c['material_families'],
                  price_scope='retail_package' if family.startswith('hardware_') else 'material_only')
        if company is not None:
            key,candidates=company_supply_candidates(requirement_name=name,company_material_items=[company],company_offers=c.get('offers', ()),**args)
        else:key,candidates=israel_reference_supply_candidates(reference_positions=[position],**args)
        candidates=tuple(v for v in candidates if v.purchase_kind in UNIT)
        if not key or not candidates:return
        units={UNIT[v.purchase_kind] for v in candidates}
        if len(units)!=1:return
        display_unit=DISPLAY_UNIT[next(iter(units))]
        if all(v.purchase_kind=='piece' for v in candidates):
            if company is not None:
                source_units={_canonical_unit(str(o.get('normalized_unit') or '')) for o in c.get('offers',()) if o.get('offer_id') in {v.offer_id for v in candidates}}
            else:
                ids={v.reference_price_id for v in candidates}
                source_units={_canonical_unit(str(p.get('unit') or '')) for p in position['prices'] if not ids-{None} or p.get('model_price_id') in ids}
            if len(source_units)==1:
                native=source_units.pop();display_unit={'sqm':'m²','m2':'m²','l':'L','liter':'L','kg':'kg','lm':'m','m':'m','ea':'pc','piece':'pc','set':'set','pair':'pc','dozen':'pc'}.get(native,native)
        token=sha256(key.encode()).hexdigest()[:24]
        scoped=family in {'glass','mirror'} or family.startswith('hardware_')
        record={'id':token,'family':family,'view_family':family,'values':dict(v.split('=',1) for v in key.split('|')[1:]),
                'unit':next(iter(units)),'display_unit':display_unit,'specification':spec,'name':name,'selection_key':key,'company':company is not None}
        if token not in records or company is not None:records[token]={**record,'legacy_only':scoped}
        if scoped:
            catalog_scope={'company_item_id':company['company_material_id']} if company is not None else {'reference_position_id':position['reference_position_id']}
            token=sha256((key+'|'+str(next(iter(catalog_scope.values())))).encode()).hexdigest()[:24]
            view,values=_variant_view(family,spec,name,record['values'])
            records[token]={**record,'id':token,'view_family':view,'values':values,'catalog_scope':catalog_scope}
    for p in c['reference_positions']:add(p['family_code'],p.get('specifications') or {},p['canonical_name'],position=p)
    for p in c.get('items', ()):
        spec=p.get('specifications') or {};family=spec.get('material_family')
        if family in policies:add(family,spec,p.get('canonical_name') or family,company=p)
    return records


def choices(catalog):
    return _choices(catalog['company_id'],catalog['revision'],catalog)


def additional_catalog(catalog):
    records=choices(catalog);visible={}
    for r in records.values():
        if r.get('legacy_only'):continue
        if r['family']=='timber_solid_wood_panel' and r['values'].get('species') not in {'oak','pine','teak'}:continue
        identity=(r['view_family'],tuple(sorted(r['values'].items()))) if r['family'] in {'glass','mirror'} else r['id']
        if identity not in visible or r['company']:visible[identity]=r
    offered=list(visible.values());families=[]
    names={f['family_code']:f.get('family_name') or f['family_code'] for f in catalog['catalogs']['material_families']}
    names.update(FAMILY_LABELS)
    for family in sorted({r['view_family'] for r in offered},key=lambda f:(FAMILY_ORDER.index(f) if f in FAMILY_ORDER else 100,names.get(f,f))):
        rows=[r for r in offered if r['view_family']==family]
        codes=list(dict.fromkeys(k for r in rows for k in r['values']))
        codes=[k for k in codes if len({r['values'].get(k) for r in rows})>1]
        codes=([k for k in ('type',) if k in codes]+[k for k in codes if k not in {'type','model','thickness','thickness_mm'}]
               +[k for k in ('thickness','thickness_mm','model') if k in codes])
        families.append({'code':family,'label':names.get(family,family),'group':ADDITION_FAMILY_GROUP[family],'attributes':codes})
    return {'groups':[{'code':code,'label':label} for code,label,_ in ADDITION_GROUPS if any(f['group']==code for f in families)],
            'families':families,'choices':[{'id':r['id'],'family':r['view_family'],'values':r['values'],'unit':r['display_unit'],'company':r['company']} for r in offered]}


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
        selected_catalog=catalog['catalogs']
        if scope:=row.get('catalog_scope'):
            selected_catalog={**selected_catalog,'material_default_variants':[],
                'items':[{**p,'specifications':row['specification']} for p in selected_catalog.get('items',()) if p.get('company_material_id')==scope.get('company_item_id')],
                'reference_positions':[{**p,'specifications':row['specification']} for p in selected_catalog.get('reference_positions',()) if p.get('reference_position_id')==scope.get('reference_position_id')]}
        result=build_material_plan(facts_by_object={object_id:{'company_id':catalog['company_id'],'object_id':object_id,
            'quantity':object_quantity,'materials':[material],'parts':[]}},catalogs=selected_catalog,
            material_norm_overrides={(object_id,req):{'unit':row['unit'],'quantity_per_item':float(quantity/Decimal(str(object_quantity)))}},
            allow_estimator_allowance=False,**({'catalog_selection':True} if row.get('catalog_scope') else {}))
        patch=material_plan_snapshot(result)
        if patch['unresolved_requirement_ids'] or not patch['lines']:raise ValueError('This material cannot be purchased in the selected unit')
        for line in patch['lines']:
            if row.get('catalog_scope'):
                same=next((key for key,old in by_key.items() if old['candidate_id']==line['candidate_id']),None)
                line['selection_key']=same or line['selection_key']+'|catalog_variant='+row['id']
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
