"""Instance-scoped proposals before routing, evidence reconciliation before Parts."""
from collections import defaultdict
from copy import deepcopy
from io import BytesIO
import re

from PIL import Image

from use_cases.labor9 import lab, understanding_handoff as handoff
from use_cases.labor9.element_resolution import assigned_axis
from use_cases.labor9.labor91.enrichment import area, intersection
from use_cases.labor9.labor91.projection import pixels
from .witnesses import cabinets, center, drawing, near, single_value
from .supports import register as register_supports

DEPTH = re.compile(r"\bdepth\b|глубин\w*|עומק", re.I)
KINDS = {
    "worktop": r"\b(?:counter\s*top|work\s*top)\b|столешниц|משטח עבודה|פלטה עליונה",
    "cabinet": r"\b(?:base cabinet|carcass|cabinet body|casework)\b|корпус|ארון",
    "hanging_shelf": r"\bshelf\b|полк[ауи]|מדף",
}
EXCLUDE = re.compile(r"\b(?:existing|by others|not supplied|open (?:fridge |appliance )?bay)\b"
                     r"|существующ|не изготавлива|קיים",re.I)


def _seal(p):
    p["routing"],p["source_requirements"],open_items=handoff._contract_fields(p)
    p["pending"].update(open_items)
    p["readiness"]="ready_with_assumptions" if p["assumptions"] or any(p["pending"].values()) else "ready"
    p["sha256"]=lab.snapshot_digest({k:v for k,v in p.items() if k!="sha256"})
    return handoff.validate(p)


def preliminary(packet):
    """Keep every proposal including holds. No additional purchase or count authority."""
    handoff.validate(packet)
    p=deepcopy(packet)
    claims={}
    for eid,e in p["elements"].items():
        claim=e.get("proposal") or {}
        if (claim.get("scope")!="make" or e["scope"] not in ("make","review") or
                e["parent"] or e["possible_same_as"] or e.get("cells") or
                e["evidence"].get("assembly_feature") or e["evidence"].get("registered") not in (None,"drawers")):
            continue
        title=claim["name"]
        if EXCLUDE.search(title) or re.search(r"^(?:lighting|groove|notch|паз|подсветк|חריץ|תאור)",title,re.I):
            continue
        kind=next((k for k,rx in KINDS.items() if re.search(rx,title,re.I)),None)
        if not kind:
            continue
        # A direct, assigned numeric reading needs no second depth caption.
        notes=[mid for mid,r in p["readings"].items() if r["proposal"]["element"]==eid
               and r["proposal"]["status"] in ("usable","duplicate")
               and r["decision"]["status"] in ("unresolved","duplicate")
               and r["source_mm"] and r["source_mm"]>0
               and assigned_axis(r["proposal"]["role"])=="depth"
               and (DEPTH.search(r["literal"]) or re.fullmatch(r"\d+(?:[.,]\d+)?",r["literal"]))]
        claims[eid]=dict(kind=kind,notes=notes,observations=e["source_observations"],
                         prior=dict(scope=e["scope"],role=e["role"]))
    # A provisional identity survives even when no manufacturing rule is available.
    facts={eid:dict(existence=e["existence"],purpose=e["purpose"],scope=e["scope"],
                    role=e["role"],parent=e["parent"],observations=list(e["source_observations"]),
                    proposed_readings=[]) for eid,e in p["elements"].items()}
    for mid,r in p["readings"].items():
        target=r["proposal"]["element"]
        if target in facts:
            facts[target]["proposed_readings"].append(mid)
    p["resolution"]=dict(phase="preliminary",input=packet["sha256"],candidates=claims,
                         initial=facts,decisions={},questions=[])
    return _seal(p)


def _candidate(p, eid, sheet):
    claim=p["resolution"]["candidates"][eid]
    view=sheet["view"]
    boxes=[pixels(sheet["frame"],o["box"],o["unit"]) for ref in claim["observations"]
           if (o:=p["observations"][ref])["view"]==view]
    boxes=[b for b in boxes if b]
    refs=[i for i in claim["notes"] if view in p["readings"][i]["views"]]
    if not boxes or not refs:
        return
    values={p["readings"][i]["source_mm"] for i in refs}
    if len(values)!=1:
        p["resolution"]["questions"].append(dict(element=eid,reason="depth_conflict",refs=refs))
        return
    return dict(kind=claim["kind"],boxes=boxes,depth=values.pop(),notes=refs)


def _span_on(sheet,box,axis):
    tolerance = max(3, .02*(box[axis+2]-box[axis]))
    return [s for s in sheet["spans"] if s["axis"] == axis
            and abs(s["lo"]-box[axis]) <= tolerance
            and abs(s["hi"]-box[axis+2]) <= tolerance]


