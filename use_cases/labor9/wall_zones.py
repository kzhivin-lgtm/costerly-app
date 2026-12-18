"""Join labelled elevation regions to plan spans without treating boxes as parts."""
import re
from itertools import groupby,pairwise
from statistics import median
from .casework_resolution import centre,only
from .consistency import DOOR,door_thickness
from .dimension_lines import chains
from .scope_resolution import wall,title_lines
from .role_evidence import grounded_family
from .view_registration import fit_axis
from .panel_identity import cells

HANDLE=re.compile(r'ידית|\bhandle\b|ручк',re.I)
PIVOT=re.compile(r'פיבוט|pivot|пивот|осев\w* петл',re.I)
def family(text):
    if HANDLE.search(text):return 'handle'
    if wall(text):return 'cladding'
    if DOOR.search(text) and not re.search(r'ארון|cabinet|шкаф|frame|משקוף|коробк',text,re.I):return 'door'

def inside(b,p):
    return all(a<x<c for a,x,c in zip(b[:2],p,b[2:]))

def prepare(ev,raw,review,claims):
    # A wall finish in a neighbouring detail must not activate this route.
    titles=list(title_lines(ev))
    if titles and not any(wall(t) for t in titles):return
    if not titles:
        supported={review['roles'][v] for _,v,_,t in ev['labels'] if wall(t)}
        if not {'plan_view','elevation'}<=supported:return
    for el in raw['elements']:
        name=grounded_family(el,ev,family)
        if el['scope']!='make' or not name or el['id'] in dict(review['held']):continue
        # Use local labels in the original region to separate instances of one category.
        refs=[k for k,v,b,t in ev['labels'] if family(t)==name and
              any(r['view']==v and inside(r['box'],centre(b)) for r in el['regions'])]
        if refs:claims[el['id']]['surface']=dict(kind=name,refs=refs)

def labelled(frame,claims):
    rects=set(cells(frame['quads']))
    groups={}
    for ref,(b,t) in frame['labels'].items():
        kind=family(t)
        if kind not in ('cladding','door'):continue
        hit=only(q for q in rects if inside(q,centre(b)))
        if not hit:continue
        obj=groups.setdefault(hit,dict(box=list(hit),refs=[],kinds=set(),owners=set()))
        obj['refs'].append(ref);obj['kinds'].add(kind)
        obj['owners'].update(k for k,q in claims.items() if ref in q['refs'])
    found=[]
    for box,q in sorted(groups.items()):
        kind=only(q['kinds']);eid=only(q['owners'])
        if kind and eid:found.append(dict(kind=kind,claim=eid,box=list(box),refs=sorted(q['refs'])))
    return found

def row_groups(faces):
    rows={}
    for face in faces:rows.setdefault(tuple(face['box'][1::2]),[]).append(face)
    for (top,bottom),row in sorted(rows.items()):
        row.sort(key=lambda q:q['box'][0])
        if any(abs(a['box'][2]-b['box'][0])>.3 for a,b in pairwise(row)):continue
        groups=[]
        for key,items in groupby(row,key=lambda q:(q['kind'],q['claim'])):
            seq=list(items)
            groups.append(dict(kind=key[0],claim=key[1],left=seq[0]['box'][0],right=seq[-1]['box'][2],
                               boxes=[q['box'] for q in seq],refs=sorted(k for q in seq for k in q['refs'])))
        yield dict(top=top,bottom=bottom,groups=groups)

def plan_group(ids,spans,frame):
    group=[]
    for k in ids:
        s=spans[k]
        if s['projection']!='plan_view' or s['axis']!='x':return
        labels=[(ref,family(t)) for ref,(b,t) in frame['labels'].items()
                if s['lo']<centre(b)[0]<s['hi'] and family(t) in ('cladding','door')
                and abs(centre(b)[1]-s['line'])<max(4*(b[3]-b[1]),.2*(s['hi']-s['lo']))]
        kind=only(set(t for ref,t in labels))
        if not kind:return
        group.append(dict(kind=kind,left=s['lo'],right=s['hi'],mid=k,mm=s['mm'],refs=sorted(ref for ref,t in labels)))
    return group

def register(plan,groups):
    """Compare relative edge positions. Endpoints define scale and translation,
    an internal boundary is required as an independent check of the fit."""
    if len(plan)<2 or len(plan)!=len(groups):return
    scales=[(s['right']-s['left'])/s['mm'] for s in plan]
    if min(scales)<=0 or max(scales)/min(scales)>1.04:return
    lo=groups[0]['left'];hi=groups[-1]['right']
    start=plan[0]['left'];width=plan[-1]['right']-start
    fits=[]
    for flip in (False,True):
        order=groups[::-1] if flip else groups
        if any(a['kind']!=b['kind'] for a,b in zip(plan,order)):continue
        fit=fit_axis([x for a in plan for x in (a['left'],a['right'])],
                     [x for b in groups for x in (b['left'],b['right'])],flip=flip)
        if not fit:continue
        if any(abs((b['right']-b['left'])/(hi-lo)*width/(a['right']-a['left'])-1)>.05
               for a,b in zip(plan,order)):continue
        fits.append(dict(mirrored=flip,max_fraction_error=round(fit.error,6),
                         scale=(hi-lo)/sum(s['mm'] for s in plan),order=order))
    return only(fits)

