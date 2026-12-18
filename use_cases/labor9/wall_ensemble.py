"""Multi-face wall treatments. Register each viewing direction separately.
An annotation may establish scope even when no plan link can be made.
"""
import re
from .concepts import CLADDING,MIRROR_CLADDING
from .casework_zones import TOUCH
from .role_evidence import named_family
from collections import defaultdict
from itertools import pairwise
from statistics import median
from .casework_resolution import centre,only
from .assembly_registration import extent,mark_for,across
from .dimension_lines import chains
from .wall_zones import inside
from .lab import require

TERMS={
    'recessed_mirror':r'(recessed|flush).*mirror|מראה שקועה|утоплен\w* зеркал',
    'corner_trim':r'corner (?:aluminium|mirror)|בפינה.*אלומיניום|углов\w* зеркал',
    'screen_niche':r'נישה למסך|(?:screen|tv).{0,10}niche|ниш\w* (под )?(экран|тв)',
    'cladding':CLADDING,
    'worktop':r'countertop|worktop|משטח|столешниц',
    'shelves':r'shel(?:f|ves)|מדף צד|полк',
    'drawers':r'drawer|מגירה|ящик',
    'lighting':r'luminaire|גוף תאורה|light fixture|светильник',
    'mirror':r'mirror|חיפוי מראה|зеркал'}
UPPER=r'ארון עליון|upper (cabinet|cupboard)|верхн\w* шкаф'
BRONZE=r'ברונז|bronze|бронз'
def match(pattern,t):return bool(re.search(pattern,t,re.I))
def family(t):
    if match(r'^(מגירה|drawer|ящик)',t):return 'drawers'
    # "Mirror cladding panel" also matches the generic "cladding panel".
    # A more specific edge or recess still takes precedence.
    if match(MIRROR_CLADDING,t):
        return next((k for k in ('corner_trim','recessed_mirror') if match(TERMS[k],t)),'mirror')
    return next((k for k,pat in TERMS.items() if match(pat,t)),None)

def propose(ev,raw,rev):
    roles=rev['roles']
    if list(roles.values()).count('elevation')<2:return
    items={}
    for el in raw['elements']:
        if el['scope']!='make' or el['id'] in dict(rev['held']):continue
        detail=family(el['kind'])
        kind=detail if detail in ('corner_trim','recessed_mirror') else (
            named_family(el,family) or detail or family(el['name']))
        if kind:items[el['id']]=dict(kind=kind,regions=el['regions'])
    kinds={q['kind'] for q in items.values()}
    if 'cladding' not in kinds:return
    if not (any(match(CLADDING,t) for t in ev['sheet_text']) or
            len({v for _,v,_,t in ev['labels'] if match(CLADDING,t)})>=2):return
    return dict(items=items,letters=[q for q in ev['labels'] if re.fullmatch('[A-Za-zא-תА-Яа-я]',q[-1])])

def directions(g,v,letters):
    marks={t:t for _,view,b,t in letters if view==v}
    direct=[];missing=[]
    for tip,i,sign in g['arrow_heads']:
        arrow=dict(tip=list(tip),axis=i,sign=sign)
        mark=mark_for(arrow,g,letters,v,marks)
        if mark:direct.append(dict(**arrow,**mark))
        else:missing.append(arrow)
    # OCR inventories may be horizontally displaced. A second occurrence
    # of a known mark must establish the translation before using it.
    positions={k:(centre(extent(g,b)),t) for k,view,b,t in letters if view==v}
    for a in missing:
        hits=set()
        for x in direct:
            for ref in x['refs']:
                if ref not in positions:continue
                first,letter=positions[ref]
                for xy,t in positions.values():
                    if t!=letter or xy==first:continue
                    for k,(point,name) in positions.items():
                        if name in {u['letter'] for u in direct}:continue
                        delta=[pt-p+f-tip for pt,p,f,tip in zip(point,xy,first,a['tip'])]
                        i=a['axis']
                        if abs(delta[1-i])<5 and 0<-delta[i]*a['sign']<14:hits.add((k,name))
        if len(hits)==1:
            k,name=hits.pop()
            direct.append(dict(**a,letter=name,refs=[k],basis='translated mark'))
    return direct

