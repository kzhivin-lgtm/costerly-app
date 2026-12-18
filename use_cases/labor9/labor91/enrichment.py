"""Local visual evidence. Supplemental fields require a unique in-scope owner."""
from collections import defaultdict
from itertools import pairwise
import re

import numpy as np
import cv2

from ..assembly_registration import bounds
from ..casework_resolution import centre
from ..concepts import DRAWER, CABINET_FACE
from ..interior_zones import intervals
from ..routing_evidence import kind
from .projection import pixels
from .visual import inside, bar_signature

NICHES={'niche','screen_niche','opening','cutout'}
SHELVES={'shelves','steel_shelves','pullout','shelf','shelving','open_cells'}
FACES={'fronts','front','door','door_cladding','wall','cladding','upper','mirror','drawer set','drawers','drawer'}
NICHETEXT=r'נישה|(?:screen|tv) (?:recess|niche)|ниша'
DOORTEXT=CABINET_FACE+r'|\bdoor\b|דלת\b|дверц'
def area(b):
    return max(0,b[2]-b[0])*max(0,b[3]-b[1])


def intersection(a,b):
    return area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])


def within(a,b):
    return intersection(a,b)>.96*area(a)


def same(a,b):
    return intersection(a,b)>.87*max(area(a),area(b))


def lattice(boxes,outer,gray):
    """Tile a verified elevation band with adjacent closed rectangles of the same height."""
    x,y,r,b=outer
    h=b-y
    tol=max(2,.02*h)
    row=sorted(z for z in boxes if abs(z[1]-y)<tol and abs(z[3]-b)<tol
               and within(z,outer) and z[2]-z[0]<.65*(r-x))
    # Prefer the outer perimeter of an inset frame.
    row=[z for z in row if not any(area(u)>area(z) and within(z,u) for u in row)]
    if not 2<=len(row)<=60:
        return []
    # Very narrow independent returns are not part of the repeated pitch.
    typical=float(np.median([z[2]-z[0] for z in row]))
    row=[z for z in row if z[2]-z[0]>=.48*typical]
    if len(row)<2:
        return []
    widths=[z[2]-z[0] for z in row]
    if max(widths)>2.25*min(widths) or min(widths)<.08*h:
        return []
    if any(abs(a[2]-z[0])>2 for a,z in pairwise(row)):
        return []
    pitch=float(np.median(widths))
    # A missing edge cell needs support on all four sides. Never use the
    # residual alone (rounded returns and fillers often occupy it).
    def closed(l,u):
        if not .83*pitch<=u-l<=1.17*pitch:
            return False
        # A stack of separate open cells or fittings contradicts a missing leaf.
        if any(abs(z[0]-l)+abs(z[2]-u)<.2*pitch and y<=z[1]<z[3]<=b
               and .12*h<z[3]-z[1]<.85*h for z in boxes):
            return False
        l,u,t,d=map(round,(l,u,y,b))
        return (all((gray[max(0,k-2):k+3,l:u].min(0)<205).mean()>.93 for k in (t,d))
            and all((gray[t:d,max(0,k-2):k+3].min(1)<205).mean()>.93 for k in (l,u)))
    if closed(x,row[0][0]):
        row.insert(0,[x,y,row[0][0],b])
    if closed(row[-1][2],r):
        row.append([row[-1][2],y,r,b])
    return row if sum(area(z) for z in row)>.66*area(outer) else []


