"""Resolve observable items independently from supply, dimensions and assembly identity.

A candidate box is a search region, never a manufacturing boundary. Only the
existing registration path may authorize a dimension or a production element.
"""
from collections import defaultdict
from itertools import combinations
import re
import io
import base64
from PIL import Image

import numpy as np
from . import lab
from .concepts import BODY, DRAWER, SHELF, TOP, CLADDING
from .role_evidence import contains, subject, accessory, case_component, identity_class, constituent
from .casework_zones import TOUCH
from .casework_resolution import centre
from .lab import require

# Broad functions only. An appliance label anchors a location, not the
# appliance, its enclosure, its finish or the operating mechanism.
FUNCTIONS = {
    'cold_storage_zone': r'fridge|refrigerat|מקרר|холодильн',
    'dishwasher_zone': r'dishwasher|מדיח|посудомо',
    'mobile_unit': r'\bmobile\b|on castors|נייד|על גלגלים|мобильн|передвижн',
    'locked_storage': r'locked|lockable|אחסון נעול|запираем',
    'hanging': r'\b(?:coat|clothes|garment)[ -]hooks?\b|крюч(?:ки|ок)|ווי תליה|hanging|(?:short-|double-|long-)?hang rails?\b|garments?|clothes rail|שמלות|תלי+ה|штанг|длинн\w* вещи',
    'drawers': DRAWER,
    'worktop': TOP + r'|פלטה עליונה|משטח עבודה|work surface',
    'shelving': SHELF + r'|מדף|стеллаж',
    'cladding': CLADDING,
    'cabinet': BODY + r'|\bbase (?:counter|unit)\b',
}
FEATURE = (r'\b(?:cut[ -]?out|groov(?:e|ing)|rough.in|section detail|finish requirement)\b|'
           r'light(?:ing| fitting)?.{0,18}(?:recess|slot)|חריץ|הכנת חשמל|паз для|вырез')

def family(el):
    if accessory(el) or constituent(el):return "feature"
    head=subject(el['kind'])
    # Reject operations as stand-alone objects, but keep the shelf with a slot.
    if contains(FEATURE,head):return 'feature'
    for text in (head,subject(el['name']),el['kind']):
        for role,rx in FUNCTIONS.items():
            if contains(rx,text):return role
    return 'unknown'

def crop(mask,box):
    h,w=mask.shape
    l,t,r,b=(round(n*s/1000) for n,s in zip(box,(w,h,w,h)))
    return mask[t:b,l:r]

def printed(mask,box):
    tile=crop(mask,box)
    if not tile.size or min(tile.shape)<2:return False
    # Exclude blank boxes, filled areas and isolated dimension lines.
    return (.012<tile.mean()<.85 and (tile.any(0)).sum()>=3
            and (tile.any(1)).sum()>=3 and np.count_nonzero(tile)>=6)

def outline(mask,box):
    """Look for a frame near the candidate edges, independent of scale and text.
    Require three long edges on both axes. A filled tile is not an outline."""
    x,y,r,b=box
    dx,dy=(r-x)*.09,(b-y)*.09
    tile=crop(mask,(max(0,x-dx),max(0,y-dy),min(1000,r+dx),min(1000,b+dy)))
    if not tile.size or min(tile.shape)<12 or tile.mean()>.65:return False
    def sides(a):
        profile=a.mean(axis=1)
        margin=max(2,round(len(profile)*.18))
        return sum(float(np.max(band))>=max(.53,float(np.median(profile))+.23)
                   for band in (profile[:margin],profile[-margin:]))
    return sides(tile)+sides(tile.T)>=3

def caption_match(box,caption):
    # A column heading may sit directly above or below the indicated column.
    # Keep adjacent columns separate. Horizontal overlap alone is insufficient.
    x,y,r,b=box;u,v=centre(caption)
    if not x<=u<=r:return
    if y<=v<=b:return 'inside'
    gap=min(85,max(.14*(b-y),2.5*(caption[3]-caption[1])))
    if min(abs(v-y),abs(v-b))<=gap and caption[2]-caption[0]<=1.1*(r-x):
        return 'column'

def overlap(a,b):
    area=lambda q:(q[2]-q[0])*(q[3]-q[1])
    return (max(0,min(a[2],b[2])-max(a[0],b[0]))*
            max(0,min(a[3],b[3])-max(a[1],b[1]))/max(1,min(area(a),area(b))))