def _case(sheet,plans,group,c):
    box=group["box"]
    # Use the outer edges of vertical stock touching the face grid.
    full=list(box)
    for q in sheet["quads"]:
        if abs(q[1]-box[1])>1 or q[3]<box[3]-1 or q[2]-q[0]>.08*(box[2]-box[0]):
            continue
        if abs(q[2]-box[0])<1:
            full[0]=min(full[0],q[0])
        if abs(q[0]-box[2])<1:
            full[2]=max(full[2],q[2])
    height = single_value(_span_on(sheet,full,1))
    elevations = _span_on(sheet,full,0)
    width = single_value(elevations)
    # Plan evidence may fill an absent width, never mask conflicting spans.
    if not height or (elevations and not width):
        return
    # A plan span is eligible only when a plan contour of the annotated
    # depth encloses that interval, and the elevation corroborates its width.
    matches=[]
    for plan in plans:
        if not plan["scale"]:
            continue
        for q in plan["quads"]:
            if not near((q[3]-q[1])/plan["scale"],c["depth"]):
                continue
            for s in plan["spans"]:
                if (s["axis"]==0 and q[0]-2<=s["lo"]<s["hi"]<=q[2]+2 and
                        near(s["mm"],(full[2]-full[0])*height["mm"]/(full[3]-full[1]))):
                    matches.append(s)
    if width and any(not near(width["mm"],s["mm"]) for s in matches):
        return
    width=width or single_value(matches)
    if not width:
        return
    return dict(group,box=full,width=width,height=height,kind="cabinet",
                depth=c["depth"],notes=c["notes"],front=[group["base"]]+[x["index"] for x in group["cells"]])


def _thickness(p,sheet,box):
    # Very short leaders can stop a fraction of a pixel before each edge.
    # Both edges, the adjacent printed value and the local scale must agree.
    frame=sheet["frame"]
    values=[]
    for mid,r in p["readings"].items():
        mm=r["source_mm"]
        if (r["views"]!=[sheet["view"]] or not mm or mm<=0
                or r["decision"]["status"] in ("rejected","conflicting")
                or not re.fullmatch(r"\d+(?:[.,]\d+)?",r["literal"])
                or not near(mm*sheet["scale"],box[3]-box[1],.05)):
            continue
        z=pixels(frame,r["box"],r["unit"])
        if z and any(abs(y-box[1])<=1 and abs(b-box[3])<=1 and
                     abs(center(z)-x)<max(z[2]-z[0],3) and y-1<=center(z,1)<=b+1
                     for x,y,b in sheet["ticks"]):
            values.append(dict(mid=mid,mm=mm,view=sheet["view"]))
    return single_value(values)


def _surface(p,sheet,row,c,labels):
    role=c["kind"]
    ref=labels.get(row["label"])
    if not ref or ref[0]!=sheet["view"] or not re.search(KINDS[role],ref[2],re.I):
        return
    label=pixels(sheet["frame"],ref[1],"relative_1000")
    if not label or not intersection(label,row["box"]):
        return
    # Use the nearest dimension beside a thin slab. A continuous top can
    # have multiple separately marked sections. Never reuse its full width.
    options=[]
    for q in sheet["quads"]:
        if not (q[2]-q[0]>8*(q[3]-q[1]) and q[0]<=center(label)<=q[2]):
            continue
        if not 0<=q[1]-center(label,1)<=.25*sheet["frame"]["height"]:
            continue
        for s in sheet["spans"]:
            if (s["axis"] or not q[0]-2<=s["lo"]<=center(row["box"])<=s["hi"]<=q[2]+2
                    or abs(s["line"]-center(q,1))>.06*sheet["frame"]["height"]):
                continue
            options.append((s,q))
    if options:
        gap=min(q[1]-center(label,1) for s,q in options)
        options=[(s,q) for s,q in options if q[1]-center(label,1)<=gap+1]
    width=single_value([s for s,q in options])
    if not width:
        return
    q=next(q for s,q in options if s==width)
    thickness=_thickness(p,sheet,q)
    return dict(view=sheet["view"],kind=role,**({"thickness":thickness} if thickness else {}),box=[width["lo"],q[1],width["hi"],q[3]],
                width=width,depth=c["depth"],notes=c["notes"],front=[row["index"]],label=row["label"])


