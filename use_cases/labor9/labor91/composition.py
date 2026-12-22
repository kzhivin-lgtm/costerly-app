"""Reconcile owned secondary features with the primary bill before Parts Check.

Registered fields remain authoritative. Attachments may annotate them, add a
separately evidenced component or leave a review reason, never add a new unit.
"""
from collections import defaultdict
import re
from copy import deepcopy
from statistics import median

from use_cases import estimation_cb_geometry_parts as cb
from use_cases.estimation_node_contract import issue_part_references
from ..lab import require
from . import geometry


def _working(mm, refs, reason):
    return dict(cb.dimension(mm, "construction_assumption", refs), reason=reason)


def _kind(element):
    return (element.get("role") or "").split(".")[0]


def _owners(g, eid, blocks):
    element = g["elements"][eid]
    parent = element.get("parent")
    direct = [bid for bid,b in blocks.items() if eid in b["members"] or parent in b["roots"]]
    link = (g.get("feature_links") or {}).get(eid, {})
    if direct:
        return direct
    if link.get("status") in ("linked", "shared", "shared_context", "context", "partial"):
        return [bid for bid in link["block_refs"] if bid in blocks]
    return []


def _span(box, axis=0):
    return box[axis+2]-box[axis]


def _horiz(env, outline, box, ref):
    return _working(env["width"]["mm"]*_span(box)/_span(outline),
                    [ref,*env["width"]["refs"]], "Width projected in the owning elevation.")


def _attach(rows, eid, reason):
    for row in rows:
        row.update(element_id=eid, construction_basis=reason)
    return rows


def _faces(g, block, rows):
    # A second description of a registered tier does not buy another set of doors.
    aliases = defaultdict(list)
    for eid,e in g["elements"].items():
        kind = _kind(e)
        if e["scope"] != "make" or kind not in ("fronts","drawers"):
            continue
        if eid not in g.get("feature_links",{}) or block["id"] not in g["feature_links"][eid]["block_refs"]:
            continue
        for o in e.get("evidence",{}).get("outlines",[]):
            vid = o["view"]
            frame = g["frames"].get(vid)
            if not frame or not o.get("box"):
                continue
            a,t,b,u = [x*frame[axis]/1000 for x,axis in zip(o["box"],("width","height")*2)]
            for fid,f in block["fields"].items():
                if (f["view"] != vid or not f["box"] or f.get("pending") or f["layer"] == "Interior"
                        or f["role"] != ("drawer" if kind=="drawers" else "door")):
                    continue
                x,y,r,s = f["box"]
                if a <= (x+r)/2 <= b and t <= (y+s)/2 <= u and min(u,s)-max(t,y) >= .7*(s-y):
                    aliases[fid].append(eid)
    for row in rows:
        if row["role"] not in ("door_front","drawer_front","lift_up_front"):
            continue
        ids = set(aliases.get(row.get("field_id"),()))
        if len(ids)==1:
            row["feature_alias"] = ids.pop()


def _shelf_depth(rows, depth):
    back = [r["dimensions"]["thickness"] for r in rows if r["role"]=="carcass_back"]
    if len(back)==1 and depth.get("mm") and 0 < (back[0].get("mm") or 0) < depth["mm"]:
        return cb.derived("construction_assumption",[depth,back[0]],lambda d,t:d-t,
                          reason="Internal board stops at the inner face of the back.")
    return depth


def _recovered_shelves(block, rows, add):
    from .parts import _sheet, CARCASS
    bays = block.get("shelf_bays",[])
    sides = [p["dimensions"]["thickness"] for p in rows if p["role"]=="carcass_side"]
    if not bays or len(sides)!=1:
        return
    existing={p.get("element_id") for p in rows if p["role"]=="cabinet_shelf"}
    for bay in bays:
        if None in existing or bay["element"] in existing:
            continue
        span = bay["span"]
        if span["mm"]<=2*sides[0]["mm"]:
            continue
        length = _working(span["mm"]-2*sides[0]["mm"],span["refs"]+sides[0]["refs"],
                          "Provisional clear span between two bay sides.")
        depth = _shelf_depth(rows,bay["depth"] or block["envelope"]["depth"])
        for level in bay["levels"]:
            row = _sheet("cabinet_shelf",length,depth,material=CARCASS,view_id=bay["view"],
                         shelf_level_px=level,bay_box=bay["box"])
            if bay["upper"]:
                row["feature_alias"] = bay["upper"]
            if "front_observation" in bay:
                row["front_observation"]=bay["front_observation"]
            add(block["id"],bay["element"],[row],
                "Paired shelf edges in a bounded bay. Verify divisions and shelf depth.")


def _tier_shelf(g, block):
    """Reuse an already sized division explicitly assigned to a fixed interior shelf."""
    found=defaultdict(set)
    for field in block.get("fields",{}).values():
        height=field.get("dimensions",{}).get("height") or {}
        if field.get("role")!="door" or field.get("pending") or height.get("basis")!="printed_dimension":
            continue
        for ref in height.get("refs",()):
            row=g.get("readings",{}).get(ref,{})
            proposal=row.get("proposal") or {}
            if (proposal.get("status") not in ("usable","duplicate") or row.get("source_mm")!=height.get("mm")
                    or (row.get("decision") or {}).get("status") in ("conflicting","rejected","context","split")):
                continue
            # The primary mark may belong to the case, and its duplicate
            # to the shelf on the interior elevation. Preserve both references.
            marks=[(ref,row)]
            if proposal.get("element") in block["roots"]:
                marks=[(k,r) for k,r in g["readings"].items() if r.get("source_mm")==height["mm"]
                       and (r.get("proposal") or {}).get("status")=="duplicate"
                       and (r.get("decision") or {}).get("status") in ("duplicate","unresolved","confirmed")]
            for key,mark in marks:
                eid=mark["proposal"].get("element")
                e=g.get("elements",{}).get(eid,{})
                claim=e.get("proposal") or {}
                if (claim.get("kind","").lower().replace(" ","_") not in ("fixed_shelf","fixed_open_shelf")
                        or claim.get("scope")!="make" or e.get("scope") not in ("make","review")
                        or e.get("possible_same_as") or claim.get("parent") not in block["roots"]
                        or e.get("parent") not in (None,claim["parent"])):
                    continue
                for obs in e.get("source_observations",()):
                    view=g["observations"][obs]["view"]
                    if g["view_content"].get(view)=="Interior" and (key==ref or view in mark.get("views",())):
                        found[eid,view].update([ref,key])
    if len(found)==1:
        (eid,view),refs=next(iter(found.items()))
        return eid,view,sorted(refs)


def _section_shelves(g, sections, observed):
    """A scoped count in the English brief can describe a span missing from Front."""
    from ..source_requirements import NEG, ALT, UNCERTAIN
    words = "one two three four five six seven eight nine ten eleven twelve".split()
    specified = defaultdict(dict)
    for row in g.get("requirements",()):
        key, text = row.get("element"), row.get("text","")
        if key not in sections or key in observed or re.search(NEG+"|"+ALT+"|"+UNCERTAIN,text,re.I):
            continue
        counts = re.findall(r"\b("+"|".join(words)+r"|[1-9]\d?)\s+(?:fixed |open |internal )?shel(?:f|ves)\b",text.lower())
        if len(counts)==1:
            count = int(counts[0]) if counts[0].isdigit() else words.index(counts[0])+1
            specified[key].setdefault(count,row["id"])
    for key,claims in specified.items():
        if len(claims)==1:
            count,ref = next(iter(claims.items()))
            yield key,count,ref


