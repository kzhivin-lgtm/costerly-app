"""Understanding boundary: drawing occurrences -> physical identities -> deferred parts.
Only identities may be consumed as candidate scope. Occurrences are traceable evidence;
neither the number of views nor the number of faces defines a production quantity.
"""
from . import lab
from collections import defaultdict
import re

def separate_components(resolution,ev):
    """One proposal may describe a whole and a child, or several distinct children.
    Split only roles with their own registered notes. Keep the original source claim.
    """
    e=resolution['effective'];ids=e['elements'];parents=e['parents']
    if not e.get('layout'):return
    groups=defaultdict(list)
    for role,eid in ids.items():groups[eid].append(role)
    labels={k:(v,b) for k,v,b,t in ev['labels']}
    notes=e['layout']['cabinet']['notes']
    for eid,roles in groups.items():
        if len(roles)<2:continue
        children=[r for r in roles if r in parents and parents[r] in ids]
        if len(roles)-len(children)>1:continue
        for role in children:
            refs=[q['ref'] for q in notes.get(role,[])]
            if not refs:refs=e['dimensions'].get(role+'.size',{}).get('refs',[])
            if not refs or any(k not in labels for k in refs):continue
            key=eid+'.'+role
            while key in resolution['source_scope'] or key in ids.values():key+='.'
            e.setdefault('component_sources',{})[key]=dict(source_claim=eid,refs=refs,role=role)
            ids[role]=key
        if eid not in ids.values():resolution['source_scope'][eid]='composite_source'

def component_links(claims,e,ev,occurrence):
    ids=e['elements'];parents=e['parents']
    labels={k:(v,b) for k,v,b,t in ev['labels']}
    for key,origin in e.get('component_sources',{}).items():
        anchored=[occurrence('component_label',labels[k][0],labels[k][1],'relative_1000',refs=[k])
                  for k in origin['refs']]
        for cell in origin.get('edge_fields',[]):
            anchored.append(occurrence('registered_bounds',cell['view'],cell['box'],cell['unit'],
                                       refs=cell['chain_refs']))
        claims[key]=dict(kind=origin['role'],scope='make',observations=anchored,origin=origin)
    # Resolve the parent graph once, after every child has a distinct identity.
    for role,parent in parents.items():
        if role in ids and parent in ids and ids[role]!=ids[parent]:
            claims[ids[role]]['parent']=ids[parent]

def link_features(physical,layout,ids,raw,obs,ev,review):
    """A finish annotation cannot create a second cabinet or another set of drawers."""
    cabinet=layout['cabinet']
    notes=cabinet['notes']
    by_evidence=defaultdict(set)
    for el in raw['elements']:
        for fid in re.findall(r'\bSF\d+\b',el['evidence']):
            by_evidence[fid].add(el['id'])
    def owner(refs):
        matches={eid for ref in refs for eid in by_evidence.get(ref,[]) if physical[eid]['scope']=='make'}
        return next(iter(matches)) if len(matches)==1 else None
    drawer_refs=[k for k,v,b,t in ev['labels'] if k in cabinet['refs'] and re.search('מגירות פנימיות|internal drawers',t,re.I)]
    drawer=owner(drawer_refs)
    if drawer and drawer!=ids['cabinet']:
        physical[drawer]['parent']=ids['cabinet']
        physical[drawer]['registered_role']='drawer set'
    for role,parent in [('drawer_finish',drawer),('body',ids['cabinet'])]:
        refs=[q['ref'] for q in notes.get(role,[])]
        claim=owner(refs)
        if not claim or not parent or claim==parent:continue
        original=physical[claim]
        if any(obs[k]['view']!=cabinet['view'] for k in original['observations']):continue
        if role=='drawer_finish' and not all(q['fronts']==cabinet['drawer_fronts'] for q in notes[role]):continue
        physical[parent].setdefault('attributes',[]).append(dict(role=role,refs=refs,claim=claim))
        original.update(scope='attribute_only',parent=parent)
    details=[]
    # Separate a stated profile in a plan from an unsubstantiated vertical module.
    for el in raw['elements']:
        if physical[el['id']]['scope']!='excluded_unsubstantiated':continue
        anchors=set(re.findall(r'\bSF\d+\b',el['evidence']))
        refs=[k for k,v,b,t in ev['labels'] if k in anchors and review['roles'][v]=='plan_view'
              and re.search('קשת|arc|curve',t,re.I)]
        if refs and 'battens' in ids:
            details.append(dict(feature='arched_profile_in_plan',parent=ids['battens'],refs=refs,
                                status='shape_to_verify',radius_mm=None))
    return details

