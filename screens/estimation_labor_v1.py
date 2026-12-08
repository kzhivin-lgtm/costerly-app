"""Sheet Processing comparison for the open Object Detail card."""

from html import escape
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import logging

import streamlit as st

from db.repositories import (
    fetch_company_overhead_settings, fetch_company_overhead_monthly,
    fetch_rfq_estimate_material_plan,
)
from db.supabase_client import get_supabase_client
from observability.runtime import report_runtime_failure
from screens.block_assembly import assembly_breakdown_html
from ui.object_detail_view import coating_details_html, work_details_html, detail_elements_html, overhead_section_html, _money as display_money
from use_cases.overhead_engine import estimate_object_overhead, with_production_capacity, format_labor_hours
from use_cases.block_assembly import calculate_block_assembly
from use_cases.block_assembly import partition_block_assembly
from use_cases.estimation_labor_v1 import (
    LAYOUT_VERSION, SPLIT_ROLES, build_sheet_layout, describe_layout_issues, sheet_layout_basis,
    labor_pay_metrics, sheet_pay_metrics, object_labor_metrics, load_object_labor,
    DISPLAY_HOURLY_RATE, DISPLAY_PAYROLL_SHARE,
    preparation_pay_metrics, labor_work_metrics,
)
from use_cases.estimation_parts_check_runtime import load_parts_check
from use_cases.machinery import load_sheet_processing_machinery
from use_cases.sheet_processing import calculate_sheet_processing


_LOG = logging.getLogger(__name__)


def _calculate(client, *, identity, parallel_reads=False, plan=None):
    return load_object_labor(client, identity=identity, parts_loader=load_parts_check,
                             plan_loader=fetch_rfq_estimate_material_plan,
                             machinery_loader=load_sheet_processing_machinery,
                             **({"parallel_reads": True, "plan": plan} if parallel_reads else {}))





def _money(amount):
    return display_money(amount)


def _sheets(quantity):
    return "—" if quantity is None else f"{quantity:.2f}".rstrip("0").rstrip(".")


def _comparison_table(rows):
    """Use the same table styling as the other Object Detail sections."""
    def cell(item):
        content = ""
        if item is not None:
            label, value, rate = item
            rate_html = f'<span class="object-detail-cnc-rate">{escape(rate)}</span>' if rate else ""
            content = (
                f'<span class="object-detail-cnc-label">{escape(label)}{rate_html}</span>'
                f'<span class="object-detail-cnc-value">{escape(value)}</span>'
            )
        return f'<div class="object-detail-table-cell" role="cell">{content}</div>'

    body = "".join(
        f'<div class="object-detail-table-row" role="row">{cell(inside)}{cell(outside)}</div>'
        for inside, outside in rows
    )
    return (
        '<div class="object-detail-table object-detail-table--cols-2" data-section="cnc" role="table">'
        '<div class="object-detail-table-head-row" role="row">'
        '<div class="object-detail-table-head" role="columnheader">In-house</div>'
        '<div class="object-detail-table-head" role="columnheader">Subcontractor</div>'
        '</div>' + body + '</div>'
    )


def _sheet_section(body, *, count_label="", metrics=None):
    counts = f'<span class="object-detail-cnc-count">{escape(count_label)}</span>' if count_label else ""
    return _cost_band('Sheet Processing', counts + body, metrics, key='sheet-processing')


_pay_metrics = labor_pay_metrics


_sheet_pay_metrics = sheet_pay_metrics


