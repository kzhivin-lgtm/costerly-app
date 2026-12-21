"""Relate existing elevations, leaves and hidden contents without multiplying supply."""
from collections import defaultdict
from itertools import pairwise
import re

from ..concepts import DRAWER
from ..interior_zones import intervals
from ..lab import require
from ..routing_evidence import kind
from .enrichment import area, centre, inside, intersection, same
from .motion import NEGATIVE
from .projection import pixels


def assembly(data,owner):
    roots={r for route in data['routing']['scenarios'].values() for r in route['roots']}
    e=data['elements'][owner]
    if owner in roots:
        return owner
    if e.get('parent') in roots:
        return e['parent']
    if (e.get("proposal") or {}).get("typed"):
        for route in data['routing']['scenarios'].values():
            if owner in route.get('members',{}):
                return route['members'][owner]
    links=data['routing']['feature_links'].get(owner,{})
    targets=links.get('root_refs',[])
    return targets[0] if links.get('status')=='linked' and len(targets)==1 else owner


def covers(box,leaves):
    """One contiguous row. Never add area from overlapping or duplicate leaves."""
    x,y,r,b=box
    spans=[]
    for k,(l,t,h,u) in leaves.items():
        if min(b,u)-max(t,y)>=.95*(b-y) and min(h,r)-max(x,l)>.03*(r-x):
            spans.append((max(l,x),min(h,r),k))
    end=x
    length=0
    for l,h,k in sorted(spans):
        if l<end-.04*(r-x):
            return []
        length+=max(0,h-max(end,l))
        end=max(h,end)
    return sorted(z[2] for z in spans) if length>=.95*(r-x) else []


def dashed_rows(lines):
    """Split collinear dashed strokes at bay boundaries, independent of page scale."""
    levels=defaultdict(set)
    for x,y,r,b in lines:
        if x<r and abs(y-b)<.2:
            levels[y].add((x,r))
    for y,spans in sorted(levels.items()):
        if len(spans)<4:
            continue
        run=[]
        ordered=sorted(spans)
        for i,(l,h) in enumerate(ordered):
            if run:
                # A crossing stroke can overlap both neighbouring dashes.
                # Skip only the bridge, preserving the original dash ends.
                if i+1<len(ordered) and l<run[-1][1]<ordered[i+1][0]<h<ordered[i+1][1]:
                    continue
                gap=l-run[-1][1]
                pitch=run[-1][1]-run[-1][0]
                # Compare gaps with the current rhythm as well as the last
                # dash. A longer terminal stroke must not join adjacent bays.
                repeat=run[-1][0]-run[-2][1] if len(run)>1 else gap
                if not (.12*pitch<gap<.94*pitch and gap<1.8*repeat and .48*pitch<h-l<2*pitch):
                    if len(run)>=4:
                        yield run[0][0],y,run[-1][1]
                    run=[]
            run.append((l,h))
        if len(run)>=4:
            yield run[0][0],y,run[-1][1]


def bands(lines,leaves):
    """Match dashed width to actual leaves. Distinguish thin rails from closed bays."""
    groups=defaultdict(list)
    for x,y,r in dashed_rows(lines):
        hosts=covers([x,y-.25,r,y+.25],leaves)
        if not hosts:
            continue
        left=min(leaves[k][0] for k in hosts)
        right=max(leaves[k][2] for k in hosts)
        if max(abs(x-left),abs(r-right))>.14*(right-left):
            continue
        groups[tuple(hosts)].append((x,y,r))
    for hosts,rows in groups.items():
        height=min(leaves[k][3]-leaves[k][1] for k in hosts)
        for (x,y,r),(a,b,h) in pairwise(rows):
            width=r-x
            if max(abs(x-a),abs(r-h))>.025*width or b-y<.006*width:
                continue
            box=[min(x,a),y,max(r,h),b]
            if b-y<min(.066*width,.07*height):
                yield 'member',box,list(hosts)
            elif .09*width<=b-y<=.95*width and b-y<.5*height:
                # Reuse the interior edge check. Require both side strokes
                # to reach the same two levels, not just nearby text strokes.
                tol=.012*width
                clip=[box[0]-tol,y-.25,box[2]+tol,b+.25]
                if not any(same(slot,box) for slot in intervals(lines,clip)):
                    continue
                sides=[(l,t,v) for l,t,h,v in lines if abs(h-l)<.2 and y-.45<=t<v<=b+.45]
                if all(any(abs(l-j)<tol and abs(t-y)<.45 for l,t,v in sides) and
                       any(abs(l-j)<tol and abs(v-b)<.45 for l,t,v in sides) for j in (x,r)):
                    yield 'closed',box,list(hosts)


