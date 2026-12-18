"""Resolve visible field types independently of activation and hardware counts."""
from collections import defaultdict
import re

import cv2
import numpy as np
from ..casework_zones import TOUCH, HANDLE, SLIDE
from ..concepts import DRAWER
from ..routing_evidence import kind
from .projection import pixels

DOOR=r'\bdoors?\b|двер|створк|דלת'
INTERNAL=r'internal|inner\b|внутрен|פנימי'
NEGATIVE=r'\b(no|without|exclude[ds]?|not|без|нет|не|ללא|אין|לא)\b'
PIVOT=r'\bpivot\b|пивот|פיבוט'
LAUNDRY=r'כביסה|laundry (?:bin|basket|hamper)|корзин\w* для белья'


def chevron(lines,box):
    """Fit signed PDF strokes to two arms. A diagonal or X alone is insufficient.

    Unlike unsigned stroke boxes, signed endpoints let us test asymmetric
    apices and reject opposite slopes. The apex is not the hinge side.
    """
    x,y,r,b=box
    if min(r-x,b-y)<8:
        return
    hits=defaultdict(list)
    for a,c,h,u in lines:
        if max(a,h)<x or min(a,h)>r or max(c,u)<y or min(c,u)>b:
            continue
        i,j=(a-x)/(r-x),(c-y)/(b-y)
        s,t=(h-x)/(r-x),(u-y)/(b-y)
        if min(i,j,s,t)<-.06 or max(i,j,s,t)>1.06:
            continue
        for side,l,m,z,w in [('left',i,j,s,t),('right',1-i,j,1-s,t),
                              ('top',j,i,t,s),('bottom',1-j,i,1-t,s)]:
            if abs(l-z)<.008:
                continue
            slope=(w-m)/(z-l)
            apex=m-l*slope
            end=int(slope>0)
            if .23<=apex<=.77 and abs(apex+slope-end)<.07:
                hits[side].append((apex,end,min(l,z),max(l,z)))
    candidates=[]
    for side,arms in hits.items():
        for center in range(25,76,5):
            bins=[set(),set()]
            for apex,end,lo,hi in arms:
                if abs(apex-center/100)<.055:
                    bins[end].update(range(max(0,int(lo*24)),min(24,int(hi*24)+1)))
            if all(len(v)>=12 and min(v)<=4 and max(v)>=19 for v in bins):
                candidates.append(side)
                break
    return candidates[0] if len(candidates)==1 else None


def knob_rows(image,boxes):
    """Require at least three distinct aligned round pulls in a row."""
    rgb=cv2.imdecode(np.frombuffer(image,np.uint8),cv2.IMREAD_COLOR)
    if rgb is None:
        return {}
    gray=cv2.cvtColor(rgb,cv2.COLOR_BGR2GRAY)
    ink=gray<np.percentile(gray,80)*.62
    marks=defaultdict(list)
    # A coloured knob may touch a black dimension line.
    for mask in (ink,np.ptp(rgb,axis=2)>100):
        contours,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            a,t,w,h=cv2.boundingRect(c)
            if min(w,h)<5 or not .8<w/h<1.25 or not .55<cv2.contourArea(c)/(w*h)<.87:
                continue
            for k,(x,y,r,b) in boxes.items():
                unit=min(r-x,b-y)
                if (.04<w/unit<.2 and y<t<t+h<b and abs((a+w/2-x)/(r-x)-.5)<.11):
                    marks[k].append((a,t,w,h))
    found={}
    for k,choices in marks.items():
        x,y,r,b=boxes[k]
        for a,t,w,h in choices:
            row={j for j,items in marks.items() if abs(boxes[j][1]-y)+abs(boxes[j][3]-b)<.06*(b-y)
                 and any(abs(t+h/2-v-q/2)<.35*h and .65<p/w<1.5 for _,v,p,q in items)}
            if len(row)>=3:
                found[k]=[a,t,a+w,t+h]
                break
    return found


