"""Measure occupied intervals and join opposing rows before Parts.

Only selected elevations can introduce work. Detached plan measurements can
position those elevations and size the two depths. They cannot add an item.
"""
from collections import Counter, defaultdict
from itertools import combinations, groupby, permutations, product
from math import isfinite
import re

from .casework_resolution import centre, only
from .lab import coords, snapshot_digest


def marks(registry, pages):
    """Keep a single text channel per page. All positions use the source frame."""
    scale = {"mm":1, "cm":10, "m":1000}.get((registry.get("unit_context") or {}).get("effective_unit"))
    by_page = defaultdict(list)
    if not pages or not scale:
        return {}
    for row in registry["observations"]:
        page = row["page_number"]
        if (page not in pages or row.get("view_ids") or not row.get("bbox")
                or row.get("status")!="retained" or row.get("source")!="native_pdf_text"):
            continue
        literal = re.sub(r"(?<=\d)\s+(?=\d{3}\b)", "", row["text"].strip())
        if not re.fullmatch(r"\d+(?:[.,]\d+)?",literal):
            continue
        mm = float(literal.replace(",","."))*scale
        box = coords(row["bbox"])
        if 0<mm and isfinite(mm) and box[2]>box[0] and box[3]>box[1]:
            by_page[page].append((row["id"],mm,box))
    return dict(by_page)


def _row(card):
    stages = card["result"]["stages"]
    packet = stages["packet"]
    bodies = stages["blocks"]["blocks"]
    if len(bodies)!=1 or packet.get("source",{}).get("item")!=card["scope"]["item"]:
        return
    bid, block = next(iter(bodies.items()))
    if len(block["roots"])!=1 or block["family"] not in ("cabinet","kitchen","sideboard","wardrobe"):
        return
    root, = block["roots"]
    dims = packet["dimensions"]
    positions, tops, depths = [], [], set()
    for eid,e in packet["elements"].items():
        if e.get("parent")!=root or e["scope"]!="make":
            continue
        kind = (e.get("proposal") or {}).get("kind")
        if kind=="worktop":
            tops.append(eid)
        if kind not in ("section","drawer_module","side_panel"):
            continue
        d = dims.get((e["role"] or "")+".width",{})
        if d.get("status")!="confirmed" or d.get("element")!=eid or not d.get("mm"):
            return
        readings = [packet["readings"][k] for k in d["refs"] if k in packet["readings"]]
        if len(readings)!=1 or len(readings[0]["views"])!=1 or not readings[0].get("box"):
            return
        view, = readings[0]["views"]
        positions.append((centre(readings[0]["box"])[0],d["mm"],view,eid))
    if len(positions)<2 or len(tops)>1 or len({p[2] for p in positions})!=1:
        return
    view = positions[0][2]
    v = packet["views"][view]
    if v["projection"] not in ("Front elevation","Rear view") or v.get("content")=="Context":
        return
    positions.sort()
    if len({p[0] for p in positions})!=len(positions):
        return
    widths = tuple(p[1] for p in positions)
    for d in dims.values():
        if d.get("element")!=root:
            continue
        if d.get("role")=="width" and d.get("mm") and d["mm"]!=sum(widths):
            return
        if d.get("role") in ("depth","width") and d.get("status") in ("conflicting","rejected"):
            return
        if d.get("role")=="depth" and d.get("mm"):
            depths.add(d["mm"])
    return dict(item=card["scope"]["item"],quantity=card["scope"]["quantity"],block=bid,
                root=root,view=view,page=v["page"],widths=widths,sections=[p[3] for p in positions],
                worktop=only(tops),depths=depths)


