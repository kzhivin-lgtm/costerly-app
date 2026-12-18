"""Evidence-driven front rows and multi-item specifications.
Physical rectangles, opening mechanisms and drawing references stay separate.
"""
import re
from statistics import median
from itertools import pairwise
from .casework_resolution import centre,only
from .assembly_registration import extent,arrows,across,bounds
from .role_evidence import contains,unique_caption
from .stacked_casework import CASE,TOP,FEATURES,within,ratio,base_state,resolve_chain
from .dimension_lines import candidates
from .lab import require

DRAWER=r'\bdrawer|м?выдвижн\w* ящик|מגיר(?:ה|ות)'
DOOR=r'hinged door|דלת ציר|распашн'
UNIT=r'ארו(?:ן|נות)|שידת|cabinet|vanity|cupboard|wardrobe|тумб|шкаф|комод'

def order_scope(e):
    """A named item remains in the order even without a registered view.
    Finishes or accessories after + are not independent cabinets."""
    items=[]
    for row in e['source_facts']['item_title']:
        parts=re.split(r'\s*(?:\+|;|&|\band\b|\bи\b)\s*',row,flags=re.I)
        for t in parts:
            if contains(UNIT,t) and t not in items:items.append(t)
    return [dict(description=t,status='specified_unlocated') for t in items]

def rows_for(g,vertical,groups,cap):
    rows=[]
    regions={k:extent(g,b) for k,b in groups.items()}
    for k,s in sorted(vertical.items(),key=lambda x:x[1]['lo']):
        if s['lo']<cap[3]-.3 or not cap[0]<s['line']<cap[2]:continue
        cells=sorted(set(q for q in g['quads'] if across(s,q,1,.35)
                         and cap[0]-.3<=q[0]<q[2]<=cap[2]+.3))
        # Retain outer contours only. An inset moulding is not another front.
        cells=[q for q in cells if not any(a!=q and within(a,q[:2]) and within(a,q[2:]) for a in cells)]
        if not cells:continue
        width=cap[2]-cap[0]
        if (cells[0][0]-cap[0]>.08*width or cap[2]-cells[-1][2]>.08*width or
            any(not -.25<=b[0]-a[2]<.08*width for a,b in pairwise(cells))):continue
        box=bounds(cells)
        # Match cell centres first. The midpoint of a row falls on a seam
        # and is not a reliable discriminator between adjacent owners.
        hits=[{key for key,region in regions.items() if within(region,centre(q))} for q in cells]
        if any(len(hit)>1 for hit in hits):continue
        owners=sorted(set().union(*hits))
        if any(not hit for hit in hits):
            # A coarse row proposal may miss an outer cell, but never
            # extend it across a competing claim or an unanchored row.
            if len(owners)!=1 or not within(regions[owners[0]],centre(box)):continue
        rows.append(dict(sources=owners,box=box,columns=[list(q) for q in cells],height=k))
    if not rows or {key for row in rows for key in row['sources']}!=set(groups):return
    counts={k:sum(k in row['sources'] for row in rows) for k in groups}
    for row in rows:
        owners=row['sources']
        if len(owners)==1 and counts[owners[0]]==1:
            row['id']=owners[0]
            del row['sources']
        else:
            row['id']='derived.row.'+row['height']
    if any(a['box'][3]>b['box'][1] for a,b in pairwise(rows)):return
    scale=median(ratio(vertical[r['height']]) for r in rows)
    if any(abs(ratio(vertical[r['height']])/scale-1)>.05 for r in rows):return
    return rows

def identify_cells(row,g):
    row['features']=[]
    row['cells']=[]
    for q in row['columns']:
        local=[(k,b,t) for k,(b,t) in g['labels'].items() if within(q,centre(b))]
        features=[dict(role=kind,ref=k,box=list(b),text=t)
                  for k,b,t in local for kind,pattern in FEATURES.items() if contains(pattern,t)]
        row['features'].extend(features)
        drawer=[k for k,b,t in local if contains(DRAWER,t)]
        door=[k for k,b,t in local if contains(DOOR,t)]
        trap=any(x['role']=='trap_clearance' for x in features)
        motion='unknown'
        if drawer and not door:motion='drawer'
        elif door and not drawer:motion='hinged'
        elif trap and not door:motion='likely_drawer'
        row['cells'].append(dict(box=q,motion=motion,refs=drawer+door+[x['ref'] for x in features]))
    if any(c['motion']=='drawer' for c in row['cells']) and not any(c['motion']=='hinged' for c in row['cells']):
        for cell in row['cells']:
            if cell['motion']=='unknown':cell['motion']='likely_drawer';cell['basis']='same row only'