def _cost_band(title, body, metrics=None, *, key, open_by_default=False, editable=True, fixed_leaf=False, aggregate=False, cost_quantity=1, explicit_keys=(), detail_key=None, coating=None, has_details=None, edit_key=None, hidden=False, solid=None, subcontract=None, header_controls='', hourly_rate=DISPLAY_HOURLY_RATE, quantity_html=None, rate_html=None):
    is_row = key != 'labor'

    def metric(label, value, column, *, total=False):
        value = '—' if value is None else value
        css = 'object-detail-cost-total' if total else 'object-detail-cost-metric'
        cell = 'object-detail-table-cell' if is_row else 'object-detail-table-head'
        content = (f'<span class="object-detail-cost-value">{escape(str(value))}</span>' if is_row else
                   f'<span class="object-detail-cost-label">{label}</span>')
        if is_row and column == 'hours' and editable:
            original = f' data-original-value="{metrics["hours"]}"' if metrics is not None else ''
            displayed = value
            content = (
                '<div class="object-detail-material-input object-detail-material-input--required" data-unit="h" data-quantity-decimals="1">'
                '<div class="object-detail-cell-input object-detail-cell-input--number"'
                ' role="textbox" contenteditable="true" tabindex="0" inputmode="decimal"'
                f' aria-label="{escape(title)} hours" data-field="labor_hours" data-line-id="{edit_key or key}"'
                f'{original} data-placeholder="—">{displayed}</div>'
                '<span class="object-detail-material-input-unit">h</span></div>'
            )
        if is_row and column == 'hours' and quantity_html is not None:
            content = quantity_html
        if is_row and column == 'pay' and rate_html is not None:
            content = rate_html
        return f'<div class="{cell} {css}" data-labor-column="{column}">{content}</div>'

    value = metrics or {}
    supplier_only = subcontract is not None and is_row and not value.get('hours')
    fields = metric('Hours', format_labor_hours(value['hours']) if metrics and not supplier_only else None, 'hours')
    fields += '<div class="object-detail-labor-money-pair">'
    fields += metric('Labor<br>Pay', _money(None if supplier_only else value.get('pay')), 'pay')
    fields += metric('Taxes &amp;<br>Social +25%', _money(None if supplier_only else value.get('taxes')), 'taxes') + '</div>'
    displayed = value.get('total')
    if subcontract is not None:
        displayed = Decimal(str(displayed or 0)) + Decimal(str(subcontract))
    fields += metric('Total', _money(displayed), 'total', total=True)
    classes = 'object-detail-work-row' if is_row else 'object-detail-table object-detail-cost-band object-detail-labor-table'
    cell = 'object-detail-table-cell' if is_row else 'object-detail-table-head'
    row = 'object-detail-table-row' if is_row else 'object-detail-table-head-row'
    body_class = 'object-detail-work-body' if is_row else 'object-detail-labor-body'
    if not is_row:
        return (
            f'<details class="{classes}" data-cost-band="{key}"'
            f' data-cost-unknown="{str(metrics is None).lower()}"'
            f' data-cost-partial="{str(bool(value.get("partial"))).lower()}"'
            f' data-labor-total-hours="{value.get("hours", "")}"'
            f' data-labor-hourly-rate="{hourly_rate}"'
            f' data-labor-cost-quantity="{cost_quantity}"'
            f' data-labor-explicit-keys="{escape(json.dumps(list(explicit_keys)), quote=True)}"'
            f' data-labor-base-hours="{value.get("hours", "")}" data-labor-base-total="{value.get("total", "")}"'
            + (' open' if open_by_default else '') + '>'
            '<summary class="object-detail-table-head-row object-detail-cost-summary object-detail-band-summary">'
            f'<div class="{cell} object-detail-cost-title">{escape(title)}{header_controls}</div>'
            '<div class="object-detail-table-head object-detail-cost-hours" data-labor-column="hours">'
            '<span class="object-detail-labor-hours-value">'
            + (f'{format_labor_hours(value["hours"])} h' if metrics else '—')
            + '</span></div>'
            '<div class="object-detail-table-head object-detail-cost-total" data-labor-column="total">'
            f'<span class="object-detail-cost-value">{_money(displayed)}</span></div></summary>'
            f'<div class="{body_class}">'
            '<div class="object-detail-table-head-row object-detail-cost-summary object-detail-cost-column-headings">'
            f'<div class="object-detail-table-head"></div>{fields}</div>{body}</div></details>'
        )
    expandable = bool(body.strip()) if has_details is None else has_details
    tag, heading = ('details', 'summary') if expandable else ('div', 'div')
    leaf_class = ' object-detail-leaf-summary' if heading == 'div' else ''
    return (
        f'<{tag} class="{classes}" data-cost-band="{key}"'
        + (' hidden' if hidden else '')
        + (f' data-solid-batches="{escape(json.dumps(solid.get("quantity_batches", [])), quote=True)}"' if solid else '')
        + (f' data-coating-batches="{escape(json.dumps(coating.get("batches", [])), quote=True)}"' if coating else '')
        + (f' data-labor-hourly-rate="{hourly_rate}"' if key == "part-coating" else '')
        + (f' data-labor-detail="{detail_key}"' if detail_key else '')
        + (' data-labor-aggregate="true"' if aggregate else '')
        + (f' data-labor-fixed-hours="{value["hours"]}"' if fixed_leaf and metrics else '')
        + f' data-cost-unknown="{str(metrics is None).lower()}"'
        f' data-cost-partial="{str(bool(value.get("partial"))).lower()}"'
        + (' open' if open_by_default and tag == 'details' else '') + '>'
        f'<{heading} class="{row} object-detail-cost-summary{leaf_class}">'
        f'<div class="{cell} object-detail-cost-title">{escape(title)}{header_controls}</div>{fields}</{heading}>'
        + (f'<div class="{body_class}">{body}</div>' if body.strip() else '') + f'</{tag}>'
    )


