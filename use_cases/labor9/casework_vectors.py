"""Optional vector evidence for the existing paired casework resolver. No network or detection."""
import copy, re, math
from itertools import pairwise
import pymupdf as pdf
from . import lab
from .concepts import CLADDING
from .casework_resolution import only, centre

def closed_rectangles(items,transform,clip):
    """One PDF path can contain disjoint subpaths. Never use their joint envelope."""
    for item in items:
        if item[0]=='re':
            box=pdf.Rect(item[1])*transform
        elif item[0]=='qu':
            quad=pdf.Quad(item[1])
            box=quad.rect*transform
            # Tilted polygons and trapezoids do not describe rectangular cells.
            corners={(round(pt.x,2),round(pt.y,2)) for pt in (p*transform for p in quad)}
            if corners!={(round(x,2),round(y,2)) for x in (box.x0,box.x1) for y in (box.y0,box.y1)}:continue
        else:continue
        if not box.is_empty and clip.contains(box):
            yield tuple(round(n,2) for n in box)

def arrow_head(items,transform):
    """Closed triangular glyph, with an axis-aligned base and a centred tip."""
    if len(items)!=3 or any(q[0]!='l' for q in items):return
    pts={tuple(round(k,2) for k in pdf.Point(pt)*transform) for q in items for pt in q[1:3]}
    if len(pts)!=3:return
    for tip in pts:
        a,b=pts-{tip}
        for axis in (0,1):
            if abs(a[axis]-b[axis])>.15:continue
            width=abs(a[1-axis]-b[1-axis])
            height=tip[axis]-a[axis]
            if width<2 or not .24*width<abs(height)<1.8*width:continue
            if abs(tip[1-axis]-(a[1-axis]+b[1-axis])/2)>.12*width:continue
            return tip,axis,1 if height>0 else -1

def _register_slashes(marks,lines,ticks):
    """A CAD slash is usable only on a dimension stroke. Snap short end gaps locally."""
    from collections import defaultdict
    axes=defaultdict(list)
    for x,y in marks:
        for a,b in ((x,y),(y,x)):
            axes[round(a)].append((a,b))
    for i,(l,t,r,b) in enumerate(lines):
        vertical=abs(l-r)<.1 and b-t>5
        if not vertical and not (abs(t-b)<.1 and r-l>5):continue
        axis,lo,hi=(l,t,b) if vertical else (t,l,r)
        for bucket in range(round(axis)-1,round(axis)+2):
            for a,pos in axes.get(bucket,()):
                if abs(a-axis)<.1 and lo-.5<=pos<=hi+.5:
                    ticks.add((a,pos) if vertical else (pos,a))
                    lo,hi=min(lo,pos),max(hi,pos)
        lines[i]=(l,lo,r,hi) if vertical else (lo,t,hi,b)

