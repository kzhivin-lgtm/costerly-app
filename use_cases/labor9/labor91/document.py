"""Local Labor 9.1 document replay. All prices come from one settled Material Plan."""
from collections import Counter, defaultdict
from copy import deepcopy
from decimal import Decimal
from math import isfinite

from use_cases.material_engine_adapter import _snapshot_allocation_weight, _split_purchase_cost
from ..lab import require, snapshot_digest
from . import cost_audit, parts_check, wardrobe
from .cost_audit import _cents


def combine(records, *, object_order, company_id):
    """Bind checked items to the expected file roster before pooling any purchases."""
    order = list(object_order)
    require(order and all(order) and len(set(order)) == len(order), "invalid document roster")
    by_id, inputs, sources, pages, findings = {}, set(), {}, {}, []
    identity = None
    for report, row in records:
        require(report["stage"] == "Parts Check" and len(report["objects"]) == 1, "expected checked item")
        oid, = report["objects"]
        payload = row["input_payload"]
        ref = payload["evidence"]["cycle_facts_ref"]
        key = report["run_id"], report["source_pdf_sha256"]
        if identity is None:
            identity = key
        require(all(key) and identity == key and ref["run_id"] == payload["run_id"] == key[0]
                and ref["source_sha256"] == key[1] == row.get("original_content_sha256",key[1])
                and ref["company_id"] == payload["company_id"] == company_id,
                "mixed document, run or company")
        require(oid == payload["object"]["object_id"] and row["input_id"]
                and report["input_ids"] == [row["input_id"]] and row["input_id"] not in inputs
                and oid not in by_id, "duplicate or foreign input")
        count = payload["object"]["quantity"]
        require(type(count) in (int,float) and isfinite(count) and count > 0, "invalid quantity")
        inputs.add(row["input_id"])
        by_id[oid] = report, row
        sources[oid] = dict(input_id=row["input_id"], audit=report["source_audit_sha256"],
                            version=report.get("estimation_version"), quantity=count)
    require(set(order) == set(by_id), "incomplete or unexpected document roster")
    objects, rows = {}, []
    for oid in order:
        report, row = by_id[oid]
        objects[oid] = deepcopy(report["objects"][oid])
        rows.append(row)
        for sheet in report.get("sheets", ()):
            page = sheet["page"]
            if page in pages and pages[page] != sheet:
                pages[page] = dict(page=page, status="pending_independent_review")
            else:
                pages[page] = deepcopy(sheet)
        for finding in report.get("unassigned_source_findings", ()):
            if finding not in findings:
                findings.append(deepcopy(finding))
    audit = snapshot_digest([company_id,identity,order,sources,objects])
    report = dict(stage="Parts Check", scope="checked_object_inventory", estimation_version="labor9.1",
                  run_id=identity[0], source_pdf_sha256=identity[1], source_audit_sha256=audit,
                  estimate_id="local-"+audit[:20], overlay_revision=audit[:32], local_replay=True,
                  input_ids=[r["input_id"] for r in rows], item_sources=sources, objects=objects,
                  source_coverage="gaps_found", source_inventory_verified=False, provider_calls=0,
                  sheets=[pages[k] for k in sorted(pages)], unassigned_source_findings=findings)
    assemblies = {}
    for oid, item in objects.items():
        plan = item.get("labor92_source",{}).get("links",{}).get("assembly")
        if plan:
            assemblies[plan["id"]] = plan
    if assemblies:
        report["physical_assemblies"] = assemblies
    return report, rows


def _shares(line, check):
    """Check by requirement, so a transfer between owners cannot hide in the total."""
    key = line["selection_key"]
    owners = line.get("object_purchases", {})
    weights = defaultdict(Decimal)
    for a in line["allocations"]:
        weights[a["object_id"],a["material_requirement_id"]] += _snapshot_allocation_weight(a)
    check("purchase_owners",key,sorted(owners),sorted({oid for oid,_ in weights}))
    check("purchase_units",key,round(sum(r["quantity"] for r in owners.values()),6),
          round(line["purchase_quantity"],6))
    check("purchase_shares",key,sum(_cents(r["total"]) for r in owners.values()),_cents(line["total_cost"]))
    if line["purchase_kind"] == "sheet":
        # A zero top-up still incurs a share of the sheet cost.
        shares = _split_purchase_cost(Decimal(str(line["total_cost"])),weights)
        for oid, row in owners.items():
            amount = sum(_cents(v) for (owner,_),v in shares.items() if owner == oid)
            check("sheet_area_share",(key,oid),_cents(row["total"]),amount)
        return shares
    shares = {}
    for oid,row in owners.items():
        group = {k:v for k,v in weights.items() if k[0] == oid}
        check("unit_cost",(key,oid),_cents(row["total"]),
              _cents(Decimal(str(row["quantity"]))*Decimal(str(line["price_per_purchase_unit"]))))
        shares.update(_split_purchase_cost(Decimal(str(row["total"])),group))
    return shares


