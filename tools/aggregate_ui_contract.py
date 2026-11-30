"""Require every exact-SHA shard before producing the single UI release report."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.run_ui_contract import BROWSER_GROUPS, BROWSER_SUITES, UNIT_TESTS


def aggregate_reports(reports: dict[str, dict], sha: str) -> dict:
    expected = {"unit", *BROWSER_GROUPS}
    if set(reports) != expected:
        raise ValueError(f"Missing or extra shards: expected {expected}, got {set(reports)}")
    assigned = [suite for group in BROWSER_GROUPS.values() for suite in group]
    if Counter(assigned) != Counter(BROWSER_SUITES):
        raise ValueError("Browser groups do not cover every required suite exactly once")
    stages = []
    for scope in ["unit", *BROWSER_GROUPS]:
        report = reports[scope]
        suites = [] if scope == "unit" else BROWSER_GROUPS[scope]
        unit = UNIT_TESTS if scope == "unit" else []
        if not (report.get("scope") == scope and report.get("status") == "passed"
                and report.get("commit") == sha and report.get("working_tree_dirty") is False
                and report.get("browser_suites") == suites and report.get("unit_tests") == unit):
            raise ValueError(f"Unverified or incomplete shard: {scope}")
        required_stages = ["unit"] if scope == "unit" else [
            name for suite in suites for name in (Path(suite).stem + "_server_start", Path(suite).stem)]
        actual = [stage["name"] for stage in report.get("stages", []) if "exit_code" in stage]
        if Counter(actual) != Counter(required_stages):
            raise ValueError(f"Missing, duplicate or unexpected stages: {scope}")
        for stage in report["stages"]:
            if "exit_code" in stage and (stage["exit_code"] != 0 or
                    not isinstance(stage.get("seconds"), (int, float)) or
                    not math.isfinite(stage["seconds"]) or stage["seconds"] < 0):
                raise ValueError(f"Failed or invalid stage: {scope}/{stage.get('name')}")
        duration = report.get("total_seconds")
        if not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration < 0:
            raise ValueError(f"Invalid shard duration: {scope}")
        stages.extend(report["stages"])
    starts = [datetime.fromisoformat(report["started_at"]) for report in reports.values()]
    ends = [datetime.fromisoformat(report["completed_at"]) for report in reports.values()]
    if any(end < start for start, end in zip(starts, ends)):
        raise ValueError("Invalid shard timing interval")
    return {"status": "passed", "commit": sha, "working_tree_dirty": False,
            "scope": "full", "execution": "parallel", "unit_tests": UNIT_TESTS,
            "browser_suites": BROWSER_SUITES, "stages": stages,
            "started_at": min(starts).isoformat(), "completed_at": max(ends).isoformat(),
            "total_seconds": round((max(ends) - min(starts)).total_seconds(), 3),
            "summed_shard_seconds": round(sum(report["total_seconds"] for report in reports.values()), 3)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sha", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    result = {"status": "failed", "commit": args.sha, "execution": "parallel"}
    try:
        reports, sources = {}, {}
        for path in args.parts.rglob("gate-report.json"):
            report = json.loads(path.read_text())
            scope = report.get("scope")
            if scope in reports:
                raise ValueError(f"Duplicate shard: {scope}")
            reports[scope], sources[scope] = report, path
        result = aggregate_reports(reports, args.sha)
        result["shards"] = []
        for scope, source in sources.items():
            destination = args.output / "shards" / scope
            shutil.copytree(source.parent, destination)
            (destination / "gate-report.json").rename(destination / "shard-report.json")
            result["shards"].append({"scope": scope, "report_sha256": hashlib.sha256(source.read_bytes()).hexdigest()})
        print(f"All 4 exact-SHA shards passed, all {len(BROWSER_SUITES)} browser suites retained")
        return 0
    except (ValueError, KeyError, TypeError, OSError) as error:
        result["status"] = "failed"
        result["error"] = str(error)
        print(f"UI release gate failed: {error}")
        return 1
    finally:
        (args.output / "gate-report.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
