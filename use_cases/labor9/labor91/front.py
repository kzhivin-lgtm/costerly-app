"""Front is a view of observable fields, not a bill of materials.

Coordinates never cross view, source-unit or owner boundaries. Model regions
describe zones only. A second appearance cannot by itself add another part.
"""
from collections import defaultdict
import re

from ..lab import require, snapshot_digest as digest
from ..routing_evidence import kind
from .projection import frames,pixels
from tools.probe_cb_block_boundaries import ELEVATION_PROJECTIONS, elevation_groups

# These selectors describe independently checkable requirements. A drawing
# callout still needs an owner before it can specify a particular mechanism.
SIGNALS={
    'hinges':r'\bhinges?\b|петл|ציר',
    'drawer_slides':r'drawer (?:runners?|slides?)|направляющ|скрытое крепление|מסילות',
    'sliding':r'sliding door|раздвиж|דלת הזזה',
    'folding':r'folding door|складн\w+ двер|דלת מתקפלת',
    'lift':r'lift.up|подъем|подъём|קלפה',
    'gas_spring':r'gas (?:lift|spring)|газлифт|בוכנת גז',
    'push_to_open':r'push.to.open|толкател|טאצ',
    'soft_close':r'soft.close|доводчик|טריקה שקטה',
    'handle':r'handle|ручк|ручек|ידית|ידיות',
    'lighting':r'\bled\b|lighting|подсвет|תאורה|תעלות לד',
    'mounting':r'wall.mount|креплени\w* к стен|תלוי על הקיר',
    'service_opening':r'cable|розет|שקעים|סיפון',
}


def annotations(data):
    notes=defaultdict(list)
    surfaces={}
    for key,row in sorted(data['source_requirements'].items()):
        if row['status']=='hint':
            continue
        text=' '.join([row['quote']]+[s['quote'] for s in row['continuations']])
        for feature,rx in SIGNALS.items():
            if re.search(rx,text,re.I):
                notes[feature].append(dict(requirement=key,targets=row['element_ids'],
                    selector=row['selector'],status=row['status'],polarity=row['polarity']))
        if row['selector'] in ('fronts','exterior','interior','cabinet_interior','carcass'):
            surfaces[key]=row['selector']
    for ref,view,_,text in data['evidence']['labels']:
        for feature,rx in SIGNALS.items():
            if re.search(rx,text,re.I):
                notes[feature].append(dict(ref=ref,view=view,status='callout_only'))
    return dict(mechanisms=dict(notes),surface_selectors=surfaces,
                finishes=data['attributes']['finish'])