def strokes(native,frame):
    origin=frame.get('origin',[])
    return [tuple(round(a*frame['scale']-offset,2) for a,offset in zip(z,origin*2))
            for z in native.get('edges',())] if origin else []

def related(data,owner,roles):
    candidates=[]
    for k,e in data['elements'].items():
        if (e['scope']!='make' or e['existence']!='confirmed' or e['possible_same_as']
                or kind(e) not in roles):
            continue
        link=data['routing']['feature_links'].get(k,{})
        if (assembly(data,k)==owner or
                (link.get('status') in ('shared','linked') and owner in link['root_refs'])):
            candidates.append(k)
    return candidates[0] if len(candidates)==1 else None


def shared_view(data,front,owner,view,outer,inner):
    """Transfer only relative position between registered views of the same assembly."""
    links=data['attributes']['features'].get('drawing_links',{})
    pairs=[r for r in links.get('registrations',[]) if r['method']=='shared_envelope'
           and r.get('owner')==data['elements'][owner]['role'] and view in r['views']
           and len(r['views'])==2 and r.get('refs')]
    source=front['raster_checks'].get(view,{}).get('envelopes',{}).get(owner)
    if not source or len(pairs)!=1 or not source.get('dimension_refs'):
        return {}
    pair=pairs[0]
    if len(set(pair['views']))!=2:
        return {}
    target,=[v for v in pair['views'] if v!=view]
    leaves=outer.get((owner,target))
    if not leaves:
        return {}
    l,t,r,b=source['box']
    x=min(z[0] for z in leaves.values())
    y=min(z[1] for z in leaves.values())
    w=max(z[2] for z in leaves.values())-x
    h=max(z[3] for z in leaves.values())-y
    if min(r-l,b-t,w,h)<=0 or abs((r-l)*h/((b-t)*w)-1)>.08:
        return {}
    a,c,s,d=inner
    if not (l<=a<s<=r and t<=c<d<=b):
        return {}
    proxy=[x+w*(a-l)/(r-l),y+h*(c-t)/(b-t),x+w*(s-l)/(r-l),y+h*(d-t)/(b-t)]
    ids=covers(proxy,leaves)
    if ids:
        return dict(behind=ids,basis='shared_envelope',status='assumed_alignment',refs=pair['refs'])
    return {}


def draw_labels(tags,box):
    x,y,r,b=box
    return [(ref,text) for ref,z,text in tags if inside(box,*centre(z))
            and z[2]-z[0]<r-x and z[3]-z[1]<b-y and not re.search(NEGATIVE,text,re.I)]


def near_word(a,b):
    # Only for a repeated symbol with an independently located labelled peer.
    return len(a)==len(b) and len(a)>=5 and sum(i!=j for i,j in zip(a,b))==1


