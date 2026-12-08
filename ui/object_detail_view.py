from __future__ import annotations

from use_cases.object_names import object_display_name

import html
import json
import math

from ui.layout import _workflow_title_html
from ui.workflow_links import public_workflow_url
from ui.material_groups import MATERIAL_GROUPS, material_group_key, material_group_rows, material_group_total


MATERIAL_PURCHASE_COLUMNS = (
    "Material", "Required material", "Purchase unit", "Unit price", "Purchase quantity", "Total",
)


def _escape(value: object) -> str:
    """Return escaped text and a dash for missing table values."""
    if value is None or value == "":
        return "—"
    return html.escape(str(value))


def _money(value: object, *, cents: bool = False) -> str:
    """Format monetary values for object detail tables."""
    if value is None or value == "":
        return "—"
    if isinstance(value, float) and value != value:
        return "—"
    try:
        amount = float(value)
        if not math.isfinite(amount):
            return "—"
        return f"₪{math.floor(amount + 0.5):,}".replace(",", "\u202f")
    except (TypeError, ValueError):
        return _escape(value)


_DISCRETE_MATERIAL_UNITS = {
    "ea", "piece", "pcs", "set", "pair", "pack", "sheet", "roll", "bar", "stock", "dozen",
}


def _material_quantity_decimals(unit: str, *, purchase_kind: str = "") -> int:
    if purchase_kind:
        return 0 if purchase_kind in {"sheet", "linear_stock", "piece"} else 1
    normalized = str(unit or "").lower().strip()
    return 0 if not normalized or normalized.split()[0] in _DISCRETE_MATERIAL_UNITS else 1


def _material_quantity_text(value: object, *, decimals: int) -> str:
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(amount):
        return ""
    factor = 10 ** decimals
    rounded = math.floor(amount * factor + 0.5) / factor
    return f"{rounded:.{decimals}f}"


def _quantity(value: object) -> str:
    return _number_text(value, decimals=3) or "—"


def _number_text(value: object, *, decimals: int = 2) -> str:
    if value is None or value == "":
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if not math.isfinite(number):
        return ""
    if number == int(number):
        return str(int(number))
    return f"{number:.{decimals}f}".rstrip("0").rstrip(".")


def _slug(value: object) -> str:
    text = str(value or "").lower()
    return "".join(char if char.isalnum() else "_" for char in text).strip("_")


def _metric_html(label: str, value: object) -> str:
    """Render one compact section metric."""
    formatted = _money(value) if isinstance(value, int | float) else _escape(value)
    metric_key = _slug(label)
    return (
        f'<div class="object-detail-section-metric" data-metric="{_escape(metric_key)}">'
        f'<div class="object-detail-section-label">{_escape(label)}</div>'
        f'<div class="object-detail-section-value">{formatted}</div>'
        '</div>'
    )


def _input_html(value: object, kind: str = "text", field: str = "", line_id: str = "",
                original_value: object = None) -> str:
    """Render an editable visual field wired by the Object Detail input guard."""
    field_attr = f' data-field="{_escape(field)}"' if field else ""
    line_id_attr = f' data-line-id="{_escape(line_id)}"' if line_id else ""
    original_attr = f' data-original-value="{_escape(original_value)}"' if original_value is not None else ""
    inputmode = "text" if kind == "text" else "decimal"
    return (
        f'<div class="object-detail-cell-input object-detail-cell-input--{kind}" '
        f'role="textbox" contenteditable="true" tabindex="0" inputmode="{inputmode}"'
        f'{field_attr}{line_id_attr}{original_attr}>{_escape(value)}</div>'
    )


def _material_input_html(*, value: object, field: str, line_id: str, unit: str, decimals: int, shared: bool = False) -> str:
    has_unit = bool(str(unit or "").strip())
    modifier = " object-detail-material-input--required" if field == "required_material" else " object-detail-material-input--bare"
    unit_html = (
        f'<span class="object-detail-material-input-unit">{_escape(unit)}</span>'
        if has_unit else ""
    )
    display_value = "shared" if shared and value == 0 else _material_quantity_text(value, decimals=decimals)
    if line_id:
        cell = _input_html(display_value, "number", field, line_id, original_value=value)
        if shared:
            cell = cell.replace('role="textbox"', 'data-shared-zero="true" role="textbox"')
    else:
        cell = f'<span class="object-detail-cell-input object-detail-cell-input--number">{_escape(display_value)}</span>'
    return (
        f'<span class="object-detail-material-input{modifier}" data-unit="{_escape(unit) if unit else ""}" '
        f'data-quantity-decimals="{decimals}">'
        + cell + unit_html + "</span>"
    )


def _purchase_unit_html(value: object) -> str:
    """Keep a sheet type and its dimensions legible within a compact column."""
    text = str(value or "").strip()
    purchase_kind, separator, dimensions = text.partition(" ")
    if purchase_kind.lower() in {"sheet", "roll", "bar"} and separator and dimensions.strip():
        return (
            '<span class="object-detail-purchase-unit">'
            f'<span class="object-detail-purchase-unit-kind">{_escape(purchase_kind)}</span>'
            f'<span class="object-detail-purchase-unit-dimensions">{_escape(dimensions.strip())}</span>'
            "</span>"
        )
    return _escape(value)