def represent(pack,raw,resolution,review,scope,identity):
    ev=pack['evidence']
    lab.require(resolution['input_hash']==lab.snapshot_digest(raw) and
        resolution['source']==review['source']==lab.snapshot_digest(pack),'mismatched evidence')
    views={m['view']:m['page'] for m in pack['media']}
    repeated={pair['views'][1]:pair['views'][0] for pair in review['repeated']}
    obs={};physical={};links=defaultdict(list)
    def occurrence(kind,v,box,unit,**data):
        oid='O'+str(len(obs)+1)
        obs[oid]=dict(kind=kind,view=v,page=views[v],box=box,unit=unit,**data)
        return oid
    for el in raw['elements']:
        eid=el['id']
        for rg in el['regions']:
            v=rg['view']
            link=occurrence('model_region',v,rg['box'],'relative_1000',
                            relation=rg.get('relation','uncertain'),repeat_of_view=repeated.get(v))
            links[eid].append(link)
        physical[eid]=dict(kind=el['kind'],source_name=el.get('source_name',el['name']),scope=resolution['source_scope'][eid],
                           observations=links[eid],evidence=el['evidence'])
        if el.get('typed') and el.get('parent') not in (None,'','?'):
            field = 'host' if resolution['source_scope'].get(el['parent'])=='host' else 'parent'
            physical[eid][field]=el['parent']
    layout=resolution['effective']['layout']
    ids=resolution['effective']['elements']
    # The registered geometry wins over provisional model boxes, retained for audit.
    if layout:
        c=layout['cabinet']
        for role,boxes in [('cabinet',{c['view']:c['bounds_px']}),('library',layout['batten_bounds_px'])]:
            if role not in ids:continue
            elem=physical[ids[role]]
            elem['resolved_bounds']=[occurrence('registered_bounds',v,box,'package_pixels')
                                     for v,box in boxes.items()]
    if layout or 'drawing_links' in resolution:
        component_links(physical,resolution['effective'],ev,occurrence)
    details=link_features(physical,layout,ids,raw,obs,ev,review) if layout else []
    if 'wall_registration' in resolution:
        from .wall_zones import layer_links
        layer_links(physical,resolution['wall_registration'],occurrence)
    if 'casework' in resolution:
        from .casework_zones import layer_links as casework_links
        casework_links(physical,resolution['casework'],ids,occurrence)
    recovered={}
    wall=resolution.get('wall_set',{})
    if 'upper' in wall:
        u=wall['upper']
        obs_id=occurrence('registered_bounds',u['view'],u['box'],'page_points',refs=u['refs'])
        recovered[ids['upper']]=dict(role='upper',parent=None,attributes=[],origin='registered_fronts',observations=[obs_id])
    for role,notes in wall.get('observations',{}).items():
        obj=physical[ids[role]]
        obj['resolved_bounds']=[i for i in obj['observations'] if obs[i]['view'] in notes]
    if 'assembly' in resolution:
        for role,d in resolution['assembly']['runs'].items():
            if d.get('derived_parent'):
                obj=recovered[ids[role]]=dict(role=role,parent=None,attributes=[],origin='registered_children')
            else:obj=physical[ids[role]]
            confirmed=[occurrence('registered_bounds',d['plan'],d['box'],'page_points',refs=d['refs'])]
            if d.get('registered'):
                for row in d.get('rows',[]):
                    confirmed.append(occurrence('registered_bounds',d['elevation'],row['box'],'page_points'))
                for row in d.get('drawer_rows',[]):
                    confirmed.extend(occurrence('registered_bounds',d['elevation'],slot['box'],'page_points',
                                                refs=slot['refs']) for slot in row['positions'])
            if d.get('face'):
                confirmed.append(occurrence('registered_bounds',d['elevation'],d['face'],'page_points'))
            obj['observations' if d.get('derived_parent') else 'resolved_bounds']=confirmed
        if 'equipment' in resolution['assembly']:
            for child,parent in resolution['effective']['parents'].items():
                physical[ids[child]]['parent']=ids[parent]
    # Visible panel regions and their associations remain evidence until identity is established.
    panel={}
    for f in identity['faces']:
        if f['mark']!=ev['item']:continue
        panel[f['id']]=occurrence('wall_face',f['view'],f['box'],'page_points',labels=f['refs'],facing=f.get('facing'))
    relations=[dict(a=panel[q['a']],b=panel[q['b']],relation=q['relation'])
               for q in identity['similar_size_controls'] if q['a'] in panel and q['b'] in panel]
    run=identity['plan_repeat']
    dependencies={}
    if run['status']=='same_run':
        dependencies['cladding_run']=dict(views=run['views'],refs=run['refs'],mm=run['mm'],
                labels=run['plan_label_refs'],elevations=identity['side_elevation_links'])
    # Retain original statements separately, so a downstream consumer need not count
    # context, withheld claims or finishes as independent physical work.
    claims=physical
    physical=recovered
    if 'stack' in resolution:
        from .stacked_casework import layer_links as stack_links
        stack_links(resolution,claims,physical,occurrence)
    for eid,obj in claims.items():
        if obj['scope']!='make':continue
        role=next((k for k,v in ids.items() if v==eid),obj.get('registered_role',obj['kind']))
        physical[eid]=dict(role=role,observations=list(obj.get('resolved_bounds',obj['observations'])),
                           attributes=obj.get('attributes',[]),parent=obj.get('parent'))
        if 'origin' in obj:physical[eid]['origin']=obj['origin']
        for attr in physical[eid]['attributes']:
            if 'claim' in attr:attr['observations']=claims[attr['claim']]['observations']
    out=dict(source_claims=claims,item=ev['item'],quantity=ev['quantity'],observations=obs,physical_elements=physical,
             profile_notes=details,scope_assessment=scope['zones'],face_relationships=relations,shared_references=dependencies,
             manufacturing_parts=dict(status='deferred',parts=None),ready_for_blocks=False)
    if 'element_decisions' in resolution:
        # Preserve observations even when scope, registration or sizes are pending.
        out['observed_elements']={k:dict(info,observations=list(claims[k]['observations']))
                                  for k,info in resolution['effective']['observed_elements'].items()}
    if resolution['effective'].get('declared_items'):
        out['declared_items']=resolution['effective']['declared_items']
    if resolution.get('stack',{}).get('grid'):
        for row in resolution['stack']['rows']:
            physical[row['id']]['cells']=row['cells']
    if 'drawing_links' in resolution:
        out['features']=dict(drawing_links=resolution['drawing_links'])
        for role,cells in resolution['drawing_links'].get('cells',{}).items():
            # On a measured casework root, the grid describes its children.
            # It must not replace the identity or quantity of the case itself.
            measured = all(role+'.'+axis in resolution['effective']['dimensions'] for axis in ('width','height'))
            physical[ids[role]].update(cells=cells,quantity_status=(
                'measured_with_faces' if measured and role=='dresser' else 'visible_faces_only'))
    if wall:out['features']=resolution['effective']['features']
    if 'assembly' in resolution:
        out['pending_elements']=resolution['effective']['pending_elements']
        out['features']=resolution['effective']['features']
        for q in resolution['assembly']['proposals'].values():
            if 'quantity_status' in q and q['key'] in ids:
                physical[ids[q['key']]]['quantity_status']=q['quantity_status']
    validate(out,ev)
    return out

