"""Local scope, leader and mounting review for saved Understanding responses.
No fixture IDs, expected answers, provider, OCR rerun, auto-repair or estimate writes.
"""
import re
from .concepts import CLADDING
from .surface_geometry import pixels,rect,anchored_face,leader,detect_profiles,shared_cross

FAMILIES={
'kitchen':r'מטבח|kitchen|кухн',
'cabinet':r'ארון\s*(?:חשמל|שירות)|(?:service|utility|electrical)\s*(?:/ *\w+ *)?(?:cabinet|cupboard)|электрошкаф|шкаф электро',
'mirror':r'מראה|mirror|зеркал',
'rail':r'מסיל|(?:^|\b)(?:rails?|track|runner|cornice)\b|направляющ|карниз',
'cladding':CLADDING,
}
def has(kind,text):
    return bool(re.search(FAMILIES[kind],text,re.I))

def extract_scope(e):
    title=[];notes=[];finishes=[]
    rows=e['sheet_text']
    for i,s in enumerate(rows):
        if re.search(r'^(?:ת[י]?אור|description|описание)',s,re.I):
            title.append(s.split(':',1)[-1] if ':' in s else rows[i+1] if i+1<len(rows) else '')
        if re.search(r'^(?:הערות|notes?|примечан)',s,re.I):notes.append(s)
        if re.search(r'^(?:גמר|finish|отделк)',s,re.I):finishes.append(s)
    return dict(title=' '.join(title),notes=' '.join(notes),finish=' '.join(finishes),
                localized={k:[mid for mid,_,_,text in e['labels'] if has(k,text)] for k in FAMILIES})

def dimension_split(inner,outer,marks):
    """A shared edge and a witnessed dimension through the outer face, within raster rounding."""
    if inner['view']!=outer['view']:return False
    l,t,r,b=inner['box'];x,y,u,v=outer['box']
    if abs(t-y)>2 or abs(b-v)>2 or l<x-2 or r>u+2:return False
    if abs(l-x)<=2 and r<u-2:cut=r
    elif abs(r-u)<=2 and l>x+2:cut=l
    else:return False
    return any(m['view']==inner['view'] and m.get('axis')=='y' and 'line' in m
               and abs(m['line']-cut)<=2 and abs(m['start']-y)<=2 and abs(m['end']-v)<=2
               for m in marks.values())

def inspect(pack,marks):
    e=pack['evidence']
    sheet=extract_scope(e)
    face_data=[];profiles=[];crosses=[];arrows=[]
    views={q['view']:q['projection_hint'] for q in e['views']}
    for media in pack['media']:
        view=media['view']
        ink=pixels(media['png'])
        h,w=ink.shape
        if views[view]=='plan_view':
            for x in detect_profiles(ink,marks,view):
                profiles.append(dict(width=w,height=h,**x))
        if views[view]!='elevation':continue
        labels=[(mid,rect(q,ink),text) for mid,v,q,text in e['labels'] if v==view]
        kitchen=[box for mid,box,text in labels if has('kitchen',text)]
        cross=shared_cross(ink,kitchen)
        if cross:crosses.append(dict(view=view,box=cross,width=w,height=h))
        for mid,box,text in labels:
            if not has('cabinet',text):continue
            face=anchored_face(ink,box)
            if not face:continue
            face_data.append(dict(view=view,box=face,width=w,height=h,label=mid))
        for target in face_data:
            if target['view']!=view:continue
            # Drop smaller contours split by a dimension through the same cabinet.
            a,b,c,d=target['box']
            if any(dimension_split(target,x,marks) or
                   (x['view']==view and x['box']!=target['box'] and x['box'][0]<=a<c<=x['box'][2]
                    and x['box'][1]<=b<d<=x['box'][3]) for x in face_data):
                target['subregion']=True
                continue
            for mid,box,text in labels:
                if has('mirror',text):
                    traced=leader(ink,box,target['box'])
                    if traced:arrows.append(dict(view=view,source=mid,target=target['label'],label_box=box,**traced))
    return dict(sheet=sheet,faces=[z for z in face_data if not z.get('subregion')],arrows=arrows,profiles=profiles,crosses=crosses)