def _positions(widths, marks):
    """Fit the dimension centres, including staggered end dimensions and reversed views."""
    for axis in (0,1):
        along, across = defaultdict(list), []
        for ref,mm,box in marks:
            x,y = centre(box)
            w,h = box[2]-box[0], box[3]-box[1]
            if axis:
                x,y,w,h = y,x,h,w
            mark = (ref,x,y,w,h,mm)
            if w>h:
                along[mm].append(mark)
            elif h>w:
                across.append(mark)
        for order in dict.fromkeys((widths,widths[::-1])):
            if not all(along.get(mm) for mm in order):
                continue
            centres = [sum(order[:i])+mm/2 for i,mm in enumerate(order)]
            for a,b in product(along[order[0]],along[order[-1]]):
                if b[1]<=a[1] or abs(a[2]-b[2])>max(a[4],b[4]):
                    continue
                scale = (b[1]-a[1])/(centres[-1]-centres[0])
                start = a[1]-scale*centres[0]
                refs = []
                for x,mm in zip(centres,order):
                    choices = [(abs(y-a[2]),ref) for ref,c,y,w,h,_ in along[mm]
                               if abs(c-start-x*scale)<=w/2 and abs(y-a[2])<mm*scale]
                    nearest = min(choices,default=None)
                    if not nearest or sum(d==nearest[0] for d,_ in choices)!=1:
                        break
                    refs.append(nearest[1])
                if len(set(refs))==len(order):
                    yield dict(left=start,right=start+scale*sum(order),scale=scale,order=order,
                               axis=axis,refs=refs,y=a[2],across=across)


def _locate_depths(intervals, sheet):
    """Optional plan information. Losing a depth never joins two bodies."""
    widths = tuple(r["mm"] for r in intervals)
    pos = only(_positions(widths,sheet))
    if not pos or widths==widths[::-1]:
        return  # A symmetric row alone cannot resolve left versus right.
    ordered = intervals if pos["order"]==widths else intervals[::-1]
    across = {k:centre(box)[1-pos["axis"]] for k,mm,box in sheet}
    limits = [pos["y"], *(across[k] for r,k in zip(ordered,pos["refs"]) if r["void"])]
    start = pos["left"]
    for interval,ref in zip(ordered,pos["refs"]):
        end = start + interval["mm"]*pos["scale"]
        if not interval["void"]:
            interval["refs"].append(ref)
            depths = [(k,mm) for k,x,y,w,h,mm in pos["across"]
                      if start<x<end and min(limits)<=y<=max(limits)]
            if len({mm for k,mm in depths})==1:
                interval.update(depth_mm=depths[0][1], depth_refs=[k for k,mm in depths])
        start = end


def width_rows(packet,root):
    """Measured intervals for a single body and elevation, in drawing order."""
    elements = packet["elements"]
    children = {k for k,e in elements.items() if e.get("parent")==root}
    width = packet["dimensions"].get((elements[root].get("role") or "")+".width",{})
    if width.get("status")!="confirmed" or width.get("element")!=root:
        return
    rows = defaultdict(list)
    for ref,r in packet["readings"].items():
        claim = r.get("proposal") or {}
        if (ref in width["refs"] or claim.get("axis")!="width" or claim.get("status")!="usable"
                or (claim.get("element") not in children and claim.get("element")!=root)
                or not r.get("source_mm") or not r.get("box") or len(r["views"])!=1
                or (r.get("decision") or {}).get("status") in ("rejected","conflicting")):
            continue
        rows[r["views"][0]].append((centre(r["box"])[0],ref,r["source_mm"],claim["element"]))
    for view,row in rows.items():
        v = packet["views"][view]
        if v["projection"] not in ("Front elevation","Rear view") or sum(r[2] for r in row)!=width["mm"]:
            continue
        if len(row)>1 and len({r[0] for r in row})==len(row):
            yield view,sorted(row),width


