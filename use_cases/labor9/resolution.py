"""Scope-limited experiment. Produce a typed overlay, never rewrite the raw response.
No automatic hand-off to manufacturing. Unconfirmed claims stay out of effective dimensions.
"""
import re
from itertools import combinations
from statistics import median
from . import lab
from .consistency import compare
from .surface_checks import check,has
from .evidence_anchors import one,physical_evidence

def overlap(a,b):
    def area(q):return max(0,q[2]-q[0])*max(0,q[3]-q[1])
    shared=area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])
    return shared/max(1,min(area(a),area(b)))

def repeated(rows):
    # OCR duplicate sources must overlap physically. Equal numbers alone never suffice.
    same={}
    for a,b in combinations(rows.values(),2):
        if a[1]!=b[1] or not a[3] or a[3]!=b[3] or a[5]==b[5] or overlap(a[4],b[4])<.65:continue
        primary,copy=sorted([a,b],key=lambda v:(v[5]!='dimension_inventory',v[0]))
        same[copy[0]]=primary[0]
    return same

def physical_chain(a,rows):
    """Solve an adjacent run only when local symbol, labelled arc, returns and scale agree."""
    door,p=a['door'],a['profile']
    marks=a['marks']
    if not door or not p or p['view']!=door['view'] or not a['plan_cabinet']:return
    dm=door['mark']
    outer,inner=p['outer'],p['inner']
    leading=marks[dm]
    def joins(k,j):
        x,y=marks[k],marks[j]
        return (x['view']==y['view'] and x.get('axis')==y.get('axis')=='x' and abs(x['line']-y['line'])<=2
                and min(abs(x['end']-y['start']),abs(y['end']-x['start']))<=3)
    wall=one(k for k in a['wall_refs'] if joins(k,dm))
    if not wall or not joins(dm,outer):return
    outer_line=marks[outer]
    if not outer_line['start']<p['left']<p['right']<outer_line['end']:return
    if (marks[wall]['start']-leading['start'])*(outer_line['start']-leading['start'])>=0:return
    ids=[wall,dm,outer,inner]
    if not all(rows[k][3] and rows[k][3]>0 for k in ids):return
    scales=[(marks[k]['end']-marks[k]['start'])/rows[k][3] for k in ids]
    if max(scales)/min(scales)>1.05:return
    return dict(wall=wall,opening=dm,bay=outer,cabinet=inner,view=p['view'],px_mm=median(scales))