def orient(z,views):
    data=z['wall_set'];data['arrows']={}
    for v,g in views.items():
        arrows=directions(g,v,data['letters'])
        if not arrows:continue
        if z['roles'][v]!='plan_view':
            # A short plan fragment must have a transverse dimension chain,
            # a lettered arrow, and no independent elevation datum.
            if any(z['measurements'][k].get('role')=='datum' for k in g['readings']):continue
            if not any(sum(abs(t[a['axis']]-y)<.2 for t in g['ticks'])>=3
                       and (y-a['tip'][a['axis']])*a['sign']>0
                       for a in arrows for y in (q[a['axis']] for q in g['ticks'])):continue
            z['roles'][v]='plan_view'
        data['arrows'][v]=arrows

def local_scope(z,views):
    data=z['wall_set'];e=z['effective']
    e.update(category='wall_cladding_with_casework',features={})
    data['observations']={}
    items=data['items']
    for eid,item in items.items():
        role=item['kind']
        claim=z['claims'][eid]
        if role not in ('cladding','door'):claim.pop('surface',None)
        anchors=defaultdict(list)
        for region in item['regions']:
            v=region['view'];g=views[v];q=extent(g,region['box'])
            for k,(box,t) in g['labels'].items():
                if family(t)!=role:continue
                local=inside(q,centre(box))
                if role=='lighting' and not local and k in claim['references']:
                    local=any(inside(q,centre(r)) and r[3]-r[1]>6*(r[2]-r[0])>0
                              and r[1]<centre(box)[1]<r[3] for r in g['quads'])
                if not local:continue
                if role=='mirror' and not (match(BRONZE,t) or any(match(BRONZE,u)
                        and abs(centre(b)[0]-centre(box)[0])<18 and abs(centre(b)[1]-centre(box)[1])<14
                        for b,u in g['labels'].values())):continue
                anchors[v].append(k)
        for key in list(e['elements']):
            if e['elements'][key]==eid:del e['elements'][key]
        if not anchors:
            claim['scope']=z['source_scope'][eid]='review'
            continue
        key=role if sum(x['kind']==role for x in items.values())==1 else role+'.'+eid
        refs={v:sorted(set(r)) for v,r in anchors.items()}
        claim.update(scope='make',role=key,local_refs=refs)
        z['source_scope'][eid]='make';e['elements'][key]=eid
        data['observations'][key]=refs
        if role=='worktop':
            glass=[k for v,keys in refs.items() for k in keys if match(r'זכוכית|glass|стекл',views[v]['labels'][k][1])]
            if glass:
                e['features'][key]=dict(glass_refs=glass)
                e['unresolved']=[x for x in e['unresolved'] if not (x.get('element')==eid and
                    x['kind']=='glass' and set(glass).intersection(x['refs']))]
        if role=='corner_trim':
            e['features'][key]=dict(type='edge_detail',separate_panel=False)
        if role=='lighting':
            e['features'][key]=dict(supply='verify fixture supply',sheet_channels=any(
                match(r'תעלות לד|led channels|профил\w* свет',t) for t in e['source_facts']['sheet']))
    data.pop('items')
    data.pop('letters')

def marks_in_face(g,keys,spans,*,unique=False):
    """Test an ordered sequence against actual front edges, independent of item names."""
    scale=median((spans[k]['hi']-spans[k]['lo'])/spans[k]['mm'] for k in keys)
    if any(abs((spans[k]['hi']-spans[k]['lo'])/spans[k]['mm']/scale-1)>.07 for k in keys):return
    widths=[spans[k]['mm']*scale for k in keys]
    # Use a common baseline. Nested door outlines may add edges.
    rows=defaultdict(set)
    for x,y,r,b in g['quads']:
        if b-y<.1*sum(widths):continue
        for h in (y,b):rows[round(h,1)].update((x,r))
    found=None
    for edges in rows.values():
        for start in sorted(edges):
            x=start;hits=[x]
            for w in widths:
                end=min(edges,key=lambda a:abs(a-x-w))
                if abs(end-x-w)>max(1.6,.045*w):break
                x=end;hits.append(x)
            else:
                if not unique:return hits
                if found is not None and any(abs(a-b)>1.6 for a,b in zip(found,hits)):
                    return None
                found=hits
    return found

