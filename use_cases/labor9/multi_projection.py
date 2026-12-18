"""Offline registration for dimensioned runs seen from several directions.
Geometry uses only orthographic views. A perspective can supply semantic links.
"""
from itertools import pairwise
import re
from statistics import median
import numpy as np
from .casework_resolution import only
from .surface_geometry import rect,intervals
from .element_resolution import overlap,printed


def measured(gray,readings):
    """Thin grey dimension rules near centred labels, with a scale consensus per view."""
    candidates=[]
    for k,mm,box in readings:
        if not mm or mm<=0:continue
        x,y,u,b=rect(box,gray)
        vertical=b-y>u-x
        img=gray.T if vertical else gray
        if vertical:x,y,u,b=y,x,b,u
        radius=max(8,round(max(img.shape)*.024))
        lines={}
        for j in range(max(0,y-radius),min(len(img),b+radius+1)):
            if y<j<b-1:continue
            for a,c in intervals(img[j]<251):
                length=c-a
                if length<max(15,u-x) or not a<(x+u)/2<c:continue
                if abs(a+c-x-u)>max(13,.08*length):continue
                tone=float(np.median(img[j,a:c]))
                if not 135<=tone<=245:continue
                lines.setdefault((a,c),[]).append((tone,j))
        for (a,c),rows in lines.items():
            if len(rows)>3:continue
            candidates.append(dict(ref=k,mm=mm,axis='y' if vertical else 'x',lo=a,hi=c,
                                   line=min(rows)[1],scale=(c-a)/mm))
    groups={}
    for sample in candidates:
        group=[s for s in candidates if abs(s['scale']/sample['scale']-1)<.042]
        groups[tuple(sorted(set(s['ref'] for s in group)))]=group
    if not groups:return []
    best=only(g for k,g in groups.items() if len(k)==max(map(len,groups)))
    if not best or len({s['mm'] for s in best})<2:return []
    scale=median(s['scale'] for s in best)
    valid=[s for s in best if abs(s['hi']-s['lo']-s['mm']*scale)<=max(1.4,.018*(s['hi']-s['lo']))]
    return [s for s in valid if sum(t['ref']==s['ref'] for t in valid)==1]


def outlines(img,depth):
    # Both end edges and both long edges must be visible on the plan.
    a,b=depth['lo'],depth['hi']
    def edge(y):
        return (img[max(0,y-2):y+3]<156).any(0)
    across=(img[a+2:b-1]<236).mean(0)>.80
    for x,y in intervals(edge(a)&edge(b)):
        if y-x<=b-a:continue
        if all(across[max(0,j-2):j+3].any() for j in (x,y)):
            yield x,y


def profiles(o,v,spans):
    """Discard nested offsets when looking for the total width of a section."""
    gray=o.gray(v)
    widths=[s for s in spans if s['axis']=='x']
    for s in widths:
        if any(t['lo']<=s['lo'] and t['hi']>=s['hi'] and t['mm']>s['mm'] for t in widths):continue
        if all((gray[:,max(0,x-3):x+4]<160).any(1).mean()>.34 for x in (s['lo'],s['hi'])):
            yield s


def matches(o,plan,v,rows,top):
    """Match both directions. A return is measured along plan Y, never as height."""
    gray=o.gray(plan)
    widths=list(profiles(o,v,rows))
    for depth in top:
        axis='x' if depth['axis']=='y' else 'y'
        tile=gray if axis=='x' else gray.T
        found=[]
        for start,end in outlines(tile,depth):
            s=only(s for s in widths if abs(s['mm']*depth['scale']-(end-start))<=1.5+.021*(end-start))
            if not s:continue
            length=only(t for t in top if t['axis']==axis and
                        abs(t['lo']-start)+abs(t['hi']-end)<=4)
            if length and length['mm']!=s['mm']:continue
            box=[start,depth['lo'],end,depth['hi']]
            if axis=='y':box=[box[1],box[0],box[3],box[2]]
            if not length and len(widths)==1:continue
            found.append(dict(axis=axis,width=s,length=length,box=box,depth=depth,view=v))
        if not found or len(found)!=len(widths):continue
        if len(set(m['width']['ref'] for m in found))!=len(found):continue
        if len(found)>1:
            # Independent section widths must also preserve spacing, up to reflection.
            for a,b in pairwise(found):
                distance=abs(sum(a['box'][::2] if axis=='x' else a['box'][1::2])-
                             sum(b['box'][::2] if axis=='x' else b['box'][1::2]))/2
                spacing=abs(sum(a['width'][j]-b['width'][j] for j in ('lo','hi')))/2
                if abs(distance-spacing*depth['scale']/median(m['width']['scale'] for m in found))>max(4,.03*distance):break
            else:yield found
        else:yield found


