"""Local duplicate evidence, anchored to independently located printed spans.
Never create a dimension, rewrite an observation, or infer an owner from a value.
"""
from collections import defaultdict,Counter
from statistics import median
import re
from .casework_resolution import centre


def printed_fragments(readings, claims):
    """Two OCRs of one label. A different nearby dimension is never a fragment.

    Require the complete printed integer with thousands spacing, the same
    footprint, and the exact same digits in the other reading(s).
    """
    from .freeze_marks import area, intersection
    by_view=defaultdict(list)
    for mid,views,raw,mm,box,_ in readings:
        if len(views)==1 and box and area(box)>0:
            by_view[views[0]].append((mid,raw.strip(),mm,box))
    matches=defaultdict(set)
    for rows in by_view.values():
        for key,text,mm,box in rows:
            parts=text.split()
            if (len(parts)!=2 or not re.fullmatch(r'[1-9]\d{0,2}\s+\d{3}',text)
                    or int(''.join(parts))!=mm or claims[key]['status']!='usable'):
                continue
            pieces=defaultdict(list)
            for other,literal,value,b in rows:
                if other==key or value==mm:continue
                if area(intersection(box,b)) < .55 * area(b):continue
                if literal in ('.'.join(parts),','.join(parts)):
                    matches[other].add(key)
                if literal in parts:
                    pieces[literal].append((other,b))
            left,right=map(pieces.get,parts)
            if not left or not right or len(left)!=1 or len(right)!=1:continue
            (a,x),=left
            (b,y),=right
            # Text can be rotated. One axis must separate the fragments
            # and the other must place them on the same line.
            if sum(x[i+2]<=y[i] or y[i+2]<=x[i] for i in (0,1))!=1:continue
            for k in (a,b):matches[k].add(key)
    return {k:next(iter(refs)) for k,refs in matches.items() if len(refs)==1}

def one_to_one(pairs):
    sources=Counter(a for a,b in pairs);targets=Counter(b for a,b in pairs)
    return {a:b for a,b in pairs if sources[a]==targets[b]==1}

def fit_group(boxes,spans,possible,axis,reverse):
    # Fit a scale about a crop edge. Rotation determines which edge was
    # originally zero. The other axis is an independent line constraint.
    cross=1-axis
    def mid(k):
        x=centre(boxes[k])[axis]
        return 1-x if reverse else x
    def size(k,i):return boxes[k][i+2]-boxes[k][i]
    def good_pair(k,r,factor,decimal=1):
        if abs(mid(k)*decimal-factor*mid(r))>.016:return False
        if abs(centre(boxes[k])[cross]-centre(boxes[r])[cross])>min(.016,.65*size(r,cross)):return False
        if not .5<=size(k,cross)/size(r,cross)<=2:return False
        return .5<=size(k,axis)*decimal/(factor*size(r,axis))<=1.75
    # Vote by relative scale, then refit from unique anchors. Bins are only
    # proposals: each accepted box must still match a single printed interval.
    seeds=defaultdict(set)
    for k,r in possible:
        if mid(r)<.06:continue
        f=mid(k)/mid(r)
        if not .35<f<3 or abs(f-1)<.07 or not good_pair(k,r,f):continue
        for bucket in (int(f*20),int(f*20)+1):
            seeds[bucket].add((k,r))
    fits={}
    for group in seeds.values():
        if len(group)<4:continue
        f=median(mid(k)/mid(r) for k,r in group)
        direct=one_to_one([(k,r) for k,r in possible if good_pair(k,r,f)])
        if len(direct)<4:continue
        f=median(mid(k)/mid(r) for k,r in direct.items())
        direct=one_to_one([(k,r) for k,r in possible if good_pair(k,r,f)])
        if len(direct)<4:continue
        refs=set(direct.values())
        if len({round(mid(r),2) for r in refs})<3:continue
        if max(mid(r) for r in refs)-min(mid(r) for r in refs)<.2:continue
        if len({spans[r]['mm'] for r in refs})<2:continue
        signatures={(spans[r]['axis'],spans[r]['line']) for r in refs}
        if len(signatures)<2:continue
        # A decimal shift at a normalization boundary is a separate hypothesis.
        # Only accept it for out-of-frame predictions with support from two
        # independent chains. A tiny box or a leftover value alone never wins.
        extra=[]
        for k,r in possible:
            if k in direct or r in refs or mid(r)*f<=1 or not good_pair(k,r,f,10):continue
            s=spans[r]
            if s['axis']!='xy'[axis]:continue
            peers=[q for q in refs if spans[q]['axis']==s['axis'] and spans[q]['line']==s['line']]
            if len(peers)<2:continue
            if not any(min(abs(spans[q]['hi']-s['lo']),abs(spans[q]['lo']-s['hi']))<.25 for q in peers):continue
            extra.append((k,r))
        folded=one_to_one(extra)
        if len({spans[r]['line'] for r in folded.values()})<2:folded={}
        fits[tuple(sorted(direct.items()))]=(direct,folded,axis,reverse,round(f,7))
    return list(fits.values())

