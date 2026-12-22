"""Pure arithmetic for an allocated purchase, shared by saved and new versions."""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from use_cases.material_engine_adapter import _snapshot_allocation_weight, _split_purchase_cost


def cents(value):
    return int((Decimal(str(value))*100).to_integral_value(rounding=ROUND_HALF_UP))


def purchase_shares(line, check):
    """Check by requirement, so a transfer between owners cannot hide in the total."""
    key = line["selection_key"]
    owners = line.get("object_purchases", {})
    weights = defaultdict(Decimal)
    for a in line["allocations"]:
        weights[a["object_id"],a["material_requirement_id"]] += _snapshot_allocation_weight(a)
    check("purchase_owners",key,sorted(owners),sorted({oid for oid,_ in weights}))
    check("purchase_units",key,round(sum(r["quantity"] for r in owners.values()),6),
          round(line["purchase_quantity"],6))
    check("purchase_shares",key,sum(cents(r["total"]) for r in owners.values()),cents(line["total_cost"]))
    if line["purchase_kind"] == "sheet":
        # A zero top-up still incurs a share of the sheet cost.
        shares = _split_purchase_cost(Decimal(str(line["total_cost"])),weights)
        for oid, row in owners.items():
            amount = sum(cents(v) for (owner,_),v in shares.items() if owner == oid)
            check("sheet_area_share",(key,oid),cents(row["total"]),amount)
        return shares
    shares = {}
    for oid,row in owners.items():
        group = {k:v for k,v in weights.items() if k[0] == oid}
        check("unit_cost",(key,oid),cents(row["total"]),
              cents(Decimal(str(row["quantity"]))*Decimal(str(line["price_per_purchase_unit"]))))
        shares.update(_split_purchase_cost(Decimal(str(row["total"])),group))
    return shares
