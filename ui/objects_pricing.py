from __future__ import annotations

from datetime import UTC, datetime
import html
import math
import hashlib
from use_cases.object_names import object_display_name as _object_display_name

from ui.workflow_links import public_workflow_url


def _escape(value: object) -> str:
    """Return escaped text and a dash for unavailable estimate values."""
    if value is None or value == "":
        return "—"
    return html.escape(str(value))


def _attribute(value: object) -> str:
    """Escape an HTML attribute without substituting a visible empty-state dash."""
    return html.escape(str(value or ""), quote=True)


def _money(value: object) -> str:
    """Format pricing values for the objects estimate table."""
    if value is None or value == "":
        return "—"
    if isinstance(value, float) and value != value:
        return "—"
    try:
        return f"₪{round(float(value)):,}".replace(",", "\u202f")
    except (TypeError, ValueError):
        return _escape(value)


def _number(value: object, default: float = 0) -> float:
    """Convert pricing values for lightweight UI calculations."""
    if value is None or value == "":
        return default
    if isinstance(value, float) and value != value:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _input_money(value: object) -> str:
    """Format editable pricing input values with a stable currency prefix."""
    if value is None or value == "":
        return "—"
    if isinstance(value, float) and value != value:
        return "—"
    try:
        return f"₪{round(float(value)):,}".replace(",", "\u202f")
    except (TypeError, ValueError):
        return _escape(value)


def _sale_input_html(value: object, *, overridden: bool = False, currency: bool = True, label: str | None = None,
                     disabled: bool = False, unit_suffix: str = "", display_value=None) -> str:
    proposed = value if display_value is None else display_value
    if disabled:
        input_value = "—"
    elif currency:
        input_value = _input_money(proposed)
    else:
        input_value = f'{int(value)}{unit_suffix}' if value is not None else ''
    editable_attr = '' if input_value == "—" else ' contenteditable="true" tabindex="0"'
    disabled_attr = ' aria-disabled="true"' if input_value == "—" else ' aria-disabled="false"'
    overridden_attr = ' data-pricing-overridden="true"' if overridden else ''
    label_attr = f' aria-label="{_attribute(label)}"' if label else ''
    raw_attr = f' data-price-value="{_attribute(value)}"' if value is not None and input_value != '—' else ''
    return (
        '<div class="objects-pricing-price-input" role="textbox" inputmode="numeric" '
        f'{editable_attr}{disabled_attr}{overridden_attr}{label_attr}{raw_attr}>{input_value}</div>'
    )


def _suggestion(value: object) -> str:
    """Keep existing allocation suggestions without the retired UI wording."""
    return _escape(str(value or "").replace("objects subtotal", "object prices"))


def _quantity(value: object) -> str:
    """Format quantities as whole units in the pricing table."""
    if value is None or value == "":
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return _escape(value)
    if number != number:
        return "—"
    return str(int(round(number)))


def _object_key(row: dict[str, object]) -> str:
    """Return the stable Objects Estimation row key."""
    return str(row.get("object_key") or "")


def _estimate_key(estimate_id: str | None) -> str:
    """Return the HTML-safe estimate id attribute value."""
    return _escape(estimate_id or "")


def _run_key(run_id: str | None) -> str:
    """Return the HTML-safe run id attribute value."""
    return _escape(run_id or "")


def _row_status(row: dict[str, object]) -> str:
    """Return normalized row status."""
    return str(row.get("status") or "pending").lower()


def _is_project_cost_row(row: dict[str, object]) -> bool:
    return _object_key(row).lower() in {"delivery", "installation"}


