"""Bounded local fallback for missing fields using original package pixels."""
import re
from types import SimpleNamespace
from io import BytesIO
from PIL import Image
import numpy as np
from ..surface_geometry import intervals
from .. import lab
from ..routing_evidence import WALL, kind
from ..concepts import MIRROR_CLADDING

DOOR_COVER=r'חיפוי\s+ע.ג דלת|door cladding|облицовк\w* двер'

CABINET_DOOR=r'דלת ארון|cabinet door|двер\w+ шкаф'


def inside(box,x,y):
    return box[0]<=x<=box[2] and box[1]<=y<=box[3]


def envelope(pixels,regions,ratio,*,span=None):
    """Closed outline for a whole unit only. Do not count decorative lines as doors."""
    if pixels.n!=3 or pixels.width*pixels.height>5_000_000:
        return
    gray=np.frombuffer(pixels.samples_mv,dtype=np.uint8).reshape(pixels.height,pixels.width,3)[:,:,1]
    ink=gray<176
    def vertical(k,y,b):
        # A subpixel vertical stroke can be split across two antialiased pixels.
        # Require sustained contrast with its local background as well as ink.
        stripe=gray[y:b+1,max(0,k-2):k+3]
        dark=stripe.min(axis=1).astype(int)
        return ((dark<176)|((dark<226)&(stripe.max(axis=1)-dark>=40))).mean()>.94
    lines=[]
    for y in np.flatnonzero(ink.sum(axis=1)>0.07*pixels.width):
        for x,z in intervals(ink[y]):
            if z-x>.07*pixels.width and (span is None or abs(z-x-span)<=max(2,.02*span)):
                lines.append((x,int(y),z))
    if len(lines)>350:
        return
    fits=[]
    for x,y,r in lines:
        for l,b,z in lines:
            if b-y<(3 if span else 25) or abs(x-l)+abs(r-z)>0.04*(r-x):
                continue
            if span and (b-y>.15*span or abs(x-l)+abs(r-z)>4):
                continue
            if ratio and abs((r-x)/(b-y)/ratio-1)>.035:
                continue
            if not any(inside(reg,(x+r)*500/pixels.width,(y+b)*500/pixels.height) for reg in regions):
                continue
            if not all(vertical(k,y,b) for k in (x,r)):
                continue
            if not any(max(abs(a-c) for a,c in zip(box,(x,y,r,b)))<=3 for box in fits):
                fits.append([x,y,r,b])
    if len(fits)==1:
        return fits[0]
    if len(fits)>1 and ratio:
        # A thick ink stroke can generate several nested rectangles. Merge
        # only if the entire interval is ink, never across a white gap.
        xs,ys,rs,bs=zip(*fits)
        if max(xs)-min(xs)>3 or max(rs)-min(rs)>3:
            return
        for edge in (ys,bs):
            if max(edge)-min(edge)>.02*(max(bs)-min(ys)):
                return
            if not ink[min(edge):max(edge)+1,max(xs):min(rs)].all():
                return
        return [min(xs),min(ys),max(rs),max(bs)]


def bar_signature(gray,box):
    """One isolated horizontal pull. Measure within the field, independent of crop scale."""
    x,y,r,b=map(round,box)
    if not (0<=x<r<=gray.shape[1] and 0<=y<b<=gray.shape[0]):
        return
    w,h=r-x,b-y
    if min(w,h)<12:
        return
    tile=gray[y:b,x:r]
    # Trim outlines. Require the same isolated symbol at two contrasts.
    center=tile[round(.09*h):round(.91*h),round(.1*w):round(.9*w)]
    base=float(np.median(center))
    signatures=[]
    for contrast in (.15,.22):
        ink=center<base*(1-contrast)
        runs=intervals(ink.any(1))
        if len(runs)!=1:
            return
        top,end=runs[0]
        spans=intervals(ink.any(0))
        if len(spans)!=1:
            return
        left,right=spans[0]
        length=right-left+1
        thickness=end-top+1
        if not (.12*w<=length<=.45*w and length>=4*thickness and
                abs(left+right+1-center.shape[1])<=.13*w and
                ink.sum()>=.65*length*thickness and 0<top<=end<center.shape[0]-1):
            return
        signatures.append((length/w,(round(.09*h)+(top+end+1)/2)/h,thickness/length))
    if abs(signatures[0][0]-signatures[1][0])<=.05:
        return signatures[0]


