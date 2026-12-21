"""Select analysis scenarios, never manufacture or count assemblies.

Each routable element occurs exactly once. A family may have several roots.
An unowned feature has no implicit parent, including in a mixed item.
"""
import re
from .routing_evidence import Evidence, make_path, kind as role

CABINETS = {'cabinet','wardrobe','base','upper','storage','case','dresser','vanity',
            'sideboard','display_cabinet','tv_unit','equipment_bay','kitchen'}
FAMILIES = {'wall':'wall_panels','cladding':'wall_panels','wall_panels':'wall_panels',
            'library':'shelving','shelving':'shelving','bookcase':'shelving',
            'door':'door','door_cladding':'door_cladding','wardrobe':'wardrobe',
            'dresser':'dresser','chest_of_drawers':'dresser','display_cabinet':'display_cabinet',
            'kitchen':'kitchen','sideboard':'sideboard','vanity':'vanity','tv_unit':'tv_unit',
            'hanging_shelf':'hanging_shelf'}
FEATURES = {'plinth','closure','worktop','curved_end','lighting','outlet','fronts','hanging',
            'open_cells','drawers','drawer set','ladder','track','shelves','shelf','steel_shelves',
            'glazing','infill','mirror','corner_trim','screen_niche','recessed_mirror',
            'glass','battens','hardware','pullout','front','drawer','handle','hinge'}
SUSPENDED = r'wall[ -]?(?:hung|mounted)|floating|hanging shelf|навесн|подвесн|מדף (?:מרחף|תלוי)'
INTERNAL = r'internal|inside|внутрен|בתוך|פנימי'
KITCHEN = r'\bkitchen\b|кухн|מטבח'
SPECIAL = (
    ('wardrobe',r'wardrobe|closet|гардероб|шкаф для одежды|ארון בגדים'),
    ('display_cabinet',r'display (?:cabinet|bay|column|case)|витрин|ארון תצוגה'),
    ('tv_unit',r'\btv (?:unit|stand|console)|тумба под тв|מזנון טלוויזיה'),
    ('sideboard',r'sideboard|buffet|буфет|מזנון'),
    ('vanity',r'vanity|тумба под раковин|ארון כיור'),
    ('dresser',r'chest of drawers|dresser|комод|שידת מגירות'),
)


def match(pattern, text):
    return bool(re.search(pattern,text,re.I))


def classify(e, axes, category, roles):
    """A product category can qualify compatible roots only."""
    kind=role(e)
    proposal=e['proposal'] or {}
    title='' if proposal.get('typed') else proposal.get('name','')
    if e['evidence'].get('assembly_feature'):
        return None,'assembly_feature'
    if kind in FAMILIES:
        return FAMILIES[kind],'role'
    if kind in {'shelf','shelves'} and not match(INTERNAL,title):
        if match(SUSPENDED,title):
            return 'hanging_shelf','mounting_description'
        if kind=='shelf' and {'width','depth'}<=axes and e['evidence'].get('registered')==e['role']:
            return 'hanging_shelf','independent_shelf_mount_unverified'
    if kind in FEATURES:
        return None,'feature'
    if kind in CABINETS or not kind:
        for family,pattern in SPECIAL:
            if match(pattern,title):
                return family,'role_and_name' if kind else 'name_only'
    if kind in CABINETS:
        if kind in {'base','upper','case','cabinet'} and 'worktop' in roles and match(KITCHEN,category):
            if kind=='base' or match(KITCHEN,title) or category.lower()=='kitchen' or (
                    kind=='cabinet' and not (roles & (CABINETS-{'cabinet'})) and
                    not match(r'entrance|adjacent|near|beside|next to|ליד|рядом',category)):
                return 'kitchen','kitchen_casework_with_top'
        if kind in {'cabinet','storage','case'}:
            for family,pattern in SPECIAL:
                if match(pattern,category) and not match(r'\+|&|\band\b| и ',category):
                    return family,'role_and_category'
        return 'cabinet','casework_role'
    return 'standard','unclassified_root'


def select(packet, *, legacy=False, project=None):
    elements=packet['elements']
    make={k:e for k,e in sorted(elements.items()) if e['scope']=='make'}
    roles={role(e) for e in make.values() if not e['possible_same_as'] and e['purpose']=='confirmed'}
    signals=None if legacy else Evidence(packet,make)
    axes={}
    for d in packet['dimensions'].values():
        if d['status'] in ('confirmed','derived'):
            axes.setdefault(d['element'],set()).add(d['role'])
    choices={}
    pending={}
    features={}
    roots={}
    for k,e in make.items():
        if e['possible_same_as'] or e['quantity_status']=='visible_faces_only':
            pending[k]='identity_or_visible_faces'
        elif e['parent']:
            continue
        elif e['existence']!='confirmed' or e['purpose']!='confirmed':
            pending[k]='unconfirmed_root'
        else:
            family,basis=classify(e,axes.get(k,set()),packet['product']['category'],roles)
            if signals:
                candidate,reason=signals.classify(k,family,basis)
                if candidate!=family and family not in (None,'cabinet','standard') and basis in (
                        'role_and_name','role_and_category','kitchen_casework_with_top'):
                    pending[k]='conflicting_classification'
                family,basis=candidate,reason
            if project is not None:
                from .labor91.project import qualify
                family,basis=qualify(project,e,family,basis,roles)
            if family:
                roots[k]=family
                choices.setdefault(family,make_path())['roots'][k]=basis
                if basis=='name_only':
                    pending[k]='role_unknown'
                if basis=='independent_shelf_mount_unverified':
                    pending[k]='mounting_unknown'
            else:
                features[k]=basis
    # A feature-only order still needs a path. No exclusions or possible duplicates
    # may become make targets merely because no specialised family was selected.
    if not roots and features:
        choices['standard']=dict(roots={k:'feature_only' for k in features},members={},requirement_ids=[])
        roots={k:'standard' for k in features}
        features={}
    for k,e in make.items():
        if not e['parent'] or k in pending:
            continue
        owner=e['parent']
        while owner in make and make[owner]['parent'] and owner not in pending:
            owner=make[owner]['parent']
        if owner in roots:
            choices[roots[owner]]['members'][k]=owner
        else:
            pending[k]='parent_not_routed'
    # Context is shared by reference. It does not turn a worktop into another
    # root, nor a provisional association into a parent in the evidence graph.
    extra={}
    if signals:
        extra=signals.bind(choices,roots,features,pending)
        for zone in extra['item_zones']:
            zone['proposal_ids']=sorted(r['id'] for r in packet.get('requirements',())
                                        if r['element'] in zone['elements'])
    else:
        case_paths={family for k,family in roots.items() if role(make[k]) in CABINETS}
        for family,choice in choices.items():
            choice['feature_refs']=[k for k in features if len(choices)==1 or
                    (case_paths=={family} and role(make[k]) in {'worktop','plinth','fronts','drawers'})]
    for choice in choices.values():
        # Keep proposals visible on the right path without accepting their
        # wording as a source fact or promoting claims on hosts / exclusions.
        related=set(choice['roots'])|set(choice['members'])|set(choice['feature_refs'])
        choice['proposal_ids']=sorted(row['id'] for row in packet.get('requirements',())
                if row['element'] in related or related.intersection(row.get('component_refs',())))
    return dict(scenarios=choices,item_features=features,pending=pending,**extra)