def _joined_parts_html(joins):
    labels = {"carcass_side": "cabinet side"}
    entries = []
    for join in joins:
        _, block, role, _ = join["part_id"].rsplit(":", 3)
        if role in SPLIT_ROLES:
            continue
        name = f"{block} {labels.get(role, role.replace('_', ' '))}"
        quantity = join["part_count"]
        count = f"{quantity} × " if quantity > 1 else ""
        entries.append({"row_key": join["part_id"], "text": f"{count}{name}"})
    if not entries:
        return ""
    return "<p><strong>Visible parts with a joint</strong></p>" + work_details_html(entries)


def _supplier_stock_html(rows):
    if not rows:
        return ""
    entries = []
    for row in rows:
        length, width = row["size_mm"]
        stock = f"{row['material']} · {length:g} × {width:g} mm"
        rate = row["rate_ex_vat"]
        quantity = _sheets(row["sheets"])
        detail = f"{quantity} sheets · Quote needed"
        if rate is not None:
            detail = f"{quantity} × {_money(rate)}"
            if row["basis"] in {"stock_plus_straight_cut", "thickness_estimate", "format_estimate", "veneer_estimate"}:
                detail += " · Estimate"
        entries.append(
            f"<tr><td>{escape(stock)}</td><td>{escape(detail)}</td>"
            f"<td>{_money(row['bundle_ex_vat'])}</td></tr>"
        )
    return (
        '<details class="object-detail-table object-detail-cnc-breakdown" data-section="cnc">'
        '<summary class="object-detail-disclosure-summary"><span class="object-detail-disclosure-title">Subcontractor sheet rates</span></summary>'
        '<table><thead><tr><th scope="col">Stock</th><th scope="col">Sheets and rate</th>'
        '<th scope="col">Amount</th></tr></thead>'
        f"<tbody>{''.join(entries)}</tbody></table></details>"
    )


def _panel_saw_breakdown(panel_saw, *, tape_stock, tape_stock_complete, layout_complete):
    if not panel_saw:
        return ""
    edge = panel_saw["edging"]
    minutes = [("Layout preparation", panel_saw["preparation_minutes"]),
               ("Panel saw", sum(panel_saw["saw"].values())),
               ("Manual drilling", sum(panel_saw["drilling"].values())), (edge["method"], edge["minutes"])]
    rows = "".join(f"<tr><td>{escape(label)}</td><td>{value:.1f}</td></tr>" for label, value in minutes)
    notes = [edge["note"]] if edge["note"] else []
    if panel_saw["unplaced"]:
        notes.append(f"{panel_saw['unplaced']} blanks need a different sheet format")
    if panel_saw["geometry_review"]:
        notes.append("Review contours and cutouts before using the panel saw route")
    note_html = "".join(f'<p class="object-detail-cnc-caption">{escape(note)}</p>' for note in notes)
    stock = panel_saw["materials"]
    shares = sum(row["sheets"] for row in stock)
    labor = sum(round(cost) for cost in (panel_saw["preparation_cost"], panel_saw["operator_cost"], edge["cost"]))
    stock_cost = sum(row["stock_ex_vat"] or 0 for row in stock)
    total = labor + round(stock_cost) + round(tape_stock or 0)
    complete = (layout_complete and tape_stock_complete and not panel_saw["geometry_review"]
                and not panel_saw["unplaced"] and not edge.get("unestimated")
                and all(row["stock_ex_vat"] is not None for row in stock))
    return (
        '<details class="object-detail-table object-detail-cnc-breakdown" data-section="cnc">'
        '<summary class="object-detail-disclosure-summary"><span class="object-detail-disclosure-title">Panel saw and manual work</span></summary>'
        f'<p class="object-detail-cnc-caption">{_sheets(shares)} sheets · Labor {_money(labor)}'
        f' · Estimated cost {_estimate(total, complete)}</p>'
        '<table><thead><tr><th scope="col">Operation</th><th scope="col">Minutes</th></tr></thead>'
        f'<tbody>{rows}</tbody><tfoot><tr><th scope="row">Total</th>'
        f'<td>{panel_saw["minutes"]:.1f}</td></tr></tfoot></table>{note_html}</details>'
    )


