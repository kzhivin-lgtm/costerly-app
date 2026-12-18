"""Register a single case from a labelled footprint and stacked, measured fronts.
Raw claims are proposals. Never infer a count from a repeated text label.
"""
import re
from statistics import median
from .assembly_registration import extent,arrows,across
from .casework_resolution import centre,only
from .dimension_lines import candidates
from .role_evidence import case_component,contains,HARDWARE
from .lab import require

CASE=r'ארון (?:כיור|מגירות|רחצה)|שידת|vanity|drawer (?:unit|cabinet)|sink (?:cabinet|unit)|dresser|тумб|комод'
TOP=r'משטח|countertop|worktop|столешниц'
BASE=r'צוקל|סוקל|plinth|toe.kick|цокол'
SUSPENDED=r'תלוי|wall.hung|floating|подвесн'
FEATURES={'handle':HARDWARE,'trap_clearance':r'פינוי לסיפו|(?:trap|siphon) (?:clearance|cutout)|вырез под сифон'}

def propose(raw,rev):
    plans={k for k,r in rev['roles'].items() if r=='plan_view'}
    matches=[]
    for v,r in rev['roles'].items():
        if r!='elevation':continue
        # Keep an unrelated facade or plan from suppressing a local group.
        linked={b['view'] for e in raw['elements'] if e['scope']=='make' and
                e['id'] not in dict(rev['held']) and any(a['view']==v for a in e['regions'])
                for b in e['regions'] if b['view'] in plans}
        group=group_in_view(raw,rev,v,only(linked or plans))
        if group:matches.append(group)
    return only(matches)

def group_in_view(raw,rev,v,p):
    groups={}
    for x in raw['elements']:
        if x['scope']!='make' or x['id'] in dict(rev['held']):continue
        box=only(r['box'] for r in x['regions'] if r['view']==v)
        if not box:continue
        kind=case_component(x)
        if contains(BASE,x['kind']):kind='plinth'
        groups.setdefault(kind,{})[x['id']]=box
    # A model's door/drawer choice must not suppress measured front regions.
    # A frame proposal is not evidence that the parent cabinet already exists.
    if (groups.get('fronts') or (groups.get('drawers') and groups.get('cabinet'))) and len(groups.get('worktop',{}))==1:
        return dict(plan=p,view=v,bodies=groups.get('cabinet',{}),fronts={**groups.get('drawers',{}),**groups.get('fronts',{})},
                    top=groups['worktop'],bases=groups.get('plinth',{}))
    if groups.get('drawers') and len(groups.get('worktop',{}))==1 and not groups.get('cabinet'):
        return dict(plan=p,view=v,drawers=groups['drawers'],top=groups['worktop'],bases=groups.get('plinth',{}))

def within(q,xy,pad=0):
    return all(l-pad<=x<=r+pad for l,x,r in zip(q[:2],xy,q[2:]))

def ratio(span):
    return (span['hi']-span['lo'])/span['mm']

def footprints(frame,spans):
    for q in frame['quads']:
        pair=[only(k for k,s in spans.items() if s['axis']==a and across(s,q,i,.3))
              for i,a in enumerate('xy')]
        if not all(pair) or abs(ratio(spans[pair[0]])/ratio(spans[pair[1]])-1)>.04:continue
        for w in (0,1):
            depth=q[3-w]-q[1-w]
            for arrow in arrows(frame,q,w):
                tip=arrow['tip']
                if abs(tip[1-w]-centre(q)[1-w])>1.5*depth:continue
                for ref,(b,t) in frame['labels'].items():
                    x=centre(b)
                    if (contains(CASE,t) and q[w]<=x[w]<=q[w+2] and
                        abs(x[1-w]-tip[1-w])<depth and
                        (x[1-w]-centre(q)[1-w])*arrow['sign']<0):
                        yield dict(box=list(q),width=pair[w],depth=pair[1-w],title=t,ref=ref,arrow=arrow)

def members(frame,spans,claims):
    # Require unique one-to-one registration in both directions.
    matches=[]
    for q in frame['quads']:
        k=only(k for k,s in spans.items() if s['axis']=='y' and across(s,q,1,.3)
               and q[0]<=s['line']<=q[2])
        if not k:continue
        eid=only(i for i,b in claims.items() if within(extent(frame,b),centre(q)))
        if eid:matches.append(dict(id=eid,box=list(q),height=k))
    if len(matches)!=len(claims) or {m['id'] for m in matches}!=set(claims):return
    rows=sorted(matches,key=lambda m:m['box'][1])
    first=rows[0]['box']
    if any(abs(m['box'][i]-first[i])>.5 for i in (0,2) for m in rows):return
    if any(a['box'][3]>b['box'][1] for a,b in zip(rows,rows[1:])):return
    return rows

