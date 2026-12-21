"""Reconcile the independent reading with measured fields and the routed manufacturing scope."""
from collections import Counter, defaultdict
import re

from ..lab import require
from ..concepts import FRONT, OPEN_SHELF
from ..source_requirements import hook_caption, terms, tray_specification, PIECES
from ..routing_evidence import kind
from .enrichment import area, intersection, same, DOORTEXT, DRAWER
from .layers import assembly
from .motion import DOOR_MOTIONS, NEGATIVE
from .projection import pixels

FIELD_ROLES = {"door","drawer","open_shelf","pull_out_shelf","fixed_panel","unresolved_front"}
FEATURES = {
    "glass_box":{"glazing"}, "glass_panel":{"glass","glazing"}, "glass_door":{"glass","glazing"},
    "glass_shelf":{"glass","glazing"}, "mirror":{"mirror","recessed_mirror"},
    "partition":{"divider","partition"}, "internal_shelf":{"shelf","shelves","shelving","open_cells"},
    "plinth":{"plinth"}, "rail":{"rail","hanging"}, "support_leg":{"support_leg","support","leg"},
    "slide":{"slide","drawer_slide"}, "hook":{"coat_hook","hanging"},
    "lighting":{"lighting"}, "opening":{"cutout","opening","equipment_bay"},
}
# Surface ownership does not authorize substituting timber for glass.
RECIPES = {
    "pull_out_shelf":("pull_out_shelf",), "glass_box":("glass_box_",), "glass_panel":("glass_panel","tempered_glass","glazing"),
    "glass_door":("glass_door","glazed_door"), "glass_shelf":("glass_shelf","glass_panel"),
    "mirror":("mirror_glass",), "internal_shelf":("cabinet_shelf","fixed_open_shelf","interior_shelf"),
    "partition":("carcass_divider","drawer_bay_divider"), "plinth":("plinth_visible_run",),
    "rail":("hanging_rail","clothes_rail","wardrobe_rail"), "hook":("coat_hook",), "slide":("drawer_slide","pull_out_shelf_slide"),
    "lighting":("lighting","led_","mirror_light"), "support_leg":("support_leg","leg"),
    "handle":("handle",), "hinge":("hinge",), "gas_spring":("gas_spring",),
    "mounting":("mounting","wall_mount"), "worktop":("worktop","countertop"),
    "standalone_shelf":("fixed_open_shelf",),
}


def _owners(data, frames, row):
    v, box = row["view"], row["box"]
    for eid,e in data["elements"].items():
        for ref in data["front_regions"].get(eid,[]):
            obs = data["observations"][ref]
            if obs["view"]!=v:
                continue
            region = pixels(frames[v],obs.get("box"),obs.get("unit"))
            if region and intersection(box,region) >= .55*min(area(box),area(region)):
                yield eid,e,region


def _hook_owner(data, row, labels):
    """Resolve a rail proposal only against its own labelled, counted hook row."""
    ref, view = row["label"], row["view"]
    if not ref or ref not in labels or labels[ref][0]!=view:
        return
    text = labels[ref][2]
    if (not hook_caption(text) or "hardware.wardrobe_rail" in terms(text)
            or re.search(r"\b(?:rails?|rods?|штанг\w*|מוט(?:ות)?)\b",text,re.I)):
        return
    owners = []
    for eid,e in data["elements"].items():
        if (kind(e)!="coat_hook" or e["scope"]!="make" or e["possible_same_as"]
                or e["existence"]!="confirmed" or e["purpose"]!="confirmed"):
            continue
        count = data["assumptions"].get(e["role"]+".count",{})
        details = count.get("details",{})
        if (count.get("basis")=="regular_row_at_hook_caption" and details.get("view")==view
                and count.get("working")==len(details.get("marks",()))>0
                and any(c["view"]==view and c["ref"]==ref and c["placement"]=="inside"
                        for c in e["evidence"]["captions"])):
            owners.append(eid)
    if len(owners)==1:
        return owners[0]