def _interiors(g, bid, block, rows, add):
    from .parts import _sheet, CARCASS
    env = block["envelope"]
    if not all(k in env for k in ("width","depth")) or block.get("linked_geometry"):
        return
    _recovered_shelves(block,rows,add)
    observations = g.get("interior_observations",[])
    decisions = g.get("contents",{}).get("observations",{})
    shelves, rails = defaultdict(list), defaultdict(list)
    for i,o in enumerate(observations):
        d = decisions.get(str(i),{})
        eid, vid = o.get("element"), o["view"]
        if (o["owner"] not in block["roots"] or vid not in block["outlines"]
                or o.get("unit") != "package_pixels" or not o.get("behind")
                or not set(o["behind"]) <= block["fields"].keys()):
            continue
        if eid and g["elements"].get(eid,{}).get("scope") != "make":
            continue
        if d.get("role")=="shelf" and o.get("box"):
            shelves[eid or o["owner"],vid].append((o["box"],i))
        if eid and d.get("role")=="hanging_zone" and o.get("refs"):
            rails[eid,vid].append(set(o["behind"]))
    for zone in g.get("contents",{}).get("zones",()):
        eid = zone.get("element")
        if (zone.get("role")=="open_bay" and zone["owner"] in block["roots"]
                and zone.get("unit")=="package_pixels" and zone["view"] in block["outlines"]
                and g["elements"].get(eid,{}).get("scope")=="make"):
            for box in zone.get("levels",[]):
                shelves[eid,zone["view"]].append((box,zone["anchor"]))
    existing = {p["role"] for p in rows}
    seen = defaultdict(list)
    for (eid,vid), observations in sorted(shelves.items()):
        if any(p["role"]=="cabinet_shelf" and p.get("element_id") in (None,eid,bid,*block["roots"])
               for p in rows) or sum(k[0]==eid for k in shelves)>1:
            continue
        outline = block["outlines"][vid]
        pitches = geometry._by_role(g,eid,"spacing")
        stop = geometry._by_role(g,eid,"stop_height")
        for box,i in sorted(observations):
            if not geometry._valid(box) or _span(box) > 1.02*_span(outline):
                continue
            if any(max(abs(x-y) for x,y in zip(box,b)) <= 2 for b in seen[vid]):
                continue
            seen[vid].append(box)
            length = _horiz(env,outline,box,vid)
            top = next((p["dimensions"]["length"] for p in rows if p["role"]=="carcass_top"),None)
            if top and top.get("mm") and length["mm"]>top["mm"]:
                length = _working(top["mm"],length["refs"]+top["refs"],"Capped by inside carcass width.")
            shelf = _sheet("cabinet_shelf",length,_shelf_depth(rows,env["depth"]),material=CARCASS,
                           observation=i,view_id=vid,projected_box=box)
            add(bid,eid,[shelf],"Interior span, provisional clear depth and stock.")
            # A stop belongs only to a tier in the dimensioned shelf zone.
            if stop and pitches and _in_zone(g,eid,vid,box):
                add(bid,eid,[_sheet("fixed_panel",length,stop,observation=i)],
                    "Retaining edge on the shelf in the specified zone.")
    for (eid,vid), hosts in rails.items():
        if "wardrobe_rail" in existing or sum(k[0]==eid for k in rails)>1:
            continue
        groups = []
        for host in hosts:
            for group in groups[:]:
                if group & host:
                    host |= group
                    groups.remove(group)
            groups.append(host)
        add(bid,eid,[dict(cb.part("wardrobe_rail",len(groups),material="Wardrobe rail"),
                          unit="piece",count_refs=sorted(set.union(*groups)))],
            "One rail per non-overlapping labelled bay. Vertical repetition unknown.")


    # Independent Front can see the inside even when no dashed-line grid
    # was available. Use the existing clear opening and fixture recipes.
    if block["family"] not in geometry.CASEWORK or len(block["roots"])!=1:return
    root, = block["roots"]
    visible = [c for c in g.get("front_components",()) if c["block"]==bid and c["owner"]==root]
    tops = [p for p in rows if p["role"]=="carcass_top"]
    if len(tops)!=1:return
    divided = any(p["role"] in ("carcass_divider","drawer_bay_divider") for p in rows)
    if divided and not block.get("section_widths"):return
    levels = [c for c in visible if c["role"]=="internal_shelf" and c["layer"]=="Interior"]
    if (not levels and not divided and not any(p["role"] in ("cabinet_shelf","fixed_open_shelf","interior_shelf") for p in rows)
            and (tier:=_tier_shelf(g,block))):
        eid,view,refs=tier
        shelf=_sheet("cabinet_shelf",tops[0]["dimensions"]["length"],_shelf_depth(rows,env["depth"]),
                     material=CARCASS,count_refs=refs,view_id=view)
        add(bid,eid,[shelf],"Fixed shelf at the measured division. Assumed clear span and shelf depth.")
    if any(p["role"] in ("cabinet_shelf","fixed_open_shelf","interior_shelf") for p in rows):
        return
    sections = block.get("section_widths",{})
    shelves = defaultdict(list)
    for c in levels:
        shelves[block.get("shelf_sections",{}).get(str(c["index"]))].append(c)
    # Treat a referenced quantity as coverage, never as additional tiers.
    declared = defaultdict(dict)
    for key, count, ref in _section_shelves(g,sections,shelves):
        declared[key][count] = ref
    for key, counts in declared.items():
        if len(counts)==1:
            shelves[key]=[]
    side = next((p["dimensions"]["thickness"] for p in rows if p["role"]=="carcass_side"),None)
    for key, group in shelves.items():
        # Different openings can have the same levels. Resolve a local span before
        # applying the one-opening recipe, even if another opening is incomplete.
        if len({c["view"] for c in group})>1:
            continue
        if sections:
            span = sections.get(key)
            if not span or not side or span["mm"] <= 2*side["mm"]:
                continue
            length = _working(span["mm"]-2*side["mm"],span["refs"]+side["refs"],
                              "Provisional clear span between the two sides of this section.")
        else:
            length = tops[0]["dimensions"]["length"]
        depth = (geometry._by_role(g,key,"depth") if key else None) or env["depth"]
        if not group:
            count,ref = next(iter(declared[key].items()))
            materials = {(g["elements"].get(c.get("element"),{}).get("proposal") or {}).get("material")
                         for c in levels}
            material = next(iter(materials)) if len(materials)==1 else None
            row = _sheet("cabinet_shelf",length,_shelf_depth(rows,depth),quantity=count,
                         count_refs=[ref],material=material or "unspecified shelf",
                         thickness=cb.dimension(None,"unresolved"))
            add(bid,key,[row],"Specified shelf count in this section. Verify common finish and clear span.")
            continue
        previous = None
        for c in sorted(group,key=lambda r:r["box"][1]):
            if previous is not None and c["box"][1]<previous:
                continue
            previous = c["box"][3]
            element = c.get("element") or key or root
            proposal = g["elements"][element].get("proposal") or {}
            material = proposal.get("material") if proposal.get("kind")=="shelf" else ""
            thickness = geometry._by_role(g,element,"thickness") if proposal.get("kind")=="shelf" else None
            if material and not thickness:
                thickness = cb.dimension(None,"unresolved")
            shelf=_sheet("cabinet_shelf",length,_shelf_depth(rows,depth),
                         material=material or CARCASS,thickness=thickness,
                         front_observation=c["index"],view_id=c["view"])
            add(bid,element,[shelf],"Visible shelf. Provisional clear span within its own opening.")