SUBORDINATE = frozenset(('plinth','closure','opening','equipment_bay'))

def nested_component(claims,ids,parent,outer,child,inner):
    """A registered subordinate feature contained by its own case is not a copy."""
    if (claims[child].get('parent')!=parent or claims[parent].get('parent')==child
            or ids.get(child,'').split('.')[0] not in SUBORDINATE):
        return False
    return contained_feature(outer,inner)

def contained_feature(outer,inner):
    return (all(outer[i]<=inner[i]<inner[i+2]<=outer[i+2] for i in (0,1))
            and any(2*(inner[i+2]-inner[i])<outer[i+2]-outer[i] for i in (0,1)))

def nested_storage(claims,records):
    """A frame around separate, labelled storage columns supports the
    storage function, not a specific cabinet construction or door type."""
    for eid,row in records.items():
        if claims[eid].get('typed') or row['family']!='cabinet' or row['hold']:continue
        for boundary in row['evidence']['outlines']:
            view=boundary['view'];parent=boundary['box']
            children=[]
            for k,child in records.items():
                if child['family'] not in ('drawers','hanging','locked_storage','shelving'):continue
                if child['hold'] or child['possible_same_as']:continue
                if not any(c['view']==view for c in child['evidence']['captions']):continue
                for rg in claims[k]['regions']:
                    box=rg['box']
                    if rg['view']!=view or overlap(box,parent)<.95:continue
                    if not all(parent[i]-5<=box[i]<box[i+2]<=parent[i+2]+5 for i in (0,1)):continue
                    children.append((k,box))
            pairs=[(k,j) for (k,a),(j,b) in combinations(children,2) if k!=j and overlap(a,b)<.05
                   and abs(a[1]-b[1])+abs(a[3]-b[3])<.15*(parent[3]-parent[1])]
            if pairs:
                row['evidence']['storage_columns']=sorted({k for pair in pairs for k in pair})
                row['family']='storage'
                break

def assigned_axis(role):
    """Only the owner's own size. Offsets, parts, levels and bay chains stay local."""
    from .drawing_evidence import AXES
    role = role.replace('_', ' ')
    if re.search(r'\b(?:offset|gap|clearance|level|datum|radius|pitch|centre|center|to|from|between|'
                 r'opening|appliance|plinth|toe|handle|drawer|panel|shelf|shelves|worktop|countertop|'
                 r'section|zone|bay|column|tier|row|cutout|recess|grid|spacing|niche|partial|relative|'
                 r'chain|detail|sample|unknown|approx\w*|uncertain|зазор|привязка|отметка|секци\w*|'
                 r'про[её]м\w*|ниша|отступ|уровень|מרווח|מפלס|פתח)\b|[?±]',role,re.I):
        return
    keys = [k for k,pattern in AXES.items() if re.search(r'\b(?:'+pattern+r')\b',role,re.I)]
    if not keys and re.search(r'\b(?:body|run|overall|total) length\b',role,re.I):
        return 'width'
    if len(keys)==1:
        return keys[0]


def declarations(ev,raw,z,records):
    """Take the printed number from the source and its assignment from Understanding."""
    owners={q['id']:q for q in raw['measurements']}
    elements={q['id']:q for q in raw['elements']}
    sections=set()
    if any(q.get('typed') for q in elements.values()):
        from .dimension_repeats import printed_fragments
        from .dimension_lines import section_owners
        for mid,source in printed_fragments(ev['readings'],owners).items():
            if z['measurements'][mid]['status']=='unresolved':
                z['measurements'][mid]=dict(status='rejected',source=source,reason='fragment of complete printed number')
        sections,totals=section_owners(ev,owners,elements,z['measurements'])
        for (eid,axis),values in totals.items():
            if eid in records and len(values)==1:
                mm,refs=next(iter(values.items()))
                records[eid]['evidence'].setdefault('section_totals',{})[axis]=dict(mm=mm,refs=refs)
    found=defaultdict(lambda:defaultdict(set))
    for mid,views,t,mm,box,_ in ev['readings']:
        claim=owners[mid];eid=claim['element'];row=records.get(eid)
        if not row or not mm or mm<=0 or claim['status']!='usable':continue
        if z['measurements'][mid]['status'] in ('conflicting','rejected','context','split'):continue
        if 'axis' in claim:
            # An explicit section extent belongs to this section even when its
            # neighbours have no usable width. A partial span on a body stays partial.
            local = (claim['purpose']=='section' and elements[eid].get('kind') in ('section','side_panel')
                     and elements[eid].get('parent') in elements)
            if claim['axis']=='other' or (claim['purpose']!='overall' and mid not in sections and not local):continue
            axis=claim['axis']
        else:
            axis=assigned_axis(claim['role'])
        if not axis:continue
        regions=elements[eid]['regions']
        if 'axis' not in claim and regions and not any(r['view'] in views for r in regions):continue
        # An elevation total can span multiple independent runs and openings.
        if re.search(r'\b(?:full|entire) (?:elevation|sheet|page|drawing)\b',claim['role'],re.I) and any(
                other!=eid and not elements[other].get('parent') and record['family']==row['family']
                and any(r['view'] in views for r in elements[other]['regions'])
                for other,record in records.items()):continue
        found[eid,axis][mm].add(mid)
    for (eid,axis),values in found.items():
        row=records[eid]
        for mm,refs in values.items():
            row['declared'].append(dict(axis=axis,mm=mm,refs=sorted(refs),
                                        status='explicit' if len(values)==1 else 'conflicting'))

