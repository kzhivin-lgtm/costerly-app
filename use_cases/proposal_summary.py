"""Version-bound Summary export from the issued calculation, without live pricing."""
from __future__ import annotations

from use_cases.object_names import object_display_name

from use_cases.proposal_versions import version_number_text

from collections import OrderedDict
from copy import copy
from datetime import datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

SUMMARY_TEMPLATE = "labor-v5.2-summary"
SUMMARY_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TEMPLATE_PATH = Path(__file__).parents[1] / "assets/templates/summary_v5_1.xlsx"
MONEY_FORMAT = '#,##0" ₪"'
QUANTITY_FORMAT = '#,##0.00'
HEIGHTS = {key: value * 72 / 2.54 for key, value in
           {"logo": 1.20, "separator": .50, "heading": .80, "position": .65}.items()}
WORK_STAGES = (
    ("part-production", "sheet_processing", "Part Production"),
    ("part-coating", "part_coating", "Part Coating"),
    ("assembly-stage", "assembly", "Assembly"),
    ("preparation-packing", "preparation_packing", "Preparation and Packing"),
    ("additional-work", "additional_work", "Additional Work"),
)


def number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return result if result.is_finite() else None


def _sum(values):
    values = [number(value) for value in values]
    return None if any(value is None for value in values) else sum(values, Decimal(0))


def capture_summary_sources(*, client, company_id, estimate_id):
    """Freeze only supplier/catalog identities used by this estimate, not prices."""
    from db.repositories import fetch_rfq_estimate_material_plan
    rows = fetch_rfq_estimate_material_plan(client, estimate_id)
    plan = rows.iloc[0].get("plan_payload") or {} if not rows.empty else {}
    candidates = {str(line.get("candidate_id") or "") for line in plan.get("lines") or []}
    candidates.update(key for line in plan.get("lines") or []
                      for key in (line.get("label_specifications") or {}).get("catalog_candidate_ids", []))
    company_ids = [key.split(":")[1] for key in candidates if key.startswith("company-offer:")]
    reference_ids = [key.split(":")[2] for key in candidates if key.startswith("israel-reference:") and len(key.split(":")) > 2]
    result = {}
    if company_ids:
        offers = (client.table("company_material_offers").select("offer_id,company_material_id,supplier_id")
                  .eq("company_id", company_id).in_("offer_id", sorted(set(company_ids))).execute().data or [])
        ids = sorted({row["supplier_id"] for row in offers if row.get("supplier_id")})
        suppliers = (client.table("company_suppliers").select("supplier_id,supplier_name")
                     .eq("company_id", company_id).in_("supplier_id", ids).execute().data or []) if ids else []
        names = {row["supplier_id"]: row["supplier_name"] for row in suppliers}
        for offer in offers:
            result[f"company-offer:{offer['offer_id']}"] = {
                "material_id": offer.get("company_material_id"), "supplier_name": names.get(offer.get("supplier_id")),
            }
    if reference_ids:
        prices = (client.table("market_material_model_prices").select("model_price_id,model_metadata")
                  .in_("model_price_id", sorted(set(reference_ids))).execute().data or [])
        metadata = {row["model_price_id"]: row.get("model_metadata") or {} for row in prices}
        for candidate in candidates:
            pieces = candidate.split(":")
            if pieces[0] == "israel-reference" and len(pieces) > 2:
                result[candidate] = {"material_id": pieces[1], "supplier_name": metadata.get(pieces[2], {}).get("supplier_name")}
    return result