def base_state(frame,body,span):
    lo,hi=span['lo'],span['hi']
    area=[body[0],lo,body[2],hi]
    notes=[t for b,t in frame['labels'].values() if within(area,centre(b))]
    panel=any(across(span,q,1,.3) and q[0]>=body[0]-.3 and q[2]<=body[2]+.3
              and q[2]-q[0]>.5*(body[2]-body[0]) for q in frame['quads'])
    named=any(contains(BASE,t) for t in notes)
    hung=any(contains(SUSPENDED,t) and within(body,centre(b),5) for b,t in frame['labels'].values())
    if panel and named and not hung:return 'plinth'
    edges=frame.get('edges',[])
    floor=any(abs(y-hi)<.3 and abs(b-hi)<.3 and x<=body[0]+.3 and a>=body[2]-.3
              for x,y,a,b in edges)
    # A bounding wall continuing above the case and below the finished
    # floor is not a leg. Keep short returns at either end as supports.
    def wall(x,y,b):
        return min(abs(x-body[i]) for i in (0,2))<.3 and y<body[1]-.3 and b>hi+.3
    support=any(body[0]-.3<x<body[2]+.3 and not wall(x,y,b) and abs(x-a)<.3 and abs(x-span['line'])>.3
                and min(b,hi)-max(y,lo)>.65*(hi-lo) for x,y,a,b in edges)
    if floor and not (support or panel or named):return 'wall_hung' if hung else 'open'
    return 'unknown'

def displaced(frame,ledger,refs):
    # A translation shared by a whole dimension column, not equality of values.
    readings=frame['readings']
    lane=frame['reading_lanes']
    pairs=[]
    for k,(b,t,mm) in readings.items():
        if ledger[k]['status']!='unresolved' or not t.isdigit():continue
        for ref in refs:
            r,u,n=readings[ref]
            if (t,mm,lane[k])!=(u,n,lane[ref]):continue
            dx,dy=[a-c for a,c in zip(centre(r),centre(b))]
            if max(abs(dx),abs(dy))<max(2*(r[2]-r[0]),2*(r[3]-r[1]),.1*(frame['clip'][2]-frame['clip'][0])):
                pairs.append((k,ref,dx,dy))
    groups=set()
    for _,_,x,y in pairs:
        matches=tuple(sorted((k,ref) for k,ref,a,b in pairs if abs(x-a)<3 and abs(y-b)<3))
        if (len(matches)>=2 and len({k for k,r in matches})==len({r for k,r in matches})==len(matches)
            and len({readings[k][2] for k,r in matches})>=2):groups.add(matches)
    if len(groups)==1:
        matches,=groups
        for k,r in matches:ledger[k]=dict(status='duplicate',source=r,basis='translated_column',
                                          anchors=[ref for _,ref in matches])

