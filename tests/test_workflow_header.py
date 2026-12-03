from __future__ import annotations

from pathlib import Path

from ui import app_header
from ui.layout import post_upload_header_html
from ui.object_detail_view import hero_html


def test_workflow_header_mark_precedes_the_full_title():
    html = post_upload_header_html("File Review")

    assert 'class="post-upload-title workflow-title"' in html
    assert 'class="workflow-title-primary"' in html
    assert 'class="workflow-title-mark"' in html
    assert 'class="workflow-title-text">File Review</span>' in html


def test_header_controls_have_one_stable_identity_and_no_recovery_rail(monkeypatch):
    rendered_keys: list[str] = []

    class Column:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr(app_header.st, "container", lambda *, key: Column())
    monkeypatch.setattr(app_header.st, "columns", lambda count: [Column() for _ in range(count)])
    monkeypatch.setattr(
        app_header.st,
        "button",
        lambda _label, *, key, **_kwargs: rendered_keys.append(key),
    )

    app_header.render_account_header_controls(
        on_profile=lambda: None,
        on_sign_out=lambda: None,
    )

    assert rendered_keys == ["open_company_account", "company_sign_out"]
    assert "recovery" not in Path("ui/app_header.py").read_text()


def test_object_detail_keeps_black_label_and_lilac_object_name():
    html = hero_html({
        "name": "Display shelf",
        "quantity": 1,
        "confidence": "50",
        "preview_label": "Source preview",
    })

    assert 'class="workflow-title-text">Object:</span>' in html
    assert 'class="object-detail-object-name">Display Shelf</span>' in html


def test_workflow_titles_use_brand_ink_and_only_object_names_use_accent():
    base_css = open("styles/base.py").read()
    review_css = open("styles/file_review.py").read()

    assert ".workflow-title" in base_css
    assert "color: var(--color-accent-dark) !important;" in base_css
    assert ".object-detail-object-name" in base_css
    assert "color: var(--color-accent) !important;" in base_css
    assert ".file-review-detected-title" in review_css


def test_file_review_object_preview_matches_the_name_and_ignore_control_stack():
    review_source = open("screens/file_review.py").read()
    review_css = open("styles/file_review.py").read()

    assert "'<div class=\"file-review-top-label\">Object name</div>'" not in review_source
    # V4.2 deliberately replaces top/right placement with the approved left
    # native preview. Actual center/gap geometry is mandatory in Navigation.
    assert review_source.index('card_preview = row.container(width=145)') < review_source.index('card_main = row.container(')
    assert 'class="file-review-preview-slot"' in review_source
    assert "justify-content: flex-start;" in review_css
    assert "width: 145px;\n            height: 145px;" in review_css


def test_quantity_review_is_a_compact_label_warning_without_card_copy():
    review_source = open("screens/file_review.py").read()
    review_css = open("styles/file_review.py").read()

    assert "file-review-top-label-warning" in review_source
    assert "REVIEW REQUIRED: QUANTITY MAY BE AMBIGUOUS" not in review_source
    assert ".file-review-top-label-warning" in review_css
    assert "color: var(--color-danger);" in review_css


def test_file_review_does_not_need_a_stale_upload_navigation_override():
    review_css = open("styles/file_review.py").read()

    assert ".file-review-title-card-shell-marker" in review_css
    assert ".st-key-costerly_header_controls" not in review_css


def test_workflow_header_alignment_guard_uses_live_dom_centers_without_scroll_events():
    source = open("ui/js_guards.py").read()

    assert "def install_workflow_header_alignment_guard" in source
    assert "const titleSelector = __TITLE_SELECTOR__;" in source
    assert "title: activeElement(titleSelector)" in source
    assert "querySelectorAll(selector)" in source
    assert "element.closest('[data-stale=\"true\"]')" in source
    assert 'actions.style.removeProperty("transform")' in source
    assert 'attributeFilter: ["data-stale"]' in source
    assert "getBoundingClientRect()" in source
    assert "actionsBaseCenter" in source
    assert "- appliedOffset" in source
    assert "translateY(${Math.round(offset * 100) / 100}px)" in source
    assert 'addEventListener("scroll"' not in source.split(
        "def install_workflow_header_alignment_guard", 1
    )[1].split("def install_company_metrics_input_guard", 1)[0]


def test_each_post_detail_screen_aligns_to_its_own_title():
    objects_source = open("screens/objects.py").read()
    detail_source = open("screens/object_detail.py").read()

    assert '".objects-estimation-header h1.workflow-title"' in objects_source
    assert 'install_workflow_header_alignment_guard("h1.object-detail-title", even_labor_columns=True)' in detail_source


def test_core_and_wrapper_embed_the_same_shared_loading_styles():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    shared=(root/'ui/workflow_status.css').read_text().strip()
    wrapper=(root/'cloudflare/index.html').read_text()
    embedded=wrapper.split('<style data-costerly-workflow-status>',1)[1].split('</style>',1)[0].strip()
    assert embedded==shared
    assert 'font-size: 24px' in shared and 'font-family: var(--font-hero)' in shared
    assert 'workflow_status.css' in (root/'styles/base.py').read_text()
