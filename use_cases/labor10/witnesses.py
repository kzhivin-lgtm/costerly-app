"""Independent printed spans and closed fields in original image coordinates."""
from statistics import median
import re

from use_cases.labor9.labor91.projection import pixels
from use_cases.labor9.labor91.enrichment import area, intersection, DRAWER


def center(b, axis=0):
    return (b[axis] + b[axis + 2]) / 2


def near(a, b, tolerance=.03):
    return min(a, b) > 0 and abs(a-b) <= tolerance * max(a,b)


def _spans(packet, view, frame, plane):
    # A line alone is not a dimension. Require a number next to its midpoint
    # and later a consensus of different printed spans on this same plane.
    edges = []
    for q in plane["edges"]:
        b = [z*frame["scale"]-o for z,o in zip(q, frame["origin"]*2)]
        a = 0 if b[2]-b[0] > b[3]-b[1] else 1
        if b[a+2]-b[a] >= 12:
            edges.append((a,b))
    for mid, r in packet["readings"].items():
        mm = r["source_mm"]
        if (r["views"] != [view] or not mm or mm <= 0 or
                not re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*",r["literal"]) or
                r["decision"]["status"] in ("conflicting","rejected")):
            continue
        box = pixels(frame,r["box"],r["unit"])
        if not box:
            continue
        for a,line in edges:
            length = line[a+2] - line[a]
            offset = abs(center(box,1-a) - line[1-a])
            if (offset <= max(4,1.8*(box[3-a]-box[1-a]))
                    and abs(center(box,a)-center(line,a)) <= max(3,.045*length)):
                yield dict(mid=mid,view=view,axis=a,mm=mm,lo=line[a],hi=line[a+2],
                           line=line[1-a],ratio=length/mm,offset=offset)


def drawing(packet, view, plane, width, height):
    frame = dict(origin=list(plane["origin"]),scale=1.5,width=width,height=height)
    boxes = [pixels(frame,q,"page_points") for q in plane["quads"]]
    spans = list(_spans(packet,view,frame,plane))
    # Distinct intervals, never repeated OCR votes from one physical line.
    def support(span):
        return {(s["axis"],round(s["lo"]),round(s["hi"])) for s in spans
                if near(s["ratio"],span["ratio"])}
    best = max(spans,key=lambda s:len(support(s)),default=None)
    scale = None
    if best and len(support(best)) >= 2:
        if not any(len(support(s))==len(support(best)) and not near(s["ratio"],best["ratio"],.06)
                   for s in spans):
            scale=median(s["ratio"] for s in spans if near(s["ratio"],best["ratio"]))
    matched=[s for s in spans if scale and near(scale,s["ratio"])]
    ticks=[]
    for edge in plane["edges"]:
        x,y,r,b=[z*frame["scale"]-o for z,o in zip(edge,frame["origin"]*2)]
        if abs(r-x)<.1 and b>y:
            ticks.append((x,y,b))
    return dict(view=view,frame=frame,quads=[q for q in boxes if q],scale=scale,ticks=ticks,
                spans=sorted(matched,key=lambda s:(s["offset"],s["mid"])))


def single_value(spans):
    return spans[0] if spans and len({s["mm"] for s in spans})==1 else None


def _tiles(boxes,foot):
    """Find a complete non-overlapping set of leaves directly above a support."""
    x,y,r,_=foot
    inside = [b for b in boxes if b[0]>=x-1 and b[2]<=r+1 and b[3]<=y+1
              and b[2]-b[0]>5 and b[3]-b[1]>5]
    # A stack outline has the same footprint as its child rows.
    leaves = [b for b in inside if not any(area(c)<area(b) and
              intersection(c,b)>=.99*area(c) and c[2]-c[0]>.9*(b[2]-b[0]) for c in inside)]
    active=[]
    boundary=y
    while True:
        group=[b for b in leaves if abs(b[3]-boundary)<1]
        if not group:
            break
        active.extend(group)
        boundary=max(b[1] for b in group)
    if not active or any(intersection(a,b)>1 for i,a in enumerate(active) for b in active[:i]):
        return []
    if not near(sum(map(area,active)),(r-x)*(y-boundary),.015):
        return []
    return sorted(active)


def cabinets(sheet, observations, labels):
    """One group per supported facade grid. Do not bridge an opening."""
    frame,view = sheet["frame"],sheet["view"]
    for row in observations:
        if row["view"]!=view or row["role"]!="plinth" or not row["contour"]:
            continue
        foot=row["box"]
        if not any(same_box(b,foot) for b in sheet["quads"]):
            continue
        cells=_tiles(sheet["quads"],foot)
        if not cells:
            continue
        found=[]
        for box in cells:
            matches=[o for o in observations if o["view"]==view and same_box(o["box"],box)
                     and o["role"] in ("drawer","door","unresolved_front")]
            if len(matches)!=1 or matches[0]["layer"]=="Interior":
                break
            hit=matches[0]
            # Label association from the provider must actually land inside this field.
            captions=[]
            for k,(v,b,t) in labels.items():
                if v==view and re.search(DRAWER,t,re.I):
                    z=pixels(frame,b,"relative_1000")
                    if z and intersection(z,box)>.8*area(z):
                        captions.append(k)
            found.append(dict(box=box,index=hit["index"],labels=captions,
                              role="drawer" if captions and hit["role"]=="drawer" else "unresolved_front"))
        if len(found)!=len(cells):
            continue
        body=[foot[0],min(c[1] for c in cells),foot[2],foot[1]]
        yield dict(box=body,view=view,foot=foot,base=row["index"],cells=found)


def same_box(a,b):
    return max(abs(x-y) for x,y in zip(a,b)) < 1