def repeated_fields(data,v,gray,fields,add):
    """Reconsider tentative loose contents only against a separate, labelled drawer stack."""
    elements=data['elements']
    by_role={}
    for k,e in elements.items():
        if e['scope']=='make' and e['existence']=='confirmed' and not e['possible_same_as']:
            by_role.setdefault(e['role'],[]).append(k)
    def allowed(k):
        return not any(row['polarity']=='excluded' and
            (not row['element_ids'] or {k,elements[k]['parent']}.intersection(row['element_ids']))
            for row in data['source_requirements'].values())
    seeds={}
    occupied=[]
    for f in fields:
        if f['view']!=v or f['unit']!='package_pixels':
            continue
        occupied.append(f['box'])
        k=f['owner']
        if f['role']!='drawer' or f['status']=='conflict' or not allowed(k):
            continue
        for source in f['sources']:
            if source[0]=='assumption' and data['assumptions'][source[1]].get('basis')=='bounded_handle_rows':
                sig=bar_signature(gray,f['box'])
                if sig:
                    seeds.setdefault((elements[k]['parent'] or k,source[1]),[]).append(sig)
                break
    if not seeds:
        return {}
    decisions={}
    for ref,a in sorted(data['assumptions'].items()):
        details=a.get('details') or {}
        if (a['status']!='assumed' or a.get('basis')!='repeated_isolated_silhouettes'
                or details.get('view')!=v or details.get('coordinate_unit')!='package_pixels'):
            continue
        owners=by_role.get(details.get('owner'),[])
        if len(owners)!=1 or not allowed(owners[0]):
            continue
        k=owners[0]
        if not any(data['observations'][o]['view']==v for o in data['front_regions'].get(k,())):
            continue
        boxes=details['regions']
        if len(boxes)<2:
            continue
        def overlaps(a,b):
            return max(a[0],b[0])<min(a[2],b[2]) and max(a[1],b[1])<min(a[3],b[3])
        if any(overlaps(box,other) for i,box in enumerate(boxes) for other in occupied+boxes[:i]):
            continue
        signs=[bar_signature(gray,box) for box in boxes]
        if not all(signs):
            continue
        # Normalized width, vertical centre, thickness / length. Reject mixed rows.
        matches=[]
        for (parent,seed),samples in seeds.items():
            if parent!=(elements[k]['parent'] or k) or len(samples)<2:
                continue
            med=np.median(samples,axis=0)
            if np.all(np.abs(np.array(samples+signs)-med)<=[.1,.12,.08]):
                matches.append(seed)
        if len(matches)!=1:
            continue
        for i,box in enumerate(boxes):
            add(k,v,box,'package_pixels','drawer',['repeated_pull',ref,i,matches[0]],'assumed')
        occupied.extend(boxes)
        decisions[ref]=dict(working='drawer',status='assumed',
            basis='repeated_pull',reference=matches[0],view=v,owner=k,count=len(boxes),
            alternative=a['working'],not_hardware=True)
    return decisions


def closed_front_grid(edges, boxes, ratio):
    """Recover only complete aligned rows within an independently sized case."""
    if len(edges)<3 or not ratio or ratio<=0 or min(np.diff(edges))<12:
        return []
    cols=[]
    for left,right in zip(edges,edges[1:]):
        tolerance=max(3,.05*(right-left))
        column=sorted((t,b) for x,t,r,b in boxes
                      if abs(x-left)<=tolerance and abs(r-right)<=tolerance)
        if not column or len(column)>32 or (cols and len(column)!=len(cols[0])):
            return []
        cols.append(column)
    rows=[]
    for row in zip(*cols):
        starts, ends=zip(*row)
        if max(np.ptp(starts),np.ptp(ends))>3 or min(ends)-max(starts)<8:
            return []
        t,b=float(np.median(starts)),float(np.median(ends))
        if rows and not 0<=t-rows[-1][1]<=max(6,.06*min(b-t,rows[-1][1]-rows[-1][0])):
            return []
        rows.append((t,b))
    if abs((edges[-1]-edges[0])/(rows[-1][1]-rows[0][0])/ratio-1)>.06:
        return []
    # Adjacent inner contours share the centre of the separator stroke.
    cuts=[rows[0][0],*((a[1]+b[0])/2 for a,b in zip(rows,rows[1:])),rows[-1][1]]
    return [[x,t,r,b] for t,b in zip(cuts,cuts[1:]) for x,r in zip(edges,edges[1:])]


