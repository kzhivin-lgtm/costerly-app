"""Read-only routing check. This cannot certify authentication or data isolation."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys


def fetch(url: str) -> str:
    result = subprocess.run(
        ["curl", "-q", "--silent", "--show-error", "--max-time", "10",
         "--header", "Cache-Control: no-cache", "--write-out", "\n%{response_code}", url],
        capture_output=True, text=True, encoding="utf-8",
    )
    if result.returncode:
        raise OSError(result.stderr.strip())
    body, _, status = result.stdout.rpartition("\n")
    if status != "200":
        raise ValueError(f"{url} returned {status}")
    return body


def check_route(host: str, core: str, expected_build: str | None = None,
                expected_sha: str | None = None) -> str:
    shell = fetch(f"https://{host}/")
    manifest = json.loads(fetch(f"https://{host}/version.json"))
    if expected_sha and manifest.get("commit") != expected_sha:
        raise ValueError(f"{host} staging revision does not match the approved commit")
    build = manifest["build"]
    marker = re.findall(r'const BUILD_VERSION\s*=\s*"([^"]+)"', shell)
    if not build or marker != [build] or (expected_build and build != expected_build):
        raise ValueError(f"{host} inconsistent or unexpected build ({build})")
    frames = re.findall(r'<iframe\b[^>]*\bdata-src="([^"]+)"', shell)
    overrides = re.findall(r'"' + re.escape(host) + r'"\s*:\s*"([^"]+)"', shell)
    target = f"https://{core}/?embed=true"
    if len(frames) != 1 or (overrides or frames) != [target]:
        raise ValueError(f"{host} shell {build} does not point to {core}")
    if host == "staging.costerly.ai" and "https://core.costerly.ai" in shell:
        raise ValueError("Staging shell still references production Core")
    if fetch(f"https://{core}/_stcore/health").strip() != "ok":
        raise ValueError(f"{core} unhealthy")
    if expected_sha and fetch(f"https://{core}/app/static/revision.txt").strip() != expected_sha:
        raise ValueError(f"{core} Railway revision does not match the approved commit")
    return build


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production-build")
    parser.add_argument("--staging-build")
    args = parser.parse_args()
    failures = 0
    for host, core, expected in (
        ("app.costerly.ai", "core.costerly.ai", args.production_build),
        ("staging.costerly.ai", "staging-core.costerly.ai", args.staging_build),
    ):
        try:
            build = check_route(host, core, expected)
            print(f"OK {host} shell {build} -> {core} healthy")
        except (OSError, KeyError, TypeError, ValueError) as exc:
            failures += 1
            print(f"FAIL {host} {exc}", file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
