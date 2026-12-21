"""One documented use per file, inferred only from the supplied source text."""
import re
from ..lab import require

USES={
    'Residential':r'\b(?:apartment|residential|private home|villa|דירת?|וילה|квартир\w*|жилой дом)\b',
    'Retail':r'\b(?:retail|showroom|shop interior|store fit.out|магазин\w*|шоурум\w*|חנות|אולם תצוגה)\b',
    'Office':r'\b(?:office(?:s)?|workplace|офис\w*|[בל]?משרד(?:ים)?)\b',
    'Hospitality':r'\b(?:hotel|restaurant|café|cafe|bar interior|ресторан\w*|гостиниц\w*|кафе|отел[ьяе]|מלון|מסעדה|בית קפה)\b',
    'Public':r'\b(?:school|hospital|public building|museum|больниц\w*|школ\w*|музе[йя]|בית ספר|בית חולים|מוזיאון)\b',
}
HOME_ROOMS={
    'bedroom':r'master bedroom|спальн|חדר שינה|מאסטר הורים',
    'living_room':r'living.room|гостин[ао]я|סלון',
    'dressing_room':r'dressing room|гардеробн|חדר ארונות',
}
EXCEPTION=r'office (?:chair|desk|furniture|mini.?fridge)|home office|офисн\w+ (?:стул|стол|мебел)|מקרר משרדי|משרד ביתי'


def classify(packets):
    rows=sorted(packets,key=lambda p:p['sha256'])
    require(rows and len({p['source']['document'] for p in rows})==1,'mixed source documents')
    signals={}
    for p in rows:
        for i,t in enumerate(p['evidence']['sheet_text']):
            for key,rx in {**USES,**HOME_ROOMS}.items():
                if re.search(rx,re.sub(EXCEPTION,'',t,flags=re.I),re.I):
                    signals.setdefault(key,dict(packet=p['sha256'],ref='sheet.'+str(i),quote=t))
    uses=set(signals)&USES.keys()
    home=len(set(signals)&HOME_ROOMS.keys())>=2
    if home and not uses:
        uses.add('Residential')
    choice=next(iter(uses)) if len(uses)==1 else 'Unknown'
    return dict(document=rows[0]['source']['document'],type=choice,
                basis='conflict' if len(uses)>1 else 'source_text' if choice in signals else
                      'room_combination' if home else 'insufficient_evidence',
                signals=signals,inputs=[p['sha256'] for p in rows])


def qualify(project,element,family,basis,roles):
    # Environment can support a local use, never replace an explicit product role.
    if family=='tv_unit':
        return 'cabinet','tv_use'
    if family!='cabinet' or project['type']!='Retail' or not roles.intersection({'glazing','glass'}):
        return family,basis
    proposal=element.get('proposal') or {}
    if proposal.get('typed'):
        return family,basis
    if re.search(r'merchandise|showcase|product display|экспозиц|демонстрац|תצוגת מוצרים',
                 proposal.get('kind','')+' '+proposal.get('name',''),re.I):
        return 'display_cabinet','retail_display_use_and_glazing'
    return family,basis