def pairings(z,views,*,unique_edges=False):
    data=z['wall_set'];sp=z['vector_evidence']['spans']
    normal={'recessed_mirror':'corner_trim','screen_niche':'screen_niche','worktop':'worktop'}
    for p,arrows in data['arrows'].items():
        g=views[p]
        groups=list(chains({k:t for k,t in sp.items() if t['view']==p}))
        # Respect a change of wall at a corner. A transverse depth
        # may precede the actual wall span on the very same line.
        groups.extend([[k] for row in list(groups) if len(row)>1 for k in row])
        for arrow in arrows:
            axis=arrow['axis'];w=1-axis;tip=arrow['tip']
            for keys in groups:
                first=sp[keys[0]];last=sp[keys[-1]]
                if first['axis']!='xy'[w] or (first['line']-tip[axis])*arrow['sign']<=0:continue
                if not first['lo']<tip[w]<last['hi']:continue
                def local(box):
                    pt=centre(box)
                    return first['lo']<=pt[w]<=last['hi'] and (pt[axis]-tip[axis])*arrow['sign']>0
                for role,feature in normal.items():
                    refs=[k for k,(b,t) in g['labels'].items() if local(b) and
                          (family(t)==role or (role=='worktop' and match(UPPER,t)))]
                    if not refs:continue
                    for v,f in views.items():
                        if z['roles'][v]!='elevation' or v not in data['observations'].get(feature,{}):continue
                        if role=='worktop' and not any(match(TOUCH,t) for b,t in f['labels'].values()):continue
                        if role=='screen_niche':
                            # The niche is on a wall run, not the entire run.
                            if len(keys)!=1:continue
                        elif len(keys)<2:continue
                        edges=marks_in_face(f,keys,sp,unique=unique_edges)
                        if not edges:continue
                        if role=='screen_niche' and not any(edges[0]<centre(f['labels'][r][0])[0]<edges[-1]
                              for r in data['observations'][feature][v]):continue
                        yield dict(plan=p,elevation=v,mark=arrow,role=role,refs=keys,edges=edges,notes=refs)

def infer_upper(z,link,views):
    """An overhead note alone cannot establish a separate cabinet."""
    p=link['plan'];v=link['elevation'];f=views[v];sp=z['vector_evidence']['spans']
    e=z['effective'];data=z['wall_set']
    notes=[k for k in link['notes'] if match(UPPER,views[p]['labels'][k][1])]
    if not notes:return
    touches=[(k,centre(b)) for k,(b,t) in f['labels'].items() if match(TOUCH,t)]
    choices=[]
    for i,(l,r) in enumerate(pairwise(link['edges'])):
        q=only(b for b in f['quads'] if abs(l-b[0])<1 and abs(r-b[2])<1
               and any(inside(b,pt) for k,pt in touches))
        if not q:continue
        refs=[k for k,pt in touches if inside(q,pt)]
        # Duplicate OCR passes do not constitute additional fronts.
        points=sorted({round(pt[0],1) for k,pt in touches if inside(q,pt)})
        if len(points)<2:continue
        breaks=sorted({x for b in f['quads'] for x in (b[0],b[2]) if
            abs(b[1]-q[1])<.35 and abs(b[3]-q[3])<.35 and points[0]<x<points[-1]})
        if len(breaks)!=1:continue
        # Require a complete touch label on each side of the physical seam.
        if not (any(f['labels'][k][0][2]<breaks[0] for k in refs) and
                any(f['labels'][k][0][0]>breaks[0] for k in refs)):continue
        choices.append(dict(plan=p,view=v,box=list(q),refs=notes+refs,division=breaks[0],
                            width_ref=link['refs'][i],fronts=2,operation='touch'))
    upper=only(choices)
    if upper and 'upper' not in e['elements']:
        data['upper']=upper
        e['elements']['upper']='derived.upper.'+v
        e['features']['upper']=dict(fronts=2,operation='touch',refs=upper['refs'])
        e.setdefault('derived',{})['upper.width']=dict(mm=sp[upper['width_ref']]['mm'],
                refs=[upper['width_ref']],method='registered_interval')