def evidence_fields(data,images,reading=None):
    elements=data['elements']
    views=data['islands']
    obs=data['observations']
    roles=defaultdict(list)
    for eid,e in elements.items():
        if e['role'] and e['scope']=='make':
            roles[e['role']].append(eid)
    repeated={v for pair in data['repeats'] for v in pair['views'][1:]}
    fields={}
    pending=[]
    def add(eid,v,box,unit,role,source,status,motion='unknown',claim=None,local_layer=None):
        zone=data['routing']['scope_links'].get('scope.'+eid,{}).get('zone')
        provisional=(zone and zone['element']==eid==claim and status=='assumed'
                     and elements[eid]['scope']=='review' and not zone['creates_unit'])
        require(eid in elements and (elements[eid]['scope']=='make' or provisional),'field without owner')
        require(v in views and unit and len(box)==4 and box[0]<box[2] and box[1]<box[3],
                'invalid field frame')
        if v in repeated or views[v] not in ELEVATION_PROJECTIONS or data['view_content'][v]=='Context':
            return
        key=(eid,v,unit,tuple(box))
        if key in fields:
            existing=fields[key]
            if existing['role']!=role:
                existing.update(role='unresolved_front',status='conflict',motion='unknown')
                pending.append(dict(reason='conflicting_roles',source=source))
            existing['sources'].append(source)
            return
        fields[key]=dict(owner=eid,view=v,unit=unit,box=box,role=role,motion=motion,
                         content=local_layer or data['view_content'][v],status=status,sources=[source],claim=claim)

    # Registered bounds denote individual fields only for the roles below.
    # A whole cabinet outline, an edge strip or a row of handles is not a door.
    for eid in sorted(data['scope'].get('make',[])):
        e=elements[eid]
        if (e['possible_same_as'] and not e['cells']) or e['existence']!='confirmed':
            continue
        role=kind(e)
        registration=e.get('evidence',{}).get('resolution',{})
        for cell in registration.get('cells',[]):
            add(eid,registration['view'],cell['box'],'package_pixels',cell['role'],
                ['registered_cell',cell['index'],cell['labels']],'registered')
        field_role={'fronts':'unresolved_front','front':'unresolved_front','door':'door',
                    'drawers':'drawer','drawer':'drawer','cladding':'fixed_panel',
                    'door_cladding':'fixed_panel','wall':'fixed_panel'}.get(role)
        registered=[(i,obs[i]) for i in data['front_regions'].get(eid,())
                    if obs[i]['kind']=='registered_bounds' and obs[i].get('box')]
        if role=='dresser' and any(k.startswith(e['role']+'.row.') for k in data['dimension_index']):
            field_role='drawer'
        if field_role and e['cells']:
            for index,c in enumerate(e['cells']):
                matches=[(oid,o) for oid,o in registered if o['box']==c['box']]
                hit=matches[0] if len(matches)==1 else None
                view=c.get('view') or (hit and hit[1]['view'])
                unit=c.get('unit') or (hit and hit[1]['unit'])
                if not view or not unit:
                    pending.append(dict(element=eid,reason='cell_frame_unknown'))
                    continue
                motion=c.get('motion','unknown')
                add(eid,view,c['box'],unit,'drawer' if motion=='drawer' else field_role,
                    ['cell',eid,index],'identity_unresolved' if e['possible_same_as'] else c.get('status','registered'),motion)
        elif field_role:
            for oid,o in registered:
                add(eid,o['view'],o['box'],o['unit'],field_role,['observation',oid],'registered')
        if role in ('cabinet','storage') and not e['cells']:
            for ref,z in data['front_zones'].items():
                if not ref.startswith(e['role']+'.') or z.get('kind')!='front_region':
                    continue
                candidates=[o for _,o in registered if o['view']==z['view'] and o['unit']=='package_pixels']
                if len(candidates)==1 and 'bounds' in z:
                    x,y,right,bottom=candidates[0]['box']
                    left,end=z['bounds']
                    if x<=left<end<=right:
                        add(eid,z['view'],[left,y,end,bottom],'package_pixels','unresolved_front',
                            ['front_zone',ref],'registered')
        info=data['attributes']['features'].get(e['role'],{})
        if role=='drawers' and not registered and info.get('front_regions'):
            vs={obs[i]['view'] for i in data['front_regions'].get(eid,())}
            if len(vs)==1:
                for i,box in enumerate(info['front_regions']):
                    add(eid,next(iter(vs)),box,'page_points','drawer',['front_region',e['role'],i],
                        'internal' if info.get('internal_drawer') else 'registered')
            else:
                pending.append(dict(element=eid,reason='ambiguous_front_view'))

    # Use existing conditional counts only when backed by specific rectangles.
    for key,a in sorted(data['assumptions'].items()):
        detail=a.get('details') or {}
        if a.get('unit')!='count' or not detail.get('not_hardware'):
            continue
        family,_,suffix=key.rpartition('.')
        role={'visible_drawers':'drawer','drawers':'drawer','tall_fronts':'unresolved_front'}.get(suffix)
        if suffix=='visible_fields':
            role={'drawers':'drawer','shelving.open':'open_shelf','shelving.pull_out':'pull_out_shelf'}.get(family)
        if not role:
            continue
        sections=detail.get('sections') or [dict(owner=family,view=detail.get('view'),
                          boxes=detail.get('regions',[]),unit=detail.get('coordinate_unit'))]
        records=[]
        for s in sections:
            candidates=roles[s['owner']]
            if len(candidates)!=1:
                pending.append(dict(reason='ambiguous_field_owner',source=key))
                continue
            claim=s.get('claim',detail.get('claim'))
            if claim and 'scope.'+claim not in data['assumptions']:
                pending.append(dict(reason='missing_scope',source=key))
                continue
            for box in s['boxes']:
                records.append((candidates[0],s['view'],box,s['unit'],claim))
        if len(records)!=a['working']:
            pending.append(dict(reason='field_count_unresolved',source=key))
            continue
        for idx,(owner,v,box,unit,claim) in enumerate(records):
            add(owner,v,box,unit,role,['assumption',key,idx],'assumed',claim=claim)
    scanned={}
    maps=frames(data,images)
    details=[]
    revisions={}
    if images is not None:
        from .visual import read
        scanned,revisions=read(data,images,fields,add,pending,maps,details)
        from .enrichment import relate_details
        relate_details(data,maps,images,details)
    independent = None
    if reading is not None:
        from .front_resolution import integrate
        independent = integrate(data,maps,fields,add,pending,reading,scanned)
    # Supplemental fields must not renumber the original fields on a replay.
    keys=sorted(fields,key=lambda k:(fields[k]['sources'][0][0]=='front_ai',fields[k]['sources'][0][0]=='nested_panel',fields[k]['sources'][0][0] in ('repeated_pull','registered_row','labelled_closed_face','labelled_inside','labelled_in_bay'),k))
    ordered={'F'+str(i+1):fields[k] for i,k in enumerate(keys)}
    return ordered,pending,scanned,revisions,maps,details,independent


