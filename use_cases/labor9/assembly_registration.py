"""Multi-wall registration. All coordinates are local to verified, oriented crops."""
from collections import defaultdict
from itertools import pairwise
import re
from . import lab
from .casework_resolution import only,centre
from .dimension_lines import chains
from .view_registration import fit_axis
from .wall_zones import inside
from .assembly_scope import assign,promote,feature

def bounds(boxes):
    return [min(q[0] for q in boxes),min(q[1] for q in boxes),
            max(q[2] for q in boxes),max(q[3] for q in boxes)]

def extent(frame,box):
    a,t,b,u=frame['clip']
    return [a+(b-a)*box[0]/1000,t+(u-t)*box[1]/1000,
            a+(b-a)*box[2]/1000,t+(u-t)*box[3]/1000]

def across(s,q,axis,tol):
    return abs(q[axis]-s['lo'])<tol and abs(q[axis+2]-s['hi'])<tol

def plane_runs(frame,spans):
    # Use physical endpoints on two axes. Do not assume plan x means width.
    for line in chains(spans):
        if len(line)<2:continue
        axis='xy'.index(spans[line[0]]['axis']);cross=1-axis
        for depth,d in spans.items():
            if d['axis']==spans[line[0]]['axis']:continue
            matched=[]
            for k in line:
                s=spans[k]
                boxes=[q for q in set(frame['quads']) if across(s,q,axis,1) and across(d,q,cross,.45)]
                if len(boxes)==1:matched.append((k,boxes[0]))
            if len(matched)<2:continue
            keys=[k for k,q in matched]
            i=line.index(keys[0])
            if line[i:i+len(keys)]!=keys:continue
            outline=bounds([q for k,q in matched])
            if not outline[axis]<=d['line']<=outline[axis+2]:continue
            # Parallel witness chains on opposite sides can share several
            # breakpoints. A distant chain is not evidence for this carcass.
            offset=spans[keys[0]]['line']
            if not d['lo']-.8*(d['hi']-d['lo'])<=offset<=d['hi']+.8*(d['hi']-d['lo']):continue
            scale=(d['hi']-d['lo'])/d['mm']
            if any(abs((spans[k]['hi']-spans[k]['lo'])/spans[k]['mm']/scale-1)>.04 for k in keys):continue
            labels={}
            for k,q in matched:
                labels[k]={}
                for ref,(b,t) in frame['labels'].items():
                    if not inside(q,centre(b)):continue
                    for role in ('hanging','shelves','drawers','open_cells'):
                        if feature(role,t):labels[k].setdefault(role,[]).append(ref)
            if not any(labels.values()):continue
            yield dict(box=outline,axis=axis,depth=depth,refs=keys,labels=labels,
                       boxes=[list(q) for k,q in matched],extent_refs=line)

def arrows(frame,box,axis):
    normal=1-axis
    for tip,direction,sign in frame['arrow_heads']:
        if normal!=direction or not box[axis]<tip[axis]<box[axis+2]:continue
        if (sign<0 and tip[normal]<=box[normal+2]) or (sign>0 and tip[normal]>=box[normal]):continue
        yield dict(tip=list(tip),axis=direction,sign=sign)

def mark_for(arrow,frame,labels,view,marks):
    # A weak OCR reading can support the letter of an existing arrow but
    # cannot establish geometric alignment. Ignore off-axis duplicate text.
    tip=arrow['tip'];axis=1-arrow['axis']
    size=frame['clip'][axis+2]-frame['clip'][axis]
    refs=defaultdict(list)
    for k,v,b,t in labels:
        if v!=view:continue
        pos=centre(extent(frame,b))
        if abs(pos[axis]-tip[axis])>.04*size:continue
        if (pos[1-axis]-tip[1-axis])*arrow['sign']>2:continue
        # Off-axis OCR can be displaced along the arrow. Prefer the nearest
        # text behind its tip if two opposite arrows share a section line.
        for letter in set(marks.values()):
            if re.fullmatch(r'[◁▷△<>\d\s]*'+re.escape(letter)+r'[◁▷△<>\s]*',t.strip(),re.I):
                refs[letter].append((abs(pos[1-axis]-tip[1-axis]),k))
    if not refs:return
    best=min(min(pairs)[0] for pairs in refs.values())
    mark=only(k for k,pairs in refs.items() if min(pairs)[0]<=best+2)
    if mark:return dict(letter=mark,refs=sorted(k for dist,k in refs[mark] if dist<=best+2))