def _cnc_time_breakdown(result, *, inline=False):
    work, issues = result['work'], result['issues']
    breakdown = (
        ("Setup", "setup_minutes"), ("Load sheets", "load_minutes"),
        ("Unload parts and scrap", "unload_minutes"), ("Clean table", "cleanup_minutes"),
        ("Cutting", "cut_minutes"), ("Moves", "move_minutes"), ("Drilling", "drilling_minutes"),
        ("Tool changes", "tool_change_minutes"),
    )
    minutes = "".join(
        f'<tr><td>{label}</td><td>{work[key]:.1f}</td></tr>' for label, key in breakdown
    )
    excluded = (
        '<p><strong>Excluded from this calculation</strong></p>'
        + work_details_html([{"row_key": str(index), "text": row['description']}
                             for index, row in enumerate(issues)])
    ) if issues else ""
    joined = _joined_parts_html(result["joined_parts"])
    body = (
        '<table><thead><tr><th scope="col">Operation</th><th scope="col">Minutes</th></tr></thead>'
        f'<tbody>{minutes}</tbody><tfoot><tr><th scope="row">Total</th>'
        f'<td>{work["machine_minutes"]:.1f}</td></tr></tfoot></table>{joined}{excluded}'
    )
    if inline:
        return '<div class="object-detail-table object-detail-cnc-breakdown" data-section="cnc">' + body + '</div>'
    return ('<details class="object-detail-table object-detail-cnc-breakdown" data-section="cnc">'
            '<summary class="object-detail-disclosure-summary"><span class="object-detail-disclosure-title">CNC time breakdown</span></summary>' + body + '</details>')


def _cnc_route_html(result, work):
    edge_source = result.get('edge_banding') or {}
    edge_applicable = any(edge_source.get(key) for key in ('metres', 'minutes', 'unestimated'))
    operations = (
        _cost_band('Operator', _cnc_time_breakdown(result, inline=True), work['cnc-operator'], key='cnc-operator')
        + _cost_band('File Preparation', '', work['file-preparation'], key='file-preparation')
        + (_cost_band('Edge Banding', '', work['edge-banding'], key='edge-banding')
           if edge_applicable or work['edge-banding'] is None or work['edge-banding']['hours'] is None or float(work['edge-banding']['hours']) != 0 else '')
    )
    # CNC is one read-only work aggregate, not another charge or editable key.
    body = _cost_band('CNC', operations, work['sheet-processing'], key='cnc',
                      editable=False, aggregate=True, detail_key='cnc')
    return body


def _route_controls(operation, selected, in_house_available):
    is_sheet = operation == "sheet-processing"
    name = "Sheet Processing" if is_sheet else "Part Coating"
    saved = f' data-sheet-route-saved="{selected}"' if is_sheet else ''
    # The existing guard selects data-route-saved before this editor is shown.
    # A checked HTML prop makes Streamlit/React restore it on every click.
    radios = []
    for value, label in (("in_house", "In-house"), ("subcontractor", "Subcontractor")):
        disabled = ' disabled data-route-unavailable="true"' if value == "in_house" and not in_house_available else ''
        radios.append(f'<label><input type="radio" name="{operation}-route" data-sheet-processing-route '
                      f'value="{value}"{disabled}> {label}</label> ')
    return (f'<div class="object-detail-sheet-route object-detail-sheet-editor" data-work-route="{operation}" data-route-saved="{selected}"{saved}'
            f' role="radiogroup" aria-label="{name} route">{"".join(radios)}'
            '<span class="object-detail-sheet-editor-actions" data-work-route-actions hidden>'
            '<button type="button" data-work-route-cancel>Cancel</button>'
            '<button type="button" data-work-route-done>Done</button></span></div>')