def _child_witness(data, frames, owner, row):
    """An independently located contour may confirm a child, never a whole product."""
    pattern={"door":FRONT, "pull_out_shelf":r"pull.?out|выдвиж|נשלף",
             "internal_shelf":r"shel(?:f|ves)|полк|מדף", "rail":r"rod|rail|штанг|מוט"}.get(row["role"])
    if not pattern or (row["role"]=="door" and not row["contour"]):return
    candidates=[]
    for eid,e in data["elements"].items():
        claim=e.get("proposal") or {}
        if (eid==owner or claim.get("parent")!=owner or claim.get("scope")!="make"
                or e["scope"] not in ("make","review") or e["possible_same_as"]
                or e.get("parent") not in (None,owner) or not re.search(pattern,claim["kind"],re.I)):
            continue
        for key in e["source_observations"]:
            region = data["observations"][key]
            if region["view"]!=row["view"]:continue
            if row["view"] not in frames:
                if row["label"]:candidates.append(eid)
                break
            z=pixels(frames[row["view"]],region["box"],region["unit"])
            if not z:continue
            # Interior annotations may cover the entire clear opening, while
            # the matching region marks only the shelf and its compartment.
            fraction=intersection(z,row["box"])/area(row["box"])
            x,y,b,d=row["box"]
            if fraction>=.65 or (row["role"]=="internal_shelf" and intersection(z,row["box"])>.5*min(area(z),area(row["box"]))
                    and z[0]<=(x+b)/2<=z[2] and z[1]<=(y+d)/2<=z[3]):
                candidates.append(eid)
                break
    if len(candidates)==1:
        row["element"]=candidates[0]
        return True


def _complete_tiers(data, frames, fields, rows, scans, add, skipped):
    """Prefer a complete measured projection of the same tiers over a partial one."""
    from .visual import closed_front_grid
    for owner,check in data.get("aspect_checks",{}).items():
        accepted=[r for r in rows if r.get("owner")==owner and r["status"]=="added"]
        if (not accepted or any(r["role"]!="door" or not r.get("element") for r in accepted)
                or any(len(f["sources"])!=1 or f["sources"][0][0]!="front_ai" for f in fields.values() if f["owner"]==owner)
                or sum(f["owner"]==owner for f in fields.values())!=len(accepted)):continue
        tiers=defaultdict(list)
        for r in accepted:tiers[r["element"]].append(r)
        counts={len(t) for t in tiers.values()}
        if len(counts)<2 or sum(max(counts)-len(t) for t in tiers.values())!=1:continue
        choices=[]
        for v,scan in scans.items():
            boxes=scan.get("closed_boxes",[])
            if (not boxes or v in skipped or v in {r["view"] for r in accepted}
                    or data["view_content"].get(v)!="Exterior"):continue
            if any(f["view"]==v for f in fields.values()):continue
            cells=defaultdict(list)
            for box in boxes:
                probe=dict(view=v,box=box,role="door",contour=True)
                if _child_witness(data,frames,owner,probe) and probe["element"] in tiers:
                    cells[probe["element"]].append(box)
            if set(cells)!=set(tiers) or any(len(t)!=max(counts) for t in cells.values()):continue
            grid=[box for tier in cells.values() for box in tier]
            columns=sorted(next(iter(cells.values())))
            edges=[columns[0][0],*((x[2]+y[0])/2 for x,y in zip(columns,columns[1:])),columns[-1][2]]
            # Only the last tier may end at different heights above an observed opening.
            bottom=max(b for _,_,_,b in grid)
            opening=any(r["role"]=="opening" and r.get("owner")==owner for r in rows)
            aligned=[[x,t,r,bottom if opening and bottom-b<.1*(bottom-t) else b] for x,t,r,b in grid]
            if closed_front_grid(edges,aligned,check["ratio"]):choices.append((v,cells))
        if len(choices)!=1:continue
        v,cells=choices[0]
        # Match columns in the original elevation first. Coordinates on
        # different sheets are not interchangeable, even after normalization.
        columns = sorted(max(tiers.values(),key=len),key=lambda r:r["box"][0])
        slots = {}
        for row in accepted:
            x,y,right,b=row["box"]
            matches=[i for i,c in enumerate(columns) if c["view"]==row["view"]
                     and min(right,c["box"][2])-max(x,c["box"][0])>.75*(right-x)]
            if len(matches)==1:slots[row["element"],matches[0]]=row
        if len(slots)!=len(accepted):continue
        for key in [k for k,f in fields.items() if f["owner"]==owner]:del fields[key]
        for eid,tier in tiers.items():
            for i,box in enumerate(sorted(cells[eid])):
                src=slots.get((eid,i))
                if src:
                    src["registered_view"]=v
                    source=["front_ai",src["index"]]
                    motion=src["motion"]
                else:
                    source=["closed_front_grid",eid,i]
                    motions={r["motion"] for r in tier}
                    motion="hinged" if motions=={"hinged"} else "unknown"
                add(owner,v,box,"package_pixels","door",source,"assumed",motion,claim=eid)


