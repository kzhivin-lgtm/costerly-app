"""Run the staging profile in a clean process without affecting the production-profile suite."""

import json
import os
from pathlib import Path
import subprocess
import sys
from copy import deepcopy

from tools import check_detection_gate as gate


def test_detection_gate_rejects_stale_code_changes_and_missing_connections():
    baseline = json.loads(gate.source(gate.MAP))
    assert gate.verify(baseline) == []
    for key in baseline["blocks"]:
        edited = deepcopy(baseline)
        edited["blocks"][key]["consumers"] = ["missing"]
        assert gate.verify(edited, baseline)

    def changed_prompt(spec):
        value = gate.component(spec)
        return value + " changed" if "ocr_contract.py" in spec else value

    assert any("2.2" in s for s in gate.verify(baseline, read=changed_prompt))
    for contract in (
        "detection_discovery.md",
        "island_discovery.json",
        "detection_island_verification.md",
        "island_verification.json",
        "detection_island_classification.md",
        "island_classification.json",
        "detection_coordinates.py",
        "detection_selection.py",
        "island_geometry.py",
        "island_envelopes.py",
        "island_layout.py",
        "dimension_fingerprint.py",
        "dimension_geometry.py",
        "dimension_paths.py",
        "dimension_normalization.py",
        "dimension_selection.py",
        "projection_markers.py",
        "projection_geometry.py",
        "candidate_queue.py",
        "candidate_captions.py",
        "candidate_geometry.py",
        "membership_plans.py",
        "membership16/contract.py",
        "membership16/request.py",
        "membership16/output.py",
        "membership16/handoff.py",
        "membership16/review.py",
        "membership16/verification.py",
        "membership16/recipes.py",
        "membership16/staged.py",
        "membership16/structure.py",
        "membership.md",
        "membership.json",
        "membership_decisions.json",
        "membership_observations/contract.py",
        "membership_observations/regions.py",
        "membership_observations/graph.py",
        "membership_input.py",
        "membership_decisions.py",
        "membership_routing.py",
        "membership_delivery.py",
        "membership_titles.py",
        "membership_evidence/solo.py",
        "membership_evidence/ownership.py",
        "membership_evidence/status.py",
        "detection_cross_sheet.py",
        "detection_pixel_outlines.py",
        "detection_projections.py",
    ):

        def changed(spec, contract=contract):
            return gate.component(spec) + (" " if spec.endswith(contract) else "")

        assert any("content or wiring" in err for err in gate.verify(baseline, read=changed))
    assert list(gate.missing_links(lambda spec: gate.component(spec).replace("reconcile_crop", "unwired")))
    assert list(gate.missing_links(lambda spec: gate.component(spec).replace("project_sheet", "unwired")))
    for name in ("index_plans", "table_reading", "map_lines", "_transfer_regions", "numbered_page", "select_working_evidence", "_drawing_core", "refine", "trace_edges", "layout_gaps", "improved_sheet", "prepare_dimensions", "resolve_unit", "bind_labels",
                 "document_weights", "refresh_stamp_pages", "_primary_page_inventory", "parse_bytes",
                 "comparison_sets", "_resolve_competitors", "projection_markers", "enclosures",
                 "resolve_overlap", "nominations", "projection_links", "CandidatePairQueue", "cross_lines", "scope_ids", "compile_payload", "source_zones", "annotation_bindings", "bind_review_objects", "verify_membership", "_directed", "_references", "tasks_from"):
        assert list(gate.missing_links(lambda spec, name=name: gate.component(spec).replace(name, "unwired")))
    edited = deepcopy(baseline)
    del edited["blocks"]["2.3"]
    edited["count"] -= 1
    assert any("unapproved deletion" in s for s in gate.verify(edited, baseline))


def test_candidate_identity_uses_content_and_cannot_be_published_as_a_release():
    release = json.loads(gate.source(gate.MAP))
    release["status"] = "release"
    for block in release["blocks"].values():
        block["revision"] = block["revision"].partition("-")[0]
    assert gate.verify(release, publishing=True) == []
    candidate = deepcopy(release)
    candidate["status"] = "candidate"
    block = candidate["blocks"]["3.3"]
    block.update(revision="2.0", note="Test planning revision", approval="Test plan")
    assert any("content-specific" in msg for msg in gate.verify(candidate, release))
    block["revision"] = gate.candidate_revision("2.0", block["sha256"])
    assert gate.verify(candidate, release) == []
    assert gate.verify(candidate, publishing=True)
    block["consumers"].append("1.1")
    block["sha256"] = gate.fingerprint(block)
    assert any("invalid revision" in msg for msg in gate.verify(candidate, release))
    block["revision"] = gate.candidate_revision("2.0", block["sha256"])
    assert gate.verify(candidate, release) == []
    block["components"].append("agents/island_discovery.py#read_sheets")
    assert any("redundant component" in msg for msg in gate.verify(candidate))