def _subcontracted_row(key, service):
    if not service:
        return ''
    value = service["amount"]
    original = '' if value is None else f' data-original-value="{value}"'
    return (
        '<div class="object-detail-table-row object-detail-cost-summary object-detail-subcontracted-row">'
        '<div class="object-detail-table-cell object-detail-cost-title">Subcontractor</div>'
        '<div class="object-detail-table-cell" data-labor-column="hours">—</div>'
        '<div class="object-detail-labor-money-pair"><div class="object-detail-table-cell">—</div>'
        '<div class="object-detail-table-cell">—</div></div>'
        '<div class="object-detail-table-cell object-detail-cost-total" data-labor-column="total">'
        '<div class="object-detail-material-input" data-quantity-decimals="0">'
        '<div class="object-detail-cell-input object-detail-cell-input--money" role="textbox" '
        'tabindex="0" inputmode="decimal" contenteditable="true" '
        f'aria-label="{escape(service["label"])} subcontractor total before VAT" '
        f'data-field="subcontractor_total" data-line-id="{key}"{original}>{display_money(value, cents=True)}</div>'
        '</div></div></div>'
    )


def _route_content_html(result, work=None, service=None):
    selected = result.get("selected_route", "in_house" if result.get("in_house_route", "cnc") else "subcontractor")
    controls = _route_controls("sheet-processing", selected, result.get("in_house_route", "cnc") is not None)
    if selected == "in_house":
        if result.get("in_house_route", "cnc") == "panel_saw":
            body = ''
        else:
            if work is None:
                work = labor_work_metrics({"status":"ready", "result":result})
            body = _cnc_route_html(result, work)
    else:
        external, edge = result["subcontractor"], result["edge_banding"]
        rows = ([("Stock and cutting", external["bundle_ex_vat"])] if external["materials"] else [])
        if external["machining_ex_vat"]:
            rows.append(("Drilling", external["machining_ex_vat"]))
        if edge["metres"]:
            rows.append(("Edge banding", edge["supplier_ex_vat"]))
        body = '<div class="object-detail-table object-detail-cnc-breakdown object-detail-sheet-supplier"><table><tbody>' + ''.join(
            f'<tr><td>{label}</td><td>{_money(amount)}</td></tr>' for label, amount in rows) + '</tbody></table>'
        body += '</div>'
    return '<div data-sheet-processing-content>' + controls + _subcontracted_row("sheet-processing", service) + body + '</div>'


def _comparison_html(result, *, elements_html='', metrics=None, work=None, service=None):
    physical = result["work"]
    count = f"{_sheets(physical.get('sheet_count', 0))} sheets, {physical['blank_count']} parts"
    body = _route_content_html(result, work=work, service=service)
    if not physical["blank_count"] and not result["issues"]:
        body = '<p class="object-detail-cnc-caption">No sheet processing for this object.</p>' + body
    metric = metrics if metrics is not None else _sheet_pay_metrics(result)
    html = _cost_band('Sheet Processing', '<span class="object-detail-cnc-count">' + count + '</span>' + body,
                      metric, key='sheet-processing', editable=False,
                      aggregate=True, subcontract=(service or {}).get("amount"))
    if result.get('selected_route') == 'subcontractor':
        html = html.replace('data-cost-band="sheet-processing"', 'data-cost-band="sheet-processing" data-sheet-external-hours="' + str(metric['hours'] if metric else 0) + '"', 1)
    return html


def _panel_saw_row_html(result, metrics):
    if result.get('in_house_route') == 'panel_saw' and result.get('selected_route') != 'subcontractor':
        return _cost_band('Panel Saw and Manual Work', '', metrics, key='panel-saw', edit_key='sheet-processing')
    return ''


def _estimate(value, complete):
    return _money(value)


_labor_pay_metrics = object_labor_metrics