def bind(z,views,accept):
    cfg=z.pop('stack_candidates')
    if 'fronts' in cfg:
        from .front_grid import register
        if cfg['view'] in views and register(z,cfg,views,accept):return True
        # Without a registered grid the observed faces do not establish
        # independent drawer boxes. Keep the original claim for review.
        e=z['effective']
        for eid in cfg['fronts']:
            claim=z['claims'][eid]
            if claim['scope']!='make' or claim['role']!='drawers':continue
            if e['elements'].get('drawers')==eid:del e['elements']['drawers']
            claim['scope']=z['source_scope'][eid]='review'
            e['unresolved'].append(dict(kind='unregistered_front',element=eid))
        return
    if cfg['view'] not in views:return
    v,p=cfg['view'],cfg['plan']
    f=views[v]
    e=z['effective'];ids=e['elements'];ledger=z['measurements']
    spans=z['vector_evidence']['spans']
    def subset(view):return {k:s for k,s in spans.items() if s['view']==view}
    plan=only(footprints(views[p],subset(p))) if p in views else None
    rows=members(f,subset(v),cfg['drawers'])
    if (p in views and not plan) or not rows or 'cabinet' in ids:return
    if any(k not in ('drawers','worktop','plinth') for k in ids):return
    scale=median(ratio(spans[m['height']]) for m in rows)
    if any(abs(ratio(spans[m['height']])/scale-1)>.04 for m in rows):return
    front=rows[0]['box'];bottom=rows[-1]['box'][3]
    top,=cfg['top']
    cap=only(q for q in f['quads'] if within(extent(f,cfg['top'][top]),centre(q))
             and q[3]<=front[1] and q[0]<=front[0] and q[2]>=front[2]
             and (not plan or abs((q[2]-q[0])/scale/spans[plan['width']]['mm']-1)<.035))
    if not cap:return
    note=only(k for k,(b,t) in f['labels'].items() if contains(TOP,t)
              and within(extent(f,cfg['top'][top]),centre(b)))
    if not note:return
    body=[cap[0],cap[3],cap[2],bottom]
    if not all(any(abs(q[i]-body[i])<.3 and abs(q[1]-body[1])<.3 and abs(q[3]-bottom)<.3
                   for q in f['quads']) for i in (0,2)):return
    parent='derived.'+(plan['ref'] if plan else note)
    if parent in z['claims']:return
    ids['cabinet']=parent
    info=z['stack']=dict(plan=p,view=v,body=body,cap=list(cap),rows=rows,
                         top_ref=note,base='unknown',mounting='unknown')
    z['registration']={}
    if plan:
        e['source_facts']['registered_title']=dict(text=plan['title'],ref=plan['ref'],view=p)
        z['registration'][p]=[v]
        info.update(footprint=plan,registration_refs=[plan['ref'],note,plan['width'],plan['depth']])
    else:
        e['unresolved'].append(dict(kind='unlinked_elevation',view=v))
    def attach(role,eid):
        for old in list(ids):
            if ids[old]==eid:del ids[old]
        ids[role]=eid
        e['parents'][role]='cabinet'
        z['claims'][eid].update(role=role,scope='make')
        z['source_scope'][eid]='make'
    attach('worktop',top)
    if plan:
        for key in ('width','depth'):accept(plan[key],'cabinet',key)
    for m in rows:
        role=m['role']='drawers.'+m['id']
        attach(role,m['id'])
        accept(m['height'],role,'front_height')
        m['features']=[dict(role=kind,ref=k,box=list(b),text=t)
                       for kind,pattern in FEATURES.items() for k,(b,t) in f['labels'].items()
                       if within(m['box'],b[:2]) and within(m['box'],b[2:]) and contains(pattern,t)]
    gap=only(k for k,s in subset(v).items() if s['axis']=='y' and abs(s['lo']-bottom)<.3
             and abs(s['line']-spans[rows[-1]['height']]['line'])<.3 and abs(ratio(s)/scale-1)<.05)
    for eid in cfg['bases']:
        if ids.get('plinth')==eid:del ids['plinth']
        z['claims'][eid]['scope']=z['source_scope'][eid]='review'
    if gap:
        state=info['base']=base_state(f,body,spans[gap])
        info['gap_ref']=gap
        if state in ('open','wall_hung'):
            accept(gap,'cabinet','floor_clearance')
            info['mounting']='explicit_wall_hung' if state=='wall_hung' else 'possibly_wall_hung'
        elif state=='plinth' and len(cfg['bases'])==1:
            eid,=cfg['bases']
            if not within(extent(f,cfg['bases'][eid]),(centre(body)[0],(bottom+spans[gap]['hi'])/2)):
                info['base']='unknown'
            else:
                attach('plinth',eid)
                accept(gap,'plinth','height')
    displaced(f,ledger,[m['height'] for m in rows]+([gap] if gap else []))
    recover_dimensions(z,f,scale,accept)
    return True