def repeat_pulls(gray,known):
    """Look beyond the seed row, including detached silhouettes without a prior choice."""
    seeds=[bar_signature(gray,z) for z in known]
    seeds=[s for s in seeds if s]
    if len(seeds)<2:
        return []
    ref=np.median(seeds,axis=0)
    if not np.all(np.abs(np.array(seeds)-ref)<=[.1,.12,.08]):
        return []
    # Dark closed silhouettes, without assuming absolute ink or paper colours.
    tones=[np.median(gray[round(t):round(b),round(l):round(r)]) for l,t,r,b in known]
    cutoff=(float(np.median(tones))+float(np.percentile(gray,80)))/2
    contours,_=cv2.findContours((gray<cutoff).astype(np.uint8),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    if len(contours)>10000:
        return []
    found=[]
    for c in contours:
        x,y,w,h=cv2.boundingRect(c)
        if min(w,h)<12 or w<h or cv2.contourArea(c)<.88*w*h:
            continue
        box=[x,y,x+w,y+h]
        if any(intersection(box,s)>0 for s in known+found):
            continue
        sig=bar_signature(gray,box)
        if sig and np.all(np.abs(sig-ref)<=[.1,.12,.08]):
            found.append(box)
    return sorted(z for z in found if any(z!=a and
        (abs(z[1]-a[1])+abs(z[3]-a[3])<.12*(z[3]-z[1]) or
         abs(z[0]-a[0])+abs(z[2]-a[2])<.12*(z[2]-z[0])) for a in found))


def scan(data,v,frame,native,gray,candidates,fields,scanned,features,add):
    """Search the entire eligible elevation; annotations and scope gate any assignment."""
    elements=data['elements']
    labels={k:(pixels(frame,b,'relative_1000'),t) for k,w,b,t in data['evidence']['labels'] if v==w}
    labels={k:(b,t) for k,(b,t) in labels.items() if b}
    def tags(z,rx):
        return sorted(k for k,(b,t) in labels.items() if inside(z,*centre(b)) and re.search(rx,t,re.I))
    def evidence(k,source):
        out=[]
        for oid in data['front_regions'].get(k,()):
            o=data['observations'][oid]
            if o['view']==v and o['kind']==source and o.get('box'):
                box=pixels(frame,o['box'],o['unit'])
                if box:
                    out.append(box)
        return out
    def eligible(e):
        return e['scope']=='make' and e['existence']=='confirmed' and not e['possible_same_as']
    owners={k:e for k,e in elements.items() if eligible(e)}
    registered={k:evidence(k,'registered_bounds') for k in owners}
    rough={k:evidence(k,'model_region') for k in owners}
    links=data['routing']['feature_links']
    def linked(root,k):
        return root==k or elements[k]['parent']==root or root in links.get(k,{}).get('root_refs',[])
    def local_fields():
        for f in fields.values():
            if f['view']==v:
                box=pixels(frame,f['box'],f['unit'])
                if box:
                    yield f,box
    def detail(k,box,role,basis,refs,**extra):
        features.append(dict(owner=k,view=v,role=role,box=box,basis=basis,refs=refs,
                             unit='package_pixels',not_hardware=True,**extra))
    vectors=sorted([b for q in native.get('quads',()) if (b:=pixels(frame,q,'page_points'))
                    and b[2]-b[0]>=10 and b[3]-b[1]>=5])
    boxes=vectors or [c['bbox'] for c in candidates]
    if len(boxes)>1500:
        scanned['limit']='dense_drawing'
        return
    # Detect repeated isolated bars even when there is no reference stack.
    # Unsupported motifs stay visible for review and never change quantities.
    symbols=[]
    budget=gray.size*4
    for z in sorted(boxes,key=area):
        if z[2]-z[0]<z[3]-z[1]:
            continue
        budget-=area(z)
        if budget<0:
            scanned['symbol_limit']=True
            break
        sig=bar_signature(gray,z)
        if sig and not any(same(z,a) for a,s in symbols):
            symbols.append((z,sig))
    scanned['repeated_symbols']=[z for z,s in symbols if any(
        z!=a and not intersection(z,a) and np.all(np.abs(np.subtract(s,t))<=[.1,.12,.08])
        and (abs(centre(z)[0]-centre(a)[0])<.12*(z[2]-z[0]) or
             abs(centre(z)[1]-centre(a)[1])<.12*(z[3]-z[1])) for a,t in symbols)]
    # A drawer-like mark is not itself a supply decision.
    seeds=defaultdict(list)
    for f,z in local_fields():
        if f['role']=='drawer' and f['status']!='conflict' and f['sources'][0][0]!='repeated_pull':
            seeds[f['owner']].append(z)
    for k,seed in seeds.items():
        if k not in owners or len(seed)<2:
            continue
        for z in repeat_pulls(gray,seed):
            if any(same(z,b) for _,b in local_fields()):
                continue
            parent=owners[k]['parent'] or k
            targets=[e for e,item in owners.items() if linked(parent,e)
                     and kind(item) in ('drawers','drawer set','upper','drawer')
                     and any(within(z,u) for u in registered[e]+rough[e])]
            if len(targets)==1:
                detail(targets[0],z,'drawer_candidate','matching_pull',[],reference=k,status='review')
    roots={r for path in data['routing']['scenarios'].values() for r in path['roots'] if r in owners}
    # Only a verified band anchors a row. Resolve a multi-wall feature by
    # registered parent and view, never by the order of the views.
    for root in sorted(roots):
        regions=list(registered[root])
        env=scanned.get('envelopes',{}).get(root)
        if env:
            regions.append(env['box'])
        for outer in regions:
            if kind(owners[root]) not in ('wardrobe','storage','cabinet','case','base','sideboard'):
                continue
            if any(within(z,outer) for _,z in local_fields()):
                continue
            faces=[k for k,e in owners.items() if linked(root,k) and kind(e)=='fronts'
                   and any(intersection(outer,u)>.45*area(outer) for u in rough[k])]
            if len(faces)!=1 and not (env and tags(outer,DOORTEXT+'|'+DRAWER)):
                continue
            row=lattice(boxes,outer,gray)
            for z in row:
                add(root,v,z,'package_pixels','unresolved_front',
                    ['registered_row',faces[0] if faces else root,outer],'candidate')
    # Closed door inside an explicitly identified component. Avoid inferring
    # several leaves from a horizontal dimension line crossing the door.
    for k,e in owners.items():
        if kind(e) not in ('fronts','shelving') or not rough[k]:
            continue
        if any(f['owner']==k or f['sources'][0][:2]==['registered_row',k] for f,_ in local_fields()):
            continue
        candidates=[z for z in boxes if tags(z,DOORTEXT) and
                    any(intersection(z,u)>.65*area(z) for u in rough[k])]
        # A displaced model zone cannot outweigh a closed door, its direct
        # label and a unique measured width in the same elevation.
        witnesses=[]
        if not candidates and kind(e)=='shelving' and k in roots:
            spans=data['explicit_spans']
            width=spans.get(k,{}).get('width')
            peers=[(s,t) for s,t in scanned.get('envelopes',{}).items() if s!=k
                   and s in roots and 'width' in spans.get(s,{})]
            if width and len(peers)==1 and sum(kind(owners[i])=='shelving' for i in roots)==1:
                peer,ref=peers[0]
                peer_width=spans[peer]['width']
                target=(ref['box'][2]-ref['box'][0])*width['mm']/peer_width['mm']
                candidates=[z for z in boxes if tags(z,CABINET_FACE) and abs(z[2]-z[0]-target)<max(2,.04*target)
                            and not intersection(z,ref['box'])]
                witnesses=width['refs']+peer_width['refs']
        if not candidates:
            continue
        outer=max(candidates,key=area)
        if all(same(outer,z) for z in candidates) and not any(same(outer,z) for _,z in local_fields()):
            add(k,v,outer,'package_pixels','door',['labelled_closed_face',tags(outer,DOORTEXT),witnesses],'candidate')
    for k,e in owners.items():
        role=kind(e)
        if role in ('drawers','drawer set','drawer'):
            references=[ref for ref,(b,t) in labels.items() if re.search(DRAWER,t,re.I)]
            if not references or not rough[k] or any(f['owner']==k for f,z in local_fields()):
                continue
            # Hidden drawers can cross two front leaves. Bound them with the
            # union of the intersecting registered leaves, then verify strokes.
            parent=e['parent']
            if parent and native:
                leaves=[z for f,z in local_fields() if f['owner']==parent and
                        any(intersection(z,u)>.1*area(u) for u in rough[k])]
                if leaves:
                    search=bounds(leaves)
                    clip=[(a+s)/frame['scale'] for a,s in zip(search,frame['origin']*2)]
                    slots=[z for slot in intervals(native['edges'],clip)
                           if (z:=pixels(frame,slot,'page_points')) and tags(z,DRAWER)
                           and any(intersection(z,u)>.55*area(z) for u in rough[k])]
                    for z in slots:
                        add(k,v,z,'package_pixels','drawer',['labelled_inside',tags(z,DRAWER)],'internal')
                    if slots:
                        continue
            # A label can sit below a shallow drawer, on the backing panel.
            # Co-centred inset frames sharing a caption describe one appearance.
            hits=[]
            for z in boxes:
                refs=tags(z,DRAWER)
                if not refs or z[2]-z[0]<=1.4*(z[3]-z[1]):
                    continue
                if tags(z,r'חיפוי|cladding|облицов'):
                    continue
                hits.append(z)
            for z in sorted(hits,key=area,reverse=True):
                if any(within(z,u) and area(u)>area(z) and set(tags(z,DRAWER))==set(tags(u,DRAWER))
                       and u[3]-u[1]<2.5*(z[3]-z[1]) for u in hits):
                    continue
                if any(same(z,u) for f,u in local_fields()) or any(same(z,a['box']) for a in features if a['view']==v):
                    continue
                possible=[r for r in roots if linked(r,k) and any(within(z,w) for w in registered[r])]
                if len(possible)==1 and links.get(k,{}).get('status') in ('shared','linked'):
                    add(possible[0],v,z,'package_pixels','drawer',['labelled_in_bay',k,tags(z,DRAWER)],'candidate')
                elif links.get(k,{}).get('status')=='item_zone' and any(intersection(z,u)>.5*area(z) for u in rough[k]):
                    detail(k,z,'drawer','item_zone',tags(z,DRAWER))
        if role in NICHES:
            for f,old in list(local_fields()):
                if f['role']!='fixed_panel' or not tags(old,NICHETEXT):
                    continue
                openings=[z for z in boxes if within(z,old) and .1<area(z)/area(old)<.9 and tags(z,NICHETEXT)
                          and any(intersection(z,u)>.60*area(z) for u in rough[k])]
                if openings and all(same(z,openings[0]) for z in openings):
                    cut=max(openings,key=area)
                    detail(k,cut,'opening','nested_closed_opening',tags(cut,NICHETEXT),host=f['owner'])
                    f.setdefault('openings_px',[]).append(cut)
        if role in SHELVES:
            info=data['attributes']['features'].get(e['role'],{})
            refs={ref for a in info.get('annotations',[]) if a['view']==v for ref in a['refs'] if ref in labels}
            refs.update(x['ref'] for x in e['evidence'].get('captions',[]) if x['view']==v and x['ref'] in labels)
            for ref in sorted(refs):
                if not re.search(r'מדף|полк|shelf',labels[ref][1],re.I):
                    continue
                x,y=centre(labels[ref][0])
                spans=[z for z in boxes if z[0]<=x<=z[2] and z[2]-z[0]>5*(z[3]-z[1])
                       and abs(centre(z)[1]-y)<3*(z[3]-z[1])
                       and any(intersection(z,u)>.4*area(z) for u in rough[k])]
                if len(spans)==1:
                    z=spans[0]
                    if not any(a['view']==v and same(z,a['box']) for a in features):
                        detail(k,z,'shelf','annotated_span',[ref])
    scanned['closed_candidates']=len(boxes)


def relate_details(data,frames,images,details):
    """A displaced callout may identify a second view, never a second unit.
    Require a dimensioned first view and identical physical level endpoints.
    """
    native=getattr(images,'geometry',{})
    for d in details:
        k=d['owner']
        if d['role']!='drawer' or d['basis']!='item_zone':
            continue
        interval=data['explicit_spans'].get(k,{}).get('front_interval')
        v=d['view']
        if not interval or v not in interval['views'] or v not in native:
            continue
        source=data['views'][v]
        y0,y1=[y+frames[v]['origin'][1] for y in d['box'][1::2]]
        captions=data['elements'][k]['evidence'].get('captions',[])
        for w in sorted({c['view'] for c in captions}-{v}):
            if w not in native or w not in frames or any(m['owner']==k and m['view']==w for m in details):
                continue
            other=data['views'][w]
            if (other['page']!=source['page'] or other['projection']==source['projection']
                    or other['frame']['rotate']!=source['frame']['rotate']):
                continue
            refs={c['ref'] for c in captions if c['view']==w}
            labels={ref:pixels(frames[w],b,'relative_1000') for ref,u,b,t in data['evidence']['labels']
                    if u==w and ref in refs and re.search(DRAWER,t,re.I)}
            candidates=[]
            for rect in native[w]['quads']:
                z=pixels(frames[w],rect,'page_points')
                if not z or z[2]-z[0]<1.4*(z[3]-z[1]):
                    continue
                if max(abs(y+frames[w]['origin'][1]-q) for y,q in zip(z[1::2],(y0,y1)))>1:
                    continue
                matches=[ref for ref,b in labels.items() if b and z[0]<centre(b)[0]<z[2]
                         and abs(centre(b)[1]-centre(z)[1])<2*(z[3]-z[1])]
                if matches:
                    candidates.append(dict(view=w,box=z,refs=sorted(matches),unit='package_pixels',
                        basis='same_page_levels',dimension_refs=interval['refs']))
            if len(candidates)==1:
                d.setdefault('appearances',[]).extend(candidates)