def _in_zone(g,eid,vid,box):
    f = g["frames"][vid]
    x,y = [(box[i]+box[i+2])*500/f[k] for i,k in enumerate(("width","height"))]
    return any(o["view"]==vid and o["box"][0]<=x<=o["box"][2] and o["box"][1]<=y<=o["box"][3]
               for o in g["elements"][eid].get("evidence",{}).get("outlines",[]))


def _surface(g, eid, width, depth, kitchen):
    # Count the measured area once. Physical seams and cutouts remain unresolved.
    thickness = geometry._by_role(g,eid,"thickness") or cb.stock(30)
    dims = dict(length=width,width=depth,thickness=thickness)
    area = width["mm"]*depth["mm"]/1_000_000
    refs = list(dict.fromkeys(width["refs"]+depth["refs"]))
    surface = dict(id="main",material_role="main_worktop",area_m2=area,
                   dimensions=dims,source_refs=refs)
    outline = dict(area_basis="gross_plan_outline",surfaces=[surface],source_refs=refs)
    row = dict(cb.part("shared_worktop",material="worktop stock, finish to verify",**dims),
               worktop_outline=outline,kitchen_worktop=kitchen,approved_for_cutting=False)
    if fascia := geometry._by_role(g,eid,"fascia_height"):
        row["fascia_height"] = fascia
    return row


def _instance_parts(g,eid,slots,blocks,add,shared):
    """Generate once per physical slot. Keep unresolved slots in Geometry for the audit."""
    from use_cases.estimation_display_parts import glass_box_parts, _source_lighting_length
    from .parts import _sheet, registered_stock
    stock = registered_stock(g)
    common = []
    owners = set()
    for slot in slots:
        ref,kind = slot["ref"],slot["kind"]
        bid = slot["owners"][0]
        if kind=="glass_box":
            rows = [p for p in blocks[bid]["parts"] if p["role"]=="pull_out_shelf"
                    and p.get("instance_ref")==ref and p["quantity"]==1]
            if len(rows)!=1:
                continue
            dims = rows[0]["dimensions"]
            thickness = geometry._by_role(g,eid,"thickness") or cb.stock(4)
            if not dims["length"].get("mm") or (dims["width"].get("mm") or 0)<=2*thickness["mm"]:
                continue
            walls = glass_box_parts(dims["length"],dims["width"],slot["height"],thickness,
                                    scope_id=bid,ref=ref,planes=("front","back","left","right"))
            add(bid,eid,walls,"Repeated shelf rims. Assume four tempered glass walls, verify height and stock.")
            continue
        if kind=="infill":
            row = _sheet("closure_exterior_skin",slot["width"],slot["height"],
                         thickness=stock.get("facade"),instance_ref=ref)
            add(bid,eid,[row],"Detached fascia aligned with the bay. Verify panel height and fixing.")
            continue
        owners.update(slot["owners"])
        mirror = _sheet("mirror_glass",slot["height"],slot["width"],thickness=cb.stock(4),
                        material=_finish(g,eid,"mirror"),instance_ref=ref)
        if kind=="mirror":
            common.append(mirror)
            if len(slot["owners"])>1:
                common.append(_sheet("mirror_mounting_panel",slot["height"],slot["width"],
                                     material="panel stock",thickness=stock.get("carcass"),instance_ref=ref))
            reason = "Mirror in registered opening. Assume backing only in a free gap between cases."
        elif kind=="mirror_light":
            source = dict(view_id=slot["overview"],annotation_id=slot["caption"])
            length = _source_lighting_length(dict(source_refs=[source]),[mirror],{})
            row = dict(cb.part("led_strip_run",material="LED strip",length=length),unit="run",instance_ref=ref)
            temp = g["elements"][eid]["role"].split(".")[-1]
            if temp.isdigit():
                row.update(colour_temperature_k=int(temp),colour_temperature_status="specified")
            common.append(row)
            reason = "Adjacent lighting callout. Assume mirror perimeter, verify path."
    if common:
        shared(eid,sorted(owners),common,reason)


def _features(g, blocks, add, shared, instances):
    from .parts import _sheet, _display_faces
    for eid,e in sorted(g["elements"].items()):
        if e["scope"] != "make":
            continue
        kind = _kind(e)
        owners = _owners(g,eid,blocks)
        if slots := instances.get(eid):
            _instance_parts(g,eid,slots,blocks,add,shared)
            covered = {k for s in slots for k in s["owners"]}
            owners = [k for k in owners if k not in covered]
            if kind!="glazing":
                continue
        if kind=="glazing":
            for bid in owners:
                _display(g,eid,bid,blocks[bid],add)
        if kind=="lighting":
            _lighting(g,eid,owners,blocks,add,shared)
        if len(owners)==1:
            bid, = owners
            if kind in ("glass","mirror"):
                _glazing(g,eid,bid,blocks[bid],add)
            if kind=="battens":
                _battens(g,eid,bid,blocks[bid],add)
        if kind=="closure":
            _closure(g,eid,owners,blocks,shared)
        if kind=="plinth":
            bases=e.get("evidence",{}).get("resolution",{}).get("bases")
            if bases:
                owners=[key for key,b in blocks.items() if set(b["roots"]) & set(bases.values())]
            measured = geometry._by_role(g,eid,"height")
            for bid in owners:
                b = blocks[bid]
                height = measured or b.get("plinth_rise")
                env = b["envelope"]
                if (not height or not env.get("width") or b["family"] not in
                        ("wardrobe","kitchen","sideboard","dresser","cabinet")):
                    continue
                if any(p["role"].startswith("plinth") for p in b["parts"]):
                    continue
                widths = [r["envelope"]["width"] for r in b.get("runs",())] or [env["width"]]
                add(bid,eid,[_sheet("plinth_visible_run",w,height) for w in widths],
                    "One visible plinth per occupied run. Appliance cutouts and returns require review.")
        if kind=="worktop":
            plan = g.get("assembly")
            if plan:
                owner = plan["owner"]
                if owner["item"]==g["source"]["item"] and owner["element"]==eid:
                    width = cb.dimension(plan["width_mm"],"derived_dimension",
                                         [k for side in plan["members"] for k in side["width_refs"]])
                    depth = cb.dimension(plan["depth_mm"],"derived_dimension",
                                         [side["depth_ref"] for side in plan["members"]])
                    row = _surface(g,eid,width,depth,blocks[owner["block"]]["family"]=="kitchen")
                    row["assembly_id"] = plan["id"]
                    add(owner["block"],eid,[row],"One gross worktop across the two depths. Check edge shape, cutouts and overhang.")
                continue
            zone = g["spatial"]["zones"].get(e["role"],{})
            if not owners or any(p["role"] in ("tabletop","shared_worktop")
                                 for b in owners for p in blocks[b]["parts"]):
                continue
            if zone.get("kind")=="surface_region":
                w,d = geometry._by_role(g,eid,"width"),geometry._by_role(g,eid,"depth")
                if w and d:
                    shared(eid,owners,[_surface(g,eid,w,d,all(blocks[k]["family"]=="kitchen" for k in owners))],
                           "Gross measured surface region, not a count of fabricated blanks.")
            elif len(owners)==1:
                bid, = owners
                b = blocks[bid]
                env = b["envelope"]
                if not env.get("width") or not env.get("depth"):
                    continue
                if b["family"]=="sideboard" and "top_offset" in g["dimensions"]:
                    # A recessed support can already be the carcass top.
                    continue
                if e.get("parent") not in b["roots"] and eid not in b["members"]:
                    continue
                w,d = (_working(env[k]["mm"],env[k]["refs"],"Owner footprint.") for k in ("width","depth"))
                row = _surface(g,eid,w,d,b["family"]=="kitchen")
                add(bid,eid,[row],"Gross footprint, confirm overhang, openings and fascia separately.")
        if kind=="pullout" and len(owners)==1:
            bid, = owners
            b = blocks[bid]
            env = b["envelope"]
            details = [d for d in g["details"] if d["owner"]==eid and d["role"]=="shelf"
                       and d.get("unit")=="package_pixels" and d.get("box")]
            if (len(details)==1 and all(k in env for k in ("depth","width","height"))
                    and not any(p["role"]=="pull_out_shelf" for p in b["parts"])):
                detail, = details
                vid = detail["view"]
                if vid not in b["outlines"]:
                    continue
                faces = [dict(view_id=vid,candidate_id=eid,role="pull_out_shelf")]
                add(bid,eid,_display_faces(env,faces,{},1),
                    "Pull-out shelf in a single clear opening with provisional runner clearance.")


