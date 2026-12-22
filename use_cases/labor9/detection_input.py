"""Build only the selected published object, retaining its view ownership."""
import base64, re
from collections import defaultdict,Counter
from pathlib import Path
import pymupdf as pdf
from . import lab
from .freeze_marks import area,intersection,clipped

NOTE=re.compile(r'^(?:מיקום פר|ת[י]?אור פר|גמר |הערות\s*:|כולל תעל|תעלות לד|דלת עובי|חזיתות\s*-|ידיות\s*:|description\b|finish\b|notes?\b|описание|отделка|примечания)',re.I)
CONTACT = re.compile(r'@|www\.|https?://|05\d[- ]?\d{7}|(?<!\d)\+?\d(?:[- ().]*\d){8,}(?!\d)', re.I)
REFERENCE = re.compile(r'^(?:legend|מקרא|условные обозначения|экспликация|project|проект|פרויקט|'
                       r'drawn by|архитектор|architect|אדריכל|address|адрес|כתובת|client|заказчик|לקוח)\b', re.I)
DIMENSION = re.compile(r'\d\s*(?:[xх×]\s*[^\W\d_]?\.?\s*\d|(?:mm|cm|мм|см|ס[״"]?מ|מ[״"]?מ)\b)', re.I)
COMPONENT = re.compile(r'\b(?:door|drawer|shelv|shelf|cabinet|panel|wardrobe|rail|plywood|veneer|'
                       r'двер|ящик|полк|полоч|шкаф|панел|штанг|фанер|шпон|'
                       r'[ולהב]?(?:דלת|מגיר|מדפ|מדף|ארו[ןנ]|חיפוי|מוט|פורניר))', re.I)


# Explicit hardware specifications outside projections can be resolved locally.
HARDWARE_NOTE = re.compile(r'^(?:אופן פתיחה|ידית|opening method|handles?|способ открывания|ручк[аи])\s*:',re.I)


SPECIFICATION = re.compile(r"^(?:materials?\b|материал|חומר)", re.I)


def sheet_notes(rows, shared, *, local=None, context=False):
    """Only scoped annotations. A page with a foreign view never gains a caption."""
    candidates = []
    supplemental = []
    for obs in rows:
        text = obs['text'].strip()
        if obs['view_ids'] or not text or CONTACT.search(text):
            continue
        if (NOTE.search(text) or context and SPECIFICATION.search(text)) and len(text) <= 155:
            if not shared or re.match(r'^(גמר |finish\b|отделка)', text, re.I):
                candidates.append((text, obs))
        elif (not shared and obs.get('bbox') and len(text) <= 400
              and not any(REFERENCE.search(line.strip()) for line in text.splitlines())
              and sum(ch.isalpha() for ch in text) >= 5
              and (DIMENSION.search(text) or (len(text.split()) >= 3 and COMPONENT.search(text)))):
            candidates.append((text, obs))
        elif not shared and local is not None and len(text)<=155 and HARDWARE_NOTE.search(text):
            supplemental.append((text,obs))

    # OCR often emits a paragraph, lines and words in the same rectangle.
    # Preserve conflicting numbers even when two readings overlap.
    def normalize(s):
        return re.sub(r'[\W_]', '', re.sub(r'(?<=\d)[х×](?=\d)', 'x', s.casefold()))

    def contained(short, long):
        needle, haystack = normalize(short), normalize(long)
        if needle in haystack:
            return True
        # Allow one dropped OCR letter within an otherwise identical line.
        if len(needle) < 20:
            return False
        start = haystack.find(needle[:8])
        if start < 0:
            return False
        window = haystack[start:start+len(needle)+1]
        i = next((i for i, (a, b) in enumerate(zip(needle, window)) if a != b), len(window))
        return needle == window[:i] + window[i+1:]

    kept = []
    for text, obs in sorted(candidates+supplemental, key=lambda pair: (-len(normalize(pair[0])), -area(lab.coords(pair[1]["bbox"])) if pair[1].get("bbox") else 0)):
        box = lab.coords(obs['bbox']) if obs.get('bbox') else None
        digits = re.findall(r'\d+(?:[.,]\d+)?', text)
        if box and area(box) > 0 and any(
                other and area(intersection(box, other)) >= .85 * area(box)
                and (not digits or any(digits == values[i:i+len(digits)] for i in range(len(values))))
                and contained(text, literal)
                for literal, other, values in kept):
            continue
        kept.append((text, box, digits))
    chosen = {text for text, _, _ in kept}
    if local is not None:
        local.extend(dict.fromkeys(t for t,_ in supplemental if t in chosen))
    return list(dict.fromkeys(text for text, _ in candidates if text in chosen))


def scoped_depth(rows, measurements, selected, page):
    """A detached depth note is local only if all dimensioned views for
    that value on this page belong to this card. Never attach by proximity."""
    from .measured_case import depth_note
    notes = [f'p{page} '+text for text in sheet_notes(rows, False)
             if DIMENSION.search(text)]
    note = depth_note(notes,{page})
    if not note:return []
    views = {v for m in measurements if m['value_mm']==note['value_mm'] for v in m['view_ids']}
    if not views or not views.issubset(selected):return []
    return [notes[int(row['source_id'].split('.')[1].split(':')[0])] for row in note['sources']]