def recover_dimensions(z,f,scale,accept):
    info=z['stack'];v=info['view'];cap=info['cap'];rows=info['rows']
    spans=z['vector_evidence']['spans'];ledger=z['measurements'];e=z['effective']
    ticks=candidates(f)
    def recover(box,axis,owner,role,region,allowed=None):
        span=only(s for s in ticks if s['axis']=='xy'[axis] and across(s,box,axis,.3)
                  and region[1-axis]<=s['line']<=region[3-axis])
        if not span:return
        key=only(k for k,(b,t,mm) in f['readings'].items() if t.isdigit() and mm and
                 ledger[k]['status']=='unresolved' and k not in spans and within(region,centre(b),5)
                 and (allowed is None or mm in allowed) and abs((span['hi']-span['lo'])/scale/mm-1)<.05)
        if not key:return
        spans[key]=dict(**span,mm=f['readings'][key][2],view=v,projection='elevation',source='scaled_endpoints')
        accept(key,owner,role,basis='unique local value and scaled endpoints')
        return key
    front=rows[0]['box']
    recover(front,0,'cabinet','front_width',[*front[:3],rows[-1]['box'][3]])
    note=f['labels'][info['top_ref']][1]
    notes={k:mm for k,(b,t,mm) in f['readings'].items() if t==note and mm}
    fascia=recover(cap,1,'worktop','fascia_height',cap,set(notes.values()))
    if fascia:
        for k,mm in notes.items():
            if mm==spans[fascia]['mm'] and ledger[k]['status']=='unresolved':
                ledger[k]=dict(status='duplicate',source=fascia,basis='matching_fascia_note')
    def marker(y):
        return only(t for t,a,d in f['arrow_heads'] if a==1 and d==1 and abs(t[1]-y)<.3 and cap[0]<=t[0]<=cap[2])
    top=marker(cap[1]);under=marker(cap[3])
    datums=[k for k in f['readings'] if ledger[k].get('role')=='datum']
    displaced(f,ledger,datums)
    if not top:return
    key=only(k for k in datums if abs(centre(f['readings'][k][0])[0]-top[0])<3 and
             0<top[1]-centre(f['readings'][k][0])[1]<cap[3]-cap[1])
    if not key:return
    info['top_level']=key
    if not (under and fascia):return
    mm=ledger[key]['mm']-spans[fascia]['mm']
    if mm<=0:return
    if any(abs(centre(f['readings'][k][0])[0]-under[0])<3 and
           0<under[1]-centre(f['readings'][k][0])[1]<cap[3]-cap[1] and
           ledger[k]['mm']!=mm for k in datums):return
    e.setdefault('derived',{})['worktop.underside_level']=dict(mm=mm,refs=[key,fascia],method='level_minus_fascia')
    # Flag a displaced decimal at the expected arrow, without promoting
    # the OCR spelling or counting it as a second independent dimension.
    for k,(b,t,n) in f['readings'].items():
        if ledger[k]['status']!='unresolved' or '.' not in t or not n:continue
        if not any(abs(n*factor-mm)<.01 for factor in (.1,10,100)):continue
        if any(q.get('basis')=='translated_column' and q['source']==key and
               abs(centre(b)[0]-centre(f['readings'][other][0])[0]-(under[0]-top[0]))<2 and
               abs(centre(b)[1]-centre(f['readings'][other][0])[1]-(under[1]-top[1]))<2
               for other,q in ledger.items()):
            ledger[k].update(reason='possible displaced decimal at derived level',candidate_mm=mm,
                             refs=[key,fascia])
    if 'cabinet.floor_clearance' in e['dimensions']:
        chain=resolve_chain(z,f,ticks,scale,fascia,accept)
        info['vertical_chain']=chain
        if chain['status']!='balanced':
            e['unresolved'].append(dict(kind='vertical_balance',mm=chain['remaining_mm'],
                refs=chain['refs'],status=chain['status'],reason='unassigned intervals' if
                chain['status']=='incomplete' else 'continuous dimensions disagree with level'))

def resolve_chain(z,frame,ticks,scale,fascia,accept):
    """Trace the physical boundaries before comparing levels to interval sums."""
    from .dimension_lines import gap_readings
    info=z['stack'];e=z['effective'];ledger=z['measurements']
    spans=z['vector_evidence']['spans']
    parts=[];slots={}
    def add(kind,k):
        s=spans[k]
        parts.append(dict(kind=kind,lo=s['lo'],hi=s['hi'],line=s['line'],mm=s['mm'],ref=k))
    add('fascia',fascia)
    refs=[m['height'] for m in info['rows']]+[info['gap_ref']]
    for m in info['rows']:
        s=spans[m['height']]
        prev=parts[-1]['hi']
        if s['lo']>prev+.3:
            witness=only(t for t in ticks if t['axis']=='y' and abs(t['line']-s['line'])<.3
                         and abs(t['lo']-prev)<.3 and abs(t['hi']-s['lo'])<.3)
            if witness:slots[len(parts)]=witness
            parts.append(dict(kind='gap',lo=prev,hi=s['lo'],line=s['line'],mm=None,above=m['role']))
        add('front',m['height'])
    add('floor_clearance',info['gap_ref'])
    for i,mark in gap_readings(frame,ledger,slots,refs,scale):
        part=parts[i]
        part.update(mark)
        k=mark['ref']
        if mark['source']=='registered_digit':
            spans[k]=dict(**slots[i],mm=mark['mm'],view=info['view'],projection='elevation',source=mark['source'])
            accept(k,part['above'],'gap_above',basis='registered vector digit and witness pair')
        else:
            e['derived'][part['above']+'.gap_above']=dict(mm=mark['mm'],refs=[k],
                    method='matching_vector_digit',witness=[part['line'],part['lo'],part['hi']])
    if info.get('grid'):
        from .front_grid import recover_digits
        recover_digits(frame,slots,parts,scale,spans,e)
    top=ledger[info['top_level']]['mm']
    return summarize(parts,info['top_level'],top)

