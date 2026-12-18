"""Summarise field layers and trace visible Understanding elements through Front."""
from collections import defaultdict
from .projection import pixels
from .enrichment import NICHES,SHELVES,FACES,inside,centre
from ..routing_evidence import kind
from .layers import covers,assembly


def classify(data,fields,placements,details):
    content=dict(data['view_content'])
    layers={}
    for fid,f in fields.items():
        source=f['sources'][0][0]
        layer=f['content']
        if f['status']=='internal' or source=='labelled_inside':
            layer='Interior'
        elif layer=='Unknown':
            if f['role'] in ('fixed_panel','unresolved_front','door','drawer'):
                layer='Exterior'
        layers[fid]=layer
    # A registered inside drawer may bridge several leaves. It must not
    # prevent the visible grid from closing, or add a second exterior layer.
    for fid,f in fields.items():
        if f['role']!='drawer' or fid not in placements or f['content']!='Unknown':
            continue
        box=placements[fid]
        parent=assembly(data,f['owner'])
        leaves={k:placements[k] for k,o in fields.items()
                if o['view']==f['view'] and o['role'] in ('door','unresolved_front')
                and layers[k]=='Exterior' and k in placements and o['status']!='conflict'
                and assembly(data,o['owner'])==parent}
        if covers(box,leaves):
            layers[fid]='Interior'
    for v,prior in content.items():
        if prior!='Unknown':
            continue
        found={layers[k] for k,f in fields.items() if f['view']==v}
        if any(d['view']==v and d['role']=='drawer' for d in details):
            found.add('Exterior')
        if 'Exterior' in found:
            content[v]='Mixed' if 'Interior' in found else 'Exterior'
        elif 'Interior' in found:
            content[v]='Interior'
    return content,layers


def audit(data,fields,placements,details,frames,scanned):
    refs=defaultdict(list)
    for key,f in fields.items():
        refs[f['owner']].append(key)
        for src in f['sources']:
            if src[0] in ('registered_row','labelled_in_bay') and src[1]!=f['owner']:
                refs[src[1]].append(key)
    result={}
    skipped={v for pair in data['repeats'] for v in pair['views'][1:]}
    for k in sorted(data['scope'].get('make',())):
        e=data['elements'][k]
        if kind(e) not in FACES|NICHES|SHELVES|{'cabinet','base','case','storage','wardrobe','dresser','equipment_bay'}:
            continue
        ids=refs[k]
        matches=[i for i,d in enumerate(details) if d['owner']==k and d.get('status')!='review']
        located={fields[i]['view'] for i in ids if i in placements}|{details[i]['view'] for i in matches}
        extra=[o for i in matches for o in details[i].get('appearances',())]
        located.update(o['view'] for o in extra)
        expected={data['observations'][i]['view'] for i in data['front_regions'].get(k,())}
        expected-=skipped
        attached={i for i in data['elements'] if data['elements'][i]['parent']==k}
        children={fields[i]['view'] for j in attached for i in refs[j] if i in placements}
        traced={v for v,r in scanned.items() if k in r.get('envelopes',{})}
        covered=located|children|traced
        missing=sorted(expected-covered)
        unbound=[]
        caps={c['ref'] for c in e['evidence'].get('captions',[]) if c.get('placement')=='inside'}
        if kind(e) in ('drawers','drawer set','shelves','pullout','steel_shelves'):
            for ref,v,b,_ in data['evidence']['labels']:
                if ref not in caps or v not in frames or v in skipped:
                    continue
                z=pixels(frames[v],b,'relative_1000')
                if z and not any(ref in a['refs'] for a in extra) and not any(ref in details[i]['refs'] for i in matches) and not any(
                    i in placements and fields[i]['view']==v and inside(placements[i],*centre(z)) for i in ids):
                    unbound.append(ref)
        status='missing'
        if covered:
            status='partial' if missing or unbound else ('mapped' if located else 'children' if children else 'outline')
        result[k]=dict(status=status,role=e['role'],field_refs=ids,detail_refs=matches,
                       missing_views=missing,unbound_labels=sorted(unbound))
    return result


def scope_audit(data,front,blocks):
    """Trace manufacturing scope. Separate undecided claims from lost assignments
    and incomplete visual coverage. A feature need not have a facade of its own.
    """
    routing=data['routing']
    routed=set(routing['feature_links'])
    for path in routing['scenarios'].values():
        routed.update(path['roots'])
        routed.update(path['members'])
    assigned=defaultdict(list)
    for bid,b in blocks.items():
        for key in b['roots']+b['members']+b['feature_refs']:
            assigned[key].append(bid)
    item_scope={k for zone in routing['item_zones'] for k in zone['elements']}
    undecided=[]
    gaps=[]
    visual={}
    for k,e in sorted(data['elements'].items()):
        if e['scope']!='make':
            if e['scope'] in ('review','uncertain') and (e.get('proposal') or {}).get('scope')=='make':
                undecided.append(k)
            continue
        trace=front['transfer'].get(k)
        if trace and trace['status'] in ('partial','missing','outline'):
            visual[k]=trace['status']
        if k in item_scope or e.get('quantity_status')=='visible_faces_only':
            continue
        if k not in routed:
            gaps.append(dict(element=k,stage='router',reason=routing['pending'].get(k,'missing_route')))
            continue
        if not assigned[k]:
            gaps.append(dict(element=k,stage='blocks',reason='missing_assignment'))
            continue
        # A panel region or a door facing needs its own visible field.
        # An assembly may instead be represented by an envelope or its children.
        if kind(e) in ('wall','cladding','door_cladding'):
            ids={fid for fid,f in front['fields'].items() if f['owner']==k
                 and fid in front['placements'] and f['status']!='conflict'}
            if not ids:
                gaps.append(dict(element=k,stage='front',reason='missing_surface'))
            elif not ids.issubset({fid for bid in assigned[k] for fid in blocks[bid]['field_refs']}):
                gaps.append(dict(element=k,stage='blocks',reason='untransferred_surface'))
    return dict(unresolved_claims=undecided,gaps=gaps,visual_limits=visual,
                without_outline=sorted(bid for bid,b in blocks.items() if not b['outlines']))
