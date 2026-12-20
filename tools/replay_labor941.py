"""Offline regression helper for saved Understanding responses and frozen local prices.

Use replay_item for a single package or check_stage after runtime92's document review.
Supply the expected roles explicitly so removal of the last part of a kind cannot
silently shrink the regression set. Run only in an isolated test process.
"""
from base64 import b64decode
from collections import Counter
from unittest.mock import patch

from use_cases.labor9 import lab, preview
from use_cases.labor9.labor91 import document, geometry, parts, parts_check, wardrobe


def replay_item(pdf, package, meta, response, request_hash, **checks):
    if lab.snapshot_digest(package) != meta["package_sha256"]:
        raise ValueError("Mismatched evidence package")
    stage = preview.resolve(pdf, package, meta, response, request_hash, projection_index={})
    images = {m["view"]: b64decode(m["png"], validate=True) for m in package["media"]}
    return check_stage(stage, images, **checks)


def check_stage(stage, images, *, company, pricing, roles, row=None):
    g, resolved = geometry.resolve(stage, images)
    oid = g["source"]["item"]
    if row is None:
        row = parts_check.replay_input(g, company)
    original = parts._recipe

    def run(exclude=None):
        def omit(data, block):
            result = original(data, block)
            for i, part in enumerate(result):
                if part["role"] == exclude:
                    result.pop(i)
                    break
            return result

        # Intervene before IDs and element links exist, so dangling IDs alone cannot pass.
        with patch.object(parts, "_recipe", omit):
            bill = parts.compile_parts(g, resolved, input_row=row)
        item = parts_check.build(g, resolved, bill, row)
        report, inputs = document.combine([(item, row)], object_order=[oid], company_id=company)
        obj = report["objects"][oid]
        priced = wardrobe.price_batch(report, inputs, **pricing)
        audit = document.reconcile(report, priced)
        return dict(rows=len(obj["parts"]), counts=Counter(p["role"] for p in obj["parts"]),
                    composition=obj["composition_check"], cost=audit["totals"]["self_cost"],
                    issues=audit["issues"], reconciled=audit["complete"], incomplete=oid in audit["incomplete_items"])

    base = run()
    if not (base["composition"]["complete"] and base["reconciled"] and base["cost"] > 0):
        raise AssertionError(("Invalid control", oid, base))
    deltas = {}
    for role in roles:
        result = run(role)
        if result["counts"][role] >= base["counts"][role]:
            raise AssertionError(("No effective deletion", oid, role))
        if result["composition"]["complete"] or not result["incomplete"]:
            raise AssertionError(("Undetected loss", oid, role))
        deltas[role] = result["cost"] - base["cost"]
    return base, deltas
