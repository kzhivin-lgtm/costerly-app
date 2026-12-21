"""Provisional production groups. A visual field, zone or view is never
itself a production unit. No dimensions, stock or installation costs here.
"""
from collections import defaultdict

from ..lab import require, snapshot_digest as digest
from ..routing_evidence import kind
from .projection import pixels


def partitions(family,path,data):
    roots=sorted(path['roots'])
    if family=='wall_panels':
        if roots or path['assumption_refs']:
            yield roots,'panel_kit' if roots else 'conditional_panel_kit'
        return
    # Registered independent runs stay distinct. A count of fronts does
    # not establish the interior partitions of either run.
    for k in roots:
        role=data['elements'][k]['role']
        zone=data['spatial']['zones'].get(role,{})
        if family=='wardrobe':
            basis='wardrobe_kit'
        elif family=='hanging_shelf':
            basis='shelf_kit'
        elif family=='kitchen':
            basis='cabinet_run'
        elif family=='display_cabinet':
            basis='display_section'
        elif zone.get('elevation') and zone.get('plan'):
            basis='registered_run'
        else:
            basis='independent_root'
        yield [k],basis


def tiled_extent(boxes):
    """A tight grid only. Never bridge gaps by taking the bounding box of loose faces."""
    if not boxes:
        return
    left,top,right,bottom=zip(*boxes)
    box=[min(left),min(top),max(right),max(bottom)]
    if any(max(l,x)<min(r,z) and max(t,y)<min(b,h)
           for i,(l,t,r,b) in enumerate(boxes) for x,y,z,h in boxes[:i]):
        return
    if abs(sum((r-l)*(b-t) for l,t,r,b in boxes)-(box[2]-box[0])*(box[3]-box[1]))<.01:
        return box


def outlines(data,front,block):
    """Keep plan, measured contour and visible facade extents in their own frames."""
    result={}
    by_view=defaultdict(list)
    for key in block['field_refs']:
        f=front['fields'][key]
        if key in front['placements'] and front['layers'][key]=='Exterior' and f['status']!='conflict':
            by_view[f['view']].append(key)

    def panel_regions(v,ids):
        return dict(regions=[front['placements'][k] for k in ids],
                    basis='separate_panel_regions',unit='package_pixels',field_refs=ids,
                    access_refs=[i for i,r in enumerate(front['overlaps'])
                                 if r['view']==v and set(r['hosts']).intersection(ids)])

    if len(block['roots'])!=1:
        # Separate panel zones share a kit, never paint over a door or gap.
        if block['basis']=='panel_kit':
            for v,ids in by_view.items():
                owners=sorted({front['fields'][k]['owner'] for k in ids})
                result[v]=dict(panel_regions(v,ids),owners=owners)
        return result
    root,=block['roots']
    role=data['elements'][root]['role']
    links=data['attributes']['features'].get('drawing_links',{})
    for run in links.get('registered_runs',()):
        if run['eid']!=root or run['role']!=role:
            continue
        plans=[v for v,axis,k,lo,hi,refs in links.get('plan_axes',())
               if k==role and axis==run['axis'] and run['box'][0 if axis=='x' else 1::2]==[lo,hi]]
        if len(plans)==1 and front['view_roles'].get(plans[0])=='Top view':
            result[plans[0]]=dict(box=run['box'],basis='registered_plan',unit='package_pixels',owner=root)
    for v,k in block['outline_refs']:
        if k==root:
            result[v]=dict(front['raster_checks'][v]['envelopes'][k],owner=k)
    # A registered body is different from the outline of a single door.
    # Keep disjoint registered bands separate, even on the same elevation.
    if kind(data['elements'][root]) in ('wardrobe','storage','cabinet','equipment_bay','library','upper','case','base','shelving'):
        bands=defaultdict(list)
        for oid in data['elements'][root]['observations']:
            o=data['observations'][oid]
            v=o['view']
            if v in result or v not in front['frames']:
                continue
            if o['kind']!='registered_bounds' and not (
                    o['kind']=='model_region' and data['elements'][root]['evidence'].get('direct_scope')
                    and data['elements'][root]['evidence'].get('assigned_axis')):
                continue
            z=pixels(front['frames'][v],o.get('box'),o['unit'])
            if z and z not in bands[v]:
                bands[v].append(z)
        for v,parts in bands.items():
            result[v]=dict(owner=root,basis='registered_elevation',unit='package_pixels',
                           **({'box':parts[0]} if len(parts)==1 else {'regions':parts}))
    strips={}
    for e in data['elements'].values():
        if e['scope']!='make' or links.get('components',{}).get(e['role'],{}).get('kind')!='edge_faces':
            continue
        for ref in e['observations']:
            o=data['observations'][ref]
            if o['kind']=='registered_bounds' and o['unit']=='package_pixels':
                strips[ref]=o
    for v,ids in by_view.items():
        if v in result:
            continue
        if len(ids)==1 and kind(data['elements'][root]) not in ('door','door_cladding','wall','cladding'):
            continue
        box=tiled_extent([front['placements'][i] for i in ids])
        if not box:
            if kind(data['elements'][root]) in ('wall','cladding') and any(
                    r['view']==v and set(r['hosts']).intersection(ids) for r in front['overlaps']):
                result[v]=dict(panel_regions(v,ids),owner=root)
            continue
        edges=[]
        for side in (0,2):
            matches=[(key,o['box']) for key,o in strips.items() if o['view']==v
                     and o['box'][1::2]==box[1::2] and o['box'][2-side]==box[side]]
            if len(matches)==1:
                key,strip=matches[0]
                box[side]=strip[side]
                edges.append(key)
        result[v]=dict(box=box,basis='visible_grid',unit='package_pixels',field_refs=ids,
                       edge_refs=edges,owner=root)
    return result


