"""Local source clauses alongside, never in place of, proposal requirements.

A scope is a selector for later analysis, not an allocation to parts. Only
routed, uniquely identified owners get direct bindings. Neither shared notes
nor label fragments establish existence, mounting, quantity of cabinets or BOM.
"""
from functools import lru_cache
import re

from . import lab
from use_cases.manufacturing_lexicon import lookup
from .scenario_router import CABINETS, role, match

HANDLE = r"\b(?:ручек|ручк(?:а|и|ой|ами|у)|handles?|ידית|ידיות)\b"
RAIL_CLAIM = re.compile(r"rod|clothes rail|hanging rail|штанга|מוט",re.I)
SIGNALS = {
    'material':r"фанер|мдф|гипсокартон|plywood|\bmdf\b|butcher.?block|בוצ[׳']?ר|סנדוויץ",
    'finish':r'акрил|acrylic|тониров|масло|\bлак\b|отделк|шпон|finish|veneer|lacquer|stain|грунт|гравир|גמר|פורניר|אקרילי',
    'decor':r'декор|\bdecor\b|פשתן|גוון',
    'hardware':HANDLE+r'|петли|доводчик|толкател|пружин|направляющ|hinge|runner|slide|מסיל|ציר',
    'operation':r'паз|скрытое крепление|подсвет|groove|slot|light(?:ing)?|\bled\b|חריץ|תאור[הת]|תעל(?:ה|ת|ות) לד|מעוגל|צמוד',
    'dimension':r'глубин|толщин|depth|thickness|עומק|עובי',
    'other':r'допуск|примерн|предварител|approval|לאישור|לתיאום',
}
EVERY = r'\b(?:each|every|all)\s+cabinet|кажд\w* шкаф|всех шкаф|כל (?:ה)?ארו(?:ן|נות)'
SHELF = r'shel(?:f|ves)|пол(?:ка|ки|ок|ку)|מדפים|מדף'
TOP = r'worktop|countertop|столешниц|פלטה עליונה|פלטה העליונה'
NEG = r'\b(?:без|кроме|исключить|without|except|exclude[ds]?|no|ללא|בלי|למעט|פרט|לא כולל)\b'
EXCEPTION = r'\b(?:кроме|except|למעט|פרט)\b'
ALT = r'\b(?:or|или|либо|או)\b|эквивалент|equivalent|שווה ערך'
UNCERTAIN = r'\?|примерн|уточн|предварител|approx|verify|optional|לבדיקה|אופציונל'
MATERIAL_SIZE = r'(?:фанер\w*|plywood|mdf|мдф|סנדוויץ|thickness|толщин\w*|עובי)(?:[ \t-]+[^\W\d_]+){0,2}\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(?:мм|mm|מ["״”]מ)(?!\w)'


@lru_cache(maxsize=2048)
def terms(text):
    return tuple(sorted({x['id'] for x in lookup(text,calculation=True)}))


def hook_caption(text):
    """A literal hook specification is not evidence of a clothes rail."""
    return ("hardware.coat_hook" in terms(text)
            and not re.search(NEG+'|'+UNCERTAIN+'|'+ALT,text,re.I))


PULL_SHELF = (r"\b(?:pull[ _-]?out|sliding|extendable)[ _-]+(?:\w+[ _-]+){0,2}(?:shel(?:f|ves)|trays?)\b"
              r"|выдвижн\w*\s+пол(?:к\w*|ок)|מד(?:ף|פים)\s+נשלפ\w*|מדף\s+נשלף")
PIECES = r"\b([1-9]\d?)\s*(?:шт|pcs?|pieces|יחידות)\b"


