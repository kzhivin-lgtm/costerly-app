"""Bind raster evidence only to an already identified cabinet in Calculation."""
import re
from collections import defaultdict
from statistics import median

import cv2
import numpy as np


def outer_measurements(plan, views, printed, readings):
    """An overall tick interval can surround a cropped bank of inset fronts."""
    blocks = plan.get("blocks", ())
    if len(blocks) != 1:
        return
    block, = blocks
    if block.get("basis") != "visible_front_band" or len(block.get("appearances", ())) != 1:
        return
    appearance, = block["appearances"]
    vid = appearance["view_id"]
    view = views[vid]
    ids = {cid for group in block["positions"] for cid in group}
    cells = [c for c in view["candidates"] if c["id"] in ids and c.get("source") == "raster_cell"]
    if len(cells) < 2 or len(cells) != len(ids):
        return
    spans = [s for s in printed.get(vid, ()) if s.get("notation") == "raster_ticks"]
    accepted = {}
    for i, (axis, key, size) in enumerate(zip("xy", ("width", "height"), (view["width"], view["height"]))):
        lo, hi = appearance["bbox"][i::2]
        options = []
        for span in spans:
            if span["axis"] != axis:
                continue
            start, end = (u*size/1000 for u in span["bounds"])
            margin = .1*(hi-lo)
            if -2 <= lo-start <= margin and -2 <= end-hi <= margin:
                options.append(span)
        if len(options) != 1:
            return
        accepted[key] = options[0]
    # Cross-check both scales before superseding a projection.
    scales = [s["value_mm"]*1000 / ((s["bounds"][1]-s["bounds"][0])*size)
              for s, size in zip(accepted.values(), (view["width"], view["height"]))]
    if min(scales) <= 0 or max(scales) > 1.05*min(scales):
        return
    measured = readings.setdefault(block["id"], {})
    for key, span in accepted.items():
        prior = measured.get(key, {})
        if prior.get("value_mm") and prior.get("method") not in ("scaled_projection", "construction_assumption"):
            if prior["value_mm"] != span["value_mm"]:
                return
    for key, span in accepted.items():
        prior = measured.get(key, {})
        if prior.get("value_mm") and prior.get("method") not in ("scaled_projection", "construction_assumption"):
            continue
        measured[key] = dict(method="printed_dimension", value_mm=span["value_mm"], view_id=vid,
                             page=view["page"], axis=span["axis"], sources=[span], bounds_1000=span["bounds"],
                             contour_ids=sorted(ids), **{"from":"outer cabinet edge", "to":"opposite outer edge"})
    measured.setdefault("depth", {"value_mm": None, "method": "unresolved"})


def _lines(image, length):
    ink = cv2.adaptiveThreshold(image, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 23, 8)
    strokes = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, max(12, int(length))), np.uint8))
    return [tuple(map(int, (x, y, x+w, y+h))) for x,y,w,h,_ in cv2.connectedComponentsWithStats(strokes)[2][1:]]


