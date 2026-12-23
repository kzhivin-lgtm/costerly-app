"""File Review is authoritative for membership. Only transform selected source coordinates."""
import base64
import logging
from collections import Counter, defaultdict
from io import BytesIO
from hashlib import sha256
from math import isfinite
from pathlib import Path
from types import SimpleNamespace

import pymupdf
from PIL import Image, ImageDraw

from use_cases.cycle_facts.geometry import _extract_native_geometry, bounds, native_contours
from use_cases.cycle_facts.raster_contours import raster_candidates
from use_cases.cycle_facts.registry import proof_digest, validate_scope
from use_cases.labor9 import preview_enabled
from use_cases.estimation_source_images import CONTACT, REFERENCE, contour_map, measurement_zooms


def coords(box):
    return [box[x] for x in ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")]


def local_box(box, frame, angle):
    if not box:
        return []
    x, y, u, v = frame
    b = [min(1000, max(0, round((n - start) * 1000 / span)))
         for n, start, span in zip(box, [x, y]*2, [u-x, v-y]*2)]
    if b[2] <= b[0] or b[3] <= b[1]:
        return []
    for _ in range(angle // 90):
        b = [1000-b[3], b[0], 1000-b[1], b[2]]
    return b


def orientation(rows):
    votes = Counter()
    for row in rows:
        if row.get("bbox") and sum(x.isalpha() for x in row["text"]) >= 5:
            x,y,r,b = coords(row["bbox"])
            if r-x > 1.7*(b-y):
                votes[0] += 1
            elif b-y > 1.7*(r-x):
                votes[90] += 1
    return 90 if votes[90] >= max(3, 1.5*votes[0]) else 0


def private(row):
    return CONTACT.search(row["text"]) or REFERENCE.search(row["text"].strip())


def render(page, frame, size, angle, rows, overview=False, hidden=()):
    w,h = size
    clip = pymupdf.Rect(*(a*b/c for a,b,c in zip(frame,[page.rect.width,page.rect.height]*2,[w,h]*2)))
    scale = min(1.5, (1152 if overview else 2500) / max(clip.width,clip.height))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale).prerotate(angle),clip=clip,
                          colorspace=pymupdf.csRGB,alpha=False)
    image = Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
    mask(image, rows, frame, angle)
    if hidden:
        draw = ImageDraw.Draw(image)
        for box in hidden:
            if visible := local_box(box, frame, angle):
                draw.rectangle([round(n*p/1000) for n,p in zip(visible, image.size*2)], fill="white")
    return encode(image)


def mask(image, rows, frame, angle):
    draw = ImageDraw.Draw(image)
    for obs in rows:
        if private(obs) and obs.get("bbox"):
            box = local_box(coords(obs["bbox"]),frame,angle)
            if box:
                draw.rectangle([round(x*n/1000) for x,n in zip(box,image.size*2)], fill="white")


def encode(image):
    out = BytesIO()
    image.save(out,"PNG")
    return base64.b64encode(out.getvalue()).decode()