def tray_specification(data):
    """Count one bank once, whether proposed as a group or as separate trays."""
    candidates = []
    for eid, elem in data.get("elements", {}).items():
        claim = elem.get("proposal") or {}
        if claim.get("scope") == "make" and re.search(
                PULL_SHELF, claim.get("kind", "") + " " + claim.get("name", ""), re.I):
            candidates.append((eid, elem, claim.get("parent")))
    if not candidates or len({p for _,_,p in candidates})!=1:
        return
    eid, elem, parent = candidates[0]
    if not parent or parent not in data["elements"] or any(
            e.get("parent") not in (None,parent) or e.get("possible_same_as")
            or e.get("scope") not in ("make","review") for _,e,_ in candidates):
        return
    regions = {k:[data["observations"][ref] for ref in e.get("source_observations", ())]
               for k,e,_ in candidates}
    views = {r["view"] for group in regions.values() for r in group}
    if not views:
        return
    if len(candidates)>1:
        # Repeated drawings and overlapping regions cannot prove distinct trays.
        common=set.intersection(*({r["view"] for r in group} for group in regions.values()))
        if not common:return
        for v in sorted(common):
            rows=[r for group in regions.values() for r in group if r["view"]==v]
            if len(rows)!=len(candidates) or any(r.get("unit")!="relative_1000" or
                    len(r.get("box") or [])!=4 for r in rows):return
            boxes=sorted((r["box"] for r in rows),key=lambda b:b[1])
            if (any(a[3]>b[1] for a,b in zip(boxes,boxes[1:]))
                    or max(b[0] for b in boxes)>=min(b[2] for b in boxes)):return
    counts, refs = set(), []
    for i, text in enumerate(data.get("evidence", {}).get("sheet_text", ())):
        for line in re.split(r"[;\n]", re.sub(r"^p\d+\s+", "", text)):
            if not re.search(PULL_SHELF, line, re.I):
                continue
            if re.search(NEG + "|" + ALT + "|" + UNCERTAIN + r"|\d\s*[-–/]\s*\d", line, re.I):
                return
            direct = re.findall(r"(?<![\d.,])\b([1-9]\d?)\s+(?:" + PULL_SHELF + ")", line, re.I)
            marked = re.findall(PIECES, line, re.I)
            if direct or marked:
                counts.update(map(int, direct + marked))
                refs.append(f"sheet.{i}")
    if not refs:
        return
    for ref, view, _, text in data["evidence"].get("labels", ()):
        if view in views and re.search(PULL_SHELF, text, re.I):
            if re.search(NEG + "|" + ALT + "|" + UNCERTAIN, text, re.I):
                return dict(owner=parent, element=eid, views=sorted(views), refs=refs+[ref], quantity=None)
            marked = re.findall(PIECES, text, re.I)
            if marked:
                counts.update(map(int, marked))
                refs.append(ref)
    count=next(iter(counts)) if len(counts)==1 else None
    if len(candidates)>1:
        return dict(owner=parent,element=None,members=sorted(regions),views=sorted(common),
                    refs=list(dict.fromkeys(refs)),quantity=count if count==len(regions) else None)
    return dict(owner=parent,element=eid,views=sorted(views),refs=list(dict.fromkeys(refs)),quantity=count)


def clauses(evidence):
    for section,key in [('sheet_text','sheet'),('context','context')]:
        for i,src in enumerate(evidence[section]):
            text=src if isinstance(src,str) else src['text']
            origin='sheet' if isinstance(src,str) else src['kind']
            # Leave shared numbered specifications intact, including parenthetical finishes.
            body=re.sub(r'^p\d+\s+(?:\[[^]]+\]\s*)?','',text)
            chunks=[body] if origin!='sheet' else re.split(r'(?<=[.;!?])\s+(?!\()|\n(?=\S+\s*:)',body)
            # OCR may return a whole finish schedule as a single HTML string.
            # Keep cell text under the original source ID. A material in an
            # adjacent cell cannot qualify the preceding component.
            if origin=="sheet" and re.search(r"<table\b",body,re.I):
                chunks=re.split(r"</?t(?:able|r|d|h)\b[^>]*>",body,flags=re.I)
            for chunk in chunks:
                if chunk.strip() and not (chunk.rstrip().endswith(':') and chunk.count(':')==1):
                    yield origin,key+'.'+str(i),chunk.strip()
    for ref,_,_,text in evidence['labels']:
        if text.strip() and any(match(rx,text) for rx in SIGNALS.values()) and len(text.split())>=2:
            yield 'label',ref,text.strip()


def linked_clauses(evidence):
    """Link syntactically incomplete instructions only on the same sheet.

    Preserve verbatim spans separately. Adjacent complete notes, captions and
    page breaks cannot extend an instruction merely by proximity.
    """
    previous=None
    for origin,ref,text in clauses(evidence):
        if previous:
            a,b,c=previous
            if (a==origin=='sheet' and int(b.split('.')[1])+1==int(ref.split('.')[1])
                    and evidence['sheet_text'][int(b.split('.')[1])].split()[:1]==
                        evidence['sheet_text'][int(ref.split('.')[1])].split()[:1]
                    and re.match(r'^p\d+\s',evidence['sheet_text'][int(ref.split('.')[1])])
                    and match(r'(?:\bfor(?: the| a)?|\bдля|\bעבור(?: גוף)?|\bגוף)\s*$',c)
                    and match(r'^(?:תאורה|lighting|lights?\b|led\b|светильник|подсвет)',text)
                    and ':' not in text):
                yield a,b,c,dict(ref=ref,quote=text)
                previous=None
                continue
            yield a,b,c,None
        previous=(origin,ref,text)
    if previous:
        yield *previous,None


