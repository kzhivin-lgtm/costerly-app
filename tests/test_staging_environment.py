import json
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


def test_pages(tmp_path):
    out = tmp_path / "site"
    with pytest.raises(ValueError):
        staging.build_pages(out, {"CF_PAGES_BRANCH": "main", "CF_PAGES_COMMIT_SHA": SHA})
    staging.build_pages(out, {"CF_PAGES_BRANCH": "staging", "CF_PAGES_COMMIT_SHA": SHA})
    assert json.loads((out / "version.json").read_text())["commit"] == SHA
    html = (out / "index.html").read_text()
    assert staging.LIVE_CORE not in html and html.count(staging.CORE) == 3
    assert "<title>s.costerly.ai</title>" in html
    assert html.count('href="/favicon-staging.svg"') == 2
    icon = ElementTree.parse(out / "favicon-staging.svg")
    assert icon.findtext("{http://www.w3.org/2000/svg}title") == "s.costerly.ai"
    assert icon.findtext("{http://www.w3.org/2000/svg}text") == "s"
    assert "<title>costerly.ai</title>" in (staging.ROOT / "cloudflare/index.html").read_text()
    assert not (out / "functions").exists()
    telemetry = (tmp_path / "functions/api/runtime-events.js").read_text()
    assert "env.SUPABASE_" not in telemetry and "env.QA_SUPABASE_SERVICE_ROLE_KEY" in telemetry
    assert "https://app.costerly.ai" not in telemetry
    assert staging.LIVE_CORE in (staging.ROOT / "cloudflare/index.html").read_text()
