"""Local comparison of visible wall regions. An appearance or a run is never a part count."""
from itertools import combinations,product
import math,re
from . import lab
from .scope_resolution import frame,wall,drawing_frame
from .concepts import CLADDING

def cells(rects):
    # A drawing can use an outer rectangle plus a nested rectangle to show two rows.
    for l,t,r,b in rects:
        breaks=sorted({p for x,y,u,v in rects if abs(x-l)<.1 and abs(u-r)<.1
                        for p in (y,v) if t+.1<p<b-.1})
        edges=[t]+breaks+[b]
        for y,v in zip(edges,edges[1:]):
            yield (l,y,r,v)

def labelled_regions(doc,pack,meta,v,allowed=None):
    _,rects,_=frame(doc,pack,meta,v)
    media=next(m for m in pack['media'] if m['view']==v)
    pg=doc[media['page']-1];reg=meta['crop_frames'][v]
    (x0,y0,x1,y1),_=drawing_frame(pg,reg)
    grid=set(cells(rects));found={}
    for k,view,box,txt in pack['evidence']['labels']:
        if view!=v or not wall(txt) or (allowed is not None and k not in allowed):continue
        # Fused OCR sometimes contains two identical callouts across adjacent boxes.
        n=max(1,len(re.findall(CLADDING,txt,re.I)))
        # Repeated captions follow the long axis of the printed box.
        vertical=(box[3]-box[1])*(y1-y0)>(box[2]-box[0])*(x1-x0)
        for j in range(n):
            part=(j+.5)/n
            x=x0+(box[0]+(box[2]-box[0])*(.5 if vertical else part))*(x1-x0)/1000
            y=y0+(box[1]+(box[3]-box[1])*(part if vertical else .5))*(y1-y0)/1000
            hits=[q for q in grid if q[0]<x<q[2] and q[1]<y<q[3]]
            if len(hits)==1:found.setdefault(hits[0],set()).add(k)
    return [dict(mark=meta['object'],view=v,page=media['page'],box=list(q),refs=sorted(refs))
            for q,refs in sorted(found.items())]

def dimension_faces(faces,scale):
    lab.require(scale>0,'no scale')
    for face in faces:
        l,t,r,b=face['box']
        face['width']=round((r-l)/scale,1)
        face['height']=round((b-t)/scale,1)
        face['scale']=scale

def level_scale(faces,levels):
    # Require two aligned labelled stacks. Scale is a comparison aid, never a cut dimension.
    bounds=sorted({a for f in faces for a in (f['box'][1],f['box'][3])})
    lab.require(len(bounds)>=3 and len(levels)==2,'unanchored elevation')
    top,bottom=bounds[0],bounds[-1]
    seams=[x for x in bounds[1:-1] if abs((x-top)/(bottom-top)-(max(levels)-min(levels))/max(levels))<.025]
    lab.require(len(seams)==1,'ambiguous datum boundary')
    above={tuple(f['box'][::2]) for f in faces if f['box'][3]==seams[0]}
    below={tuple(f['box'][::2]) for f in faces if f['box'][1]==seams[0]}
    lab.require(len(above & below)>=2,'weak elevation alignment')
    return (seams[0]-top)/(max(levels)-min(levels))


def plan_direction(page,pack,meta,vid,letter):
    """Require a letter beside an actual closed, vertically pointing arrowhead."""
    labels=[(k,b) for k,v,b,text in pack['evidence']['labels'] if v==vid and text.strip()==letter]
    if len(labels)!=1:return
    ref,b=labels[0]
    import pymupdf as pdf
    (x0,y0,x1,y1),turn=drawing_frame(page,meta['crop_frames'][vid])
    cx=x0+(x1-x0)*(b[0]+b[2])/2000
    cy=y0+(y1-y0)*(b[1]+b[3])/2000
    hits=[]
    for d in page.get_cdrawings():
        seq=d['items']
        if len(seq)!=3 or any(s[0]!='l' for s in seq):continue
        if turn is not None:
            seq=[('l',tuple(pdf.Point(a)*turn),tuple(pdf.Point(b)*turn)) for _,a,b in seq]
        l,t,r,bt=tuple(pdf.Rect(d['rect'])*turn) if turn is not None else d['rect']
        h=bt-t;w=r-l
        if h<2 or not 1.3<w/h<2.7 or abs(cx-(l+r)/2)>.35*w:continue
        if max(math.dist(seq[i][2],seq[(i+1)%3][1]) for i in range(3))>.3:continue
        base=[line for line in seq if abs(line[1][1]-line[2][1])<.2]
        if len(base)!=1:continue
        by=base[0][1][1];direction=1 if abs(by-t)<.2 else -1
        if not 0<(by-cy)*direction<1.8*h:continue
        if not any(abs(line[1][0]-(l+r)/2)<.1*w and abs(line[1][1]-by)>.8*h for line in seq):continue
        hits.append(dict(ref=ref,letter=letter,direction=direction,base=round(by,2)))
    if len(hits)==1:return hits[0]

