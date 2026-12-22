"""Build clean Island crops and neutral CAD evidence from PDF and Detection."""


from collections import defaultdict
from hashlib import sha256
from math import atan2, ceil, dist
import json

import pymupdf as pdf


EDGE_TOLERANCE = 3
NATIVE_CROP_EDGE_MARGIN_PX = 2
DETECTION_CROP_EDGE_MARGIN_PX = 2


def delta(a,b):
    return b[0]-a[0], b[1]-a[1]

def dot(a,b):
    return a[0]*b[0]+a[1]*b[1]

def cross(a,b):
    return a[0]*b[1]-a[1]*b[0]

def planar_faces(segments, tolerance):
    cuts = [{0., 1.} for _ in segments]
    for i, (a,b) in enumerate(segments):
        u = delta(a,b)
        for j in range(i+1,len(segments)):
            c,d = segments[j]
            v = delta(c,d)
            den = cross(u,v)
            if abs(den)>1e-8:
                t,s = cross(delta(a,c),v)/den,cross(delta(a,c),u)/den
                if 0<t<1 and 0<s<1:
                    cuts[i].add(t)
                    cuts[j].add(s)
            # Snap nearly meeting endpoints to the opposing edge and split at T junctions.
            for start, vec, other_ends, idx in [(a,u,(c,d),i),(c,v,(a,b),j)]:
                for p in other_ends:
                    t=dot(delta(start,p),vec)/dot(vec,vec)
                    if 0<t<1 and abs(cross(vec,delta(start,p))) <= tolerance*dist((0,0),vec):
                        cuts[idx].add(t)
    nodes = []
    graph = defaultdict(set)
    def snap(p):
        for i,q in enumerate(nodes):
            if dist(p,q)<=tolerance:
                return i
        nodes.append(p)
        return len(nodes)-1
    for (a,b),cut in zip(segments,cuts):
        ids=[snap((a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))) for t in sorted(cut)]
        for i,j in zip(ids,ids[1:]):
            if i!=j:
                graph[i].add(j)
                graph[j].add(i)
    for i, ns in graph.items():
        graph[i] = sorted(ns,key=lambda j: atan2(nodes[j][1]-nodes[i][1],nodes[j][0]-nodes[i][0]))
    used=set()
    out=[]
    for i, ns in graph.items():
        for j in ns:
            chain=[]
            a,b=i,j
            while (a,b) not in used:
                used.add((a,b))
                chain.append(nodes[a])
                turns=graph[b]
                a,b=b,turns[(turns.index(a)-1)%len(turns)]
            if len(chain)<3 or (a,b)!=(i,j):
                continue
            area=sum(cross(p,q) for p,q in zip(chain,chain[1:]+chain[:1]))/2
            if area>0:
                out.append((area,chain))
    return out

def bounds(poly):
    return [min(x for x,y in poly), min(y for x,y in poly), max(x for x,y in poly), max(y for x,y in poly)]

def inside(p,poly):
    x,y=p
    hit=False
    for (ax,ay),(bx,by) in zip(poly,poly[1:]+poly[:1]):
        if (ay>y)!=(by>y) and x < (bx-ax)*(y-ay)/(by-ay)+ax:
            hit=not hit
    return hit


def _edge_distance(point, polygon):
    distances = []
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        segment = delta(a, b)
        length2 = dot(segment, segment)
        fraction = max(0., min(1., dot(delta(a, point), segment) / length2)) if length2 else 0.
        distances.append(dist(point, (a[0] + fraction * segment[0], a[1] + fraction * segment[1])))
    return min(distances, default=float("inf"))