def _closure(g, eid, owners, blocks, shared):
    from .parts import _sheet
    depth = geometry._by_role(g,eid,"depth")
    if not depth or len(owners)<2:
        return
    relations = g["spatial"].get("relations",[])
    edges = [r for r in relations if r["a"]==g["elements"][eid]["role"]
             and r["relation"]=="overlaps_projection"]
    if not edges or len({r["view"] for r in edges})!=1:
        return
    targets = {r["b"] for r in edges}
    if not all(any(g["elements"][i]["role"] in targets for i in blocks[k]["roots"]) for k in owners):
        return
    chain = [(r["a"],r["b"]) for r in relations if r.get("view")==edges[0]["view"]
             and r["relation"]=="left_of" and {r["a"],r["b"]} <= targets]
    # Only sum a single continuous path. Do not also add an overall dimension.
    order = [i for i in targets if all(i!=b for _,b in chain)]
    if len(order)!=1 or len(chain)!=len(targets)-1:
        return
    while len(order)<len(targets):
        nxt = [b for a,b in chain if a==order[-1] and b not in order]
        if len(nxt)!=1:
            return
        order.extend(nxt)
    widths = [geometry._size(g,k+".width") for k in order]
    if not all(widths):
        return
    length = cb.derived("construction_assumption",widths,lambda *xs:sum(xs),
                        reason="Continuous closure across the registered adjacent spans.")
    shared(eid,owners,[_sheet("closure_exterior_skin",length,depth)],
           "One gross closure run, seam positions and support unresolved.")


def scope_links(g, geometry_stage, obj):
    """Keep operations, non-stock boundaries and unresolved supplies visible.

    Host references never imply a priced operation or a second material row.
    """
    blocks = geometry_stage["blocks"]
    rows = [p for b in obj["blocks"]+obj["shared_parts"] for p in b["parts"]]
    attached = {p.get(k) for p in rows for k in ("element_id","feature_alias")}
    attached.update(root for b in obj["blocks"] if b["parts"] for root in b["roots"])
    attached.update(g["fields"][p["field_id"]]["evidence"]["owner"] for p in rows if p.get("field_id"))
    for owner in obj["blocks"]:
        if any(p["role"]=="wardrobe_rail" for p in owner["parts"]):
            native = blocks[owner["block_id"]].get("linked_geometry",{})
            attached.update(r["source"]["element"] for r in native.get("rails",[]))
    result = {}
    for eid,e in g["elements"].items():
        if e["scope"]!="make" or eid in attached:
            continue
        kind = _kind(e)
        owners = _owners(g,eid,blocks)
        local = [p for p in rows if p.get("block_id") in owners]
        seen = [g.get("observations",{}).get(i,{}) for i in e.get("observations",[])]
        views = {s["view"] for s in seen if s.get("view")}
        action, reason, hosts = "unresolved", "missing_dimensions_or_owner", []
        if kind=="closure" and e.get("cells") and all(c.get("not_extra_board") for c in e["cells"]):
            # Both edges reference the same pair of sides. Do not buy filler strips.
            roots = {c.get("owner_id") for c in e["cells"]}
            matched = [b for b in obj["blocks"] if set(b["roots"]) & roots]
            sides = [p for b in matched for p in b["parts"] if p["role"]=="carcass_side"]
            if len(sides)==len(matched)==len(roots) and all(
                    sum(root in b["roots"] for b in matched)==1 for root in roots):
                action,reason,hosts = "boundary","edge_fields_not_extra_stock",sides
        elif kind=="worktop" and len(owners)==1 and blocks[owners[0]]["family"]=="sideboard":
            offset = g["dimensions"].get("top_offset",{})
            tops = [p for p in local if p["role"]=="carcass_top"]
            if len(tops)==1 and offset.get("status")=="confirmed" and offset.get("mm",0)>0:
                action,reason,hosts = "operation","recess_support_finish_unresolved",tops
        elif kind=="curved_end" and len(owners)==1:
            sides = [p for p in local if p["role"]=="carcass_side"]
            for o in e.get("evidence",{}).get("outlines",[]):
                box = blocks[owners[0]]["outlines"].get(o["view"])
                if not box or not o.get("box") or len(sides)!=1:
                    continue
                scale = g["frames"][o["view"]]["width"]/1000
                left,right = [o["box"][j]*scale for j in (0,2)]
                if (left<=box[0]<=right) != (left<=box[2]<=right):
                    side = "left" if left<=box[0]<=right else "right"
                    action,reason,hosts = "operation","curve_"+side+"_radius_unresolved",sides
        elif kind=="screen_niche":
            cuts = [p for p in local if any(c.get("element")==eid for c in p.get("cutouts",()))]
            if len(cuts)==1:
                action,reason,hosts = "operation","opening_lining_unresolved",cuts
        elif kind in ("corner_trim","recessed_mirror"):
            # A plan and its corresponding elevation may describe the same mirror.
            # Explicitly retain a possible match until the return is dimensioned.
            candidates = []
            for p in local if owners else rows:
                if p["role"]!="mirror_glass" or not p.get("field_id"):
                    continue
                f = blocks[p["block_id"]]["fields"][p["field_id"]]
                plan = g["spatial"]["zones"].get("wall."+f["view"],{}).get("plan")
                if (kind=="corner_trim" and f["view"] in views) or (kind=="recessed_mirror" and plan in views):
                    candidates.append(p)
            if len(candidates)==1:
                action,reason,hosts = "review", "possible_shared_mirror_or_return", candidates
        elif kind=="upper":
            reason = "upper_carcass_extent"
        elif kind=="open_cells":
            reason = "opening_or_additional_shelves"
        elif kind=="ladder":
            reason = "equipment_and_track_quantity_and_quote"
        elif kind=="outlet":
            reason = "service_closure_or_cutout"
        result[eid] = dict(action=action,reason=reason,role=e["role"],views=sorted(views),
                           host_part_ids=sorted(p["part_id"] for p in hosts),
                           observation_refs=e.get("observations",[]),additional_cost=None)
    return result


