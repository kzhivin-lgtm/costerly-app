import pytest
import copy
import json
from pathlib import Path
from types import SimpleNamespace

from tools.promote_ui_release import require_successful_gate, require_remote_ruleset, github_token
from tools.ui_gate_plan import needs_full_gate, verified_candidate, staging_receipt


@pytest.fixture
def promotion():
    env = dict(GITHUB_REF="refs/heads/staging", GITHUB_EVENT_NAME="push", GITHUB_RUN_ATTEMPT="1",
               GITHUB_SHA="abc", GITHUB_REPOSITORY="owner/repo", GITHUB_RUN_ID="8")
    candidate = dict(id=7, head_sha="abc", event="push", head_branch="codex/test",
                     path=".github/workflows/ui-contract.yml", status="completed",
                     conclusion="success", head_repository={"full_name": "owner/repo"})
    runs = [dict(id=8, status="in_progress"), candidate]
    jobs = [dict(name="UI release gate", head_sha="abc", conclusion="success")]
    parts = ["ui-part-abc-" + scope for scope in _complete_parallel_reports()]
    files = [dict(name=name, expired=False) for name in parts + ["ui-contract-abc"]]
    api = {
        "actions/workflows/ui-contract.yml/runs?head_sha=abc&per_page=100": dict(total_count=2, workflow_runs=runs),
        "actions/runs/7/jobs?per_page=100": dict(jobs=jobs),
        "actions/runs/7/artifacts?per_page=100": dict(artifacts=files),
    }
    return env, api.__getitem__, candidate, jobs, files


def test_staging_can_recheck_a_complete_candidate(promotion):
    env, fetch, *_ = promotion
    assert verified_candidate(env, fetch) == 7


@pytest.mark.parametrize("override", [
    dict(GITHUB_REF="refs/heads/codex/test"), dict(GITHUB_REF="refs/heads/main"),
    dict(GITHUB_EVENT_NAME="pull_request"), dict(GITHUB_EVENT_NAME="workflow_dispatch"),
    dict(GITHUB_RUN_ATTEMPT="2"),
])
def test_first_checks_and_retries_never_use_old_reports(promotion, override):
    env, *_ = promotion
    assert verified_candidate({**env, **override}, lambda _: pytest.fail("unexpected API query")) is None


@pytest.mark.parametrize("change", [
    dict(head_sha="old"), dict(path="other.yml"), dict(event="pull_request"),
    dict(head_branch="staging"), dict(head_repository={"full_name": "fork/repo"}),
    dict(status="queued"), dict(conclusion="cancelled"),
])
def test_only_successful_same_repository_candidate_pushes_are_reusable(promotion, change):
    env, fetch, candidate, *_ = promotion
    candidate.update(change)
    assert verified_candidate(env, fetch) is None


def test_incomplete_checks_or_any_failed_run_force_full_tests(promotion):
    env, fetch, candidate, jobs, files = promotion
    runs = fetch("actions/workflows/ui-contract.yml/runs?head_sha=abc&per_page=100")
    runs["total_count"] = 3
    assert verified_candidate(env, fetch) is None
    runs["workflow_runs"].append(dict(candidate, id=9, conclusion="failure"))
    assert verified_candidate(env, fetch) is None
    runs["workflow_runs"].pop()
    runs["total_count"] = 2
    jobs[0]["conclusion"] = "skipped"
    assert verified_candidate(env, fetch) is None
    jobs[0]["conclusion"] = "success"
    files[0]["expired"] = True
    assert verified_candidate(env, fetch) is None
    files[0]["expired"] = False
    files.pop()
    assert verified_candidate(env, fetch) is None


def test_actions_unavailable_runs_the_full_suite(monkeypatch, promotion):
    def unavailable(*args, **kwargs):
        raise TimeoutError
    monkeypatch.setattr("urllib.request.urlopen", unavailable)
    assert staging_receipt(dict(promotion[0], GH_TOKEN="fixture")) is None


def check(**changes):
    return {"id": 1, "name": "UI release gate", "head_sha": "candidate", "app": {"id": 15368},
            "status": "completed", "conclusion": "success", **changes}


@pytest.mark.parametrize("candidate", [
    check(conclusion="failure"), check(conclusion="cancelled"), check(conclusion="skipped"),
    check(status="in_progress", conclusion=None), check(head_sha="previous-commit"),
    check(app={"id": 1}), check(name="Other test"),
])
def test_unverified_candidates_cannot_be_published(candidate):
    with pytest.raises(RuntimeError):
        require_successful_gate([candidate], "candidate")


def test_a_previous_success_cannot_hide_a_later_failed_rerun():
    with pytest.raises(RuntimeError):
        require_successful_gate([check(), check(id=2, conclusion="failure")], "candidate")


def test_only_the_successful_result_for_the_exact_commit_is_accepted():
    assert require_successful_gate([check(head_sha="old"), check(id=2)], "candidate")["id"] == 2