def bind_arrow_tip(tip, root, candidates, *, tolerance=.75):
    """Accept contour contact; resolve shared edges from the local arrow shaft.

    Retain every geometric candidate even when no unique owner is supported.
    The incoming side owns a tip terminating on its edge. If the shaft is
    outside all contacting faces, a unique face just beyond the tip can own it.
    """
    distances = {face["id"]: _edge_distance(tip, face["polygon"]) for face in candidates}
    contact = sorted(ident for ident, value in distances.items() if value <= tolerance)
    interior = sorted(face["id"] for face in candidates
                      if distances[face["id"]] > tolerance and inside(tip, face["polygon"]))
    evidence = {"interior_hits": interior, "contact_hits": contact}
    if not contact:
        return {**evidence, "hits": interior, "binding_basis": "interior" if len(interior) == 1 else "unresolved"}
    if len(contact) == 1:
        return {**evidence, "hits": contact, "binding_basis": "boundary_contact"}
    length = dist(tip, root)
    if length:
        step = min(length / 2, 2 * tolerance + .25)
        direction = tuple(value / length for value in delta(tip, root))
        for sign, basis in ((1, "boundary_incoming"), (-1, "boundary_forward")):
            sample = tuple(tip[i] + sign * step * direction[i] for i in (0, 1))
            hits = sorted(face["id"] for face in candidates if face["id"] in contact
                          and inside(sample, face["polygon"])
                          and _edge_distance(sample, face["polygon"]) > tolerance)
            if len(hits) == 1:
                return {**evidence, "hits": hits, "binding_basis": basis}
            if hits:
                break
    return {**evidence, "hits": [], "binding_basis": "ambiguous_boundary"}


def arrow_clusters(vectors):
    # Compatibility adapter for existing geometric callers. Pen weight alone
    # neither proves an annotation nor excludes a physical boundary.
    from tools.estimation_annotation_geometry import annotation_geometry
    annotations, _ = annotation_geometry(vectors)
    groups = defaultdict(list)
    for item in annotations:
        groups[tuple(item["root"])].append((tuple(item["tip"]), vectors[item["shaft_index"]][4],
                                           [vectors[i][4] for i in item["head_indices"]]))
    return groups


def annotation_context(page, paths, crop, pixels):
    """Native text anchors and terminal shapes in the same owned-view frame."""
    clip = pdf.Rect(crop[0]*page.rect.width, crop[1]*page.rect.height,
                    crop[2]*page.rect.width, crop[3]*page.rect.height)
    zoom = 1100 / clip.width
    def point(raw):
        p = pdf.Point(raw) * page.rotation_matrix
        return p.x*zoom-pixels.x, p.y*zoom-pixels.y
    texts, terminals = [], []
    for index, block in enumerate(page.get_text("blocks")):
        if len(block) < 7 or block[6] != 0 or not any(c.isalpha() for c in block[4]):
            continue
        a, b = point(block[:2]), point(block[2:4])
        box = [min(a[0],b[0]), min(a[1],b[1]), max(a[0],b[0]), max(a[1],b[1])]
        if box[2] < 0 or box[0] > pixels.width or box[3] < 0 or box[1] > pixels.height:
            continue
        texts.append({"bbox":box, "text":block[4], "source_ref":f"native-text:{page.number+1}:{index}"})
    for path in paths:
        if not any(item[0] == "c" for item in path["items"]):
            continue
        if path.get("color") != (0.,0.,0.) and path.get("fill") != (0.,0.,0.):
            continue
        a, b = point(path["rect"].tl), point(path["rect"].br)
        width, height = abs(a[0]-b[0]), abs(a[1]-b[1])
        if not (1 <= max(width,height) <= 20 and .7 <= width/max(height,1e-8) <= 1.3):
            continue
        terminals.append({"center":((a[0]+b[0])/2,(a[1]+b[1])/2), "radius":max(width,height)/2,
                          "kind":"dot" if path.get("fill") == (0.,0.,0.) else "circle",
                          "source_path_id":path["seqno"]})
    return texts, terminals

def x_marks(lines, candidates):
    at_node=defaultdict(set)
    for a,b,w,c,i in lines:
        if w < .4 and c==(0.,0.,0.) and dist(a,b)>20:
            key_a=next((p for p in at_node if dist(p,a)<=.75),a)
            at_node[key_a].add(b)
            key_b=next((p for p in at_node if dist(p,b)<=.75),b)
            at_node[key_b].add(a)
    result=[]
    for center,ends in sorted(at_node.items()):
        if len(ends)!=4:continue
        ends=sorted(ends)
        directions=[tuple(v/dist(center,q) for v in delta(center,q)) for q in ends]
        if any(min(dot(a,b) for j,b in enumerate(directions) if j!=i)>-.96 for i,a in enumerate(directions)):
            continue
        sides=[]
        for left in (True,False):
            side=[e for e in ends if (e[0]<center[0])==left]
            if len(side)!=2:break
            sample=((center[0]+sum(a[0] for a in side)/2)/2,
                    (center[1]+sum(a[1] for a in side)/2)/2)
            hits=[c for c in candidates if inside(sample,c['polygon'])]
            if len(hits)!=1:break
            sides.append(hits[0]['id'])
        result.append(dict(center=center,ends=ends,leaf_candidates=sides))
    return result


