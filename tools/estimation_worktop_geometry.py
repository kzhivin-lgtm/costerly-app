"""Recover an orthographic worktop outline from linked lower cabinet views."""

from collections import Counter, defaultdict
from math import isfinite
import re

from tools.estimation_orthographic_geometry import pixel_scale
from use_cases.estimation_cb_geometry_parts import is_kitchen_name

MAX_SOURCE_CONTOURS = 16
MAX_SOURCE_POLYGON_POINTS = 64


def corresponding_plan_contour(elevation, views, anchors, object_id, selected=None, dimensions=None):
    """Cross-check an identified slab edge against calibrated Top footprints.

    Never pick the nearest page position. An ambiguous metric match stays
    unresolved; only a unique footprint can replace an incompatible guess.
    """
    from use_cases.estimation_geometry_scale import corroborated_scale
    vid=elevation['view_id'];view=views[vid]
    if view.get('projection') not in {'Front elevation','Rear view','Side view'}:
        raise ValueError('Metric slab edge must be on an orthographic elevation')
    l,t,r,b=elevation['bbox_px']
    if r-l<=b-t:
        raise ValueError('Metric slab edge is not a horizontal material band')
    calibration=corroborated_scale(view,{vid:[a for a in anchors.values() if a.get('view_id')==vid]})
    if not calibration:
        return selected,None
    length=(r-l)*calibration[0]
    options=[]
    for plan_vid,plan_view in views.items():
        if plan_view.get('object_id')!=object_id or plan_view.get('projection')!='Top view':
            continue
        scale=corroborated_scale(plan_view,{plan_vid:[a for a in anchors.values() if a.get('view_id')==plan_vid]})
        if not scale:
            continue
        for face in [*plan_view.get('candidates',()),*plan_view.get('source_contours',())]:
            a,c,d,e=face['bbox'];long=max(d-a,e-c)*scale[0];depth=min(d-a,e-c)*scale[0]
            known_depth=(dimensions or {}).get('width',{}).get('mm')
            if known_depth and abs(depth-known_depth)>max(3*scale[0],.08*known_depth):
                continue
            if abs(long-length)<=max(3*scale[0],.06*length):
                options.append(bind_source_contour({'view_id':plan_vid,'candidate_ids':[face['id']]},views,object_id,plan=True))
    def same(first,second):
        return first and first['view_id']==second['view_id'] and first.get('candidate_ids')==second.get('candidate_ids')
    if selected and any(same(selected,option) for option in options):
        return selected,{'basis':'calibrated_orthographic_span','elevation_view_id':vid,'length_mm':round(length,3)}
    unique={(o['view_id'],tuple(round(n,2) for n in o['bbox_px'])):o for o in options}
    if len(unique)!=1:
        return None,None
    chosen=next(iter(unique.values()))
    return chosen,{'basis':'unique_calibrated_orthographic_span','elevation_view_id':vid,
        'length_mm':round(length,3),'candidate_ids':chosen['candidate_ids'],
        **({'rejected_plan_source':{'view_id':selected['view_id'],'candidate_ids':selected.get('candidate_ids')}} if selected else {})}


def source_contour_dimensions(contour, views, anchors):
    """Use a printed span only when both endpoints delimit this Top footprint."""
    view=views[contour['view_id']];l,t,r,b=contour['bbox_px'];result={}
    if view.get('projection')!='Top view':
        return result
    long_axis=0 if r-l>=b-t else 1
    for axis,direction in [('length',long_axis),('width',1-long_axis)]:
        low,high=(l,r) if direction==0 else (t,b)
        extent=high-low;tolerance=max(5,.02*extent)
        matches=[]
        for source in anchors.values():
            if source.get('view_id')!=contour['view_id'] or source.get('axis')!='xy'[direction]:
                continue
            scale=view['width' if direction==0 else 'height']/1000
            ends=[n*scale for n in source['bounds']]
            if all(abs(x-y)<=tolerance for x,y in zip((low,high),ends)):
                matches.append(source)
        if len({m['value_mm'] for m in matches})!=1:
            continue
        source=matches[0]
        result[axis]={'mm':source['value_mm'],'basis':'source_note_dimension','refs':['dimension:'+source['source_id']],
                      'source_quote':source['label'],'normalized_dimension_anchor':source}
    return result


