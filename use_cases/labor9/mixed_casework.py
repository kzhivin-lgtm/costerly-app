"""Register mixed joinery by independent footprints, local content and direction.
Treat host equipment as evidence of an opening, never an order for an appliance.
"""
import re
from statistics import median
from .casework_resolution import centre,only
from .assembly_registration import across,agree,arrows,bounds,extent,mark_for
from .assembly_scope import test,WORK,promote,PULL
from .dimension_lines import chains
from .lab import require

def inside(q,p,pad=0):
    return all(a-pad<=x<=b+pad for a,x,b in zip(q[:2],p,q[2:]))

def labels(g,pattern,q=None):
    return sorted(k for k,(b,t) in g['labels'].items() if test(pattern,t) and
                  (q is None or inside(q,centre(b))))

def local_scale(s):return (s['hi']-s['lo'])/s['mm']

def footprints(ass,p,f,spans):
    # Start from a two-axis rectangle, then extend only to a measured total.
    letters={t.strip() for k,v,b,t in ass['plan_labels'] if v==p and re.fullmatch(r'[A-Za-zא-תА-Яа-я]',t.strip())}
    for q in sorted(set(f['quads'])):
        pair=[only(k for k,s in spans.items() if s['axis']==a and across(s,q,i,.4))
              for i,a in enumerate('xy')]
        if not all(pair) or abs(local_scale(spans[pair[0]])/local_scale(spans[pair[1]])-1)>.05:continue
        for axis in (0,1):
            a=only(arrows(f,q,axis))
            if not a:continue
            width,depth=pair[axis],pair[1-axis]
            if abs(a['tip'][1-axis]-centre(q)[1-axis])>1.6*(q[3-axis]-q[1-axis]):continue
            mark=mark_for(a,f,ass['plan_labels'],p,{k:k for k in letters})
            if not mark:continue
            keys=[width];box=list(q)
            totals=[]
            for line in chains(spans):
                if width not in line or len(line)<2:continue
                for k,s in spans.items():
                    if s['axis']!=spans[width]['axis'] or k in line:continue
                    if (abs(s['lo']-spans[line[0]]['lo'])<.3 and abs(s['hi']-spans[line[-1]]['hi'])<.3
                        and s['mm']==sum(spans[x]['mm'] for x in line)
                        and all(abs(local_scale(spans[x])/local_scale(s)-1)<.05 for x in line)):
                        totals.append((line,k))
            if len(totals)>1:continue
            total=None
            if totals:
                keys,total=totals[0]
                box[axis],box[axis+2]=spans[total]['lo'],spans[total]['hi']
            symbols=[list(c) for c in f['circles'] if inside(q,centre(c)) and
                     .45<(c[2]-c[0])/(q[axis+2]-q[axis])<1]
            yield dict(box=box,axis=axis,refs=keys,anchor=width,depth=depth,plan=p,total=total,
                       arrow=a,mark=mark,symbols=symbols,work=labels(f,WORK,q))

def regions(item,v,g):
    return [extent(g,t['box']) for t in item if t['view']==v]

def hosts(ass,g,v,spans):
    # Concentric outlines at one position represent one machine.
    found=[]
    for eid,regs in ass['equipment'].items():
        region=only(regions(regs,v,g))
        if not region:continue
        rings=[q for q in g['circles'] if inside(region,centre(q)) and
               q[2]-q[0]>.35*(region[2]-region[0])]
        if len(rings)<2 or len({tuple(round(x,1) for x in centre(q)) for q in rings})!=1:continue
        q=max(rings,key=lambda q:q[2]-q[0])
        k=only(k for k,s in spans.items() if s['axis']=='y' and s['lo']<=q[1] and s['hi']>=q[3]
               and .3<(q[3]-q[1])/(s['hi']-s['lo'])<.95)
        if k:found.append(dict(host=eid,ring=list(q),height=k))
    return sorted(found,key=lambda x:x['ring'][1])

def outer_boxes(boxes):
    boxes=sorted(set(boxes))
    return [q for q in boxes if not any(q!=b and inside(b,q[:2]) and inside(b,q[2:]) for b in boxes)]

