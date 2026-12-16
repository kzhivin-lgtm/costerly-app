from __future__ import annotations

import html
import base64
from functools import lru_cache
from pathlib import Path
from typing import Callable

import streamlit as st

from styles.post_upload import apply_post_upload_css


@lru_cache(maxsize=2)
def _workflow_mark_src(*, align_left: bool = False) -> str:
    """Return the brand mark without adding a network request to a header."""
    mark = Path("assets/brand/costelry_mark_indigo.svg").read_bytes()
    if align_left:
        # The source artwork occupies x=19.4823..105 in its 120px artboard.
        # Crop only horizontal whitespace, retaining its vertical scale.
        mark = mark.replace(b'width="120"', b'width="85.5177"', 1).replace(
            b'viewBox="0 0 120 120"', b'viewBox="19.4823 0 85.5177 120"', 1)
    return "data:image/svg+xml;base64," + base64.b64encode(mark).decode("ascii")


def _workflow_title_html(title: str, *, align_mark_left: bool = False, waiting: bool = False) -> str:
    """Place the workflow mark before the full, established title text."""
    title_html=html.escape(title)
    if waiting and title.endswith(('…','...')):
        prefix=title[:-1] if title.endswith('…') else title[:-3]
        title_html=html.escape(prefix)+'<span class="costerly-waiting-dots">…</span>'
    return (
        '<span class="workflow-title-primary">'
        '<span class="workflow-title-mark" aria-hidden="true">'
        f'<img src="{_workflow_mark_src(align_left=align_mark_left)}" alt="">'
        '</span>'
        f'<span class="workflow-title-text">{title_html}</span>'
        '</span>'
    )


def section_heading_html(title: str, *, heading_class: str, mark_class: str = "") -> str:
    try:
        mark = Path("assets/brand/costelry_mark_indigo.svg").read_text()
    except OSError:
        mark = ""
    return (
        f'<div class="costerly-section-heading {heading_class}">'
        f'<div class="costerly-section-mark {mark_class}" aria-hidden="true">{mark}</div>'
        f'<h1>{html.escape(title)}</h1></div>'
    )


def render_invalid_invitation() -> None:
    """Use the same status layout as the public shell without showing login controls."""
    st.markdown(
        """
        <style>
        #invalid-invitation {
            position: fixed; inset: 0 0 46px; display: flex; flex-direction: column;
            align-items: center; justify-content: center; gap: 14px; padding: 20px;
            background: #F1EFEF; text-align: center; text-wrap: balance;
        }
        #invalid-invitation .invitation-heading {
            display: flex; align-items: center; justify-content: center; gap: 12px;
            padding: 0; margin: 0; color: #3B2E48; font: 400 24px/1.18 "IBM Plex Mono", monospace;
            letter-spacing: -.045em;
        }
        #invalid-invitation img { width: 32px; height: 32px; object-fit: contain; transform: scale(1.38); }
        #invalid-invitation p {
            margin: 0; color: #67616C; font: 400 17px/1.4 "Space Grotesk", sans-serif;
            letter-spacing: -.01em;
        }
        @media (max-width: 600px) {
            #invalid-invitation { gap: 12px; }
            #invalid-invitation .invitation-heading { flex-direction: column; gap: 16px; max-width: 300px; }
            #invalid-invitation p { font-size: 16px; }
        }
        </style>
        """
        '<div id="invalid-invitation" role="status">'
        f'<div class="invitation-heading" role="heading" aria-level="1"><img src="{_workflow_mark_src()}" alt=""><span>This invitation is no longer valid</span></div>'
        '<p>Ask the sender for a new link</p></div>',
        unsafe_allow_html=True,
    )


def post_upload_header_html(
    title: str,
    subtitle: str | None = None,
    *,
    class_name: str | None = None,
    marker_id: str | None = None,
) -> str:
    """Return the shared post-upload header HTML."""
    return (
        post_upload_title_html(title, class_name=class_name, marker_id=marker_id)
        + post_upload_subtitle_html(subtitle, class_name=class_name)
    )


def post_upload_title_html(
    title: str,
    *,
    class_name: str | None = None,
    marker_id: str | None = None,
    align_mark_left: bool = False,
) -> str:
    """Return the title-only half of a server-rendered workflow header."""
    marker_html = ""
    if marker_id:
        marker_html = f'<div id="{html.escape(marker_id)}" style="display:none"></div>'
    shell_class = "post-upload-shell post-upload-screen-shell"
    if class_name:
        shell_class = f"{shell_class} {html.escape(class_name)}"
    return (
        f'<div class="{shell_class}">'
        f'{marker_html}'
        '<h1 class="post-upload-title workflow-title">'
        f'{_workflow_title_html(title, align_mark_left=align_mark_left)}'
        '</h1>'
        '</div>'
    )


def post_upload_subtitle_html(subtitle: str | None, *, class_name: str | None = None) -> str:
    """Return a separately laid-out workflow subtitle, when one exists."""
    if not subtitle:
        return ""
    shell_class = "post-upload-shell post-upload-screen-shell"
    if class_name:
        shell_class = f"{shell_class} {html.escape(class_name)}"
    return (
        f'<div class="{shell_class}">'
        f'<div class="post-upload-subtitle">{html.escape(subtitle)}</div>'
        '</div>'
    )


def render_post_upload_header(
    title: str,
    subtitle: str | None = None,
    *,
    class_name: str | None = None,
    marker_id: str | None = None,
    render_header_controls: Callable[[], None] | None = None,
) -> None:
    """Render the fixed-origin header used after the Upload screen.

    Processing, File Review, and future detail screens should use this helper
    instead of raw markdown headings so their title starts at the same pixel.
    """
    apply_post_upload_css()

    def render_title() -> None:
        st.markdown(
            post_upload_title_html(
                title,
                class_name=class_name,
                marker_id=marker_id,
            ),
            unsafe_allow_html=True,
        )

    render_screen_header(
        render_title,
        render_header_controls,
        render_below_title=(
            (lambda: st.markdown(post_upload_subtitle_html(subtitle, class_name=class_name), unsafe_allow_html=True))
            if subtitle
            else None
        ),
    )


def render_screen_header(
    render_title: Callable[[], None],
    render_header_controls: Callable[[], None] | None = None,
    *,
    render_below_title: Callable[[], None] | None = None,
    render_below_controls: Callable[[], None] | None = None,
) -> None:
    """Render the one document-flow header used by authenticated screens.

    The title and shared control rail live in the same local header container.
    The rail is positioned against that container, never against Streamlit's
    generated column wrappers or the viewport. This gives every screen one
    title/control axis while keeping the whole header in document flow.
    """
    with st.container(key="costerly_screen_header"):
        if render_header_controls is None:
            render_title()
            if render_below_title is not None:
                render_below_title()
            if render_below_controls is not None:
                render_below_controls()
            return

        with st.container(key="costerly_screen_header_primary"):
            render_title()
            render_header_controls()

        if render_below_controls is None and render_below_title is not None:
            render_below_title()
            return

        if render_below_title is not None or render_below_controls is not None:
            details_column, preview_column = st.columns([3, 2], gap="small", vertical_alignment="top")
            with details_column:
                if render_below_title is not None:
                    render_below_title()
            with preview_column:
                if render_below_controls is not None:
                    render_below_controls()