def owner(o,plan,m):
    rects=[]
    for eid,row in o.records.items():
        if row['family'] not in ('cabinet','storage','shelving') or row['hold'] or row['possible_same_as']:continue
        if row['scope'] not in ('make','review') or not o.box(eid,m['view']):continue
        box=o.box(eid,plan)
        if not box:continue
        px=rect(box,o.gray(plan))
        along=px[2]-px[0]>px[3]-px[1]
        if along!=(m['axis']=='x') or overlap(px,m['box'])<.32:continue
        rects.append(eid)
    return only(rects)


def chains(o,v,group,rows):
    gray=o.gray(v)
    levels=[]
    for s in rows:
        if s['axis']!='y':continue
        members=[]
        for m in group:
            start,end=m['width']['lo'],m['width']['hi']
            def edge(y):
                return (gray[max(0,y-2):y+3,start:end]<170).any(0).mean()>.82
            if edge(s['lo']) and edge(s['hi']):members.append(m['role'])
        if members:levels.append((s,members))
    if len(levels)<2 or np.ptp([s['hi'] for s,_ in levels])>2:return
    levels.sort(key=lambda p:p[0]['mm'])
    if any(s['lo']<=t['lo'] for (s,_),(t,_) in pairwise(levels)):return
    # Reference levels are shared by matching sections, never summed across views.
    low=0;prev=[]
    for i,(s,members) in enumerate(levels):
        extent=s['lo']<=next((j for j in range(len(gray))
                           if (gray[j,group[0]['width']['lo']:group[0]['width']['hi']]<170).mean()>.8),-10)+3
        field='height' if extent else 'level.'+str(i+1)
        refs=[s['ref']]
        if not o.bind(members[0],field,s['mm'],refs,'common_datum_visible_edges'):return
        o.facts.setdefault('level_chains',[]).append(dict(view=v,members=members,refs=prev+refs,
            low=low,high=s['mm'],field=field,datum_px=s['hi'],edge_px=s['lo']))
        low=s['mm'];prev=refs


def register(o,plan,elevations):
    spans={}
    for v in [plan]+elevations:
        spans[v]=measured(o.gray(v),[(k,n,b) for k,vs,_,n,b,_ in o.ev['readings']
            if vs==[v] and o.ledger[k]['status']=='unresolved'])
    groups=[]
    for v in elevations:
        group=only(matches(o,plan,v,spans[v],spans[plan]))
        if not group:continue
        for m in group:m['eid']=owner(o,plan,m)
        if all(m['eid'] for m in group):groups.append(group)
    if len(groups)<2:return
    runs=[m for g in groups for m in g]
    if len({m['eid'] for m in runs})!=len(runs):return
    if any(overlap(a['box'],b['box'])>.1 for i,a in enumerate(runs) for b in runs[i+1:]):return
    if any(m['eid'] in o.ids.values() for m in runs):return
    if len({g[0]['depth']['ref'] for g in groups})!=len(groups):return
    for i,m in enumerate(sorted(runs,key=lambda m:tuple(m['box'])),1):
        m['role']='case.'+str(i)
        if m['role'] in o.ids:return
    for group in groups:
        v=group[0]['view']
        depth=group[0]['depth']
        nearest=min(group,key=lambda m:abs(m['box'][0 if m['axis']=='x' else 1]-depth['line']))
        for m in group:
            role=m['role'];s=m['width']
            o.promote(m['eid'],role)
            offsets(o,m,spans[v])
            refs=[s['ref']]+([m['length']['ref']] if m['length'] else [])
            o.bind(role,'width',s['mm'],refs,'registered_run')
            o.facts['axes'].append((v,role,s['lo'],s['hi'],refs,'package_pixels'))
            a,b=m['box'][::2] if m['axis']=='x' else m['box'][1::2]
            o.facts.setdefault('plan_axes',[]).append((plan,m['axis'],role,a,b,refs))
            if m is nearest:
                o.bind(role,'depth',depth['mm'],[depth['ref']],'plan_cross_section')
            else:
                o.choice(role+'.depth',depth['mm'],'mm',[depth['ref']]+refs,'aligned_plan_edges',
                         view=plan,box=m['box'],shared_with=nearest['role'])
        chains(o,v,group,spans[v])
    o.facts['registered_runs']=runs
    semantic_links(o,runs)
    o.facts['registrations'].append(dict(views=[plan]+[g[0]['view'] for g in groups],
        method='multiple_orthographic_runs',refs=sorted({s['ref'] for m in runs
            for s in (m['width'],m['length'],m['depth']) if s})))