def source_outside_ring(polygon):
    """Remove zero-area excursions into internal linework from a face walk.

    CAD face walks can enter and retrace a leader/glyph without adding area.
    These paired edges are not an outside material boundary. Preserve real
    concavity and curves; do not smooth or replace them with a bounding box.
    """
    points=[tuple(round(n,3) for n in p) for p in polygon]
    if len(set(points))==len(points):
        return polygon
    counts=Counter(tuple(sorted((a,b))) for a,b in _edges(points) if a!=b)
    edges=[edge for edge,count in counts.items() if count%2]
    if not edges:
        raise ValueError('Native face has no outside boundary')
    from tools.estimation_native_islands import planar_faces
    rings=planar_faces(edges,.01)
    if not rings:
        raise ValueError('Native face outside boundary is unresolved')
    return max(rings,key=lambda row:row[0])[1]


def dimension_rectangles(view, anchors):
    """Propose a rectangle only when dimension spans AND four source edges agree.

    This recovers a surface whose boundary is shared with neighboring planes;
    an L-shaped bounding envelope fails the four-edge coverage requirement.
    """
    if view.get('projection')!='Top view':
        return []
    faces=[*view.get('candidates',()),*view.get('source_contours',())]
    edges=[(a,b) for face in faces for a,b in _edges(face['polygon'])]
    def coverage(axis,across,lo,hi):
        spans=sorted((max(lo,min(a[axis],b[axis])),min(hi,max(a[axis],b[axis]))) for a,b in edges
                     if abs(a[1-axis]-across)<=3 and abs(b[1-axis]-across)<=3)
        end=lo;total=0
        for a,b in spans:
            if b>a and b>end:
                total+=b-max(a,end);end=b
        return total/max(hi-lo,1e-9)
    by_axis={axis:[row for row in anchors if row['axis']==axis and row.get('value_mm',0)>0] for axis in ('x','y')}
    result=[];seen=set()
    for x in by_axis['x']:
        for y in by_axis['y']:
            left,right=[n*view['width']/1000 for n in x['bounds']]
            top,bottom=[n*view['height']/1000 for n in y['bounds']]
            box=[left,top,right,bottom];key=tuple(round(n,2) for n in box)
            if key in seen or left>=right or top>=bottom or any(
                    all(abs(a-b)<=.75 for a,b in zip(box,c['bbox'])) for c in faces):
                continue
            seen.add(key)
            if min(coverage(0,top,left,right),coverage(0,bottom,left,right),
                   coverage(1,left,top,bottom),coverage(1,right,top,bottom))<.95:
                continue
            result.append({'id':f'R{len(result)+1:02d}','bbox':box,
                'polygon':[(left,top),(right,top),(right,bottom),(left,bottom)],'area':(right-left)*(bottom-top),
                'geometry_basis':'native_dimension_bounded_rectangle','source_refs':[x['source_id'],y['source_id']],
                'edge_tolerance_px':3})
    return result