def _collect(p,sheets,observations):
    labels={k:(v,b,t) for k,v,b,t in p["evidence"]["labels"]}
    plans=[s for v,s in sheets.items() if p["views"][v]["projection"]=="Top view"]
    skip={v for g in p["repeats"] for v in g["views"][1:]}
    for v,s in sheets.items():
        if (not s["scale"] or v in skip or p["views"][v]["projection"]!="Front elevation"
                or p["views"][v]["content"] in ("Interior","Context")):
            continue
        groups=list(cabinets(s,observations,labels))
        for eid in p["resolution"]["candidates"]:
            c=_candidate(p,eid,s)
            if not c:
                continue
            if c["kind"]=="cabinet":
                for group in groups:
                    box=group["box"]
                    if not any(intersection(box,b)>.5*min(area(b),area(box)) for b in c["boxes"]):
                        continue
                    if match:=_case(s,plans,group,c):
                        yield eid,match
            else:
                role="worktop" if c["kind"]=="worktop" else "open_shelf"
                for row in observations:
                    if (row["role"]!=role or row["view"]!=v or row["layer"]=="Interior"
                            or not any(intersection(b,row["box"])>.35*min(area(b),area(row["box"]))
                                       for b in c["boxes"])):
                        continue
                    if match:=_surface(p,s,row,c,labels):
                        yield eid,match



def _unique(p, matches, measured):
    by_owner=defaultdict(list)
    by_slot=defaultdict(set)
    for eid,match in matches:
        slot=(match["view"],tuple(match["box"]))
        by_owner[eid].append(match)
        by_slot[slot].add(eid)
    for eid,options in by_owner.items():
        match=options[0]
        owners=by_slot[match["view"],tuple(match["box"])]
        if len(options)!=1 or len(owners)!=1:
            p["resolution"]["questions"].append(dict(element=eid,reason="ambiguous_instance"))
            continue
        existing=[block for block in measured["blocks"].values() if eid in block["roots"]]
        if any(block["envelope"].get(axis,{}).get("basis")=="printed_dimension"
               and not near(block["envelope"][axis]["mm"],match[axis]["mm"] if axis!="depth"
                            else match["depth"]) for block in existing
               for axis in ("width","height","depth") if axis in match):
            p["resolution"]["questions"].append(dict(element=eid,reason="conflicting_envelope"))
            continue
        yield eid,match


def _sources(p, refs):
    """Expand only explicit same-mark aliases. Never equate two readings by value."""
    result=dict.fromkeys(refs)
    for mid in refs:
        row=p["readings"][mid]
        seen=set()
        while row["decision"]["status"]=="duplicate":
            key=row["decision"].get("source")
            if key not in p["readings"] or key in seen:
                break
            seen.add(key)
            linked=p["readings"][key]
            if linked["source_mm"]!=row["source_mm"] or not set(row["views"]) & set(linked["views"]):
                break
            result[key]=None
            row=linked
    return list(result)


def _attach(p,eid,m):
    e=p["elements"][eid]
    role=m["kind"]+"."+eid
    v=m["view"]
    ref="resolved."+eid
    if ref in p["observations"]:
        p["resolution"]["questions"].append(dict(element=eid,reason="conflicting_instance"))
        return
    # Preflight all axes before changing this instance or any source owner.
    changes=[]
    for axis in ("width","depth","height","thickness"):
        if axis not in m:
            continue
        refs=_sources(p,m["notes"] if axis=="depth" else [m[axis]["mid"]])
        value=m["depth"] if axis=="depth" else m[axis]["mm"]
        key=role+"."+axis
        existing=p["dimensions"].get(key)
        if (not refs or any(p["readings"][mid]["source_mm"]!=value for mid in refs)
                or existing and (existing.get("element")!=eid or existing.get("mm")!=value
                                 or existing.get("status")!="confirmed")):
            p["resolution"]["questions"].append(dict(element=eid,reason="conflicting_envelope",refs=refs))
            return
        if not existing:
            changes.append((axis,refs,value,key))
    p["observations"][ref]=dict(kind="registered_bounds",view=v,page=p["views"][v]["page"],
                                box=m["box"],unit="package_pixels",relation="measured")
    e.update(role=role,scope="make",existence="confirmed",purpose="confirmed",
             observations=[ref],parent=m.get("parent"))
    e["evidence"]["resolution"]=m
    p["resolution"]["decisions"][eid]=m
    p["pending"]["claims"]=[x for x in p["pending"]["claims"] if x!=eid]
    if m["kind"]=="worktop":
        p["spatial"]["zones"][role]=dict(kind="surface_region",element=eid,view=v,box=m["box"])
    for axis,refs,value,key in changes:
        for mid in refs:
            r=p["readings"][mid]
            if r["decision"].get("basis")=="registered_span" and r["decision"].get("role")==axis:
                prior=r["decision"]
                owners=set(prior.get("owners",[]))|{role}
                if prior.get("owner"):
                    owners.add(prior.pop("owner"))
                prior["owners"]=sorted(owners)
            if r["decision"]["status"]=="unresolved":
                r["decision"]=dict(status="confirmed",owner=role,role=axis,mm=value,
                                   basis="printed_note" if axis=="depth" else "registered_span",
                                   previous=r["decision"])
                p["pending"]["readings"]=[k for k in p["pending"]["readings"] if k!=mid]
        p["dimensions"][key]=dict(element=eid,role=axis,owner=role,refs=refs,mm=value,
                                   origin="explicit",status="confirmed")


