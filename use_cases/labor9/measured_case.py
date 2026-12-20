"""Register one measured case and individually labelled leaves in the same elevation."""
import re
from itertools import pairwise
from .casework_resolution import only, centre
from .drawing_evidence import usable
from .role_evidence import identity_class
from .source_requirements import NEG, UNCERTAIN, ALT, hook_caption
from tools.estimation_casework_geometry import cabinet_specification_depth

DOOR = r'\b(?:door|дверь|דלת)\b'
HINGE = r'\b(?:hinges?|петл\w*|צירים|ציר)\b'


def depth_note(notes, pages):
    requirements = []
    for i, text in enumerate(notes):
        prefix = re.match(r'^p(\d+)\s+', text)
        if not prefix or int(prefix[1]) not in pages:
            continue
        quote = text[prefix.end():]
        if re.search(NEG+'|'+UNCERTAIN+'|'+ALT, quote, re.I):
            continue
        requirements.append(dict(kind='dimension', polarity='required', quote=quote,
                                 source_ref=f'sheet.{i}:p{prefix[1]}:note'))
    return cabinet_specification_depth(requirements, pages)


def _depth(obj,role,page):
    if not any(d['owner']==role and d['role']=='depth' for d in obj.e['dimensions'].values()):
        note = depth_note(obj.ev['sheet_text'],{page})
        if note:
            refs = [s['source_id'].split(':')[0] for s in note['sources']]
            if obj.bind(role,'depth',note['value_mm'],refs,'cabinet_depth_note'):
                obj.e['dimensions'][role+'.depth']['page']=page


def _dimensioned_body(obj, views, eid, role):
    """An outer rectangle with two separate aligned dimension lines can establish
    a case even without doors. Ignore inner frames and ambiguous projections."""
    if (obj.ids or obj.e['dimensions'] or obj.records[eid].get('purpose')!='confirmed'
            or obj.records[eid].get('existence')!='confirmed'):
        return
    matches = []
    for v,view in views.items():
        region = obj.box(eid,v)
        if not region or obj.z['roles'][v]!='elevation' or not view.get('lines'):
            continue
        x,y,r,b = view['clip']
        cx,cy = centre(region)
        for rect in set(map(tuple,view.get('quads',[]))):
            l,t,u,d = rect
            if not (l<x+cx*(r-x)/1000<u and t<y+cy*(b-y)/1000<d):
                continue
            if not (l<u and t<d and any(l<=a<c<=u and t<=h<j<=d and (a,h,c,j)!=rect
                                     for a,h,c,j in view['quads'])):
                continue
            refs = []
            for axis,rx in enumerate((r'width|ширин|רוחב',r'height|высот|גובה')):
                start,end = rect[axis::2]
                transverse = 1-axis
                lines = [q[transverse] for q in view['lines'] if
                         abs(q[transverse]-q[transverse+2])<.4 and
                         abs(min(q[axis::2])-start)<.6 and abs(max(q[axis::2])-end)<.6 and
                         not rect[transverse]<=q[transverse]<=rect[transverse+2]]
                key = only(k for k,(box,_,mm) in view.get('readings',{}).items()
                    if box and mm and mm>0 and k in obj.proposals and obj.proposals[k]['element']==eid
                    and obj.proposals[k]['status']=='usable' and obj.ledger[k]['status']=='unresolved'
                    and re.search(rx,obj.proposals[k]['role'],re.I)
                    and abs(centre(box)[axis]-(start+end)/2)<.12*(end-start)
                    and any(abs(centre(box)[transverse]-line)<2*min(box[2]-box[0],box[3]-box[1])
                            for line in lines))
                if key:
                    refs.append(key)
            if len(set(refs))==2 and abs((u-l)/(d-t)*obj.read[refs[1]][3]/obj.read[refs[0]][3]-1)<.025:
                matches.append((v,refs))
    if len(matches)==1 and obj.promote(eid,role):
        v,refs = matches[0]
        for axis,k in zip(('width','height'),refs):
            obj.bind(role,axis,obj.read[k][3],[k],'aligned_case_dimensions')
        _depth(obj,role,views[v]['page'])


