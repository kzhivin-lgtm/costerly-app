"""Evidence-first fallback for individual projections, mixed objects and missing views.
The model proposes associations. The measured axis and local anchors control acceptance.
"""
import copy,re
from . import lab
from .dimension_lines import locate,chains,reconcile_print
from . import dimension_repeats
from .casework_resolution import centre
from .scope_resolution import title_lines
from .dimension_sources import record
from .concepts import OPEN_SHELF,DRAWER

TERMS={
 'drawers':DRAWER,
 'cabinet':r'ארון שירות|service cabinet|хозяйственн\w* шкаф',
 'storage':r'מזנון|sideboard|buffet|credenza|комод|тумб',
 'shelving':OPEN_SHELF+r'|ספרי+ה|bookcase|library|shelving|стеллаж|библиотек',
 'plinth':r'צוקל|plinth|toe.kick|цокол',
 'closure':r'סגירה מתחת|closure.*(window|lintel)|infill|добор',
 'outlet':r'שקעים|outlet|розет',
 'lighting':r'\bled\b|תאורה|תעלת לד|подсвет',
 'curved_end':r'דופן מתעגלת|curved (side|end)|скругл',
 'worktop':r'משטח כיור|משטח אבן|stone preparation|countertop|worktop|столешниц',
 'kitchen':r'נגרות מטבח|חלק מהמטבח|kitchen cabinetry|мебель кухни',
 'fixed':r'קבוע|fixed panel|неподвижн',
 'door':r'דלת ארון|cabinet door|дверца',
 'mitre':r'פינה גרונג|mitred|mitered|запил',
}
def has(role,t):
    term=TERMS.get(role.partition('.')[0])
    return bool(term and re.search(term,t,re.I))

REVIEW_FEATURES={
    'glass':r'זכוכית|glass|стекл',
    'perforation':r'מחורר|perforat|перфор',
    'concealed_fixing':r'התקנה מוסתרת|(?:hidden|concealed) fixing|скрыт\w* креп',
    'handle_profile':r'פרופיל ידית|handle profile|профиль.ручк',
}
def initial(pack,raw,rev):
    ev=pack['evidence']; title=' '.join(title_lines(ev))
    roles=rev['roles']
    labels=[(k,v,t) for k,v,_,t in ev['labels']]
    scope={};identities={};proposals={};pending=[]
    typed={el['id']:el for el in raw['elements'] if el.get('typed')}
    parents={}
    for e in raw['elements']:
        eid=e['id'];name=e['name'];orig=e['scope']
        if eid in typed:
            role=lab.COMPONENTS[e['kind']]+'.'+eid
            state=orig
            if orig=='make':
                node=e
                seen=set()
                while node and node['id'] not in seen and node['scope']=='make':
                    seen.add(node['id'])
                    if not node['parent']:break
                    node=typed.get(node['parent'])
                    # Attaching work to an existing opening or substrate
                    # leaves the host outside the manufacturing tree.
                    if node and node['scope']=='host':break
                else:
                    state='review'
                if state=='make':
                    identities[role]=eid
                    if e['parent'] and typed[e['parent']]['scope']=='make':
                        parents[role]=lab.COMPONENTS[typed[e['parent']]['kind']]+'.'+e['parent']
            scope[eid]=state
            proposals[eid]=dict(role=role,label=name,scope=state,typed=True,
                                views=sorted({q['view'] for q in e['regions']}),
                                references=re.findall(r'\bSF\d+\b',e['evidence']))
            continue
        anchors=[(k,v,t) for k,v,t in labels if any(q['view']==v for q in e['regions'])]
        # More specific components take precedence over names mentioning their parent.
        from .role_evidence import component_role
        role=component_role(e,ev,roles,title,has)
        state=orig
        regions={q['view'] for q in e['regions']}
        plan_only=regions and all(roles[v]=='plan_view' for v in regions)
        if orig=='make' and (eid in dict(rev['held']) or
                (plan_only and re.search(r'\b(?:upper|overhead)\b|верхн|עליונ',name+' '+e.get('kind',''),re.I))):
            state='review'
        elif orig=='make':
            types=[k for k,v,t in anchors if role and has(role,t)]
            if role and (has(role,title) or types):
                identities[role]=eid if role not in identities else None
            else:state='review'
        elif orig=='excluded' and not (role and any(has(role,t) for k,v,t in anchors)):
            state='review'
        scope[eid]=state
        proposals[eid]=dict(role=role,label=name,scope=state,views=sorted({q['view'] for q in e['regions']}),references=re.findall(r'\bSF\d+\b',e['evidence']))
    for eid,q in proposals.items():
        if q['scope']=='make' and not identities.get(q['role']):
            scope[eid]=q['scope']='review'
    identities={k:v for k,v in identities.items() if v}
    ledger={}
    for k,vs,s,mm,b,lane in ev['readings']:
        action=rev['actions'].get(k,{})
        if action.get('action')=='duplicate':row=dict(status='duplicate',source=action['source'])
        elif action.get('action')=='level':row=dict(status='confirmed',role='datum',mm=mm)
        else:row=dict(status='unresolved',reason=action.get('reason','no independent span'))
        ledger[k]=row
    notes={}
    for q in raw['measurements']:
        notes[q['id']]=dict(element=q['element'],role=q['role'],status=q['status'])
    # Retain source claims separately. A single valid phrase cannot promote the whole requirement.
    req=[]
    for i,q in enumerate(raw['requirements']):
        req.append(dict(index=i,element=q['element'],status='review',
                        review_features=[a for a,b in REVIEW_FEATURES.items() if re.search(b,q['requirement'],re.I)]))
    e=dict(item=ev['item'],quantity=ev['quantity'],source_facts=dict(item_title=list(title_lines(ev)),sheet=ev['sheet_text']),
           elements=identities,dimensions={},layout=None,parents=parents,missing=[],unresolved=pending)
    # Keep independently specified cabinets even if no grid can be resolved.
    from .front_grid import order_scope
    declarations=order_scope(e)
    if len(declarations)>1:
        e['declared_items']=declarations
        pending.extend(dict(kind='declared_item_location',description=x['description']) for x in declarations)
    from .component_routes import prepare
    routes=prepare(ev,raw,rev,proposals,pending)
    return dict(profile='general',**routes,source=lab.snapshot_digest(pack),input_hash=lab.snapshot_digest(raw),
                prior_review=lab.snapshot_digest(rev),source_scope=scope,original_requirements=req,
                effective=e,measurements=ledger,roles=roles,claims=proposals,prior=notes,ready_for_blocks=False)