def offsets(o,m,rows):
    """Small edge dimensions with a real upright at the other end."""
    s=m['width'];v=m['view'];gray=o.gray(v)
    for side,a,b in [('left','lo','hi'),('right','hi','lo')]:
        t=only(t for t in rows if t['axis']=='x' and abs(s[a]-t[a])<=3
               and s['lo']<t[b]<s['hi'] and t['mm']<s['mm']/2)
        if not t:continue
        x=t[b]
        if (gray[:,x-2:x+3]<155).any(1).mean()>.18:
            o.bind(m['role'],side+'_offset',t['mm'],[t['ref']],'measured_to_upright')


def typed_claim(el):
    from .concepts import GLASS,MIRROR
    kind=el['kind']
    if re.search(r'\bLED\b|подсвет|תאורה',kind,re.I):return 'lighting'
    if re.search(MIRROR,kind,re.I):return 'mirror'
    if re.search(GLASS,kind,re.I):return 'glazing'
    if re.search(r'plug|infill|заглуш|סגירה',kind,re.I):return 'infill'
    if re.search(r'facade|front panel|фасад|חזית',kind,re.I):return 'facade'


def semantic_links(o,runs):
    from .concepts import GLASS,MIRROR
    overview=only(v for v,r in o.z['roles'].items() if r=='perspective')
    if not overview:return
    # Anchor actual text on the crop. Never use a perspective for scale.
    refs={}
    for k,(v,b,t) in o.labels.items():
        if printed(o.gray(v)<236,b):refs[k]=(v,b,t)
    bodies={m['role']:o.box(m['eid'],overview) for m in runs if o.box(m['eid'],overview)}
    if not bodies:return
    o.facts['perspectives']={overview:dict(regions=bodies,unit='relative_1000',metric=False)}
    kinds={eid:typed_claim(el) for eid,el in o.elements.items()}
    for eid,kind in kinds.items():
        if not kind or kind=='facade':continue
        row=o.records[eid];el=o.elements[eid]
        views={s['view'] for s in el['regions']}
        if kind=='lighting':
            kelvin=only(set(re.findall(r'(\d{4,5})\s*[KК]\b',el['kind'],re.I)))
            if not kelvin:continue
            pattern=r'\bLED\s*'+kelvin+r'\b'
        elif kind=='infill':
            pattern=(r'гипсокарт|gypsum|גבס' if re.search(r'гипсокарт|gypsum|גבס',el['kind'],re.I)
                     else r'фасадн|facade|חזית')
        else:pattern=GLASS if kind=='glazing' else MIRROR
        hits=[(k,v) for k,(v,b,t) in refs.items() if v in views and re.search(pattern,t,re.I)
              and any(s['view']==v and overlap(s['box'],b)>.25 for s in el['regions'])]
        if not hits or row['hold']:continue
        # One generic caption cannot disambiguate competing claims of the same type.
        if any(kinds[x] in (None,kind) for x in row['possible_same_as']):continue
        if kind=='infill' and not any(re.search(r'plug|infill|заглуш|סגירה',refs[k][2],re.I) for k,v in hits):continue
        if kind=='infill' and re.search(r'гипсокарт|gypsum|גבס',el['kind'],re.I):
            o.choice('scope.'+eid,'separate_trade','choice',[],'host_finish_callout',
                     labels=[k for k,v in hits],exclude_from_joinery=True)
            continue
        role=kind+'.'+kelvin if kind=='lighting' else kind
        if role in o.ids:continue
        if row['scope'] not in ('review','make'):continue
        for other in list(row['possible_same_as']):
            o.records[other]['possible_same_as'].remove(eid)
            row['possible_same_as'].remove(other)
            o.facts.setdefault('distinct',[]).append(dict(claims=[eid,other],labels=[k for k,v in hits],
                                                          basis='different_function_inside_region'))
        if not o.promote(eid,role):continue
        row['evidence']['assembly_feature']=True
        row['evidence']['captions'].extend(dict(ref=k,view=v,placement='matched_callout') for k,v in hits)
        o.facts['components'][role]=dict(kind=kind,not_piece_count=True,labels=[k for k,v in hits])
        if kind=='lighting':
            for k,vs,t,mm,b,_ in o.ev['readings']:
                if mm!=int(kelvin) or o.ledger[k]['status']!='unresolved':continue
                labels=[ref for ref,v in hits if v in vs and overlap(b,refs[ref][1])>.25]
                if labels:o.ledger[k]=dict(status='non_dimensional',role='colour_temperature',
                    owner=role,value=int(kelvin),unit='K',refs=labels)
    functions(o,runs,overview,bodies)