def build(data,front):
    require(data['stage']=='blocks' and data['packet_sha256']==front['input'],'foreign front')
    routing=data['routing']
    require(front['route']==digest(routing) and front['project']==digest(data['project_type']),
            'project or route changed')
    require(digest({k:v for k,v in front.items() if k!='sha256'})==front['sha256'],'altered front')
    elements=data['elements']
    eligible=set(data['root_elements'])
    paths=routing['scenarios']
    blocks={}
    owner={}
    family_ids=defaultdict(list)
    pending=[]
    for family,path in sorted(paths.items()):
        for roots,basis in partitions(family,path,data):
            require(set(roots)<=eligible and not set(roots)&owner.keys(),'unsafe root assignment')
            bid=family+'.'+str(len(family_ids[family])+1)
            family_ids[family].append(bid)
            members=[k for k,v in sorted(path['members'].items()) if v in roots]
            blocks[bid]=dict(family=family,basis=basis,roots=roots,members=members,
                status='conditional' if not roots else 'candidate',field_refs=[],feature_refs=[],
                scope_refs=[],zone_refs=[i for i,z in enumerate(path['zones']) if z['root'] in roots])
            for k in roots+members:
                require(k not in owner and elements[k]['scope']=='make','duplicate or excluded element')
                owner[k]=bid
            if family in ('kitchen','display_cabinet'):
                pending.append(dict(block=bid,reason='module_divisions_unverified'))
    # Link a field through a registered parent. Visible-only children can
    # contribute observations, never additional roots or material quantities.
    outside=[]
    surfaces={}
    for k,link in routing['feature_links'].items():
        if link['status']=='linked':
            targets={owner[r] for r in link['root_refs'] if r in owner}
            if len(targets)==1:
                surfaces[k]=next(iter(targets))
    for fid,f in front['fields'].items():
        k=f['owner']
        bid=owner.get(k) or owner.get(elements[k]['parent']) or surfaces.get(k)
        if bid:
            blocks[bid]['field_refs'].append(fid)
        else:
            outside.append(fid)
    # Route non-field observations once, using the same root/member ownership as fields.
    for row in front.get("independent",{}).get("observations",()):
        if row["status"]!="component":
            continue
        key = row["owner"]
        registration = elements[key].get("evidence",{}).get("resolution",{})
        measured_root = registration.get("bases",{}).get(str(row["index"]))
        bid = owner.get(measured_root) or owner.get(key) or owner.get(elements[key].get("parent")) or surfaces.get(key)
        if bid:
            blocks[bid].setdefault("component_refs",[]).append(row["index"])
        else:
            pending.append(dict(reason="unassigned_front_component",observation=row["index"]))
    for bid,b in blocks.items():
        b['outline_refs']=[[v,k] for v,scan in front['raster_checks'].items()
                           for k in scan.get('envelopes',{}) if owner.get(k)==bid]
        b['field_refs'].sort()
        b['outlines']=outlines(data,front,b)
        ids=set(b['field_refs'])
        b['band_refs']=[i for i,band in enumerate(front['bands'])
                        if any(fid in ids for col in band['columns'] for fid in col)]
        b['views']=sorted({front['fields'][fid]['view'] for fid in ids} |
                          {data['observations'][i]['view'] for k in b['roots']+b['members']
                           for i in elements[k]['observations']})
        b['views']=sorted(set(b['views'])|set(b['outlines']))
        if b['family']=='kitchen' and ids:
            # Distinct runs of drawers and tall fields are possible internal
            # boundaries, not proof of extra freestanding cabinets.
            visible=[front['bands'][i] for i in b['band_refs']]
            b['sections']=[dict(role=band['role'],view=band['view'],columns=band['columns'])
                           for band in visible if band['role'] in ('drawer','unresolved_front')]
        if not ids and b['roots'] and all(k in front['coverage_gaps'] for k in b['roots']):
            pending.append(dict(block=bid,reason='no_segmented_fields'))

    # An edge between touching groups cannot be awarded to both.
    uses=defaultdict(list)
    for bid,b in blocks.items():
        for v,o in b['outlines'].items():
            for ref in o.get('edge_refs',()):
                uses[ref].append((bid,v))
    for ref,claims in uses.items():
        if len(claims)>1:
            for bid,v in claims:
                blocks[bid]['outlines'].pop(v,None)
                pending.append(dict(block=bid,view=v,reason='ambiguous_edge',ref=ref))
    # One canonical record for shared features. An association with several
    # blocks is not a multiplication of quantities.
    features={}
    for k,link in sorted(routing['feature_links'].items()):
        targets={owner[r] for r in link['root_refs'] if r in owner}
        if not targets:
            targets={bid for fam in link['families'] for bid in family_ids[fam]}
        features[k]=dict(block_refs=sorted(targets),status=link['status'],basis=link['basis'])
        for bid in targets:
            blocks[bid]['feature_refs'].append(k)

    scopes={}
    for key,link in sorted(routing['scope_links'].items()):
        if 'zone' in link:
            zone=front['conditional_zones'][key]
            require(zone['element']==link['zone']['element'] and not zone['creates_unit']
                    and all(fid in outside for fid in zone['field_refs']),'conditional zone counted')
            scopes[key]=dict(zone,block_refs=[],working=link['working'],status='owner_pending')
            continue
        if link['status']!='assumed':
            continue
        bids=sorted({bid for fam in link['families'] for bid in family_ids[fam]})
        # A reviewed shelf/drawer zone may span multiple cases. Keep exact
        # owner evidence separate from the set of compatible cases.
        claim=key.partition('.')[2]
        exact={bid for bid in bids if any(front['fields'][fid]['claim']==claim
                                          for fid in blocks[bid]['field_refs'])}
        if exact:
            bids=sorted(exact)
        scopes[key]=dict(block_refs=bids,working=link['working'],status='assumed')
        for bid in bids:
            blocks[bid]['scope_refs'].append(key)
    for key in routing['pending']:
        pending.append(dict(element=key,reason=routing['pending'][key]))
    for note in data['attributes'].get('declared_items') or ():
        if isinstance(note,dict) and note.get('status')=='specified_unlocated':
            pending.append(dict(reason='specified_unlocated',description=note['description']))
    interfaces={}
    for key,zone in sorted(data['spatial']['zones'].items()):
        if zone.get('kind') in ('equipment','appliance_opening'):
            interfaces[key]=dict(scope='interface_only',supply=False)
    assigned=[fid for b in blocks.values() for fid in b['field_refs']]+outside
    require(len(assigned)==len(set(assigned)) and set(assigned)==set(front['fields']),'field loss or duplication')
    require(set(owner).isdisjoint(features),'feature counted as block')
    require(set(owner)|set(features)|set(routing['pending'])>=set(data['scope'].get('make',[])),
            'missing make element')
    # One detail may have multiple appearances. No implicit assignment of
    # an item-level fitting to the nearest cabinet or multiplication of scope.
    bindings=[]
    for idx,d in enumerate(front['details']):
        k=d['owner']
        bids=[owner[k]] if k in owner else features.get(k,{}).get('block_refs',[])
        bindings.append(dict(detail=idx,element=k,block_refs=bids,
                        status=features.get(k,{}).get('status','owned' if bids else 'unresolved')))
    # The references stay aligned with the same fields, including unassigned
    # observations. A motion choice cannot split a production group.
    require(set(front['classification'])==set(assigned),'missing field classification')
    require(len(front['detail_types'])==len(bindings),'missing detail classification')
    operations={bid:{k:{name:front['classification'][k][name] for name in
                        ('role','motion','activation','role_status','motion_status','warnings')}
                     for k in b['field_refs']} for bid,b in blocks.items()}
    from .layers import block_layers
    result=dict(layer_index=block_layers(front,blocks),operations=operations,detail_types=front['detail_types'],detail_links=bindings,transfer=front['transfer'],assumption_updates=front['assumption_updates'],interfaces=interfaces,input=front['input'],front=front['sha256'],blocks=blocks,feature_links=features,
                assumed_scope=scopes,item_zones=routing['item_zones'],unassigned_fields=outside,
                pending=pending,ready_for_fabrication=False)
    from . import contents
    result['contents']=contents.transfer(front,blocks)
    from .access import bindings
    result['overlaps']=bindings(front,blocks)
    from .coverage import scope_audit
    audit=result['scope_coverage']=scope_audit(data,front,blocks)
    for issue in audit['gaps']:
        if issue['element'] not in routing['pending']:
            pending.append(issue)
    pending.extend(dict(element=k,stage='understanding',reason='unresolved_make_claim')
                   for k in audit['unresolved_claims'])
    return dict(result,sha256=digest(result))


