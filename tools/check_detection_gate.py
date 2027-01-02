"""Compare Detection code and contracts with the approved, versioned block map.

No network access, runtime imports, snapshot writes or credentials. The initial
13 manifest is reviewed against 11.21. Later changes require a new revision and
approval record relative to the previous staging manifest, including removals.
"""

import argparse
import ast
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MAP = "notes/detection_13_blocks.json"


@lru_cache
def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


@lru_cache
def symbols(path):
    tree = ast.parse(source(path))
    # Use the source bytes to respect Python's UTF-8 column offsets.
    lines = source(path).encode().splitlines(keepends=True)
    entries = {}
    for node in tree.body:
        name = getattr(node, "name", None)
        if isinstance(node, ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            name = node.targets[0].id
        if not name:
            continue
        if name in entries:
            raise ValueError(f"Duplicate declaration {path}#{name}")
        start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", ())])
        body = lines[start - 1 : node.end_lineno]
        body[-1] = body[-1][: node.end_col_offset]
        entries[name] = b"".join(body).decode()
    return entries


@lru_cache
def component(spec):
    path, _, symbol = spec.partition("#")
    text = source(path)
    if not symbol:
        return text
    return symbols(path)[symbol]


INVENTORY = {
    f"{s}.{n}" for s, count in ((1, 5), (2, 9), (3, 9), (4, 6), (5, 4), (6, 5), (7, 3)) for n in range(1, count + 1)
} | {"6.7", "7.5", "7.6", "7.7", "7.8", "7.10"} | {f"8.{i}" for i in range(1, 9)} | {"9.1", "9.2", "9.3"}
LINKS = {
    "agents/detection_agent.py#run_detection_agent": {
        "prepare_primary",
        "native_dimension_span_reader",
        "dimension_pages",
        "run_anthropic_detection_visual_registry_agent",
        "run_ordinary_membership",
        "classify_islands",
        "JOINT_MEMBERSHIP",
    },
    "agents/anthropic_adapter.py#run_anthropic_detection_visual_registry_agent": {
        "select_working_evidence",
        "discovery_input_facts",
        "discover",
        "classifier",
        "enrich",
        "validate_inventory",
        "build_island_images",
        "_primary_page_inventory",
        "complete",
        "refresh_stamp_pages",
        "classify_page_readings",
        "prepare_island_ocr",
        "prepare_dimensions",
        "comparison_sets",
        "cross_sheet_pairs",
        "finalize_detection_same_page_membership_queue",
        "measure_view_outlines",
        "CandidatePairQueue",
        "cross_lines",
        "compile_detection_v5_dimension_graph",
        "weights",
        "apply_stamp_corrections",
        "project",
        "build_document_context",
        "format_document_context",
        "format_detection_v5_review_handoff",
        "membership_input",
        "membership_variant",
        "STAGED_MEMBERSHIP",
        "verify_membership",
        "technical",
        "ownership",
        "payload",
        "group",
        "packet",
        "prepare",
        "registry_views",
        "source_zones",
        "annotation_bindings",
        "bind_review_objects",
        "check_delivery",
        "assemble",
        "included",
        "check_membership_capacity",
        "plan_membership_request",
        "membership_image_sizes",
        "membership_retry_budget",
        "primary_request",
        "select_detection_v645_membership_output_max_tokens",
        "build_detection_v5_membership_content_blocks",
        "build_detection_v5_review_page_context_images",
        "overview_maps",
        "inventory_line",
        "source_catalog",
    },
    "agents/dimension_fingerprint.py#prepare_dimensions": {
        "select_labels", "stamp_corrections", "bind_labels", "resolve_unit", "read_positions", "document_weights",
        "projection_markers", "resolve_overlap"
    },
    "agents/detection_dimension_chains.py#_page_spans": {"enclosures", "auxiliary_geometry", "_native_dimension_spans"},
    "agents/detection_projections.py#comparison_sets": {
        "_triangles", "_compare", "_resolve_competitors", "text_sources", "_nested_context", "supplemental"
    },
    "agents/detection_projections.py#_compare": {"alignment", "registered", "layout", "callouts", "supported_triangle"},
    "agents/dimension_fingerprint.py#document_weights": {"compatible_anchors", "read_positions", "box_link", "from_positions"},
    "agents/schemas/detection_registry_schema.py#compile_detection_v5_dimension_graph": {"points", "precision"},
    "agents/detection_cross_sheet.py#cross_sheet_pairs": {
        "nominations", "projection_links", "marked_views", "_rank", "compile_detection_v5_dimension_graph",
    },
    "agents/candidate_geometry.py#nominations": {"View", "_distinct", "_evidence"},
    "agents/candidate_captions.py#projection_links": {"paired_marks", "layout", "matches"},
    "agents/candidate_queue.py#CandidatePairQueue": {"is_membership_view", "requires_technical_attachment", "cross"},
    "agents/dimension_selection.py#resolve_overlap": {"_guarded_axes", "document_fields", "compatible_anchors"},
    "agents/dimension_fingerprint.py#read_positions": {"millimetres", "resolve", "suspects", "dimension_token"},
    "agents/dimension_selection.py#select_labels": {"levels", "service", "compatible_anchors", "package_builder"},
    "agents/dimension_normalization.py#select": {"calibrated", "document", "traced_to_lengths"},
    "agents/membership_context.py#build_document_context": {"_source", "_sheet_marks", "_repetitions", "index_plans"},
    "agents/membership_plans.py#index_plans": {"_candidate", "code", "_endpoints", "_tips"},
    "agents/anthropic_adapter.py#plan_membership_request": {
        "_prepare_stream_request", "prepare", "measure_membership_input",
        "needs_membership_count", "count_input_tokens", "check_membership_capacity",
    },
    "agents/detection_membership_wire.py#measure_membership_input": {"check_membership_capacity"},
    "agents/membership_context.py#_source": {"document_provenance"},
    "agents/anthropic_adapter.py#build_detection_v5_review_page_context_images": {
        "is_membership_view", "PixelMap", "thumbnail", "rectangle", "text",
    },
    "agents/anthropic_adapter.py#format_detection_v5_review_handoff": {"format_supplemental_membership"},
    "agents/detection_view_text.py#format_supplemental_membership": {"format_island_ocr"},
    "agents/membership_ocr.py#prepare_island_ocr": {"_category", "_chains", "_leader_tips"},
    "agents/anthropic_adapter.py#create_claude_message_streamed": {"check_membership_capacity"},
    "agents/island_inventory.py#registry_projection": {"island_metadata"},
    "agents/detection_ordinary_membership.py#run_ordinary_membership": {"build_island_images", "frozen_crops"},
    "agents/membership_images.py#build_island_images": {"PixelMap", "_adaptive_side", "_page_image"},
    "agents/membership_delivery.py#prepare_delivery": {"compact_readings", "ambiguous_sheets", "printed_items", "Delivery"},
    "agents/membership_delivery.py#compact_readings": {"convert_stamp", "dim_ok"},
    "agents/membership16/request.py#prepare": {
        "worklist", "scope_ids", "compact_readings", "fingerprint_lines", "inventory_line",
        "format_island_ocr", "format_document_context", "build", "Packet", "Compiler", "provider_schema",
    },
    "agents/membership_input.py#check_delivery": {"build", "provider_schema"},
    "agents/membership16/contract.py#build": {"schema_for", "prompt_for"},
    "agents/membership16/handoff.py#assemble": {"compiler", "compile_payload", "Membership"},
    "agents/membership16/output.py#Compiler": {"Draft202012Validator", "iter_errors", "resolve_region"},
    "agents/membership_input.py#prepare": {
        "prepare_delivery", "index_readings",
        "worklist", "format_island_ocr", "inventory_line", "format_document_context",
        "fingerprint_lines", "pair_lines", "route", "observations",
    },
    "agents/membership_routing.py#route": {"promote", "separate_conflicts", "_confirmed_proof"},
    "agents/membership_observations/__init__.py#assemble": {
        "audit", "tasks_from", "_observe", "_directed", "_references", "_issues", "resolve",
    },
    "agents/membership_decisions.py#resolve": {
        "separate_conflicts", "is_membership_view", "Membership", "reconcile", "require_scope",
    },
    "agents/membership_evidence/status.py#reconcile": {"classify", "review", "claims_from", "project"},
    "agents/membership_evidence/ownership.py#project": {"decisions"},
    "agents/island_discovery.py#discover": {
        "classifier", "assign_types",
        "build_pages",
        "read_sheets",
        "review",
        "issue_ids",
        "locate",
        "reply_sheet",
        "registry_projection",
    },
    "agents/island_inventory.py#build_pages": {"merge_graphics", "mark_context_graphics"},
    "agents/island_discovery.py#page_inputs": {"model_input", "model_image"},
    "agents/island_discovery.py#request_batches": {"send"},
    "agents/island_discovery.py#read_sheets": {
        "model_frames", "page_inputs", "request_batches", "project_sheet", "plan",
        "send", "reconcile_candidates", "validate", "page_outlines", "layout_gaps", "improved_sheet"
    },
    "agents/island_discovery.py#review": {
        "model_frames", "model_input", "model_image", "project_sheet", "review_crop",
        "inspect_sheet", "zones", "text_scope", "plan", "request_batches", "apply_checks", "refine",
        "finish_additions", "merge_duplicates", "covered", "envelope_coverage", "reply_sheet", "unresolved_labels", "protect_edges", "layout_gaps"
    },
    "agents/detection_coverage.py#primary_inputs": {"select_working_evidence", "_defer_disputed_edges", "DimensionPage", "compare_page"},
    "agents/detection_page_fusion.py#compare_page": {
        "bind", "expand", "codes", "preserve_partitions", "corroborate", "_confirmed", "_read_crop",
    },
    "agents/detection_page_fusion.py#_confirmed": {"working_box", "trim"},
    "agents/pdf_page_inspection.py#inspect_native_pdf_pages": {"read_vectors", "page_marks", "Capture", "finish"},
    "agents/detection_vectors.py#read_vectors": {"get_cdrawings", "record"},
    "agents/detection_dimension_chains.py#native_dimension_span_reader": {"parse_bytes", "_page_spans", "get_cdrawings"},
    "agents/dimension_paths.py#Capture": {"axial_rail", "compact_mark", "compress"},
    "agents/ocr_rendering.py#iter_rendered_pdf_pages": {"ProcessPoolExecutor", "as_completed"},
    "agents/detection_coverage.py#annotation_state": {"_literal_bounds"},
    "agents/ocr_adapter.py#_pixel_bbox": {"_literal_bounds"},
    "agents/ocr_adapter.py#_literal_bounds": {"fit_reading"},
    "agents/detection_coordinate_ocr.py#read_page_labels": {"fit_reading"},
    "agents/membership16/verification.py": {"_late_options", "scan", "task", "resolve", "assemble", "payload", "require_coverage"},
    "agents/membership16/review.py": {"resolve_region", "partitions", "ownership_schema", "ask", "check_strings", "foreign_without_reference"},
    "agents/membership16/staged.py": {
        "Review", "receipt", "options", "section_links", "nested_context", "complementary_proof", "regroup_options", "disputed_set",
        "ownership_case", "grade_context", "assess", "route", "ownership_schema",
        "map_lines", "_transfer_regions", "source_facts", "validate", "check_schema", "check_strings", "TECHNICAL_PROMPT", "OWNERSHIP_PROMPT",
    },
    "agents/ocr_pair_fusion.py#project_readings": {"fit_reading"},
    "agents/island_layout.py#improved_sheet": {"enclose_core", "_restore_clipped", "near_contains"},
    "agents/document_identity.py#run_document_identity_call": {"DEFAULT_CLAUDE_DETECTION_MODEL"},
    "agents/naming_lab.py#run_naming_lab_call": {"DEFAULT_CLAUDE_DETECTION_MODEL"},
    "agents/anthropic_adapter.py#build_detection_page_evidence_inventory": {"_primary_page_inventory", "complete"},
    "agents/anthropic_adapter.py#_primary_page_inventory": {"selected_rows", "_add_source_fact"},
    "agents/anthropic_adapter.py#_PageInventory": {"selected_rows", "_add_source_fact", "resolved_measurements"},
    "agents/membership_ocr.py#refresh_stamp_pages": {"classify_page_readings", "prepare_island_ocr", "annotation_regions"},
    "agents/island_checks.py#inspect_sheet": {
        "refine", "table_reading", "grow_envelopes", "_text_copies", "_finish_leaders", "_visible_overrun", "_duplicate", "_covered_container", "protect_edges", "layout_gaps",
        "merge_duplicates", "_finish_label_edges", "_resolve_candidates", "_one_gap", "native_linework", "complete_views",
    },
    "agents/island_checks.py#merge_duplicates": {"_duplicate", "locate"},
    "agents/island_geometry.py#_edge_labels": {"table_reading"},
    "agents/island_geometry.py#refine": {"table_reading", "locate", "_edge_labels", "_headings", "_drawing_core", "_recover_image", "_justified", "trace_edges", "_endpoint_lookup"},
    "agents/island_geometry.py#finish_additions": {"_paths", "_complete_paths", "grow_envelopes"},
    "agents/island_envelopes.py#grow_envelopes": {"finish_dimensions", "_captions", "_caption_choices", "locate"},
    "agents/island_envelopes.py#finish_dimensions": {"_touches", "_crosses", "rail_box"},
    "agents/island_discovery.py#project_sheet": {"contain", "inverse", "box"},
    "agents/detection_item_review.py#view_facts": {"crop_center"},
    "use_cases/evidence_preview.py#crop_ocr_region_to_webp": {"PixelMap", "box"},
    "agents/island_checks.py#apply_checks": {"checked_patch"},
    "agents/island_checks.py#checked_patch": {"validate", "locate", "finish_split", "enclose_core"},
    "agents/island_inventory.py#locate": {"graphic_refs", "inside", "intersection"},
    "agents/island_inventory.py#issue_ids": {"classify", "role"},
    "agents/island_classification.py#classify_islands": {"plan", "classification_pages", "numbered_page", "send"},
    "agents/island_classification.py#crops": {"encode_image", "PixelMap"},
    "agents/island_classification.py#classification_pages": {"crops", "margin_text", "PixelMap"},
    "agents/island_classification.py#numbered_page": {"mark_target", "pack", "encode_image"},
    "agents/island_classification.py#send": {"decode", "summarize_detection_provider_call"},
    "agents/island_inventory.py#validate": {"graphic_refs", "contain"},
    "agents/ocr_comparison.py#OCRComparison": {
        "selected_rows",
        "reread_regions",
        "filter_crop",
        "chain_decision",
        "vector_decision",
        "reconcile_crop",
        "merge_readings",
    },
}


def missing_links(read):
    for spec, required in LINKS.items():
        nodes = list(ast.walk(ast.parse(read(spec))))
        seen = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        seen.update(n.attr for n in nodes if isinstance(n, ast.Attribute))
        for missing in sorted(required - seen):
            yield f"{spec} disconnected from {missing}"


# Both producers share the sheet definition. The sections below are the
# approved prompt rules. A new key needs a purpose, a reader and a test.
ISLAND_FIELDS = {
    # JSON path: section, rule, reader, behavioral test in test_detection1331
    "sheets": ("A", "include each supplied page once", "read_sheets", "sheet_coverage"),
    "sheets[].p": ("A", "Use the required key pN", "validate", "sheet_coverage"),
    "sheets[].islands": ("B", "one entry to islands for each island", "issue_ids", "sheet_coverage"),
    "sheets[].islands[].core_bbox": ("C", "Enclose the complete depiction", "validate", "bounds"),
    "sheets[].islands[].bbox": ("C", "include complete local titles", "locate", "bounds"),
    "sheets[].islands[].t": ("D", "Set t to exactly one type", "role", "types"),
    "sheets[].islands[].mods": ("E", "Omit mods unless supported", "role", "types"),
    "sheets[].excluded": ("F", "In excluded, list a candidate once", "reconcile_candidates", "exclusions"),
    "sheets[].excluded[].region_id": ("F", "current page's cr into region_id", "validate", "exclusions"),
    "sheets[].excluded[].why": ("F", "specific visible reason in why", "registry_projection", "exclusions"),
}

# Instructions that constrain behavior without adding an output field.
ISLAND_RULES = {
    "A": ("merged OCR readings", "bounds"),
    "B": ("Keep separate views and repeated placements distinct", "sheet_coverage"),
    "C": ("Do not return lists of readings", "closed_replies"),
    "D": ("Do not extract or interpret its fields", "closed_replies"),
    "E": ("Preserve the original island type", "types"),
    "F": ("Never exclude a candidate represented by an island", "exclusions"),
    "G": ("Do not group islands into products", "closed_replies"),
}


def island_contract_errors(read):
    prompt = read("agents/prompts/detection_discovery.md")
    schema = json.loads(read("agents/schemas/island_discovery.json"))
    check = json.loads(read("agents/schemas/island_verification.json"))
    sections = {m[1]: " ".join(m[2].split()) for m in re.finditer(
        r"^\[([A-Z])\](.*?)(?=^\[[A-Z]\]|\Z)", prompt, re.MULTILINE | re.DOTALL
    )}
    if set(sections) != set(ISLAND_RULES):
        yield "Unmapped Discovery prompt section"
    doc = read("notes/detection_13_island_classification.md")
    approved = doc.partition("## Classification prompt")[2].partition("```text")[2].partition("```")[0]
    if approved.strip() != read("agents/prompts/detection_island_classification.md").strip():
        yield "Standalone classification prompt differs from block 3.9"
    tests = read("tests/test_detection1331.py")

    def rules(section, rule, test):
        if rule not in sections.get(section, ""):
            yield f"Missing Discovery rule [{section}] {rule}"
        if f"def test_{test}(" not in tests:
            yield f"Missing Discovery regression test: {test}"

    for section, (rule, test) in ISLAND_RULES.items():
        yield from rules(section, rule, test)

    def paths(obj, prefix=""):
        if "$ref" in obj:
            obj = schema["$defs"][obj["$ref"].split("/")[-1]]
        if obj.get("type") == "array":
            yield from paths(obj["items"], prefix + "[]")
        elif obj.get("type") == "object":
            if obj.get("additionalProperties") is not False:
                yield prefix + ".*", False
            for name, field in obj["properties"].items():
                path = prefix + "." + name if prefix else name
                yield path, name in obj.get("required", ())
                yield from paths(field, path)

    actual = dict(paths(schema))
    expected = {p: not p.endswith(".mods") for p in ISLAND_FIELDS}
    if actual != expected:
        yield "Unmapped or incorrectly required Discovery field"
    for path, (section, rule, reader, test) in ISLAND_FIELDS.items():
        yield from rules(section, rule, test)
        module = "island_discovery" if reader == "read_sheets" else "island_inventory"
        node = ast.parse(read(f"agents/{module}.py#{reader}"))
        if not any(isinstance(c, ast.Constant) and c.value == path.split(".")[-1]
                   for c in ast.walk(node)):
            yield f"Disconnected Discovery field {path} in {reader}"
    props = schema["$defs"]["island"]["properties"]
    for section, names in [("D", props["t"]["enum"]), ("E", props["mods"]["items"]["enum"])]:
        if any(not re.search(rf"\b{re.escape(n)}\b", sections.get(section, "")) for n in names):
            yield f"Discovery enum missing from prompt [{section}]"
    actions = check["properties"]["checks"]["items"]["anyOf"]
    if [r["properties"]["patch"] for r in actions if "patch" in r["properties"]] != [
        {"$ref": "#/$defs/sheet"}
    ]:
        yield "Verification disconnected from Discovery sheet"


def fingerprint(block, read=component):
    content = [(name, read(name)) for name in block["components"]]
    return sha256(json.dumps([content, block["consumers"]], ensure_ascii=False).encode()).hexdigest()


def candidate_revision(revision, digest):
    """Two experiments targeting one revision must have distinct content identities."""
    return f"{revision}-rc.{digest[:12]}"


def verify(current, previous=None, read=component, *, publishing=False):
    errors = [*missing_links(read), *island_contract_errors(read)]
    blocks = current["blocks"]
    status = current.get("status", "release")
    if status not in {"candidate", "release"} or publishing and status != "release":
        errors.append("Only a release manifest can be published")
    if (
        current.get("detection") != "16.5"
        or current.get("count") != len(blocks)
        or set(blocks) != INVENTORY
    ):
        errors.append("Inventory mismatch")
    prior = (previous or {}).get("blocks", {})
    for key, block in blocks.items():
        if not block.get("components") or not set(block["consumers"]) <= blocks.keys():
            errors.append(f"{key} missing component or consumer")
        specs = block["components"]
        if len(set(specs)) != len(specs) or any(
            "#" in spec and spec.partition("#")[0] in specs for spec in specs
        ):
            errors.append(f"{key} redundant component coverage")
        actual = fingerprint(block, read)
        if actual != block["sha256"]:
            errors.append(f"{key} content or wiring changed at {block['revision']}")
        old = prior.get(key)
        revision = block["revision"]
        number = revision.partition("-")[0]
        draft = revision != number
        if not re.fullmatch(r"[1-9][0-9]*[.][0-9]+", number) or (
            draft and (status != "candidate" or revision != candidate_revision(number, actual))
        ):
            errors.append(f"{key} invalid revision")
            continue
        if status == "candidate" and previous and old != block and not draft:
            errors.append(f"{key} changed candidate needs a content-specific revision")
        if old and old != block:
            before, after = (tuple(map(int, z.split("."))) for z in (old["revision"].partition("-")[0], number))
            if after <= before or old["note"] == block["note"] or old["approval"] == block["approval"]:
                errors.append(f"{key} new revision, note and approval required")
        if not block.get("approval", "").strip() or not block.get("note", "").strip():
            errors.append(f"{key} approval and note required")
        if key not in prior and key in (previous or {}).get("removed", {}):
            errors.append(f"{key} cannot reuse a retired block")
    if previous:
        for key in prior.keys() - blocks.keys():
            retire = current.get("removed", {}).get(key, {})
            if not (
                retire.get("approval")
                and retire.get("note")
                and retire.get("previous_sha256") == prior[key]["sha256"]
            ):
                errors.append(f"{key} unapproved deletion")
        for key, entry in previous.get("removed", {}).items():
            if current.get("removed", {}).get(key) != entry:
                errors.append(f"{key} retirement history changed")
    return errors


def git_map(base):
    # The approved first baseline predates the block map.
    if not re.fullmatch("[a-f0-9]{40}", base):
        raise ValueError("Expected a full base SHA")
    result = subprocess.run(["git", "show", f"{base}:{MAP}"], cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        if base != "adb5393105c4c0e32ccf571819131b633d84b4e5":
            raise ValueError("Previous approved map unavailable")
        return None
    return json.loads(result.stdout)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base")
    args = parser.parse_args()
    current = json.loads(source(MAP))
    previous = git_map(args.base) if args.base else None
    errors = verify(current, previous, publishing=os.environ.get("GITHUB_REF") == "refs/heads/staging")
    if errors:
        print(*errors, sep="\n", file=sys.stderr)
        return 1
    print(f"Detection Gate: {current['count']} blocks verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
