"""Labor 9 item handoff. Source claims are not parts, blocks or shop sizes.

Stage readers take a validated packet,
never a model response. No recognition rules or benchmark identifiers here.
"""
from copy import deepcopy
import json
import math
from pathlib import Path
import re

from . import lab
from . import assumptions as assumption_rules
from .concepts import projection
from .lab import require, snapshot_digest as digest

from . import scenario_router
from . import source_requirements

LEGACY_VERSION = 'labor9.understanding.v1'
ROUTED_VERSION = 'labor9.understanding.v2'
VERSION = 'labor9.understanding.v3'
STAGES = ('front','blocks','geometry')


def _views(raw,analysis,meta):
    roles=analysis.get('review',{}).get('roles',{}) if 'layers' in analysis else {}
    # Measured projection assignments can supersede the initial review.
    # Keep legacy component identifiers out of the projection vocabulary.
    resolved=analysis.get('resolution',{}).get('roles',{})
    roles={**roles,**{v:role for v,role in resolved.items()
                      if role in ('plan_view','section','elevation')}}
    result={}
    for row in raw['views']:
        v=row['view']
        kind=roles.get(v,projection(row['projection']))
        # Keep the independent projection and view content. Do not use content
        # alone to turn an interior, a section or a render into an exterior.
        text=row['projection'].casefold()
        axis={'plan_view':'Top view','section':'Section','elevation':'Front elevation'}.get(kind,'Other')
        if re.match(r'^(?:section|разрез|חתך)\b',text) and kind=='elevation':axis='Other'
        elif re.search(r'\b(?:room|floor) plan\b',text):axis='Room plan'
        elif re.search(r'\b(?:axonometric|isometric)\b',text):axis='Axonometric view'
        elif re.search(r'\b(?:render|rendering|perspective)\b',text):axis='Render'
        elif kind=='elevation' and not re.match(r'^front(?:al)? elevation',text):
            if re.search(r'\bside(?:/\w+)? (?:view|elevation)|сбоку|מבט צד',text):axis='Side view'
            elif re.search(r'\b(?:rear|back)(?:/[^ ]+)? (?:face|view|elevation)|сзади',text):axis='Rear view'
        content=row['content']
        label='Construction detail' if content=='Detail' else content if content in ('Exterior','Interior','Construction detail','Context') else 'Unknown'
        if axis=='Room plan':label='Context'
        elif re.search(r'\b(?:interior|internal)\b|внутренн|חלוקה פנימית',text):
            label='Interior'
        elif re.search(r'\b(?:exterior|closed (?:front|doors)|outside view)\b',text):
            label='Exterior'
        choices=analysis.get('resolution',{}).get('drawing_links',{}).get('choices',{})
        if axis=='Top view' and label=='Interior' and any(
                a['working']=='interior_elevation' and a['details'].get('view')==v for a in choices.values()):
            axis='Front elevation'
        result[v]=dict(projection=axis,content=label,description=content,
                       source_projection=row['projection'],frame=meta['crop_frames'][v])
    return result


def _legacy_layers(raw,z,pages):
    """Translate the previous wall-profile result, retaining furniture vs host."""
    e=z['effective']
    permitted={'wall':e['wall_cladding'],'cabinet':e['cabinet'],'door_cladding':e['clad_existing_door']}
    # A role can describe several regions. Only singleton roles can own a
    # dimension or finish individually. Require distinct physical evidence
    # before multiplying units from repeated descriptions of the same role.
    approved=set()
    members={}
    regions={el['id']:el['regions'] for el in raw['elements']}
    def separate(a,b):
        return any(x['view']==y['view'] and
                   any(x['box'][i+2]<=y['box'][i] or y['box'][i+2]<=x['box'][i]
                       for i in (0,1)) for x in regions[a] for y in regions[b])
    for role,ok in permitted.items():
        if not ok:continue
        matches=[k for k,w in z['source_scope'].items() if w==role]
        if len(matches)==1:members[role]=matches[0]
        approved.update(k for k in matches if all(separate(k,j) for j in matches if j!=k))
    physical={};obs={};claims={}
    for el in raw['elements']:
        k=el['id'];role=z['source_scope'][k];links=[]
        for j,region in enumerate(el['regions']):
            oid=f'{k}.{j}'
            obs[oid]=dict(region,kind='model_region',unit='relative_1000',page=pages[region['view']])
            links.append(oid)
        if k in approved:
            physical[k]=dict(role=role,parent=None,attributes=[],observations=links)
            scope='make'
        elif role in ('cabinet_finish','wall_detail'):scope='attribute_only'
        elif role in ('host','context','excluded'):scope=role
        else:scope='review'
        parent=members.get({'cabinet_finish':'cabinet','wall_detail':'wall'}.get(role))
        claims[k]=dict(scope=scope,parent=parent,observations=links)
    return dict(source_claims=claims,physical_elements=physical,observations=obs),members


