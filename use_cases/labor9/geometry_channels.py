"""Independent raster evidence. Never report an OCR reading as native PDF text."""
from collections import defaultdict
from statistics import median
from .casework_resolution import centre
import numpy as np
from .local_marks import pixels,inspect_package

def attach(pack,roles,views,*,marks=None):
    """Retain pixel witnesses separately from native contours."""
    images={m['view']:m for m in pack['media']}
    blank={k for k,f in views.items() if not any(f[x] for x in ('lines','quads','ticks','words','strokes'))}
    if blank and marks is None:
        ev=pack['evidence']
        local=dict(ev,views=[dict(x,projection_hint=roles[x['view']]) for x in ev['views'] if x['view'] in blank])
        marks=inspect_package(dict(media=[images[k] for k in blank],evidence=local))
    for v,f in views.items():
        if f['words']:continue
        img=pixels(images[v]['png'])
        l,t,r,b=f['clip']
        def ink(box):
            x,y,a,c=box
            roi=img[max(0,int((y-t)*len(img)/(b-t))):round((c-t)*len(img)/(b-t)),
                    max(0,int((x-l)*img.shape[1]/(r-l))):round((a-l)*img.shape[1]/(r-l))]
            return bool(roi.size and np.count_nonzero(roi)>=max(4,.02*roi.size) and roi.mean()<.85)
        f['ocr_ink']={k for k,q in {**f['readings'],**f['labels']}.items() if ink(q[0])}
        if v not in blank:continue
        f['pixel_spans']={}
        for k,q in marks.items():
            if q['view']!=v or 'axis' not in q or k not in f['ocr_ink']:continue
            _,s,mm=f['readings'][k]
            if not mm or mm<=0 or not s.replace('.','',1).isdigit():continue
            i='xy'.index(q['axis'])
            def coord(x,a):return round((l,t)[a]+x*(r-l,b-t)[a]/(q['width'],q['height'])[a],3)
            f['pixel_spans'][k]=dict(axis=q['axis'],lo=coord(q['start'],i),hi=coord(q['end'],i),
                                      line=coord(q['line'],1-i),mm=mm,source='raster_witnesses')

def inline(frame,axis,line,lo,hi):
    # OCR may bridge a central text-sized gap only with ink and both arms.
    from .dimension_lines import continuous
    j=1-axis
    matches=set()
    for k,(box,t,n) in frame['readings'].items():
        if k not in frame.get('ocr_ink',()) or not n or not t.isdecimal():continue
        l,r=box[axis],box[axis+2]
        if not (box[j]<=line<=box[j+2] and lo<l<r<hi and r-l<.45*(hi-lo)):continue
        if abs(l+r-lo-hi)>.12*(hi-lo):continue
        if continuous(frame['lines'],axis,line,lo,l) and continuous(frame['lines'],axis,line,r,hi):
            matches.add(t)
    return sorted(matches)

def by_scale(frame,found,ledger):
    """Resolve a collision only with independent physically located controls."""
    if not frame.get('ocr_ink') or frame['words']:return found
    groups=defaultdict(list)
    for k,s in found.items():
        if k in frame['ocr_ink'] and s['mm']>0:
            groups[s['axis'],s['lo'],s['hi'],s['line']].append(k)
    ratio=lambda k:(found[k]['hi']-found[k]['lo'])/found[k]['mm']
    # One vote per physical span; require agreement with a different
    # interval and a second independent control or a transverse witness.
    def proof(key,k):
        return [min(c,key=lambda j:abs(ratio(j)/ratio(k)-1)) for x,c in groups.items() if x!=key
                and len({found[j]['mm'] for j in c if abs(ratio(j)/ratio(k)-1)<.05})==1]
    removed=set()
    for key,ks in groups.items():
        # Compare only with other positions on this dimension line. A
        # neighbouring detail on the same sheet can have a different scale.
        axis,lo,hi,line=key
        controls=[ids for (a,l,h,y),ids in groups.items()
                  if a==axis and y==line and (l,h)!=(lo,hi) and h-l>0
                  and len({found[j]['mm'] for j in ids})==1]
        refs=[min(ids) for ids in controls]
        if len(refs)<2 or len({found[j]['mm'] for j in refs})<2:continue
        scale=median(ratio(j) for j in refs)
        agreed=[j for j in refs if abs(ratio(j)/scale-1)<.025]
        if len({found[j]['mm'] for j in agreed})<2:continue
        # A small familiar discrepancy still needs tight agreement with
        # two distinct, independently located lengths.
        good=[k for k in ks if abs(ratio(k)/scale-1)<.025]
        if len({found[k]['mm'] for k in good})==1:
            for k in ks:
                if abs(ratio(k)/scale-1)<.085 or ledger[k]['status']!='unresolved':continue
                ledger[k]=dict(status='rejected',reason='contradicts calibrated intervals on same line',
                               source=min(good),scale_refs=sorted(agreed))
                removed.add(k)
    for key,ks in groups.items():
        if len({found[k]['mm'] for k in ks})<2:continue
        possible={}
        for k in ks:
            peers=proof(key,k)
            if len(peers)>=2 or any(found[j]['axis']!=key[0] for j in peers):
                possible.setdefault(found[k]['mm'],(k,peers))
        if len(possible)!=1:continue
        winner,peers=next(iter(possible.values()))
        if not any(found[j]['mm']!=found[winner]['mm'] for j in peers):continue
        for k in ks:
            if abs(ratio(k)/ratio(winner)-1)<.15:continue
            if ledger[k]['status']!='unresolved':continue
            ledger[k]=dict(status='rejected',reason='inconsistent OCR scale on shared endpoints',
                           source=winner,scale_refs=sorted(peers))
            removed.add(k)
    result={k:v for k,v in found.items() if k not in removed}
    split_ocr(frame,result,ledger)
    return result

