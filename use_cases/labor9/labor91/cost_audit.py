"""Reconcile physical purchases once and trace each item to its own share of the cost."""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP

from use_cases.material_constraints import fixed_thickness, match


def _cents(value):
    return int((Decimal(str(value))*100).to_integral_value(rounding=ROUND_HALF_UP))


def _block_mount(src, material, blocks):
    bid = src.get("block_id")
    mount = blocks.get(bid, {}).get("wall_mount") or {}
    return (material.get("material_role") == "wall_mounting_kit"
            and src.get("role") == "block_mounting_kit"
            and bid and src["part_id"] == f"{bid}:wall_mount"
            and src.get("scope_id") == src.get("owner_id") == bid
            and mount.get("view_id") and mount.get("evidence") and src.get("wall_mount") == mount)


def _shown_quantities(purchase, rows, key, check):
    # Some sheets are spread over several rows (scope or finish).
    for field, expected, code in (("purchase_quantity_value", "quantity", "purchase_quantity"),
                                  ("required_material_value", "area_m2", "sheet_area")):
        values = [rows[i].get(field) for i in purchase["rows"]]
        if expected == "area_m2" and not purchase["area_m2"]:
            continue
        if values and (any(v is not None for v in values) or purchase["has_units"]):
            check("missing_"+code, key, values.count(None), 0)
            check(code, key, round(sum(v or 0 for v in values),6), round(purchase[expected],6))


def _allocation_groups(purchases):
    """Reconcile shared demands once, including splits across stock formats."""
    by_demand = defaultdict(set)
    for key, purchase in purchases.items():
        for rid in purchase["requirements"]:
            by_demand[rid].add(key)
    visited = set()
    for key in purchases:
        if key in visited:
            continue
        pending, requirements, total = [key], set(), 0
        while pending:
            current = pending.pop()
            if current in visited:
                continue
            visited.add(current)
            total += purchases[current]["planned"]
            for rid in purchases[current]["requirements"]:
                if rid not in requirements:
                    requirements.add(rid)
                    pending.extend(by_demand[rid] - visited)
        yield key, requirements, total


def physical_checks(report, lines, check):
    """Purchases and cutting belong to the entire document, including shared sheets."""
    bought, required = Counter(), Counter()
    for group in report.get("sheet_layout",{}).get("groups",[]):
        layout = group["layout"]
        required[group["selection_key"],group["candidate_id"]] += layout["stock_count"]
    for line in lines:
        key = line["selection_key"]
        if line.get("price_per_purchase_unit") is not None and line.get("total_cost") is not None:
            extended = Decimal(str(line["purchase_quantity"])) * Decimal(str(line["price_per_purchase_unit"]))
            if abs(_cents(extended) - _cents(line["total_cost"])) > 1:
                check("price_extension",key,_cents(line["total_cost"]),_cents(extended))
        if line.get("purchase_kind") == "piece":
            capacity = line["purchase_quantity"] * (line.get("package_quantity") or 1)
            needed = sum(a.get("quantity") or 0 for a in line["allocations"])
            if capacity < needed:
                check("piece_shortage",key,capacity,needed)
        if line.get("purchase_kind")=="sheet":
            bought[key,line["candidate_id"]] += line["purchase_quantity"]
    for key,candidate in bought.keys() - required.keys():
        check("sheet_without_layout",key,candidate,"layout")
    formats = []
    for (key,candidate), count in required.items():
        quantity = bought[key,candidate]
        formats.append(dict(selection=key,candidate=candidate,layout=count,purchased=quantity))
        if quantity<count:
            check("sheet_shortage",key,quantity,count)
    return formats


