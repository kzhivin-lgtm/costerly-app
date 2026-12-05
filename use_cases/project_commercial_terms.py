"""Quote adjustments on top of working sale prices."""

from decimal import Decimal, ROUND_HALF_UP


def architectural_quote(base_net, vat_percent, percent):
    """Return quote totals and a net surcharge split into item and installation shares."""
    factor = Decimal(1) + Decimal(str(vat_percent)) / 100
    cent = Decimal("0.01")
    base = Decimal(str(base_net))
    gross = (base * factor).quantize(cent, rounding=ROUND_HALF_UP)
    target = gross + (gross * Decimal(str(percent)) / 100).quantize(cent, rounding=ROUND_HALF_UP)
    net = (target / factor).quantize(cent, rounding=ROUND_HALF_UP)
    vat = (net * (factor - 1)).quantize(cent, rounding=ROUND_HALF_UP)
    surcharge = net - base
    items = (surcharge * Decimal("0.8")).quantize(cent, rounding=ROUND_HALF_UP)
    return {
        "project_price": float(net), "vat": float(vat), "total": float(net + vat),
        "architectural_items_net": float(items),
        "architectural_installation_net": float(surcharge - items),
    }


def proposal_price_rows(snapshot):
    """Allocate the frozen charge across priced rows without modifying working prices."""
    rows = snapshot.get("rows") or []
    services = snapshot.get("project_costs") or []
    summary = snapshot.get("summary") or {}
    items = Decimal(str(summary.get("architectural_items_net") or 0))
    installation = Decimal(str(summary.get("architectural_installation_net") or 0))
    if not items and not installation:
        return rows, services

    net_prices = [Decimal(str(row.get("sale_price_total") or 0)) for row in rows]
    weights = net_prices if any(net_prices) else [Decimal(str(row.get("quantity") or 1)) for row in rows]
    subtotal = sum(weights)
    adjusted_rows = []
    allocated = running = Decimal(0)
    for row, price, weight in zip(rows, net_prices, weights, strict=True):
        running += weight
        through_row = ((items * running / subtotal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                       if subtotal else Decimal(0))
        adjusted = price + through_row - allocated
        allocated = through_row
        quantity = Decimal(str(row.get("quantity") or 1))
        adjusted_rows.append({**row, "sale_price_total": adjusted, "sale_price_unit": adjusted / quantity})
    return adjusted_rows, [
        {**row, "sale_price_unit": Decimal(str(row.get("sale_price_unit") or 0)) + installation}
        if row.get("object_key") == "installation" else row for row in services
    ]
