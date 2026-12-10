import pytest

from tools.estimation_worktop_geometry import bind_worktop_cutouts, stepped_plan_surface, worktop_geometry


def test_worktop_joins_linked_plan_faces_and_requires_finish_evidence_to_split():
    main = [(0, 0), (500, 0), (500, 100), (100, 100), (100, 500), (0, 500)]
    end = [(0, 500), (100, 500), (100, 510), (30, 600), (0, 600)]
    plan = {"view_id": "plan", "width": 600, "height": 700, "candidates": [
        {"id": "main", "polygon": main, "bbox": [0, 0, 500, 500]},
        {"id": "end", "polygon": end, "bbox": [0, 500, 100, 600]},
    ]}
    views = {"plan": plan, "render": {"view_id": "render"}}
    projections = {"plan": "Top view", "render": "Render"}
    proxies = [
        {"view_id": "plan", "axis": axis, "value_mm": 400, "contour_ids": ids,
         "bounds_1000": [0, 100 * 1000 / size],
         "projection_binding": {"plan_frontage_axis": frontage, "mapped_frontage_px": [100, extent]}}
        for axis, size, frontage, extent, ids in [
            ("x", 600, "y", 600, ["main", "end"]),
            ("y", 700, "x", 500, ["main"]),
        ]
    ]
    blocks = [{"measurements": {"depth_proxy": proxy}} for proxy in proxies]
    printed = {"plan": [
        {"axis": axis, "bounds": [0, 1000], "value_mm": size * 4, "source_id": axis + "-scale"}
        for axis, size in [("x", 600), ("y", 700)]
    ]}
    outline = worktop_geometry(blocks, views, printed, {}, projections)
    assert outline["outer"]["area_m2"] == pytest.approx(1.5496)
    assert [surface["area_m2"] for surface in outline["surfaces"]] == pytest.approx([1.5496])

    reading = {"name": "Fitted kitchen", "characteristics": ["Beveled worktop end has a contrasting finish."]}
    split = worktop_geometry(blocks, views, printed, reading, projections)
    assert [surface["area_m2"] for surface in split["surfaces"]] == pytest.approx([1.44, .1096])
    assert split["seam_source_refs"] == ["plan:end", "plan:main"]
    assert split["finish_evidence"]["view_id"] == "render"
    ambiguous = worktop_geometry(blocks, {"plan": plan}, printed, reading, projections)
    assert ambiguous["outer"]["area_m2"] == split["outer"]["area_m2"]
    assert ambiguous["surfaces"] == []


def test_cutouts_require_one_owned_crop_and_do_not_double_count_overlapping_boxes():
    views = {vid: {"width": 100, "height": 100} for vid in ("plan", "render")}
    projections = {"plan": "Top view", "render": "Render"}
    cutout = {"view_id": "render", "bbox_px": [10, 20, 30, 40], "fixture": "unknown"}
    duplicate = {**cutout, "bbox_px": [11, 21, 31, 41]}
    second = {**cutout, "bbox_px": [40, 20, 60, 40]}
    outside = {**cutout, "bbox_px": [0, 0, 200, 100]}
    foreign = {**cutout, "view_id": "unowned"}
    result = bind_worktop_cutouts([cutout, duplicate, second, outside, foreign], views, projections)
    assert [row["bbox_px"] for row in result] == [cutout["bbox_px"], second["bbox_px"]]
    assert bind_worktop_cutouts([cutout, {**cutout, "view_id": "plan"}], views, projections) == []


def test_stepped_plan_keeps_one_profile_and_refuses_to_bridge_a_gap():
    view = {"view_id": "plan", "width": 500, "height": 200}
    printed = {"plan": [{"axis": "x", "bounds": [0, 1000],
                         "value_mm": 2000, "source_id": "plan-length"}]}
    zones = [
        {"depth_axis": 1, "block_id": "B01", "depth": {"mm": 560, "refs": ["depth-a"]},
         "candidate": {"id": "C01", "polygon": [(0, 0), (300, 0), (300, 140), (0, 140)]}},
        {"depth_axis": 1, "block_id": "B02", "depth": {"mm": 360, "refs": ["depth-b"]},
         "candidate": {"id": "C02", "polygon": [(300, 50), (500, 50), (500, 140), (300, 140)]}},
    ]
    outline = stepped_plan_surface(view, zones, printed)
    assert outline["length_mm"] == 2000
    assert outline["width_mm"] == 560
    assert outline["area_m2"] == pytest.approx(.96)
    assert len(outline["polygon_px"]) == 6
    assert [region["depth"]["mm"] for region in outline["depth_regions"]] == [560, 360]
    assert {"depth-a", "depth-b"} <= set(outline["source_refs"])
    zones[1]["candidate"]["polygon"] = [(310, 50), (500, 50), (500, 140), (310, 140)]
    assert stepped_plan_surface(view, zones, printed) is None


@pytest.mark.parametrize("overall", [None, 2000, 1940])
def test_linked_plan_checks_segment_and_overall_readings_at_their_own_extents(overall):
    from tools.estimation_document_components import _linked_worktop_profile

    front = {"view_id": "front", "width": 500, "height": 200}
    plan = {"view_id": "plan", "object_id": "item", "width": 500, "height": 200, "candidates": [
        {"id": "left", "polygon": [(0, 0), (300, 0), (300, 140), (0, 140)]},
        {"id": "right", "polygon": [(300, 50), (500, 50), (500, 140), (300, 140)]},
    ]}
    views = {"front": front, "plan": plan}
    blocks = [{"id": key, "appearances": [{"view_id": "front", "bbox": [lo, 30, hi, 150]}]}
              for key, lo, hi in (("left", 0, 300), ("right", 300, 500))]
    measure = [{"block_id": key, "measurements": {"depth": {"value_mm": depth, "view_id": "plan",
                "axis": "y", "projection_binding": {"elevation_view_id": "front"}, "contour_ids": [key]}}}
               for key, depth in (("left", 560), ("right", 360))]

    def anchor(source, bounds, mm):
        return {"axis": "x", "bounds": bounds, "value_mm": mm, "source_id": source}

    segment = anchor("a", [0, 600], 1200)
    printed = {"front": [segment, anchor("b", [600, 1000], 800)], "plan": [anchor("c", [0, 1000], 2000)]}
    if overall is not None:
        printed["front"].append(anchor("whole", [0, 1000], overall))
    geometry = {"objects": {"item": {"blocks": measure, "printed_dimensions": printed}}}
    analyze = {"islands": {"front": "Front elevation", "plan": "Top view"},
               "objects": {"item": {"planner": {"blocks": blocks}}}}
    surface = {"observations": [{"source": {"physical_source": {"view_id": "front", "bbox_px": [0, 20, 500, 30]}}}],
               "dimension_conflicts": {"width": [{"mm": mm, "refs": [key], "normalized_dimension_anchor": {"source_id": key}}
                                                 for key, mm in (("depth-a", 560), ("depth-b", 360))]}}
    size = {"length": {"mm": 1200, "normalized_dimension_anchor": segment}}
    outline = _linked_worktop_profile([surface], "item", views, geometry, analyze, [size])
    if overall == 1940:
        assert outline is None
    else:
        assert outline["length_mm"] == 2000
        assert outline["partial_length_reading"] == size["length"]
        assert outline["area_m2"] == pytest.approx(.96)
