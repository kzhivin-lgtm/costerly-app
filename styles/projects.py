from __future__ import annotations

import streamlit as st


def apply_projects_css() -> None:
    st.markdown(
        """
        <style>
        .projects-table-card {
            --projects-edge: 22px;
            background: var(--color-surface);
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 16px;
        }
        .projects-partner > summary {
            min-height: 64px;
            display: flex;
            align-items: center;
            gap: 14px;
            padding: 0 var(--projects-edge);
            cursor: pointer;
            list-style: none;
            color: var(--color-text-strong);
        }
        .projects-partner > summary::-webkit-details-marker { display: none; }
        .projects-partner-name::before {
            content: "›";
            flex: 0 0 18px;
            width: 18px;
            font-size: 26px;
            line-height: 1;
            color: rgba(42, 31, 44, 0.52);
            transform: rotate(0deg);
            transition: transform 120ms ease;
        }
        .projects-partner[open] > summary .projects-partner-name::before { transform: rotate(90deg); }
        .projects-partner-name { display: inline-flex; align-items: center; gap: 14px; font-size: 17px; font-weight: 750; }
        .projects-partner-count {
            color: rgba(42, 31, 44, 0.52);
            font-size: 13px;
            font-weight: 650;
        }
        .projects-projects-body {
            background: rgba(248, 246, 248, 0.72);
        }
        .projects-partner:last-child > .projects-projects-body { border-radius: 0 0 16px 16px; }
        .projects-project-row {
            display: grid;
            grid-template-columns: minmax(0, 1fr);
            align-items: center;
            padding: 0 var(--projects-edge) 0 54px;
            min-height: 58px;
            color: rgba(42, 31, 44, 0.76);
            font-size: 14px;
            overflow-wrap: anywhere;
        }
        .projects-project-name { width: fit-content; max-width: 100%; color: var(--color-text-strong); font-weight: 700; }
        .projects-total { color: var(--color-text-strong); font-weight: 700; white-space: nowrap; }
        .projects-pdf-link { color: var(--color-primary); font-weight: 750; text-decoration: none; }
        .projects-pdf-link:hover { text-decoration: underline; }
        .projects-pdf-empty { color: rgba(42, 31, 44, 0.38); }
        .projects-partner-empty {
            min-height: 58px;
            display: flex;
            align-items: center;
            padding: 0 54px;
            color: rgba(42, 31, 44, 0.52);
        }
        .projects-empty {
            padding: 54px 28px;
            text-align: center;
            color: rgba(42, 31, 44, 0.58);
            background: var(--color-surface);
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 16px;
        }
        .projects-project > summary { list-style: none; cursor: pointer; }
        .projects-project > summary::-webkit-details-marker { display:none; }
        .projects-project-name::before { content:"›"; display:inline-block; vertical-align:middle; line-height:1; margin-right:10px; font-size:22px; }
        .projects-project[open] > summary .projects-project-name::before { content:"⌄"; transform:translateY(-2px); }
        .projects-history { padding:0 var(--projects-edge) var(--projects-edge) 76px; }
        .projects-file > summary {
            min-height:48px; display:flex; align-items:center; gap:12px; cursor:pointer;
            list-style:none; overflow-wrap:anywhere; font-size:14px; color:var(--color-text-strong);
        }
        .projects-file > summary::-webkit-details-marker { display:none; }
        .projects-file-name::before {
            content:"›"; flex:none; font-size:22px; line-height:1; color:rgba(42,31,44,.52);
        }
        .projects-file[open] > summary .projects-file-name::before { content:"⌄"; transform:translateY(-2px); }
        .projects-file-name { display:inline-flex; align-items:center; gap:12px; min-width:0; }
        .projects-file-name > span:first-child { min-width:0; }
        .projects-file-selected { color:var(--color-primary); flex:none; }
        .projects-file[open] > summary .projects-file-selected,
        .projects-file-selected[hidden] { display:none; }
        .projects-file-name,.projects-version-source,.projects-objects .projects-object-name { color:var(--color-text-strong); font-weight:700; }
        .projects-table-card details[open] > summary[data-projects-disclosure] { cursor:default; }
        .projects-table-card [data-disclosure-title] { cursor:pointer; }
        .projects-version-list { margin-left:22px; }
        .projects-version + .projects-version { margin-top:14px; }
        .projects-objects-frame { overflow-x:auto; }
        .projects-objects { width:100%; min-width:370px; table-layout:fixed; border-collapse:collapse; font-size:13px; margin:0; }
        .projects-objects th,.projects-objects td { padding:7px 10px; text-align:right; border-top:1px solid rgba(42,31,44,.08); }
        .projects-objects th:first-child { text-align:left; overflow-wrap:anywhere; }
        .projects-objects thead th { padding-block:5px; color:rgba(42,31,44,.64); font-weight:600; white-space:nowrap; }
        .projects-objects th:nth-child(2) { width:13%; }
        .projects-objects th:nth-child(3) { width:27%; }
        .projects-objects th:nth-child(4) { width:24%; }
        .projects-objects td { white-space:nowrap; }
        .projects-quantity-short { display:none; }
        .projects-price-breakdown { width:min(100%, 248px); margin:8px 0 0 auto; padding:0; font-size:13px; font-variant-numeric:tabular-nums; }
        .projects-price-breakdown > div { display:flex; justify-content:space-between; gap:12px; padding:1px 0; }
        .projects-price-breakdown dt { color:rgba(42,31,44,.64); }
        .projects-price-breakdown dd { margin:0; color:var(--color-text-strong); }
        .projects-price-breakdown .projects-grand-total { border-top:1px solid var(--color-border); margin-top:4px; padding-top:4px; padding-bottom:0; font-weight:750; }
        .projects-price-breakdown .projects-grand-total dt { color:var(--color-text-strong); }
        .st-key-projects_open_review_bridges { display:none; }
        .projects-grouping-label { margin:0 0 12px; color:rgba(42,31,44,.52); font-size:13px; }
        .projects-version-label { display:flex; align-items:center; gap:9px; min-width:0; overflow-wrap:anywhere; }
        .projects-version-label strong { white-space:nowrap; }
        .projects-version-source { display:block; font-size:12px; }
        .projects-version-row { min-height:48px; display:flex; align-items:center; gap:16px; overflow-wrap:anywhere; font-size:14px; color:var(--color-text-strong); }
        .projects-version-meta {
            display:grid; grid-template-columns:16ch 13ch 40px 32px;
            flex:none; align-items:center; gap:16px; margin-inline-start:auto;
            font-variant-numeric:tabular-nums;
        }
        .projects-version-date { color:rgba(42,31,44,.62); white-space:nowrap; font-variant-numeric:tabular-nums; }
        .projects-version-meta > .projects-total { text-align:right; white-space:normal; overflow-wrap:anywhere; }
        .projects-version-meta > .projects-pdf-link,.projects-version-meta > .projects-pdf-empty { text-align:right; }
        .projects-version-leaf .projects-version-row { padding-left:0; }
        .projects-open-review { display:inline-flex; align-items:center; justify-content:center; min-height:34px; padding:5px 10px; border:1px solid rgba(42,31,44,.16); border-radius:6px; color:var(--color-text-strong); background:var(--color-surface); font-size:13px; text-decoration:none; white-space:nowrap; }
        .projects-open-review:hover { border-color:var(--color-primary); }
        .projects-combine-choice { accent-color:var(--color-primary); width:15px; height:15px; margin:0; flex:none; cursor:pointer; }
        .projects-combine-choice:disabled {
            appearance:none; background:#ece9ee; border:1px solid #d8d2db; border-radius:3px;
            cursor:not-allowed;
        }
        .projects-combine-actions { display:flex; flex-wrap:wrap; align-items:center; gap:12px; justify-content:flex-end; padding:9px 0; }
        .projects-combine-actions[hidden] { display:none; }
        .projects-combine-count { color:rgba(42,31,44,.68); font-size:13px; }
        .projects-combine.costerly-workflow-button {
            display:inline-flex; align-items:center; justify-content:center;
            min-width:min(100%, 240px); padding:0 24px; cursor:pointer;
            text-transform:none !important;
        }
        .projects-version-menu { position:relative; margin-left:2px; }
        .projects-version-meta > .projects-version-menu { justify-self:end; margin-left:0; }
        .projects-version-menu > summary { list-style:none; border:0; background:none; padding:5px 8px; font-size:16px; line-height:1.25; cursor:pointer; }
        .projects-version-menu > summary::-webkit-details-marker { display:none; }
        .projects-version-menu-panel { position:absolute; z-index:5; right:0; top:100%; display:grid; min-width:140px; padding:5px; border:1px solid var(--color-border); border-radius:7px; background:var(--color-surface); box-shadow:0 5px 14px #261b3030; text-align:left; }
        .projects-version-menu-panel > * { padding:6px; text-align:left; border:none; background:transparent; white-space:nowrap; font-size:13px; }
        .projects-version-menu-panel > button { cursor:pointer; }
        .projects-version-menu-panel > button:hover { background:#f2eaf7; }
        .projects-delete-estimate { color:#a13d3d; }

        @media (max-width: 640px) {
            .projects-table-card { --projects-edge:16px; }
            .projects-project-row { padding-inline:var(--projects-edge); }
            .projects-history { padding-inline-start:28px; }
            .projects-version-list { margin-left:10px; }
            .projects-file > summary,.projects-version-row { flex-wrap:wrap; gap:6px 10px; padding-block:4px; }
            .projects-version-meta { grid-template-columns:15ch 12ch 2em 1.75em; gap:8px; font-size:12px; }
            .projects-version-meta > .projects-version-menu > summary { padding-inline:3px; }
            .projects-objects { font-size:11px; min-width:300px; }
            .projects-objects th,.projects-objects td { padding-inline:4px; }
            .projects-objects th:nth-child(2) { width:23px; }
            .projects-objects th:nth-child(3) { width:113px; }
            .projects-objects th:nth-child(4) { width:90px; }
            .projects-quantity-full { display:none; }
            .projects-quantity-short { display:inline; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
