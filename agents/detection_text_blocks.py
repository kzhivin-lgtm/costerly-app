"""Project corroborated text fragments onto existing whole-caption IDs."""
from collections import defaultdict
import re
import unicodedata

from agents.detection_shared_sources import rectangle


def _literal(text):
    # Keep numbers, punctuation and internal word boundaries. Only measurement
    # separators between digits can use visually identical Latin/Cyrillic x.
    text = unicodedata.normalize("NFC", text).strip()
    text = re.sub(r"^#{1,6}\s+", "", text)
    text = re.sub(r"(?<=\d)\s*[xх×]\s*(?=\d)", "×", text)
    text = re.sub(r"\s+([.,:;])", r"\1", text)
    text = re.sub(r"^(\d+\.)\s*(?=[^\W\d_])", r"\1 ", text)
    return " ".join(text.split())


def _inside(inner, outer):
    x, y, r, b = inner
    left, top, right, bottom = outer
    return (left <= (x+r)/2 <= right and top <= (y+b)/2 <= bottom
            and min(right,r)-max(left,x) >= .8*(r-x)
            and min(bottom,b)-max(top,y) >= .8*(b-y))


def _covers(inner, outer):
    return all(b-a >= .65*(d-c) for a,b,c,d in
               zip(inner[:2], inner[2:], outer[:2], outer[2:]))


def caption_aliases(facts, groups=()):
    """No synthetic text or new IDs. Claims require one complete matching reading.

    A provider's ordered spans must reconstruct the whole caption. Keep competing
    owners, unrelated dimensions and conflicting transcriptions independent.
    """
    frames = defaultdict(list)
    for group in groups:
        if box := rectangle(group.get("bbox")):
            frames[group["page_number"]].append(box)
    pages = defaultdict(list)
    for fact in facts:
        if fact["source"] not in ("mistral_ocr", "native_pdf_text", "google_page"):
            continue
        if fact["kind"] not in ("text", "literal:text") or "<table" in fact["text"].lower():
            continue
        box = rectangle(fact.get("bbox"))
        if not box or fact.get("coordinate_basis") == "unlocalized":
            continue
        page = fact["page_number"]
        owners = tuple(i for i, (x,y,r,b) in enumerate(frames[page])
                       if x <= (box[0]+box[2])/2 <= r and y <= (box[1]+box[3])/2 <= b)
        pages[page].append((fact, box, _literal(fact["text"]), owners))

    claims = []
    parents = defaultdict(set)
    for rows in pages.values():
        for parent, outer, text, owners in rows:
            if parent["source"] == "native_pdf_text" or len(re.findall(r"[^\W\d_]+", text)) < 2:
                continue
            if len(owners) > 1:
                continue
            target = parent["fact_id"]
            lanes = defaultdict(list)
            for item, box, value, scope in rows:
                if item is parent or scope != owners or not _inside(box, outer):
                    continue
                if item["source"] == "mistral_ocr":
                    continue
                if value == text and _covers(box, outer):
                    if item["source"] != parent["source"]:
                        claims.append((target, [item["fact_id"]]))
                    continue
                lanes[item["source"]].append((item, box))
            for spans in lanes.values():
                if len(spans) < 2:
                    continue
                if _literal(" ".join(row["text"] for row,_ in spans)) != text:
                    continue
                boxes = [box for _,box in spans]
                bounds = [op(b[i] for b in boxes) for i,op in enumerate((min,min,max,max))]
                if _covers(bounds, outer):
                    claims.append((target, [row["fact_id"] for row,_ in spans]))

    # Prefer a full original caption over a matching Google line. Reject
    # competing parents as a unit, including every span in the disputed set.
    for target, children in claims:
        for child in children:
            parents[child].add(target)
    candidates = {child: set().union(*(parents.get(p, {p}) for p in choices))
                  for child, choices in parents.items()}
    aliases = {}
    for _, children in claims:
        roots = set().union(*(candidates[c] for c in children))
        if len(roots) == 1 and roots.isdisjoint(parents):
            aliases.update(dict.fromkeys(children, next(iter(roots))))
    return aliases


def working_captions(facts, groups=(), *, evidence=None):
    aliases = caption_aliases(facts, groups)
    if evidence is not None:
        evidence["caption_aliases"] = aliases
    return [row for row in facts if row["fact_id"] not in aliases]
