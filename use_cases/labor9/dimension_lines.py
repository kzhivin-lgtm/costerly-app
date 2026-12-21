"""Recover printed spans without assuming a particular product or number of drawings."""
from collections import defaultdict
from itertools import pairwise
from .casework_resolution import centre

def continuous(lines,axis,line,lo,hi):
    # Verify line support, not just alignment of two unrelated endpoint symbols.
    a=axis;b=1-a
    segments=sorted((q[a],q[a+2]) for q in lines
        if abs(q[b]-line)<.2 and abs(q[b+2]-line)<.2 and q[a+2]>lo and q[a]<hi)
    edge=lo
    for l,r in segments:
        if l>edge+.3:break
        edge=max(edge,r)
    return edge>=hi-.3

def inline_number(view,axis,line,lo,hi):
    """Permit one central break covered by a native numeric glyph box.
    Both ends must be stroked up to the text. Empty gaps remain breaks.
    """
    b=1-axis
    hits=[]
    for box,t in view.get('text_boxes',[]):
        if not t.replace('.','',1).isdigit() or not box[b]<=line<=box[b+2]:continue
        left,right=box[axis],box[axis+2]
        if not lo<left<right<hi or right-left>.45*(hi-lo):continue
        if abs(left+right-lo-hi)>.1*(hi-lo):continue
        if continuous(view['lines'],axis,line,lo,left) and continuous(view['lines'],axis,line,right,hi):
            hits.append(t)
    if len(hits)==1:return hits[0]
    if not hits and view.get('ocr_ink'):
        from .geometry_channels import inline
        texts=inline(view,axis,line,lo,hi)
        if texts:return texts[0] if len(texts)==1 else True  # span only, no preferred reading

def candidates(view):
    out=[]
    for axis in (0,1):
        groups=defaultdict(set)
        for pair in view['ticks']:groups[pair[1-axis]].add(pair[axis])
        for line,ends in groups.items():
            for lo,hi in pairwise(sorted(ends)):
                if continuous(view['lines'],axis,line,lo,hi):
                    out.append(dict(axis='xy'[axis],lo=lo,hi=hi,line=line))
                elif text:=inline_number(view,axis,line,lo,hi):
                    out.append(dict(axis='xy'[axis],lo=lo,hi=hi,line=line,inline=text))
    return out

def locate(view):
    spans=candidates(view)
    found={}
    for k,(box,raw,mm) in view['readings'].items():
        if not mm or not raw.replace('.','',1).isdigit():continue
        xy=centre(box)
        words=[w for w,t in view['words'] if t==raw and max(abs(x-y) for x,y in zip(xy,w))<7]
        if len(words)>1:continue
        pos=words[0] if words else xy
        options=[]
        for span in spans:
            axis='xy'.index(span['axis'])
            mid=(span['hi']+span['lo'])/2
            length=span['hi']-span['lo']
            off=abs(pos[1-axis]-span['line'])
            delta=abs(pos[axis]-mid)
            if span.get('inline'):
                if off>max(2,box[3-axis]-box[1-axis]) or delta>.1*length:continue
            elif not 1<off<max(15,1.8*(box[3-axis]-box[1-axis])):continue
            if delta>max(3.8,.07*length):
                if words or length>box[axis+2]-box[axis] or not box[axis]<span['hi'] or not box[axis+2]>span['lo']:continue
            options.append((delta/max(length,8)+.015*off,span))
        options.sort(key=lambda row:row[0])
        if options and (len(options)==1 or options[1][0]-options[0][0]>.045):
            found[k]=dict(**options[0][1],mm=mm,source='pdf_text' if words else 'ocr_with_endpoints')
    return {**view.get('pixel_spans',{}),**found}

def short_span_peers(sig,groups,located,native):
    """On a very short gap a fractional point can exceed the relative tolerance.
    Require two long printed neighbours bracketing that exact gap, not a
    relaxed tolerance for all numbers in the view.
    """
    from statistics import median
    axis,line,lo,hi=sig
    sides=[[],[]]
    for t,group in groups.items():
        if t[:2]!=(axis,line) or len(native(group))!=1 or t[3]-t[2]<5*(hi-lo):continue
        if abs(t[3]-lo)<=.25:sides[0].append(t)
        if abs(t[2]-hi)<=.25:sides[1].append(t)
    if any(len(side)!=1 for side in sides):return
    peers=[side[0] for side in sides]
    scales=[(t[3]-t[2])/located[native(groups[t])[0]]['mm'] for t in peers]
    if max(scales)>1.04*min(scales):return
    return peers,median(scales)

