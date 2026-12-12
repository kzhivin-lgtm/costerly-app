"""Object-scoped export of saved Detection proof, without rerunning Detection."""
from copy import deepcopy
from hashlib import sha256
import json
from decimal import Decimal, InvalidOperation

from use_cases.estimation_dimension_graph import build_dimension_graph

VERSION = "estimation_detection_context_v7_1"
_BOX_KEYS = ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _coordinate_measurements(audit, islands, event_id, *, halo=False):
    coordinate_audit = audit.get("coordinate_dimension_audit") or {}
    if coordinate_audit.get("bbox_frame") != "ocr_page_pixels":
        return {}
    owned = {island["island_id"]: island for island in islands}
    inventory = {}
    for group in coordinate_audit.get("view_fingerprints") or []:
        vid = group.get("group_id")
        if vid not in owned:
            continue
        island = owned[vid]
        crop = island["bbox"]
        width = crop["bottom_right_x"] - crop["top_left_x"]
        height = crop["bottom_right_y"] - crop["top_left_y"]
        if width <= 0 or height <= 0:
            continue
        facts = {fact["fact_id"]: fact for fact in coordinate_audit.get("view_readings", {}).get(vid, [])
                 if fact.get("fact_id") and fact.get("page_number") == island["page_number"]}
        frame = crop
        if halo and facts:
            from agents.anthropic_adapter import build_detection_view_evidence_packages

            package, = build_detection_view_evidence_packages(
                visual_groups=[{"group_id": vid, "page_number": island["page_number"],
                                "evidence_class": "object_evidence"}],
                group_bboxes={vid: crop}, source_facts=list(facts.values()),
            )
            frame = package["bbox"]
            if frame == crop:
                continue
        frame_width = frame["bottom_right_x"] - frame["top_left_x"]
        frame_height = frame["bottom_right_y"] - frame["top_left_y"]
        readings = []
        for occurrence in group.get("occurrences") or []:
            refs = occurrence.get("source_fact_ids") or []
            bbox = occurrence.get("normalized_bbox") or {}
            if not refs or any(ref not in facts for ref in refs) or not all(
                isinstance(bbox.get(key), (int, float)) for key in _BOX_KEYS
            ):
                continue
            x0, y0, x1, y1 = (bbox[key] for key in _BOX_KEYS)
            try:
                value = Decimal(str(occurrence["value_mm"]))
            except (KeyError, InvalidOperation):
                continue
            if not value.is_finite() or value <= 0 or not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
                continue
            if not occurrence.get("occurrence_id") or occurrence.get("unit_basis") not in {"mm", "cm", "m"}:
                continue
            # The audit may have expanded its numeric evidence frame while
            # leaving the locked Registry View unchanged.
            source_box = facts[refs[0]].get("bbox") or {}
            if not all(isinstance(source_box.get(key), (int, float)) for key in _BOX_KEYS):
                continue
            if not occurrence.get("original_text") or facts[refs[0]].get("text") != occurrence["original_text"]:
                continue
            if any(abs((source_box[key] - origin) / size - bbox[key]) > .025
                   for key, origin, size in zip(_BOX_KEYS, (frame["top_left_x"], frame["top_left_y"]) * 2,
                                                (frame_width, frame_height) * 2, strict=True)):
                continue
            reading = {**deepcopy(occurrence),
                             "label_axis": "x" if (x1 - x0) * frame_width >= (y1 - y0) * frame_height else "y",
                             "source_refs": [f"detection:{event_id}:{ref}" for ref in refs],
                             "render_basis": "coordinate_ocr_audit"}
            if halo:
                reading["normalized_bbox"] = {
                    key: (source_box[key] - origin) / size
                    for key, origin, size in zip(_BOX_KEYS, (crop["top_left_x"], crop["top_left_y"]) * 2,
                                                 (width, height) * 2, strict=True)
                }
            readings.append(reading)
        if readings:
            inventory[vid] = readings
    return inventory


def resolve_frozen_view(local, candidates, published_ids):
    """A published ID fixes identity. Geometry still has to agree with its source."""
    if "source_view_id" not in local:
        matches = [p for p in candidates if p["page_number"] == local["page_number"] and p["bbox"] == local["bbox"]]
    else:
        from math import isclose
        source_id = local["source_view_id"]
        if source_id not in published_ids:
            raise ValueError("Detection view was not published for this object")
        matches = [p for p in candidates if p["visual_group_id"] == source_id and p["page_number"] == local["page_number"]
                   and all(isclose(local["bbox"][key], p["bbox"][key], rel_tol=0, abs_tol=1e-9) for key in _BOX_KEYS)]
    if len(matches) != 1:
        raise ValueError("missing/ambiguous exact island mapping")
    return matches[0]