def verified_bindings(z,eid,ev):
    # Upstream revalidation checks both printed unit annotations and the span ledger.
    active=z['effective']
    labels={k for k,_,_,_ in ev['labels']}
    def supported(d):
        if not d.get('refs') or d.get('status','confirmed')!='confirmed':return False
        if d.get('source')=='explicit_mm':return set(d['refs'])<=labels
        return all((k.startswith('sheet.') and d.get('evidence_method') in ('signed_axes','cabinet_depth_note'))
                   or z['measurements'].get(k,{}).get('status')=='confirmed' for k in d['refs'])
    return sorted(k for k,d in active['dimensions'].items()
                  if active['elements'].get(d['owner'])==eid and supported(d))

def resolve(pack,raw,review,z):
    """Attach an evidence ledger, leaving authorized quantities and owners intact."""
    ev=pack['evidence'];e=z['effective']
    ids={eid:role for role,eid in e['elements'].items()}
    claims={q['id']:q for q in raw['elements'] if q['scope']=='make'}
    identity = {eid:identity_class(el) for eid,el in claims.items()}
    held=dict(review['held'])
    records={};regions=defaultdict(list);captions=defaultdict(list)
    for key,view,box,text in ev['labels']:captions[view].append((key,box,text))
    for eid,el in claims.items():
        role=lab.COMPONENTS[el['kind']] if el.get('typed') else family(el)
        # An activation mark corroborates a proposed leaf, never the body
        # behind it or the direction in which the leaf moves.
        if (not el.get('typed') and eid not in ids and case_component(el)=='fronts' and role not in ('drawers','feature')
                and any(review['roles'].get(r['view'])=='elevation' and
                        any(contains(TOUCH,t) and caption_match(r['box'],b)=='inside'
                            for _,b,t in captions[r['view']]) for r in el['regions'])):
            role='fronts'
        evidence=dict(registered=ids.get(eid),captions=[],outlines=[])
        records[eid]=dict(family=role,evidence=evidence,possible_same_as=[],declared=[],
                          scope=z['source_scope'][eid],hold=held.get(eid))
        for rg in el['regions']:regions[rg['view']].append((eid,rg['box']))
    for media in pack['media']:
        v=media['view']
        if v not in regions:continue
        # A pale fill can merge into the outline on a rendered elevation.
        with Image.open(io.BytesIO(base64.b64decode(media['png']))) as image:
            gray=np.asarray(image.convert('L'))
        ink=gray<236;dark=gray<192
        local=[(k,b,t) for k,b,t in captions[v] if printed(ink,b)]
        for eid,box in regions[v]:
            row=records[eid];proof=row['evidence']
            if row['family']=='feature':continue
            if outline(ink,box) or outline(dark,box):proof['outlines'].append(dict(view=v,box=box))
            rx=TOUCH if row['family']=='fronts' else FUNCTIONS.get(row['family'])
            if not rx:continue
            for key,b,t in local:
                where=caption_match(box,b)
                if not where or not contains(rx,t):continue
                if where=='column' and key not in z.get('claims',{}).get(eid,{}).get('references',[]):
                    if len(t.strip())<4 or t.casefold() not in claims[eid]['evidence'].casefold():continue
                # A label inside a region outranks an adjacent column heading.
                # Equal placements remain ambiguous and must not be counted twice.
                rivals=[i for i,q in regions[v] if i!=eid and records[i]['family']==row['family']
                        and (other:=caption_match(q,b)) and (where=='column' or other=='inside')]
                if not rivals:
                    proof['captions'].append(dict(ref=key,view=v,placement=where))
        for (a,x),(b,y) in combinations(regions[v],2):
            if a==b or records[a]['family']!=records[b]['family']:continue
            if identity[a] and identity[b] and identity[a]!=identity[b]:continue
            if overlap(x,y)<.8:continue
            if a in ids and b in ids and not (claims[a].get('typed') and claims[b].get('typed')):continue
            # Distinct sections explicitly described within a parent body are
            # not repeated views of that body. Coincident outlines stay held.
            if ((claims[b].get('parent')==a and x!=y and all(x[i]<=y[i]<y[i+2]<=x[i+2] for i in (0,1))) or
                    (claims[a].get('parent')==b and x!=y and all(y[i]<=x[i]<x[i+2]<=y[i+2] for i in (0,1)))):continue
            if nested_component(claims,ids,a,x,b,y) or nested_component(claims,ids,b,y,a,x):
                continue
            records[a]['possible_same_as'].append(b)
            records[b]['possible_same_as'].append(a)
    nested_storage(claims,records)
    declarations(ev,raw,z,records)
    observed={}
    for eid,row in records.items():
        role=row['family'];proof=row['evidence']
        row['possible_same_as']=sorted(set(row['possible_same_as']))
        known=proof['registered'] is not None and row['scope']=='make'
        proof['direct_scope']=known if claims[eid].get('typed') else bool(claims[eid]['regions'] and not row['hold'] and
                                   not claims[eid].get('parent') and role in ('storage','cabinet','shelving')
                                   and (role!='shelving' or row['declared']))
        anchored=bool(proof['direct_scope'] or proof['captions'] or proof.get('storage_columns'))
        visible=bool(proof['outlines'])
        allowed=not row['hold'] and role!='feature' and row['scope'] in ('review','make')
        observed_here=known or (allowed and (visible or anchored))
        row['existence']='confirmed' if observed_here else 'review'
        row['purpose']='confirmed' if known or (observed_here and anchored) else 'review'
        if role=='feature' and not known:
            row['existence']='feature_only'
        row['bindings']=verified_bindings(z,eid,ev) if known else []
        row['dimensions']='has_verified_bindings' if row['bindings'] else 'unverified'
        if observed_here:
            observed[eid]=dict(role=ids[eid] if known else (role if anchored else None),
                               scope=row['scope'],identity='review' if row['possible_same_as'] else 'distinct_candidate')
    z['element_decisions']=records
    e['observed_elements']=observed
    validate(z,ev)