def face(ass,d,g,v,spans,all_spans):
    if not agree(ass,d['mark'],v):return
    sizes=[local_scale(s) for s in spans.values() if s['axis']=='y' and s['hi']-s['lo']>15]
    if not sizes:return
    scale=median(sizes)
    width=all_spans[d['anchor']]['mm']*scale
    def fits(q):return abs((q[2]-q[0])/width-1)<.035
    machines=hosts(ass,g,v,spans)
    if d['symbols']:
        if (not machines or len({m['height'] for m in machines})!=len(machines)
            or max(centre(m['ring'])[0] for m in machines)-min(centre(m['ring'])[0] for m in machines)>.06*width):return
        # Require a matching case front above the equipment, with shelf or door notes.
        top=only(outer_boxes(q for q in g['quads'] if fits(q) and q[3]<machines[0]['ring'][1]
                 and abs(centre(q)[0]-centre(machines[0]['ring'])[0])<.08*width
                 and labels(g,r'דלת|door|двер',q)))
        if not top:return
        key=only(k for k,s in spans.items() if s['axis']=='y' and
                 abs(s['lo']-top[1])<.5 and abs(s['hi']-top[3])<.04*(top[3]-top[1]))
        if not key:return
        return dict(kind='equipment_bay',machines=machines,top=list(top),upper_ref=key,
                    face=[*top[:3],spans[machines[-1]['height']]['hi']])
    if not d['work'] or not labels(g,WORK):return
    work_y=median(centre(g['labels'][k][0])[1] for k in labels(g,WORK))
    drawers=[q for q in g['quads'] if q[1]>work_y and labels(g,r'מגיר|drawer|ящик',q)]
    if not drawers:return
    envelope=bounds(drawers)
    if abs((envelope[2]-envelope[0])/scale/sum(all_spans[k]['mm'] for k in d['refs'])-1)>.06:return
    # Compare the labelled upper bay to the plan after reversing the viewing axis.
    axis=d['axis']
    flip=d['arrow']['sign']==(-1 if axis==1 else 1)
    frac=(all_spans[d['anchor']]['lo']+all_spans[d['anchor']]['hi']-2*d['box'][axis])/(2*(d['box'][axis+2]-d['box'][axis]))
    expected=envelope[0]+(1-frac if flip else frac)*(envelope[2]-envelope[0])
    top=only(outer_boxes(q for q in g['quads'] if fits(q) and q[3]<envelope[1] and
             abs(centre(q)[0]-expected)<.06*width and labels(g,r'ארון|cabinet|шкаф',q)))
    if not top:return
    return dict(kind='storage',face=bounds([envelope,top]),top=list(top),drawers=envelope,
                positions=list(reversed(d['refs'])) if flip else d['refs'])