def crop_repeat(boxes,spans,possible):
    """Require a single non-degenerate coordinate transformation of a
    complete set. A repeated value by itself cannot identify a witness."""
    if not 3<=len(possible)<=128:return {}
    keys={k for k,r in possible};refs={r for k,r in possible}
    if len(keys)!=len(refs) or len(refs)<3 or len({spans[r]['mm'] for r in refs})<2:return {}
    if len({spans[r]['axis'] for r in refs})<2:return {}
    pts={k:centre(boxes[k]) for k in keys|refs}
    # Positive, independent axis scaling preserves sorted marginal coordinates.
    scales=[]
    for i in (0,1):
        a=sorted(pts[r][i] for r in refs);b=sorted(pts[k][i] for k in keys)
        if a[-1]-a[0]<.15 or min(a+b)<0:return {}
        f=sum(x*y for x,y in zip(a,b))/sum(x*x for x in a)
        if not .6<f<1.6 or abs(f-1)<.03:return {}
        scales.append(f)
    a,b=pts[min(refs,key=lambda r:(pts[r],r))],pts[max(refs,key=lambda r:(pts[r],r))]
    if max(abs((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0])) for x,y in map(pts.get,refs))<.012:return {}
    matches=one_to_one([(k,r) for k,r in possible if all(
            abs(pts[k][i]-pts[r][i]*scales[i])<.008 for i in (0,1))])
    if set(matches)!=keys or set(matches.values())!=refs:return {}
    return {k:dict(status='duplicate',source=r,basis='rescaled_pdf_group',
                evidence=dict(scale=[round(t,4) for t in scales],count=len(keys),
                              witness=[spans[r][a] for a in ('axis','line','lo','hi')])) for k,r in matches.items()}

def recover(view,ledger,spans,located):
    """Only unlocated readings can be retired as coordinate duplicates."""
    if not view.get('clip') or not view.get('reading_lanes'):return {}
    clip=view['clip']
    boxes={};anchors=defaultdict(list);candidates=defaultdict(list)
    for k,(b,text,mm) in view['readings'].items():
        if not mm or mm<=0:continue
        lane=view['reading_lanes'].get(k)
        if not lane:continue
        boxes[k]=[(v-clip[i%2])/(clip[2+i%2]-clip[i%2]) for i,v in enumerate(b)]
        if any(boxes[k][i]>=boxes[k][i+2] for i in (0,1)):continue
        if k in spans and spans[k]['source']=='pdf_text' and ledger[k]['status']=='unresolved':
            anchors[lane,text,mm].append(k)
        elif k not in located and ledger[k]['status']=='unresolved':
            # Do not move a genuine local text token to a different dimension.
            if any(t==text and all(lo-1<=x<=hi+1 for x,lo,hi in zip(pt,b,b[2:]))
                   for pt,t in view['words']):continue
            candidates[lane].append((k,text,mm))
    result={}
    for lane,rows in candidates.items():
        if len(rows)<3:continue
        possible=[(k,r) for k,t,mm in rows for r in anchors[lane,t,mm]]
        group=crop_repeat(boxes,spans,possible)
        if group:
            result.update(group)
            continue
        if len(rows)<4 or len(possible)<4:continue
        fits=[fit for axis in (0,1) for reverse in (False,True)
              for fit in fit_group(boxes,spans,possible,axis,reverse)]
        fits.sort(key=lambda fit:-len(fit[0]))
        if not fits or len(fits)>1 and len(fits[0][0])-len(fits[1][0])<2:continue
        direct,folded,axis,reverse,f=fits[0]
        for k,r in {**direct,**folded}.items():
            s=spans[r]
            result[k]=dict(status='duplicate',source=r,basis='registered_pdf_repeat',
                evidence=dict(view=s['view'],axis='xy'[axis],reverse=reverse,scale=f,
                              decimal_factor=10 if k in folded else 1,anchor_count=len(direct),
                              witness=[s['axis'],s['line'],s['lo'],s['hi']]))
    return result