def resolve(pack,raw,a):
    lab.require(a['source']==lab.snapshot_digest(pack),'wrong package')
    rows={r[0]:r for r in pack['evidence']['readings']}
    labels={i:(v,box,text) for i,v,box,text in pack['evidence']['labels']}
    marks=a['marks']
    previous=compare(pack,raw,marks)
    alerts=previous['events']+check(a['shapes'],raw)
    by_id={r['id']:r for r in raw['measurements']}
    elements={el['id']:el for el in raw['elements']}
    chain=physical_chain(a,rows)
    dupe=repeated(rows)
    sheet=a['shapes']['sheet']
    face=a['face']
    assignments={}
    review=[]
    accepted={}
    def assign(k,owner,role,basis,refs=(),status='bound'):
        lab.require(k in rows and k not in assignments and k not in dupe,'conflicting decisions')
        decision=dict(owner=owner,role=role,status=status,basis=basis,refs=[k,*refs])
        if status=='bound':
            value=rows[k][3]
            lab.require(value and value>0,'empty length')
            decision['mm']=value
            accepted.setdefault(owner,{})[role]=dict(mm=value,refs=decision['refs'])
        assignments[k]=decision
    if chain and (not has('cladding',sheet['title']) or not has('cabinet',sheet['title'])):
        chain=None
    if chain:
        assign(chain['opening'],'opening','width','printed span with named swing and jambs',a['door']['refs'])
        assign(chain['wall'],'wall','run_width','adjacent interval with wall label',a['wall_refs'][chain['wall']])
        assign(chain['bay'],'bay','width','outer interval surrounding projected unit',[chain['cabinet']])
        assign(chain['cabinet'],'cabinet','width','inner interval at paired side returns',[a['plan_cabinet'],face['label']])
    else:review.append('plan_chain')
    # Distinguish level marks from spans. Relative label position and printed values
    # must agree. Never add levels as consecutive panel heights.
    levels=sorted(a['levels'],key=lambda x:a['boxes'][x[0]][1])
    if has('cladding',sheet['title']) and len(levels)>=2 and all(rows[i][3] and rows[j][3] and rows[i][3]>rows[j][3] for (i,_),(j,_) in zip(levels,levels[1:])):
        for index,(k,refs) in enumerate(levels):
            assign(k,'wall',f'level_{index+1}_from_top','aligned elevation triangles',refs)
    else:review.append('levels')
    if a['plan_cabinet'] and has('cabinet',sheet['title']):
        for group,role,basis in [('heights','height','paired markers on both horizontal edges'),('offsets','base_level','level mark at cabinet bottom')]:
            k=one(i for i in a[group] if i not in dupe)
            if k and rows[k][3]:assign(k,'cabinet',role,basis,[face['label']])
            else:review.append(role)
    # Context ownership is limited to a neighbour, not an invented appliance dimension.
    cross=one(a['shapes']['crosses'])
    if chain and cross and a['separate']:
        wall,opening=(marks[chain[q]] for q in ('wall','opening'))
        left=wall['start']<opening['start']
        same_side=(cross['box'][2]<cross['width']/2 if left else cross['box'][0]>cross['width']/2)
        for k,m in marks.items():
            if k in dupe or k in assignments or not same_side:continue
            q=a['boxes'][k]
            beyond=q[2]<wall['start'] if left else q[0]>wall['end']
            if m['view']!=chain['view'] or not beyond:continue
            if m.get('axis')=='x' and (m['end']>wall['start']+3 if left else m['start']<wall['end']-3):continue
            assign(k,'neighbour','outside_run','outside anchored chain on crossed side',a['kitchen_refs'],'context')
    for k,m in marks.items():
        if k in dupe or k in assignments:continue
        if m.get('circle'):
            assign(k,None,None,'round leader marker, no confirmed dimension',status='withheld')
        else:
            text_refs=[i for i,(v,q,s) in labels.items() if v==m['view'] and overlap(q,rows[k][4])>.65 and not re.search(r'\d',s)]
            if text_refs:assign(k,None,None,'OCR overlaps non-numeric label',text_refs,'withheld')
    for k in rows:
        if k not in assignments and k not in dupe:
            assign(k,None,None,'insufficient independent evidence',status='unresolved')
            review.append(k)
    for k,parent in dupe.items():
        assignments[k]=dict(status='duplicate',owner=assignments[parent]['owner'],role=assignments[parent]['role'],refs=[k,parent],basis='same printed mark')

    # Restrict this adapter to the supported mixed assembly. Withhold any unbound
    # requirements instead of forwarding old prose that contains superseded numbers.
    labels_on_door=[i for i,(v,_,text) in labels.items() if re.search(r'חיפוי.*דלת|cladding.*door|облицовк\w* двер',text,re.I) and (not face or v==face['view'])]
    door_finish=bool(chain and labels_on_door and has('cladding',sheet['title']))
    if not door_finish:review.append('door_finish')
    cabinet=bool(chain and has('cabinet',sheet['title']) and face)
    if not cabinet:review.append('cabinet_scope')
    arrow=one(a['shapes']['arrows'])
    sides=bool(cabinet and arrow and arrow['target']==face['label'] and a['mirror'])
    if not sides:review.append('cabinet_sides')
    finish=dict(wall_finish=sheet['finish'],door_cladding=labels_on_door if door_finish else [],
                cabinet_front_mirror=a['mirror'] if cabinet else [],cabinet_bronze=a['bronze'] if cabinet else [],
                cabinet_side_mirror=[arrow['source'],arrow['target']] if sides else [])
    if cabinet:
        # Projection is supported. A hanging system, internal construction and a
        # measured depth do not follow from it.
        review.append('cabinet_depth')
    if len(a['gaps'])==1 and 'wall' in accepted:
        gap,refs=next(iter(a['gaps'].items()))
        accepted['wall']['floor_clearance']=dict(mm=gap,refs=refs)
    else:review.append('floor_clearance')
    scope={}
    for eid,el in elements.items():
        desc=el['name']
        outcome=None
        if cross and a['separate']:
            for reg in el['regions']:
                if reg['view']!=cross['view']:continue
                x,y,u,v=reg['box']
                x0,y0,x1,y1=cross['box']
                inside=(x0<=(x+u)*cross['width']/2000<=x1 and y0<=(y+v)*cross['height']/2000<=y1)
                if inside and (has('kitchen',desc) or re.search(r'oven|microwave|cooktop|appliance',desc,re.I)):
                    outcome='context'
        if not outcome and el['scope']=='make':
            if has('rail',desc):
                outcome='review'
                review.append('rail_owner')
            elif has('cabinet',desc) and cabinet:outcome='cabinet'
            elif has('mirror',desc):
                # A finish leader must resolve to the cabinet, never a second door.
                if sides and arrow['source'] in re.findall(r'\bSF\d+\b',el['evidence']):
                    outcome='cabinet_finish'
                else:outcome='review';review.append(eid)
            elif re.search(r'door',desc,re.I) and door_finish:outcome='door_cladding'
            elif has('cladding',desc) and has('cladding',sheet['title']) and chain:outcome='wall'
            elif re.search(r'floor gap',desc,re.I) and 'floor_clearance' in accepted.get('wall',{}):outcome='wall_detail'
            else:outcome='review';review.append(eid)
        if not outcome:outcome=el['scope']
        scope[eid]=outcome
    # Keep the same source IDs even when the old run merged several physical roles.
    limited=reconcile(raw,previous['bindings'],scope,assignments,accepted,review,door_finish,sides)
    for k,binding in assignments.items():
        binding['prior']={f:by_id[k][f] for f in ['element','status','role']}
    door=dict(a['door']) if a['door'] else None
    if door:
        span=marks[door['mark']]
        door['centre_x']=(span['start']+span['end'])*500/span['width']
    repairs=compare_owners(raw,assignments,scope,door)
    return dict(ownership_changes=repairs,source=a['source'],input_hash=lab.snapshot_digest(raw),measurements=assignments,prior_signals=alerts,
                original_requirements=limited,source_scope=scope,review=sorted(set(review)),
                effective=dict(wall_cladding=bool(chain and has('cladding',sheet['title'])),clad_existing_door=door_finish,
                  cabinet=cabinet,cabinet_profile='projecting' if cabinet else None,
                  kitchen='context' if a['separate'] else 'unconfirmed',finish=finish,dimensions=accepted),
                ready_for_blocks=False)