def facing(doc,pack,meta,base):
    ev=pack['evidence']
    pages={m['view']:m['page'] for m in pack['media']}
    plans=base['vector_evidence']['plans']
    labels={}
    for v in base['effective']['layout']['batten_bounds_px']:
        tag=[m[1] for text in ev['sheet_text'] if (m:=re.match(r'^p'+str(pages[v])+r'\s+(?:מיקום|location|расположение).*\s([A-Z])\s*$',text,re.I))]
        if len(tag)!=1:return {}
        labels[v]=tag[0]
    if len(set(labels.values()))!=2:return {}
    out={}
    for v,letter in labels.items():
        arrows=[]
        for vid,q in plans.items():
            arrow=plan_direction(doc[pages[vid]-1],pack,meta,vid,letter)
            if not arrow:return {}
            if arrow['direction']==1 and arrow['base']>=q['boxes'][0][1]:return {}
            if arrow['direction']==-1 and arrow['base']<=q['boxes'][0][3]:return {}
            arrows.append(arrow)
        if len(arrows)<2 or len({a['direction'] for a in arrows})!=1:return {}
        out[v]=dict(letter=letter,direction=arrows[0]['direction'],refs=[a['ref'] for a in arrows])
    return out if len({s['direction'] for s in out.values()})==2 else {}

def face_relation(a,b):
    # Across sheets, a compatible size alone can never establish physical identity.
    if (a['mark'],a['view'],a['page'])==(b['mark'],b['view'],b['page']):
        l,t,r,d=a['box'];x,y,u,w=b['box']
        if r<=x or u<=l or d<=y or w<=t:return 'distinct_visible_regions'
        if a['box']==b['box']:return 'same_visible_region'
        return 'review_overlap'
    if any(not x.get('width') or not x.get('height') for x in (a,b)):return 'review_unregistered'
    # A partial view can still be a fragment of a longer run; do not infer independent supply.
    if any(abs(a[k]-b[k])>max(15,.05*max(a[k],b[k])) for k in ('width','height')):
        return 'different_visible_extent'
    if (a['mark']==b['mark'] and a.get('facing') and b.get('facing') and
        a['facing']['direction']==-b['facing']['direction'] and a['facing']['letter']!=b['facing']['letter']):
        return 'opposite_faces_piece_unresolved'
    return 'review_unregistered'

def repeated_run(base,review,pack):
    """Register plan details with the rest of each plan, not just their printed value."""
    v=base['vector_evidence'];plans=v['plans']
    labels={k:(view,t) for k,view,b,t in pack['evidence']['labels']}
    candidates=[]
    for pair in review['repeated']:
        v1,v2=pair['views']
        if not {v1,v2}<=set(plans) or pair['similarity']<.9:continue
        a,b=plans[v1],plans[v2];matches=pair['same_marks']
        if any(matches.get(a[k]['key'])!=b[k]['key'] or a[k]['mm']!=b[k]['mm'] for k in ('span','library')):continue
        if len(a['boxes'])<2 or len(a['boxes'])!=len(b['boxes']):continue
        def position(p,x):return (x-p['span']['lo'])/p['scale']
        def box_edges(p):return [position(p,q[i]) for q in p['boxes'] for i in (0,2)]
        residual=max(abs(x-y) for x,y in zip(box_edges(a),box_edges(b)))
        if residual>4:continue
        if any(not any(k in labels and labels[k][0]==view and wall(labels[k][1]) for k in p['cladding_refs'])
               for p,view in [(a,v1),(b,v2)]):continue
        for k,s in a['details'].items():
            peer=matches.get(k); other=b['details'].get(peer)
            if not other or s['role']!='cladding_run' or s['role']!=other['role'] or s['mm']!=other['mm']:continue
            endpoints=[[position(plan,pt) for pt in item['endpoints']] for plan,item in [(a,s),(b,other)]]
            if max(abs(x-y) for x,y in zip(*endpoints))>4:continue
            if not all(abs(item['endpoints'][1]-plan['library']['lo'])/plan['scale']<4 and
                       (item['line']-plan['boxes'][-1][3])/plan['scale']>0
                       for plan,item in [(a,s),(b,other)]):continue
            candidates.append(dict(status='same_run',views=[v1,v2],refs=[k,peer],mm=s['mm'],
                 plan_label_refs=a['cladding_refs']+b['cladding_refs'],registration_error_mm=round(residual,2)))
    return candidates[0] if len(candidates)==1 else dict(status='review')

def identify(left,right,base,review,pack,scope):
    repeated=repeated_run(base,review,pack)
    side_refs=[]
    if repeated['status']=='same_run':
        for link in scope['local']['side_links']:
            faces=[f for f in right if link['ref'] in f['refs']]
            if (len(faces)==1 and link['size_ref'] in repeated['refs']
                    and set(link['plan_label'])&set(repeated['plan_label_refs'])
                    and abs(faces[0]['width']-repeated['mm'])<2):
                side_refs.append(link['ref'])
    def compare(aa,bb):
        return [dict(a=a['id'],b=b['id'],relation=face_relation(a,b)) for a,b in product(aa,bb)]
    controls=[]
    for a,b in combinations(left+right,2):
        if a['mark']!=b['mark'] or abs(a['width']-b['width'])>3 or abs(a['height']-b['height'])>3:continue
        controls.append(dict(a=a['id'],b=b['id'],relation=face_relation(a,b)))
    return dict(faces=left+right,plan_repeat=repeated,side_elevation_links=side_refs,
                cross_item=compare(left,right),similar_size_controls=controls,
                scope_changed=False,ready_for_blocks=False,physical_piece_count=None)