def aligned_labels(view,span):
    return [(k,t) for k,(b,t) in view['labels'].items() if span['lo']<centre(b)[0]<span['hi']]

def screen_labels(views):
    """Missing local geometry weakens OCR. It never proves that a note is false."""
    screened={};weak={}
    for v,f in views.items():
        def support(b):
            l,y,x,u=b;limit=min(x-l,u-y)*1.3
            return any(l<=(a+r)/2<=x and y<=(t+b)/2<=u and .5<max(b-t,r-a)<limit
                       for a,t,r,b in f['lines']) or any(l<=xx<=x and y<=yy<=u for (xx,yy),_ in f['words'])
        bad={k for k,(b,t) in f['labels'].items() if not support(b) and
             not ('pixel_spans' in f and k in f.get('ocr_ink',()))}
        screened[v]=dict(f,labels={k:q for k,q in f['labels'].items() if k not in bad})
        weak.update({k:dict(view=v,reason='no local text strokes or text layer') for k in sorted(bad)})
    return screened,weak

def measured_spans(result,views):
    ledger=result['measurements']
    spans={};positions={}
    for v,frame in views.items():
        from .geometry_channels import by_scale
        located=by_scale(frame,locate(frame),ledger)
        printed=reconcile_print(frame,located,ledger)
        for k,segment in dimension_repeats.reconcile_intervals(frame,printed,ledger).items():
            if ledger[k]['status'] in ('duplicate','confirmed'):continue
            sig=(v,segment['axis'],segment['line'],segment['lo'],segment['hi'])
            if sig in positions:
                first=positions[sig]
                if segment['mm']==spans[first]['mm']:
                    ledger[k]=dict(status='duplicate',source=first)
                else:
                    ledger[k]=ledger[first]=dict(status='conflicting',reason='same span, different labels')
                continue
            positions[sig]=k
            spans[k]=dict(**segment,view=v,projection=result['roles'][v])
        local={k:s for k,s in spans.items() if s['view']==v}
        ledger.update(dimension_repeats.recover(frame,ledger,local,located))
        from .dimension_lines import split_compounds
        eligible={k:s for k,s in local.items() if ledger[k]['status']=='unresolved'}
        before=set(eligible)
        split_compounds(frame,eligible,ledger)
        for k in before-eligible.keys():spans.pop(k)
        spans.update(eligible)
    dimension_repeats.flatten_aliases(ledger,{k:(v,n) for v,g in views.items() for k,(_,_,n) in g['readings'].items()})
    return {k:v for k,v in spans.items() if ledger[k]["status"]!="conflicting"}

