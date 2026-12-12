"""Source-grounded Discovery geometry before crops and Membership.

Valid proposals are preserved. Repair only a unique, bounded source envelope;
never sacrifice the physical core to make a containment check pass. One guard
instance owns the document's single corrective-call budget across request paths.
"""
from copy import deepcopy

VERSION = "discovery_geometry_normalized_v2"
CORRECTION_COORDINATE_MAX = 1000
CORRECTION_FRAME = {axis: CORRECTION_COORDINATE_MAX for axis in ("width", "height")}
MAX_CORRECTIVE_CALLS = 1
CONTEXT_ENVELOPE_MARGIN_PX = 2
CONTEXT_ENVELOPE_KINDS = frozenset({"presentation_render", "table"})
BOX_KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")


class DiscoveryGeometryError(ValueError):
    pass


def valid_box(box):
    return (isinstance(box, dict) and set(box) == set(BOX_KEYS)
            and all(type(box[k]) is int for k in BOX_KEYS)
            and 0 <= box["top_left_x"] < box["bottom_right_x"]
            and 0 <= box["top_left_y"] < box["bottom_right_y"])


def contains(outer, inner):
    return (outer["top_left_x"] <= inner["top_left_x"]
            and outer["top_left_y"] <= inner["top_left_y"]
            and outer["bottom_right_x"] >= inner["bottom_right_x"]
            and outer["bottom_right_y"] >= inner["bottom_right_y"])


def overlaps(a, b):
    return (max(a["top_left_x"], b["top_left_x"]) < min(a["bottom_right_x"], b["bottom_right_x"])
            and max(a["top_left_y"], b["top_left_y"]) < min(a["bottom_right_y"], b["bottom_right_y"]))


def dimensions(frame):
    return (frame or {}).get("fusion_dimensions") or frame or {}


def valid_source_size(frame):
    size = dimensions(frame)
    return all(type(size.get(axis)) is int and size[axis] > 0 for axis in ("width", "height"))


def on_page(box, frame):
    size = dimensions(frame)
    return (valid_box(box) and valid_source_size(frame)
            and box["bottom_right_x"] <= size["width"] and box["bottom_right_y"] <= size["height"])



def scale_box(box, source_size, target_size):
    return {
        key: round(box[key] * target_size[axis] / source_size[axis])
        for key, axis in zip(BOX_KEYS, ("width", "height") * 2, strict=True)
    }


def correction_context(payload, issues, candidates, frames):
    """Only show grounded hints, all in the same coordinate frame as the answer."""
    issue_by_id = {row["group_id"]: row["error"] for row in issues}
    pages = {row["page_number"] for row in issues}

    def normalized_geometry(row, fields):
        frame = frames[row["page_number"]]
        return {
            key: scale_box(row[key], dimensions(frame), CORRECTION_FRAME)
            for key in fields if on_page(row.get(key), frame)
        }

    invalid, neighbours = [], []
    for group in payload["visual_groups"]:
        if group["page_number"] not in pages:
            continue
        row = {key: group[key] for key in (
            "group_id", "page_number", "representation_kind", "visual_description", "location_hint",
        ) if key in group}
        row.update(normalized_geometry(group, ("bbox", "core_bbox")))
        if group["group_id"] in issue_by_id:
            invalid.append({**row, "issue": issue_by_id[group["group_id"]]})
        else:
            neighbours.append(row)
    sources = []
    for candidate in candidates:
        if candidate.get("page_number") not in pages:
            continue
        geometry = normalized_geometry(candidate, ("bbox",))
        if geometry:
            sources.append({key: candidate[key] for key in ("candidate_region_id", "page_number", "basis")
                            if key in candidate} | geometry)
    return {"version": VERSION, "coordinates": CORRECTION_FRAME, "invalid_groups": invalid,
            "source_candidates": sources, "neighbouring_groups": neighbours}


def correction_schema(group_ids):
    """One shared identity/count contract for request, binder and tests."""
    box = {"type": "object", "properties": {
        key: {"type": "integer", "minimum": 0, "maximum": CORRECTION_COORDINATE_MAX} for key in BOX_KEYS
    },
           "required": list(BOX_KEYS), "additionalProperties": False}
    item = {"type": "object", "properties": {"group_id": {"type": "string", "enum": list(group_ids)},
            "bbox": box, "core_bbox": deepcopy(box)},
            "required": ["group_id", "bbox", "core_bbox"], "additionalProperties": False}
    return {"type": "object", "properties": {"repairs": {"type": "array", "items": item,
            "minItems": len(group_ids), "maxItems": len(group_ids)}},
            "required": ["repairs"], "additionalProperties": False}


