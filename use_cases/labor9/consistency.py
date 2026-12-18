"""Read-only consistency diagnostics for saved Understanding outputs. No model, no mutation."""
import re
from collections import defaultdict
from decimal import Decimal
from itertools import combinations
from .lab import validate, require

# The current Understanding contract emits English descriptions. Handle unit-bearing
# literals only. A bare number in a note may be an identifier, not a length.
LITERAL=re.compile(r'(?<![\w.])(\d+(?:[.,]\d+)?)\s*(mm|cm|m|מ["״”]מ|ס["״”]מ|мм|см)(?!\w)',re.I)
REF=re.compile(r'\b(?:SF\d+|M\d+|E\d+)\b')
def literals(text):
    for m in LITERAL.finditer(text):
        unit=m[2].lower()
        scale=1000 if unit=='m' else 10 if unit in ('cm','см') or unit.startswith('ס') else 1
        yield Decimal(m[1].replace(',','.'))*scale,m
DOOR=re.compile(r'(?<!\w)(?:דלת|doors?|двер[ьи])(?!\w)',re.I)
THICK=re.compile(r'עובי|thick(?:ness)?|толщин\w*',re.I)
def door_thickness(rows):
    """Only unambiguous, unit-bearing door notes. Never infer from a bare number."""
    found={}
    for i,text in enumerate(rows):
        if not DOOR.search(text) or not THICK.search(text):continue
        if re.search(r'ארון|משקוף|frame|cabinet|handle|коробк|шкаф|ручк',text,re.I):continue
        values=list(literals(text))
        if len(values)==1 and values[0][0]>0:
            found.setdefault(float(values[0][0]),[]).append('sheet.'+str(i))
    if len(found)==1:return next(iter(found.items()))

def axis(text):
    words=set(re.findall(r'\b(width|height|depth|deep|wide|tall)\b',text.lower()))
    axes=[key for key,terms in [('width',{'width','wide'}),('height',{'height','tall'}),('depth',{'depth','deep'})] if words&terms]
    return axes[0] if len(axes)==1 else None

def compare(pack,out,marks):
    e=pack['evidence']
    validate(out,e)
    elements={x['id']:x for x in out['elements']}
    readings={x[0]:x for x in e['readings']}
    require(len(readings)==len(e['readings']),'duplicate source IDs')
    info={x['id']:x for x in out['measurements']}
    labels={x[0]:x[3] for x in e['labels']}
    lengths=defaultdict(list)
    events=[]
    bindings=[]
    def flag(key,rule,message,hard=False):
        events.append(dict(key=key,rule=rule,detail=message,kind='conflict' if hard else 'review'))
    def boxes(owner,view):
        return [q['box'] for q in elements[owner]['regions'] if q['view']==view]
    for mid,d in info.items():
        owner=d['element']
        if d['status']=='duplicate':
            identical=[n for n in REF.findall(d['role']+' '+d['basis']) if n in readings and n!=mid and readings[n][3]==readings[mid][3] and readings[n][1]==readings[mid][1]]
            if len(set(identical))!=1 or info[identical[0]]['element']!=owner or info[identical[0]]['status']=='duplicate':
                flag(mid,'duplicate','Нет однозначной исходной записи того же владельца.')
            continue
        if readings[mid][3] is not None:lengths[Decimal(str(readings[mid][3]))].append(mid)
        if d['status']!='usable':continue
        if owner=='?' or elements[owner]['scope'] in ('excluded','context','uncertain'):
            flag(mid,'scope',f'{owner} вне согласованного состава, но размер помечен usable.',True)
            continue
        m=marks.get(mid,{})
        if not m:continue
        role=axis(d['role'])
        if m.get('level') and role in ('width','depth'):
            flag(mid,'level','Треугольная отметка над числом на фасаде. Проверьте вертикальный уровень.')
        if m.get('circle'):
            flag(mid,'marker','В рамке OCR обнаружено кольцо. Возможно, это знак на линии, а не цифра.')
        if m['projection']!='plan_view' or m.get('circle'):continue
        if m.get('axis')=='x' and role=='depth':
            flag(mid,'axis',f'Линия идёт горизонтально от x={m["start"]} до {m["end"]} px. Глубина вдоль этой оси требует подтверждения.')
        q=readings[mid][4]
        x=(q[0]+q[2])/2
        own=boxes(owner,m['view'])
        if not own:continue
        # A printed dimension can be outside its element. Horizontal mismatch
        # alone is a review signal, never automatic reassignment.
        gap=min(max(l-x,x-r,0) for l,_,r,_ in own)
        alternatives=[n for n in elements if n!=owner and any(a<=x<=b and b-a<600 for a,_,b,_ in boxes(n,m['view']))]
        if gap>max(55,2*(q[2]-q[0])) and alternatives:
            flag(mid,'region',f'Центр надписи x={x:g} вне диапазона {owner} по горизонтали. Совпадает по x с {", ".join(alternatives)}. Шкала 0–1000.')
        # A centred dimension reaching across a narrower doorway can belong
        # to the opening even if it is inside the large finish envelope.
        if m.get('axis')=='x':
            span=(m['end']-m['start'])*1000/m['width']
            centre=(m['start']+m['end'])*500/m['width']
            for n in alternatives:
                if not re.search(r'\b(door|opening|window)\b',elements[n]['name'],re.I):continue
                if any(a<=centre<=b and b-a<span for a,_,b,_ in boxes(n,m['view'])) and any(a<centre<b and b-a>1.5*span for a,_,b,_ in own):
                    flag(mid,'opening',f'Внутри широкой зоны {owner} центр линии совпал с проёмом {n}. Нужно проверить привязку.')
                    break
    usable=[k for k in info if info[k]['status']=='usable' and marks.get(k,{}).get('axis')]
    for a,b in combinations(usable,2):
        u,v=marks[a],marks[b]
        if info[a]['element']!=info[b]['element'] or u['view']!=v['view'] or u['axis']!=v['axis']:continue
        if u['start']>v['start']:u,v,a,b=v,u,b,a
        if u['start']<v['start']<v['end']<u['end'] and abs(u['start']+u['end']-v['start']-v['end'])<.1*(u['end']-u['start']):
            flag(a,'nested',f'Линия {a} охватывает {b}. Обе параллельны, имеют общий центр и отнесены к {info[a]["element"]}. Проверьте границу всей зоны и ширину вложенного узла.')

    for i,req in enumerate(out['requirements'],1):
        owner=req['element']
        refs=set(REF.findall(req['evidence']+' '+req['requirement']))
        if owner not in elements or elements[owner]['scope'] in ('excluded','context','uncertain'):
            flag('req','scope_reference',f'Требование {i} назначено {owner} без подтверждённой поставки.',True)
        for ref in sorted(refs):
            if (ref.startswith('M') and ref not in info) or (ref.startswith('SF') and ref not in labels) or (ref.startswith('E') and ref not in elements):
                flag('req','unknown_id',f'Требование {i} ссылается на неизвестный {ref}.',True)
            elif ref in info and (info[ref]['element']!=owner or info[ref]['status'] not in ('usable','duplicate')):
                flag('req','foreign_id',f'Требование {i} для {owner} использует {ref} со статусом {info[ref]["status"]} у {info[ref]["element"]}.',True)
        # Text instructions such as a floor gap can come directly from a label.
        direct=[(ref,labels[ref]) for ref in sorted(refs) if ref in labels]
        if DOOR.search(req['requirement']) and THICK.search(req['requirement']):
            doors=[x['id'] for x in elements.values() if x['scope']=='make' and DOOR.search(x['name'])]
            note=door_thickness(e['sheet_text'])
            if doors==[owner] and note:
                direct.extend((k,e['sheet_text'][int(k.split('.')[1])]) for k in note[1])
        direct.extend((ref,elements[ref]['name']) for ref in sorted(refs) if ref in elements)
        for mm in sorted(set(n for n,_ in literals(req['requirement']))):
            matched=[k for k in lengths[mm] if info[k]['element']==owner and info[k]['status']=='usable']
            local=[k for k in matched if k in refs]
            quoted=[ref for ref,txt in direct if any(n==mm for n,_ in literals(txt))]
            binding=local or quoted or matched
            bindings.append(dict(requirement=i,element=owner,mm=float(mm),sources=binding,explicit=bool(local or quoted)))
            if not binding:
                others=', '.join(k+' → '+info[k]['element'] for k in lengths[mm])
                if others:
                    flag('req','no_owner',f'{owner} требует {mm:g} мм. Нет подходящего размера у этого элемента. Найдены {others}.',True)
                else:
                    flag('req','missing',f'{owner} требует {mm:g} мм без проверяемого источника.')
            elif not local and not quoted:
                flag('req','missing_id',f'{owner} требует {mm:g} мм без прямой ссылки. Кандидаты {", ".join(matched)}.')
            elif len(local)>1:
                flag('req','ambiguous',f'Для {mm:g} мм у {owner} найдено несколько разных записей.')
    for owner,el in elements.items():
        text=el['evidence']
        # Compare an explicit inline dimension with the table only when an ID
        # immediately follows and both descriptions have a single named axis.
        for mm,match in literals(text):
            ref=re.match(r'\s*\(?(M\d+)\b',text[match.end():])
            if not ref or ref[1] not in info:continue
            k=ref[1]
            before=re.search(r'\b(width|depth|height)\s*(?:of|=|:)?\s*$',text[:match.start()],re.I)
            role=axis(info[k]['role'])
            if before and role and before[1].lower()!=role and mm==readings[k][3]:
                flag('axis_text','axis_reference',f'{k} в описании {owner} обозначено как {before[1].lower()}, в таблице как {role}.',True)
        if not re.search(r'\bfloor\b',el['name'],re.I) or not re.search(r'\bgap\b',el['name'],re.I):continue
        targets=re.search(r'\bapplies to\b([E\d,\s&and]+)',text,re.I)
        if not targets:continue
        for n in sorted(set(REF.findall(targets[1]))):
            for k,item in info.items():
                if item['element']==n and item['status']=='usable' and re.search(r'\bbase (offset|gap)\b',item['role'],re.I):
                    for mm,_ in literals(text):
                        if mm!=readings[k][3]:
                            flag('gap','gap_reference',f'{owner} распространяет зазор {mm:g} мм на {n}, у которого низ на {readings[k][3]:g} мм ({k}).')
    return {'events':events,'bindings':bindings}
