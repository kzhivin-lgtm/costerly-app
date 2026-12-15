from copy import deepcopy
from io import BytesIO

import pytest
from openpyxl import load_workbook

from use_cases.proposal_summary import build_summary_xlsx, summary_rows, HEIGHTS, SUMMARY_TEMPLATE


def saved_snapshot():
    metric = {"hours": 1, "pay": 50, "taxes": 12.5, "total": 62.5}
    return {
        "version_number": 3,
        "rows": [{"object_key": "a", "name": "Bench", "quantity": 7},
                 {"object_key": "b", "name": "Shelf", "quantity": 3}],
        "document": {"summary_template": SUMMARY_TEMPLATE, "project": {"project_name": "ADA"},
                     "issued_at": "2026-12-01T23:30:00Z", "timezone": "Asia/Jerusalem"},
        "calculation": {
            "material_plan": {"plan_payload": {"lines": [{
                "selection_key": "plywood|thickness_mm=18", "candidate_id": "stock-one",
                "display_name": "Plywood", "material_id": "plywood-18", "supplier_name": "Supplier",
                "purchase_kind": "sheet", "purchase_quantity": 1, "price_per_purchase_unit": 100,
                "total_cost": 100, "currency": "ILS", "allocations": [{"object_id": "a"}, {"object_id": "b"}],
                "purchasable_dimensions": {"length_mm": 2440, "width_mm": 1220},
            }]}},
            "lines": [{"object_id": oid, "source": "object_costs_v3_1", "raw_agent_json": {
                "materials_batch": 50, "summary_materials": [], "labor": metric,
                "labor_work": {"sheet-processing": metric},
            }} for oid in ("a", "b")],
        },
    }


def test_manual_item_does_not_require_or_create_a_cost_breakdown():
    from use_cases.project_manual_items import commercial_item

    snapshot = saved_snapshot()
    expected = summary_rows(snapshot)
    snapshot["rows"].append(commercial_item("manual-" + "a" * 32, "Kitchen Shelf", "", 2, 500))
    assert summary_rows(snapshot) == expected
    assert build_summary_xlsx(snapshot=snapshot).startswith(b"PK")
    snapshot["rows"][-1].pop("manual_item")
    with pytest.raises(ValueError, match="cost breakdown"):
        summary_rows(snapshot)


def test_shared_stock_and_saved_hours_are_exported_once_not_commercial_copies():
    source = saved_snapshot()
    original = deepcopy(source)
    materials, labor = summary_rows(source)
    assert len(materials) == 1
    assert materials[0]["quantity"] == 1
    assert materials[0]["total"] == 100
    assert materials[0]["objects"] == ["Bench", "Shelf"]
    assert labor[0]["hours"] == 2
    assert labor[0]["taxes"] == 25
    assert labor[0]["total"] == 125
    assert source == original


def test_outsourced_sheet_package_is_reconciled_as_work_once():
    source = saved_snapshot()
    first, second = (row["raw_agent_json"] for row in source["calculation"]["lines"])
    first.update(materials_batch=0, sheet_procurement={"requirements": ["panel"]},
                 subcontracted_work={"sheet-processing": {"label": "Sheet Processing", "amount": 170}})
    second["summary_materials"] = [{"item": "Plywood", "purchase_quantity_line_id": "panel",
        "total": 50, "purchase_quantity_value": 1, "purchase_unit": "sheet", "purchase_unit_cost": 50}]
    materials, labor = summary_rows(source)
    assert [(row["name"], row["total"]) for row in materials] == [("Plywood", 50)]
    service = next(row for row in labor if row["name"].endswith("Subcontractor"))
    assert service == {"name": "Sheet Processing · Subcontractor", "hours": None, "taxes": None, "total": 170}
    assert sum(row["total"] for row in labor) == 295


def test_different_supplier_or_stock_specification_does_not_merge():
    source = saved_snapshot()
    second = deepcopy(source["calculation"]["material_plan"]["plan_payload"]["lines"][0])
    second.update(candidate_id="stock-two", supplier_name="Other supplier", material_id="plywood-20")
    source["calculation"]["material_plan"]["plan_payload"]["lines"].append(second)
    for line in source["calculation"]["lines"]:
        line["raw_agent_json"]["materials_batch"] = 100
    assert len(summary_rows(source)[0]) == 2