def _row_html(
    row: dict[str, object],
    *,
    with_review: bool,
    show_sale_total: bool,
    estimate_id: str | None,
    run_id: str | None,
) -> str:
    """Render one pricing row."""
    is_project_cost = _is_project_cost_row(row)
    if is_project_cost:
        return _project_cost_row_html(row, estimate_id=estimate_id, run_id=run_id)

    if row.get("manual_item"):
        return _manual_row_html(row, estimate_id=estimate_id, run_id=run_id)
    if with_review and not is_project_cost:
        review_html = _review_action_html(row, estimate_id=estimate_id, run_id=run_id)
    else:
        review_html = ""
    sale_total_html = _money(row.get("quote_sale_total", row.get("sale_price_total"))) if show_sale_total else ""
    self_cost_html = _self_cost_unit_html(row)
    object_key = _escape(_object_key(row))
    estimate_key = _estimate_key(estimate_id)
    run_key = _run_key(run_id)

    return (
        '<div class="objects-pricing-row" '
        f'data-object-key="{object_key}" '
        f'data-estimate-id="{estimate_key}" '
        f'data-run-id="{run_key}" '
        f'data-object-route-token="{_attribute(row.get("route_token"))}" '
        f'data-navigation-key="{_attribute(object_detail_navigation_key(row.get("object_key")))}">'
        '<div>'
        f'<div class="objects-pricing-name">{_escape(_object_display_name(row.get("name")))}</div>'
        f'{_row_materials_html(row.get("materials"))}'
        '</div>'
        '<div class="objects-pricing-number objects-pricing-quantity-input" '
        'data-object-quantity-input="true" contenteditable="true" inputmode="decimal" '
        f'data-rendered-quantity="{_escape(row.get("quantity"))}" '
        f'tabindex="0">{_quantity(row.get("quantity"))}</div>'
        f'<div class="objects-pricing-price objects-pricing-self-cost-cell">{self_cost_html}</div>'
        '<div class="objects-pricing-sale-cell">'
        f'{_sale_input_html(row.get("sale_price_unit"), overridden=bool(row.get("sale_price_overridden")))}'
        f'<div class="objects-pricing-suggestion">{_suggestion(row.get("suggestion"))}</div>'
        '</div>'
        f'<div class="objects-pricing-price objects-pricing-sale-total-cell">{sale_total_html}</div>'
        '<div class="objects-pricing-action-cell"'
        f'{" data-action-cell=\"true\"" if with_review and not is_project_cost else ""}>{review_html}</div>'
        '</div>'
    )


def _manual_row_html(row, *, estimate_id, run_id):
    key = _attribute(row["object_key"])
    return (
        f'<div class="objects-pricing-row objects-manual-item" data-object-key="{key}" data-run-id="{_run_key(run_id)}" '
        f'data-estimate-id="{_estimate_key(estimate_id)}">'
        f'<div><div class="objects-pricing-name">{_escape(row["name"])}</div>'
        f'{_row_materials_html(row["materials"])}</div>'
        '<div class="objects-pricing-number objects-pricing-quantity-input" '
        'data-object-quantity-input="true" contenteditable="true" inputmode="numeric" '
        f'data-rendered-quantity="{_escape(row["quantity"])}" '
        f'tabindex="0">{_quantity(row["quantity"])}</div>'
        '<div class="objects-pricing-price objects-pricing-self-cost-cell">—</div>'
        '<div class="objects-pricing-sale-cell">'
        f'<div class="objects-pricing-price-input" data-price-value="{float(row["sale_price_unit"])}">'
        f'{_money(row["sale_price_unit"])}</div></div>'
        '<div class="objects-pricing-price objects-pricing-sale-total-cell">'
        f'{_money(row.get("quote_sale_total", row["sale_price_total"]))}</div>'
        '<div class="objects-pricing-action-cell">'
        f'<button class="objects-pricing-review-button" type="button" data-project-item="{key}">Edit</button>'
        '</div></div>'
    )


def _project_cost_row_html(
    row: dict[str, object],
    *,
    estimate_id: str | None,
    run_id: str | None,
) -> str:
    object_key = _escape(_object_key(row))
    estimate_key = _estimate_key(estimate_id)
    run_key = _run_key(run_id)

    return (
        '<div class="objects-pricing-row objects-pricing-row--project-cost" '
        f'data-object-key="{object_key}" '
        f'data-percent="{_number(row.get("percent"), 0)}" '
        f'data-minimum="{_number(row.get("minimum"), 0)}" '
        f'data-estimate-id="{estimate_key}" '
        f'data-run-id="{run_key}">'
        '<div>'
        f'<div class="objects-pricing-name">{_escape(_object_display_name(row.get("name")))}</div>'
        f'{_row_materials_html(row.get("materials"))}'
        '</div>'
        '<div class="objects-pricing-project-cost-cell">'
        f'{_sale_input_html(row.get("sale_price_unit"), overridden=bool(row.get("sale_price_overridden")), display_value=row.get("quote_sale_unit"))}'
        f'<div class="objects-pricing-suggestion">{_suggestion(row.get("suggestion"))}</div>'
        '</div>'
        '</div>'
    )