def footprints(g,spans):
    """Find transverse plan dimensions even when a run consists of several
    rectangles. Distinguish the measured run from an adjacent return."""
    for k,w in spans.items():
        i='xy'.index(w['axis']);j=1-i
        for ref,d in spans.items():
            if d['axis']==w['axis'] or abs(ratio(d)/ratio(w)-1)>.04:continue
            if not w['lo']<d['line']<w['hi']:continue
            box=[0.]*4
            for a,s in ((i,w),(j,d)):box[a],box[a+2]=s['lo'],s['hi']
            profiles=sorted(set(q for q in g['quads'] if across(d,q,j,.35)
                                and w['lo']-.35<=q[i]<q[i+2]<=w['hi']+.35),key=lambda q:q[i])
            if not profiles:continue
            if (abs(profiles[0][i]-w['lo'])>.04*(w['hi']-w['lo']) or
                abs(profiles[-1][i+2]-w['hi'])>.04*(w['hi']-w['lo']) or
                any(abs(a[i+2]-b[i])>.35 for a,b in pairwise(profiles))):continue
            for a in arrows(g,box,i):
                tip=a['tip']
                if abs(tip[j]-centre(box)[j])>2*(d['hi']-d['lo']):continue
                title=only((key,t) for key,(b,t) in g['labels'].items() if contains(CASE,t)
                           and w['lo']<centre(b)[i]<w['hi'] and
                           0<(tip[j]-centre(b)[j])*a['sign']<d['hi']-d['lo'])
                if not title:continue
                yield dict(box=box,profiles=[list(q) for q in profiles],width=k,depth=ref,
                           ref=title[0],title=title[1],arrow=a)

def width_evidence(g,plan,spans,cap,scale):
    w=spans[plan['width']];i='xy'.index(w['axis']);j=1-i
    width=(cap[2]-cap[0])/scale
    result=dict(plan_mm=w['mm'],elevation_scale_mm=round(width),status='boundary_review')
    if abs(width-w['mm'])<.035*w['mm']:
        result['status']='aligned'
        return result
    # A contiguous side strip may explain the different endpoints. This
    # is not evidence that the strip belongs to the manufactured unit.
    d=spans[plan['depth']]
    adjacent=only(q for q in g['quads'] if
                  min(abs(q[i]-w['hi']),abs(q[i+2]-w['lo']))<.35 and
                  q[j]<=d['lo']+.35 and q[j+2]>=d['hi']-.35 and
                  abs(width-w['mm']-(q[i+2]-q[i])/ratio(w))<.025*width)
    if adjacent:
        extra=(adjacent[i+2]-adjacent[i])/ratio(w)
        result.update(side_strip=list(adjacent),side_strip_mm=round(extra),
                      full_extent_mm=round(w['mm']+extra))
    return result

def level_marks(g,m,cap,fascia,spans):
    out={}
    for tip,axis,sign in g['arrow_heads']:
        if axis!=1 or sign!=1 or not cap[0]<=tip[0]<=cap[2]:continue
        kind=('top' if abs(tip[1]-cap[1])<.35 else 'underside' if abs(tip[1]-cap[3])<.35
              else 'context' if tip[1]<cap[1] else None)
        if not kind:continue
        k=only(k for k,(b,t,n) in g['readings'].items() if n and t.isdigit() and k not in spans and
               m[k]['status'] in ('unresolved','confirmed') and abs(centre(b)[0]-tip[0])<3 and
               0<tip[1]-centre(b)[1]<max(15,2*(b[3]-b[1])))
        if k:out.setdefault(kind,[]).append(k)
    result={kind:refs[0] for kind,refs in out.items() if len(refs)==1}
    for kind,k in list(result.items()):
        if kind=='context' and ('top' not in result or g['readings'][k][2]<=g['readings'][result['top']][2]):
            del result[k];continue
        m[k]=dict(status='confirmed',role='datum',mm=g['readings'][k][2],position=kind)
    return result

