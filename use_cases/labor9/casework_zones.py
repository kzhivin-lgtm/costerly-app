"""Evidence-led casework registration. Keep scope, visible regions and motion distinct."""
import re
from itertools import pairwise
from collections import defaultdict
from statistics import median
from .casework_resolution import centre,only
from .consistency import literals
from .panel_identity import cells
from .dimension_lines import chains
from .wall_zones import inside,levels,band
from .role_evidence import BODY,FRONT,SHELF,case_component,unique_leader_hits
from .scope_resolution import title_lines
from .view_registration import fit_axis

TOUCH=r"טאצ|touch|push.to.open|нажати"
HANDLE=r'ידית|handle|ручк'
SLIDE=r'הזזה|sliding|раздвиж'
def matches(pattern,s):return bool(re.search(pattern,s,re.I))

def prepare(ev,raw,claims,roles):
    captions=[t for _,v,_,t in ev['labels'] if roles[v]=='plan_view']
    if not any(matches(BODY,t) for t in captions):
        if not any(matches(BODY,t) for t in title_lines(ev)):return
        if not any(case_component(el)=='fronts' and el['scope']=='make' for el in raw['elements']):return
    kinds={el['id']:case_component(el) for el in raw['elements'] if el['scope']=='make'}
    # Do not replace an independently identified mixed assembly with one inferred body.
    if not only(k for k,role in kinds.items() if role=='cabinet'):return
    for k,kind in kinds.items():
        if kind:claims[k]['component']=kind

def title(frame,body,source):
    # The caption must be framed, outside the body, and horizontally local to it.
    options=[]
    for ref,(box,t) in frame['labels'].items():
        if not matches(BODY,t):continue
        x,y=centre(box)
        if not body[0]<x<body[2] or body[1]<y<body[3]:continue
        if any(inside(q,(x,y)) and (q[1]>body[3] or q[3]<body[1])
               and q[0]>=body[0]-1 and q[2]<=body[2]+1 for q in frame['quads']):
            options.append(dict(text=t,ref=ref))
    if source['item_title'] and any(matches(BODY,t) for t in source['item_title']):
        return dict(text=' '.join(source['item_title']),ref='sheet_title')
    # Prefer the complete caption over a single token from the same OCR box.
    complete=[q for q in options if len(q['text'].split())>1]
    return only(complete or options)

def named_enclosures(z,views):
    # Scope survives incomplete dimension chains when a local title and a nested,
    # divided body still identify a single enclosure. Do not infer sizes here.
    for v,f in views.items():
        if z['roles'][v]!='plan_view':continue
        for rect in sorted(set(f['quads'])):
            x,t,r,b=rect
            if not any(x<a<c<r and t<y<u<b and c-a>.75*(r-x) and u-y>.65*(b-t)
                       for a,y,c,u in f['quads']):continue
            if not any(x<a<c<r and t<y<u<b and c-a<.08*(r-x) and u-y>.75*(b-t)
                       for a,y,c,u in f['quads']):continue
            cap=title(f,rect,z['effective']['source_facts'])
            if cap:yield dict(view=v,outline=list(rect),caption=cap)

def plans(z,views):
    spans=z['vector_evidence']['spans']
    for line in chains(spans):
        first=spans[line[0]]
        if first['projection']!='plan_view' or first['axis']!='x' or len(line)<2:continue
        v=first['view'];f=views[v];seq=[spans[k] for k in line]
        ratios=[(q['hi']-q['lo'])/q['mm'] for q in seq]
        if min(ratios)<=0 or max(ratios)/min(ratios)>1.07:continue
        scale=median(ratios)
        depths=[k for k,q in spans.items() if q['view']==v and q['axis']=='y'
                and abs((q['hi']-q['lo'])/q['mm']/scale-1)<.04]
        for x,t,r,b in sorted(set(f['quads'])):
            # The plan chain may include narrow end spaces beyond the body.
            ix=only(i for i,q in enumerate(seq) if abs(x-q['lo'])<.35)
            jx=only(i for i,q in enumerate(seq) if abs(r-q['hi'])<.35)
            if ix is None or jx is None or jx<=ix:continue
            if any(q['hi']-q['lo']>.12*(r-x) for q in seq[:ix]+seq[jx+1:]):continue
            dividers=[(a+c)/2 for a,y,c,u in f['quads'] if x<a<c<r and t<=y<u<=b
                      and u-y>.75*(b-t) and c-a<.08*(r-x)]
            seams=[q['hi'] for q in seq[ix:jx]]
            if not all(any(abs(a-s)<.5 for a in dividers) for s in seams):continue
            body=[x,t,r,b];caption=title(f,body,z['effective']['source_facts'])
            if not caption:continue
            d=only(k for k in depths if x<spans[k]['line']<r and abs(spans[k]['lo']-t)<.35 and abs(spans[k]['hi']-b)<.35)
            yield dict(view=v,outline=body,caption=caption,depth=d,chain=line,bays=line[ix:jx+1],
                       seams=seams,scale=scale,body_mm=sum(s['mm'] for s in seq[ix:jx+1]))

