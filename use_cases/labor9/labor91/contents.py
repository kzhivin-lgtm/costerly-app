"""Interpret observed contents without turning projected positions into parts."""
from collections import defaultdict
from itertools import pairwise
from statistics import median
import re

from ..concepts import SHELF
from ..routing_evidence import kind
from .enrichment import area, inside, centre, intersection, same
from .layers import related, assembly
from .motion import NEGATIVE
from .projection import pixels

OPEN=r'תאים פתוחים|open (?:cells?|bays?|compartments?|shelves)|открыт\w+ (?:ячейк|секци|полк)'


def labelled(data,frame,v,box,rx):
    return sorted(k for k,w,b,t in data['evidence']['labels'] if w==v and re.search(rx,t,re.I)
                  and not re.search(NEGATIVE,t,re.I) and (z:=pixels(frame,b,'relative_1000'))
                  and inside(box,*centre(z)))


def regular(levels,index):
    """Require two adjacent comparable pitches that include the candidate."""
    for i in range(max(0,index-2),min(index+1,len(levels)-2)):
        a,b,c=levels[i:i+3]
        if 0<b-a and .9<(c-b)/(b-a)<1.1:
            return True
    return False


def horizontal(levels,drawer_tops,rail_y,has_note,span,peer=False):
    """A board next to a drawer or a hanging split has competing functions."""
    top,bottom=span
    centres=[y+t/2 for y,t in levels]
    for i,(y,t) in enumerate(levels):
        if any(0<=top-y<=3*t for top in drawer_tops):
            yield 'drawer_cap','meets_drawer'
        elif any(abs(c-y)<=4*t for c in rail_y):
            yield 'zone_divider','hanging_transition'
        elif regular([z for z,_ in levels],i):
            yield 'shelf','regular_pitch'
        elif has_note:
            yield 'shelf','bay_caption'
        elif len(levels)==1 and peer and abs(centres[0]-(top+bottom)/2)<.08*(bottom-top):
            yield 'shelf','aligned_midheight'
        elif len(levels)>=2 and regular([top]+centres+[bottom],i+1):
            yield 'shelf','pitch_to_boundary'
        elif len(levels)==2 and abs((centres[1]-centres[0])-(bottom-top)/3)<.06*(bottom-top):
            yield 'shelf','paired_levels'
        else:
            yield 'unresolved_member','no_function_witness'


def partitions(runs):
    """Opposed shelf ends can locate a partition axis, never its thickness.
    Do not infer a partition from a door seam, or a single shared level.
    """
    for left,right in pairwise(sorted(runs,key=lambda q:q['x'])):
        unit=min(left['r']-left['x'],right['r']-right['x'])
        gap=right['x']-left['r']
        if not .01*unit<gap<.2*unit or set(left['hosts'])&set(right['hosts']):
            continue
        if min(len(left['indices']),len(right['indices']))<2:
            continue
        if left['r']-left['edge_min']>.05*unit or right['edge_max']-right['x']>.05*unit:
            continue
        yield dict(owner=left['owner'],view=left['view'],role='partition_axis',
                   x=(left['r']+right['x'])/2,span=left['span'],unit='package_pixels',
                   refs=left['indices']+right['indices'],status='assumed',basis='opposed_repeated_ends')


def open_bays(data,images,front):
    """Open-cell labels need a bounded stack with repeated shelves.
    Clip the open zone at a neighbouring drawer rather than absorbing it.
    """
    for v,frame in sorted(front['frames'].items()):
        native=getattr(images,'geometry',{}).get(v,{})
        refs=labelled(data,frame,v,[0,0,frame['width'],frame['height']],OPEN)
        if not refs or any(v in pair['views'][1:] for pair in data['repeats']):
            continue
        boxes=[z for q in native.get('quads',()) if (z:=pixels(frame,q,'page_points'))]
        for ref in refs:
            _,_,b,_=next(row for row in data['evidence']['labels'] if row[0]==ref and row[1]==v)
            point=centre(pixels(frame,b,'relative_1000'))
            options=[]
            for z in boxes:
                if not inside(z,*point):
                    continue
                l,t,r,u=z
                shelves=[q for q in boxes if l-1<=q[0]<q[2]<=r+1 and t<q[1]<q[3]<u
                         and q[2]-q[0]>.86*(r-l) and q[3]-q[1]<.1*(r-l)]
                if len(shelves)<2:
                    continue
                anchors=[k for k,a in front['placements'].items() if front['fields'][k]['view']==v
                         and front['classification'][k]['role']=='drawer' and
                         abs(a[0]-l)+abs(a[2]-r)<.12*(r-l) and t<point[1]<a[1]<u and
                         abs(max(q[3] for q in shelves)-a[1])<.03*(r-l)]
                if len(anchors)!=1:
                    continue
                fid=anchors[0]
                owner=front['separation']['fields'][fid]['owner']
                element=related(data,owner,{'open_cells'}) or related(data,owner,{'shelving','shelves'})
                if not element:
                    continue
                zone=[l,t,r,front['placements'][fid][1]]
                if any(intersection(zone,a)>.1*area(zone) for k,a in front['placements'].items()
                       if front['fields'][k]['view']==v and front['classification'][k]['role']=='door'):
                    continue
                options.append((zone,owner,element,fid,shelves))
            if options and all(same(options[0][0],a[0]) for a in options):
                zone,owner,element,fid,shelves=min(options,key=lambda a:area(a[0]))
                yield dict(view=v,owner=owner,element=element,role='open_bay',box=zone,
                           unit='package_pixels',refs=[ref],anchor=fid,levels=sorted(shelves,key=lambda q:q[1]),
                           basis='labelled_stack_above_drawer',status='inferred')


