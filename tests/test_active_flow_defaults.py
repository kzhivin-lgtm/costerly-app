from __future__ import annotations

from agents import anthropic_adapter, ocr_rendering


def test_naming_split_is_active_by_default(monkeypatch) -> None:
    monkeypatch.setattr(anthropic_adapter.sys, "argv", ["app.py"])
    monkeypatch.setattr(
        anthropic_adapter,
        "get_secret",
        lambda name, default=None: default,
    )

    assert anthropic_adapter.detection_naming_split_enabled() is True


def test_naming_split_supports_explicit_rollback(monkeypatch) -> None:
    monkeypatch.setattr(anthropic_adapter.sys, "argv", ["app.py"])
    monkeypatch.setattr(
        anthropic_adapter,
        "get_secret",
        lambda name, default=None: "false",
    )

    assert anthropic_adapter.detection_naming_split_enabled() is False


def test_detection_always_uses_rendered_pages_with_annotations() -> None:
    import ast
    import inspect
    tree = ast.parse(inspect.getsource(ocr_rendering.run_mistral_document_evidence_ocr))
    calls = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert "run_mistral_direct_pdf_evidence_ocr" not in calls
    assert any(isinstance(node, ast.Name) and node.id == "iter_rendered_pdf_pages" for node in ast.walk(tree))
    assert "annotate_page_images" not in inspect.signature(ocr_rendering.run_mistral_document_evidence_ocr).parameters