def swing_evidence(g,s):
    """A door swing must sweep a quadrant about an endpoint. The
    dimension may cover just part of the leaf and is not its radius."""
    from math import hypot, atan2, pi
    i='xy'.index(s['axis']);j=1-i
    length=s['hi']-s['lo']
    for pivot,sign in ((s['hi'],-1),(s['lo'],1)):
        for side in (1,-1):
            pts=[]
            for box,path in g['strokes']:
                pt=centre(box)
                u=(pt[i]-pivot)*sign;v=(pt[j]-s['line'])*side
                if min(u,v)<0 or not .9*length<hypot(u,v)<3*length:continue
                if min(box[2]-box[0],box[3]-box[1])<.35:continue
                pts.append((hypot(u,v),atan2(v,u),box))
            sectors={}
            for radius,a,b in sorted(pts):
                sectors[min(5,int(a*12/pi))]=(radius,b)
                if len(sectors)==6 and all(r>=.965*radius for r,_ in sectors.values()):
                    return dict(pivot=pivot,line=s['line'],axis=s['axis'],arc=[list(b) for _,b in sectors.values()])

def register_detail(z,g,vertical_view):
    """Only a captioned, separate detail frame may own its short spans."""
    for eid,c in z['claims'].items():
        if c['scope']!='review' or vertical_view not in c['views']:continue
        for k in c['references']:
            if k not in g['labels']:continue
            b,t=g['labels'][k]
            if not contains(r'חתך|section detail|разрез|сечение',t):continue
            box=only(q for q in g['quads'] if q[0]<centre(b)[0]<q[2] and
                     0<=b[1]-q[3]<b[3]-b[1] and q[3]<z['stack']['cap'][1])
            if not box:continue
            for key,s in z['vector_evidence']['spans'].items():
                if s['view']!=vertical_view or z['measurements'][key]['status']!='unresolved':continue
                pts=[(p,s['line']) if s['axis']=='x' else (s['line'],p) for p in (s['lo'],s['hi'])]
                if all(within(box,pt) for pt in pts):
                    z['measurements'][key]=dict(status='context',reason='section detail only',
                        owner=eid,caption=k,frame=list(box),mm=s['mm'])