def interior_layout(block, views, read_image):
    """Use aligned drawer columns on a linked interior, never door seams, to establish bays."""
    drawers = block.get("interior_drawers", ())
    vids = {r["view_id"] for r in drawers}
    if len(vids) != 1:
        return None
    vid, = vids
    view = views[vid]
    cells = {c["id"]: c["bbox"] for c in view["candidates"] if c.get("source") == "raster_cell"}
    ids = [r["contour_id"] for r in drawers]
    if not set(ids) <= cells.keys():
        return None
    top = min(cells[c][1] for c in ids)
    row = sorted(cells[c] for c in ids if abs(cells[c][1]-top) < 6)
    if len(row) < 2 or len(row) > len(block["positions"]):
        return None
    typical = median(b[2]-b[0] for b in row)
    if any(abs(b[2]-b[0]-typical) > typical*.08 for b in row):
        return None
    if any(not 0 <= b[0]-a[2] <= .12*typical for a,b in zip(row, row[1:])):
        return None
    left, right = row[0][0], row[-1][2]
    width = right-left
    exterior = block["appearances"][0]["bbox"]
    if width < .55*view["width"] or not .7 < width / (exterior[2]-exterior[0]) < 1.3:
        return None
    mapping = {}
    for cid in ids:
        x, y, r, b = cells[cid]
        owners = [i for i,(l,_,h,_) in enumerate(row) if l-5 <= x and r <= h+5 and r-x >= .80*typical]
        if len(owners) != 1:
            return None
        mapping[cid] = owners[0]
    image = read_image(vid)
    if image is None:
        return None
    lines = _lines(image, typical*.55)
    # Full-width bottom edge and continuous vertical supports distinguish a
    # cabinet section from a few loosely aligned boxes.
    base = max((y for l,y,r,_ in lines if l <= left+6 and r >= right-6
                and y >= max(cells[c][3] for c in ids)), default=None)
    if not base or not .78 < (base-top)/width / ((exterior[3]-exterior[1])/(exterior[2]-exterior[0])) < 1.22:
        return None
    edges = [left, *[(a[2]+b[0])/2 for a,b in zip(row,row[1:])], right]
    for x in edges[1:-1]:
        strip = image[top:base, int(x-.04*typical):int(x+.04*typical)+1]
        if not strip.size or np.mean(np.ptp(strip, axis=1)>12) < .6:
            return None
    shelves = []
    for i, (a,_,b,_) in enumerate(row):
        levels = []
        for l,y,r,bottom in sorted(lines, key=lambda line:line[1]):
            if not top+10 < y < base-12 or bottom-y > .07*typical:
                continue
            if l > a+.018*typical or r < b-.018*typical:
                continue
            if any(mapping[c]==i and cells[c][1]-4 <= y < cells[c][3]-4 for c in ids):
                continue
            if not levels or y-levels[-1] > max(10, .05*typical):
                levels.append(y)
                shelves.append({"bay": i, "bbox_px": [a,y,b,bottom]})
    return dict(view_id=vid, bays=len(row), drawer_bays=mapping, shelves=shelves,
                bbox_px=[left,top,right,base])


def _grid(boxes):
    lo = min(b[0] for b in boxes)
    top = min(b[1] for b in boxes)
    w = max(b[2] for b in boxes)-lo
    h = max(b[3] for b in boxes)-top
    return [((x-lo)/w,(y-top)/h,(r-lo)/w,(b-top)/h) for x,y,r,b in boxes]


def clear_gap(image, body):
    """A floor line below a complete drawer bank must bound an empty, unsupported gap."""
    l,t,r,b = map(int,body)
    w, h = r-l,b-t
    if w <= 0 or h <= 0 or image.shape[0]-b < .18*h:
        return False
    floor = [(y,x,end) for x,y,end,bottom in _lines(image, .7*w)
             if x <= l+.12*w and end >= r-.12*w and b+.18*h < y < b+1.5*h
             and bottom-y <= .07*h and y > image.shape[0]*.65]
    if not floor or max(floor)[0]-min(floor)[0] > .12*h:
        return False  # A second, separated line may be a support above the floor.
    y,x,end = min(floor)
    # A recessed wall return can project in front of the back wall. Require
    # continuation above the cabinet before trimming it from the floor span.
    left, right = l, r
    for boundary, sign in ((x,1), (end,-1)):
        if sign*(boundary-(l if sign==1 else r)) <= .03*w:
            continue
        strip = image[max(0,t-int(.4*h)):t-3, max(0,boundary-int(.03*w)):boundary+int(.03*w)]
        if strip.shape[0] < .2*h or strip.shape[1] < 5 or np.mean(np.ptp(strip,axis=1)>20) < .7:
            return False
        if sign==1:
            left=x
        else:
            right=end
    gap = image[int(b+.06*h):y-2,int(left+.025*w):int(right-.025*w)]
    if min(gap.shape, default=0) < 12:
        return False
    # Reject feet, side panels, a lower cabinet or an intervening shelf.
    edges = cv2.Canny(gap, 25, 65)
    return (np.mean(edges != 0) < .01 and not _lines(gap.T, .38*gap.shape[0])
            and not _lines(gap,.28*gap.shape[1]))


