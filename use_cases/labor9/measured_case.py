"""Register one measured case and individually labelled leaves in the same elevation."""
import re
from itertools import pairwise
from .casework_resolution import only, centre
from .drawing_evidence import usable
from .source_requirements import NEG, UNCERTAIN, ALT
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
    _interior(obj,role,eid,v,w,spans)
    # A model region locates a label. Only measured endpoints establish
    # leaf width and the continuous row inside the overall dimension.
    leaves = []
    for child,r in obj.records.items():
        box = obj.box(child,v)
        if child==eid or not box or not usable(r):
            continue
        if not re.search(DOOR,obj.elements[child]['kind']+' '+obj.elements[child]['name'],re.I):
            continue
        label = only(k for k,b in obj.matches(v,DOOR,box[0],box[2]) if box[1]<=centre(b)[1]<=box[3])
        if not label:
            return
        def aligned(s):
            l,r = pixels(s)
            # A dimension spanning two door captions is not a leaf width.
            factor = 1000/obj.gray(v).shape[1]
            return only(k for k,_ in obj.matches(v,DOOR,l*factor,r*factor))==label
        key = only(k for k,s in local.items() if s['axis']=='x' and obj.proposals[k]['element']==child
                   and aligned(s) and abs(scale(k)/scale(w)-1)<.03
                   and local[w]['lo']-.5<=s['lo']<s['hi']<=local[w]['hi']+.5)
        if not key:
            return
        leaves.append((local[key]['lo'],child,key))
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
        obj.bind(name,'front_width',local[k]['mm'],[k],'labelled_leaf')
        obj.facts.setdefault('cells',{})[name]=[dict(row=1,column=col,view=v,unit='package_pixels',
            box=[left,top,right,bottom],height_ref=role+'.front_height',status='inferred',
            motion='hinged' if hinged else 'unknown')]
        obj.choice(name+'.count',1,'count',[k,inner],'labelled_leaf_in_dimension_chain',
                   motion_refs=[ref for ref,_ in obj.matches(v,HINGE)] if hinged else [])


def _shelf_rows(labels):
    """One printed row per level. A word and its OCR phrase overlap."""
    end = -1
    rows = []
    for key,box in sorted(labels,key=lambda pair:pair[1][1]):
        if box[1]>end:
            rows.append(key)
        end = max(end,box[3])
    return rows


def _interior(obj,role,owner,front,width,spans):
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
    bays, levels = {}, {}
    for eid,r in obj.records.items():
        if eid==owner or r['family'] not in ('shelving','hanging'):
            continue
        box = obj.box(eid,inside)
        if not box or not usable(r) or r['purpose']!='confirmed':
            continue
        titles = [obj.labels[c['ref']][2] for c in r['evidence']['captions']
                  if c['view']==inside and c['placement']=='inside']
        if r['family']=='shelving':
            levels[eid] = _shelf_rows((c['ref'],obj.labels[c['ref']][1])
                for c in r['evidence']['captions'] if c['view']==inside and c['placement']=='inside'
                and re.search(r'полк|shel(?:f|ves)|מדף',obj.labels[c['ref']][2],re.I))
            if levels[eid]:
                bays.setdefault(tuple(box[::2]),[]).append(eid)
        if r['family']=='hanging' and any(re.search(r'крюч|coat hooks?|ווי תלייה',t,re.I) for t in titles):
            marks = [centre(b) for _,b in obj.matches(inside,r'^[Oo0○]$',box[0],box[2])
                     if box[1]<=centre(b)[1]<=box[3]]
            gaps = [b[0]-a[0] for a,b in pairwise(sorted(marks))]
            if (len(gaps)>=2 and min(gaps)>0 and max(gaps)<1.35*min(gaps)
                    and max(y for x,y in marks)-min(y for x,y in marks)<.2*min(gaps)
                    and obj.promote(eid,'coat_hook.'+eid,role)):
                obj.choice('coat_hook.'+eid+'.count',len(marks),'count',[],
                           'regular_row_at_hook_caption',view=inside,marks=marks)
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