def extraction(page, paths, r):
    """Read the crop and source segments used by the contour and overlay callers."""
    pixels, lines, _ = _extract_native_geometry(page, paths, r)
    return pixels, lines


def _extract_native_geometry(page, paths, r, detection_frame=None):
    clip=pdf.Rect(r[0]*page.rect.width,r[1]*page.rect.height,r[2]*page.rect.width,r[3]*page.rect.height)
    zoom=1100/clip.width
    pix=page.get_pixmap(matrix=pdf.Matrix(zoom,zoom),clip=clip,alpha=False)
    # A Detection pixel covers more than one pixel in an upscaled crop.
    # Keep the small source-frame margin for native outlines without moving
    # the image, the locked Island, or any annotation coordinates.
    margin_x = margin_y = NATIVE_CROP_EDGE_MARGIN_PX
    if detection_frame is not None:
        margin_x, margin_y = (
            max(NATIVE_CROP_EDGE_MARGIN_PX, ceil(DETECTION_CROP_EDGE_MARGIN_PX * extent * zoom / frame_size))
            for extent, frame_size in zip((page.rect.width, page.rect.height), detection_frame, strict=True)
        )
    pad_x, pad_y = margin_x / zoom, margin_y / zoom
    native_clip = clip + (-pad_x, -pad_y, pad_x, pad_y)
    def point(raw):
        p=raw*page.rotation_matrix
        return p.x*zoom-pix.x,p.y*zoom-pix.y
    v=[]
    for p in paths:
        if p['type'] not in ('s','fs'):
            continue
        if not (p['rect']*page.rotation_matrix+(-.1,-.1,.1,.1)).intersects(native_clip):
            continue
        for k,*pts in p['items']:
            if k=='l':pairs=[pts[:2]]
            elif k in ('re','qu'):
                q=pts[0]
                corners=[q.tl,q.tr,q.br,q.bl] if k=='re' else [q.ul,q.ur,q.lr,q.ll]
                pairs=list(zip(corners,corners[1:]+corners[:1]))
            else:continue
            for a,b in pairs:
                a,b=point(a),point(b)
                if (a == b or max(a[0], b[0]) < -margin_x or min(a[0], b[0]) > pix.width + margin_x
                        or max(a[1], b[1]) < -margin_y or min(a[1], b[1]) > pix.height + margin_y):
                    continue
                v.append((a,b,p['width'] or 0,p['color'],p['seqno']))
    return pix, v, {"x": margin_x, "y": margin_y}


def native_contours(page, paths, crop, pixels, lines, edge_margin_px):
    """Return the neutral outlines used by Front and the source geometry archive."""
    # CAD pen weight is presentation, including zero-width hairlines.
    # Keep thin closed boundaries; validate their geometry below.
    from tools.estimation_annotation_geometry import annotation_geometry
    text_regions, terminals = annotation_context(page, paths, crop, pixels)
    annotations, excluded = annotation_geometry(lines, text_regions=text_regions, terminals=terminals)
    segments = [(a, b) for i, (a, b, _width, color, _) in enumerate(lines)
                if color == (0., 0., 0.) and i not in excluded]
    margin_x, margin_y = edge_margin_px["x"], edge_margin_px["y"]
    faces = [(area, polygon) for area, polygon in planar_faces(segments, .75) if area >= 500
             and all(-margin_x <= x <= pixels.width + margin_x and -margin_y <= y <= pixels.height + margin_y
                     for x, y in polygon)]
    faces.sort(key=lambda row: (bounds(row[1])[1], bounds(row[1])[0], row[0]))
    candidates = [{"id": f"C{i:02}", "area": round(area, 1), "polygon": polygon, "bbox": bounds(polygon)}
                  for i, (area, polygon) in enumerate(faces, 1)]
    return candidates, annotations, len(excluded), len(segments)


