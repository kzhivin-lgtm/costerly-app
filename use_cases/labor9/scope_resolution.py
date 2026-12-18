"""Local scope evidence for labelled panel runs. Reference examples never set quantities or finishes."""
from collections import Counter
import math,re
import numpy as np
from . import lab
from .surface_checks import has
from .casework_resolution import only,centre

def wall(text):
    return has('cladding',text) or bool(re.search(r'חיפוי\s+קירות|стенов\w* панел|wall panel(?:s|l?ing)?\b',text,re.I))

def description_value(row):
    """Accept one OCR substitution in a known heading only before a
    delimiter. Never fuzzy-match product text or material notes."""
    m=re.match(r'^(?:ת[י]?אור\s*פרי[טמם]|description|описание)\s*:?\s*',row,re.I)
    if m:return row[m.end():]
    head,sep,value=row.partition(':')
    if not sep:return
    head=''.join(head.casefold().split())
    for expected in ('תיאורפריט','תאורפריט','description','описание'):
        if len(head)==len(expected) and sum(a!=b for a,b in zip(head,expected))==1:
            return value.strip()

def title_lines(ev):
    rows=[re.sub(r'^p\d+\s+','',s) for s in ev['sheet_text']]
    for i,row in enumerate(rows):
        value=description_value(row)
        if value is not None:yield value or (rows[i+1] if i+1<len(rows) else '')

def hatch(points,box):
    """Local point-pair directions, normalized by dot spacing, independent of page origin."""
    l,t,r,b=box
    pts=points[(points[:,0]>l)&(points[:,0]<r)&(points[:,1]>t)&(points[:,1]<b)]
    if len(pts)<80:return None
    density=len(pts)/((r-l)*(b-t))
    # Bounded, deterministic sample. Keep displacements rather than absolute pixel positions.
    sample=pts[np.linspace(0,len(pts)-1,min(384,len(pts)),dtype=int)]
    counts=Counter()
    for chunk in np.array_split(sample,6):
        delta=(chunk[:,None,:]-pts[None,:,:])*math.sqrt(density)
        dx,dy=delta[:,:,0],delta[:,:,1]
        offsets=delta[(dx>=0)&(dx<5.6)&(abs(dy)<5.6)&(dx*dx+dy*dy>1)]
        counts.update(map(tuple,np.rint(offsets*6).astype(int).tolist()))
    peaks=[list(k) for k,n in counts.most_common(20) if n>.09*len(sample)]
    return dict(density=round(density,5),peaks=peaks) if len(peaks)>=6 else None

def similar(a,b):
    if not a or not b:return False
    # Require several recurring displacements, not just a sparse grey area.
    def coverage(x,y):
        return sum(any(abs(u-i)<=1 and abs(v-j)<=1 for i,j in y) for u,v in x)/len(x)
    return min(coverage(a['peaks'],b['peaks']),coverage(b['peaks'],a['peaks']))>=.5

def drawing_frame(pg,reg):
    """Return the transformed clip and the same native-to-crop rotation as extract."""
    import pymupdf as pdf
    angle=reg.get('rotate',0)
    lab.require(angle in (0,90,180,270),'unsupported rotation')
    coords=reg.get('frame') or lab.coords(reg)
    size=[pg.rect.width,pg.rect.height]
    source=reg.get('source_size') or [math.ceil(s*200/72) for s in size]
    clip=[n*z/d for n,z,d in zip(coords,size*2,source*2)]
    if not (angle or pg.rotation):return clip,None
    turn=pdf.Matrix(1,1).prerotate(angle)
    return tuple(pdf.Rect(clip)*turn),pg.rotation_matrix*turn

def frame(doc,pack,meta,v):
    m=next(m for m in pack['media'] if m['view']==v)
    pg=doc[m['page']-1];reg=meta['crop_frames'][v]
    import pymupdf as pdf
    lab.require(reg.get('page',m['page'])==m['page'],'unsupported frame')
    (left,top,right,bottom),turn=drawing_frame(pg,reg)
    def orient(q):return tuple(pdf.Rect(q)*turn) if turn is not None else q
    def box(b):
        return [a+n*s/1000 for a,n,s in zip([left,top]*2,b,[right-left,bottom-top]*2)]
    quads=set();dots=set()
    for path in pg.get_cdrawings():
        x,y,u,w=orient(path['rect'])
        if u<left or x>right or w<top or y>bottom:continue
        if x==u and y==w and path['items'][0][0]=='l':dots.add((x,y))
        for item in path['items']:
            if item[0] not in ('qu','re'):continue
            if item[0]=='qu':
                xx,yy=zip(*item[1]);q=(min(xx),min(yy),max(xx),max(yy))
            else:q=item[1]
            q=orient(q)
            if left<=q[0]<q[2]<=right and top<=q[1]<q[3]<=bottom and q[2]-q[0]>15 and q[3]-q[1]>15:quads.add(tuple(round(a,2) for a in q))
    dots=np.array(sorted(dots)).reshape((-1,2))
    panels=[]
    for fid,vid,b,text in pack['evidence']['labels']:
        if vid!=v or not wall(text):continue
        x,y=centre(box(b))
        rect=only(q for q in quads if q[0]<x<q[2] and q[1]<y<q[3])
        if not rect:continue
        panels.append(dict(ref=fid,view=v,box=list(rect),text=text,hatch=hatch(dots,rect)))
    return panels,sorted(quads),dots