def bind_vectors(base,views):
    result=copy.deepcopy(base);e=result['effective'];ledger=result['measurements']
    views,weak=screen_labels(views)
    result['weak_ocr']=weak
    if result.get('wall_set'):
        from . import wall_ensemble
        wall_ensemble.orient(result,views)
    spans=measured_spans(result,views)
    for k,b in ledger.items():
        if b['status']=='unresolved' and k not in spans:
            b['reason']='no independent endpoints or datum'
    for eid,claim in result['claims'].items():
        claim['weak_labels']=sorted(set(claim['references']) & weak.keys())
        role=claim['role']
        if claim['scope']=='make' and role and not claim.get('typed'):
            local=any(has(role,t) for v in claim['views'] if v in views for b,t in views[v]['labels'].values())
            if not local and not has(role,' '.join(e['source_facts']['item_title'])):
                claim['scope']=result['source_scope'][eid]='review'
                if e['elements'].get(role)==eid:del e['elements'][role]
    for row in result['original_requirements']:
        claim=result['claims'].get(row['element'],{})
        row['weak_labels']=claim.get('weak_labels',[])
        for feature in row['review_features']:
            refs=sorted({k for v in claim.get('views',[]) if v in views for k,(box,t) in views[v]['labels'].items()
                         if k in claim['references'] and re.search(REVIEW_FEATURES[feature],t,re.I)})
            e['unresolved'].append(dict(kind=feature,element=row['element'],refs=refs,
                                        reason='verify callout' if refs else 'no reliable local reference'))
    result['vector_evidence']=dict(spans=spans,plans={},cladding=dict(regions=[],corner=[],other_notes=[]))
    dims=e['dimensions'];review=e['unresolved'];ids=e['elements']
    def accept(k,owner,role,**extra):
        x=spans[k]
        target=owner+'.'+role
        if target in dims and dims[target]['mm']!=x['mm']:
            dims[target]['status']='boundary_review'
            review.append(dict(kind='conflicting_span',key=target,refs=[*dims[target]['refs'],k]))
            ledger[k]=dict(status='conflicting',reason=target);return
        d=dims.setdefault(target,dict(owner=owner,role=role,mm=x['mm'],refs=[]))
        d['refs'].append(k)
        ledger[k]=dict(status='confirmed',owner=owner,role=role,mm=x['mm'],view=x['view'],**extra)
    if result.get('wall_set'):return wall_ensemble.bind(result,views,accept)
    if result.get('assembly'):
        from .assembly_registration import bind as bind_assembly
        return bind_assembly(result,views,accept,{})
    if result.get('stack_candidates'):
        from .stacked_casework import bind
        if bind(result,views,accept):return result
    # A positional match across drawings is valid only after registration.
    plan_x={k:s for k,s in spans.items() if s['projection']=='plan_view' and s['axis']=='x'}
    links={};aligned={}
    for v in sorted({s['view'] for s in plan_x.values()}):
        from .view_registration import match_chain,projected
        intervals=[s for s in plan_x.values() if s['view']==v]
        if any('surface' in q or 'component' in q for q in result['claims'].values()):continue
        for w,el in views.items():
            if result['roles'][w]!='elevation':continue
            fit=match_chain(intervals,el['quads'])
            if fit:
                aligned.setdefault(v,[]).append(w)
                if fit.scale!=1 or fit.offset:
                    result.setdefault('transforms',{}).setdefault(v,{})[w]=dict(vars(fit),landmarks=[list(q) for q in fit.landmarks])
    for k,s in plan_x.items():
        v=s['view'];marks=aligned_labels(views[v],s)
        owner=result['claims'].get(result['prior'][k]['element'],{}).get('role')
        reg=aligned.get(v,[])
        adj=[]
        if len(reg)==1:
            face=projected(s,result.get('transforms',{}).get(v,{}).get(reg[0]))
            adj=aligned_labels(views[reg[0]],face)
        local=[kind for kind in ('kitchen','shelving','storage') if any(has(kind,t) for _,t in marks)]
        if len(local)==1:
            owner=local[0]
            # Do not bind a nested label to the encompassing total as well.
            refs={ref for ref,t in marks if has(owner,t)}
            if any(sub['view']==v and s['lo']<=sub['lo']<sub['hi']<=s['hi']
                   and (sub['lo'],sub['hi'])!=(s['lo'],s['hi'])
                   and refs.issubset({ref for ref,t in aligned_labels(views[v],sub)})
                   for sub in plan_x.values()):continue
        elif any(has('fixed',t) for _,t in adj):owner='fixed'
        elif owner in ids and len(reg)==1:
            # A broad unlabelled span needs both matching boundaries of one front and feature callouts.
            rect=any(abs(b[0]-face['lo'])<1 and abs(b[2]-face['hi'])<1 for b in views[reg[0]]['quads'])
            if not (rect and len(adj)>=2 and any(has(feature,t) for _,t in marks for feature in ids)):continue
        else:continue
        if owner=='kitchen' and owner not in ids:
            ledger[k]=dict(status='context',owner=owner,mm=s['mm']);continue
        if owner=='fixed':
            accept(k,'interface','width',basis='fixed label in registered elevation')
        elif owner in ids:
            accept(k,owner,'width')
            links[k]=owner
            for fid,text in adj:
                if has('door',text):review.append(dict(kind='door_above_or_inside_span',owner=owner,ref=fid))
    for k,s in spans.items():
        if s['projection']!='plan_view' or s['axis']!='y':continue
        frame=views[s['view']]
        # Text inside a shallow strip can identify its own depth even if the strip crosses several bays.
        strips=[q for q in frame['quads'] if abs(q[1]-s['lo'])<.3 and abs(q[3]-s['hi'])<.3 and q[0]<s['line']<q[2]]
        if 'closure' in ids and any(has('closure',t) and q[0]<centre(b)[0]<q[2] and q[1]<centre(b)[1]<q[3]
                                    for q in strips for b,t in frame['labels'].values()):
            accept(k,'closure','depth');continue
        candidates=[role for j,role in links.items() if spans[j]['view']==s['view'] and
                    spans[j]['lo']<s['line']<spans[j]['hi']]
        owner=result['claims'].get(result['prior'][k]['element'],{}).get('role')
        if len(candidates)==1 and owner==candidates[0]:accept(k,owner,'depth')
    # Admit an otherwise unlabelled base only if it adjoins the same named body
    # in independent projections and its own printed height agrees.
    for eid,claim in result['claims'].items():
        if claim['role']!='plinth' or claim['scope']!='review' or 'plinth' in ids:continue
        hits=[]
        for line in chains(spans):
            for a,b in zip(line,line[1:]):
                if spans[b]['axis']=='y' and result['prior'][b]['element']==eid and result['prior'][a]['element'] in ids.values():
                    hits.append((spans[b]['projection'],spans[b]['mm'],result['prior'][a]['element']))
        if {'elevation','section'}<={q[0] for q in hits} and len(set(q[1:] for q in hits))==1:
            ids['plinth']=eid
            claim['scope']=result['source_scope'][eid]='make'
    # Cross-section height and elevation height can corroborate each other; label chains stay independent.
    for k,s in spans.items():
        if s['projection'] not in ('elevation','section') or s['axis']!='y':continue
        owner=result['claims'].get(result['prior'][k]['element'],{}).get('role')
        if not owner:continue
        peers=[q for j,q in spans.items() if q['axis']=='y' and {q['projection'],s['projection']}=={'elevation','section'}
               and result['prior'][j]['element']==result['prior'][k]['element'] and s['mm']==q['mm']]
        if len(peers)==1 and owner in ids:accept(k,owner,'height')
    for line in chains(spans):
        x=spans[line[0]]
        if x['axis']=='y' and x['projection'] in ('elevation','section'):
            owners={ledger[k].get('owner') for k in line}
            if 'plinth' in owners and len(owners)==len(line)==2 and None not in owners:
                other=next(iter(owners-{'plinth'}))
                e.setdefault('derived',{})[other+'.height_with_plinth']=dict(mm=sum(spans[k]['mm'] for k in line),refs=line,method='adjacent_vertical_spans')
        if x['axis']=='x' and len(line)>1 and x['projection']=='section':
            candidates=[name for name in ids if any(has(name,t) for _,t in views[x['view']]['labels'].values()) and name+'.depth' in dims]
            if len(candidates)!=1:continue
            d=dims[candidates[0]+'.depth'];total=sum(spans[k]['mm'] for k in line)
            if abs(total-d['mm'])>1:
                d['status']='boundary_review'
                review.append(dict(kind='section_vs_plan',section_refs=line,section_mm=total,plan_refs=d['refs'],plan_mm=d['mm']))
                for k in line:ledger[k]=dict(status='conflicting',reason='check section boundaries')
    # Preserve localized specifications independently of a mixed model requirement.
    specs={}
    for v,f in views.items():
        for ref,(box,text) in f['labels'].items():
            if re.search('גרניט פורצלן|porcelain|керамогранит',text,re.I) and 'worktop' in ids:
                if (m:=re.search(r'(\d+)\s*(?:מ["”״]מ|mm|мм)',text,re.I)):
                    specs['finish_thickness']=dict(mm=int(m[1]),refs=[ref],scope='review')
            if re.search('נמוך|lowered|занижен',text,re.I):
                nearby=[(rid,t) for rid,(b,t) in f['labels'].items()
                        if abs(centre(box)[0]-centre(b)[0])<max(30,box[2]-box[0]) and
                        abs(centre(box)[1]-centre(b)[1])<2*(box[3]-box[1])]
                for rid,t in nearby:
                    if (m:=re.search(r'(\d+)\s*(?:ס["”״]מ|cm|см)',t,re.I)):
                        if 'worktop' not in ids:continue
                        info=specs.setdefault('top_offset',dict(mm=int(m[1])*10,refs=[]))
                        if int(m[1])*10==info['mm']:info['refs'].append(rid)
                        else:info['scope']='review'
            if has('mitre',text):
                review.append(dict(kind='mitre_ownership',ref=ref))
    for q in specs.values():q['refs']=sorted(set(q['refs']))
    if 'finish_thickness' in specs:review.append(dict(kind='worktop_supply',refs=specs['finish_thickness']['refs']))
    finishes={}
    for role,term in {'paint':r'חזית.*צבע|painted front|крашен\w* фасад','veneer':r'חזית.*פורניר|veneer.*front|шпонир\w* фасад'}.items():
        refs=sorted({k for f in views.values() for k,(b,t) in f['labels'].items() if re.search(term,t,re.I)})
        if refs:finishes[role]=refs
    if len(finishes)>1:review.append(dict(kind='front_finish_ownership',alternatives=finishes))
    from .wall_zones import bind
    bind(result,views,aligned,accept,specs)
    from . import casework_zones
    casework_zones.bind(result,views,aligned,accept,specs)
    result['specifications']=specs
    result['registration']=aligned
    return result