def elevation_rows(frame,source,flip):
    # A horizontal separator must touch a row above AND a row below.
    # Check plan partitions against the independently drawn vertical breaks.
    rects=set(frame['quads'])
    for l,t,r,b in sorted(rects):
        w=r-l
        if not 0<b-t<.12*w:continue
        def tall(q):return q[0]>=l-.4 and q[2]<=r+.4 and q[3]-q[1]>.12*w and q[2]-q[0]>.04*w
        above=[q for q in rects if tall(q) and abs(q[3]-t)<.35]
        below=[q for q in rects if tall(q) and abs(q[1]-b)<.35]
        if not above or not below:continue
        if any(bounds(row)[2]-bounds(row)[0]<.6*w for row in (above,below)):continue
        edges=sorted({l,r}|{x for q in above+below for x in q[::2] if l<=x<=r})
        fit=fit_axis(source,edges,flip=flip,tolerance=.017)
        if not fit:continue
        # Do not infer a number of doors from unlabelled polygons.
        rows=[[l,min(q[1] for q in above),r,t],[l,b,r,max(q[3] for q in below)]]
        evidence=[]
        for i,box in enumerate(rows):
            features=defaultdict(list)
            for ref,(q,text) in frame['labels'].items():
                if inside(box,centre(q)):
                    for role in ('paint','glass','shelves','hanging','open_cells','drawers','lighting'):
                        if feature(role,text):features[role].append(ref)
            evidence.append(dict(box=box,features=dict(features)))
        if not all(row['features'] for row in evidence):continue
        yield dict(rows=evidence,mirrored=flip,error=round(fit.error,6),
                   projected_edges=[round(fit.project(x),3) for x in source])

def drawer_grids(frame,spans):
    # Each printed interval must match a row of adjacent, individually
    # labelled drawer contours. Count contours, not overlapping OCR readings.
    for keys in chains(spans):
        if len(keys)<2 or spans[keys[0]]['axis']!='y':continue
        rows=[]
        for k in keys:
            cells=[]
            for q in sorted(set(frame['quads'])):
                if not across(spans[k],q,1,.35):continue
                refs=[ref for ref,(b,t) in frame['labels'].items() if inside(q,centre(b)) and feature('drawers',t)]
                if refs:cells.append(dict(box=list(q),refs=sorted(refs)))
            if not cells or any(abs(a['box'][2]-b['box'][0])>.35 for a,b in pairwise(cells)):break
            if not cells[0]['box'][0]<=spans[k]['line']<=cells[-1]['box'][2]:break
            rows.append(dict(ref=k,positions=cells))
        if len(rows)!=len(keys):continue
        edges=[r['positions'][0]['box'][0] for r in rows]
        if max(edges)-min(edges)>.35:continue
        columns=[q['box'][2] for q in rows[0]['positions']]
        if any([q['box'][2] for q in r['positions']]!=columns for r in rows):continue
        yield dict(rows=rows,edges=[edges[0],*columns])

def cross_spans(plan,spans,grid,frame):
    # Match the transverse dimension chain to a labelled counter, even if
    # a narrow end gap or adjacent depth is part of the same printed chain.
    count=len(grid['edges'])-1
    if count<2:return
    for keys in chains(spans):
        for j in range(len(keys)-count+1):
            ks=keys[j:j+count]
            axis='xy'.index(spans[ks[0]]['axis'])
            src=[spans[ks[0]]['lo']]+[spans[k]['hi'] for k in ks]
            for box in set(frame['quads']):
                if not box[axis]<=src[0]<src[-1]<=box[axis+2]:continue
                if box[axis+2]-box[axis]>1.1*(src[-1]-src[0]):continue
                refs=[k for k,(b,t) in frame['labels'].items() if inside(box,centre(b))
                      and (feature('worktop',t) or feature('drawers',t))]
                if not refs:continue
                arrow=only(arrows(frame,box,axis))
                if not arrow:continue
                flip=arrow['sign']<0 if axis==1 else arrow['sign']>0
                fit=fit_axis(src,grid['edges'],flip=flip)
                if fit:yield dict(box=list(box),refs=ks,axis=axis,arrow=arrow,callouts=sorted(refs),
                                  mirrored=flip,error=round(fit.error,6))

