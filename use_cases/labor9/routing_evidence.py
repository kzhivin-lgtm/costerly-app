"""Local routing signals. No reader here changes scope, parents or quantities."""
import re
from collections import defaultdict
from itertools import product

def kind(e):
    return (e.get('role') or '').lower().partition('.')[0]


def contains(pattern, text):
    return bool(re.search(pattern,text,re.I))


WALL=r'wall (?:cladding|panels?)|облицовк\w* стен|стенов\w+ панел|חיפוי קיר'
SINK=r'sink (?:top|vanity|cabinet)|basin (?:top|unit)|раковин|умывальник|כיור'
DISPLAY=r'\bdisplay (?:furniture|cabinet|case)|витрин|תצוגה'
SIDEBOARD=r'sideboard|buffet|мебельная тумба|тумба (?:гостиной|под телевизор)|буфет|מזנון'
FRIDGE=r'fridge|refrigerator|холодильник|מקרר'
SHOES=r'\bshoes?\b|обув|נעליים'
KITCHEN=r'\bkitchen\b|кухн|מטבח'
NEAR=r'adjacent|beside|next to|near\b|рядом|соседн|ליד'
DIRECT={'on','inside','marked_on','in_span','within_span','located_in','in_section_of','observed_in'}


def make_path():
    return dict(roots={},members={},requirement_ids=[])