def integrate(data, frames, fields, add, pending, reading, scans):
    require(reading["package"]==data["source"]["package"],"foreign Front package")
    result = []
    skipped = {v for p in data["repeats"] for v in p["views"][1:]}
    paths = {root:family for family,path in data["routing"]["scenarios"].items() for root in path["roots"]}
    labels = {ref:(v,box,t) for ref,v,box,t in data["evidence"]["labels"]}
    trays = tray_specification(data)
    proven = {}
    for eid, element in data["elements"].items():
        reg = element.get("evidence", {}).get("resolution", {})
        if reg.get("kind") in ("worktop", "hanging_shelf"):
            for index in reg["front"]:
                proven[index] = (eid, reg["kind"])
        for index in reg.get("bases", []):
            proven[int(index)] = (eid, "plinth")
    for obs in reading["observations"]:
        row = dict(obs,status="pending")
        result.append(row)
        v,box,role = row["view"],row["box"],row["role"]
        if v in skipped or data["view_content"].get(v)=="Context":
            row.update(status="excluded",reason="repeat_or_context")
            continue
        if (trays and role == "pull_out_shelf" and row["motion"] == "pull_out"
                and v in trays["views"] and trays["owner"] in paths
                and paths[trays["owner"]] != "display_cabinet"):
            label = labels.get(row["label"])
            counts = re.findall(PIECES, label[2], re.I) if label and label[0] == v else []
            if not trays["quantity"] or any(int(n) != trays["quantity"] for n in counts):
                row.update(reason="conflicting_tray_count")
                continue
            if v not in frames or _child_witness(data, frames, trays["owner"], row):
                row.update(owner=trays["owner"], element=trays["element"], status="component",
                           quantity=trays["quantity"], count_refs=trays["refs"])
                continue
        if v not in frames:
            # A detail may show multiple positions of a single tray. Only an
            # explicit quantity in its local callout authorizes repetition.
            label = labels.get(row["label"])
            if role=="pull_out_shelf" and label and label[0]==v and row["motion"]=="pull_out":
                counts = re.findall(PIECES,label[2],re.I)
                matches=[k for k in paths if _child_witness(data,frames,k,row)]
                if len(counts)==len(matches)==1 and re.search(r"pull.out|выдвиж|נשלף",label[2],re.I):
                    row.update(owner=matches[0],status="component",quantity=int(counts[0]))
                    continue
            row["reason"]="non_elevation"
            continue
        if row["index"] in proven:
            eid, kind_name = proven[row["index"]]
            row.update(owner=eid, status="component", basis="registered_instance")
            if kind_name == "hanging_shelf":
                row.update(role="standalone_shelf", source_role=role)
            if kind_name == "worktop":
                row["shared_surface"] = True
            continue
        if role=="rail" and (hooks := _hook_owner(data,row,labels)):
            row.update(source_role=role,role="hook",owner=hooks,status="component",
                       basis="registered_hook_row")
            continue
        if role in FIELD_ROLES:
            matches = []
            for field in fields.values():
                if field["view"]==v:
                    z = pixels(frames[v],field["box"],field["unit"])
                    if z and same(z,box):
                        matches.append(field)
            if matches:
                if len(matches)!=1:
                    row["reason"]="ambiguous_field"
                    continue
                f, = matches
                row["owner"]=f["owner"]
                if (role!=f["role"] and "unresolved_front" not in (role,f["role"])) or (
                    f["motion"] in DOOR_MOTIONS and row["motion"] in DOOR_MOTIONS and f["motion"]!=row["motion"]):
                    row["reason"]="conflicting_interpretation"
                    continue
                if (row["layer"] in ("Interior","Exterior") and f["content"] in ("Interior","Exterior")
                        and row["layer"]!=f["content"]):
                    row["reason"]="conflicting_layer"
                    continue
                if role=="drawer" and (row["motion"] in DOOR_MOTIONS or f["motion"] in DOOR_MOTIONS):
                    row["reason"]="conflicting_motion"
                    continue
                if f["status"]!="conflict" and f["role"]=="unresolved_front" and role in ("door","drawer"):
                    # A caption outside a measured cell cannot authorize a drawer.
                    # Keep the field for the independent opening-mark classifier.
                    if role=="drawer" and any(k[0]=="registered_cell" for k in f["sources"]):
                        row["reason"]="drawer_without_local_caption"
                        continue
                    f.update(role=role,status="assumed")
                if f["motion"]=="unknown" and row["motion"] in DOOR_MOTIONS and f["role"]=="door":
                    f["motion"]=row["motion"]
                f["sources"].append(["front_ai",row["index"]])
                row["status"]="matched"
                continue
        hits = list(_owners(data,frames,row))
        owners = {eid for eid,e,z in hits if e["scope"]=="make" and e["existence"]=="confirmed"
                  and not e["possible_same_as"] and kind(e) in FEATURES.get(role,{role})}
        roots = {eid for eid,e,z in hits if eid in paths and intersection(box,z)>=.6*area(box)}
        measured = {eid for eid,item in scans.get(v,{}).get("envelopes",{}).items()
                    if eid in paths and intersection(box,item["box"])>=.95*area(box)}
        if measured:
            roots = measured
        if (role=="open_shelf" and len(roots)==1 and row["motion"]=="fixed" and not row["contour"]
                and data["islands"][v] in ("Side view", "Front elevation", "Rear view")
                and row["label"] in labels and labels[row["label"]][0] == v
                and re.search(OPEN_SHELF,labels[row["label"]][2],re.I)
                and box[3]-box[1]>.5*frames[v]["height"]):
            owner, = roots
            probe=dict(row,role="internal_shelf")
            if _child_witness(data,frames,owner,probe):
                row.update(owner=owner,status="component",element=probe["element"],basis="shelf_bank")
                continue
        if role in ("internal_shelf","rail"):
            # A second elevation may not be the registered exterior. Require
            # both a local parent region and a uniquely matching child then.
            eligible = roots.copy()
            if not eligible and row["layer"]=="Interior":
                for k in paths:
                    for ref in data["elements"][k].get("source_observations",()):
                        obs=data["observations"][ref]
                        if obs["view"]!=v:continue
                        region=pixels(frames[v],obs["box"],obs["unit"])
                        if region and intersection(box,region)>.5*area(box):
                            eligible.add(k)
            matched=[]
            for k in eligible:
                probe=dict(row)
                if _child_witness(data,frames,k,probe):
                    matched.append((k,probe["element"]))
            if len(matched)==1:
                row.update(status="component",owner=matched[0][0],element=matched[0][1])
                continue
        if role=="opening" and len(roots)==1:
            row.update(status="excluded",reason="boundary_only",owner=next(iter(roots)))
            continue
        if role not in FIELD_ROLES:
            if len(owners)==1:
                row.update(owner=next(iter(owners)),status="component")
            elif len(roots)==1:
                row.update(owner=next(iter(roots)),status="component")
            else:
                row["reason"]="ambiguous_component"
            continue
        if len(roots)!=1 or any(e["scope"] in ("excluded","host","context") and
                                intersection(box,z)>.75*area(box) for _,e,z in hits):
            row["reason"]="scope_or_owner"
            continue
        owner, = roots
        row["owner"]=owner
        if (data["islands"][v]!="Front elevation" or
                paths[owner] not in ("wardrobe","cabinet","dresser","kitchen","display_cabinet","sideboard","vanity","tv_unit")
                or role not in ("door","drawer","pull_out_shelf","open_shelf")
                or role in ("pull_out_shelf","open_shelf") and paths[owner]!="display_cabinet"
                or row["motion"] in ("fixed","pull_out") and role=="door"
                or role=="drawer" and row["motion"] in DOOR_MOTIONS):
            row["reason"]="adapter_or_motion"
            continue
        # A new leaf needs both a measured contour and a second witness.
        caption = labels.get(row["label"])
        direct = False
        if caption and caption[0]==v:
            z = pixels(frames[v],caption[1],"relative_1000")
            rx = {"door":DOORTEXT,"drawer":DRAWER,"open_shelf":r"shelf|полк|מדף",
                  "pull_out_shelf":r"pull.out|выдвиж|נשלף"}[role]
            direct = bool(z and intersection(z,box)>.5*area(z) and re.search(rx,caption[2],re.I)
                          and not re.search(NEGATIVE,caption[2],re.I))
        child = _child_witness(data,frames,owner,row)
        if not row["contour"] or not (direct or child or len(owners)==1 and assembly(data,next(iter(owners)))==owner):
            row["reason"]="unverified_contour_or_role"
            continue
        layer = data["view_content"][v]
        if (layer in ("Interior","Exterior") and row["layer"] not in (layer,"Unknown")
                or (layer=="Interior" or row["layer"]=="Interior") and role!="drawer"):
            row["reason"]="conflicting_layer"
            continue
        # No competing near-duplicate or second projection may create a unit.
        def competes(f):
            if assembly(data,f["owner"])!=owner:
                return False
            if f["view"]!=v:
                return f["role"]==role
            z = pixels(frames[v],f["box"],f["unit"])
            return z and intersection(z,box)>.3*min(area(z),area(box))
        if any(competes(f) for f in fields.values()):
            row["reason"]="competing_appearance"
            continue
        add(owner,v,box,"package_pixels",role,["front_ai",row["index"]],
            "internal" if row["layer"]=="Interior" else "assumed",row["motion"],claim=row.get("element"))
        row["status"]="added"
    _complete_tiers(data,frames,fields,result,scans,add,skipped)
    for row in result:
        if row["status"]=="pending":
            pending.append(dict(reason=row["reason"],source="front_ai",index=row["index"]))
    return dict(reading,observations=result)


