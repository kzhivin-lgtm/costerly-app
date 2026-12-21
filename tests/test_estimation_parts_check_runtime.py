import hashlib
import json

import pytest

from tools import probe_estimation_v9
from tools.probe_estimation_v8_3 import review_elevations
from use_cases import estimation_parts_check_runtime as runtime
from use_cases.estimation_detection_context_v7 import build_context


@pytest.mark.parametrize("fail_understanding", [False, True])
def test_real_pipeline_emits_only_completed_stage_boundaries(monkeypatch, tmp_path, fail_understanding):
    """Run pipeline orchestration offline, including its real artifact writes."""
    from argparse import Namespace
    import pymupdf
    from tools import probe_estimation_v8_3 as pipeline, estimation_block_geometry as geometry
    from tools import estimation_geometry_parts as parts_engine
    from use_cases import estimation_v9_inventory as inventory, estimation_object_inventory as objects
    from use_cases import estimation_lighting_ownership as lighting
    from use_cases import estimation_display_parts as display, estimation_door_hardware as hardware
    from use_cases import estimation_cb_geometry_parts as layups

    pdf = tmp_path / "source.pdf"
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(pdf)
    out = tmp_path / "output"
    events = []
    def extract(pdf, detection, folder, key, *, allow_raster):
        assert allow_raster is True
        folder.mkdir()
        (folder / "estimation-offline-all-islands-evidence.json").write_text(json.dumps({
            "source_sha256": {key: hashlib.sha256(pdf.read_bytes()).hexdigest()}}))
        events.append("geometry")
    monkeypatch.setattr(pipeline, "extract_islands", extract)
    def initial(*_, **kw):
        if fail_understanding:
            raise ValueError("understanding failed")
        events.append("understanding")
        return {}, {}, {}, None, {"islands": [], "understanding": {}}, {}, "hash", {}, {}, []
    monkeypatch.setattr(pipeline, "run_initial", initial)
    monkeypatch.setattr(pipeline, "find_front_and_blocks", lambda *_, **kw: {})
    monkeypatch.setattr(pipeline, "native_locator", lambda *_: None)
    monkeypatch.setattr(pipeline, "raster_locator", lambda *_: events.append("locators"))
    monkeypatch.setattr(pipeline, "write_finish_overlays", lambda *_: None)
    monkeypatch.setattr(objects, "build_object_inventory", lambda *_, **kw: {"objects": {}})
    monkeypatch.setattr(objects, "reconcile_object_inventory", lambda *_: {})
    monkeypatch.setattr(inventory, "bind_native_components", lambda *_: None)
    monkeypatch.setattr(inventory, "apply_source_findings", lambda *_: None)
    monkeypatch.setattr(inventory, "check_inventory", lambda *_: events.append("inventory") or {"objects": {}})
    monkeypatch.setattr(pipeline, "_write_inventory_check", lambda *_: None)
    monkeypatch.setattr(geometry, "run_block_geometry", lambda *_, **kw: events.append("blocks") or {"objects": {}})
    monkeypatch.setattr(lighting, "resolve_lighting_ownership", lambda *_: None)
    monkeypatch.setattr(inventory, "refresh_source_coverage", lambda *_: None)
    monkeypatch.setattr(inventory, "add_inventory_geometry", lambda *_: None)
    monkeypatch.setattr(parts_engine, "run_geometry_parts", lambda *_, **kw: {"objects": {}})
    monkeypatch.setattr(inventory, "include_standalone_parts_scopes", lambda *_: None)
    monkeypatch.setattr(display, "add_source_casework_parts", lambda *_, **kw: None)
    monkeypatch.setattr(display, "add_source_display_glass_parts", lambda *_: None)
    monkeypatch.setattr(hardware, "add_push_latches", lambda *_: None)
    monkeypatch.setattr(layups, "apply_sheet_layups", lambda *_: None)
    monkeypatch.setattr(inventory, "check_parts", lambda *_: {"objects": {}, "source_coverage": "reviewed"})
    args = Namespace(pdf=pdf, key="doc", output=out, geometry=None, resume=False, block_geometry=True,
                     cb_parts=True, parts_profile=None, saved_dimension_inventory=None, material_context=None,
                     dimension_reader=None, dimension_unit=None)
    def run():
        return pipeline.run_pipeline(args, {"detection_context": {"objects": []}}, version="9", on_stage=events.append)
    if fail_understanding:
        with pytest.raises(ValueError, match="understanding failed"):
            run()
        assert events == ["geometry", "geometry_ready"]
        assert not (out / "parts-check.json").exists()
    else:
        run()
        assert events == ["geometry", "geometry_ready", "understanding", "understanding_ready",
                          "locators", "locators_ready", "inventory", "inventory_ready",
                          "blocks", "block_geometry_ready", "parts_ready"]
        assert json.loads((out / "parts-check.json").read_text())["source_coverage"] == "reviewed"


