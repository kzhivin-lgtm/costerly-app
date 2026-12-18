"""Classify dimensions in a saved casework result without authorizing manufacturing."""
from copy import deepcopy
from math import isclose, isfinite
import re
from . import lab

def record(origin, mm, status, refs, **details):
    lab.require(origin in ('explicit','geometry','assumption'), 'unknown dimension origin')
    lab.require(bool(refs) and isfinite(mm) and mm>0,'positive size and trace required')
    return dict(origin=origin, mm=mm, status=status, refs=refs, **details)

def explicit(base,ev):
    e=base['effective']
    reads={i:mm for i,vs,text,mm,box,lane in ev['readings']}
    labels={i:t for i,v,b,t in ev['labels']}
    values={}
    def add(key,mm,refs,status='confirmed',**more):
        lab.require(key not in values,'duplicate explicit target')
        for ref in refs:
            if ref in reads:
                lab.require(mm==reads[ref],'value differs from printed dimension')
            else:
                lab.require(ref in labels and re.search(r'(?<![\d.])'+re.escape(f'{mm:g}')+r'\s*(?:מ["״”׳]מ|mm|мм)',labels[ref],re.I),'missing unit label')
        values[key]=record('explicit',mm,status,refs,**more)
    for key,d in e['dimensions'].items():
        add(key,d['mm'],d['refs'],role=d['role'])
    levels={}
    for ref,b in base['measurements'].items():
        if b['status']=='confirmed' and b.get('role')=='datum':
            levels.setdefault(b['mm'],[]).append(ref)
        if b['status']!='located':continue
        role=b['role']
        refs=[ref]+([b['repeat']] if 'repeat' in b else [])
        target={'cladding_run':'cladding.run','clear_between_battens':'battens.clear_gap',
                'outer_bay_dimension':'cabinet.outer_bay_span'}.get(role)
        if not target:
            target='library.'+role+'.'+'-'.join(map(str,b['rows_from_top']))
        add(target,b['mm'],refs,'scope_pending' if role=='cladding_run' else 'confirmed',role=role)
    layout=e['layout']
    for mm,refs in levels.items():
        key=('joinery.top_level' if mm==layout['top_level_mm'] else
             'wall.upper_level' if mm==layout['upper_reference_mm'] else 'reference.level.'+refs[0])
        add(key,mm,refs,role='datum')
    for note in base['vector_evidence']['cladding']['other_notes']:
        ref=note['ref']
        size=re.search(r'(\d+)\s*מ["״”׳]מ',labels[ref])
        if size and note['owner'] is None:
            add('unbound.clearance.'+ref,int(size[1]),[ref],'owner_pending',role='clearance')
    return values

def geometric(base,ev,direct):
    v=base['vector_evidence'];plans=v['plans']
    values={}
    def scaled(key,measurements):
        # Preserve every observation. Repeated views are neither extra units nor extra votes.
        if not measurements:return
        numbers=[m['mm'] for m in measurements]
        lab.require(max(numbers)-min(numbers)<=2,'inconsistent repeated plan spans')
        refs=[m['view'] for m in measurements]
        values[key]=record('geometry',round(sum(numbers)/len(numbers),2),'approximate',
                           refs,method='scaled_vector',observations=measurements)
    def observation(view,plan,left,right):
        s=plan['span'];scale=plan['scale']
        lab.require(s['mm']==direct['item.overall_span']['mm'] and s['key'] in direct['item.overall_span']['refs']
                    and isclose(scale,(s['hi']-s['lo'])/s['mm']),'invalid scale reference')
        return dict(view=view,mm=round((right-left)/scale,2),endpoints=[left,right],
                    scale=scale,scale_ref=s['key'])
    body=[];gaps=[]
    for view,plan in sorted(plans.items()):
        lab.require(not plan['body_marks'],'direct body dimension needs reconciliation')
        left,right=plan['boxes'][0][0],plan['boxes'][-1][2]
        width=observation(view,plan,left,right)
        lab.require(width['mm']==plan['body_mm'],'body span mismatch')
        body.append(width)
        if left>plan['span']['lo'] and plan['library']['lo']>=right-.3:
            gaps.append(observation(view,plan,plan['span']['lo'],left))
        elif right<plan['span']['hi'] and plan['library']['hi']<=left+.3:
            gaps.append(observation(view,plan,right,plan['span']['hi']))
    scaled('cabinet.width',body)
    scaled('cabinet.side_space',gaps)
    face=v['front']
    if face:
        cabinet=base['effective']['layout']['cabinet']
        view=cabinet['view']
        pages={q['view']:q['page'] for q in ev['views']}
        matches=[p for k,p in plans.items() if pages[k]==pages[view]]
        lab.require(len(matches)==1 and len(face['boxes'])==cabinet['touch_fronts'],'ambiguous front calibration')
        plan=matches[0]
        span=observation(view,plan,face['boxes'][0][0],face['boxes'][-1][2])
        lab.require(span['mm']==face['run_mm'],'front span mismatch')
        scaled('cabinet.front_run',[span])
        for i,(l,t,r,b) in enumerate(face['boxes'],1):
            scaled(f'cabinet.front.{i}.span',[observation(view,plan,l,r)])
    hi,lo='wall.upper_level','joinery.top_level'
    if hi in direct and lo in direct:
        values['wall.reference_interval']=record('geometry',direct[hi]['mm']-direct[lo]['mm'],
                    'derived',[hi,lo],method='difference_between_levels')
    return values

def index_dimensions(base,ev,assumptions=None):
    """Optional estimates are explicit proposals only. Never override evidence."""
    if base.get('profile')=='general':
        from .general_resolution import sources
        lab.require(not assumptions,'no unreviewed production assumptions')
        return sources(base,ev)
    direct=explicit(base,ev)
    measured=geometric(base,ev,direct)
    lab.require(set(direct).isdisjoint(measured),'conflicting dimension origins')
    pending={}
    if 'exact_cabinet_width' in base['effective']['missing'] and 'cabinet.width' in measured:
        pending['cabinet.width']='nominal width for an estimate if required'
    if 'individual_front_widths' in base['effective']['missing']:
        pending.update({k:'net leaf width and clearances if required' for k in measured if k.startswith('cabinet.front.')})
    proposed={}
    for k,p in (assumptions or {}).items():
        lab.require(k in pending and k not in direct and p.get('reason','').strip(),'invalid assumption target or rationale')
        proposed[k]=record('assumption',p['mm'],'proposed',[k],reason=p['reason'])
    return dict(explicit=direct,geometry=measured,assumption=proposed,
                pending_nominal=pending,excluded_conflicts=[k for k,b in base['measurements'].items() if b['status']=='conflicting'],
                pending_count=[x for x in base['effective']['missing'] if x.endswith('_count')])

def classify(base,ev):
    result=deepcopy(base)
    result['dimension_input']=lab.snapshot_digest(base)
    index=index_dimensions(base,ev)
    result['effective']['dimension_sources']=index
    for k,d in result['effective']['dimensions'].items():
        d['origin']=index['explicit'][k]['origin'] if k in index['explicit'] else index['geometry'][k]['origin']
    lab.require(not result['ready_for_blocks'] and not index['assumption'],'understanding only')
    return result