def group_fields(data,fields):
    """Reuse the 8.11 contour grouping strictly within a registered owner."""
    wardrobe=data['routing']['scenarios'].get('wardrobe',{})
    wardrobes=set(wardrobe.get('roots',{}))|set(wardrobe.get('members',{}))
    groups=defaultdict(list)
    for fid,f in fields.items():
        groups[f['view'],f['unit'],f['owner'],f['role']].append(dict(id=fid,bbox=f['box'],role=f['role']))
    result=[]
    for (view,unit,owner,role),rows in sorted(groups.items()):
        for basis,run in elevation_groups(rows,wardrobe=owner in wardrobes):
            result.append(dict(view=view,unit=unit,element=owner,role=role,basis=basis,
                columns=[[face['id'] for face in stack['faces']] for stack in run]))
    return result


def build(data,images=None,reading=None):
    require(data['stage']=='front','wrong stage')
    fields,issues,scanned,revisions,maps,details,independent=evidence_fields(data,images,reading)
    placements={}
    for fid,f in fields.items():
        box=pixels(maps.get(f['view']),f['box'],f['unit'])
        if box:
            placements[fid]=box
        elif images is not None:
            issues.append(dict(field=fid,reason='unverified_transform'))
    bands=group_fields(data,{k:dict(f,box=placements[k],unit='package_pixels') if k in placements else f
                             for k,f in fields.items()})
    classified={f['owner'] for f in fields.values()}
    completeness={}
    for eid in data['scope'].get('make',[]):
        e=data['elements'][eid]
        if kind(e) in {'cabinet','case','base','upper','storage','fronts','door','drawers',
                        'wall','cladding','door_cladding','wardrobe','dresser','drawer set'}:
            if eid not in classified and not any(data['elements'][x]['parent']==eid for x in classified):
                completeness[eid]='region_only' if data['front_regions'].get(eid) else 'no_registered_elevation'
    for scan in scanned.values():
        for eid in scan.get('envelopes',{}):
            if eid in completeness:
                completeness[eid]='outline_only'
    rows={k:info for k,info in data['attributes']['features'].items()
          if isinstance(info,dict) and isinstance(info.get('fronts'),int)}
    for eid,e in data['elements'].items():
        if e['role'] in rows:
            actual=sum(f['owner']==eid for f in fields.values())
            if actual==rows[e['role']]['fronts']:
                rows.pop(e['role'])
            elif actual:
                issues.append(dict(element=eid,reason='partial_front_row'))
    from . import coverage, motion, layers as physical
    content,layers=coverage.classify(data,fields,placements,details)
    transfer=coverage.audit(data,fields,placements,details,maps,scanned)
    for eid,row in transfer.items():
        if row['status']=='mapped':
            completeness.pop(eid,None)
    classification=motion.classify(data,images,maps,fields,placements,layers,SIGNALS)
    result=dict(classification=classification,detail_types=motion.detail_types(data,details),
                transfer=transfer,layers=layers,placements=placements,frames=maps,details=details,assumption_updates=revisions,raster_checks=scanned,unsegmented_rows=rows,input=data['packet_sha256'],route=digest(data['routing']),project=digest(data['project_type']),
                fields=fields,bands=bands,regions=data['front_regions'],view_roles=data['islands'],
                view_content=content,repeated_views=data['repeats'],
                relationships=data['face_relationships'],coverage_gaps=completeness,
                pending=issues,**annotations(data))
    # Keep the source-level observations for audit. This is the resolved
    # separation used by Blocks, including contents spanning several leaves.
    if independent is not None:
        result['independent']=independent
    result['separation']=physical.separate(data,images,result)
    from . import contents
    result['contents']=contents.classify(data,images,result)
    from .access import resolve
    result['overlaps']=resolve(data,result)
    zones={key:dict(link['zone'],field_refs=[fid for fid,f in fields.items()
                     if f.get('claim')==link['zone']['element']]) for key,link in
           data['routing']['scope_links'].items() if 'zone' in link}
    if zones:result['conditional_zones']=zones
    return dict(result,sha256=digest(result))
