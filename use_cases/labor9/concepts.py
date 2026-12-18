"""Common multilingual concepts. Source text is never rewritten."""
import re, unicodedata

OPEN_SHELF=r'ספרי+ה\s+פתוחה|מדפים פתוחים|\bopen[ -]+(?:book[ -]*)?(?:case|shel(?:f|ves|ving))s?\b|открыт\w*\s+(?:книжн\w*\s+)?(?:стеллаж|полк)'
CLADDING=r'wall[ -]+(?:cladding|panell?ing|panels?)|cladding panel|חיפוי\s+(?:ל?ה?)קיר(?:ות)?|облицовк\w* стен|стенов\w* панел'
BODY=r'\b(?:cabinet|cupboard|wardrobe|carcass|casework|sideboard|closet)s?\b|ארון|מזנון|шкаф|корпус|тумб'
SHELF=r'\b(?:book[ -]*)?shel(?:f|ves|ving)\b|מדפ|полк'
FRONT=r'\bdoors?\b|\bfronts?\b|фасад|двер|דלת|חזית'
HARDWARE=r'handles?|ручк|ידית'
DRAWER=r'\bdrawers?\b|מגיר(?:ה|ות)|ящик'
TOP=r'countertop|worktop|משטח (?:כיור|אבן)|столешниц'
CABINET_FACE=r'(?:cabinet|cupboard|wardrobe)\s+(?:doors?|fronts?)\b|(?:חזית|דלת)\s+(?:ה)?ארון|дверц|фасад\w* шкафа'
GLASS=r'\bglass\b|זכוכית|стекл[оа]|стёкл'
MIRROR=r'\bmirrors?\b|מראה|מראות|зеркал'
MIRROR_CLADDING=r'חיפוי מראה|\bmirror[ -]+cladding\b|зеркальн\w+ облицовк'
PROJECTIONS={
    'perspective':r'\b(?:axonometric|isometric|perspective|render(?:ing)?)\b|перспектив|аксонометр|изометри|פרספקטיב|איזומטר',
    'plan_view':r'\bplan\b|top[ _-]?view|plan_view|horizontal (?:section|cut)|תכני?ת|מבט על|план\b|вид сверху',
    'elevation':r'elevation|\bfront(?:al)?\b|fa[cç]ade|(?:side|back|rear)[ _-]view|חזית|מבט (?:צד|פנים)|фасад|разв[её]ртк|вид (?:спереди|сбоку|сзади)',
    'section':r'\bsection\b|cross[ -]?section|חתך|разрез|сечени',
}
def projection(name):
    text=unicodedata.normalize('NFKC',name).casefold().strip()
    if text in PROJECTIONS:return text
    if re.search(r'^(?:cross[ -]?section|разрез|חתך)\b',text):return 'section'
    return next((role for role,pattern in PROJECTIONS.items() if re.search(pattern,text)),'unknown')
