"""Conservative secondary dimensions from the saved, registered elevations."""
from itertools import pairwise
from statistics import median

from use_cases.estimation_cb_geometry_parts import dimension


def panel_stacks(g, blocks):
    """Local panel caption + signed end span + full-height stack. No motion inferred."""
    proposals = {}
    for view, entry in g.get("panel_contours",{}).items():
        if any(f["view"]==view for b in blocks.values() for f in b["fields"].values()):
            continue
        owners = []
        for bid,b in blocks.items():
            depth,h = (b["envelope"].get(k,{}) for k in ("depth","height"))
            if (len(b["roots"])!=1 or depth.get("basis")!="printed_dimension"
                    or h.get("basis")!="printed_dimension" or not depth.get("mm") or not h.get("mm")):
                continue
            owner = g["elements"].get(b["roots"][0],{})
            if owner.get("scope","make")!="make" or owner.get("possible_same_as"):
                continue
            for ref in depth["refs"]:
                d = g["readings"].get(ref,{}).get("decision") or {}
                if (d.get("status")=="confirmed" and d.get("basis")=="signed_axes"
                        and (not d.get("owner") or d["owner"]==owner.get("role"))
                        and d.get("view")==view and d.get("role")=="depth" and d.get("mm")==depth["mm"]):
                    owners.append((bid,depth,h))
                    break
        if len(owners)!=1:
            continue
        bid,depth,height = owners[0]
        if any(f["role"] in ("fixed_panel","door_cladding") for f in blocks[bid]["fields"].values()):
            continue
        boxes = sorted(entry["boxes"].items(),key=lambda x:x[1][1])
        if len(boxes)<2:
            continue
        left,top,right,_ = boxes[0][1]
        span,h = boxes[-1][1][3]-top,height["mm"]
        if span<=0 or abs((right-left)*h/(span*depth["mm"])-1)>.15:
            continue
        if any(abs(l-left)>3 or abs(r-right)>3 or y>=bottom for _,(l,y,r,bottom) in boxes):
            continue
        cuts,refs = [0],[view,*entry["refs"],*height["refs"]]
        for (_,a),(_,b) in pairwise(boxes):
            if not 0<=b[1]-a[3]<=max(5,span*.015):
                break
            cut = round(h*((a[3]+b[1])/2-top)/span)
            # Only use a printed tier that also aligns in a same-height
            # elevation showing this very end alongside its neighbour.
            aligned = {}
            for peer in blocks.values():
                if peer["envelope"].get("height",{}).get("mm")!=h:
                    continue
                for field in peer["fields"].values():
                    v = field["view"]
                    level = field.get("dimensions",{}).get("height",{})
                    if (level.get("basis")=="printed_dimension" and v in peer.get("outlines",{})
                            and abs(field["box"][1]-peer["outlines"][v][1])<=3
                            and abs(level["mm"]-cut)<=.015*h
                            and any(v in g["readings"].get(k,{}).get("views",[]) for k in depth["refs"])):
                        aligned[level["mm"]] = level["refs"]
            if len(aligned)==1:
                cut = next(iter(aligned))
                refs.extend(aligned[cut])
            cuts.append(cut)
        else:
            cuts.append(h)
            if any(end<=start for start,end in pairwise(cuts)):
                continue
            matches = [k for k,e in g["elements"].items()
                       if ((e.get("proposal") or {}).get("kind") or "").lower().replace(" ","_") in ("fixed_panel","side_panel")
                       and any(g["observations"].get(i,{}).get("view")==view for i in e.get("source_observations",()))]
            if len(matches)>1:
                continue
            if matches:
                child = g["elements"][matches[0]]
                if (child.get("scope") not in ("make","review") or child.get("possible_same_as")
                        or child.get("parent") not in (None,blocks[bid]["roots"][0])):
                    continue
            rows = [dict(view=view,box=box,ref=view+":"+cid,width=depth,
                         element=matches[0] if matches else blocks[bid]["roots"][0],
                         height=dimension(end-start,"scaled_projection",list(dict.fromkeys(refs))))
                    for (cid,box),(start,end) in zip(boxes,pairwise(cuts))]
            proposals.setdefault(bid,[]).append(rows)
    return {bid:options[0] for bid,options in proposals.items() if len(options)==1}