def _production_time_html(value, *, estimate_id, run_id, architectural_percent=None,
                          architectural_percent_enabled=True) -> str:
    if not estimate_id:
        return ''
    return (
        '<div class="objects-pricing-row objects-pricing-row--project-cost" '
        '>'
        '<div><div class="objects-pricing-name">Estimated production time</div>'
        '<div class="objects-pricing-materials">preliminary estimate in working days<br>installation time not included</div></div>'
        '<div class="objects-pricing-project-cost-cell objects-pricing-project-terms">'
        '<div class="objects-pricing-commercial-term" data-object-key="__project__" '
        'data-commercial-term="production_time_working_days" '
        f'data-estimate-id="{_estimate_key(estimate_id)}" data-run-id="{_run_key(run_id)}">'
        + _sale_input_html(value, overridden=value is not None, currency=False, unit_suffix=' w.days',
                           label='Estimated production time')
        + '</div><div class="objects-pricing-commercial-term objects-pricing-arch-term" data-object-key="__project__" '
        'data-commercial-term="architectural_percent" '
        f'data-estimate-id="{_estimate_key(estimate_id)}" data-run-id="{_run_key(run_id)}"'
        + ('' if architectural_percent_enabled else ' title="Design bureau commission is already included in Overhead"')
        + '><span class="objects-pricing-name">arch %</span>'
        + _sale_input_html(architectural_percent or 0, overridden=architectural_percent is not None,
                           currency=False, unit_suffix='%', label='arch %', disabled=not architectural_percent_enabled)
        + '<div class="objects-pricing-suggestion">Optional</div></div></div>'
        + '<div class="objects-pricing-action-cell project-add-item-cell">'
        '<button type="button" data-project-item="add" aria-label="Add Object" title="Add Object">'
        '<span aria-hidden="true">+</span></button></div></div>'
    )


def object_detail_navigation_key(object_id: object) -> str:
    """Return a DOM-safe stable key for the native Object Detail bridge."""
    digest = hashlib.sha256(str(object_id or "").encode("utf-8")).hexdigest()[:16]
    return f"object_detail_nav_{digest}"


def review_action_ready(row: dict[str, object]) -> bool:
    """The row exposes an active link to the object preview."""
    # A missing view cache is not a new estimation job. The covered Object
    # route can await its own read without relabelling completed neighbours.
    return not _is_project_cost_row(row) and _row_status(row) in {"completed", "review_required"}


def _calculation_error_label(reason):
    if isinstance(reason, str) and reason.startswith("http_") and reason[5:].isdigit():
        return "HTTP " + reason[5:]
    return {"deadline": "Time limit reached", "transport_timeout": "Network timeout",
            "connection": "Connection error", "invalid_response": "Invalid response",
            "incomplete_response": "Incomplete response"}.get(reason, "Request failed")