def local_notes(data,frames,fields,positions):
    """Bind only uniquely local labels and uniquely targeted requirements."""
    notes=defaultdict(list)
    for ref,v,box,text in data['evidence']['labels']:
        z=pixels(frames.get(v),box,'relative_1000')
        if not z:
            continue
        a,t,r,b=z
        keys=[k for k,(l,y,h,u) in positions.items() if fields[k]['view']==v
              and l<(a+r)/2<h and y<(t+b)/2<u and a>=l-2 and r<=h+2 and t>=y-2 and b<=u+2]
        if len(keys)==1:
            notes[keys[0]].append((ref,text))
        elif not keys and r-a>b-t:
            # OCR can join identical captions from adjacent fields. Split
            # only an exact repetition with one independent hit per caption.
            words=re.findall(r'\w+',text.lower())
            if len(words)<2 or len(set(words))!=1 or not re.fullmatch(TOUCH,words[0]):
                continue
            groups=[[k for k,(l,y,h,u) in positions.items() if fields[k]['view']==v
                     and y<t<b<u and l<a+(i+.5)*(r-a)/len(words)<h] for i in range(len(words))]
            if not all(len(group)==1 for group in groups):
                continue
            row=[group[0] for group in groups]
            if len(set(row))==len(words) and len({fields[k]['owner'] for k in row})==1:
                for k in row:
                    notes[k].append((ref,words[0]))
    for ref,note in data['source_requirements'].items():
        if note['status']!='bound' or note['polarity']!='required' or len(note['element_ids'])!=1:
            continue
        keys=[k for k,f in fields.items() if f['owner'] in note['element_ids']]
        if len(keys)==1:
            notes[keys[0]].append((ref,' '.join([note['quote']]+[s['quote'] for s in note['continuations']])))
    return notes


def read_notes(notes,signals):
    hits=defaultdict(list)
    for ref,text in notes:
        if re.search(NEGATIVE,text,re.I):
            continue
        def match(pattern):
            return re.search(pattern,text,re.I)
        if match(INTERNAL) and match(DRAWER):
            hits['internal_drawer'].append(ref)
            continue
        if match(LAUNDRY):
            hits['laundry'].append(ref)
        if match(TOUCH+'|'+signals['push_to_open']):
            hits['touch'].append(ref)
        if match(HANDLE+'|'+signals['handle']) and not match(r'handleless'):
            hits['handle'].append(ref)
        if match(DOOR):
            hits['door'].append(ref)
        if match(DRAWER) and not match(r'between|между|בין|internal|петл|מסיל|направляющ|slides?'):
            hits['drawer'].append(ref)
        if match(PIVOT):
            hits['pivot'].append(ref)
        elif match(r'hinged|распаш|דלת ציר|'+signals['hinges']):
            hits['hinged'].append(ref)
        if match(SLIDE) and match(DOOR):
            hits['sliding'].append(ref)
        if match(signals['folding']):
            hits['folding'].append(ref)
        if match(signals['lift']):
            hits['lift_up'].append(ref)
    return dict(hits)

DOOR_MOTIONS={'sliding','hinged','lift_up','folding','pivot'}


def resolve(field,element,apex,hits,knob=None,prior=None):
    role=field['role']
    result=dict(role=role,role_status=field['status'],motion='unknown',motion_status='unknown',
                activation='unknown',apex=apex,signals=hits,alternatives=[],warnings=[])
    if role=='fixed_panel':
        if kind(element)=='door_cladding':
            result['role']='door_cladding'
        result.update(motion='not_applicable',motion_status='by_role')
        return result
    if field['status']=='conflict':
        result['warnings'].append('conflicting_registration')
        return result
    if 'touch' in hits or field['motion']=='touch':
        result['activation']='touch'
    if 'handle' in hits or knob:
        if result['activation']=='touch':
            result['activation']='unknown'
            result['warnings'].append('multiple_activation_signals')
        else:
            result['activation']='handle'
    if knob:
        result['round_pull_px']=knob
    lateral=apex in ('left','right')
    choices=set(hits)&DOOR_MOTIONS
    if field['motion'] in DOOR_MOTIONS:
        choices.add(field['motion'])
    if 'pivot' in choices:
        choices.discard('hinged')
    if 'internal_drawer' in hits and 'laundry' in hits:
        result['warnings'].append('shared_laundry_and_drawer_region')
    if 'drawer' in hits and lateral:
        result['warnings'].append('drawer_caption_not_bound_to_leaf')
    if role=='unresolved_front':
        if lateral or 'door' in hits or choices:
            result.update(role='door',role_status='labelled' if 'door' in hits else 'inferred')
        elif 'internal_drawer' in hits:
            result['warnings'].append('interior_only')
        elif 'drawer' in hits and apex in ('top','bottom'):
            result.update(role='drawer',role_status='inferred')
        elif knob:
            # The saved proposal is a weak prior. Pulls alone do not prove doors.
            p=element.get('proposal') or {}
            if (re.search(DOOR,str(p.get('name','')),re.I) and kind(element)=='fronts'
                    and not re.search(NEGATIVE,str(p.get('name','')),re.I)):
                result.update(role='door',role_status='assumed',basis='aligned_pulls_and_owner_proposal')
    if result['role']=='door':
        options=choices|({'hinged'} if lateral and 'pivot' not in choices else set())
        if len(options)>1:
            result.update(alternatives=sorted(options),motion_status='conflict')
            result['warnings'].append('motion_conflict')
            if prior and prior.get('working') in options and prior.get('status')=='assumed':
                result.update(motion=prior['working'],motion_status='assumed',prior=prior['target'])
                result['alternatives'].remove(prior['working'])
        elif options:
            result.update(motion=next(iter(options)),motion_status='labelled' if choices else 'inferred')
    elif result['role'] in ('drawer','pull_out_shelf'):
        if choices or lateral:
            result.update(motion_status='conflict',alternatives=sorted(choices|{'pull_out'}|
                          ({'hinged'} if lateral else set())))
            result['warnings'].append('motion_conflict')
        else:
            result.update(motion='pull_out',motion_status='assumed' if field['status']=='assumed' else 'by_role')
    elif role=='open_shelf':
        result.update(motion='not_applicable',motion_status='by_role')
    return result