def infer_bays(data,owner,v,leaves,lines,tags,existing):
    slots=[]
    thin=[]
    drawers=related(data,owner,{'drawers','drawer','drawer set'})
    shelves=related(data,owner,{'shelves','shelving','steel_shelves'})
    for typ,box,hosts in bands(lines,leaves):
        if typ=='member':
            thin.append((box,hosts))
        elif not any(intersection(box,z)>.75*area(box) for z in existing):
            local=draw_labels(tags,box)
            hits=[(k,t) for k,t in local if re.search(DRAWER,t,re.I)]
            slots.append((box,hosts,local,hits))
    hanging=related(data,owner,{'hanging'})
    if hanging:
        # A caption locates a hanging zone, not the length or number of rails.
        zones=defaultdict(list)
        for ref,z,text in tags:
            if re.search(NEGATIVE,text,re.I) or not re.search(
                    r'תלי[יה]|\bhanging\b|clothes rail|штанг|вешал',text,re.I):
                continue
            ids=covers(z,leaves)
            if ids:
                zones[tuple(ids)].append(ref)
        for ids,refs in zones.items():
            yield dict(view=v,owner=owner,element=hanging,role='hanging',box=None,behind=list(ids),
                       status='unbounded',refs=sorted(refs),basis='local_caption')
    for box,hosts,local,hits in slots:
        if not drawers:
            continue
        status='labelled'
        if not hits:
            # Same row, matching height and a one-letter transcription
            # difference. An empty rectangle is never promoted on its own.
            peers=[s for z,_,_,pairs in slots if abs(z[1]-box[1])+abs(z[3]-box[3])<.1*(box[3]-box[1])
                   for _,s in pairs]
            hits=[(k,t) for k,t in local if sum(near_word(t.strip(),s.strip()) for s in peers)>=2]
            if len(hits)!=1:
                continue
            status='assumed_from_peer'
        yield dict(view=v,owner=owner,element=drawers,role='drawer',box=box,
                   behind=hosts,status=status,refs=sorted(k for k,t in hits),basis='closed_dashed_bay')
    # Never count gaps at drawer edges or an end rail as a shelf.
    for box,hosts in thin:
        x,y,r,b=box
        edges=existing+[z for z,_,_,_ in slots]
        if any(min(z[2],r)>max(z[0],x) and z[1]-.5<=b and z[3]+.5>=y for z in edges):
            continue
        if any(min(y-leaves[k][1],leaves[k][3]-b)<.04*(leaves[k][3]-leaves[k][1]) for k in hosts):
            continue
        if not shelves and not any(h==hosts and abs(z[1]-y)>4*(b-y) and
                                   .7<(z[3]-z[1])/(b-y)<1.4 for z,h in thin):
            continue
        yield dict(view=v,owner=owner,element=shelves,role='horizontal_member',box=box,
                   behind=hosts,status='candidate',refs=[],basis='parallel_dashes')