def _specified_trays(g, blocks, add):
    from ..source_requirements import tray_specification
    from .parts import _display_faces
    spec = tray_specification(g)
    for bid,block in blocks.items():
        trays = [c for c in g.get("front_components",()) if c["block"]==bid and
                 c["role"]=="pull_out_shelf" and c.get("quantity") and c.get("element")]
        members = ()
        if spec and spec["owner"] in block["roots"]:
            members = spec.get("members",())
            if not spec["quantity"]:
                continue
            if members:
                if any(c["element"] not in members or c["quantity"]!=1 for c in trays):continue
                trays = [dict(spec,quantity=1,view=spec["views"][0],label="",count_refs=spec["refs"])]
            elif any(c["element"]!=spec["element"] or c["quantity"]!=spec["quantity"] for c in trays):
                continue
            elif not trays:
                trays = [dict(spec, view=spec["views"][0], label="", count_refs=spec["refs"])]
        if (not trays or len({(c["element"],c["quantity"]) for c in trays})!=1
                or block["family"] not in geometry.CASEWORK or len(block["roots"])!=1
                or not block["parts"] or not all(k in block["envelope"] for k in ("width","height","depth"))
                or any(p["role"] in ("pull_out_shelf","carcass_divider","drawer_bay_divider") for p in block["parts"])):
            continue
        source = trays[0]
        for eid in members or [source["element"]]:
            faces = [dict(view_id=source["view"],candidate_id=eid+"."+str(i),role="pull_out_shelf")
                     for i in range(source["quantity"])]
            parts=_display_faces(block["envelope"],faces,{},1)
            for row in parts:
                row["count_refs"] = source.get("count_refs") or [source["label"]]
            add(bid,eid,parts,"Printed tray count. Assumed clear opening and runner length.")


def _nested_rail(g, blocks):
    """Locate a signed rail in an interior without relying on a second reading."""
    from ..element_resolution import contained_feature
    from ..source_requirements import RAIL_CLAIM
    from .projection import pixels

    claims = [(k,e) for k,e in g.get("elements",{}).items()
              if RAIL_CLAIM.fullmatch((e.get("proposal") or {}).get("kind",""))]
    if len(claims)!=1:
        return
    key, child = claims[0]
    claim = child["proposal"]
    parent = claim.get("parent")
    if (claim.get("scope")!="make" or child.get("scope") not in ("review","make")
            or child.get("possible_same_as") or not parent or child.get("parent") not in (parent,None)):
        return
    locations = set()
    for ref in child.get("source_observations",()):
        obs = g["observations"][ref]
        view = obs["view"]
        if g.get("view_content",{}).get(view)!="Interior":
            continue
        frame = g.get("frames",{}).get(view)
        box = pixels(frame,obs.get("box"),obs.get("unit"))
        if not box:
            continue
        for bid,block in blocks.items():
            for eid in block["roots"]:
                root = g["elements"].get(eid,{})
                for src in root.get("source_observations",()):
                    region = g["observations"][src]
                    if region["view"]!=view:
                        continue
                    outer = pixels(frame,region.get("box"),region.get("unit"))
                    if outer and contained_feature(outer,box):
                        locations.add((bid,eid))
    if len(locations)==1:
        (bid,eid), = locations
        root = g["elements"][eid]
        if eid==parent and root.get("scope")=="make" and not root.get("possible_same_as"):
            return bid,key


def _specified_rail(g, blocks, add):
    """Use the existing rail policy only on an unambiguous item caption."""
    from use_cases.estimation_casework_notes import rail_count
    visible = [c for c in g.get("front_components",()) if c["role"]=="rail" and c.get("block") in blocks]
    owners = {c["block"] for c in visible}
    child = None
    if len(owners)==1:
        bid, = owners
        block=blocks[bid]
    elif len(blocks)==1:
        bid, block = next(iter(blocks.items()))
    else:
        if (any(c["role"]=="rail" for c in g.get("front_components",()))
                or any(p["role"]=="wardrobe_rail" for b in blocks.values() for p in b["parts"])
                or not any("hardware.wardrobe_rail" in r["terms"]
                           for r in g.get("source_requirements",{}).values())):
            return
        nested = _nested_rail(g,blocks)
        if not nested:
            return
        bid, child = nested
        block = blocks[bid]
    if (len(block["roots"])!=1 or block["family"] not in geometry.CASEWORK
            or not block["parts"] or any(p["role"]=="wardrobe_rail" for p in block["parts"])):
        return
    eid, = block["roots"]
    notes = []
    for row in g["source_requirements"].values():
        if "hardware.wardrobe_rail" not in row["terms"] or row["origin"]!="sheet":
            continue
        if row["polarity"]!="required" or set(row["reasons"])-({"unspecified_scope"} if visible or child else set()):
            return
        if (row["element_ids"] and row["element_ids"]!=[eid]) or not row["refs"]:
            return
        notes.append(dict(polarity="required", concepts=row["terms"], quote=row["quote"],
                          source_ref=row["refs"][0]))
    if len(notes)!=1:
        return
    hit = rail_count([], notes)
    if hit:
        quantity, refs, counted = hit
        claim = visible[0].get("element",eid) if len(visible)==1 else child or eid
        add(bid,claim,[dict(cb.part("wardrobe_rail",quantity,material="Wardrobe rail"),
            unit="piece",count_refs=refs,quantity_basis="source_count" if counted else "construction_assumption")],
            "Item caption specifies a rail. Verify its placement and quantity.")


