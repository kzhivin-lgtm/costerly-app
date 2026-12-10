"""Bind a code-issued node to a measured owned orthographic appearance.

The model selects/locates a counterpart, never supplies manufactured dimensions.
Code measures retained source spans. Cross-view ownership remains an explicit
construction estimate; it is not promoted to a newly printed source fact.
"""
from copy import deepcopy
from math import isfinite
from use_cases.estimation_object_inventory import source_appearance_boxes
from use_cases.estimation_geometry_scale import corroborated_scale

ORTHOGRAPHIC = {"Front elevation", "Rear view", "Side view", "Section", "Top view"}


def projection_source(row, views, *, object_id):
    """Validate source ownership and return its native region, without measuring."""
    vid = row.get("view_id") if isinstance(row, dict) else None
    view = views.get(vid, {})
    if not view or view.get("object_id", object_id) != object_id:
        raise ValueError("Node projection belongs to a foreign view")
    ids = row.get("contour_ids") or []
    if not isinstance(ids, list) or len(ids) != len(set(ids)) or any(not isinstance(cid, str) for cid in ids):
        raise ValueError("Invalid node contour references")
    box = row.get("bbox_px")
    if ids:
        native = source_appearance_boxes({"appearances": {vid: ids}}, views, object_id=object_id)
        box = native[0]["bbox"]
    elif not (isinstance(box, list) and len(box) == 4
              and all(type(x) in (int, float) and isfinite(x) for x in box)
              and 0 <= box[0] < box[2] <= view["width"] and 0 <= box[1] < box[3] <= view["height"]):
        raise ValueError("Node projection region unresolved")
    return vid, view, ids, box


def projection_identity(vid, box):
    return vid, tuple(round(x, 3) for x in box)


def bind_node_projections(rows, node, views, printed, *, object_id, block_id, claimed):
    from tools.estimation_block_geometry import span, bind_dimension

    if not isinstance(rows, list):
        raise ValueError("Invalid node projection bindings")
    accepted, rejected = {}, []
    for row in rows:
        try:
            vid, view, ids, box = projection_source(row, views, object_id=object_id)
        except ValueError as exc:
            rejected.append({"reason": "invalid_node_projection", "detail": str(exc)})
            continue
        if view.get("projection") not in ORTHOGRAPHIC:
            rejected.append({"reason": "node_projection_is_not_orthographic", "view_id": vid})
            continue
        horizontal = row.get("horizontal_axis")
        if horizontal not in {"width", "depth"}:
            raise ValueError("Invalid physical horizontal axis")
        identity = projection_identity(vid, box)
        if identity in claimed and claimed[identity] != (object_id, block_id):
            rejected.append({"reason": "node_projection_has_multiple_owners", "view_id": vid})
            continue
        claimed[identity] = object_id,block_id
        mapping = {"x":horizontal, "y":("depth" if horizontal=="width" else "width")
                   if view["projection"]=="Top view" else "height"}
        calibration = corroborated_scale(view,printed)
        for axis, physical in mapping.items():
            if physical not in node["missing_axes"]:
                continue
            ends = box[0::2] if axis=="x" else box[1::2]
            try:
                boundary = span(view,axis,ends,"owned node edge","opposite owned node edge",ids)
                measurement = bind_dimension(boundary,printed)
            except ValueError as exc:
                rejected.append({"reason":"node_projection_boundary_unresolved", "axis":physical,"detail":str(exc)}); continue
            value = measurement.get("value_mm")
            if not value and calibration:
                scale, anchor = calibration
                value = round((ends[1]-ends[0])*scale/5)*5
                measurement = {**boundary,"value_mm":value,"method":"scaled_projection","sources":[anchor]}
            if not value or value<=0:
                rejected.append({"reason":"node_projection_scale_unresolved","axis":physical,"view_id":vid}); continue
            if physical in accepted and abs(accepted[physical]["mm"]-value)>max(5,.03*value):
                rejected.append({"reason":"conflicting_node_projections","axis":physical}); continue
            refs = [source.get("source_id") for source in measurement.get("sources",()) if source.get("source_id")]
            accepted[physical] = {"mm":value,"basis":"construction_assumption","refs":refs,
                "policy":"critical_geometry_v1","owner":{"object_id":object_id,"block_id":block_id,"axis":physical},
                "reason":"Measured source extent of the selected same-node orthographic counterpart; cross-view assignment is preliminary.",
                "projection_measurement":deepcopy(measurement),"projection_binding":{"view_id":vid,"contour_ids":ids,
                    "bbox_px":list(box),"horizontal_axis":horizontal}}
    return accepted,rejected