def agree(ass,mark,v):
    hint=ass['marks'].get(v)
    return not (hint and mark and hint!=mark['letter'])

def level_refs(frame,ledger,rows):
    # A second elevation may carry an independent observation of the same
    # reference level. Do not turn an absolute elevation into cabinet height.
    refs=[]
    for k,(b,t,n) in frame['readings'].items():
        if not n or ledger[k]['status'] not in ('unresolved','confirmed'):continue
        if not any(q.get('role')=='datum' and q.get('mm')==n for q in ledger.values()):continue
        h=b[3]-b[1]
        arrows=[pt for pt,axis,sign in frame['arrow_heads'] if axis==1 and sign<0 and
                b[0]-h<=pt[0]<=b[2]+h and 0<b[1]-pt[1]<2*h and abs(pt[1]-rows[0]['box'][1])<h]
        if len(arrows)==1:
            ledger[k]=dict(status='confirmed',role='datum',mm=n)
            refs.append(k)
    return sorted(refs)

def bind(z,views,accept,aligned):
    ass=z['assembly'];e=z['effective'];z['specifications']={}
    assign(z,views)
    spans=z['vector_evidence']['spans'];review=e['unresolved']
    proposals=ass['proposals']
    def subset(v):return {k:s for k,s in spans.items() if s['view']==v}
    def claims(family,v):
        return [(k,q) for k,q in proposals.items() if q['family']==family and
                q['original']=='make' and not q['held'] and v in z['claims'][k]['views']]
    def on_plan(key,v,box):
        return any(q['view']==v and inside(extent(views[v],q['box']),centre(box))
                   for q in proposals[key]['regions'])
    def mark(d,p):
        marks=ass['marks'] or {t:t for _,v,_,t in ass['plan_labels'] if v==p and len(t)==1 and t.isalpha()}
        return mark_for(d['arrow'],views[p],ass['plan_labels'],p,marks)
    def dimension(k,owner,role):
        lab.require(z['measurements'][k]['status']=='unresolved','reused measurement')
        accept(k,owner,role,basis='registered assembly interval')
    def total(name,keys):
        e.setdefault('derived',{})[name]=dict(mm=sum(spans[k]['mm'] for k in keys),refs=keys,method='adjacent_plan_spans')
    runs=ass['runs']={}
    if 'equipment' in ass:
        from .mixed_casework import register
        return register(z,views,accept)
    elevations=[v for v in views if z['roles'][v]=='elevation']
    used=set()
    for p,f in views.items():
        if z['roles'][p]!='plan_view':continue
        candidates=list(plane_runs(f,subset(p)))
        for d in candidates:
            eid=only(k for k,q in claims('wardrobe',p) if on_plan(k,p,d['box']))
            if not eid or sum(on_plan(eid,p,x['box']) for x in candidates)!=1:continue
            if any(k in used for k in [*d['refs'],d['depth']]):continue
            key=promote(z,eid,'measured_plan_bays')
            d['plan']=p;runs[key]=d
            used.update([*d['refs'],d['depth']])
            dimension(d['depth'],key,'depth')
            for k in d['refs']:dimension(k,key+'.bay.'+k,'width')
            total(key+'.run_span',d['refs'])
            d['outside']=[k for k in d['extent_refs'] if k not in d['refs']]
            d['arrow']=only(arrows(f,d['box'],d['axis']))
            if not d['arrow']:
                review.append(dict(kind='missing_or_ambiguous_direction',owner=key));continue
            d['mark']=mark(d,p)
            flip=d['arrow']['sign']<0 if d['axis']==1 else d['arrow']['sign']>0
            src=[spans[d['refs'][0]]['lo']]+[spans[k]['hi'] for k in d['refs']]
            options=[(v,row) for v in elevations for row in elevation_rows(views[v],src,flip)
                     if agree(ass,d['mark'],v) and v in z['claims'][eid]['views']]
            pair=only(options)
            if not pair:
                review.append(dict(kind='unmatched_elevation',owner=key));continue
            v,row=pair
            d.update(elevation=v,**row)
        for v in elevations:
            for grid in drawer_grids(views[v],subset(v)):
                # Retain the drawer evidence even when no transverse link is provable.
                eid=only(k for k,q in claims('dresser',v))
                if not eid:continue
                key=promote(z,eid,'labelled_drawer_grid')
                ass.setdefault('drawer_grids',[]).append(dict(owner=key,view=v,**grid))
                for row in grid['rows']:
                    k=row['ref']
                    if k not in used:
                        dimension(k,key+'.row.'+k,'height')
                        used.add(k)
                d=only(cross_spans(p,subset(p),grid,f))
                if not d or not on_plan(eid,p,d['box']) or used.intersection(d['refs']):continue
                d['mark']=mark(d,p)
                if not agree(ass,d['mark'],v):continue
                if key in runs:continue
                d.update(plan=p,elevation=v,drawer_rows=grid['rows'])
                runs[key]=d
                for k in d['refs']:dimension(k,key+'.bay.'+k,'width')
                used.update(d['refs'])
                total(key+'.run_span',d['refs'])
    # No elevation may be silently consumed by two competing plan runs.
    for key,d in runs.items():
        if 'elevation' not in d:continue
        v=d['elevation']
        if sum(q.get('elevation')==v for q in runs.values())>1:
            review.append(dict(kind='ambiguous_elevation_owner',owner=key))
            continue
        d['registered']=True
        aligned.setdefault(d['plan'],[]).append(v)
        if 'rows' in d:
            d['datums']=level_refs(views[v],z['measurements'],d['rows'])
            # An end bay can also be visible in a transverse elevation.
            # Never count a second tower on the strength of a second view.
            for j,k in enumerate(d['refs']):
                lo,hi=sorted(d['projected_edges'][j:j+2])
                local={ref:t for ref,(b,t) in views[v]['labels'].items() if lo<=centre(b)[0]<=hi}
                d['labels'][k]['elevation_refs']=sorted(ref for ref,t in local.items()
                    if any(feature(role,t) for role in ('shelves','hanging','open_cells','drawers')))
    for k,d in proposals.items():
        if d['family']=='fronts' and d['refs']:
            if any(set(d['refs']).intersection(ref for row in run.get('rows',[])
                       for refs in row['features'].values() for ref in refs)
                   for run in runs.values() if run.get('registered') and run['elevation'] in z['claims'][k]['views']):
                promote(z,k,'registered_finish_zone')
                review.append(dict(kind='opening_mechanism',claim=k))
        if d['family']=='tower' and k in e['pending_elements']:
            e['pending_elements'][k]['reason']='check_shared_corner_before_counting'
        if d['family']=='ladder' and d['refs']:
            review.append(dict(kind='equipment_quantity_and_supply',claim=k))
    for v in elevations:
        if not any(v in matched for matched in aligned.values()):
            review.append(dict(kind='unlinked_elevation',view=v))
    z['registration']=aligned
    return z

