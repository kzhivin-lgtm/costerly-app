"""Check the pre-Parts construction decisions against the final, priced inventory."""
from collections import Counter
from use_cases.estimation_structural_bom import _hinges_per_facade
from . import geometry, parts


def expected(g, resolved):
    rules = []
    handles = any("handle" in r["roles"] for r in parts.front_requirements(g))
    for bid, b in resolved["blocks"].items():
        def expect(role, qty, ref=None):
            if isinstance(qty,int) and not isinstance(qty,bool) and qty>0:
                rules.append(dict(block=bid,role=role,quantity=qty,ref=ref))
        if len(b["roots"])!=1:
            continue
        root, = b["roots"]
        role = g["elements"][root].get("role") or ""
        key = role+".depth"
        detail = g["assumptions"].get(key,{}).get("details") or {}
        family = b["family"]
        if detail.get("recipe")=="shelved_niche":
            expect("cabinet_shelf",detail.get("shelves"))
            expect("door_front",1)
            h = b["envelope"].get("height",{}).get("mm")
            if h:
                expect("hinge",_hinges_per_facade(h))
        elif family in geometry.CASEWORK or (family in ("shelving","hanging_shelf") and b["fields"]):
            expect("carcass_side",2)
            expect("carcass_top",1)
            if g["working_values"].get(role+".bottom")!="omit":
                expect("carcass_bottom",1)
            if root not in g["service_access"]:
                expect("carcass_back",1)
            interior = b.get("linked_geometry",{}).get("block",{}).get("interior_layout",{})
            count = g["working_values"].get(role+".shelves") or len(interior.get("shelves",[]))
            expect("cabinet_shelf",count or sum(len(bay["levels"]) for bay in b.get("shelf_bays",())))
        elif family in ("shelving","hanging_shelf"):
            expect("fixed_open_shelf",g["spatial"]["zones"].get(role,{}).get("visible_horizontal_rows") or 1)
        for fid,f in b["fields"].items():
            if f.get("pending") or f["role"] not in ("door","drawer"):
                continue
            ref = f["view"]+":"+fid
            if handles:
                expect("handle",1,ref)
            if f["role"]=="door" and f.get("motion")=="hinged":
                height = f.get("dimensions",{}).get("height",{}).get("mm")
                if height:
                    expect("hinge",_hinges_per_facade(height),ref)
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
        if actual!=rule["quantity"]:
            yield dict(rule,actual=actual,reason="construction_quantity")