def register(obj, views):
    owners = [k for k,r in obj.records.items() if r['family'] in ('storage','cabinet')
              and r['scope'] in ('make','review')]
    eid = only(owners)
    if not eid or not usable(obj.records[eid]) or obj.facts.get('cells'):
        return
    roles = [k for k,x in obj.ids.items() if x==eid]
    if len(roles)>1:
        return
    role = only(roles) or obj.records[eid]['family']
    pages = {views[r['view']]['page'] for r in obj.elements[eid]['regions'] if r['view'] in views}
    if roles and len(pages)==1 and all(role+'.'+a in obj.e['dimensions'] for a in ('width','height')):
        _depth(obj,role,only(pages))
    spans = obj.z['vector_evidence']['spans']
    # Interior and exterior are often both elevations. Only the exterior
    # carries the labelled door row validated below. Never pool their spans.
    v = only(v for v in views if obj.z['roles'][v]=='elevation' and obj.box(eid,v)
             and obj.matches(v,DOOR) and any(s['view']==v for s in spans.values()))
    if not v:
        _dimensioned_body(obj,views,eid,role)
        return
    local = {k:s for k,s in spans.items() if s['view']==v and s.get('mm',0)>0
             and (obj.ledger[k]['status']=='unresolved' or
                  (obj.ledger[k]['status']=='confirmed' and obj.ledger[k].get('owner')==role
                   and obj.ledger[k].get('role') in ('width','height')))
             and obj.proposals[k]['status'] in ('usable','duplicate')}
    frame = views[v]['clip']
    def pixels(s):
        i = int(s['axis']=='y')
        scale = obj.gray(v).shape[1-i]/(frame[i+2]-frame[i])
        return [(s[a]-frame[i])*scale for a in ('lo','hi')]
    def outer(axis):
        return only(k for k,s in local.items() if s['axis']==axis and obj.proposals[k]['element']==eid
                    and all(s['lo']<=t['lo']+.5 and s['hi']>=t['hi']-.5
                            for t in local.values() if t['axis']==axis))
    w,h = outer('x'),outer('y')
    if not w or not h:
        return
    def scale(k):
        s=local[k]
        return (s['hi']-s['lo'])/s['mm']
    if abs(scale(w)/scale(h)-1)>.03:
        return
    if any(role+'.'+axis in obj.e['dimensions'] and obj.e['dimensions'][role+'.'+axis]['mm']!=local[k]['mm']
           for axis,k in [('width',w),('height',h)]):
        return
    # Confirm the owner from the measured enclosure before resolving children.
    # A doubtful leaf must not erase an independently measured cabinet.
    if not roles and not any(r['view']==v for r in obj.records[eid]['evidence']['outlines']):
        return
    if not roles and not obj.promote(eid,role):
        return
    for axis,k in [('width',w),('height',h)]:
        obj.bind(role,axis,local[k]['mm'],[k],'enclosing_elevation')
    _depth(obj,role,views[v]['page'])
    if 'plinth' in obj.ids and obj.matches(v,r'צוקל|цокол|plinth|toe.?kick'):
        obj.e['parents'].setdefault('plinth',role)
    _interior(obj,role,eid,v,w,spans,views)
    # A model region locates a label. Only measured endpoints establish
    # leaf width and the continuous row inside the overall dimension.
    leaves = []
    for child,r in obj.records.items():
        box = obj.box(child,v)
        if child==eid or not box or not usable(r):
            continue
        if identity_class(obj.elements[child])=='fitting':
            continue
        if not re.search(DOOR,obj.elements[child]['kind']+' '+obj.elements[child]['name'],re.I):
            continue
        # One proposal can cover an entire bank. Bind each distinct caption
        # to its own dimension endpoints. A span across two captions is a subtotal.
        labels = {k for k,b in obj.matches(v,DOOR,box[0],box[2]) if box[1]<=centre(b)[1]<=box[3]}
        if not labels:
            continue
        matched = {}
        factor = 1000/obj.gray(v).shape[1]
        for key,s in local.items():
            if (s['axis']!='x' or obj.proposals[key]['element']!=child
                    or abs(scale(key)/scale(w)-1)>=.03
                    or not local[w]['lo']-.5<=s['lo']<s['hi']<=local[w]['hi']+.5):
                continue
            l,right = pixels(s)
            label = only(k for k,_ in obj.matches(v,DOOR,l*factor,right*factor))
            if label in labels:
                matched.setdefault(label,[]).append(key)
        if labels!=matched.keys() or any(len(keys)!=1 for keys in matched.values()):
            return
        leaves.extend((local[k]['lo'],child,k) for k, in matched.values())
    leaves.sort()
    if len(leaves)<2 or any(abs(local[a]['hi']-x)>.5 for (_,_,a),(x,_,_) in pairwise(leaves)):
        return
    if not .90<=sum(local[k]['mm'] for _,_,k in leaves)/local[w]['mm']<=1.015:
        return
    # A tall span ending at the plinth is a clear opening, even if the
    # proposal names the plinth. Require both endpoints inside this case.
    boundaries = {eid, *(child for _,child,_ in leaves)}
    if 'plinth' in obj.ids and obj.box(obj.ids['plinth'],v):
        boundaries.add(obj.ids['plinth'])
    inner = only(k for k,s in local.items() if k!=h and s['axis']=='y'
                 and obj.proposals[k]['element'] in boundaries
                 and local[h]['lo']-.5<=s['lo']<s['hi']<=local[h]['hi']+.5
                 and .75< s['mm']/local[h]['mm'] <1 and abs(scale(k)/scale(h)-1)<.03)
    if not inner or not obj.bind(role,'front_height',local[inner]['mm'],[inner],'inner_elevation_span'):
        return
    top,bottom = pixels(local[inner])
    # Hinge notation supports the hardware class, not the opening direction.
    hinged = obj.matches(v,HINGE) and not obj.matches(v,r'sliding|раздвиж|הזזה')
    for col,(_,child,k) in enumerate(leaves,1):
        name = 'door.'+child
        if not obj.promote(child,name,role):
            continue
        left,right = pixels(local[k])
        cells = obj.facts.setdefault('cells',{}).setdefault(name,[])
        axis = 'front_width' if sum(c==child for _,c,_ in leaves)==1 else 'front_width_'+str(col)
        obj.bind(name,axis,local[k]['mm'],[k],'labelled_leaf')
        cells.append(dict(row=1,column=col,view=v,unit='package_pixels',
            box=[left,top,right,bottom],height_ref=role+'.front_height',width_ref=name+'.'+axis,
            status='inferred',motion='hinged' if hinged else 'unknown'))
        obj.choice(name+'.count',len(cells),'count',[inner,*[ref for _,c,ref in leaves if c==child]],
                   'labelled_leaf_in_dimension_chain',
                   motion_refs=[ref for ref,_ in obj.matches(v,HINGE)] if hinged else [])