def _plinth(p,sheets,observations):
    # A single order line may cover several separate runs. Require one
    # measured foot under every eligible body before sharing the feature.
    claims=[k for k,e in p["elements"].items() if e["role"]=="plinth" and e["scope"]=="make"
            and not e["parent"] and not e["possible_same_as"]]
    if len(claims)!=1 or "plinth.height" in p["dimensions"] or "plinth.height" in p["assumptions"]:
        return
    eid,=claims
    bases={}
    values=[]
    by_index={r["index"]:r for r in observations}
    sources=[]
    for root,m in p["resolution"]["decisions"].items():
        if m["kind"]!="cabinet":
            continue
        row=by_index[m["base"]]
        f=m["foot"]
        height=(f[3]-f[1])*m["height"]["mm"]/(m["box"][3]-m["box"][1])
        labels=[k for k,v,b,t in p["evidence"]["labels"] if v==m["view"] and
                re.search(r"צוקל|plinth|toe.?kick|цокол",t,re.I)
                and (z:=pixels(sheets[v]["frame"],b,"relative_1000")) and
                intersection(z,f)>.45*area(z)]
        if not labels or row["label"] not in labels:
            return
        bases[str(row["index"])]=root
        sources.append("elements/"+root+"/evidence/resolution/foot")
        values.append(height)
    if not values or not near(min(values),max(values),.05):
        return
    refs=[k for k,r in p["readings"].items() if r["proposal"]["element"]==eid
          and r["proposal"]["status"] in ("usable","duplicate") and r["source_mm"]
          and r["decision"]["status"] in ("unresolved","duplicate")
          and near(r["source_mm"],sum(values)/len(values),.05)]
    if len({p["readings"][k]["source_mm"] for k in refs})!=1:
        return
    p["elements"][eid]["evidence"]["resolution"]=dict(bases=bases)
    book=handoff.assumption_rules.Book(p)
    book.add("plinth.height",p["readings"][refs[0]]["source_mm"],"projected_foot_with_height_note",
             sources+["readings/"+k for k in refs],unit="mm",stages=("geometry",))
    p["assumptions"].update(book.rows)


def _unbound(p):
    resolved=p["resolution"]
    for eid,claim in resolved["candidates"].items():
        if (eid not in resolved["decisions"] and p["elements"][eid]["scope"]=="review"
                and not any(q["element"]==eid for q in resolved["questions"])):
            resolved["questions"].append(dict(element=eid,reason="unbound_candidate",refs=claim["notes"]))
    p["pending"]["resolution"]=resolved["questions"]


def needs_geometry(draft):
    # The two existing local recoveries require a printed depth, or a display
    # case whose separate support can be registered from the first pass.
    return (any(c["notes"] for c in draft["resolution"]["candidates"].values())
            or "display_cabinet" in draft["routing"]["scenarios"])


def close_draft(draft):
    p=deepcopy(draft)
    p["resolution"].update(phase="final",preliminary=draft["sha256"])
    _unbound(p)
    return _seal(p)


def finalize(draft, stage, measured, reading, native, images, pack):
    """Resolve only uniquely corroborated claims. Reuse the existing material-independent handoff."""
    handoff.validate(draft)
    lab.require(draft["resolution"]["phase"]=="preliminary" and
                reading["package"]==draft["source"]["package"] and
                stage["understanding"]["input"]==draft["sha256"],"mixed resolution inputs")
    lab.require(lab.snapshot_digest(pack)==draft["source"]["package"], "mixed packages")
    p=deepcopy(draft)
    resolved=p["resolution"]
    resolved.update(phase="final",preliminary=draft["sha256"],geometry=measured["sha256"],
                    front=stage["front"]["sha256"])
    sheets={}
    for v,plane in native.items():
        with Image.open(BytesIO(images[v])) as image:
            sheets[v]=drawing(p,v,plane,*image.size)
    observations=stage["front"]["independent"]["observations"]
    matches=dict(_unique(p,_collect(p,sheets,observations),measured))
    for eid,m in matches.items():
        if m["kind"]=="worktop":
            above=m["box"]
            supports=[key for key,item in matches.items() if item["kind"]=="cabinet"
                      and item["view"]==m["view"] and abs(item["box"][1]-above[3])<2
                      and above[0]<=center(item["box"])<=above[2]]
            if len(supports)!=1:
                resolved["questions"].append(dict(element=eid,reason="worktop_support",options=supports))
                continue
            m["parent"]=supports[0]
        _attach(p,eid,m)
    _unbound(p)
    if resolved["decisions"]:
        p["assumptions"]=handoff.assumption_rules.resolve(p,pack)
        _plinth(p,sheets,observations)
    register_supports(p, sheets, measured, images)
    return _seal(p)