def sources(base,ev):
    explicit={};geometry={}
    schedule = None
    by_id={k:mm for k,vs,s,mm,b,lane in ev['readings']}
    for name,d in base['effective']['dimensions'].items():
        for k in d['refs']:
            if k.startswith('sheet.'):
                from .drawing_evidence import signed_schedule
                if d.get('evidence_method')=='cabinet_depth_note':
                    from .measured_case import depth_note
                    note=depth_note(ev['sheet_text'],{d['page']})
                    lab.require(note and d['role']=='depth' and note['value_mm']==d['mm']
                                and [s['source_id'].split(':')[0] for s in note['sources']]==d['refs'],
                                'unsupported depth')
                    continue
                if schedule is None:
                    schedule = signed_schedule(ev["sheet_text"])
                scope = d.get("schedule_scope", "whole")
                expected, refs = schedule.get(scope, {}).get(d["role"], (None, ()))
                owner = d["owner"]
                eid = base["effective"]["elements"].get(owner)
                correct_owner = (scope == "whole" or scope == "main" and owner == "cabinet"
                                 or scope == "return" and owner == f"cabinet.{eid}")
                lab.require(d.get("evidence_method") == "signed_axes" and eid and correct_owner
                            and expected == d["mm"] and k in refs, "unsupported specification")
            else:lab.require(by_id[k]==d['mm'],'unsupported dimension')
        explicit[name]=record('explicit',d['mm'],d.get('status','confirmed'),d['refs'],role=d['role'])
        if 'evidence_method' in d:explicit[name]['method']=d['evidence_method']
        if d.get('evidence_method')=='cabinet_depth_note':
            explicit[name]['includes_fronts']=note['includes_fronts']
    for k,q in base['measurements'].items():
        if q.get('role')=='datum':
            explicit['reference.level.'+k]=record('explicit',q['mm'],'confirmed',[k],role='datum')
    # Endpoint evidence survives a failed registration. These are reference
    # spans, never owner bindings or a second reading of an accepted interval.
    occupied={ref for d in explicit.values() for ref in d['refs']}
    for k,s in base.get('vector_evidence',{}).get('spans',{}).items():
        if k in occupied or base['measurements'][k]['status']!='unresolved':continue
        if not s.get('mm') or by_id.get(k)!=s['mm'] or not s.get('hi',0)>s.get('lo',0):continue
        if s.get('axis') not in ('x','y') or not s.get('view'):continue
        explicit['reference.span.'+k]=record('explicit',s['mm'],'owner_pending',[k],
            role='span',axis=s['axis'],view=s['view'],endpoints=[s['lo'],s['hi']])
    for name,q in base.get('specifications',{}).items():
        if name.startswith('shelves.') or name.startswith('plinth.'):
            from .consistency import literals
            labels={k:t for k,v,b,t in ev['labels']}
            lab.require(all(any(float(mm)==q['mm'] for mm,_ in literals(labels.get(ref,'')))
                            for ref in q['refs']),'note lacks explicit unit')
        if name.endswith('.thickness') and name.startswith('door.'):
            from .consistency import door_thickness
            lab.require(door_thickness(ev['sheet_text'])==(q['mm'],q['refs']),'door thickness lacks a unique sheet source')
        explicit[name]=record('explicit',q['mm'],'scope_pending' if q.get('scope')=='review' else 'confirmed',q['refs'])
    for target,d in base['effective'].get('derived',{}).items():
        if d['method']=='section_chain':
            lab.require(d['owner']+'.'+d['role']==target and d['owner'] in base['effective']['elements']
                        and len(set(d['refs']))==len(d['refs'])>=2 and
                        sum(by_id[k] for k in d['refs'])==d['mm'],'invalid section chain')
            geometry[target]=record('geometry',d['mm'],'derived',d['refs'],method=d['method'],
                                    owner=d['owner'],role=d['role'])
            continue
        if d['method']=='adjacent_plan_spans':
            spans=base['vector_evidence']['spans']
            lab.require(sum(by_id[k] for k in d['refs'])==d['mm'] and
                        any(all(k in row for k in d['refs']) and
                            row[row.index(d['refs'][0]):row.index(d['refs'][0])+len(d['refs'])]==d['refs']
                            for row in chains(spans)), 'invalid derived plan chain')
        geometry[target]=record('geometry',d['mm'],'derived',d['refs'],method=d['method'])
    return dict(explicit=explicit,geometry=geometry,assumption={},pending_nominal={},
                excluded_conflicts=[k for k,q in base['measurements'].items() if q['status']=='conflicting'],pending_count=[])