def detail(z,link,views,accept):
    data=z['wall_set'];e=z['effective'];sp=z['vector_evidence']['spans']
    p=link['plan'];v=link['elevation'];g=views[v]
    keys=link['refs'];zone=link['zone']
    if link['role']=='worktop':
        infer_upper(z,link,views)
        # A second chain across the back and a front chain need not
        # share endpoints. Never sum the two or spread their difference.
        first=sp[keys[0]];last=sp[keys[-1]]
        alt=only(ids for ids in chains(sp) if ids!=keys and len(ids)>1 and
                 sp[ids[0]]['view']==p and sp[ids[0]]['axis']==first['axis'] and
                 abs(sp[ids[0]]['lo']-first['lo'])<.03*(last['hi']-first['lo']) and
                 abs(sp[ids[-1]]['hi']-last['hi'])<.03*(last['hi']-first['lo']))
        if alt:
            for k in alt:accept(k,zone+'.back.'+k,'width')
            n=sum(sp[k]['mm'] for k in alt)
            link['back']=dict(refs=alt,mm=n)
            if n!=link['mm']:
                e['unresolved'].append(dict(kind='different_boundary_chains',refs=keys+alt,
                        front_mm=link['mm'],back_mm=n,reason='compare reference edges, do not combine'))
        depths=[k for k,s in sp.items() if s['view']==p and s['axis']!=first['axis'] and
                first['lo']<s['line']<last['hi'] and s['hi']<first['line'] and
                any(abs(q[1]-s['lo'])<.5 and first['lo']<=centre(q)[0]<=last['hi'] for q in views[p]['quads'])
                and any(abs(q[3]-s['hi'])<.5 and first['lo']<=centre(q)[0]<=last['hi'] for q in views[p]['quads'])]
        if len(depths)==1:accept(depths[0],zone,'plan_depth')
        mirror=only((k,b) for k,(b,t) in g['labels'].items() if family(t)=='mirror' and
                    link['edges'][0]<centre(b)[0]<link['edges'][-1])
        if mirror:
            k,b=mirror
            q=only(q for q in g['quads'] if inside(q,centre(b)) and
                   link['edges'][0]<q[0]<q[2]<link['edges'][-1])
            if q:
                link['mirror']=dict(ref=k,box=list(q),finish='unspecified')
                if v in data['observations'].get('lighting',{}):
                    strips=[b for b in g['quads'] if b[3]-b[1]>10*(b[2]-b[0])>0 and
                            q[1]<b[1]<b[3]<q[3] and link['edges'][1]<centre(b)[0]<link['edges'][-2]]
                    if (len(strips)==2 and abs(strips[0][1]-strips[1][1])<.5 and
                        abs(strips[0][3]-strips[1][3])<.5 and
                        sorted([centre(x)[0]<q[0] for x in strips])==[False,True] and
                        max(centre(x)[0] for x in strips)>q[2]):
                        e['features']['lighting']['strips']=[list(x) for x in sorted(strips)]
    if link['role']=='screen_niche':
        # Corroborate the niche zone against the plan chain and the
        # mirror strips above/below it. Not a screen cut-out dimension.
        ref=centre(views[p]['labels'][link['notes'][0]][0])
        axis='xy'.index(sp[keys[0]]['axis'])
        niche=only(k for k,t in sp.items() if k not in keys and t['view']==p and
                t['axis']==sp[keys[0]]['axis'] and t['lo']<ref[axis]<t['hi'] and
                any(abs((q[2]-q[0])-(t['hi']-t['lo']))<2 for q in g['quads']
                    if any(inside(q,centre(b)) for b,text in g['labels'].values() if family(text)=='mirror')))
        if niche:
            accept(niche,zone,'niche_zone_width')
            # Only record other intervals on the same witness line as zone
            # offsets. A gap between ticks is not an additional part.
            base=sp[keys[0]];inner=sp[niche]
            seq=sorted((k for k,t in sp.items() if t['view']==p and t['axis']==inner['axis']
                       and t['line']==inner['line'] and base['lo']-.3<=t['lo']<t['hi']<=base['hi']+.3),
                       key=lambda k:sp[k]['lo'])
            if abs(sp[seq[0]]['lo']-base['lo'])<.3 and abs(sp[seq[-1]]['hi']-base['hi'])<.3:
                for k in seq:
                    if k!=niche:accept(k,zone+'.offset.'+k,'interval')
                delta=base['mm']-sum(sp[k]['mm'] for k in seq)
                if delta:
                    e['unresolved'].append(dict(kind='wall_interval_balance',refs=keys+seq,mm=delta,
                        reason='verify non-contiguous witness endpoints'))