def validate(out,ev):
    lab.require(out['quantity']==ev['quantity'] and out['item']==ev['item'],'wrong item/quantity')
    lab.require(not out['ready_for_blocks'] and out['manufacturing_parts']==dict(status='deferred',parts=None),'parts created inside Understanding')
    views={x['view'] for x in ev['views']}
    obs=out['observations']
    lab.require(all(row['view'] in views for row in obs.values()),'foreign view')
    for k,row in out.get('observed_elements',{}).items():
        lab.require(k in out['source_claims'] and all(i in obs for i in row['observations']),
                    'orphan observation')
    for el in out['physical_elements'].values():
        lab.require(all(o in obs for o in el['observations']+el.get('resolved_bounds',[])),'unresolved observation')
        lab.require(not set(el)&{'quantity','parts','manufacturing_count'},'quantity from observations')
    for key,row in out['physical_elements'].items():
        seen={key};parent=row.get('parent')
        while parent:
            lab.require(parent in out['physical_elements'] and parent not in seen,'invalid ownership')
            seen.add(parent);parent=out['physical_elements'][parent].get('parent')
        for a in row['attributes']:
            lab.require(a.get('claim') not in out['physical_elements'] and a['observations'] and all(o in obs for o in a['observations']),'duplicated attribute')
    lab.require(all(q['scope']!='attribute_only' or q.get('parent') in out['physical_elements']
                    for q in out['source_claims'].values()),'detached attribute')
    for q in out['face_relationships']:
        lab.require(q['a']!=q['b'] and q['a'] in obs and q['b'] in obs,'broken face reference')