def register(z,views,accept):
    ass=z['assembly'];e=z['effective'];spans=z['vector_evidence']['spans']
    elevations=[v for v in views if z['roles'][v]=='elevation']
    def subset(v):return {k:s for k,s in spans.items() if s['view']==v}
    options=[]
    for p,f in views.items():
        if z['roles'][p]!='plan_view':continue
        for d in footprints(ass,p,f,subset(p)):
            for v in elevations:
                hit=face(ass,d,views[v],v,subset(v),spans)
                if hit:options.append(dict(**d,**hit,elevation=v,registered=True))
    z['registration']={}
    for d in options:
        p=d['plan'];v=d['elevation'];g=views[v]
        if any(x is not d and (x['elevation']==v or x['arrow']==d['arrow'] or
               set(x['refs'])&set(d['refs'])) for x in options):continue
        def candidates(role,view=v):
            for k,x in ass['proposals'].items():
                if x['family']!=role or x['held'] or x['original']!='make':continue
                for box in regions(x['regions'],view,views[view]):
                    yield k,box
        eid=only(k for k,q in candidates(d['kind']) if inside(q,centre(d['face'])))
        if eid:
            parent=promote(z,eid,'registered children and plan footprint')
        else:
            # An absent parent and an ambiguous or withheld parent are different.
            if any(x['family']==d['kind'] for x in ass['proposals'].values()):continue
            evidence=({'drawers':r'מגיר|drawer|ящик','worktop':WORK} if d['kind']=='storage'
                      else {'fronts':r'דלת|door|двер','pullout':PULL})
            if not all(any(labels(g,pattern,q) for _,q in candidates(role))
                       for role,pattern in evidence.items()):continue
            parent=d['kind']
            if parent in e['elements']:continue
            eid='derived.'+v
            if eid in z['claims']:continue
            d['derived_parent']=True
            e['elements'][parent]=eid
        if parent in ass['runs']:continue
        ass['runs'][parent]=d
        z['registration'].setdefault(p,[]).append(v)
        for k in d['refs']:accept(k,parent+'.bay.'+k,'width')
        accept(d['depth'],parent,'depth')
        e.setdefault('derived',{})[parent+'.run_span']=dict(mm=sum(spans[k]['mm'] for k in d['refs']),
                    refs=d['refs'],method='adjacent_plan_spans')
        if d['total']:accept(d['total'],parent,'width')
        elif d['symbols']:
            # Adjacent end margin, separate from the actual opening.
            axis=d['axis'];box=d['box'];end=spans[d['anchor']]
            margin=only(k for k,s in subset(p).items() if s['axis']==end['axis'] and
                s['line']==end['line'] and abs(s['lo']-end['hi'])<.3 and
                abs(local_scale(s)/local_scale(end)-1)<.05 and
                any(abs(edge[axis]-s['hi'])<.3 and abs(edge[axis+2]-s['hi'])<.3 and
                    across(spans[d['depth']],edge,1-axis,.4) for edge in views[p]['edges']))
            if margin:accept(margin,parent,'adjacent_interval')
        d['children']={}
        def child(k,refs):
            if not refs or k in e['elements'].values():return
            role=promote(z,k,'registered child')
            d['children'][role]=refs;e['parents'][role]=parent
            return role
        def local(role,pattern):
            for k,q in candidates(role):
                refs=labels(g,pattern,q)
                if refs:yield k,refs
        vertical={k:s for k,s in subset(v).items() if s['axis']=='y'}
        d['datums']=[k for k in g['readings'] if z['measurements'][k].get('role')=='datum']
        if d['kind']=='storage':
            for k,refs in local('drawers',r'מגיר|drawer|ящик'):
                role=child(k,refs)
                if role:
                    boxes=[q for q in g['quads'] if inside(d['drawers'],q[:2]) and inside(d['drawers'],q[2:]) and any(inside(q,centre(g['labels'][ref][0])) for ref in refs)]
                    outer=outer_boxes(boxes)
                    e['features'][role]=dict(front_regions=[list(x) for x in sorted(outer)])
                    for name,pattern in [('internal_drawer',r'מגירה פנימית|internal drawer|внутренн\w* ящик'),
                                         ('laundry',r'כביסה|laundry|бель')]:
                        signs=sorted({ref for q in outer for ref in labels(g,pattern,q)})
                        if signs:e['features'][role][name]=dict(refs=signs,status='observed')
            for k,refs in local('worktop',WORK):child(k,refs+d['work'])
            for k,refs in local('shelves',r'ארון|cabinet|шкаф'):child(k,refs)
            storage_details(z,d,parent,g,views[p],vertical,candidates,child,accept)
        else:
            equipment_details(z,d,parent,g,vertical,local,child,accept)
            # Retain the rejected fixture claim as review evidence, never as supply.
            d['plan_context']=[k for k,x in z['claims'].items() if x['views']==[p] and
                x['scope'] in ('excluded','review') and k not in ass['proposals'] and
                test(r'basin|sink|כיור|раковин',x['label']) and
                any(inside(extent(views[p],q['box']),centre(d['box'])) for q in ass['context'].get(k,[]))]
            for k in d['plan_context']:
                z['claims'][k]['interpretation']='equipment footprint, fixture unconfirmed'
    for v in elevations:
        if not any(v in rows for rows in z['registration'].values()):
            e['unresolved'].append(dict(kind='unlinked_elevation',view=v))
    return z