def verticals(z,views,accept):
    e=z['effective'];m=z['measurements'];data=z['wall_set'];sp=z['vector_evidence']['spans']
    for v,g in views.items():
        if z['roles'][v]!='elevation':continue
        refs=sorted([k for k in g['readings'] if m[k].get('role')=='datum' and
                     m[k]['status']=='confirmed'],key=lambda k:m[k]['mm'])
        if len(refs)>=2 and all(centre(g['readings'][l][0])[1]>centre(g['readings'][h][0])[1]
                                for l,h in pairwise(refs)):
            data['levels'][v]=refs
        shelf_refs=data['observations'].get('shelves',{}).get(v,[])
        if not shelf_refs:continue
        for k,(b,t,n) in g['readings'].items():
            if m[k]['status']!='unresolved':continue
            note=only(ref for ref in shelf_refs if g['labels'][ref][1]==t and
                      abs(centre(g['labels'][ref][0])[1]-centre(b)[1])<2)
            if note and n and str(int(n/10)) in re.findall(r'\d+',t):
                e['features'].setdefault('shelves',{}).setdefault('annotations',[]).append(
                    dict(view=v,mm=n,refs=[k,note]))
        for keys in chains({k:s for k,s in sp.items() if s['view']==v and s['axis']=='y'}):
            if len(keys)<3:continue
            row=sp[keys[0]]
            # Same note on different shelf lines is not a repeated dimension.
            notes={}
            for ref in shelf_refs:
                b,t=g['labels'][ref];x,y=centre(b)
                if abs(x-row['line'])>1.6*(b[2]-b[0]):continue
                hits=[k for k in keys if 0<=sp[k]['lo']-y<1.5*(b[3]-b[1]) and
                      str(int(sp[k]['mm']/10)) in re.findall(r'\d+',t)]
                if len(hits)==1:notes[hits[0]]=ref
            if len(notes)<2:continue
            data['shelf_lines'][v]=dict(refs=keys,notes=notes)
            for i,k in enumerate(keys):
                t=sp[k]
                if k in notes:
                    accept(k,'shelves.'+k,'thickness')
                elif i and i+1<len(keys) and keys[i-1] in notes and keys[i+1] in notes:
                    accept(k,'shelves.'+k,'clear_height')
                elif 'drawers' in e['elements'] and any(
                    abs(centre(b)[1]-(t['lo']+t['hi'])/2)<.5*(t['hi']-t['lo']) and
                    abs(centre(b)[0]-t['line'])<35 and family(text)=='drawers'
                    for b,text in g['labels'].values()):
                    accept(k,'drawers','front_interval')
                else:accept(k,'side_view.'+k,'interval')
            for k,(b,t,n) in g['readings'].items():
                hit=only(j for j,r in notes.items() if g['labels'][r][1]==t and
                         abs(centre(g['labels'][r][0])[1]-centre(b)[1])<2 and sp[j]['mm']==n)
                if hit and m[k]['status']=='unresolved':m[k]=dict(status='duplicate',source=hit,basis='local shelf note')
    for item in e['features'].get('shelves',{}).get('annotations',[]):
        k,note=item['refs']
        if m[k]['status']=='unresolved':
            m[k]=dict(status='confirmed',role='thickness_note',owner='shelves',mm=item['mm'],
                      refs=[note],basis='local annotation only')