def opening_symbol(frame,box):
    # Two dashed diagonals converge on one side. Require distributed evidence
    # on both arms and reject full crosses (both directions present).
    x,t,r,b=box
    strokes=[((a+c)/2,(y+u)/2) for a,y,c,u in frame['lines'] if x<=a<c<=r and t<=y<u<=b and c-a>.5 and u-y>.5]
    def arm(apex,end):
        hits=[abs((v-end)/(b-t)) for h,v in strokes if
              abs((h-apex)/(x+r-2*apex)+2*(v-end)/(t+b-2*end)-1)<.025]
        return len(hits)>=4 and max(hits)-min(hits)>.30
    return only(side for side,a in [('left',x),('right',r)] if arm(a,t) and arm(a,b))

def supported_face(frame,box):
    return bool(opening_symbol(frame,box) or any(
        inside(box,centre(b)) and matches(TOUCH+'|'+HANDLE+'|'+SLIDE+'|'+FRONT,s)
        for b,s in frame['labels'].values()))

def join_rows(rows,frame):
    """Use a neighbouring row as a partition template only with local ink.
    Two complementary partial rows can corroborate each other's boundaries."""
    proposals=defaultdict(set)
    for key,existing in rows.items():
        t,b=key
        for (y,u),other in rows.items():
            if min(abs(u-t),abs(y-b))>.35:continue
            if not any(abs(q[0]-s[0])<.3 and abs(q[2]-s[2])<.3 for q in existing for s in other):continue
            union=sorted({(q[0],q[2]) for q in existing|other})
            if any(abs(a[1]-c[0])>.3 for a,c in pairwise(union)):continue
            template=tuple((l,t,r,b) for l,r in union)
            missing=set(template)-existing
            if not missing:continue
            # A label alone cannot prove the extent of a missing door.
            if all(opening_symbol(frame,q) for q in missing):
                proposals[key].add(template)
    for key,existing in sorted(rows.items()):
        template=only(proposals.get(key,()))
        boxes=sorted(template or existing)
        yield key,boxes,set(boxes)-existing

