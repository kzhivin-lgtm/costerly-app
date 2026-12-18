"""Relate measured endpoints to material boundaries. Outputs are evidence, never stock sizes."""
from itertools import combinations, pairwise
from . import lab
from .casework_resolution import only
from .general_resolution import has,TERMS
from .dimension_lines import chains

# PDF page points. Tolerate native coordinate rounding, not an extra skin.
EPS=.28
def close(a,b):return abs(a-b)<=EPS
def match(lookup,x):
    return only(i for i,pos in enumerate(lookup) if close(pos,x))

def contour(frame,width,depth):
    """Look across one registered plan bay. Each outline needs two parallel runs
    crossing the witness line and a return joining those same endpoints.
    """
    x=depth['line'];l=width['lo'];r=width['hi'];w=r-l
    if not l<x<r:return
    edges=list(frame['edges'])
    for a,b,c,d in frame['quads']:
        edges.extend([(a,b,c,b),(a,d,c,d),(a,b,a,d),(c,b,c,d)])
    long=[(a,(b+d)/2,c) for a,b,c,d in edges if close(b,d) and a<x<c and
          c-a>.6*w and a>=l-EPS and c<=r+EPS]
    outlines=set()
    for a,b,c,d in edges:
        if not close(a,c) or d-b<=EPS or min(abs(a-l),abs(a-r))>EPS:continue
        sides=[(p,q) for p,y,q in long if (close(p,a) or close(q,a)) and close(y,b)]
        if any((close(p,a) or close(q,a)) and close(y,d) and any(
               close(p,u) and close(q,t) for u,t in sides) for p,y,q in long):
            outlines.add((b,d))
    pairs=set()
    for (a,d),(b,c) in combinations(sorted(outlines),2):
        if min(b-a,d-c,c-b)<=2*EPS:continue
        if max(b-a,d-c)>.2*(d-a):continue
        edges4=(a,b,c,d)
        if all(match(edges4,depth[k]) is not None for k in ('lo','hi')):pairs.add(edges4)
    return only(pairs)

def section_faces(frame,points):
    """Two aligned outer boards and at least one member spanning their inner faces."""
    if len(points)!=4:return
    a,b,c,d=points
    if min(b-a,c-b,d-c)<=2*EPS:return
    rects=set(frame['quads'])
    def boards(lo,hi):
        return [q for q in rects if close(q[0],lo) and close(q[2],hi) and q[3]-q[1]>2*(hi-lo)]
    combos=[]
    for left in boards(a,b):
        for right in boards(c,d):
            if not all(close(left[n],right[n]) for n in (1,3)):continue
            if any(close(x,b) and close(y,c) and left[1]<=top<bot<=left[3] for x,top,y,bot in rects):
                combos.append((left,right))
    return only(combos)

def section_chain(frame,spans,keys):
    if len(keys)!=3 or len(set(keys))!=len(keys):return
    seq=[spans[k] for k in keys]
    if any(s['projection']!='section' or s['axis']!='x' or s['mm']<=0 for s in seq):return
    if len({(s['view'],s['line']) for s in seq})!=1:return
    if not all(close(a['hi'],b['lo']) for a,b in pairwise(seq)):return
    points=[seq[0]['lo']]+[s['hi'] for s in seq]
    faces=section_faces(frame,points)
    if not faces:return
    mm=[s['mm'] for s in seq]
    scales=[(s['hi']-s['lo'])/s['mm'] for s in seq]
    return dict(view=seq[0]['view'],edges=points,boards=list(map(list,faces)),refs=keys,
                intervals_mm=mm,overall_mm=sum(mm),units_per_mm=[round(x,4) for x in scales],
                uniform_scale=max(scales)/min(scales)<=1.06)

def compare(edges,depth,section):
    """Outer, inner and mixed intervals stay distinct even when numbers coincide."""
    i,j=[match(edges,depth[k]) for k in ('lo','hi')]
    if i is None or j is None or j<=i:return dict(status='boundaries_unknown')
    names=['outer_a','inner_a','inner_b','outer_b']
    values=section['intervals_mm']
    whole=(i,j)==(0,3)
    kind='overall' if whole else 'clear' if (i,j)==(1,2) else 'layer' if j==i+1 else 'partial'
    # A partial measurement needs independently registered facing to choose one side.
    possible={sum(values[i:j]),sum(list(reversed(values))[i:j])}
    consistent=len(possible)==1 and depth['mm'] in possible
    if len(possible)>1:status='direction_unconfirmed'
    elif not consistent:status='same_boundaries_conflict'
    elif whole:status='agreement'
    else:status='different_boundaries'
    return dict(status=status,interval=kind,plan_edges=[names[i],names[j]],plan_mm=depth['mm'],
                comparable_section_mm=sorted(possible),section_overall_mm=sum(values))

