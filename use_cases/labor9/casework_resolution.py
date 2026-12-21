"""Evidence-driven, offline resolution for paired elevations of a cabinet with open shelving."""
import re
from statistics import median
from .concepts import OPEN_SHELF
import numpy as np
from . import lab
from .review_marks import adjudicate
from .local_marks import pixels
from .surface_geometry import intervals,rect

def only(seq):
    seq=list(seq)
    return seq[0] if len(seq)==1 else None

def centre(box):
    x,y,r,b=box
    return ((x+r)/2,(y+b)/2)

def labels(ev,view,pattern):
    return [(k,b,t) for k,v,b,t in ev['labels'] if v==view and re.search(pattern,t,re.I)]

def note_sizes(ev,role):
    # Require a nearby material/component callout on the same projection.
    subjects={'battens':r'סרגלי עץ|wood(?:en)? (?:slats|battens)|деревянн\w* рейк',
              'steel_shelves':r'מדף חודר סרגלים|shelf.*battens|полк\w*.*рейк'}
    refs=[]
    for fid,v,b,txt in ev['labels']:
        match=re.search(r'(?<![\d.,])(\d+(?:\.\d+)?)\s*(?:מ["״”׳]מ|mm|мм)(?!\w)',txt,re.I)
        if not match:continue
        if role=='steel_shelves' and not re.search('נירוסטה|stainless|нержав',txt,re.I):continue
        if role=='battens' and not (match.group(0)==txt.strip() or re.search(subjects[role],txt,re.I)):continue
        def attached(box):
            x,y,r,s=box
            return max(x-b[2],b[0]-r,y-b[3],b[1]-s)<=12 and max(abs(a-c) for a,c in zip(centre(b),centre(box)))<60
        ref=only(k for k,box,t in labels(ev,v,subjects[role]) if attached(box))
        if ref:refs.append((float(match[1]),v,fid,ref))
    values=set(q[0] for q in refs)
    if len(values)!=1 or (role=='battens' and len(set(q[1] for q in refs))<2):return None
    return dict(mm=values.pop(),source='explicit_mm',refs=[q[2] for q in refs],subjects=[q[3] for q in refs])