def _elements(raw,z,layers):
    claims=layers['source_claims'];physical=layers['physical_elements']
    result={}
    for el in raw['elements']:
        k=el['id'];c=claims[k];a=physical.get(k,{})
        decision=z.get('element_decisions',{}).get(k,{})
        seen=layers.get('observed_elements',{}).get(k,{})
        registered=k in physical
        result[k]=dict(scope='make' if registered else c['scope'],
            parent=a.get('parent',c.get('parent')),role=a.get('role') or seen.get('role'),
            existence='confirmed' if registered else decision.get('existence','review'),
            purpose='confirmed' if registered else decision.get('purpose','review'),
            observations=a.get('observations',c['observations']),source_observations=c['observations'],
            attributes=a.get('attributes',[]),possible_same_as=decision.get('possible_same_as',[]),
            evidence=decision.get('evidence',{}),declared=decision.get('declared',[]),
            proposal={field:el[field] for field in ('name','source_name','kind','scope','evidence','parent','typed','quantity','front_refs','material') if field in el})
        if c.get('host'):
            result[k]['host']=c['host']
    for k,a in physical.items():
        if k not in result:
            result[k]=dict(scope='make',parent=a.get('parent'),role=a['role'],existence='confirmed',
                purpose='review' if a.get('quantity_status')=='visible_faces_only' else 'confirmed',
                observations=a['observations'],source_observations=[],attributes=a.get('attributes',[]),
                possible_same_as=[],evidence=dict(origin=a['origin']),declared=[],proposal=None)
    for k,obj in result.items():
        row=physical.get(k,{})
        obj['quantity_status']=row.get('quantity_status')
        obj['cells']=row.get('cells',[])
    # An attribute absorbed into its own parent cannot compete with that
    # parent as a second physical object. Preserve the original match for audit.
    for eid,obj in result.items():
        peers=obj['possible_same_as']
        obj['overlap_evidence']=peers
        obj['possible_same_as']=[k for k in peers if obj['scope'] in ('make','review','uncertain')
            and result[k]['scope'] in ('make','review','uncertain')]
    return result


def _dimensions(e,members,legacy):
    indexed=e.get('dimension_sources',{})
    if legacy:
        indexed={'explicit':{f'{owner}.{role}':dict(row,owner=owner,role=role,status='confirmed')
                 for owner,fields in e['dimensions'].items() for role,row in fields.items()}}
    out={}
    for origin in ('explicit','geometry','assumption'):
        for k,row in indexed.get(origin,{}).items():
            require(k not in out,'duplicate size target')
            bound={} if legacy else e['dimensions'].get(k,{})
            owner=bound.get('owner') or row.get('owner')
            if not owner:
                owner=max((s for s in members if k.startswith(s+'.')),key=len,default=None)
            out[k]=dict(row,origin=origin,element=members.get(owner),owner=owner,
                        role=bound.get('role') or row.get('role') or k)
    return out


def _requirements(raw,z,legacy):
    rows={}
    for decision in z['original_requirements']:
        idx=decision['index']-int(legacy)
        require(0<=idx<len(raw['requirements']) and idx not in rows,'requirement index')
        src=raw['requirements'][idx]
        owner=decision.get('element',decision.get('original_owner'))
        require(owner==src['element'],'requirement owner mismatch')
        rows[idx]=dict(id=f'R{idx+1}',element=None if owner=='?' else owner,
            text=src['requirement'],evidence=src['evidence'],
            status=decision.get('status',decision.get('state')),resolution=decision)
    require(len(rows)==len(raw['requirements']),'missing requirement')
    return [rows[k] for k in sorted(rows)]