def check(out,raw,ev):
    lab.require(not out['ready_for_blocks'] and out['input_hash']==lab.snapshot_digest(raw),'wrong input')
    lab.require(len(out['original_requirements'])==len(raw['requirements']),'missing requirement')
    lab.require(set(out['measurements'])=={q[0] for q in ev['readings']},'incomplete ledger')
    dimension_repeats.validate(out,ev)
    from .casework_zones import check_ownership
    check_ownership(out)
    if out.get('wall_set'):
        from . import wall_ensemble
        wall_ensemble.validate(out)
    if out.get('stack'):
        from .stacked_casework import validate
        validate(out)
    if out.get('assembly'):
        from .assembly_registration import validate as validate_assembly
        validate_assembly(out)
    if out.get('casework',{}).get('interiors'):
        from .interior_zones import validate
        validate(out['casework'],ev)
    seen=set()
    for name,d in out['effective']['dimensions'].items():
        lab.require(d['owner']+'.'+d['role']==name,'dimension owner disagrees with key')
        for k in d['refs']:
            if k.startswith('sheet.'):continue  # rechecked against the original text in sources()
            row=out['measurements'][k]
            lab.require(row['status']=='confirmed' and row['mm']==d['mm'] and row['owner']+'.'+row['role']==name and k not in seen,'bad binding')
            seen.add(k)
    index=sources(out,ev)
    for issue in out['effective']['unresolved']:
        if issue['kind']=='section_vs_plan':
            lab.require(all(q['status']=='boundary_review' for q in index['explicit'].values()
                            if set(q['refs']) & set(issue['plan_refs'])),'disputed depth promoted')
