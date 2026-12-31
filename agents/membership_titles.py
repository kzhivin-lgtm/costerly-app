"""Extract only corroborated administrative fields. Keep uncertain readings with the drawing."""

import re
from collections import defaultdict
from html import unescape

from agents.detection_page_fusion import valid
from agents.membership_ocr import MARKED_VIEW
from agents.ocr_conflicts import technical
from use_cases.manufacturing_lexicon import manufacturing_signal

FIELDS = {
    "sheet_number": r"sheet\s*(?:no\.?|#|number)|номер листа|лист|מספר גיליון",
    "sheet_title": r"sheet (?:name|title)|drawing title|название листа|שם גיליון|שם הגיליון",
    "item_number": r"item\s*(?:no\.?|#|number)|номер (?:изделия|позиции)|מספר פריט",
    "item_name": r"item (?:name|title)|название изделия|наименование изделия|שם פריט|שם הפריט",
    "projection": r"projection|view|проекция|вид|חזית|מבט|חתך",
    "reference": r"see sheet|см\.? лист|ראה גיליון",
    "quantity": r"qty\.?|quantity|количество|כמות",
    "scale": r"scale|масштаб|קנה מידה",
    "location": r"floor|room|этаж|помещение|קומה|חדר",
    "revision": r"revision|rev\.?|ревизия|מהדורה",
}
FIELD = {k: re.compile(r"^(?:" + x + r")\s*[:#=]\s*([^<>\n]{1,90})$", re.I) for k, x in FIELDS.items()}
META = re.compile(
    r"^(?:date|drawn by|project|project no\.?|checked by|designer|client|approved|name|rev\.?|revision|signature|issue|подпись|дата|заказчик|дизайнер|листов|תאריך|פרויקט|מהדורה|תפוצה|מנהל פרויקט|חתימה)$",
    re.I,
)
ADMIN = re.compile(
    r"^(?:\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}|https?://\S+|@\S+|\S+@\S+\.\S+|www\.\S+)$",
    re.I,
)
SAFEVAL = re.compile(r"^(?:[0-9./-]+|N\.?T\.?S\.?|DRAWN BY [0-9./-]+|[0-9./-]+ \(CROSS\))$", re.I)


def cellrows(txt):
    return [
        [
            " ".join(unescape(re.sub("<[^>]+>", " ", v)).split())
            for v in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.I | re.S)
        ]
        for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", txt, re.I | re.S)
    ]


def parse_fields(text):
    for k, rx in FIELD.items():
        m = rx.fullmatch(text.strip())
        if not m:
            continue
        v = m[1].strip()
        if META.fullmatch(v) or any(re.fullmatch(x, v, re.I) for x in FIELDS.values()):
            continue
        if k == "quantity" and not re.fullmatch(r"[1-9]\d*", v):
            continue
        if k == "scale" and not re.fullmatch(r"\d+\s*[:/]\s*\d+", v):
            continue
        if k in ("sheet_number", "item_number") and not re.fullmatch(r"(?=.*\d)[\w./-]+", v):
            continue
        return [(k, v)]
    return []


def box_inside(a, b):
    return a and b and a[0] >= b[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]


def cleanvalue(t):
    return " ".join(t.split()).casefold()


def convert_stamp(records, matched):
    """Explicit labeled values, never infer sheet codes from nearby product numbers."""
    fields = defaultdict(set)
    attest = set()
    retain = set()
    omit = set()
    parents = defaultdict(list)
    for r in records:
        raw = r["text"].strip()
        if META.fullmatch(raw):
            attest.add(raw.casefold())
        for k, v in parse_fields(raw):
            fields[k].add(v)
        if raw.startswith("<table"):
            cells = cellrows(raw)
            if cells:
                attest.update(k.casefold() for k in cells[0] if META.fullmatch(k))
                for row in cells:
                    if len(row) != 2:
                        continue
                    for a, b in zip(row[::2], row[1::2]):
                        if not b or META.fullmatch(b):
                            continue
                        for k, v in parse_fields(a + ":" + b):
                            fields[k].add(v)
        box = valid(r.get("bbox"))
        if box and " " in raw and "<" not in raw:
            for word in set(raw.split()):
                parents[word].append((box, raw))
    if matched:
        fields["sheet_number"].add(matched)
    if len(attest) < 2 and not matched:
        return None
    # Do not allocate a contested slot or collapse distinct product records.
    if any(len(vals) > 1 for key, vals in fields.items() if key not in ("reference", "projection")):
        return None
    bag = {key: (sorted(z) if len(z) > 1 else next(iter(z))) for key, z in fields.items()}
    residual = []
    for r in records:
        raw = r["text"].strip()
        fid = r["fact_id"]
        b = valid(r.get("bbox"))
        if (
            r["ocr_kind"] in ("dimensions", "labels_marks")
            or r.get("leader_hint")
            or r.get("dimension_chain")
            or MARKED_VIEW.match(raw)
        ):
            retain.add(fid)
            continue
        if parse_fields(raw) or (matched and cleanvalue(raw) == cleanvalue(matched)):
            omit.add(fid)
            continue
        if META.fullmatch(raw) or ADMIN.fullmatch(raw):
            omit.add(fid)
            continue
        if raw.startswith("<table"):
            cells = cellrows(raw)
            # Only collapse metadata tables with recognizable headings. Preserve
            # unrecognized cell sequences, including numbers next to technical text.
            if cells and all(META.fullmatch(k) for k in cells[0] if k) and any(cells[0]):
                for line in cells[1:]:
                    if not any(line):
                        continue
                    if not all(not txt or META.fullmatch(txt) or SAFEVAL.fullmatch(txt) for txt in line):
                        rec = [v for v in line if v]
                        if rec not in residual:
                            residual.append(rec)
                omit.add(fid)
                continue
            retain.add(fid)
            continue
        if r["ocr_kind"] == "materials_technical" or technical(raw) or manufacturing_signal(raw):
            retain.add(fid)
            continue
        # A contained word printed verbatim in a retained local line is redundant.
        if b and any(
            box_inside(b, p) and raw != line and not parse_fields(line) and not META.fullmatch(line)
            for p, line in parents.get(raw, ())
        ):
            omit.add(fid)
            continue
        retain.add(fid)
    if residual:
        bag["other_cells"] = residual
    if retain & omit or len(retain | omit) != len(records):
        raise ValueError("Inconsistent title block coverage")
    return bag, omit
