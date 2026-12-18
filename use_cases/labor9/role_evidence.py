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

def case_component(el):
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
    if primary=='handle':return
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
    for text in (el.get('kind',''),el['name']):
        family=identify(text)
        if family in candidates:return family
    if len(candidates)==1 and el['scope']=='make':return next(iter(candidates))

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
