"""Detection V12. Prepare Membership evidence without rewriting the raw OCR."""
from collections import Counter, defaultdict
from hashlib import sha256
from html import unescape
from io import BytesIO
import re

from PIL import Image, ImageOps

from agents.detection_coordinates import PixelMap
from agents.detection_shared_sources import rectangle
from use_cases.manufacturing_lexicon import manufacturing_signal


_TABLE = re.compile(r'<(?:table|tr|td|th)\b', re.I)
_TAG = re.compile(r'<(/?)(table|thead|tbody|tfoot|tr|td|th|br|span|p|b|i|strong|div)\b([^>]*)>', re.I)
_SEQUENCE = re.compile(r'(?<!\d)\d{1,5}(?:/\d{1,5}){31,}(?!\d)')
_CONTACT = re.compile(r'(?:https?://|www\.)\S+|[^\s@]+@[^\s@]+\.[^\s@]+', re.I)
_LEGAL = re.compile(r'^(?:©|copyright\b|all rights reserved\b|все права защищены|לחברת .{1,30} זכויות היוצרים)', re.I)


def plain_table(text):
    """Encode cells and row breaks, including blank cells and span metadata."""
    if not _TABLE.search(text):
        return ' '.join(text.split())
    def tag(m):
        end, name, attrs = m.groups()
        name = name.lower()
        if end:
            return ' | ' if name in ('td','th') else ' ; ' if name == 'tr' else ' '
        if name == 'br':
            return ' / '
        spans = re.findall(r'''(rowspan|colspan)\s*=\s*["']?(\d+)''', attrs, re.I)
        return ' '.join(f'{k}={v} ' for k,v in spans)
    return ' '.join(unescape(_TAG.sub(tag, text)).split())


def _runaway(value):
    def sequence(m):
        nums = list(map(int,m[0].split('/')))
        if sum(v == u+1 for u,v in zip(nums, nums[1:])) >= .95*(len(nums)-1):
            return ' '
        return m[0]
    return _SEQUENCE.sub(sequence, value)


def _clean(row, peers):
    raw = row['text']
    text = plain_table(raw)
    if not row.get('source','').startswith('mistral') or len(raw) < 200:
        return text, None
    box = rectangle(row.get('bbox'))
    if not box:
        return text, None
    # Check the anomalous block against all lines in the same region, not
    # just one identically sized line. Never drop a disputed dimension by size.
    nearby = []
    for other, b in peers:
        if box[0] <= (b[0]+b[2])/2 <= box[2] and box[1] <= (b[1]+b[3])/2 <= box[3]:
            nearby.append(other)
    if not nearby:
        return text, None
    competing = ' '.join(x['text'] for x in nearby)
    reduced = _runaway(text)
    reason = None
    if reduced != text and _runaway(competing) == competing and len(text) > 3*len(competing):
        text, reason = ' '.join(reduced.split()), 'unsupported_numeric_sequence'
    if text.lower().count('www.') >= 8 and competing.lower().count('www.') < 2:
        text = re.sub(r'(?: /){3,}', '', ' '.join(_CONTACT.sub(' ',text).split()))
        reason = 'repeated_contact'
    if _TABLE.search(raw) and len(text) > 4*len(competing):
        # Test repetitive prose even if the generated row numbers differ.
        lines = [s.strip(' |') for s in text.split(' ; ') if s.strip(' |')]
        keys = [re.sub(r'\d+', '#',s) for s in lines]
        counts = Counter(keys)
        repeated = {k for k,n in counts.items() if n>=8 and len(k)>30
                    and not manufacturing_signal(k) and len(k.split())>=6}
        if repeated:
            text = ' ; '.join(s for s,k in zip(lines,keys) if k not in repeated)
            reason = 'unsupported_repeated_prose'
    if _TABLE.search(raw) and text.count(' / ') >= 8:
        # Within a single table cell retain one exact copy and the repeat
        # count. Never fold cell boundaries, dimensions or material choices.
        from itertools import groupby
        folded = []
        for literal, group in groupby(text.split(' / ')):
            count = sum(1 for _ in group)
            if count >= 6 and len(literal) >= 6 and '|' not in literal and not manufacturing_signal(literal):
                folded.append(f'{literal} [OCR x{count}]')
                reason = reason or 'identical_lines'
            else:
                folded.extend([literal]*count)
        text = ' / '.join(folded)
    return (text if re.search(r'\w',text) else ''), reason


def prepare_facts(facts):
    peers = defaultdict(list)
    for row in facts:
        if row.get('source') in ('google_page','google_crop','native_pdf_text'):
            if box := rectangle(row.get('bbox')):
                peers[row['page_number']].append((row,box))
    kept, audit = [], {}
    for row in facts:
        value, reason = _clean(row,peers[row['page_number']])
        if reason:
            audit[row['fact_id']] = reason
        if value:
            kept.append(row if row['text'] == value else {**row, 'text':value, 'original_text':row['text']})
    return kept, audit


