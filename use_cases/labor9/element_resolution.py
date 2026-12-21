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
        if row['family']!='cabinet' or row['hold']:continue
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

def declarations(ev,raw,z,records):
    """An explicit named specification is distinct from measured endpoints.
    Never infer a dimension from proximity to an unqualified number."""
    owners={q['id']:q for q in raw['measurements']}
    rx=r'(?<![\d.])(\d+(?:[.,]\d+)?)\s*(mm|cm|מ["״]?מ|ס["״]?מ|мм|см)(?!\w)'
    axes={'depth':r'עומק|depth|глубин','width':r'רוחב|width|ширин','height':r'גובה|height|высот'}
    labels={(ref,v):box for ref,v,box,t in ev['labels']}
    found=defaultdict(lambda:defaultdict(set))
    for mid,views,t,mm,box,_ in ev['readings']:
        claim=owners[mid];eid=claim['element'];row=records.get(eid)
        if not row or not mm or mm<=0 or len(views)!=1 or claim['status'] not in ('usable','duplicate'):continue
        if row['purpose']!='confirmed' or row['possible_same_as']:continue
        if z['measurements'][mid]['status'] in ('conflicting','rejected','context','split'):continue
        concept=FUNCTIONS.get(row['family'])
        if not concept or not contains(concept,t):continue
        if not any(q['view']==views[0] and overlap(box,labels[q['ref'],q['view']])>.6
                   for q in row['evidence']['captions']):continue
        matches=re.findall(rx,t,re.I)
        keys=[k for k,pattern in axes.items() if contains(pattern,t)]
        if len(matches)!=1 or len(keys)!=1 or not contains(axes[keys[0]],claim['role']):continue
        num,unit=matches[0]
        factor=10 if unit.lower().startswith(('c','с','ס')) else 1
        if abs(float(num.replace(',','.'))*factor-mm)>.01:continue
        found[eid,keys[0]][mm].add(mid)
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
        role=family(el)
        # An activation mark corroborates a proposed leaf, never the body
        # behind it or the direction in which the leaf moves.
        if (eid not in ids and case_component(el)=='fronts' and role not in ('drawers','feature')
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
            if a in ids and b in ids:continue
            if nested_component(claims,ids,a,x,b,y) or nested_component(claims,ids,b,y,a,x):
                continue
            records[a]['possible_same_as'].append(b)
            records[b]['possible_same_as'].append(a)
    nested_storage(claims,records)
    observed={}
    for eid,row in records.items():
        role=row['family'];proof=row['evidence']
        row['possible_same_as']=sorted(set(row['possible_same_as']))
        known=proof['registered'] is not None and row['scope']=='make'
        anchored=bool(proof['captions'] or proof.get('storage_columns'))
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
    declarations(ev,raw,z,records)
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
        supported=known or proof['captions'] or proof.get('storage_columns')
        require(r['purpose']!='confirmed' or supported,'role without evidence')
        require(r['existence']!='confirmed' or supported or proof['outlines'],'missing observation')
        require(r['bindings']==(verified_bindings(z,eid,ev) if known else []),'unsupported dimension')
        require((r['dimensions']=='has_verified_bindings')==bool(r['bindings']),'wrong size status')
        if eid in e['observed_elements']:
            require((e['observed_elements'][eid]['role'] is not None)==(r['purpose']=='confirmed'),
                    'unverified role leaked to observed elements')
        require(all(eid in records[other]['possible_same_as'] for other in r['possible_same_as']),'asymmetric identity hold')
