from __future__ import annotations

import streamlit as st


def apply_projects_css() -> None:
    st.markdown(
        """
        <style>
        .projects-screen-active { display: none; }
        .stApp:has(.projects-screen-active) .costerly-app-header { display: none !important; }
        .stApp:has(.projects-screen-active) .block-container {
            width: min(1180px, calc(100vw - 48px));
            max-width: 1180px;
            padding-top: 42px !important;
            padding-bottom: 80px;
        }
        .projects-title {
            margin: 0 0 30px;
            color: var(--color-text-strong);
            font-family: var(--font-sans);
            font-size: clamp(34px, 4vw, 48px);
            line-height: 1.05;
            letter-spacing: -0.04em;
        }
        .st-key-costerly_screen_header { margin-bottom: 30px; }
        .projects-table-card {
            background: var(--color-surface);
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 16px;
            overflow: hidden;
        }
        .projects-partner + .projects-partner {
            border-top: 1px solid rgba(42, 31, 44, 0.12);
        }
        .projects-partner > summary {
            min-height: 64px;
            display: flex;
            align-items: center;
            gap: 14px;
            padding: 0 22px;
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
            margin-left: auto;
            color: rgba(42, 31, 44, 0.52);
            font-size: 13px;
            font-weight: 650;
        }
        .projects-projects-body {
            border-top: 1px solid rgba(42, 31, 44, 0.12);
            background: rgba(248, 246, 248, 0.72);
        }
        .projects-project-row {
            display: grid;
            grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
            align-items: center;
            column-gap: 18px;
            padding: 0 22px 0 54px;
            min-height: 58px;
            border-top: 1px solid rgba(42, 31, 44, 0.09);
            color: rgba(42, 31, 44, 0.76);
            font-size: 14px;
            overflow-wrap: anywhere;
        }
        .projects-project:first-child .projects-project-row { border-top: 0; }
        .projects-client { color: rgba(42, 31, 44, 0.68); }
        .projects-client bdi { margin-inline-start: 4px; }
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
            border-top: 1px solid rgba(42, 31, 44, 0.09);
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
        .projects-project-name::before { content:"›"; margin-right:10px; font-size:22px; }
        .projects-project[open] > summary .projects-project-name::before { content:"⌄"; }
        .projects-history { padding:0 22px 14px 54px; }
        .projects-file,.projects-calculation,.projects-version { border-top:1px solid rgba(42,31,44,.1); }
        .projects-file > summary,.projects-calculation > summary,.projects-version > summary {
            min-height:48px; display:flex; align-items:center; gap:16px; cursor:pointer;
            list-style:none; overflow-wrap:anywhere; font-size:14px; color:var(--color-text-strong);
        }
        .projects-file > summary::-webkit-details-marker,.projects-calculation > summary::-webkit-details-marker,
        .projects-version > summary::-webkit-details-marker { display:none; }
        .projects-file-name::before,.projects-version > summary > [data-disclosure-title]::before {
            content:"›"; flex:none; font-size:22px; color:rgba(42,31,44,.52);
        }
        .projects-file[open] > summary .projects-file-name::before,
        .projects-version[open] > summary > [data-disclosure-title]::before { content:"⌄"; }
        .projects-file-name,.projects-version > summary > [data-disclosure-title] { display:inline-flex; align-items:center; gap:16px; min-width:0; }
        .projects-table-card details[open] > summary[data-projects-disclosure] { cursor:default; }
        .projects-table-card [data-disclosure-title] { cursor:pointer; }
        .projects-calculations,.projects-version-list { margin-left:20px; }
        .projects-version > summary > .projects-total { margin-left:auto; }
        .projects-version > summary > .projects-pdf-link,.projects-version > summary > .projects-pdf-empty { width:40px; text-align:right; }
        .projects-objects { width:100%; table-layout:fixed; border-collapse:collapse; font-size:13px; margin-bottom:14px; }
        .projects-objects th,.projects-objects td { padding:10px; text-align:right; border-top:1px solid rgba(42,31,44,.08); }
        .projects-objects th:first-child,.projects-objects td:first-child { text-align:left; overflow-wrap:anywhere; }
        .projects-objects th:nth-child(2) { width:10%; }
        .projects-objects th:nth-child(3) { width:19%; }
        .projects-objects th:nth-child(4) { width:15%; }
        .projects-objects th { color:rgba(42,31,44,.52); font-weight:600; }
        .projects-objects td:nth-child(n+3) { white-space:nowrap; }
        .projects-objects small { display:block; color:rgba(42,31,44,.52); margin-top:3px; }
        .st-key-projects_open_review_bridges { display:none; }
        .projects-grouping-label { margin:0 0 12px; color:rgba(42,31,44,.52); font-size:13px; }
        .projects-version-label { min-width:0; overflow-wrap:anywhere; }
        .projects-version-source { display:block; font-size:12px; font-weight:400; color:rgba(42,31,44,.52); }
        .projects-subversions { margin-left:22px; }
        .projects-version-row { min-height:48px; display:flex; align-items:center; gap:16px; overflow-wrap:anywhere; font-size:14px; color:var(--color-text-strong); }
        .projects-version-row > .projects-total { margin-left:auto; }
        .projects-version-row > .projects-pdf-link,.projects-version-row > .projects-pdf-empty { width:40px; text-align:right; }
        .projects-version-leaf .projects-version-row { padding-left:0; }
        .projects-open-review { display:inline-flex; align-items:center; justify-content:center; min-height:34px; padding:5px 10px; border:1px solid rgba(42,31,44,.16); border-radius:6px; color:var(--color-text-strong); background:var(--color-surface); font-size:13px; text-decoration:none; white-space:nowrap; }
        .projects-open-review:hover { border-color:var(--color-primary); }
        .projects-version-label:has(.projects-combine-choice) { display:flex; align-items:center; gap:9px; }
        .projects-version-label[data-disclosure-title]:has(.projects-combine-choice)::before { margin-right:7px; }
        .projects-combine-choice { accent-color:var(--color-primary); width:15px; height:15px; flex:none; cursor:pointer; }
        .projects-choice-locked .projects-version-label { opacity:.52; }
        .projects-combine-actions { display:flex; justify-content:flex-end; padding:9px 0; }
        .projects-combine-actions[hidden] { display:none; }
        .projects-combine.costerly-workflow-button {
            display:inline-flex; align-items:center; justify-content:center;
            min-width:min(100%, 240px); padding:0 24px; cursor:pointer;
            text-transform:none !important;
        }
        .projects-version-menu { position:relative; margin-left:2px; }
        .projects-version-menu > summary { list-style:none; border:0; background:none; padding:5px 8px; font-size:16px; line-height:1.25; cursor:pointer; }
        .projects-version-menu > summary::-webkit-details-marker { display:none; }
        .projects-version-menu-panel { position:absolute; z-index:5; right:0; top:100%; display:grid; min-width:140px; padding:5px; border:1px solid var(--color-border); border-radius:7px; background:var(--color-surface); box-shadow:0 5px 14px #261b3030; text-align:left; }
        .projects-version-menu-panel > * { padding:6px; text-align:left; border:none; background:transparent; white-space:nowrap; font-size:13px; }
        .projects-version-menu-panel > button { cursor:pointer; }
        .projects-version-menu-panel > button:hover { background:#f2eaf7; }
        .projects-delete-estimate { color:#a13d3d; }

        @media (max-width: 640px) {
            .projects-project-row,.projects-history { padding-inline:16px; }
            .projects-version-list,.projects-subversions { margin-left:10px; }
            .projects-version-row,.projects-version > summary { flex-wrap:wrap; gap:6px 10px; }
            .projects-objects { font-size:12px; }
            .projects-objects th,.projects-objects td { padding:8px 4px; }
            .projects-objects th:nth-child(3),.projects-objects th:nth-child(4) { width:22%; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
