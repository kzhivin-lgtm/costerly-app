"""Commercial-only lines belong to one estimate. They are never manufactured."""
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
import re

from use_cases.project_recalculation import project_estimate

KEY = re.compile(r"manual-[a-f0-9]{32}")


def commercial_item(key, name, materials, quantity, price):
    if not KEY.fullmatch(key) or not isinstance(name, str) or not isinstance(materials, str):
        raise ValueError("Invalid item.")
    if not 1 <= len(name.strip()) <= 120 or len(materials) > 500:
        raise ValueError("Enter an item name and shorten the description if necessary.")
    try:
        qty, unit = Decimal(str(quantity)), Decimal(str(price))
    except InvalidOperation as exc:
        raise ValueError("Enter a valid quantity and unit price.") from exc
    if not qty.is_finite() or not 1 <= qty <= 99999 or qty != int(qty):
        raise ValueError("Quantity must be a positive whole number up to 99,999.")
    if not unit.is_finite() or not 0 <= unit <= 999999999 or unit != round(unit, 2):
        raise ValueError("Enter a non-negative price with up to two decimal places.")
    return dict(object_key=key, name=name.strip(), materials=materials.strip(), quantity=int(qty),
                manual_item=True, status="completed", reviewed=True, self_cost_unit=None,
                sale_price_unit=float(unit), sale_price_total=float(unit * qty),
                sale_price_overridden=True, suggestion="", details_available=False)


def manual_rows(overrides):
    if overrides is None or overrides.empty or "manual_item" not in overrides:
        return []
    rows = []
    for item in overrides.to_dict("records"):
        if not str(item.get("object_key")).startswith("manual-"):
            continue
        meta = item["manual_item"]
        if not isinstance(meta, dict) or item.get("field") != "sale_price_unit":
            raise ValueError("The saved manual item is incomplete.")
        rows.append((str(item.get("created_at") or ""), commercial_item(
            item["object_key"], meta["name"], meta.get("materials", ""), meta["quantity"], item["value"])))
    return [r for _, r in sorted(rows, key=lambda pair: (pair[0], pair[1]["object_key"]))]


def pricing_record(row):
    return dict(object_key=row["object_key"], field="sale_price_unit", value=row["sale_price_unit"],
                manual_item={k: row[k] for k in ("name", "materials", "quantity")})


def save_item(client, *, company_id, run_id, estimate_id, key, name, materials, quantity, price):
    row = commercial_item(key, name, materials, quantity, price)
    project_estimate(client, company_id, run_id, estimate_id)
    result = (client.table("rfq_estimate_pricing_overrides").upsert(
        dict(estimate_id=estimate_id, **pricing_record(row), updated_at=datetime.now(UTC).isoformat()),
        on_conflict="estimate_id,object_key,field").execute().data or [])
    if len(result) != 1 or result[0].get("object_key") != key or result[0].get("estimate_id") != estimate_id:
        raise RuntimeError("Could not confirm the saved item.")
    return row