def validate(z,ev):
    records=z['element_decisions'];e=z['effective']
    anchors={(k,v) for k,v,_,_ in ev['labels']}
    require(set(e['observed_elements'])=={i for i,r in records.items() if r['existence']=='confirmed'},
            'observation status mismatch')
    for eid,r in records.items():
        proof=r['evidence']
        require(all((q['ref'],q['view']) in anchors for q in proof['captions']),'foreign caption')
        require(r['purpose']!='confirmed' or r['existence']=='confirmed','role without observation')
        known=proof['registered'] is not None and r['scope']=='make'
        if known:require(e['elements'].get(proof['registered'])==eid,'foreign registration')
        supported=known or proof.get('direct_scope') or proof['captions'] or proof.get('storage_columns')
        require(r['purpose']!='confirmed' or supported,'role without evidence')
        require(r['existence']!='confirmed' or supported or proof['outlines'],'missing observation')
        require(r['bindings']==(verified_bindings(z,eid,ev) if known else []),'unsupported dimension')
        require((r['dimensions']=='has_verified_bindings')==bool(r['bindings']),'wrong size status')
        if eid in e['observed_elements']:
            require((e['observed_elements'][eid]['role'] is not None)==(r['purpose']=='confirmed'),
                    'unverified role leaked to observed elements')
        require(all(eid in records[other]['possible_same_as'] for other in r['possible_same_as']),'asymmetric identity hold')
