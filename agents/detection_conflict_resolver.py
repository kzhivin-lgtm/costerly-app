"""Bounded, image-first resolution for post-Discovery source conflicts.

This module deliberately knows nothing about OCR wording, Candidate Region
roles, or the first model's rejection reason.  Those signals select a target
outside this module; the resolver receives a neutral crop and may only add a
visually observed Island or confirm document context.
"""

from __future__ import annotations

from collections.abc import Sequence
from copy import deepcopy
from typing import Any

from agents.detection_view_coverage import area, overlap, rectangle
from agents.schemas.detection_visual_map_schema import normalize_detection_view_kind


DOCUMENT_CONTEXT_KINDS = {
    "title_block",
    "schedule",
    "legend",
    "navigation",
    "generic_plan",
    "other_document_context",
}
RESOLUTION_DISPOSITIONS = {
    "admit_object_evidence",
    "document_context",
    "unresolved",
}


def _bbox(value: object) -> dict[str, int] | None:
    if not isinstance(value, dict):
        return None
    keys = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")
    try:
        result = {key: int(value[key]) for key in keys}
    except (KeyError, TypeError, ValueError):
        return None
    if (
        result["bottom_right_x"] <= result["top_left_x"]
        or result["bottom_right_y"] <= result["top_left_y"]
    ):
        return None
    return result


def _overlaps(left: dict[str, int], right: dict[str, int]) -> bool:
    return not (
        left["bottom_right_x"] <= right["top_left_x"]
        or left["top_left_x"] >= right["bottom_right_x"]
        or left["bottom_right_y"] <= right["top_left_y"]
        or left["top_left_y"] >= right["bottom_right_y"]
    )


def _contains(outer: dict[str, int], inner: dict[str, int]) -> bool:
    return (
        outer["top_left_x"] <= inner["top_left_x"]
        and outer["top_left_y"] <= inner["top_left_y"]
        and outer["bottom_right_x"] >= inner["bottom_right_x"]
        and outer["bottom_right_y"] >= inner["bottom_right_y"]
    )