def grid(frame,plan,ledger,anchor_labels=None):
    x,_,r,_=plan['outline']
    rows=defaultdict(set)
    for a,t,c,b in cells(frame['quads']):
        rows[t,b].add((a,t,c,b))
    selected=[]
    for (top,bottom),boxes,recovered in join_rows(rows,frame):
        edges=[boxes[0][0]]+[q[2] for q in boxes]
        if any(abs(a[2]-b[0])>.3 for a,b in pairwise(boxes)):continue
        if any(min(c-a,b-t)<=.05*(edges[-1]-edges[0]) for a,t,c,b in boxes):continue
        fit=fit_axis([x,*plan['seams'],r],edges,tolerance=.02)
        if not fit:continue
        # An outline without corroborating ink may belong to a different detail.
        if not any(supported_face(frame,q) for q in boxes):continue
        if not any(opening_symbol(frame,q) for q in boxes):
            # Text-only corroboration must move with its outline. A nearby shifted
            # row must not borrow just one of several neighbouring callouts.
            # OCR alternatives share a physical position even when their
            # preferred text is illegible. Keep the location as a veto only.
            anchors=[centre(b)[0] for b,s in (anchor_labels or frame['labels']).values()
                     if top<centre(b)[1]<bottom and matches(TOUCH+'|'+HANDLE+'|'+SLIDE+'|'+FRONT,s)]
            if any(not edges[0]<mid<edges[-1] for mid in anchors):continue
        groups=[dict(left=q[0],right=q[2]) for q in boxes]
        selected.append(dict(top=top,bottom=bottom,groups=groups,boxes=[list(q) for q in boxes],axis=fit,recovered=recovered))
    if not selected or any(abs(a['bottom']-b['top'])>.35 for a,b in pairwise(selected)):return
    axis=selected[0]['axis']
    if any(abs(row['axis'].project(k)-axis.project(k))>.02*(r-x)*axis.scale
           for row in selected for k in (x,r)):return
    scale=plan['scale']*axis.scale
    marks=levels(frame,ledger,selected,scale)
    rects=set(frame['quads'])
    for row in selected:
        row['band']=band(row,marks,scale)
        axis=row.pop('axis')
        recovered=row.pop('recovered')
        row['regions']=[]
        for q in row.pop('boxes'):
            a,t,c,b=q
            labels={k:s for k,(box,s) in frame['labels'].items() if inside(q,centre(box))}
            refs=lambda expr: sorted(k for k,s in labels.items() if matches(expr,s))
            slots=[u for u in rects if a<u[0]<u[2]<c and t<u[1]<u[3]<b
                   and u[2]-u[0]>.5*(c-a) and u[3]-u[1]<.04*(b-t)]
            i=sum(centre(q)[0]>axis.project(m) for m in plan['seams'])
            row['regions'].append(dict(box=q,bay=plan['bays'][i],symbol=opening_symbol(frame,q),
                touch=refs(TOUCH),handles=refs(HANDLE),sliding_text=refs(SLIDE),repeated_slots=len(slots)>=4))
            if tuple(q) in recovered:row['regions'][-1]['basis']='adjacent_edges_and_symbol'
        del row['groups']
    return selected

def shelf_notes(frame,rows):
    # A leader must connect the callout to a unique registered zone.
    def cluster(point):
        x,y=point
        return {k:s for k,(box,s) in frame['labels'].items() if box[0]-10<=x<=box[2]+10
                and abs(centre(box)[1]-y)<6*(box[3]-box[1])}
    candidates=[]
    for a,b in frame['leaders']:
        for start,end in ((a,b),(b,a)):
            region=only(q for row in rows for q in row['regions'] if inside(q['box'],start))
            if not region or inside(region['box'],end):continue
            notes=cluster(end)
            if not any(matches(SHELF,s) for s in notes.values()):continue
            candidates.append((region,notes,start))
    hit=only(unique_leader_hits(candidates))
    if not hit:return
    region,notes,start=hit;facts={}
    for role,term in [('spacing',r'מרחק|spacing|шаг'),('stop_height',r'קנט עצירה|stop.edge|бортик')]:
        values=defaultdict(list)
        for ref,s in notes.items():
            if matches(term,s):
                for mm,_ in literals(s):
                    if mm>0:values[float(mm)].append(ref)
        if len(values)==1:
            mm,refs=next(iter(values.items()))
            facts[role]=dict(mm=mm,refs=sorted(refs))
    return dict(bay=region['bay'],target=list(start),refs=sorted(notes),specs=facts,
                angled_refs=sorted(k for k,t in notes.items() if matches(r'בזווית|angled|наклон',t)),
                groove_refs=sorted(k for k,t in notes.items() if matches(r'חריצים|groove|паз',t)))