def orientation(rows):
    # Long alphabetic annotation baselines vote; digits can be dimension labels.
    tally=Counter()
    for x in rows:
        if not x.get('bbox') or sum(a.isalpha() for a in x['text'])<5:continue
        l,t,r,b=lab.coords(x['bbox'])
        if r-l>1.7*(b-t):tally[0]+=1
        if b-t>1.7*(r-l):tally[90]+=1
    if not tally:return None
    angle,count=tally.most_common(1)[0]
    return angle if count>=3 and count>=1.5*tally[90-angle] else None

def validate_cards(views, cards, *, company, run):
    """Check every selected view before starting paid work on a document."""
    for card in cards:
        lab.require(card['company_id']==company and card['run_id']==run,'foreign card')
        for page in card['evidence_page_refs']:
            for v in page['source_view_ids']:
                lab.require(v in views and views[v]['page_number']==page['page_number'],'wrong view page')


def selected_pages(registry, cards):
    """Whole-sheet context never crosses a selection boundary."""
    selected = defaultdict(set)
    for card in cards:
        for page in card["evidence_page_refs"]:
            selected[page["page_number"]].add(card["object_id"])
    requested = {v for card in cards for p in card["evidence_page_refs"] for v in p["source_view_ids"]}
    blocked = {v["page_number"] for v in registry["views"] if v["visual_group_id"] not in requested}
    return {pg:owners for pg,owners in selected.items() if pg not in blocked}


def shelf_sections(registry, pages):
    """Read an unqualified shelf section, even when its caption sits outside the crop."""
    from ..estimation_cb_geometry_parts import dimension
    caption = re.compile(r"(?:shel(?:f|ves) (?:cross[- ]?)?section|(?:cross[- ]?)?section of (?:the )?shelves"
                         r"|(?:сечение|разрез) пол(?:ок|ки)|חתך (?:ה)?מד(?:ף|פים))", re.I)
    views = {v["visual_group_id"]:v for v in registry["views"] if v["page_number"] in pages}
    measured = defaultdict(dict)
    for row in registry.get("measurements", ()):
        if len(row.get("view_ids",()))==1 and (row.get("value_mm") or 0)>0:
            measured[row["view_ids"][0]][row["value_mm"]] = row["id"]
    result = defaultdict(dict)
    for text in registry.get("observations", ()):
        page = text["page_number"]
        if (page not in pages or not text.get("bbox") or text.get("status")!="retained"
                or not caption.fullmatch(" ".join(text["text"].strip("* :.").split()))):
            continue
        ids = text.get("view_ids") or []
        if not ids:
            # Associate only a caption directly against one view edge.
            x,y,r,b = lab.coords(text["bbox"])
            for key,v in views.items():
                if v["page_number"]!=page:
                    continue
                left,top,right,bottom = lab.coords(v["bbox"])
                if ((left <= (x+r)/2 <= right and 0 <= max(top-b,y-bottom) <= b-y)
                     or (top <= (y+b)/2 <= bottom and 0 <= max(left-r,x-right) <= r-x)):
                    ids.append(key)
        if (len(ids)==1 and ids[0] in views and views[ids[0]]["page_number"]==page
                and len(measured[ids[0]])==1):
            (mm,ref), = measured[ids[0]].items()
            result[page][mm] = dimension(mm,"printed_dimension",[text["id"],ids[0],ref])
    return {pg:next(iter(rows.values())) for pg,rows in result.items() if len(rows)==1}


def sheet_context(registry, cards, source):
    """Keep captions in context whenever every view on a sheet was selected."""
    pages = sorted(selected_pages(registry,cards))
    if not pages:
        return {}
    from PIL import Image, ImageDraw
    from io import BytesIO
    frames = {r["page_number"]:r["fusion_dimensions"] for r in registry["coordinate_frames"]}
    result = {}
    by_page = defaultdict(list)
    for obs in registry["observations"]:
        by_page[obs["page_number"]].append(obs)
    with pdf.open(source) as doc:
        for pg in pages:
            rows = by_page[pg]
            notes = [s for s in sheet_notes(rows, False, context=True) if not REFERENCE.search(s)]
            private = [r for r in rows if CONTACT.search(r["text"]) or REFERENCE.search(r["text"])]
            if any(not r.get("bbox") for r in private):
                result[pg] = (notes, None)
                continue
            page = doc[pg-1]
            scale = min(1.5, 1152 / max(page.rect.width, page.rect.height))
            pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csRGB, alpha=False)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            draw = ImageDraw.Draw(image)
            for row in private:
                dims = frames[pg]
                rect = [int(x*n/d) for x,n,d in zip(lab.coords(row["bbox"]),image.size*2,
                                                (dims["width"],dims["height"])*2)]
                draw.rectangle(rect,fill="white")
            out = BytesIO()
            image.save(out,"PNG")
            result[pg] = (notes, base64.b64encode(out.getvalue()).decode())
    return result


