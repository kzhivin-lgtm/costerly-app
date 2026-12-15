import pytest

from tools import check_staging_routes as routes


def fixture_fetch(monkeypatch, target="staging-core", override="", build="test"):
    requests = {
        "https://staging.costerly.ai/": (
            f'<iframe data-src="https://{target}.costerly.ai/?embed=true"></iframe>'
            f'<script>const BUILD_VERSION = "{build}";{override}</script>'
        ),
        "https://staging.costerly.ai/version.json": '{"build":"test"}',
        "https://staging-core.costerly.ai/_stcore/health": "ok",
        "https://staging-core.costerly.ai/app/static/revision.txt": "a" * 40,
    }
    monkeypatch.setattr(routes, "fetch", requests.__getitem__)


def test_staging_route(monkeypatch):
    fixture_fetch(monkeypatch)
    assert routes.check_route("staging.costerly.ai", "staging-core.costerly.ai", "test") == "test"


@pytest.mark.parametrize("params", [
    {"target": "core"},
    {"target": "core", "override": '"staging.costerly.ai": "https://staging-core.costerly.ai/?embed=true"'},
    {"override": '"staging.costerly.ai": "https://core.costerly.ai/?embed=true"'},
    {"build": "old"},
])
def test_rejects_production_and_mixed_releases(monkeypatch, params):
    fixture_fetch(monkeypatch, **params)
    with pytest.raises(ValueError):
        routes.check_route("staging.costerly.ai", "staging-core.costerly.ai")


def test_missing_staging_revision_cannot_be_promoted(monkeypatch):
    fixture_fetch(monkeypatch)
    with pytest.raises(ValueError, match="revision"):
        routes.check_route("staging.costerly.ai", "staging-core.costerly.ai", "test", "a" * 40)


@pytest.mark.parametrize("approved", [None, "a" * 8, "b" * 40])
def test_requires_approval_for_exact_commit(approved):
    from tools.promote_ui_release import require_staged_release
    with pytest.raises(RuntimeError, match="approval"):
        require_staged_release("a" * 40, approved)


@pytest.mark.parametrize("moved", [True, False])
def test_promotion_pins_remote_branch_and_live_revision(monkeypatch, moved):
    from tools import promote_ui_release as release
    sha = "a" * 40
    monkeypatch.setattr(release.subprocess, "check_output", lambda *a, **kw: '{"build":"test"}')
    monkeypatch.setattr(release, "github_json", lambda path: {"object": {"sha": "b" * 40 if moved else sha}})
    fixture_fetch(monkeypatch)
    fetch = routes.fetch
    manifest = '{"build":"test","commit":"' + sha + '"}'
    monkeypatch.setattr(routes, "fetch", lambda url: manifest if url.endswith("version.json") else fetch(url))
    if moved:
        with pytest.raises(RuntimeError, match="moved"):
            release.require_staged_release(sha, sha)
    else:
        release.require_staged_release(sha, sha)


def test_rejects_changed_production_build(monkeypatch):
    monkeypatch.setattr(routes, "fetch", {
        "https://app.costerly.ai/": '<script>const BUILD_VERSION = "new";</script>',
        "https://app.costerly.ai/version.json": '{"build":"new"}',
    }.__getitem__)
    with pytest.raises(ValueError, match="unexpected build"):
        routes.check_route("app.costerly.ai", "core.costerly.ai", "stable")