def levels(frame,ledger,rows,scale):
    # Bind level symbols to continuous boundaries. A line crossing a door does not split the door.
    lines=[(a,t,c) for a,t,c,b in set(frame['edges']).union(frame['lines']) if abs(t-b)<.2]
    lines.extend((a,y,c) for a,t,c,b in frame['quads'] for y in (t,b))
    left=min(r['groups'][0]['left'] for r in rows)
    right=max(r['groups'][-1]['right'] for r in rows)
    ys=set()
    for y,parts in groupby(sorted(lines,key=lambda q:(q[1],q[0])),key=lambda q:q[1]):
        end=left
        for a,_,c in parts:
            if a>end+.3:break
            end=max(c,end)
        if end>=right-.3:ys.add(y)
    found=[]
    for k,(box,word,mm) in frame['readings'].items():
        if ledger[k].get('role')!='datum':continue
        h=box[3]-box[1]
        candidates=[y for y in ys if 0<box[1]-y<=2*h]
        if not candidates:continue
        y=min(candidates,key=lambda y:abs(box[1]-y-h))
        found.append(dict(ref=k,y=y,mm=mm))
    if len(found)<2:return []
    # Keep only levels consistent with independently scaled bay widths.
    floor=median(x['y']+scale*x['mm'] for x in found)
    tol=max(2,.015*(right-left))
    inliers=[x for x in found if abs(x['y']+scale*x['mm']-floor)<=tol]
    if len({x['mm'] for x in inliers})<2:return []
    if any(a['mm']<=b['mm'] for a,b in pairwise(sorted(inliers,key=lambda x:x['y']))):return []
    if 0 not in [q['mm'] for q in inliers] and ys and min(abs(y-floor) for y in ys)<=tol:
        inliers.append(dict(ref=None,y=min(ys,key=lambda y:abs(y-floor)),mm=0))
    return sorted(inliers,key=lambda x:x['mm'])

def band(row,marks,scale):
    def nearest(y):
        return only(q for q in marks if abs(q['y']-y)<max(1.5,scale*50))
    lo,hi=nearest(row['bottom']),nearest(row['top'])
    if not lo or not hi or lo['mm']>=hi['mm']:return
    return dict(bottom_mm=lo['mm'],top_mm=hi['mm'],refs=[q['ref'] for q in (lo,hi) if q['ref']],
                origin='reference_levels' if lo['ref'] else 'inferred_floor')

def bind(z,views,aligned,accept,specs):
    claims={k:q['surface'] for k,q in z['claims'].items() if 'surface' in q}
    if not claims:return
    spans=z['vector_evidence']['spans'];e=z['effective'];ids=e['elements']
    layouts=[]
    sheet=e['source_facts']['sheet']
    for v,f in views.items():
        if z['roles'][v]!='elevation':continue
        rows=list(row_groups(labelled(f,claims)))
        if not rows:continue
        for keys in chains(spans):
            p=spans[keys[0]]['view']
            if len(keys)<2:continue
            plan=plan_group(keys,spans,views[p])
            if not plan:continue
            for row in rows:
                fit=register(plan,row['groups'])
                if fit:layouts.append((p,v,plan,row,fit,rows))
    if len(layouts)!=1:
        e['unresolved'].append(dict(kind='ambiguous_wall_registration'))
        return
    p,v,plan,base,fit,rows=layouts[0]
    groups=base['groups'];left=groups[0]['left'];right=groups[-1]['right']
    rows=[r for r in rows if abs(r['groups'][0]['left']-left)<1 and abs(r['groups'][-1]['right']-right)<1]
    if len({g['claim'] for r in rows for g in r['groups']})!=sum(len(r['groups']) for r in rows):
        e['unresolved'].append(dict(kind='ambiguous_wall_ownership'));return
    aligned[p]=[v]
    levels_seen=levels(views[v],z['measurements'],rows,fit['scale'])
    doors=[]
    for row in rows:
        row['band']=band(row,levels_seen,fit['scale'])
        for g in row['groups']:
            eid=g['claim'];key=g['kind']+'.'+eid
            g['key']=key
            if g['kind']=='door':
                doors.append(g)
                titles=e['source_facts']['item_title']
                if not any(DOOR.search(t) for t in titles):
                    if titles or not door_thickness(sheet) or g not in fit['order']:continue
            ids[key]=eid
            z['claims'][eid].update(role=key,scope='make')
            z['source_scope'][eid]='make'
    for s,g in zip(plan,fit.pop('order')):
        g['plan_refs']=s['refs'];g['mid']=s['mid']
        if g['key'] in ids:accept(s['mid'],g['key'],'width',basis='labelled projection interval')
    if len(doors)==1 and doors[0]['key'] in ids:
        door=doors[0];notes=door_thickness(sheet)
        if notes:
            specs[door['key']+'.thickness']=dict(mm=notes[0],refs=notes[1])
        door['pivot_refs']=[ref for ref in door.get('plan_refs',[]) if PIVOT.search(views[p]['labels'][ref][1])]
        for eid,q in claims.items():
            if q['kind']!='handle':continue
            refs=[k for k in q['refs'] if k in views[v]['labels'] and
                  any(inside(b,centre(views[v]['labels'][k][0])) for b in door['boxes'])]
            if refs:
                door.setdefault('hardware',[]).append(dict(claim=eid,refs=refs))
                z['source_scope'][eid]=z['claims'][eid]['scope']='attribute_only'
    for k,s in spans.items():
        if s['view']==p and s['axis']=='y' and z['measurements'][k]['status']=='unresolved':
            if abs((s['hi']-s['lo'])/s['mm']/median((q['right']-q['left'])/q['mm'] for q in plan)-1)<.03:
                mark=z['measurements'][k]
                mark.update(reason='unit consistent with plan, owner unknown',mm=s['mm'])
                if s['line']<plan[0]['left'] or s['line']>plan[-1]['right']:
                    edges=views[p]['edges'] or views[p]['lines']
                    if all(any(a<s['line']<c and abs(b-d)<.25 and abs(b-y)<.25
                               for a,b,c,d in edges) for y in [s['lo'],s['hi']]):
                        mark.update(location='adjacent_outline',view=p)
                        e['unresolved'].append(dict(kind='adjacent_outline_owner',ref=k,mm=s['mm']))
    for row in rows:
        if not row['band']:e['unresolved'].append(dict(kind='unbound_vertical_edges',zones=[q['key'] for q in row['groups']]))
    # Text inside another marked interval identifies its use but does not grant supply.
    context=[]
    ceiling=re.compile(r'סינר גבס|gypsum|plasterboard|гипсокартон',re.I)
    for lo,hi in pairwise(levels_seen):
        if not (lo['ref'] and hi['ref']):continue
        if lo['y']>min(r['top'] for r in rows)+1:continue
        refs=[k for k,(b,t) in views[v]['labels'].items() if ceiling.search(t)
              and left<=centre(b)[0]<=right and hi['y']<centre(b)[1]<lo['y']]
        if refs:context.append(dict(kind='gypsum',refs=refs,low=lo,high=hi))
    z['wall_registration']=dict(plan=p,elevation=v,fit=fit,rows=rows,levels=levels_seen,context=context)