def panel_spans(g, block, view):
    """Recover a panel grid only when independent plan widths and stacked heights agree."""
    plane = "wall."+view
    widths = [d for k,d in g["dimensions"].items() if k.startswith(plane+".bay.")
              and k.endswith(".width") and d["status"]=="confirmed" and d.get("mm")]
    total = g["dimensions"].get(plane+".width",{})
    if len(widths)<2 or not total.get("mm") or sum(w["mm"] for w in widths)!=total["mm"]:
        return {}
    bands = sorted((b for b in g["spatial"]["vertical_bands"] if b.get("view")==view),
                   key=lambda b:b["lower_mm"])
    if len(bands)<2 or any(a["upper_mm"]!=b["lower_mm"] for a,b in pairwise(bands)):
        return {}
    fields = {k:f["box"] for k,f in block["fields"].items() if f["view"]==view and f.get("box")}
    # Use printed levels directly. A designer can stretch one tier, so
    # inconsistent pixels/mm across tiers must not be averaged or propagated.
    frame = g["frames"][view]
    plan = g["spatial"]["zones"].get(plane,{}).get("plan")
    if not plan or not fields:
        return {}
    levels = {}
    for band in bands:
        for ref,level in zip(band["refs"],(band["lower_mm"],band["upper_mm"])):
            m = g["readings"].get(ref,{})
            if (m.get("views")!=[view] or m.get("unit")!="relative_1000" or
                    m.get("source_mm")!=level or not m.get("box")):
                return {}
            levels[level] = sum(m["box"][1::2])*frame["height"]/2000
    result = {}
    for band in bands:
        top,bottom = levels[band["upper_mm"]],levels[band["lower_mm"]]
        tol = .035*frame["height"]
        if bottom-top<3*tol:
            continue
        tier = sorted((l,r,fid) for fid,(l,t,r,b) in fields.items()
                      if abs(t-top)<tol and abs(b-bottom)<tol)
        if len(tier)<2 or any(abs(a[1]-b[0])>.02*frame["width"] for a,b in pairwise(tier)):
            continue
        # Only an unambiguous repeated width with matching multiplicity.
        if max(r-l for l,r,_ in tier)>1.05*min(r-l for l,r,_ in tier):
            continue
        sizes = [mm for mm in sorted({d["mm"] for d in widths})
                 if sum(d["mm"]==mm for d in widths)==len(tier)]
        if len(sizes)!=1:
            continue
        refs = sorted(ref for d in widths if d["mm"]==sizes[0] for ref in d["refs"])
        for fid,(l,t,r,b) in fields.items():
            if not any(max(abs(l-a),abs(r-c))<.025*frame["width"] for a,c,_ in tier):
                continue
            spans = [z for z in bands if abs(levels[z["upper_mm"]]-t)<tol
                     and abs(levels[z["lower_mm"]]-b)<tol]
            if len(spans)==1:
                z, = spans
                result[fid] = {axis:dict(dimension(mm,"construction_assumption",refs+z["refs"]),
                    reason="Repeated plan bays aligned to labelled elevation levels. Verify tier scale.")
                    for axis,mm in (("width",sizes[0]),("height",z["interval_mm"]))}
    return result


def _paired_levels(image, box):
    """Pairs of periodic dashed strokes, repeated vertically in one bay."""
    import numpy as np
    from itertools import groupby

    x,y,r,b = map(round,box)
    if not (0<=x<r<=image.shape[1] and 0<=y<b<=image.shape[0]) or r-x<24:
        return []
    ink = image[y:b,x:r] < 220
    rows = []
    for j in np.flatnonzero((ink.mean(axis=1)>.42) & (ink.mean(axis=1)<.9)):
        edges = np.flatnonzero(np.diff(np.r_[False,ink[j],False]))
        strokes = [(l,u) for l,u in zip(edges[::2],edges[1::2]) if u-l>=.04*(r-x)]
        if len(strokes)<4:
            continue
        pitch = np.diff([.5*(l+u) for l,u in strokes])
        if (max(pitch)<1.45*min(pitch) and strokes[-1][1]-strokes[0][0]>.72*(r-x)
                and max(u-l for l,u in strokes)<median(pitch)):
            rows.append(int(j)+y)
    runs = [median(v for _,v in group) for _,group in groupby(enumerate(rows),lambda a:a[1]-a[0])]
    pairs = [(a+c)/2 for a,c in zip(runs,runs[1:]) if 1<c-a<.08*(r-x)]
    if len(pairs)<3:
        return []
    step = median(np.diff(pairs))
    if step<.1*(r-x) or any(abs(d-step)>.15*step for d in np.diff(pairs)):
        return []
    return [float(level) for level in pairs]


