"""Reproject both OCR providers into the frozen page frame and retain disagreements."""
from collections import defaultdict
from math import isfinite, atan2, degrees

from agents.detection_coordinates import PixelMap, fit_reading
from agents.detection_page_fusion import valid
from agents.detection_shared_sources import KEYS, rectangle


def project_readings(provider, stage, number, readings, page_size, raster_size, window=None):
    w, h = raster_size
    transform = PixelMap(raster_size, page_size)
    window = window or (0, 0, w, h)
    left, top, right, bottom = window
    result = []
    for item in readings:
        value = str(item.get("text") or "").strip()
        if not value:
            continue
        polygon = item.get("polygon", [])
        if polygon:
            xs, ys = zip(*polygon)
            bounds = ([min(xs), min(ys), max(xs), max(ys)]
                      if all(isfinite(v) for v in (*xs, *ys)) else None)
        else:
            bounds = valid(item.get("bbox"))
        iw, ih = item.get("reading_size") or (right-left, bottom-top)
        box = None
        bounds = fit_reading(bounds, iw, ih) if iw and ih else None
        if bounds:
            start = transform.from_window(bounds[:2], window, (iw, ih))
            end = transform.from_window(bounds[2:], window, (iw, ih))
            box = dict(zip(KEYS, transform.bounded(*map(round, start + end)), strict=True))
        result.append(dict(page_number=number,text=value,bbox=box,source=provider+"_"+stage,
                           coordinate_basis="page_pixels" if box else "unlocalized"))
        if provider == 'google':
            projected = result[-1]
            for key in ("word_number", "word_numbers"):
                if key in item:
                    projected[key] = item[key]
            projected.update(confidence=item.get("confidence"), paragraph=item.get("paragraph"),
                             derived_line=bool(item.get("derived_line")), tile=item.get("tile"),
                             source_polygon=polygon, source_size=(iw, ih))
            if len(polygon) == 4 and box:
                projected["polygon"] = [
                    transform.from_window((max(0, min(iw, x)), max(0, min(ih, y))), window, (iw, ih))
                    for x, y in polygon
                ]
                a,b = projected["polygon"][:2]
                if a != b:
                    projected["direction_degrees"] = degrees(atan2(b[1]-a[1], b[0]-a[0])) % 360
        if (box and provider == "google" and stage == "page" and len(polygon)==4
                and item.get("confidence") is not None and sum(c.isalpha() for c in value)>=3):
            dx,dy = (polygon[1][i]-polygon[0][i] for i in (0,1))
            angle = degrees(atan2(dy,dx))
            quadrant = round(angle/90)
            if (dx or dy) and abs(angle-90*quadrant)<12:
                result[-1]["reading_quarter_turn"] = quadrant % 4
    return result


def merge_readings(rows, base_facts):
    # An exact token at approximately the same location can corroborate an existing source.
    # Use size-sensitive overlap so a paragraph cannot absorb an arbitrary word.
    by_text = defaultdict(list)
    def key(row):
        return row["page_number"], " ".join(row["text"].split()).casefold()
    def same(a, b):
        if not a or not b:
            return False
        overlap = max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
        return overlap >= .55*max((a[2]-a[0])*(a[3]-a[1]),(b[2]-b[0])*(b[3]-b[1]))
    for fact in base_facts:
        by_text[key(fact)].append((rectangle(fact.get("bbox")), fact["fact_id"]))
    kept, corroboration = [], defaultdict(set)
    for row in rows:
        bbox = rectangle(row.get("bbox"))
        matches = [ref for pos,ref in by_text[key(row)] if same(pos,bbox)]
        if len(matches) == 1:
            corroboration[matches[0]].add(row["source"])
            continue
        ref = f"paired-{len(kept)+1}"
        kept.append({**row, **({"source_reading_id":row["reading_id"]} if "reading_id" in row else {}),
                     "reading_id":ref})
        by_text[key(row)].append((bbox,ref))
    directions=defaultdict(list)
    for r in rows:
        if "reading_quarter_turn" in r:
            b=rectangle(r["bbox"])
            directions[str(r["page_number"])].append([(b[0]+b[2])/2,(b[1]+b[3])/2,r["reading_quarter_turn"]])
    return {"directions":dict(directions),"readings":kept, "corroboration":{r:sorted(lanes) for r,lanes in corroboration.items()}}