def build_reference(doc,pack,meta,reference,prior):
    # Explicitly named reference only. Never propagate another item's 'likely' decision.
    lab.require(lab.snapshot_digest(pack)==meta['package_sha256']==reference['source'],'foreign reference')
    lab.require(all(meta[k]==prior[k] for k in ['company','run','source_sha256','registry_sha256'])
                and meta['object']!=prior['object'],'not a distinct mark in the same source')
    ev=pack['evidence']
    lab.require(reference['effective']['wall_cladding'] and any(wall(s) for s in title_lines(ev)),'not a confirmed cladding exemplar')
    panels=[]
    for m in pack['media']:
        if m.get('projection_hint')!='elevation':continue
        rows,_,_=frame(doc,pack,meta,m['view'])
        panels.extend(x for x in rows if x['hatch'])
    return dict(mark=meta['object'],source=meta['source_sha256'],package=meta['package_sha256'],examples=panels)

def signals(doc,pack,meta,base):
    lab.require(lab.snapshot_digest(pack)==meta['package_sha256']==base['source'],'foreign target')
    ev=pack['evidence'];layout=base['effective']['layout'];vec=base['vector_evidence']
    if base.get('profile')=='general':
        panels=[dict(ref=k,view=v,text=t) for k,v,_,t in ev['labels'] if wall(t) and k not in base['weak_ocr']]
        bindings={ref:q['key'] for row in base.get('wall_registration',{}).get('rows',[]) for q in row['groups']
                  if q['kind']=='cladding' and base['source_scope'][q['claim']]=='make'
                  for ref in q['refs']+q.get('plan_refs',[])}
        return dict(profile='general',panels=panels,scope=base['source_scope'],side_links=[],bindings=bindings)
    cl=vec['cladding'];cab=layout['cabinet'];front=vec.get('front')
    sides={q['ref']:q['location'] for q in cl['regions']}
    rows=[];matched=[];side_spans=[];controls=[];discarded=[]
    for v in layout['batten_bounds_px']:
        items,quads,dots=frame(doc,pack,meta,v)
        candidates=[item for item in items if item['ref'] in sides]
        discarded.extend(x['ref'] for x in items if x['ref'] not in sides)
        above=[x['box'] for x in candidates if sides[x['ref']]=='above_joinery']
        for x in candidates:rows.append(dict(**x,zone=sides[x['ref']]))
        if v==cab['view'] and front:
            for i,(l,t,r,b) in enumerate(front['boxes'],1):
                # Only use upper panels within a continuous run of wall callouts.
                panel=only(q for q in quads if max(abs(q[0]-l),abs(q[2]-r),abs(q[3]-t))<.15)
                if panel and any(abs(a[3]-panel[3])<.15 and a[0]<=panel[2] and a[2]>=panel[0] for a in above):
                    matched.append(i)
                controls.append(dict(view=v,front=i,hatch=hatch(dots,(l,t,r,b))))
        pages={m['view']:m['page'] for m in pack['media']}
        plan=only(q for k,q in vec['plans'].items() if pages[k]==pages[v])
        if not plan or not plan['cladding_refs']:continue
        for x in candidates:
            if sides[x['ref']]!='beside_library':continue
            l,t,r,b=x['box']
            if not any(max(abs(a[0]-l),abs(a[2]-r),abs(a[3]-t))<.15 for a in above):continue
            width=(r-l)/plan['scale']
            for key,dim in plan['details'].items():
                if dim['role']=='cladding_run' and abs(dim['mm']-width)<2:
                    side_spans.append(dict(ref=x['ref'],plan_label=plan['cladding_refs'],size_ref=key,scaled_mm=round(width,2)))
    return dict(source=meta['source_sha256'],mark=meta['object'],panels=rows,aligned=matched,front_count=cab['touch_fronts'],
                side_links=side_spans,corner_refs=cl['corner'],controls=controls,unused_labels=discarded,
                titles=list(title_lines(ev)),notes=[s for s in ev['sheet_text'] if wall(s)]+
                [text for _,_,_,text in ev['labels'] if wall(text) and re.search(NEGATIVE+'|'+POSITIVE+'|'+OTHER,text,re.I)])