def perpendicular_peer(view,s,other,groups,native,located):
    # One independent native reading suffices only on the other edge of
    # the same closed outline. A rotated spelling alone proves nothing.
    axis='xy'.index(s['axis'])
    for t in other:
        a=located[native(groups[t])[0]]
        if t[0]==s['axis'] or len({located[k]['mm'] for k in groups[t]})!=1:continue
        if any(all(abs(q[i]-d['lo'])<.3 and abs(q[i+2]-d['hi'])<.3
                   for i,d in [(axis,s),(1-axis,a)]) for q in view['quads']):
            yield t

def reconcile_print(view,located,ledger):
    """A PDF label supersedes OCR only at the same witness pair, with matching
    text location and an independent scale from other printed spans in this view.
    """
    groups=defaultdict(list)
    for k,s in located.items():
        if ledger[k]['status'] in ('confirmed','duplicate'):continue
        groups[s['axis'],s['line'],s['lo'],s['hi']].append(k)
    def scale(k):
        s=located[k]
        return (s['hi']-s['lo'])/s['mm']
    def native(keys):
        return [k for k in keys if located[k]['source']=='pdf_text' and located[k]['mm']>0]
    removed=set()
    for sig,keys in groups.items():
        printed=native(keys)
        if len(printed)!=1 or len(keys)<2:continue
        ref=printed[0];s=located[ref]
        other=[t for t,group in groups.items() if t!=sig and len(native(group))==1 and
               abs(scale(native(group)[0])/scale(ref)-1)<.04]
        local=None
        rotated=False
        if len(other)==1 and list(perpendicular_peer(view,s,other,groups,native,located)):
            rotated=True
        elif len(other)<2:
            proof=short_span_peers(sig,groups,located,native)
            if not proof:continue
            other,local=proof
            width=s['hi']-s['lo']
            if abs(width-local*s['mm'])>min(.5,.2*width):continue
        box,text,_=view['readings'][ref]
        nums={t for xy,t in view['words'] if t.replace('.','',1).isdigit() and
              all(a-1<=x<=b+1 for a,x,b in zip(box[:2],xy,box[2:]))}
        if nums!={text}:continue
        for k in keys:
            if located[k]['mm']==s['mm']:continue
            if local is not None and abs(width-local*located[k]['mm'])<=max(1,.25*width):continue
            if rotated:
                alt=view['readings'][k][1]
                if (not text.isdigit() or not alt.isdigit() or
                    alt not in (text[::-1],text[::-1].translate(str.maketrans('69','96'))) or
                    abs((s['hi']-s['lo'])-scale(native(groups[other[0]])[0])*located[k]['mm'])<1):continue
            b=view['readings'][k][0]
            if any(min(x,y)<=max(a,c) for a,x,c,y in zip(b[:2],b[2:],box[:2],box[2:])):continue
            ledger[k]=dict(status='rejected',reason='OCR conflicts with co-located scaled PDF number',
                           source=ref,scale_refs=sorted(native(groups[t])[0] for t in other))
            removed.add(k)
            if local is not None and ledger[ref]['status']=='unresolved':
                ledger[ref]=dict(status='unresolved',mm=s['mm'],reason='printed span verified, owner pending')
    return {k:s for k,s in located.items() if k not in removed}

