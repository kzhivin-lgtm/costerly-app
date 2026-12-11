from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

FONT_DIR = Path("assets/fonts")


@lru_cache(maxsize=None)
def _font_data_uri(file_name: str) -> str:
    font_bytes = (FONT_DIR / file_name).read_bytes()
    encoded = base64.b64encode(font_bytes).decode("ascii")
    return f"data:font/woff2;base64,{encoded}"

def apply_base_css() -> None:
    """Install global Costerly AI design tokens and Streamlit base overrides.

    Called once from app.py before routing to a screen. Screen-specific CSS
    belongs in styles/upload.py, styles/post_upload.py, or screen modules.
    """

    garet_book_src = _font_data_uri("Garet-Book.woff2")
    garet_heavy_src = _font_data_uri("Garet-Heavy.woff2")

    st.markdown(
        """
        <style>
        __WORKFLOW_STATUS_CSS__
        __ACTION_FEEDBACK_CSS__

        @font-face {
            font-family: "Garet";
            src: url("__GARET_BOOK_SRC__") format("woff2");
            font-weight: 400 600;
            font-style: normal;
            font-display: swap;
        }

        @font-face {
            font-family: "Garet";
            src: url("__GARET_HEAVY_SRC__") format("woff2");
            font-weight: 700 900;
            font-style: normal;
            font-display: swap;
        }

        :root {
            color-scheme: light !important;
            /* Primitive brand palette */
            --primitive-warm-bg: #F1EFEF;
            --primitive-purple-500: #8049C6;
            --primitive-dark-900: #2A1F2C;
            --primitive-white: #FFFFFF;

            /* Primitive neutral palette */
            --primitive-ink-900: #17191C;
            --primitive-ink-700: #3D4046;
            --primitive-ink-500: #6B6F76;
            --primitive-ink-400: #9AA0A6;
            --primitive-line-300: #D9DCE0;
            --primitive-line-200: #E8EAED;

            /* Primitive feedback palette */
            --primitive-success-100: #E4F3EC;
            --primitive-success-500: #1F8A5B;
            --primitive-danger-100: #FBE9E8;
            --primitive-danger-500: #D6453F;

            /* Primitive upload interaction palette */
            --primitive-upload-lilac: #E8D9FF;
            --primitive-upload-peach: #FFE1D2;
            --primitive-upload-orange: #FF8A3D;
            --primitive-interaction-blue: #4F8FCB;
            --primitive-progress-blue: #2F80ED;

            /* Typography */
            --font-brand: "Space Grotesk", Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            --font-sans: "Space Grotesk", Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;

            /* Spacing scale */
            --space-1: 4px;
            --space-2: 8px;
            --space-3: 12px;
            --space-4: 16px;
            --space-5: 24px;
            --space-6: 32px;
            --space-8: 48px;

            /* Profile action rhythm: final field/content to its full-width action. */
            --profile-action-gap: var(--space-6);

            /* Radius scale */
            --radius-sm: 4px;
            --radius-md: 6px;
            --radius-lg: 8px;

            /* Shared layout tokens */
            --primary-panel-width: 600px;
            --upload-width: var(--primary-panel-width);
            --upload-height: 300px;
            --post-upload-width: min(960px, calc(100vw - 56px));
            --post-upload-top: 73px;
            --post-upload-screen-top: 26px;
            --processing-stage-top: var(--post-upload-top);
            /* Fixed Privacy footer (46px) and the shared content gap (26px). */
            --post-upload-bottom: 72px;
            --post-upload-title-size: 40px;
            --post-upload-title-line-height: 1.1;
            --post-upload-title-margin-bottom: var(--space-5);
            --post-upload-heading-gap: 28px;
            --post-upload-subtitle-margin-top: calc(-1 * var(--space-3));
            --post-upload-subtitle-margin-bottom: var(--space-3);
            --post-upload-subtitle-width: 760px;
            --progress-height: 12px;
            --app-header-top: clamp(72px, 10vh, 104px);
            --app-header-width: min(323px, 70vw);
            --app-content-top: clamp(132px, 14vh, 158px);

            /* Shared button tokens */
            --button-height-md: 44px;
            --button-height-lg: 56px;
            --button-radius: 10px;
            --button-font-size: 16px;
            --button-font-weight: 700;
            --button-primary-bg: var(--color-accent);
            --button-primary-bg-hover: #6F3CB4;
            --button-primary-text: #FFFFFF;
            --button-secondary-bg: #FFFFFF;
            --button-secondary-bg-hover: #FAF8FC;
            --button-secondary-text: rgba(42, 31, 44, 0.74);
            --button-secondary-border: rgba(42, 31, 44, 0.18);
            --button-danger-bg-hover: var(--color-danger-bg);
            --button-danger-text-hover: var(--color-danger);
            --button-danger-border-hover: rgba(214, 69, 63, 0.48);

            /* Shared input tokens */
            --input-height-md: 46px;
            --input-radius: 10px;
            --input-bg: #FFFFFF;
            --input-border: rgba(42, 31, 44, 0.18);
            --input-text: #17131C;
            --input-placeholder: rgba(42, 31, 44, 0.42);
            --input-focus-border: rgba(128, 73, 198, 0.72);
            --input-focus-ring: rgba(128, 73, 198, 0.14);
            --input-font-size: 18px;
            --input-font-weight: 500;
            --input-line-height: 1.2;
            --input-padding-y: 8px;
            --input-padding-x: 12px;
            --input-strong-font-size: 24px;
            --input-strong-font-weight: 800;
            --input-strong-letter-spacing: -0.035em;
            --input-compact-font-size: 22px;
            --input-compact-font-weight: 700;

            /* Shared review card rhythm */
            --review-card-gap: 20px;
        }


        :root,
        [data-costerly-theme="light"] {
            --color-bg: var(--primitive-warm-bg);
            --color-surface: var(--primitive-white);
            --color-text: var(--primitive-ink-900);
            --color-text-strong: var(--primitive-dark-900);
            --color-text-muted: var(--primitive-ink-500);
            --color-text-soft: var(--primitive-ink-400);
            --color-border: var(--primitive-line-300);
            --color-border-soft: var(--primitive-line-200);
            --color-accent: var(--primitive-purple-500);
            --color-accent-dark: var(--primitive-purple-900);
            --color-success-bg: var(--primitive-success-100);
            --color-success: var(--primitive-success-500);
            --color-danger-bg: var(--primitive-danger-100);
            --color-danger: var(--primitive-danger-500);
            --color-upload-lilac: var(--primitive-upload-lilac);
            --color-upload-peach: var(--primitive-upload-peach);
            --color-upload-orange: var(--primitive-upload-orange);
            --color-interaction-blue: var(--primitive-interaction-blue);
            --color-progress-blue: var(--primitive-progress-blue);
        }

        [data-costerly-theme="dark"] {
            /* Reserved for future dark theme. Values intentionally match light. */
            --color-bg: var(--primitive-warm-bg);
            --color-surface: var(--primitive-white);
            --color-text: var(--primitive-ink-900);
            --color-text-strong: var(--primitive-dark-900);
            --color-text-muted: var(--primitive-ink-500);
            --color-text-soft: var(--primitive-ink-400);
            --color-border: var(--primitive-line-300);
            --color-border-soft: var(--primitive-line-200);
            --color-accent: var(--primitive-purple-500);
            --color-accent-dark: var(--primitive-purple-900);
            --color-success-bg: var(--primitive-success-100);
            --color-success: var(--primitive-success-500);
            --color-danger-bg: var(--primitive-danger-100);
            --color-danger: var(--primitive-danger-500);
            --color-upload-lilac: var(--primitive-upload-lilac);
            --color-upload-peach: var(--primitive-upload-peach);
            --color-upload-orange: var(--primitive-upload-orange);
            --color-interaction-blue: var(--primitive-interaction-blue);
            --color-progress-blue: var(--primitive-progress-blue);
        }

        :root {
            /* Backward-compatible aliases while old CSS is migrated. */
            --bg: var(--color-bg);
            --surface: var(--color-surface);
            --accent-500: var(--color-accent);
            --ink-900: var(--color-text);
            --ink-700: var(--primitive-ink-700);
            --ink-500: var(--color-text-muted);
            --ink-400: var(--color-text-soft);
            --line-300: var(--color-border);
            --line-200: var(--color-border-soft);
            --mono: var(--font-mono);
            --sans: var(--font-sans);
            --orange: var(--color-accent);
            --s1: var(--space-1);
            --s2: var(--space-2);
            --s3: var(--space-3);
            --s4: var(--space-4);
            --s5: var(--space-5);
            --s6: var(--space-6);
            --s8: var(--space-8);
            --r-sm: var(--radius-sm);
            --r-md: var(--radius-md);
            --r-lg: var(--radius-lg);
        }

        html,
        body,
        .stApp,
        [data-testid="stAppViewContainer"] {
            color-scheme: light !important;
            background: var(--color-bg) !important;
            color: var(--color-text) !important;
            font-family: var(--font-sans) !important;
        }

        .costerly-app-header {
            position: fixed;
            top: var(--app-header-top);
            left: 50%;
            z-index: 900;
            width: var(--app-header-width);
            transform: translateX(-50%);
            pointer-events: none;
        }

        .costerly-app-header img {
            display: block;
            width: 100%;
            height: auto;
        }

        .stApp [data-testid="stElementContainer"]:has(.costerly-app-header) {
            height: 0 !important;
            min-height: 0 !important;
            margin: 0 !important;
            overflow: visible !important;
        }

        [class*="st-key-costerly_header_controls"] {
            position: fixed !important;
            top: calc(var(--app-header-top) + 15px);
            right: max(28px, calc((100vw - var(--post-upload-width)) / 2));
            z-index: 950;
            width: fit-content !important;
            max-width: calc(100vw - 56px);
            opacity: 0.58;
            transition: opacity 140ms ease;
        }

        [class*="st-key-costerly_header_controls"]:hover,
        [class*="st-key-costerly_header_controls"]:focus-within {
            opacity: 1;
        }

        /* The primary container, not Streamlit's generated columns, owns the
           header geometry. Its height is the title height, so top:50% puts the
           centre of the 30px action rail on the title's centre line. */
        .st-key-costerly_screen_header_primary {
            position: relative !important;
            min-height: 56px;
            overflow: visible !important;
        }

        .stApp:has(.company-profile-active) .st-key-costerly_screen_header_primary [class*="st-key-costerly_header_controls"],
        .stApp:has(#costerly-file-review-screen-active) .st-key-costerly_screen_header_primary [class*="st-key-costerly_header_controls"],
        .stApp:has(.objects-estimation-header) .st-key-costerly_screen_header_primary [class*="st-key-costerly_header_controls"],
        .stApp:has(.object-detail-shell) .st-key-costerly_screen_header_primary [class*="st-key-costerly_header_controls"],
        .stApp:has(.projects-screen-active) .st-key-costerly_screen_header_primary [class*="st-key-costerly_header_controls"],
        .stApp:has(.platform-admin-active) .st-key-costerly_screen_header_primary [class*="st-key-costerly_header_controls"] {
            position: absolute !important;
            top: 50% !important;
            right: 0 !important;
            z-index: 1;
            width: fit-content !important;
            max-width: none;
            opacity: 1;
            pointer-events: auto;
            transform: translateY(-50%) !important;
        }

        .st-key-costerly_screen_header .projects-title,
        .st-key-costerly_screen_header .post-upload-title,
        .st-key-costerly_screen_header .company-profile-heading h1,
        .st-key-costerly_screen_header .platform-admin-heading h1 {
            margin-top: 0 !important;
            margin-bottom: 0 !important;
        }

        [class*="st-key-costerly_header_controls"] [data-testid="stHorizontalBlock"] {
            width: fit-content !important;
            gap: 6px;
            height: 30px !important;
            align-items: center !important;
        }

        [class*="st-key-costerly_header_controls"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            flex: 0 0 auto !important;
            width: auto !important;
            min-width: 0 !important;
        }

        [class*="st-key-costerly_header_controls"] [data-testid="stVerticalBlock"] {
            gap: 0 !important;
            min-height: 30px !important;
            justify-content: center !important;
        }

        [class*="st-key-costerly_header_controls"] button {
            width: auto !important;
            height: 30px !important;
            min-height: 30px !important;
            max-height: 30px !important;
            padding: 0 7px !important;
            border-radius: 8px !important;
            font-family: var(--font-sans) !important;
            font-size: 10px !important;
            font-weight: 700 !important;
            text-transform: none !important;
            background: rgba(255, 255, 255, 0.92) !important;
            backdrop-filter: blur(10px);
        }

        [class*="st-key-costerly_header_controls"] button p {
            white-space: nowrap !important;
        }

        [class*="st-key-costerly_header_controls"] [data-testid="stColumn"]:last-child button {
            width: 30px !important;
            min-width: 30px !important;
            padding: 0 !important;
        }

        [class*="st-key-costerly_header_controls"] [data-testid="stColumn"]:last-child button p {
            font-size: 0 !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            height: 14px !important;
            margin: 0 !important;
            line-height: 1 !important;
        }

        .stApp [class*="st-key-costerly_header_controls"] [data-testid="stColumn"]:last-child div[data-testid="stButton"] button {
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
        }

        [class*="st-key-costerly_header_controls"] [data-testid="stColumn"]:last-child button p::before {
            content: "";
            display: block;
            flex: 0 0 14px;
            width: 14px;
            height: 14px;
            margin-right: 0;
            background: currentColor;
            -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M10 4H5.8A1.8 1.8 0 0 0 4 5.8v12.4A1.8 1.8 0 0 0 5.8 20H10'/%3E%3Cpath d='M14 8l4 4-4 4'/%3E%3Cpath d='M8 12h10'/%3E%3C/svg%3E") center / contain no-repeat;
            mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M10 4H5.8A1.8 1.8 0 0 0 4 5.8v12.4A1.8 1.8 0 0 0 5.8 20H10'/%3E%3Cpath d='M14 8l4 4-4 4'/%3E%3Cpath d='M8 12h10'/%3E%3C/svg%3E") center / contain no-repeat;
        }

        #MainMenu,
        footer,
        header[data-testid="stHeader"],
        div[data-testid="stToolbar"],
        div[data-testid="stDecoration"],
        div[data-testid="stStatusWidget"],
        div[data-testid="stDeployButton"],
        #GithubIcon,
        .viewerBadge_container__1QSob,
        .viewerBadge_link__1S137,
        .viewerBadge_text__1JaDK,
        .styles_viewerBadge__1yB5_ {
            display: none !important;
            visibility: hidden !important;
            height: 0 !important;
            min-height: 0 !important;
            max-height: 0 !important;
        }

        button[title="View fullscreen"],
        button[title="Fullscreen"],
        button[aria-label="View fullscreen"],
        button[aria-label="Fullscreen"],
        div[data-testid="stImage"] button {
            display: none !important;
            visibility: hidden !important;
        }

        [data-testid="stSidebar"] {
            display: none;
        }

        .block-container,
        [data-testid="stMainBlockContainer"] {
            max-width: 960px;
            padding-top: 56px;
            padding-bottom: 56px;
        }

        .stApp:not(:has(.upload-screen-active)) .block-container,
        .stApp:not(:has(.upload-screen-active)) [data-testid="stMainBlockContainer"] {
            width: var(--post-upload-width) !important;
            max-width: none !important;
            margin-left: auto !important;
            margin-right: auto !important;
            padding-top: var(--post-upload-screen-top) !important;
            padding-left: 0 !important;
            padding-right: 0 !important;
            padding-bottom: var(--post-upload-bottom) !important;
            background: var(--color-bg) !important;
        }

        .stApp:has(:is(.company-profile-active, .projects-screen-active)) .block-container {
            padding-top: 34px !important;
        }

        .stApp:has(:is(.company-profile-active, .projects-screen-active)) .costerly-app-header,
        .stApp:has(:is(.company-profile-active, .projects-screen-active))
        [data-testid="stElementContainer"]:has(.costerly-app-header),
        .stApp:has(:is(.company-profile-active, .projects-screen-active))
        [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]
        > [data-testid="stElementContainer"]:has(:is(style, .company-profile-active, .projects-screen-active)) {
            display: none !important;
        }

        /* Closing actions follow content at every zoom. Keep the fixed-Privacy
           reserve; unused viewport space belongs below the complete content. */
        .stApp:is(:has(.st-key-objects_actions), :has(.st-key-file_review_actions))
        [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
            min-height: 0;
        }
        [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] >
        [data-testid="stLayoutWrapper"]:is(:has(.st-key-objects_actions), :has(.st-key-file_review_actions)) {
            margin-top: 0;
        }
        [data-testid="stLayoutWrapper"]:is(:has(.st-key-objects_actions), :has(.st-key-file_review_actions)) ~
        [data-testid="stElementContainer"]:is(:has(iframe), :has([data-costerly-screen])) {
            position: absolute;
            pointer-events: none;
        }

        .post-upload-shell {
            width: 100%;
            margin: 0;
            padding: 0;
            background: var(--color-bg);
        }

        .post-upload-stage {
            position: fixed;
            inset: 0;
            z-index: 2147482500;
            background: var(--color-bg);
            color: var(--color-text-strong);
            box-sizing: border-box;
            overflow: auto;
        }

        .post-upload-stage__inner {
            width: var(--post-upload-width);
            max-width: none;
            margin-left: auto;
            margin-right: auto;
            padding-top: var(--processing-stage-top);
            padding-left: 0;
            padding-right: 0;
            padding-bottom: var(--post-upload-bottom);
            box-sizing: border-box;
            background: var(--color-bg);
        }

        .post-upload-stage__slow {
            display: none;
            margin-top: var(--space-5);
            color: rgba(42, 31, 44, 0.62);
            font-size: 14px;
            line-height: 1.45;
        }

        .post-upload-stage__error {
            margin-top: 14px;
            color: var(--color-danger, #B42318);
            font-size: 14px;
            line-height: 1.45;
        }

        .post-upload-stage__timer {
            margin-top: var(--space-3);
            color: rgba(42, 31, 44, 0.68);
            font-family: var(--font-mono);
            font-size: 14px;
            font-variant-numeric: tabular-nums;
        }

        .post-upload-stage[data-slow="true"] .post-upload-stage__slow {
            display: block;
        }

        .post-upload-title {
            font-family: var(--font-mono) !important;
            color: var(--color-accent) !important;
            font-size: var(--post-upload-title-size) !important;
            line-height: var(--post-upload-title-line-height) !important;
            font-weight: 500 !important;
            letter-spacing: -0.02em !important;
            margin: 0 0 var(--post-upload-title-margin-bottom) 0 !important;
            padding: 0 !important;
        }

        /* Processing and workflow headings share the brand mark and ink. */
        .workflow-title {
            position: relative;
            overflow: visible;
            color: var(--color-accent-dark) !important;
        }

        .workflow-title-primary {
            position: relative;
            display: inline-block;
            padding-left: 1.38em;
        }

        /* Move the complete title, preserving its mark/text gap. Visible SVG
           artwork starts at x=19.4823 in a 120px artboard, scaled to 1.12em. */
        .processing-stage .workflow-title-primary,
        .post-upload-shell:has(> #costerly-file-review-screen-active) .workflow-title-primary,
        .object-detail-shell .workflow-title-primary {
            transform: translateX(-0.1818348em);
        }

        .workflow-title-mark {
            position: absolute;
            left: 0;
            top: 50%;
            width: 1.12em;
            height: 1.12em;
            transform: translateY(-50%);
            display: inline-flex;
            align-items: center;
            justify-content: center;
        }

        .workflow-title-mark img {
            display: block;
            width: 100%;
            height: 100%;
        }

        .costerly-section-heading {
            /* Align the visible mark, excluding the SVG's left artboard margin. */
            transform: translateX(-6.818805px);
            display: flex;
            align-items: center;
            gap: 8px;
            min-height: 56px;
        }
        .costerly-section-heading h1 {
            margin: 0;
            color: var(--color-text-strong);
            font-family: var(--font-sans);
            font-size: clamp(32px, 4vw, 46px);
            line-height: 1.05;
            letter-spacing: -0.045em;
        }
        .costerly-section-mark,
        .costerly-section-mark svg {
            display: block;
            width: 42px;
            height: 42px;
            flex: 0 0 42px;
        }
        .costerly-section-mark { transform: translateY(3px); }

        .object-detail-object-name {
            color: var(--color-accent) !important;
        }

        .post-upload-shell:not(:has(.post-upload-subtitle)) .post-upload-title {
            margin-bottom: 0 !important;
        }

        .post-upload-subtitle {
            color: var(--color-text-muted) !important;
            font-family: var(--font-sans) !important;
            font-size: 14px !important;
            line-height: 1.5 !important;
            margin: var(--post-upload-subtitle-margin-top) 0 var(--post-upload-subtitle-margin-bottom) 0 !important;
            max-width: var(--post-upload-subtitle-width) !important;
        }

        .post-upload-stage .post-upload-subtitle {
            color: rgba(42, 31, 44, 0.58) !important;
            font-family: var(--font-mono) !important;
            font-size: 22px !important;
            line-height: 1.2 !important;
            font-weight: 700 !important;
            letter-spacing: 0.08em !important;
            text-transform: uppercase !important;
            margin-top: 14px !important;
            max-width: none !important;
            white-space: nowrap !important;
        }

        .post-upload-stage .custom-progress-track {
            margin-top: var(--post-upload-heading-gap);
        }

        .custom-progress-track {
            width: 100%;
            height: var(--progress-height);
            border-radius: 999px;
            background: #D85A5A;
            overflow: hidden;
        }

        .custom-progress-fill {
            height: 100%;
            min-width: 0;
            border-radius: 999px;
            background: var(--color-progress-blue);
            transition: width 140ms linear;
        }


        /* Labor V4.1, scoped to the accepted Processing sketch. */
        .post-upload-stage.processing-stage .post-upload-subtitle {
            font-size: 18px !important;
            font-weight: 400 !important;
            line-height: 1.5 !important;
            letter-spacing: 0 !important;
            text-transform: none !important;
            color: #706674 !important;
            margin-top: 24px !important;
            white-space: normal !important;
        }

        .post-upload-stage.processing-stage .post-upload-stage__timer {
            display: inline-block;
            margin: 0 0 0 20px;
            font: inherit;
            color: inherit;
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }

        .post-upload-stage.processing-stage .custom-progress-track {
            background: #E2DCE9;
        }

        .post-upload-stage.processing-stage .custom-progress-fill {
            background: var(--color-accent);
            transition: width 200ms linear;
        }

        @media (prefers-reduced-motion: reduce) {
            .post-upload-stage.processing-stage .custom-progress-fill {
                transition: none;
            }
        }

        .custom-progress-fill.is-running {
            background: linear-gradient(
                90deg,
                var(--color-progress-blue) 0%,
                #68A7FF 52%,
                var(--color-progress-blue) 100%
            );
        }

        /* Transport-only component: its native loading shell is never content.
           Keep this in base CSS so route deltas cannot expose a40px skeleton
           before Object-specific CSS and its root have been reconciled. */
        .st-key-object_detail_material_edit [data-testid="stSkeleton"] {
            display: none !important;
        }

        button,
        input,
        textarea,
        select {
            font-family: var(--font-sans) !important;
        }

        /* Keep the vertical axis for all fields. The horizontal axis follows
           the value type, including formatted numbers in text controls. */
        .stApp input:where(:not([type="checkbox"], [type="radio"], [type="file"], [type="range"], [type="hidden"])),
        .stApp textarea,
        .stApp [contenteditable="true"][role="textbox"] {
            text-align: left !important;
        }

        .stApp [contenteditable="true"][role="textbox"] {
            display: flex;
            align-items: center;
            justify-content: left;
        }

        .stApp :is(input[type="number"], select, [inputmode="numeric"], [inputmode="decimal"]) {
            text-align: center !important;
        }
        .stApp [contenteditable="true"][role="textbox"]:is([inputmode="numeric"], [inputmode="decimal"]) {
            text-align: center !important;
            justify-content: center;
        }

        div[data-testid="stButton"] button,
        div[data-testid="stFormSubmitButton"] button,
        button.costerly-workflow-button {
            min-height: var(--button-height-lg) !important;
            border-radius: var(--button-radius) !important;
            font-family: var(--font-mono) !important;
            font-size: var(--button-font-size) !important;
            font-weight: var(--button-font-weight) !important;
            text-transform: uppercase !important;
            border: 1px solid var(--button-secondary-border) !important;
            transition: background 140ms ease, border-color 140ms ease, color 140ms ease, opacity 140ms ease !important;
        }

        div[data-testid="stButton"] button[kind="primary"] {
            background: var(--button-primary-bg) !important;
            color: var(--button-primary-text) !important;
            border-color: var(--button-primary-bg) !important;
        }

        div[data-testid="stButton"] button[kind="primary"]:hover {
            background: var(--button-primary-bg-hover) !important;
            border-color: var(--button-primary-bg-hover) !important;
            color: var(--button-primary-text) !important;
        }

        div[data-testid="stButton"] button[kind="secondary"],
        div[data-testid="stFormSubmitButton"] button,
        button.costerly-workflow-button[kind="secondary"] {
            background: var(--button-secondary-bg) !important;
            color: var(--button-secondary-text) !important;
            border-color: var(--button-secondary-border) !important;
        }

        div[data-testid="stButton"] button[kind="secondary"]:hover,
        div[data-testid="stFormSubmitButton"] button:hover,
        button.costerly-workflow-button[kind="secondary"]:hover {
            background: var(--button-secondary-bg-hover) !important;
            color: var(--color-text-strong) !important;
            border-color: rgba(128, 73, 198, 0.34) !important;
        }

        div[data-testid="stButton"] button:disabled,
        div[data-testid="stButton"] button[disabled],
        div[data-testid="stFormSubmitButton"] button:disabled,
        div[data-testid="stFormSubmitButton"] button[disabled],
        button.costerly-workflow-button:disabled {
            opacity: 0.56 !important;
            cursor: not-allowed !important;
        }

        /* V4.5: shared action roles. Native Markdown label wrappers have
           their own font, so apply the role to the actual text as well. */
        .stApp :is(.st-key-file_review_actions, .st-key-file_review_back_to_upload,
                   .st-key-objects_actions, .object-detail-footer-actions) :is(button, a) {
            --workflow-action-weight: 400;
            --workflow-action-case: none;
            font-family: var(--font-mono) !important;
            font-size: var(--button-font-size) !important;
            font-weight: var(--workflow-action-weight) !important;
            text-transform: var(--workflow-action-case) !important;
        }
        .stApp :is(.st-key-file_review_actions, .st-key-file_review_back_to_upload,
                   .st-key-objects_actions, .object-detail-footer-actions) :is(button, a) p {
            font-family: var(--font-mono) !important;
            font-size: var(--button-font-size) !important;
            font-weight: var(--workflow-action-weight) !important;
            text-transform: var(--workflow-action-case) !important;
        }
        .stApp :is(.st-key-file_review_actions, .st-key-objects_actions,
                   .object-detail-footer-actions) :is([kind="primary"], .object-detail-footer-button--primary) {
            --workflow-action-weight: 700;
            --workflow-action-case: uppercase;
        }

        /* This must follow the global button contract above. The shared
           header is intentionally compact on every non-Processing screen. */
        .stApp [class*="st-key-costerly_header_controls"] div[data-testid="stButton"] button {
            width: auto !important;
            height: 30px !important;
            min-height: 30px !important;
            max-height: 30px !important;
            padding: 0 7px !important;
            font-family: var(--font-sans) !important;
            font-size: 10px !important;
            font-weight: 700 !important;
            text-transform: none !important;
        }

        @media (max-width: 760px) {
            .costerly-section-heading h1 { font-size: 32px; }
            .costerly-section-mark,
            .costerly-section-mark svg { width: 36px; height: 36px; flex-basis: 36px; }
            .stApp:has(:is(.company-profile-active, .projects-screen-active))
            .st-key-costerly_screen_header_primary [class*="st-key-costerly_header_controls"] {
                position: static !important;
                width: 100% !important;
                overflow: visible;
                transform: none !important;
            }
            .stApp:has(:is(.company-profile-active, .projects-screen-active))
            .st-key-costerly_screen_header_primary [class*="st-key-costerly_header_controls"] [data-testid="stHorizontalBlock"] {
                width: 100% !important;
                height: auto !important;
                flex-wrap: wrap;
            }

            :root {
                --upload-width: min(92vw, 600px);
                --upload-height: 180px;
                --post-upload-width: calc(100vw - 32px);
                --post-upload-top: 56px;
                --post-upload-title-size: clamp(30px, 9vw, 40px);
                --app-header-top: 64px;
                --app-header-width: min(248px, 66vw);
                --app-content-top: 132px;
            }

            .costerly-app-header {
                top: var(--app-header-top);
                width: var(--app-header-width);
            }

            [class*="st-key-costerly_header_controls"] {
                top: calc(var(--app-header-top) + 8px);
                right: 14px;
                width: calc(100vw - 28px) !important;
                overflow-x: auto;
            }

            .block-container,
            [data-testid="stMainBlockContainer"] {
                max-width: 100% !important;
                padding-left: var(--space-4) !important;
                padding-right: var(--space-4) !important;
            }
        }

        /* Global native-control contracts. Keep these final so Streamlit's
           generated primary-color rules cannot restore their default red. */
        .stApp [data-testid="stCheckbox"][data-selected="true"]
        > label > div:first-of-type,
        .stApp [data-testid="stCheckbox"]
        > label[data-selected="true"] > div:first-of-type,
        .stApp [data-testid="stCheckbox"]
        label[data-baseweb="checkbox"].costerly-checkbox-checked
        > span:first-child {
            border-color: var(--color-interaction-blue) !important;
            background-color: var(--color-interaction-blue) !important;
        }

        .stApp [data-testid="stCheckbox"]
        label[data-baseweb="checkbox"].costerly-checkbox-focused
        > span:first-child {
            outline: 3px solid rgba(79, 143, 203, 0.28) !important;
        }

        </style>
        """

        .replace("__WORKFLOW_STATUS_CSS__", (Path(__file__).resolve().parents[1] / "ui/workflow_status.css").read_text())
        .replace("__ACTION_FEEDBACK_CSS__", (Path(__file__).resolve().parents[1] / "ui/action_feedback.css").read_text())
        .replace("__GARET_BOOK_SRC__", garet_book_src)
        .replace("__GARET_HEAVY_SRC__", garet_heavy_src),
        unsafe_allow_html=True,
    )
    components.html(
        r"""
        <script>
        (() => {
          const doc = window.parent.document;

          function syncCheckbox(label) {
            const input = label.querySelector('input[type="checkbox"]');
            if (!input) return;
            label.classList.toggle('costerly-checkbox-checked', input.checked);
            label.classList.toggle(
              'costerly-checkbox-focused',
              input === doc.activeElement && input.matches(':focus-visible')
            );
            if (input.dataset.costerlyGlobalCheckboxBound === '1') return;
            input.dataset.costerlyGlobalCheckboxBound = '1';
            input.addEventListener('change', () => syncCheckbox(label));
            input.addEventListener('focus', () => syncCheckbox(label));
            input.addEventListener('blur', () => syncCheckbox(label));
          }

          function refresh() {
            doc.querySelectorAll(
              '[data-testid="stCheckbox"] label[data-baseweb="checkbox"]'
            ).forEach(syncCheckbox);
          }

          refresh();
          const observer = new MutationObserver(refresh);
          observer.observe(doc.body, {
            childList: true,
            subtree: true,
            attributes: true,
            attributeFilter: ['checked', 'aria-checked']
          });
          window.addEventListener(
            'beforeunload',
            () => observer.disconnect(),
            {once: true}
          );
        })();
        </script>
        """,
        height=0,
        width=0,
    )
