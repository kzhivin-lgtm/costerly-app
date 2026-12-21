"""Match physical claims with independent labels, without relying on generated names."""
import re

from .concepts import BODY,SHELF,DRAWER,FRONT,HARDWARE,CLADDING as PANEL,TOP,CABINET_FACE
def contains(pattern,text):return bool(re.search(pattern,text,re.I))

def local_labels(ev,claim):
    for ref,v,(a,b,x,y),text in ev['labels']:
        if any(r['view']==v and r['box'][0]<=(a+x)/2<=r['box'][2] and
               r['box'][1]<=(b+y)/2<=r['box'][3] for r in claim['regions']):
            yield ref,v,text

def subject(text):
    """Restrict type hints to the named object, before location or accessories."""
    return re.split(r'[,;–—]|\s+-\s+|(?<!\S)(?:with|including|for|on|in|at|inside|under|above|near|'
                    r'located|mounted|installed|с|для|в|на|под|над|у|возле|עם|על|בתוך|מתחת|מעל|ליד|באזור)(?=\s)',
                    text,maxsplit=1,flags=re.I)[0].strip()

# A rail mentioned in a description of another item is not its subject.
RUNNERS=(r'^(?:(?:concealed|hidden|drawer|soft.close|full.extension|telescopic|undermount|side.mount)[ -]+)*'
         r'(?:runners?|slides?|glides?)\b|^(?:(?:скрыт\w*|шариков\w*|телескопическ\w*)\s+)*направляющ\w*|^מסיל(?:ה|ות)\b')

def accessory(el):
    """A runner can occupy exactly the same rectangle as its drawer."""
    name=subject(el['name'])
    kind=subject(el.get('kind',''))
    return (contains(RUNNERS,kind) or contains(RUNNERS,name)) and not (
        contains(FRONT,kind) or contains(FRONT,name) or contains(BODY,kind))

# Physical identity is narrower than a routing family. "Unknown" on both
# sides is not enough to equate a fitting with the board that carries it.
FITTING = (r'\b(?:hardware|fittings?|hinges?|gas[ -]?(?:springs?|lifts?)|handles?|'
           r'фурнитур\w*|петл(?:я|и|ю|ей|ям|ями|ях)|ручк\w*|газлифт\w*|פרזול|ציר(?:ים)?|ידית|ידיות|בוכנ(?:ה|ות))\b')


def identity_class(el):
    """Only distinguish explicit hosts and hardware. Unknowns still require review."""
    if el.get("typed"):
        return "fitting" if el["kind"] in ("handle","hardware") else el["kind"]
    for text in (el.get("kind",""),el.get("name","")):
        head = subject(text)
        if contains(FITTING,head) or contains(RUNNERS,head):
            return "fitting"
        if contains(FRONT,head) or contains(BODY,head) or contains(DRAWER,head) or contains(SHELF,head):
            return "carrier"
    return None


def named_family(el,identify):
    # Consider a finish or fitting only after both head nouns.
    for text in (el.get('kind',''),el['name']):
        head=subject(text)
        if contains(r'\bhardware\b|фурнитур|פרזול',head) and not contains(HARDWARE,head):continue
        if family:=identify(head):return family

def primary_component(text):
    head=subject(text)
    # A lamp may be mounted by a pull, or a pull may have lighting.
    if contains(r'^(?:led\s+(?:strip|channel|light|profile)|lighting\b|подсвет|светодиодн\w* (?:лент|профил)|'
                r'תאורה|תעלת לד|פס לד)',head):return 'lighting'
    if contains(HARDWARE,head):return 'handle'
    if contains(BODY,head) or contains(SHELF,head):return
    if contains(TOP,head):return 'worktop'
    if contains(r'\bdrawers?\b|מגיר(?:ה|ות)|ящик',head) and not contains(r'drawer fronts?|фасад|חזית',head):
        return 'drawers'

# A constituent of a carcass is not a second cabinet.
BOARD = (r"\b(?:carcass|cabinet|wardrobe|casework)[ _-]+(?:side|back|bottom|top|divider)s?(?:[ _-]+panels?)?$|"
         r"^(?:side|back|bottom|top|divider)[ _-]+panels?$|"
         r"^(?:боковин\w*|задн\w* стенк\w*|дно|крышк\w*) (?:шкаф|корпус)\w*|^(?:דופן|גב|תחתית) (?:ה)?ארון")


def constituent(el):
    return any(contains(BOARD,subject(el.get(key,''))) for key in ('kind','name'))