def _compile(pack,meta,raw,analysis,request_hash):
    lab.validate(raw,pack['evidence'])
    ev=pack['evidence'];z=analysis.get('resolution',analysis)
    require(z['source']==digest(pack)==meta['package_sha256'] and z['input_hash']==digest(raw),
            'stale package or answer')
    require(all(analysis[k]['source']==z['source'] and analysis[k]['item']==ev['item']
                for k in ('spatial','boundaries')),'foreign geometry evidence')
    e=z['effective']
    pages={v['view']:v['page'] for v in ev['views']}
    legacy='resolution' not in analysis
    if legacy:
        layers,members=_legacy_layers(raw,z,pages)
    else:
        layers=analysis['layers'];members=e['elements']
        require(layers['item']==ev['item'] and layers['quantity']==ev['quantity'],'wrong item')
    require(set(pages)==set(meta['crop_frames']) and ev['item']==meta['object'],'wrong view scope')
    views=_views(raw,analysis,meta)
    for v in views:views[v]['page']=pages[v]
    links=z.get('drawing_links',{})
    for link in links.get('registrations',[]):
        for v in link['views']:
            views[v]['registration']=link
            if link.get('method')=='multiple_orthographic_runs' and views[v]['content']=='Unknown':
                views[v]['content']='Registered plan' if views[v]['projection']=='Top view' else 'Registered elevation'
            if (views[v]['content']=='Unknown' and views[v]['projection']=='Front elevation'
                    and any(a['basis']=='repeated_full_height_boundaries' and a['details'].get('view')==v
                            for a in links['choices'].values())):
                views[v]['content']='Exterior'
    for v in links.get('perspectives',{}):
        views[v]['content']='Assembly overview'
    elements=_elements(raw,z,layers)
    proposals={m['id']:m for m in raw['measurements']}
    readings={mid:dict(views=vs,literal=t,source_mm=mm,box=box,unit='relative_1000',
                       lane=lane,source_id=meta['measurement_ids'][mid],proposal=proposals[mid],
                       decision=z['measurements'][mid])
              for mid,vs,t,mm,box,lane in ev['readings']}
    require(readings.keys()==z['measurements'].keys(),'reading loss')
    dims=_dimensions(e,members,legacy)
    notes=ev['sheet_text']+meta.get('local_notes',[])
    bodies=[(eid,row) for eid,row in elements.items()
            if row['scope']=='make' and not row['parent'] and not row['possible_same_as']
            and (row.get('proposal') or {}).get('typed')
            and (row.get('role') or '').partition('.')[0] in ('cabinet','wardrobe','storage','base','upper')]
    if len(bodies)==1 and meta.get('depth_notes'):
        from .measured_case import depth_note
        eid,body=bodies[0]
        candidates=list(dict.fromkeys(notes+meta['depth_notes']))
        depth=depth_note(candidates,{pages[layers['observations'][o]['view']] for o in body['source_observations']})
        if (depth and not any(d['axis']=='depth' for d in body['declared'])
                and not any(d['element']==eid and d['role']=='depth' for d in dims.values())):
            notes=candidates
            dims[body['role']+'.depth']=dict(element=eid,owner=body['role'],role='depth',
                origin='explicit',status='confirmed',method='cabinet_depth_note',mm=depth['value_mm'],
                includes_fronts=depth['includes_fronts'], refs=[s['source_id'].split(':')[0] for s in depth['sources']])
    if legacy:
        for d in dims.values():
            group=sorted(k for k,a in layers['physical_elements'].items() if a['role']==d['owner'])
            if len(group)>1:d['group_refs']=group
    req=_requirements(raw,z,legacy)
    # The original owner remains auditable even when one statement covers
    # several components. Link only components cited by the requirement.
    components={}
    for key,obj in elements.items():
        origin=obj['evidence'].get('origin')
        if isinstance(origin,dict) and origin.get('source_claim'):
            components.setdefault(origin['source_claim'],{})[key]=set(origin['refs'])
    for row in req:
        if row['element'] not in components:continue
        refs=set(re.findall(r'\bSF\d+\b',row['evidence']))
        matched=[key for key,anchors in components[row['element']].items() if refs & anchors]
        if matched:row['component_refs']=matched
        if elements[row['element']]['scope']=='composite_source' and not matched:
            row['status']='review'
    sources=e.get('dimension_sources',{})
    review={} if legacy else analysis['review']
    pending=dict(missing=e.get('missing',[]),unresolved=e.get('unresolved',z.get('review',[])),
        nominal=sources.get('pending_nominal',{}),counts=sources.get('pending_count',[]),
        claims=[k for k,r in elements.items() if r['scope'] in ('review','uncertain') or r['possible_same_as']],
        readings=[k for k,r in readings.items() if r['decision']['status'] in ('conflicting','unresolved','withheld','split')],
        requirements=[r['id'] for r in req if r['status'] in ('review','evidence_only')],
        measurements=[k for k,r in dims.items() if r['status'] not in ('confirmed','derived')],
        unresolved_identity=e.get('pending_elements',{}),
        unclassified_content=[v for v,row in views.items() if row['content']=='Unknown'],
        uncertainties=raw['uncertainties'],views=[v for v,row in views.items() if row['projection']=='Other'])
    # Readiness describes continued analysis only. No ungrounded nominal sizes.
    assumptions=sources.get('assumption',{})
    packet=dict(version=LEGACY_VERSION,
        source=dict(document=meta['source_sha256'],run=meta['run'],item=ev['item'],
                    objects=meta.get('source_objects',[meta['object']]),package=z['source'],
                    request=request_hash,answer=z['input_hash'],analysis=digest(analysis)),
        product=dict(name=raw['product'],category=e.get('category') or raw['category'],description=raw['brief'],
                     quantity=ev['quantity'],unit_hint=ev['unit_hint'],
                     registrations=[k for k in ('assembly','casework','wall_registration','stack','wall_set')
                                    if z.get(k)]+[link['method'] for link in links.get('registrations',[])]),
        views=views,repeats=review.get('repeated',[]),observations=layers['observations'],
        elements=elements,requirements=req,readings=readings,dimensions=dims,
        attributes=dict(production=raw.get('production',[]),finish=e.get('finish',{}),features=layers.get('features',e.get('features',{})),
                        declared_items=layers.get('declared_items',{}),profiles=layers.get('profile_notes',[]),
                        source_facts=e.get('source_facts',{}),cabinet_profile=e.get('cabinet_profile')),
        evidence=dict(labels=ev['labels'],sheet_text=notes,context=ev.get('sheet_context',[]),
                      images={m['view']:m['sha256'] for m in pack['media']}),
        spatial={k:v for k,v in analysis['spatial'].items() if k not in ('ready_for_blocks','release_to_estimate')},
        boundaries={k:v for k,v in analysis['boundaries'].items() if k not in ('ready_for_blocks','release_to_estimate')},
        relationships=dict(faces=layers.get('face_relationships',[]),shared=layers.get('shared_references',[]),
                           scope=layers.get('scope_assessment',{}),candidates=e.get('pending_elements',{})),
        pending=pending,assumptions=assumptions,
        # This is a routing status, not fabrication approval. Pending work is
        # explicit even when no numerical assumption has yet been selected.
        readiness='ready_with_assumptions' if assumptions or any(pending.values()) else 'ready')
    packet['assumptions']={}
    packet['sha256']=digest(packet)
    return finalize(with_assumptions(packet,pack))