def test_published_partition_accepts_singletons_and_keeps_only_bound_dimensions():
    box = dict(top_left_x=10, top_left_y=10, bottom_right_x=70, bottom_right_y=70)
    inputs = [{"input_id": "input", "input_payload": {
        "contract_version": "estimation_input_v4", "company_id": "company", "run_id": "run",
        "object": {"object_id": "object", "quantity": 1,
                   "evidence_pages": [{"page_number": 1, "regions": [box]}]},
    }}]
    event = {"id": "detection", "company_id": "company", "run_id": "run", "raw_usage": {
        "view_evidence_packages": [{"visual_group_id": "view", "page_number": 1, "bbox": box,
                                    "source_facts": [{"fact_id": "note", "source": "native_pdf_text"}]}],
        "v5_9_coordinate_frame_audit": [{"page_number": 1, "source": "mistral_page_dimensions",
                                         "fusion_dimensions": {"width": 100, "height": 100}}],
        "dimension_inventory_valid": True,
        "dimension_inventory": [{"group_id": "view", "occurrences": [
            {"occurrence_id": "datum", "value_mm": "0", "source_fact_ids": ["note"]},
            {"occurrence_id": "width", "value_mm": "510", "source_fact_ids": ["note"]},
            {"occurrence_id": "unbound", "value_mm": "720", "source_fact_ids": ["unknown"]},
        ]}],
    }}
    context = build_context(inputs=inputs, event=event, include_measurements=True, published_partition=True)
    obj, = context["objects"]
    assert obj["islands"][0]["island_id"] == "view"
    measurement, = obj["dimension_inventory"][0]["occurrences"]
    assert measurement["occurrence_id"] == "width"
    assert measurement["source_refs"] == ["detection:detection:note"]

    for pages in ([1], [2]):
        flagged = {**event, "raw_usage": {**event["raw_usage"], "discovery_coverage_gaps": {"review_pages": pages}}}
        flagged_context = build_context(inputs=inputs, event=flagged, include_measurements=True,
                                        published_partition=True)
        assert flagged_context["source_audit_sha256"] != context["source_audit_sha256"]
        assert flagged_context == {**context, "source_audit_sha256": flagged_context["source_audit_sha256"]}

    numeric_box = dict(top_left_x=22, top_left_y=34, bottom_right_x=34, bottom_right_y=40)
    normalized_box = dict(top_left_x=.2, top_left_y=.4, bottom_right_x=.4, bottom_right_y=.5)
    reading = {"fact_id": "coordinate-note", "page_number": 1, "bbox": numeric_box, "text": "510"}
    coordinate = {"occurrence_id": "coordinate-width", "value_mm": "510", "original_text": "510",
                  "unit_basis": "mm", "normalized_bbox": normalized_box,
                  "source_fact_ids": ["coordinate-note"]}
    event["raw_usage"]["coordinate_dimension_audit"] = {
        "bbox_frame": "ocr_page_pixels", "view_readings": {"view": [reading]},
        "view_fingerprints": [{"group_id": "view", "occurrences": [coordinate, {
            **coordinate, "occurrence_id": "misplaced", "normalized_bbox": {**normalized_box, "top_left_x": .1},
        }]}],
    }
    context = build_context(inputs=inputs, event=event, include_measurements=True, published_partition=True)
    obj, = context["objects"]
    supplemental, = obj["coordinate_dimension_inventory"]["view"]
    assert supplemental["occurrence_id"] == "coordinate-width"
    assert supplemental["label_axis"] == "x"
    assert supplemental["source_refs"] == ["detection:detection:coordinate-note"]
    assert obj["dimension_inventory"][0]["occurrences"] == [measurement]


