"""Reconcile requirements, net cut quantities and allocated purchases, before saving."""
from collections import Counter, defaultdict
from math import isclose


def purchase_audit(report, facts, lines, catalogs):
    items = {r["company_material_id"]: r.get("specifications") or {}
             for r in catalogs.get("items", ()) if r.get("company_material_id")}
    stock = {("company-offer", str(r.get("offer_id"))): items.get(r.get("company_material_id"), {})
             for r in catalogs.get("offers", ())}
    stock.update({("israel-reference", str(r.get("reference_position_id"))):
                  {**(r.get("specifications") or {}), "material_family": r.get("family_code")}
                  for r in catalogs.get("reference_positions", ())})
    needs, cuts, delivered, sources = {}, Counter(), Counter(), defaultdict(set)
    issues, links = [], defaultdict(set)
    for oid, item in facts.items():
        obj = report["objects"][oid]
        for row in item["materials"]:
            key = oid, row["requirement_id"]
            needs[key] = row
            for source in row.get("part_sources", ()):
                pid = source.get("part_id")
                if pid:
                    sources[oid, pid].add(key[1])
                    for rid in (*source.get("source_requirement_ids", ()), *source.get("finish_requirement_ids", ())):
                        links[oid, rid].add(pid)
        for cut in item["parts"]:
            cuts[oid, cut["material_requirement_id"], cut["part_id"]] += cut["quantity"]
        for part in obj.get("parts", ()):
            pid = part.get("part_id")
            if not pid:
                continue
            for rid in part.get("source_requirement_ids", ()):
                links[oid, rid].add(pid)
            if (part.get("quantity") and not sources.get((oid, pid)) and not part.get("source_exclusions")
                    and part.get("status") == "represented"):
                issues.append(dict(object_id=oid, part_id=pid, reason="no_material_source"))
    receipts = defaultdict(set)
    for index, line in enumerate(lines):
        candidate = str(line.get("candidate_id") or "").split(":")
        supplied = stock.get(tuple(candidate[:2]), {})
        if not line.get("allocations"):
            issues.append(dict(line=index, reason="unallocated_purchase"))
        for row in line.get("allocations", ()):
            key = row.get("object_id"), row.get("material_requirement_id")
            if key not in needs:
                issues.append(dict(line=index, reason="purchase_without_demand", demand=list(key)))
                continue
            oid, rid = key
            pid = row.get("part_id")
            if index not in receipts[key]:
                material = needs[key]
                requested = {**(material.get("specification") or {}), "material_family": material.get("family")}
                for attr in ("material_family", "board_type", "surface", "coating", "species", "thickness_mm"):
                    want, got = requested.get(attr), supplied.get(attr)
                    if want and got and want != got:
                        issues.append(dict(object_id=oid, requirement_id=rid, line=index, reason="stock_differs",
                                           attribute=attr, expected=want, actual=got))
            receipts[key].add(index)
            # Sheet purchases may pool many parts. Compare net cut quantities,
            # not packs, square metres, hinge sets or purchased sheet counts.
            if pid and row.get("quantity") is not None:
                delivered[oid, rid, pid] += row["quantity"]
    for key in needs.keys() - receipts.keys():
        issues.append(dict(object_id=key[0], requirement_id=key[1], reason="unallocated_demand"))
    for (oid, rid, pid), count in cuts.items():
        actual = delivered[oid, rid, pid]
        if not isclose(count, actual):
            issues.append(dict(object_id=oid, requirement_id=rid, part_id=pid, expected=count, actual=actual,
                               reason="short_cut_quantity" if actual < count else "excess_cut_quantity"))
    for oid, rid, pid in delivered.keys() - cuts.keys():
        if rid not in sources.get((oid, pid), ()):
            issues.append(dict(object_id=oid, requirement_id=rid, part_id=pid, reason="unknown_cut"))
    requirements = []
    for oid in facts:
        obj = report["objects"][oid]
        states = {r["requirement_id"]: r for r in obj.get("requirement_dispositions", ())}
        by_role = defaultdict(list)
        for part in obj.get("parts", ()):
            if part.get("quantity"):
                by_role[part["role"]].append(part)
        if (any(r.get("polarity") == "required" and "carcass_side" in r.get("roles", ())
                for r in obj.get("source_requirements", ())) and not by_role["carcass_side"]):
            issues.append(dict(object_id=oid, reason="casework_without_body_parts"))
        for face in obj.get("front_part_dispositions", ()):
            if face.get("status") in {"ownership_pending", "ownership_conflict", "pending_decomposition"}:
                issues.append(dict(object_id=oid, source_ref=face["id"], reason="front_without_owner_or_part"))
        for row in by_role["fixed_open_shelf"]:
            if row.get("shelf_mounting") not in {"wall", "casework"}:
                issues.append(dict(object_id=oid, part_id=row.get("part_id"), reason="shelf_mounting_unknown"))
        for req in obj.get("source_requirements", ()):
            if req.get("polarity") != "required":
                continue
            # A dimension note can also call for a fitting. A board bought for
            # the same note cannot satisfy an independently named fitting.
            rid = req["id"]
            for concept, role in (("hardware.wardrobe_rail", "wardrobe_rail"), ("hardware.handle", "handle")):
                if concept in req.get("concepts", ()) and not any(
                        receipts[oid, m] for part in by_role[role] for m in sources[oid, part.get("part_id")]):
                    issues.append(dict(object_id=oid, source_requirement_id=rid, role=role,
                                       reason="fitting_without_purchase"))
            if req.get("kind") not in {"material", "finish", "hardware", "quantity"}:
                continue
            ids = links[oid, rid]
            keys = sorted({m for pid in ids for m in sources[oid, pid]})
            purchases = sorted({i for m in keys for i in receipts[oid, m]})
            requirements.append(dict(object_id=oid, source_requirement_id=rid, source_ref=req.get("source_ref"),
                                     kind=req["kind"], quantity=req.get("quantity"), value=req.get("value"),
                                     binding=states.get(rid, {}).get("status"), part_ids=sorted(ids),
                                     demand_ids=keys, purchase_lines=purchases))
            if not purchases:
                issues.append(dict(object_id=oid, source_requirement_id=rid, reason="requirement_without_purchase"))
    return dict(requirements=requirements, issues=issues, cut_groups=len(cuts))
