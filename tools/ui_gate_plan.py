"""Classify changes cumulatively against production, never just the last push."""
from pathlib import PurePosixPath
import subprocess


def needs_full_gate(paths: list[str]) -> bool:
    protected_docs = {"notes/UI_GUIDELINES.md"}
    return any(path in protected_docs or not (
        path == "README.md" or (path.startswith("notes/") and PurePosixPath(path).suffix == ".md")
    ) for path in paths)


def verified_candidate(env, fetch):
    """Only an ordinary promotion can reuse a full run on this exact commit."""
    if (env.get("GITHUB_EVENT_NAME") != "push" or env.get("GITHUB_REF") != "refs/heads/staging"
            or env.get("GITHUB_RUN_ATTEMPT") != "1"):
        return None
    sha, repo = env["GITHUB_SHA"], env["GITHUB_REPOSITORY"]
    data = fetch(f"actions/workflows/ui-contract.yml/runs?head_sha={sha}&per_page=100")
    runs = data["workflow_runs"]
    if data["total_count"] != len(runs):
        return None
    prior = [r for r in runs if str(r["id"]) != env["GITHUB_RUN_ID"]]
    if not prior or any(
        r["head_sha"] != sha or r["path"] != ".github/workflows/ui-contract.yml"
        or r["status"] != "completed" or r["conclusion"] != "success"
        or (r.get("head_repository") or {}).get("full_name") != repo
        for r in prior
    ):
        return None
    candidates = [r for r in prior if r["event"] == "push" and r["head_branch"].startswith("codex/")]
    if not candidates:
        return None
    run = max(candidates, key=lambda r: r["id"])["id"]
    jobs = fetch(f"actions/runs/{run}/jobs?per_page=100")["jobs"]
    if not any(j["name"] == "UI release gate" and j["head_sha"] == sha
               and j["conclusion"] == "success" for j in jobs):
        return None
    from tools.run_ui_contract import BROWSER_GROUPS
    files = fetch(f"actions/runs/{run}/artifacts?per_page=100")["artifacts"]
    expected = {f"ui-part-{sha}-{group}" for group in ("unit", *BROWSER_GROUPS)}
    available = {a["name"] for a in files if not a["expired"]}
    return run if expected <= available and f"ui-contract-{sha}" in available else None


def staging_receipt(env):
    import json
    import sys
    from urllib.request import Request, urlopen

    def fetch(path):
        request = Request(f"https://api.github.com/repos/{env['GITHUB_REPOSITORY']}/{path}",
                          headers={"Authorization": "Bearer " + env["GH_TOKEN"]})
        with urlopen(request, timeout=8) as response:
            return json.load(response)

    try:
        return verified_candidate(env, fetch)
    except (KeyError, ValueError, TypeError, AttributeError, OSError, ImportError) as exc:
        print(f"Cannot confirm prior checks ({type(exc).__name__}). Running full suite.", file=sys.stderr)
        return None


if __name__ == "__main__":
    import os
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    changed = subprocess.check_output(["git", "diff", "--name-only", "-z", "origin/main...HEAD"])
    paths = changed.decode().strip("\0").split("\0") if changed else []
    full = needs_full_gate(paths)
    print("full=" + str(full).lower())
    if full and (run := staging_receipt(os.environ)):
        print(f"verified_run={run}")