def storage_details(z,d,parent,g,f,vertical,candidates,child,accept):
    e=z['effective'];ledger=z['measurements'];spans=z['vector_evidence']['spans']
    for family,pattern in [('upper',r'ארון עליון|upper cabinet|верхн\w* шкаф'),
                           ('open_cells',r'מגבות|towels?|полотен')]:
        for k,q in candidates(family,d['plan']):
            refs=[r for r in labels(f,pattern,d['box']) if inside(q,centre(f['labels'][r][0]),5)]
            if not refs:continue
            role=child(k,refs)
            if role and family=='upper':
                readings=[j for j,(box,t,n) in g['readings'].items() if n and inside(d['top'],centre(box))
                          and test(r'בעומק|depth|глубин',t) and t in [v for _,v in g['labels'].values()]]
                if len(readings)==1:
                    j,=readings
                    if ledger[j]['status']=='unresolved':
                        n=g['readings'][j][2]
                        z['specifications'][role+'.depth']=dict(mm=n,refs=[j])
                        ledger[j]=dict(status='confirmed',owner=role,role='depth',mm=n,basis='local depth annotation')
    k=only(k for k,s in vertical.items() if across(s,d['drawers'],1,.35))
    if k:accept(k,parent,'lower_front_height')
    cap=only(q for q in g['quads'] if abs(q[0]-d['top'][0])<.04*(q[2]-q[0])
             and abs(q[2]-d['top'][2])<.04*(q[2]-q[0]) and d['top'][3]<q[1]<q[3]<d['drawers'][1])
    if cap:
        for j,s in vertical.items():
            if across(s,cap,1,.35) and 'worktop' in d['children']:accept(j,'worktop','height')
            elif abs(s['lo']-d['top'][3])<.35 and abs(s['hi']-cap[1])<.35:accept(j,parent,'open_height')
            elif abs(s['lo']-cap[3])<.35 and abs(s['hi']-d['drawers'][1])<.35:accept(j,parent,'upper_gap')
    for j,s in vertical.items():
        if abs(s['lo']-d['drawers'][3])<.35 and ledger[j]['status']=='unresolved':
            accept(j,parent,'bottom_interval')
    # The overall plan width is an independent check, not another bay.
    if d['total']:require(spans[d['total']]['mm']==e['derived'][parent+'.run_span']['mm'],'plan total')

def equipment_details(z,d,parent,g,vertical,local,child,accept):
    e=z['effective'];ledger=z['measurements']
    accept(d['upper_ref'],parent,'upper_interval')
    for k,refs in local('fronts',r'דלת|פתיחה טאצ|door|двер'):child(k,refs)
    for m in d['machines']:
        m['zone']=parent+'.opening.'+m['host']
        accept(m['height'],m['zone'],'height')
    for a,b in zip(d['machines'],d['machines'][1:]):
        lo=vertical[a['height']]['hi'];hi=vertical[b['height']]['lo']
        for k,refs in local('pullout',PULL):
            q=only(outer_boxes(q for q in g['quads'] if lo<=q[1]<q[3]<=hi and
                   q[1]<(lo+hi)/2<q[3] and
                   abs(centre(q)[0]-centre(d['top'])[0])<.05*(q[2]-q[0])))
            if not q:continue
            role=child(k,refs)
            if not role:continue
            d['separator']=dict(role=role,box=list(q))
            e['features'][role]=dict(between=[a['host'],b['host']],refs=refs)
            for j,x in ledger.items():
                if x['status']!='split' or x['view']!=d['elevation']:continue
                parts=x['parts']
                if (parts[0]['lo']==lo and parts[-1]['hi']==hi and
                    all(t['line']==vertical[a['height']]['line'] for t in parts)):
                    x.update(owner=parent,role='between_openings')
                    d['separator'].update(ref=j,intervals_mm=[t['mm'] for t in parts])
    for k,pattern in [('no_bottom',r'ללא תחתית|no bottom|без дна'),('touch_open',r'פתיחה טאצ|touch.open|нажати')]:
        refs=labels(g,pattern,d['face'])
        if refs:e['features'].setdefault(parent,{})[k]=dict(refs=refs,status='observed')
    # Do not turn a level into a panel dimension. A witness can terminate
    # on the opposite side of a board from the datum arrow.
    def level(y,sign):
        point=only(t for t,axis,direction in g['arrow_heads'] if axis==1 and direction==sign and abs(t[1]-y)<1)
        if not point:return
        return only(k for k in d['datums'] if abs(centre(g['readings'][k][0])[0]-point[0])<4
                    and 0<(point[1]-centre(g['readings'][k][0])[1])*sign<15)
    top=level(d['top'][1],-1);lower=level(d['top'][3],1)
    if top and lower and ledger[top]['mm']>ledger[lower]['mm']:
        d['levels']=[lower,top]
        diff=ledger[top]['mm']-ledger[lower]['mm']
        if diff!=vertical[d['upper_ref']]['mm']:
            e['unresolved'].append(dict(kind='level_vs_interval',refs=[lower,top,d['upper_ref']],
                level_difference_mm=diff,interval_mm=vertical[d['upper_ref']]['mm'],
                reason='verify endpoints before treating as one dimension'))
        # Test the entire tick sequence independently of the intermediate level.
        segments=[dict(vertical[k],ref=k) for k in [d['upper_ref']]+[m['height'] for m in d['machines']]]
        for k,x in ledger.items():
            if x.get('owner')==parent and x.get('role')=='between_openings':
                segments.extend(dict(t,ref=k) for t in x['parts'])
        segments.sort(key=lambda t:t['lo'])
        if (len(segments)>1 and all(a['hi']==b['lo'] and a['line']==b['line']
                for a,b in zip(segments,segments[1:]))):
            from .stacked_casework import summarize
            chain=d['vertical_chain']=summarize(segments,top,ledger[top]['mm'])
            chain['reference']='check lower endpoint against floor datum'
            if chain['status']=='conflict':
                e['unresolved'].append(dict(kind='vertical_balance',mm=chain['remaining_mm'],
                    refs=chain['refs'],status='conflict',reason=chain['reference']))