def bind_source_contour(source, views, object_id, *, plan=False):
    """Bind an explicit contour to one owned view, without inventing a rectangle.

    Native IDs retain the exact vector boundary. A traced image polygon is a
    separate, auditable fallback for dashed/occluded or raster boundaries.
    """
    if not isinstance(source, dict):
        raise ValueError('Source contour is not an object')
    vid = source.get('view_id')
    view = views.get(vid) if isinstance(vid, str) else None
    if not view or view.get('object_id') != object_id or (plan and view.get('projection') != 'Top view'):
        raise ValueError('Source contour has a foreign view or invalid projection')
    ids = source.get('candidate_ids', [])
    if (not isinstance(ids, list) or len(ids) > MAX_SOURCE_CONTOURS
            or any(not isinstance(i, str) for i in ids) or len(ids) != len(set(ids))):
        raise ValueError('Source contour ID limit or identity is invalid')
    candidates = {c['id']: c for c in [*view.get('candidates', ()), *view.get('source_contours', ())]}
    if any(i not in candidates for i in ids):
        raise ValueError('Source contour refers to an unknown native candidate')
    if ids:
        if source.get('polygon_crop_1000'):
            raise ValueError('Choose native IDs OR a traced polygon, not two competing source contours')
        faces = [{**candidates[i],'polygon':source_outside_ring(candidates[i]['polygon'])} for i in ids]
        polygons = [face['polygon'] for face in faces]
        if plan:
            bounds = [min(p[a] for ring in polygons for p in ring) if a < 2
                      else max(p[a - 2] for ring in polygons for p in ring) for a in range(4)]
            polygon = faces[0]['polygon'] if len(faces) == 1 else _outline(
                faces, min(bounds[2] - bounds[0], bounds[3] - bounds[1]))
            if not polygon:
                raise ValueError('Native plan contours do not prove one connected outside boundary')
            polygons = [polygon]
        basis = (faces[0].get('geometry_basis','native_source_contour') if len(faces)==1 else
                 'native_periodic_hidden_boundary' if any(face.get('geometry_basis') == 'native_periodic_hidden_boundary'
                                                         for face in faces) else 'native_source_contour')
    else:
        raw = source.get('polygon_crop_1000')
        if (not isinstance(raw, list) or not 3 <= len(raw) <= MAX_SOURCE_POLYGON_POINTS
                or any(not isinstance(p, (list, tuple)) or len(p) != 2
                       or any(type(n) not in (int, float) or not isfinite(n) or not 0 <= n <= 1000 for n in p)
                       for p in raw)):
            raise ValueError('Image source polygon is missing or exceeds its bounds')
        polygon = [(p[0] * view['width'] / 1000, p[1] * view['height'] / 1000) for p in raw]
        if len(set(polygon)) != len(polygon) or _area(polygon) <= 0:
            raise ValueError('Image source polygon is degenerate')
        # Crossed edges cannot describe a physical outside boundary.
        def cross(a, b, c):
            return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        edges = list(_edges(polygon))
        for i, (a, b) in enumerate(edges):
            for j, (c, d) in enumerate(edges[i+1:], i+1):
                if j == i+1 or (i == 0 and j == len(edges)-1):
                    continue
                if cross(a,b,c)*cross(a,b,d) < 0 and cross(c,d,a)*cross(c,d,b) < 0:
                    raise ValueError('Image source polygon crosses itself')
        polygons, basis = [polygon], 'model_traced_source_contour'
    bounds = [min(p[a] for ring in polygons for p in ring) if a < 2
              else max(p[a-2] for ring in polygons for p in ring) for a in range(4)]
    if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
        raise ValueError('Source contour has no physical extent')
    return {'view_id': vid, 'polygons_px': polygons, 'bbox_px': bounds,
            'candidate_ids': list(ids), 'geometry_basis': basis}


def dimensioned_source_outline(contour, dimensions):
    """Keep the source shape and normalize only to this surface's proven spans."""
    if not all(dimensions.get(axis, {}).get('mm', 0) > 0 for axis in ('length', 'width')):
        return None
    left, top, right, bottom = contour['bbox_px']
    long_x = right-left >= bottom-top
    spans = (dimensions['length']['mm'], dimensions['width']['mm']) if long_x else (
        dimensions['width']['mm'], dimensions['length']['mm'])
    polygon, = contour['polygons_px']
    mm = [[round((p[0]-left)*spans[0]/(right-left), 4),
           round((p[1]-top)*spans[1]/(bottom-top), 4)] for p in polygon]
    return {'view_id': contour['view_id'], 'polygon_px': polygon, 'polygon_mm': mm,
            'area_m2': round(_area(mm)/1_000_000, 6),
            'geometry_basis': contour['geometry_basis'], 'candidate_ids': contour['candidate_ids'],
            'coordinate_frame': 'surface_local_mm',
            'metric_basis': 'source_outline_normalized_to_bound_surface_dimensions'}