def summary_rows(snapshot):
    """Use authoritative purchases once, with the same frozen material projection.

    Object QTY is already represented in purchases and saved Labor. Commercial
    copies must not multiply these values for a second time.
    """
    import pandas as pd
    from use_cases.estimation import (
        _object_detail_material_rows, _project_material_purchase_rows,
    )

    calculation = snapshot.get("calculation")
    if not isinstance(calculation, dict):
        raise ValueError("The issued calculation is unavailable for Summary")
    plan = (calculation.get("material_plan") or {}).get("plan_payload") or {}
    if any(line.get("currency") not in (None, "", "ILS") for line in plan.get("lines") or []):
        raise ValueError("Summary requires ILS costs; currencies cannot be combined")
    sources = (snapshot.get("document") or {}).get("summary_sources") or {}
    names = {str(row["object_key"]): object_display_name(row.get("name") or row["object_key"])
             for row in snapshot.get("rows") or [] if not row.get("manual_item")}
    lines = calculation.get("lines") or []
    material_rows, work_rows = [], OrderedDict()
    # A sheet supplier can replace only some of the plan's allocated stock.
    # The frozen, per-object purchase projection already reconciles these
    # exclusions and shared quantities for the final costing.
    supplier_supplied_stock = any(
        line.get("source") == "object_costs_v3_1"
        and isinstance(audit := line.get("raw_agent_json"), dict)
        and "subcontracted_work" in audit and audit.get("sheet_procurement")
        for line in lines
    )
    purchases = [] if supplier_supplied_stock else _project_material_purchase_rows(plan, include_metadata=True)
    expected_materials, expected_labor = [], []
    for row in purchases:
        ids = set(row.get("object_ids") or []) & names.keys()
        if not ids:
            continue
        source = sources.get(str(row.get("candidate_id") or ""), {})
        if row.get("catalog_candidate_ids"):
            included = [sources.get(key, {}) for key in row["catalog_candidate_ids"]]
            source = {field: ", ".join(sorted({str(item[field]) for item in included if item.get(field)})) or None
                      for field in ("supplier_name", "material_id")}
        material_rows.append({
            "name": row["item"], "objects": sorted(names[oid] for oid in ids),
            "unit": row.get("purchase_unit"), "quantity": row.get("purchase_quantity_value"),
            "unit_cost": row.get("unit_price"), "total": row.get("total_cost"),
            "supplier": source.get("supplier_name") or row.get("supplier_name"),
            "material_id": source.get("material_id") or row.get("material_id"),
        })
    for oid, name in names.items():
        object_lines = [line for line in lines if str(line.get("object_id")) == oid]
        saved = next((line.get("raw_agent_json") for line in object_lines
                      if line.get("source") == "object_costs_v3_1"), None)
        if not isinstance(saved, dict):
            raise ValueError(f"The saved cost breakdown for {name} is unavailable")
        expected_materials.append(saved.get("materials_batch"))
        expected_labor.append((saved.get("labor") or {}).get("total"))
        for key, service in (saved.get("subcontracted_work") or {}).items():
            group = work_rows.setdefault(f"subcontractor:{key}", {
                "name": f'{service["label"]} · Subcontractor', "hours": [None], "taxes": [None], "total": [],
            })
            group["total"].append(service["amount"])
            expected_labor.append(service["amount"])
        projected = saved.get("summary_materials")
        if projected is None:
            projected = _object_detail_material_rows(plan, pd.DataFrame(object_lines), oid)
        for row in projected:
            # Normal priced purchases and finished sets are already above.
            if not supplier_supplied_stock and (row.get("purchase_quantity_line_id") or (
                row.get("pieces_per_set") is not None and row.get("total") is not None
            )):
                continue
            if not row.get("locked") and not row.get("coating_recipe") and any(
                oid in (purchase.get("object_ids") or [])
                for purchase in purchases
            ) and row.get("price_source"):
                continue
            total = row.get("total", row.get("cost"))
            quantity = row.get("purchase_quantity_value", row.get("required_material_value", row.get("qty")))
            unit = row.get("purchase_quantity_unit") or row.get("required_material_unit") or row.get("unit")
            unit_cost = row.get("purchase_unit_cost", row.get("unit_cost"))
            if supplier_supplied_stock and row.get("purchase_quantity_line_id") and not quantity and not total:
                continue
            if row.get("policy_basis") == "coating_area":
                unit, unit_cost = "m²", row.get("policy_rate")
            if row.get("locked") and not quantity:
                quantity, unit, unit_cost = 1, "allowance", total
            material_rows.append({
                "name": row.get("item") or "Material", "objects": [name], "unit": unit,
                "quantity": quantity, "unit_cost": unit_cost, "total": total,
                "supplier": row.get("supplier_name"), "material_id": row.get("material_id"),
            })
        work = saved.get("labor_work") or {}
        blocks = saved.get("labor_blocks") or {}
        for key, legacy_key, label in WORK_STAGES:
            metric = work.get(key) if key in work else (
                work.get('sheet-processing') if key == 'part-production' and 'sheet-processing' in work
                else blocks.get(legacy_key))
            if metric is None:
                continue
            group = work_rows.setdefault(key, {"name": label, "hours": [], "taxes": [], "total": []})
            for field in ("hours", "taxes", "total"):
                group[field].append(metric.get(field))
        if not work and not blocks and saved.get("labor"):
            group = work_rows.setdefault("labor", {"name": "Labor", "hours": [], "taxes": [], "total": []})
            for field in ("hours", "taxes", "total"):
                group[field].append(saved["labor"].get(field))
        if saved.get("labor") is None:
            work_rows.setdefault("unresolved", {"name": "Unresolved labor", "hours": [None], "taxes": [None], "total": [None]})
    # Identical purchases are already joined by the material plan. Join only
    # compatible remaining rows, never different units, sources or rates.
    combined = OrderedDict()
    for row in material_rows:
        key = tuple(str(row.get(field) or "") for field in
                    ("name", "unit", "unit_cost", "supplier", "material_id"))
        if key not in combined:
            combined[key] = {**row, "objects": set(row["objects"])}
        else:
            group = combined[key]
            group["objects"].update(row["objects"])
            group["quantity"] = _sum([group["quantity"], row["quantity"]])
            group["total"] = _sum([group["total"], row["total"]])
    materials = [{**row, "objects": sorted(row["objects"])} for row in combined.values()]
    labor = [{"name": row["name"], **{field: _sum(row[field]) for field in ("hours", "taxes", "total")}}
             for row in work_rows.values()]
    for exported, expected, label in ((materials, expected_materials, "materials"), (labor, expected_labor, "labor")):
        actual, control = _sum(row["total"] for row in exported), _sum(expected)
        if actual is not None and control is not None and abs(actual - control) > Decimal(".02"):
            raise ValueError(f"The saved {label} detail does not reconcile with its issued total")
    return materials, labor