def test_parts_check_download_is_bound_to_estimate_owner_and_content(monkeypatch):
    payload = b'{"stage":"Parts Check"}'
    digest = hashlib.sha256(payload).hexdigest()

    class EstimateQuery:
        def __init__(self):
            self.filters = {}

        def select(self, *_):
            return self

        def eq(self, key, value):
            self.filters[key] = value
            return self

        def limit(self, _):
            return self

        def execute(self):
            self.data = ([{"estimate_id": "estimate"}] if self.filters == {
                "company_id": "owner", "run_id": "run", "estimate_id": "estimate"} else [])
            return self

    class Client:
        def table(self, name):
            assert name == "rfq_estimates"
            return EstimateQuery()

    reads = []
    monkeypatch.setattr(runtime, "_reports", lambda *_: [
        {"status": "succeeded", "raw_usage": {"report_sha256": digest, "part_rows": 1}}
    ])
    monkeypatch.setattr(runtime, "download_evidence_artifact",
                        lambda **kwargs: reads.append(kwargs["storage_ref"]) or payload)
    assert runtime.load_parts_check(client=Client(), company_id="other", run_id="run",
                                    estimate_id="estimate") == {"status": "unavailable"}
    assert reads == []
    report = runtime.load_parts_check(client=Client(), company_id="owner", run_id="run", estimate_id="estimate")
    assert report == {"status": "ready", "payload": payload, "part_rows": 1, "input_ids": ()}
    assert reads == [f"storage://{runtime.ORIGINALS_BUCKET}/owner/run/parts-check/estimate/{digest}.json"]


def test_role_review_preserves_its_valid_decisions_and_reports_unresolved_faces():
    views = {"view": {"object_id": "object"}}
    faces = [{"view_id": "view", "candidate_id": ident, "bbox_px": [10, 20, 30, 40], "role": "lift_up"}
             for ident in ("C01", "C02", "C03")]
    audit = []

    def invoke(stage, request, bind):
        assert stage == "front-role-review"
        schema = request["output_config"]["format"]["schema"]
        ids = schema["properties"]["review"]["items"]["properties"]["id"]["enum"]
        assert ids == ["view:C01", "view:C02", "view:C03"]
        return bind({"review": [{"id": ident, "role": "fixed_surface", "opening_evidence": "fixed_attachment", "evidence": "fixed side"}
                                for ident in ("view:C01", "view:C02", "view:C02", "view:C04")],
                     "worktop_view_id": "foreign-view"})

    reviewed, features = review_elevations(invoke, views, views, {"view": []}, {"view": "Front elevation"},
                                          faces, set(), [], audit=audit,
                                          fixed_sources={("view", f["candidate_id"]): {
                                              "source_text":"Fixed", "evidence":"leader to fixed panel"} for f in faces})
    assert [(r["candidate_id"], r["role"]) for r in reviewed] == [
        ("C01", "fixed_surface")]
    assert not features
    assert [r["original_role"] for r in audit] == ["lift_up"]*3
    assert [(r["candidate_id"], r["reason"]) for r in audit] == [
        ("C01", "front_role_review_resolved"),
        ("C02", "front_role_review_pending"), ("C03", "front_role_review_pending")]