def _preparation_html(state, *, quantity=1, overrides=None):
    checking, packing, total = preparation_pay_metrics(state, quantity=quantity, overrides=overrides)
    result = state.get('preparation') or {}
    interfaces = result.get('interfaces', ())
    checking_body = work_details_html([{'row_key': str(index), 'text': ' ↔ '.join(row['unit_ids']) +
        f' · {row["quantity"] if row["quantity"] is not None else "—"} × 30 min'} for index, row in enumerate(interfaces)])
    packing_body = work_details_html([{'row_key': row['id'], 'text': row['id'] + f' · {row["size"] or "—"} · '
        + str(row['quantity']) + f' × {row["minutes_per_unit"] if row["minutes_per_unit"] is not None else "—"} min'}
        for row in result.get('packing_units', ())])
    body = _cost_band('Trial Installation', '', checking, key='trial-fit')
    body += _cost_band('Packing', '', packing, key='packing')
    return _cost_band('Preparation and Packing', body, total, key='preparation-packing', editable=False, aggregate=True)


def _labor_html(state, *, elements=None, overlay_revision=None, object_id=None, quantity=1, overrides=None, services=None):
    services = services or {}
    sheet_service = services.get("sheet-processing")
    sheet_cost = (sheet_service or {}).get("amount")
    supplier_total = sum(Decimal(str(item["amount"])) for item in services.values() if item["amount"] is not None)
    work = labor_work_metrics(state, quantity=quantity, overrides=overrides)
    sheet_metrics, assembly_metrics, total = (work[key] for key in ('sheet-processing', 'block-assembly', 'labor'))
    elements_html = detail_elements_html(elements, revision=overlay_revision, object_id=object_id, include_controls=False)
    if state['status'] == 'ready':
        sheet = _comparison_html(state['result'], metrics=sheet_metrics, work=work, service=sheet_service)
        sheet += _panel_saw_row_html(state['result'], sheet_metrics)
    else:
        messages = {
            'preparing': 'Preparing Sheet Processing…', 'running': 'Waiting for Parts Check.',
            'waiting_for_materials': 'Waiting for the Material Plan.',
            'different_revision': 'Waiting for matching Parts Check and Materials.',
            'failed': 'Parts Check failed.', 'unavailable': 'Parts Check is unavailable for this object.',
            'read_failed': 'Sheet Processing could not be loaded.',
        }
        sheet = _sheet_section(f'<p class="object-detail-cnc-caption">{messages[state["status"]]}</p>',
                               metrics=sheet_metrics)
    sheet += '<div class="object-detail-cnc-elements">' + elements_html + '</div>'
    assembly = state.get('assembly')
    if assembly is not None:
        assembly, hardware = partition_block_assembly(assembly)
        assembly_body = assembly_breakdown_html(assembly, quantity=quantity, payroll_share=DISPLAY_PAYROLL_SHARE, inline=True, include_details=False,
                                                hourly_rate=state.get('labor_hourly_rate', DISPLAY_HOURLY_RATE))
        if not assembly['blocks']:
            assembly_body = '<p class="object-detail-cnc-caption">No assembly blocks in Parts Check.</p>'
    else:
        message = 'Preparing Assembly…' if state['status'] == 'preparing' else 'Assembly is unavailable.'
        assembly_body = f'<p class="object-detail-cnc-caption">{message}</p>'
    block_assembly = _cost_band('Block Assembly', assembly_body, assembly_metrics, key='assembly', edit_key='block-assembly')
    from screens.block_assembly import _OPERATIONS
    hardware_rows = [{'row_key': f'{block["block_id"]}:{op["operation"]}',
                      'text': f'{block["block_id"]} · {_OPERATIONS[op["operation"]]} · '
                              f'{op["quantity"] * quantity:g} × {op["minutes_per_unit"]} min · '
                              f'{Decimal(str(op["active_minutes"])) * Decimal(str(quantity)) * Decimal("1.25") / Decimal(".8"):g} planned min'}
                     for block in (hardware['blocks'] if state.get('assembly') is not None else ())
                     for op in block['operations']]
    hardware_html = _cost_band('Hardware Fitting', '',
                              work['hardware-fitting'], key='hardware-fitting')
    additional_rows = [{'row_key': str(index), 'text': f'{row["name"]} · {row["instance_ref"] or row["owner_id"] or ""} · '
                       f'{row["quantity"] * quantity:g} × {row["minutes_per_unit"]} min'}
                       for index, row in enumerate((state.get('additional_assembly') or {}).get('rows', ()))]
    additional = _cost_band('Additional Assembly', '', work['additional-assembly'], key='additional-assembly')
    solid = state.get('solid_wood')
    if solid and (solid.get('parts') or solid.get('operations') or 'solid-wood' in (overrides or {})):
        from ui.object_detail_view import solid_wood_detail_rows
        sheet += _cost_band('Solid Wood', '',
                            work['solid-wood'], key='solid-wood', solid=solid)
    body = (
        _cost_band('Part Production', sheet, work['part-production'], key='part-production', editable=False, aggregate=True, subcontract=sheet_cost)
        + _coating_row(state.get('coating'), work['part-coating'], services.get("part-coating"), hourly_rate=state.get('labor_hourly_rate',100))
        + _cost_band('Assembly', block_assembly + hardware_html + additional, work['assembly-stage'],
                     key='assembly-stage', editable=False, aggregate=True)
        + _preparation_html(state, quantity=quantity, overrides=overrides)
        + _cost_band('Additional Work', '', work.get('additional-work'), key='additional-work', has_details=False,
                     hidden='additional-work' not in (overrides or {}))
        + '<button type="button" class="object-detail-extra-placeholder" data-add-work>Add Work</button>'
    )
    from ui.object_detail_view import overlay_controls_html
    controls = overlay_controls_html(overlay_revision, object_id)
    controls += ('<div class="object-detail-work-cost-split" data-work-cost-split' + ('' if services else ' hidden') + '>'
                 '<span data-own-work-cost hidden>' + _money((total or {}).get("total")) + '</span>'
                 'Subcontractor <span data-external-work-cost>' + display_money(supplier_total if services else None, cents=True) + '</span></div>')
    return '<div class="object-detail-labor-band">' + _cost_band(
        'Labor', body, total, key='labor', cost_quantity=quantity, explicit_keys=(overrides or {}).keys(),
        subcontract=supplier_total if services else None, header_controls=controls,
        hourly_rate=state.get('labor_hourly_rate', DISPLAY_HOURLY_RATE)) + '</div>'


