from __future__ import annotations

import streamlit as st


def apply_object_detail_css() -> None:
    """Install object detail screen styling."""
    st.markdown(
        """
        <style>
        .object-detail-shell {
            margin-bottom: 44px;
        }

        .object-detail-hero {
            display: grid;
            grid-template-columns: minmax(0, 1fr) 240px;
            column-gap: 42px;
            align-items: start;
        }

        .object-detail-title {
            max-width: 760px;
            margin-bottom: 28px !important;
            overflow-wrap: anywhere;
        }

        .object-detail-info-row {
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 0;
            font-family: var(--font-sans);
            font-size: 12px;
            line-height: 1.12;
            font-weight: 800;
            letter-spacing: -0.035em;
            color: var(--color-text-strong);
        }

        .object-detail-info-label,
        .object-detail-section-label,
        .object-detail-table-head,
        .object-detail-final-label {
            color: rgba(42, 31, 44, 0.58);
            font-family: var(--font-mono);
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .object-detail-info-value,
        .object-detail-final-total {
            color: var(--color-accent);
        }

        .object-detail-quantity-input {
            min-width: 48px;
            min-height: 32px;
            box-sizing: border-box;
            padding: 5px 9px;
            line-height: 20px;
            border: 1px solid rgba(42, 31, 44, 0.16);
            border-radius: 8px;
            background: #FFFFFF;
            color: var(--color-accent) !important;
            -webkit-text-fill-color: var(--color-accent) !important;
            caret-color: var(--color-accent);
            text-align: center;
            outline: none;
        }

        .object-detail-quantity-input:focus {
            border-color: rgba(128, 73, 198, 0.72);
            box-shadow: 0 0 0 2px rgba(128, 73, 198, 0.10);
        }

        .object-detail-quantity-input[aria-invalid="true"]:not(:focus),
        .object-detail-material-input:has([aria-invalid="true"]):not(:focus-within) {
            border-color: #b43b46;
        }

        .object-detail-material-changing {
            position: fixed;
            inset: 0;
            z-index: 2147483500;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
            background: #f1efef;
            pointer-events: none;
        }

        .object-detail-discard-modal {
            position: fixed;
            inset: 0;
            z-index: 2147483600;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 24px;
            background: rgba(42, 31, 44, 0.28);
            backdrop-filter: blur(3px);
        }

        .object-detail-discard-dialog {
            width: min(520px, calc(100vw - 48px));
            padding: 30px;
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 16px;
            background: #FFFFFF;
            box-shadow: 0 24px 72px rgba(42, 31, 44, 0.22);
        }

        .object-detail-discard-title {
            margin: 0 0 10px 0;
            color: var(--color-text-strong);
            font-size: 24px;
            font-weight: 800;
        }

        .object-detail-discard-copy {
            margin: 0 0 24px 0;
            color: rgba(42, 31, 44, 0.66);
            font-size: 16px;
            line-height: 1.45;
        }

        .object-detail-discard-actions {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }

        .object-detail-discard-action {
            min-height: 48px;
            border: 1px solid rgba(42, 31, 44, 0.16);
            border-radius: 10px;
            background: #FFFFFF;
            color: var(--color-text-strong);
            font-size: 14px;
            font-weight: 800;
            cursor: pointer;
        }

        .object-detail-discard-action--leave {
            border-color: rgba(185, 82, 82, 0.30);
            background: rgba(185, 82, 82, 0.10);
            color: #9B4545;
        }

        .object-detail-preview-placeholder {
            width: 240px;
            height: 164px;
            min-height: 164px;
            box-sizing: border-box;
            border-radius: 12px;
            border: 1px solid rgba(42, 31, 44, 0.16);
            background: #FFFFFF;
            color: rgba(42, 31, 44, 0.44);
            display: flex;
            align-items: center;
            justify-content: center;
            font-family: var(--font-mono);
            font-size: 13px;
            font-weight: 700;
            text-transform: uppercase;
            overflow: hidden;
        }

        .object-detail-preview-image {
            display: block;
            width: 100%;
            height: 162px;
            object-fit: contain;
            background: #FFFFFF;
        }

        .object-detail-preview-under-actions {
            display: flex;
            justify-content: flex-end;
            /* Streamlit already supplies the 16px row gap after the shared
               title/control row. Keep only the matching bottom clearance. */
            margin: 0 0 24px;
        }

        .object-detail-header-card {
            display: grid;
            grid-template-columns: 145px minmax(155px, 1fr) minmax(350px, 1.38fr);
            align-items: center;
            gap: 24px;
            padding: 16px;
            margin: 0 0 20px;
            border: 1px solid var(--color-border-soft);
            border-radius: 14px;
            background: var(--color-surface);
        }

        .object-detail-header-card .object-detail-preview-placeholder {
            width: 145px;
            height: 145px;
            min-height: 145px;
            border-radius: 8px;
        }
        .object-detail-header-card .object-detail-preview-image { height: 143px; }
        .object-detail-details {
            min-width: 0;
            margin: 0;
            display: flex;
            flex-direction: column;
            align-items: flex-start;
            gap: 18px;
        }
        .object-detail-header-card .object-detail-object-name {
            color: var(--color-text-strong) !important;
            text-transform: uppercase;
        }
        .object-detail-header-card .object-detail-info-row {
            font-family: var(--font-mono);
            letter-spacing: .04em;
        }
        .object-detail-header-card .object-detail-info-label { color: var(--color-text-strong); }
        .object-detail-header-card .object-detail-quantity-input {
            width: 58px;
            min-height: 36px;
            font: 700 14px/24px var(--font-mono);
            color: var(--color-text-strong) !important;
            -webkit-text-fill-color: var(--color-text-strong) !important;
            caret-color: var(--color-text-strong);
        }
        .object-detail-page-end { height: 0; margin: 0; padding: 0; }


        /* The shared header's primary row contains only `Object:`. The legacy
           hero spacing belongs below a complete hero, not inside that title
           row: otherwise it makes the shared action rail centre too low. */
        .st-key-costerly_screen_header_primary .object-detail-shell {
            margin-bottom: 0;
        }

        .object-detail-title--name {
            margin: 0 !important;
            font-size: 24px !important;
            line-height: 30px !important;
            font-weight: 700 !important;
        }

        .object-detail-section {
            --detail-grid: minmax(260px, 2.1fr) repeat(4, minmax(0, 1fr));
            margin: 0 0 8px 0;
        }

        .object-detail-section--cols-4 {
            --detail-grid: minmax(260px, 2.1fr) repeat(3, minmax(0, 1fr));
        }

        .object-detail-section-header {
            display: grid;
            grid-template-columns: var(--detail-grid);
            column-gap: 18px;
            align-items: end;
            margin: 0 0 12px 0;
        }

        .object-detail-section-title {
            color: var(--color-text-strong);
            font-family: var(--font-mono);
            font-size: 24px;
            line-height: 1.12;
            font-weight: 700;
            letter-spacing: 0.02em;
            text-transform: uppercase;
        }

        .object-detail-section-metric {
            text-align: center;
        }

        .object-detail-section-metric-spacer {
            min-width: 0;
        }

        .object-detail-section-label {
            font-size: 11px;
            line-height: 1.1;
            margin: 0 0 5px 0;
        }

        .object-detail-section-value {
            color: var(--color-text-strong);
            font-family: var(--font-mono);
            font-size: 16px;
            font-weight: 700;
            line-height: 1.1;
        }

        .object-detail-section-metric:last-child .object-detail-section-value {
            color: var(--color-accent);
        }

        .object-detail-table {
            width: 100%;
            background: var(--color-surface);
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 12px;
            overflow: hidden;
            box-shadow: none;
        }

        .object-detail-table--cols-5 {
            --detail-grid: minmax(260px, 2.1fr) repeat(4, minmax(0, 1fr));
        }

        .object-detail-table[data-section="cnc"] {
            --detail-grid: repeat(2, minmax(0, 1fr));
        }

        .object-detail-table[data-section="cnc"] :is(.object-detail-table-head-row, .object-detail-table-row) {
            min-width: 0;
        }

        .object-detail-table[data-section="cnc"] .object-detail-table-cell {
            display: grid;
            grid-template-columns: minmax(0, 1fr) auto;
            align-items: start;
            gap: 8px;
            overflow-wrap: anywhere;
        }

        .object-detail-table[data-section="cnc"] :is(.object-detail-table-head, .object-detail-table-cell):nth-child(2) {
            justify-content: center;
            border-left: 1px solid rgba(42, 31, 44, 0.12);
        }

        .object-detail-table[data-section="cnc"] .object-detail-table-head:nth-child(2) {
            justify-content: flex-start;
        }

        .object-detail-cnc-value {
            font-weight: 600;
            text-align: right;
            font-variant-numeric: tabular-nums;
        }

        .object-detail-cnc-rate {
            display: block;
            color: var(--color-text-muted, #6b626b);
            font-size: 0.875em;
        }

        .object-detail-cnc-caption {
            margin: 6px 0 12px;
            font-size: 13px;
        }

        .object-detail-cnc-count {
            display: none;
            margin-inline-start: 12px;
            color: var(--color-text-muted, #6b626b);
            font-size: 13px;
            font-weight: 500;
            letter-spacing: 0;
            text-transform: none;
            white-space: nowrap;
        }

        .object-detail-cnc[open] > summary .object-detail-cnc-count {
            display: inline;
        }

        .object-detail-cnc-breakdown {
            margin-top: 12px;
        }

        .object-detail-cnc-breakdown > summary,
        .object-detail-cnc-breakdown > p,
        .object-detail-cnc-breakdown > ul {
            padding: 10px 14px;
            margin: 0;
        }

        .object-detail-cnc-breakdown > summary {
            cursor: pointer;
        }

        .object-detail-cnc-breakdown > ul {
            padding-inline-start: 32px;
        }

        .object-detail-cnc-breakdown table {
            width: 100%;
            margin: 0;
            font-variant-numeric: tabular-nums;
        }

        .object-detail-cnc-breakdown :is(th, td):last-child {
            text-align: right;
        }

        .object-detail-cnc-breakdown tfoot {
            font-weight: 700;
        }

        .object-detail-assembly-table {
            --detail-grid: minmax(0, 1.3fr) repeat(3, minmax(0, 1fr));
            font-variant-numeric: tabular-nums;
        }

        .object-detail-assembly-total {
            font-weight: 700;
        }

        .object-detail-assembly-metrics {
            display: flex;
            flex-wrap: wrap;
            gap: 10px 24px;
            font-weight: 600;
            font-variant-numeric: tabular-nums;
        }

        .object-detail-section--cols-6, .object-detail-labor-band, .object-detail-table[data-section="material"] {
            --object-detail-cost-grid: minmax(175px, 2.35fr) minmax(106px, 1fr) minmax(96px, 1.05fr)
                                      minmax(70px, 0.75fr) minmax(92px, 0.95fr) minmax(70px, 0.75fr);
        }
        .object-detail-table[data-section="material"].object-detail-table--cols-6 {
            --detail-grid: var(--object-detail-cost-grid);
        }

        .object-detail-table--cols-6[data-section="material"] :is(.object-detail-table-head, .object-detail-table-cell) {
            padding-inline: 7px;
        }
        .object-detail-table--cols-6[data-section="material"] .object-detail-table-row > .object-detail-table-cell {
            min-height: 51px;
        }

        .object-detail-unit-price {
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
        }

        .object-detail-table--cols-4 {
            --detail-grid: minmax(260px, 2.1fr) repeat(3, minmax(0, 1fr));
        }

        .object-detail-elements-section {
            position: relative;
            margin: 0 0 24px;
        }

        .object-detail-elements > summary {
            cursor: pointer;
        }

        .object-detail-overlay-actions {
            position: absolute;
            inset: 0 0 auto auto;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .object-detail-elements-section:has(.object-detail-overlay-actions) .object-detail-elements > summary {
            padding-right: 155px;
            min-height: 34px;
        }

        .object-detail-overlay-button,
        .object-detail-overlay-button:link,
        .object-detail-overlay-button:visited {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-width: 64px;
            min-height: 32px;
            padding: 0 10px;
            border: 1px solid var(--button-secondary-border);
            border-radius: var(--button-radius);
            background: var(--button-secondary-bg);
            color: var(--button-secondary-text);
            font: 600 13px var(--font-sans);
            text-decoration: none;
        }

        .object-detail-overlay-button[href]:hover {
            border-color: var(--color-accent);
        }

        .object-detail-overlay-button[aria-disabled="true"] {
            opacity: .5;
            cursor: default;
        }

        .object-detail-element-groups {
            margin-top: 8px;
        }

        .object-detail-element-group {
            --object-detail-element-indent: 44px;
            border-top: 1px solid rgba(42, 31, 44, 0.12);
        }

        .object-detail-element-group > summary {
            padding: 12px 0;
            cursor: pointer;
            font-weight: 600;
        }

        .object-detail-element-group .object-detail-elements-table {
            margin: 0 0 0 calc(var(--object-detail-element-indent) + 11px);
            width: calc(100% - var(--object-detail-element-indent) - 11px);
        }
        .object-detail-element-group .object-detail-elements-table :is(.object-detail-table-head-row, .object-detail-table-row) > :first-child {
            padding-left: 0;
        }

        .object-detail-elements-empty {
            margin: 0 0 12px;
        }

        .object-detail-elements-table {
            --detail-grid: minmax(0, 2fr) minmax(0, 1.5fr) minmax(0, 1fr);
            margin-top: 12px;
        }

        .object-detail-elements-table--priced {
            --detail-grid: minmax(0, 2fr) minmax(0, 1.6fr) minmax(0, .7fr) minmax(0, 1fr) minmax(0, 1fr);
        }

        .object-detail-element-spec {
            display: flex;
            flex-direction: column;
            gap: 3px;
        }

        .object-detail-cost-summary {
            list-style: none;
            cursor: pointer;
            align-items: center;
            background: rgba(42, 31, 44, 0.045);
        }
        .object-detail-cost-summary::-webkit-details-marker { display: none; }
        details[open] > :is(.object-detail-cost-summary, .object-detail-disclosure-summary, .object-detail-group-summary) {
            cursor: default;
        }
        details[open] > summary :is(.object-detail-cost-title, .object-detail-disclosure-title, .object-detail-group-title) {
            cursor: pointer;
            width: max-content;
            max-width: 100%;
            justify-self: start;
        }
        .object-detail-cost-summary:focus-visible {
            outline: 2px solid var(--color-accent);
            outline-offset: -3px;
        }
        /* One original header layer, not rgba composited over the same rgba. */
        .object-detail-cost-summary .object-detail-table-head { background: none; }
        .object-detail-cost-summary .object-detail-cost-title {
            gap: 10px;
            font: 700 18px/1.2 var(--font-mono);
            text-transform: uppercase;
        }
        .object-detail-cost-title::before, .object-detail-disclosure-title::before {
            content: '';
            width: 8px;
            height: 8px;
            border-right: 2px solid currentColor;
            border-bottom: 2px solid currentColor;
            transform: rotate(-45deg);
            flex: 0 0 auto;
        }
        details[open] > .object-detail-cost-summary .object-detail-cost-title::before,
        details[open] > .object-detail-disclosure-summary .object-detail-disclosure-title::before {
            transform: rotate(45deg);
        }
        .object-detail-cost-total, .object-detail-cost-metric {
            flex-direction: column;
            gap: 4px;
            font-variant-numeric: tabular-nums;
        }
        .object-detail-cost-label { font: inherit; text-transform: uppercase; }
        .object-detail-cost-value { font: 700 16px/1.2 var(--font-mono); }
        .object-detail-cost-band:not([open]) > .object-detail-cost-summary {
            min-width: 0;
        }
        .object-detail-cost-band:not([open]) > .object-detail-cost-summary > :not(:first-child):not(:last-child) {
            visibility: hidden;
        }
        .object-detail-cost-band:not([open]) > .object-detail-cost-summary .object-detail-cost-label { display: none; }
        .object-detail-cost-summary .object-detail-table-head { min-height: 64px; align-self: stretch; }
        .object-detail-material-group { margin: 0; }
        .object-detail-material-group[hidden] { display: none !important; }
        .object-detail-material-group-summary { grid-template-columns: var(--detail-grid); }
        .object-detail-material-group-summary .object-detail-cost-title { grid-column: 1 / 6; }
        .object-detail-material-group-summary .object-detail-cost-total { grid-column: 6; }
        .object-detail-material-group-body { --object-detail-material-content-origin: 31px; overflow-x: auto; }
        .object-detail-material-group-body .object-detail-table-row > .object-detail-table-cell:first-child {
            display: grid;
            grid-template-columns: 17px minmax(0, 1fr);
            column-gap: 6px;
            padding-left: var(--object-detail-material-content-origin);
        }
        .object-detail-material-group-body .object-detail-material-source {
            grid-column: 1;
            margin: 0;
        }
        .object-detail-material-group-body .object-detail-material-name { grid-column: 2; }
        .object-detail-labor-band { margin-bottom: 8px; --detail-grid: var(--object-detail-cost-grid); }
        .object-detail-band-summary.object-detail-cost-summary {
            grid-template-columns: minmax(0, 1fr) 132px;
            min-width: 0;
            background: #FFFFFF;
        }
        .object-detail-cost-band[open] > .object-detail-band-summary { background: rgba(42, 31, 44, 0.045); }
        .object-detail-band-summary .object-detail-table-head { min-height: 52px; border-bottom: 0; }
        .object-detail-band-summary .object-detail-cost-title { font-size: 14px; }
        .object-detail-band-summary .object-detail-cost-value { font-size: 18px; }
        .object-detail-band-summary .object-detail-cost-title::before { color: var(--color-accent); }
        .object-detail-band-summary [data-labor-column="total"] { grid-column: 2; }
        .object-detail-cost-column-headings { cursor: default; }
        .object-detail-cost-column-headings .object-detail-table-head { min-height: 46px; }
        .object-detail-band-summary .object-detail-section-metric .object-detail-section-value { color: var(--color-text-strong); }
        .object-detail-labor-money-pair { grid-column: 3 / 6; display: grid; grid-template-columns: 1fr 1fr; align-self: stretch; }
        .object-detail-labor-table > .object-detail-band-summary {
            grid-template-columns: minmax(0, 1fr) 100px 132px;
        }
        .object-detail-labor-table > .object-detail-band-summary [data-labor-column="total"] { grid-column: 3; }
        .object-detail-labor-table.object-detail-cost-band[data-cost-band="labor"]:not([open]) > .object-detail-cost-summary > [data-labor-column="hours"] { display: flex; visibility: visible; }
        .object-detail-labor-hours-value { font: 700 16px/1.2 var(--font-mono); white-space: nowrap; text-transform: none; }
        .object-detail-work-row[data-labor-aggregate="true"] > .object-detail-work-body { padding: 0; }
        .object-detail-work-row[data-labor-aggregate="true"] > .object-detail-work-body > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title { padding-left: 20px; }
        .object-detail-work-row[data-labor-aggregate="true"][open] > summary [data-labor-column] > * { visibility: hidden; }
        .object-detail-work-cost-split {
            padding: 12px 7px;
            text-align: right;
            font-family: var(--font-mono);
        }
        .object-detail-subcontracted-row .object-detail-cell-input {
            width: 100%;
            min-width: 0;
            white-space: nowrap;
            overflow: hidden;
        }
        .object-detail-labor-table [data-labor-column] { justify-content: center; align-self: stretch; }
        .object-detail-labor-money-pair [data-labor-column] > span { transform: translateX(var(--labor-column-offset, 0px)); }
        .object-detail-labor-table .object-detail-cost-summary:not(.object-detail-band-summary) [data-labor-column="total"] { grid-column: 6; }
        .object-detail-labor-table .object-detail-table-head,
        .object-detail-work-row > :is(summary, .object-detail-leaf-summary) .object-detail-table-cell { padding-inline: 7px; }
        :is(.object-detail-work-row, .object-detail-material-group) > .object-detail-cost-summary { background: none; }
        :is(.object-detail-work-row, .object-detail-material-group)[open] > .object-detail-cost-summary { background: rgba(128, 73, 198, 0.075); }
        :is(.object-detail-work-row, .object-detail-material-group) > .object-detail-cost-summary .object-detail-cost-title,
        .object-detail-disclosure-title {
            font: 700 13px/1.24 var(--font-mono);
            letter-spacing: .04em;
            text-transform: uppercase;
            color: rgba(42, 31, 44, 0.68);
        }
        :is(.object-detail-work-row, .object-detail-material-group) > :is(summary, .object-detail-leaf-summary) .object-detail-cost-title { padding-left: 20px; padding-block: 3px; }
        :is(.object-detail-work-row, .object-detail-material-group) > :is(summary, .object-detail-leaf-summary) .object-detail-cost-value { font: 700 13px/1.24 var(--font-mono); }
        .object-detail-work-row > :is(summary, .object-detail-leaf-summary) [data-labor-column="hours"] { padding-block: 3px; }
        .object-detail-labor-review { padding: 8px 12px; margin: 0; }
        .object-detail-work-row { --object-detail-work-indent: 20px; }
        .object-detail-work-row[data-labor-aggregate="true"] > .object-detail-work-body > .object-detail-work-row { --object-detail-work-indent: 32px; }
        .object-detail-work-row[data-cost-band="sheet-processing"] > .object-detail-work-body > .object-detail-work-row,
        .object-detail-work-row[data-cost-band="sheet-processing"] > .object-detail-work-body > [data-sheet-processing-content] > .object-detail-work-row { --object-detail-work-indent: 44px; }
        .object-detail-work-row[data-labor-detail="cnc"] > .object-detail-work-body > .object-detail-work-row { --object-detail-work-indent: 56px; }

        .object-detail-sheet-route { display: flex; align-items: center; flex-wrap: wrap; gap: 12px 24px; padding: 12px 12px 12px calc(var(--object-detail-work-indent) + 11px); }
        .object-detail-sheet-route label { display: inline-flex; align-items: center; gap: 6px; margin: 0; min-height:34px; font:400 13px/1.24 var(--font-sans); }
        .object-detail-sheet-route input { margin: 0; accent-color: var(--color-accent); }
        .object-detail-sheet-supplier { margin-left: calc(var(--object-detail-work-indent) + 11px); width: calc(100% - var(--object-detail-work-indent) - 11px); }
        .object-detail-sheet-supplier td:last-child { text-align: right; }
        .object-detail-work-body { padding: 0; }
        .object-detail-work-body:has(> .object-detail-reference-list) { padding: 0; }
        .object-detail-work-body > .object-detail-reference-list {
            list-style: none;
            margin: 0;
            padding: 0 0 0 calc(var(--object-detail-work-indent) + 11px);
        }
        .object-detail-labor-body .object-detail-reference-list > .object-detail-table-cell {
            justify-content: flex-start;
            list-style: none;
            margin: 0;
            padding-inline: 0 12px;
            font-weight: 400;
            text-transform: none;
        }
        /* Every secondary detail uses the Packing/Trial Installation row contract.
           Containers have no card edge; the first text starts at its parent's
           triangle axis. Column grids and financial values remain unchanged. */
        .object-detail-reference-list {
            list-style: none;
            margin: 0;
            padding: 0;
        }
        .object-detail-labor-body :is(.object-detail-work-body, .object-detail-element-group) .object-detail-table,
        .object-detail-labor-body .object-detail-cnc-breakdown {
            border: 0;
            border-radius: 0;
            box-shadow: none;
            background: transparent;
        }
        .object-detail-work-body > .object-detail-table {
            margin: 0 0 0 calc(var(--object-detail-work-indent) + 11px);
            width: calc(100% - var(--object-detail-work-indent) - 11px);
        }
        .object-detail-work-body > .object-detail-table :is(.object-detail-table-head-row, .object-detail-table-row) > :first-child {
            padding-left: 0;
        }
        .object-detail-labor-body .object-detail-table .object-detail-table-head {
            background: transparent;
        }
        .object-detail-labor-body .object-detail-cnc-breakdown table {
            border: 0;
            border-radius: 0;
            border-collapse: collapse;
            font: inherit;
        }
        .object-detail-labor-body .object-detail-cnc-breakdown tr { height: 42px; }
        .object-detail-labor-body .object-detail-cnc-breakdown :is(th, td) {
            border: 0;
            border-bottom: 1px solid rgba(42, 31, 44, 0.12);
            padding: 8px 12px;
            background: transparent;
            color: var(--color-text-strong);
            font-family: inherit;
            font-size: 13px;
            line-height: 1.24;
            font-weight: 400;
        }
        .object-detail-labor-body .object-detail-cnc-breakdown :is(th, td):first-child { padding-left: 0; }
        .object-detail-labor-body .object-detail-cnc-breakdown thead th {
            font: 700 13px/1.24 var(--font-mono);
            letter-spacing: .04em;
            text-transform: uppercase;
        }
        .object-detail-labor-body .object-detail-cnc-breakdown tfoot :is(th, td) { font-weight: 700; }
        .object-detail-labor-body .object-detail-cnc-breakdown > .object-detail-reference-list { padding: 0; }
        .object-detail-labor-body .object-detail-cnc-breakdown > p { padding-inline: 0 12px; }
        .object-detail-labor-body details.object-detail-cnc-breakdown > .object-detail-disclosure-summary { padding: 0; }
        .object-detail-labor-body details.object-detail-cnc-breakdown > :is(table, .object-detail-reference-list, p) {
            margin-left: 11px;
            width: calc(100% - 11px);
        }
        .object-detail-assembly-details { --object-detail-element-indent: calc(var(--object-detail-work-indent) + 12px); }
        .object-detail-assembly-details > .object-detail-disclosure-summary { padding: 0 var(--object-detail-element-indent); }
        .object-detail-assembly-details > .object-detail-reference-list { padding-left: calc(var(--object-detail-element-indent) + 11px); }
        div.object-detail-work-row > .object-detail-work-body { display: none; }
        .object-detail-leaf-summary { cursor: default; }
        .object-detail-disclosure-summary {
            display: flex;
            align-items: center;
            min-height: 42px;
            padding: 0 44px;
            border-bottom: 1px solid rgba(42, 31, 44, 0.12);
            list-style: none;
            cursor: pointer;
        }
        .object-detail-disclosure-summary::-webkit-details-marker { display: none; }
        .object-detail-disclosure-summary:focus-visible { outline: 2px solid var(--color-accent); outline-offset: -3px; }
        details[open] > .object-detail-disclosure-summary { background: rgba(128, 73, 198, 0.075); }
        :is(.object-detail-work-row, .object-detail-material-group)[open] > summary .object-detail-cost-title::before,
        details[open] > .object-detail-disclosure-summary .object-detail-disclosure-title::before { transform: none; }
        .object-detail-disclosure-title { display: flex; align-items: center; }
        .object-detail-cnc-elements { padding: 0; }
        .object-detail-cnc-elements .object-detail-elements-section { margin: 0; }
        .object-detail-cnc-elements .object-detail-elements > summary { margin: 0; }
        .object-detail-cnc-elements .object-detail-element-groups { margin-top: 0; }
        .object-detail-cnc-elements .object-detail-element-group { --object-detail-element-indent: 56px; border-top: 0; }
        .object-detail-cnc-elements .object-detail-element-group > summary { padding: 0 var(--object-detail-element-indent); }
        .object-detail-cnc-elements .object-detail-overlay-actions { top: 5px; right: 12px; }
        .object-detail-cnc-elements .object-detail-elements-section:has(.object-detail-overlay-actions) .object-detail-elements > summary { min-height: 42px; }
        .object-detail-work-row[data-labor-aggregate="true"] > .object-detail-work-body > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title { padding-left: 32px; }
        .object-detail-work-row[data-cost-band="sheet-processing"] > .object-detail-work-body > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title,
        .object-detail-work-row[data-cost-band="sheet-processing"] > .object-detail-work-body > [data-sheet-processing-content] > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title { padding-left: 44px; }
        .object-detail-work-row[data-labor-detail="cnc"] > .object-detail-work-body > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title { padding-left: 56px; }
        .object-detail-cnc-breakdown > .object-detail-disclosure-summary { padding: 0 44px; }
        [data-field="labor_hours"]:empty::before { content: attr(data-placeholder); font-weight: 400; }
        [data-field="labor_hours"]:empty:focus::before { content: none; }

        .object-detail-work-body > .object-detail-elements-section { margin-bottom: 12px; }
        .object-detail-work-body > .object-detail-element-group { border-top: 0; }
        .object-detail-work-body .object-detail-section-title { font-size: 18px; }
        .object-detail-assembly-table { --detail-grid: minmax(90px, 1.5fr) repeat(5, minmax(70px, 1fr)); }

        .object-detail-table-head-row,
        .object-detail-table-row {
            display: grid;
            grid-template-columns: var(--detail-grid);
            column-gap: 0;
        }

        .object-detail-table-head,
        .object-detail-table-cell,
        .object-detail-reference-list > .object-detail-table-cell {
            border-bottom: 1px solid rgba(42, 31, 44, 0.12);
            min-height: 42px;
            padding: 8px 12px;
            font-size: 13px;
            line-height: 1.24;
            color: var(--color-text-strong);
            display: flex;
            align-items: center;
        }

        .object-detail-table-head {
            background: rgba(42, 31, 44, 0.045);
        }

        .object-detail-table-head:not(:first-child),
        .object-detail-table-cell:not(:first-child) {
            justify-content: center;
        }

        .object-detail-group-summary {
            background: #FFFFFF;
            color: rgba(42, 31, 44, 0.68);
            cursor: pointer;
            display: grid;
            grid-template-columns: var(--detail-grid);
            align-items: center;
            font-family: var(--font-mono);
            font-size: 13px;
            font-weight: 700;
            letter-spacing: 0.04em;
            line-height: 1.24;
            min-height: 42px;
            padding: 0 12px;
            text-transform: uppercase;
            user-select: none;
        }

        .object-detail-group-summary::marker,
        .object-detail-group-summary::-webkit-details-marker {
            display: none;
            content: "";
        }

        .object-detail-group[open] > .object-detail-group-summary { background: rgba(128, 73, 198, 0.075); }
        .object-detail-overhead-band .object-detail-group-summary {
            grid-template-columns: var(--detail-grid);
            padding: 0;
        }
        .object-detail-overhead-band .object-detail-group-title { grid-column: 1; padding-left: 20px; }
        .object-detail-overhead-band .object-detail-group-total:last-child { grid-column: 4; }
        .object-detail-overhead-band .object-detail-group > .object-detail-table-row > :first-child { padding-left: 50px; }

        .object-detail-group-title,
        :is(.object-detail-work-row, .object-detail-material-group) > :is(summary, .object-detail-leaf-summary) .object-detail-cost-title,
        .object-detail-disclosure-title {
            display: flex;
            align-items: center;
            gap: 0;
        }

        .object-detail-group-title::before,
        :is(.object-detail-work-row, .object-detail-material-group) > :is(summary, .object-detail-leaf-summary) .object-detail-cost-title::before,
        .object-detail-disclosure-title::before {
            content: "▾";
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 22px;
            height: 22px;
            flex: 0 0 22px;
            margin-right: 8px;
            border: 0;
            transform: none;
            font-size: 22px;
            line-height: 1;
            color: var(--color-accent);
        }

        .object-detail-group:not([open]) > summary .object-detail-group-title::before,
        :is(.object-detail-work-row, .object-detail-material-group):not([open]) > summary .object-detail-cost-title::before,
        details:not([open]) > summary .object-detail-disclosure-title::before {
            content: "▸";
        }
        .object-detail-work-row > .object-detail-leaf-summary .object-detail-cost-title::before,
        .object-detail-group--leaf .object-detail-group-title::before { visibility: hidden; content: "▸"; }
        .object-detail-work-row[data-cost-band="part-coating"] > :is(summary, .object-detail-leaf-summary) .object-detail-cnc-count { display: inline; }
        .object-detail-group--leaf > .object-detail-group-summary { cursor: default; }
        .object-detail-cost-band > .object-detail-band-summary .object-detail-table-head { padding-inline: 12px; }
        .object-detail-labor-table[open] > .object-detail-band-summary .object-detail-cost-title { flex-wrap: wrap; }
        .object-detail-cost-body:not(:has(> .object-detail-material-group[open])) > .object-detail-material-column-headings { display: none; }
        .object-detail-labor-table > summary .object-detail-overlay-actions { position: static; display: inline-flex; margin-left: 18px; }
        .object-detail-labor-table:not([open]) > summary :is(.object-detail-overlay-actions, .object-detail-work-cost-split) { display: none; }
        .object-detail-labor-table > summary .object-detail-work-cost-split { margin: 0 0 0 18px; font-size: 13px; }
        .object-detail-work-row[data-cost-band="part-production"] > .object-detail-work-body > .object-detail-cnc-elements .object-detail-elements > summary { padding-left: 32px; }
        .object-detail-work-row > :is(summary, .object-detail-leaf-summary):has(.object-detail-material-input) .object-detail-table-cell { min-height: 51px; }

        .object-detail-group-total {
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--color-text-strong);
            font-family: var(--font-mono);
            font-size: 13px;
            font-weight: 700;
            line-height: 1;
            visibility: hidden;
            text-transform: none;
            letter-spacing: normal;
        }

        .object-detail-group:not([open]) .object-detail-group-total {
            visibility: visible;
        }

        .object-detail-cell-input {
            width: min(100%, 132px);
            min-height: 34px;
            border: 1px solid rgba(42, 31, 44, 0.16);
            border-radius: 8px;
            background: #FFFFFF;
            color: var(--color-text-strong);
            display: flex;
            align-items: center;
            justify-content: center;
            font-family: var(--font-mono);
            font-size: 13px;
            font-weight: 700;
            padding: 6px 10px;
            text-align: center;
            outline: none;
        }

        .object-detail-cell-input:focus {
            border-color: rgba(128, 73, 198, 0.58);
            box-shadow: 0 0 0 3px rgba(128, 73, 198, 0.14);
        }

        .object-detail-front-panels {
            display: grid;
            gap: 10px;
            padding: 14px 16px 14px var(--object-detail-material-content-origin, 31px);
            border-bottom: 1px solid rgba(42, 31, 44, 0.09);
        }

        .object-detail-front-panels-control {
            display: flex;
            align-items: center;
            justify-content: flex-start;
            gap: 16px;
            color: inherit;
            font-size: 14px;
        }

        .object-detail-front-panels-control { flex-wrap: wrap; }
        .object-detail-front-panels-picker {
            display: inline-grid;
            width: max-content;
            max-width: 100%;
            min-width: 0;
        }
        .object-detail-front-panels-size {
            grid-area: 1 / 1;
            padding: 8px 22px;
            border: 1px solid transparent;
            visibility: hidden;
            white-space: pre;
            overflow: hidden;
            font: inherit;
        }
        .object-detail-front-panels-control select {
            min-width: 0;
            grid-area: 1 / 1;
            width: 100%;
            max-width: none;
            padding: 8px 22px;
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 8px;
            appearance: none;
            background: white url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'%3E%3Cpath d='m1 1 5 5 5-5' fill='none' stroke='%232a1f2c' stroke-width='1.5'/%3E%3C/svg%3E") no-repeat right 12px center;
            color: inherit;
            font: inherit;
        }

        .object-detail-material-source {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            min-width: 17px;
            height: 17px;
            margin: 0 6px 0 0;
            border: 1px solid rgba(42, 31, 44, 0.24);
            border-radius: 50%;
            color: rgba(42, 31, 44, 0.66);
            font-family: var(--font-mono);
            font-size: 10px;
            font-weight: 700;
            line-height: 1;
        }

        .object-detail-material-input {
            width: min(100%, 94px);
            min-height: 34px;
            border: 1px solid rgba(42, 31, 44, 0.16);
            border-radius: 8px;
            background: #FFFFFF;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            color: var(--color-text-strong);
        }

        .object-detail-material-input:focus-within {
            border-color: rgba(128, 73, 198, 0.58);
            box-shadow: 0 0 0 3px rgba(128, 73, 198, 0.14);
        }
        .object-detail-material-input[data-unit-price-edited] { border-color: var(--color-accent); }

        .object-detail-material-input .object-detail-cell-input {
            width: auto;
            min-width: 0;
            min-height: 32px;
            flex: 1 1 auto;
            border: 0;
            border-radius: 7px 0 0 7px;
            background: transparent;
            box-shadow: none;
            padding: 6px 4px 6px 10px;
        }

        .object-detail-material-input--bare .object-detail-cell-input {
            border-radius: 7px;
            padding-inline: 6px;
        }

        .object-detail-material-input--bare {
            width: min(100%, 76px);
        }

        .object-detail-material-input--required .object-detail-cell-input {
            display: flex;
            grid-column: 2;
            border-radius: 7px;
            padding: 0;
            line-height: 1.24;
            text-align: center;
        }

        .object-detail-material-input--required {
            display: inline-grid;
            grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
        }

        /* An empty editing host needs a line box for the native caret. */
        .object-detail-material-input .object-detail-cell-input:empty {
            display: block;
            height: 32px;
            line-height: 20px;
        }

        .object-detail-material-input--required .object-detail-cell-input:empty {
            line-height: 32px;
        }

        .object-detail-material-input--required > .object-detail-material-input-unit {
            grid-column: 3;
            justify-self: start;
        }

        .object-detail-material-input--required:focus-within .object-detail-cell-input {
            grid-column: 1 / -1;
            padding-inline: 4px;
        }

        .object-detail-material-input--required:focus-within .object-detail-material-input-unit {
            display: none;
        }

        .object-detail-table[data-section="material"] .object-detail-table-head {
            text-align: center;
        }

        .object-detail-table[data-section="material"] .object-detail-table-head:first-child {
            text-align: left;
        }

        .object-detail-material-edit-status {
            margin: 8px 0 0;
            text-align: right;
        }

        .object-detail-material-edit-status:empty { margin: 0; }

        .object-detail-material-edit-status {
            position: absolute;
            width: 1px;
            height: 1px;
            margin: 0;
            overflow: hidden;
            clip-path: inset(50%);
            white-space: nowrap;
        }

        .object-detail-material-save[data-save-error] {
            border-color: var(--color-danger, #b43b46);
        }

        .object-detail-footer-actions .object-detail-footer-button[data-save-locked] {
            background: #f7f7f7;
            border-color: rgba(42, 31, 44, 0.10);
            color: #9f9b9c !important;
            box-shadow: none;
            transition: none;
            cursor: wait;
        }

        .object-detail-material-save[data-saving]::before {
            content: "";
            display: inline-block;
            width: 14px;
            height: 14px;
            margin-right: 9px;
            border: 2px solid #BEDDF5;
            border-top-color: #2196F3;
            border-radius: 50%;
            animation: object-detail-saving-spin 0.8s linear infinite;
        }
        @keyframes object-detail-saving-spin {
            to { transform: rotate(360deg); }
        }
        .object-detail-material-save[data-saving]:disabled {
            opacity: 1;
        }
        .object-detail-material-save:disabled {
            opacity: 0.55;
            cursor: default;
        }

        .object-detail-footer-button.object-detail-material-save--saved:disabled {
            background: var(--color-success-bg);
            border-color: var(--color-success);
            color: var(--color-success);
            opacity: 1;
        }

        .object-detail-material-input-unit {
            margin-inline-start: 4px;
            pointer-events: none;
            color: rgba(42, 31, 44, 0.72);
            font-family: var(--font-mono);
            font-size: 10px;
            font-weight: 700;
        }

        .object-detail-purchase-unit {
            display: inline-flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 2px;
            max-width: 100%;
            text-align: center;
        }

        .object-detail-purchase-unit-kind,
        .object-detail-purchase-unit-dimensions {
            display: block;
        }

        .object-detail-purchase-unit-dimensions {
            white-space: nowrap;
        }

        .object-detail-cell-input--text {
            width: min(100%, 190px);
            font-size: 12px;
        }

        .stApp:has(.object-detail-footer-actions) {
            --object-detail-summary-bottom: 24px;
            --object-detail-action-gap: 24px;
        }

        /* Keep the shared fixed-Privacy reserve without stretching short cards. */
        .stApp:has(.object-detail-page-end) [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
            min-height: 0;
        }
        [data-testid="stElementContainer"]:has(.object-detail-page-end) {
            margin-top: 0;
        }
        /* Collapsed cost bands use natural flow; do not fill the viewport before Self Cost. */
        .stApp:not(:has(.object-detail-materials-band[open], [data-cost-band="labor"][open], .object-detail-overhead-band[open]))
        [data-testid="stElementContainer"]:has(.object-detail-page-end) {
            margin-top: 0;
        }
        [data-testid="stMarkdownContainer"]:has(.object-detail-page-end) {
            margin-bottom: 0;
        }

        /* Lazy native elements and zero-height bridges use a40px Streamlit
           skeleton. It is not business content or the workflow transition. */
        .stApp:has(.object-detail-shell) [data-testid="stSkeleton"][aria-hidden="true"] {
            display: none !important;
        }

        /* Keep the zero-height Streamlit bridges mounted without their layout gaps. */
        [data-testid="stElementContainer"]:has(.object-detail-footer-actions) ~ :is(
            [data-testid="stLayoutWrapper"]:has(.st-key-object_detail_navigation_bridges),
            [data-testid="stElementContainer"]:has(iframe[title="st.iframe"]),
            [data-testid="stElementContainer"]:has([data-costerly-screen="object_detail"]),
            [data-testid="stLayoutWrapper"]:has(.st-key-object_detail_material_edit),
            .st-key-object_detail_material_edit,
            [class*="st-key-object_detail_overlay"]
        ) {
            position: absolute;
            pointer-events: none;
        }

        .object-detail-final {
            display: grid;
            grid-template-columns: repeat(3, max-content);
            grid-template-rows: auto 15px 30px;
            gap: 7px 40px;
            align-items: baseline;
            justify-self: end;
            padding: 0;
            margin: 0;
        }
        .object-detail-final-title {
            grid-column: 1 / -1;
            grid-row: 1;
            margin-bottom: 5px;
            font: 700 16px/1.3 var(--font-mono);
            letter-spacing: 0;
            text-transform: none;
            white-space: nowrap;
            color: var(--color-text-strong);
            text-align: right;
            justify-self: end;
        }
        .object-detail-final-label {
            grid-row: 2;
            justify-self: end;
            align-self: start;
            font-size: 11px;
            line-height: 1.3;
            letter-spacing: 0;
            margin: 0;
            text-align: right;
            white-space: nowrap;
        }
        .object-detail-final-metric { display: contents; }
        .object-detail-final-metric:nth-child(2) > * { grid-column: 1; }
        .object-detail-final-metric:nth-child(3) > * { grid-column: 2; }
        .object-detail-final-metric:nth-child(4) > * { grid-column: 3; }
        .object-detail-final-value {
            grid-row: 3;
            justify-self: end;
            font: 400 18px/1.25 var(--font-mono);
            font-variant-numeric: tabular-nums;
            color: var(--color-text-strong);
            text-align: right;
            white-space: nowrap;
        }
        .object-detail-final-total {
            font-size: 26px;
            font-weight: 700;
            color: var(--color-accent);
        }

        .object-detail-footer-actions {
            display: grid;
            grid-auto-columns: minmax(0, 1fr);
            grid-auto-flow: column;
            gap: 18px;
            margin: 0 0 20px;
        }

        .st-key-object_detail_navigation_bridges {
            display: none !important;
        }

        .object-detail-footer-button {
            min-height: var(--button-height-lg);
            border-radius: var(--button-radius);
            border: 1px solid var(--button-secondary-border);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-family: var(--font-mono) !important;
            font-size: var(--button-font-size);
            font-weight: var(--button-font-weight);
            text-decoration: none;
            transition: background 140ms ease, border-color 140ms ease, color 140ms ease, opacity 140ms ease;
            cursor: pointer;
        }

        .object-detail-footer-button,
        .object-detail-footer-button:link,
        .object-detail-footer-button:visited,
        .object-detail-footer-button:hover,
        .object-detail-footer-button:focus,
        .object-detail-footer-button:active {
            text-decoration: none !important;
        }

        .object-detail-footer-button--secondary {
            background: var(--button-secondary-bg);
            color: var(--button-secondary-text);
        }

        .object-detail-footer-button--secondary:link,
        .object-detail-footer-button--secondary:visited,
        .object-detail-footer-button--secondary:hover,
        .object-detail-footer-button--secondary:focus,
        .object-detail-footer-button--secondary:active {
            color: var(--button-secondary-text) !important;
        }

        .object-detail-footer-button--secondary:hover {
            background: var(--button-secondary-bg-hover);
            border-color: var(--button-secondary-border);
        }

        .object-detail-footer-button--primary {
            background: var(--button-primary-bg);
            border-color: var(--button-primary-bg);
            color: var(--button-primary-text);
        }

        .object-detail-footer-button--primary:link,
        .object-detail-footer-button--primary:visited,
        .object-detail-footer-button--primary:hover,
        .object-detail-footer-button--primary:focus,
        .object-detail-footer-button--primary:active {
            color: var(--button-primary-text) !important;
        }

        .object-detail-footer-button--primary:hover {
            background: var(--button-primary-bg-hover);
            border-color: var(--button-primary-bg-hover);
            color: var(--button-primary-text);
        }

        .object-detail-footer-button[hidden] { display: none; }

        .object-detail-footer-button.object-detail-approved,
        .object-detail-footer-button.object-detail-approved:hover {
            background: var(--color-success-bg);
            border-color: var(--color-success);
            color: var(--color-success) !important;
            cursor: default;
        }

        [data-cost-band="part-coating"][hidden] { display: none !important; }

        @media (max-width: 760px) {
            .object-detail-hero,
            .object-detail-section-header,
            .object-detail-final,
            .object-detail-footer-actions {
                grid-template-columns: 1fr;
                row-gap: 14px;
            }

            .object-detail-footer-actions { grid-auto-flow: row; }

            .object-detail-preview-placeholder {
                width: min(240px, 100%);
            }

            .object-detail-header-card { grid-template-columns: 145px minmax(0, 1fr); gap: 16px; }
            .object-detail-header-card .object-detail-final {
                grid-column: 1 / -1;
                grid-template-columns: repeat(3, max-content);
                grid-template-rows: auto 15px 30px;
                gap: 7px 12px;
                justify-self: end;
            }
            .object-detail-header-card .object-detail-final-title { grid-column: 1 / -1; grid-row: 1; font-size: 16px; }
            .object-detail-header-card .object-detail-final-label { grid-row: 2; font-size: 11px; }
            .object-detail-header-card .object-detail-final-value { grid-row: 3; font-size: 18px; }
            .object-detail-header-card .object-detail-final-total { font-size: 26px; }
            .object-detail-work-row { --object-detail-work-indent: 6px; }
            .object-detail-work-row[data-labor-aggregate="true"] > .object-detail-work-body > .object-detail-work-row { --object-detail-work-indent: 12px; }
            .object-detail-work-row[data-cost-band="sheet-processing"] > .object-detail-work-body > .object-detail-work-row,
            .object-detail-work-row[data-cost-band="sheet-processing"] > .object-detail-work-body > [data-sheet-processing-content] > .object-detail-work-row { --object-detail-work-indent: 20px; }
            .object-detail-work-row[data-labor-detail="cnc"] > .object-detail-work-body > .object-detail-work-row { --object-detail-work-indent: 28px; }
            .object-detail-cnc-elements .object-detail-element-group { --object-detail-element-indent: 28px; }
            .object-detail-band-summary.object-detail-cost-summary { grid-template-columns: minmax(0, 1fr) 100px; }
            .object-detail-table {
                display: block;
                overflow-x: auto;
            }

            .object-detail-table-head-row,
            .object-detail-table-row {
                min-width: 760px;
            }

            .object-detail-table--cols-6[data-section="material"] :is(.object-detail-table-head-row, .object-detail-table-row) {
                min-width: 609px;
            }
            :is(.object-detail-work-row, .object-detail-material-group) > .object-detail-cost-summary .object-detail-cost-title { gap: 2px; padding-inline: 6px; }
            .object-detail-work-row[data-labor-aggregate="true"] > .object-detail-work-body > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title { padding-left: 12px; }
            .object-detail-work-row[data-cost-band="part-production"] > .object-detail-work-body > .object-detail-cnc-elements .object-detail-elements > summary { padding-left: 12px; }
            .object-detail-work-row[data-cost-band="sheet-processing"] > .object-detail-work-body > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title,
            .object-detail-work-row[data-cost-band="sheet-processing"] > .object-detail-work-body > [data-sheet-processing-content] > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title { padding-left: 20px; }
            .object-detail-work-row[data-labor-detail="cnc"] > .object-detail-work-body > .object-detail-work-row > :is(summary, .object-detail-leaf-summary) > .object-detail-cost-title { padding-left: 28px; }
            .object-detail-cnc-breakdown > .object-detail-disclosure-summary { padding-left: 32px; }
            .object-detail-disclosure-summary { padding-left: 20px; }
            .object-detail-cnc-elements .object-detail-element-group > summary { padding-left: var(--object-detail-element-indent); }
            .object-detail-overhead-band .object-detail-group-summary { min-width: 760px; }
            .object-detail-labor-table > :is(summary, .object-detail-leaf-summary), .object-detail-cost-column-headings, .object-detail-work-row > :is(summary, .object-detail-leaf-summary) { min-width: 609px; }
            .object-detail-cost-band:not([open]) > .object-detail-cost-summary {
                grid-template-columns: minmax(0, 1fr) 70px;
                min-width: 0;
            }
            .object-detail-cost-band:not([open]) > .object-detail-cost-summary > :not(:first-child):not(:last-child) { display: none; }
            .object-detail-labor-table > .object-detail-band-summary,
            .object-detail-labor-table:not([open]) > .object-detail-band-summary {
                grid-template-columns: minmax(0, 1fr) 70px 70px;
                min-width: 0;
            }
            .object-detail-labor-table:not([open]) > summary [data-labor-column="hours"] { display: flex; }
            .object-detail-labor-table > .object-detail-band-summary [data-labor-column="total"] { grid-column: 3; }

            .object-detail-elements-table .object-detail-table-head-row,
            .object-detail-elements-table .object-detail-table-row {
                min-width: 0;
            }

            .object-detail-elements-table .object-detail-table-cell,
            .object-detail-elements-table .object-detail-table-head {
                padding-inline: 8px;
                overflow-wrap: anywhere;
            }
        }

        /* V5.5: preserve all column and disclosure axes. Only material row
           height and the requested controls/second line are added. */
        .object-detail-materials-band .object-detail-table-row { position: relative; }
        .object-detail-materials-band .object-detail-table-row > .object-detail-table-cell { min-height: 48px; padding-block: 6.5px; }
        .object-detail-sheet-label-wrap { display: flex; align-items: center; min-width: 0; }
        .object-detail-material-label { display: flex; flex-direction: column; justify-content: center; min-width: 0; }
        .object-detail-material-usage { font-size: 12px; line-height: 1.24; font-style: italic; color: rgba(42,31,44,.62); }
        .object-detail-sheet-actions { display: inline-flex; gap: 2px; margin-right: 6px; flex: 0 0 auto; }
        .object-detail-sheet-action { display: inline-flex; align-items: center; justify-content: center;
            padding: 0; width: 17px; height: 17px; border: 0; background: transparent;
            color: rgba(42,31,44,.62); font: 400 14px/1 var(--font-mono); cursor: pointer; }
        .object-detail-sheet-action:disabled { opacity: .35; cursor: default; }
        .object-detail-sheet-action:hover:not(:disabled) { color: var(--color-accent); }
        .object-detail-table-row[data-purchase-excluded="true"] .object-detail-table-cell *, .object-detail-table-row[data-purchase-excluded="true"] .object-detail-table-cell, .object-detail-table-row[data-purchase-excluded="true"] .object-detail-cell-input, .object-detail-table-row[data-purchase-excluded="true"] .object-detail-cell-input * { color: rgba(42,31,44,.42) !important; -webkit-text-fill-color: currentColor; }
        .object-detail-table-row[data-purchase-excluded="true"]::after { content: ''; position: absolute;
            top: calc(50% - .5px); left: 0; right: 0; height: 1px; background: rgba(42,31,44,.35); pointer-events: none; }
        .object-detail-sheet-action svg { display:block; width:14px; height:14px; }
        .object-detail-sheet-action[data-options-pending] { color:transparent !important; position:relative; }
        .object-detail-sheet-action[data-options-pending]::after { content:'';position:absolute;width:14px;height:14px;border:2px solid #C9E1F1;border-top-color:#6CB8E3;border-radius:50%;animation:object-detail-options-spin .8s linear infinite; }
        @keyframes object-detail-options-spin { to { transform:rotate(360deg); } }
        .object-detail-sheet-editor { padding:12px; display:flex;flex-wrap:wrap;gap:12px;align-items:center;background:rgba(128,73,198,.045);border-bottom:1px solid rgba(42,31,44,.12); }
        .object-detail-sheet-route.object-detail-sheet-editor { padding-left:calc(var(--object-detail-work-indent) + 30px); }
        .object-detail-subcontracted-row > .object-detail-cost-title { padding-left:calc(var(--object-detail-work-indent) + 30px); }
        .object-detail-subcontracted-row > .object-detail-cost-title::before { content:none; }
        [data-cost-band="assembly"] > .object-detail-work-body > .object-detail-assembly-table {
            margin-left:calc(var(--object-detail-work-indent) + 30px);
            width:calc(100% - var(--object-detail-work-indent) - 30px);
        }
        @media (max-width: 640px) {
            .object-detail-sheet-route.object-detail-sheet-editor,
            .object-detail-subcontracted-row > .object-detail-cost-title { padding-left:calc(var(--object-detail-work-indent) + 32px); }
            [data-cost-band="assembly"] > .object-detail-work-body > .object-detail-assembly-table {
                margin-left:calc(var(--object-detail-work-indent) + 32px);
                width:calc(100% - var(--object-detail-work-indent) - 32px);
            }
        }
        .object-detail-sheet-select { display:inline-grid;position:relative;max-width:100%;min-width:0; }
        .object-detail-sheet-select-size { grid-area:1/1;visibility:hidden;white-space:nowrap;font:400 13px/1.24 var(--font-sans);padding:7px 26px; }
        .object-detail-sheet-editor select { grid-area:1/1;appearance:none;min-width:0;width:100%;color:inherit;background:white;border:1px solid rgba(42,31,44,.18);border-radius:6px;padding:7px 25px;min-height:34px;font:400 13px/1.24 var(--font-sans); }
        .object-detail-sheet-select::after { content:'';position:absolute;right:14px;top:calc(50% - 5px);width:7px;height:7px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:rotate(45deg);pointer-events:none; }
        .object-detail-sheet-editor-actions { display:flex;align-items:center;gap:12px; }
        .object-detail-sheet-editor button { font:400 13px/1.24 var(--font-mono);min-height:34px;padding:6px 12px;color:inherit;background:white;border:1px solid rgba(42,31,44,.18);border-radius:6px; }
        .object-detail-extra-placeholder { display:block;margin:10px 12px;padding:7px 12px;border:1px solid rgba(42,31,44,.18);
            border-radius:6px;background:white;color:inherit;font:400 13px/1.24 var(--font-mono);cursor:pointer; }
        .object-detail-extra-placeholder[data-options-pending]::before { content:'';display:inline-block;vertical-align:middle;margin-right:8px;width:14px;height:14px;border:2px solid #C9E1F1;border-top-color:#6CB8E3;border-radius:50%;animation:object-detail-options-spin .8s linear infinite; }
        .object-detail-addition-editor { min-height:64px;line-height:1.24; }
        .object-detail-sheet-editor select:focus { outline:none;border-color:rgba(128,73,198,.58);box-shadow:0 0 0 3px rgba(128,73,198,.14); }
        [data-addition-editor="work"] { position:relative; }
        .object-detail-addition-work-title { position:absolute;left:21px;color:rgba(42,31,44,.62);font:700 13px/1.24 var(--font-mono);text-transform:uppercase; }
        @media(max-width:760px) { [data-addition-editor="work"] { flex-wrap:wrap !important; } .object-detail-addition-work-title { position:static;flex-basis:100%; } }
        .object-detail-composer-quantity { flex:0 0 94px; }
        .object-detail-composer-quantity .object-detail-cell-input:empty { min-width:1ch; }
        [data-addition-editor="work"] { flex-wrap:nowrap; }
        @media(min-width:761px) { [data-addition-editor="work"] .object-detail-composer-quantity { margin-inline-start:var(--addition-work-offset,0px); } }
        </style>
        """,
        unsafe_allow_html=True,
    )