def test_frozen_supplier_identity_wins_over_later_plan_presentation():
    source = saved_snapshot()
    source["document"]["summary_sources"] = {"stock-one": {"supplier_name": "Issued supplier", "material_id": "Issued ID"}}
    material = summary_rows(source)[0][0]
    assert material["supplier"] == "Issued supplier" and material["material_id"] == "Issued ID"


def test_unknown_work_is_not_exported_as_zero():
    source = saved_snapshot()
    source["calculation"]["lines"][0]["raw_agent_json"].update(labor=None, labor_work={})
    workbook = load_workbook(BytesIO(build_summary_xlsx(snapshot=source)))
    rows = list(workbook.active.values)
    assert any(row[1] == "Unresolved labor" and row[7] == "n.a." for row in rows if len(row) > 7)
    assert any('IF(COUNT(' in str(cell) for row in rows for cell in row)


def test_layout_is_accepted_fixed_height_and_customer_text_is_inert():
    source = saved_snapshot()
    source["document"]["project"]["project_name"] = '=HYPERLINK("https://invalid.example")'
    workbook = load_workbook(BytesIO(build_summary_xlsx(snapshot=source)))
    sheet = workbook.active
    assert workbook.sheetnames == ["Summary"]
    assert sheet["C2"].data_type == "s"
    assert sheet["C2"].alignment.horizontal == "left"
    assert sheet["D2"].value == "V3"
    assert sheet["E2"].value.date().isoformat() == "2026-12-02"
    assert sheet["E2"].number_format == "dd/mm/yyyy"
    assert sheet["D4"].alignment.horizontal == sheet["D5"].alignment.horizontal == "center"
    assert sheet["E5"].number_format == '#,##0.00'
    assert sheet["G5"].number_format == '#,##0" ₪"'
    assert sheet["G5"].value == 100
    assert sheet.row_dimensions[2].height == pytest.approx(HEIGHTS["logo"])
    assert sheet.row_dimensions[4].height == pytest.approx(HEIGHTS["heading"])
    assert sheet.row_dimensions[5].height == pytest.approx(HEIGHTS["position"])
    assert sheet.row_dimensions[1].height == pytest.approx(HEIGHTS["separator"])
    assert len(sheet._images) == 1
    assert not any('Example data' in str(cell) or 'Sample Panels' in str(cell) for row in sheet.values for cell in row)


def test_non_ils_and_missing_or_inconsistent_snapshots_fail_before_publication():
    with pytest.raises(ValueError, match="unavailable"):
        build_summary_xlsx(snapshot={})
    source = saved_snapshot()
    source["calculation"]["material_plan"]["plan_payload"]["lines"][0]["currency"] = "USD"
    with pytest.raises(ValueError, match="currencies"):
        summary_rows(source)
    source = saved_snapshot()
    source["calculation"]["lines"][0]["raw_agent_json"]["materials_batch"] = 999
    with pytest.raises(ValueError, match="reconcile"):
        summary_rows(source)


def test_saved_coating_area_allowance_retains_its_unit_and_rate():
    source=saved_snapshot()
    source['calculation']['lines'][0]['raw_agent_json'].update(materials_batch=70,
        summary_materials=[{'item':'Coating consumables','locked':True,'coating_recipe':True,
                           'policy_basis':'coating_area','required_material_value':2,
                           'policy_rate':10,'total':20}])
    row=next(row for row in summary_rows(source)[0] if row['name']=='Coating consumables')
    assert row['quantity']==2 and row['unit']=='m²' and row['unit_cost']==10


def test_subversion_is_printed_in_the_exported_workbook():
    source=saved_snapshot();source['version_number']='4.2'
    workbook=load_workbook(BytesIO(build_summary_xlsx(snapshot=source)))
    assert workbook.active['D2'].value=='V4.2'