def source_edge_choices(physical, views, dimensions, anchors):
    """Offer measured coplanar subgroups, without moving the physical carrier."""
    if not physical or not dimensions.get('length',{}).get('mm'):
        return []
    vid=physical.get('view_id');view=views.get(vid,{})
    if view.get('projection') not in {'Front elevation','Rear view'}:
        return []
    from use_cases.estimation_geometry_scale import corroborated_scale
    calibration=corroborated_scale(view,{vid:[a for a in anchors.values() if a.get('view_id')==vid]})
    if not calibration:
        return []
    if physical.get('candidate_ids'):
        frame=bind_source_contour(physical,views,view['object_id'])['bbox_px']
    elif isinstance(physical.get('bbox_crop_1000'),list):
        frame=[n*view['width' if i%2==0 else 'height']/1000 for i,n in enumerate(physical['bbox_crop_1000'])]
    else:
        return []
    bands=[]
    for c in view.get('candidates',()):
        l,t,r,b=c['bbox']
        if r-l<=b-t or l<frame[0]-2 or t<frame[1]-2 or r>frame[2]+2 or b>frame[3]+2:
            continue
        band=next((row for row in bands if abs(row[0]-t)<=1.5 and abs(row[1]-b)<=1.5),None)
        if band is None:
            band=[t,b,[]];bands.append(band)
        band[2].append(c)
    wanted=dimensions['length']['mm'];result=[]
    for top,bottom,candidates in bands:
        ordered=sorted(candidates,key=lambda c:c['bbox'][0])
        for start in range(len(ordered)):
            right=ordered[start]['bbox'][0]
            for stop in range(start,min(len(ordered),start+MAX_SOURCE_CONTOURS)):
                c=ordered[stop]
                if c['bbox'][0]>right+2:
                    break
                right=max(right,c['bbox'][2]);span=(right-ordered[start]['bbox'][0])*calibration[0]
                if abs(span-wanted)<=max(3*calibration[0],.08*wanted):
                    result.append({'view_id':vid,'candidate_ids':[c['id'] for c in ordered[start:stop+1]],
                        'bbox_span_mm':[round(span,2),round((bottom-top)*calibration[0],2)],
                        'basis':'coplanar_native_subgroup_inside_existing_carrier_region'})
                if span>wanted*1.08+3*calibration[0]:
                    break
    return result


def _edges(points):
    return zip(points, points[1:] + points[:1])


def _area(points):
    return abs(sum(x * v - u * y for (x, y), (u, v) in _edges(points))) / 2


def bind_worktop_cutouts(rows, views, projections):
    """Keep distinct openings on one owned view, in its native crop coordinates."""
    if not isinstance(rows, list) or not rows:
        return []
    result = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(vid := row.get("view_id"), str):
            continue
        view = views.get(vid)
        if not view or projections.get(vid) not in {"Top view", "Render", "Axonometric view", "Detail"}:
            continue
        box = row.get("bbox_px")
        if not isinstance(box, list) or len(box) != 4 or not all(type(x) in {int, float} for x in box):
            continue
        left, top, right, bottom = box
        if not (0 <= left < right <= view["width"] and 0 <= top < bottom <= view["height"]):
            continue
        if result and vid != result[0]["view_id"]:
            return []  # No safe identity match between alternate projections.
        if any(min(right, old["bbox_px"][2]) > max(left, old["bbox_px"][0]) and
               min(bottom, old["bbox_px"][3]) > max(top, old["bbox_px"][1]) for old in result):
            continue
        fixture, surface = row.get("fixture"), row.get("surface")
        result.append({"id": f"{vid}:worktop-cutout-{len(result) + 1:02d}", "view_id": vid, "bbox_px": box,
                       "fixture_hint": fixture if fixture in ("sink", "cooktop") else "unknown",
                       "surface": surface if surface in ("main_worktop", "contrasting_end") else "unknown"})
    return result