def split_compounds(frame,spans,ledger):
    """Resolve short consecutive intervals covered by one numeric token.
    Keep split readings out of the ordinary span registry. Require a unique
    partition, a local scale, and agreement with the underlying PDF text."""
    from statistics import median
    from .casework_resolution import only
    from itertools import combinations
    ticks=candidates(frame)
    for k,s in list(spans.items()):
        box,text,n=frame['readings'][k]
        if not (text.isdigit() and 2<=len(text)<=6 and n and int(text)>0 and ledger[k]['status']=='unresolved'):continue
        axis='xy'.index(s['axis'])
        peers=[p for p in spans.values() if p['view']==s['view'] and p['axis']==s['axis']
               and p['line']==s['line'] and p['source']=='pdf_text' and p['mm'] and p['hi']-p['lo']>15]
        if len(peers)<2:continue
        scales=[(p['hi']-p['lo'])/p['mm'] for p in peers]
        scale=median(scales)
        if any(abs(x/scale-1)>.05 for x in scales) or scale*n<2*(s['hi']-s['lo']):continue
        local=sorted([t for t in ticks if t['axis']==s['axis'] and t['line']==s['line'] and
                      box[axis]-.5<=(t['lo']+t['hi'])/2<=box[axis+2]+.5],key=lambda t:t['lo'])
        if not 2<=len(local)<=len(text) or any(a['hi']!=b['lo'] for a,b in pairwise(local)):continue
        if not any(t['lo']==s['lo'] and t['hi']==s['hi'] for t in local):continue
        native=sorted((xy[axis],t) for xy,t in frame['words'] if t.isdigit() and
                      all(l-1<=x<=h+1 for x,l,h in zip(xy,box,box[2:])))
        unit=n/int(text)
        options=set()
        for cuts in combinations(range(1,len(text)),len(local)-1):
            chunks=tuple(text[a:b] for a,b in pairwise((0,*cuts,len(text))))
            if any(x.startswith('0') for x in chunks):continue
            for labels in (chunks,chunks[::-1]):
                if not (native and (tuple(t for _,t in native)==labels or
                        len(native)==1 and native[0][1]==text)):continue
                if all(abs((d['hi']-d['lo'])-int(t)*unit*scale)<min(.6,.2*(d['hi']-d['lo']))
                       for t,d in zip(labels,local)):options.add(labels)
        if len(options)!=1:continue
        parts=[];restore={}
        for t,d in zip(options.pop(),local):
            mm=int(t)*unit
            existing=[j for j,p in spans.items() if j!=k and p['view']==s['view'] and
                      all(p[a]==d[a] for a in ('lo','hi','line','axis'))]
            if existing and any(spans[j]['mm']!=mm for j in existing):break
            ref=only(existing)
            if not existing and len(native)>1:
                ref=only(j for j,(b,u,m) in frame['readings'].items() if j not in spans and u==t and m==mm
                         and ledger[j]['status']=='unresolved' and
                         any(w==t and all(l<=x<=h for x,l,h in zip(xy,b,b[2:])) for xy,w in frame['words']))
                if ref:restore[ref]=dict(**d,mm=mm,view=s['view'],projection=s['projection'],source='pdf_text')
            parts.append(dict(**d,mm=mm,ref=ref))
        else:
            spans.pop(k)
            spans.update(restore)
            ledger[k]=dict(status='split',view=s['view'],parts=parts,basis='adjacent ticks and local PDF scale')

def same_outline(a,b):
    # Both ordered strokes and size must agree, up to PDF point rounding.
    return (len(a)==len(b) and len(a)>=10 and
            all(abs(x-y)<.18 for pa,pb in zip(a,b) for x,y in zip(pa,pb)))

def isolated_label(frame,span):
    """Find one glyph beside a short vertical interval, even on the far side
    of its dimension line. Do not extract a single digit out of a longer text."""
    mid=(span['lo']+span['hi'])/2
    nearby=[]
    for box,path in frame.get('strokes',()):
        x,y=centre(box)
        w=box[2]-box[0]
        if (len(path)<10 or abs(y-mid)>.35 or not .55*w<abs(x-span['line'])<1.7*w
                or not .35*w<box[3]-box[1]<1.2*w):continue
        if any(b!=box and abs(centre(b)[0]-x)<.2*w and .7*w<b[2]-b[0]<1.3*w
               and 0<abs(centre(b)[1]-y)<1.2*w for b,_ in frame['strokes']):continue
        nearby.append((box,path))
    if len(nearby)==1:return nearby[0]