def _open_levels(row, image):
    """Repeated horizontal board edges inside one independently labelled open bay."""
    from io import BytesIO
    from PIL import Image
    import numpy as np
    from ..surface_geometry import intervals
    with Image.open(BytesIO(image)) as im:
        if im.width*im.height>5_000_000:return []
        gray=np.asarray(im.convert("L"),dtype=float)
    left,top,right,bottom=map(round,row["box"])
    inset=round((right-left)*.12)
    if not (0<=left<right<=gray.shape[1] and 0<=top<bottom<=gray.shape[0] and inset>=2):return []
    steps=np.diff(gray[top:bottom,left+inset:right-inset],axis=0)
    edges=[(a,b,steps[a:b+1].mean()) for a,b in intervals((abs(steps)>12).mean(1)>.8)]
    levels=[]
    for (lo,_,a),(_,hi,b) in pairwise(edges):
        if a>0>b and 2<=hi-lo<=.08*(right-left):
            levels.append(top+(lo+hi)/2)
    if len(levels)<3 or max(np.diff(levels))>1.5*min(np.diff(levels)):return []
    return levels


def shelf_bays(g, block, images):
    """Recover missing shelves from a closed width chain, upright boundaries and repeated strokes."""
    from .geometry import _by_role
    if len(block["roots"])!=1 or not images:
        return []
    root, = block["roots"]
    role = g["elements"][root]["role"]
    grouped=[c for c in g.get("front_components",()) if c["owner"]==root and c.get("basis")=="shelf_bank"]
    if not grouped and not block.get("fields"):
        # A labelled bank can have measured strokes even when Front described
        # only some levels. Prefer the full region of this same physical child.
        from .front_resolution import open_bank_label, _child_witness
        from .projection import pixels
        labels = {ref:(v,box,t) for ref,v,box,t in g.get("evidence",{}).get("labels",())}
        for eid,e in g["elements"].items():
            if (e.get("parent") or (e.get("proposal") or {}).get("parent"))!=root:
                continue
            if any(c["owner"]==root and c.get("role") in ("internal_shelf","open_shelf")
                   and c.get("element") not in (None,eid) for c in g.get("front_components",())):
                continue
            for k in e.get("source_observations",()):
                obs=g["observations"][k]
                v=obs["view"]
                if v not in images or v not in g["frames"] or not open_bank_label(labels,v,""):
                    continue
                box=pixels(g["frames"][v],obs["box"],obs["unit"])
                probe=dict(view=v,box=box,role="internal_shelf")
                if (box and box[3]-box[1]>.5*g["frames"][v]["height"]
                        and _child_witness(g,g["frames"],root,probe) and probe["element"]==eid):
                    grouped.append(probe)
        # The section itself may be the shelf bank. Restrict this to a
        # uniquely labelled region with no competing child or second case.
        if not grouped:
            section=g["elements"][root]
            for key in section.get("source_observations",()):
                obs=g["observations"][key]
                v=obs["view"]
                if (v not in images or v not in g["frames"] or not open_bank_label(labels,v,"")
                        or section.get("scope")!="make" or section.get("possible_same_as")
                        or not any(c["view"]==v and c["owner"]==root and c["role"]=="internal_shelf"
                                   and not c.get("element") for c in g.get("front_components",()))):
                    continue
                if any(k!=root and e.get("scope") in ("make","review","excluded","host")
                       and any(g["observations"][a]["view"]==v for a in e.get("source_observations",()))
                       for k,e in g["elements"].items()):continue
                box=pixels(g["frames"][v],obs["box"],obs["unit"])
                if box and box[3]-box[1]>.5*g["frames"][v]["height"]:
                    grouped.append(dict(view=v,box=box,element=root))
    if len(grouped)==1 and all(k in block["envelope"] for k in ("width","depth")):
        row,=grouped
        vid=row["view"]
        # Front can box a label or a sliver of the shelf bank. Use the enclosing
        # region of the same child, never another bay or another projection.
        from .projection import pixels
        x,y,r,b=row["box"]
        boxes=[]
        child = g["elements"].get(row["element"],{})
        for ref in child.get("source_observations",()):
            obs=g["observations"][ref]
            if obs["view"]!=vid or child.get("possible_same_as"):
                continue
            box=pixels(g["frames"][vid],obs["box"],obs["unit"])
            if box and box[0]<=x and box[2]>=r and min(b,box[3])-max(y,box[1])>=.8*(b-y):
                boxes.append(box)
        region=row["box"]
        levels=_open_levels(row,images[vid]) if vid in images else []
        if not levels and len(boxes)==1 and vid in images and boxes[0]!=region:
            region=boxes[0]
            levels=_open_levels(dict(row,box=region),images[vid])
        if levels:
            bank = dict(element=row["element"],view=vid,box=region,levels=levels,
                        span=block["envelope"]["width"],upper=None,depth=None)
            if "index" in row:
                bank["front_observation"]=row["index"]
            return [bank]
    children = {i:e for i,e in g["elements"].items() if e.get("parent")==root and e["scope"]=="make"}
    shelves = [i for i,e in children.items() if e["role"]=="shelves"]
    if (len(shelves)!=1 or any(o.get("owner")==root for o in g.get("interior_observations",[]))
            or not role or not block["envelope"].get("width")):
        return []
    eid, = shelves
    outlines = children[eid].get("evidence",{}).get("outlines",[])
    bays = [d for k,d in g["dimensions"].items() if k.startswith(role+".bay.") and k.endswith(".width")
            and d.get("mm") and d["status"]=="confirmed"]
    width = block["envelope"]["width"]["mm"]
    if not block["envelope"].get("depth") or len(outlines)!=1 or len(bays)<2 or sum(d["mm"] for d in bays)!=width:
        return []
    vid = outlines[0]["view"]
    if g["view_roles"].get(vid) not in ("Front elevation","Rear view","Side view") or vid not in images or vid not in block["outlines"] or not outlines[0].get("box"):
        return []
    from io import BytesIO
    from PIL import Image
    import numpy as np
    frame = g["frames"][vid]
    image = np.asarray(Image.open(BytesIO(images[vid])).convert("L"))
    if image.shape!=(frame["height"],frame["width"]):
        return []
    x,y,r,b = [round(a*frame[k]/1000) for a,k in zip(outlines[0]["box"],("width","height")*2)]
    l,t,u,v = block["outlines"][vid]
    x,y,r,b = max(x,round(l)),max(y,round(t)),min(r,round(u)),min(b,round(v))
    if not (0<=x<r<=image.shape[1] and 0<=y<b<=image.shape[0]) or r-x<.94*(u-l):
        return []
    x,r = round(l),round(u)
    if x<0 or r>image.shape[1]:
        return []
    lines = np.flatnonzero((image[y:b,x:r]<205).mean(axis=0)>.75)+x
    if not len(lines):
        return []
    boundaries = np.split(lines, np.where(np.diff(lines)>.025*(r-x))[0]+1)
    if len(boundaries)!=len(bays)+1:
        return []
    result = []
    for left,right in pairwise(boundaries):
        a,c = int(left[-1])+1,int(right[0])
        measured = width*(median(right)-median(left))/(u-l)
        matches = [d for d in bays if abs(d["mm"]-measured)<.05*width]
        if len(matches)!=1:
            return []
        bay, = matches
        levels = _paired_levels(image,(a,y,c,b))
        if not levels:
            return []
        upper = []
        for i,e in children.items():
            if e["role"]!="upper" or not (depth := _by_role(g,i,"depth")):
                continue
            for ref in depth["refs"]:
                note = g["readings"].get(ref,{})
                if note.get("views")==[vid] and note.get("unit")=="relative_1000" and note.get("box"):
                    cx,cy = [(note["box"][j]+note["box"][j+2])*frame[k]/2000
                             for j,k in enumerate(("width","height"))]
                    if a<=cx<=c and y<=cy<=b:
                        upper.append((i,depth))
        if len(upper)>1:
            return []
        result.append(dict(element=eid,view=vid,box=[a,y,c,b],levels=levels,span=bay,
                           upper=upper[0][0] if upper else None,depth=upper[0][1] if upper else None))
    # Do not reuse one dimension for several visually similar columns.
    if len({tuple(d["span"]["refs"]) for d in result})!=len(bays):
        return []
    return result