class Evidence:
    def __init__(self,p,make):
        self.p=p
        self.make=make
        self.labels={ref:t for ref,_,_,t in p.get('evidence',{}).get('labels',())}
        self.relations=p.get('spatial',{}).get('relations',())
        self.text=' '.join(self.labels.values())
        self.children=defaultdict(list)
        self.by_role=defaultdict(set)
        self.views=defaultdict(set)
        self.rects=defaultdict(list)
        self.dims=defaultdict(list)
        for key,d in p.get('dimensions',{}).items():
            if d['status'] in ('confirmed','derived'):
                self.dims[d['element']].append(key)
        for k,e in make.items():
            if e['possible_same_as'] or e['quantity_status']=='visible_faces_only':
                continue
            self.children[e['parent']].append(k)
            if e['role']:
                self.by_role[e['role']].add(k)
            for oid in e.get('observations',()):
                obs=p['observations'][oid]
                self.views[k].add(obs['view'])
                if obs.get('kind')=='model_region' and obs.get('box') and not obs.get('repeat_of_view'):
                    self.rects[k].append((obs['view'],obs['box']))
        self.roots={k for k in self.children[None] if make[k]['existence']=='confirmed'
                    and make[k]['purpose']=='confirmed'}
        self.root_roles={kind(make[k]) for k in self.roots}

    def labels_for(self,k):
        return ' '.join(self.labels.get(r['ref'],'') for r in self.make[k]['evidence'].get('captions',()))

    def classify(self,k,family,basis):
        """Use local structure before the product category. A room name alone
        cannot create a root, move a feature or select a different trade."""
        e=self.make[k]
        role=kind(e)
        if role not in {'base','storage','case','cabinet','upper'}:
            return family,basis
        children=self.children[k]
        child_roles={kind(self.make[i]) for i in children}
        proposal=e['proposal'] or {}
        title='' if proposal.get('typed') else proposal.get('name','')
        # Treat generated names as evidence, not a veto over registered structure.
        # A sink-labelled top attached to this cabinet is stronger than a
        # nearby appliance or the category of the whole mixed item.
        if role in {'storage','cabinet','case'}:
            for i in children:
                if kind(self.make[i])=='worktop' and contains(SINK,self.labels_for(i)):
                    return 'vanity','sink_on_owned_top'
            if 'hanging' in child_roles and ('drawers' in child_roles or 'shelves' in child_roles) and (
                    family in {'wardrobe','cabinet'} or contains(r'штанг|гардероб|clothes rail|תליה',self.text)):
                return 'wardrobe','hanging_and_storage'
            if role=='case' and 'glazing' in self.root_roles and contains(DISPLAY,self.text):
                return 'display_cabinet','display_label_and_glazing'
            if role=='storage' and contains(SIDEBOARD,self.text) and len(self.by_role[e['role']])==1:
                section=any(r['relation']=='in_section_of' and r['b']==e['role'] and
                            r['a'].partition('.')[0]=='worktop' for r in self.relations)
                if section:
                    return 'sideboard','sideboard_section_and_top'
        if role=='base' and 'worktop' in self.root_roles:
            openings={r['b'] for r in self.relations if r['relation']=='left_of' and r['a']==e['role']}
            openings.update(r['a'] for r in self.relations if r['relation']=='left_of' and r['b']==e['role'])
            if any(x.startswith('opening.') for x in openings) and contains(FRIDGE,self.text):
                return 'kitchen','base_top_and_appliance_opening'
        if family=='kitchen' and contains(NEAR,self.p['product']['category']) and not contains(KITCHEN,title):
            return 'cabinet','adjacent_context'
        if basis=='role_and_category' and len(self.roots)>1 and len(self.root_roles)>1:
            return 'cabinet','mixed_category_only'
        if family=='cabinet' and 'worktop' in child_roles and contains(SINK,title):
            return 'vanity','sink_name_and_top'
        return family,basis

    def zones(self,choices):
        """Optional construction facts within a path. No new product types."""
        for path in choices.values():
            path.update(zones=[],assumption_refs=[],feature_refs=[])
            for k in sorted(set(path['roots'])|set(path['members'])):
                e=self.make[k]
                role=kind(e)
                if role not in {'shelves','equipment_bay','upper'}:
                    continue
                facts=self.p.get('attributes',{}).get('features',{}).get(e['role'],{})
                zone=dict(element=k,role=role,dimension_refs=sorted(self.dims[k]),
                          attribute_keys=sorted(facts),root=path['members'].get(k,k),
                          assumption_refs=sorted(ref for ref in self.p.get('assumptions',{})
                                                 if ref.startswith(e['role']+'.')))
                if role=='shelves':
                    refs=sorted(ref for ref,t in self.labels.items() if contains(SHOES,t))
                    if refs and any(d.endswith('.stop_height') for d in self.dims[k]):
                        zone['label_refs']=refs
                path['zones'].append(zone)

    def scope(self,choices,roots,pending):
        """Pass working inclusions separately. An assumption never creates a make element."""
        links={}
        for key,a in sorted(self.p.get('assumptions',{}).items()):
            if not key.startswith('scope.'):
                continue
            part=key[len('scope.'):]
            mode=a['working']
            if mode not in ('include','include_zone','part_of_parent','allow_for_appliance_only'):
                links[key]=dict(status='not_added',families=[])
                continue
            candidates=set()
            note=self.p.get('relationships',{}).get('scope',{}).get(part,{})
            refs=note.get('labels',[])
            elem=self.p['elements'].get(part)
            if mode=='include' and note and contains(WALL,' '.join(self.labels.get(x,'') for x in refs)):
                candidates.add('wall_panels')
                choices.setdefault('wall_panels',dict(make_path(),zones=[],feature_refs=[],assumption_refs=[]))
            elif elem and elem['scope'] not in ('host','context','excluded','excluded_unsubstantiated') and not elem['possible_same_as']:
                owner=elem.get('parent') or (a.get('details') or {}).get('parent')
                if part in roots or owner in roots:
                    candidates.add(roots[part] if part in roots else roots[owner])
                elif not owner and mode in ('include_zone','allow_for_appliance_only') and (
                        elem['role'] not in ('cladding','fronts')):
                    candidates={fam for fam in roots.values() if fam in {
                        'cabinet','wardrobe','kitchen','display_cabinet','sideboard','dresser','vanity','tv_unit','shelving'}}
                    if mode=='allow_for_appliance_only':
                        candidates &= {'cabinet','kitchen'}
            accepted=sorted(candidates) if len(candidates)==1 else []
            if not accepted:
                pending[key]='assumed_scope_owner_unknown'
            for fam in accepted:
                choices[fam]['assumption_refs'].append(key)
            links[key]=dict(status='assumed' if accepted else 'unresolved',families=accepted,
                            working=mode,creates_unit=False)
            # Preserve an observed function even when there is no eligible
            # assembly. Do not invent a family, owner or quantity.
            if (not accepted and mode=='include_zone' and elem and elem['scope']=='review'
                    and not elem['possible_same_as'] and elem['existence']==elem['purpose']=='confirmed'):
                links[key]['zone']=dict(element=part,role=elem['role'],
                    observations=list(elem['observations']),sources=list(a['sources']),
                    owner=None,creates_unit=False)
        return links

    def matching_roots(self,target,roots):
        # The most specific registered role wins over a prefix (cabinet.front.1).
        while target:
            hits=self.by_role[target].intersection(roots)
            if hits:
                return hits
            target=target.rpartition('.')[0]
        return set()

    def owners(self,k,roots):
        role=self.make[k]['role']
        found=set()
        overlaps=set()
        if role and len(self.by_role[role])==1:
            for r in self.relations:
                if r['a']==role and r['relation'] in DIRECT:
                    found.update(self.matching_roots(r['b'],roots))
                elif r['a']==role and r['relation']=='overlaps_projection':
                    overlaps.update(self.matching_roots(r['b'],roots))
                elif r['b']==role and kind(self.make[k])=='plinth' and r['relation']=='above':
                    found.update(self.matching_roots(r['a'],roots))
        if found:
            return found,'registered_relation'
        if len(overlaps)>1 and kind(self.make[k])=='closure':
            return overlaps,'shared_span'
        return set(),None

    def visual_context(self,k,roots):
        # A single projection can superimpose unrelated parts. Require repeated
        # containment by the same root in independent views and like units.
        supported=set()
        for root in roots:
            views=set()
            for (v,(l,t,r,b)),(w,(x,y,z,bottom)) in product(self.rects[k],self.rects[root]):
                if v!=w or r<=l or b<=t:
                    continue
                overlap=max(0,min(r,z)-max(l,x))*max(0,min(b,bottom)-max(t,y))
                if overlap/((r-l)*(b-t))>=0.70:
                    views.add(v)
            if len(views)>=2:
                supported.add(root)
        return supported if len(supported)==1 else set()

    def aligned_pairs(self,features):
        """An observed surface and a drawer below it are one local zone, not
        evidence of a separate product. Compare only like coordinates in one view."""
        tops=[k for k in features if kind(self.make[k])=='worktop']
        drawers=[k for k in features if kind(self.make[k]) in {'drawer','drawers','drawer set'}]
        for top in tops:
            for drawer in drawers:
                views=set()
                for v,(l,t,r,b) in self.rects[top]:
                    for w,(x,y,z,bottom) in self.rects[drawer]:
                        if v!=w or not (l<r and x<z and t<y and b<bottom):
                            continue
                        if min(r,z)-max(l,x)>=0.75*max(r-l,z-x) and abs(y-b)<=max(b-t,bottom-y)*0.5:
                            views.add(v)
                if views:
                    yield top,drawer,sorted(views)


    def bind(self,choices,roots,features,pending):
        self.zones(choices)
        scopes=self.scope(choices,roots,pending)
        bindings={}
        local=[]
        wall={k for k,v in roots.items() if v=='wall_panels'}
        # A zone belongs to the item until stronger evidence gives it a parent.
        # Upper cabinets must not inherit a work surface merely by elimination.
        pairs=list(self.aligned_pairs(features))
        for top,drawer,views in pairs:
            if sum(t==top or d==drawer for t,d,_ in pairs)>1:
                continue
            if self.owners(top,roots)[0] or self.owners(drawer,roots)[0]:
                continue
            if any(kind(self.make[k]) in {'base','cabinet','storage','dresser','sideboard','vanity','kitchen'}
                   for k in roots):
                continue
            local.append(dict(elements=[top,drawer],views=views,basis='aligned_surface_and_drawer',
                              status='item_zone',creates_unit=False))
        paired={k for zone in local for k in zone['elements']}
        for k in features:
            role=kind(self.make[k])
            owners,basis=self.owners(k,roots)
            if k in paired:
                bindings[k]=dict(families=[],root_refs=[],basis='item_zone',status='item_zone')
                continue
            if not owners and wall and role in {'corner_trim','mirror','screen_niche','recessed_mirror'}:
                # Only bind features actually observed in the same wall registration.
                targets={r['b'] for r in self.relations if r['a']==self.make[k]['role']
                         and r['relation']=='observed_in' and r['b'].startswith('wall.')}
                owners={root for root in wall if any(r['a']==self.make[root]['role'] and
                        r['relation']=='observed_in' and r['b'] in targets for r in self.relations)}
                if owners:
                    basis='wall_registration'
            if not owners and role in {'lighting','outlet','mirror','shelves'}:
                owners=self.visual_context(k,roots)
                if owners:
                    basis='repeated_containment'
            if not owners and role in {'ladder','plinth'}:
                views=self.views[k]
                if views and role=='ladder' and self.p.get('attributes',{}).get('features',{}).get(
                        self.make[k]['role'],{}).get('track'):
                    owners={i for i in roots if roots[i] in {'wardrobe','shelving'} and views & self.views[i]}
                if role=='plinth':
                    owners={i for i,f in roots.items() if f in {'cabinet','dresser','wardrobe','sideboard','kitchen','vanity'}
                            and kind(self.make[i])!='upper' and views & self.views[i]}
                if owners:
                    basis='compatible_views'
            if not owners and role in {'worktop','plinth','drawers','fronts'}:
                compatible={i for i,f in roots.items() if f in {'kitchen','wardrobe','dresser','cabinet',
                             'sideboard','tv_unit','display_cabinet','vanity'}
                             and (role=='fronts' or kind(self.make[i])!='upper')}
                if len({roots[i] for i in compatible})==1:
                    owners=compatible
                    basis='compatible_path'
            families=sorted({roots[i] for i in owners})
            if not families and len(choices)==1 and roots and not (
                    role in {'worktop','drawers','plinth'} and all(kind(self.make[i])=='upper' for i in roots)):
                families=sorted(choices)
                basis='single_path_context'
            if not families:
                pending[k]='feature_owner_unknown'
            elif role=='lighting' and basis=='registered_relation' and len(choices)>1:
                marked={r.get('view') for r in self.relations if r['a']==self.make[k]['role'] and
                        r['relation'] in DIRECT and self.matching_roots(r['b'],roots)}
                if self.views[k]-marked:
                    pending[k]='partial_view_coverage'
            for family in families:
                choices[family]['feature_refs'].append(k)
            status='unresolved' if not families else 'shared' if len(families)>1 else 'linked'
            if families and k in pending:
                status='partial'
            if basis in ('compatible_path','compatible_views','repeated_containment','single_path_context','shared_span'):
                status='context' if len(families)==1 else 'shared_context'
            bindings[k]=dict(families=families,root_refs=sorted(owners),basis=basis or 'insufficient_evidence',
                             status=status)
        return dict(feature_links=bindings,scope_links=scopes,item_zones=local)
