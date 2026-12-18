"""Build only the selected published object, retaining its view ownership."""
import base64, re
from collections import defaultdict,Counter
from pathlib import Path
import pymupdf as pdf
from . import lab
from .freeze_marks import area,intersection,clipped

NOTE=re.compile(r'^(?:מיקום פר|ת[י]?אור פר|גמר |הערות\s*:|כולל תעל|תעלות לד|דלת עובי|חזיתות\s*-|ידיות\s*:|description\b|finish\b|notes?\b|описание|отделка|примечания)',re.I)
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

def build(cf,cards,source,*,company,run,angles=None):
    blob=Path(source).read_bytes()
    lab.validate_scope(cf,company_id=company,run_id=run,source_sha256=lab.digest(blob))
    views={v['visual_group_id']:v for v in cf['views']}
    sizes={row['page_number']:tuple(row['fusion_dimensions'][k] for k in ('width','height'))
           for row in cf['coordinate_frames']}
    observations=cf['observations'];by_page=defaultdict(list)
    for row in observations:by_page[row['page_number']].append(row)
    for card in cards:
        lab.require(card['company_id']==company and card['run_id']==run,'foreign card')
        for page in card['evidence_page_refs']:
            for v in page['source_view_ids']:
                lab.require(views[v]['page_number']==page['page_number'],'wrong view page')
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
        for pg in sorted({m['page'] for m in media}):
            shared=any(v not in boxes and obj['page_number']==pg for v,obj in views.items())
            for obs in by_page[pg]:
                text=obs['text'].strip()
                if obs['view_ids'] or not NOTE.search(text) or len(text)>155:continue
                if shared and not re.match(r'^(גמר |finish\b|отделка)',text,re.I):continue
                notes.append(f'p{pg} '+text)
        ev=dict(item=key,quantity=quantity,unit_hint=cf['unit_context']['effective_unit'],
            card_hint=card['object_name'],
            sheet_text=list(dict.fromkeys(notes)),views=[dict(view=m['view'],page=m['page']) for m in media],
            readings=readings,labels=labels)
        lab.require(not re.search(r'@|www\.|https?://|05\d[- ]?\d{7}',str(ev)),'contact text')
        pack=dict(evidence=ev,media=media)
        yield pack,dict(object=key,company=company,run=run,source_objects=[key],source_sha256=cf['source_sha256'],
            package_sha256=lab.snapshot_digest(pack),registry_sha256=registry,crop_frames=regions,
            measurement_ids=mapping,outside=omitted,review=review,mark=None,
            source_quantities=[dict(id=x['object_id'],value=x.get('quantity'),explicit=x.get('quantity_explicit')) for x in cards])
