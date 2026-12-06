"""Supplier fees and route choices stored as object-scoped calculation metadata."""
from decimal import Decimal, InvalidOperation


SOURCE = "subcontracted_work_override"
SERVICE_FIELDS = {"sheet-processing": "sheet_processing_service", "part-coating": "coating_service"}
COATING_ROUTE = "part-coating-route"


def validate_amount(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("Enter a nonnegative amount without VAT.") from None
    if not amount.is_finite() or not 0 <= amount <= 1_000_000_000 or amount != amount.quantize(Decimal(".01")):
        raise ValueError("Enter a nonnegative amount without VAT, with up to two decimal places.")
    return float(amount)


def choices_from_lines(rows):
    return {raw["key"]: raw["value"] for row in rows if row.get("source") == SOURCE
            and isinstance(raw := row.get("raw_agent_json"), dict) and "key" in raw and "value" in raw}


def choice_lines(choices, *, estimate_id, object_id, company_id):
    return [{
        "estimate_id": estimate_id, "object_id": object_id, "company_id": company_id,
        "line_id": f"{object_id}__subcontracted_work__{key}", "section": "labor",
        "group_name": "Subcontracted work", "item_name": key, "source": SOURCE, "cost": 0,
        "hours": None, "rate": None,
        "sort_order": 90001, "raw_agent_json": {"key": key, "value": value},
    } for key, value in choices.items()]


def split_costs(rows, choices):
    services = {}
    for key, flag in SERVICE_FIELDS.items():
        supplied = [row for row in rows if row.get(flag)]
        if not supplied:
            continue
        amounts = [row.get("total") for row in supplied]
        estimate = None if any(amount is None for amount in amounts) else round(sum(amounts), 2)
        services[key] = {
            "label": "Sheet Processing" if key == "sheet-processing" else "Part Coating",
            "amount": choices.get(key, estimate),
            "manual": key in choices,
        }
    return [row for row in rows if not any(row.get(flag) for flag in SERVICE_FIELDS.values())], services
