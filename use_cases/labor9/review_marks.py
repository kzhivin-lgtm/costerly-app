"""Independent replay of production-source crops. No API access or manufacturing steps."""
import copy, itertools, re, os, json
from collections import defaultdict
import numpy as np
from . import lab

from .consistency import compare,axis
from .local_marks import inspect_package,pixels
from .surface_checks import inspect,check
from .resolution import repeated

from .concepts import projection,OPEN_SHELF,GLASS,MIRROR

def signature(m):
    frame=pixels(m['png'])
    return np.array([[col.mean() for col in np.array_split(row,24,axis=1)] for row in np.array_split(frame,14)]).flatten()

def repeated_projections(pack,kinds):
    records=pack['evidence']['readings']
    pairs=[]
    for x,y in itertools.combinations(pack['media'],2):
        u,v=x['view'],y['view']
        if kinds[u]!=kinds[v] or x['page']==y['page']:continue
        sig1,sig2=signature(x),signature(y)
        if not min(sig1.std(),sig2.std()):continue
        corr=float(np.corrcoef(sig1,sig2)[0,1])
        if corr<.90:continue
        links={}
        used=set()
        for i,ids,_,mm,b,lane in records:
            if u not in ids or not mm:continue
            options=[k for k,vs,_,val,q,source in records if v in vs and mm==val and source==lane and
                     max(abs(m-n) for m,n in zip(b,q))<=35 and k not in used]
            if len(options)==1:links[i]=options[0];used.add(options[0])
        if len(links)>=3:pairs.append(dict(views=[u,v],similarity=round(corr,3),same_marks=links))
    return pairs

def paired_plan_facts(ev,pairs,marks,blocked):
    """Promote only mutually corroborated horizontal and vertical spans.
    Co-registration plus a feature label supports a footprint, not a top module."""
    records={x[0]:x for x in ev['readings']}
    facts=[]
    for pair in pairs:
        ids=pair['same_marks']
        spans={}
        for key,peer in ids.items():
            for m in (key,peer):
                if marks[m].get('axis') and 'start' in marks[m] and marks[m]['projection']=='plan_view':
                    g=marks[m]
                    if records[key][3] and records[key][3]>0:
                        scales=(g['end']-g['start'])/records[key][3]
                        spans[key]=(g,scales)
                        break
        if len(spans)<4:continue
        scale=np.median([s for g,s in spans.values()])
        by_axis={'x':{},'y':{}}
        for k,(g,s) in spans.items():
            if abs(s/scale-1)<.045:
                group=by_axis[g['axis']]
                candidate=(g['start'],g['end'],g['line'])
                if not any(records[j][3]==records[k][3] and max(abs(x-y) for x,y in zip(candidate,q))<=6 for j,q in group.items()):
                    group[k]=candidate
        if min(map(len,by_axis.values()))<2:continue
        x,y=by_axis['x'],by_axis['y']
        # Require both a nested end bay and explicit shelf callouts on the plan.
        total=max(x,key=lambda k:x[k][1]-x[k][0])
        a,b,_=x[total]
        if not all(a-8<=t<u<=b+8 for t,u,_ in x.values()):continue
        references=set()
        for fid,v,box,label in ev['labels']:
            if v in pair['views'] and re.search(OPEN_SHELF,label,re.I):
                references.add(fid)
        if not references:continue
        centres={k:((q[0]+q[2])*.0005*spans[total][0]['width']) for k,v,q,_ in ev['labels'] if k in references}
        shelf=[k for k,(l,r,_) in x.items() if k!=total and (abs(b-r)<=8) != (abs(l-a)<=8)
               and all(l<=pos<=r for pos in centres.values())]
        if len(shelf)!=1:continue
        shelf=shelf[0]
        left=abs(x[shelf][0]-a)<=8
        seam=x[shelf][1 if left else 0]
        depth=[k for k,(lo,hi,pos) in y.items() if (pos<=seam if left else pos>=seam)
               and abs((a if left else b)-pos)<(b-a)*.2]
        if len(depth)!=1:continue
        depth=depth[0]
        inner=[k for k,(lo,hi,pos) in y.items() if (seam<pos<=b if left else a<=pos<seam) and abs(lo-y[depth][0])<7 and hi<y[depth][1]]
        if len(inner)!=1:continue
        def source(k):return dict(mm=records[k][3],refs=[k,ids[k]])
        facts.append(dict(views=pair['views'],overall_plan_span=source(total),shelf_span=source(shelf),
                          shelf_depth=source(depth),other_bay_depth=source(inner[0]),shelf_labels=sorted(references)))
    return facts