def _shelf_rows(labels):
    """One printed row per level. A word and its OCR phrase overlap."""
    end = float('-inf')
    rows = []
    widest = 0
    for key,box in sorted(labels,key=lambda pair:pair[1][1]):
        if box[1]>end:
            rows.append(key)
            widest = 0
        # Use the complete caption rather than a narrower OCR word on the same row.
        if box[2]-box[0]>widest:
            rows[-1] = key
            widest = box[2]-box[0]
        end = max(end,box[3])
    return rows


def _measured_bays(obj, owner, inside, clip, spans, width, captions):
    """Partition captions by physical clear spans before collapsing repeated OCR rows."""
    if not captions:
        return
    scale = 1000/(clip[2]-clip[0])
    body = obj.box(owner,inside)
    if not body:
        return
    openings = []
    for key,s in spans.items():
        if (s["view"]!=inside or s["axis"]!="x" or obj.ledger[key]["status"]!="unresolved"
                or not 0<s["mm"]<width):
            continue
        target = obj.proposals[key]["element"]
        lo,hi = ((s[k]-clip[0])*scale for k in ("lo","hi"))
        if target!=owner and target not in captions:
            # A separate compartment may own its width. Its extent must match
            # the same opening and lie inside this case, not an adjacent unit.
            zone = obj.box(target,inside) if target in obj.elements else None
            if (not zone or not usable(obj.records[target]) or
                    max(abs(lo-zone[0]),abs(hi-zone[2]))>100 or
                    not body[1]<=centre(zone)[1]<=body[3]):
                continue
        if body[0]-75<=lo<hi<=body[2]+75:
            openings.append((lo,hi,key))
    openings.sort()
    total = sum(spans[k]["mm"] for _,_,k in openings)
    if (len(openings)<2 or not .9*width<=total<width or
            any(not 0<=b[0]-a[1]<.12*(body[2]-body[0]) for a,b in pairwise(openings))):
        return
    lines = [spans[k].get("line") for _,_,k in openings]
    if None in lines or max(lines)-min(lines)>.03*(clip[3]-clip[1]):
        return
    length = sum(r-l for l,r,_ in openings)
    assigned = set()
    layout = []
    for lo,hi,key in openings:
        ratio = (hi-lo)/length
        if abs(spans[key]["mm"]/total-ratio)>.04:
            return
        levels = {}
        for eid,labels in captions.items():
            selected = [(ref,box) for ref,box in labels if lo<centre(box)[0]<hi]
            if selected:
                levels[eid] = _shelf_rows(selected)
                assigned.update((eid,ref) for ref,_ in selected)
        labels = [(ref,obj.labels[ref][1]) for refs in levels.values() for ref in refs]
        if not levels or len(_shelf_rows(labels))!=len(labels):
            # Two competing owners for one physical level cannot both be charged.
            return
        layout.append(dict(elements=list(levels),ratio=ratio,span=key,working_span=None,levels=levels))
    if len(assigned)==sum(map(len,captions.values())):
        return layout