def reconcile_intervals(frame,located,ledger):
    """Resolve only independently scaled witness lines. A misplaced OCR
    candidate must not invalidate the printed dimension on the same ticks."""
    from .dimension_lines import candidates
    from statistics import median
    from .casework_resolution import centre,only
    from collections import defaultdict
    pool=defaultdict(list)
    for s in candidates(frame):pool[s['axis'],s['line']].append(s)
    reads=frame['readings']
    result=dict(located)
    for (axis,line),ticks in pool.items():
        if len(ticks)<3:continue
        i='xy'.index(axis)
        near={}
        for k,(b,t,n) in reads.items():
            if (not n or not t.isdigit() or ledger[k]['status']!='unresolved'):continue
            xy=centre(b)
            if k not in located and abs(xy[1-i]-line)>max(9,b[3-i]-b[1-i]):continue
            if k in located:
                q=located[k]
                if (q['axis'],q['line'])!=(axis,line):continue
            else:
                q=only(d for d in ticks if d['lo']<=xy[i]<=d['hi'] and
                       abs(xy[i]-(d['hi']+d['lo'])/2)<max(.4*(d['hi']-d['lo']),2))
                if not q:continue
            near[k]=(q,(q['hi']-q['lo'])/n)
        # Require three distinct intervals, including two different values.
        groups=set()
        for q,scale in near.values():
            support=tuple(sorted(k for k,(d,s) in near.items() if abs(s/scale-1)<.055))
            if len({near[k][0]['lo'] for k in support})>=3 and len({reads[k][2] for k in support})>=2:
                groups.add(support)
        if not groups:continue
        largest=max(len({near[k][0]['lo'] for k in g}) for g in groups)
        best=[g for g in groups if len({near[k][0]['lo'] for k in g})==largest]
        scales=[median(near[k][1] for k in g) for g in best]
        if max(scales)/min(scales)>1.06:continue
        scale=median(scales)
        for tick in ticks:
            lo=tick['lo'];size=tick['hi']-lo
            keys=[k for k,(s,_) in near.items() if s['lo']==lo]
            valid=[k for k in keys if abs(scale*reads[k][2]-size)<=max(.65,.055*size)]
            if len({reads[k][2] for k in valid})!=1:continue
            ref=min(valid,key=lambda k:(located.get(k,{}).get('source')!='pdf_text',k))
            # An unlocated label is accepted only inside the interval and
            # when the measurement is supported by independent neighbours.
            peers=sorted({k for g in best for k in g if near[k][0]['lo']!=lo})
            if len({near[k][0]['lo'] for k in peers})<2:continue
            # Short runs can be displaced across a tick. A native print
            # conflict requires local controls on both sides, not distant votes.
            if (ref in result and result[ref]['source']=='pdf_text' and
                    any(reads[k][2]!=reads[ref][2] for k in keys) and
                    size<.2*max(near[k][0]['hi']-near[k][0]['lo'] for k in peers)):
                continue
            if ref not in result:
                result[ref]=dict(**tick,mm=reads[ref][2],source='scaled_column',scale_refs=peers)
            for k in keys:
                if k in valid or k not in result:continue
                if result[k]['source']=='pdf_text':continue
                if abs(scale*reads[k][2]-size)<max(1.2,.2*size):continue
                result.pop(k)
                ledger[k]=dict(status='rejected',source=ref,scale_refs=peers,
                               reason='value incompatible with measured tick interval')
    return result