def plan_controls(width,depth,edges,spans):
    # Independent scale from the same bay. Check against another dimension parallel
    # to the contested one where that dimension shares the very same witness line.
    scale=(width['hi']-width['lo'])/width['mm']
    adjacent=[(k,s) for k,s in spans.items() if s['view']==depth['view'] and s['axis']==depth['axis']
              and close(s['line'],depth['line']) and
              (close(s['hi'],depth['lo']) or close(s['lo'],depth['hi']))]
    intervals=[round((b-a)/scale,1) for a,b in pairwise(edges)]
    outer=round((edges[-1]-edges[0])/scale,1)
    agrees=all(abs((s['hi']-s['lo'])/s['mm']/scale-1)<.03 for _,s in adjacent)
    return dict(origin='geometry',status='diagnostic_only',independent_scale=round(scale,6),
                adjacent_refs=[k for k,_ in adjacent],adjacent_scale_agrees=agrees if adjacent else None,
                intervals_mm=intervals,outer_mm=outer,
                measured_span_agrees=abs((depth['hi']-depth['lo'])/scale/depth['mm']-1)<.03)

def check_depth(z,views,issue):
    spans=z['vector_evidence']['spans']
    keys=issue['section_refs']
    p=only(issue['plan_refs'])
    result=dict(status='boundaries_unknown',plan_refs=issue['plan_refs'],section_refs=keys,approved_mm=None)
    if not p or not keys:return result
    d=spans[p]
    if d['projection']!='plan_view' or d['axis']!='y':return result
    owner=z['measurements'][p].get('owner')
    if owner not in TERMS:return result
    dims=z['effective']['dimensions']
    name=owner+'.depth'
    result['target']=name
    if p not in dims.get(name,{}).get('refs',[]):return result
    w=only(k for k in dims.get(owner+'.width',{}).get('refs',[]) if spans[k]['view']==d['view'] and spans[k]['axis']=='x')
    if not w:return result
    sec=section_chain(views[spans[keys[0]]['view']],spans,keys)
    if not sec:return result
    captions=[k for k,(_,t) in views[sec['view']]['labels'].items()
              if k not in z['weak_ocr'] and has(owner,t)]
    if not captions:return result
    sec['owner_refs']=sorted(captions)
    result['section']=sec
    # Check that the section belongs to this body: the labelled section must
    # also share a vertically dimensioned face with the registered elevation.
    hkeys=dims.get(owner+'.height',{}).get('refs',[])
    cross=only(k for k in hkeys if spans[k]['view']==sec['view'] and
               all(close(spans[k][edge],sec['boards'][0][idx]) for edge,idx in [('lo',1),('hi',3)]))
    elevations=z['registration'].get(d['view'],[])
    if not cross or not any(spans[k]['view'] in elevations for k in hkeys):return result
    sec['height_ref']=cross
    sec['height_scale']=round((spans[cross]['hi']-spans[cross]['lo'])/spans[cross]['mm'],4)
    # Check the long centre interval against the parallel outside layers, allowing for
    # drawing quantization on the short witness pairs. Never rescale the stated sizes.
    left,core,right=sec['units_per_mm']
    sec['centre_scale_outlier']=(abs(left/right-1)<.06 and
        all(abs(core/x-1)>.1 for x in (left,right,sec['height_scale'])) and
        abs(sec['height_scale']/((left+right)/2)-1)<.08)
    edges=contour(views[d['view']],spans[w],d)
    if not edges:return result
    result.update(compare(edges,d,sec))
    result['plan']=dict(view=d['view'],width_ref=w,edges=list(edges),
                        control=plan_controls(spans[w],d,edges,spans))
    return result