def build(cf,cards,source,*,company,run,angles=None):
    blob=Path(source).read_bytes()
    lab.validate_scope(cf,company_id=company,run_id=run,source_sha256=lab.digest(blob))
    views={v['visual_group_id']:v for v in cf['views']}
    sizes={row['page_number']:tuple(row['fusion_dimensions'][k] for k in ('width','height'))
           for row in cf['coordinate_frames']}
    observations=cf['observations'];by_page=defaultdict(list)
    for row in observations:by_page[row['page_number']].append(row)
    validate_cards(views,cards,company=company,run=run)
    registry=lab.snapshot_digest(cf)
    index={q['id']:q for q in observations}
    # File Review already established membership. Never regroup or add a
    # neighbouring card when an operator selects one published object.
    lab.require(len(cards)==1,'select one published object')
    ids=[v for p in cards[0]['evidence_page_refs'] for v in p['source_view_ids']]
    lab.require(ids and len(ids)==len(set(ids)),'missing or duplicate source views')
    boxes={v:lab.coords(views[v]['bbox']) for v in sorted(ids)}
    taken=set()
    card,=cards
    with pdf.open(stream=blob,filetype='pdf') as doc:
        key=card['object_id']
        review=[]
        quantity=card['quantity']
        lab.require(quantity and quantity>0,'invalid quantity')
        media=[];regions={};labels=[];readings=[];mapping={};notes=[];omitted=[]
        for v,frame in sorted(boxes.items()):
            pg=views[v]['page_number'];page=doc[pg-1]
            original=lab.coords(views[v]['bbox'])
            angle=(angles or {}).get(v,(angles or {}).get(pg,orientation(by_page[pg])))
            if angle is None:review.append('orientation:'+v);angle=0
            lab.require(angle in (0,90,180,270),'unsupported rotation')
            w,h=sizes[pg]
            clip=pdf.Rect(*(a*b/c for a,b,c in zip(frame,[page.rect.width,page.rect.height]*2,[w,h]*2)))
            png=page.get_pixmap(matrix=pdf.Matrix(1.5,1.5).prerotate(angle),clip=clip).tobytes('png')
            media.append(dict(view=v,page=pg,png=base64.b64encode(png).decode(),sha256=lab.digest(png)))
            regions[v]=dict(page=pg,frame=frame,original=original,rotate=angle,source_size=[w,h])
            def local(b):
                part=clipped(b,frame,False)
                if part is None:return
                for _ in range(angle//90):
                    x,y,r,t=part;part=[1000-t,x,1000-y,r]
                return part
            for obs in by_page[pg]:
                if not obs.get('bbox') or v not in obs['view_ids'] or not any(c.isalpha() for c in obs['text']):continue
                pos=local(lab.coords(obs['bbox']))
                if pos:labels.append([obs['id'],v,pos,obs['text']])
            for m in cf['measurements']:
                if v not in m['view_ids']:continue
                if m['view_ids']!=[v] or not all(index[f]['page_number']==pg for f in m['source_ids']):
                    omitted.append(m['id']);continue
                if m.get('normalized_bbox'):
                    l,t,r,b=original
                    box=[a*s+o for a,s,o in zip(lab.coords(m['normalized_bbox']),[r-l,b-t]*2,[l,t]*2)]
                else:box=lab.coords(index[m['source_ids'][0]]['bbox'])
                pos=local(box)
                if not pos or area(intersection(frame,box))<=.5*area(box):
                    omitted.append(m['id']);continue
                lab.require(m['id'] not in taken,'duplicate observation owner')
                taken.add(m['id'])
                mid=f'M{len(readings)+1:02}';mapping[mid]=m['id']
                readings.append([mid,[v],m['original_text'],m['value_mm'],pos,m.get('lane')])
        local_notes=[]
        depth_notes=[]
        for pg in sorted({m['page'] for m in media}):
            shared=any(v not in boxes and obj['page_number']==pg for v,obj in views.items())
            hardware=[]
            notes.extend(f'p{pg} '+text for text in sheet_notes(by_page[pg], shared,local=hardware))
            local_notes.extend(f'p{pg} '+text for text in hardware)
            if shared:
                depth_notes.extend(scoped_depth(by_page[pg],cf['measurements'],boxes,pg))
        ev=dict(item=key,quantity=quantity,unit_hint=cf['unit_context']['effective_unit'],
            card_hint=card['object_name'],
            sheet_text=list(dict.fromkeys(notes)),views=[dict(view=m['view'],page=m['page']) for m in media],
            readings=readings,labels=labels)
        lab.require(not re.search(r'@|www\.|https?://|05\d[- ]?\d{7}',str(ev)),'contact text')
        pack=dict(evidence=ev,media=media)
        yield pack,dict(object=key,company=company,run=run,source_objects=[key],source_sha256=cf['source_sha256'],
            package_sha256=lab.snapshot_digest(pack),registry_sha256=registry,crop_frames=regions,
            measurement_ids=mapping,local_notes=local_notes,depth_notes=depth_notes,outside=omitted,review=review,mark=None,
            source_quantities=[dict(id=x['object_id'],value=x.get('quantity'),explicit=x.get('quantity_explicit')) for x in cards])
