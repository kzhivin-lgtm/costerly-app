"""One saved sheet route, with supplier purchases distinct from paid staff hours."""
from copy import deepcopy

ROUTES = frozenset({"in_house", "subcontractor"})

def validate_route(value):
    if value not in ROUTES:
        raise ValueError("Select In-house or Subcontractor")
    return value


def procurement(result, plan, object_id):
    external, edge = result["subcontractor"], result["edge_banding"]
    keys = {row["selection_key"] for row in external["materials"]}
    requirements = {a["material_requirement_id"] for line in plan.get("lines", ())
                    if line.get("selection_key") in keys for a in line["allocations"] if a["object_id"] == object_id and not a["material_requirement_id"].startswith("additional-material-")}
    if edge["supplier_includes_tape"]:
        requirements.update(m["requirement_id"] for m in (plan.get("parts_check", {}).get(object_id) or {}).get("materials", ())
                            if m.get("material_role") == "edge_banding" and not m["requirement_id"].startswith("additional-material-"))
    total = sum(row["bundle_ex_vat"] or 0 for row in external["materials"])
    total += external["machining_ex_vat"] + edge["supplier_ex_vat"]
    layout_partial = bool(result["issues"] or result["unplaced_blanks"])
    partial = bool(external["unpriced_sheets"] or edge["supplier_unpriced_metres"] or layout_partial)
    return {"route": "subcontractor", "requirements": sorted(requirements),
            "amount": round(total, 2), "partial": partial, "layout_partial": layout_partial,
            "stock": deepcopy(external["materials"]), "tape_included": edge["supplier_includes_tape"]}


def material_rows(rows, receipt):
    if not receipt or receipt.get("route") != "subcontractor":
        return rows
    included = set(receipt["requirements"])
    kept = []
    for row in rows:
        scope = row.get("sheet_scope") or row.get("purchase_scope") or {}
        refs = set(row.get("requirement_ids") or scope.get("requirement_ids") or scope.get("source_requirement_ids") or ())
        if not refs:
            line = row.get("required_material_line_id", "")
            if line.startswith("__material_requirement__:"):
                refs.add(line.split(":", 1)[1])
        if refs and refs <= included:
            continue
        kept.append(deepcopy(row))
    # Purchased services are not employee hours and are charged once.
    amount = None if receipt["partial"] else receipt["amount"]
    if included or receipt["amount"] or receipt["partial"]:
        kept.append({"item": "Subcontractor sheet processing", "material_family": "subcontractor_service",
                 "purchase_unit": "service", "purchase_quantity_value": 1,
                 "purchase_unit_cost": amount, "required_material_unit": "service",
                 "required_material_value": 1, "total": amount,
                 "price_source": "I", "sheet_processing_service": True})
    primary = sum(float(row.get("total") or 0) for row in kept
                  if not row.get("locked") and not row.get("sheet_processing_service") and not row.get("coating_service"))
    for row in kept:
        if row.get("locked") and row.get("policy_basis") == "materials":
            row["total"] = round(primary * float(row.get("policy_percent") or 0) / 100, 2)
    return [row for row in kept if not (row.get("locked") and row.get("policy_basis") in {"materials", "coatings"}
                                       and row.get("total") is not None and float(row["total"]) == 0)]