@pytest.mark.parametrize("paths, full", [
    (["notes/DONE_LOG.md", "README.md"], False),
    (["notes/UI_GUIDELINES.md"], True),
    (["app.py", "notes/DONE_LOG.md"], True),
    (["tests/ui/navigation.mjs"], True),
    ([".github/workflows/ui-contract.yml"], True),
    (["uv.lock"], True),
])
def test_docs_skip_is_narrow_and_does_not_bypass_contract_or_runtime_changes(paths, full):
    assert needs_full_gate(paths) is full


def test_remote_gate_cannot_be_disabled_or_bypassed_by_the_publisher():
    ruleset = json.loads(Path(".github/ui-release-ruleset.json").read_text())
    require_remote_ruleset(ruleset)
    for field, value in [("enforcement", "disabled"), ("target", "tag"), ("bypass_actors", [{"actor_type": "User", "actor_id": 1}]), ("rules", [])]:
        broken = copy.deepcopy(ruleset)
        broken[field] = value
        with pytest.raises(RuntimeError):
            require_remote_ruleset(broken)
    hidden = copy.deepcopy(ruleset)
    del hidden["bypass_actors"]
    with pytest.raises(RuntimeError, match="visibility"):
        require_remote_ruleset(hidden)


def test_normal_git_identity_can_verify_policy_without_an_admin_token(monkeypatch):
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr("tools.promote_ui_release.subprocess.run", lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="username=fixture\npassword=fixture-credential\n"))
    github_token.cache_clear()
    try:
        assert github_token() == "fixture-credential"
    finally:
        github_token.cache_clear()