def link(g):
    z=g.z;e=z['effective']
    for owner,d in z['assembly']['runs'].items():
        g.node(owner,datum_refs=d['datums'])
        if 'vertical_chain' in d:g.node(owner,vertical_chain=d['vertical_chain'])
        for role,refs in d['children'].items():g.link(role,'part_of',owner,refs)
        for item in d.get('machines',[]):
            g.node(item['zone'],kind='equipment_opening')
            g.node(item['host'],kind='equipment',scope='host')
            g.link(item['host'],'occupies',item['zone'],[item['height']])
            g.link(item['zone'],'within_span',owner,[item['height']])
        if d.get('levels'):
            low,high=d['levels']
            g.band(z['measurements'][low]['mm'],z['measurements'][high]['mm'],d['levels'],owner=owner)
    for issue in e['unresolved']:
        if issue['kind'] in ('level_vs_interval','vertical_balance'):g.review.append(issue)

def check(z):
    e=z['effective'];ass=z['assembly'];spans=z['vector_evidence']['spans']
    require(not set(ass['equipment'])&set(e['elements'].values()),'appliance included as joinery')
    for owner,d in ass['runs'].items():
        a=d['arrow'];q=d['box'];i=a['axis']
        require(i!=d['axis'] and (centre(q)[i]-a['tip'][i])*a['sign']>0 and
                q[1-i]<a['tip'][1-i]<q[3-i],'wrong viewing direction')
        if d.get('derived_parent'):
            require(len(d['children'])>=2 and e['elements'][owner] not in z['claims'],'unsupported parent')
        if 'vertical_chain' in d:
            from .stacked_casework import summarize
            chain=d['vertical_chain'];top=d['levels'][1]
            proof=summarize(chain['parts'],top,z['measurements'][top]['mm'])
            require(all(chain[k]==v for k,v in proof.items()) and
                    all(a['hi']==b['lo'] for a,b in zip(chain['parts'],chain['parts'][1:])),
                    'wrong vertical sum')
        for role in d['children']:
            require(e['parents'][role]==owner and role in e['elements'],'unbound child')
        for item in d.get('machines',[]):
            s=spans[item['height']]
            require(item['host'] in ass['equipment'] and z['source_scope'][item['host']]=='host'
                    and s['view']==d['elevation'] and s['lo']<=item['ring'][1]<item['ring'][3]<=s['hi']
                    and e['dimensions'][item['zone']+'.height']['refs']==[item['height']],'equipment outside opening')
    for k,q in z['measurements'].items():
        if q['status']!='split':continue
        parts=q['parts']
        require(k not in spans and len(parts)>1 and all(t['hi']>t['lo'] and t['mm']>0 for t in parts)
                and all(a['hi']==b['lo'] and a['line']==b['line'] for a,b in zip(parts,parts[1:])),
                'merged token used as one dimension')
