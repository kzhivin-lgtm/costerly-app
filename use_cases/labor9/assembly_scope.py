"""Assembly and feature identities for fitted joinery across several elevations.
A geometric observation, a supply decision and an assembly are separate facts.
"""
import re
from collections import Counter
from .casework_resolution import only
from .scope_resolution import title_lines
from .concepts import DRAWER,FRONT,TOP as BASE_TOP

ROOM=r'dressing[ -]room|walk[ -]?in (?:wardrobe|closet)|closet room|гардеробн|חדר\s+(?:ה)?ארונות'
WARDROBE=r'wardrobe|closet|шкаф|гардероб|ארו(?:ן|נות)'
DRESSER=r'dresser|chest of drawers|drawer unit|комод|שיד[הת]'
TOP=BASE_TOP+r'|stone top|stone surface'
FEATURES={
 'drawers':DRAWER,
 'lighting':r'\bled\b|תאור[הת]|(?:תעל(?:ת|ות)|פרופיל)\s*לד|подсвет',
 'plinth':r'צוקל|plinth|toe.kick|цокол',
 'ladder':r'ladder|סולם|лестниц',
 'track':r'(upper|top) (rail|track)|מסילה עליונה|верхн\w* направляющ',
 'hanging':r'\bhang(?:ing)?\b|תלי+ה|штанг|вешал',
 'open_cells':r'open (?:compartment|shelf|bay)|תאים פתוחים|открыт\w+ (?:ячейк|ниши)',
 'shelves':r'shel(?:f|ves|ving)|מדפ|полк',
 'glass':r'glass|glaz|זכוכית|стекл',
 'paint':r'paint|גמר צבע|окраш|эмал',
 'worktop':TOP}
FRONT=FRONT+r'|fronts?'
TOWER=r'towers?|пенал|колонн|עמוד'
SHELL=r'fitted joinery unit|wardrobe unit|cupboard|шкаф|корпус|ארון'

def test(rx,text):return bool(re.search(rx,text,re.I))
def feature(role,text):return test(FEATURES[role],text)
def classify(e):
    if e.get("typed"):
        from .lab import COMPONENTS
        return COMPONENTS[e["kind"]]
    kind=e.get('kind','');title=e.get('name','')
    # Interpret the head before descriptions of contents or finishing.
    for text in (kind,title):
        if test(DRESSER,text):return 'dresser'
        if test(FRONT,text):return 'fronts'
        if feature('ladder',text):return 'ladder'
        if test(TOWER,text):return 'tower'
        if test(WARDROBE,text):return 'wardrobe'
        for k in ('lighting','plinth','open_cells','hanging','drawers','shelves','worktop'):
            if feature(k,text):return k
    if test(SHELL,kind):return 'wardrobe'

EQUIPMENT=r'appliance|equipment|washer|dryer|washing machine|מכונת כביסה|מייבש|техник|стиральн|сушильн'
WORK=r'work surface|countertop|worktop|משטח|столешниц'
PULL=r'pull.out shelf|מדף נשל|выдвижн\w* полк'
CASE=r'cabinet|joinery (?:unit|bay)|cupboard|carcass|ארון|шкаф|тумб'

def mixed_role(el):
    text=el['kind']+' '+el['name']
    if test(PULL,text):return 'pullout'
    if test(FRONT,el['kind']) and not test(CASE,el['kind']):return 'fronts'
    if feature('open_cells',el['kind']):return 'open_cells'
    if test(CASE,text) and test(EQUIPMENT,text):return 'equipment_bay'
    if test(WORK,text) and not test(CASE,text):return 'worktop'
    if test(CASE,text) and test(r'upper|overhead|עליון|верхн',text):return 'upper'
    if test(CASE,text) and not test(FRONT,el['kind']):return 'storage'
    return classify(el)