def interpret(text):
    kinds={name for name,rx in SIGNALS.items() if match(rx,text)}
    ids=terms(text)
    if not kinds and not match(NEG+'|'+EVERY+'|'+SHELF+'|'+TOP,text) and 'hardware.wardrobe_rail' not in ids:
        return None
    kinds.update(x.split('.')[0] for x in ids if x.split('.')[0] in
                 {'hardware','material','finish','operation'})
    if not kinds and not match(NEG+'|'+EVERY,text):
        return None
    if 'finish.linen_decor' in ids:
        kinds.discard('finish')
        kinds.add('decor')
    if match(NEG,text):
        kinds.add('exclusion')
    if match(UNCERTAIN,text):
        polarity='uncertain'
    elif match(NEG,text):
        polarity='excluded'
    elif match(ALT,text):
        polarity='alternative'
    else:
        polarity='required'
    return dict(kinds=sorted(kinds or {'other'}),terms=list(ids),polarity=polarity)


def target(text):
    from tools.estimation_casework_geometry import _CABINET_DEPTH
    if _CABINET_DEPTH.search(text):
        return 'matching','cabinet_depth'
    if match(EVERY,text):
        return 'all_cabinets',('internal_shelves' if match(SHELF,text) else 'cabinet')
    if match(TOP,text) and match(SHELF,text):
        return 'located_feature','worktop_and_shelf'
    if match(TOP,text):
        return 'located_feature','worktop'
    if match(SHELF,text):
        if match(r'internal|inside|внутр|בתוך|פנימי',text):
            return 'matching','internal_shelves'
        return 'located_feature','shelf'
    for name,rx in (
        ('handle',r'\b(?:с|with|עם)\s+'+HANDLE),
        ('fronts',r'фасад|fronts?|חזית'),
        ('drawer',r'ящик|drawer|מגיר'),
        ('door',r'\bdoor\b|двер[ьи]|דלת'),
        ('hinge',r'петли|hinge|ציר'),
        ('handle',HANDLE+r'|אופן פתיחה'),
        ('carcass',r'корпус|carcass'),
        ('cabinet_interior',r'פנים הארונות'),
        ('cabinet_depth',r'глубин\w* шкаф|הארונות בעומקים'),
        ('battens',r'סרגלים|рейки|battens'),
        ('lighting',r'подсвет|lighting|\bled\b|תעל(?:ה|ת|ות) לד|תאורה'),
        ('interior',r'גמר פנים|interior finish'),
        ('exterior',r'גמר חוץ|exterior finish'),
    ):
        if match(rx,text):
            return 'matching',name
    return 'item','item'