def extract_islands(source_pdf, detection, geometry, key, *, allow_raster=False):
    """Produce geometry without labels, expected groups, or prior Analyze outputs."""
    crop_dir = geometry / "full"
    crop_dir.mkdir(parents=True)
    views, paths_by_page, image_boxes = [], {}, {}
    islands = [(obj["object_id"], island) for obj in detection["objects"] for island in obj["islands"]]
    ordered = sorted(islands, key=lambda pair: (pair[1]["page_number"], pair[1]["island_id"]))
    with pdf.open(source_pdf) as document:
        for object_id, island in ordered:
            frame = island["coordinate_frame_pixels"]
            coords = [island["bbox"][name] for name in
                      ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")]
            crop = [value / frame[i % 2] for i, value in enumerate(coords)]
            if not (0 <= crop[0] < crop[2] <= 1 and 0 <= crop[1] < crop[3] <= 1):
                raise ValueError(f"Invalid Detection crop for {island['island_id']}")
            page_number = island["page_number"]
            page = document[page_number - 1]
            if page_number not in paths_by_page:
                paths_by_page[page_number] = page.get_drawings()
            pixels, lines, edge_margin_px = _extract_native_geometry(page, paths_by_page[page_number], crop, frame)
            number = len(views) + 1
            pixels.save(crop_dir / f"{key}-{number:02}.png")
            candidates, annotations, excluded_count, segment_count = native_contours(
                page, paths_by_page[page_number], crop, pixels, lines, edge_margin_px)
            # Never replace CAD, evidence anchors or the original Detection frame.
            if allow_raster and not candidates and not lines:
                if page_number not in image_boxes:
                    image_boxes[page_number] = [pdf.Rect(info["bbox"]) * page.rotation_matrix
                                                for info in page.get_image_info()]
                clip = pdf.Rect(*(v * size for v, size in zip(crop, (page.rect.width, page.rect.height) * 2)))
                if any((clip & box).get_area() >= .5 * clip.get_area() for box in image_boxes[page_number]):
                    from use_cases.cycle_facts.raster_contours import raster_candidates
                    candidates = raster_candidates(pixels)
            grouped = defaultdict(list)
            for annotation in annotations:
                root, tip = annotation["root"], annotation["tip"]
                if 0 <= root[0] <= pixels.width and 0 <= root[1] <= pixels.height:
                    grouped[tuple(root)].append({"xy":tip, "path":lines[annotation["shaft_index"]][4],
                        "arrowhead_paths":[lines[i][4] for i in annotation["head_indices"]],
                        "terminal_type":annotation["terminal_type"], "polyline":annotation["polyline"],
                        **bind_arrow_tip(tip, annotation["polyline"][-2], candidates)})
            leaders = [{"root":root, "tips":sorted(tips, key=lambda t:t["xy"])}
                       for root,tips in sorted(grouped.items())]
            views.append({"view_id": island["island_id"], "object_id": object_id,
                          "bbox_normalized": crop, "coordinate_frame_pixels": frame, "page": page_number,
                          "number": number, "width": pixels.width, "height": pixels.height,
                          "edge_margin_px": edge_margin_px,
                          "candidates": candidates, "arrows": leaders, "x_marks": x_marks(lines, candidates),
                          "annotation_geometry":annotations,
                          "annotation_audit":{"version":"source_annotation_topology_v1",
                              "native_segments":len(lines), "excluded_annotation_segments":excluded_count,
                              "physical_segments":segment_count, "width_is_admission_filter":False}})
    (geometry / "estimation-offline-all-islands-evidence.json").write_text(json.dumps({
        "model_calls": 0, "source_sha256": {key: sha256(source_pdf.read_bytes()).hexdigest()},
        "snap_tolerance_px": .75, "min_contour_area_px2": 500, "documents": {key: views},
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# The same source-line reader serves both pipelines and compatibility imports.
import pymupdf
from itertools import combinations

def arrow_tips(segments, frame_size=None):
    """Find opposed sloping legs that meet at a dimension arrow tip."""
    incident = defaultdict(list)
    for a, b in segments:
        dx, dy = (b[i] - a[i] for i in (0, 1))
        if min(abs(dx), abs(dy)) < .15 or max(abs(dx), abs(dy)) > 45:
            continue
        incident[a].append((dx, dy))
        incident[b].append((-dx, -dy))
    tips = set()
    for point, vectors in incident.items():
        for a, b in combinations(vectors, 2):
            axis = int(abs(a[1]) > abs(a[0]))
            other = 1 - axis
            aspect = frame_size[other] / frame_size[axis] if frame_size else 1
            if (a[axis] * b[axis] > 0 and a[other] * b[other] < 0
                    and abs(a[axis] - b[axis]) <= .2 * abs(a[axis])
                    and .025 <= abs(a[other] / a[axis]) * aspect <= .45
                    and .025 <= abs(b[other] / b[axis]) * aspect <= .45):
                tips.add((axis, point))
    return tips



def path_spans(segments, tips):
    grouped = defaultdict(set)
    for axis, point in tips:
        grouped[axis, round(point[1 - axis], 1)].add(point[axis])
    for (axis, across), positions in grouped.items():
        positions = sorted(positions)
        for start, end in zip(positions, positions[1:]):
            if end - start < 4:
                continue
            line = [(min(a[axis], b[axis]), max(a[axis], b[axis])) for a, b in segments
                    if abs(a[1 - axis] - across) <= 1 and abs(b[1 - axis] - across) <= 1]
            if not any(lo <= start + 1 and hi >= end - 1 for lo, hi in line):
                continue
            span = {"axis": "xy"[axis], "bounds": [start, end], "across": across}
            if end - start <= 35:
                # Short dimensions can have both arrows and the caption outside
                # the measured span. Use the continuous dimension line to find the caption.
                lo, hi = start, end
                for _ in range(len(line)):
                    connected = [(a, b) for a, b in line if a <= hi + 1 and b >= lo - 1]
                    extended = min(a for a, _ in connected), max(b for _, b in connected)
                    if extended == (lo, hi):
                        break
                    lo, hi = extended
                if lo < start - 3 and hi > end + 3:
                    span["caption_bounds"] = [lo, hi]
            yield span



def tick_spans(segments, frame_size):
    """Architectural diagonal ticks intersect a dimension baseline at its ends.

    Work in the crop's physical aspect, independently of PDF pen weight. A tick
    pair alone is insufficient: it must share a continuous axial baseline, then
    printed_spans still requires a nearby source-bound numeric label.
    """
    diagonals = []
    for a, b in segments:
        dx, dy = (b[i] - a[i] for i in (0, 1))
        px, py = abs(dx)*frame_size[0]/1000, abs(dy)*frame_size[1]/1000
        if px >= 1 and py >= 1 and .25 <= px/py <= 4 and max(abs(dx), abs(dy)) <= 45:
            diagonals.append((a, b))
    incident = defaultdict(list)
    for a, b in diagonals:
        incident[a].append((b[0]-a[0], b[1]-a[1]))
        incident[b].append((a[0]-b[0], a[1]-b[1]))
    # CAD exporters may split the slash at the baseline intersection.
    centres = [point for point, vectors in incident.items() if any(
        a[0]*b[0] < 0 and a[1]*b[1] < 0 and
        abs(a[0]*b[1]-a[1]*b[0]) <= .15 * ((a[0]**2+a[1]**2)*(b[0]**2+b[1]**2))**.5
        for a, b in combinations(vectors, 2))]
    found = set()
    for axis in (0, 1):
        other = 1-axis
        baselines = [(a, b) for a, b in segments if abs(a[other]-b[other]) <= .3 and abs(a[axis]-b[axis]) >= 4]
        for a, b in baselines:
            across = (a[other]+b[other])/2
            low, high = sorted((a[axis], b[axis]))
            positions = [round(p[axis], 2) for p in centres
                         if abs(p[other]-across) <= EDGE_TOLERANCE and low-EDGE_TOLERANCE <= p[axis] <= high+EDGE_TOLERANCE]
            for c, d in diagonals:
                # Require a real crossing, not an unrelated line near an end.
                t = (across-c[other])/(d[other]-c[other])
                if not .08 <= t <= .92:
                    continue
                x = c[axis]+t*(d[axis]-c[axis])
                if low-EDGE_TOLERANCE <= x <= high+EDGE_TOLERANCE:
                    positions.append(round(x, 2))
            positions = sorted(set(positions))
            for start, end in zip(positions, positions[1:]):
                if end-start >= 4:
                    key = (axis, start, end, round(across, 2))
                    if key not in found:
                        found.add(key)
                        yield {"axis": "xy"[axis], "bounds": [start,end], "across": across,
                               "notation": "architectural_ticks"}



def printed_spans(page, view, inventory, *, fragmented=False, dimension_halo=False):
    """Bind OCR labels to dimension paths, including separated same-style strokes."""
    left, top, right, bottom = view["bbox_normalized"]
    clip = pymupdf.Rect(left * page.rect.width, top * page.rect.height,
                       right * page.rect.width, bottom * page.rect.height)
    zoom = 1100 / clip.width
    origin = (clip * zoom).irect
    width, height = view["width"], view["height"]
    margin = 15 if fragmented else 0
    limits = [(-margin, 1000 + margin)] * 2
    if dimension_halo and inventory:
        # Include the separately attributed label and its nearby dimension line
        # in the drawing search without moving the view's geometric origin.
        limits = [(min(-margin, *(r["normalized_bbox"][f"top_left_{axis}"] * 1000 - 15 for r in inventory)),
                   max(1000 + margin, *(r["normalized_bbox"][f"bottom_right_{axis}"] * 1000 + 15 for r in inventory)))
                  for axis in "xy"]

    def project(point):
        point = point * page.rotation_matrix
        return (round((point.x * zoom - origin.x0) * 1000 / width, 3),
                round((point.y * zoom - origin.y0) * 1000 / height, 3))

    spans = []
    styled = defaultdict(list)
    for path in page.get_drawings():
        local = []
        for kind, *points in path["items"]:
            if kind == "re":
                rect = points[0]
                points = (rect.tl, rect.tr, rect.br, rect.bl, rect.tl)
            elif kind != "l":
                continue
            projected = list(map(project, points))
            local.extend((a, b) for a, b in zip(projected, projected[1:]) if
                         all(limits[i % 2][0] <= coordinate <= limits[i % 2][1]
                             for i, coordinate in enumerate((*a, *b))))
        if fragmented:
            width_pt = path["width"] or 0
            if path["color"] and max(path["color"]) - min(path["color"]) < .02 and width_pt >= 0:
                styled[(path["color"], round(width_pt, 2))].extend((line, path["seqno"]) for line in local)
        else:
            spans.extend({**span, "native_path_id": path["seqno"]} for span in path_spans(local, arrow_tips(local)))
    for paths in styled.values():
        lines = [line for line, _ in paths]
        for dimension in [*path_spans(lines, arrow_tips(lines, (width, height))),
                          *tick_spans(lines, (width, height))]:
            axis = "xy".index(dimension["axis"])
            across = dimension["across"]
            low, high = dimension["bounds"]
            witnesses = sorted({pid for (a, b), pid in paths
                                if any(abs(point[1-axis] - across) <= 1 and
                                       min(abs(point[axis] - edge) for edge in (low, high)) <= 1 for point in (a, b))})
            spans.append({**dimension, "native_path_ids": witnesses})

    proposed = defaultdict(list)
    for occurrence in inventory:
        if occurrence.get("value_mm") is None or not occurrence.get("normalized_bbox"):
            continue
        box = occurrence["normalized_bbox"]
        center = [(box["top_left_" + axis] + box["bottom_right_" + axis]) * 500 for axis in "xy"]
        choices = []
        for span in spans:
            if occurrence.get("label_axis", span["axis"]) != span["axis"]:
                continue
            axis = "xy".index(span["axis"])
            low, high = span["bounds"]
            caption_low, caption_high = span.get("caption_bounds", (low, high))
            extended_caption = (not low <= center[axis] <= high
                                and caption_low <= center[axis] <= caption_high)
            if extended_caption:
                low, high = caption_low, caption_high
            gap = max(low - center[axis], center[axis] - high, 0)
            across = abs(center[1 - axis] - span["across"])
            if across <= (58 if fragmented or extended_caption else 90) and gap <= (45 if fragmented else 155):
                score = across + 1.8 * gap + .15 * abs(center[axis] - (low + high) / 2)
                choices.append((score, span))
        if choices:
            score, span = min(choices, key=lambda item: item[0])
            proposed[(span["axis"], tuple(span["bounds"]), span["across"])].append((score, {
                **span, "view_id": view["view_id"], "page": view["page"],
                "label": occurrence["original_text"], "value_mm": float(occurrence["value_mm"]),
                "source_id": occurrence["occurrence_id"], "source_refs": occurrence["source_refs"],
                "unit_basis": occurrence["unit_basis"],
                **({"render_basis": occurrence["render_basis"]} if occurrence.get("render_basis") else {}),
            }))
    resolved = []
    for options in proposed.values():
        score, closest = min(options, key=lambda item: item[0])
        if len({row["value_mm"] for distance, row in options if distance <= score + 2}) == 1:
            resolved.append(closest)
    return resolved



def calibrated_source_spans(page, view, ordinary, supplemental, validate, *, local=False):
    """Retain established spans; admit fragmented labels only on their physical scale.

    Supplementary source IDs are local to their OCR lane. New geometric spans
    get code-issued identities, so a coincident D003 cannot overwrite another.
    """
    primary = printed_spans(page, view, ordinary, fragmented=local)
    supplement = printed_spans(page, view, supplemental, fragmented=True) if supplemental else []
    # Only identical source/geometry can be treated as the same reading.
    merged = list(primary)
    for row in supplement:
        if not any(row.get('source_refs') == old.get('source_refs') and row['axis'] == old['axis']
                   and row['bounds'] == old['bounds'] for old in merged):
            if any(row['source_id']==old['source_id'] for old in merged):
                identity=[view['view_id'],row['source_refs'],row['axis'],row['bounds']]
                row={**row,'source_aliases':[row['source_id']],'evidence_extension':True,
                     'source_id':'bound-dimension-'+sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:24]}
            merged.append(row)
    base, rejected = validate(view, merged)
    if local:
        return base, rejected
    candidates = printed_spans(page, view, ordinary, fragmented=True)
    if not candidates:
        return base, rejected
    calibration = corroborated_scale(view, {view['view_id']:base})
    if not base:
        candidates, failures = validate(view, candidates)
        rejected.extend(failures)
    elif not calibration:
        return base, rejected
    for row in candidates:
        pixels = (row['bounds'][1]-row['bounds'][0])*view['width' if row['axis']=='x' else 'height']/1000
        if calibration and (pixels <= 0 or abs(row['value_mm']/pixels/calibration[0]-1) > .045):
            rejected.append({**row,'reason':'source_dimension_conflicts_with_established_scale'})
            continue
        if any(row['axis']==old['axis'] and row['bounds']==old['bounds'] and row['value_mm']==old['value_mm'] for old in base):
            continue
        identity = [view['view_id'], row['source_refs'], row['axis'], row['bounds']]
        row = {**row, 'source_aliases':[row['source_id']], 'evidence_extension':True,
               'source_id':'bound-dimension-'+sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:24]}
        base.append(row)
    return base, rejected


def corroborated_scale(view, printed):
    anchors = {}
    for row in printed.get(view["view_id"], ()):
        size = view["width" if row["axis"] == "x" else "height"]
        span = (row["bounds"][1]-row["bounds"][0])*size/1000
        if span <= 0 or row.get("value_mm", 0) <= 0:
            continue
        key = (row["axis"], tuple(row["bounds"]), row["value_mm"])
        anchors.setdefault(key, (row["value_mm"]/span, span, row))
    rows = list(anchors.values())
    if not rows:
        return None
    clusters = [[r for r in rows if abs(r[0]/seed[0]-1) < .045] for seed in rows]
    clusters.sort(key=lambda rs: (len(rs), sum(r[1] for r in rs)), reverse=True)
    best = clusters[0]
    if len(best) < ceil(.7*len(rows)):
        return None
    # A split into equally supported conflicting scales is not a calibration.
    if any(len(other) == len(best) and not set(id(r) for r in other) & set(id(r) for r in best) for other in clusters[1:]):
        return None
    scale, _, source = max(best, key=lambda r: r[1])
    return scale, source