def reconcile_claims(ev,result,roles,marks,actions,flags,blocked):
    """Review typed overlay. A hold removes an unsupported claim from effective data."""
    model={x['id']:x for x in result['measurements']}
    by_id={x['id']:x for x in result['elements']}
    # Source text in an enlarged detail describes its parent, not another fabricated unit.
    for el in result['elements']:
        if el['scope']=='make' and re.search('section detail inset|cross.section detail|detail inset',el['name'],re.I):
            blocked.append([el['id'],'detail only, not independent supply'])
    held=set(k for k,_ in blocked)
    rows={r[0]:r for r in ev['readings']}
    for k,row in rows.items():
        m=model[k]
        if k in actions:continue
        if m['status'] not in ('usable','duplicate'):continue
        vid=row[1][0]
        if any(h['rule']=='possible_shifted_level' and h.get('key')==k for h in flags):
            actions[k]=dict(action='hold',reason='possible_shifted_level')
        elif m['element'] in held:
            actions[k]=dict(action='hold',reason='unsupported_element')
        elif m['status']=='usable' and roles[vid]=='plan_view' and axis(m['role'])=='height':
            actions[k]=dict(action='hold',reason='unverified height on plan')
        elif m['status']=='usable' and m['element'] in by_id and by_id[m['element']]['scope'] in ('context','excluded'):
            actions[k]=dict(action='hold',reason='owner not included')
        elif m['status']=='usable' and any(k in text and re.search('unclear|implausible|unresolved|ambiguous',text,re.I) for text in result['uncertainties']):
            actions[k]=dict(action='hold',reason='unresolved in narrative')
    return [dict(mid=k,initial=m['status'],change=actions.get(k),owner=m['element']) for k,m in model.items()]

def check_annotations(ev,result,roles,actions,flags):
    # Check physical ownership against independent, aligned labels. Do not infer cabinet bounds.
    for view,role in roles.items():
        if role!='elevation':continue
        labels=[(fid,(a+c)/2,(b+d)/2,txt) for fid,v,(a,b,c,d),txt in ev['labels'] if v==view]
        doors=[l for l in labels if re.search(r'דלת\s+טאצ|touch.open door|дверь с нажатием',l[-1],re.I)]
        drawers=[l for l in labels if re.search(r'מגירות פנימיות|internal drawers|внутренние ящики',l[-1],re.I)]
        if len(doors)<2 or not drawers:continue
        xs=[q[1] for q in doors];ys=[q[2] for q in doors]
        if max(ys)-min(ys)>25 or max(xs)-min(xs)<80:continue
        below=[q for q in drawers if min(xs)<=q[1]<=max(xs) and q[2]>max(ys)]
        if not below:continue
        owners=[(e['id'],reg['box']) for e in result['elements'] for reg in e['regions']
                if e['scope']=='make' and reg['view']==view and re.search('cabinet|wardrobe',e['name'],re.I) and 'drawer' in e['name'].lower()]
        if len(owners)!=1:continue
        owner,(a,b,c,d)=owners[0]
        if c<min(xs) or a>max(xs):
            flags.append(dict(key=owner,kind='review',rule='cabinet_outside_front_labels',view=view,
                              references=[q[0] for q in doors+below],detail='Door row and internal drawers outside claimed cabinet. Recheck region.'))
    # Match a stated thickness to explicit mm callouts. Never correct a chain segment by rescaling it.
    rows={x[0]:x for x in ev['readings']}
    for m in result['measurements']:
        if m['status']!='usable' or not re.search(r'thick|толщин|עובי',m['role'],re.I):continue
        k=m['id'];_,views,raw,mm,box,_=rows[k]
        if not str(raw).isdigit() or not mm or int(raw)==mm:continue
        refs=[]
        for fid,v,b,txt in ev['labels']:
            if v not in views:continue
            if not re.search(r'(?<![\d.])'+str(int(raw))+r'\s*(?:מ["״”׳]מ|mm|мм)(?!\w)',txt,re.I):continue
            near=max(b[0]-box[2],box[0]-b[2],b[1]-box[3],box[1]-b[3])<=50
            same_material=any(w in m['basis'].lower() for w in re.findall(r'\w{4,}',txt.lower()))
            if fid in m['basis'] or (near and same_material):refs.append(fid)
        if refs:
            flags.append(dict(key=k,kind='review',rule='thickness_units',references=refs,detail='Separate mm note from scaled drawing number'))
            actions[k]=dict(action='hold',reason='thickness_units',note_mm=int(raw),references=refs)