def extract(packet,routing):
    elements=packet['elements']
    owners={k:family for family,s in routing['scenarios'].items() for k in (*s['roots'],*s['members'])}
    context={}
    for family,path in routing['scenarios'].items():
        for k in path['feature_refs']:
            context.setdefault(k,set()).add(family)
    roots={k for s in routing['scenarios'].values() for k in s['roots']}
    cabinets=sorted(k for k in roots if role(elements[k]) in CABINETS)
    tops=sorted(k for k in owners.keys()|routing['item_features'].keys() if role(elements[k])=='worktop')
    shelves=sorted(k for k in roots if owners[k]=='hanging_shelf')
    records={}
    for origin,ref,quote,continuation in linked_clauses(packet['evidence']):
        text=quote+' '+continuation['quote'] if continuation else quote
        info=interpret(text)
        if not info:
            continue
        key='S'+lab.snapshot_digest([origin,quote,continuation and continuation['quote']])[:16]
        if key in records:
            records[key]['refs'].append(ref)
            if continuation:
                records[key]['continuations'].append(continuation)
            continue
        scope,selector=target(text)
        ids=[]
        review=[]
        # A structure finish does not describe the back, shelves, fronts,
        # slab or hardware. Bind only when exactly one body is in this scope.
        if (selector in ('item','carcass') and 'finish' in info['kinds']
                and any((elements[k].get('proposal') or {}).get('typed') for k in cabinets)
                and match(r'^(?:отделка\s+(?:корпуса|конструкции)|(?:carcass|assembly) finish|'
                          r'finish of (?:the )?(?:carcass|assembly)|גמר (?:גוף|מבנה))\b',text)):
            scope,selector='matching','carcass'
            if len(cabinets)==1:
                ids=cabinets
            else:
                review.append('ambiguous_cabinets')
        if origin not in ('sheet','common'):
            review.append('fragment_or_unlocated')
        if match(EXCEPTION,text) or info['polarity']=='uncertain':
            review.append('qualification')
        # "Hinges without spring" excludes the spring, not the hinges.
        if info['polarity']=='excluded':
            prefix=re.split(NEG,text,maxsplit=1,flags=re.I)[0]
            modifier=re.search(r'\b(?:без пружины|without (?:a )?spring|ללא קפיץ)\b',text,re.I)
            if modifier and selector=='hinge' and len(re.findall(NEG,text,re.I))==1:
                info['polarity']='required'
                info['excluded_modifier']=modifier.group()
            elif (selector=='handle' and match(HANDLE,prefix) and len(re.findall(NEG,text,re.I))==1
                  and re.fullmatch(r'\s*(?:без|without|no|ללא|בלי)\s+push[\s-]*(?:pull|to[\s-]*open)\s*[).;]*',text[len(prefix):],re.I)):
                info['polarity']='required'
                info['excluded_modifier']=text[len(prefix):].rstrip(').;')
            elif match(r'hinge|петли|blum|ציר|drawer|ящик|מגיר',prefix):
                info['polarity']='uncertain'
                review.append('mixed_polarity')
        if selector=='door':
            ids=sorted(k for k in roots if owners[k]=='door')
            if len(ids)!=1:
                review.append('ambiguous_door')
        if scope=='all_cabinets' or selector in ('cabinet_interior','cabinet_depth'):
            ids=cabinets
        elif scope=='located_feature':
            if 'shelf' in selector and len(shelves)==1:
                ids+=shelves
            if 'worktop' in selector and (len(tops)==1 or
                    len({owners[k] for k in cabinets})==1 and all(k in context for k in tops)):
                ids+=tops
            if ('shelf' in selector and not set(ids)&set(shelves) or
                    'worktop' in selector and not set(ids)&set(tops)):
                review.append('ambiguous_owner')
        if selector in ('cabinet_interior','cabinet_depth') and len({owners[k] for k in cabinets})>1:
            review.append('ambiguous_cabinets')
        if scope=='all_cabinets' and not ids:
            review.append('missing_cabinet')
        if scope=='item' and len(roots)!=1:
            review.append('unspecified_scope')
        if scope=='item' and len(roots)==1:
            ids=sorted(roots)
        if selector=='internal_shelves' and scope=='all_cabinets':
            hits=re.findall(r'(?<![\d.,\-])\b(\d+)\s+(?:'+SHELF+r')\b',text,re.I)
            if len(hits)==1 and not match(r'\d\s*[-–/]\s*\d|'+ALT,text):
                info['quantity_per_cabinet']=int(hits[0])
                info['kinds']=sorted((set(info['kinds'])-{'other'})|{'quantity'})
        thickness=re.findall(MATERIAL_SIZE,text,re.I)
        if len(thickness)==1 and info['polarity']=='required' and not review and not match(
                r'\d\s*(?:[-–/×]|[xх])\s*\d|depth|глубин|עומק',text):
            info['thickness_mm']=float(thickness[0].replace(',','.'))
        if review or info['polarity']!='required':
            info.pop('quantity_per_cabinet',None)
        if review:
            ids=[]
        status='review' if review else 'bound' if ids else 'selector'
        # A label fragment is a lookup hint, never another pending order.
        if origin in ('label','unlocated'):
            status='hint'
        records[key]=dict(quote=quote,origin=origin,refs=[ref],scope=scope,selector=selector,
                          continuations=[continuation] if continuation else [],
                          element_ids=sorted(ids),status=status,
                          reasons=review,**info)
    # Do not choose between incompatible quantities or thicknesses. Preserve
    # both source clauses without exposing either as a working value.
    groups={}
    for row in records.values():
        for field in ('quantity_per_cabinet','thickness_mm'):
            if field in row:
                groups.setdefault((row['selector'],tuple(row['element_ids']),field),[]).append(row)
    for (_,_,field),rows in groups.items():
        if len({row[field] for row in rows})>1:
            for row in rows:
                row['reasons'].append('conflicting_'+field)
                row.update(status='review',element_ids=[])
                row.pop(field)
    for key,row in sorted(records.items()):
        families={owners[k] for k in row['element_ids'] if k in owners}
        families.update(f for k in row['element_ids'] for f in context.get(k,()))
        for family in families:
            routing['scenarios'][family]['requirement_ids'].append(key)
    return records