def register(z,cfg,views,accept):
    v,p=cfg['view'],cfg['plan'];g=views[v];h=views.get(p)
    e=z['effective'];ids=e['elements'];m=z['measurements'];sp=z['vector_evidence']['spans']
    parent=ids.get('cabinet')
    vertical={k:s for k,s in sp.items() if s['view']==v and s['axis']=='y'}
    plan_spans={k:s for k,s in sp.items() if s['view']==p}
    top,=cfg['top']
    box=extent(g,cfg['top'][top])
    labels={k:(b,t) for k,(b,t) in g['labels'].items() if contains(TOP,t) and within(box,centre(b))}
    note=unique_caption(labels)
    if not note:return
    options=[]
    for cap in g['quads']:
        if not within(box,centre(cap),.5):continue
        fascia=only(k for k,s in vertical.items() if across(s,cap,1,.35) and cap[0]<s['line']<cap[2])
        if not fascia:continue
        rows=rows_for(g,vertical,cfg['fronts'],cap)
        if rows:options.append((cap,fascia,rows))
    if len(options)!=1:return
    cap,fascia,rows=options[0]
    if any('sources' in row and row['id'] in z['claims'] for row in rows):return
    scale=median(ratio(vertical[x['height']]) for x in rows)
    if abs(ratio(sp[fascia])/scale-1)>.06:return
    bottom=rows[-1]['box'][3];body=[cap[0],cap[3],cap[2],bottom]
    if parent:
        # Reuse only an independently registered body covering every measured cell.
        if parent not in cfg.get('bodies',{}):return
        region=extent(g,cfg['bodies'][parent])
        if not all(within(region,centre(q)) for row in rows for q in row['columns']):return
    info=z['stack']=dict(grid=True,view=v,cap=list(cap),body=body,rows=rows,top_ref=note,
                         base='unknown',mounting='unknown',plan=p)
    if parent:info['registered_parent']=dict(id=parent,region=region)
    if len(labels)>1:info['top_refs']=sorted(labels)
    if not parent:
        parent='derived.'+note
        require(parent not in z['claims'],'duplicate identity')
        ids['cabinet']=parent
    z['registration']={}
    def attach(role,eid):
        for k in list(ids):
            if ids[k]==eid:del ids[k]
        ids[role]=eid;e['parents'][role]='cabinet'
        z['claims'][eid].update(role=role,scope='make')
        z['source_scope'][eid]='make'
    attach('worktop',top)
    accept(fascia,'worktop','fascia_height')
    for k,(b,t,n) in g['readings'].items():
        if t==g['labels'][note][1] and b==g['labels'][note][0] and n==sp[fascia]['mm'] and m[k]['status']=='unresolved':
            m[k]=dict(status='duplicate',source=fascia,basis='matching fascia note')
    for row in rows:
        role=row['role']='fronts.'+row['id']
        if 'sources' in row:
            for source in row['sources']:
                for key in list(ids):
                    if ids[key]==source:del ids[key]
                z['claims'][source]['scope']=z['source_scope'][source]='composite_source'
            ids[role]=row['id']
            e['parents'][role]='cabinet'
        else:attach(role,row['id'])
        identify_cells(row,g)
        accept(row['height'],role,'front_height')
    for k,s in sp.items():
        if s['view']!=v or s['axis']!='x':continue
        if any(any(abs(a[2]-s['lo'])<.7 and abs(b[0]-s['hi'])<.7 for a,b in pairwise(row['columns']))
               and row['box'][1]<=s['line']<=row['box'][3] for row in rows):
            accept(k,'cabinet','front_gap',basis='between adjacent fronts')
    plan=only(footprints(h,plan_spans)) if h else None
    if plan:
        boundary=width_evidence(h,plan,sp,cap,scale)
        if boundary['status']=='aligned' or 'side_strip' in boundary:
            info.update(footprint=plan,boundary=boundary)
            z['registration']={p:[v]}
            e['source_facts']['registered_title']=dict(text=plan['title'],ref=plan['ref'],view=p)
            accept(plan['width'],'cabinet','plan_width')
            accept(plan['depth'],'cabinet','depth')
            if boundary['status']=='boundary_review':
                e['unresolved'].append(dict(kind='width_endpoints',refs=[plan['width']],**boundary))
            for k,s in plan_spans.items():
                if s['axis']==sp[plan['width']]['axis'] and k!=plan['width'] and (
                        s['line']-plan['arrow']['tip'][plan['arrow']['axis']])*plan['arrow']['sign']<0:
                    swing=swing_evidence(h,s)
                    if swing and m[k]['status']=='unresolved':
                        m[k]=dict(status='context',reason='door swing outside registered footprint',mm=s['mm'],swing=swing)
    register_detail(z,g,v)
    if not z['registration']:e['unresolved'].append(dict(kind='unlinked_elevation',view=v))
    declarations=order_scope(e)
    e['unresolved'][:]=[x for x in e['unresolved'] if x.get('kind')!='declared_item_location']
    for item in declarations:
        if (plan and z['registration'] and contains(CASE,item['description']) and
                only(x for x in declarations if plan['title'].casefold() in x['description'].casefold())==item):
            item.update(status='registered',owner='cabinet',ref=plan['ref'])
        else:
            e['unresolved'].append(dict(kind='declared_item_location',description=item['description']))
    e['declared_items']=declarations
    info['levels']=level_marks(g,m,cap,fascia,sp)
    gap=only(k for k,s in vertical.items() if abs(s['lo']-bottom)<.35 and
             abs(s['line']-sp[rows[-1]['height']]['line'])<.3 and abs(ratio(s)/scale-1)<.06)
    if gap:
        info['gap_ref']=gap
        state=info['base']=base_state(g,body,sp[gap])
        if state in ('open','wall_hung'):
            accept(gap,'cabinet','floor_clearance')
            info['mounting']='explicit_wall_hung' if state=='wall_hung' else 'possibly_wall_hung'
    if 'top' in info['levels']:
        key=info['top_level']=info['levels']['top']
        lower=m[key]['mm']-sp[fascia]['mm']
        under=info['levels'].get('underside')
        if under and m[under]['mm']!=lower:
            e['unresolved'].append(dict(kind='level_vs_fascia',refs=[key,under,fascia]))
        elif lower>0 and (under or any(i==1 and sign==1 and abs(t[1]-cap[3])<.35 for t,i,sign in g['arrow_heads'])):
            e.setdefault('derived',{})['worktop.underside_level']=dict(mm=lower,refs=[key,fascia],method='level_minus_fascia')
            if 'cabinet.floor_clearance' in e['dimensions']:
                chain=info['vertical_chain']=resolve_chain(z,g,candidates(g),scale,fascia,accept)
                if chain['status']!='balanced':
                    e['unresolved'].append(dict(kind='vertical_balance',refs=chain['refs'],mm=chain['remaining_mm'],
                                                status=chain['status'],reason='check intervals against floor datum'))
    return True