def bind(z,views,aligned,accept,specs):
    claims=z['claims'];e=z['effective'];ids=e['elements']
    def claim(role):return only(k for k,q in claims.items() if q.get('component')==role)
    body=claim('cabinet')
    if not body or 'wall_registration' in z:return
    candidates=list(plans(z,views))
    plan=only(candidates) if candidates else only(named_enclosures(z,views))
    if not plan:return
    p=plan['view']
    if p not in claims[body]['views']:return
    def include(role,k):
        z['source_scope'][k]='make'
        claims[k].update(role=role,scope='make')
        ids[role]=k
    include('cabinet',body)
    z['casework']=dict(plan=plan)
    caption=plan['caption']
    if not e['source_facts']['item_title']:e['source_facts']['item_title']=[caption['text']]
    if 'chain' not in plan:
        e['unresolved'].append(dict(kind='unregistered_plan_dimensions'))
        return
    spans=z['vector_evidence']['spans']
    for k in plan['chain']:
        key='bay.'+k if k in plan['bays'] else 'margin.'+k
        accept(k,key,'width',basis='plan partition axes' if k in plan['bays'] else 'outer interval only')
    if plan['depth']:accept(plan['depth'],'cabinet','depth',basis='outer plan rectangle')
    e.setdefault('derived',{})['cabinet.body_span']=dict(mm=plan['body_mm'],refs=plan['bays'],method='adjacent_plan_spans')
    full=sum(spans[k]['mm'] for k in plan['chain'])
    e['derived']['item.plan_extent']=dict(mm=full,refs=plan['chain'],method='adjacent_plan_spans')
    layouts=[]
    for v,f in views.items():
        if z['roles'][v]!='elevation':continue
        from .label_alternatives import resolve
        filtered,decisions=resolve(f,lambda t:matches(SLIDE+'|'+HANDLE+'|'+TOUCH,t))
        rows=grid(filtered,plan,z['measurements'],anchor_labels=f['labels'])
        if rows:layouts.append((v,rows,decisions))
    if len(layouts)!=1:
        e['unresolved'].append(dict(kind='front_registration'));return
    v,rows,decisions=layouts[0]
    if decisions:z['label_choices']={v:decisions}
    aligned[p]=[v]
    data=z['casework'];data.update(elevation=v,rows=rows)
    regions=[q for row in rows for q in row['regions']]
    fronts=claim('fronts')
    by_shape=all(q['symbol'] for q in regions)
    # A registered closed outline can be present without a legible hinge mark.
    # Geometry is one group of visible regions. Neither the number of leaves
    # nor a material or opening mechanism is imported from the model's name.
    if fronts and v in claims[fronts]['views']:
        include('fronts',fronts)
        e['parents']['fronts']='cabinet'
        data['motion']='hinged_likely' if by_shape else 'unknown'
        for q in regions:
            if q['symbol'] and q['sliding_text']:
                q['opening_status']='conflicting'
        if any(q.get('opening_status')=='conflicting' for q in regions):
            data['motion']='unresolved'
        e['unresolved'].append(dict(kind='opening_mechanism',claim=fronts,
                                    conflicting_refs=sorted(k for q in regions for k in q['sliding_text'])))
        hardware=claim('handle')
        refs=sorted(k for q in regions for k in q['handles'])
        if hardware and refs and v in claims[hardware]['views']:
            claims[hardware]['scope']=z['source_scope'][hardware]='attribute_only'
            data['hardware']=dict(claim=hardware,refs=refs)
    else:e['unresolved'].append(dict(kind='unconfirmed_fronts'))
    from .interior_zones import locate
    from .general_resolution import has
    for role in ('drawers',):
        eid=ids.get(role)
        if not eid or v not in claims[eid]['views']:continue
        hits=locate(views[v],rows,lambda t:has(role,t),claims[eid]['references'])
        if not hits:
            e['unresolved'].append(dict(kind='interior_location',claim=eid))
            continue
        data.setdefault('interiors',{})[role]=hits
        e['parents'][role]='cabinet'
        if any(hit['unbound'] for hit in hits):
            e['unresolved'].append(dict(kind='interior_positions',claim=eid))
    shelves=claim('shelves')
    note=shelf_notes(views[v],rows)
    if shelves and note and v in claims[shelves]['views']:
        include('shelves',shelves)
        e['parents']['shelves']='cabinet'
        data['shelf_callout']=note
        for row in rows:
            if any(inside(q['box'],note['target']) for q in row['regions']):
                note['band']=row['band']
        for name,d in note['specs'].items():specs['shelves.'+name]=d
    # Disputed prose in raw requirements must not be used as canonical dimensions.
    data['validated_claims']=dict(body=body,fronts=ids.get('fronts'),shelves=ids.get('shelves'))