def test_ui_logs_are_retained_even_when_the_suite_fails():
    import yaml
    workflow = yaml.load(Path(".github/workflows/ui-contract.yml").read_text(), Loader=yaml.BaseLoader)
    steps = workflow["jobs"]["ui-release-gate"]["steps"]
    upload = next(step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@"))
    assert upload["if"].startswith("always()")
    assert upload["with"]["include-hidden-files"] == "true"
    assert upload["with"]["if-no-files-found"] == "error"
def test_labor_fixture_wrapper_does_not_capture_a_previous_script_namespace():
    import ast
    from pathlib import Path
    from types import SimpleNamespace

    tree=ast.parse(Path('tests/ui/app_fixture.py').read_text())
    first=next(i for i,node in enumerate(tree.body) if isinstance(node,ast.Assign)
               and any(isinstance(target,ast.Name) and target.id=='_original_labor_loader' for target in node.targets))
    last=next(i for i,node in enumerate(tree.body[first:],first)
              if isinstance(node,ast.FunctionDef) and node.name=='fixture_labor_loader')
    fixture=compile(ast.Module(body=tree.body[first:last+1],type_ignores=[]),'fixture-labor-hook','exec')
    calls=[]
    def production(*args,**kwargs):
        calls.append((args,kwargs))
        return {'status':'ready'}
    labor=SimpleNamespace(load_object_labor=production)
    old={'labor':labor,'scenario':lambda:{}}
    exec(fixture,old)
    labor.load_object_labor=old['fixture_labor_loader']
    current={'labor':labor,'scenario':lambda:{}}
    exec(fixture,current)
    old.clear()  # Streamlit can release the preceding script's globals.
    assert current['fixture_labor_loader']('fixture-client',identity=('c','r','e','o'))=={'status':'ready'}
    assert calls==[(('fixture-client',),{'identity':('c','r','e','o')})]


def _complete_parallel_reports():
    from tools.run_ui_contract import BROWSER_GROUPS, UNIT_TESTS
    reports = {}
    for scope in ["unit", *BROWSER_GROUPS]:
        suites = [] if scope == "unit" else BROWSER_GROUPS[scope]
        stages = [{"name": "unit", "seconds": 31, "exit_code": 0}] if scope == "unit" else [
            {"name": name, "seconds": 1, "exit_code": 0}
            for suite in suites for name in (Path(suite).stem + "_server_start", Path(suite).stem)]
        reports[scope] = {"scope": scope, "status": "passed", "commit": "candidate",
            "working_tree_dirty": False, "unit_tests": UNIT_TESTS if scope == "unit" else [],
            "browser_suites": suites, "stages": stages, "total_seconds": 31,
            "started_at": "2026-11-30T12:00:00+00:00", "completed_at": "2026-11-30T12:00:31+00:00"}
    return copy.deepcopy(reports)


def test_parallel_gate_requires_every_original_suite_once():
    from tools.aggregate_ui_contract import aggregate_reports
    from tools.run_ui_contract import BROWSER_SUITES, UNIT_TESTS
    report = aggregate_reports(_complete_parallel_reports(), "candidate")
    assert report["status"] == "passed" and report["working_tree_dirty"] is False
    assert report["browser_suites"] == BROWSER_SUITES and report["unit_tests"] == UNIT_TESTS
    assert len([stage for stage in report["stages"] if stage.get("exit_code") == 0]) == 23
    assert report["total_seconds"] == 31 and report["summed_shard_seconds"] == 124


@pytest.mark.parametrize("defect", ["missing", "extra", "failed", "skipped", "old_sha", "dirty",
                                  "missing_suite", "missing_unit", "missing_stage", "duplicate_stage", "failed_stage", "bad_time"])
def test_parallel_gate_rejects_partial_stale_dirty_or_failed_evidence(defect):
    from tools.aggregate_ui_contract import aggregate_reports
    reports = _complete_parallel_reports()
    if defect == "missing": del reports["profile"]
    elif defect == "extra": reports["untrusted"] = copy.deepcopy(reports["unit"])
    elif defect in ("failed", "skipped"): reports["profile"]["status"] = defect
    elif defect == "old_sha": reports["navigation"]["commit"] = "old"
    elif defect == "dirty": reports["unit"]["working_tree_dirty"] = True
    elif defect == "missing_suite": reports["calculation"]["browser_suites"].pop()
    elif defect == "missing_unit": reports["unit"]["unit_tests"].pop()
    elif defect == "missing_stage": reports["calculation"]["stages"].pop()
    elif defect == "duplicate_stage": reports["navigation"]["stages"].append(copy.deepcopy(reports["navigation"]["stages"][0]))
    elif defect == "failed_stage": reports["profile"]["stages"][-1]["exit_code"] = 1
    elif defect == "bad_time": reports["unit"]["total_seconds"] = float("nan")
    with pytest.raises(ValueError): aggregate_reports(reports, "candidate")


def test_parallel_workflow_keeps_one_required_final_gate_and_all_shards():
    import yaml
    from tools.run_ui_contract import BROWSER_GROUPS
    workflow = yaml.load(Path(".github/workflows/ui-contract.yml").read_text(), Loader=yaml.BaseLoader)
    jobs = workflow["jobs"]
    assert jobs["ui-release-gate"]["name"] == "UI release gate"
    assert set(jobs["ui-release-gate"]["needs"]) == {"plan", "unit", "browser"}
    assert jobs["ui-release-gate"]["if"] == "always()"
    assert jobs["browser"]["strategy"]["matrix"]["group"] == list(BROWSER_GROUPS)
    assert jobs["browser"]["strategy"]["fail-fast"] == "false"
    assert jobs["browser"]["strategy"]["max-parallel"] == "3"
    for key in ("unit", "browser", "ui-release-gate"):
        assert jobs[key]["timeout-minutes"] == "15"
        upload = next(step for step in jobs[key]["steps"] if step.get("uses", "").startswith("actions/upload-artifact@"))
        assert upload["if"].startswith("always()") and upload["with"]["if-no-files-found"] == "error"
    assert "--unit-only" in next(step["run"] for step in jobs["unit"]["steps"] if step.get("name") == "Run complete Python contract")
    verify = next(step for step in jobs["ui-release-gate"]["steps"] if step.get("name") == "Verify gate completion")
    assert 'test "$UNIT_RESULT" = success' in verify["run"] and 'test "$BROWSER_RESULT" = success' in verify["run"]
    assert "aggregate_ui_contract.py" in verify["run"]
    for key in ("unit", "browser"):
        assert "!needs.plan.outputs.verified_run" in jobs[key]["if"]
    reuse = next(step for step in jobs["ui-release-gate"]["steps"] if "run-id" in step.get("with", {}))
    assert reuse["with"]["run-id"] == "${{ needs.plan.outputs.verified_run }}"
    assert reuse["with"]["pattern"] == "ui-part-${{ github.sha }}-*"
    assert 'test "$GITHUB_REF" = refs/heads/staging' in verify["run"]


@pytest.mark.parametrize("collision", [False, True])
def test_parallel_final_artifact_preserves_all_shards_and_fails_on_copy_error(tmp_path, monkeypatch, collision):
    from tools.aggregate_ui_contract import main
    parts, output = tmp_path / "parts", tmp_path / "final"
    for scope, report in _complete_parallel_reports().items():
        directory = parts / scope
        directory.mkdir(parents=True)
        (directory / "gate-report.json").write_text(json.dumps(report))
        (directory / "witness.log").write_text(scope)
    if collision:
        (output / "shards" / "unit").mkdir(parents=True)
    monkeypatch.setattr("sys.argv", ["aggregate", "--parts", str(parts), "--output", str(output), "--sha", "candidate"])
    assert main() == (1 if collision else 0)
    result = json.loads((output / "gate-report.json").read_text())
    assert result["status"] == ("failed" if collision else "passed")
    if not collision:
        assert len(result["shards"]) == 4
        assert list(output.rglob("gate-report.json")) == [output / "gate-report.json"]
        for scope in _complete_parallel_reports():
            assert (output / "shards" / scope / "witness.log").read_text() == scope
            assert (output / "shards" / scope / "shard-report.json").is_file()
