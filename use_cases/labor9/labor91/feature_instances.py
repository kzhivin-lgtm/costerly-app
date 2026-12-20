"""Project manufacturing instances from registered fields and independent closed contours.

Use one elevation per physical slot. Callouts select a feature, never a multiplier.
The slot ledger is produced before Parts and survives missing or duplicated rows.
"""
from collections import defaultdict
from statistics import median
import re

import cv2
import numpy as np

from use_cases.estimation_cb_geometry_parts import dimension


def _cells(blob):
    image = cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        return [], None
    # Light leaders and dimension strings must not split a physical opening.
    white = (image > 178).astype(np.uint8)
    stats = cv2.connectedComponentsWithStats(white, connectivity=4)[2]
    return [(int(x), int(y), int(x+w), int(y+h)) for x,y,w,h,area in stats[1:]
            if x>0 and y>0 and w>4 and h>4 and area>.76*w*h
            and x+w<image.shape[1] and y+h<image.shape[0]], white


def _project(value, scale, refs):
    return dict(dimension(value*scale, "construction_assumption", refs),
                reason="Closed contour scaled from its registered elevation. Verify clearances.")


def _tray_slots(block, vid, cells, scale, refs):
    """Require repeated shallow closed bands touching the corresponding moving shelves."""
    slots = {}
    for fid, f in block["fields"].items():
        if f["view"]!=vid or f["role"]!="pull_out_shelf" or f.get("pending") or not f["box"]:
            continue
        x,y,r,b = f["box"]
        bands = [(t,u) for l,t,s,u in cells if l>=x-2 and s<=r+2 and abs(u-y)<=2
                 and s-l>=.45*(r-x) and .6*(b-y)<=u-t<=2.5*(b-y)]
        if len(bands)!=1:
            return []
        t,u = bands[0]
        slots[fid] = (y,u-t)
    if len({y for y,h in slots.values()})<2:
        return []
    heights = [h for y,h in slots.values()]
    if max(heights)>1.25*min(heights):
        return []
    height = _project(median(heights),scale,[*refs,*slots])
    return [dict(kind="glass_box",ref=vid+":"+fid,height=height) for fid in slots]


def _regions(g, eid, vid):
    for key in g["elements"][eid].get("observations",[]):
        o = g["observations"][key]
        if (o.get("view")==vid and o.get("unit")=="relative_1000" and o.get("box")
                and not o.get("repeat_of_view")):
            yield o["box"]


def _mirrors(g,eid,bays):
    # Only use the overview to distinguish locations. Derive dimensions on an
    # elevation, never from the size of the word or a perspective projection.
    views = [v for v,role in g["view_roles"].items()
             if role=="Axonometric view" and list(_regions(g,eid,v))]
    if len(views)!=1:
        return []
    overview, = views
    positions = {}
    for vid,bid,block,box,cells,white,scale,refs in bays:
        regions = [o for root in block["roots"] for o in _regions(g,root,overview)]
        if len(regions)==1:
            positions[bid] = regions[0]
    targets = {}
    for region in _regions(g,eid,overview):
        mid = (region[0]+region[2])/2
        hits = []
        for vid,bid,block,box,cells,white,scale,refs in bays:
            if bid not in positions:
                continue
            x,y,r,b = box
            o = positions[bid]
            center = (o[0]+o[2])/2
            for view,peer,_,other,_,_,ratio,_ in bays:
                if (view!=vid or peer not in positions or other[0]<=r or
                        abs(other[3]-b)>3 or abs(scale-ratio)>.08*scale):
                    continue
                right = positions[peer]
                if not center<mid<(right[0]+right[2])/2:
                    continue
                for l,t,s,u in cells:
                    if (abs(l-r)<=.06*(other[0]-r) and abs(s-other[0])<=.06*(other[0]-r)
                            and abs(u-b)<=4 and t<y):
                        hits.append((vid,[bid,peer],(l,t,s,u),scale,refs))
            if not o[0]<=mid<=o[2]:
                continue
            for f in block["fields"].values():
                if f["role"]!="open_shelf" or f["view"]!=vid or not f["box"] or f.get("pending"):
                    continue
                a,top,c,_ = f["box"]
                for l,t,s,u in cells:
                    if (a<=l<s<=c and abs(u-top)<=2 and abs(l+s-a-c)<.12*(c-a)
                            and .1*(c-a)<s-l<.9*(c-a) and u-t>s-l):
                        hits.append((vid,[bid],(l,t,s,u),scale,refs))
        if len(hits)!=1:
            return []
        vid,owners,cell,scale,refs = hits[0]
        l,t,s,u = cell
        ref = f"{vid}:{l},{t},{s},{u}"
        targets[ref] = dict(kind="mirror",owners=owners,ref=ref,region=region,overview=overview,
                            width=_project(s-l,scale,[*refs,ref]),height=_project(u-t,scale,[*refs,ref]))
    return list(targets.values())