@pytest.mark.parametrize("variant", ["other", "front", "separate", "kitchen", "weak", "ambiguous", "short",
                                      "stacked", "drawer_unit", "native"])
def test_wardrobe_interior_requires_one_linked_tall_door_bank(variant):
    from tools.probe_estimation_v8_native_blocks import orthographic_blocks
    from use_cases.estimation_cb_parts_coverage import planner_owners
    from use_cases.estimation_cb_geometry_parts import casework_parts

    views, faces, islands = {}, [], []
    def add_view(vid, cells, role):
        views[vid] = {"view_id": vid, "width": 400, "height": 800, "object_id": "cabinet",
                      "page": 1, "bbox_normalized": [0, 0, 1, 1], "candidates": [], "arrows": [], "x_marks": []}
        islands.append({"island_id": vid, "page_number": 1, "coordinate_frame_pixels": [400, 800],
                        "bbox": dict(top_left_x=0, top_left_y=0, bottom_right_x=400, bottom_right_y=800)})
        for cid, (x, y, r, b) in cells.items():
            views[vid]["candidates"].append({"id": cid, "source": "native" if variant == "native" else "raster_cell",
                "bbox": [x, y, r, b], "polygon": [[x,y], [r,y], [r,b], [x,b]], "area": (r-x)*(b-y)})
            faces.append({"role": role, "view_id": vid, "candidate_id": cid, "bbox_px": [x, y, r, b]})

    height = 150 if variant == "short" else 400
    offset = 220 if variant == "separate" else 110
    cells = {"x": [0, 0, 100, height], "y": [offset, 0, offset+100, height]}
    if variant in ("stacked", "drawer_unit"):
        for i in range(2):
            for j in range(2):
                cells[f"d{i}{j}"] = [110*i, 404+104*j, 110*i+100, 504+104*j]
    add_view("a", cells, "drawer" if variant == "drawer_unit" else "hinged_door")
    projections = {"a": "Front elevation"}
    if variant not in ("stacked", "drawer_unit"):
        add_view("b", {"x": [0, 0, 100, 60]}, "drawer")
        projections["b"] = "Front elevation" if variant == "front" else "Other"
    link = {"group_id_a": "a", "group_id_b": "b"}
    source = {"object_id": "cabinet", "islands": islands,
              "accepted_observations": [{**link, "evidence_type": "matching_topology",
                                         "observation": "same interior layout" if variant != "ambiguous" else "same size"}],
              "dimension_correspondences": [{**link, "evidence_facts":
                  [{"evidence_type": "dimension_equality"}] * (1 if variant == "weak" else 2)}]}
    name = {"kitchen": "Kitchen", "drawer_unit": "Hanging chest of drawers"}.get(variant, "Wardrobe")
    planner = orthographic_blocks(views=views, projections=projections, detection={"objects": [source]},
                                  faces=faces, understanding={"name": name})
    assert len(planner["blocks"]) == (2 if variant == "separate" else 1)
    assert ("wardrobe" in planner["width_policy"]) == (variant in ("other", "front", "stacked"))
    if variant not in ("other", "front"):
        assert all("interior_drawers" not in b for b in planner["blocks"])
        return
    outer, = planner["blocks"]
    assert planner_owners(planner) == {"a:x": {"B01"}, "a:y": {"B01"}, "b:x": {"B01"}}
    measurements = {key: {"value_mm": mm, "method": "printed_dimension"}
                    for key, mm in (("width", 900), ("height", 2200), ("depth", 600))}
    parts, _ = casework_parts(outer, measurements, views, {}, faces)
    assert [p["instance_ref"] for p in parts if p["role"] == "door_front"] == ["a:x", "a:y"]
    assert [p["instance_ref"] for p in parts if p["role"] == "drawer_front"] == ["b:x"]
    assert [p["quantity"] for p in parts if p["role"] == "drawer_slide"] == [2]
    assert [p["quantity"] for p in parts if p["role"] == "carcass_side"] == [2]