def extract(doc,pack,prov,*,edge_views=None,stroke_views=None):
    # Reproduce each registered crop before using its vector data. Fail closed on drift.
    views={}
    for m in pack['media']:
        v=m['view']; reg=prov['crop_frames'][v]
        need_edges=edge_views is None or v in edge_views
        angle=reg['rotate']
        lab.require(reg['page']==m['page'] and angle in (0,90,180,270),'unsupported page frame')
        pg=doc[m['page']-1]
        w,h=pg.rect.width,pg.rect.height
        frame=reg.get('source_size') or [math.ceil(n*200/72) for n in (w,h)]
        clip=pdf.Rect(*(a*b/c for a,b,c in zip(reg['frame'],[w,h]*2,frame*2)))
        pix=pg.get_pixmap(matrix=pdf.Matrix(1.5,1.5).prerotate(angle),clip=clip)
        lab.require(lab.digest(pix.tobytes('png'))==m['sha256'],'PDF does not reproduce saved crop')
        # The crop frame already incorporates the PDF page rotation; native paths do not.
        turn=pdf.Matrix(1,1).prerotate(angle)
        transform=pg.rotation_matrix*turn
        clip=clip*turn
        def box(b):
            return tuple(round(o+n*s/1000,3) for o,n,s in zip([clip.x0,clip.y0]*2,b,[clip.width,clip.height]*2))
        labels={k:(box(b),txt) for k,vid,b,txt in pack['evidence']['labels'] if vid==v}
        from .label_alternatives import pairs
        need_ink=bool(pairs(labels))
        label_ink=[]
        records={k:(box(b),str(raw),mm) for k,vs,raw,mm,b,lane in pack['evidence']['readings'] if vs==[v]}
        text_boxes=[(tuple(box),q[4]) for q in pg.get_text('words')
               for box in [pdf.Rect(q[:4])*transform] if clip.contains(box)]
        words=[(centre(b),t) for b,t in text_boxes]
        quads=[];ticks=set();leaders=[];lines=[];edges=set();arrows=set()
        need_strokes=need_edges if stroke_views is None else v in stroke_views
        strokes=[];circles=[];slashes=set()
        for d in pg.get_cdrawings():
            if 'rect' not in d:continue
            bounds=pdf.Rect(d['rect'])*transform
            items=d['items']
            if len(items)>1 and clip.intersects(bounds):
                quads.extend(closed_rectangles(items,transform,clip))
            # A cut slash still marks a dimension when its axis stroke is
            # inside the crop. Only _register_slashes may snap it to that stroke.
            inside=clip.contains(bounds)
            if not inside and not (len(items)==2 and clip.intersects(bounds)):continue
            l,t,r,b=rect=tuple(round(x,2) for x in bounds)
            if len(items)==2 and 1<r-l<6 and abs((r-l)-(b-t))<.2 and all(q[0]=='l' for q in items):
                a,mid,n,c=[pdf.Point(p)*transform for q in items for p in q[1:3]]
                if (abs(a.x-c.x)>r-l-.1 and abs(a.y-c.y)>b-t-.1
                        and all(abs(p.x-(l+r)/2)<.1 and abs(p.y-(t+b)/2)<.1 for p in (mid,n))):
                    slashes.add((round((l+r)/2,2),round((t+b)/2,2)))
            if not inside:continue
            if need_ink and d.get('type')=='s' and .2<max(r-l,b-t)<16 and d.get('width'):
                label_ink.append((round(d['width'],3),rect))
            # Preserve local stroke order for matching repeated vector labels.
            # A polyline is not a recognised number until registered to a reading.
            if (need_strokes and 2<=len(items)<=64 and 1<max(r-l,b-t)<16
                    and all(i[0]=='l' for i in items)):
                shape=tuple((round(pt.x-l,2),round(pt.y-t,2)) for i in items for xy in i[1:3]
                            for pt in [pdf.Point(xy)*transform])
                strokes.append((rect,shape))
            # Keep the edges of compound paths, not their bounding boxes. Dimension
            # line extraction below still uses only individual straight strokes.
            if need_edges and len(items)==1 and items[0][0]=='l' and min(r-l,b-t)<=.2:
                edges.add(rect)
            elif need_edges and len(items)>1 and max(r-l,b-t)>1 and any(q[0]=='l' for q in items):
                for item in items:
                    if item[0]!='l':continue
                    a,c=item[1:3]
                    if min(abs(a[0]-c[0]),abs(a[1]-c[1]))>.2:continue
                    line=pdf.Rect(min(a[0],c[0]),min(a[1],c[1]),max(a[0],c[0]),max(a[1],c[1]))
                    edges.add(tuple(round(n,2) for n in line*transform))
            if len(items)==1 and items[0][0]=='l' and max(r-l,b-t)>.2:lines.append(rect)
            if len(items)==1 and items[0][0] in ('re','qu'):quads.append(rect)
            if len(items)==4 and all(q[0]=='c' for q in items) and abs((r-l)-(b-t))<.3:
                if 2<r-l<9:ticks.add(tuple(round(x,2) for x in centre(rect)))
                elif r-l>=9:circles.append(rect)
            if len(items)==3 and all(q[0]=='l' for q in items):
                if (head:=arrow_head(items,transform)):arrows.add(head)
                leaders.append(tuple(tuple(pdf.Point(x)*transform) for x in (items[0][1],items[-1][-1])))
        if slashes:_register_slashes(slashes,lines,ticks)
        views[v]=dict(label_ink=label_ink,circles=circles,strokes=strokes,arrow_heads=sorted(arrows),clip=tuple(clip),
                      reading_lanes={k:lane for k,vs,_,_,_,lane in pack['evidence']['readings'] if vs==[v]},
                      quads=quads,ticks=sorted(ticks),leaders=leaders,words=words,text_boxes=text_boxes,
                      labels=labels,readings=records,origin=(pix.x,pix.y),page=m['page'],lines=lines,edges=sorted(edges))
    return views