def summarize(parts,key,top):
    total=sum(x['mm'] for x in parts if x['mm'] is not None)
    complete=all(x['mm'] is not None for x in parts)
    delta=round(top-total,6)
    return dict(parts=parts,refs=list(dict.fromkeys([key]+[x['ref'] for x in parts if 'ref' in x])),
                level_mm=top,known_mm=total,remaining_mm=delta,
                status='incomplete' if not complete else 'conflict' if delta else 'balanced')

def validate_chain(z):
    info=z['stack'];e=z['effective'];chain=info['vertical_chain'];parts=chain['parts']
    key=info['top_level'];spans=z['vector_evidence']['spans']
    require(chain==summarize(parts,key,z['measurements'][key]['mm']),'incorrect chain sum')
    require(all(abs(a['hi']-b['lo'])<=.3 for a,b in zip(parts,parts[1:]))
            and all(p['lo']<p['hi'] for p in parts),'broken dimension chain')
    fixed=[p['ref'] for p in parts if p['kind']!='gap']
    require(fixed==e['dimensions']['worktop.fascia_height']['refs']+
            [m['height'] for m in info['rows']]+[info['gap_ref']],'missing interval')
    anchors={x['ref']:x for x in parts if x.get('source')=='registered_digit'}
    for i,x in enumerate(parts):
        if x['kind']=='gap':
            require(i+1<len(parts) and parts[i+1]['kind']=='front' and
                    e['dimensions'][x['above']+'.front_height']['refs']==[parts[i+1]['ref']],
                    'gap not registered to front')
            if x['mm'] is None:continue
            require(x['lo']-.35<=centre(x['box'])[1]<=x['hi']+.35,'label outside interval')
            if x['source']=='registered_digit':
                require(e['dimensions'][x['above']+'.gap_above']['refs']==[x['ref']],
                        'misplaced registered gap')
            if x['source']=='verified_column_glyph':
                d=e['derived'][x['above']+'.gap_above']
                require(x['ref'] in spans and x['anchor']!=x['box'] and
                        d['mm']==x['mm'] and d['refs']==[x['ref']] and
                        d['witness']==[x['line'],x['lo'],x['hi']] and
                        x['digit']*x['unit']==x['mm'] and
                        int(x['text'])*x['unit']==spans[x['ref']]['mm'] and
                        int(x['text'][x['index']])==x['digit'],'bad column digit')
                continue
            if x['source']=='matching_vector_digit':
                seed=anchors.get(x['ref'])
                d=e['derived'][x['above']+'.gap_above']
                require(seed and seed['box']==x['anchor'] and seed['box']!=x['box'] and
                        x['mm']==seed['mm']==d['mm'] and d['refs']==[x['ref']] and
                        d['witness']==[x['line'],x['lo'],x['hi']],'unproven repeated digit')
                continue
        s=spans[x['ref']]
        require(s['view']==info['view'] and s['axis']=='y' and
                all(x[k]==s[k] for k in ('mm','lo','hi','line')),'chain witness mismatch')
    issues=[x for x in e['unresolved'] if x['kind']=='vertical_balance']
    require(len(issues)==int(chain['status']!='balanced') and all(x['mm']==chain['remaining_mm']
            and x['status']==chain['status'] for x in issues),'incorrect conflict status')

