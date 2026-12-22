"""Check accounting and transport integrity without interpreting source evidence."""
from collections import Counter

from use_cases.estimation_purchase_checks import cents, purchase_shares


def reconcile(report, priced):
    plan, facts, summaries = priced["plan"], priced["facts"], priced["summaries"]
    issues, expected, actual = [], Counter(), Counter()

    def check(code, key, value, wanted):
        if value != wanted:
            issues.append(dict(code=code,key=key,actual=value,expected=wanted))

    check("roster", "document", sorted(facts), sorted(report["objects"]))
    check("summaries", "document", sorted(summaries), sorted(facts.keys()-set(plan["uncosted_items"])))
    requirements = {(oid,m["requirement_id"]) for oid,f in facts.items() for m in f["materials"]}
    for line in plan["lines"]:
        for key,amount in purchase_shares(line,check).items():
            check("allocation_owner",key,key in requirements,True)
            expected[key] += cents(amount)
    for row in plan["object_material_costs"]:
        key = row["object_id"],row["material_requirement_id"]
        check("duplicate_allocation",key,key in actual,False)
        if row["cost_ex_vat"] is not None:
            actual[key] += cents(row["cost_ex_vat"])
    for key in expected.keys() | actual.keys():
        check("allocation_cost",key,actual.get(key),expected.get(key))
    for oid, summary in summaries.items():
        materials = sum(cents(x["total"] or 0) for x in summary["summary_materials"])
        external = sum(cents(x["amount"]) for x in summary["subcontracted_work"].values())
        labor = cents((summary.get("labor") or {}).get("total") or 0)
        overhead = cents(summary["overhead"]["cost"] or 0)
        check("materials",oid,materials,cents(summary["materials_batch"]))
        check("services",oid,materials+external,cents(summary["overhead"]["material_cost"]))
        check("self_cost",oid,materials+external+labor+overhead,cents(summary["self_cost_ex_vat"]))
    for issue in report.get("sheet_layout",{}).get("issues",[]):
        issues.append(dict(code="layout",detail=issue))
    partial = bool(issues or plan["uncosted_items"] or plan.get("incomplete_items")
                   or plan["status"]=="needs_review" or any(s.get("partial") for s in summaries.values()))
    return dict(issues=issues,complete=not partial,partial=partial,inherited_finishes=[])