def test_detection_13_offline():
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--tb=short",
            "tests/detection13_offline.py",
            "tests/test_dimension_fingerprint.py",
            "tests/test_detection1411.py",
            "tests/test_detection1412.py",
            "tests/test_detection1413.py",
            "tests/test_detection15.py",
            "tests/test_detection16.py",
            "tests/test_detection161.py",
            "tests/test_detection163.py",
            "tests/test_detection164.py",
            "tests/test_detection165.py",
            "tests/test_membership16_structure.py",
            "tests/test_detection15_audit.py",
            "tests/test_membership_evidence.py",
            "tests/test_membership_resolution.py",
            "tests/test_membership_delivery.py",
            "tests/test_membership_observations.py",
            "tests/test_detection_1011_contract.py::test_registry_write_uses_one_identity_and_never_echoes_evidence",
            "tests/test_detection_registry_evidence.py::test_processing_persists_visual_registry_validation_audit_before_reraising",
            "tests/test_detection_v5_graph.py",
            "tests/test_detection_104_membership_contract.py",
            "tests/test_detection_dimension_chains.py",
            "tests/test_island_recovery.py",
            "tests/test_detection132.py",
            "tests/test_detection1321.py",
            "tests/test_detection1322.py",
            "tests/test_detection133.py",
            "tests/test_detection1331.py",
            "tests/test_detection1341.py",
            "tests/test_detection1342.py",
            "tests/test_detection1343.py",
            "tests/test_detection1344.py",
            "tests/test_detection1345.py",
            "tests/test_detection1346.py",
            "tests/test_detection1347.py",
            "tests/test_detection1349.py",
            "tests/test_detection14.py",
            "tests/test_detection142.py",
            "tests/test_detection143.py",
            "tests/test_membership_inventory.py",
            "tests/test_membership_images.py",
            "tests/test_membership_ocr.py",
            "tests/test_membership_context.py",
            "tests/test_document_provenance.py",
            "tests/test_membership_capacity.py",
            "tests/test_agent_timing.py::test_membership_provider_schema_keeps_all_issued_references_without_size_cutoff",
            "tests/test_detection_11_20.py::test_sync_and_stream_replies_use_the_same_format_and_original_budget",
            "tests/test_detection_view_text.py",
            "tests/test_detection_membership_text_v12.py",
            "tests/test_detection_v5_membership_handoff.py",
            "tests/test_ocr_rendering.py",
            "tests/test_island_classification.py",
            "tests/test_island_classification_evidence.py",
            "tests/test_detection146.py",
            "tests/test_detection147.py",
            "tests/test_pdf_page_inspection.py",
            "tests/test_detection_v124.py::test_encoded_only_page_uses_dimensions_without_decoding_pixels",
            "tests/test_detection_document_classifier.py",
            "tests/test_detection_vnext_schema.py::test_island_contract_contains_only_evidence_and_classification_facts",
            "tests/test_agent_timing.py::test_visual_registry_materializes_view_package_from_immutable_source_fact",
            "tests/test_document_identity.py",
            "tests/test_naming_lab.py",
            "tests/test_detection_v5_coordinate_frames.py",
            "tests/test_evidence_preview.py",
            "tests/test_detection_view_coverage.py",
            "tests/test_detection_page_receipts.py",
            "tests/test_detection_prompt.py",
            "tests/test_detection_source_capability.py",
            "tests/test_detection_coordinate_ocr.py",
            "tests/test_mistral_ocr_delivery.py",
            "tests/test_detection_detail.py",
            "tests/test_detection_view_type_guidance.py",
            "tests/test_detection_geometry_guard.py",
            "tests/test_detection_v641_large_document_budget.py",
            "tests/test_ocr_comparison.py",
            "tests/test_detection_11_7.py",
            "tests/test_detection_11_9.py",
        ],
        env={**os.environ, "COSTERLY_DETECTION_VERSION": "16.5"},
        check=True,
        cwd=Path(__file__).resolve().parents[1],
        timeout=120,
    )