def build_context(*, inputs, event, ocr_package=None, include_measurements=False, published_partition=False, registry_snapshot=None):
    """Support the saved hypothesis-review route; fail explicitly on other routes.

    Membership is taken from frozen input regions and matched exactly to the
    normalized Detection inventory. Accepted hypotheses are supporting model
    observations, not independent source facts or a new membership decision.
    """
    if not inputs or not event.get("id"):
        raise ValueError("inputs and Detection event identity required")
    run_ids = {r["input_payload"]["run_id"] for r in inputs}
    companies = {str(r["input_payload"]["company_id"]) for r in inputs}
    if run_ids != {event.get("run_id")} or companies != {str(event.get("company_id"))}:
        raise ValueError("Detection event belongs to another run/company")
    audit = event["raw_usage"]
    from agents.detection_page_receipts import review_pages
    pending = review_pages(audit)
    if pending:
        raise ValueError(f"Drawing views require review on PDF pages {pending}")
    source_fact_mapping = {}
    for row in inputs:
        source_fact_mapping.update(row["input_payload"].get("evidence", {}).get("cycle_facts_scope", {}))
    if ocr_package is not None:
        from agents.anthropic_adapter import build_detection_page_evidence_inventory
        source_items = {x["block_ref"]: x for row in inputs for container in ("evidence", "document_context")
                        for kind in ("ocr_blocks", "ocr_literal_items")
                        for x in row["input_payload"].get(container, {}).get(kind, []) if x.get("block_ref")}
        for fact in build_detection_page_evidence_inventory(ocr_package):
            if fact["fact_id"] in source_fact_mapping:
                continue  # The frozen registry already bound this code-issued source.
            matches = [ref for ref,x in source_items.items() if x.get("page_number") == fact["page_number"]
                       and x.get("text") == fact["text"] and x.get("bbox") == fact["bbox"]]
            if len(matches) > 1:
                raise ValueError("ambiguous OCR source-fact mapping")
            if matches:
                source_fact_mapping[fact["fact_id"]] = matches[0]
    for row in inputs:
        for item in row["input_payload"].get("evidence", {}).get("ocr_literal_items", ()):
            if item.get("source_fact_id") and item.get("block_ref"):
                source_fact_mapping[item["source_fact_id"]] = item["block_ref"]
    packages = audit.get("view_evidence_packages") or []
    hypotheses = ((audit.get("semantic_ledger_audit") or {}).get("object_hypotheses") or {}).get("accepted") or []
    if not packages or (not hypotheses and not published_partition):
        raise ValueError("supported normalized inventory/accepted hypothesis audit missing")
    ids = [p["visual_group_id"] for p in packages]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate Detection island")
    # Preserve raw proposal aliases appearing inside verbatim observations.
    aliases = {}
    view_kinds = {}
    for group in (audit.get("registry_decision_audit") or {}).get("visual_groups", []):
        matches = [p for p in packages if p["page_number"] == group["page_number"] and p["bbox"] == group["bbox"]]
        issued_id = audit.get("issued_view_ids", {}).get(group["group_id"])
        if issued_id:
            matches = [p for p in matches if p["visual_group_id"] == issued_id]
        if published_partition and not matches:
            continue
        if len(matches) != 1:
            raise ValueError("ambiguous Detection alias mapping")
        aliases[group["group_id"]] = matches[0]["visual_group_id"]
        kind = group.get("representation_kind")
        if isinstance(kind, str) and kind:
            view_kinds[matches[0]["visual_group_id"]] = kind
    objects, owned = [], set()
    packages_by_id = {p["visual_group_id"]: p for p in packages}
    frames = {f["page_number"]: f for f in audit.get("v5_9_coordinate_frame_audit", [])}
    zone_contract = audit.get("source_zones")
    zones = {}
    replaced = set()
    if zone_contract:
        from agents.detection_shared_sources import zone_packages
        zones = zone_packages(zone_contract, packages, frames, audit.get("coordinate_dimension_audit"),
                              (audit.get("drawing_text") or {}).get("page_readings", ()))
        replaced = set(zone_contract.get("replaced_sources", ()))
        packages_by_id.update(zones)
    for row in inputs:
        payload = row["input_payload"]
        oid = payload["object"]["object_id"]
        candidates = [p for p in packages if p["visual_group_id"] not in replaced]
        candidates.extend(p for p in zones.values() if p["object_id"] == oid and p["role"] == "depiction")
        islands = []
        for local in build_dimension_graph(input_row=row)["views"]:
            p = resolve_frozen_view(local, candidates, audit.get("published_view_ids", {}).get(oid, ()))
            sid = p["visual_group_id"]
            if sid in owned:
                raise ValueError("Detection island assigned to multiple objects")
            owned.add(sid)
            # Older frozen graphs use float coordinates in their serialized evidence digest.
            source_box = p["bbox"] if "source_view_id" in local else local["bbox"]
            island = dict(island_id=sid, local_view_id=local["view_id"],
                          page_number=local["page_number"], bbox=deepcopy(source_box))
            if sid in zones:
                island.update(source_island_id=p["source_id"], source_bbox=deepcopy(p["source_bbox"]),
                              detection_view_kind=p["representation_kind"], local_witness=p["witness"])
            if sid in view_kinds:
                island["detection_view_kind"] = view_kinds[sid]
            frame = frames.get(local["page_number"])
            if frame and (frame.get("source") == "mistral_page_dimensions" or published_partition):
                dims = frame["fusion_dimensions"]
                if not all(type(dims.get(k)) in (int, float) and dims[k] > 0 for k in ("width", "height")):
                    raise ValueError("invalid Detection coordinate frame")
                island["coordinate_frame_pixels"] = [dims["width"], dims["height"]]
                island["coordinate_frame_source"] = "detection_audit:" + frame["source"]
            if published_partition and "coordinate_frame_pixels" not in island:
                raise ValueError("published Detection island has no verified coordinate frame")
            islands.append(island)
        members = {i["island_id"] for i in islands}
        if {p["visual_group_id"] for p in zones.values() if p["object_id"] == oid and p["role"] == "depiction"} - members:
            raise ValueError("Published product is missing its Detection zone")
        selected = [deepcopy(h) for h in hypotheses if set(h["group_ids"]) <= members]
        covered = set().union(*(set(h["group_ids"]) for h in selected)) if selected else set()
        render_audit = (audit.get("semantic_ledger_audit") or {}).get("v7_11_presentation_render") or {}
        render_decisions = [deepcopy(r) for r in render_audit.get("decisions", [])
                            if r.get("disposition") == "attach" and r.get("render_group_id") in members
                            and r.get("technical_group_id") in covered]
        covered.update(r["render_group_id"] for r in render_decisions)
        if (not selected or covered != members) and not published_partition:
            raise ValueError("accepted hypotheses do not cover frozen membership")
        refs = {x["block_ref"] for container in ("evidence", "document_context")
                for kind in ("ocr_blocks", "ocr_literal_items")
                for x in payload.get(container, {}).get(kind, []) if x.get("block_ref")}
        # Explicit mappings are needed before accepting source-fact references.
        # Saved Ada hypotheses cite registry_view IDs only; do not invent SF links.
        if published_partition:
            for sid in members:
                for fact in packages_by_id[sid].get("source_facts", ()):
                    if fact.get("fact_id"):
                        ref = fact["fact_id"]
                        source_fact_mapping.setdefault(ref, f"detection:{event['id']}:{ref}")
                        refs.add(source_fact_mapping[ref])
        for h in selected if not published_partition else ():
            for fact in h.get("evidence", []):
                for ref in fact.get("source_fact_ids", []):
                    if ref.startswith("registry_view:"):
                        if ref.removeprefix("registry_view:") not in members:
                            raise ValueError("foreign hypothesis island reference")
                    elif ref not in refs and source_fact_mapping.get(ref) not in refs:
                        raise ValueError("unmapped Detection source fact")
        facts = [deepcopy(f) for f in (audit.get("semantic_ledger_audit") or {}).get("accepted", [])
                 if {f.get("group_id_a"), f.get("group_id_b")} <= members]
        for index, fact in enumerate(facts, 1):
            fact["observation_id"] = f"detection:{event['id']}:{payload['object']['object_id']}:observation-{index:03d}"
        objects.append(dict(input_id=row["input_id"], object_id=payload["object"]["object_id"],
                            quantity=payload["object"]["quantity"], islands=islands,
                            accepted_hypotheses=selected, accepted_observations=facts,
                            presentation_render_decisions=render_decisions,
                            source_fact_mapping={k:v for k,v in source_fact_mapping.items() if v in refs},
                            observation_aliases={k: v for k, v in aliases.items() if v in members}))
        if zone_contract:
            objects[-1]["source_references"] = [
                {k:deepcopy(p[k]) for k in ("visual_group_id","page_number","bbox","source_id","source_bbox",
                                           "representation_kind","role","mark","witness")}
                for p in zones.values() if p["object_id"] == oid and p["role"] == "reference"]
    result = dict(contract_version=VERSION, run_id=event["run_id"], detection_event_id=event["id"],
                source_audit_sha256=digest(audit),
                compiler_version=(audit.get("v5_merge_audit") or {}).get("compiler_version"),
                authority="Frozen membership; prior model observations support interpretation and must be checked against source pixels/text.",
                objects=objects)
    if zone_contract:
        result["source_zone_version"] = zone_contract["contract_version"]
    if include_measurements:
        available = audit.get("dimension_inventory_valid") and isinstance(audit.get("dimension_inventory"), list)
        if not available and not published_partition:
            raise ValueError("saved Detection dimension inventory unavailable")
        graph = audit.get("dimension_graph_audit") or {}
        result.update(contract_version="estimation_detection_context_v7_2",
            authority="Reuse frozen membership, established island correspondences and normalized measurements. Resolve concrete conflicts only; no repeated membership proof.",
            unit_context=dict(declared=deepcopy(audit.get("document_dimension_unit_profile") or {}),
                effective_unit=graph.get("effective_document_dimension_unit", "unknown"),
                reason=graph.get("effective_document_dimension_unit_reason", "unknown"),
                source="saved_detection_audit"))
        for obj in objects:
            members = {i["island_id"] for i in obj["islands"]}
            inventory = [deepcopy(row) for row in (audit["dimension_inventory"] if available else ())
                         if row["group_id"] in members]
            if not published_partition and {r["group_id"] for r in inventory} != members:
                raise ValueError("dimension inventory must cover all owned islands, including empty rows")
            seen_measurements = set()
            for row in inventory:
                kept = []
                for measurement in row.get("occurrences", []):
                    mid = measurement.get("occurrence_id")
                    if not mid or mid in seen_measurements:
                        if published_partition:
                            result.setdefault("measurement_issues", []).append({
                                "code": "missing_or_duplicate_measurement_alias", "source": deepcopy(measurement)})
                            continue  # The source remains available through the registry.
                        raise ValueError("duplicate Detection measurement")
                    seen_measurements.add(mid)
                    try:
                        value = Decimal(str(measurement["value_mm"]))
                    except InvalidOperation as exc:
                        if published_partition:
                            continue
                        raise ValueError("invalid normalized Detection value") from exc
                    if not value.is_finite() or value <= 0:
                        # Zero-level annotations are valid source datums, but
                        # this inventory is used only for physical dimensions.
                        if published_partition:
                            continue
                        raise ValueError("invalid normalized Detection value")
                    refs = measurement.get("source_fact_ids") or []
                    if not refs or any(ref not in obj["source_fact_mapping"] for ref in refs):
                        if published_partition:
                            continue
                        raise ValueError("measurement has unmapped OCR provenance")
                    measurement["source_refs"] = [obj["source_fact_mapping"][ref] for ref in refs]
                    kept.append(measurement)
                row["occurrences"] = kept
            if published_partition:
                present = {row["group_id"] for row in inventory}
                inventory.extend({"group_id": sid, "occurrences": []} for sid in sorted(members - present))
                coordinate_inventory = _coordinate_measurements(audit, obj["islands"], event["id"])
                if coordinate_inventory:
                    obj["coordinate_dimension_inventory"] = coordinate_inventory
                halo_inventory = _coordinate_measurements(audit, obj["islands"], event["id"], halo=True)
                if halo_inventory:
                    obj["coordinate_dimension_halo_inventory"] = halo_inventory
            obj["dimension_inventory"] = inventory
            obj["dimension_correspondences"] = [
                dict(group_id_a=edge["group_id_a"], group_id_b=edge["group_id_b"],
                     evidence_facts=deepcopy(edge["evidence_facts"]))
                for edge in audit.get("positive_relation_edges", [])
                if {edge.get("group_id_a"), edge.get("group_id_b")} <= members
                and any(f.get("evidence_type") in {"dimension_equality", "dimension_transform", "visual_dimension_similarity"}
                        for f in edge.get("evidence_facts", []))]
    source_hashes = {row.get("original_content_sha256") for row in inputs}
    if len(source_hashes) == 1 and (source_hash := next(iter(source_hashes))) and len(source_hash) == 64:
        from use_cases.cycle_facts.registry import build_registry, validate_scope
        registry = registry_snapshot or build_registry(company_id=next(iter(companies)), run_id=event["run_id"],
                                                       source_sha256=source_hash, audit=audit)
        validate_scope(registry, company_id=next(iter(companies)), run_id=event["run_id"], source_sha256=source_hash)
        from use_cases.cycle_facts.registry import proof_digest
        if registry.get("detection_proof_sha256") != proof_digest(audit):
            raise ValueError("Cycle facts do not match the approved Detection evidence")
        result["cycle_facts"] = registry
    elif registry_snapshot is not None:
        raise ValueError("Registry input has no unique original identity")
    return result