def reconcile(report, priced):
    plan, facts, summaries = priced["plan"], priced["facts"], priced["summaries"]
    issues = []
    def check(code,key,actual,expected):
        if actual != expected:
            issues.append(dict(code=code,key=key,actual=actual,expected=expected))

    roster = sorted(report["objects"])
    check("missing_facts","document",sorted(facts),roster)
    check("missing_summary","document",sorted(summaries),roster)
    formats = cost_audit.physical_checks(report,plan["lines"],check)
    for issue in report["sheet_layout"]["issues"]:
        issues.append(dict(code="layout", detail=issue))
    portions = defaultdict(list)
    expected, actual = Counter(), Counter()
    for line in plan["lines"]:
        for owner, cost in _shares(line, check).items():
            expected[owner] += _cents(cost)
        for oid, row in line.get("object_purchases",{}).items():
            check("foreign_owner",oid,oid in facts,True)
            portions[oid].append(dict(line, purchase_quantity=row["quantity"], total_cost=row["total"],
                allocations=[a for a in line["allocations"] if a["object_id"] == oid]))
    for r in plan["object_material_costs"]:
        owner = r["object_id"],r["material_requirement_id"]
        check("duplicate_cost",owner,owner in actual,False)
        if r.get("cost_ex_vat") is not None:
            actual[owner] += _cents(r["cost_ex_vat"])
    for owner in sorted(set(expected) | set(actual)):
        check("requirement_share",owner,actual.get(owner),expected.get(owner))

    traces, totals, inherited = {}, Counter(), []
    for oid, item in facts.items():
        if oid not in summaries or oid not in report["objects"]:
            continue
        check("input_revision",oid,item["input_id"],report["item_sources"][oid]["input_id"])
        for material in item["materials"]:
            for src in material["part_sources"]:
                if src.get("project_finish_refs"):
                    inherited.append(dict(object_id=oid,part_id=src["part_id"],family=material["family"],
                                          source_refs=src["project_finish_refs"]))
        local = dict(plan,lines=portions[oid])
        trace = parts_check.coverage(report,item,local)
        audit = cost_audit.reconcile(report,item,local,summaries[oid],trace,shared=True)
        trace["cost_audit"] = audit
        traces[oid] = trace
        totals.update(audit["totals"])
        if not audit["complete"]:
            issues.append(dict(code="item_incomplete", object_id=oid, issues=audit["issues"],
                               unpriced_rows=audit["unpriced_rows"]))
    check("document_purchases","total",totals["purchases"],sum(_cents(l["total_cost"]) for l in plan["lines"]))
    check("document_cost","total",totals["self_cost"],sum(v for k,v in totals.items() if k != "self_cost"))
    incomplete = []
    for oid in roster:
        obj = report["objects"][oid]
        if "expected_components" in obj:
            check_now = parts_check.composition_check(obj)
            if not check_now["complete"]:
                # Separate known unresolved inventory from losses after Parts Check.
                known = obj.get("composition_check",{}).get("gaps",[])
                new = [gap for gap in check_now["gaps"] if gap not in known]
                if new:
                    issues.append(dict(code="composition_gap",object_id=oid,issues=new))
                incomplete.append(oid)
        elif not obj.get("composition_check",{}).get("complete",True):
            incomplete.append(oid)
    return dict(issues=issues,complete=not issues,inherited_finishes=inherited,
                incomplete_items=incomplete,partial=bool(issues or inherited or incomplete or any(
                t["cost_audit"]["partial"] for t in traces.values())),coverage=traces,
                formats=formats,totals=dict(totals),currency="ILS",unit="agorot")


def price_checked(records, *, object_order, **pricing):
    report, rows = combine(records, object_order=object_order, company_id=pricing["catalog"]["company_id"])
    priced = wardrobe.price_batch(report,rows,**pricing)
    audit = reconcile(report,priced)
    return dict(report=report, **priced, audit=audit, partial=audit["partial"],
                self_cost_ex_vat=audit["totals"].get("self_cost",0)/100)