def analogies(current,ref):
    if not ref:return [],[]
    lab.require(ref['source']==current['source'] and ref['mark']!=current['mark'],'cross-document match')
    examples=ref['examples']
    matches=[];controls=[]
    for item in current['panels']:
        peers=[q['ref'] for q in examples if wall(item['text']) and wall(q['text']) and similar(item['hatch'],q['hatch'])]
        if peers:matches.append(dict(zone=item['zone'],view=item['view'],ref=item['ref'],examples=peers))
    for door in current['controls']:
        if any(similar(door['hatch'],q['hatch']) for q in examples):controls.append(door['front'])
    return matches,controls

# This stage assesses supply evidence, not price or approval. A match with another mark
# is corroboration only. A location label or generic finish cannot authorize supply.
NEGATIVE=r'לא\s+כולל|לא\s+לביצוע|ע["״”]?י\s+אחר|קיי[םמת]|מחוץ\s+להצעה|\bby others\b|\bexisting\b|\bexcluded\b|not (?:in scope|included)|не вход|не включ|существующ|другим подрядчиком'
POSITIVE=r'כולל\s+(?:את\s+)?חיפוי|לביצוע\s+(?:ה)?נגר|supply and install|includes? wall (?:cladding|panell?ing)|включить|входит в заказ|изготовить'
OTHER=r'(?:see item|under item|отдельн\w* позици|см\. позиц|לפי פריט|ראה פריט|פריט נפרד)'

def text_scope(obs):
    positive=[];negative=[]
    def evidence(line,from_title):
        if not wall(line):return
        if re.search(NEGATIVE+'|'+OTHER,line,re.I):
            negative.append(line)
        elif from_title or re.search(POSITIVE,line,re.I):
            positive.append(line)
    for lines,flag in [(obs['titles'],True),(obs['notes'],False)]:
        for line in lines:
            for clause in re.split(r'[;\n]',line):evidence(clause,flag)
    return sorted(set(positive)),sorted(set(negative))

def decide(obs,ref=None):
    if obs.get('profile')=='general':
        zones={}
        for p in obs['panels']:
            zone=obs.get('bindings',{}).get(p['ref'])
            if zone:zones.setdefault(zone,dict(status='included',refs=[]))['refs'].append(p['ref'])
            else:zones[p['ref']]=dict(status='review',view=p['view'])
        return dict(zones=zones,scope=obs['scope'],ready_for_blocks=False)
    matches,also_doors=analogies(obs,ref)
    positive,negative=text_scope(obs)
    verdicts={}
    for zone in ('above_joinery','beside_library'):
        local=[p for p in obs['panels'] if p['zone']==zone and wall(p['text'])]
        ids={p['ref'] for p in local}
        views={p['view'] for p in local}
        signals=[]
        if local:signals.append('local_wall_callout')
        if len(views)>=2:signals.append('multiple_elevations')
        analogue=any(m['zone']==zone and m['ref'] in ids for m in matches)
        if zone=='above_joinery':
            aligned=obs['front_count']>=2 and sorted(set(obs['aligned']))==list(range(1,obs['front_count']+1))
            mitre=any(q['view'] in views for q in obs['corner_refs'])
            if aligned:signals.append('front_seams_continue')
            if mitre:signals.append('mitred_joint')
            linked=aligned and len(views)>=2
            specific=mitre
        else:
            linked=any(q['ref'] in ids and q['plan_label'] for q in obs['side_links'])
            if linked:signals.append('dimension_and_plan_leader')
            specific=False
        # An independently linked detail or a confirmed convention must corroborate
        # the local alignment. Repeated drawings and repeated OCR are not votes.
        if analogue:signals.append('same_document_confirmed_panel_convention')
        if positive and negative:state='unresolved'
        elif negative:state='excluded'
        elif positive and local:state='included'
        elif linked and local and (specific or analogue):state='likely_included'
        else:state='unresolved'
        verdicts[zone]=dict(status=state,reasons=signals,labels=sorted(ids),
                            requires_scope_confirmation=state in ('unresolved','likely_included'))
    return dict(zones=verdicts,direct_inclusion=positive,direct_exclusion=negative,
                reference=ref['mark'] if ref else None,matches=matches,
                other_fronts_with_same_hatch=also_doors,release_to_estimate=False)