LEVEL = r'\b(?:datum|sill level|floor level|level|elevation mark|from floor|[af]ffl?)\b|מפלס|отметк|от пола'
SPAN = r'width|depth|module|thickness|compartment|bay height|chain|suffix|ширин|глубин|толщин|רוחב|עומק'

def level_conflict(reading):
    """A triangular patch of ink alone cannot override a dimension or rejected text."""
    if reading['status'] in ('rejected','context'):return True
    role=reading['role']
    if re.search(LEVEL,role,re.I):return False
    return bool(re.search(SPAN,role,re.I) or re.search(r'\b(?:width|depth|chain|suffix)\b',reading['basis'],re.I))

def corroborate_levels(actions,marks,readings,proposals,roles):
    """A context datum can locate a drawing without making its host part of the order."""
    by_view=defaultdict(dict)
    for k,decision in actions.items():
        v=marks[k]['view']
        if roles[v]=='elevation' and decision['action']=='level':
            by_view[v][k]=decision['mm']
    for k,d in list(actions.items()):
        if d.get('action')!='hold' or not marks[k].get('level'):continue
        m=proposals[k];v=marks[k]['view'];mm=readings[k][3]
        if (m['status']!='context' or roles[v]!='elevation' or not mm or not re.search(LEVEL,m['role'],re.I)
                or re.search(SPAN,m['role'],re.I) or marks[k].get('axis')):continue
        # Require two distinct aligned levels on independent elevations in the same order.
        def ordered(a,b):
            return (readings[a][3]-readings[b][3])*(readings[a][4][1]-readings[b][4][1])<0
        witnesses=[(a,b,c) for a,n in by_view[v].items() if ordered(k,a)
                   for w,group in by_view.items() if w!=v
                   for b,height in group.items() if height==mm
                   for c,other in group.items() if other==n and ordered(b,c)]
        if witnesses:
            actions[k]=dict(action='level',mm=mm,basis='paired_reference_levels',
                            corroborated_by=sorted({x for row in witnesses for x in row}))

def inspect_inputs(pack,result):
    ev=pack['evidence']
    lab.validate(result,ev)
    roles={v['view']:projection(v['projection']) for v in result['views']}
    local=copy.deepcopy(pack)
    for view in local['evidence']['views']:view['projection_hint']=roles[view['view']]
    local['evidence']['sheet_text']=[re.sub(r'^p\d+ ','',s) for s in ev['sheet_text']]
    marks=inspect_package(local)
    features=inspect(local,marks)
    return local,roles,marks,features