def test_default_hinges_require_a_door_and_no_contrary_evidence():
    from tools.probe_estimation_v8_grounded_front import validate_elevation_motion

    face = {"role": "hinged_door"}
    review = {"role": "unresolved_front", "opening_evidence": "undetermined", "evidence": "No pull visible"}
    for role in ("unresolved_front", "hinged_door"):
        decision = validate_elevation_motion(face, {**review, "role": role}, None)
        assert decision["role"] == "hinged_door"
        assert decision["motion_basis"] == "assumed_standard_hinges"
        assert "motion_source" not in decision
    for role in ("unresolved_front", "lift_up", "drawer", "fixed_panel"):
        assert validate_elevation_motion({"role": role}, review, None)["role"] == "unresolved_front"
    assert validate_elevation_motion(face, {}, None)["role"] == "unresolved_front"
    assert validate_elevation_motion(face, review, None, {"evidence": "fixed"})["role"] == "fixed_surface"
    lift = {**review, "role": "lift_up", "opening_evidence": "local_opening_note"}
    assert validate_elevation_motion(face, lift, None)["role"] == "lift_up"


def test_panel_motion_uses_own_fitting_and_retains_explicit_fixed_panel():
    from tools.estimation_native_opening_marks import edge_pull_on_face
    from tools.probe_estimation_v8_grounded_front import review_front_roles, validate_elevation_motion

    face = {"view_id": "V1", "candidate_id": "C1", "role": "hinged_door"}
    claimed = {"role": "hinged_door", "opening_evidence": "shared_mark", "evidence": "diagonal across the pair"}
    panel = {"bbox": [0, 10, 100, 210]}
    neighboring_pull = (1, (122, 10, 175, 13))
    own_pull = (2, (22, 10, 75, 13))
    assert edge_pull_on_face(panel, [neighboring_pull]) is None
    assert edge_pull_on_face(panel, [(3, (-1, 10, 100, 13))]) is None
    proof = edge_pull_on_face(panel, [own_pull, neighboring_pull])

    weak = validate_elevation_motion(face, claimed, None)
    assert weak["role"] == "unresolved_front"
    grounded = validate_elevation_motion(face, claimed, proof)
    assert grounded["role"] == "hinged_door"
    assert grounded["motion_source"]["stroke_ids"] == [2]
    fixed_source = {"evidence": "Stationary end panel with its own leader"}
    stationary = validate_elevation_motion(face, claimed, None, fixed_source)
    result = review_front_roles([face], [{**face, **stationary}])
    assert result["faces"][0]["candidate_id"] == "C1"
    assert result["faces"][0]["role"] == "fixed_panel"
    conflicting = validate_elevation_motion(face, claimed, proof, fixed_source)
    assert conflicting["role"] == "unresolved_front"
    reviewed_fixed = {"role": "fixed_surface", "opening_evidence": "fixed_attachment", "evidence": "fixed end"}
    assert validate_elevation_motion(face, reviewed_fixed, proof)["role"] == "unresolved_front"