def nested_sizes(spatial):
    """An enclosing span and a projected object are not additive. Width
    difference alone supplies neither a left offset nor a right one.
    """
    zones=spatial['zones']
    out=[]
    for q in spatial['relations']:
        if q['relation']!='within_span':continue
        inner,outer=(zones[k].get('width') for k in (q['a'],q['b']))
        if not (inner and outer):continue
        delta=outer['mm']-inner['mm']
        out.append(dict(view=q['view'],outer=q['b'],inner=q['a'],outer_mm=outer['mm'],inner_mm=inner['mm'],
                        refs=q['refs'],status='nested' if delta>=0 else 'inconsistent',
                        residual_mm=delta if delta>=0 else None,offset_mm=None))
    return out

def plan_extents(z):
    """Use the existing scaled observations. Keep case, front and residual
    widths in separate coordinate frames, with a witness at each end."""
    index=z['effective'].get('dimension_sources',{})
    geom=index.get('geometry',{})
    plans=z.get('vector_evidence',{}).get('plans',{})
    observations=[]
    for name,d in geom.items():
        if d.get('method')!='scaled_vector':continue
        for ob in d['observations']:
            v=ob['view'];a,b=ob['endpoints']
            if v in plans:
                f=plans[v]
                bounds={'limit_start':f['span']['lo'],'body_start':f['boxes'][0][0],
                        'body_end':f['boxes'][-1][2],'limit_end':f['span']['hi']}
            else:
                front=z['vector_evidence'].get('front')
                if not front:continue
                bounds={'front_edge_'+str(i):x for i,x in enumerate([front['boxes'][0][0]]+[t[2] for t in front['boxes']])}
            edges=[sorted(k for k,x in bounds.items() if close(x,end)) for end in (a,b)]
            if not all(edges):continue
            observations.append(dict(target=name,view=v,edges=edges,endpoints=[a,b],origin='geometry',
                                     status='approximate',mm=ob['mm'],scale_ref=ob['scale_ref']))
    return sorted(observations,key=lambda t:(t['target'],t['view']))

def surface_spans(spatial):
    """Adjacent or nested intervals retain their own endpoints and source views."""
    items=[]
    for axis in spatial['projection_intervals']:
        for s in axis['intervals']:
            zone=s['zone']
            q=spatial['zones'][zone]
            role=s.get('role','width' if axis['axis']=='x' else 'height')
            size=q.get(role)
            if not size or not set(size['refs']).intersection(s['refs']):continue
            items.append(dict(view=axis['view'],zone=zone,axis=axis['axis'],unit=axis['unit'],
                       endpoints=[s['start'],s['end']],mm=size['mm'],refs=s['refs'],
                       kind=q.get('kind','zone_extent'),origin='explicit',
                       **({'role':role} if 'role' in s else {})))
    return items

def candidate_pairs(z):
    # Audit geometry even when the original numbers happen to agree.
    spans=z['vector_evidence']['spans']
    seen=set()
    for issue in z['effective']['unresolved']:
        if issue['kind']=='section_vs_plan':
            seen.add(tuple(issue['section_refs']))
            yield issue
    for line in chains(spans):
        if len(line)!=3 or tuple(line) in seen:continue
        a=spans[line[0]]
        if a['projection']!='section' or a['axis']!='x':continue
        for name,d in z['effective']['dimensions'].items():
            if d['role']=='depth':
                yield dict(section_refs=line,plan_refs=d['refs'])

def analyze(z,spatial,views=None):
    lab.require(spatial['source']==z['source'] and not z['ready_for_blocks'],'wrong boundary evidence')
    comparisons=[]
    if z.get('profile')=='general':
        for issue in candidate_pairs(z):
            comp=check_depth(z,views,issue)
            if comp['status']=='boundaries_unknown' and not issue.get('kind'):continue
            if comp['status']=='same_boundaries_conflict':
                proof=comp['plan']['control']
                if proof['adjacent_scale_agrees'] and proof['measured_span_agrees'] and comp['section']['centre_scale_outlier']:
                    comp['better_supported']='plan'
            comparisons.append(comp)
    return dict(source=z['source'],item=spatial['item'],comparisons=comparisons,
                measured=surface_spans(spatial),nested=nested_sizes(spatial),scaled=plan_extents(z),
                ready_for_blocks=False,release_to_estimate=False)