def classify(data,images,front):
    observed=front['separation']['observations']
    pos=front['placements']
    rows=defaultdict(list)
    groups=defaultdict(list)
    decisions={}
    for i,o in enumerate(observed):
        if o['role']=='horizontal_member':
            rows[o['owner'],o['view'],tuple(o['behind'])].append(i)
        else:
            decisions[str(i)]=dict(role='hanging_zone' if o['role']=='hanging' else o['role'],
                                   status=o['status'],basis=o['basis'])
    for (owner,v,hosts),ids in rows.items():
        ids.sort(key=lambda i:observed[i]['box'][1])
        boxes=[observed[i]['box'] for i in ids]
        levels=[(z[1],z[3]-z[1]) for z in boxes]
        t=max(pos[k][1] for k in hosts)
        u=min(pos[k][3] for k in hosts)
        l=median(z[0] for z in boxes)
        r=median(z[2] for z in boxes)
        groups[owner,v,t,u].append(dict(x=l,r=r,owner=owner,view=v,span=[t,u],indices=ids,hosts=hosts,
                                      edge_min=min(z[2] for z in boxes),edge_max=max(z[0] for z in boxes)))
        drawer_tops=[a['box'][1] for a in observed if a['role']=='drawer' and a['box']
                     and a['owner']==owner and a['view']==v and tuple(a['behind'])==hosts]
        drawer_tops.extend(pos[k][1] for k,a in front['separation']['fields'].items()
                           if tuple(a['behind'])==hosts and a['basis']=='same_view'
                           and front['classification'][k]['role']=='drawer')
        refs={ref for a in observed if a['role']=='hanging' and a['view']==v and a['owner']==owner
              and set(hosts)&set(a['behind']) for ref in a['refs']}
        rail_y=[centre(z)[1] for k,w,b,text in data['evidence']['labels'] if w==v and k in refs
                and (z:=pixels(front['frames'][v],b,'relative_1000'))]
        captions=labelled(data,front['frames'][v],v,[l,t,r,u],SHELF)
        peer=any(other['view']==v and other['owner']==owner and other['role']=='horizontal_member'
                 and other.get('element') and not set(other['behind']).intersection(hosts)
                 and abs(other['box'][1]-levels[0][0])<levels[0][1] for other in observed)
        functions=horizontal(levels,drawer_tops,rail_y,captions,(t,u),peer)
        for i,(role,basis) in zip(ids,functions,strict=True):
            decisions[str(i)]=dict(role=role,basis=basis,status='unresolved' if role=='unresolved_member'
                                  else 'assumed',refs=sorted(refs) if basis=='hanging_transition' else captions)
    zones=[p for runs in groups.values() for p in partitions(runs)]
    for bay in open_bays(data,images,front):
        match=next((o for o in zones if o['role']=='open_bay' and o['owner']==bay['owner']
                    and o['view']==bay['view'] and same(o['box'],bay['box'])),None)
        if match:
            match['refs'].extend(bay['refs'])
        else:
            zones.append(bay)
    # Use already registered interior columns. A column is a zone, not one rod.
    links=data['attributes']['features'].get('drawing_links',{})
    for v,role,l,r,refs,unit in links.get('axes',[]):
        if front['view_content'].get(v)!='Interior' or v not in front['frames']:
            continue
        targets=[k for k,e in data['elements'].items() if e['role']==role and kind(e)=='hanging'
                 and e['scope']=='make' and e['existence']=='confirmed' and not e['possible_same_as']]
        if len(targets)==1 and unit=='relative_1000' and 0<=l<r<=1000:
            k=targets[0]
            zones.append(dict(owner=assembly(data,k),element=k,view=v,role='hanging_zone',
                              x_span=[l,r],unit=unit,refs=refs,basis='registered_column',status='located'))
    return dict(observations=decisions,zones=zones,supply_quantity=None)


def transfer(front,blocks):
    owners={k:bid for bid,b in blocks.items() for k in b['roots']+b['members']}
    result={bid:[] for bid in blocks}
    unresolved=[]
    for i,z in enumerate(front['contents']['zones']):
        bid=owners.get(z['owner'])
        (result[bid] if bid else unresolved).append(i)
    return dict(zones=result,unassigned=unresolved)