def layer_links(z,claims,physical,occurrence):
    info=z['stack'];ids=z['effective']['elements'];parent=ids['cabinet']
    def obs(v,q):return occurrence('registered_bounds',v,q,'page_points')
    v=info['view']
    observations=([obs(info['plan'],info['footprint']['box'])] if 'footprint' in info else [])+[obs(v,info['body'])]
    if parent in claims:
        claims[parent]['resolved_bounds']=observations
    else:
        physical[parent]=dict(role='cabinet',parent=None,attributes=[],origin='registered_geometry',
                              observations=observations)
    claims[ids['worktop']].update(parent=parent,resolved_bounds=[obs(v,info['cap'])])
    for m in info['rows']:
        boxes=[obs(v,q) for q in m.get('columns',[m['box']])]
        attrs=[dict(role=x['role'],refs=[x['ref']],observations=[obs(v,x['box'])],text=x['text'])
               for x in m['features']]
        if 'sources' in m:
            physical[m['id']]=dict(role=m['role'],parent=parent,observations=boxes,attributes=attrs,
                                   origin=dict(method='measured_row',source_claims=m['sources']))
        else:
            claims[m['id']].update(parent=parent,resolved_bounds=boxes,attributes=attrs)
    if info['base']=='plinth' and 'plinth' in ids:claims[ids['plinth']]['parent']=parent

def spatial_links(g):
    info=g.z['stack'];e=g.z['effective'];plan=info.get('footprint',{'title':None})
    g.node('cabinet',base=info['base'],mounting=info['mounting'],title=plan['title'])
    g.link('worktop','on','cabinet',[info['top_ref']])
    prev='worktop'
    for m in info['rows']:
        if 'cells' in m:g.node(m['role'],cells=m['cells'])
        g.link(m['role'],'inside','cabinet',[m['height']])
        g.link(m['role'],'below',prev,[m['height']])
        prev=m['role']
    if 'plinth' in e['parents']:g.link('plinth','below','cabinet',[info['gap_ref']])
    d=e.get('derived',{}).get('worktop.underside_level')
    if d:g.band(d['mm'],g.z['measurements'][info['top_level']]['mm'],d['refs'],owner='worktop')
    if 'vertical_chain' in info:g.node('cabinet',vertical_chain=info['vertical_chain'])
    for x in e['unresolved']:
        if x['kind'] in ('vertical_balance','declared_item_location','width_endpoints','unlinked_elevation','level_vs_fascia'):g.review.append(x)

def validate(z):
    info=z['stack'];e=z['effective'];spans=z['vector_evidence']['spans']
    dims=e['dimensions'];plan=info.get('footprint');ids=e['elements']
    if info.get('grid'):
        from .front_grid import validate_grid
        validate_grid(z)
    if plan:require(info['view'] in z['registration'].get(info['plan'],[]),'lost plan registration')
    for name in (('width','depth') if plan else ()):
        s=spans[plan[name]]
        i='xy'.index(s['axis'])
        require((i==plan['arrow']['axis'])==(name=='depth') and across(s,plan['box'],i,.3)
                and dims['cabinet.'+('plan_width' if info.get('grid') and name=='width' else name)]['refs']==[plan[name]],'wrong plan axis')
    require(len(ids)==len(set(ids.values())),'duplicate case')
    if ids['cabinet'] in z['claims']:
        owner=info.get('registered_parent',{})
        claim=z['claims'][ids['cabinet']]
        require(info.get('grid') and owner.get('id')==ids['cabinet'] and
                claim['scope']=='make' and claim['role']=='cabinet' and
                all(within(owner['region'],centre(q)) for row in info['rows'] for q in row['columns']),
                'unverified existing case')
    for k,q in z['measurements'].items():
        if q.get('basis')!='translated_column':continue
        require(q['status']=='duplicate' and q['source'] in q['anchors'] and
                len(set(q['anchors']))>=2 and k not in spans and
                z['measurements'][q['source']]['status'] in ('confirmed','unresolved'),'invalid displaced source')
    last=info['cap'][3]
    for m in info['rows']:
        role=m['role'];q=m['box']
        require(last<=q[1] and ids[role]==m['id'] and e['parents'][role]=='cabinet'
                and dims[role+'.front_height']['refs']==[m['height']]
                and across(spans[m['height']],q,1,.3),'invalid front binding')
        last=q[3]
    require(('cabinet.floor_clearance' in dims)==(info['base'] in ('wall_hung','open'))
            and not ('plinth' in ids and 'cabinet.floor_clearance' in dims),'invalid base')
    d=e.get('derived',{}).get('worktop.underside_level')
    if d:
        require(d['refs']==[info['top_level'],*dims['worktop.fascia_height']['refs']] and
                d['mm']==z['measurements'][info['top_level']]['mm']-dims['worktop.fascia_height']['mm'],
                'invalid level difference')
        if 'cabinet.floor_clearance' in dims:validate_chain(z)