def linked_suspension(block, obj, views, projections, read_image):
    """Require one matching drawer layout in a contextual view of this object."""
    groups = block.get("positions", ())
    if len(groups) < 2 or len(block.get("appearances", ())) != 1:
        return None
    front = block["appearances"][0]["view_id"]
    ids = {cid for group in groups for cid in group}
    candidates = defaultdict(list)
    for face in obj["front"]["faces"]:
        if face["role"] == "drawer" and face.get("candidate_id"):
            candidates[face["view_id"]].append(face["candidate_id"])
    # A repeated pictorial face can corroborate a suspension gap, but
    # must never become an additional drawer or count as a second block.
    for face in obj["front"].get("audit", ()):
        vid = face.get("view_id")
        if (face.get("comparison_only") and vid in views and vid != front
                and face.get("role") == "drawer" and face.get("candidate_id")
                and face["candidate_id"] not in candidates[vid]):
            candidates[vid].append(face["candidate_id"])
    if len(ids) < 4 or set(candidates[front]) != ids:
        return None
    def faces_in_view(vid):
        return {c["id"]:c["bbox"] for c in views[vid]["candidates"]
                if c["id"] in candidates[vid] and c.get("source") == "raster_cell"}
    elevation = faces_in_view(front)
    target = list(elevation.values())
    if len(target) != len(ids):
        return None
    matches = []
    for vid in candidates:
        if projections.get(vid) not in {"Render", "Axonometric view"} or views[vid]["object_id"] != views[front]["object_id"]:
            continue
        render = faces_in_view(vid)
        cells = list(render.values())
        if len(cells) != len(target):
            continue
        grid = _grid(cells)
        matched = [[i for i,d in enumerate(grid) if max(abs(a-b) for a,b in zip(c,d)) <= .055]
                   for c in _grid(target)]
        if any(len(m) != 1 for m in matched) or len({m[0] for m in matched}) != len(target):
            continue
        image = read_image(vid)
        body = [fn(c[i] for c in cells) for i,fn in enumerate((min,min,max,max))]
        if image is not None and clear_gap(image,body):
            references = {f"{front}:{cid}": f"{vid}:{list(render)[match[0]]}"
                          for cid,match in zip(elevation, matched, strict=True)}
            matches.append(dict(view_id=vid, drawer_evidence=references,
                                bbox_crop_1000=[round(1000*x/image.shape[1-i%2]) for i,x in enumerate(body)],
                                evidence="Matching drawer grid with a clear unsupported gap above the floor in the linked view."))
    return matches[0] if len(matches)==1 else None


def _pull_position(face, image):
    """Confirm one horizontal pull in a cropped front, independently of the role label."""
    evidence = face.get("evidence") or ""
    if not re.search(r"\b(?:handle|pull|ручк\w*|ידית)\b", evidence, re.I) or re.search(
            r"\b(?:no|without|absent|not|hinged?|swing|flip|lift|fixed|knob|shelf|door|без|петл\w*|двер\w*|ללא|דלת)\b",
            evidence, re.I):
        return None
    x, y, r, b = face["bbox_px"]
    w, h = r-x, b-y
    if image is None or not (0 <= x < r <= image.shape[1] and 0 <= y < b <= image.shape[0]) or min(w,h) < 20:
        return None
    pad = max(2, round(min(w,h)*.04))
    crop = image[y+pad:b-pad, x+pad:r-pad]
    dark = int(crop.min())
    if int(crop.max()) - dark < 48:
        return None
    marks = cv2.connectedComponentsWithStats((crop < dark+32).astype(np.uint8))[2][1:]
    pulls = [((l+pad+dx/2)/w, (t+pad+dy/2)/h, dx/w) for l,t,dx,dy,area in marks
             if .08*w <= dx <= .6*w and dx >= 3*dy and area >= .45*dx*dy
             and .25*w <= l+pad+dx/2 <= .75*w and dy <= .15*h]
    return pulls[0] if len(pulls) == 1 else None