def front_crop(page, paths, frame, size, angle, rows):
    """8.13 drawing coordinates. The original masked crop remains available without contours."""
    crop = [v/n for v,n in zip(frame, size*2)]
    aspect = (crop[3]-crop[1])*page.rect.height / ((crop[2]-crop[0])*page.rect.width)
    if 1100**2 * aspect > 5_000_000:
        return None
    pix, lines, margin = _extract_native_geometry(page, paths, crop, size)
    image = Image.frombytes("RGB", (pix.width,pix.height), pix.samples)
    mask(image, rows, frame, 0)
    candidates = []
    # Planar intersection search is quadratic. Dense drawings keep the raster route.
    if lines and len(lines) <= 1000:
        candidates, *_ = native_contours(page, paths, crop, pix, lines, margin)
    if not candidates:
        candidates = raster_candidates(SimpleNamespace(width=image.width, height=image.height,
                                                       n=3, samples_mv=image.tobytes()))
    if not candidates:
        return None
    for _ in range(angle//90):
        for cell in candidates:
            cell["polygon"] = [(image.height-y, x) for x,y in cell["polygon"]]
            cell["bbox"] = bounds(cell["polygon"])
        image = image.transpose(Image.Transpose.ROTATE_270)
    overlay, visible = contour_map(image, candidates)
    if visible:
        # Retain the source path in the same upright crop coordinates as the preview.
        width, height = image.size
        outlines = {cell["id"]: [[round(1000*x/width, 4), round(1000*y/height, 4)]
                                 for x, y in cell["polygon"]]
                    for cell in candidates if cell["id"] in visible}
        return dict(png=encode(image), overlay=base64.b64encode(overlay).decode(),
                    size=image.size, contours=visible, outlines=outlines)


def reference_axes(page, frame, size, angle, rows):
    """Keep the direction of printed dimensions on assigned plans. Never infer mm from pixels."""
    import re

    # Native text provides the writing direction. Only relay numeric readings already
    # in the permitted evidence for this sheet, at the same location.
    x, y, u, v = frame
    w, h = size
    candidates = defaultdict(list)
    for row in rows:
        if row["view_ids"] or not row.get("bbox") or private(row):
            continue
        a, b, c, d = coords(row["bbox"])
        if x <= (a+c)/2 <= u and y <= (b+d)/2 <= v:
            candidates["".join(row["text"].split())].append((a,b,c,d))
    if not candidates:
        return []
    rect = page.rect
    lines = []
    for block in page.get_text("dict", flags=0)["blocks"]:
        for line in block.get("lines", []):
            label = "".join("".join(s["text"] for s in line["spans"]).split())
            if label not in candidates or not re.fullmatch(r"[0-9]+(?:[.,][0-9]+)?", label):
                continue
            box = pymupdf.Rect(line["bbox"]) * page.rotation_matrix
            pixels = [n*k for n,k in zip(box, [w/rect.width,h/rect.height]*2)]
            px, py = (pixels[0]+pixels[2])/2, (pixels[1]+pixels[3])/2
            if not any(a <= px <= c and b <= py <= d for a,b,c,d in candidates[label]):
                continue
            local = local_box(pixels, frame, angle)
            if local:
                dx, dy = line["dir"]
                vertical = (abs(dy) > abs(dx)) != bool((angle + page.rotation) % 180)
                lines.append([label, "vertical" if vertical else "horizontal", local])
    return lines


def _context_only_views(audit, registry):
    """Presentation-only images can remain on the sheet without becoming items."""
    if not audit or not audit.get("excluded_presentation_render_group_ids"):
        return set()
    if not audit.get("published_view_ids") or proof_digest(audit) != registry.get("detection_proof_sha256"):
        return set()
    published = {v for ids in audit["published_view_ids"].values() for v in ids}
    return set(audit.get("excluded_presentation_render_group_ids") or ()) - published


def prepare(pdf, registry, inputs, company, run, *, detection_audit=None, crop_reader=front_crop):
    if not preview_enabled() or not inputs or not registry:
        raise ValueError("Calculation requires staging and published evidence")
    blob = Path(pdf).read_bytes()
    digest = sha256(blob).hexdigest()
    validate_scope(registry, company_id=company, run_id=run, source_sha256=digest)
    views = {v["visual_group_id"]:v for v in registry["views"]}
    cards, revisions = {}, set()
    for row in inputs:
        payload = row["input_payload"]
        ref = payload["evidence"]["cycle_facts_ref"]
        obj = payload["object"]
        oid, qty = obj["object_id"], obj["quantity"]
        if not (payload["company_id"] == ref["company_id"] == company and
                payload["run_id"] == ref["run_id"] == run and
                ref["source_sha256"] == row.get("original_content_sha256", digest) == digest):
            raise ValueError("Foreign document input")
        if (not oid or oid in cards or not row["input_id"] or row["input_id"] in revisions
                or type(qty) not in (float, int) or not isfinite(qty) or qty <= 0):
            raise ValueError("Invalid item, quantity or revision")
        ids = []
        for page in obj["evidence_pages"]:
            for v in page["source_view_ids"]:
                if v not in views or views[v]["page_number"] != page["page_number"] or v in ids:
                    raise ValueError("Invalid view membership")
                ids.append(v)
        if not ids:
            raise ValueError("Missing selected views")
        revisions.add(row["input_id"])
        cards[oid] = dict(ids=ids, object_id=oid, object_name=obj["object_name"],
                          annotations=payload["evidence"].get("sheet_annotations", []),
                          evidence_page_refs=obj["evidence_pages"], quantity=qty, input_id=row["input_id"])
    pages = {x["page_number"]:x["fusion_dimensions"] for x in registry["coordinate_frames"]}
    observations = defaultdict(list)
    for entry in registry["observations"]:
        observations[entry["page_number"]].append(entry)
    by_id = {row["id"]:row for row in registry["observations"]}
    selected = {v for card in cards.values() for v in card["ids"]}
    # File Review gives supporting drawings a separate owner, outside source_view_ids.
    # They are context for this item, never another product or a Front detection target.
    references = defaultdict(list)
    for vid, view in views.items():
        if view.get("role") == "reference" and view.get("object_id") in cards and vid not in selected:
            references[view["object_id"]].append(vid)
            selected.add(vid)
    hidden = defaultdict(list)
    for vid in views.keys() - selected - _context_only_views(detection_audit, registry):
        hidden[views[vid]["page_number"]].append(coords(views[vid]["bbox"]))
    shared = defaultdict(list)
    for oid, card in cards.items():
        for v in card["ids"] + references[oid]:
            pg = views[v]["page_number"]
            w,h = pages[pg]["width"],pages[pg]["height"]
            shared[pg].append([oid,v,local_box(coords(views[v]["bbox"]),[0,0,w,h],0)])
    packs, contexts, paths = {}, {}, {}
    # Build all evidence before paid requests. PyMuPDF stays on the caller thread.
    with pymupdf.open(stream=blob, filetype="pdf") as doc:
        for pg in shared:
            rows = observations[pg]
            notes = list(dict.fromkeys(
                r["text"] for r in rows
                if not r["view_ids"] and not private(r) and any(c.isalpha() for c in r["text"])
                and (not hidden[pg] or r.get("bbox") and not any(
                    local_box(coords(r["bbox"]), box, 0) for box in hidden[pg]))
            ))
            w,h = pages[pg]["width"],pages[pg]["height"]
            safe = not any(private(r) and not r.get("bbox") for r in rows)
            contexts[pg] = (notes, render(doc[pg-1],[0,0,w,h],[w,h],0,rows,True,hidden[pg]) if safe else None)
        for oid, card in cards.items():
            media, frames, labels, readings = [], {}, [], []
            for v in card["ids"]:
                pg = views[v]["page_number"]
                page = doc[pg-1]
                frame = coords(views[v]["bbox"])
                rows = observations[pg]
                angle = orientation(rows) or 0
                w, h = pages[pg]["width"], pages[pg]["height"]
                try:
                    if pg not in paths:
                        paths[pg] = page.get_drawings()
                    front = crop_reader(page,paths[pg],frame,[w,h],angle,rows)
                except (RuntimeError, ValueError, ArithmeticError, OSError) as exc:
                    # Neutral geometry is optional. Keep the clean crop and labels for both calls.
                    logging.getLogger(__name__).warning("Front contours unavailable (%s)",type(exc).__name__)
                    front = None
                media.append(dict(view=v, page=pg, png=render(page,frame,[w,h],angle,rows),
                                  front=front))
                frames[v] = dict(frame=frame, source_size=[w,h], page=pg, rotate=angle)
                for obs in rows:
                    if v not in obs["view_ids"] or private(obs):
                        continue
                    if any(c.isalpha() for c in obs["text"]):
                        b = coords(obs["bbox"]) if obs.get("bbox") else None
                        labels.append([obs["id"], v, local_box(b, frame, angle), obs["text"]])
            mapping = {}
            for m in registry["measurements"]:
                owners = [v for v in m["view_ids"] if v in frames]
                if not owners or not set(m["view_ids"]) <= frames.keys():
                    continue
                obs = [by_id[x] for x in m["source_ids"] if x in by_id]
                if any(private(r) for r in obs):
                    continue
                # A missing crop position cannot erase the reading. It only suppresses its zoom.
                for v in owners:
                    region = frames[v]
                    raw = next((r["bbox"] for r in obs if r["page_number"]==region["page"] and r.get("bbox")),None)
                    box = local_box(coords(raw) if raw else None, region["frame"], region["rotate"])
                    key = f"M{len(mapping)+1}"
                    mapping[key] = m["id"]
                    readings.append([key,[v],m["original_text"],m.get("value_mm"),box,m.get("lane")])
            reference_images, axes = [], {}
            for vid in references[oid]:
                view = views[vid]
                pg = view["page_number"]
                size = [pages[pg]["width"], pages[pg]["height"]]
                png = render(doc[pg-1], coords(view["bbox"]), size, orientation(observations[pg]) or 0,
                             observations[pg])
                reference_images.append((vid, pg, png))
                axes[vid] = reference_axes(doc[pg-1], coords(view["bbox"]), size,
                                           orientation(observations[pg]) or 0, observations[pg])
            sheet_ids = sorted({views[v]["page_number"] for v in card["ids"] + references[oid]})
            # Pass assigned sheet facts with their original positions, including pure numbers.
            annotations = {}
            for note in card["annotations"]:
                pg = note["page_number"]
                if note.get("administrative") or pg not in sheet_ids:
                    continue
                frame = [0, 0, pages[pg]["width"], pages[pg]["height"]]
                for fact in note.get("source_facts", []):
                    if fact.get("text") and not private(fact):
                        box = local_box(coords(fact["bbox"]), frame, 0) if fact.get("bbox") else []
                        annotations[pg, tuple(box), fact["text"]] = [pg, box, fact["text"]]
            evidence = dict(item=oid, card_hint=card["object_name"], unit=registry["unit_context"]["effective_unit"],
                            sheet_views={str(p):shared[p] for p in sheet_ids},
                            views=[[m["view"],m["page"]] for m in media], labels=labels, readings=readings)
            zoom_source = dict(media=media, evidence=dict(readings=[r for r in readings if r[4]]))
            packs[oid] = dict(card=card, media=media, evidence=evidence, mapping=mapping, frames=frames,
                              references=reference_images, reference_axes=axes, annotations=list(annotations.values()),
                              zooms=list(measurement_zooms(zoom_source)),
                              contexts={p:contexts[p] for p in sheet_ids})
    return packs
