"""Service access is a use of an element, independent of its fabrication scenario."""
import re
from collections import defaultdict
from ..routing_evidence import kind, WALL
from .enrichment import area, centre, inside, intersection, same, within
from .motion import NEGATIVE
from .projection import pixels

SYSTEMS={
    'electric':r'ארון\s+(?:ה)?חשמל|לוח\s+חשמל|מונה חשמל|electri(?:c|cal) (?:panel|cabinet|cupboard|meter|box)|breaker (?:box|panel)|электро(?:щит|сч[её]тчик)|щит(?:ок|к\w*) (?:автомат|электр)',
    'water':r'(?:ברזי|שעוני?|מונ[הי]|ארון)\s+(?:ה)?מים|water (?:meter|valve|shut.off|manifold)|(?:кран\w*|сч[её]тчик\w*|коллектор\w*) (?:холодной |горячей )?вод|водосч[её]тчик',
    'low_voltage':r'ארון תקשורת|מתח נמוך|(?:low[ -]voltage|telecom|network|data) (?:panel|cabinet|box|enclosure)|слаботоч|телекоммуникационн\w+ шкаф',
    'access':r'פתח (?:ביקורת|שירות)|access (?:hatch|panel)|inspection hatch|ревизионн\w+ люк|сервисн\w+ люк',
}
SOLID=r'без (?:про[её]ма|выреза)|сплошн\w+ панел|no (?:cutout|opening)|without (?:a )?(?:cutout|opening)|continuous backing|ללא (?:פתח|חיתוך)|חיפוי רציף'
CUT=r'(?<!no )\bcut[ -]?out\b|access opening|предусмотреть (?:про[её]м|вырез)|פתח גישה'
ROLES={'cabinet','case','storage','door','door_cladding','service_cabinet','access_panel','hatch','upper','front','fronts'}


def interpret(p):
    """Require an owned description or an explicit, single-target requirement.
    A service or utility cupboard alone is not evidence of utility equipment.
    """
    out={}
    for k,e in p['elements'].items():
        if (e['scope']!='make' or e['existence']!='confirmed' or e['possible_same_as']
                or kind(e) not in ROLES):
            continue
        prop=e.get('proposal') or {}
        name=' '.join(str(prop.get(a) or '') for a in ('name','kind'))
        caps={c['ref'] for c in e['evidence'].get('captions',()) if c['placement']=='inside'}
        notes={r:t for r,v,b,t in p['evidence']['labels'] if r in caps}
        for ref,q in p['source_requirements'].items():
            if q['element_ids']==[k] and q['status']=='bound' and q['polarity']=='required':
                notes[ref]=' '.join([q['quote']]+[s['quote'] for s in q['continuations']])
        readings={'proposal':name,**notes}
        # Local evidence can identify equipment even when the saved name
        # just says cabinet. Avoid labels in neighbouring model regions.
        for oid in e.get('observations',()):
            ob=p['observations'][oid]
            if ob.get('unit')!='relative_1000' or not ob.get('box'):
                continue
            for ref,v,z,text in p['evidence']['labels']:
                if v==ob['view'] and z and within(z,ob['box']) and any(
                        re.search(rx,text,re.I) for rx in SYSTEMS.values()):
                    readings[ref]=text
        found={s:sorted(i for i,text in readings.items() if re.search(rx,text,re.I) and not re.search(NEGATIVE,text,re.I))
               for s,rx in SYSTEMS.items()}
        signals={s:refs for s,refs in found.items() if refs}
        if not signals:
            continue
        explicit={i:('solid' if re.search(SOLID,t,re.I) else 'opening')
                  for i,t in notes.items() if re.search(SOLID+'|'+CUT,t,re.I)}
        choices=set(explicit.values())
        rule=next(iter(choices)) if len(choices)==1 else 'conflict' if choices else 'opening'
        out[k]=dict(systems=signals,policy=rule,basis='explicit' if choices else 'access_default',
                    instructions=explicit,equipment_supply='not_inferred')
    return out


def containers(boxes,child):
    """Only a unique smallest closed host with a visible margin on all sides."""
    a,t,r,b=child
    hosts=[z for z in boxes if z[0]<a and z[1]<t and r<z[2] and b<z[3]]
    if hosts:
        first=min(hosts,key=area)
        if all(within(first,z) or same(first,z) for z in hosts):
            return first