def bind_correction(raw, payload, group_ids, frames):
    rows = raw.get("repairs") if isinstance(raw, dict) and set(raw) == {"repairs"} else None
    if not isinstance(rows, list) or len(rows) != len(group_ids):
        raise DiscoveryGeometryError("Geometry correction must return every requested group exactly once")
    result, seen = deepcopy(payload), set()
    by_id = {g["group_id"]: g for g in result["visual_groups"]}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"group_id", "bbox", "core_bbox"}:
            raise DiscoveryGeometryError("Geometry correction may change coordinates only")
        ident = row.get("group_id")
        if not isinstance(ident, str) or ident not in group_ids or ident in seen:
            raise DiscoveryGeometryError("Geometry correction has foreign or duplicate group identity")
        seen.add(ident)
        group = by_id[ident]
        for key in ("bbox", "core_bbox"):
            if not on_page(row[key], CORRECTION_FRAME):
                raise DiscoveryGeometryError(
                    f"Geometry correction {key} for {ident} must have positive area within "
                    f"the 0–{CORRECTION_COORDINATE_MAX} image frame"
                )
            group[key] = scale_box(row[key], CORRECTION_FRAME, dimensions(frames[group["page_number"]]))
    return result


class DiscoveryGeometryGuard:
    def __init__(self, normalize_envelopes, normalize_cores):
        self.normalize_envelopes = normalize_envelopes
        self.normalize_cores = normalize_cores
        self.corrective_calls = 0
        self.audit = []

    def inspect(self, payload, frames):
        groups = payload.get("visual_groups")
        if not isinstance(groups, list):
            raise DiscoveryGeometryError("Discovery visual_groups must be an array")
        ids = [g.get("group_id") if isinstance(g, dict) else None for g in groups]
        if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
            raise DiscoveryGeometryError("Discovery group identities must be unique before geometry correction")
        issues = []
        for group in groups:
            ident, page = group["group_id"], group.get("page_number")
            error = None
            if type(page) is not int or page < 1 or (frames and page not in frames):
                error = "group has no declared source-page coordinate frame"
            elif not valid_box(group.get("bbox")) or not valid_box(group.get("core_bbox")):
                error = "bbox/core_bbox must have integer, nonnegative, positive-area geometry"
            elif frames and (not on_page(group["bbox"], frames[page]) or not on_page(group["core_bbox"], frames[page])):
                error = "bbox/core_bbox exceeds its declared source page"
            else:
                try:
                    mapping = {ident: ident}
                    envelopes = self.normalize_envelopes([group], group_id_mapping=mapping)
                    self.normalize_cores([group], group_id_mapping=mapping, evidence_envelopes=envelopes)
                except ValueError as exc:
                    error = str(exc)
            if error:
                issues.append({"group_id": ident, "page_number": page, "error": error,
                               "bbox": deepcopy(group.get("bbox")), "core_bbox": deepcopy(group.get("core_bbox"))})
        return issues

    def recover_sources(self, payload, candidates, frames):
        repairs = []
        groups = payload["visual_groups"]
        for group in groups:
            box, core, page = group.get("bbox"), group.get("core_bbox"), group.get("page_number")
            frame = frames.get(page) if type(page) is int else None
            if not frame or not on_page(box, frame) or not on_page(core, frame) or contains(box, core):
                continue
            supported = []
            for source in candidates:
                candidate = source.get("bbox")
                if (source.get("basis") != "mistral_graphic_region" or source.get("page_number") != page
                        or not isinstance(source.get("candidate_region_id"), str)
                        or not on_page(candidate, frame) or not contains(candidate, box) or not contains(candidate, core)):
                    continue
                if any(other is not group and other.get("page_number") == page
                       and valid_box(other.get("core_bbox")) and overlaps(candidate, other["core_bbox"])
                       for other in groups):
                    continue
                supported.append(source)
            if len(supported) == 1:
                source = supported[0]
                envelope = source["bbox"]
                evidence = {"reason": "unique_source_envelope_preserves_physical_core",
                            "source_candidate_id": source["candidate_region_id"]}
            elif not supported and group.get("representation_kind") in CONTEXT_ENVELOPE_KINDS:
                envelope = {key: (min if key.startswith("top_left") else max)(box[key], core[key])
                            for key in BOX_KEYS}
                if not on_page(envelope, frame) or any(
                    abs(envelope[key] - box[key]) > CONTEXT_ENVELOPE_MARGIN_PX for key in BOX_KEYS
                ):
                    continue
                if any(other is not group and other.get("page_number") == page
                       and valid_box(other.get("core_bbox")) and overlaps(envelope, other["core_bbox"])
                       and not overlaps(box, other["core_bbox"]) for other in groups):
                    continue
                evidence = {"reason": "bounded_context_envelope_preserves_core",
                            "margin_px": CONTEXT_ENVELOPE_MARGIN_PX}
            else:
                continue
            group["bbox"] = deepcopy(envelope)
            repairs.append({"group_id": group["group_id"], "page_number": page, **evidence,
                            "original_bbox": deepcopy(box), "original_core_bbox": deepcopy(core),
                            "canonical_bbox": deepcopy(envelope)})
        return repairs

    def reconcile(self, payload, *, candidates, frames, phase, correct=None):
        result = deepcopy(payload)
        entry = {"version": VERSION, "phase": phase, "max_corrective_calls": MAX_CORRECTIVE_CALLS,
                 "initial_issues": [], "source_repairs": [], "correction_attempted": False}
        groups = payload.get("visual_groups") if isinstance(payload, dict) else None
        if isinstance(groups, list):
            entry["input_views"] = [
                {key: group.get(key) for key in ("group_id", "page_number", "region_class", "representation_kind", "bbox", "core_bbox")}
                for group in groups if isinstance(group, dict)]
        self.audit.append(entry)
        try:
            issues = self.inspect(result, frames)
            entry["initial_issues"] = deepcopy(issues)
            entry["source_repairs"] = self.recover_sources(result, candidates, frames)
            issues = self.inspect(result, frames)
            if issues:
                if correct is None or self.corrective_calls >= MAX_CORRECTIVE_CALLS:
                    raise DiscoveryGeometryError("Discovery geometry remains invalid; corrective-call budget exhausted or unavailable")
                if any(
                    type(i["page_number"]) is not int or not valid_source_size(frames.get(i["page_number"]))
                    for i in issues
                ):
                    raise DiscoveryGeometryError("Cannot correct geometry without a declared source-page frame")
                self.corrective_calls += 1
                entry["correction_attempted"] = True
                ids = [i["group_id"] for i in issues]
                before_correction = deepcopy(result)
                raw = correct(deepcopy(result), deepcopy(issues), correction_schema(ids))
                entry["normalized_repairs"] = deepcopy(raw.get("repairs")) if isinstance(raw, dict) else None
                result = bind_correction(raw, result, ids, frames)
                entry["corrected_coordinates"] = [
                    {key: deepcopy(group[key]) for key in ("group_id", "bbox", "core_bbox")}
                    for group in result["visual_groups"] if group["group_id"] in ids
                ]
                entry["source_repairs"].extend(self.recover_sources(result, candidates, frames))
                issues = self.inspect(result, frames)
                if issues:
                    entry["final_issues"] = deepcopy(issues)
                    raise DiscoveryGeometryError("Discovery geometry remains invalid after its single corrective call")
                # Preserve pre-existing overlaps, but never accept a correction
                # that newly claims a neighbouring physical depiction.
                original = {g["group_id"]: g for g in before_correction["visual_groups"]}
                claims = []
                for group in result["visual_groups"]:
                    if group["group_id"] not in ids:
                        continue
                    previous = original[group["group_id"]]
                    for other in result["visual_groups"]:
                        if other is group or other["page_number"] != group["page_number"]:
                            continue
                        old_other = original[other["group_id"]].get("core_bbox")
                        already_shared = valid_box(old_other) and any(
                            valid_box(previous.get(k)) and overlaps(previous[k], old_other)
                            for k in ("bbox", "core_bbox"))
                        if overlaps(group["bbox"], other["core_bbox"]) and not already_shared:
                            claims.append({"group_id": group["group_id"], "neighbour_id": other["group_id"]})
                if claims:
                    entry["new_spatial_claims"] = claims
                    raise DiscoveryGeometryError("Geometry correction newly claims a neighbouring physical core")
            entry["status"] = "recovered" if entry["initial_issues"] else "valid"
            entry["corrective_calls_used"] = self.corrective_calls
            return result
        except Exception as exc:
            entry.update(status="failed", error=f"{type(exc).__name__}: {exc}", corrective_calls_used=self.corrective_calls)
            raise