def reconcile(report, facts, plan, summary, coverage, *, shared=False):
    oid = facts["object_id"]
    inventory = {p["part_id"]: p for p in report["objects"][oid]["parts"]}
    issues = []
    def check(code, key, actual, expected):
        if actual != expected:
            issues.append(dict(code=code, key=key, actual=actual, expected=expected))

    # Many-to-many. A purchase may serve several demands, and one strip
    # may require tape, a driver and a profile. Never sum per-piece copies.
    sources = defaultdict(set)
    for pid, trace in coverage["parts"].items():
        for demand in trace["demands"]:
            sources[demand["requirement"]].add(pid)
    obj = report["objects"][oid]
    blocks = {(b.get("id") or b.get("block_id")): b for b in obj.get("blocks", ())}
    check("duplicate_part_id", oid, len(inventory), len(obj["parts"]))
    mounts = {}
    coating = {row["part_id"]:row["finish"] for row in (summary.get("part_coating") or {}).get("parts", ())}
    demands = {}
    materials = {}
    stock_parts = defaultdict(dict)
    changes, broader, assumed = [], [], set()
    for m in facts["materials"]:
        rid = m["requirement_id"]
        check("duplicate_requirement",rid,rid in demands,False)
        if m["family"] == "edge_banding":
            width = m["specification"].get("width_mm")
            sources[rid].update(r["part_id"] for r in facts["edge_runs"] if r["tape_width_mm"]==width)
        materials[rid] = m
        for src in m["part_sources"]:
            pid = src["part_id"]
            if src.get("surface"):
                pid = pid.removesuffix(":"+src["surface"]["id"])
            if pid in inventory and src.get("source_quantity") is not None:
                check("source_quantity",pid,src["source_quantity"],inventory[pid]["quantity"])
            if _block_mount(src, m, blocks):
                bid = src["block_id"]
                check("duplicate_block_mount", bid, bid in mounts, False)
                check("mount_quantity", bid, src["quantity"], blocks[bid].get("quantity",1)*facts["quantity"])
                mounts[bid] = rid
                sources[rid].add(pid)
                continue
            check("unknown_source",pid,pid in inventory,True)
            if pid in inventory:
                if (m.get("constraints") or {}).get("finish"):
                    check("finish", pid, coating.get(pid), m["constraints"]["finish"])
                if not m.get("unit") or src.get("surface",{}).get("material_role") == "main_worktop":
                    stock_parts[rid][pid] = src
        check("unowned_requirement",rid,bool(sources[rid]),True)
        demands[rid] = sorted(sources[rid])
    for pid in inventory:
        trace = coverage["parts"].get(pid, {})
        check("part_without_demand",pid,bool(trace.get("demands")),True)
        if trace.get("status") == "material_conflict":
            check("material_conflict",pid,sorted({d.get("family") or "" for d in trace["demands"]}),
                  inventory[pid].get("expected_material_family"))

    purchases = {}
    oversized = []
    sheet_counts = Counter()
    sheet_sources = set()
    formats = [] if shared else physical_checks(report, plan["lines"], check)
    splits = {}
    for group in report.get("sheet_layout",{}).get("groups",[]):
        for split in group["layout"]["splits"]:
            if split["part_id"].startswith(oid+":"):
                splits[split["part_id"].removeprefix(oid+":")] = split["pieces_per_part"]
    seen_matches = set()
    received = Counter()
    for line in plan["lines"]:
        key = line["selection_key"]
        p = purchases.setdefault(key,dict(planned=0,shown=0,rows=[],requirements=set(),
            quantity=0,area_m2=0,has_units="package_quantity" in line))
        p["quantity"] += line.get("purchase_quantity") or 0
        spec = line.get("label_specifications") or {}
        selected_mm = spec.get("thickness_mm") or spec.get("thickness")
        check("purchase_unpriced",key,line.get("total_cost") is None,False)
        p["planned"] += _cents(line.get("total_cost") or 0)
        stock = line.get("purchasable_dimensions",{})
        for a in line["allocations"]:
            check("foreign_allocation",key,a["object_id"],oid)
            rid = a["material_requirement_id"]
            check("unknown_requirement",rid,rid in demands,True)
            p["requirements"].add(rid)
            m = materials.get(rid, {})
            if line.get("authority") == "assumption":
                assumed.add(rid)
            elif (rid,key,line.get("candidate_id")) not in seen_matches:
                seen_matches.add((rid,key,line.get("candidate_id")))
                wanted = {k:v for k,v in m.get("constraints",{}).items() if k != "finish"}
                if wanted:
                    missing = match(wanted, line.get("display_name",""), spec)
                    if missing is None:
                        check("stock_mismatch", rid, line.get("display_name"), wanted)
                    elif missing:
                        broader.append(dict(requirement=rid, selected=line["display_name"],
                                            missing={k:wanted[k] for k in missing}))
            if line.get("purchase_kind") in {"piece","direct"}:
                received[rid] += a.get("quantity") or 0
            if line.get("purchase_kind") == "sheet":
                check("sheet_part_missing",rid,bool(a.get("part_id")),True)
            if line.get("purchase_kind") in {"sheet","area_direct"}:
                # area_mm2 is already the total for this allocation.
                p["area_m2"] += (a.get("area_mm2") or 0)/1e6
            if line.get("purchase_kind")=="sheet" and a.get("part_id"):
                pid = a["part_id"]
                sheet_sources.add(rid)
                check("foreign_sheet_part",pid,pid in sources[rid],True)
                sheet_counts[rid,pid] += a.get("quantity") or 0
                src = stock_parts[rid].get(pid, {})
                dims_mm = src.get("measurements", {})
                if all(dims_mm.get(k,{}).get("mm") for k in ("length","width")):
                    expected_area = dims_mm["length"]["mm"]*dims_mm["width"]["mm"]*(a.get("quantity") or 0)
                    check("blank_area",pid,round(a.get("area_mm2") or 0,3),round(expected_area,3))
                dims = ("length_mm","width_mm")
                if all(a.get(k) and stock.get(k) for k in dims) and any(
                    x>y for x,y in zip(sorted(a[k] for k in dims),sorted(stock[k] for k in dims))):
                    oversized.append(pid)
        check("empty_purchase",key,bool(line["allocations"]),True)
        # Solid wood area and sheet stock both have nominal thickness.
        for rid in {a["material_requirement_id"] for a in line["allocations"]}:
            for pid,src in stock_parts[rid].items():
                part = inventory[pid]
                dim = part.get("dimensions",{}).get("thickness",{})
                if not dim.get("mm") or part.get("sheet_layup"):
                    continue
                recipe = src.get("solid_wood_recipe", {})
                if recipe.get("stock_form") == "boards":
                    # The rough blank includes planing allowance.
                    actual = float(recipe["finished_thickness_mm"])
                else:
                    actual = selected_mm or src.get("measurements",{}).get("thickness",{}).get("mm")
                if str(actual).replace(".","",1).isdigit():
                    actual = float(actual)
                if actual != dim["mm"]:
                    if fixed_thickness(dim):
                        check("explicit_thickness",pid,actual,dim["mm"])
                    else:
                        changes.append(dict(part_id=pid, before=dim["mm"], after=actual,
                                            basis=dim.get("basis"), requirement=rid))
    for rid,count in received.items():
        m = materials.get(rid,{})
        if m.get("unit") in {"piece","pair","set"} and m.get("quantity") is not None:
            check("piece_quantity",rid,count,m["quantity"])
    for rid in sheet_sources:
        for pid in sources[rid]:
            if pid in inventory:
                src = stock_parts[rid].get(pid,{})
                layers = (inventory[pid].get("sheet_layup") or {}).get("layer_count",1)
                expected = inventory[pid]["quantity"] * src.get("scope_quantity",1) * facts["quantity"] * layers
                check("sheet_quantity",pid,sheet_counts[rid,pid],expected)
    policy = 0
    absent = []
    shown = 0
    for i,row in enumerate(summary["summary_materials"]):
        if row.get("total") is None:
            absent.append(i)
            continue
        amount = _cents(row["total"])
        shown += amount
        if row.get("locked") and row.get("policy_basis"):
            policy += amount
            continue
        key = (row.get("unit_price_line_id") or "").removeprefix("__material_price__:")
        if key not in purchases:
            if not row.get("coating_recipe"):
                check("unmapped_summary_row",i,key,"purchase")
            continue
        purchases[key]["rows"].append(i)
        purchases[key]["shown"] += amount

    routed = set()
    for key, p in purchases.items():
        p["requirements"] = sorted(p["requirements"])
        routed.update(p["requirements"])
        _shown_quantities(p,summary["summary_materials"],key,check)
        check("purchase_missing",key,bool(p["rows"]),True)
        check("purchase_cost",key,p["shown"],p["planned"])
    for rid in demands:
        check("purchase_route",rid,rid in routed,True)
        check("missing_price",rid,rid in coverage["unallocated_requirements"],False)
    allocations = Counter()
    for a in plan["object_material_costs"]:
        if a["object_id"] == oid and a["cost_ex_vat"] is not None:
            rid = a["material_requirement_id"]
            check("unknown_cost",rid,rid in routed,True)
            allocations[rid] += _cents(a["cost_ex_vat"])
    for rid in routed:
        check("missing_allocation",rid,rid in allocations,True)
    planned = sum(p["planned"] for p in purchases.values())
    for key, requirements, amount in _allocation_groups(purchases):
        check("purchase_allocation", key, sum(allocations[rid] for rid in requirements), amount)
    check("allocated_cost",oid,sum(allocations.values()),planned)
    base = sum(Decimal(str(r["total"])) for r in summary["summary_materials"]
               if not r.get("locked") and not r.get("coating_service") and r.get("total") is not None)
    for row in summary["summary_materials"]:
        if row.get("locked") and row.get("policy_basis")=="materials" and row.get("total") is not None:
            expected = _cents(base*Decimal(str(row["policy_percent"]))/100)
            if abs(expected-_cents(row["total"]))>1:
                check("policy_base",row["item"],_cents(row["total"]),expected)
    check("material_batch",oid,shown,_cents(summary["materials_batch"]))
    external = sum(_cents(v["amount"]) for v in summary["subcontracted_work"].values())
    labor = _cents((summary.get("labor") or {}).get("total") or 0)
    work = summary.get("labor_work")
    if work:
        production = "part-production" if "part-production" in work else "sheet-processing"
        stages = (production, "part-coating", "assembly-stage", "preparation-packing", "additional-work")
        check("labor_components",oid,sum(_cents(work[k]["total"]) for k in stages if work.get(k)),labor)
    overhead = _cents(summary["overhead"]["cost"] or 0)
    check("materials_with_services",oid,shown+external,_cents(summary["overhead"]["material_cost"]))
    total = _cents(summary["self_cost_ex_vat"])
    check("self_cost",oid,shown+external+labor+overhead,total)
    # Store references, never a copy of the entire purchase price per Part.
    routes = defaultdict(list)
    for key,p in purchases.items():
        for rid in p["requirements"]:
            for pid in demands.get(rid,()):
                routes[pid].append(dict(requirement=rid,purchase=key,rows=p["rows"]))
    for pid in inventory:
        check("missing_final_row",pid,any(r["rows"] for r in routes[pid]),True)
    return dict(routes=dict(routes), block_mounts=mounts, thickness_changes=changes,
                generalized=broader, assumed_prices=sorted(assumed),
                complete=not (issues or absent), formats=formats,splits=splits,oversized_sheet_parts=sorted(set(oversized)),currency="ILS",unit="agorot",issues=issues,unpriced_rows=absent,
                demand_parts=demands,purchases=purchases,allocated=dict(allocations),
                totals=dict(purchases=planned,policy=policy,other_materials=shown-policy-planned,
                            subcontract=external,labor=labor,overhead=overhead,self_cost=total),
                balanced=not issues,partial=bool(issues or absent or assumed or broader or changes or summary["partial"]))