def separate(data,images,front):
    """Resolve physical layers after classification. Original observations remain intact."""
    fields,pos=front['fields'],front['placements']
    classes=front['classification']
    outer=defaultdict(dict)
    inner=defaultdict(list)
    links={}
    tags=defaultdict(list)
    for ref,v,b,text in data['evidence']['labels']:
        box=pixels(front['frames'].get(v),b,'relative_1000')
        if box:
            tags[v].append((ref,box,text))
    for k,f in fields.items():
        owner=assembly(data,f['owner'])
        view=f['view']
        role=classes[k]['role']
        layer=front['layers'][k]
        if layer=='Registered elevation':
            layer='Exposed' if role in ('pull_out_shelf','open_shelf') else 'Unknown'
        if 'shared_laundry_and_drawer_region' in classes[k]['warnings']:
            layer='Shared'
        links[k]=dict(layer=layer,owner=owner,behind=[],basis='registered_field')
        if k not in pos:
            continue
        if layer=='Exterior' and role=='door' and f['status']!='conflict':
            outer[owner,view][k]=pos[k]
        if layer in ('Interior','Shared'):
            inner[owner,view].append(pos[k])
    extras=[]
    for k,link in links.items():
        owner=link['owner']
        view=fields[k]['view']
        if k not in pos:
            continue
        if link['layer']=='Interior':
            ids=covers(pos[k],outer.get((owner,view),{}))
            if ids:
                link.update(behind=ids,basis='same_view',status='located')
            else:
                link.update(shared_view(data,front,owner,view,outer,pos[k]))
        elif link['layer']=='Shared':
            link.update(basis='shared_region',status='unsplit',signals=classes[k]['signals'])
        elif link['layer']=='Exterior' and classes[k]['signals'].get('internal_drawer'):
            extras.append(dict(view=view,owner=owner,role='drawer',behind=[k],box=None,
                               status='unbounded',basis='explicit_internal',
                               refs=classes[k]['signals']['internal_drawer']))
    repeats={v for pair in data['repeats'] for v in pair['views'][1:]}
    for (owner,v),leaves in sorted(outer.items()):
        if v in repeats:
            continue
        native=getattr(images,'geometry',{}).get(v,{})
        lines=strokes(native,front['frames'][v])
        # Reserve all already drawn drawers, including exposed drawers and
        # separately registered details. Their marks cannot create new units.
        reserved=inner[owner,v]+[pos[k] for k,f in fields.items() if f['view']==v and k in pos
                                and classes[k]['role']=='drawer' and links[k]['layer']=='Exterior']
        reserved.extend(o['box'] for d in front['details'] if d['role']=='drawer'
                        for o in [d]+d.get('appearances',[]) if o['view']==v and o['unit']=='package_pixels')
        extras.extend(infer_bays(data,owner,v,leaves,lines,tags[v],reserved))
    # A shared caption in overlapping elevations is not two independent observations.
    mentions=defaultdict(set)
    for i,x in enumerate(extras):
        for ref in x['refs']:
            mentions[ref].add(i)
    extras=[x for x in extras if not any(len(mentions[r])>1 for r in x['refs'])]
    claimed={r for x in extras for r in x['refs']}
    for k,f in fields.items():
        if 'drawer_caption_not_bound_to_leaf' not in classes[k]['warnings']:
            continue
        refs=sorted(set(classes[k]['signals']['drawer'])-claimed)
        if refs:
            links[k]['unresolved_drawer_refs']=refs
    # No additional field or production quantity is created by a mark,
    # a candidate or the second leaf of a shared internal drawer.
    for x in extras:
        x.update(unit='package_pixels',layer='Interior',supply_quantity=None,
                 motion='pull_out' if x['role']=='drawer' else 'unknown')
    located=defaultdict(set)
    for x in extras:
        if x['box'] and x.get('element'):
            located[x['element']].update(x['refs'])
    resolved={k:sorted(located[k].intersection(a['unbound_labels'])) for k,a in front['transfer'].items()
              if located[k].intersection(a['unbound_labels'])}
    views=dict(front['view_content'])
    for x in extras:
        if views[x['view']]=='Exterior':
            views[x['view']]='Mixed'
    return dict(fields=links,observations=extras,located_captions=resolved,views=views)


def block_layers(front,blocks):
    """Group by actual block ownership. A host association is not a copy of an element."""
    separated=front['separation']
    owners={k:bid for bid,g in blocks.items() for k in g['field_refs']}
    groups={bid:dict(fields=defaultdict(list),observations=[]) for bid in blocks}
    for k,bid in owners.items():
        link=separated['fields'][k]
        require(all(owners.get(j)==bid for j in link['behind']),'interior crossed a block boundary')
        groups[bid]['fields'][link['layer']].append(k)
    unassigned=[]
    for i,x in enumerate(separated['observations']):
        bids={owners.get(k) for k in x['behind']}
        if len(bids)==1 and None not in bids:
            groups[next(iter(bids))]['observations'].append(i)
        else:
            unassigned.append(i)
    for g in groups.values():
        g['fields']=dict(g['fields'])
    return dict(groups=groups,unassigned=unassigned,unassigned_fields=sorted(set(separated['fields'])-owners.keys()))