def cells(gray,m,top,bottom):
    """Return only fully bounded fields. A field is not a hardware order."""
    l,r=m['width']['lo'],m['width']['hi']
    if bottom-top<8:return []
    tile=gray[top+2:bottom-1,l:r+1]<155
    if not tile.size or (tile.mean(1)>.85).any():return []
    edges=[l+(a+b)/2 for a,b in intervals(tile.mean(0)>.8)]
    if len(edges)<2 or edges[0]-l>5 or r-edges[-1]>5:return []
    # Merge the strokes of a drawn frame before testing for dividers.
    while len(edges)>2 and edges[1]-edges[0]<=4:edges.pop(0)
    while len(edges)>2 and edges[-1]-edges[-2]<=4:edges.pop()
    cuts=[l]+edges[1:-1]+[r]
    if min(np.diff(cuts))<8:return []
    return [[x,top,y,bottom] for x,y in pairwise(cuts)]



def shelf_fields(o,runs,groups):
    """A labelled group plus matching bounded rows gives a working count only.
    Shelves and glazing can share one opening without creating another carcass.
    """
    occupied=[(s['owner'],box) for key,choice in o.facts['choices'].items()
              if key.endswith('.visible_fields') for s in choice['details']['sections'] for box in s['boxes']]
    for group in groups:
        if group['kind']!='shelving':continue
        el=o.elements[group['claim']]
        name=el['kind']+' '+el['name']
        sliding=re.search(r'pull[ -]?out|выдвиж|נשלף',name,re.I)
        fixed=re.search(r'\bopen\b|открыт|פתוח',name,re.I)
        if bool(sliding)==bool(fixed):continue
        # A generic shelf caption cannot establish a moving mechanism.
        if sliding and not any(re.search(r'pull[ -]?out|выдвиж|נשלף',o.labels[k][2],re.I)
                               for k in group['labels']):continue
        members=group['possible_owners']
        rows=[]
        for m in runs:
            if m['role'] not in members:continue
            v=m['view'];gray=o.gray(v)
            l=m['width']['lo'];r=m['width']['hi']
            lines=[round((a+b)/2) for a,b in intervals((gray[:,l:r]<155).mean(1)>.85)]
            levels=[j for j in o.facts.get('level_chains',[]) if m['role'] in j['members']]
            for j in levels:
                bottom=next((y for y in lines if y>j['edge_px']+2),None)
                if bottom is None or bottom-j['edge_px']<8:continue
                boxes=cells(gray,m,j['edge_px'],bottom)
                if not boxes or any(m['role']==role and overlap(a,b)>.1
                                    for role,a in occupied for b in boxes):continue
                widths=[x2-x1 for x1,_,x2,_ in boxes]
                if max(widths)>1.12*min(widths) or (bottom-j['edge_px'])/min(widths)>.22:continue
                if fixed and len(boxes)!=1:continue
                rows.append(dict(view=v,owner=m['role'],top_mm=j['high'],refs=j['refs'],
                                 boxes=boxes,unit='package_pixels',span_px=bottom-j['edge_px']))
        if {x['owner'] for x in rows}!=set(members):continue
        if sliding:
            # Repeated signatures across bays. Never multiply a label by the number of leaders.
            if len(members)<2 or len({x['view'] for x in rows})!=1:continue
            if len({x['top_mm'] for x in rows})<2:continue
            if any(sum(y['top_mm']==x['top_mm'] for y in rows)!=len(members) for x in rows):continue
            if max(x['span_px'] for x in rows)-min(x['span_px'] for x in rows)>2:continue
        elif len(rows)!=1:continue
        kind='pull_out' if sliding else 'open'
        key='shelving.'+kind+'.visible_fields'
        if key in o.facts['choices']:continue
        occupied.extend((s['owner'],b) for s in rows for b in s['boxes'])
        o.choice(key,sum(len(x['boxes']) for x in rows),'count',sorted({k for x in rows for k in x['refs']}),
                 'shallow_fields_with_shelf_caption',claim=group['claim'],labels=group['labels'],
                 sections=rows,not_hardware=True,not_piece_count=True)