# Only stand-alone service labels. Do not remove dates, product identifiers,
# measurements or notes combining contact information and production terms.
_SERVICE = re.compile(
    r"(?:tel(?:ephone)?|phone|fax|טל|טלפון|פקס|тел[.]?|факс)\s*[:.]?\s*(?:[+()0-9][0-9 ()+.-]{6,})?"
    r"|(?:(?:\+\d{1,4}|0\d{1,3})[- ]\d{6,8})|(?:file name|chief arch[.]?|שם הקובץ|имя файла)"
    r"|(?:all rights reserved|copyright|כל הזכויות שמורות)[. ©0-9]*", re.I)
_ADDRESS = re.compile(r"\d{1,4}\s+[\w .’'-]+\s+(?:street|st[.]?|ave[.]?|road|rd[.]?)\s*[,. ]+\s*[a-z ]+",re.I)


def _image_keys(rows, images, frames):
    # Same literal + same printed location + identical pixels. Keep different
    # physical IDs for ownership even when the model sees just one literal.
    candidates = defaultdict(list)
    for r in rows:
        box = rectangle(r.get('bbox'))
        # Short readings can be joined only when embedded in an identical
        # larger printed region. Never fold dimensions or product codes.
        short_note = len(r['text']) >= 5 and not re.search(r'\d', r['text'])
        if (box and not r.get('visual_group_id') and (len(r['text']) >= 24 or short_note)
                and r.get('location') in ('sheet_annotation','outside_views')):
            candidates[(tuple(box),r['text'])].append(r)
    pages = defaultdict(list)
    for (box,text),items in candidates.items():
        if len({r['page_number'] for r in items})>1:
            for r in items:
                pages[r['page_number']].append((box,text,r['fact_id']))
    first, refs = {}, {}
    for page,items in sorted(pages.items()):
        if not 1 <= page <= len(images):
            continue
        frame = frames.get(page,{}).get('fusion_dimensions')
        if not frame or not frame.get('width') or not frame.get('height'):
            continue
        with Image.open(BytesIO(images[page-1])) as im:
            ImageOps.exif_transpose(im, in_place=True)
            transform = PixelMap((frame['width'], frame['height']), im.size)
            for box,text,key in items:
                if box[2] > frame['width'] or box[3] > frame['height']:
                    continue
                xy = tuple(transform.box(box))
                if len(text) < 24:
                    margin = max(4, xy[3] - xy[1])
                    xy = (max(0,xy[0]-margin), max(0,xy[1]-margin),
                          min(im.width,xy[2]+margin), min(im.height,xy[3]+margin))
                patch = im.crop(xy).convert('L')
                if patch.getextrema()[0] == patch.getextrema()[1]:
                    continue
                sig = (box,text,im.size,xy,sha256(im.crop(xy).convert('RGB').tobytes()).digest())
                prev = first.setdefault(sig,(page,key))
                if prev[0] != page:
                    refs[key]=prev[1]
    return refs


def context_rows(rows, images=(), frames=None):
    """Return presentation copies. Keep location and individual IDs in the ledger."""
    kept, reasons = [], {}
    previous = defaultdict(list)
    for row in rows:
        value = row['text'].strip()
        if (row.get('location') in ('outside_views','sheet_annotation') and
                (_SERVICE.fullmatch(value) or _ADDRESS.fullmatch(value) or
                 ((_CONTACT.fullmatch(value) or (_LEGAL.match(value) and len(value)<160))
                  and not manufacturing_signal(value)))):
            reasons[row['fact_id']] = 'contact_or_copyright'
            continue
        box = rectangle(row.get('bbox'))
        if box and row.get('source') and not row.get('original_text'):
            key = (row['page_number'], row.get('visual_group_id'), tuple(row.get('annotation_ids',())),
                   row.get('location'), value)
            # Same-source readings and ambiguous matches stay independent.
            def same(b):
                area = max((v[2]-v[0])*(v[3]-v[1]) for v in (b,box))
                overlap = max(0,min(b[2],box[2])-max(b[0],box[0])) * max(0,min(b[3],box[3])-max(b[1],box[1]))
                return overlap >= .55*area
            matches = [item for b,item in previous[key] if same(b)]
            if len(matches) == 1 and matches[0]['source'] != row['source'] and row['location']=='inside_view':
                reasons[row['fact_id']] = 'same_region:' + matches[0]['fact_id']
                continue
            previous[key].append((box,row))
        kept.append(row)
    refs = _image_keys(kept, images, frames or {})
    return [dict(r, repeated_from=refs[r['fact_id']]) if r['fact_id'] in refs else r
            for r in kept], dict(excluded=reasons, repeated_from=refs)
