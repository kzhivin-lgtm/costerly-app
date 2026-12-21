"""Check the pre-Parts construction decisions against the final, priced inventory."""
from collections import Counter
from use_cases.estimation_casework_notes import niche_shelf_count
from use_cases.estimation_structural_bom import _hinges_per_facade
from . import geometry, parts


def _drawer_supports(block):
    """Count boundaries adjacent to exterior drawers, not the number of fronts."""
    if block.get("runs"):
        return sum(_drawer_supports(dict(family=block["family"],fields={
            k:v for k,v in block["fields"].items() if v.get("run")==i})) for i in range(len(block["runs"])))
    fields = [f for f in block["fields"].values() if f.get("box") and not f.get("pending")
              and f.get("layer")!="Interior"]
    if block["family"]=="display_cabinet":
        rows = Counter(round(f["box"][1]) for f in fields if f["role"]=="drawer")
        return max(rows.values(),default=1)-1
    if len({f["view"] for f in fields})!=1:
        return 0
    columns = {}
    for f in fields:
        key = tuple(round(x) for x in f["box"][::2])
        columns[key] = columns.get(key,False) or f["role"]=="drawer"
    ordered = [columns[k] for k in sorted(columns)]
    return sum(a or b for a,b in zip(ordered,ordered[1:]))


def _linked_doors(native):
    from use_cases.estimation_casework_notes import door_tiers, wardrobe_tier_labels
    from use_cases.estimation_cb_geometry_parts import interval
    block = native["block"]
    appearance, = block["appearances"]
    vid, body = appearance["view_id"], appearance["bbox"]
    ids = {f["candidate_id"] for f in native["faces"] if f["view_id"]==vid and f["role"]=="hinged_door"}
    bands = {c["id"]:interval(c["bbox"],"y") for c in native["views"][vid]["candidates"] if c["id"] in ids}
    height, width = (native["measures"][k]["value_mm"] for k in ("height","width"))
    tiers = door_tiers(block.get("wardrobe_height_notes",()),height,set(bands.values()),width,body[2]-body[0],
                       labels=list(wardrobe_tier_labels(block,native["views"],body)))
    plinth = block.get("floor_casework") and not block.get("wall_mount") and height and height>250 and (
        not tiers or height-sum(t["mm"] for t in tiers.values())>=20)
    return {fid:tiers.get(band,{}).get("mm") for fid,band in bands.items()},plinth


def expected(g, resolved):
    from ..source_requirements import tray_specification
    trays = tray_specification(g)
    rules = []
    handles = [r for r in parts.front_requirements(g) if "handle" in r["roles"]]
    for bid, b in resolved["blocks"].items():
        def expect(role, qty, ref=None):
            if isinstance(qty,int) and not isinstance(qty,bool) and qty>0:
                rules.append(dict(block=bid,role=role,quantity=qty,ref=ref))
        if len(b["roots"])!=1:
            continue
        root, = b["roots"]
        for panel in b.get("end_panels",()):
            expect("fixed_panel",1,panel["ref"])
        role = g["elements"][root].get("role") or ""
        key = role+".depth"
        detail = g["assumptions"].get(key,{}).get("details") or {}
        family = b["family"]
        doors = {}
        if detail.get("recipe")=="shelved_niche":
            height = b["envelope"].get("height",{}).get("mm")
            if height:
                expect("cabinet_shelf",niche_shelf_count(height,detail.get("shelves")))
                expect("hinge",_hinges_per_facade(height))
            expect("fixed_panel",2)
            expect("door_front",1)
        elif family in geometry.CASEWORK or (family in ("shelving","hanging_shelf") and b["fields"]):
            if trays and trays["owner"] == root and trays["quantity"]:
                expect("pull_out_shelf", trays["quantity"])
                expect("pull_out_shelf_slide", 2 * trays["quantity"])
            bodies = len(b.get("runs",())) or 1
            expect("carcass_side",2*bodies)
            expect("carcass_top",bodies)
            if g["working_values"].get(role+".bottom")!="omit":
                expect("carcass_bottom",bodies)
            if root not in g["service_access"]:
                expect("carcass_back",bodies)
            native = b.get("linked_geometry",{})
            interior = native.get("block",{}).get("interior_layout",{})
            layout = g["assumptions"].get(role+".shelf_bays",{}).get("details",{}).get("bays",[])
            if native:
                doors, plinth = _linked_doors(native)
                if plinth:
                    expect("plinth_visible_run",1)
            elif b.get("run_plinth"):
                expect("plinth_visible_run",bodies)
            elif "length" in b.get("base", {}):
                expect("plinth_visible_run",1)
            elif any(e.get("role")=="plinth" and e.get("parent")==root for e in g["elements"].values()):
                expect("plinth_visible_run",1)
            if interior or layout:
                expect("carcass_divider",interior.get("bays",len(layout))-1)
            else:
                expect("drawer_bay_divider",b.get("section_divisions",_drawer_supports(b)))
            hooks = sum(g["working_values"].get(e["role"]+".count",0) for e in g["elements"].values()
                        if e.get("parent")==root and (e.get("role") or "").startswith("coat_hook."))
            expect("coat_hook",hooks)
            count = g["working_values"].get(role+".shelves") or len(interior.get("shelves",[]))
            labelled = sum(len(bay.get("levels",{}).get(eid,[eid]))
                           for bay in layout for eid in bay["elements"])
            expect("cabinet_shelf",count or labelled or sum(len(bay["levels"]) for bay in b.get("shelf_bays",())))
        elif family in ("shelving","hanging_shelf"):
            expect("fixed_open_shelf",g["spatial"]["zones"].get(role,{}).get("visible_horizontal_rows") or 1)
        for fid,f in b["fields"].items():
            if f.get("pending") or f["role"] not in ("door","drawer"):
                continue
            ref = f["view"]+":"+fid
            if any("fields" not in req or fid in req["fields"] for req in handles):
                expect("handle",1,ref)
            if f["role"]=="door" and (f.get("motion")=="hinged" or fid in doors):
                height = doors.get(fid) or f.get("dimensions",{}).get("height",{}).get("mm")
                if height:
                    expect("hinge",_hinges_per_facade(height),ref)
                elif fid in doors:
                    rules.append(dict(block=bid,role="hinge",quantity=1,ref=ref,minimum=True))
    return rules


def gaps(item):
    counts = Counter()
    for p in item["parts"]:
        key = p.get("block_id"),p["role"]
        counts[key,None] += p.get("quantity") or 0
        if p.get("instance_ref"):
            counts[key,p["instance_ref"]] += p.get("quantity") or 0
    for rule in item.get("expected_components",()):
        key = rule["block"],rule["role"]
        actual = counts[key,rule["ref"]]
        if actual<rule["quantity"] or (not rule.get("minimum") and actual>rule["quantity"]):
            yield dict(rule,actual=actual,reason="construction_quantity")