def _component_roles(row):
    """The linker and the independent coverage check use the same role boundary."""
    roles = RECIPES.get(row["role"], ())
    if row["role"] == "worktop" and row.get("shared_surface") and row.get("basis") == "registered_instance":
        return roles + ("shared_worktop",)
    return roles


def component_gaps(item, by_id):
    """Recheck scoped observations even if downstream construction omitted the whole family."""
    used = Counter()
    front = item.get("labor95_front",{})
    if front.get("error"):
        yield dict(reason="front_unavailable")
    for rejected in front.get("rejected",()):
        yield dict(observation=rejected["index"], reason="rejected_front_source")
    for row in front.get("observations",()):
        role = row["role"]
        if (row["status"]=="pending" and role!="opening" and
                (role not in RECIPES or not row.get("owner")
                 or row.get("reason") not in ("no_matching_part","unbound_glass_box"))):
            yield dict(observation=row["index"],role=role,reason="unresolved_front_observation",
                       cause=row.get("reason"))
            continue
        if row.get("field") and role in FIELD_ROLES:
            continue  # Checked against its stable field ID, not a second time as a fitting.
        if role not in RECIPES or not row.get("owner") or row["status"]=="excluded":
            continue
        if row["status"]=="pending" and row.get("reason") not in ("no_matching_part","unbound_glass_box"):
            continue
        claim = dict(observation=row["index"],role=role,owner=row["owner"])
        ids = row.get("part_ids",[])
        if not ids:
            yield dict(claim,reason="missing_front_component")
            continue
        linked = item.get("element_links",{}).get(row["owner"],{}).get("part_ids",[])
        for pid in ids:
            part = by_id.get(pid)
            used[pid]+=1
            if (not part or pid not in linked or not part["role"].startswith(_component_roles(row))
                    or row.get("block") and part.get("block_id")!=row["block"]
                    or part.get("front_label") and part["front_label"]!=row.get("label")
                    or part.get("front_observation",row["index"])!=row["index"]
                    or used[pid]>(part.get("quantity") or 0)):
                yield dict(claim,part_id=pid,reason="invalid_front_component")


