"""Build the immutable Detection-to-Estimation evidence handoff.

The builder is intentionally storage-agnostic. Detection creates the private
artifacts while it still has the uploaded document in memory; this module only
records their immutable references with the already-produced OCR evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from use_cases.cycle_facts.references import ocr_source_ref, view_ocr_source_ref
from typing import Any, Mapping, Sequence

ESTIMATION_INPUT_CONTRACT_VERSION = "estimation_input_v4"
@dataclass(frozen=True)
class EvidenceArtifact:
    storage_ref: str
    page_number: int
    artifact_kind: str


def _legacy_pages(value: Any) -> tuple[dict[str, Any], ...]:
    if isinstance(value, (list, tuple, set)):
        raw_values = value
    else:
        raw_values = str(value or "").replace(";", ",").split(",")
    pages: set[int] = set()
    for raw in raw_values:
        try:
            page = int(str(raw).strip())
        except (TypeError, ValueError):
            continue
        if page > 0:
            pages.add(page)
    return tuple({"page_number": page, "source_label": str(page)} for page in sorted(pages))


def _page_refs(detected_object: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    explicit = detected_object.get("evidence_page_refs")
    if explicit is None:
        return _legacy_pages(detected_object.get("evidence_pages"))
    if not isinstance(explicit, (list, tuple)):
        raise ValueError("evidence_page_refs must be a list")
    result: list[dict[str, Any]] = []
    for item in explicit:
        if not isinstance(item, Mapping):
            raise ValueError("evidence_page_refs entries must be objects")
        try:
            page_number = int(item.get("page_number"))
        except (TypeError, ValueError) as exc:
            raise ValueError("evidence_page_refs page_number must be numeric") from exc
        if page_number < 1:
            raise ValueError("evidence_page_refs page_number must be positive")
        row = {
            "page_number": page_number,
            "source_label": str(item.get("source_label") or page_number),
            # Regions are retrieval pointers selected by Detection.  They are
            # deliberately retained, while the UI-only preview box is not.
            "regions": [dict(region) for region in item.get("regions") or [] if isinstance(region, Mapping)],
        }
        if "source_view_ids" in item:
            row["source_view_ids"] = list(item["source_view_ids"])
        result.append(row)
    return tuple(sorted(result, key=lambda item: (item["page_number"], item["source_label"])))


def _artifact_payload(artifacts: Sequence[EvidenceArtifact], page_numbers: tuple[int, ...]) -> tuple[dict[str, Any], ...]:
    result = []
    for artifact in artifacts:
        if artifact.page_number not in page_numbers:
            continue
        if not artifact.storage_ref.startswith("storage://rfq-estimation-evidence/"):
            raise ValueError("evidence artifact must be in the private evidence bucket")
        if artifact.artifact_kind != "page":
            raise ValueError("unsupported evidence artifact kind")
        result.append(
            {
                "storage_ref": artifact.storage_ref,
                "page_number": artifact.page_number,
                "artifact_kind": artifact.artifact_kind,
            }
        )
    return tuple(sorted(result, key=lambda item: (item["artifact_kind"], item["page_number"], item["storage_ref"])))


def build_estimation_input(
    *,
    run: Mapping[str, Any],
    detected_object: Mapping[str, Any],
    ocr_event_id: str,
    ocr_package: Mapping[str, Any],
    evidence_artifacts: Sequence[EvidenceArtifact],
    versions: Mapping[str, str],
    cycle_facts_ref: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Freeze only approved object facts and their already-derived evidence."""

    run_id = str(run.get("run_id") or "").strip()
    company_id = str(run.get("company_id") or detected_object.get("company_id") or "").strip()
    object_id = str(detected_object.get("object_id") or "").strip()
    if not run_id or not company_id or not object_id:
        raise ValueError("run_id, company_id and object_id are required")
    if not str(ocr_event_id or "").strip():
        raise ValueError("ocr_event_id is required")
    page_refs = _page_refs(detected_object)
    if not page_refs:
        raise ValueError("object evidence must contain at least one physical page reference")
    pages = tuple(ref["page_number"] for ref in page_refs)
    evidence = dict(ocr_package.get("evidence") or {})
    drawing_text = evidence.get("drawing_text") or {}
    contract = evidence.get("source_zones") or {}
    zones_by_page = {}
    for zone in contract.get("zones", ()):
        page_number = contract["sources"][zone["source_id"]]["page_number"]
        zones_by_page.setdefault(page_number, []).append(zone)
    physical_boxes = {page["page_number"]: page.get("regions", ()) for page in page_refs}
    annotation_ids_by_source: dict[tuple, set[str]] = {}

    def text_key(item):
        bbox = item.get("bbox") or {}
        return (
            item["page_number"], item.get("text"),
            tuple(bbox.get(key) for key in ("top_left_x", "top_left_y", "bottom_right_x", "bottom_right_y")),
        )

    for annotation in drawing_text.get("annotation_bindings", ()):
        for fact in annotation["source_facts"]:
            annotation_ids_by_source.setdefault(text_key(fact), set()).update(annotation["object_ids"])

    def cited_ocr_items(kind: str, ref_prefix: str) -> list[dict[str, Any]]:
        items = []
        for item_index, item in enumerate(evidence.get(kind) or [], start=1):
            if not isinstance(item, Mapping) or item.get("page_number") not in pages:
                continue
            owners = annotation_ids_by_source.get(text_key(item))
            if owners is not None and object_id not in owners:
                continue
            page_number = int(item["page_number"])
            if page_number in zones_by_page and owners is None:
                from agents.detection_shared_sources import inside
                box = item.get("bbox")
                zones = zones_by_page[page_number]
                owned = physical_boxes[page_number]
                if not any(inside(box, region) for region in owned) or any(
                    z["role"] == "depiction" and z["object_id"] != object_id and inside(box,z["bbox"]) for z in zones
                ):
                    continue
            items.append({
                **dict(item),
                "block_ref": ocr_source_ref(ocr_event_id, page_number, ref_prefix, item_index),
            })
        return items

    blocks = cited_ocr_items("text_blocks", "b")
    literal_items = cited_ocr_items("literal_items", "l")
    view_readings = [
        reading for reading in drawing_text.get("view_ocr", ())
        if not reading.get("annotation") and object_id in reading.get("object_ids", ())
        and reading["page_number"] in pages
    ]
    attached_notes = [
        annotation for annotation in drawing_text.get("annotation_bindings", ())
        if object_id in annotation["object_ids"] and annotation["page_number"] in pages
    ]
    recovered_notes = [
        fact for annotation in attached_notes for fact in annotation["source_facts"]
        if fact.get("annotation")
    ]
    for reading in [*view_readings, *recovered_notes]:
        literal_items.append({
            **reading,
            "block_ref": view_ocr_source_ref(ocr_event_id, reading["page_number"], reading["fact_id"]),
            "source_fact_id": reading["fact_id"],
        })
    # Estimation needs the source capabilities that Detection already observed
    # in order to distinguish a vector-drawing dimension route from a raster
    # visual-only route.  These are evidence descriptors, not object facts.
    geometry_context = {
        "page_profiles": [
            dict(item)
            for item in evidence.get("page_profiles") or []
            if isinstance(item, Mapping) and item.get("page_number") in pages
        ],
        "graphic_regions": [
            dict(item)
            for item in evidence.get("graphic_regions") or []
            if isinstance(item, Mapping) and item.get("page_number") in pages
        ],
        "vector_line_segments": [
            dict(item)
            for item in evidence.get("vector_line_segments") or []
            if isinstance(item, Mapping) and item.get("page_number") in pages
        ],
        "rendering": dict(ocr_package.get("rendering") or {}),
    }
    cycle_scope = {}
    snapshot = evidence.get("cycle_facts")
    if snapshot is not None:
        from use_cases.cycle_facts.registry import source_scope
        cycle_scope = source_scope(snapshot, [*blocks, *literal_items])
    artifacts = _artifact_payload(evidence_artifacts, pages)
    if not artifacts:
        raise ValueError("at least one full source-page artifact is required")
    return {
        "contract_version": ESTIMATION_INPUT_CONTRACT_VERSION,
        "run_id": run_id,
        "company_id": company_id,
        "document": {
            "file_name": str(run.get("file_name") or ""),
            "ocr_event_id": str(ocr_event_id),
            "ocr_contract_version": str(ocr_package.get("contract_version") or ""),
        },
        "object": {
            "object_id": object_id,
            "object_name": str(detected_object.get("object_name") or ""),
            "quantity": detected_object.get("quantity"),
            "quantity_explicit": bool(detected_object.get("quantity_explicit")),
            "review_required": bool(detected_object.get("review_required")),
            "evidence_pages": list(page_refs),
        },
        "evidence": {
            "ocr_blocks": blocks,
            "ocr_literal_items": literal_items,
            "artifacts": list(artifacts),
            "geometry_context": geometry_context,
            **({"cycle_facts_ref": dict(cycle_facts_ref), "cycle_facts_scope": cycle_scope} if cycle_facts_ref else {}),
            **({"sheet_annotations": attached_notes} if attached_notes else {}),
        },
        "versions": {key: str(value) for key, value in versions.items()},
    }