def check_ownership(z):
    """Reconstruct ownership independently of the dimension and ledger names."""
    from .lab import require
    data=z.get('casework',{})
    plan=data.get('plan',{})
    if not plan.get('chain'):return
    spans=z['vector_evidence']['spans']
    e=z['effective']
    def bound(key,owner,role):
        d=e['dimensions'].get(owner+'.'+role,{})
        require(d.get('refs')==[key] and d.get('mm')==spans[key]['mm'],'dimension assigned outside its physical boundary')
    x,t,r,b=plan['outline']
    for k in plan['chain']:
        s=spans[k]
        require(s['axis']=='x' and s['view']==plan['view'],'incorrect partition axis')
        interior=x<(s['lo']+s['hi'])/2<r
        require(interior==(k in plan['bays']),'incorrect body interval')
        bound(k,('bay.' if interior else 'margin.')+k,'width')
    if plan['depth']:
        k=plan['depth'];s=spans[k]
        require(s['axis']=='y' and s['view']==plan['view'] and x<s['line']<r
                and abs(s['lo']-t)<.35 and abs(s['hi']-b)<.35,'depth does not span enclosure')
        bound(k,'cabinet','depth')
    note=data.get('shelf_callout')
    if not note:
        require('shelves' not in e['elements'],'unlocated shelves')
        return
    hit=only((row,q) for row in data['rows'] for q in row['regions'] if inside(q['box'],note['target']))
    require(hit is not None,'ambiguous shelf target')
    row,q=hit
    edges=[row['regions'][0]['box'][0]]+[reg['box'][2] for reg in row['regions']]
    fit=fit_axis([x,*plan['seams'],r],edges,tolerance=.02)
    require(fit is not None,'unregistered shelf row')
    i=sum(centre(q['box'])[0]>fit.project(m) for m in plan['seams'])
    require(plan['bays'][i]==q['bay']==note['bay'] and row['band']==note.get('band'),'wrong shelf bay or level')

def spatial_links(g,data):
    plan=data['plan']
    if 'chain' not in plan:return
    g.node('cabinet',body_span=g.z['effective']['derived']['cabinet.body_span'])
    for key in plan['chain']:
        if key in plan['bays']:
            name='bay.'+key
            g.node(name,kind='axis_interval')
            g.link(name,'within_span','cabinet',[key],view=plan['view'])
        else:g.node('margin.'+key,kind='outer_interval',scope='review')
    if 'rows' not in data:return
    view=data['elevation']
    if 'fronts' in g.nodes:
        g.node('fronts',motion=data['motion'])
        g.link('fronts','on','cabinet',plan['bays'],view=view)
    for row in data['rows']:
        b=row['band']
        if not b:
            # Preserve relative vertical order without inventing floor levels.
            g.nodes['cabinet'].setdefault('relative_rows',[]).append(dict(
                view=view,unit='page_points',top=row['top'],bottom=row['bottom'],
                regions=row['regions'],status='height_unknown'))
            continue
        g.band(b['bottom_mm'],b['top_mm'],b['refs'],status=b['origin'],zone='cabinet',
               regions=row['regions'],view=view)
    for role,hits in data.get('interiors',{}).items():
        g.node(role,locations=hits)
        for hit in hits:
            g.link(role,'located_in','bay.'+hit['bay'],hit['refs'],view=view,row=hit['row'])
    if 'shelf_callout' in data:
        q=data['shelf_callout']
        g.link('shelves','located_in','bay.'+q['bay'],q['refs'],view=view)

def layer_links(physical,data,ids,occurrence):
    plan=data['plan']
    body=physical[ids['cabinet']]
    obs=occurrence('registered_bounds',plan['view'],plan['outline'],'page_points')
    body['resolved_bounds']=[obs]
    if 'rows' not in data:return
    v=data['elevation']
    if 'fronts' in ids:
        fronts=physical[ids['fronts']]
        fronts['parent']=ids['cabinet']
        fronts['resolved_bounds']=[occurrence('registered_bounds',v,q['box'],'page_points')
                                   for row in data['rows'] for q in row['regions']]
        if 'hardware' in data:
            attr=data['hardware']
            physical[attr['claim']]['parent']=ids['fronts']
            fronts.setdefault('attributes',[]).append(dict(role='handle',**attr))
    for role,hits in data.get('interiors',{}).items():
        obj=physical[ids[role]]
        obj['parent']=ids['cabinet']
        if not any(q['unbound'] for q in hits):
            obj['resolved_bounds']=[occurrence('registered_bounds',v,slot['box'],'page_points',
                                    refs=slot['refs'],bay=hit['bay'],row=hit['row'])
                                    for hit in hits for slot in hit['positions']]
    if 'shelf_callout' in data:
        physical[ids['shelves']]['parent']=ids['cabinet']