def prepare(pack):
    import base64
    for m in pack['media']:
        lab.require(lab.digest(base64.b64decode(m['png'],validate=True))==m['sha256'],'media changed')
    return dict(source=lab.snapshot_digest(pack),**physical_evidence(pack))

def compare_owners(raw,assignments,scope,door):
    """Check context rows too. Door rectangles and scope flags are hypotheses."""
    out=[]
    els={el['id']:el for el in raw['elements']}
    for k,decision in assignments.items():
        prior=decision['prior']
        if decision['status']=='duplicate':continue
        eid=prior['element']
        before=els.get(eid,{})
        description=before.get('name','')+' '+prior['role']
        if decision['owner']=='neighbour' and (scope.get(eid)!='context' or prior['status']=='usable' or
                re.search(r'entrance door|entry door|дверь вход|דלת כניסה',description,re.I)):
            out.append(dict(id=k,from_id=eid,reason='outside supported run',to='neighbour'))
        if decision['owner']=='opening' and (scope.get(eid) not in ('door_cladding','host') or not re.search(r'door|דלת|двер',description,re.I)):
            out.append(dict(id=k,from_id=eid,reason='swing, dimension endpoints and entry label',to='opening'))
        if decision['owner']=='bay' and scope.get(eid)=='cabinet':
            out.append(dict(id=k,from_id=eid,reason='larger span surrounds the cabinet',to='bay'))
        if decision['role']=='width' and re.search('depth',prior['role'],re.I):
            out.append(dict(id=k,from_id=eid,reason='width from paired side returns',to=decision['owner']))
    if door:
        for el in els.values():
            if el['scope']!='host' or not re.search(r'door|דלת|двер',el['name'],re.I):continue
            regions=[q['box'] for q in el['regions'] if q['view']==door['view']]
            x=door['centre_x']
            if regions and not any(a<=x<=b for a,_,b,_ in regions):
                out.append(dict(id=el['id'],reason='door region misses confirmed swing',to='opening'))
    return out

def reconcile(raw,bindings,scope,decisions,dimensions,review,door_finish,sides):
    # Never hand free text to geometry. For a mixed sentence keep links to
    # separate accepted facts, quarantine unsupported lengths and hardware.
    extracted=[]
    for i,q in enumerate(raw['requirements'],1):
        eid=q['element']
        owner=scope.get(eid)
        text=q['requirement']
        links=[]
        withheld=[]
        parsed=[]
        if has('rail',text) or re.search(r'sliding mechanism',text,re.I):
            withheld.append('rail_owner')
            review.append('rail_owner')
        if owner!='context':
            if has('mirror',text) and sides:links.append('cabinet_finish')
            if door_finish and re.search(r'cladding (applied )?(onto|over|to) .*door|חיפוי.*דלת',text,re.I):
                links.append('door_cladding')
            if owner=='wall' and re.search(r'formica|פורמיקה|finish',text,re.I):
                links.append('wall_finish')
            if owner=='cabinet' and not withheld:links.append('cabinet')
        for binding in bindings:
            if binding['requirement']!=i:continue
            facts=[]
            for mid in binding['sources']:
                decision=decisions.get(mid)
                if decision and decision['status']=='bound' and decision['owner']==owner and decision['mm']==binding['mm']:
                    facts.append(owner+'.'+decision['role'])
            gap=dimensions.get('wall',{}).get('floor_clearance')
            if owner in ('wall','wall_detail') and gap and gap['mm']==binding['mm'] and re.search(r'floor|מרצפה',text,re.I):
                facts.append('wall.floor_clearance')
            parsed.append(dict(original=binding,linked=sorted(set(facts)),state='rebind' if facts else 'withhold'))
        if any(not b['sources'] and not any(b['mm']==fact['mm'] for dims in dimensions.values()
                                           for fact in dims.values()) for b in bindings if b['requirement']==i):
            review.append('unsupported_length_'+str(i))
        if not (links or withheld or parsed or owner=='context'):
            review.append('requirement_'+str(i))
        extracted.append(dict(index=i,original_owner=eid,links=sorted(set(links)),held=withheld,lengths=parsed,
                              state='context' if owner=='context' else 'evidence_only'))
    return extracted