def _outline(faces, depth):
    counts = Counter()
    for face in faces:
        points = [tuple(round(value, 3) for value in point) for point in face["polygon"]]
        counts.update(tuple(sorted((a, b))) for a, b in _edges(points) if a != b)
    if any(count > 2 for count in counts.values()):
        return None
    neighbors = defaultdict(set)
    for (a, b), count in counts.items():
        if count == 1:
            neighbors[a].add(b)
            neighbors[b].add(a)
    if not neighbors or any(len(edges) != 2 for edges in neighbors.values()):
        return None

    rings = []
    while neighbors:
        start = current = min(neighbors)
        previous = None
        ring = []
        while current in neighbors:
            ring.append(current)
            following = min(neighbors.pop(current) - {previous})
            previous, current = current, following
        if current != start or len(ring) < 3:
            return None
        rings.append(ring)
    outer, *internal = sorted(rings, key=_area, reverse=True)
    if any(min(max(p[i] for p in ring) - min(p[i] for p in ring) for i in (0, 1)) > .04 * depth
           or _area(ring) > .02 * _area(outer) for ring in internal):
        return None
    return outer


def _clip(points, axis, boundary, keep_lower):
    result = []
    for a, b in _edges(points):
        a_inside = (a[axis] <= boundary) if keep_lower else (a[axis] >= boundary)
        b_inside = (b[axis] <= boundary) if keep_lower else (b[axis] >= boundary)
        if a_inside:
            result.append(a)
        if a_inside != b_inside:
            ratio = (boundary - a[axis]) / (b[axis] - a[axis])
            point = tuple(x + ratio * (y - x) for x, y in zip(a, b))
            if point not in (a, b):
                result.append(point)
    return result


def _terminal_seam(outline, faces, starts, inner, ends):
    """Find a transverse seam immediately before the one beveled end."""
    options = []
    for axis in (0, 1):
        cross = 1 - axis
        depth = inner[cross] - starts[cross]
        bevels = [min(a[axis], b[axis]) for a, b in _edges(outline)
                  if abs(a[axis] - b[axis]) > 2 and abs(a[cross] - b[cross]) > 2
                  and abs(max(a[axis], b[axis]) - ends[axis]) < .1 * depth
                  and abs(max(a[cross], b[cross]) - inner[cross]) < .03 * depth]
        for bevel in bevels:
            seams = defaultdict(set)
            for face in faces:
                spans = defaultdict(list)
                for a, b in _edges(face["polygon"]):
                    if abs(a[axis] - b[axis]) < .02 and 0 < bevel - a[axis] <= .16 * depth:
                        spans[round(a[axis], 3)].append(sorted((a[cross], b[cross])))
                for at, intervals in spans.items():
                    end = inner[cross]
                    for low, high in sorted(intervals, reverse=True):
                        if abs(high - end) < .02:
                            end = low
                    if inner[cross] - end >= .5 * depth:
                        seams[at].add(face["id"])
            options.extend((axis, at, sorted(ids)) for at, ids in seams.items() if len(ids) == 2)
    return options[0] if len(options) == 1 else None


def _finish_evidence(understanding, views, projections):
    notes = understanding.get("characteristics") or ()
    contrasting = [note for note in notes if isinstance(note, str)
                   and re.search(r"worktop|countertop|столешниц", note, re.I)
                   and re.search(r"contrast|different (?:material|finish|colou?r)|контраст|другой (?:цвет|материал)", note, re.I)
                   and re.search(r"bevel|angled|chamfer|diagonal|45°|скошен", note, re.I)]
    if not contrasting:
        return None
    renders = [view["view_id"] for view in views.values()
               if projections.get(view["view_id"]) in {"Render", "Axonometric view"}]
    return {"view_id": renders[0] if len(renders) == 1 else None, "notes": contrasting}