def _wardrobe_interior(block, obj, views, read_image):
    """Unclassified fronts can locate a bay without becoming a drawer in the estimate."""
    drawers = block.get("interior_drawers", [])
    pending = block.get("interior_candidates", [])
    if not pending:
        return interior_layout(block, views, read_image)
    grid = interior_layout(dict(block, interior_drawers=drawers + pending), views, read_image)
    if not grid:
        return interior_layout(block, views, read_image) if drawers else None
    vid = grid["view_id"]
    faces = {f["candidate_id"]: f for f in obj["front"]["faces"] if f["view_id"] == vid}
    image = read_image(vid)
    confirmed = [faces[row["contour_id"]] for row in drawers]
    resolved = set()
    for row in pending:
        cid = row["contour_id"]
        face = faces[cid]
        x, y, r, b = face["bbox_px"]
        peers = [f for f in confirmed for l,t,u,v in [f["bbox_px"]]
                 if abs(t-y) <= .04*(b-y) and abs(v-b) <= .04*(b-y)
                 and abs((u-l)-(r-x)) <= .05*(r-x) and (u <= x or l >= r)]
        pull = _pull_position(face, image) if peers else None
        if not pull or any(not (other := _pull_position(peer, image)) or
                           max(abs(a-z) for a,z in zip(pull, other)) > .04 for peer in peers):
            grid["drawer_bays"].pop(cid, None)
            continue
        # Only original readings may serve as peers. Keep the inference and both contours auditable.
        # The peer is a comparison, never an extra physical owner in count_refs.
        face.update(role="drawer", original_role="unresolved_front", role_basis="matching_drawer_in_row",
                    comparison_ref=f'{vid}:{peers[0]["candidate_id"]}')
        block.setdefault("interior_drawers", []).append(row)
        resolved.add(cid)
    if resolved:
        block["interior_candidates"] = [row for row in pending if row["contour_id"] not in resolved]
        planner = obj["planner"]
        planner["non_grouped_front_observations"] = [
            row for row in planner.get("non_grouped_front_observations", ())
            if row["view_id"] != vid or row.get("candidate_id") not in resolved]
    return grid


def prepare_support(obj, views, projections, geometry, key):
    """Derive support and compartment evidence before geometry, preserving the input views."""
    def read_image(vid):
        view = views[vid]
        path = geometry / "full" / f'{key}-{view["number"]:02}.png'
        image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE) if path.is_file() else None
        if image is not None and image.shape == (view["height"], view["width"]):
            return image
        return None

    plan = obj["planner"]
    components = obj["front"].get("components", ())
    support = {f["role"] for f in components} | {f["role"] for f in obj["front"]["faces"]}
    existing = {part.get("role") for part in plan.get("object_parts", ())}
    for block in plan["blocks"]:
        if block.get("interior_drawers") or block.get("interior_candidates"):
            layout = _wardrobe_interior(block, obj, views, read_image)
            if layout:
                block["interior_layout"] = layout
        if (block["basis"] != "visible_front_band" or block.get("supported_top") or
                {"support_leg", "separate_support", "plinth"} & (support | existing)):
            continue
        appearances = block.get("appearances", ())
        if len(appearances) != 1:
            continue
        appearance, = appearances
        vid = appearance["view_id"]
        v = views[vid]
        floor = False
        for finding in components:
            if finding["role"] != "floor_casework":
                continue
            source = finding["source"]
            region = source.get("bbox_normalized")
            if source.get("view_id") != vid or not region:
                continue
            from use_cases.estimation_v9_inventory import page_box
            l,t,r,b = page_box(appearance["bbox"],v,size=(v["width"],v["height"]))
            x,y,end,base = region
            if x <= (l+r)/2 <= end and y <= (t+b)/2 <= base and abs(base-b) < .15*(b-t):
                floor = True
        if (floor or block.get("wardrobe")) and not block.get("wall_mount"):
            block["floor_casework"] = True
        elif len(plan["blocks"]) == 1 and not block.get("interior_drawers") and not block.get("interior_candidates"):
            mount = linked_suspension(block, obj, views, projections, read_image)
            if mount:
                block["drawer_evidence"] = mount.pop("drawer_evidence")
                block.setdefault("wall_mount", mount)