def cycle_metrics_html(rows, *, elapsed, ready_seconds, cost_usd, running, diagnostics=None):
    """Render the Objects lap and the readiness of each visible project object."""
    def seconds(value):
        return "—" if value is None else f"{value:.1f}s"

    def dollars(value):
        if value is None:
            return "Pending" if running else "—"
        return "&lt;0.01" if 0 < value < 0.005 else f"{value:.2f}"

    parts = [
        f'<span>Total <strong>{seconds(elapsed)}</strong></span>',
        f'<span title="Model cost for the whole Estimation cycle in US dollars">'
        f'TC <strong>{dollars(cost_usd)}</strong></span>',
    ]
    if diagnostics:
        phases = diagnostics.get("phases") or {}
        errors = any(p.get("error") for p in phases.values())
        active = any(p.get("running") for p in phases.values())
        stage = diagnostics.get("stage")
        if diagnostics.get("error") and not errors:
            parts.append(f'<span data-call-state="error">{_escape(stage or "Calculation")} <strong>Failed</strong></span>')
        elif stage and not active and not diagnostics.get("finished") and not errors:
            parts.append(f'<span>Stage <strong>{_escape(stage)}</strong></span>')
        for label in sorted(phases, key=lambda name: not phases[name].get("error")):
            phase = phases[label]
            value = seconds(phase.get("seconds"))
            state = "done"
            if phase.get("error"):
                state = "error"
                value = _calculation_error_label(phase["error"])
                if phase.get("error_seconds") is not None:
                    value += " · " + seconds(phase["error_seconds"])
                if phase.get("running"):
                    value += f' · {phase["running"]} running'
            elif phase.get("running"):
                state = "running"
                value = f'{value} · {phase["running"]} running'
            parts.append(f'<span data-call-state="{state}">{_escape(label)} <strong>{_escape(value)}</strong></span>')
    object_rows = sorted((row for row in rows if not _is_project_cost_row(row)), key=_object_key)
    for index, row in enumerate(object_rows, 1):
        ready = ready_seconds.get(_object_key(row)) if review_action_ready(row) else None
        value = "Failed" if ready is None and _row_status(row) == "failed" else seconds(ready)
        parts.append(
            f'<span>R{index} <strong>{value}</strong></span>'
        )
    return '<div class="objects-cycle-metrics" aria-label="Estimation cycle">' + "".join(parts) + '</div>'


def _review_action_html(
    row: dict[str, object],
    *,
    estimate_id: str | None,
    run_id: str | None,
) -> str:
    status = _row_status(row)
    if review_action_ready(row) or row.get("detail_navigation_failed"):
        action_label = "Retry" if row.get("detail_navigation_failed") else "Done" if row.get("reviewed") else "Review"
        action_class = " objects-pricing-review-button--done" if row.get("reviewed") else ""
        navigation_key = object_detail_navigation_key(row.get("object_key"))
        href = _attribute(public_workflow_url(
            "object_detail", route_token=str(row.get("route_token") or ""),
            run_id=str(run_id or ""), estimate_id=str(estimate_id or ""),
            object_id=str(row.get("object_key") or ""),
        ))
        return (
            f'<a class="objects-pricing-review-button{action_class}" '
            f'data-streamlit-bridge-key="{navigation_key}" '
            f'data-object-id="{_escape(row.get("object_key"))}" '
            f'href="{href}" '
            f'target="_top">{action_label}</a>'
        )

    action_label = "Estimating" if status == "running" else "Failed" if status == "failed" else "Pending"
    return (
        '<span class="objects-pricing-review-button objects-pricing-review-button--disabled" '
        'aria-disabled="true">'
        f'{action_label}'
        '</span>'
    )


def _row_materials_html(value: object) -> str:
    if value is None or value == "":
        return ""
    return f'<div class="objects-pricing-materials">{_escape(value)}</div>'


def _safe_int(value: object, *, default: int = 0) -> int:
    """Return a bounded integer for progress display."""
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(0, min(100, number))