@pytest.mark.parametrize("pipeline_fails", [False, True])
def test_parts_check_status_survives_usage_write_failure(monkeypatch, pipeline_fails):
    class Client:
        def table(self, name):
            assert name == "agent_usage_events"
            return self

        def upsert(self, payload, *, returning, on_conflict, ignore_duplicates):
            assert ignore_duplicates and on_conflict == "id" and returning == "minimal"
            self.payload = payload
            return self

        def insert(self, payload, *, returning):
            assert returning == "minimal"
            self.payload = payload
            return self

        def execute(self):
            if isinstance(self.payload, list):
                write_attempts.append("usage")
                raise RuntimeError("Model usage storage failed")
            write_attempts.append("status")
            statuses.append(self.payload)

    def run_pipeline(*, request_provider, **_):
        request_provider.append({"operation": "estimation_v9_parts_check_request",
                                 "input_tokens": 10, "output_tokens": 2, "total_cost_usd": "0.005100"})
        request_provider.append({"operation": "estimation_v9_parts_check_request",
                                 "input_tokens": 15, "output_tokens": 3, "total_cost_usd": "0.009900"})
        if pipeline_fails:
            raise ValueError("Invalid model response")
        return {"stage": "Parts Check", "source_coverage": "reviewed",
                "objects": {"object": {"parts": [{"role": "drawer"}]}}}

    client = Client()
    write_attempts = []
    statuses = []
    uploads = []
    costs = []
    monkeypatch.setattr(runtime, "_reports", lambda *_: [])
    monkeypatch.setattr(runtime, "_source_event", lambda *_: {"id": "detection"})
    monkeypatch.setattr(runtime, "build_context", lambda **_: {})
    monkeypatch.setattr(runtime, "_request_provider", lambda *args: args[-1])
    monkeypatch.setattr(runtime, "_upload_immutable_artifact", lambda **kwargs: uploads.append(kwargs))
    monkeypatch.setattr(probe_estimation_v9, "run_parts_check", run_pipeline)

    runtime.run_parts_check_for_estimate(client=client, estimate_id="estimate", run_id="run", company_id="company", file_name="source.pdf",
                 file_bytes=b"pdf", inputs=[{"input_id": "input", "input_payload": {
                     "object": {"object_id": "object"},
                 }}], ocr_package={}, record_cost=costs.append, prepare_sheet_layout=lambda report: {
                     "version": "cnc_sheet_layout_v1", "estimate_id": report["estimate_id"],
                 })

    assert write_attempts == ["status", "usage"]
    status, = statuses
    assert status["operation"] == runtime.OPERATION
    assert status["input_tokens"] == status["output_tokens"] == 0
    assert costs == [pytest.approx(0.015)]
    assert status["raw_usage"]["request_cost_usd"] == pytest.approx(0.015)
    if pipeline_fails:
        assert status["status"] == "failed"
        assert status["raw_usage"]["failure_stage"] == "run_parts_check"
        assert status["raw_usage"]["error_type"] == "ValueError"
        assert not uploads
    else:
        upload, = uploads
        assert status["status"] == "succeeded"
        assert status["raw_usage"]["report_sha256"] == hashlib.sha256(upload["payload"]).hexdigest()
        assert json.loads(upload["payload"])["sheet_layout"] == {
            "version": "cnc_sheet_layout_v1", "estimate_id": "estimate",
        }


def test_independent_page_review_can_finish_while_island_map_is_running(monkeypatch, tmp_path):
    import json
    from threading import Event

    import pymupdf

    from tools import probe_estimation_v8_3 as pipeline

    source_pdf = tmp_path / "source.pdf"
    with pymupdf.open() as document:
        document.new_page()
        document.save(source_pdf)
    packet = tmp_path / "estimation-offline-all-islands-evidence.json"
    packet.write_text(json.dumps({"documents": {"doc": []}}))
    monkeypatch.setattr(pipeline, "prepare", lambda *_args, **_kwargs: ({}, {}, "source"))
    monkeypatch.setattr(pipeline, "island_content", lambda *_args: {})
    page_reviewed = Event()

    def invoke(stage, _request, validate):
        if stage == "island-map":
            assert page_reviewed.wait(3), "independent page review waited on Island Map"
            return validate({"islands": {}, "understanding": {}})
        assert stage == "v9-inventory-page-001"
        result = validate({"findings": []})
        page_reviewed.set()
        return result

    outcome = pipeline.run_initial(tmp_path, "doc", {"detection_context": {"objects": []}}, tmp_path,
                                   request_provider=invoke, component_pdf=source_pdf)
    assert outcome[-1] == [{"page": 1, "status": "reviewed", "findings": []}]