def bind_registered_upper(result, front, unit):
    """Claim only the free pair in a document preview. Never alter local inputs."""
    from .layers import block_layers
    from . import contents
    from .access import bindings

    blocks = result["blocks"]
    fields = unit["fields"]
    require(len(set(fields)) == 2 and set(fields) <= set(result["unassigned_fields"]),
            "fields already owned")
    index = 1
    while "cabinet."+str(index) in blocks:
        index += 1
    bid = "cabinet."+str(index)
    v = unit["view"]
    zone = "scope."+unit["fronts"]
    blocks[bid] = dict(family="cabinet", basis="registered_cross_card", status="candidate",
        roots=[], members=[], feature_refs=[], scope_refs=[zone], field_refs=fields,
        views=[v], zone_refs=[], outline_refs=[],
        band_refs=[i for i,band in enumerate(front["bands"])
                   if any(fid in fields for col in band["columns"] for fid in col)],
        outlines={v: dict(unit="package_pixels", box=unit["box"], basis="registered_elevation")})
    result["assumed_scope"][zone]["block_refs"] = [bid]
    result["unassigned_fields"] = [f for f in result["unassigned_fields"] if f not in fields]
    result["operations"][bid] = {k: {n:front["classification"][k][n] for n in
        ("role","motion","activation","role_status","motion_status","warnings")} for k in fields}
    result["layer_index"] = block_layers(front,blocks)
    result["contents"] = contents.transfer(front,blocks)
    result["overlaps"] = bindings(front,blocks)
    return bid