def recover(data,view,frame,native,fields,scanned,add):
    services=data.get('service_access',{})
    if not services:
        return
    boxes=[z for q in native.get('quads',()) if (z:=pixels(frame,q,'page_points'))]
    tags=[(k,z,t) for k,v,b,t in data['evidence']['labels'] if v==view
          and (z:=pixels(frame,b,'relative_1000'))]
    panels=defaultdict(list)
    occupied=[]
    for f in fields.values():
        if f['view']!=view or f['status']=='conflict':
            continue
        z=pixels(frame,f['box'],f['unit'])
        if z:
            occupied.append(z)
            if f['role']=='fixed_panel' and kind(data['elements'][f['owner']]) in ('wall','cladding'):
                panels[f['owner']].append(z)
    for k,env in scanned.get('envelopes',{}).items():
        if k not in services:
            continue
        child=env['box']
        panel=containers(boxes,child)
        if not panel or any(intersection(z,panel)>.04*min(area(z),area(panel)) for z in occupied):
            continue
        refs=sorted(i for i,z,t in tags if inside(panel,*centre(z)) and
                    not inside(child,*centre(z)) and re.search(WALL,t,re.I))
        if not refs:
            continue
        # Require a neighbouring panel of the same grid and a unique owner.
        x,y,r,b=panel
        owners=[eid for eid,peers in panels.items() if any(
            (max(abs(x-l),abs(r-h))<=5 and min(abs(y-u),abs(b-t))<=6) or
            (max(abs(y-t),abs(b-u))<=5 and min(abs(x-h),abs(r-l))<=6) for l,t,h,u in peers)]
        if len(owners)==1:
            add(owners[0],view,panel,'package_pixels','fixed_panel',
                ['nested_panel',k,refs],'registered')
            occupied.append(panel)


def resolve(data,front):
    """Planar overlap alone never orders a cut. Keep the nominal access
    envelope separate from a measured machining contour."""
    services=data.get('service_access',{})
    hosts=defaultdict(dict)
    for fid,f in front['fields'].items():
        if (f['role']=='fixed_panel' and fid in front['placements'] and f['status']!='conflict'
                and kind(data['elements'][f['owner']]) in ('wall','cladding','mirror')):
            hosts[f['view']][fid]=front['placements'][fid]
    relations=[]
    for v,scan in front['raster_checks'].items():
        for k,env in scan.get('envelopes',{}).items():
            box=env['box']
            matches={i:z for i,z in hosts[v].items() if front['fields'][i]['owner']!=k and
                     intersection(z,box)>.02*min(area(z),area(box))}
            if not matches:
                continue
            target=containers(matches.values(),box)
            ids=[i for i,z in matches.items() if z==target]
            unique=len(ids)==1
            service=services.get(k)
            prot=dict(view=v,element=k,hosts=ids if unique else sorted(matches),unit='package_pixels',
                      envelope=box,relation='nested' if unique else 'overlap',
                      action='no_automatic_cut',opening=None,approved_for_cutting=False)
            if service:
                refs=sorted(i for i,w,b,t in data['evidence']['labels'] if w==v and
                            (z:=pixels(front['frames'][v],b,'relative_1000')) and inside(box,*centre(z))
                            and any(re.search(SYSTEMS[s],t,re.I) for s in service['systems']))
                prot.update(service=service,refs=refs)
                instructions=set(service['instructions'].values())
                if unique:
                    host=front['fields'][ids[0]]['owner']
                    for ref,note in data['source_requirements'].items():
                        if (note['element_ids']==[host] and note['status']=='bound'
                                and note['polarity']=='required' and re.search(SOLID,note['quote'],re.I)):
                            instructions.add('solid')
                            prot.setdefault('host_instructions',[]).append(ref)
                if len(instructions)>1:
                    prot.update(action='unresolved_access')
                elif 'solid' in instructions or service['policy']=='solid':
                    prot.update(action='continuous_panel')
                elif service['policy']=='conflict' or not unique:
                    prot.update(action='unresolved_access')
                elif refs or service['instructions']:
                    known=front['fields'][ids[0]].get('openings_px',[])
                    prior=[a for a in known if same(a,box)]
                    if len(prior)==1:
                        prot.update(action='reuse_opening',opening=prior[0],boundary='registered')
                    elif any(intersection(z,box)>0 for z in known):
                        prot.update(action='unresolved_access')
                    else:
                        prot.update(action='frame_opening',opening=box,boundary='assumed_from_envelope')
                else:
                    prot.update(action='unresolved_access')
            relations.append(prot)
    for i,a in enumerate(relations):
        for b in relations[:i]:
            if (a['view']==b['view'] and set(a['hosts'])&set(b['hosts'])
                    and a.get('service') and b.get('service') and intersection(a['envelope'],b['envelope'])):
                for z in (a,b):
                    z.update(action='unresolved_access',opening=None,reason='overlapping_service_envelopes')
                    z.pop('boundary',None)
    return relations


def bindings(front,blocks):
    owners={k:bid for bid,g in blocks.items() for k in g['roots']+g['members']}
    fields={k:bid for bid,g in blocks.items() for k in g['field_refs']}
    return [dict(index=i,element_block=owners.get(r['element']),
                 host_blocks=sorted({fields[k] for k in r['hosts'] if k in fields}),
                 action=r['action'],approved_for_cutting=False)
            for i,r in enumerate(front['overlaps'])]
