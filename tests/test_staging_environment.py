import json
from pathlib import Path
import runpy
from xml.etree import ElementTree

import pytest

from tools import staging

SHA = "b" * 40
REF = "a" * 20


@pytest.fixture
def qa(tmp_path, monkeypatch):
    monkeypatch.setattr(staging, "ROOT", tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    return {
        "RAILWAY_ENVIRONMENT_NAME": "qa", "RAILWAY_GIT_BRANCH": "staging",
        "RAILWAY_GIT_COMMIT_SHA": SHA, "QA_SUPABASE_PROJECT_REF": REF,
        "QA_SUPABASE_URL": f"https://{REF}.supabase.co",
        "QA_SUPABASE_SERVICE_ROLE_KEY": "test-secret", "QA_SUPABASE_ANON_KEY": "test-anon",
    }


def test_clean_qa(qa):
    env, commit = staging.server_environment(qa)
    assert commit == SHA and env["SUPABASE_URL"] == qa["QA_SUPABASE_URL"]
    assert env["COMPANY_AUTH_ENABLED"] == "true"
    assert env["COSTERLY_PUBLIC_URL"] == "https://staging.costerly.ai/"


@pytest.mark.parametrize("bad", [
    {"RAILWAY_GIT_BRANCH": "main"}, {"RAILWAY_ENVIRONMENT_NAME": "staging"},
    {"RAILWAY_GIT_COMMIT_SHA": "abc"}, {"SUPABASE_SERVICE_ROLE_KEY": "inherited"},
    {"QA_SUPABASE_ANON_KEY": ""}, {"QA_SUPABASE_URL": "https://other.supabase.co"},
    {"QA_SUPABASE_PROJECT_REF": staging.LIVE_PROJECT,
     "QA_SUPABASE_URL": f"https://{staging.LIVE_PROJECT}.supabase.co"},
    {"COSTERLY_PUBLIC_URL": "https://app.costerly.ai/"},
])
def test_fail_closed(qa, bad):
    with pytest.raises(ValueError):
        staging.server_environment(qa | bad)


@pytest.fixture
def shared(qa):
    return qa | {
        "RAILWAY_SERVICE_NAME": "costerly-qa",
        "SHARED_SUPABASE_URL": f"https://{staging.LIVE_PROJECT}.supabase.co",
        "SHARED_SUPABASE_ANON_KEY": "shared-publishable",
        "SHARED_SUPABASE_SERVICE_ROLE_KEY": "shared-server",
        "ANTHROPIC_API_KEY": "anthropic", "MISTRAL_API_KEY": "ocr",
        "GOOGLE_VISION_API_KEY": "vision", "CLAUDE_DETECTION_MODEL": "primary",
        "CLAUDE_DETECTION_FALLBACK_MODEL": "fallback", "RESEND_API_KEY": "mail",
    }


def test_shared_database_separate_server(shared, monkeypatch):
    env, commit = staging.server_environment(shared)
    assert commit == SHA and env["COSTERLY_PUBLIC_URL"] == staging.PUBLIC + "/"
    monkeypatch.setenv("COSTERLY_DETECTION_VERSION", env["COSTERLY_DETECTION_VERSION"])
    flags = runpy.run_path(str(Path(__file__).resolve().parents[1] / "agents/detection_version.py"))
    assert env["COSTERLY_DETECTION_VERSION"] == flags["VERSION"] == "16.1"
    assert flags["STAGED_MEMBERSHIP"] and flags["JOINT_MEMBERSHIP"]
    assert env["COMPANY_AUTH_ENABLED"] == "true"
    for name in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY"):
        assert env[name] == shared["SHARED_" + name]
        assert "QA_" + name not in env and "SHARED_" + name not in env
    for name in ("ANTHROPIC_API_KEY", "MISTRAL_API_KEY", "GOOGLE_VISION_API_KEY",
                 "CLAUDE_DETECTION_MODEL", "CLAUDE_DETECTION_FALLBACK_MODEL", "RESEND_API_KEY"):
        assert env[name] == shared[name]


@pytest.mark.parametrize("bad", [
    {"RAILWAY_SERVICE_NAME": "costerly-app"}, {"RAILWAY_ENVIRONMENT_NAME": "staging"},
    {"RAILWAY_GIT_BRANCH": "main"}, {"COSTERLY_PUBLIC_URL": staging.LIVE_CORE},
    {"SHARED_SUPABASE_URL": f"https://{REF}.supabase.co"},
    {"SHARED_SUPABASE_SERVICE_ROLE_KEY": " "}, {"SHARED_SUPABASE_ANON_KEY": ""},
    {"SUPABASE_URL": "inherited"}, {"SUPABASE_SERVICE_ROLE_KEY": "inherited"},
    {"ANTHROPIC_API_KEY": ""}, {"MISTRAL_API_KEY": ""}, {"GOOGLE_VISION_API_KEY": ""},
])
def test_shared_never_mixes_projects_or_servers(shared, bad):
    with pytest.raises(ValueError):
        staging.server_environment(shared | bad)


@pytest.mark.parametrize("key", ["URL", "ANON_KEY", "SERVICE_ROLE_KEY"])
def test_partial_shared_bindings_cannot_fall_back(shared, key):
    shared.pop("SHARED_SUPABASE_" + key)
    with pytest.raises(ValueError):
        staging.server_environment(shared)


def test_pages(tmp_path):
    out = tmp_path / "site"
    with pytest.raises(ValueError):
        staging.build_pages(out, {"CF_PAGES_BRANCH": "main", "CF_PAGES_COMMIT_SHA": SHA})
    staging.build_pages(out, {"CF_PAGES_BRANCH": "staging", "CF_PAGES_COMMIT_SHA": SHA})
    assert json.loads((out / "version.json").read_text())["commit"] == SHA
    html = (out / "index.html").read_text()
    assert staging.LIVE_CORE not in html and html.count(staging.CORE) == 3
    assert "<title>costerly.ai</title>" in html
    assert html.count('href="/favicon-staging.svg"') == 2
    icon = ElementTree.parse(out / "favicon-staging.svg")
    assert icon.findtext("{http://www.w3.org/2000/svg}title") == "costerly.ai"
    assert icon.findtext("{http://www.w3.org/2000/svg}text") == "s"
    assert "<title>costerly.ai</title>" in (staging.ROOT / "cloudflare/index.html").read_text()
    assert not (out / "functions").exists()
    telemetry = (tmp_path / "functions/api/runtime-events.js").read_text()
    assert "env.SUPABASE_" not in telemetry and "env.SHARED_SUPABASE_SERVICE_ROLE_KEY" in telemetry
    assert "env.QA_SUPABASE_" not in telemetry
    assert f"https://{staging.LIVE_PROJECT}.supabase.co" in telemetry
    assert "new URL(request.url).origin !== origin" in telemetry
    assert "SHARED_SUPABASE" not in html and staging.LIVE_PROJECT not in html
    assert "https://app.costerly.ai" not in telemetry
    assert staging.LIVE_CORE in (staging.ROOT / "cloudflare/index.html").read_text()


def test_coordinate_ocr_build_entrypoint_works_before_app_copy(tmp_path):
    """Docker copies only this script into /model-build before COPY . /app."""
    from pathlib import Path
    import subprocess
    import sys

    script = tmp_path / "detection_coordinate_ocr.py"
    script.write_bytes((Path(__file__).parents[1]/"agents"/script.name).read_bytes())
    # Stop at the first asset request. No network, project imports or model files.
    probe = """
import runpy, sys, urllib.request
def stop_at_asset(url, **kwargs):
    assert url.startswith('https://') and url.endswith('.onnx')
    print('prefetch reached')
    raise SystemExit(0)
urllib.request.urlopen = stop_at_asset
sys.argv = ['detection_coordinate_ocr.py', 'models']
runpy.run_path(sys.argv[0], run_name='__main__')
"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", probe], cwd=tmp_path,
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert "prefetch reached" in result.stdout