def _unit_price_input_html(row, *, field='unit_price', unit='', area=None):
    line_id = str(row.get('unit_price_line_id') or '')
    if not line_id:
        return f'<span class="object-detail-unit-price">{_money(row.get("purchase_unit_cost"))}</span>'
    edited = ' data-unit-price-edited' if row.get('unit_price_is_manual') else ''
    modifier = 'required' if unit else 'bare'
    area_attr = f' data-coating-area="{_escape(area)}"' if area is not None else ''
    return (f'<span class="object-detail-material-input object-detail-material-input--{modifier}" data-quantity-decimals="0"{edited}{area_attr}>'
            + _input_html(_money(row.get('purchase_unit_cost'), cents=True), 'money', field, line_id,
                          original_value=row.get('purchase_unit_cost'))
            + (f'<span class="object-detail-material-input-unit">{_escape(unit)}</span>' if unit else '') + '</span>')


def _source_marker(value: object) -> str:
    source = str(value or "").upper()
    return (
        f'<span class="object-detail-material-source" data-source="{_escape(source)}">{_escape(source)}</span>'
        if source in {"C", "I", "A"} else ""
    )


def _material_name_html(row, title=""):
    name = f'<span class="object-detail-material-name"{title}>{_escape(row.get("item"))}</span>'
    group = row.get('sheet_scope') or row.get('purchase_scope')
    if not group:
        return _source_marker(row.get('price_source')) + name
    key = ('__sheet_scope__:' if row.get('sheet_scope') else '__purchase_scope__:') + group['id']
    excluded = bool(row.get('purchase_excluded'))
    icon = ('<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        + ('<path d="M3 3v4h4M3.4 6.5A5 5 0 1 1 3.5 11"/>' if excluded else '<path d="m4 4 8 8M12 4l-8 8"/>') + '</svg>')
    pencil = (f'<button type="button" class="object-detail-sheet-action" data-sheet-edit="{_escape(key)}" '
        f'aria-label="Edit {_escape(row.get("item"))}"' + (' disabled' if excluded else '') + '>✎</button>') if row.get('sheet_scope') else ''
    actions = ('<span class="object-detail-sheet-actions">' + pencil
        + f'<button type="button" class="object-detail-sheet-action" data-sheet-exclude="{_escape(key)}" '
        f'aria-label="{"Restore" if excluded else "Exclude"} purchase {_escape(row.get("item"))}" '
        f'aria-pressed="{str(excluded).lower()}">{icon}</button></span>')
    return ((_source_marker(row.get('price_source')) or '<span aria-hidden="true"></span>') + '<span class="object-detail-sheet-label-wrap">' + actions
        + '<span class="object-detail-material-label">' + name
        + (f'<span class="object-detail-material-usage">{_escape(row.get("material_usage"))}</span>' if row.get("material_usage") else "") + '</span></span>')


def _row_values(section: dict[str, object], row: dict[str, object]) -> list[str]:
    """Map normalized estimate rows to visible table cells."""
    columns = section["columns"]
    if section.get("readonly") and section.get("column_fields"):
        return [_escape(row.get(field)) for field in section["column_fields"]]
    if tuple(columns) == MATERIAL_PURCHASE_COLUMNS:
        if row.get("locked"):
            percent = _number_text(row.get("policy_percent"))
            basis = "coating materials" if row.get("policy_basis") == "coatings" else "primary materials"
            return [
                _material_name_html(row),
                _escape(row.get('policy_description') or (f"{percent}% of {basis}" if percent else "Formula")),
                _escape("Formula"),
                _escape("—"),
                _escape("—"),
                f'<span class="object-detail-row-cost">{_money(row.get("total"))}</span>',
            ]
        required_unit = str(row.get("required_material_unit") or "")
        required_value = row.get("required_material_value")
        purchase_unit = str(row.get("purchase_unit") or "")
        display_unit = "" if required_unit == purchase_unit and required_unit in {"piece", "set"} else required_unit
        name = row.get("item")
        reference_name = row.get("material_reference_name")
        title = f' title="{_escape(reference_name)}"' if reference_name and reference_name != name else ""
        if row.get("unit_price_display") == "Variable":
            pieces = (
                f'<span data-finished-quantity="pieces">{_escape(_quantity(required_value))}'
                f'&nbsp;{"piece" if required_value == 1 else "pieces"}</span>'
                if required_value is not None else "—"
            )
            return [
                _source_marker(row.get("price_source")) + f'<span class="object-detail-material-name">{_escape(name)}</span>',
                pieces,
                _escape(purchase_unit), _unit_price_input_html(row) if row.get('unit_price_line_id') else '<span class="object-detail-unit-price">Variable</span>',
                f'<span data-finished-quantity="sets">{_escape(_quantity(row.get("purchase_quantity_value")))}</span>',
                f'<span class="object-detail-row-cost">{_money(row.get("total"))}</span>',
            ]
        return [
            _material_name_html(row, title),
            _material_input_html(value=required_value, field="required_material", line_id=str(row.get("required_material_line_id") or ""), unit=display_unit,
                                 decimals=_material_quantity_decimals(required_unit)),
            _purchase_unit_html(row.get("purchase_unit")),
            _unit_price_input_html(row),
            _material_input_html(value=row.get("purchase_quantity_value"), field="purchase_quantity",
                                 line_id=str(row.get("purchase_quantity_line_id") or ""), unit="",
                                 shared=row.get('purchase_kind') == 'sheet'
                                     and bool(required_value) and not row.get('purchase_is_manual') and not row.get('purchase_excluded'),
                                 decimals=_material_quantity_decimals(row.get("purchase_quantity_unit") or purchase_unit,
                                                                      purchase_kind=row.get("purchase_kind") or "")),
            f'<span class="object-detail-row-cost">{_money(row.get("excluded_display_total") if row.get("purchase_excluded") else row.get("total"))}</span>',
        ]
    if columns[0] == "Work":
        return [
            _escape(row.get("work")),
            _escape(row.get("role")),
            _input_html(_number_text(row.get("hours")), "number", "hours"),
            _input_html(_money(row.get("rate")), "money", "rate"),
            f'<span class="object-detail-row-cost">{_money(row.get("cost"))}</span>',
        ]
    if len(columns) == 4:
        monthly_cost_display = row.get("monthly_cost_display")
        monthly_cost_value = (
            _escape(monthly_cost_display)
            if monthly_cost_display
            else _money(row.get("monthly_cost"))
        )
        monthly_cost_kind = "percent" if monthly_cost_display else "money"
        if section.get("readonly"):
            return [_escape(row.get("item")), monthly_cost_value,
                    _escape(row.get("allocation")),
                    f'<span class="object-detail-row-cost">{_money(row.get("cost"))}</span>']
        return [
            _escape(row.get("item")),
            _input_html(monthly_cost_value, monthly_cost_kind, "monthly_cost"),
            _input_html(row.get("allocation"), "text", "allocation_basis"),
            f'<span class="object-detail-row-cost">{_money(row.get("cost"))}</span>',
        ]
    if row.get("locked"):
        percent = _number_text(row.get("policy_percent"))
        return [
            _escape(row.get("item")),
            _escape(row.get("unit")),
            _escape("—"),
            _escape(f"{percent}%" if percent else ""),
            f'<span class="object-detail-row-cost">{_money(row.get("cost"))}</span>',
        ]
    source_marker = _source_marker(row.get("price_source"))
    allocation = row.get("material_plan_allocation")
    if isinstance(allocation, dict):
        purchase = f"{_number_text(allocation.get('purchase_quantity'))} {allocation.get('purchase_unit') or 'purchase unit'}"
        return [
            _escape(row.get("item")),
            _escape("Project allocation"),
            _escape(purchase),
            _escape(_money(allocation.get("price_per_purchase_unit"))) + source_marker,
            f'<span class="object-detail-row-cost">{_money(row.get("cost"))}</span>',
        ]
    unit_cost = _input_html(_money(row.get("unit_cost")), "money", "unit_cost") + source_marker
    return [
        _escape(row.get("item")),
        _escape(row.get("unit")),
        _input_html(_number_text(row.get("qty")), "number", "quantity"),
        unit_cost,
        f'<span class="object-detail-row-cost">{_money(row.get("cost"))}</span>',
    ]


def _group_summary_value(column: str, group_rows: list[dict[str, object]]) -> str:
    reserves = bool(group_rows) and all(row.get("reserve_percent") not in (None, "") for row in group_rows)
    if column == "Allocation":
        if reserves:
            return "Formula"
        values = list(dict.fromkeys(str(row.get("allocation") or "") for row in group_rows))
        return _escape(values[0]) if len(values) == 1 else "—"
    if column == "Monthly cost" and reserves:
        return "—"
    if column in {"Qty", "Hours"}:
        key = "qty" if column == "Qty" else "hours"
        values = []
        for row in group_rows:
            try:
                number = float(row.get(key) or 0)
            except (TypeError, ValueError):
                number = 0
            values.append(number if math.isfinite(number) else 0)
        return _number_text(sum(values))
    if column in {"Cost", "Monthly cost"}:
        key = "monthly_cost" if column == "Monthly cost" else "cost"
        values = []
        for row in group_rows:
            try:
                number = float(row.get(key) or 0)
            except (TypeError, ValueError):
                number = 0
            values.append(number if math.isfinite(number) else 0)
        return _money(sum(values))
    return ""


def _material_preview(row: dict[str, object]) -> dict[str, object]:
    result = {key: row[key] for key in (
        "total", "required_material_value", "required_material_unit", "required_material_line_id",
        "purchase_quantity_value", "purchase_quantity_line_id", "purchase_kind",
        "purchase_is_manual", "prior_required", "prior_purchase_quantity", "purchase_unit_cost", "stock_coverage",
        "unit_price_line_id", "unit_price_is_manual",
        "stock_cuts", "stock_kerf_mm",
        "unit_price_display", "pieces_per_set",
        "sheet_cost_pool", "sheet_scope", "purchase_scope", "scoped_purchase", "sheet_stock_key", "sheet_parent_quantity", "sheet_scope_quantity",
        "purchase_excluded", "excluded_display_total", "material_usage", "material_class",
        "is_coating", "locked", "sheet_processing_service", "policy_percent", "policy_basis", "policy_description", "coating_recipe", "policy_rate", "item",
    ) if key in row}
    if result.get('sheet_scope'):
        result['sheet_scope'] = {key: result['sheet_scope'].get(key) for key in
                                 ('id', 'choice', 'source_choice', 'thickness_mm', 'front', 'options')}
    if result.get('purchase_scope'):
        result['purchase_scope'] = {'id': result['purchase_scope']['id']}
    return result


def material_preview_rows(data: dict[str, object]) -> list[dict[str, object]]:
    return [_material_preview(row) for section in data["sections"] if section["key"] == "material"
            for row in section["rows"]]


def front_panels_html(groups) -> str:
    controls = []
    for group in groups or ():
        label = "Visible panels"
        if len(groups) > 1:
            label += f" · {group.get('thickness_mm') or '—'} mm"
        options = group["options"] if any(option["value"] == group.get("source_choice")
                                          for option in group["options"]) else [
            {"value": "source", "label": group["source_name"]}, *group["options"],
        ]
        option_html = "".join(
            f'<option value="{_escape(option["value"])}"'
            + (' selected' if option["value"] == group["choice"] else '')
            + f'>{_escape(option["label"])}</option>' for option in options
        )
        # Overlay the real option labels in a hidden intrinsic grid. The browser
        # measures the widest rendered text, including the source alternative.
        sizes = "".join(
            f'<span class="object-detail-front-panels-size" aria-hidden="true">{_escape(option["label"])}</span>'
            for option in options
        )
        controls.append(
            '<label class="object-detail-front-panels-control">'
            f'<span>{_escape(label)}</span>'
            f'<span class="object-detail-front-panels-picker">{sizes}'
            f'<select aria-label="{_escape(label)}" data-front-panels '
            f'data-field="front_material" data-line-id="__front_panels__:{_escape(group["id"])}" '
            f'data-original-value="{_escape(group["choice"])}">{option_html}</select></span></label>'
        )
    return '<div class="object-detail-front-panels">' + ''.join(controls) + '</div>' if controls else ''


def material_rows_html(rows) -> str:
    return table_rows_html({"columns": MATERIAL_PURCHASE_COLUMNS, "rows": rows})


def table_rows_html(section) -> str:
    """Shared server-authored rows for initial tables and their edit receipts."""
    material = tuple(section["columns"]) == MATERIAL_PURCHASE_COLUMNS
    def attributes(row):
        if material:
            return 'data-section="materials" ' + f'data-material-group="{material_group_key(row)}" ' + f'data-purchase-excluded="{str(bool(row.get("purchase_excluded"))).lower()}" ' + f'data-material-preview="{_escape(json.dumps(_material_preview(row)))}"'
        return f'data-section="{_escape(section["key"])}" data-row-key="{_escape(row["row_key"])}"'
    return ''.join(
        f'<div class="object-detail-table-row" {attributes(row)}>'
        + ''.join(f'<div class="object-detail-table-cell">{value.replace('contenteditable="true"', 'contenteditable="false" aria-disabled="true"') if material and row.get('purchase_excluded') else value}</div>' for value in _row_values(section, row))
        + '</div>' for row in section["rows"]
    )



def _material_groups_html(section, header):
    grouped = material_group_rows(section["rows"])
    result = [f'<div class="object-detail-table-head-row object-detail-material-column-headings">{header}</div>']
    for key, title in MATERIAL_GROUPS:
        rows = grouped[key]
        if key in {"fronts", "plinth"} and not rows:
            continue
        controls = ""
        hidden = " hidden" if not rows and not controls else ""
        total = material_group_total(rows)
        result.append(
            f'<details class="object-detail-material-group" data-material-group-key="{key}"{hidden}>'
            '<summary class="object-detail-material-group-summary object-detail-table-head-row object-detail-cost-summary">'
            f'<div class="object-detail-table-cell object-detail-cost-title">{_escape(title)}</div>'
            '<div class="object-detail-table-cell object-detail-cost-total">'
            f'<span class="object-detail-cost-value" data-material-group-cost="{total if total is not None else ''}" data-material-group-total="{key}">{_money(total)}</span>'
            '</div></summary>'
            f'<div class="object-detail-material-group-body" data-material-group-body="{key}">'
            f'{controls}'
            f'{table_rows_html({**section, "rows": rows})}</div></details>'
        )
    catalog = section.get('additional_catalog')
    attrs = f' data-additional-catalog="{_escape(json.dumps(catalog))}"' if catalog else ''
    return ''.join(result) + f'<button type="button" class="object-detail-extra-placeholder" data-add-material{attrs}>Add Material</button>'


def _table_html(section: dict[str, object], *, collapse_title: str | None = None) -> str:
    """Render a grouped cost table from normalized estimate rows."""
    columns = section["columns"]
    rows = section["rows"]
    column_count = len(columns)
    section_key = str(section.get("key") or _slug(section.get("title")))
    table_class = f"object-detail-table object-detail-table--cols-{column_count}"
    material_table = tuple(columns) == MATERIAL_PURCHASE_COLUMNS
    header_cells = []
    known_totals = [float(row['total']) for row in rows
                    if isinstance(row.get('total'), (int, float)) and math.isfinite(row['total'])]
    subtotal = sum(known_totals) if known_totals or not rows else None
    if section_key == 'overhead':
        subtotal = section['metrics'][0][1]
    for index, column in enumerate(columns):
        label = _escape(column)
        if collapse_title and index == 0:
            label = ''
        if material_table and column in {"Purchase unit", "Unit price"}:
            label = f'<span>{label.replace(" ", "<br> ", 1)}</span>'
        header_cells.append(f'<div class="object-detail-table-head">{label}</div>')
    header = "".join(header_cells)

    body_parts: list[str] = []
    if material_table or section.get("flat"):
        if not (material_table and collapse_title):
            body_parts.append(table_rows_html(section))
        if collapse_title:
            return (
                f'<details class="{table_class} object-detail-cost-band object-detail-materials-band" '
                f'data-section="{_escape(section_key)}">'
                '<summary class="object-detail-table-head-row object-detail-cost-summary object-detail-band-summary">'
                f'<div class="object-detail-table-head object-detail-cost-title">{_escape(collapse_title)}</div>'
                '<div class="object-detail-table-head object-detail-cost-total">'
                f'<span class="object-detail-cost-value" data-material-section-total>{_money(subtotal)}</span></div></summary>'
                '<div class="object-detail-cost-body">'
                + (_material_groups_html(section, header) if material_table else (
                    front_panels_html(section.get("front_panels"))
                    + f'<div class="object-detail-table-head-row">{header}</div>' + "".join(body_parts)))
                + '</div></details>'
            )
        reference_attr = f' data-reference-table="{_escape(section_key)}"' if section.get("flat") else ''
        return (
            f'<div class="{table_class}" data-section="{_escape(section_key)}"{reference_attr}>'
            f'<div class="object-detail-table-head-row">{header}</div>'
            f'{"".join(body_parts)}'
            '</div>'
        )
    if collapse_title:
        body_parts.append(f'<div class="object-detail-table-head-row object-detail-overhead-column-headings">{header}</div>')
    grouped_rows: dict[object, list[dict[str, object]]] = {}
    for row in rows:
        grouped_rows.setdefault(row.get("group"), []).append(row)

    for group, group_rows in grouped_rows.items():
        leaf = len(group_rows) == 1
        tag, heading = ('div', 'div') if leaf else ('details', 'summary')
        summary_cells = ['<span class="object-detail-group-title">' + _escape(group) + "</span>"]
        for column in columns[1:]:
            value = _group_summary_value(column, group_rows)
            group_column = {'Monthly cost': 'monthly', 'Allocation': 'allocation', 'Cost': 'cost'}.get(column, '')
            summary_cells.append(f'<span class="object-detail-group-total" data-overhead-group-column="{group_column}">{value}</span>')

        body_parts.append(
            f'<{tag} class="object-detail-group' + (' object-detail-group--leaf' if leaf else '') + '">'
            f'<{heading} class="object-detail-group-summary">'
            + "".join(summary_cells)
            + f'</{heading}>' + ('<div hidden>' if leaf else '')
        )
        for row in group_rows:
            values = _row_values(section, row)
            policy_percent = row.get("policy_percent") if row.get("locked") else ""
            policy_percent_attr = html.escape(str(policy_percent or ""), quote=True)
            overhead_attrs = (
                f' data-overhead-monthly="{html.escape(str(row.get("monthly_amount", "")), quote=True)}"'
                f' data-overhead-percent="{html.escape(str(row.get("reserve_percent", "")), quote=True)}"'
                f' data-overhead-cost="{html.escape(str(row.get("cost", "")), quote=True)}"'
                if section_key == "overhead" else ""
            )
            body_parts.append(
                '<div class="object-detail-table-row" '
                f'data-line-id="{_escape(row.get("line_id"))}" '
                f'data-section="{_escape(section_key)}" '
                f'data-policy-percent="{policy_percent_attr}"{overhead_attrs}>'
                + "".join(f'<div class="object-detail-table-cell">{value}</div>' for value in values)
                + "</div>"
            )
        body_parts.append(('</div>' if leaf else '') + f'</{tag}>')

    body = "".join(body_parts)
    if collapse_title:
        return (
            f'<details class="{table_class} object-detail-cost-band object-detail-overhead-band" '
            f'data-section="{_escape(section_key)}">'
            '<summary class="object-detail-table-head-row object-detail-cost-summary object-detail-band-summary">'
            f'<div class="object-detail-table-head object-detail-cost-title">{_escape(collapse_title)}</div>'
            '<div class="object-detail-table-head object-detail-cost-total object-detail-section-metric" data-metric="cost">'
            f'<span class="object-detail-cost-value object-detail-section-value">{_money(subtotal)}</span></div></summary>'
            f'<div class="object-detail-cost-body">{body}</div></details>'
        )
    return (
        f'<div class="{table_class}" data-section="{_escape(section_key)}">'
        f'<div class="object-detail-table-head-row">{header}</div>'
        f'{body}'
        '</div>'
    )


def coating_table_section(audit) -> dict:
    return {"key": "coating", "readonly": True, "flat": True,
            "columns": ("Finish", "Coated area", "Time norm", "Hourly rate"),
            "column_fields": ("finish", "area", "norm", "rate"),
            "rows": [{"row_key": batch["finish"], "finish": batch["label"],
                      "area": f'{_number_text(round(batch["area_m2"], 2))} m²',
                      "norm": f'{_number_text(batch["minutes_per_m2"])} min/m²',
                      "rate": f'{_money((audit or {}).get("hourly_rate", 100))}/h'}
                     for batch in (audit or {}).get("batches", [])]}


def work_detail_rows_html(rows) -> str:
    return ''.join(f'<li class="object-detail-table-cell" data-row-key="{_escape(row["row_key"])}">{_escape(row["text"])}</li>' for row in rows)


def work_details_html(rows, *, key=None) -> str:
    if not rows and key is None:
        return ''
    attr = f' data-reference-list="{_escape(key)}"' if key else ''
    return f'<ul class="object-detail-reference-list"{attr}>' + work_detail_rows_html(rows) + '</ul>'


def solid_wood_detail_rows(audit):
    if not audit or not audit.get('parts'):
        return []
    rows = [{'row_key': f"solid:{i}", 'text': f"{row['label']} · {float(row['planned_minutes']):.1f} min"}
            for i, row in enumerate(audit.get('operations', ()))]
    if rows:
        rows.append({'row_key': 'solid:allowance', 'text': 'Planning allowance ×1.25 included; coating preparation counted separately'})
    labels = {'solid_wood_geometry_unresolved': 'Review solid wood geometry',
              'solid_wood_special_geometry': 'Special contours or cutouts require review',
              'solid_wood_external_route': 'External solid wood machining requires a quote'}
    return rows + [{'row_key': f'solid:issue:{i}', 'text': labels[row['issue']]}
                   for i, row in enumerate(audit.get('issues', ()))]


def coating_detail_rows(audit):
    rows = [{"row_key": row['row_key'], "text":
             f'{row["finish"]} · {row["area"]}' +
             ('' if batch.get('route') in {'not_in_house', 'subcontractor'} else
              f' · {row["norm"]} · {row["rate"]}' + (' · Batch preparation included' if batch.get('batch_m2') else ''))}
            for row, batch in zip(coating_table_section(audit)['rows'], (audit or {}).get('batches', []))]
    rows += [{'row_key': f"solid-finish:{op['operation']}",
              'text': f"{op['label']} · Included in finish recipe"}
             for op in (audit or {}).get('preparation_operations', ())]
    return rows


def coating_details_html(audit) -> str:
    return work_details_html(coating_detail_rows(audit), key='coating')


def _section_html(section: dict[str, object]) -> str:
    """Render one cost section with metrics and a grouped table."""
    if tuple(section['columns']) == MATERIAL_PURCHASE_COLUMNS:
        return (
            '<section class="object-detail-section object-detail-section--cols-6" data-section="material">'
            + _table_html(section, collapse_title=str(section['title'])) + '</section>'
        )
    if section.get('key') == 'overhead':
        return (
            '<section class="object-detail-section object-detail-section--cols-4" data-section="overhead">'
            + _table_html(section, collapse_title=str(section['title']))
            + '<div hidden>' + ''.join(_metric_html(label, value) for label, value in section['metrics'][1:])
            + '</div></section>'
        )
    metrics = "".join(_metric_html(label, value) for label, value in section["metrics"])
    column_count = len(section["columns"])
    metric_offset = ""
    if column_count == 5 and len(section["metrics"]) == 3:
        metric_offset = '<div class="object-detail-section-metric-spacer"></div>'

    return (
        f'<section class="object-detail-section object-detail-section--cols-{column_count}" '
        f'data-section="{_escape(section.get("key") or _slug(section["title"]))}">'
        '<div class="object-detail-section-header">'
        f'<div class="object-detail-section-title">{_escape(section["title"])}</div>'
        f'{metric_offset}{metrics}'
        '</div>'
        f'{_table_html(section)}'
        '</section>'
    )


def _final_html(data: dict[str, object]) -> str:
    """Render final self-cost block."""
    summary = data["self_cost"]
    quantity = float(data.get("quantity") or 1)
    net = summary.get("batch_excl_vat")
    if net is None and summary["excl_vat"] is not None:
        net = round(float(summary["excl_vat"]) * quantity, 2)
    vat = None if net is None else round(float(net) * float(summary.get("vat_percent", 18)) / 100, 2)
    total = None if net is None else round(float(net) + vat, 2)
    return (
        f'<div class="object-detail-final" data-vat-percent="{_escape(summary.get("vat_percent", 18))}" '
        f'data-full-cost="{str(data.get("cost_policy") == "object_costs_v3_1").lower()}" '
        f'data-base-cost="{_escape(summary["excl_vat"])}" data-base-batch-cost="{_escape(net)}">'
        '<div class="object-detail-final-title">Self Cost (SC)</div>'
        '<div class="object-detail-final-metric">'
        '<div class="object-detail-final-label">Excl. VAT</div>'
        f'<div class="object-detail-final-value" data-final="excl_vat">{_money(net)}</div>'
        '</div>'
        '<div class="object-detail-final-metric">'
        f'<div class="object-detail-final-label">VAT {_escape(_number_text(summary.get("vat_percent", 18)))}%</div>'
        f'<div class="object-detail-final-value" data-final="vat">{_money(vat)}</div>'
        '</div>'
        '<div class="object-detail-final-metric">'
        '<div class="object-detail-final-label">Total</div>'
        f'<div class="object-detail-final-value object-detail-final-total" data-final="total">{_money(total)}</div>'
        '</div>'
        '</div>'
    )


def overhead_section_html(result: dict[str, object]) -> str:
    """Restore the existing Overhead table, with Profile-owned inputs."""
    rows = []
    for line in result.get("lines", []):
        raw = line.get("raw_agent_json") or {}
        percent = raw.get("percent")
        rows.append({
            "group": line["group_name"], "line_id": line["line_id"],
            "item": line["item_name"], "monthly_cost": line["monthly_cost"],
            "monthly_cost_display": f"{_number_text(percent)}%" if percent is not None else None,
            "allocation": line["allocation_basis"], "cost": line["cost"],
            "monthly_amount": line["monthly_cost"] if percent is None else "",
            "reserve_percent": percent if percent is not None else "",
        })
    messages = {
        "loading": "Preparing Overhead…", "pending_labor": "Waiting for Labor hours",
        "missing_capacity": "Company production capacity is not configured",
        "invalid_basis": "Overhead needs valid labor and material amounts",
        "read_failed": "Overhead could not be loaded. Reopen this object to retry",
    }
    ready = result.get("status") == "ready"
    section = {
        "key": "overhead", "title": "Overhead", "readonly": True,
        "columns": ["Group", "Monthly cost", "Allocation", "Cost"], "rows": rows,
        "metrics": [("Cost", result.get("cost") if ready else "—"),
                    ("VAT", result.get("vat") if ready else "—"),
                    ("Total", result.get("total") if ready else "—")],
    }
    message = messages.get(result.get("status"))
    return (
        f'<div data-overhead-summary data-overhead-ready="{str(ready).lower()}"'
        f' data-overhead-status="{_escape(result.get("status", "loading"))}"'
        f' data-overhead-object-id="{_escape(result.get("object_id", ""))}"'
        f' data-overhead-estimate-id="{_escape(result.get("estimate_id", ""))}"'
        f' data-overhead-run-id="{_escape(result.get("run_id", ""))}"'
        f' data-overhead-capacity="{_escape(result.get("capacity_hours", ""))}"'
        f' data-overhead-labor-hours="{_escape(result.get("labor_hours", ""))}"'
        f' data-overhead-material-cost="{_escape(result.get("material_cost", ""))}"'
        f' data-overhead-vat="{_escape(result.get("vat_percent", 18))}">'
        + _section_html(section)
        + (f'<p class="object-detail-cnc-caption">{_escape(message)}</p>' if message else '') + '</div>'
    )


def _elements_table(rows, label, *, priced=False):
    if not rows:
        return '<p class="object-detail-elements-empty">No parts listed.</p>'
    body = []
    for row in rows:
        name = _escape(row.get("label"))
        size = _escape(row.get("size"))
        if "processing" in row:
            name = (f'<span class="object-detail-element-spec"><span>{name}</span>'
                    f'<small>{_escape(row.get("processing"))}</small></span>')
            thickness = _number_text(row.get("thickness_mm"))
            thickness_label = f"{thickness} mm" if thickness else "—"
            if thickness and row.get("thickness_estimated"):
                thickness_label += " (assumed)"
            size = (f'<span class="object-detail-element-spec"><span>{size}</span>'
                    f'<small>Thickness: {_escape(thickness_label)}</small></span>')
        cells = [name, size, _escape(_quantity(row.get("quantity")))]
        if priced:
            cells.extend(_money(row.get(key), cents=True) for key in ("unit_price", "total"))
        body.append(
            '<div class="object-detail-table-row" data-section="elements" role="row">'
            + "".join(f'<div class="object-detail-table-cell" role="cell">{cell}</div>' for cell in cells)
            + '</div>'
        )
    classes = "object-detail-table object-detail-elements-table" + (" object-detail-elements-table--priced" if priced else "")
    columns = ["Element", "Dimensions", "Quantity"] + (["Unit price", "Total"] if priced else [])
    headers = "".join(f'<div class="object-detail-table-head" role="columnheader">{column}</div>' for column in columns)
    return (
        f'<div class="{classes}" role="table" aria-label="{_escape(label)}">'
        f'<div class="object-detail-table-head-row" role="row">{headers}</div>'
        f'{"".join(body)}</div>'
    )


def _elements_html(groups: object, *, revision: object = None, object_id: object = None, assembly_details: str = "", include_controls=True) -> str:
    """Show the part tables inside independent Elements and block disclosures."""
    if not isinstance(groups, list):
        groups = []
    if not groups and not revision and not assembly_details:
        return ""
    sections = []
    for group in groups:
        label = group["label"]
        table = _elements_table(group["rows"], label or "Elements", priced=group.get("priced", False))
        if label:
            sections.append(
                '<details class="object-detail-element-group">'
                '<summary class="object-detail-disclosure-summary">'
                f'<span class="object-detail-disclosure-title">{_escape(label)}</span></summary>{table}</details>'
            )
        else:
            sections.append(table)
    controls = overlay_controls_html(revision, object_id) if include_controls else ''
    return (
        '<div class="object-detail-elements-section">'
        '<details class="object-detail-elements">'
        '<summary class="object-detail-section-title object-detail-disclosure-summary">'
        '<span class="object-detail-disclosure-title">Elements</span></summary>'
        f'<div class="object-detail-element-groups">{"".join(sections)}{assembly_details}</div>'
        f'</details>{controls}</div>'
    )


def overlay_controls_html(revision, object_id):
    return (
        f'<div class="object-detail-overlay-actions" data-overlay-revision="{_escape(revision)}" '
        f'data-overlay-object="{_escape(object_id)}">'
        + "".join(f'<a class="object-detail-overlay-button" data-overlay-layer="{layer}" '
                  'role="link" aria-disabled="true" target="_blank" rel="noopener noreferrer" '
                  f'title="Preparing {layer.title()} PDF">{layer.title()}</a>'
                  for layer in ("front", "block"))
        + '</div>'
    ) if revision else ""


def _footer_html(
    run_id: object,
    estimate_id: object,
    object_id: object,
    approved: bool = False,
) -> str:
    back_href = html.escape(public_workflow_url("objects", run_id=str(run_id or ""), estimate_id=str(estimate_id or "")), quote=True)
    # Opening/copying an action link must never approve through a GET request.
    # The normal click retains the existing approval bridge and its ACK path.
    approve_href = html.escape(public_workflow_url("object_detail", run_id=str(run_id or ""), estimate_id=str(estimate_id or ""), object_id=str(object_id or "")), quote=True)
    return (
        '<div class="object-detail-footer-actions">'
        f'<a class="object-detail-footer-button object-detail-footer-button--secondary" '
        'data-streamlit-bridge-key="object_detail_back_bridge" '
        f'href="{back_href}" target="_top">'
        'Back to Project'
        '</a>'
        '<button type="button" class="object-detail-footer-button object-detail-footer-button--secondary '
        'object-detail-material-save" disabled>Save Changes</button>'
        f'<a class="object-detail-footer-button object-detail-footer-button--primary'
        f'{" object-detail-approved" if approved else ""}" href="{approve_href}" '
        'data-streamlit-bridge-key="object_detail_approve_bridge" '
        f'target="_top" data-object-detail-approve="true" data-approved="{str(approved).lower()}" '
        + ('aria-disabled="true"' if approved else "") + f'>{"APPROVED" if approved else "APPROVE"}</a>'
        '</div>'
        '<p class="object-detail-material-edit-status" role="status" aria-live="polite"></p>'
    )


def hero_heading_html(data: dict[str, object]) -> str:
    """Render the Object Detail title and object facts without its preview."""
    return (
        '<div class="post-upload-shell object-detail-shell">'
        '<h1 class="post-upload-title object-detail-title workflow-title">'
        f'{_workflow_title_html("Object:")}'
        '<br>'
        f'<span class="object-detail-object-name">{_escape(object_display_name(data["name"]))}</span>'
        '</h1>'
        '<div class="object-detail-info-row" '
        f'data-run-id="{_escape(data.get("run_id") or "")}" '
        f'data-estimate-id="{_escape(data.get("estimate_id") or "")}" '
        f'data-object-key="{_escape(data.get("object_key") or "")}">'
        '<span class="object-detail-info-label">QTY:</span>'
        '<span class="object-detail-info-value object-detail-quantity-input" '
        'data-object-quantity-input="true" contenteditable="true" inputmode="decimal" '
        f'tabindex="0">{_escape(data["quantity"])}</span>'
        '</div>'
        '</div>'
    )


def hero_label_html() -> str:
    """Render the stable first-line Object label for the shared header row."""
    return (
        '<div class="post-upload-shell object-detail-shell">'
        '<h1 class="post-upload-title object-detail-title workflow-title">'
        f'{_workflow_title_html("Object:")}'
        '</h1>'
        '</div>'
    )


def hero_details_html(data: dict[str, object]) -> str:
    """Render the object-specific heading details below the shared header row."""
    return (
        '<div class="object-detail-details">'
        '<h1 class="post-upload-title object-detail-title object-detail-title--name">'
        f'<span class="object-detail-object-name">{_escape(object_display_name(data["name"]))}</span>'
        '</h1>'
        '<div class="object-detail-info-row" '
        f'data-run-id="{_escape(data.get("run_id") or "")}" '
        f'data-estimate-id="{_escape(data.get("estimate_id") or "")}" '
        f'data-object-key="{_escape(data.get("object_key") or "")}">'
        '<span class="object-detail-info-label">QTY</span>'
        '<span class="object-detail-info-value object-detail-quantity-input" '
        'data-object-quantity-input="true" contenteditable="true" inputmode="decimal" '
        f'tabindex="0">{_escape(_quantity(data["quantity"]))}</span>'
        '</div>'
        '</div>'
    )


def hero_preview_html(data: dict[str, object]) -> str:
    """Render the Object Detail source preview for the header row."""
    preview_url = str(data.get("preview_url") or "")
    return (
        '<div class="object-detail-preview-placeholder">'
        f'<img class="object-detail-preview-image" src="{_escape(preview_url)}" alt="Source preview">'
        '</div>'
        if preview_url
        else f'<div class="object-detail-preview-placeholder">{_escape(data["preview_label"])}</div>'
    )


def hero_html(data: dict[str, object]) -> str:
    """Render the legacy combined Object Detail hero/header block."""
    return (
        '<div class="post-upload-shell object-detail-shell">'
        '<div class="object-detail-hero">'
        f'<div>{hero_heading_html(data)}</div>'
        f'{hero_preview_html(data)}'
        '</div>'
        '</div>'
    )


def detail_sections_html(data: dict[str, object]) -> str:
    return "".join(_section_html(section) for section in data["sections"])


def detail_elements_html(groups: object, *, revision: object, object_id: object, assembly_details: str = "", include_controls=True) -> str:
    return _elements_html(groups, revision=revision, object_id=object_id, assembly_details=assembly_details, include_controls=include_controls)


def detail_header_html(
    data: dict[str, object], *, run_id: object, estimate_id: object, object_id: object,
) -> str:
    """Compose the approved header from the existing preview, editor and totals."""
    return (
        '<div class="object-detail-header-card">'
        + hero_preview_html(data) + hero_details_html(data) + _final_html(data)
        + '</div>'
        + _footer_html(run_id=run_id, estimate_id=estimate_id, object_id=object_id,
                       approved=bool(data.get("approved")))
    )


def detail_summary_html(
    data: dict[str, object], *, run_id: object, estimate_id: object, object_id: object,
) -> str:
    """Retain the terminal Privacy-clearance marker; totals/actions live above."""
    return '<div class="object-detail-page-end" aria-hidden="true"></div>'