def regions(el,view):
    return [x['box'] for x in el['regions'] if x['view']==view]
def contains_x(el,obj,x):
    x=x*1000/obj['width']
    return any(a<=x<=b for a,_,b,_ in regions(el,obj['view']))

def check(features,out):
    events=[]
    make=[x for x in out['elements'] if x['scope']=='make']
    sheet=features['sheet']
    def signal(module,kind,el,reason):
        events.append(dict(module=module,rule=kind,element=el['id'],detail=reason,kind='review'))
    for el in make:
        name=el['name']
        if has('kitchen',name) and sheet['title'] and not has('kitchen',sheet['title']+' '+sheet['notes']) and sheet['localized']['kitchen']:
            for area in features['crosses']:
                if contains_x(el,area,sum(area['box'][::2])/2):
                    signal('scope','crossed_joinery',el,'Кухонная мебель назначена к изготовлению. Крест охватывает несколько секций, а в описании изделия кухня отсутствует.'+(' В отделке указано совпадение с кухней.' if has('kitchen',sheet['finish']) else ''))
                    break
        if has('rail',name) and has('rail',sheet['notes']) and not has('rail',sheet['title']) and not sheet['localized']['rail']:
            if not any(has(f,sheet['notes']) for f in ['cabinet','cladding','kitchen','mirror']) and not re.search(r'דלת|door|двер',sheet['notes'],re.I):
                signal('scope','unbound_note',el,'В общей заметке упомянута направляющая, но в ней не указан подтверждённый узел изделия. Локальной подписи о направляющей нет. Проверить принадлежность до включения в поставку.')

    # Match a *unique* labelled enclosure to a cabinet across the two projections.
    for face in features['faces']:
        cx=(face['box'][0]+face['box'][2])/2
        targets=[el for el in make if has('cabinet',el['name']) and contains_x(el,face,cx)]
        if len(targets)!=1:continue
        cabinet=targets[0]
        for arrow in features['arrows']:
            if arrow['view']!=face['view'] or arrow['target']!=face['label']:continue
            for el in make:
                if el==cabinet or not has('mirror',el['name']):continue
                ownership=el['name']+' '+el['kind']
                if arrow['source'] not in el['evidence'] and not any(r['element']==el['id'] and arrow['source'] in r['evidence'] for r in out['requirements']):continue
                other=re.search(r'\b(door|partition|side wall|wall panel)\b|דלת|двер|перегород',ownership,re.I)
                side=re.search(r'cabinet sides?|cupboard sides?|side[s]? of (?:the )?(?:cabinet|cupboard)|торц\w* шкафа|דופן הארון',ownership,re.I)
                if other and not side:
                    signal('leader','divergent_owner',el,f'От подписи {arrow["source"]} обе линии приходят на боковые кромки {cabinet["id"]} ({face["label"]}). Назначение зеркала двери или перегородке требует проверки.')
        related=[p for p in features['profiles'] if contains_x(cabinet,p,(p['left']+p['right'])/2)]
        for p in related:
            linked=next((m for m in out['measurements'] if m['id']==p['inner']),None)
            if not linked or linked['element']!=cabinet['id'] or linked['status']!='usable':continue
            owners=[x for x in make if has('cabinet',x['name']) and contains_x(x,p,(p['left']+p['right'])/2)]
            if len(related)!=1 or owners!=[cabinet]:continue
            words=cabinet['name']+' '+cabinet['kind']+' '+cabinet['evidence']+' '+' '.join(r['requirement'] for r in out['requirements'] if r['element']==cabinet['id'])
            if not re.search(r'\b(surface[- ]mounted|projects? (?:out|from)|protrud\w*|proud of|stands? out)\b|накладн|выступа',words,re.I):
                signal('projection','unsupported_flush',cabinet,f'На плане у {p["inner"]} есть выступ относительно соседней линии стены, замкнутый с двух сторон. Встроенный или неуказанный монтаж требует проверки. Числовая глубина не выводится.')
    return events
