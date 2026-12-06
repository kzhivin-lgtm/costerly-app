"""Build clean Island crops and neutral CAD evidence from PDF and Detection."""


from collections import defaultdict
from hashlib import sha256
from math import atan2, ceil, dist
import json

import pymupdf as pdf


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


def extract_islands(source_pdf, detection, geometry, key):
    """Produce geometry without labels, expected groups, or prior Analyze outputs."""
    crop_dir = geometry / "full"
    crop_dir.mkdir(parents=True)
    views, paths_by_page = [], {}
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
            # CAD pen weight is presentation, including zero-width hairlines.
            # Keep thin closed boundaries; validate their geometry below.
            from tools.estimation_annotation_geometry import annotation_geometry
            text_regions, terminals = annotation_context(page, paths_by_page[page_number], crop, pixels)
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
                              "native_segments":len(lines), "excluded_annotation_segments":len(excluded),
                              "physical_segments":len(segments), "width_is_admission_filter":False}})
    (geometry / "estimation-offline-all-islands-evidence.json").write_text(json.dumps({
        "model_calls": 0, "source_sha256": {key: sha256(source_pdf.read_bytes()).hexdigest()},
        "snap_tolerance_px": .75, "min_contour_area_px2": 500, "documents": {key: views},
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
