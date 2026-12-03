"""Render the human reference from its sole authoritative versioned JSON source."""
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
LABELS={"material":"Материалы и основы","species":"Породы древесины","finish":"Покрытия, отделка и декор",
        "part":"Детали","assembly":"Изделия и сборки","hardware":"Фурнитура и электрические компоненты",
        "operation":"Производственные операции","dimension":"Размеры, единицы и количество",
        "qualifier":"Область действия, условия и исключения","document":"Чертежи и документы",
        "brand":"Бренды и названия серий","color":"Цвета и системы обозначений"}

def render():
    raw=(ROOT/'data/manufacturing_he_v1.json').read_bytes();data=json.loads(raw)
    terms=data['terms'];aliases=sum(len(t['hebrew']) for t in terms)
    lines=['# Ивритский справочник производства и отделки','',
        f"Версия `{data['version']}`. {len(terms)} понятий, {aliases} вариантов написания.",
        'Авторитетный источник: [JSON](../data/manufacturing_he_v1.json). Этот документ генерируется командой',
        '`python tools/render_manufacturing_reference.py`, правки терминов вносятся в JSON.',
        f"SHA256 источника: `{sha256(raw).hexdigest()}`.",'',
        'Это курируемая начальная база, без независимой отраслевой приёмки каждого термина.',
        'Справочник помогает читать документы. Он не является закрытым списком допустимых слов,',
        'каталогом SKU, таблицей цен или основанием для автоматического выбора материала.',
        'Неизвестные слова, исходная цитата, координаты, единицы и область действия сохраняются.','',
        'Смысл зависит от контекста: פשתן внутри шкафа обычно обозначает декор; בד פשתן',
        'в обивке означает ткань. מלמין не определяет основу панели, אקרילי может означать',
        'покрытие или материал. Порода и древесный рисунок не доказывают массив.',
        'שיש бывает общим названием столешницы. Бренд и שווה ערך не определяют точный SKU.',
        'בכל и ללא меняют количество/область действия и исключения, их нельзя терять.','']
    for category,title in LABELS.items():
        lines += ['## '+title,'','| Иврит, варианты | Английское понятие | ID |','|---|---|---|']
        for row in terms:
            if row['category']==category:
                lines.append('| '+', '.join(row['hebrew']).replace('|',r'\|')+' | '+row['english'].replace('|',r'\|')+' | `'+row['id']+'` |')
        lines.append('')
    lines += ['## Источники и проверка','',
        'База объединяет существующую таксономию Coasterly и курируемый отраслевой seed.',
        'Для проверки словоупотребления использованы открытые материалы производителей:',
        '[Lavi](https://www.lvl.co.il/), [Bluran](https://www.bluran.co.il/mirus/cached_content/nav.html),',
        '[Tambour](https://tambour.co.il/מסמכים-טכניים/). Они не подтверждают автоматически каждый термин базы.',
        'Новые значения модели не добавляются в справочник без отдельной проверки и изменения версии.','']
    return '\n'.join(lines)

if __name__=='__main__':
    target=ROOT/'notes/HEBREW_MANUFACTURING_REFERENCE.md'
    target.write_text(render(),encoding='utf-8')
    print(target)