def with_assumptions(packet,package=None):
    """Enrich an immutable, validated input, leaving original evidence and decisions intact."""
    validate(packet)
    if package is not None:
        require(digest(package)==packet['source']['package'],'different evidence package')
    result=deepcopy(packet)
    decisions=assumption_rules.resolve(packet,package)
    if packet['assumptions']:
        require(decisions==packet['assumptions'],'different assumptions on replay')
    result['assumptions']=decisions
    result['readiness']='ready_with_assumptions' if decisions or any(packet['pending'].values()) else 'ready'
    result.pop('sha256')
    result['sha256']=digest(result)
    return validate(result)


def _contract_fields(packet,*,project=None):
    routing=scenario_router.select(packet,legacy=packet.get('version')==ROUTED_VERSION,project=project)
    clauses=source_requirements.extract(packet,routing)
    pending=dict(routing=sorted(routing['pending']),
                 source_requirements=sorted(k for k,r in clauses.items() if r['status']=='review'))
    return routing,clauses,pending


def finalize(packet):
    """Upgrade a verified local snapshot without interpreting images or running a consumer.

    requirements are original claims. source_requirements are source selectors.
    Only routing.scenarios selects downstream paths. Dimensions, topology,
    observations, candidate counts and assumptions retain their evidence status.
    """
    validate(packet)
    result=deepcopy(packet)
    if result['version']==VERSION:
        return result
    result['version']=VERSION
    # These inventories have no semantic order. A canonical JSON reload changes
    # insertion order of the original maps, not the underlying evidence.
    for key in ('claims','measurements','readings','unclassified_content','views'):
        result['pending'][key]=sorted(result['pending'][key])
    result['routing'],result['source_requirements'],pending=_contract_fields(result)
    result['pending'].update(pending)
    if any(pending.values()):
        result['readiness']='ready_with_assumptions'
    result.pop('sha256')
    result['sha256']=digest(result)
    return validate(result)


