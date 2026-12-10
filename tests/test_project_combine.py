from use_cases.project_combine import _object_refs, merge_material_plans


def plan(owner, rate=10):
    return {
        "status": "planned",
        "reason_codes": [],
        "object_quantities": {owner: 1},
        "parts_check": {},
        "object_material_costs": [
            {"object_id": owner, "material_requirement_id": "requirement", "cost_ex_vat": rate},
        ],
        "lines": [{
            "selection_key": "hinge|model=standard", "candidate_id": "hinge-std", "currency": "ILS",
            "purchase_kind": "piece", "purchasable_dimensions": {}, "package_quantity": 1,
            "kerf_mm": 0, "price_per_purchase_unit": rate, "purchase_quantity": 1,
            "total_cost": rate, "authority": "company", "display_name": "Standard hinge",
            "allocations": [{"object_id": owner, "material_requirement_id": "requirement",
                             "demand_id": f"{owner}:hinge", "quantity": 1}],
        }],
    }


def test_combine_replans_shared_stock_and_conserves_cost():
    original = plan("object-001")
    combined = merge_material_plans([original, plan("object-002")])
    line, = combined["lines"]
    assert line["purchase_quantity"] == 2
    assert line["total_cost"] == 20
    assert {row["object_id"] for row in line["allocations"]} == {"object-001", "object-002"}
    assert sum(row["cost_ex_vat"] for row in combined["object_material_costs"]) == 20
    assert original["lines"][0]["purchase_quantity"] == 1


def test_incompatible_saved_prices_remain_separate_and_require_review():
    combined = merge_material_plans([plan("object-001"), plan("object-002", rate=11)])
    assert combined["status"] == "needs_review"
    assert len({line["selection_key"] for line in combined["lines"]}) == 2
    assert sum(line["total_cost"] for line in combined["lines"]) == 21


def test_scoped_ids_change_without_changing_the_evidence_storage_reference():
    draft = _object_refs({"object_id": "object-001", "line_id": "object-001__cost",
                          "material_ref": "object:object-001:material",
                          "original": "storage://bucket/run/object-001/page.pdf"},
                         {"object-001": "object-002"})
    assert draft == {"object_id": "object-002", "line_id": "object-002__cost",
                     "material_ref": "object:object-002:material",
                     "original": "storage://bucket/run/object-001/page.pdf"}