def prepare(ev,raw,review):
    title=' '.join(title_lines(ev))
    roles=review['roles']
    if 'plan_view' not in roles.values():return
    proposed={};held=dict(review['held'])
    for el in raw['elements']:
        if el['scope'] not in ('make','uncertain'):continue
        role=classify(el)
        if not role:role='unclassified'
        eid=el['id']
        text=el['name']+' '+el.get('kind','')
        props=[k for k in ('worktop','paint','glass','track') if k!=role and feature(k,text)]
        proposed[eid]=dict(family=role,properties=props,original=el['scope'],held=eid in held,
                           regions=el['regions'])
    hosts={el['id']:el['regions'] for el in raw['elements']
           if el['scope']=='host' and test(EQUIPMENT,el['kind']+' '+el['name'])}
    types={el['id']:mixed_role(el) for el in raw['elements'] if el['id'] in proposed}
    mixed=bool(hosts and ('equipment_bay' in types.values() or
               ('pullout' in types.values() and any(t in types.values() for t in ('storage','drawers','worktop')))))
    if mixed:
        for eid,t in types.items():
            if t:proposed[eid]['family']=t
    families=Counter(x['family'] for x in proposed.values() if x['original']=='make')
    room=test(ROOM,title) or any(test(ROOM,t) for _,v,b,t in ev['labels'] if roles[v]=='plan_view')
    if not mixed and not room and not (families['wardrobe'] and list(roles.values()).count('elevation')>1):return
    if not mixed and not (families['wardrobe'] or families['dresser'] or families['tower']):return
    for eid,q in proposed.items():
        role=q['family']
        q['key']=role+'.'+eid if families[role]>1 else role
    letters={}
    for q in raw['views']:
        if roles[q['view']]!='elevation':continue
        m=re.search(r'(?:section|elevation|view|разрез|разв[её]ртка|вид|חתך|חזית)\s*[-:№]?\s*([a-zа-яא-ת0-9]{1,2})(?!\w)',q['projection'],re.I)
        if m:letters[q['view']]=m[1].upper()
    category='mixed_casework' if mixed else 'dressing_room' if room else 'wardrobe_group'
    return dict(category=category,proposals=proposed,marks=letters,**({'equipment':hosts,
                'context':{x['id']:x['regions'] for x in raw['elements'] if x['scope'] in ('excluded','context')}} if mixed else {}),
                plan_labels=[row for row in ev['labels'] if roles[row[1]]=='plan_view'])

def assign(z,views):
    ass=z['assembly'];e=z['effective']
    e.update(category=ass['category'],elements={},pending_elements={},features={})
    sheet=e['source_facts']['sheet']
    for eid,item in ass['proposals'].items():
        q=z['claims'][eid];role=item['family'];key=item['key']
        q['role']=key
        q['scope']=z['source_scope'][eid]='review' if item['original']=='make' else item['original']
        available=[(k,t) for v in q['views'] if v in views for k,(box,t) in views[v]['labels'].items()]
        props={}
        for attr in item['properties']:
            refs=[k for k,t in available if feature(attr,t)]
            if refs:
                props[attr]=dict(refs=sorted(set(refs)),status='observed')
                notes=[i for i,t in enumerate(sheet) if feature(attr,t)]
                if notes:props[attr]['sheet_rows']=notes
        if props:e['features'][key]=props
        # An attribute, even a named worktop, cannot change the identity of its owner.
        if role=='fronts':
            refs=[k for k,t in available if test(FRONT,t) or any(k in d['refs'] for d in props.values())]
        else:refs=[k for k,t in available if role in FEATURES and feature(role,t)]
        item['refs']=sorted(set(refs))
        if 'equipment' not in ass and refs and role not in ('worktop','fronts','tower','wardrobe','dresser'):
            promote(z,eid,'local_label')
        if role=='ladder' and key in e['elements']:
            item['quantity_status']='unknown'
        if role=='plinth' and key in e['elements']:
            from .consistency import literals
            values={}
            for k,t in available:
                if k in refs:
                    for value,_ in literals(t):values.setdefault(float(value),[]).append(k)
            if len(values)==1:
                mm,ids=next(iter(values.items()))
                if mm>0:z['specifications'][key+'.height']=dict(mm=mm,refs=sorted(ids))
        if eid not in e['elements'].values():
            e['pending_elements'][eid]=dict(role=key,views=q['views'],reason='supply' if item['original']!='make' else 'location_or_scope')
    e['unresolved'].extend(dict(kind='supply',claim=k) for k,d in ass['proposals'].items() if d['original']=='uncertain')

def promote(z,eid,basis):
    d=z['assembly']['proposals'][eid];e=z['effective'];key=d['key']
    if d['held'] or d['original']!='make':return
    d['basis']=basis
    z['source_scope'][eid]=z['claims'][eid]['scope']='make'
    e['elements'][key]=eid
    e['pending_elements'].pop(eid,None)
    return key