def _recover_fronts(data,v,boxes,fields,add):
    proposal=data['assumptions'].get('fronts.columns',{})
    detail=proposal.get('details') or {}
    if (detail.get('view')!=v or proposal.get('basis')!='repeated_full_height_boundaries'
            or data['view_content'][v]!='Exterior' or any(f['view']==v for f in fields.values())):
        return
    owners=[k for k in data['scope']['make'] if data['elements'][k]['role']=='fronts'
            and any(data['observations'][i]['view']==v for i in data['elements'][k]['observations'])]
    if len(owners)!=1:return
    eid,=owners
    e=data['elements'][eid]
    check=data['aspect_checks'].get(e['parent'])
    if not check or e['possible_same_as'] or e['cells'] or e['existence']!='confirmed':return
    edges=detail.get('edges_px',[])
    if len(edges)!=proposal['working']+1:return
    cells=closed_front_grid(edges,[c['bbox'] for c in boxes],check['ratio'])
    for index,box in enumerate(cells):
        add(eid,v,box,'package_pixels','unresolved_front',
            ['closed_front_grid','fronts.columns',index],'assumed')


def read(data,images,fields,add,pending,frames,features):
    from .enrichment import scan
    covered={f['owner'] for f in fields.values()}
    revisions={}
    from use_cases.cycle_facts.raster_contours import raster_candidates
    elements=data['elements']
    accepted={'wall','cladding','door_cladding','upper','mirror','storage','cabinet','shelving','case','shelf'}
    missing=[k for k in data['scope'].get('make',[]) if k not in covered and kind(elements[k]) in accepted
             and not elements[k]['possible_same_as'] and elements[k]['existence']=='confirmed']
    zones={s['zone']['element'] for s in data['routing']['scope_links'].values()
           if 'zone' in s and s['zone']['role'] in ('fronts','cladding')}
    missing.extend(sorted(zones))
    scanned={}
    for v,projection in data['islands'].items():
        if projection not in ('Front elevation','Rear view','Side view') or data['view_content'][v]=='Context':
            continue
        local={k:[data['observations'][oid] for oid in data['front_regions'].get(k,())
                  if data['observations'][oid]['view']==v] for k in missing}
        local={k:rows for k,rows in local.items() if rows}
        symbols=any(a.get('basis')=='repeated_isolated_silhouettes' and
                    (a.get('details') or {}).get('view')==v for a in data['assumptions'].values())
        if v in {w for p in data['repeats'] for w in p['views'][1:]} or v not in frames:
            continue
        # Decode the already pinned RGB crop, never access a PDF in a worker.
        with Image.open(BytesIO(images[v])) as image:
            if image.width*image.height>5_000_000:
                pending.append(dict(view=v,reason='raster_size_limit'))
                continue
            pixels=SimpleNamespace(width=image.width,height=image.height,n=3,
                                   samples_mv=image.convert('RGB').tobytes())
        gray=np.frombuffer(pixels.samples_mv,dtype=np.uint8).reshape(pixels.height,pixels.width,3)[:,:,1]
        if symbols:
            revisions.update(repeated_fields(data,v,gray,list(fields.values()),add))
        boxes=raster_candidates(pixels)
        scanned[v]=dict(candidates=len(boxes),sha256=data['evidence']['images'][v])
        if projection=='Front elevation':
            if data['view_content'][v]=='Exterior' and data['aspect_checks']:
                scanned[v]['closed_boxes']=[list(c['bbox']) for c in boxes]
            _recover_fronts(data,v,boxes,fields,add)
            for eid,rows in local.items():
                check=data['aspect_checks'].get(eid)
                regions=[r['box'] for r in rows if r['kind']=='model_region']
                scale=data['span_checks'].get(v,{})
                measured=scale.get('spans',{}).get(eid)
                if measured and regions and kind(elements[eid]) in ('shelf','shelving'):
                    outline=envelope(pixels,regions,None,span=measured['px'])
                    if outline:
                        scanned[v].setdefault('envelopes',{})[eid]=dict(box=outline,unit='package_pixels',
                            dimension_refs=measured['refs']+scale['refs'],basis='closed_with_registered_span')
                elif check and regions and kind(elements[eid]) in {'cabinet','storage','case'}:
                    outline=envelope(pixels,regions,check['ratio'])
                    if outline:
                        scanned[v].setdefault('envelopes',{})[eid]=dict(box=outline,unit='package_pixels',
                            dimension_refs=check['refs'],basis='closed_with_matching_aspect')
        labelled=[]
        for cell in boxes:
            box=cell['bbox']
            cx=(box[0]+box[2])*500/pixels.width
            cy=(box[1]+box[3])*500/pixels.height
            tags={ref:t for ref,w,(x,y,r,b),t in data['evidence']['labels'] if w==v and
                  inside(box,(x+r)*pixels.width/2000,(y+b)*pixels.height/2000)}
            owners={}
            for eid,rows in local.items():
                e=elements[eid]
                role=kind(e)
                info=data['attributes']['features'].get(e['role'],{})
                near=any(r.get('kind')=='model_region' and r.get('box') and inside(r['box'],cx,cy) for r in rows)
                if eid in zones:
                    refs=sorted(t['ref'] for t in e['evidence']['captions']
                                if t['placement']=='inside' and t['view']==v and t['ref'] in tags)
                    if near and refs:
                        owners[eid]=('unresolved_front' if role=='fronts' else 'fixed_panel',refs,'unknown')
                    continue
                if role=='shelf':
                    continue
                if role=='upper':
                    refs=sorted(set(tags).intersection(info.get('refs',[])))
                    if refs and info.get('fronts'):
                        owners[eid]=('unresolved_front',refs,info.get('operation','unknown'))
                    continue
                rx={'wall':WALL,'cladding':WALL,'door_cladding':DOOR_COVER,'mirror':MIRROR_CLADDING}.get(role,CABINET_DOOR)
                refs=sorted(ref for ref,t in tags.items() if re.search(rx,t,re.I))
                if not refs:
                    continue
                if rx==CABINET_DOOR:
                    # A door annotation alone cannot turn a closed dimension
                    # rectangle into a cabinet face. Require independent support.
                    if near:
                        pending.append(dict(view=v,box=box,element=eid,refs=refs,
                                            reason='door_outline_unverified'))
                    continue
                if role in ('wall','cladding'):
                    labelled.append((eid,cell,refs,near))
                if near:
                    owners[eid]=('fixed_panel',refs,'unknown')
            if len(owners)==1:
                eid,(field,refs,motion)=next(iter(owners.items()))
                if eid in zones:
                    if not any(f['view']==v and f['unit']=='package_pixels' and f['box']==box
                               for f in fields.values()):
                        add(eid,v,box,'package_pixels',field,['conditional_zone',cell['id'],refs],
                            'assumed',motion,claim=eid)
                else:
                    add(eid,v,box,'package_pixels',field,['aligned_raster',cell['id'],refs],'candidate',motion)
            elif owners:
                pending.append(dict(view=v,candidate=cell['id'],reason='competing_field_owners'))
        # Approximate regions may stop short of an edge. Extend only a
        # uniquely owned and independently labelled contiguous panel row.
        for eid,cell,refs,near in labelled:
            if near or len({k for k,c,_,_ in labelled if c is cell})!=1:
                continue
            l,t,r,b=cell['bbox']
            if any(k==eid and anchored and max(abs(t-c['bbox'][1]),abs(b-c['bbox'][3]))<=5
                   and min(abs(l-c['bbox'][2]),abs(r-c['bbox'][0]))<=6
                   for k,c,_,anchored in labelled):
                add(eid,v,cell['bbox'],'package_pixels','fixed_panel',
                    ['adjacent_labelled_cell',cell['id'],refs],'candidate')
        from .access import recover
        recover(data,v,frames[v],getattr(images,'geometry',{}).get(v,{}),fields,scanned[v],add)
        scan(data,v,frames[v],getattr(images,'geometry',{}).get(v,{}),gray,boxes,fields,
             scanned[v],features,add)
    return scanned,revisions