def _labelled_glazing(g, blocks, add):
    """Only fill missing glass recipes with a printed, localized witness.
    A pane, a tray and a reflective lining are different cost carriers."""
    import re
    from .parts import _sheet
    from .projection import pixels
    from .motion import NEGATIVE
    from .enrichment import same
    labels = {k:(v,q,t) for k,v,q,t in g.get("evidence",{}).get("labels",[])}
    types = {"glass_shelf":(r"glass|стекл|זכוכית",r"shel(?:f|ves)|полк|מדף|מדפי","glass_panel"),
             "mirror":(r"mirror|зеркал|מראה",r"back|задн|גב","mirror_glass")}
    for bid,b in blocks.items():
        if b["family"]!="display_cabinet" or len(b["roots"])!=1:
            continue
        root, = b["roots"]
        env = b["envelope"]
        if not all(env.get(k,{}).get("mm") for k in ("width","depth","height")):
            continue
        for kind,(material,part,recipe) in types.items():
            if any(p["role"]==recipe or (kind=="glass_shelf" and p["role"]=="fixed_open_shelf")
                   for p in b["parts"]):
                continue
            rows = [r for r in g.get("front_components",[]) if r["role"]==kind and r["owner"]==root
                    and r["contour"] and r["label"] in labels]
            if len({r["view"] for r in rows})!=1:
                continue
            v = rows[0]["view"]
            outer = b["outlines"].get(v)
            if not outer or v not in g["frames"]:
                continue
            scale = env["width"]["mm"]/(outer[2]-outer[0])
            if abs((outer[3]-outer[1])*scale/env["height"]["mm"]-1)>.05:
                continue
            used = []
            for row in rows:
                ref = row["label"]
                view,region,text = labels[ref]
                if (view!=v or re.search(NEGATIVE,text,re.I) or not re.search(material,text,re.I)
                        or not re.search(part,text,re.I)):
                    continue
                z = pixels(g["frames"][v],region,"relative_1000")
                x,y,r,d = row["box"]
                if (not z or not x<=(z[0]+z[2])/2<=r or (r-x)<.3*(outer[2]-outer[0])
                        or any(same(row["box"],box) or k==ref for k,box in used)):
                    continue
                refs = [ref,v,*env["width"]["refs"]]
                width = _working((r-x)*scale,refs,"Panel width scaled within the measured case.")
                if kind=="glass_shelf":
                    if (d-y)>.12*(r-x) or not y-.1*(r-x)<=(z[1]+z[3])/2<=d+.1*(r-x):
                        continue
                    depth = _shelf_depth(b["parts"],env["depth"])
                    # A glass shelf alone is not a machining instruction. Keep
                    # the established supplier-quote route for marked processing.
                    special = re.search(r"hole|notch|cut.?out|bevel|drill|radius|curved|отверст|вырез|"
                                        r"фаск|сверл|радиус|חור|קידוח|מגרעת|פאזה",text,re.I)
                    blank = _sheet(recipe,width,depth,thickness=cb.stock(8),material="clear glass",
                                   special_processing=bool(special),count_refs=[ref])
                    reason = "Fixed glass shelf. Verify usable depth, edge finish and assumed 8 mm stock."
                else:
                    if not y<=(z[1]+z[3])/2<=d or len(rows)!=1:
                        continue
                    lower = [f["box"][1] for f in b["fields"].values() if f["view"]==v and f.get("box")
                             and f["role"]=="drawer" and f["box"][1]>=d and x<f["box"][0]+.5*(f["box"][2]-f["box"][0])<r]
                    end = min(lower,default=d)
                    height = _working((end-y)*scale,refs,"Assume continuous back lining across shelf tiers.")
                    blank = _sheet(recipe,height,width,thickness=cb.stock(4),material="mirror",count_refs=[ref])
                    reason = "Mirror back panel. Verify extent behind shelves and assumed 4 mm stock."
                used.append((ref,row["box"]))
                blank["front_label"]=ref
                add(bid,root,[blank],reason)


def _part_materials(g, block):
    """Apply a member specification only to its own physical part, never its fittings."""
    for p in block["parts"]:
        role = p["role"]
        if role in ("door_front","lift_up_front","drawer_front","unresolved_front"):
            eid = block["fields"].get(p.get("field_id"),{}).get("claim")
            kinds = ("door","drawer_front","drawer_module","fixed_panel","side_panel")
        elif role in ("cabinet_shelf","fixed_open_shelf","interior_shelf","fixed_panel"):
            eid = p.get("element_id")
            kinds = ("fixed_panel","side_panel") if role=="fixed_panel" else ("shelf",)
        else:
            continue
        claim = g["elements"].get(eid,{}).get("proposal") or {}
        if claim.get("kind") in kinds and claim.get("material"):
            p["material_hint"] = claim["material"]


def complete(g, geometry_stage, obj):
    """Extend existing owners. Shared regions have independent IDs, not extra cabinets."""
    original = {b["block_id"]: b for b in obj["blocks"]}
    blocks = {bid:dict(src,id=bid,parts=original[bid]["parts"],issues=original[bid]["issues"])
              for bid,src in geometry_stage["blocks"].items()}

    def add(bid,eid,rows,reason):
        target = original[bid]
        for row in _attach(rows,eid,reason):
            row.update(block_id=bid,owner_id=bid)
            target["parts"].append(row)
        if reason not in target["review"]:
            target["review"].append(reason)

    def shared(eid,owners,rows,reason):
        sid = "shared."+eid
        require(sid not in original, "shared owner collides with block")
        if any(b["id"]==sid for b in obj["shared_parts"]):
            return
        for row in _attach(rows,eid,reason):
            row.update(block_id=None,owner_id=sid)
        obj["shared_parts"].append(dict(id=sid,role=_kind(g["elements"][eid]),roots=[eid],
            quantity=1,attached_block_ids=owners,parts=rows,review=[reason],issues=[]))

    for bid,b in blocks.items():
        _faces(g,b,b["parts"])
        _interiors(g,bid,b,b["parts"],add)
        if (header:=b.get("header")) and not any(p.get("element_id")==header["element"] for p in b["parts"]):
            from .parts import _sheet
            add(bid,header["element"],[_sheet("fixed_panel",b["envelope"]["width"],header["height"])],
                "One gross continuous upper panel across the opening. Check width, joints and cutouts.")
        if b.get("end_panels") and b["parts"] and not any(p["role"]=="fixed_panel" for p in b["parts"]):
            from .parts import _sheet, registered_stock
            for panel in b["end_panels"]:
                row = _sheet("fixed_panel",panel["height"],panel["width"],
                             thickness=registered_stock(g).get("facade"),
                             view_id=panel["view"],panel_box=panel["box"],
                             instance_ref=panel["ref"],count_refs=[panel["ref"]])
                add(bid,panel["element"],[row],"Labelled end cladding. Fixed installation assumed.")
    _features(g,blocks,add,shared,geometry_stage.get("feature_instances",{}))
    _zone_features(g,blocks,shared)
    _labelled_glazing(g,blocks,add)
    _shelf_lighting(g,blocks,add)
    _specified_rail(g,blocks,add)
    _specified_trays(g,blocks,add)
    for block in blocks.values():
        _part_materials(g,block)
    for scope in [*original.values(),*obj["shared_parts"]]:
        issue_part_references(scope["parts"])
    for bid,b in original.items():
        for row in b["parts"]:
            if row.get("field_id") and row["role"]=="mirror_glass":
                fid = row["field_id"]
                require(b["field_links"][fid]["status"]=="pending", "mirror already covered")
                b["field_links"][fid] = dict(status="provisional",role=row["role"],part_id=row["part_id"])

def _marked_interior(g, eid, block):
    """A caption may span several adjacent doors but denotes one internal opening."""
    env = block["envelope"]
    role = g["elements"][eid]["role"]
    zones = g["spatial"]["zones"]
    spans = [zones[r["b"]] for r in g["spatial"].get("relations",[])
             if r["a"]==role and r["relation"]=="marked_on" and r["b"] in zones
             and zones[r["b"]].get("kind")=="front_region"]
    views = {s["view"] for s in spans}
    if len(views)!=1 or not all(env.get(k) for k in ("height","width","depth")):
        return
    vid, = views
    outline = block["outlines"].get(vid)
    bounds = sorted({tuple(s["bounds"]) for s in spans})
    if (not outline or bounds[0][0] < outline[0]-2 or bounds[-1][1] > outline[2]+2
            or any(abs(a[1]-b[0])>2 for a,b in zip(bounds,bounds[1:]))):
        return
    left, right = bounds[0][0],bounds[-1][1]
    drawers = [f["box"][1] for f in block["fields"].values() if f["view"]==vid
               and f.get("box") and f["layer"]=="Interior" and f["role"]=="drawer"
               and left <= (f["box"][0]+f["box"][2])/2 <= right]
    t = cb._CARCASS_STOCK_MM
    w = env["width"]["mm"]*(right-left)/_span(outline)-2*t
    h = env["height"]["mm"]*(min(drawers or [outline[3]])-outline[1])/_span(outline,1)-2*t
    d = env["depth"]["mm"]-cb.STANDARD_BACKING_THICKNESS_MM-t
    if min(w,h,d)>0:
        return [_working(mm,[eid,vid],"Inside marked span above the first drawer, less stock.")
                for mm in (w,h,d)]