def coating_controls_html(audit, service):
    batches = (audit or {}).get("batches") or []
    if not batches:
        return ''
    selected = audit.get("route_choice") or ("subcontractor" if service else "in_house")
    own_available = audit.get("booth_availability") == "in_house" or all(batch["finish"] == "oil" for batch in batches)
    return (_route_controls("part-coating", selected, own_available)
            + _subcontracted_row("part-coating", service))


def _coating_row(audit, metrics, service=None, *, hourly_rate=100):
    batches = (audit or {}).get("batches") or []
    if service and batches and all(batch.get('route') in {'not_in_house', 'subcontractor'} for batch in batches):
        from ui.object_detail_view import _material_input_html, _unit_price_input_html
        area = sum(Decimal(str(batch['area_m2'])) for batch in batches)
        amount = service.get('amount')
        rate = Decimal(str(amount)) / area if amount is not None and area else None
        controls = ''
        if (audit or {}).get('booth_availability') == 'in_house':
            controls = f'<div data-coating-controls>{_route_controls("part-coating", "subcontractor", True)}</div>'
        return _cost_band('Part Coating', controls, metrics, key='part-coating', coating=audit,
            editable=False, has_details=bool(controls), subcontract=amount,
            header_controls='<span class="object-detail-cnc-count">Subcontractor</span>',
            quantity_html=_material_input_html(value=area, field='required_material', line_id='', unit='m²', decimals=1),
            rate_html=_unit_price_input_html({'unit_price_line_id':'part-coating', 'purchase_unit_cost':rate},
                                           field='subcontractor_unit_price', unit='/m²', area=area))
    body = f'<div data-coating-controls>{coating_controls_html(audit, service)}</div>'
    hidden = audit is not None and not (audit.get('parts') or batches or audit.get('partial') or audit.get('issues')
                                       or float((metrics or {}).get('total') or 0) > 0)
    return _cost_band('Part Coating', body, metrics, key='part-coating', coating=audit,
                      editable=not service or bool((metrics or {}).get("hours")),
                      has_details=bool(batches), hidden=hidden, subcontract=(service or {}).get("amount"), hourly_rate=hourly_rate)


def _coating_html(audit):
    return coating_details_html(audit)