def validate(packet):
    require(packet['version'] in (LEGACY_VERSION,ROUTED_VERSION,VERSION),'unknown contract')
    source=packet['source'];views=packet['views'];elements=packet['elements']
    obs=packet['observations'];readings=packet['readings'];dims=packet['dimensions']
    require(views and views.keys()==packet['evidence']['images'].keys(),'missing view')
    require(packet['readiness']==('ready_with_assumptions' if packet['assumptions'] or
            any(packet['pending'].values()) else 'ready'),'incorrect readiness')
    for v in ('document','request','answer','package','analysis'):
        require(re.fullmatch('[0-9a-f]{64}',source[v]),'missing source digest')
    for section in ('boundaries','spatial'):
        require(packet[section]['source']==source['package'] and packet[section]['item']==source['item'],
                'foreign structure')
    for pair in packet['repeats']:
        require(set(pair['views'])<=views.keys(),'foreign repeat')
    for ref,v,*_ in packet['evidence']['labels']:
        require(v in views,'foreign label')
    for row in obs.values():
        require(row['view'] in views and views[row['view']]['page']==row['page'],'foreign observation')
    for eid,row in elements.items():
        require(all(k in obs for k in row['observations']+row['source_observations']),'dangling observation')
        require(all(k in elements and k!=eid for k in row['possible_same_as']),'bad duplicate link')
        if row.get('quantity_status') in ('visible_faces_only','measured_with_faces'):
            cells=row['cells']
            key=row['role']+'.count'
            choices=packet['attributes']['features']['drawing_links']['choices']
            require(cells and len(cells)==choices.get(key,{}).get('working'),'face count differs from visible grid')
            if packet['assumptions']:
                require(len(cells)==packet['assumptions'].get(key,{}).get('working'),'inconsistent face assumption')
            require(len({(c['view'],tuple(c['box'])) for c in cells})==len(cells),'repeated face')
            for cell in cells:
                require(cell['view'] in views and cell['height_ref'] in dims,'unbound face height or view')
                if row['role']=='closure':
                    owner=elements.get(cell.get('owner_id'),{})
                    require(owner.get('scope')=='make' and owner.get('role')==cell['owner']
                            and cell['owner_id']!=eid and cell['not_extra_board'],'invalid edge owner')
                    require(cell['chain_refs'] and set(cell['chain_refs'])<=readings.keys()
                            and all(readings[mid]['source_mm']==cell['width_mm'] for mid in cell['chain_refs']),
                            'invalid edge width source')
        k=row['parent'];seen={eid}
        while k:
            require(k in elements and k not in seen,'invalid parent or cycle')
            seen.add(k);k=elements[k]['parent']
    require(all(x['element'] is None or x['element'] in elements for x in packet['requirements']),
            'orphan requirement')
    for row in packet['requirements']:
        for k in row.get('component_refs',[]):
            require(k in elements and elements[k]['scope']=='make' and
                    elements[k]['evidence']['origin']['source_claim']==row['element'],'foreign component')
    for mid,row in readings.items():
        require(row['proposal']['id']==mid and (row['proposal']['element']=='?' or
                row['proposal']['element'] in elements),'foreign measurement proposal')
        require(row['views'] and set(row['views'])<=views.keys(),'orphan reading')
    refs=set(readings)|set(views)|{x[0] for x in packet['evidence']['labels']}
    refs.update('sheet.'+str(i) for i in range(len(packet['evidence']['sheet_text'])))
    for obj in elements.values():
        for note in obj['declared']:
            require(note['refs'] and set(note['refs'])<=readings.keys(),'unbound declared size')
    for k,d in dims.items():
        require(d['element'] is None or d['element'] in elements,'orphan size')
        if 'group_refs' in d:
            require(d['element'] is None and len(set(d['group_refs']))>1 and
                    d['group_refs']==sorted(i for i,e in elements.items()
                                            if e['scope']=='make' and e['role']==d['owner']),
                    'ambiguous size group')
        require(d['origin'] in ('explicit','geometry','assumption') and
                math.isfinite(d['mm']) and d['mm']>0,'invalid dimension')
        require(d['refs'] and all(q in refs or q in dims and q!=k for q in d['refs']),'missing dimension source')
        require(d['origin']!='assumption' or d['status']!='confirmed','assumption as fact')
    assumption_rules.validate(packet)
    if packet['version']!=LEGACY_VERSION:
        routing,clauses,open_items=_contract_fields(packet)
        require(packet.get('routing')==routing,'scenario ownership or basis mismatch')
        require(packet.get('source_requirements')==clauses,'source requirement mismatch')
        require(all(packet['pending'].get(k)==v for k,v in open_items.items()),'missing pending items')
    else:
        require('routing' not in packet and 'source_requirements' not in packet,'unversioned routing')
    require(digest({k:v for k,v in packet.items() if k!='sha256'})==packet['sha256'],'modified packet')
    return packet