def drawer_grid(data,fields,positions,layers,results):
    """One-hop corroboration only, from a labelled drawer in the same assembly."""
    groups=defaultdict(list)
    for k,z in positions.items():
        f=fields[k]
        e=data['elements'][f['owner']]
        apex=results[k]['apex']
        if kind(e)=='fronts' and apex in ('top','bottom'):
            groups[f['view'],layers[k],e.get('parent') or f['owner'],apex].append(k)
    for keys in groups.values():
        anchors=[j for j in keys if fields[j]['role']=='drawer' and 'drawer' in results[j]['signals']]
        for k in keys:
            row=results[k]
            if row['role']!='unresolved_front' or row['warnings'] or not anchors:
                continue
            x,y,r,b=positions[k]
            w,h=r-x,b-y
            def adjacent(j):
                a,c,s,t=positions[j]
                return (abs(s-a-w)<.08*w and abs(t-c-h)<.10*h and
                        abs(x-a)<=1.1*w and abs(y-c)<=1.16*h and
                        (abs(x-a)>.9*w or abs(y-c)>.85*h))
            refs=sorted(j for j in anchors if adjacent(j))
            peers=[j for j in keys if adjacent(j) and fields[j]['motion']=='likely_drawer']
            if refs and (fields[k]['motion']=='likely_drawer' or len(peers)>=2):
                row.update(role='drawer',motion='pull_out',role_status='assumed',motion_status='assumed',
                           basis='matching_symbol_and_grid',anchors=refs,peers=sorted(peers))


def classify(data,images,frames,fields,positions,layers,signals):
    notes=local_notes(data,frames,fields,positions)
    groups=defaultdict(dict)
    for k,z in positions.items():
        f=fields[k]
        if f['role']=='unresolved_front' and kind(data['elements'][f['owner']])=='fronts':
            groups[f['view'],f['owner'],layers[k]][k]=z
    knobs={}
    for (v,owner,layer),boxes in groups.items():
        if len(boxes)>=3 and layer=='Exterior':
            knobs.update(knob_rows(images[v],boxes))
    result={}
    for k,f in fields.items():
        native=getattr(images,'geometry',{}).get(f['view'],{})
        apex=chevron(native.get('diagonals',()),positions[k]) if k in positions else None
        prior=data['assumptions'].get(f['owner']+'.opening')
        result[k]=resolve(f,data['elements'][f['owner']],apex,
                          read_notes(notes[k],signals),knobs.get(k),prior)
    drawer_grid(data,fields,positions,layers,result)
    return result


def detail_types(data,details):
    result=[]
    for d in details:
        role=d['role']
        if role=='shelf' and kind(data['elements'][d['owner']])=='pullout':
            role='pull_out_shelf'
        result.append(dict(role=role,motion='pull_out' if role in ('drawer','pull_out_shelf')
                           else 'not_applicable' if role=='opening' else 'unknown'))
    return result