def marked(view,key):
    box,raw,mm=view['readings'][key]
    x,y=centre(box)
    xy=only(pos for pos,word in view['words'] if word==raw and abs(x-pos[0])<7 and abs(y-pos[1])<7)
    if not xy:
        if key not in view.get('ocr_ink',()) or view['words']:return
        from .dimension_lines import locate
        s=locate(view).get(key)
        if s and s['source']=='ocr_with_endpoints':
            return dict(key=key,**{k:s[k] for k in ('axis','line','lo','hi','mm')},source=s['source'])
        return
    x,y=xy
    candidates=[]
    for a,b in [(0,1),(1,0)]:
        along,across=(x,y) if a==0 else (y,x)
        for line in set(t[b] for t in view['ticks']):
            if not 2<abs(across-line)<22:continue
            endpoints=sorted(z[a] for z in view['ticks'] if z[b]==line)
            for lo,hi in pairwise(endpoints):
                if lo<along<hi and abs(along-(lo+hi)/2)<max(2,.08*(hi-lo)):
                    candidates.append(dict(key=key,axis='xy'[a],line=line,lo=lo,hi=hi,mm=mm))
    return only(candidates)

def horizontal(view):
    return {k:s for k in view['readings'] if (s:=marked(view,k)) and s['axis']=='x'}

def plan(view,dimensions):
    def span(name):return only(marked(view,k) for k in dimensions[name]['refs'] if k in view['readings'])
    overall,shelf,depth=[span(n) for n in ('item.overall_span','library.width','cabinet.depth')]
    if not overall or not shelf or not depth:return
    if (overall['axis'],shelf['axis'],depth['axis'])!=('x','x','y'):return
    left=abs(overall['lo']-shelf['lo'])<=.2
    if left==(abs(overall['hi']-shelf['hi'])<=.2):return
    seam=shelf['hi' if left else 'lo']
    lo,hi=(seam,overall['hi']) if left else (overall['lo'],seam)
    scale=(overall['hi']-overall['lo'])/overall['mm']
    if abs((shelf['hi']-shelf['lo'])/scale-shelf['mm'])>6:return
    boxes=sorted(q for q in view['quads'] for l,t,r,b in [q]
        if abs(t-depth['lo'])<.2 and abs(b-depth['hi'])<.2 and l>=lo-.2 and r<=hi+.2)
    if len(boxes)<2 or any(abs(a[2]-b[0])>.2 for a,b in pairwise(boxes)) or abs((boxes[0][0] if left else boxes[-1][2])-seam)>.2:return
    start,end=boxes[0][0],boxes[-1][2]
    strip=only(q for q in view['quads'] if abs(q[1]-boxes[-1][3])<.2 and abs(q[0 if left else 2]-seam)<.2 and q[3]>q[1]+1)
    slats=sorted(q for q in view['quads'] if q[0]>shelf['lo'] and q[2]<shelf['hi'] and 0<q[2]-q[0]<.06*(shelf['hi']-shelf['lo'])
                 and depth['lo']<q[1]<depth['hi'] and q[3]-q[1]>4)
    gaps=[(a[2],b[0]) for a,b in pairwise(slats) if abs(a[1]-b[1])<.2 and b[0]>a[2]]
    labels=[]
    if strip:
        for k,(b,txt) in view['labels'].items():
            if not re.search(CLADDING,txt,re.I):continue
            if any(strip[0]<=x<=strip[2] and abs(y-strip[3])<2 and b[0]-3<=u<=b[2]+3 and b[1]-6<=v<=b[3]+6
                   for (x,y),(u,v) in view['leaders']):labels.append(k)
    details={}
    for k,s in horizontal(view).items():
        x,y=s['lo'],s['hi']
        if (abs(x-boxes[-1][0])<.2 and abs(y-end)<1 if left else abs(x-start)<1 and abs(y-boxes[0][2])<.2):role='outer_bay_dimension'
        elif strip and labels and abs(x-strip[0])<.2 and abs(y-strip[2])<.2:role='cladding_run'
        elif len(gaps)>2 and any(max(abs(x-l),abs(y-r))<.2 for l,r in gaps) and sum(abs(r-l-(y-x))<.2 for l,r in gaps)>=3:
            role='clear_between_battens'
        else:continue
        details[k]=dict(role=role,mm=s['mm'],endpoints=[x,y],line=s['line'])
    body_marks=[k for k,s in horizontal(view).items() if abs(s['lo']-start)<.25 and abs(s['hi']-end)<.25]
    return dict(boxes=[list(b) for b in boxes],body_marks=body_marks,scale=scale,span=overall,library=shelf,cladding_refs=labels,details=details,
                body_mm=round((end-start)/scale,2),side_space_mm=round((overall['hi']-end if left else start-overall['lo'])/scale,2))

