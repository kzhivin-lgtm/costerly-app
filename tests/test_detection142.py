"""Render measurements and server-scoped local OCR. No external providers."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import threading
from types import SimpleNamespace

from PIL import Image
import pymupdf
import pytest

from agents import detection_coordinate_ocr as rapid
from agents import ocr_rendering as render


def test_coverage_uses_first_dominant_colour_on_ties_and_strict_distance():
    image = Image.new("RGB", (4, 1))
    image.putdata([(250, 250, 250), (8, 8, 8), (8, 8, 8), (250, 250, 250)])
    buf = BytesIO()
    image.save(buf, format="PNG")
    profile = render.measure_rendered_page_visual_coverage(buf.getvalue())
    assert profile["dominant_background_rgb"] == [248, 248, 248]
    assert profile["occupied_area_ratio"] == .5
    image.putdata([(8, 8, 8), (8, 8, 8), (56, 8, 8), (57, 8, 8)])
    buf = BytesIO()
    image.save(buf, format="PNG")
    assert render.measure_rendered_page_visual_coverage(buf.getvalue())["occupied_area_ratio"] == .25


def test_render_frames_survive_a_failed_coverage_measurement(monkeypatch):
    monkeypatch.setenv("DETECTION_COORDINATE_OCR_ENABLED", "0")
    monkeypatch.setattr(render, "warm_mistral_http_client_async", lambda: None)
    monkeypatch.setattr(render, "wait_for_mistral_http_warmup", lambda: None)
    with pymupdf.open() as doc:
        page = doc.new_page(width=120, height=72)
        page.set_rotation(90)
        raw = doc.tobytes()
        pm = page.get_pixmap(dpi=200, alpha=False)
        size = dict(width=pm.width, height=pm.height)
    seen = []

    def fail(*, pixmap):
        seen.append((pixmap.width, pixmap.height))
        return dict(status="failed", error="test")

    def provider(**kwargs):
        return dict(model="fake", pages=[dict(page_number=1, source_page_index=0,
                    markdown="", blocks=[], images=[])], raw_response={})

    monkeypatch.setattr(render, "measure_rendered_page_visual_coverage", fail)
    result = render.run_mistral_document_evidence_ocr(file_name="rotation.pdf", file_bytes=raw, page_ocr=provider)
    assert seen == [(pm.width, pm.height)]
    assert result["rendered_page_frames"] == [dict(page_number=1, dimensions=size)]
    assert result["evidence"]["page_profiles"][0]["rendered_page"]["status"] == "failed"
    timings = result["rendering"]["page_timings"][1]
    assert "coverage" not in timings and timings["pixels"] == list(size.values())
    assert all(timings[k] >= 0 for k in ("coverage_seconds", "raster_cpu_seconds", "png_cpu_seconds"))


@pytest.fixture
def models(tmp_path, monkeypatch):
    monkeypatch.setattr(rapid, "_warmup_jobs", ())
    monkeypatch.setenv("DETECTION_COORDINATE_OCR_ENABLED", "1")
    monkeypatch.setenv("DETECTION_COORDINATE_OCR_MODEL_DIR", str(tmp_path))
    with ThreadPoolExecutor(max_workers=2) as workers:
        monkeypatch.setattr(rapid, "_POOL", workers)
        yield tmp_path


def install(directory: Path):
    for task in rapid._MODELS:
        (directory / rapid._model_name(task)).touch()


def test_startup_skips_missing_or_disabled_rapid(models, monkeypatch):
    assert rapid.start_warmup() == ()
    install(models)
    monkeypatch.setenv("DETECTION_COORDINATE_OCR_ENABLED", "0")
    assert rapid.start_warmup() == ()


def test_warmup_is_async_idempotent_and_reused_by_both_page_workers(models, monkeypatch):
    install(models)
    release = threading.Event()
    both = threading.Barrier(2, timeout=5)
    loads = []

    def cached(directory):
        if getattr(rapid._WORKER, "model_dir", None) != directory:
            loads.append(threading.get_ident())
            rapid._WORKER.model_dir = directory
        return infer

    def infer(image, **kwargs):
        if image.size == (80, 40):
            both.wait()
        else:
            assert release.wait(5)
        return SimpleNamespace(txts=None)

    monkeypatch.setattr(rapid, "_engine", cached)
    jobs = rapid.start_warmup()
    assert jobs is rapid.start_warmup() and len(jobs) == 2 and not any(j.done() for j in jobs)
    release.set()
    for job in jobs:
        job.result(timeout=6)
    assert len(set(loads)) == 2
    src = rapid.CoordinateOCR()
    buf = BytesIO()
    Image.new("RGB", (80, 40)).save(buf, format="PNG")
    for p in (1, 2):
        src.submit(p, buf.getvalue())
    _, audit = src.collect([dict(page_number=p, dimensions=dict(width=80, height=40)) for p in (1, 2)])
    assert len(loads) == 2 and audit["status"] == "complete"
    assert audit["readings"] == []
    for attempts in audit["page_timings"].values():
        t, = attempts
        assert t["prewarmed"] and t["engine_cached"]
        assert min(t[k] for k in ("warmup_seconds", "prepare_seconds", "inference_seconds")) >= 0
    json.dumps(audit)


def test_startup_failure_does_not_disable_regular_page_load(models, monkeypatch):
    install(models)

    def missing(directory):
        raise RuntimeError("temporary failure")

    monkeypatch.setattr(rapid, "_engine", missing)
    for job in rapid.start_warmup():
        with pytest.raises(RuntimeError, match="temporary failure"):
            job.result(timeout=6)
    monkeypatch.setattr(rapid, "_engine", lambda directory: lambda image, **kw: SimpleNamespace(txts=None))
    src = rapid.CoordinateOCR()
    buf = BytesIO()
    Image.new("RGB", (80, 40)).save(buf, format="PNG")
    src.submit(1, buf.getvalue())
    _, audit = src.collect([dict(page_number=1, dimensions=dict(width=80, height=40))])
    assert audit["status"] == "complete" and not audit["page_timings"][1][0]["prewarmed"]
