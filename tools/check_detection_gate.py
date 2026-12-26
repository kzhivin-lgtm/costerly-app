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
    f"{s}.{n}" for s, count in ((1, 5), (2, 9), (3, 8), (4, 6), (5, 4)) for n in range(1, count + 1)
}
LINKS = {
    "agents/detection_agent.py#run_detection_agent": {
        "prepare_primary",
        "run_anthropic_detection_visual_registry_agent",
        "run_ordinary_membership",
    },
    "agents/anthropic_adapter.py#run_anthropic_detection_visual_registry_agent": {
        "select_working_evidence",
        "discovery_input_facts",
        "discover",
        "enrich",
    },
    "agents/island_discovery.py#discover": {
        "build_pages",
        "read_sheets",
        "review",
        "issue_ids",
        "registry_projection",
    },
    "agents/island_discovery.py#read_sheets": {
        "model_frames", "model_input", "model_image", "project_sheet", "plan", "send", "reconcile_candidates", "validate"
    },
    "agents/island_discovery.py#review": {
        "model_frames", "model_input", "model_image", "project_sheet", "review_crop",
        "inspect_sheet", "zones", "send", "apply_checks", "refine"
    },
    "agents/detection_coverage.py#primary_inputs": {"select_working_evidence"},
    "agents/document_identity.py#run_document_identity_call": {"DEFAULT_CLAUDE_DETECTION_MODEL"},
    "agents/naming_lab.py#run_naming_lab_call": {"DEFAULT_CLAUDE_DETECTION_MODEL"},
    "agents/anthropic_adapter.py#build_detection_page_evidence_inventory": {"selected_rows"},
    "agents/island_checks.py#inspect_sheet": {"refine", "_duplicate", "_covered_container"},
    "agents/island_geometry.py#refine": {"_headings", "_drawing_core", "_recover_image", "_justified"},
    "agents/island_discovery.py#project_sheet": {"contain", "inverse", "box"},
    "agents/detection_item_review.py#view_facts": {"crop_center"},
    "use_cases/evidence_preview.py#crop_ocr_region_to_webp": {"PixelMap", "box"},
    "agents/island_checks.py#apply_checks": {"checked_patch"},
    "agents/island_checks.py#checked_patch": {"validate"},
    "agents/ocr_comparison.py#OCRComparison": {
        "selected_rows",
        "reread_regions",
        "filter_crop",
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


def fingerprint(block, read=component):
    content = [(name, read(name)) for name in block["components"]]
    return sha256(json.dumps([content, block["consumers"]], ensure_ascii=False).encode()).hexdigest()


def verify(current, previous=None, read=component):
    errors = list(missing_links(read))
    blocks = current["blocks"]
    if (
        current.get("detection") != "13.3"
        or current.get("count") != len(blocks)
        or set(blocks) != INVENTORY
    ):
        errors.append("Inventory mismatch")
    prior = (previous or {}).get("blocks", {})
    for key, block in blocks.items():
        if not block.get("components") or not set(block["consumers"]) <= blocks.keys():
            errors.append(f"{key} missing component or consumer")
        if not re.fullmatch(r"[1-9][0-9]*[.][0-9]+", block["revision"]):
            errors.append(f"{key} invalid revision")
        actual = fingerprint(block, read)
        if actual != block["sha256"]:
            errors.append(f"{key} content or wiring changed at {block['revision']}")
        old = prior.get(key)
        if old and old != block:
            before, after = (tuple(map(int, z["revision"].split("."))) for z in (old, block))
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
    errors = verify(current, previous)
    if errors:
        print(*errors, sep="\n", file=sys.stderr)
        return 1
    print(f"Detection Gate: {current['count']} blocks verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