def audit(front, item, components=()):
    """Trace every observation to a field or a source-owned component. Never charge a second appearance."""
    info = front["independent"]
    links = {src[1]:fid for fid,f in front["fields"].items() for src in f["sources"] if src[0]=="front_ai"}
    rows = []
    used = Counter()
    by_id = {p["part_id"]:p for p in item["parts"]}
    assignments = {c["index"]:c.get("block") for c in components}
    used_boxes = set()
    for obs in info["observations"]:
        row = dict(obs)
        rows.append(row)
        # A visible tier behind the doors may already exist as a cabinet
        # shelf. Reuse the exact printed label in its own block, never add one.
        if (row["status"]=="pending" and row["role"]=="open_shelf" and row.get("owner")
                and row.get("label") and row.get("reason")=="adapter_or_motion"):
            ids = item["element_links"][row["owner"]]["part_ids"]
            matched = [k for k in ids if k in by_id and by_id[k]["role"]=="cabinet_shelf"
                       and row["label"] in by_id[k].get("count_refs",()) and not used[k]]
            if len(matched)==1:
                row.update(status="component",source_role=row["role"],role="internal_shelf",part_ids=matched)
                row.pop("reason",None)
                used.update(matched)
                continue
        if row.get("basis")=="shelf_bank":
            ids = item["element_links"].get(row["element"],{}).get("part_ids",())
            hits=[k for k in ids if by_id.get(k,{}).get("role")=="cabinet_shelf"
                  and by_id[k].get("front_observation")==row["index"]]
            if hits:
                row.update(part_ids=hits,role="internal_shelf",source_role=row["role"])
                used.update(hits)
                continue
        if row["status"] in ("excluded","pending"):
            continue
        if row["index"] in links:
            fid = links[row["index"]]
            row["field"]=fid
            link = item["field_links"].get(fid,{})
            if link.get("part_id") in by_id:
                row["part_ids"]=[link["part_id"]]
                row["part_status"]=link["status"]
                continue
        elif row["status"]=="component":
            ids = set(item["element_links"].get(row["owner"],{}).get("part_ids",[]))
            if row["index"] in assignments and not row.get("shared_surface"):
                row["block"] = assignments[row["index"]]
                ids = {pid for pid in ids if row["block"] and by_id.get(pid,{}).get("block_id")==row["block"]}
            if row["role"]=="glass_box":
                # A tray has several walls, each with its own quantity. Match the
                # physical slot once, never exchange wall count for tray count.
                slots = {}
                for pid in sorted(ids):
                    p = by_id.get(pid,{})
                    if not p.get("role","").startswith("glass_box_") or not p.get("instance_ref"):
                        continue
                    v,_,fid = p["instance_ref"].partition(":")
                    z = front["placements"].get(fid)
                    if v!=row["view"] or not z or p["instance_ref"] in used_boxes:
                        continue
                    x,y,r,b = row["box"]
                    if min(r,z[2])-max(x,z[0])>=.55*(r-x) and y<=z[3] and b>=z[1]-.1*(r-x):
                        slots.setdefault(p["instance_ref"],[]).append(pid)
                if len(slots)==1:
                    ref, = slots
                    used_boxes.add(ref)
                    row["part_ids"]=slots[ref]
                    continue
                row.update(status="pending",reason="unbound_glass_box")
                continue
            roles = _component_roles(row)
            if row["role"]=="pull_out_shelf":
                trays = [p["part_id"] for p in item["parts"] if p["part_id"] in ids and
                         p["role"]=="pull_out_shelf" and p.get("element_id")==row.get("element")]
                if len(trays)==row.get("quantity"):
                    if not any(used[k] for k in trays):
                        row["part_ids"]=trays
                        used.update(trays)
                    else:
                        row.update(status="excluded",reason="repeated_detail")
                    continue
            for p in item["parts"]:
                pid = p["part_id"]
                if (pid in ids and (not p.get("front_label") or p["front_label"]==row["label"])
                        and p.get("front_observation",row["index"])==row["index"]
                        and p["role"].startswith(roles)
                        and used[pid]<(p.get("quantity") or 0)):
                    row["part_ids"]=[pid]
                    used[pid]+=1
                    break
            if row.get("part_ids"):
                continue
        row.update(status="pending",reason="no_matching_part")
    return dict(info,observations=rows,pending=bool(info.get("error") or info["rejected"]
                                                   or any(r["status"]=="pending" for r in rows)))