def front(view,layout,scale):
    # Transfer the detected elevation edges to PDF coordinates, then require actual rectangles.
    c=layout['cabinet'];ox,oy=view['origin']
    y0,y1=[(oy+c['bounds_px'][i])/1.5 for i in (1,3)]
    xs=[(ox+x)/1.5 for x in c['front_edges_px']]
    boxes=[]
    for a,b in pairwise(xs):
        box=only(q for q in view['quads'] if max(abs(x-y) for x,y in zip(q,(a,y0,b,y1)))<2.5)
        if not box:return
        boxes.append(box)
    if not boxes or any(abs(a[2]-b[0])>.2 for a,b in pairwise(boxes)):return
    if abs((boxes[0][3]-boxes[0][1])/scale-layout['top_level_mm'])>30:return
    return dict(boxes=[list(b) for b in boxes],run_mm=round((boxes[-1][2]-boxes[0][0])/scale,2))

def chain(view,base,scale):
    # No equal-spacing inference. Each segment must actually end on the drawn shelves.
    count=base['effective']['layout']['visible_shelf_rows']
    rows=[s for k,b in base['measurements'].items() if b['status']=='unresolved' and k in view['readings']
          and (s:=marked(view,k)) and s['axis']=='y']
    if len(rows)<3 or len({s['line'] for s in rows})!=1:return {}
    line=rows[0]['line']
    shelves=sorted((q for q in view['quads'] if 0<q[3]-q[1]<6 and q[2]-q[0]>50
                    and 0<line-q[2]<60),key=lambda q:q[1])
    if len(shelves)!=count or len({q[0] for q in shelves})!=1:return {}
    out={}
    for s in rows:
        a,b=s['lo'],s['hi']
        crossed=[i+1 for i,q in enumerate(shelves) if a-1<=q[3] and q[1]<=b+1]
        if not crossed:continue
        first,last=shelves[crossed[0]-1],shelves[crossed[-1]-1]
        if not first[1]-1<=a<=first[3]+1:continue
        if len(crossed)==1 and abs(a-first[1])<.25 and abs(b-first[3])<.25:
            role='drawn_shelf_section';status='conflicting'
        elif len(crossed)==1 and last==shelves[-1] and 0<b-last[3]<.08*(shelves[-1][3]-shelves[0][1]):
            role='bottom_shelf_to_lower_reference';status='located'
        elif len(crossed)>1 and last[1]-1<=b<=last[3]+1:
            role='shelf_interval';status='located'
        else:continue
        if abs((b-a)/scale-s['mm'])>6:status='conflicting'
        out[s['key']]=dict(status=status,role=role,rows_from_top=crossed,endpoints=[a,b],
                          printed=view['readings'][s['key']][1],mm=s['mm'] if status=='located' else None,line=line)
    return out

def cladding(views,layout):
    regions=[];corner=[];unbound=[]
    for v,(left,top,right,floor) in layout['batten_bounds_px'].items():
        frame=views[v];ox,oy=frame['origin']
        left,right=(ox+left)/1.5,(ox+right)/1.5
        top=(oy+top)/1.5
        for key,(b,t) in frame['labels'].items():
            x,y=centre(b)
            if re.search('פינה גרונג|mitered corner|mitred corner',t,re.I) and y<top and min(abs(x-left),abs(x-right))<.15*(right-left):
                corner.append(dict(view=v,ref=key,location='upper_cladding_edge'))
            if 'מרצפה' in t and b[2]<left:
                unbound.append(dict(view=v,ref=key,location='outside_batten_run',owner=None))
            if not re.search(CLADDING,t,re.I) or b[2]-b[0]<=b[3]-b[1]:continue
            panels=[q for q in frame['quads'] if q[0]<=x<=q[2] and q[1]<=y<=q[3] and
                    (abs(q[3]-top)<2 or abs(q[1]-top)<2)]
            if not panels:continue
            if y<top:zone='above_joinery'
            elif x<left:zone='beside_library'
            else:continue
            regions.append(dict(view=v,ref=key,location=zone))
    return dict(regions=regions,corner=corner,other_notes=unbound,scope='unconfirmed',include_in_estimate=False)