def bind(z,views,accept):
    data=z['wall_set'];sp=z['vector_evidence']['spans'];e=z['effective']
    z['registration']={};z['specifications']={}
    data.update(links=[],levels={},shelf_lines={})
    local_scope(z,views)
    choices=list(pairings(z,views))
    def nested(a,b):
        # A subspan is not a competing wall if the same inner/outer
        # relationship holds in both views, with the same marker.
        if (a['plan'],a['elevation'],a['mark'],a['role'])!=(b['plan'],b['elevation'],b['mark'],b['role']):return False
        return (sp[b['refs'][0]]['lo']<sp[a['refs'][0]]['lo'] and
                sp[a['refs'][-1]]['hi']<sp[b['refs'][-1]]['hi'] and
                b['edges'][0]<a['edges'][0] and a['edges'][-1]<b['edges'][-1])
    choices=[d for d in choices if not any(nested(d,x) for x in choices)]
    for d in choices:
        p=d['plan'];v=d['elevation']
        if any(x!=d and (x['elevation']==v or (x['plan']==p and x['mark']==d['mark'])
                or set(d['refs'])&set(x['refs'])) for x in choices):continue
        keys=d['refs'];zone=d['zone']='wall.'+v
        d['mm']=sum(sp[k]['mm'] for k in keys)
        for k in keys:accept(k,zone if len(keys)==1 else zone+'.bay.'+k,'width')
        if len(keys)>1:
            e.setdefault('derived',{})[zone+'.width']=dict(mm=d['mm'],refs=keys,method='adjacent_plan_spans')
        z['registration'].setdefault(p,[]).append(v)
        data['links'].append(d)
        detail(z,d,views,accept)
    for v,role in z['roles'].items():
        if role=='elevation' and not any(x['elevation']==v for x in data['links']):
            e['unresolved'].append(dict(kind='unlinked_elevation',view=v))
    verticals(z,views,accept)
    return z

def spatial_links(g):
    z=g.z;data=z['wall_set'];m=z['measurements']
    for d in data['links']:
        v=d['elevation'];zone=d['zone']
        g.node(zone,plan=d['plan'],elevation=v,mark=d['mark'],width_mm=d['mm'])
        g.runs.append(dict(view=d['plan'],owner=zone,span_mm=d['mm'],refs=d['refs'],
                           status='drawing_extent_only'))
        for role,refs in data['observations'].items():
            if v in refs:g.link(role,'observed_in',zone,refs[v],view=v)
        if d.get('mirror'):g.node(zone,central_mirror=d['mirror'])
        if data.get('upper',{}).get('view')==v:g.link('upper','within_span',zone,data['upper']['refs'])
    for v,refs in data['levels'].items():
        for a,b in pairwise(refs):g.band(m[a]['mm'],m[b]['mm'],[a,b],view=v)
    g.review.extend(z['effective']['unresolved'])

def validate(z):
    data=z['wall_set'];sp=z['vector_evidence']['spans'];e=z['effective'];m=z['measurements']
    seen=set()
    for d in data['links']:
        p=d['plan'];v=d['elevation'];keys=d['refs']
        require(v not in seen and v in z['registration'].get(p,[]) and z['roles'][p]=='plan_view' and
                z['roles'][v]=='elevation' and d['mark'] in data['arrows'][p],'invalid projection match')
        seen.add(v)
        anchor=d['mark'];i=anchor['axis'];first=sp[keys[0]]
        require(len(d['edges'])==len(keys)+1 and first['axis']=='xy'[1-i] and
                (first['line']-anchor['tip'][i])*anchor['sign']>0 and
                first['lo']<anchor['tip'][1-i]<sp[keys[-1]]['hi'],'invalid line of sight')
        require(all(sp[k]['view']==p and m[k]['owner'].startswith(d['zone']) for k in keys)
                and d['mm']==sum(sp[k]['mm'] for k in keys),'foreign wall interval')
        for k,l,r in zip(keys,d['edges'],d['edges'][1:]):
            require(abs((r-l)-(sp[k]['hi']-sp[k]['lo']))<=max(2,.09*(r-l)),'wrong profile width')
    for item in e['unresolved']:
        if item['kind']=='wall_interval_balance':
            outer,*parts=item['refs']
            require(sp[outer]['mm']-sum(sp[k]['mm'] for k in parts)==item['mm'],'incorrect residual')
    for role,refs in data['observations'].items():
        require(z['claims'][e['elements'][role]]['local_refs']==refs and refs,'missing local annotation')
    for k,x in m.items():
        if x['status']=='duplicate':
            require(m[x['source']]['status'] not in ('duplicate','conflicting','rejected','split'),'indirect alias')
    if 'upper' in data:
        u=data['upper']
        require(any(d['elevation']==u['view'] and u['width_ref'] in d['refs'] for d in data['links'])
                and u['box'][0]<u['division']<u['box'][2] and len(u['refs'])>=3,'unsupported upper case')