def split_ocr(frame,found,ledger):
    """A fused OCR token must overlap both independent glyph boxes. Only
    recover an existing reading, never invent a number from the drawing scale."""
    readings=frame['readings']
    for k,s in list(found.items()):
        box,token,n=readings[k]
        if k not in frame['ocr_ink'] or not token.isdigit() or len(token)<2:continue
        if ledger[k]['status']!='unresolved':continue
        length=s['hi']-s['lo']
        line={j:q for j,q in found.items() if j!=k and q['line']==s['line'] and q['axis']==s['axis']
              and q['mm']>0 and j in frame['ocr_ink'] and ledger[j]['status']=='unresolved'}
        controls={q['lo']:j for j,q in line.items() if q['hi']-q['lo']>5*length}
        refs=sorted(controls.values())
        if len({line[j]['mm'] for j in refs})<2:continue
        scales=[(line[j]['hi']-line[j]['lo'])/line[j]['mm'] for j in refs]
        scale=median(scales)
        if max(scales)>1.05*min(scales) or scale*n<2*length:continue
        i='xy'.index(s['axis'])
        def overlaps(j):
            b=readings[j][0]
            return all(a<y and x<b1 for a,b1,x,y in zip(b[:2],b[2:],box[:2],box[2:]))
        pairs=[]
        for j,q in line.items():
            if not overlaps(j) or min(abs(q['hi']-s['lo']),abs(q['lo']-s['hi']))>.25:continue
            if abs(q['hi']-q['lo']-scale*q['mm'])>max(.65,.055*scale*q['mm']):continue
            t=readings[j][1]
            for r,(b,u,mm) in readings.items():
                if not mm or not u.isdigit() or r in found or r not in frame['ocr_ink']:continue
                if ledger[r]['status']!='unresolved' or not overlaps(r) or token not in (t+u,u+t):continue
                if abs(centre(b)[i]-(s['lo']+s['hi'])/2)>1.25*(b[i+2]-b[i]):continue
                if abs(length-scale*mm)<=max(.65,.055*length):pairs.append((j,r))
        if len(pairs)==1:
            j,r=pairs[0]
            del found[k]
            found[r]=dict(s,mm=readings[r][2],source='scaled_column',scale_refs=refs)
            ledger[k]=dict(status='rejected',reason='fused neighbouring OCR readings',source=r,adjacent=j,scale_refs=refs)

def pixel_overlay(pack,raw,review,frames):
    """For a repeated plan validated from raster marks, preserve directly
    identified cabinet geometry. No estimated widths or finish analogies."""
    from . import casework_resolution as cr
    if not any('pixel_spans' in f for f in frames.values()):return
    base=cr.resolve(pack,raw,review)
    if base.get('profile')=='general' or not base['effective'].get('layout'):return
    if not all(any(k in f.get('pixel_spans',{}) for f in frames.values() for k in d['refs'])
               for d in base['effective']['dimensions'].values() if d['owner'] in ('item','library','cabinet')):return
    base['vector_evidence']=dict(plans={},front=None,method='raster_only',cladding=dict(regions=[],corner=[],other_notes=[]))
    base['raster_only']=True
    return base