def recover_digits(frame,slots,parts,scale,spans,e):
    """Use a labelled outline in this dimension column as a local alphabet.
    Permit either orientation only if the measured interval disambiguates it."""
    from .dimension_lines import isolated_label,same_outline
    keys={k for d in e['dimensions'].values() for k in d['refs']}
    for i,tick in slots.items():
        part=parts[i]
        if part['mm'] is not None:continue
        hit=isolated_label(frame,tick)
        if not hit:continue
        box,path=hit
        matches=[]
        for k in sorted(keys & spans.keys() & frame['readings'].keys()):
            s=spans[k];region,text,n=frame['readings'][k]
            if (s['axis']!='y' or abs(s['line']-tick['line'])>box[2]-box[0] or n!=s['mm']
                or not text.isdecimal() or len(text)<2 or not int(text)):continue
            unit=n/int(text)
            if unit not in (1,10,100,1000):continue
            letters=sorted([(b,p) for b,p in frame['strokes'] if within(region,centre(b))],
                           key=lambda x:-centre(x[0])[1])
            if len(letters)!=len(text) or any(abs(centre(b)[0]-s['line'])>2*(box[2]-box[0]) for b,p in letters):continue
            for j,(seed,outline) in enumerate(letters):
                if not same_outline(path,outline):continue
                for pos in sorted({j,len(text)-1-j}):
                    digit=int(text[pos]);mm=digit*unit
                    if mm and abs(mm*scale-(tick['hi']-tick['lo']))<.5:
                        matches.append(dict(ref=k,mm=mm,source='verified_column_glyph',box=list(box),
                                            anchor=list(seed),digit=digit,index=pos,text=text,unit=unit))
        if len({x['mm'] for x in matches})!=1:continue
        part.update(matches[0])
        e['derived'][part['above']+'.gap_above']=dict(mm=part['mm'],refs=[part['ref']],
                method=part['source'],witness=[part['line'],part['lo'],part['hi']])

def validate_grid(z):
    info=z['stack'];e=z['effective'];m=z['measurements'];plan=info.get('footprint')
    if 'vertical_chain' in info:
        chain=info['vertical_chain']
        scale=median(ratio(z['vector_evidence']['spans'][row['height']]) for row in info['rows'])
        for gap in chain['parts']:
            if gap.get('source')!='verified_column_glyph':continue
            require(abs(gap['mm']*scale-(gap['hi']-gap['lo']))<.5 and
                    gap['ref'] in chain['refs'] and gap['digit']>0,'incompatible gap scale')
    for row in info['rows']:
        if 'sources' in row:
            require(row['id'] not in z['claims'] and row['sources'] and
                    all(z['source_scope'].get(k)=='composite_source' for k in row['sources']),
                    'unbound measured row')
        qs=row['columns']
        require(bounds(qs)==row['box'] and all(b[0]>=a[2]-.25 for a,b in pairwise(qs))
                and all(abs(q[i]-row['box'][i])<.7 for i in (1,3) for q in qs)
                and [x['box'] for x in row['cells']]==qs,'invalid front grid')
        for cell in row['cells']:
            require(cell['motion'] not in ('drawer','hinged') or cell['refs'],'unsupported mechanism')
    if plan:
        require(info['boundary']['plan_mm']==m[plan['width']]['mm'] and
                'cabinet.width' not in e['dimensions'],'manufacturing width substituted')
        if info['boundary']['status']=='boundary_review':
            require(any(x['kind']=='width_endpoints' for x in e['unresolved']),'hidden width conflict')
    require([q['description'] for q in order_scope(e)]==[q['description'] for q in e['declared_items']],
            'changed item list')
    for item in e['declared_items']:
        if item['status']=='specified_unlocated':
            require(any(q.get('description')==item['description'] for q in e['unresolved']),'omitted scope')
        else:require(plan and item['ref']==plan['ref'] and plan['title'].casefold() in item['description'].casefold(),
                     'unverified item assignment')