def _parse_datetime(value: object) -> datetime | None:
    """Parse Supabase timestamps used by the smooth progress display."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def _smooth_progress_curve(base: int) -> tuple[int, float]:
    """Return the display cap and seconds per visual progress point."""
    from use_cases.estimation_progress import progress_display_curve
    return progress_display_curve(base)


def _smooth_progress_percent(row: dict[str, object]) -> int:
    """Smooth a running estimate percent between backend updates."""
    base = max(0, min(99, _safe_int(row.get("progress_percent"), default=25)))
    updated_at = _parse_datetime(row.get("progress_updated_at"))
    if updated_at is None:
        return base

    from use_cases.estimation_progress import progress_display_value
    elapsed = max(0.0, (datetime.now(UTC) - updated_at).total_seconds())
    display_from = row.get("progress_display_from")
    return progress_display_value(base, elapsed, _safe_int(display_from, default=base))


def _self_cost_unit_html(row: dict[str, object]) -> str:
    if row.get("cost_partial") and row.get("self_cost_unit") not in {None, "", "review_required"}:
        return (f'<span title="Some costs are still awaiting calculation">'
                f'{_money(row.get("self_cost_unit"))}</span>')
    if _row_status(row) == "review_required":
        if row.get("self_cost_unit") in {None, "", "review_required"}:
            return "review"
        return f'<span title="Estimated self cost">{_money(row.get("self_cost_unit"))}</span>'
    if _row_status(row) != "running":
        return _money(row.get("self_cost_unit"))

    updated_at = _parse_datetime(row.get("progress_updated_at"))
    if updated_at is None:
        percent = _escape(f'{_smooth_progress_percent(row)}%')
        return (
            '<span class="objects-progress-status" aria-label="Estimating self cost">'
            '<span class="objects-progress-spinner" aria-hidden="true"></span>'
            f'<span class="objects-progress-percent">{percent}</span>'
            '</span>'
        )

    base = max(0, min(99, _safe_int(row.get("progress_percent"), default=25)))
    cap, seconds_per_percent = _smooth_progress_curve(base)
    current = _smooth_progress_percent(row)
    return (
        '<span class="objects-progress-status" aria-label="Estimating self cost">'
        '<span class="objects-progress-spinner" aria-hidden="true"></span>'
        '<span class="objects-progress-percent" '
        f'data-start="{base}" '
        f'data-cap="{cap}" '
        f'data-step-ms="{int(seconds_per_percent * 1000)}" '
        f'data-updated-at="{_escape(updated_at.isoformat())}">'
        f'{current}%'
        '</span>'
        '</span>'
    )


def _summary_html(summary: dict[str, object], *, proposal_pdf_url: str | None = None, proposal_summary_url: str | None = None) -> str:
    """Render project-level price summary."""
    return (
        '<div class="objects-pricing-summary">'
        f'{_downloads_html(proposal_pdf_url, proposal_summary_url)}'
        '<div aria-hidden="true"></div>'
        '<div class="objects-pricing-summary-price">'
        '<div class="objects-pricing-summary-title">Project Price</div>'
        f'<div class="objects-pricing-summary-value" data-summary-field="project_price">{_money(summary.get("project_price"))}</div>'
        '</div>'
        '<div class="objects-pricing-summary-vat">'
        f'<div class="objects-pricing-summary-title">VAT {_number(summary.get("vat_percent"), 18):g}%</div>'
        f'<div class="objects-pricing-summary-value" data-summary-field="vat">{_money(summary.get("vat"))}</div>'
        '</div>'
        '<div class="objects-pricing-summary-total">'
        '<div class="objects-pricing-summary-title">Project Total</div>'
        f'<div class="objects-pricing-summary-value objects-pricing-summary-value--total" data-summary-field="total">{_money(summary.get("total"))}</div>'
        '</div>'
        '</div>'
    )


def _downloads_html(proposal_pdf_url: str | None, proposal_summary_url: str | None = None) -> str:
    pdf_icon = '<span class="objects-document-icon objects-document-icon--pdf" aria-hidden="true">PDF</span>'
    download = (
        f'<a class="objects-document-button" href="{html.escape(proposal_pdf_url, quote=True)}" '
        f'target="_blank" rel="noopener noreferrer" download>{pdf_icon}Download Proposal</a>'
        if proposal_pdf_url else
        f'<button class="objects-document-button" type="button" disabled>{pdf_icon}Download Proposal</button>'
    )
    return (
        '<div class="objects-pricing-downloads">'
        + (
            '<a class="objects-document-button" href="' + html.escape(proposal_summary_url, quote=True)
            + '" target="_blank" rel="noopener noreferrer" download>'
            '<span class="objects-document-icon objects-document-icon--excel" aria-hidden="true"><span>X</span></span>'
            'Download Summary</a>' if proposal_summary_url else
            '<button class="objects-document-button" type="button" disabled>'
            '<span class="objects-document-icon objects-document-icon--excel" aria-hidden="true"><span>X</span></span>'
            'Download Summary</button>'
        )
        +
        f'{download}'
        '</div>'
    )


def _pricing_table_header_html() -> str:
    """Render Objects Estimation table column headers."""
    return (
        '<div class="objects-pricing-header">'
        '<div class="objects-pricing-head">Project objects</div>'
        '<div class="objects-pricing-head">QTY</div>'
        '<div class="objects-pricing-head">Self cost<br>per unit</div>'
        '<div class="objects-pricing-head">Sale price<br>per unit</div>'
        '<div class="objects-pricing-head">Sale price<br>total</div>'
        '<div></div>'
        '</div>'
    )


def _rows_html(
    rows: list[dict[str, object]],
    *,
    with_review: bool,
    show_sale_total: bool,
    estimate_id: str | None,
    run_id: str | None,
) -> str:
    """Render a list of pricing rows with consistent table options."""
    return "".join(
        _row_html(
            row,
            with_review=with_review,
            show_sale_total=show_sale_total,
            estimate_id=estimate_id,
            run_id=run_id,
        )
        for row in rows
    )


def _pricing_table_html(
    *,
    rows: list[dict[str, object]],
    project_costs: list[dict[str, object]],
    summary: dict[str, object],
    estimate_id: str | None,
    run_id: str | None,
    proposal_pdf_url: str | None = None,
    proposal_summary_url: str | None = None,
    cycle_html: str = "",
    calculation_running: bool = False,
    production_time_working_days: int | None = None,
    architectural_percent: int | None = None,
    architectural_percent_enabled: bool = True,
) -> str:
    """Build the complete Objects Estimation pricing table HTML."""
    from use_cases.project_commercial_terms import proposal_price_rows

    quote_rows, quote_services = proposal_price_rows({"rows": rows, "project_costs": project_costs, "summary": summary})
    object_rows = _rows_html(
        [{**row, "quote_sale_total": quote.get("sale_price_total")}
         for row, quote in zip(rows, quote_rows, strict=True)],
        with_review=True,
        show_sale_total=True,
        estimate_id=estimate_id,
        run_id=run_id,
    )
    project_cost_rows = _rows_html(
        [{**row, "quote_sale_unit": quote.get("sale_price_unit")}
         for row, quote in zip(project_costs, quote_services, strict=True)],
        with_review=False,
        show_sale_total=False,
        estimate_id=estimate_id,
        run_id=run_id,
    )
    rows = [r for r in rows if not r.get("manual_item")]
    statuses = [_row_status(row) for row in rows]
    tab_status = "idle"
    if "failed" in statuses:
        tab_status = "failed"
    elif rows and (calculation_running or "running" in statuses):
        completed = sum(review_action_ready(row) for row in rows)
        partial = sum(_smooth_progress_percent(row) for row in rows if _row_status(row) == "running")
        tab_status = str(min(99, (completed * 100 + partial) // len(rows)))
    elif rows and all(review_action_ready(row) for row in rows):
        tab_status = "complete"
    return (
        f'<div class="objects-pricing-card" data-calculation-progress="{tab_status}" '
        f'data-estimate-id="{_estimate_key(estimate_id)}" data-vat-percent="{_number(summary.get("vat_percent"), 18)}">'
        f'{cycle_html}'
        f'{_pricing_table_header_html()}'
        '<div class="objects-pricing-table">'
        f'{object_rows}'
        f'{_production_time_html(production_time_working_days, estimate_id=estimate_id, run_id=run_id,
                                 architectural_percent=architectural_percent,
                                 architectural_percent_enabled=architectural_percent_enabled)}'
        f'{project_cost_rows}'
        f'{_summary_html(summary, proposal_pdf_url=proposal_pdf_url, proposal_summary_url=proposal_summary_url)}'
        '</div>'
        '</div>'
    )




# Public module surface used by screens.objects.
number = _number
row_status = _row_status
smooth_progress_percent = _smooth_progress_percent
pricing_table_html = _pricing_table_html
