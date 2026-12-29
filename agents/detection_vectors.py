"""Stream PDF paths once. Group using the same three-point tolerance as MuPDF."""
from collections import defaultdict
from ctypes import c_float
from math import floor


def group_count(boxes):
    """Expand each group's envelope while querying only nearby spatial bins."""
    if not boxes:
        return 0
    # Try the first connected component by sweeping contiguous intervals.
    # If the page has disjoint groups, the grid handles them below.
    seed = min(boxes,key=lambda b:(b[3],b[0],b[1],b[2]))
    x,y,u,v = seed
    left = boxes
    for _ in range(3):
        remaining = set()
        for box in left:
            l,t,r,b = box
            if l>u+3 or t>v+3 or r<x-3 or b<y-3:
                remaining.add(box)
            else:
                if l<x: x=l
                if t<y: y=t
                if r>u: u=r
                if b>v: v=b
        if not remaining:
            return int(u-x>3 and v-y>3)
        if len(remaining)==len(left):
            break
        left = remaining
    bins = defaultdict(set)
    # Keep long paths in a separate bin to avoid replicating a page border.
    broad = set()
    def keys(rect, margin=0):
        x, y, u, v = rect
        for i in range(floor((x-margin)/32), floor((u+margin)/32)+1):
            for j in range(floor((y-margin)/32), floor((v+margin)/32)+1):
                yield i, j
    for box in boxes:
        if max(box[2]-box[0], box[3]-box[1]) > 256:
            broad.add(box)
        else:
            for k in keys(box):
                bins[k].add(box)

    def remove(box):
        if box in broad:
            broad.remove(box)
        else:
            for k in keys(box):
                bins[k].remove(box)
        boxes.remove(box)

    groups = set()
    for seed in sorted(boxes, key=lambda r: (r[3], r[0], r[1], r[2])):
        if seed not in boxes:
            continue
        remove(seed)
        x,y,u,v = seed
        while boxes:
            old = x,y,u,v
            if (u-x+64)*(v-y+64) > 1024 * len(boxes):
                candidates = boxes.copy()
            else:
                candidates = broad.copy()
                for k in keys(old, 3):
                    candidates.update(bins.get(k, ()))
            for b in candidates:
                if b[0] > u+3 or b[1] > v+3 or b[2] < x-3 or b[3] < y-3:
                    continue
                remove(b)
                x,y,u,v = min(x,b[0]), min(y,b[1]), max(u,b[2]), max(v,b[3])
            if old == (x,y,u,v):
                break
        if u-x > 3 and v-y > 3:
            groups.add((x,y,u,v))
    return len(groups)


def read_vectors(page, number, dpi, *, strokes=None, fills=None, capture=None):
    """Keep the original page as the lossless path source and index every path."""
    scale = dpi / 72
    a,b,c,d,e,f = page.rotation_matrix
    # Use PDF coordinates for clipping before rotating the output.
    clip = page.rect * page.derotation_matrix
    boxes, segments = set(), []
    count = primitives = 0
    area = 0.0
    previous_fill = None

    def consume(path):
        nonlocal count, primitives, area, previous_fill
        items = path['items']
        merged = previous_fill is not None and path['type']=='s' and previous_fill==items
        if capture is not None:
            capture.record(path, merged)
        if merged:
            # get_cdrawings() list mode merges a fill followed by the same stroke.
            previous_fill = None
            return
        previous_fill = items if path['type']=='f' else None
        count += 1
        primitives += len(items)
        box = path.get('rect')
        # Keep only the paint order of filled paths. A merged operation
        # or missing sequence number requires the full log on this sheet.
        if fills is not None and path['type'] in ('f', 'fs'):
            seq = path.get('seqno')
            if path['type'] == 'fs' or box is None or not isinstance(seq, int) or seq in fills:
                fills[None] = None
            else:
                fills[seq] = tuple(box)
        if box is not None:
            x,y,u,v = box
            if x >= clip.x0 and y >= clip.y0 and u <= clip.x1 and v <= clip.y1:
                boxes.add(tuple(box))
            if u > x and v > y:
                area += (round(u,6)-round(x,6))*(round(v,6)-round(y,6))
        for item in items:
            if item[0] != 'l':
                continue
            x,y = item[1]
            u,v = item[2]
            # Reproduce MuPDF's float32 rotation before pixel-based tests.
            if (a,b,c,d,e,f) == (1,0,0,1,0,0):
                x1,y1,x2,y2 = x*scale, y*scale, u*scale, v*scale
            elif (a,b,c,d,e) == (0,-1,1,0,0):
                x1,y1,x2,y2 = y*scale, c_float(f-x).value*scale, v*scale, c_float(f-u).value*scale
            elif (a,b,c,d,f) == (0,1,-1,0,0):
                x1,y1,x2,y2 = c_float(e-y).value*scale, x*scale, c_float(e-v).value*scale, u*scale
            else:
                x1,y1 = c_float(a*x+c*y+e).value*scale, c_float(b*x+d*y+f).value*scale
                x2,y2 = c_float(a*u+c*v+e).value*scale, c_float(b*u+d*v+f).value*scale
            dx,dy = abs(x1-x2), abs(y1-y2)
            # The private OCR index also needs short rails, dash strokes and
            # end marks. Never add them to Discovery's public vector inventory.
            if strokes is not None and (max(dx, dy) < 30 or min(dx, dy) <= 2):
                strokes.extend((x1, y1, x2, y2))
            if max(dx,dy)<8 or min(dx,dy)>2:
                continue
            segments.append(dict(segment_id=f'vector:p{number}:l{len(segments)+1:05d}',
                page_number=number, orientation='horizontal' if dx>=dy else 'vertical',
                start=dict(x=round(x1,3),y=round(y1,3)), end=dict(x=round(x2,3),y=round(y2,3)),
                coordinate_basis='native_pdf_vector_rendered_pixels'))

    page.get_cdrawings(callback=consume)
    try:
        groups = group_count(boxes) if count else None
        status = 'succeeded' if count else 'not_needed'
    except Exception as exc:
        groups, status = None, f'failed:{type(exc).__name__}'
    return count, primitives, segments, area, groups, status