def _numeric(cell, value, fmt):
    from openpyxl.styles import Alignment
    numeric = number(value)
    cell.value = float(numeric) if numeric is not None else "n.a."
    cell.number_format = fmt
    cell.alignment = Alignment(horizontal="center", vertical="center")


def _text(cell, value, *, center=False):
    from openpyxl.styles import Alignment
    # Assign a string type explicitly: customer/catalog text is never a formula.
    cell.value = str(value or "")
    cell.data_type = "s"
    cell.alignment = Alignment(horizontal="center" if center else "left",
                               vertical="center", shrinkToFit=False)


def build_summary_xlsx(*, snapshot):
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment
    from openpyxl.workbook.properties import CalcProperties
    materials, labor = summary_rows(snapshot)
    workbook = load_workbook(TEMPLATE_PATH)
    sheet = workbook.active
    # User-approved widths in cm; OOXML widths are character units at 96 dpi.
    for column, cm in {'B': 9, 'C': 5, 'D': 2.3, 'E': 2.3, 'F': 2.3, 'G': 2.3}.items():
        sheet.column_dimensions[column].width = (cm * 96 / 2.54 - 5) / 7
    styles = {key: [copy(sheet.cell(row, col)._style) for col in range(2, 10)] for key, row in
              {"heading": 4, "position": 5, "total": 12, "labor_heading": 14, "grand": 21}.items()}
    for merged in list(sheet.merged_cells.ranges):
        if merged.min_row > 3:
            sheet.unmerge_cells(str(merged))
    sheet.delete_rows(4, sheet.max_row - 3)
    for row in list(sheet.row_dimensions):
        if row > 3:
            del sheet.row_dimensions[row]
    document = snapshot.get("document") or {}
    project = document.get("project") or {}
    _text(sheet["C2"], project.get("project_name"))
    _text(sheet["D2"], f"V{version_number_text(snapshot['version_number'])}")
    issued = datetime.fromisoformat(document["issued_at"].replace("Z", "+00:00"))
    if issued.tzinfo:
        issued = issued.astimezone(ZoneInfo(document.get("timezone") or "Asia/Jerusalem"))
    sheet["E2"] = issued.replace(tzinfo=None)
    sheet["E2"].number_format = "dd/mm/yyyy"
    sheet["E2"].alignment = Alignment(horizontal="center", vertical="center")
    for row, kind in ((1, "separator"), (2, "logo"), (3, "separator")):
        sheet.row_dimensions[row].height = HEIGHTS[kind]

    def write_row(row, kind="position"):
        sheet.row_dimensions[row].height = HEIGHTS["heading" if "heading" in kind else "position"]
        for col, style in enumerate(styles[kind], 2):
            sheet.cell(row, col)._style = copy(style)
            if kind == 'position':
                font = copy(sheet.cell(row, col).font)
                font.name, font.sz = 'Arial', 10
                sheet.cell(row, col).font = font

    def aggregate(cell, column, first, last):
        target = sheet[cell]
        target.number_format = MONEY_FORMAT
        target.alignment = Alignment(horizontal="center", vertical="center")
        target.value = (f'=IF(COUNT({column}{first}:{column}{last})={last-first+1},'
                        f'SUM({column}{first}:{column}{last}),"n.a.")') if first <= last else 0

    write_row(4, "heading")
    for col, label in enumerate(("MATERIAL", "used in object", "unit", "QTY", "unit ₪", "total ₪", "supplier", "material id"), 2):
        _text(sheet.cell(4, col), label, center=col in (4, 5, 6, 7))
    row = 5
    for item in materials:
        write_row(row)
        _text(sheet.cell(row, 2), item["name"])
        _text(sheet.cell(row, 3), ", ".join(item["objects"]))
        _text(sheet.cell(row, 4), item.get("unit"), center=True)
        for col, field, fmt in ((5, "quantity", QUANTITY_FORMAT), (6, "unit_cost", MONEY_FORMAT), (7, "total", MONEY_FORMAT)):
            _numeric(sheet.cell(row, col), item.get(field), fmt)
        _text(sheet.cell(row, 8), item.get("supplier"))
        _text(sheet.cell(row, 9), item.get("material_id"))
        row += 1
    material_total = row
    write_row(row, "total")
    _text(sheet.cell(row, 2), "total materials")
    aggregate(f"G{row}", "G", 5, row - 1)
    sheet.row_dimensions[row + 1].height = HEIGHTS["separator"]
    row += 2
    write_row(row, "labor_heading")
    for col, label in ((2, "LABOR"), (6, "hours"), (7, "taxes 25%"), (8, "total ₪")):
        _text(sheet.cell(row, col), label, center=col != 2)
    first_work = row + 1
    row += 1
    for item in labor:
        write_row(row)
        _text(sheet.cell(row, 2), item["name"])
        for col, field, fmt in ((6, "hours", QUANTITY_FORMAT), (7, "taxes", MONEY_FORMAT), (8, "total", MONEY_FORMAT)):
            _numeric(sheet.cell(row, col), item.get(field), fmt)
        row += 1
    labor_total = row
    write_row(row, "total")
    _text(sheet.cell(row, 2), "total labor")
    for column in ("F", "G", "H"):
        aggregate(f"{column}{row}", column, first_work, row - 1)
    sheet[f"F{row}"].number_format = QUANTITY_FORMAT
    sheet.row_dimensions[row + 1].height = HEIGHTS["separator"]
    row += 2
    write_row(row, "grand")
    _text(sheet.cell(row, 2), "total materials + labor")
    sheet[f"H{row}"] = f'=IF(COUNT(G{material_total},H{labor_total})=2,SUM(G{material_total},H{labor_total}),"n.a.")'
    sheet[f"H{row}"].number_format = MONEY_FORMAT
    sheet[f"H{row}"].alignment = Alignment(horizontal="center", vertical="center")
    sheet.print_area = f"B1:I{row}"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    workbook.calculation = CalcProperties(fullCalcOnLoad=True)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