def _glazing(g,eid,bid,b,add):
    from .parts import _sheet
    e = g["elements"][eid]
    kind = _kind(e)
    if any(p.get("element_id")==eid for p in b["parts"]):
        return
    # Each independently framed mirror region belongs to the host. A hole is
    # a processing instruction, never another panel or a second mirror.
    if kind=="mirror" and b["family"]=="wall_panels":
        for fid,f in b["fields"].items():
            dims = f["dimensions"]
            if f.get("owner")!=eid or not all(dims.get(k,{}).get("mm") for k in ("width","height")):
                continue
            row = _sheet("mirror_glass",dims["height"],dims["width"],thickness=cb.stock(4),
                         material=_finish(g,eid,"mirror",f),instance_ref=f["view"]+":"+fid,field_id=fid)
            for detail in g["details"]:
                if (detail.get("host")==eid and detail["role"]=="opening" and detail["view"]==f["view"]
                        and detail.get("unit")=="package_pixels" and detail.get("box") and f.get("box")):
                    x,y,r,s = f["box"]
                    l,t,u,v = detail["box"]
                    if x <= (l+u)/2 <= r and y <= (t+v)/2 <= s:
                        row.setdefault("cutouts",[]).append(dict(element=detail["owner"],box=detail["box"],
                            view=f["view"],unit="package_pixels",approved_for_cutting=False))
            b["issues"][:] = [i for i in b["issues"] if i!="separate_glass_or_mirror:"+fid]
            add(bid,eid,[row],"Projected mirror blank, thickness and cutouts to verify.")
        return
    inside = _marked_interior(g,eid,b)
    if not inside:
        return
    width,height,depth = inside
    if kind=="mirror":
        add(bid,eid,[_sheet("mirror_glass",height,width,thickness=cb.stock(4),material=_finish(g,eid,"mirror"))],
            "Interior mirror lining in the marked opening.")
    elif kind=="glass":
        n = g["working_values"].get(eid+".shelf_count")
        if type(n) is int and n>0:
            add(bid,eid,[_sheet("glass_panel",width,depth,thickness=cb.stock(8),quantity=n,
                material=_finish(g,eid,"glass"),special_processing=True,count_refs=[eid+".shelf_count"])],
                "Provisional glass shelf count, depth and thickness. Supplier confirmation required.")


def _finish(g,eid,material,field=None):
    e = g["elements"][eid]
    refs = set(e.get("evidence",{}).get("origin",{}).get("refs",[]))
    refs.update(c["ref"] for c in e.get("evidence",{}).get("captions",[]) if c.get("ref"))
    if field:
        vid = field["view"]
        frame = g["frames"][vid]
        x,y,r,s = field["box"]
        for ref,v,box,text in g["evidence"]["labels"]:
            if (v==vid and box and x<=sum(box[::2])*frame["width"]/2000<=r
                    and y<=sum(box[1::2])*frame["height"]/2000<=s):
                refs.add(ref)
    import re
    if any(r[0] in refs and re.search(r"ברונזה|bronze|бронз",r[3],re.I) for r in g["evidence"]["labels"]):
        return "bronze "+material
    return material