def gap_readings(frame,ledger,slots,refs,scale):
    """Transfer a digit only from a registered reading to independent,
    dimensioned intervals with a matching outline. Never copy by gap size."""
    from statistics import median
    readings=frame['readings']
    offsets=[]
    for k in readings:
        q=ledger[k]
        if q.get('basis')=='translated_column' and q['source'] in refs:
            offsets.append([a-b for a,b in zip(centre(readings[q['source']][0]),centre(readings[k][0]))])
    shifts=[(0,0)]
    if len(offsets)>=2:shifts.append(tuple(map(median,zip(*offsets))))
    labels={i:g for i,s in slots.items() if (g:=isolated_label(frame,s))}
    seeds={}
    for k,(box,text,n) in readings.items():
        if ledger[k]['status']!='unresolved' or not n or len(text)!=1 or not text.isdigit():continue
        x,y=centre(box)
        hits=[i for i,(b,_) in labels.items() if abs(slots[i]['hi']-slots[i]['lo']-n*scale)<.5
              and any(abs(x+dx-centre(b)[0])<.5*(b[2]-b[0]) and
                      abs(y+dy-centre(b)[1])<.55*(b[3]-b[1]) for dx,dy in shifts)]
        if len(hits)==1:seeds[k]=hits[0]
    for i,(box,path) in labels.items():
        options=[k for k,j in seeds.items() if same_outline(path,labels[j][1])]
        if len({readings[k][2] for k in options})!=1:continue
        k=min(options,key=lambda k:(seeds[k]!=i,k))
        n=readings[k][2]
        if abs(slots[i]['hi']-slots[i]['lo']-n*scale)>=.5:continue
        yield i,dict(mm=n,ref=k,box=list(box),anchor=list(labels[seeds[k]][0]),
                     source='registered_digit' if seeds[k]==i else 'matching_vector_digit')

def chains(rows):
    """Group adjacent spans in the same view. Do not sum across a break or a view change."""
    groups=defaultdict(list)
    for mid,x in rows.items():groups[x['view'],x['axis'],x['line']].append(mid)
    for ids in groups.values():
        chain=[]
        for k in sorted(ids,key=lambda key:rows[key]['lo']):
            if chain and abs(rows[chain[-1]]['hi']-rows[k]['lo'])>.25:
                yield chain
                chain=[]
            chain.append(k)
        if chain:yield chain


def section_chains(ev, owners, elements, ledger):
    """Fit a single printed row to physical sections, separately for each view.

    Widths and heights share the same calculation. A section length can size
    its own module. Only a complete run may size a containing element.
    """
    groups=defaultdict(list)
    for mid,views,_,mm,box,_ in ev['readings']:
        m=owners[mid]
        if (len(views)!=1 or not box or not mm or mm<=0 or m['element'] not in elements
                or m.get('axis') not in ('width','height') or m['status']!='usable'
                or m['purpose'] not in ('overall','section')
                or ledger[mid]['status'] not in ('unresolved','confirmed')):continue
        i=int(m['axis']=='height')
        groups[views[0],i].append((mid,mm,box,m['element']))
    for (view,i),rows in groups.items():
        j=1-i
        def line(row):return centre(row[2])[j]
        lanes=[]
        for r in sorted(rows,key=line):
            if not lanes or r[2][j]>min(t[2][j+2] for t in lanes[-1]):
                lanes.append([])
            lanes[-1].append(r)
        for lane in lanes:
            if len(lane)<2:continue
            lane.sort(key=lambda r:centre(r[2])[i])
            # Overlapping readings are not additive, even for equal labels.
            if any(a[2][i+2]>b[2][i] for a,b in pairwise(lane)):continue
            mm=sum(r[1] for r in lane)
            first,last=lane[0],lane[-1]
            scale=(centre(last[2])[i]-centre(first[2])[i])/(mm-(first[1]+last[1])/2)
            start=centre(first[2])[i]-first[1]*scale/2
            end=start+scale*mm
            if scale<=0 or start<0 or end>1000:continue
            spans=[]
            pos=start
            for mid,value,box,eid in lane:
                edge=pos+value*scale
                if not box[i] <= (pos+edge)/2 <= box[i+2]:break
                spans.append((mid,eid,pos,edge))
                pos=edge
            else:
                yield view,i,spans,mm