def _mirror_lights(g,eid,mirrors):
    captions = {c["ref"] for c in g["elements"][eid].get("evidence",{}).get("captions",[])}
    if not captions or not mirrors:
        return []
    targets = {}
    for key,v,box,_ in g["evidence"]["labels"]:
        if key not in captions or not box:
            continue
        x,y = (box[0]+box[2])/2,(box[1]+box[3])/2
        near = []
        for m in mirrors:
            l,t,s,u = m["region"]
            if (m["overview"]==v and l-.2*(s-l)<=x<=s+.2*(s-l)
                    and t-.25*(u-t)<=y<=u+.25*(u-t)):
                near.append(m)
        if len(near)!=1:
            return []
        m, = near
        targets[m["ref"]] = dict(m,kind="mirror_light",caption=key)
    return list(targets.values())


def _detached_panels(bays):
    """A detached strip above a bay must match both edges and be isolated from dimension lines."""
    hits = []
    for vid,bid,block,box,cells,white,scale,refs in bays:
        x,y,r,_ = box
        for l,t,s,u in cells:
            if not (u<y and abs(l-x)<=.04*(r-x) and abs(s-r)<=.04*(r-x)
                    and u-t<.4*(s-l) and min(l,t)>=4 and s+4<white.shape[1]):
                continue
            if not (white[t-4:u+4,[l-4,s+3]].all() and white[[t-4,u+3],l-4:s+4].all()):
                continue
            ref = f"{vid}:{l},{t},{s},{u}"
            hits.append(dict(kind="infill",owners=[bid],ref=ref,width=block["envelope"]["width"],
                             height=_project(u-t,scale,[*refs,ref])))
    return hits if len(hits)==1 else []


def register(g,blocks,images):
    from .composition import _kind, _owners, _display_region
    groups = defaultdict(list)
    for eid,e in g["elements"].items():
        if e["scope"]=="make" and e.get("existence")=="confirmed" and e.get("purpose")=="confirmed":
            groups[_kind(e)].append(eid)
    if not images or not groups.keys() & {"glazing","mirror","infill"}:
        return {}
    cache, result = {}, {}
    def bays(eid):
        for bid in _owners(g,eid,blocks):
            b = blocks[bid]
            width = b["envelope"].get("width")
            if not width or not width.get("mm") or width.get("basis") not in ("printed_dimension","derived_dimension"):
                continue
            for vid,box in b["outlines"].items():
                if (vid not in images or g["view_roles"].get(vid) not in ("Front elevation","Side view")
                        or not box or box[2]<=box[0]):
                    continue
                if vid not in cache:
                    cache[vid] = _cells(images[vid])
                cells,white = cache[vid]
                if cells and vid in g["frames"] and white.shape==tuple(
                        g["frames"][vid][k] for k in ("height","width")):
                    yield vid,bid,b,box,cells,white,width["mm"]/(box[2]-box[0]),[vid,eid,*width["refs"]]
    if len(groups["glazing"])==1:
        eid, = groups["glazing"]
        for vid,bid,b,box,cells,_,scale,refs in bays(eid):
            region = _display_region(g,eid,b)
            if region and region[0]==vid and g["elements"][eid].get("evidence",{}).get("captions"):
                slots = _tray_slots(b,vid,cells,scale,refs)
                if slots:
                    result.setdefault(eid,[]).extend(dict(s,owners=[bid]) for s in slots)
    if len(groups["mirror"])==1:
        eid, = groups["mirror"]
        if (g["elements"][eid].get("evidence",{}).get("captions")
                and len(_owners(g,eid,blocks))>1 and (targets:=_mirrors(g,eid,list(bays(eid))))):
            result[eid] = targets
            for light in groups["lighting"]:
                if not g["elements"][light]["role"].split(".")[-1].isdigit():
                    continue
                owners = _owners(g,light,blocks)
                matches = _mirror_lights(g,light,targets)
                if matches and all(set(m["owners"])<=set(owners) for m in matches):
                    result[light] = matches
    if len(groups["infill"])==1:
        eid, = groups["infill"]
        refs = {c["ref"] for c in g["elements"][eid].get("evidence",{}).get("captions",[])}
        facade = any(k in refs and re.search(r"фасадн|fa[cç]ade|חזית", text, re.I)
                     for k,_,_,text in g["evidence"]["labels"])
        if facade and (panels:=_detached_panels(bays(eid))):
            result[eid] = panels
    return result