def _battens(g,eid,bid,b,add):
    from .parts import _sheet
    width = b["envelope"].get("width")
    gap = geometry._by_role(g,eid,"clear_gap")
    size = geometry._by_role(g,eid,"size")
    if not width or not size or not gap or not b["outlines"]:
        return
    heights = [width["mm"]*_span(o,1)/_span(o) for o in b["outlines"].values()]
    if max(heights)>min(heights)*1.08:
        return
    n = int((width["mm"]+gap["mm"])//(size["mm"]+gap["mm"]))
    if n:
        h = _working(median(heights),list(b["outlines"]),"Scaled height within registered rack.")
        add(bid,eid,[_sheet("vertical_rib",h,size,thickness=size,quantity=n,count_refs=gap["refs"])],
            "Maximum count at the stated clear spacing. Square section and end margins assumed.")


def _lighting(g,eid,owners,blocks,add,shared):
    from use_cases.estimation_display_parts import _source_lighting_length
    e = g["elements"][eid]
    captions = e.get("evidence",{}).get("captions",[])
    temp = e["role"].split(".")[-1]
    refs = [dict(view_id=c["view"],annotation_id=c["ref"]) for c in captions if c.get("ref")]
    if not owners:
        # One explicit luminaire allowance, never multiply repeated callouts.
        fixture = [r for r in g["source_requirements"].values() if r["selector"]=="lighting"
                   and "lighting.fixture" in r.get("terms",[]) and r["polarity"]=="required"]
        sightings = [r for r in g["spatial"].get("relations",[]) if r["a"]==e["role"]
                     and r["relation"]=="observed_in" and r.get("refs")]
        if (len(fixture)==1 and sightings and sum(_kind(x)=="lighting" and x["scope"]=="make"
                for x in g["elements"].values())==1):
            shared(eid,[],[dict(cb.part("light_fixture",material="Integrated light fixture"),
                unit="piece",count_refs=sightings[0]["refs"])],
                "Minimum one fixture, number of fittings and channel route unresolved.")
        return
    for bid in owners:
        if any(r["role"] in ("led_strip_run","light_fixture") for r in blocks[bid]["parts"]):
            return
    candidates = [bid for bid in owners if any(c["view_id"] in blocks[bid]["outlines"] for c in refs)]
    if candidates and all(blocks[k]["family"]=="display_cabinet" for k in candidates):
        # A label above a shelf bank supports one provisional header run,
        # not an additional run on each drawer or each shelf below it.
        labels = {c["annotation_id"] for c in refs}
        headers = []
        for k in candidates:
            b = blocks[k]
            for vid,outline in b["outlines"].items():
                f = g["frames"][vid]
                if any(v==vid and key in labels and box and
                       outline[0] <= sum(box[::2])*f["width"]/2000 <= outline[2]
                       and sum(box[1::2])*f["height"]/2000 < outline[1]
                       for key,v,box,_ in g["evidence"]["labels"]):
                    headers.append(b["envelope"]["width"])
                    break
        if headers:
            length = cb.derived("construction_assumption",headers,lambda *sizes:sum(sizes),
                                reason="One lighting run above each labelled bay.")
            length["segments"] = [dict(length_mm=d["mm"],quantity=1) for d in headers]
        else:
            length = _source_lighting_length(dict(source_refs=refs),
                      [r for k in candidates for r in blocks[k]["parts"]],{})
        if length and length.get("mm"):
            row = dict(cb.part("led_strip_run",material="LED strip",length=length),unit="run")
            if temp.isdigit():
                row.update(colour_temperature_k=int(temp),colour_temperature_status="specified")
            shared(eid,candidates,[row],length["reason"])
        return
    for bid in owners:
        b = blocks[bid]
        h = b["envelope"].get("height")
        if not h or not b["outlines"] or b["family"]=="display_cabinet":
            continue
        spans = [(o, b["outlines"][o["view"]]) for o in e.get("evidence",{}).get("outlines",[])
                 if o["view"] in b["outlines"] and o.get("box")]
        reason = "One provisional vertical lighting run in a marked section."
        if len(spans)==1:
            o, outline = spans[0]
            fraction = _span(o["box"],1)*g["frames"][o["view"]]["height"]/1000/_span(outline,1)
            if not 0 < fraction <= 1:
                continue
            length = _working(h["mm"]*fraction,[eid,o["view"]],reason)
        elif len(owners)==1 and any(r["selector"]=="lighting" and _full_height(r["quote"])
                                    for r in g["source_requirements"].values()):
            length = _working(h["mm"],[eid,*h["refs"]],reason)
        else:
            continue
        add(bid,eid,[dict(cb.part("led_strip_run",material="LED strip",length=length),unit="run")],reason)


def _full_height(text):
    import re
    return bool(re.search(r"full[- ]height|всю высоту|לכל הגובה",text,re.I))


def _shelf_lighting(g,blocks,add):
    from use_cases.estimation_requirements import _apply_shelf_lighting
    for key,req in g["source_requirements"].items():
        if (req["status"]!="bound" or req["polarity"]!="required" or req["selector"]!="shelf"
                or "operation.lighting_groove" not in req["terms"] or len(req["element_ids"])!=1):
            continue
        eid, = req["element_ids"]
        for bid,b in blocks.items():
            if eid not in b["roots"] or any(r["role"]=="led_strip_run" for r in b["parts"]):
                continue
            rows = [r for r in b["parts"] if r["role"]=="fixed_open_shelf"]
            if len(rows)==1:
                shelf = deepcopy(rows[0])
                shelf.setdefault("instance_ref","shelf:"+eid)
                scope = dict(parts=[shelf])
                _apply_shelf_lighting(scope,shelf,dict(id=key,source_ref=req["refs"][0]))
                add(bid,eid,scope["parts"][1:],"Integrated lighting groove along the shelf.")

def _display_region(g,eid,b):
    if b["family"]!="display_cabinet" or not b["envelope"].get("width"):
        return
    outlines = g["elements"][eid].get("evidence",{}).get("outlines",[])
    matches = [o for o in outlines if o["view"] in b["outlines"] and
               g["view_roles"][o["view"]]=="Front elevation" and o.get("box")]
    if len(matches)!=1:
        return
    o, = matches
    vid = o["view"]
    frame, body = g["frames"][vid], b["outlines"][vid]
    left,top,right,bottom = [n*frame[a]/1000 for n,a in zip(o["box"],("width","height")*2)]
    if (left <= body[0] < body[2] <= right and top < body[1]
            and abs(bottom-body[1]) <= .06*frame["height"]):
        return vid,body,bottom-top


def _display(g,eid,bid,b,add):
    """Fallback gross pane only when no repeated closed rim was registered."""
    from .parts import _sheet
    region = _display_region(g,eid,b)
    if not region:
        return
    vid,body,span = region
    width = b["envelope"]["width"]
    h = _working(span*width["mm"]/_span(body),[vid,eid],
                 "Approximate height of the glazed zone at the registered bay scale.")
    add(bid,eid,[_sheet("glass_panel",width,h,thickness=cb.stock(6),material="clear glass")],
        "One provisional front pane per aligned display bay. Other planes and seams unknown.")


def _zone_features(g,blocks,shared):
    """Join complementary registered projections only through a locked item zone."""
    from .parts import _sheet, _display_faces
    for zone in g.get("item_zones",()):
        if zone.get("basis")!="aligned_surface_and_drawer" or zone.get("creates_unit") is not False:
            continue
        elements = {eid:_kind(g["elements"][eid]) for eid in zone["elements"]
                    if g["elements"][eid]["scope"]=="make"}
        tops = [eid for eid,k in elements.items() if k=="worktop"]
        drawers = [eid for eid,k in elements.items() if k=="drawers"]
        if len(tops)!=1 or len(drawers)!=1:
            continue
        top,drawer = tops[0],drawers[0]
        if any(_owners(g,k,blocks) for k in (top,drawer)):
            continue
        linked = [d for d in g["details"] if d["owner"]==drawer and d["role"]=="drawer"
                  and d["view"] in zone["views"] and d["basis"]=="item_zone"]
        if len(linked)!=1:
            continue
        detail, = linked
        fronts = [a for a in detail.get("appearances",[]) if a["view"] in zone["views"]
                  and g["view_roles"].get(a["view"])=="Front elevation"
                  and a["basis"]=="same_page_levels" and a.get("unit")=="package_pixels"]
        if len(fronts)!=1 or g["view_roles"].get(detail["view"])!="Side view":
            continue
        face, = fronts
        anchors = [(b["envelope"]["width"],b["outlines"][face["view"]]) for b in blocks.values()
                   if face["view"] in b["outlines"] and b["envelope"].get("width")
                   and max(abs(x-y) for x,y in zip(face["box"][::2],b["outlines"][face["view"]][::2]))<=2]
        if len(anchors)!=1:
            continue
        anchor,_ = anchors[0]
        width = _working(anchor["mm"],face["refs"]+anchor["refs"],"Aligned drawer and cabinet front edges.")
        plane = "wall."+face["view"]
        depth = geometry._size(g,plane+".plan_depth")
        height = geometry._by_role(g,drawer,"front_interval")
        span = geometry._size(g,plane+".width")
        if not depth or not height or not span or span["mm"]<width["mm"]:
            continue
        if not any(p.get("element_id") in elements for b in blocks.values() for p in b["parts"]):
            shared(top,[],[_surface(g,top,width,depth,False)],"Common surface over the aligned drawer bay.")
            env = dict(width=width,height=height,depth=depth)
            ref = face["view"]+":"+drawer
            faces = [dict(role="drawer",view_id=face["view"],candidate_id=drawer)]
            rows = _display_faces(env,faces,{ref:(width,height)},1)
            shared(drawer,[],rows,"One drawer across matching views. Internal dividers not resolved.")
        # Equal flanking intervals closing the frontal chain can size shelf
        # returns seen edge-on. Multiple callouts at one level do not add shelves.
        bays = [d for k,d in g["dimensions"].items() if k.startswith(plane+".bay.") and
                d.get("role")=="width" and d["status"]=="confirmed" and d.get("mm")]
        returns = [d for d in bays if d["mm"]!=width["mm"]]
        if (len(bays)!=3 or len(returns)!=2 or returns[0]["mm"]!=returns[1]["mm"]
                or sum(d["mm"] for d in bays)!=span["mm"]):
            continue
        for eid,e in g["elements"].items():
            if _kind(e)!="shelves" or e["scope"]!="make" or _owners(g,eid,blocks):
                continue
            side = [d for d in g["details"] if d["owner"]==eid and d["view"]==detail["view"]
                    and d["role"]=="shelf" and d.get("basis")=="annotated_span"]
            if not side or not any(r["a"]==e["role"] and r["b"]==plane
                                   for r in g["spatial"].get("relations",[])):
                continue
            if any(max(abs(x-y) for x,y in zip(d["box"][::2],detail["box"][::2]))>2 for d in side):
                continue
            ts = [d for k,d in g["dimensions"].items() if k.startswith(e["role"]+".")
                  and d["role"]=="thickness" and d["status"]=="confirmed"]
            if len({d["mm"] for d in ts}) != 1:
                continue
            w = _working(returns[0]["mm"],[ref for d in returns for ref in d["refs"]],"Equal side intervals.")
            t = cb.dimension(ts[0]["mm"],"printed_dimension",[r for d in ts for r in d["refs"]])
            count = len({tuple(d["box"]) for d in side})
            shared(eid,[],[_sheet("cabinet_shelf",w,depth,quantity=count,thickness=t)],
                   "Distinct side levels. No multiplication by opposite side or by other views.")