def _interior(obj,role,owner,front,width,spans,views):
    # Group separate shelf labels by bay. A second view never contributes extra doors.
    inside = only(r['view'] for r in obj.elements[owner]['regions'] if r['view']!=front)
    if not inside:
        return
    depth = obj.e['dimensions'].get(role+'.depth',{}).get('mm')
    tall = [k for k,s in spans.items() if s['view']==inside and s['axis']=='y' and depth
            and s['mm']>depth*1.5 and obj.proposals[k]['element']==owner]
    if obj.z['roles'][inside]=='plan_view' and tall:
        # Preserve the original view. A vertical interior cannot establish the plan depth.
        obj.choice(role+'.interior_view','interior_elevation','choice',tall,
                   'vertical_span_exceeds_overall_depth',view=inside,original='plan_view')
    bays, levels, captions = {}, {}, {}
    for eid,r in obj.records.items():
        if eid==owner or r['family'] not in ('shelving','hanging'):
            continue
        box = obj.box(eid,inside)
        if not box or not usable(r) or r['purpose']!='confirmed':
            continue
        titles = [obj.labels[c['ref']][2] for c in r['evidence']['captions']
                  if c['view']==inside and c['placement']=='inside']
        if r['family']=='shelving':
            labels = [(c['ref'],obj.labels[c['ref']][1])
                for c in r['evidence']['captions'] if c['view']==inside and c['placement']=='inside'
                and re.search(r'полк|shel(?:f|ves)|מדף',obj.labels[c['ref']][2],re.I)]
            levels[eid] = _shelf_rows(labels)
            if levels[eid]:
                captions[eid] = labels
                bays.setdefault(tuple(box[::2]),[]).append(eid)
        if r['family']=='hanging' and any(hook_caption(t) for t in titles):
            marks = [centre(b) for _,b in obj.matches(inside,r'^[Oo0○]$',box[0],box[2])
                     if box[1]<=centre(b)[1]<=box[3]]
            gaps = [b[0]-a[0] for a,b in pairwise(sorted(marks))]
            if (len(gaps)>=2 and min(gaps)>0 and max(gaps)<1.35*min(gaps)
                    and max(y for x,y in marks)-min(y for x,y in marks)<.2*min(gaps)
                    and obj.promote(eid,'coat_hook.'+eid,role)):
                obj.choice('coat_hook.'+eid+'.count',len(marks),'count',[],
                           'regular_row_at_hook_caption',view=inside,marks=marks)
    if inside in views:
        layout = _measured_bays(obj,owner,inside,views[inside]['clip'],spans,spans[width]['mm'],captions)
        if layout:
            for eid in captions:
                if not obj.promote(eid,'shelving.'+eid,role):
                    return
            obj.choice(role+'.shelf_bays',len(layout),'count',[width,*[b['span'] for b in layout]],
                       'aligned_internal_shelf_labels',bays=layout,view=inside)
            return
    # Prefer a unique measured clear opening around the printed shelf
    # caption to approximate model boxes. Clear openings exclude dividers.
    registered = {}
    if bays and inside in views:
        clip = views[inside]['clip']
        factor = 1000/(clip[2]-clip[0])
        for ids in bays.values():
            for eid in ids:
                centers = [centre(obj.labels[k][1])[0] for k in levels[eid]]
                key = only(k for k,s in spans.items() if s['view']==inside and s['axis']=='x'
                           and obj.proposals[k]['element'] in (owner,eid)
                           and obj.ledger[k]['status']=='unresolved' and 0<s['mm']<spans[width]['mm']
                           and all((s['lo']-clip[0])*factor<x<(s['hi']-clip[0])*factor for x in centers))
                if key:
                    registered.setdefault(key,[]).append(eid)
        bands = sorted((spans[k]['lo'],spans[k]['hi'],k) for k in registered)
        if (len(bands)>1 and sum(map(len,registered.values()))==sum(map(len,bays.values()))
                and all(0<=b[0]-a[1]<.12*(bands[-1][1]-bands[0][0]) for a,b in pairwise(bands))
                and .9<=sum(spans[k]['mm'] for k in registered)/spans[width]['mm']<1):
            edges = [bands[0][0], *[(a[1]+b[0])/2 for a,b in pairwise(bands)],bands[-1][1]]
            bays = {((x-clip[0])*factor,(r-clip[0])*factor):registered[k]
                    for (x,r),(_,_,k) in zip(pairwise(edges),bands)}
    groups = sorted(bays)
    if len(groups)<2 or any(abs(a[1]-b[0])>20 for a,b in pairwise(groups)):
        return
    body = obj.box(owner,inside)
    for ids in bays.values():
        intervals = sorted(obj.box(eid,inside)[1::2] for eid in ids)
        if any(a[1]>b[0] for a,b in pairwise(intervals)):
            return
    refs = [k for k,s in spans.items() if s['view']==inside and s['axis']=='x'
            and obj.ledger[k]['status']=='unresolved']
    layout = []
    for a,b in groups:
        ratio = (b-a)/(groups[-1][1]-groups[0][0])
        # A bay width can be attached to the cabinet or a shelf in that bay.
        value = only(k for k in refs if obj.proposals[k]['element'] in (owner,*bays[a,b])
                     and a<centre(obj.read[k][4])[0]<b and 0<spans[k]['mm']<spans[width]['mm'])
        backup = None
        if not value:
            # A cropped dimension without both ticks can guide a working value only.
            backup = only(k for k,m in obj.proposals.items() if m['element']==owner and m['status']=='usable'
                          and k not in spans and obj.ledger[k]['status']=='unresolved'
                          and obj.read[k][1]==[inside] and obj.read[k][3] and a<centre(obj.read[k][4])[0]<b
                          and re.search(r'width|ширин|רוחב',m['role'],re.I)
                          and 0<obj.read[k][3]<spans[width]['mm'])
        layout.append(dict(elements=bays[a,b],ratio=ratio,span=value,working_span=backup,
                           levels={k:levels[k] for k in bays[a,b] if len(levels[k])>1}))
    matched = [b['span'] for b in layout if b['span']]
    if not matched or len(set(matched))!=len(matched):
        return
    # Clear widths exclude sides and dividers. Compare their relative shares,
    # never treat a cropped reading as another confirmed outer dimension.
    sizes = [obj.read[k][3] if (k:=b['span'] or b['working_span']) else 0 for b in layout]
    total = sum(sizes)
    if not (all(sizes) and .90*spans[width]['mm']<=total<spans[width]['mm']
            and all(abs(n/total-b['ratio'])<=.04 for n,b in zip(sizes,layout))):
        if (len(matched)==len(layout) or groups[0][0]>body[0]+50 or groups[-1][1]<body[2]-50
                or any(abs(spans[b['span']]['mm']/spans[width]['mm']-b['ratio'])>=.04
                       for b in layout if b['span'])):
            return
        for b in layout:
            b['working_span']=None
    for group in layout:
        for eid in group['elements']:
            if not obj.promote(eid,'shelving.'+eid,role):
                return
    working = [b['working_span'] for b in layout if b['working_span']]
    obj.choice(role+'.shelf_bays',len(layout),'count',[width,*matched,*working],
               'aligned_internal_shelf_labels',bays=layout,view=inside)