def stage_input(packet,stage):
    """Project a validated item. The caller resolves image references from the pinned package."""
    validate(packet)
    require(stage in STAGES,'unknown stage')
    shared=('version','source','product','readiness','pending','assumptions','elements','views',
            'observations','requirements','attributes','evidence','repeats')
    if packet['version']!=LEGACY_VERSION:
        shared+=('routing','source_requirements')
    out={k:packet[k] for k in shared}
    out['stage']=stage
    # Keep working scenarios separate from facts and scoped to their consumers.
    out['assumptions']={k:r for k,r in packet['assumptions'].items() if stage in r['affects']}
    out['working_values']={k:r['working'] for k,r in out['assumptions'].items()}
    out['packet_sha256']=packet['sha256']
    out['dimension_index']={k:dict(element=d['element'],role=d['role'],status=d['status'],origin=d['origin'])
                            for k,d in packet['dimensions'].items()}
    elements=packet['elements']
    out['scope']={kind:[eid for eid,e in elements.items() if e['scope']==kind]
                  for kind in sorted({e['scope'] for e in elements.values()})}
    if stage=='front':
        out['islands']={k:v['projection'] for k,v in packet['views'].items()}
        out['view_content']={k:v['content'] for k,v in packet['views'].items()}
        elevations={v for v,p in out['islands'].items() if p in ('Front elevation','Rear view','Side view')}
        out['front_regions']={k:[oid for oid in r['observations'] if packet['observations'][oid]['view'] in elevations]
            for k,r in elements.items() if r['scope'] in ('make','review','uncertain') and r['existence']=='confirmed'}
        out['face_relationships']=packet['relationships']['faces']
        out['projection_intervals']=packet['spatial'].get('projection_intervals',{})
        out['vertical_bands']=packet['spatial'].get('vertical_bands',{})
    if stage=='blocks':
        out['relationships']=packet['relationships']
        out['view_content']={k:v['content'] for k,v in packet['views'].items()}
        out['spatial']=packet['spatial']
        out['root_elements']=[k for k,r in elements.items() if r['scope']=='make'
                                    and r.get('quantity_status')!='visible_faces_only'
                                    and not r['evidence'].get('assembly_feature')
                                    and not r['parent'] and not r['possible_same_as']]
    if stage=='geometry':
        out['spatial']=packet['spatial']
        out['boundaries']=packet['boundaries']
        out['readings']=packet['readings']
        out['dimensions']=packet['dimensions']
        out['confirmed_bindings']=[k for k,d in packet['dimensions'].items()
            if d['origin']=='explicit' and d['status']=='confirmed' and d['element'] and
            elements[d['element']]['scope']=='make' and not elements[d['element']]['possible_same_as']
            and all(ref not in packet['pending']['readings'] for ref in d['refs'])]
    return deepcopy(out)