def refine(base,views):
    if base.get('profile')=='general':
        from .general_resolution import bind_vectors
        return bind_vectors(base,views)
    result=copy.deepcopy(base); active=result['effective'];layout=active['layout']
    if not layout:return result
    dims=active['dimensions']; c=layout['cabinet']
    plans={v:sheet for v,q in views.items() if (sheet:=plan(q,dims))}
    if len(plans)!=2 or abs(max(s['body_mm'] for s in plans.values())-min(s['body_mm'] for s in plans.values()))>2:return result
    estimates={v:x['scale'] for v,x in plans.items()}
    matches={v:only(k for k in plans if views[k]['page']==views[v]['page']) for v in layout['batten_bounds_px']}
    if not all(matches.values()):return result
    front_run=front(views[c['view']],layout,estimates[matches[c['view']]])
    # Keep scaled readings out of nominal dimensions. A direct dimension needs both body edges.
    checks=dict(plans=plans,front=front_run,exact_body_width_mm=None,method='scaled_pdf_not_nominal',
                cladding=cladding(views,layout))
    result['vector_evidence']=checks
    result['parent_resolution']=lab.snapshot_digest(base)
    assignments=result['measurements']
    for v,plan_key in matches.items():
        for k,entry in chain(views[v],base,estimates[plan_key]).items():
            assignments[k]=dict(**entry,view=v,owner='library')
    for v,s in plans.items():
        for k,entry in s['details'].items():
            if assignments[k]['status']!='unresolved':continue
            peer=only(j for w,t in plans.items() if w!=v for j,e in t['details'].items()
                      if (entry['role'],entry['mm'])==(e['role'],e['mm']))
            if not peer:continue
            assignments[k]=dict(**entry,status='located',view=v,repeat=peer)
        for k,(b,raw,mm) in views[v]['readings'].items():
            if assignments[k]['status']!='unresolved' or not raw.isdigit():continue
            x,y=centre(b)
            if any(word==raw and abs(x-a)<10 and abs(y-bb)<10 for (a,bb),word in views[v]['words']):continue
            # An OCR number overlaps the Hebrew callout, with neither printed PDF digits nor dimension endpoints.
            for ref in s['cladding_refs']:
                l,t,r,bottom=views[v]['labels'][ref][0]
                if l<=x<=r and t<=y<=bottom and not marked(views[v],k):
                    assignments[k]=dict(status='rejected',reason='OCR overlaps cladding text',view=v,ref=ref)
    chain_keys=[q for q in assignments.values() if q.get('role') in ('shelf_interval','bottom_shelf_to_lower_reference','drawn_shelf_section')]
    if len(chain_keys)==layout['visible_shelf_rows'] and any(a.get('status')=='conflicting' for a in chain_keys):
        active['unresolved']=[x for x in active['unresolved'] if x!='shelf_chain']+['shelf_chain_section_annotation']
    if len({q['view'] for q in checks['cladding']['corner']})==2 and all(
            any(r['view']==q['view'] and r['location']=='above_joinery' for r in checks['cladding']['regions'])
            for q in checks['cladding']['corner']):
        active['unresolved']=[x for x in active['unresolved'] if x!='corner_detail_owner']
    lab.require(dims==base['effective']['dimensions'] and not result['ready_for_blocks'],'no inferred sizes as input')
    return result

def evidence_for_item(pack,provenance,path):
    lab.require(lab.snapshot_digest(pack)==provenance['package_sha256'],'package mismatch')
    blob=path.read_bytes()
    lab.require(lab.digest(blob)==provenance['source_sha256'],'wrong PDF')
    with pdf.open(stream=blob,filetype='pdf') as doc:
        return extract(doc,pack,provenance)