def projection_axes(z):
    """Parallel plan chains can share y coordinates without sharing owners.
    Keep each witness line independent and preserve the physical role."""
    spans=z['vector_evidence']['spans']
    groups=defaultdict(list)
    for d in z['effective']['dimensions'].values():
        for ref in d['refs']:
            # An OCR specification has no vector endpoints.
            if ref not in spans and d.get("evidence_method") in ("signed_axes","dimensioned_section"):
                continue
            s=spans[ref]
            groups[s['view'],s['axis'],s['line']].append(dict(
                start=s['lo'],end=s['hi'],zone=d['owner'],role=d['role'],refs=[ref]))
    for (view,axis,line),items in sorted(groups.items()):
        yield dict(view=view,axis=axis,line=line,unit='page_points',
                   intervals=sorted(items,key=lambda x:x['start']))

def spatial_links(g):
    ass=g.z['assembly'];e=g.z['effective']
    for key,d in ass['runs'].items():
        total=e['derived'][key+'.run_span']
        g.node(key,run_span=total,plan=d['plan'])
        g.runs.append(dict(view=d['plan'],owner=key,axis='xy'[d['axis']],span_mm=total['mm'],
                           refs=total['refs'],zones=[key+'.bay.'+k for k in d['refs']],status='drawing_extent_only'))
        for k in d['refs']:
            bay=key+'.bay.'+k
            g.node(bay,kind='axis_interval',observations=d.get('labels',{}).get(k,{}))
            g.link(bay,'within_span',key,[k],view=d['plan'])
        if not d.get('registered'):continue
        v=d['elevation']
        g.node(key,elevation=v,mark=d['mark'])
        if 'rows' in d:
            g.node(key,relative_rows=d['rows'],datum_refs=d['datums'])
            for i,row in enumerate(d['rows']):
                for role,refs in row['features'].items():
                    for eid,q in ass['proposals'].items():
                        target=q['key']
                        if target not in g.nodes:continue
                        if role==q['family'] or role in q['properties']:
                            g.link(target,'observed_in',key,refs,view=v,row=i)
        for row in d.get('drawer_rows',[]):
            k=row['ref']
            name=key+'.row.'+k
            g.node(name,positions=row['positions'])
            g.link(name,'within_span',key,[k],view=v)
            for q in ass['proposals'].values():
                if q['family']=='drawers' and q['key'] in g.nodes:
                    g.link(q['key'],'observed_in',name,[r for cell in row['positions'] for r in cell['refs']],view=v)
    if 'equipment' in ass:
        from .mixed_casework import link
        link(g)
    for k,item in e['pending_elements'].items():
        g.review.append(dict(claim=k,**item))