def worktop_geometry(blocks, views, printed, understanding, projections):
    """Bind the footprint to both lower runs and keep source and scale evidence."""
    proxies = [block["measurements"]["depth_proxy"] for block in blocks
               if block["measurements"].get("depth_proxy", {}).get("value_mm")]
    view_ids = {row["view_id"] for row in proxies}
    if len(view_ids) != 1 or {row["axis"] for row in proxies} != {"x", "y"}:
        return None
    view = views[next(iter(view_ids))]
    if projections.get(view["view_id"]) != "Top view":
        return None
    shared = set.intersection(*(set(row["contour_ids"]) for row in proxies))
    if len(shared) != 1:
        return None
    linked = set().union(*(row["contour_ids"] for row in proxies))
    candidates = {face["id"]: face for face in view["candidates"]}
    if not linked <= candidates.keys():
        return None
    starts, inner, ends = [], [], []
    for axis, size in enumerate((view["width"], view["height"])):
        name = "xy"[axis]
        across = [row["bounds_1000"] for row in proxies if row["axis"] == name]
        near, lip = (min(row[i] for row in across) * size / 1000 for i in (0, 1))
        if lip <= near or any(abs(row[i] * size / 1000 - target) > 2
                              for row in across for i, target in enumerate((near, lip))):
            return None
        front_end = max(row["projection_binding"]["mapped_frontage_px"][1] for row in proxies
                        if row["projection_binding"]["plan_frontage_axis"] == name)
        edges = [candidates[ident]["bbox"][axis + 2] for ident in linked
                 if abs(candidates[ident]["bbox"][axis + 2] - front_end) <= .08 * (lip - near)]
        if not edges:
            return None
        starts.append(near)
        inner.append(lip)
        ends.append(max(edges))

    faces = [face for face in candidates.values() if all(
        all(starts[axis] - .02 <= point[axis] <= ends[axis] + .02 for axis in (0, 1))
        and any(point[axis] <= inner[axis] + .02 for axis in (0, 1)) for point in face["polygon"])]
    if not linked <= {face["id"] for face in faces}:
        return None
    depth = min(b - a for a, b in zip(starts, inner))
    outline = _outline(faces, depth)
    scales = [pixel_scale(view, axis, printed) for axis in "xy"]
    if not outline or not all(scales):
        return None
    view_id = view["view_id"]
    refs = [f"{view_id}:{face['id']}" for face in faces]
    refs.extend(scale[1]["source_id"] for scale in scales)

    def surface(ident, points, **evidence):
        polygon_mm = [[round((point[i] - starts[i]) * scales[i][0], 3) for i in (0, 1)] for point in points]
        return {"id": ident, "polygon_px": points, "polygon_mm": polygon_mm,
                "area_m2": round(_area(polygon_mm) / 1_000_000, 6), **evidence}

    result = {"view_id": view_id, "area_basis": "gross_plan_outline",
              "source_refs": refs, "outer": surface("outer", outline), "surfaces": []}
    result["kitchen_worktop"] = is_kitchen_name(understanding.get("name"))
    finish = _finish_evidence(understanding, views, projections)
    seam = _terminal_seam(outline, faces, starts, inner, ends)
    if not finish:
        result["surfaces"] = [{**result["outer"], "id": "main", "material_role": "main_worktop"}]
    elif seam and finish["view_id"]:
        axis, at, ids = seam
        result["surfaces"] = [
            surface("main", _clip(outline, axis, at, True), material_role="main_worktop"),
            surface("end", _clip(outline, axis, at, False), material_role="contrasting_end"),
        ]
        result["finish_evidence"] = finish
        result["seam_source_refs"] = [f"{view_id}:{ident}" for ident in ids]
    return result