def adjudicate(pack,result,*,inspected=None):
    ev=pack['evidence']
    local,roles,marks,features=inspected or inspect_inputs(pack,result)
    flags=compare(local,result,marks)['events']+check(features,result)
    occurrences={x[0]:x for x in ev['readings']}
    candidates=repeated(occurrences)
    by_id={m['id']:m for m in result['measurements']}
    pairs=repeated_projections(pack,roles)
    for pair in pairs:
        for a,b in pair['same_marks'].items():
            if marks[b].get('axis') and not marks[a].get('axis'):
                marks[a]['axis']=marks[b]['axis']
                marks[a]['confirmed_on']=b
            candidates[b]=a
    actions={}
    for mid,x in marks.items():
        m=by_id[mid]
        src=occurrences[mid]
        if x.get('level') and src[3] and str(src[2]).isdigit() and len(str(src[2]))>=2:
            if level_conflict(m):
                actions[mid]=dict(action='hold',reason='symbol disagrees with recorded dimension role')
                flags.append(dict(key=mid,rule='datum_conflict',kind='review',detail=m['role']))
            else:
                actions[mid]=dict(action='level',mm=src[3])
        if x.get('axis') and x['projection']=='plan_view' and m['status']=='usable':
            if axis(m['role'])=='height' or (x['axis']=='x' and axis(m['role'])=='depth'):
                actions[mid]=dict(action='plan_span',direction=x['axis'],mm=src[3],hold_owner=True)
        if mid in candidates:
            primary=candidates[mid]
            visited={mid}
            while primary in candidates and primary not in visited:
                visited.add(primary)
                primary=candidates[primary]
            if primary not in visited and occurrences[primary][3]==src[3]:
                actions[mid]=dict(action='duplicate',source=primary)
        if x.get('circle') and m['status']=='usable' and mid not in actions:
            actions[mid]=dict(action='hold_symbol')
    corroborate_levels(actions,marks,occurrences,by_id,roles)
    for k,change in actions.items():
        if change['action']=='duplicate':continue
        if change['action']!='level' or roles[marks[k]['view']]!='elevation':continue
        # Some OCR passes shift the same level annotation horizontally.
        # Hold conflicting reads at the same y until the span is verified.
        for j,z in marks.items():
            if z['view']!=marks[k]['view'] or j==k or occurrences[j][3]!=occurrences[k][3]:continue
            if abs(occurrences[j][4][1]-occurrences[k][4][1])<28 and by_id[j]['status']=='usable' and axis(by_id[j]['role'])=='width':
                flags.append(dict(key=j,rule='possible_shifted_level',kind='review',detail='Printed level at same height and value: '+k))
    blocked=[]
    for el in result['elements']:
        if el['scope']!='make':continue
        if el.get('typed'):continue  # The caption does not determine physical identity.
        name=(el['name']+' '+el['kind']).lower()
        views={z['view'] for z in el['regions']}
        if re.search('overhead|fascia|upper unit',name) and views and all(roles[v]=='plan_view' for v in views):
            blocked.append([el['id'],'vertical placement unconfirmed on horizontal view'])
        seen=[(fid,t)for fid,v,b,t in ev['labels'] if v in views]
        if any(re.search(rx,name,re.I) and not any(re.search(rx,t,re.I) for _,t in seen)
               and not any(re.search(rx,t,re.I) for t in ev['sheet_text']) for rx in (GLASS,MIRROR)):
            blocked.append([el['id'],'material not confirmed by labels or schedule'])
        if 'sliding' in name and not any(re.search(r'מסיל|הזזה|sliding|track',t,re.I) for _,t in seen):
            blocked.append([el['id'],'door motion unsupported'])
        elif 'sliding' in name and any('טאצ' in t for _,t in seen) and any('ידית חרוט' in t for _,t in seen):
            blocked.append([el['id'],'check opening type against conflicting readings and handle marks'])
    check_annotations(ev,result,roles,actions,flags)
    spans=paired_plan_facts(ev,pairs,marks,blocked)
    decisions=reconcile_claims(ev,result,roles,marks,actions,flags,blocked)
    return dict(confirmed_plan=spans,decisions=decisions,item=ev['item'],source=lab.snapshot_digest(pack),answer=lab.snapshot_digest(result),
                roles=roles,repeated=pairs,actions=actions,checks=flags,held=blocked,ready_for_blocks=False)