def case_component(el):
    if el.get("typed"):
        return {"cabinet":"cabinet","wardrobe":"cabinet","storage":"cabinet",
                "shelving":"shelving","door":"fronts","drawer_front":"fronts",
                "fixed_panel":"panel","side_panel":"panel","back_panel":"panel",
                "shelf":"shelves","drawer_module":"drawers"}.get(el["kind"])
    if constituent(el):return "panel"
    if accessory(el):return "drawer_slides"
    # The head noun of a type has priority over an incidental parent in a name.
    # A named drawer with a separately described face can own that face.
    # A group described only as panels remains neutral about its mechanism.
    if (contains(DRAWER,el.get('kind','')) and contains(FRONT,el.get('kind',''))
        and contains(DRAWER,subject(el['name'])) and not contains(r'panels?|fronts?|фасад|חזית',subject(el['name']))):
        return 'drawers'
    for text in (el.get('kind',''),el['name']):
        if primary:=primary_component(text):return primary
        text=subject(text)
        if contains(HARDWARE,text):return 'handle'
        if contains(SHELF,text):return 'shelves'
        if contains(BODY,text) and not contains(CABINET_FACE,text):return 'cabinet'
        if contains(FRONT,text):return 'fronts'

def cabinet_by_anchors(elements,refs):
    # Repeated references to registered door callouts disambiguate the body
    # from drawers, a back, and other subcomponents of that same cabinet.
    candidates=[]
    for el in elements:
        if el['scope']!='make' or case_component(el)!='cabinet':continue
        support=set(re.findall(r'\bSF\d+\b',el['evidence'])) & set(refs)
        if len(support)>=2:candidates.append(el['id'])
    if len(candidates)==1:return candidates[0]

def component_role(el,ev,roles,title,has):
    primary=case_component(el)
    if primary in ('drawers','worktop','lighting'):return primary
    if primary in ('handle','drawer_slides','panel'):return
    if primary=='cabinet' and contains(BODY,subject(el.get('kind',''))) and contains(DRAWER,el['name']):return 'cabinet'
    for role in ('plinth','curved_end','outlet','worktop','closure','lighting','drawers','cabinet','kitchen','shelving','storage'):
        # Other established roles use contextual compounds such as
        # "closure under window lintel" and "sideboard top - stone preparation".
        if has(role,subject(el['name']) if role=='lighting' else el['name']):return role
    # Distinguish multi-view assembly claims from callouts on one surface.
    views={roles[r['view']] for r in el['regions']}
    if len(views)>=2 and case_component(el)=='cabinet':
        candidates=[k for k in ('storage','cabinet') if has(k,title)]
        if len(candidates)==1:return candidates[0]
    if el['scope']=='make':
        local=list(local_labels(ev,el))
        options=[k for k in ('plinth','curved_end','outlet','worktop','closure','lighting','shelving','storage')
                 if has(k,el.get('kind','')) and any(has(k,t) for _,_,t in local)]
        if len(options)==1:return options[0]

def grounded_family(el,ev,identify):
    candidates={identify(t) for _,_,t in local_labels(ev,el)}-{None}
    family=named_family(el,identify)
    if family:return family if family in candidates else None
    if len(candidates)==1 and el['scope']=='make':return next(iter(candidates))

def unique_caption(labels):
    """Collapse only copies/fragments of a single caption on a common baseline.

    Input is {ref: (box, literal)} in one view. Two disjoint occurrences,
    conflicting qualifiers or unrelated numbers must remain ambiguous.
    """
    words={k:re.findall(r'\w+',text.casefold()) for k,(_,text) in labels.items()}
    if not words:return None
    def covers(a,b):
        left,top,right,bottom=labels[a][0]
        l,t,r,u=labels[b][0]
        h=min(bottom-top,u-t)
        w=min(right-left,r-l)
        if min(w,h)<=0 or min(bottom,u)-max(top,t)<.75*h or min(right,r)-max(left,l)<.8*w:return False
        seq,part=words[a],words[b]
        return bool(part) and any(seq[i:i+len(part)]==part for i in range(len(seq)-len(part)+1))
    # Check every pair to avoid joining two distinct labels via a long OCR box.
    if any(not (covers(a,b) or covers(b,a)) for a in words for b in words):return None
    return min(words,key=lambda k:(-len(words[k]),k))

def unique_leader_hits(candidates):
    # Merge the same physical leader from two extraction passes. Preserve ambiguity
    # between genuinely distinct targets even if both captions say the same thing.
    groups={}
    for region,notes,start in candidates:
        key=(tuple(region['box']),tuple(sorted(notes)))
        groups.setdefault(key,[]).append((region,notes,start))
    result=[]
    for hits in groups.values():
        if any(max(abs(x-y) for x,y in zip(item[2],hits[0][2]))>1 for item in hits):
            result.extend(hits)
        else:result.append(hits[0])
    return result