def elevation(ink,levels,span):
    """Locate the panel transition by level symbols, then cross-check scale against plan width."""
    h,w=ink.shape
    edges=[b for a,b in intervals(ink.mean(1)>.24)]
    datums=[]
    for mm,box,k in levels:
        l,t,r,b=rect(box,ink)
        y=max((y for y in edges if 0<t-y<=max(.032*h,2.5*(b-t))),default=None)
        if y is not None:datums.append((mm,y,k))
    if len(datums)<2:return
    (high,y0,k0),(low,top,k1)=sorted(datums,reverse=True)[:2]
    if not high>low>0 or y0>=top:return
    scale=(top-y0)/(high-low)
    floor=top+low*scale
    base=min((y for y in edges if y>top),key=lambda y:abs(y-floor),default=None)
    if base is None or abs(base-floor)>.025*h:return
    expected=span*scale
    lines=[(a+b)//2 for a,b in intervals(ink[top+2:base-2].mean(0)>.76)]
    # Distinct cluster of close, continuous batten edges. No orientation assumption.
    groups=[]
    for x in lines:
        if not groups or x-groups[-1][-1]>.102*expected:groups.append([])
        groups[-1].append(x)
    rails=only(g for g in groups if len(g)>=8 and abs((g[-1]-g[0])/expected-1)<.06)
    if not rails:return
    left,right=rails[0],rails[-1]
    if ink[top-2:top+1,left:right].mean(1).max()<.8:return
    bars=[]
    for a,b in intervals(ink[top:base,left:right].mean(1)>.8):
        if a<.012*(base-top) or b>.99*(base-top):continue
        if bars and a-bars[-1][1]<expected*.045:bars[-1][1]=b
        else:bars.append([a,b])
    return dict(left=left,right=right,top=top,base=base,lines=lines,scale=scale,levels=[high,low],
                refs=[k0,k1],shelf_positions=[(a+b)/2/(base-top) for a,b in bars])

def cabinet(ev,v,frame,ink):
    h,w=ink.shape
    doors=labels(ev,v,r'דלת\s+טאצ|touch.open door|дверь с нажатием')
    drawers=labels(ev,v,r'מגירות פנימיות|internal drawers|внутренние ящики')
    if len(doors)<2 or not drawers:return
    xs=sorted(centre(rect(b,ink))[0] for k,b,t in doors)
    ys=[centre(rect(b,ink))[1] for k,b,t in doors]
    left,right,top,base=(frame[k] for k in ('left','right','top','base'))
    if not top<min(ys)<=max(ys)<base or max(ys)-min(ys)>.025*h:return
    pitch=median(np.diff(xs))
    if pitch<=0 or any(abs(x/pitch-1)>.12 for x in np.diff(xs)):return
    if xs[0]>right:side='right'
    elif xs[-1]<left:side='left'
    else:return
    cuts=[]
    for n in range(len(xs)+1):
        expect=xs[0]+(n-.5)*pitch
        edge=min(frame['lines'],key=lambda x:abs(x-expect))
        if abs(edge-expect)>.11*pitch:return
        cuts.append(edge)
    if abs((cuts[0]-right) if side=='right' else (cuts[-1]-left))>.06*pitch:return
    # Shared visible seam wins over an estimate from the spacing of text labels.
    if side=='right':cuts[0]=right
    else:cuts[-1]=left
    drawer_centres=[centre(rect(b,ink)) for k,b,t in drawers]
    if any(not (xs[0]<=x<=xs[-1] and max(ys)<y<base) for x,y in drawer_centres):return
    # Group notes by the same bounded bay, never by element names from the model alone.
    notes={}
    for key,pattern in {'mirror':'מראה ברונזה|bronze mirror','glass':'זכוכית ברונזה|bronze glass',
                        'lighting':'LED לכל הגובה|full.height led','shelves':r'^מדפים$|^shelves$',
                        'body':'גוף פורניר','drawer_finish':'מגירות פורניר'}.items():
        for fid,b,txt in labels(ev,v,pattern):
            l,t,r,bottom=rect(b,ink)
            if not (cuts[0]<=l<r<=cuts[-1] and top<=t<bottom<=base):continue
            occupied=[i+1 for i,(a,b) in enumerate(zip(cuts,cuts[1:])) if min(b,r)>max(a,l)]
            notes.setdefault(key,[]).append(dict(ref=fid,fronts=occupied))
    drawer_fronts=sorted({i+1 for k,box,t in drawers for i,(a,b) in enumerate(zip(cuts,cuts[1:]))
                          if min(b,rect(box,ink)[2])>max(a,rect(box,ink)[0])})
    return dict(drawer_fronts=drawer_fronts,view=v,side_of_battens=side,bounds_px=[cuts[0],top,cuts[-1],base],front_edges_px=cuts,
                touch_fronts=len(xs),drawer_rows=len(set(round(y) for x,y in drawer_centres)),
                refs=[k for k,b,t in doors+drawers],notes=notes)

def layout(pack,review,plan):
    ev=pack['evidence']
    frames={};owners=[];boxes={}
    for m in pack['media']:
        v=m['view']
        if review['roles'][v]!='elevation':continue
        lv=[(mm,b,k) for k,vs,_,mm,b,_ in ev['readings'] if v in vs and review['actions'].get(k,{}).get('action')=='level']
        ink=pixels(m['png'])
        f=elevation(ink,lv,plan['shelf_span']['mm'])
        if not f:continue
        frames[v]=f
        boxes[v]=[f['left'],f['top'],f['right'],f['base']]
        c=cabinet(ev,v,f,ink)
        if c:owners.append(c)
    if len(frames)!=2 or len(owners)!=1:return
    a,b=frames.values()
    if a['levels']!=b['levels']:return
    pos,other=a['shelf_positions'],b['shelf_positions']
    if len(pos)<2 or len(pos)!=len(other) or max(abs(x-y) for x,y in zip(pos,other))>.018:return
    c=owners[0]
    f=frames[c['view']]
    # Total dimension can include wall clearances. Do not assign its remainder to the case.
    length=c['bounds_px'][2]-c['bounds_px'][0]+f['right']-f['left']
    if not .93<length/(plan['overall_plan_span']['mm']*f['scale'])<1.02:return
    return dict(cabinet=c,batten_bounds_px=boxes,visible_shelf_rows=len(pos),shelf_rows_status='inferred_two_views',
        top_level_mm=a['levels'][1],upper_reference_mm=a['levels'][0],level_refs=a['refs']+b['refs'])

def resolve(pack,raw,rev=None):
    """A new effective view. Previously generated text remains audit evidence only."""
    if rev is None:rev=adjudicate(pack,raw)
    lab.require(rev['source']==lab.snapshot_digest(pack) and rev['answer']==lab.snapshot_digest(raw),'foreign review')
    ev=pack['evidence']
    # The two-zone layout below registers an implicit cabinet/library pair.
    # It cannot replace an explicit inventory of physical components.
    if any(el.get('typed') for el in raw['elements']):
        from .general_resolution import initial
        return initial(pack,raw,rev)
    plan=only(rev['confirmed_plan'])
    spatial=layout(pack,rev,plan) if plan else None
    if not spatial:
        from .general_resolution import initial
        return initial(pack,raw,rev)
    physical={'battens':note_sizes(ev,'battens'),'steel_shelves':note_sizes(ev,'steel_shelves')}
    from .role_evidence import cabinet_by_anchors
    def match(pattern,source=None,kind=None,elevation=False):
        # Link source labels, excluding occurrences outside the relevant projection.
        refs=({k for k,v,_,t in ev['labels'] if re.search(pattern,t,re.I)
               and (not elevation or rev['roles'][v]=='elevation')} if not source
              else set(source['subjects']+source['refs']))
        return only(e['id'] for e in raw['elements'] if e['scope']=='make'
                    and (not kind or re.search(kind,e.get('kind',''),re.I))
                    and refs.intersection(re.findall(r'\bSF\d+\b',e['evidence'])))
    ids=dict(cabinet=cabinet_by_anchors(raw['elements'],spatial['cabinet']['refs']),
             library=match(OPEN_SHELF,elevation=True),
             battens=match(r'סרגלי עץ|wood battens|деревянн\w* рейк',physical['battens']),
             steel_shelves=match(r'נירוסטה|stainless.steel|нержавеющ',physical['steel_shelves']),
             glass=match(r'זכוכית|glass|стекл'),mirror=match(r'מראה|mirror|зеркал'),
             lighting=match(r'\bled\b|תאורה|подсвет',kind=r'light|תאורה|подсвет|led'))
    roles={v:k for k,v in ids.items() if v}
    if not ids['cabinet'] or not ids['library']:
        from .general_resolution import initial
        return initial(pack,raw,rev)
    held=dict(rev['held'])
    for element in raw['elements']:
        views={q['view'] for q in element['regions']}
        if (element['scope']=='make' and views and all(rev['roles'][v]=='plan_view' for v in views)
                and re.search(r'\b(?:upper|overhead)\b|верхн|עליונ',element['name']+' '+element.get('kind',''),re.I)):
            held[element['id']]='vertical placement unconfirmed on horizontal view'
    excluded={k for k,reason in held.items() if reason.startswith('vertical placement') and plan}
    levels={k:v['mm'] for k,v in rev['actions'].items() if v['action']=='level'}
    # Use only established plan spans. Neither a residual width nor an unlocated gap is a part size.
    dimensions={}
    if plan:
        for key,owner,role in [('overall_plan_span','item','overall_span'),('shelf_span','library','width'),
                               ('shelf_depth','library','depth'),('other_bay_depth','cabinet','depth')]:
            if owner!='item' and (not spatial or not ids[owner]):continue
            dimensions[owner+'.'+role]=dict(**plan[key],owner=owner,role=role)
    for role,reading in physical.items():
        if reading and ids[role] and spatial and ids[role] not in held:
            dimensions[role+'.size']=dict(**reading,owner=role,role='thickness' if role=='steel_shelves' else 'batten_size')
    readings={q[0]:q for q in ev['readings']}
    assignments={}
    for m in raw['measurements']:
        k=m['id']
        action=rev['actions'].get(k,{})
        ref=only(name for name,d in dimensions.items() if k in d['refs'])
        if ref:
            binding=dict(status='corrected',fact=ref,primary=k==dimensions[ref]['refs'][0])
        elif action.get('action')=='duplicate':
            binding=dict(status='duplicate',source=action['source'])
        elif k in levels:
            binding=dict(status='confirmed',role='datum',mm=levels[k])
        elif m['status']=='duplicate' and (peer:=only(i for i,mm in levels.items()
                if mm==readings[k][3] and readings[i][1]==readings[k][1])):
            binding=dict(status='duplicate',source=peer)
        elif m['status']=='usable' and (action.get('reason')=='thickness_units' or
                roles.get(m['element']) in physical and re.search('thickness',m['role'],re.I)):
            owner=roles.get(m['element'])
            note=physical.get(owner)
            # Distinguish an OCR reading on the note from an independent dimension-chain numeral.
            row=readings[k]
            same_note=note and any(fid in note['refs'] and v in row[1] and
                all(a<=x<=b for a,x,b in zip(row[4][:2],centre(box),row[4][2:])) for fid,v,box,t in ev['labels'])
            if same_note and owner+'.size' in dimensions:binding=dict(status='corrected',fact=owner+'.size',primary=False)
            else:binding=dict(status='unresolved',reason='separate chain value, not a material specification')
        elif m['status'] in ('rejected','context'):
            binding=dict(status=m['status'])
        else:
            binding=dict(status='unresolved',reason='needs independent span or owner')
        assignments[k]=binding
    scope={e['id']:('excluded_unsubstantiated' if e['id'] in excluded else
           'review' if e['id'] in held or (not spatial and e['scope']=='make') else e['scope']) for e in raw['elements']}
    from .scope_resolution import wall
    panel_refs={k for k,_,_,t in ev['labels'] if wall(t)}
    for e in raw['elements']:
        if e['scope']=='context' and (wall(e['name']) or panel_refs.intersection(re.findall(r'\bSF\d+\b',e['evidence']))):
            scope[e['id']]='review'
    requirements=[]
    for i,req in enumerate(raw['requirements']):
        eid=req['element'];owner=roles.get(eid)
        status='retained'
        if eid in excluded:status='withdrawn'
        elif scope.get(eid)!='make' or not spatial or re.search('finished floor|off floor|to floor|from floor',req['requirement'],re.I):status='review'
        elif owner in physical:
            # A composite claim can carry finish, dimension and assembly notes.
            # Replace only the numeric specification that was actually resolved.
            text=req['requirement'];size=dimensions.get(owner+'.size')
            if size and re.search(r'(?<![\d.])'+re.escape(f"{size['mm']:g}")+r'\s*(?:mm|мм|מ["״”׳]מ)',text,re.I):
                status='replaced'
            elif re.search(r'\d',text):status='review'
        elif owner in ('mirror','glass') and owner not in spatial['cabinet']['notes']:status='review'
        requirements.append(dict(index=i,element=eid,status=status))
    # Composite scope and source-backed finishes. Avoid carrying generated regions or stale descriptions.
    facts={}
    for key,pattern in {
       'item_title':r'^(?:p\d+\s+)?(?:ת[י]?אור\s*פרי[טמ]|description|описание)\b',
       'external_veneer':'פורניר אלון מעושן','batten_finish':'סרגלים.*אלון מעושן',
       'interior':'סנדוויץ.*פורמיקה','concealed_runners':'מסילות סמויים','led_channels':'תעלות לד'}.items():
        refs=[i for i,txt in enumerate(ev['sheet_text']) if re.search(pattern,txt,re.I)]
        if refs:facts[key]=[dict(index=i,text=ev['sheet_text'][i]) for i in refs]
    missing,review=feature_checks(ev,ids,physical,dimensions)
    effective=dict(item=ev['item'],quantity=ev['quantity'],source_facts=facts,layout=spatial,dimensions=dimensions,
                   elements={key:eid for key,eid in ids.items() if eid and scope[eid]=='make'},
                   parents={},unresolved=review,missing=missing)
    if spatial:
        for role in ('glass','mirror'):
            if role in spatial['cabinet']['notes'] and ids[role]:effective['parents'][role]='cabinet'
        for role in ('steel_shelves','battens'):
            if ids[role] and (role+'.size') in dimensions:effective['parents'][role]='library'
    result=dict(source=rev['source'],input_hash=rev['answer'],prior_review=lab.snapshot_digest(rev),
                effective=effective,measurements=assignments,source_scope=scope,original_requirements=requirements,
                ready_for_blocks=False)
    revalidate(result,raw,ev)
    return result

def feature_checks(ev,ids,physical,dimensions):
    from .scope_resolution import wall
    notes=[t for _,_,_,t in ev['labels']]
    def found(pattern):return any(re.search(pattern,t,re.I) for t in notes)
    missing=['exact_cabinet_width','individual_front_widths'] if ids.get('cabinet') else []
    if found(r'מדפי.*ברונזה|bronze.*shel|полк\w*.*бронз'):missing.append('bronze_shelf_count')
    review=[]
    if any(map(wall,notes)):review.append('wall_cladding_scope')
    if found(r'פינה|corner|угол'):review.append('corner_detail_owner')
    if found(r'מרצפה|floor clearance|off floor|от пола'):review.append('floor_clearance_owner')
    if found(r'מדף|מדפי|shel(f|ves)|полк'):review.append('shelf_chain')
    review.extend(role+'.size' for role in physical if (physical[role] or ids.get(role)) and role+'.size' not in dimensions)
    return missing,review

def revalidate(result,raw,ev):
    """Fail closed on stale requirements, inconsistent ownership and double counting."""
    if result.get('profile')=='general':
        from .general_resolution import check
        return check(result,raw,ev)
    require=lab.require
    active=result['effective'];dims=active['dimensions'];place=active['layout']
    assignments=result['measurements']
    require(set(assignments)==set(q[0] for q in ev['readings']),'incomplete evidence coverage')
    require(len(result['original_requirements'])==len(raw['requirements']),'lost requirement')
    for row in result['original_requirements']:
        if row['status'] in ('retained','replaced'):
            require(result['source_scope'][row['element']]=='make','stale requirement')
    for k,b in assignments.items():
        if b['status']=='duplicate':
            require(b['source'] in assignments and assignments[b['source']]['status']!='duplicate','invalid duplicate')
        if b.get('fact'):require(b['fact'] in dims,'unknown dimension')
    for name,dim in dims.items():
        require(dim['owner']=='item' or dim['owner'] in active['elements'],'orphan dimension')
        if dim.get('source')=='explicit_mm':
            require(dim['refs'] and all(q in {s[0] for s in ev['labels']} for q in dim['refs']),'unit source')
            require(note_sizes(ev,dim['owner'])['mm']==dim['mm'],'material size disagrees with label')
        else:
            require(sum(q.get('primary',False) for q in assignments.values() if q.get('fact')==name)==1,'double count')
            require(dim['role']!='height','plan span as height')
    if place:
        c=place['cabinet']
        x,t,r,b=c['bounds_px']
        l,y,u,f=place['batten_bounds_px'][c['view']]
        require((x==u if c['side_of_battens']=='right' else r==l) and (t,b)==(y,f),'incorrect interface')
        require(place['top_level_mm']<place['upper_reference_mm'],'bad levels')
        require(len(c['front_edges_px'])==c['touch_fronts']+1,'front count')
    require(not result['ready_for_blocks'],'understanding only')