def validate(z):
    e=z['effective'];ass=z['assembly'];spans=z['vector_evidence']['spans']
    if 'equipment' in ass:
        from .mixed_casework import check
        check(z)
    assigned=set()
    views=set()
    for key,d in ass['runs'].items():
        lab.require(key in e['elements'] and key not in assigned,'unknown assembly')
        assigned.add(key)
        if d.get('registered'):
            lab.require(d['elevation'] in z['registration'][d['plan']] and
                        agree(ass,d['mark'],d['elevation']),'invalid elevation mark')
        if d.get('registered'):
            lab.require((d.get('derived_parent') or d['elevation'] in z['claims'][e['elements'][key]]['views']) and d['elevation'] not in views,
                        'assembly disagrees with view')
            views.add(d['elevation'])
        if 'depth' in d:
            depth=spans[d['depth']]
            lab.require(across(depth,d['box'],1-d['axis'],.45) and
                        e['dimensions'][key+'.depth']['refs']==[d['depth']],'foreign depth')
        for i,k in enumerate(d['refs']):
            lab.require(spans[k]['view']==d['plan'] and e['dimensions'][key+'.bay.'+k+'.width']['refs']==[k],
                        'foreign plan interval')
            if 'boxes' in d:lab.require(across(spans[k],d['boxes'][i],d['axis'],1),'wrong bay')
        lab.require(e['derived'][key+'.run_span']['refs']==d['refs'],'wrong span owner')
    for grid in ass.get('drawer_grids',[]):
        for row in grid['rows']:
            k=row['ref'];s=spans[k]
            lab.require(s['view']==grid['view'] and all(across(s,q['box'],1,.35) for q in row['positions'])
                        and e['dimensions'][grid['owner']+'.row.'+k+'.height']['refs']==[k],'wrong drawer row')
    lab.require(not set(e['pending_elements']).intersection(e['elements'].values()),'duplicate scope')
