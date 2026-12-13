from __future__ import annotations

import streamlit as st


def apply_file_review_css() -> None:
    """Install File Review-specific card and object list styling."""
    st.markdown(
        """
        <style>
        .stApp:has(.file-review-summary-card-marker) [data-testid="InputInstructions"],
        .stApp:has(.file-review-summary-card-marker) [data-testid="stInputInstructions"],
        .stApp:has(.file-review-summary-card-marker) [class*="InputInstructions"] {
            display: none !important;
        }

        .file-review-timing-row {
            display: flex;
            flex-wrap: wrap;
            gap: 10px 24px;
            min-height: 36px;
            align-items: center;
            align-content: center;
            color: rgba(42, 31, 44, 0.7);
            font-family: var(--font-mono);
            font-size: 13px;
            font-variant-numeric: tabular-nums;
        }

        .file-review-timing-row strong {
            color: var(--color-text);
            font-weight: 700;
        }

        .file-review-card {
            width: 100%;
            background: var(--color-surface);
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 16px;
            box-shadow: 0 14px 28px rgba(0, 0, 0, 0.055);
            padding: 32px 34px 26px 34px;
            box-sizing: border-box;
            color: var(--color-text-strong);
            margin: 0 !important;
        }

        .file-review-title-card-shell-marker,
        .file-review-summary-card-marker {
            display: none !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-title-card-shell-marker) {
            gap: var(--post-upload-heading-gap) !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-title-card-shell-marker)
            > div[data-testid="stElementContainer"]:has(.file-review-title-card-shell-marker),
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-summary-card-marker)
            > div[data-testid="stElementContainer"]:has(.file-review-summary-card-marker) {
            display: none !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-summary-card-marker) {
            width: 100%;
            background: var(--color-surface);
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 16px;
            box-shadow: 0 14px 28px rgba(0, 0, 0, 0.055);
            padding: 32px 32px 24px;
            box-sizing: border-box;
            color: var(--color-text-strong);
            gap: 16px !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-summary-card-marker)
            [data-testid="stTextInput"] {
            margin: 0;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-summary-card-marker)
            [data-testid="stTextInputRootElement"],
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-summary-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="input"] {
            height: 52px !important;
            min-height: 52px !important;
            box-sizing: border-box;
            border: 1px solid #CEC5D1 !important;
            border-radius: var(--input-radius) !important;
            background: var(--input-bg) !important;
            box-shadow: none !important;
            outline: none !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-summary-card-marker)
            [data-testid="stTextInputRootElement"]:focus-within,
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-summary-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="input"]:focus-within {
            border-color: var(--input-focus-border) !important;
            box-shadow: 0 0 0 3px var(--input-focus-ring) !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-summary-card-marker)
            [data-testid="stTextInput"] input {
            height: 50px !important;
            min-height: 0 !important;
            color: var(--input-text) !important;
            background: transparent !important;
            border: 0 !important;
            outline: 0 !important;
            font-family: var(--font-sans) !important;
            font-size: 16px !important;
            line-height: 1.2 !important;
            font-weight: 600 !important;
            padding: 0 16px !important;
            box-shadow: none !important;
        }

        .stApp [class*="st-key-file_review_metadata_row_"] input:not([type="checkbox"]):not([type="radio"]):not([type="file"]):not([type="range"]):not([type="hidden"]),
        .stApp [class*="st-key-file_review_object_main_"] input[aria-label="Object name"]:not([type="checkbox"]):not([type="radio"]):not([type="file"]):not([type="range"]):not([type="hidden"]) {
            text-align: left !important;
        }

        /* Display-only. Native values, autocomplete, edit acknowledgements and
           the existing deferred publication timer remain authoritative. */
        :is([class*="st-key-file_review_metadata_row_"]:has(.file-review-label[data-working])
              [data-testid="stTextInput"]:has(input[value="Unknown" i]),
            [class*="st-key-file_review_object_row_"]:has(.file-review-preview-slot[data-working])
              [data-testid="stTextInput"]:has(input[aria-label="Object name"][value^="Object " i])
        ):not(:focus-within) {
            position: relative;
            & input { -webkit-text-fill-color: transparent !important; }
            &::after {
                content: "working...";
                pointer-events: none;
                position: absolute;
                left: 16px;
                top: 50%;
                transform: translateY(-50%);
                color: var(--input-placeholder);
                font: 600 16px/1.2 var(--font-sans);
                animation: costerly-object-loading-dots 1.2s step-end infinite;
            }
        }
        @media (prefers-reduced-motion: reduce) {
            [class*="st-key-file_review_"]:has([data-working])
              [data-testid="stTextInput"]:not(:focus-within)::after { animation: none !important; }
        }

        .file-review-title-card-shell {
            display: flex;
            flex-direction: column;
            gap: var(--post-upload-heading-gap);
            margin: 0;
            padding: 0;
        }

        div[data-testid="stElementContainer"]:has(.file-review-card),
        div[data-testid="stElementContainer"]:has(.file-review-detected-title) {
            margin-top: 0 !important;
            margin-bottom: 0 !important;
        }

        .file-review-summary-grid {
            display: grid;
            grid-template-columns: max-content minmax(0, 1fr);
            column-gap: 24px;
            row-gap: 14px;
            align-items: baseline;
        }

        .file-review-label,
        .file-review-section-title,
        .file-review-meta-title {
            font-family: var(--font-mono);
            font-size: 16px;
            line-height: 1.25;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: rgba(42, 31, 44, 0.58);
        }

        .file-review-label {
            min-height: 52px;
            display: flex;
            align-items: center;
            letter-spacing: 0.08em;
            color: rgba(42, 31, 44, 0.54);
        }

        .file-review-value {
            font-size: 18px;
            line-height: 1.28;
            font-weight: 700;
            letter-spacing: -0.015em;
            color: var(--color-text-strong);
        }

        .file-review-divider {
            height: 1px;
            background: rgba(42, 31, 44, 0.14);
            margin: 24px 0 20px 0;
        }

        .file-review-section-title {
            margin: 0 0 10px 0;
        }

        .file-review-missing-list,
        .file-review-object-notes-list {
            margin: 0 0 0 22px;
            padding: 0;
            color: var(--color-text-strong);
        }

        .file-review-missing-list li {
            font-size: 16px;
            line-height: 1.42;
            margin: 3px 0;
            padding-left: 2px;
        }

        .file-review-meta-summary {
            min-height: 52px;
            list-style: none;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 12px;
            margin: 0;
            padding: 0;
            user-select: none;
        }

        .file-review-meta-summary::-webkit-details-marker {
            display: none;
        }

        .file-review-meta-summary::before {
            content: "▾";
            font-size: 28px;
            line-height: 1;
            color: rgba(42, 31, 44, 0.60);
        }

        .file-review-meta-details:not([open]) .file-review-meta-summary::before {
            content: "▸";
        }

        .file-review-meta-table {
            margin-top: 12px;
            border-top: 1px solid rgba(42, 31, 44, 0.10);
        }

        .file-review-meta-row {
            display: grid;
            grid-template-columns: 190px minmax(0, 1fr);
            column-gap: 14px;
            min-height: 27px;
            padding: 5px 0;
            border-bottom: 1px solid rgba(42, 31, 44, 0.08);
            align-items: center;
        }

        .file-review-meta-key {
            font-size: 14px;
            line-height: 1.2;
            color: rgba(42, 31, 44, 0.52);
        }

        .file-review-meta-value {
            font-size: 14px;
            line-height: 1.2;
            color: var(--color-text-strong);
            font-weight: 500;
            overflow-wrap: anywhere;
        }

        .file-review-detected-title {
            font-family: var(--font-mono) !important;
            color: var(--color-accent-dark) !important;
            font-size: var(--post-upload-title-size) !important;
            line-height: var(--post-upload-title-line-height) !important;
            font-weight: 500 !important;
            letter-spacing: -0.02em !important;
            margin: var(--space-6) 0 var(--post-upload-heading-gap) 0 !important;
            padding: 0 !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker) {
            width: 100%;
            background: var(--color-surface);
            border: 1px solid rgba(42, 31, 44, 0.14);
            border-radius: 16px;
            box-shadow: 0 14px 28px rgba(0, 0, 0, 0.055);
            padding: 32px;
            gap: 16px !important;
            box-sizing: border-box;
            color: var(--color-text-strong);
            margin: 0 0 var(--review-card-gap) 0;
        }

        .file-review-object-card-marker {
            display: none;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            > div[data-testid="stElementContainer"]:has(.file-review-object-card-marker) {
            display: none;
        }

        .file-review-top-label {
            height: calc(14px * 1.2);
            margin: 0;
            color: rgba(42, 31, 44, 0.52);
            font-size: 14px;
            line-height: 1.2;
        }

        .file-review-top-label-center {
            text-align: center;
        }

        .file-review-top-label-warning {
            color: var(--color-danger);
        }

        .file-review-top-label-empty {
            visibility: hidden;
        }

        .file-review-preview-slot {
            width: 100%;
            display: flex;
            justify-content: flex-start;
        }

        .file-review-preview-box,
        .file-review-preview-placeholder {
            width: 145px;
            height: 145px;
            flex: 0 0 auto;
            box-sizing: border-box;
            border-radius: 8px;
            overflow: hidden;
        }

        .file-review-preview-box {
            border: 1px solid rgba(42, 31, 44, 0.14);
            background: #fff;
        }

        .file-review-preview-box img {
            display: block;
            width: 100%;
            height: 100%;
            object-fit: contain;
        }

        .file-review-preview-placeholder {
            display: flex;
            align-items: center;
            justify-content: center;
            border: 1px solid rgba(42, 31, 44, 0.12);
            background: rgba(42, 31, 44, 0.035);
        }

        .file-review-preview-spinner {
            width: 20px;
            height: 20px;
            box-sizing: border-box;
            border: 2px solid rgba(42, 31, 44, 0.18);
            border-top-color: rgba(42, 31, 44, 0.66);
            border-radius: 50%;
            animation: file-review-preview-spin 800ms linear infinite;
        }

        @keyframes file-review-preview-spin {
            to { transform: rotate(360deg); }
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] {
            margin: 0;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInputRootElement"],
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="input"] {
            height: 46px;
            min-height: 46px;
            box-sizing: border-box;
            border: 1px solid var(--input-border) !important;
            border-radius: var(--input-radius) !important;
            background: var(--input-bg) !important;
            box-shadow: none !important;
            outline: none !important;
            transition: border-color 140ms ease, box-shadow 140ms ease;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInputRootElement"]::before,
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInputRootElement"]::after,
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="input"]::before,
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="input"]::after {
            border: 0 !important;
            box-shadow: none !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="input"] > div,
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="base-input"] {
            background: transparent !important;
            border-radius: var(--input-radius) !important;
            border: 0 !important;
            box-shadow: none !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInputRootElement"][aria-invalid="true"],
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="input"][aria-invalid="true"],
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="base-input"][aria-invalid="true"] {
            border-color: var(--input-border) !important;
            box-shadow: none !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInputRootElement"]:focus-within,
        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] div[data-baseweb="input"]:focus-within {
            border-color: var(--input-focus-border) !important;
            box-shadow: 0 0 0 3px var(--input-focus-ring) !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] input {
            height: 44px;
            min-height: 0;
            color: var(--input-text) !important;
            background: transparent !important;
            border: 0 !important;
            outline: 0 !important;
            font-family: var(--font-sans) !important;
            font-size: var(--input-strong-font-size);
            line-height: var(--input-line-height);
            font-weight: 700;
            letter-spacing: var(--input-strong-letter-spacing);
            padding: var(--input-padding-y) var(--input-padding-x) !important;
            box-shadow: none !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            [data-testid="stTextInput"] input::placeholder {
            color: var(--input-placeholder) !important;
            opacity: 1 !important;
        }

        :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker)
            input[aria-label="QTY"] {
            font-size: var(--input-compact-font-size);
            font-weight: var(--input-compact-font-weight);
            text-align: center !important;
            padding-left: var(--input-padding-x) !important;
            padding-right: var(--input-padding-x) !important;
        }

        :is(.st-key-file_review_missing_card, :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker))
            [data-testid="stButton"] button {
            height: 46px !important;
            min-height: 46px !important;
            border: 1px solid rgba(42, 31, 44, 0.18) !important;
            border-radius: var(--button-radius) !important;
            background: var(--button-secondary-bg) !important;
            color: rgba(42, 31, 44, 0.72) !important;
            font-family: var(--font-sans) !important;
            font-size: 14px !important;
            font-weight: 400 !important;
            text-transform: uppercase !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            padding: 0 18px !important;
            line-height: 1 !important;
        }

        :is(.st-key-file_review_missing_card, :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker))
            [data-testid="stButton"] button:not(:disabled):hover {
            border-color: rgba(214, 69, 63, 0.48) !important;
            background: var(--color-danger-bg) !important;
            color: var(--color-danger) !important;
        }

        :is(.st-key-file_review_missing_card, :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker))
            [data-testid="stButton"] button:disabled {
            opacity: 0.55;
            cursor: not-allowed;
        }

        .file-review-native-conf-value {
            min-height: var(--input-height-md);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: var(--input-compact-font-size);
            line-height: var(--input-line-height);
            font-weight: var(--input-compact-font-weight);
            color: #17131C;
        }

        .file-review-native-ignored {
            margin-top: 12px;
            color: var(--color-danger);
            font-size: 14px;
            font-weight: 700;
        }

        .file-review-object-detail-grid {
            display: grid;
            grid-template-columns: max-content minmax(0, 1fr);
            column-gap: 24px;
            row-gap: 14px;
            align-items: baseline;
        }

        .file-review-object-notes-list li {
            font-size: 16px;
            line-height: 1.42;
            margin: 3px 0;
            padding-left: 2px;
        }

        .st-key-file_review_missing_card {
            width: 100%;
            border: 1px solid rgba(42, 31, 44, 0.12);
            border-radius: 16px;
            background: var(--color-surface);
            box-shadow: 0 14px 28px rgba(0, 0, 0, 0.055);
            padding: 32px;
            margin: 0;
        }

        .st-key-file_review_missing_card {
            margin-bottom: 12px;
        }

        .file-review-missing-title {
            font-family: var(--font-mono);
            color: rgba(42, 31, 44, 0.58);
            font-size: 16px;
            line-height: 1.25;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        @media (max-width: 540px) {
            [class*="st-key-file_review_metadata_row_"] {
                flex-direction: column;
                align-items: stretch !important;
                gap: 8px !important;
            }
            [class*="st-key-file_review_metadata_row_"] > div {
                width: 100% !important;
                flex-basis: auto !important;
            }
            .file-review-label { min-height: 0; }
            [class*="st-key-file_review_object_row_"] {
                flex-direction: column;
                align-items: stretch !important;
            }
            [class*="st-key-file_review_object_row_"] > div {
                width: 100% !important;
                flex-basis: auto !important;
            }
            .file-review-preview-slot { justify-content: center; }
        }

        @media (max-width: 760px) {
            .file-review-card,
            :is(div[data-testid="stVerticalBlock"], div[data-testid="stVerticalBlockBorderWrapper"]):has(> div[data-testid="stElementContainer"] .file-review-object-card-marker),
            .st-key-file_review_missing_card {
                padding: 26px 22px 24px 22px;
                border-radius: 14px;
            }

            .file-review-summary-grid,
            .file-review-meta-row,
            .file-review-object-detail-grid {
                grid-template-columns: 1fr;
                row-gap: 8px;
            }

            .file-review-value {
                font-size: 17px;
            }
        }
        .st-key-file_review_metadata_runtime { display: none !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )
