"""Run the saved UI contract locally or in CI and retain timing/failure evidence."""
from __future__ import annotations

from datetime import datetime, timezone
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
UNIT_TESTS = [
    "tests/test_labor91_preview.py", "tests/test_labor91_geometry.py", "tests/test_labor91_materials.py",
    "tests/test_labor91_document.py", "tests/test_labor92_runtime.py", "tests/test_labor93.py",
    "tests/test_labor93_feature_instances.py", "tests/test_labor94.py", "tests/test_labor941.py",
    "tests/test_labor95_front.py", "tests/test_labor9_local_mark_sampling.py",
    "tests/test_labor10_resolution.py", "tests/test_labor10_documents.py", "tests/test_labor101.py",
    "tests/test_labor102.py", "tests/test_labor1021.py", "tests/test_labor1023.py",
    "tests/test_labor103.py", "tests/test_labor103_typed.py", "tests/test_labor11.py",
    "tests/test_labor12.py",
    "tests/test_labor13.py", "tests/test_labor14.py", "tests/test_calculation_catalog.py",
    "tests/test_detection_11_19.py", "tests/test_detection_11_20.py",
    "tests/test_detection_v125.py",
    "tests/test_detection_v124.py",
    "tests/test_detection_v11.py", "tests/test_detection_11_1.py", "tests/test_detection_11_3.py", "tests/test_detection_11_4.py",
    "tests/test_detection_11_5.py", "tests/test_detection_11_6.py", "tests/test_detection_11_7.py",
    "tests/test_detection_11_8.py", "tests/test_detection_11_9.py",
    "tests/test_detection_detail.py", "tests/test_detection_item_review.py",
    "tests/test_detection_104_membership_contract.py", "tests/test_detection_v5_graph.py",
    "tests/test_detection_shared_sources.py", "tests/test_detection_view_coverage.py",
    "tests/test_detection_view_type_guidance.py", "tests/test_detection_source_capability.py",
    "tests/test_cycle_facts.py", "tests/test_detection_page_receipts.py", "tests/test_detection_1011_contract.py",
    "tests/test_agent_timing.py::test_ordinary_discovery_requires_every_page_before_membership",
    "tests/test_agent_timing.py::test_ordinary_discovery_recovers_response_without_text",
    "tests/test_estimation_node_contract.py", "tests/test_estimation_critical_geometry.py", "tests/test_estimation_orthographic_blocks.py",
    "tests/test_labor_v8_casework.py", "tests/test_labor_v86_views.py",
    "tests/test_project_actions_v87.py",
    "tests/test_detection_geometry_guard.py", "tests/test_detection_v641_large_document_budget.py",
    "tests/test_mistral_ocr_delivery.py", "tests/test_ocr_comparison.py",
    "tests/test_estimation_understanding_contract.py", "tests/test_estimation_document_components.py", "tests/test_estimation_worktop_geometry.py", "tests/test_estimation_requirements.py", "tests/test_estimation_geometry_contract_v516.py",
    "tests/test_estimation_overlay_pdf.py",
    "tests/test_additional_assembly.py", "tests/test_block_assembly.py",
    "tests/test_part_coating.py", "tests/test_solid_wood.py", "tests/test_sheet_processing_route.py", "tests/test_solid_integration.py",
    "tests/test_material_normalization.py", "tests/test_material_engine.py", "tests/test_material_engine_adapter.py", "tests/test_machinery.py",
    "tests/test_material_cost_conservation.py",
    "tests/test_preparation_packing.py", "tests/test_labor_work_editing.py",
    "tests/test_company_profile_preload.py", "tests/test_company_access.py", "tests/test_legal_consent.py",
    "tests/test_prices_lazy_groups.py", "tests/test_price_sources.py",
    "tests/test_estimation_labor_v1.py",
    "tests/test_navigation_routes.py", "tests/test_workflow_links.py", "tests/test_workflow_header.py",
    "tests/test_proposal_summary.py", "tests/test_project_suggestions.py",
    "tests/test_objects_workflow.py", "tests/test_final_approval.py", "tests/test_proposal_pdf.py", "tests/test_project_history.py", "tests/test_project_combine.py", "tests/test_file_review_name_concurrency.py",
    "tests/test_estimation_cycle_metrics.py",
    "tests/test_objects_pricing_progress.py",
    "tests/test_runtime_observability.py", "tests/test_ui_release_gate.py",
    "tests/test_staging_environment.py", "tests/test_staging_routes.py",
    "tests/test_presentation_previews.py", "tests/test_document_identity.py", "tests/test_naming_lab.py",
    "tests/test_file_review_identity.py",
    "tests/test_object_cost_hierarchy.py", "tests/test_material_groups.py", "tests/test_object_detail_cache.py",
    "tests/test_prepared_navigation.py", "tests/test_approval_confirmation.py",
    "tests/test_object_detail_pricing_policy.py::test_legacy_object_approval_uses_existing_costs",
    "tests/test_overhead_restore.py",
    "tests/test_isometric_attachment_policy.py",
    "tests/test_detection_explicit_pairs.py",
    "tests/test_detection_v5_membership_handoff.py", "tests/test_detection_view_text.py",
    "tests/test_estimation_native_islands.py", "tests/test_estimation_annotation_geometry.py", "tests/test_estimation_arrow_contacts.py", "tests/test_estimation_direct_label_review.py",
    "tests/test_parts_diagnostic_trace.py",
    "tests/test_estimation_front_structure.py", "tests/test_estimation_object_inventory.py",
    "tests/test_estimation_v9_inventory.py", "tests/test_estimation_parts_check_runtime.py",
    "tests/test_estimation_cb_geometry_parts.py", "tests/test_estimation_display_parts.py",
    "tests/test_estimation_cb_material_demand.py", "tests/test_finished_glass_pricing.py",
    "tests/test_estimation_front_panels.py", "tests/test_sheet_materials.py", "tests/test_sheet_editor_catalog.py", "tests/test_estimation_additions.py",
    "tests/test_estimation_runtime.py", "tests/test_estimation_material_plan_norms.py",
    "tests/test_estimation_locator_plane.py",
    "tests/test_agent_timing.py::test_deferred_naming_updates_locked_names_and_returns_without_detection_changes",
    "tests/test_agent_timing.py::test_deferred_naming_never_writes_project_identity",
    "tests/test_agent_timing.py::test_deferred_naming_uses_prebuilt_annotated_source_pages",
    "tests/test_agent_timing.py::test_deferred_naming_passes_bounded_object_source_crops",
    "tests/test_agent_timing.py::test_deferred_naming_records_readback_mismatch_as_failure",
    "tests/test_agent_timing.py::test_deferred_naming_records_failure",
    "tests/test_agent_timing.py::test_membership_compares_every_same_sheet_pair_independently_of_grouping",
    "tests/test_agent_timing.py::test_membership_provider_schema_keeps_all_issued_references_without_size_cutoff",
    "tests/test_agent_timing.py::test_isometric_membership_uses_primary_attachment_without_extra_requests",
    "tests/test_agent_timing.py::test_presentation_render_without_technical_match_never_creates_registry_object",
    "tests/test_agent_timing.py::test_processing_stage_shows_inline_timer_and_approved_subtitle",
    "tests/test_agent_timing.py::test_processing_stage_starts_empty_until_elapsed_work_is_observed",
    "tests/test_agent_timing.py::test_processing_stage_exposes_real_phase_and_completion",
    "tests/test_agent_timing.py::test_processing_stage_exposes_a_terminal_failure_without_a_live_timer",
    "tests/test_agent_timing.py::test_processing_error_path_terminates_the_browser_progress_shell",
    "tests/test_agent_timing.py::test_processing_stage_exposes_expected_file_review_seconds",
    "tests/test_agent_timing.py::test_processing_stage_retains_internal_plan_without_visible_forecast",
    "tests/test_agent_timing.py::test_processing_progress_uses_file_specific_stage_plan_and_real_stage_signals",
]
BROWSER_SUITES = ["navigation.mjs", "calculation.mjs", "objects_v2.mjs", "profile_save.mjs", "profile_recovery.mjs", "screen_recovery.mjs", "version_refresh.mjs", "auth_resume.mjs", "compatibility_recovery.mjs", "prices.mjs", "processing.mjs"]


# Balanced using the measured V4.5 official artifact. Each GitHub matrix job
# owns its fixture processes, state and localhost ports on an isolated runner.
BROWSER_GROUPS = {
    "calculation": ["calculation.mjs", "profile_recovery.mjs", "prices.mjs", "processing.mjs"],
    "navigation": ["navigation.mjs", "objects_v2.mjs", "version_refresh.mjs"],
    "profile": ["profile_save.mjs", "screen_recovery.mjs", "auth_resume.mjs", "compatibility_recovery.mjs"],
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--browser-only", action="store_true")
    mode.add_argument("--unit-only", action="store_true")
    parser.add_argument("--browser-group", choices=BROWSER_GROUPS)
    parser.add_argument("--output", type=Path, default=ROOT / ".ui-artifacts")
    args = parser.parse_args()
    if args.unit_only and args.browser_group:
        parser.error("--unit-only cannot select a browser group")
    run_unit = not (args.browser_only or args.browser_group)
    suites = BROWSER_GROUPS[args.browser_group] if args.browser_group else ([] if args.unit_only else BROWSER_SUITES)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    state = output / "state"
    if state.exists():
        shutil.rmtree(state)
    state.mkdir()
    env = dict(os.environ, COSTERLY_UI_STATE_DIR=str(state), COSTERLY_UI_REPORT_DIR=str(output / "browser"))
    env.setdefault("PYTHONPATH", str(ROOT))
    started = time.perf_counter()
    report = {
        "status": "running",
        "scope": args.browser_group or ("unit" if args.unit_only else "browser" if args.browser_only else "full"),
        "unit_tests": UNIT_TESTS if run_unit else [],
        "browser_suites": suites,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "working_tree_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)),
        "stages": [],
    }
    server = None
    server_log = None

    def run(label: str, command: list[str]) -> None:
        before = time.perf_counter()
        log = output / (label + ".log")
        print(f"Starting {label}", flush=True)
        with log.open("w") as stream:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
        elapsed = round(time.perf_counter() - before, 3)
        report["stages"].append({"name": label, "seconds": elapsed, "exit_code": result.returncode})
        print(f"{label}: {elapsed:.3f}s, exit {result.returncode}", flush=True)
        if result.returncode:
            print("\n".join(log.read_text().splitlines()[-45:]), flush=True)
            raise RuntimeError(f"{label} failed; publication is not allowed")

    try:
        if run_unit:
            run("unit", [sys.executable, "-m", "pytest", "-q", "--tb=short", *UNIT_TESTS])
        for suite in suites:
            before = time.perf_counter()
            # Independent processes keep intentional failure/caching scenarios
            # from inheriting data cached by an earlier browser suite.
            suite_state = state / Path(suite).stem
            suite_state.mkdir()
            env["COSTERLY_UI_STATE_DIR"] = str(suite_state)
            server_log = (output / (Path(suite).stem + "-server.log")).open("w")
            server = subprocess.Popen([
                sys.executable, "-m", "streamlit", "run", str(ROOT / "tests/ui" / ("auth_resume_fixture.py" if suite == "auth_resume.mjs" else "app_fixture.py")),
                "--global.developmentMode", "false", "--server.headless", "true",
                "--server.address", "127.0.0.1", "--server.port", "8789",
                "--browser.gatherUsageStats", "false",
            ], cwd=ROOT, env=env, stdout=server_log, stderr=subprocess.STDOUT)
            while True:
                if server.poll() is not None:
                    raise RuntimeError("UI test server exited during startup")
                try:
                    with urlopen("http://127.0.0.1:8789/_stcore/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except (URLError, TimeoutError):
                    pass
                if time.perf_counter() - before > 25:
                    raise RuntimeError("UI test server did not become ready")
                time.sleep(0.1)
            report["stages"].append({"name": Path(suite).stem + "_server_start", "seconds": round(time.perf_counter() - before, 3), "exit_code": 0})
            run(Path(suite).stem, ["node", str(ROOT / "tests/ui" / suite)])
            server.terminate()
            try:
                server.wait(timeout=2)
            except subprocess.TimeoutExpired:
                # This isolated test process owns no production work. Python
                # executors can outlive Streamlit's graceful server shutdown.
                server.kill()
                server.wait()
                report["stages"].append({"name": Path(suite).stem + "_cleanup", "forced": True})
            server = None
            server_log.close()
            server_log = None
        report["status"] = "passed"
        return 0
    except Exception as exc:
        report.update(status="failed", error=str(exc))
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        if server_log is not None:
            server_log.close()
        report["completed_at"] = datetime.now(timezone.utc).isoformat()
        report["total_seconds"] = round(time.perf_counter() - started, 3)
        (output / "gate-report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(f"UI gate {report['status']}: {report['total_seconds']:.3f}s", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