def spatial_links(g,info):
    v=info['elevation']
    bands=[]
    for row in info['rows']:
        active=[q for q in row['groups'] if q['key'] in g.nodes]
        if not active:continue
        names=[q['key'] for q in active]
        for q in active:
            hw=q.get('hardware',[])
            g.node(q['key'],kind='door_interval' if q['kind']=='door' else 'cladding_region',
                   view=v,boxes=q['boxes'],label_refs=q['refs'],hardware=hw)
            if q['kind']=='door':
                g.node(q['key'],pivot_refs=q.get('pivot_refs',[]),leaf_width_mm=None,
                       thickness=g.z['specifications'].get(q['key']+'.thickness'))
        b=row['band']
        if b:
            g.band(b['bottom_mm'],b['top_mm'],b['refs'],zones=names,status=b['origin'])
            bands.append((b['bottom_mm'],b['top_mm']))
    for upper,lower in pairwise(info['rows']):
        if abs(upper['bottom']-lower['top'])>.3:continue
        for a in upper['groups']:
            for b in lower['groups']:
                if a['key'] not in g.nodes or b['key'] not in g.nodes:continue
                if min(a['right'],b['right'])-max(a['left'],b['left'])>.3:
                    g.link(a['key'],'above',b['key'],a['refs']+b['refs'],view=v)
    # Retain additional height lines as references, never as cuts or extra parts.
    for region in info['context']:
        key=region['kind']+'.'+region['refs'][0]
        lo,hi=region['low'],region['high']
        g.node(key,kind=region['kind'],scope='review',label_refs=region['refs'])
        g.band(lo['mm'],hi['mm'],[lo['ref'],hi['ref']],zone=key,status='reference_only')
        bands.append((lo['mm'],hi['mm']))
    for mark in info['levels']:
        if not mark['ref']:continue
        if any(lo<mark['mm']<hi for lo,hi in bands):
            crossed=[q['key'] for r in info['rows'] if r['top']<mark['y']<r['bottom'] for q in r['groups'] if q['key'] in g.nodes]
            g.review.append(dict(reason='interior_reference_not_a_proven_joint',level=mark,view=v,zones=crossed))
        elif not any(mark['mm'] in pair for pair in bands):
            g.review.append(dict(reason='unassigned_level',level=mark,view=v))

def layer_links(physical,info,occurrence):
    for row in info['rows']:
        for q in row['groups']:
            obj=physical[q['claim']]
            if obj['scope']!='make':continue
            obj['resolved_bounds']=[occurrence('registered_bounds',info['elevation'],b,'page_points',labels=q['refs'])
                                    for b in q['boxes']]
            for attr in q.get('hardware',[]):
                physical[attr['claim']]['parent']=q['claim']
                obj.setdefault('attributes',[]).append(dict(claim=attr['claim'],role='handle',refs=attr['refs']))