def functions(o,runs,overview,bodies):
    # Relate a captioned functional group to likely hosts by overlapping the
    # *proposed regions*, not by counting OCR copies or entire elevations.
    labels={};groups=[]
    for eid,row in o.records.items():
        if row['family'] not in ('drawers','shelving') or row['hold'] or row['possible_same_as']:continue
        refs=[c['ref'] for c in row['evidence']['captions'] if c['view']==overview]
        if not refs:continue
        regions=[s['box'] for s in o.elements[eid]['regions'] if s['view']==overview]
        owners=[key for key,b in bodies.items() if any(
            min(b[2],a[2])-max(b[0],a[0])>.32*min(a[2]-a[0],b[2]-b[0])
            and a[1]<b[3] and a[3]>b[1] for a in regions)]
        if not owners:continue
        group=dict(claim=eid,labels=refs,possible_owners=owners,kind=row['family'],
                   basis='perspective_region',not_piece_count=True)
        groups.append(group)
        if row['family']=='drawers':
            for key in owners:labels.setdefault(key,[]).append(eid)
    o.facts['functional_groups']=groups
    # Seek the same shallow bank between two measured levels in each labelled
    # section. Ambiguous tiers, unequal divisions or missing edges stay pending.
    candidates={}
    for m in runs:
        role=m['role'];v=m['view']
        if len(labels.get(role,[]))!=1:continue
        levels=[j for j in o.facts.get('level_chains',[]) if role in j['members']]
        for a,b in pairwise(levels):
            if a['high']!=b['low']:continue
            boxes=cells(o.gray(v),m,b['edge_px'],a['edge_px'])
            widths=[u-x for x,_,u,_ in boxes]
            if not widths or max(widths)>1.09*min(widths):continue
            ratio=(a['edge_px']-b['edge_px'])/min(widths)
            if not .08<=ratio<=.65:continue
            candidates.setdefault((b['low'],b['high']),[]).append(
                dict(view=v,owner=role,claim=labels[role][0],boxes=boxes,unit='package_pixels',
                     refs=sorted(set(a['refs']+b['refs']))))
    matched=only((band,rows) for band,rows in candidates.items() if len(rows)==len(labels)
                 and len({x['claim'] for x in rows})>=2 and len({x['view'] for x in rows})>=2)
    if matched:
        band,rows=matched
        o.choice('drawers.visible_fields',sum(len(x['boxes']) for x in rows),'count',
                 [k for x in rows for k in x['refs']],'shared_shallow_band_and_drawer_callouts',
                 levels_mm=band,sections=rows,not_hardware=True,interpretation='candidate_drawer_fronts')
    shelf_fields(o,runs,groups)