def _overhead_html(state, *, identity, material_cost, material_partial=False, quantity=1, overrides=None):
    company_id, run_id, estimate_id, object_id = identity
    context = state.get("overhead_context", {"status": "read_failed"})
    overhead = {"status": context["status"], "object_id": object_id}
    if context["status"] == "ready":
        _, _, total = _labor_pay_metrics(state, quantity=quantity, overrides=overrides)
        overhead = estimate_object_overhead(
            company_id=company_id, estimate_id=estimate_id, object_id=object_id,
            settings=context["settings"], overhead_monthly=context["monthly"],
            labor_hours=total["hours"] if total else None,
            labor_cost=total["total"] if total else None, material_cost=material_cost,
            partial=material_partial or bool(total and total["partial"]),
        )
    return overhead_section_html({**overhead, "estimate_id": estimate_id, "run_id": run_id})


def _load_overhead_context(client, company_id, *, parallel_reads=False):
    """Read the existing company inputs within the existing parallel fragment."""
    if parallel_reads:
        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="approval-overhead-read") as pool:
            settings = pool.submit(fetch_company_overhead_settings, client, company_id)
            monthly = pool.submit(fetch_company_overhead_monthly, client, company_id)
            capacity = pool.submit(with_production_capacity, client, company_id, {})
            settings, monthly, capacity = settings.result(), monthly.result(), capacity.result()
        return {"status": "ready", "settings": {
            **(settings.iloc[0].to_dict() if not settings.empty else {}), **capacity},
            "monthly": monthly.iloc[0].to_dict() if not monthly.empty else {}}
    settings = fetch_company_overhead_settings(client, company_id)
    monthly = fetch_company_overhead_monthly(client, company_id)
    return {"status": "ready", "settings": with_production_capacity(client, company_id, settings.iloc[0].to_dict() if not settings.empty else {}),
            "monthly": monthly.iloc[0].to_dict() if not monthly.empty else {}}


@st.fragment(parallel=True)
def render_labor_v1(*, company_id, run_id, estimate_id, object_id, elements=None, overlay_revision=None,
                    quantity=1, overrides=None, material_cost=0, material_partial=False, coating=None, services=None, hourly_rate=None):
    identity = company_id, run_id, estimate_id, object_id
    cache = st.session_state.setdefault("labor_v1_comparisons", {})
    view = st.empty()
    overhead_view = st.empty()
    overhead_view.markdown(overhead_section_html({"status": "loading", "object_id": object_id}), unsafe_allow_html=True)
    state = cache.get(identity)
    if not state or "assembly" not in state or "preparation" not in state:
        view.markdown(
            _labor_html({'status': 'preparing'}, elements=elements, overlay_revision=overlay_revision,
                        object_id=object_id, quantity=quantity, overrides=overrides), unsafe_allow_html=True,
        )
        try:
            state = _calculate(get_supabase_client(), identity=identity) if run_id else {"status": "unavailable"}
        except Exception as exc:
            report_runtime_failure("cnc.calculate", exc, rfq_run_id=run_id, estimate_id=estimate_id, object_id=object_id)
            _LOG.exception("Could not calculate Labor V1 for estimate %s", estimate_id)
            state = {"status": "read_failed"}
        if state["status"] == "ready":
            cache[identity] = state
    if hourly_rate is not None:
        state = {**state, 'labor_hourly_rate': Decimal(str(hourly_rate))}
    if coating is not None:
        state = {**state, 'coating': coating}
    # Labor is visible before the separate company read. Loading Overhead must
    # not replace its input nodes or wait in the Materials/navigation path.
    view.markdown(_labor_html(state, elements=elements, overlay_revision=overlay_revision,
                             object_id=object_id, quantity=quantity, overrides=overrides, services=services), unsafe_allow_html=True)
    if "overhead_context" not in state:
        try:
            state["overhead_context"] = _load_overhead_context(get_supabase_client(), company_id)
        except Exception as exc:
            report_runtime_failure("overhead.load", exc, rfq_run_id=run_id,
                                   estimate_id=estimate_id, object_id=object_id)
            _LOG.exception("Could not load Overhead for estimate %s", estimate_id)
    overhead_view.markdown(_overhead_html(state, identity=identity, material_cost=material_cost,
                                         material_partial=material_partial, quantity=quantity,
                                         overrides=overrides), unsafe_allow_html=True)