def occupied_runs(packet, block, sheets):
    """A measured floor opening divides casework. A niche or a host does not."""
    if len(block["roots"])!=1:
        return
    root, = block["roots"]
    elements = packet["elements"]
    children = {k:(e.get("proposal") or {}).get("kind") for k,e in elements.items()
                if e.get("parent")==root}
    openings = {k for k,v in children.items() if v=="opening" and elements[k]["scope"]=="context"}
    if not openings:
        return
    choices = []
    for view,row,width in width_rows(packet,root):
        v = packet["views"][view]
        boxes = {eid:o["box"] for eid in (root,*children) for key in elements[eid].get("source_observations",())
                 if (o:=packet["observations"][key]).get("view")==view and o.get("box")
                 and o.get("unit")=="relative_1000"}
        if root not in boxes:
            continue
        floor = min((boxes[k][1] for k,t in children.items() if t=="plinth" and k in boxes
                     and elements[k]["scope"]=="make"),default=boxes[root][3])
        gaps = {k for k in openings if k in boxes and boxes[k][1]<floor<=boxes[k][3]}
        if not gaps:
            continue
        intervals,offset = [],0
        for void,group in groupby(row,key=lambda r:r[3] in gaps):
            pieces = list(group)
            size = sum(r[2] for r in pieces)
            intervals.append(dict(void=void,mm=size,offset=offset,refs=[r[1] for r in pieces]))
            offset += size
        if len(intervals)<2:
            continue
        _locate_depths(intervals,sheets.get(v["page"],()))
        # A single measured strip above all the open and occupied intervals
        # can remain continuous. Its cutouts and stock still need review.
        headers = [k for k,t in children.items() if t=="wall_panel" and k in boxes
                   and elements[k]["scope"]=="make" and boxes[k][1]==boxes[root][1]
                   and all(boxes[k][3]<=boxes[gap][1] for gap in gaps)
                   and all(boxes[k][0]<=boxes[root][0]+(boxes[root][2]-boxes[root][0])*
                           (z["offset"]+z["mm"]/2)/width["mm"]<=boxes[k][2] for z in intervals)]
        choices.append(dict(view=view,intervals=intervals,header=only(headers)))
    return only(choices)


def _depths(a,b):
    """Adjacent transverse dimensions meet at the same physical seam."""
    lo,hi = a["left"],a["right"]
    inside = [r for r in a["across"] if lo<r[1]<hi and r[2]>a["y"]
              and r[2]-r[5]*a["scale"]/2<=b["y"]+r[4]]
    for t,u in permutations(inside,2):
        if t[2]>=u[2]:
            continue
        seam_a, seam_b = t[2]+a["scale"]*t[5]/2, u[2]-b["scale"]*u[5]/2
        if abs(seam_a-seam_b)<=max(t[3],u[3])/2:
            yield (t[0],t[5]), (u[0],u[5])


def match(cards):
    located = []
    for key,card in sorted(cards.items()):
        sheets = card.get("plan_marks")
        if not sheets or not (row:=_row(card)):
            continue
        if row["item"]!=key:
            continue
        positions = _positions(row["widths"],sheets.get(row["page"],()))
        if pos:=only(positions):
            located.append((row,pos))
    candidates = []
    for (first,a),(second,b) in combinations(sorted(located,key=lambda r:r[1]["y"]),2):
        if (first["page"]!=second["page"] or a["axis"]!=b["axis"] or
                first["quantity"]!=second["quantity"] or sum(first["widths"])!=sum(second["widths"])
                or set(a["refs"]) & set(b["refs"])):
            continue
        # Source text rectangles are rounded to the nearest source pixel.
        if max(abs(a[k]-b[k]) for k in ("left","right"))>1:
            continue
        pair = only(_depths(a,b))
        if not pair:
            continue
        members = []
        for row,pos,(ref,depth) in zip((first,second),(a,b),pair):
            if row["depths"] and row["depths"]!={depth}:
                break
            members.append(dict(item=row["item"],block=row["block"],root=row["root"],view=row["view"],
                                widths_mm=list(row["widths"]),depth_mm=depth,depth_ref=ref,
                                width_refs=pos["refs"],worktop=row["worktop"]))
        if len(members)==2:
            candidates.append(dict(page=first["page"],width_mm=sum(first["widths"]),
                                   depth_mm=sum(m["depth_mm"] for m in members),
                                   quantity=first["quantity"],members=members))
    uses = Counter(m["item"] for c in candidates for m in c["members"])
    for c in candidates:
        if any(uses[m["item"]]!=1 for m in c["members"]):
            continue
        doc = cards[c["members"][0]["item"]]["meta"]["source_sha256"]
        c["id"] = "plan."+snapshot_digest([doc,c["page"],[m["width_refs"] for m in c["members"]]])[:16]
        yield c