def _foreign_totals(ev, owners, elements, ledger, view, i, spans, mm):
    """A printed total across independent runs cannot size one small unit.

    Require the exact arithmetic sum, including any intervening panel stock,
    and a centred dimension outside the proposed owner. Never reassign it.
    """
    start,end = spans[0][2],spans[-1][3]
    middle = (start+end)/2
    if len({eid for _,eid,_,_ in spans if not elements[eid]['parent']
            and elements[eid]['scope']=='make'}) < 2:
        return
    readings = [(k,n,b) for k,views,_,n,b,_ in ev['readings'] if views==[view] and b
                and n and n>0 and owners[k]['status']=='usable' and owners[k]['element'] in elements
                and ledger[k]['status']=='unresolved']
    stock = {}
    if i==0:
        for k,n,b in readings:
            eid=owners[k]['element']
            if (owners[k]['axis']=='thickness' and elements[eid]['kind'] in ('side_panel','partition')
                    and elements[eid]['scope']=='make' and owners[k]['purpose']=='overall'):
                stock.setdefault(eid,set()).add(n)
    totals={mm}
    if stock and all(len(s)==1 for s in stock.values()):
        totals.add(mm+sum(next(iter(s)) for s in stock.values()))
    for k,n,b in readings:
        claim=owners[k]
        if (claim['axis']!=('width','height')[i] or claim['purpose']!='overall'
                or n not in totals or not b[i]<=middle<=b[i+2]):
            continue
        regions=[r['box'] for r in elements[claim['element']]['regions'] if r['view']==view]
        if regions and all((r[i+2]<b[i] or r[i]>b[i+2]) and
                           r[i+2]-r[i] < (end-start)/2 for r in regions):
            yield k


def section_owners(ev, owners, elements, ledger):
    """No ownership by nearest name. Preserve incomplete chains as partial readings."""
    inferred=set()
    totals=defaultdict(dict)
    def regions(eid,view,i):
        return [(r['box'][i],r['box'][i+2]) for r in elements[eid]['regions'] if r['view']==view]
    def matches(eid,view,i,x,y):
        # Both endpoints must agree within the precision of a coarse model region.
        return any(max(abs(x-l),abs(y-r)) <= (y-x)*.20 for l,r in regions(eid,view,i))
    def one_section(eid, view, i, x, y, spans):
        # A coarse box may extend into a neighbouring section. Require a
        # one-to-one position in the calibrated row, never a nearest label.
        for l,r in regions(eid,view,i):
            if min(y,r)-max(x,l) <= max(r-l,y-x)/2:
                continue
            if [key for _,key,a,b in spans if l < (a+b)/2 < r]==[eid]:
                return True
        return False
    disputed=set()
    for view,i,spans,mm in section_chains(ev,owners,elements,ledger):
        refs=[k for k,_,_,_ in spans]
        members=[eid for _,eid,_,_ in spans]
        axis=('width','height')[i]
        distinct=set(members)
        parent=None
        if len(distinct)==1:
            parent=members[0]
            if not all(owners[k]['purpose']=='section' for k in refs):continue
        elif len(distinct)==len(members):
            disputed.update(_foreign_totals(ev,owners,elements,ledger,view,i,spans,mm))
            for mid,eid,x,y in spans:
                if (owners[mid]['purpose']=='section' and elements[eid]['kind'] in
                        ('section','drawer_module','cabinet','base_cabinet','upper_cabinet','storage')
                        and elements[eid]['scope']=='make'
                        and one_section(eid,view,i,x,y,spans)):
                    inferred.add(mid)
            parents={elements[eid]['parent'] for eid in distinct}
            if len(parents)==1:parent=next(iter(parents))
            if not all(owners[k]['purpose']=='overall' or k in inferred for k in refs):continue
        if (parent not in elements or elements[parent]['scope']!='make'
                or not matches(parent,view,i,spans[0][2],spans[-1][3])):continue
        if any(elements[eid]['scope']!='make' for eid in members):continue
        if len(distinct)>1 and any(not matches(eid,view,i,x,y) for _,eid,x,y in spans):continue
        totals[parent,axis].setdefault(mm,refs)
    for mid in disputed:
        ledger[mid]=dict(status='conflicting',reason='span covers multiple independent owners')
    return inferred,totals