def flatten_aliases(ledger,readings):
    """Path compression with view/value checks, no redirects through conflicts."""
    for k,q in list(ledger.items()):
        if q['status']!='duplicate':continue
        ref=q.get('source');seen={k}
        while ref in ledger and ref not in seen and ledger[ref]['status']=='duplicate':
            seen.add(ref);ref=ledger[ref].get('source')
        if (ref in seen or ref not in ledger or ledger[ref]['status'] in ('conflicting','rejected','split')
                or k not in readings or ref not in readings or readings[ref]!=readings[k]):
            ledger[k]=dict(status='unresolved',reason='unverified repeated source')
        elif ref!=q['source']:
            ledger[k]=dict(status='duplicate',source=ref,basis='verified alias chain')

def validate(result,ev):
    """Check displaced aliases against the original boxes and the canonical
    endpoint IDs, even after physical owners have been assigned."""
    from .lab import require
    ledger=result['measurements']
    rows={k:(vs,t,mm,b,lane) for k,vs,t,mm,b,lane in ev['readings']}
    spans=result.get('vector_evidence',{}).get('spans',{})
    groups=defaultdict(list)
    for k,q in ledger.items():
        if q.get('basis') not in ('registered_pdf_repeat','rescaled_pdf_group'):continue
        ref=q.get('source');proof=q.get('evidence',{})
        require(q['status']=='duplicate' and k not in spans and ref in spans and
                ledger[ref]['status'] not in ('duplicate','rejected','conflicting'),'invalid repeated source')
        s=spans[ref]
        v=s['view']
        require(rows[k][:3]==rows[ref][:3] and rows[k][0]==[v] and rows[k][4]==rows[ref][4]
                and s['mm']==rows[k][2] and s['source']=='pdf_text','foreign repeated reading')
        require(proof.get('view',v)==v and proof.get('witness')==[s['axis'],s['line'],s['lo'],s['hi']],
                'changed dimension witness')
        groups[v,rows[k][4],q['basis']].append(k)
    for (v,lane,basis),keys in groups.items():
        anchors=defaultdict(list)
        for ref,s in spans.items():
            if s['view']==v and s['source']=='pdf_text' and rows[ref][4]==lane:
                anchors[rows[ref][1:3]].append(ref)
        boxes={k:[n/1000 for n in row[3]] for k,row in rows.items() if row[0]==[v]}
        possible=[(k,ref) for k in keys for ref in anchors[rows[k][1:3]]]
        if basis=='rescaled_pdf_group':
            require(crop_repeat(boxes,spans,possible)=={k:ledger[k] for k in keys},'unproven scaled group')
            continue
        info=ledger[keys[0]]['evidence']
        require(info.get('axis') in ('x','y'),'invalid coordinate axis')
        fits=fit_group(boxes,spans,possible,'xy'.index(info['axis']),info['reverse'])
        def consistent(fit):
            direct,folded,axis,reverse,f=fit
            pairs={**direct,**folded}
            return all(pairs.get(k)==ledger[k]['source'] and
                       ledger[k]['evidence']['decimal_factor']==(10 if k in folded else 1) and
                       ledger[k]['evidence']['anchor_count']==len(direct) and
                       ledger[k]['evidence']['axis']=='xy'[axis] and
                       ledger[k]['evidence']['reverse']==reverse and
                       abs(ledger[k]['evidence']['scale']-f)<.0001 for k in keys)
        require(any(consistent(fit) for fit in fits),'unproven displaced dimension')