def translate_detection_conflict_crop_decisions(
    *,
    decisions: object,
    crop_frames: dict[str, dict[str, Any]],
    page_frames: dict[int, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Map provider-local crop geometry into the ordinary Fusion page frame.

    The independent visual resolver is never told where a crop lies on the
    page. It returns coordinates in its own displayed-pixel frame; this
    deterministic adapter is the only code that knows the crop placement.
    """
    if not isinstance(decisions, list):
        raise ValueError("V7.5 conflict decisions must be a list")
    translated: list[dict[str, Any]] = []
    for raw_decision in decisions:
        if not isinstance(raw_decision, dict):
            translated.append(raw_decision)
            continue
        decision = deepcopy(raw_decision)
        if decision.get("disposition") != "admit_object_evidence":
            translated.append(decision)
            continue
        target_id = str(decision.get("target_id") or "")
        crop_frame = crop_frames.get(target_id)
        if not isinstance(crop_frame, dict):
            raise ValueError("V7.5 admitted decision has no crop frame")
        crop_bbox = _bbox(crop_frame.get("review_crop_bbox"))
        dimensions = crop_frame.get("crop_dimensions")
        try:
            crop_width = int(dimensions["width"])
            crop_height = int(dimensions["height"])
            page_number = int(crop_frame["page_number"])
            scale_x = float(page_frames[page_number]["scale_x"])
            scale_y = float(page_frames[page_number]["scale_y"])
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            raise ValueError("V7.5 admitted decision has an invalid crop frame") from None
        if crop_bbox is None or crop_width <= 0 or crop_height <= 0 or scale_x <= 0 or scale_y <= 0:
            raise ValueError("V7.5 admitted decision has an invalid crop frame")

        def translate_box(value: object) -> dict[str, int] | None:
            local = _bbox(value)
            if (
                local is None
                or local["top_left_x"] < 0 or local["top_left_y"] < 0
                or local["bottom_right_x"] > crop_width
                or local["bottom_right_y"] > crop_height
            ):
                return None
            review_width = crop_bbox["bottom_right_x"] - crop_bbox["top_left_x"]
            review_height = crop_bbox["bottom_right_y"] - crop_bbox["top_left_y"]
            return {
                "top_left_x": round((crop_bbox["top_left_x"] + local["top_left_x"] / crop_width * review_width) / scale_x),
                "top_left_y": round((crop_bbox["top_left_y"] + local["top_left_y"] / crop_height * review_height) / scale_y),
                "bottom_right_x": round((crop_bbox["top_left_x"] + local["bottom_right_x"] / crop_width * review_width) / scale_x),
                "bottom_right_y": round((crop_bbox["top_left_y"] + local["bottom_right_y"] / crop_height * review_height) / scale_y),
            }

        decision["bbox"] = translate_box(decision.get("bbox"))
        decision["core_bbox"] = translate_box(decision.get("core_bbox"))
        translated.append(decision)
    return translated


def build_detection_conflict_targets(
    *,
    candidate_regions: list[dict[str, Any]],
    visual_groups: list[dict[str, Any]],
    classifications: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return only source regions whose visual disposition conflicts.

    The returned records are private routing metadata.  They must never be
    passed verbatim to the vision resolver: in particular, ``trigger`` and
    ``candidate_region_id`` would bias the independent visual decision.
    """
    classification_by_group_id = {
        str(row.get("group_id") or ""): str(row.get("evidence_class") or "")
        for row in classifications if isinstance(row, dict)
    }
    object_boxes: list[tuple[int, dict[str, int]]] = []
    for group in visual_groups:
        if not isinstance(group, dict):
            continue
        try:
            page_number = int(group.get("page_number"))
        except (TypeError, ValueError):
            continue
        if classification_by_group_id.get(str(group.get("group_id") or "")) != "object_evidence":
            continue
        if (bbox := _bbox(group.get("bbox"))) is not None:
            object_boxes.append((page_number, bbox))

    from agents.detection_view_coverage import view_coverage, area, overlap, rectangle
    coverage = view_coverage(dict(visual_groups=visual_groups,classifications=classifications),candidate_regions)
    combined = {key for row in coverage.values() if set(row["combined"])-set(row["matched"])
                for key in row["combined"]}
    targets: list[dict[str, Any]] = []
    for candidate in candidate_regions:
        if not isinstance(candidate, dict):
            continue
        try:
            page_number = int(candidate.get("page_number"))
        except (TypeError, ValueError):
            continue
        bbox = _bbox(candidate.get("bbox"))
        candidate_id = str(candidate.get("candidate_region_id") or "")
        if not candidate_id or bbox is None:
            continue
        def covered(other):
            if candidate.get("basis") != "mistral_graphic_region":
                return _overlaps(bbox, other)
            first, second = rectangle(bbox), rectangle(other)
            if not first or not second:
                return False
            intersect = overlap(first, second)
            return intersect >= .30 * area(first) or intersect >= .65 * area(second)
        has_object_evidence = any(object_page == page_number and covered(object_bbox)
                                  for object_page, object_bbox in object_boxes)
        if candidate_id in combined:
            trigger = "contained_independent_regions"
        elif has_object_evidence:
            continue
        elif candidate.get("role") == "coverage_only":
            trigger = "coverage_only_without_object_evidence"
        elif candidate.get("basis") == "mistral_graphic_region":
            trigger = "graphic_region_without_object_evidence"
        else:
            continue
        targets.append({
            "target_id": "",
            "page_number": page_number,
            "bbox": bbox,
            "trigger": trigger,
            "candidate_region_ids": [candidate_id],
        })

    # Candidate suppliers sometimes emit duplicate boxes. One neutral crop is
    # enough, and avoids treating duplicated source geometry as two objects.
    deduplicated: list[dict[str, Any]] = []
    for target in sorted(
        targets,
        key=lambda item: (
            item["page_number"], item["bbox"]["top_left_y"],
            item["bbox"]["top_left_x"], item["candidate_region_ids"],
        ),
    ):
        match = next((
            existing for existing in deduplicated
            if existing["page_number"] == target["page_number"]
            and existing["bbox"] == target["bbox"]
        ), None)
        if match is not None:
            match["candidate_region_ids"].extend(target["candidate_region_ids"])
            match["trigger"] = "multiple_source_conflicts"
            continue
        deduplicated.append(deepcopy(target))
    for ordinal, target in enumerate(deduplicated, start=1):
        target["target_id"] = f"V75-C{ordinal:03d}"
        target["candidate_region_ids"] = sorted(set(target["candidate_region_ids"]))
    return deduplicated


def validate_detection_conflict_decisions(
    *,
    decisions: object,
    targets: list[dict[str, Any]],
    page_frames: dict[int, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate a complete neutral visual verdict for every conflict target."""
    if not isinstance(decisions, list):
        raise ValueError("V7.5 conflict decisions must be a list")
    targets_by_id = {str(target["target_id"]): target for target in targets}
    by_target: dict[str, dict[str, Any]] = {}
    for decision in decisions:
        if not isinstance(decision, dict):
            raise ValueError("V7.5 conflict decision must be an object")
        target_id = str(decision.get("target_id") or "")
        disposition = str(decision.get("disposition") or "")
        witness = str(decision.get("visual_witness") or "").strip()
        if (
            target_id not in targets_by_id
            or target_id in by_target
            or disposition not in RESOLUTION_DISPOSITIONS
            or not witness
            or len(witness) > 180
        ):
            raise ValueError("V7.5 conflict decision is invalid")
        normalized = {
            "target_id": target_id,
            "disposition": disposition,
            "visual_witness": witness,
        }
        if disposition == "admit_object_evidence":
            bbox = _bbox(decision.get("bbox"))
            core_bbox = _bbox(decision.get("core_bbox"))
            representation_kind = str(decision.get("representation_kind") or "").strip()
            target = targets_by_id[target_id]
            frame = page_frames.get(int(target["page_number"])) or {}
            dimensions = frame.get("fusion_dimensions") if isinstance(frame, dict) else None
            try:
                width = int(dimensions["width"])
                height = int(dimensions["height"])
            except (KeyError, TypeError, ValueError):
                raise ValueError("V7.5 conflict decision has no page frame") from None
            if (
                bbox is None or core_bbox is None or not representation_kind
                or len(representation_kind) > 64
                or not _contains(bbox, core_bbox)
                or not _overlaps(bbox, target["bbox"])
                or bbox["top_left_x"] < 0 or bbox["top_left_y"] < 0
                or bbox["bottom_right_x"] > width or bbox["bottom_right_y"] > height
            ):
                raise ValueError("V7.5 admitted Island geometry is invalid")
            normalized.update({
                "bbox": bbox,
                "core_bbox": core_bbox,
                "representation_kind": representation_kind,
            })
        elif disposition == "document_context":
            context_kind = str(decision.get("document_context_kind") or "")
            if context_kind not in DOCUMENT_CONTEXT_KINDS:
                raise ValueError("V7.5 document-context decision is invalid")
            normalized["document_context_kind"] = context_kind
        by_target[target_id] = normalized
    if set(by_target) != set(targets_by_id):
        raise ValueError("V7.5 conflict decisions must cover every target exactly once")
    return [by_target[str(target["target_id"])] for target in targets]


def apply_detection_conflict_admissions(
    *,
    payload: dict[str, Any],
    targets: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    candidate_regions: Sequence[dict[str, Any]] = (),
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Append only visually admitted Islands to the ordinary Discovery ledger."""
    result = deepcopy(payload)
    visual_groups = result.get("visual_groups")
    classifications = result.get("classifications")
    if not isinstance(visual_groups, list) or not isinstance(classifications, list):
        raise ValueError("V7.5 requires an ordinary Discovery payload")
    target_by_id = {str(target["target_id"]): target for target in targets}
    audit: list[dict[str, Any]] = []
    existing_group_ids = {
        str(group.get("group_id") or "")
        for group in visual_groups if isinstance(group, dict)
    }
    for ordinal, decision in enumerate(decisions, start=1):
        target = target_by_id[str(decision["target_id"])]
        audit_row = {
            "target_id": decision["target_id"],
            "page_number": target["page_number"],
            "candidate_region_ids": list(target["candidate_region_ids"]),
            "trigger": target["trigger"],
            **deepcopy(decision),
        }
        if decision["disposition"] == "admit_object_evidence":
            group_id = f"v75-conflict-{ordinal:03d}"
            if group_id in existing_group_ids:
                raise ValueError("V7.5 generated a duplicate Island ID")
            existing_group_ids.add(group_id)
            visual_groups.append({
                "group_id": group_id,
                "page_number": int(target["page_number"]),
                "location_hint": "independent visual conflict adjudication",
                "visual_description": decision["visual_witness"],
                "representation_kind": decision["representation_kind"],
                "bbox": deepcopy(decision["bbox"]),
                "core_bbox": deepcopy(decision["core_bbox"]),
            })
            classifications.append({
                "group_id": group_id,
                "evidence_class": "object_evidence",
                "classification_reason": decision["visual_witness"],
            })
            audit_row["admitted_group_id"] = group_id
        elif (decision["disposition"] == "document_context"
              and decision.get("document_context_kind") == "generic_plan"):
            source_box = target["bbox"]
            if not any(group["page_number"] == target["page_number"]
                       and _same_region(group.get("bbox"), source_box) for group in visual_groups):
                group_id = f"v75-context-{ordinal:03d}"
                visual_groups.append({
                    "group_id": group_id, "page_number": target["page_number"],
                    "location_hint": "reference plan confirmed in visual conflict review",
                    "visual_description": decision["visual_witness"],
                    "representation_kind": "location_plan",
                    "bbox": deepcopy(source_box), "core_bbox": deepcopy(source_box),
                })
                classifications.append({
                    "group_id": group_id, "evidence_class": "document_context",
                    "classification_reason": decision["visual_witness"],
                })
                audit_row["context_group_id"] = group_id
        audit.append(audit_row)
    # Only replace the coarse parent after independent reads verify every contained source.
    parents = {}
    for g in payload["visual_groups"]:
        parent = rectangle(g.get("bbox"))
        if not parent:
            continue
        parts = [t for t in targets if t["trigger"]=="contained_independent_regions"
                 and t["page_number"]==g["page_number"] and overlap(parent,rectangle(t["bbox"])) >= .82*area(rectangle(t["bbox"]))]
        if len(parts)>=2:
            parents[g["group_id"]] = parts
    discard = set()
    rows = {a["target_id"]:a for a in audit}
    for gid, parts in parents.items():
        confirmed = [rows[t["target_id"]] for t in parts if t["target_id"] in rows and rows[t["target_id"]].get("admitted_group_id")]
        if len(confirmed)==len(parts):
            discard.add(gid)
            for row in confirmed:
                row["replaced_coarse_view"] = gid
        else:
            for row in confirmed:
                discard.add(row["admitted_group_id"])
                row["retained_coarse_view"] = gid
    classes = {row["group_id"]: row["evidence_class"] for row in classifications}
    verified_sources: dict[int, list[tuple[str, tuple[int, ...]]]] = {}
    for region in candidate_regions:
        box = rectangle(region.get("bbox"))
        if region.get("basis") == "mistral_graphic_region" and box:
            verified_sources.setdefault(region["page_number"], []).append((region["candidate_region_id"], box))
    kept = []
    admitted = {row["admitted_group_id"]: row for row in audit if "admitted_group_id" in row}
    for group in visual_groups:
        group_id = group["group_id"]
        if group_id in discard or classes[group_id] != "object_evidence":
            continue
        if group_id in admitted:
            matches = [other for other in kept if _same_admitted_view(group, other, verified_sources)]
            if len(matches) == 1:
                retained = matches[0]["group_id"]
                admitted[group_id].update(duplicate_of=retained, retained_group_id=retained)
                admitted[group_id].pop("admitted_group_id")
                discard.add(group_id)
                continue
        kept.append(group)
    if discard:
        for key in ("visual_groups","classifications"):
            result[key] = [g for g in result[key] if g["group_id"] not in discard]
    return result, audit


def _same_region(left, right) -> bool:
    a, b = rectangle(left), rectangle(right)
    if not a or not b:
        return False
    shared = overlap(a, b)
    return shared >= .94 * (area(a) + area(b) - shared)


def _same_admitted_view(group, other, verified_sources) -> bool:
    if (group["page_number"] != other["page_number"]
            or normalize_detection_view_kind(group["representation_kind"]) != normalize_detection_view_kind(other["representation_kind"])
            or not _same_region(group.get("bbox"), other.get("bbox"))
            or not _same_region(group.get("core_bbox"), other.get("core_bbox"))):
        return False
    a, b = rectangle(group["core_bbox"]), rectangle(other["core_bbox"])
    common = {source for source, box in verified_sources.get(group["page_number"], ())
              if overlap(a, box) >= .90 * area(a) and overlap(b, box) >= .90 * area(b)}
    return len(common) == 1
